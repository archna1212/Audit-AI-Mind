"""The application's core: the document library, and answering a question from it.
Both front ends (the Streamlit page and the JSON API) call these functions."""
import json
import re
import threading
import time
import uuid
from collections import OrderedDict, deque
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from app.factory import build_index
from app.generate import CONFIG, ask_llm
from app.ingest import file_hash, ingest
from app.verify import verify

SEED_DIR = Path("seed")                      # PDFs shipped with the app
CHUNK_DIR = Path("data/chunks")              # extracted text, one .jsonl per document
NAMES_PATH = Path("data/names.json")         # display names of uploaded documents
TMP_DIR = Path("data/uploads")               # uploads live here only while being read
LOG_PATH = Path("data/logs/queries.jsonl")

MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_PAGES = 60
MAX_QUESTION_CHARS = 500
MAX_UPLOADED_DOCS = 30                       # oldest uploads are removed beyond this
MAX_QUESTIONS_PER_MINUTE = 12                # across all users: protects the model quota
MAX_CACHED_INDEXES = 16


class Busy(RuntimeError):
    """Too many questions in the last minute; the caller should retry shortly."""


_lock = threading.Lock()
_docs = OrderedDict()        # doc_id -> {"chunks": [...], "name": str, "seed": bool}; oldest first
_indexes = OrderedDict()     # tuple of doc_ids -> search index (least recently used first)
_recent = deque()            # times of recent questions, for the rate limit


def _pretty(stem):
    return re.sub(r"[_\-]+", " ", stem).strip()


def _read_names():
    try:
        return json.loads(NAMES_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_names():
    NAMES_PATH.parent.mkdir(parents=True, exist_ok=True)
    names = {i: d["name"] for i, d in _docs.items() if not d["seed"]}
    NAMES_PATH.write_text(json.dumps(names, ensure_ascii=False), encoding="utf-8")


def _seed():
    """Ingest the PDFs shipped in seed/ that are not indexed yet. On a fresh server
    data/ is empty, so this builds the starting library on the first start."""
    for pdf in sorted(SEED_DIR.glob("*.pdf")):
        if not (CHUNK_DIR / f"{file_hash(pdf)}.jsonl").exists():
            ingest(str(pdf), out_dir=str(CHUNK_DIR))


def _load():
    names = _read_names()
    seeds = {file_hash(p): _pretty(p.stem) for p in sorted(SEED_DIR.glob("*.pdf"))}
    _docs.clear()
    _indexes.clear()
    files = sorted(CHUNK_DIR.glob("*.jsonl"), key=lambda f: f.stat().st_mtime)
    for f in files:
        with open(f, encoding="utf-8") as fh:
            chunks = [json.loads(line) for line in fh]
        if not chunks:
            continue
        doc_id = f.stem
        name = seeds.get(doc_id) or names.get(doc_id) or chunks[0]["text"][:55].strip() + "..."
        _docs[doc_id] = {"chunks": chunks, "name": name, "seed": doc_id in seeds}


def startup():
    """Build the starting library. Safe to call again (for example after a restart)."""
    with _lock:
        _seed()
        _load()


def warm_up():
    """Load the search models and index the starting library now, so the first
    visitor's question is not the slow one."""
    with _lock:
        ids = [i for i, d in _docs.items() if d["seed"]]
        if ids:
            _index_for(ids).search("warm up", k=1)


def _describe(doc_id):
    d = _docs[doc_id]
    return {"doc_id": doc_id, "name": d["name"], "chunks": len(d["chunks"]), "seed": d["seed"],
            "pages": max(c.get("page_end", c["page"]) for c in d["chunks"])}


def list_documents(doc_ids=None):
    """Describe the documents. With doc_ids, only those (unknown ids are skipped)."""
    with _lock:
        ids = list(_docs) if doc_ids is None else [i for i in doc_ids if i in _docs]
        return [_describe(i) for i in ids]


def seed_ids():
    with _lock:
        return [i for i, d in _docs.items() if d["seed"]]


def _index_for(ids):
    """The search index over exactly these documents (built once, then cached)."""
    key = tuple(ids)
    if key in _indexes:
        _indexes.move_to_end(key)
        return _indexes[key]
    chunks = [c for i in key for c in _docs[i]["chunks"]]
    index = build_index(chunks, CONFIG.get("retriever", "bm25"))
    _indexes[key] = index
    while len(_indexes) > MAX_CACHED_INDEXES:
        _indexes.popitem(last=False)
    return index


def _remove(doc_id):
    _docs.pop(doc_id, None)
    (CHUNK_DIR / f"{doc_id}.jsonl").unlink(missing_ok=True)
    for key in [k for k in _indexes if doc_id in k]:
        del _indexes[key]


def add_document(data, name=None):
    """Validate, ingest and index an uploaded PDF (bytes). Raises ValueError for bad
    input. Only the extracted text is kept; the PDF itself is deleted."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("file too large (limit 15 MB)")
    if not data.startswith(b"%PDF"):
        raise ValueError("this does not look like a PDF file")
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    tmp = TMP_DIR / f"incoming_{uuid.uuid4().hex}.pdf"
    tmp.write_bytes(data)
    try:
        try:
            with pymupdf.open(str(tmp)) as d:
                pages = len(d)
        except Exception:
            raise ValueError("could not read this PDF")
        if pages > MAX_PAGES:
            raise ValueError(f"too many pages ({pages}); limit is {MAX_PAGES}")
        with _lock:
            doc_id, chunks, out_file = ingest(str(tmp), out_dir=str(CHUNK_DIR))
            if not chunks:
                Path(out_file).unlink(missing_ok=True)
                raise ValueError("no extractable text found (is this a scanned PDF?)")
            known = _docs.get(doc_id)
            label = _pretty(Path(name).stem)[:60] if name else ""
            _docs[doc_id] = {
                "chunks": [asdict(c) for c in chunks],
                "name": (known or {}).get("name") or label or chunks[0].text[:55].strip() + "...",
                "seed": bool(known and known["seed"]),
            }
            uploaded = [i for i, d in _docs.items() if not d["seed"]]
            for old in uploaded[:max(0, len(uploaded) - MAX_UPLOADED_DOCS)]:
                _remove(old)
            _write_names()
            _index_for([doc_id])              # embed now, so the first question is quick
            return _describe(doc_id)
    finally:
        tmp.unlink(missing_ok=True)


def _log(entry):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _check_rate():
    now = time.time()
    while _recent and now - _recent[0] > 60:
        _recent.popleft()
    if len(_recent) >= MAX_QUESTIONS_PER_MINUTE:
        raise Busy("many people are asking right now; please try again in a minute")
    _recent.append(now)


def answer(question, doc_ids=None):
    """Answer from the given documents: None for all, one doc_id, or a list of them."""
    question = question.strip()
    if not question:
        raise ValueError("empty question")
    if len(question) > MAX_QUESTION_CHARS:
        raise ValueError(f"question too long (limit {MAX_QUESTION_CHARS} characters)")
    with _lock:
        if not _docs:
            raise LookupError("no documents loaded yet; upload a PDF first")
        if doc_ids is None:
            ids = list(_docs)
        else:
            ids = [doc_ids] if isinstance(doc_ids, str) else list(dict.fromkeys(doc_ids))
            if not ids or any(i not in _docs for i in ids):
                raise LookupError("unknown document (it may have been removed)")
        _check_rate()
        index = _index_for(ids)
        names = {i: _docs[i]["name"] for i in ids}

    t0 = time.time()
    top = [c for c, _ in index.search(question, k=CONFIG["top_k"])]
    result = ask_llm(question, top)
    report = verify(result, top)

    by_id = {c["id"]: c for c in top}
    claims = []
    for r in report:
        chunk = by_id.get(r["claim"].get("chunk_id"))
        claims.append({"text": r["claim"].get("text"), "quote": r["claim"].get("quote"),
                       "chunk_id": r["claim"].get("chunk_id"), "page": r["page"],
                       "document": names.get(chunk["doc_id"]) if chunk else None,
                       "verified": r["ok"]})
    abstained = bool(result.get("abstain"))
    text = (result.get("answer") or "").strip()
    if abstained and not text:
        text = "The retrieved passages do not contain the answer."
    out = {
        "answer": text,
        "abstained": abstained,
        "claims": claims,
        "unverified_claims": sum(1 for c in claims if not c["verified"]),
        "retrieved": [{"chunk_id": c["id"], "document": names.get(c["doc_id"]),
                       "page": c["page"], "page_end": c.get("page_end", c["page"]),
                       "text": c["text"]} for c in top],
        "latency_ms": int((time.time() - t0) * 1000),
    }
    # Usage log: no question text, so nothing a visitor typed is stored.
    _log({"time": datetime.now(timezone.utc).isoformat(), "docs": ids,
          "question_chars": len(question),
          "chunks": [c["id"] for c in top], "abstained": abstained,
          "claims": len(claims), "unverified": out["unverified_claims"],
          "latency_ms": out["latency_ms"]})
    return out

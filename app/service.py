import json
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pymupdf

from app.factory import build_index
from app.generate import CONFIG, ask_llm
from app.ingest import file_hash, ingest
from app.retrieve import load_chunks
from app.verify import verify

UPLOAD_DIR = Path("data/uploads")
SEED_DIR = Path("seed")                      # PDFs shipped with the app
CHUNK_DIR = Path("data/chunks")
LOG_PATH = Path("data/logs/queries.jsonl")
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
MAX_PAGES = 60
MAX_QUESTION_CHARS = 500

_lock = threading.Lock()
_state = {"chunks": [], "index": None, "scoped": {}}


def _rebuild():
    chunks = load_chunks()
    _state["chunks"] = chunks
    _state["scoped"] = {}
    kind = CONFIG.get("retriever", "bm25")
    _state["index"] = build_index(chunks, kind) if chunks else None


def _seed():
    """Ingest the PDFs shipped in seed/ that are not indexed yet. On a fresh server
    data/ is empty, so this builds the starting library on the first start."""
    for pdf in sorted(SEED_DIR.glob("*.pdf")):
        if not (CHUNK_DIR / f"{file_hash(pdf)}.jsonl").exists():
            ingest(str(pdf), out_dir=str(CHUNK_DIR))


def startup():
    with _lock:
        _seed()
        _rebuild()


def list_documents():
    docs = {}
    for c in _state["chunks"]:
        end = c.get("page_end", c["page"])
        d = docs.setdefault(c["doc_id"], {"doc_id": c["doc_id"], "chunks": 0,
                                          "last_page": end, "preview": c["text"][:90]})
        d["chunks"] += 1
        d["last_page"] = max(d["last_page"], end)
    return list(docs.values())


def add_document(data):
    """Validate, ingest and index an uploaded PDF (bytes). Raises ValueError for bad input."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise ValueError("file too large (limit 15 MB)")
    if not data.startswith(b"%PDF"):
        raise ValueError("this does not look like a PDF file")
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    tmp = UPLOAD_DIR / f"incoming_{uuid.uuid4().hex}.pdf"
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
            doc_id, chunks, out_file = ingest(str(tmp))
            if not chunks:
                Path(out_file).unlink(missing_ok=True)
                raise ValueError("no extractable text found (is this a scanned PDF?)")
            tmp.replace(UPLOAD_DIR / f"{doc_id}.pdf")
            _rebuild()
        return {"doc_id": doc_id, "chunks": len(chunks), "pages": pages}
    finally:
        tmp.unlink(missing_ok=True)


def _log(entry):
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def answer(question, doc_id=None):
    question = question.strip()
    if not question:
        raise ValueError("empty question")
    if len(question) > MAX_QUESTION_CHARS:
        raise ValueError(f"question too long (limit {MAX_QUESTION_CHARS} characters)")
    with _lock:
        if _state["index"] is None:
            raise LookupError("no documents loaded yet; upload a PDF first")
        idx = _state["index"]
        if doc_id:
            idx = _state["scoped"].get(doc_id)
            if idx is None:
                scope = [c for c in _state["chunks"] if c["doc_id"] == doc_id]
                if not scope:
                    raise LookupError("unknown doc_id")
                idx = build_index(scope, CONFIG.get("retriever", "bm25"))
                _state["scoped"][doc_id] = idx

    t0 = time.time()
    top = [c for c, _ in idx.search(question, k=CONFIG["top_k"])]
    result = ask_llm(question, top)
    report = verify(result, top)

    claims = [{"text": r["claim"].get("text"), "quote": r["claim"].get("quote"),
               "chunk_id": r["claim"].get("chunk_id"), "page": r["page"], "verified": r["ok"]}
              for r in report]
    abstained = bool(result.get("abstain"))
    text = (result.get("answer") or "").strip()
    if abstained and not text:
        text = "The retrieved passages do not contain the answer."
    out = {
        "answer": text,
        "abstained": abstained,
        "claims": claims,
        "unverified_claims": sum(1 for c in claims if not c["verified"]),
        "retrieved": [{"chunk_id": c["id"], "page": c["page"],
                       "page_end": c.get("page_end", c["page"])} for c in top],
        "latency_ms": int((time.time() - t0) * 1000),
    }
    _log({"time": datetime.now(timezone.utc).isoformat(), "doc_id": doc_id, "question": question,
          "chunks": [c["id"] for c in top], "abstained": abstained,
          "claims": len(claims), "unverified": out["unverified_claims"],
          "latency_ms": out["latency_ms"]})
    return out

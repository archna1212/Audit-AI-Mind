import argparse
import hashlib
import json
import random
import re
from dataclasses import dataclass, asdict
from pathlib import Path

import pymupdf


@dataclass
class Chunk:
    id: str
    doc_id: str
    text: str
    page: int          # page where the chunk starts
    page_end: int      # page where it ends (same as page unless it crosses a break)
    word_count: int


def file_hash(path):
    """Short fingerprint of the file, used as the document ID."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(8192), b""):
            h.update(block)
    return h.hexdigest()[:16]


def clean_text(text):
    """Collapse whitespace and re-join words split by a line-end hyphen.
    Leaves URLs and e-mail addresses alone."""
    text = " ".join(text.split())

    def join(m):
        before = m.group(1)
        if "/" in before or "@" in before:
            return m.group(0)
        return before + m.group(2)

    return re.sub(r"(\S*[a-z])- ([a-z])", join, text)


def is_reference_start(text):
    """True if this block looks like the start of the reference list."""
    t = text.strip().lower()
    return t in ("references", "bibliography") or bool(re.match(r"\[1\]\s", text))


def extract_paragraphs(path, margin=40, min_words=5):
    """Yield (page_number, paragraph_text), pages numbered from 1."""
    doc = pymupdf.open(path)
    for page_index, page in enumerate(doc):
        width, height = page.rect.width, page.rect.height
        for x0, y0, x1, y1, text, block_no, block_type in page.get_text("blocks"):
            if block_type != 0:                          # skip images
                continue
            if y1 < margin or y0 > height - margin:      # header/footer zone
                continue
            if x1 < margin or x0 > width - margin:       # side margin (arXiv stamp)
                continue
            text = clean_text(text)
            if is_reference_start(text):
                return                                   # stop: rest is references
            if len(text.split()) >= min_words:
                yield page_index + 1, text


def chunk_paragraphs(paras, doc_id, max_words=250, overlap_words=40):
    """Merge paragraphs into chunks of about max_words. A chunk may cross a page
    break. Each new chunk starts with the last overlap_words words of the previous one."""
    chunks = []
    buf, buf_words, new_words = [], 0, 0
    start_page, end_page = None, None

    def flush():
        nonlocal buf, buf_words, new_words, start_page
        if new_words == 0:                    # nothing new since the last chunk
            return
        text = clean_text(" ".join(buf))      # also joins words split across a page break
        chunks.append(Chunk(
            id=f"{doc_id}-{len(chunks):04d}",
            doc_id=doc_id,
            text=text,
            page=start_page,
            page_end=end_page,
            word_count=len(text.split()),
        ))
        tail = text.split()[-overlap_words:] if overlap_words else []
        buf = [" ".join(tail)] if tail else []
        buf_words = len(tail)
        new_words = 0
        start_page = end_page                 # the carried-over text ends on this page

    for page, text in paras:
        words = text.split()
        for i in range(0, len(words), max_words):      # split very long paragraphs
            piece = " ".join(words[i:i + max_words])
            n = len(piece.split())
            if new_words > 0 and buf_words + n > max_words:
                flush()
            if start_page is None:
                start_page = page
            buf.append(piece)
            buf_words += n
            new_words += n
            end_page = page
    flush()
    return chunks


def ingest(pdf_path, out_dir="data/chunks", max_words=250, overlap_words=40):
    doc_id = file_hash(pdf_path)
    paras = list(extract_paragraphs(pdf_path))
    chunks = chunk_paragraphs(paras, doc_id, max_words, overlap_words)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    out_file = out / f"{doc_id}.jsonl"
    with open(out_file, "w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(asdict(c), ensure_ascii=False) + "\n")
    return doc_id, chunks, out_file


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--max_words", type=int, default=250)
    ap.add_argument("--overlap", type=int, default=40)
    args = ap.parse_args()

    doc_id, chunks, out_file = ingest(args.pdf, max_words=args.max_words, overlap_words=args.overlap)
    crossing = sum(1 for c in chunks if c.page_end != c.page)
    print(f"doc_id={doc_id}  chunks={len(chunks)}  crossing a page break={crossing}  saved to {out_file}")
    for c in random.sample(chunks, min(3, len(chunks))):
        print(f"\n--- {c.id} | pages {c.page}-{c.page_end} | {c.word_count} words ---")
        print(c.text[:400])

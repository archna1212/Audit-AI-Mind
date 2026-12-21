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


def page_paragraphs(page, margin=40, min_words=5):
    """Text blocks of one page as paragraphs.
    Returns (paragraphs, stop); stop is True once the reference list begins."""
    width, height = page.rect.width, page.rect.height
    paras = []
    for x0, y0, x1, y1, text, block_no, block_type in page.get_text("blocks"):
        if block_type != 0:                          # skip images
            continue
        if y1 < margin or y0 > height - margin:      # header/footer zone
            continue
        if x1 < margin or x0 > width - margin:       # side margin (arXiv stamp)
            continue
        text = clean_text(text)
        if is_reference_start(text):
            return paras, True                       # stop: rest is references
        if len(text.split()) >= min_words:
            paras.append(text)
    return paras, False


def extract_paragraphs(path, margin=40, min_words=5):
    """Yield (page_number, paragraph_text), pages numbered from 1."""
    doc = pymupdf.open(path)
    for page_index, page in enumerate(doc):
        paras, stop = page_paragraphs(page, margin, min_words)
        for text in paras:
            yield page_index + 1, text
        if stop:
            return


# --- Table mode: pages that are mostly rows of figures (financial statements) ---

AMOUNT = re.compile(r"\d{1,3}(?:,\d{3})+")       # 1,234 or 83,356,006 (a year has no comma)


def page_lines(page, margin=40, col_gap=12):
    """Rebuild the visual lines of a page from word positions.
    A wide gap between two words on a line becomes ' | ' (a column break)."""
    width, height = page.rect.width, page.rect.height
    words = [w for w in page.get_text("words")    # (x0, y0, x1, y1, word, ...)
             if not (w[3] < margin or w[1] > height - margin
                     or w[2] < margin or w[0] > width - margin)]
    words.sort(key=lambda w: (w[3], w[0]))         # top to bottom, then left to right
    rows = []
    for w in words:
        if rows and abs(rows[-1][0][3] - w[3]) < 3:    # same baseline: same line
            rows[-1].append(w)
        else:
            rows.append([w])
    lines = []
    for row in rows:
        row.sort(key=lambda w: w[0])
        text = row[0][4]
        for a, b in zip(row, row[1:]):
            text += (" | " if b[0] - a[2] > col_gap else " ") + b[4]
        lines.append(text)
    return lines


def is_table_page(lines, min_share=0.4, min_rows=5):
    """True if many lines carry money-style amounts, as in a financial statement."""
    rows = [l for l in lines if AMOUNT.search(l)]
    return len(rows) >= min_rows and len(rows) / max(1, len(lines)) >= min_share


def table_chunks(lines, max_words=250, max_header_lines=8):
    """Split a table page into chunk texts, one row per line. The title and column
    headings are repeated at the top of every later chunk, so each chunk says
    which column is which year. The header ends at the last line with a column
    break ('|') above the first amount; section names and wrapped row labels
    below it are not header."""
    first = next((i for i, l in enumerate(lines) if AMOUNT.search(l)), 0)
    last_heading = max((i for i in range(first) if "|" in lines[i]), default=first - 1)
    header = lines[:last_heading + 1][-max_header_lines:]

    def size(ls):
        return sum(len(l.replace("|", " ").split()) for l in ls)

    pieces, cur = [], list(lines[:first])
    for line in lines[first:]:
        if size(cur) > size(header) and size(cur) + size([line]) > max_words:
            pieces.append(cur)
            cur = list(header)
        cur.append(line)
    if cur:
        pieces.append(cur)
    return ["\n".join(p) for p in pieces]


def extract_segments(path, margin=40, min_words=5):
    """Yield ("prose", page, paragraph) for ordinary text and ("table", page, lines)
    for pages that are mostly rows of figures. Pages numbered from 1."""
    doc = pymupdf.open(path)
    for page_index, page in enumerate(doc):
        lines = page_lines(page, margin)
        if is_table_page(lines):
            yield "table", page_index + 1, lines
            continue
        paras, stop = page_paragraphs(page, margin, min_words)
        for text in paras:
            yield "prose", page_index + 1, text
        if stop:
            return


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
    chunks, prose = [], []

    def flush_prose():
        chunks.extend(chunk_paragraphs(prose, doc_id, max_words, overlap_words))
        prose.clear()

    for kind, page, content in extract_segments(pdf_path):
        if kind == "prose":
            prose.append((page, content))
            continue
        flush_prose()                         # prose before the table becomes its own chunks
        for text in table_chunks(content, max_words):
            chunks.append(Chunk(id="", doc_id=doc_id, text=text, page=page,
                                page_end=page, word_count=len(text.split())))
    flush_prose()
    for i, c in enumerate(chunks):            # number all chunks in reading order
        c.id = f"{doc_id}-{i:04d}"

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

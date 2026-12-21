import pymupdf

from app.ingest import extract_segments, is_table_page, page_lines, table_chunks


def make_pdf(path, rows):
    """Write a one-page PDF. rows = [(y, [(x, text), ...]), ...] in points."""
    doc = pymupdf.open()
    page = doc.new_page()                      # A4-ish page, 595 x 842 points
    for y, cells in rows:
        for x, text in cells:
            page.insert_text((x, y), text, fontsize=10)
    doc.save(str(path))
    return str(path)


STATEMENT = [  # a small balance sheet: label column + two year columns
    (100, [(72, "Statement of Financial Position")]),
    (120, [(72, "June 30,"), (300, "2026"), (400, "2025")]),
    (140, [(72, "Cash and cash equivalents"), (300, "83,356,006"), (400, "72,028,717")]),
    (160, [(72, "Investments"), (300, "234,680,388"), (400, "215,055,816")]),
    (180, [(72, "Accounts payable"), (300, "2,636,491"), (400, "5,011,799")]),
    (200, [(72, "Accrued expenses"), (300, "8,885,733"), (400, "7,513,109")]),
    (220, [(72, "Total Liabilities"), (300, "14,518,107"), (400, "14,643,916")]),
]


# --- page_lines: rebuild rows from word positions ---------------------------

def test_row_keeps_label_and_columns_together(tmp_path):
    pdf = make_pdf(tmp_path / "t.pdf", STATEMENT)
    lines = page_lines(pymupdf.open(pdf)[0])
    assert "Total Liabilities | 14,518,107 | 14,643,916" in lines
    assert "June 30, | 2026 | 2025" in lines


# --- is_table_page: which pages get table mode -------------------------------

def test_statement_lines_are_a_table_page():
    lines = ["Statement of Financial Position", "June 30, | 2026 | 2025",
             "Cash | 83,356,006 | 72,028,717", "Investments | 234,680,388 | 215,055,816",
             "Accounts payable | 2,636,491 | 5,011,799", "Accrued expenses | 8,885,733 | 7,513,109",
             "Total Liabilities | 14,518,107 | 14,643,916"]
    assert is_table_page(lines)


def test_prose_with_a_few_numbers_is_not_a_table_page():
    lines = ["We trained the base models for a total of 100,000 steps or 12 hours.",
             "For our big models, step time was 1.0 seconds.",
             "The big models were trained for 300,000 steps (3.5 days).",
             "We used the Adam optimizer with beta1 = 0.9 and beta2 = 0.98.",
             "We varied the learning rate over the course of training.",
             "This corresponds to increasing the learning rate linearly."]
    assert not is_table_page(lines)


# --- table_chunks: every piece carries the column headers --------------------

def test_every_table_chunk_repeats_the_header():
    header = ["Statement of Activities", "Year ended June 30, | 2026 | 2025"]
    rows = [f"Expense line {i} | {i},000,000 | {i},500,000" for i in range(1, 41)]
    pieces = table_chunks(header + rows, max_words=60)
    assert len(pieces) > 1                         # long table was split
    for p in pieces:
        assert "Year ended June 30, | 2026 | 2025" in p
    assert sum(p.count("Expense line") for p in pieces) == 40    # no row lost or doubled


def test_header_stops_at_the_column_headings():
    # real layout (Wikimedia p.8): a section name and a wrapped row label sit
    # between the column headings and the first amount; they are not header
    lines = ["Statement of Activities", "2026 | 2025",
             "Without Donor | With Donor | Total | Without Donor | With Donor | Total",
             "Operating Support and Revenue",
             "Contributions of cash and other",
             "financial assets | 209,496,031 | 4,200,884 | 213,696,915 | 1 | 2 | 3"]
    lines += [f"Expense line {i} | {i},000,000 | {i},500,000" for i in range(1, 41)]
    pieces = table_chunks(lines, max_words=60)
    later = pieces[1]
    assert later.startswith("Statement of Activities\n2026 | 2025\nWithout Donor")
    assert "Operating Support and Revenue" not in later
    assert "Contributions of cash and other" not in later


# --- extract_segments: the whole path, short rows survive ---------------------

def test_short_total_row_survives_extraction(tmp_path):
    # "Total Liabilities 14,518,107 14,643,916" has only 4 words: prose mode drops it
    pdf = make_pdf(tmp_path / "t.pdf", STATEMENT)
    segments = list(extract_segments(pdf))
    kinds = [k for k, _, _ in segments]
    assert kinds == ["table"]
    _, page, lines = segments[0]
    assert page == 1
    assert "Total Liabilities | 14,518,107 | 14,643,916" in lines

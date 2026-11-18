import pymupdf

doc = pymupdf.open("data/papers/paper1.pdf")
page = doc[2]   # page 3, a normal body page

for i, b in enumerate(page.get_text("blocks")):
    x0, y0, x1, y1, text, block_no, block_type = b
    text = " ".join(text.split())
    print(i, f"x0={x0:.0f} y0={y0:.0f}", "|", text[:60])
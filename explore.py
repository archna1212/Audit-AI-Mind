import pymupdf
doc = pymupdf.open("data/papers/paper1.pdf")
print("pages:", len(doc))

page = doc[0]                      # first page (counting starts at 0)
for b in page.get_text("blocks")[:8]:
    box = b[:4]                    # (x0, y0, x1, y1): position of the block on the page
    text = b[4][:80].replace("\n", " ")
    print(box, "|", text)

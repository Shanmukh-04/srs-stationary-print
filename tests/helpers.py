import pymupdf


def make_pdf(pages=1, landscape=False):
    doc = pymupdf.open()
    w, h = (842, 595) if landscape else (595, 842)
    for i in range(pages):
        doc.new_page(width=w, height=h).insert_text((72, 72), f"page {i + 1}")
    return doc.tobytes()


def texts(pdf):
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    return [p.get_text().strip() for p in doc]

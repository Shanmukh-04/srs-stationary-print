"""Rules shared by the website and the shop print program."""
import io
import tempfile
from pathlib import Path

import pymupdf

SHOP = "SRS Stationary"
BINDING = ("none", "staple", "spiral")
MAX_FILE = 20 * 1024 * 1024
MAX_SIDES = 50                # per order, copies included
A4 = (595, 842)

IMAGES = {"jpg": b"\xff\xd8\xff", "jpeg": b"\xff\xd8\xff", "png": b"\x89PNG"}
WORD = {"doc": b"\xd0\xcf\x11\xe0", "docx": b"PK\x03\x04"}


def extension(name):
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def count_pages(name, data):
    """Pages in the file, or None for Word (counted later at the shop)."""
    ext = extension(name)
    if ext in WORD and data.startswith(WORD[ext]):
        return None
    if ext in IMAGES and data.startswith(IMAGES[ext]):
        return 1
    if ext == "pdf" and b"%PDF-" in data[:1024]:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise ValueError("This PDF has a password. Remove it and try again.")
                if doc.page_count:
                    return doc.page_count
        except (pymupdf.FileDataError, RuntimeError):
            pass
    raise ValueError("This file cannot be opened. Send a PDF, Word file, JPG or PNG.")


def _on_a4(source):
    source.bake()             # keep filled-in form fields and notes
    out = pymupdf.open()
    for i, page in enumerate(source):
        sheet = out.new_page(width=A4[0], height=A4[1])
        turn = 90 if page.rect.width > page.rect.height else 0
        sheet.show_pdf_page(sheet.rect, source, i, rotate=turn)
    return out.tobytes()


def _image_as_pdf(path):
    from PIL import Image, ImageOps
    with Image.open(path) as im:
        upright = ImageOps.exif_transpose(im).convert("L")
    buf = io.BytesIO()
    upright.save(buf, "PDF", resolution=150)
    return buf.getvalue()


def _word_as_pdf(path):
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    word = win32com.client.DispatchEx("Word.Application")
    try:
        word.Visible = False
        word.DisplayAlerts = 0
        word.AutomationSecurity = 3      # never run macros from customers' files
        doc = word.Documents.Open(str(path), ReadOnly=True, ConfirmConversions=False,
                                  AddToRecentFiles=False, PasswordDocument="-")
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "out.pdf"
            doc.ExportAsFixedFormat(str(target), 17)
            doc.Close(False)
            return target.read_bytes()
    finally:
        word.Quit()


def to_pdf(path):
    """Any accepted file as an A4 PDF."""
    path = Path(path).resolve()
    ext = extension(path.name)
    if ext in WORD:
        data = _word_as_pdf(path)
    elif ext in IMAGES:
        data = _image_as_pdf(path)
    else:
        data = path.read_bytes()
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        return _on_a4(doc)


def split_duplex(pdf, copies, reverse_backs):
    """(first sides, second sides) for turning the stack over once."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        whole = pymupdf.open()
        for _ in range(copies):
            whole.insert_pdf(doc)
            if doc.page_count % 2:
                whole.new_page(width=A4[0], height=A4[1])
    order = list(range(whole.page_count))
    front, back = order[0::2], order[1::2]
    if reverse_backs:
        back.reverse()
    result = []
    for pages in (front, back):
        part = pymupdf.open()
        for i in pages:
            part.insert_pdf(whole, from_page=i, to_page=i)
        result.append(part.tobytes())
    return tuple(result)

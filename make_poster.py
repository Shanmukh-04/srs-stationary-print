"""Make the QR poster: python make_poster.py (needs: pip install qrcode)"""
import io

import pymupdf
import qrcode

URL = "https://srs-stationary-print.onrender.com"

buf = io.BytesIO()
qrcode.make(URL, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=20, border=4).save(buf)
doc = pymupdf.open()
page = doc.new_page(width=595, height=842)


def line(top, text, size, bold=False):
    style = f"text-align:center;font-family:sans-serif;font-size:{size}px;font-weight:{700 if bold else 400}"
    page.insert_htmlbox(pymupdf.Rect(40, top, 555, top + size * 2), f'<div style="{style}">{text}</div>')


line(70, "SRS Stationary", 44, True)
line(150, "Scan to print from your phone", 24)
page.insert_image(pymupdf.Rect(117, 215, 477, 575), stream=buf.getvalue())
line(600, "1. Scan &nbsp; 2. Upload your file &nbsp; 3. Send", 20, True)
line(645, "Black and white, A4", 16)
line(720, URL.removeprefix("https://"), 16)
doc.save("SRS-QR-poster.pdf")
page.get_pixmap(dpi=100).save("SRS-QR-poster.png")

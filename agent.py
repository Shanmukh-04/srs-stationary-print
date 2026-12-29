"""Runs on the shop computer: takes orders from the website and prints them."""
import argparse
import base64
import html
import json
import tempfile
import time
import urllib.request
from pathlib import Path

import pymupdf

import core


def make_slip(order, rows):
    lines = "".join(f"<p>{html.escape(r)}</p>" for r in rows)
    body = (f"<h1>{html.escape(core.SHOP)}</h1><h2>Order #{order['number']}</h2>"
            f"<p>{html.escape(order['name'])}</p>{lines}")
    doc = pymupdf.open()
    page = doc.new_page(width=core.A4[0], height=core.A4[1])
    page.insert_htmlbox(pymupdf.Rect(50, 50, 545, 790), body)
    return doc.tobytes()


def repeat(pdf, copies):
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        out = pymupdf.open()
        for _ in range(copies):
            out.insert_pdf(doc)
        return out.tobytes()


def print_order(order, send, ask_turn, reverse_backs=False):
    """Prepare every file first, so a bad one stops the order before any paper is used."""
    jobs, rows, sides = [], [], 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, f in enumerate(order["files"]):
            path = Path(tmp) / f"{i}.{core.extension(f['name'])}"
            path.write_bytes(base64.b64decode(f["data"]))
            pdf = core.to_pdf(path)
            with pymupdf.open(stream=pdf, filetype="pdf") as doc:
                pages = doc.page_count
            sides += pages * f["copies"]
            two = f["sides"] == "two" and pages > 1
            jobs.append((pdf, f["copies"], two))
            rows.append(f"{f['name']}: {pages} page(s) x {f['copies']}, "
                        f"{'two sides' if two else 'one side'}, binding: {f['binding']}")
    if sides > core.MAX_SIDES:
        raise ValueError(f"More than {core.MAX_SIDES} pages. Ask at the counter.")
    send(make_slip(order, rows))
    for pdf, copies, two in jobs:
        if two:
            fronts, backs = core.split_duplex(pdf, copies, reverse_backs)
            send(fronts)
            ask_turn()
            send(backs)
        else:
            send(repeat(pdf, copies))


def windows_printer(name, output=None):
    import win32con
    import win32print
    import win32ui
    from PIL import Image, ImageWin

    def send(pdf):
        dc = win32ui.CreateDC()
        dc.CreatePrinterDC(name or win32print.GetDefaultPrinter())
        try:
            width = dc.GetDeviceCaps(win32con.HORZRES)
            height = dc.GetDeviceCaps(win32con.VERTRES)
            dpi = min(dc.GetDeviceCaps(win32con.LOGPIXELSX), 300)
            with pymupdf.open(stream=pdf, filetype="pdf") as doc:
                dc.StartDoc(core.SHOP, output) if output else dc.StartDoc(core.SHOP)
                for page in doc:
                    pix = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
                    image = Image.frombytes("L", (pix.width, pix.height), pix.samples)
                    scale = min(width / pix.width, height / pix.height)
                    w, h = int(pix.width * scale), int(pix.height * scale)
                    x, y = (width - w) // 2, (height - h) // 2
                    dc.StartPage()
                    ImageWin.Dib(image).draw(dc.GetHandleOutput(), (x, y, x + w, y + h))
                    dc.EndPage()
                dc.EndDoc()
        finally:
            dc.DeleteDC()

    return send


def folder_printer(folder):
    """For testing: save each print job as a PDF instead of using paper."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    def send(pdf):
        number = len(list(folder.glob("*.pdf"))) + 1
        (folder / f"{number:03}.pdf").write_bytes(pdf)

    return send


def turn_window():
    import tkinter
    from tkinter import messagebox
    root = tkinter.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    messagebox.showinfo(core.SHOP, "Two-sided job.\n\nWait until the printer stops. Turn the stack "
                        "over, put it back in the tray, then click OK to continue.", parent=root)
    root.destroy()


def call(config, path, body):
    req = urllib.request.Request(config["server_url"].rstrip("/") + path, json.dumps(body).encode(),
                                 {"X-Shop-Key": config["shop_key"]})
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.loads(response.read())


def report(config, result):
    """Keep trying: the order must be closed before asking for the next one."""
    while True:
        try:
            return call(config, "/api/agent/done", result)
        except OSError as e:
            print("Cannot reach the website, trying again:", e)
            time.sleep(5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default=Path(__file__).with_name("config.json"))
    parser.add_argument("--dry-run", metavar="FOLDER", help="save PDFs here instead of printing")
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text("utf-8-sig"))
    if args.dry_run:
        send, ask_turn = folder_printer(args.dry_run), lambda: None
    else:
        send, ask_turn = windows_printer(config.get("printer")), turn_window
    print(f"{core.SHOP} print program is running. Keep this window open.")
    while True:
        try:
            order = call(config, "/api/agent/next", {})["order"]
        except OSError as e:
            print("Cannot reach the website, trying again:", e)
            order = None
        if not order:
            time.sleep(3)
            continue
        result = {"id": order["id"], "ok": True}
        try:
            print_order(order, send, ask_turn, config.get("reverse_backs", False))
            print(f"Order #{order['number']} printed.")
        except Exception as e:  # one bad order must not stop the shop
            print(f"Order #{order['number']} failed:", e)
            result.update(ok=False, message="Could not print. Ask at the counter.")
        report(config, result)


if __name__ == "__main__":
    main()

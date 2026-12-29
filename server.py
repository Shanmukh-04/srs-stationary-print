"""The website customers use, and the queue the shop computer reads."""
import base64
import hmac
import json
import os
import secrets
import shutil
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import core

PAGE = Path(__file__).with_name("static") / "index.html"
MAX_BODY = 60 * 1024 * 1024
KEEP_SECONDS = 24 * 3600


class Refused(ValueError):
    pass


class Queue:
    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()

    def all(self):
        found = [json.loads(p.read_text("utf-8")) for p in self.folder.glob("*/order.json")]
        return sorted(found, key=lambda o: o["number"])

    def save(self, order):
        (self.folder / order["id"] / "order.json").write_text(json.dumps(order), "utf-8")

    def drop_files(self, order):
        for i, f in enumerate(order["files"]):
            (self.folder / order["id"] / f"{i}.{core.extension(f['name'])}").unlink(missing_ok=True)

    def purge(self):
        for o in self.all():
            if time.time() - o["created"] > KEEP_SECONDS:
                shutil.rmtree(self.folder / o["id"], ignore_errors=True)

    def add(self, body):
        name = str(body.get("name", "")).strip()
        files = body.get("files")
        if not 1 <= len(name) <= 40:
            raise Refused("Enter your name.")
        if not isinstance(files, list) or not 1 <= len(files) <= 5:
            raise Refused("Add between 1 and 5 files.")
        kept, blobs, sides, unknown = [], [], 0, False
        for f in files:
            fname = str(f.get("name", ""))[-100:]
            data = base64.b64decode(f.get("data", ""), validate=True)
            copies, side, binding = f.get("copies"), f.get("sides"), f.get("binding")
            if type(copies) is not int or not 1 <= copies <= 20:
                raise Refused("Copies must be from 1 to 20.")
            if side not in ("one", "two") or binding not in core.BINDING:
                raise Refused("Choose the sides and binding again.")
            if len(data) > core.MAX_FILE:
                raise Refused("Each file must be 20 MB or smaller.")
            pages = core.count_pages(fname, data)
            if pages is None:
                unknown = True
            else:
                sides += pages * copies
            kept.append({"name": fname, "copies": copies, "sides": side, "binding": binding})
            blobs.append(data)
        if sides > core.MAX_SIDES:
            raise Refused(f"One order can print at most {core.MAX_SIDES} pages.")
        with self.lock:
            self.purge()
            counter = self.folder / "counter.txt"
            number = int(counter.read_text()) + 1 if counter.exists() else 101
            counter.write_text(str(number))
            order = {"id": secrets.token_hex(16), "number": number, "name": name, 
                     "files": kept, "status": "waiting", "message": "", "created": time.time()}
            (self.folder / order["id"]).mkdir()
            for i, (f, data) in enumerate(zip(kept, blobs)):
                (self.folder / order["id"] / f"{i}.{core.extension(f['name'])}").write_bytes(data)
            self.save(order)
        return {"number": number, "token": order["id"], "pages": None if unknown else sides}

    def take_next(self):
        """The oldest waiting order. The shop prints one at a time, so anything still
        marked printing was interrupted and must not be printed again by itself."""
        with self.lock:
            self.purge()
            chosen = None
            for o in self.all():
                if o["status"] == "printing":
                    o.update(status="failed", message="Printing was interrupted. Ask at the counter.")
                    self.drop_files(o)
                    self.save(o)
                elif o["status"] == "waiting" and chosen is None:
                    chosen = o
            if chosen is None:
                return None
            chosen["status"] = "printing"
            self.save(chosen)
            folder = self.folder / chosen["id"]
            files = [{**f, "data": base64.b64encode(
                (folder / f"{i}.{core.extension(f['name'])}").read_bytes()).decode()}
                for i, f in enumerate(chosen["files"])]
            return {**chosen, "files": files}

    def done(self, order_id, ok, message):
        with self.lock:
            for o in self.all():
                if o["id"] == order_id:
                    o.update(status="printed" if ok else "failed", message=str(message)[:200])
                    self.drop_files(o)
                    self.save(o)

    def status(self, token):
        with self.lock:
            for o in self.all():
                if o["id"] == token:
                    return {k: o[k] for k in ("number", "status", "message")}


def make_server(folder, shop_key, address):
    queue = Queue(folder)

    class Handler(BaseHTTPRequestHandler):
        timeout = 60

        def reply(self, code, body, kind="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/":
                return self.reply(200, PAGE.read_bytes(), "text/html; charset=utf-8")
            if self.path.startswith("/api/orders/"):
                found = queue.status(self.path.rsplit("/", 1)[-1])
                if found:
                    return self.reply(200, found)
            self.reply(404, {"error": "Not found"})

        def do_POST(self):
            try:
                if self.path.startswith("/api/agent/"):
                    given = self.headers.get("X-Shop-Key", "").encode()
                    if not hmac.compare_digest(given, shop_key.encode()):
                        return self.reply(403, {"error": "Wrong shop key"})
                length = int(self.headers.get("Content-Length", 0))
                if not 0 <= length <= MAX_BODY:
                    return self.reply(413, {"error": "The files are too large."})
                body = json.loads(self.rfile.read(length) or b"{}")
                if self.path == "/api/count":
                    data = base64.b64decode(body.get("data", ""), validate=True)
                    return self.reply(200, {"pages": core.count_pages(str(body.get("name", "")), data)})
                if self.path == "/api/orders":
                    return self.reply(200, queue.add(body))
                if self.path == "/api/agent/next":
                    return self.reply(200, {"order": queue.take_next()})
                if self.path == "/api/agent/done":
                    queue.done(body.get("id"), body.get("ok") is True, body.get("message", ""))
                    return self.reply(200, {})
                self.reply(404, {"error": "Not found"})
            except (ValueError, TypeError, AttributeError) as e:
                plain = str(e) if type(e) in (ValueError, Refused) else "The order could not be read."
                self.reply(400, {"error": plain})

        def log_message(self, *args):
            pass

    return ThreadingHTTPServer(address, Handler)


def shop_key(folder):
    if os.environ.get("SRS_SHOP_KEY"):
        return os.environ["SRS_SHOP_KEY"]
    path = Path(folder) / "shop_key.txt"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_urlsafe(24))
    return path.read_text().strip()


if __name__ == "__main__":
    data_dir = Path(__file__).with_name("data")
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", 8000))
    print(f"{core.SHOP} website on http://{host}:{port}")
    make_server(data_dir, shop_key(data_dir), (host, port)).serve_forever()

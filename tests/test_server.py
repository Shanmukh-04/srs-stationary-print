import base64
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import server
from tests.helpers import make_pdf


def order(name="Ravi", fname="notes.pdf", data=None, **extra):
    data = make_pdf(3) if data is None else data
    f = {"name": fname, "data": base64.b64encode(data).decode(),
         "copies": 1, "sides": "one", "binding": "none", **extra}
    return {"name": name, "files": [f]}


class ServerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.data = Path(self.tmp.name)
        self.httpd = server.make_server(self.data, "secret", ("127.0.0.1", 0))
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_port}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def call(self, path, body=None, key=None):
        req = urllib.request.Request(self.base + path,
                                     None if body is None else json.dumps(body).encode())
        if key:
            req.add_header("X-Shop-Key", key)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_order_is_printed_and_files_deleted(self):
        code, made = self.call("/api/orders", order())
        self.assertEqual((code, made["pages"], "amount" in made), (200, 3, False))
        _, got = self.call("/api/agent/next", {}, "secret")
        self.assertEqual(got["order"]["files"][0]["name"], "notes.pdf")
        self.call("/api/agent/done", {"id": got["order"]["id"], "ok": True}, "secret")
        _, status = self.call(f"/api/orders/{made['token']}")
        self.assertEqual(status["status"], "printed")
        self.assertEqual(list(self.data.rglob("*.pdf")), [])

    def test_interrupted_order_is_not_printed_twice(self):
        _, made = self.call("/api/orders", order())
        self.call("/api/agent/next", {}, "secret")
        _, again = self.call("/api/agent/next", {}, "secret")
        self.assertIsNone(again["order"])
        _, status = self.call(f"/api/orders/{made['token']}")
        self.assertEqual(status["status"], "failed")

    def test_agent_needs_the_shop_key(self):
        self.call("/api/orders", order())
        for key in (None, "wrong"):
            self.assertEqual(self.call("/api/agent/next", {}, key)[0], 403)

    def test_bad_orders_are_refused(self):
        bad = [order(name=""), order(data=b"not a pdf"),
               order(data=make_pdf(51)), order(copies=0), order(sides="three"),
               {"name": "Ravi", "files": []}]
        for body in bad:
            code, out = self.call("/api/orders", body)
            self.assertEqual(code, 400)
            self.assertTrue(out["error"])

    def test_file_name_cannot_choose_a_path(self):
        code, _ = self.call("/api/orders", order(fname="..\\..\\evil.pdf"))
        self.assertEqual(code, 200)
        self.assertEqual([p.name for p in self.data.rglob("*.pdf")], ["0.pdf"])

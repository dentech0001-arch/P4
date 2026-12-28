import csv
import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from io import BytesIO, StringIO
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from tokoreview import browser
from tokoreview.config import ASSETS, Product
from tokoreview.downloads import download
from tokoreview.jobs import Collector, Stopped, read_rows
from tokoreview.parser import parse
from tokoreview.server import Dashboard
from tokoreview.storage import database

URL = "https://www.tokopedia.com/tokouji/produk-uji"


class DashboardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Dashboard(0, Path(tmp.name))
        thread = threading.Thread(target=self.app.serve_forever, args=(0.03,), daemon=True)
        thread.start()
        self.addCleanup(self.app.server_close)
        self.addCleanup(self.app.shutdown)
        self.jobs = self.app.jobs

    def request(self, path, data=None, origin=None, status=200):
        client = HTTPConnection(self.app.host, timeout=5)
        try:
            if data is None:
                client.request("GET", path)
            else:
                client.request("POST", "/api/" + path, json.dumps(data), {
                    "Content-Type": "application/json", "Origin": origin or "http://" + self.app.host,
                })
            response = client.getresponse()
            body = response.read()
            self.assertEqual(response.status, status, body[:200])
            return body
        finally:
            client.close()

    def demo(self):
        self.request("start", {"demo": True})
        self.jobs.worker.join(5)
        self.assertEqual(self.jobs.status()["phase"], "done")

    def test_assets_and_origin_guard(self):
        self.assertIn(b"Mulai scraping", self.request("/"))
        self.assertIn(b"renderRow", self.request("/app.js"))
        self.assertIn(b".metrics", self.request("/style.css"))
        self.request("/data/gui/progres.sqlite", status=404)
        self.request("start", {"demo": True}, origin="https://example.org", status=403)
        self.request("start", {"url": "https://example.org/a/b"}, status=400)
        self.request("start", {"url": URL, "target": -2}, status=400)
        self.assertFalse(self.jobs.status()["busy"])

    def test_downloads_and_isolation(self):
        self.demo()
        self.demo()
        self.assertEqual(json.loads(self.request("rows", {}))["total"], 0)
        self.assertEqual(json.loads(self.request("rows", {"demo": True}))["total"], 4)
        opts = {"demo": True, "rating": "5", "query": "LENGKET"}
        report = json.loads(self.request("rows", opts))
        self.assertEqual((report["total"], report["mean"], report["short"]), (1, 5, 1))
        for kind in ("csv", "labels", "jsonl", "xlsx"):
            raw = self.request("download", dict(opts, kind=kind))
            if kind == "xlsx":
                book = load_workbook(BytesIO(raw))
                self.assertEqual(book.sheetnames, ["Ulasan", "Anotasi", "Ringkasan"])
                self.assertEqual(book["Ulasan"].max_row, 2)
                self.assertEqual(book["Anotasi"]["C2"].value, None)
            elif kind == "jsonl":
                self.assertEqual(json.loads(raw)["rating"], "5")
            else:
                records = list(csv.DictReader(StringIO(raw.decode("utf-8-sig"))))
                self.assertEqual(len(records), 1)
                self.assertEqual("rating" in records[0], kind == "csv")

    def test_xlsx_literal_text(self):
        self.demo()
        rows = read_rows(self.jobs.folder(True))
        rows[0]["ulasan"] = "=1+3"
        book = load_workbook(BytesIO(download(rows, "xlsx")[0]))
        self.assertEqual(book["Anotasi"]["B2"].data_type, "s")

    def test_page_flow_resume_and_limit(self):
        rows = parse((ASSETS / "demo.html").read_text(encoding="utf-8"))
        product = Product("Uji", URL, 3)
        with database(self.jobs.folder(False)) as db:
            for before in (0, 3):
                target = Product("Uji", URL, 3 if not before else 4)
                with patch.object(browser, "preview_rows", side_effect=[(rows[:2], "s"), (rows, "s")]), \
                        patch.object(browser, "advance", return_value=True):
                    self.jobs._pages(None, target, db, before, False)
        self.assertEqual(len(read_rows(self.jobs.folder(False))), 4)
        with database(self.jobs.folder(False)) as db:
            self.jobs._live(product, db, False)

    def test_manual_stop(self):
        job = Collector()
        job.update(busy=True)
        job.signal("stop")
        with self.assertRaises(Stopped):
            job.prompt("wait")
        with self.assertRaises(ValueError):
            job.start({"demo": True})

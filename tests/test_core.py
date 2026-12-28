import csv
import json
import os
import tempfile
import unittest
from collections import Counter
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from tokoreview import browser
from tokoreview.cli import main
from tokoreview.config import ASSETS, Product, canonical, create_config, load_products
from tokoreview.export import export, summarize
from tokoreview.parser import metadata, parse
from tokoreview.storage import database, records, save_page

DEMO = (ASSETS / "demo.html").read_text(encoding="utf-8")
URL = "https://www.tokopedia.com/toko-uji/gel-spf"
JOB = Product("Simulasi", URL, 5, "Gel SPF", "Toko Uji")


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


class ProductTests(unittest.TestCase):
    def test_canonical(self):
        self.assertEqual(canonical(URL + "/review/?foo=abc#x"), URL)
        self.assertEqual(canonical(URL.replace("www.", "m.")), URL)

    def test_rejects_non_product(self):
        for bad in ("https://tokopedia.com.evil.invalid/s/p", "https://tokopedia.com/search?q=abc",
                    URL + "/extra", URL.replace("gel-spf", "%2E%2E"), "http://tokopedia.com/s/p"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                canonical(bad)

    def test_plan(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "products.csv"
            create_config(path)
            with self.assertRaises(FileExistsError):
                create_config(path)
            with self.assertRaises(ValueError):
                load_products(path)
            content = f"merek;url;target\nSimulasi;{URL};50\n"
            path.write_text(content + f"Simulasi;{URL}-b;50\n", encoding="utf-8-sig")
            self.assertEqual(len(load_products(path)), 2)
            for extra in (f"Simulasi;{URL}?foo;50", f"Simulasi;{URL}-b;10", f"Tes;{URL}-c;0"):
                path.write_text(content + extra, encoding="utf-8")
                with self.assertRaises(ValueError):
                    load_products(path)


class ParserTests(unittest.TestCase):
    def test_demo(self):
        rows = parse(DEMO)
        self.assertEqual(metadata(DEMO), ("Gel SPF Contoh", "Toko Simulasi"))
        self.assertEqual([r["rating"] for r in rows], ["5", "2", "4", ""])
        self.assertEqual(rows[0]["ulasan"], "Ringan, ga lengket 😊")
        self.assertEqual(rows[1]["ulasan"], "Susah diratain.\nAda whitecast.")
        self.assertEqual(rows[2]["tanggal_tampil"], "kemarin")
        self.assertIn("rating kosong", rows[3]["catatan"])

    def test_reply_and_hidden_content(self):
        html = """<article data-rating="3">
            <span data-testid="lblItemUlasan">OK<button>Selengkapnya</button></span>
            <div data-testid="SellerReply"><span itemprop="reviewBody">Balasan</span></div>
            <span hidden itemprop="reviewBody">Arsip</span>
        </article>"""
        rows = parse(html)
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["ulasan"], rows[0]["rating"]), ("OK", "3"))

    def test_manual_selector(self):
        rows = parse('<article><p data-skrip-contoh="ya">oke</p></article>')
        self.assertEqual(rows[0]["ulasan"], "oke")
        self.assertEqual(parse(""), [])


class LocalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_resume_and_limit(self):
        with database(self.folder) as db:
            self.assertEqual(save_page(db, JOB, parse(DEMO), 1, 2, Counter()), 2)
        with database(self.folder) as db:
            self.assertEqual(save_page(db, JOB, parse(DEMO), 1, 8, Counter()), 2)
            self.assertEqual(save_page(db, JOB, parse(DEMO), 1, 8, Counter()), 0)
            self.assertEqual(len(list(records(db))), 4)

    def test_repeated_text(self):
        rows = parse('<article><span itemprop="reviewBody">ok</span></article>')
        with database(self.folder) as db:
            for expected in (2, 0):
                seen = Counter()
                self.assertEqual(sum(save_page(db, JOB, rows, i, 10, seen) for i in (1, 2)), expected)
            self.assertEqual(summarize(list(records(db)))[-1]["teks_berulang"], 1)

    def test_rollback(self):
        with database(self.folder) as db:
            with self.assertRaises(KeyError):
                save_page(db, JOB, [parse(DEMO)[0], {}], 1, 5, Counter())
            self.assertEqual(list(records(db)), [])

    def test_export(self):
        rows = parse(DEMO)
        rows[0]["ulasan"] = "=1+2"
        with database(self.folder) as db:
            save_page(db, JOB, rows, 1, 5, Counter())
            export(db, self.folder)
        raw = (self.folder / "mentah.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual(json.loads(raw[0])["ulasan"], "=1+2")
        sheet = read_csv(self.folder / "anotasi_kosong.csv")
        self.assertEqual(list(sheet[0]), ["id", "ulasan", "label", "alasan"])
        self.assertEqual(sheet[0]["ulasan"], "'=1+2")
        self.assertEqual(read_csv(self.folder / "ringkasan.csv")[-1]["maks_10_kata"], "3")

    def test_collect_append_and_resume(self):
        first = parse(DEMO)
        appended = first + parse('<article data-review-id="5"><p itemprop="reviewBody">Pas</p></article>')
        with database(self.folder) as db, patch.object(browser, "prepare", return_value=JOB), \
                patch.object(browser, "advance", return_value=True), \
                patch.object(browser, "preview_rows", side_effect=[(first, ""), (appended, "")]) as fetch:
            browser.collect(None, JOB, db, True, 10)
            browser.collect(None, JOB, db, True, 10)
            self.assertEqual(fetch.call_count, 2)
            saved = list(records(db))
            self.assertEqual(len(saved), 5)
            self.assertEqual(saved[-1]["ulasan"], "Pas")

    def test_cli_offline(self):
        previous = Path.cwd()
        self.addCleanup(os.chdir, previous)
        os.chdir(self.folder)
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(main(["init"]), 0)
            self.assertEqual(main(["init"]), 1)
            self.assertEqual(main(["validate"]), 1)
            self.assertEqual(main(["demo"]), 0)
            self.assertEqual(main(["demo"]), 0)
            self.assertEqual(main(["export", "--out", "data/demo"]), 0)
            self.assertFalse(Path("data/live").exists())
            self.assertEqual(len(read_csv(Path("data/demo/ulasan.csv"))), 4)

    def test_sample_isolated(self):
        with patch.object(
            browser, "scrape", return_value=True
        ) as scrape:
            previous = Path.cwd()
            self.addCleanup(os.chdir, previous)
            os.chdir(self.folder)
            self.assertEqual(main(["scrape", "--url", URL, "--brand", "Demo", "--sample"]), 1)
            self.assertEqual(scrape.call_args.args[0][0].target, 5)
            self.assertTrue(Path("data/sample/progres.sqlite").exists())
            self.assertFalse(Path("data/live").exists())

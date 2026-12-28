"""One background worker owns Playwright. The GUI never shares browser handles."""

from collections import Counter
from pathlib import Path
from threading import Condition, Thread

from playwright.sync_api import Error, sync_playwright

from . import browser
from .config import ASSETS, Product, canonical
from .export import export
from .parser import CSS, metadata, parse
from .storage import database, records, save_page


def read_rows(folder: Path):
    with database(folder) as db:
        return list(records(db))


class Stopped(Exception):
    pass


class Collector:
    def __init__(self, root=Path("data")):
        self.root = root
        self.guard = Condition()
        self.command = None
        self.worker = None
        self.state = dict(phase="idle", message="Siap", busy=False, version=0, preview=[],
                          page=0, count=0, target=0, url="", demo=False, added=0, waiting=False)

    def folder(self, demo):
        return self.root / ("demo" if demo else "gui")

    def status(self):
        with self.guard:
            return self.state.copy()

    def update(self, **fields):
        with self.guard:
            self.state.update(fields)
            self.state["version"] += 1

    def start(self, payload):
        demo = payload.get("demo") is True
        url = "https://example.invalid/demo" if demo else canonical(str(payload.get("url", "")))
        target = 4 if demo else int(payload.get("target", 100))
        brand = "SIMULASI" if demo else str(payload.get("brand", "")).strip()
        if not 0 <= target <= 100000 or len(brand) > 100 or len(url) > 2048:
            raise ValueError("Periksa target, merek dan URL.")
        with self.guard:
            if self.state["busy"]:
                raise ValueError("Pengambilan sebelumnya masih aktif.")
            self.command = None
            self.update(phase="running", busy=True, message="Membuka produk…", page=0, count=0,
                        url=url, target=target, added=0, demo=demo, preview=[], waiting=False)
            self.worker = Thread(target=self._run, daemon=True, args=(
                Product(brand, url, target), demo, payload.get("manual") is True,
            ))
            self.worker.start()

    def signal(self, command):
        with self.guard:
            if not self.state["busy"]:
                raise ValueError("Tidak ada proses aktif.")
            if command == "stop":
                self.update(phase="stopping", message="Menyelesaikan halaman aktif…", waiting=False)
            elif command not in ("continue", "pick", "retry") or not self.state["waiting"]:
                raise ValueError("Tindakan tidak tersedia sekarang.")
            self.command = command
            self.guard.notify_all()

    def stopped(self):
        with self.guard:
            return self.command == "stop"

    def checkpoint(self):
        if self.stopped():
            raise Stopped()

    def prompt(self, message, rows=()):
        with self.guard:
            self.checkpoint()
            self.update(phase="waiting", message=message, waiting=True, preview=rows[:3])
            self.guard.wait_for(lambda: self.command is not None)
            self.checkpoint()
            answer, self.command = self.command, None
            self.update(phase="running", message="Membaca ulasan…", waiting=False, preview=[])
            return answer

    def _run(self, job, demo, manual):
        folder = self.folder(demo)
        phase = "done"
        try:
            with database(folder) as db:
                try:
                    if demo:
                        message = self._simulate(job, db)
                    else:
                        message = self._live(job, db, manual)
                finally:
                    export(db, folder)
        except Stopped:
            phase, message = "stopped", "Proses dihentikan. Halaman yang sudah tersimpan tetap tersedia."
        except PermissionError:
            phase, message = "error", "Tutup file hasil di Excel dan coba lagi. Progres tersimpan di SQLite."
        except Error as exc:
            phase, message = "error", "Browser berhenti atau halaman gagal dimuat. " + str(exc).splitlines()[0][:160]
        except Exception as exc:
            phase, message = "error", str(exc)[:300] or type(exc).__name__
        self.update(phase=phase, busy=False, message=message, waiting=False, preview=[])

    def _simulate(self, job, db):
        markup = (ASSETS / "demo.html").read_text(encoding="utf-8")
        item = Product(job.brand, job.url, 4, *metadata(markup))
        added = save_page(db, item, parse(markup), 1, 4, Counter())
        self.update(count=len(list(records(db))), added=added, page=1)
        return "Simulasi selesai. Empat ulasan fiktif tersimpan terpisah."

    def _live(self, job, db, manual):
        existing = [r for r in records(db) if r["url_produk"] == job.url]
        count = len(existing)
        if existing:
            brand = existing[0]["merek"]
            if job.brand and brand and job.brand.casefold() != brand.casefold():
                raise ValueError(f"Produk ini sebelumnya disimpan dengan merek {brand}.")
            job = Product(brand or job.brand, job.url, job.target)
        self.update(count=count)
        if job.target and count >= job.target:
            return "Target URL ini sudah tercapai. Naikkan target untuk menambah data."
        self.checkpoint()
        with sync_playwright() as pw:
            instance = browser.launch(pw)
            try:
                page = instance.new_page(locale="id-ID", timezone_id="Asia/Jakarta",
                                         viewport={"width": 1280, "height": 800})
                product = browser.prepare(page, job, True, assisted=manual)
                self.checkpoint()
                self.update(message=f"Membaca {product.name[:95]}…")
                return self._pages(page, product, db, count, manual)
            finally:
                if instance.is_connected():
                    instance.close()

    def _pages(self, page, job, db, count, manual):
        selector, previous = CSS, ()
        seen, occurrences = set(), Counter()
        before, number = count, 0
        review = manual
        while True:
            self.checkpoint()
            rows, _ = browser.preview_rows(page, job, selector, False)
            if review or not rows:
                message = ("Periksa contoh. Untuk mengubah urutan, atur di jendela Tokopedia lalu baca ulang."
                           if rows else "Buka semua ulasan di jendela Tokopedia, lalu pilih Baca ulang atau Pilih teks.")
                choice = self.prompt(message, rows)
                if choice == "pick":
                    self.update(message="Klik satu teks ulasan di jendela Tokopedia dalam 45 detik.")
                    selector = page.evaluate(browser.SCRIPTS["pick"]) or CSS
                if choice != "continue" or not rows:
                    review = True
                    continue
            self.checkpoint()
            signature = browser.signature(rows)
            if signature in seen:
                return "Halaman berulang. Proses berhenti untuk menghindari duplikasi."
            seen.add(signature)
            number += 1
            offset = len(previous) if signature[:len(previous)] == previous else 0
            limit = job.target - count if job.target else len(rows)
            count += save_page(db, job, rows[offset:], number, limit, occurrences, offset)
            previous = signature
            self.update(count=count, page=number, added=count - before,
                        message=f"Laman {number} tersimpan. Memeriksa laman berikutnya…")
            if job.target and count >= job.target:
                return f"Target tercapai. {count} ulasan tersimpan untuk produk ini."
            self.checkpoint()
            review = False
            if browser.advance(page, job.url, selector, signature, self.stopped):
                continue
            self.checkpoint()
            if not manual:
                return "Tidak ada halaman baru yang terdeteksi. Gunakan mode manual jika masih ada ulasan."
            choice = self.prompt("Pindah halaman secara manual lalu baca ulang, atau tekan Hentikan untuk selesai.")
            if choice == "pick":
                self.update(message="Klik satu teks ulasan di jendela Tokopedia dalam 45 detik.")
                selector = page.evaluate(browser.SCRIPTS["pick"]) or CSS
            review = True

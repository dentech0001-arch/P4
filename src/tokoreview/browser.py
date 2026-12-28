"""Visible Playwright session. No credentials, private endpoints or saved profiles."""

import re
from collections import Counter
from dataclasses import replace
from urllib.parse import unquote

from playwright.sync_api import Error, Page, sync_playwright

from .config import ASSETS, Product, canonical
from .parser import CSS, metadata, parse
from .storage import counts, save_page

SCRIPTS = {p.stem: p.read_text(encoding="utf-8") for p in ASSETS.glob("*.js")}
BLOCKED = """() => [document.title, ...[...document.querySelectorAll('h1,h2,[role=alert]')]
  .map(t => t.innerText)].some(t =>
  /captcha|access denied|akses ditolak|verifikasi keamanan|terlalu banyak permintaan|verify you are human/i.test(t))
"""


class AccessRestricted(RuntimeError):
    """Stop the whole run when the site restricts access."""


def check(page: Page, url: str):
    if page.evaluate(BLOCKED):
        raise AccessRestricted("Akses dibatasi. Pengumpulan dihentikan.")
    if canonical(page.url) != url:
        raise ValueError("URL berubah. Salin alamat akhir halaman produk dari browser.")


def navigate(page: Page, url: str):
    response = page.goto(url, wait_until="domcontentloaded", timeout=60_000)
    if response and response.status in (401, 403, 429):
        raise AccessRestricted(f"HTTP {response.status}. Pengumpulan dihentikan.")
    if response and response.status >= 400:
        raise ValueError(f"Halaman memberi status HTTP {response.status}.")
    page.wait_for_timeout(2500)
    check(page, canonical(url))


def snapshot(page: Page, selector: str = CSS):
    return parse(page.evaluate(SCRIPTS["snap"], selector))


def signature(rows):
    return tuple((r["ref"], r["ulasan"], r["rating"], r["tanggal_tampil"]) for r in rows)


def advance(page: Page, url: str, selector: str, previous: tuple, cancelled=lambda: False):
    page.wait_for_timeout(3000)
    check(page, url)
    if cancelled() or not page.evaluate(SCRIPTS["next"], selector):
        return False
    stable = None
    for _ in range(20):
        if cancelled():
            return False
        page.wait_for_timeout(650)
        try:
            check(page, url)
            sample = signature(snapshot(page, selector))
        except Error:
            if page.is_closed():
                raise
            continue
        if sample and sample != previous and sample == stable:
            return True
        stable = sample
    return False


def prepare(page: Page, job: Product, auto: bool, assisted=False) -> Product | None:
    navigate(page, job.url)
    title, store = metadata(page.content())
    if auto and not assisted:
        anchor = page.locator('#review-feed, [data-testid="pdpReview"], [href$="/review"]').first
        if anchor.is_visible():
            anchor.scroll_into_view_if_needed(timeout=4000)
            page.wait_for_timeout(750)
        button = page.get_by_text(re.compile(r"^lihat semua ulasan(?:\s*\([\d.,]+\))?$", re.I)).first
        if button.is_visible():
            button.click(timeout=5000)
            page.wait_for_timeout(2000)
            check(page, job.url)
        elif not page.locator("#review-feed").count():
            for link in page.locator('a[href$="/review"]').all():
                href = link.get_attribute("href")
                if href in (job.url + "/review", "/" + "/".join(job.url.split("/")[-2:]) + "/review"):
                    navigate(page, job.url + "/review")
                    break
        if not snapshot(page) and not page.url.split("?")[0].rstrip("/").endswith("/review"):
            navigate(page, job.url + "/review")
    elif not auto:
        print("Buka Ulasan → Lihat Semua di browser. Pilih urutan dan filter, lalu kembali ke sini.")
        choice = input("Enter jika siap, r buka /review, l lewati: ").strip().lower()
        if choice == "l":
            return None
        if choice == "r":
            navigate(page, job.url + "/review")
            input("Atur tampilan ulasan, lalu tekan Enter.")
    check(page, job.url)
    review_title, review_store = metadata(page.content())
    name = job.name or title or review_title or unquote(job.url.split("/")[-1])
    shop = job.shop or store or review_store or unquote(job.url.split("/")[-2])
    print(f"Produk: {name}\nToko: {shop}")
    if not auto:
        name = input("Koreksi nama produk (Enter jika benar): ").strip() or name
        shop = input("Koreksi nama toko (Enter jika benar): ").strip() or shop
    return replace(job, name=name, shop=shop)


def preview_rows(page: Page, job: Product, selector: str, confirm: bool):
    while True:
        check(page, job.url)
        page.evaluate(SCRIPTS["expand"], selector)
        page.wait_for_timeout(550)
        rows = snapshot(page, selector)
        if not confirm:
            return rows, selector
        print(f"Terdeteksi {len(rows)} teks.")
        for row in rows[:3]:
            print(f"  {row['rating'] or '?'}★ | {row['tanggal_tampil'] or '?'} | {row['ulasan'][:125]}")
        choice = input("Enter simpan, k klik contoh, u ulangi, l lewati: ").strip().lower()
        if not choice:
            return rows, selector
        if choice == "l":
            return [], selector
        if choice == "k":
            print("Klik tepat pada satu teks ulasan di browser dalam 45 detik.")
            picked = page.evaluate(SCRIPTS["pick"])
            if not picked:
                print("Kartu tidak dikenali. Coba buka tampilan semua ulasan.")
            selector = picked or CSS


def collect(page: Page, job: Product, db, auto: bool, max_pages: int):
    current = counts(db)[job.brand.casefold()]
    if current >= job.target:
        print(f"{job.brand} sudah memenuhi target.")
        return
    print(f"\n{job.brand} • {current}/{job.target} • {job.url}")
    product = prepare(page, job, auto)
    if product is None:
        return
    selector = CSS
    seen, occurrences = set(), Counter()
    previous = ()
    confirm = not auto
    for number in range(1, max_pages + 1):
        rows, selector = preview_rows(page, product, selector, confirm)
        if not rows:
            print("Tidak ada teks terpilih. Coba mode interaktif untuk memeriksa halaman.")
            return
        sig = signature(rows)
        if sig in seen:
            print("Halaman berulang. Berhenti untuk produk ini.")
            return
        seen.add(sig)
        # A 'load more' control may append new items below all previous rows.
        offset = len(previous) if sig[:len(previous)] == previous else 0
        added = save_page(db, product, rows[offset:], number, job.target - current, occurrences, offset)
        current += added
        previous = sig
        print(f"{job.brand} • laman {number} • +{added} • {current}/{job.target}", flush=True)
        if current >= job.target or number == max_pages:
            return
        confirm = False
        if advance(page, job.url, selector, sig):
            continue
        if auto:
            print("Tidak ada laman baru. Periksa sisa target di mode interaktif.")
            return
        print("Jika masih ada ulasan, buka laman berikutnya atau gulir daftar secara manual.")
        if input("Ketik j jika teks baru tampil, Enter untuk selesai: ").strip().lower() != "j":
            return
        confirm = True


def launch(pw):
    for channel in (None, "chrome", "msedge"):
        try:
            return pw.chromium.launch(headless=False, channel=channel)
        except Error:
            continue
    raise RuntimeError("Browser tidak terbuka. Jalankan python -m playwright install chromium di desktop.")


def scrape(jobs: list[Product], db, auto: bool, max_pages: int) -> bool:
    failed = False
    with sync_playwright() as pw:
        browser = launch(pw)
        try:
            ctx = browser.new_context(
                locale="id-ID", timezone_id="Asia/Jakarta", viewport={"width": 1360, "height": 850}
            )
            for job in jobs:
                if not browser.is_connected():
                    return False
                page = ctx.new_page()
                try:
                    collect(page, job, db, auto, max_pages)
                except (ValueError, Error) as exc:
                    failed = True
                    print(f"{job.brand} dijeda • {str(exc)[:260]}")
                finally:
                    if browser.is_connected() and not page.is_closed():
                        page.close()
        finally:
            if browser.is_connected():
                browser.close()
    return not failed

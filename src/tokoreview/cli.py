"""Command-line entry point. All relative paths resolve from the working directory."""

import argparse
import csv
import sqlite3
import sys
from collections import Counter
from dataclasses import replace
from pathlib import Path

from playwright.sync_api import Error

from .config import ASSETS, DEFAULT_CONFIG, Product, canonical, create_config, load_products
from .export import export
from .parser import metadata, parse
from .storage import counts, database, save_page


def positive(value):
    n = int(value)
    if n < 1:
        raise argparse.ArgumentTypeError("Nilai minimal 1.")
    return n


def parser():
    app = argparse.ArgumentParser(prog="tokoreview", description="Pengumpulan ulasan sunscreen Tokopedia")
    commands = app.add_subparsers(dest="cmd", required=True)
    gui = commands.add_parser("gui", help="Buka dashboard P4 di browser lokal")
    gui.add_argument("--port", type=int, default=0)
    gui.add_argument("--no-open", action="store_true")
    parsers = {}
    for command, help_text in [
        ("init", "Buat template konfigurasi lokal"),
        ("validate", "Periksa URL dan target tanpa membuka browser"),
        ("scrape", "Kumpulkan ulasan dan ekspor hasil"),
    ]:
        parsers[command] = commands.add_parser(command, help=help_text)
        parsers[command].add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    sub = parsers["scrape"]
    sub.add_argument("--url", help="Satu link produk lengkap, gunakan bersama --brand")
    sub.add_argument("--brand", help="Merek untuk satu URL")
    sub.add_argument("--target", type=positive, help="Target kumulatif khusus mode satu URL (default 100)")
    sub.add_argument("--sample", action="store_true", help="Satu produk, maksimal 5 baris total per merek di data/sample")
    sub.add_argument("--auto", action="store_true", help="Tanpa konfirmasi, gunakan setelah pengujian")
    sub.add_argument("--max-pages", type=positive, default=50)
    sub.add_argument("--out", type=Path, default=Path("data/live"), help="Folder hasil utama")
    commands.add_parser("demo", help="Uji offline dengan data fiktif di data/demo")
    exp = commands.add_parser("export", help="Ekspor ulang SQLite tanpa browser")
    exp.add_argument("--out", type=Path, default=Path("data/live"))
    return app


def plan(args):
    if args.cmd == "scrape" and (args.url or args.brand or args.target is not None):
        if not args.url or not (args.brand or "").strip():
            raise ValueError("Sertakan --url dan --brand bersama.")
        if args.config != DEFAULT_CONFIG:
            raise ValueError("Pilih --config atau --url.")
        return [Product(args.brand.strip(), canonical(args.url), args.target or 100)]
    return load_products(args.config)


def demo():
    folder = Path("data/demo")
    raw = (ASSETS / "demo.html").read_text(encoding="utf-8")
    job = Product("SIMULASI", "https://example.invalid/demo", 4, *metadata(raw))
    with database(folder) as db:
        save_page(db, job, parse(raw), 1, 4, Counter())
        print("Data demonstrasi fiktif. Jangan gunakan sebagai data penelitian.")
        export(db, folder)


def run(args):
    if args.cmd == "gui":
        from .server import serve

        return serve(args.port, not args.no_open)
    if args.cmd == "init":
        create_config(args.config)
        print(f"Isi kolom url di {args.config}.")
        return 0
    if args.cmd == "demo":
        demo()
        return 0
    if args.cmd == "export":
        if not (args.out / "progres.sqlite").is_file():
            raise ValueError(f"Tidak ada progres di {args.out}.")
        with database(args.out) as db:
            return 0 if export(db, args.out) else 1

    jobs = plan(args)
    if args.cmd == "validate":
        targets = {j.brand: j.target for j in jobs}
        for brand, target in targets.items():
            print(f"{brand}: {target} ulasan")
        print(f"{len(jobs)} produk • target total {sum(targets.values())}")
        return 0

    from .browser import scrape

    if args.sample:
        if args.out != Path("data/live"):
            raise ValueError("--sample selalu disimpan di data/sample. Lepas --out.")
        jobs = [replace(jobs[0], target=min(5, jobs[0].target))]
        args.out = Path("data/sample")
    elif args.out.resolve() in {Path("data/demo").resolve(), Path("data/sample").resolve()}:
        raise ValueError("Gunakan folder terpisah dari demo dan sample.")
    with database(args.out) as db:
        try:
            before = counts(db)
            pending = [j for j in jobs if before[j.brand.casefold()] < j.target]
            ok = not pending or scrape(pending, db, args.auto, args.max_pages)
        finally:
            export(db, args.out)
        actual = counts(db)
        for brand, target in {j.brand: j.target for j in jobs}.items():
            missing = target - actual[brand.casefold()]
            if missing > 0:
                print(f"{brand} masih kurang {missing} ulasan.")
                ok = False
        return 0 if ok else 1


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return run(args)
    except KeyboardInterrupt:
        print("\nDihentikan. Progres laman yang sudah disimpan tetap tersedia.", file=sys.stderr)
        return 130
    except FileExistsError as exc:
        print(f"File sudah ada, tidak ditimpa: {exc.filename}", file=sys.stderr)
    except (OSError, ValueError, RuntimeError, sqlite3.Error, csv.Error, Error, EOFError) as exc:
        print(f"Gagal • {exc}", file=sys.stderr)
    return 1

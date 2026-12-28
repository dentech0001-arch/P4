"""One SQLite transaction per page. Retain the original local database format."""

import json
import sqlite3
from collections import Counter
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import Product

WIB = timezone(timedelta(hours=7))


@contextmanager
def database(folder: Path):
    folder.mkdir(exist_ok=True, parents=True)
    with closing(sqlite3.connect(folder / "progres.sqlite")) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS data "
            "(id INTEGER PRIMARY KEY, identitas TEXT UNIQUE, isi TEXT NOT NULL)"
        )
        yield db


def records(db):
    for index, payload in db.execute("SELECT id, isi FROM data ORDER BY id"):
        yield {"id": f"U{index:06d}", **json.loads(payload)}


def counts(db):
    return Counter(row["merek"].casefold() for row in records(db))


def save_page(db, product: Product, rows: list[dict], page_no: int, limit: int,
              occurrences: Counter, offset: int = 0) -> int:
    stamp = datetime.now(WIB).isoformat(timespec="seconds")
    inserted = 0
    with db:
        for position, row in enumerate(rows, start=offset + 1):
            if inserted >= limit:
                break
            record = {k: row[k] for k in ("rating", "ulasan", "tanggal_tampil", "catatan")}
            record.update(
                merek=product.brand, nama_produk=product.name, toko=product.shop,
                url_produk=product.url, diambil_wib=stamp, urutan_laman=page_no, posisi=position,
            )
            if row["ref"]:
                key = (product.url, row["ref"])
            else:
                # Occurrence index preserves identical short reviews within one traversal.
                fingerprint = (product.url, row["ulasan"], row["rating"], row["tanggal_tampil"])
                occurrences[fingerprint] += 1
                key = (*fingerprint, occurrences[fingerprint])
                record["catatan"] = (record["catatan"] + " | tanpa ID situs").strip(" |")
            inserted += db.execute(
                "INSERT OR IGNORE INTO data (identitas, isi) VALUES (?, ?)",
                (json.dumps(key, ensure_ascii=False), json.dumps(record, ensure_ascii=False)),
            ).rowcount
    return inserted

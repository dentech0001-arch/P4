"""Export unmodified text to JSON Lines and safe spreadsheet views to CSV."""

import csv
import json
import statistics
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile

from .storage import records

COLUMNS = (
    "id", "merek", "nama_produk", "toko", "url_produk", "tanggal_tampil", "rating",
    "ulasan", "diambil_wib", "urutan_laman", "posisi", "catatan",
)


@contextmanager
def _atomic(path, encoding):
    with NamedTemporaryFile("w", encoding=encoding, newline="", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        try:
            yield stream
            stream.close()
            temp.replace(path)
        finally:
            stream.close()
            temp.unlink(missing_ok=True)


def _safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def _csv(path, columns, rows):
    with _atomic(path, "utf-8-sig") as stream:
        writer = csv.writer(stream, quoting=csv.QUOTE_ALL)
        writer.writerow(columns)
        for row in rows:
            writer.writerow(_safe(row.get(k, "")) for k in columns)


def summarize(rows: list[dict]) -> list[dict]:
    if not rows:
        return []
    result = []
    for brand in [*sorted({r["merek"] for r in rows}), None]:
        group = [r for r in rows if brand is None or r["merek"] == brand]
        lengths = [len(r["ulasan"].split()) for r in group]
        ratings = Counter(r["rating"] for r in group)
        short = sum(n <= 10 for n in lengths)
        result.append({
            "merek": brand or "TOTAL", "jumlah": len(group),
            "rata_rata_kata": round(statistics.mean(lengths), 2),
            "median_kata": statistics.median(lengths),
            "maks_5_kata": sum(n <= 5 for n in lengths), "maks_10_kata": short,
            "persen_maks_10": round(100 * short / len(group), 2),
            "teks_berulang": len(group) - len({r["ulasan"] for r in group}),
            **{f"bintang_{i}": ratings[str(i)] for i in range(1, 6)},
            "tanpa_rating": ratings[""], "tanpa_tanggal": sum(not r["tanggal_tampil"] for r in group),
        })
    return result


def export(db, folder: Path) -> int:
    rows = list(records(db))
    if not rows:
        print("Belum ada ulasan tersimpan.")
        return 0
    folder.mkdir(parents=True, exist_ok=True)
    with _atomic(folder / "mentah.jsonl", "utf-8") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    _csv(folder / "ulasan.csv", COLUMNS, rows)
    _csv(folder / "anotasi_kosong.csv", ("id", "ulasan", "label", "alasan"), rows)
    summary = summarize(rows)
    _csv(folder / "ringkasan.csv", list(summary[0]), summary)
    print(f"{len(rows)} ulasan • median {summary[-1]['median_kata']} kata • {folder}")
    return len(rows)

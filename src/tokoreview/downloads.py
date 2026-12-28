"""Prepare a filtered dataset, annotation template or spreadsheet in memory."""

import csv
import json
from io import BytesIO, StringIO

from .export import COLUMNS, _safe, summarize

LABELS = ("id", "ulasan", "label", "alasan")


def workbook(rows):
    from openpyxl import Workbook
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    book = Workbook()
    book.remove(book.active)
    summary = summarize(rows)
    for title, columns, data in (("Ulasan", COLUMNS, rows), ("Anotasi", LABELS, rows),
                                 ("Ringkasan", list(summary[0]), summary)):
        sheet = book.create_sheet(title)
        sheet.append(list(columns))
        sheet.freeze_panes = "B2"
        sheet.sheet_view.showGridLines = False
        for i, cell in enumerate(sheet[1], 1):
            cell.font = Font(name="Calibri", bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="13554D")
            sheet.column_dimensions[get_column_letter(i)].width = {
                "ulasan": 70, "nama_produk": 36, "id": 13, "rating": 10,
                "catatan": 32, "url_produk": 40, "diambil_wib": 30,
            }.get(cell.value, max(19, len(cell.value) + 4))
        for index, row in enumerate(data, 2):
            for col, key in enumerate(columns, 1):
                value = row.get(key, "")
                if key == "rating" and value:
                    value = int(value)
                if isinstance(value, str):
                    value = ILLEGAL_CHARACTERS_RE.sub("", value)
                cell = sheet.cell(index, col, value)
                if isinstance(value, str):
                    cell.data_type = "s"
                cell.alignment = Alignment(vertical="top", wrap_text=key in ("ulasan", "catatan", "nama_produk"))
            sheet.row_dimensions[index].height = 46 if title != "Ringkasan" else 20
        sheet.auto_filter.ref = sheet.dimensions
    output = BytesIO()
    book.save(output)
    return output.getvalue()


def download(rows, kind):
    if not rows:
        raise ValueError("Hasil filter kosong.")
    if kind == "xlsx":
        return workbook(rows), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if kind == "jsonl":
        return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode(), "application/x-ndjson"
    if kind not in ("csv", "labels"):
        raise ValueError("Format tidak dikenal.")
    columns = LABELS if kind == "labels" else COLUMNS
    buffer = StringIO(newline="")
    writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
    writer.writerow(columns)
    for row in rows:
        writer.writerow(_safe(row.get(key, "")) for key in columns)
    return buffer.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8"

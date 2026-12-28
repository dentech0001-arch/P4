"""Read the local sampling plan and normalize public product links."""

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote, urlsplit

ASSETS = Path(__file__).with_name("assets")
DEFAULT_CONFIG = Path("config/products.csv")
HOSTS = {"tokopedia.com", "www.tokopedia.com", "m.tokopedia.com"}
NON_PRODUCTS = {"p", "search", "help", "cart", "login", "promo", "discovery", "user"}


@dataclass(frozen=True)
class Product:
    brand: str
    url: str
    target: int
    name: str = ""
    shop: str = ""


def canonical(link: str) -> str:
    parsed = urlsplit(link.strip())
    parts = parsed.path.strip("/").split("/")
    if len(parts) == 3 and parts[-1] == "review":
        parts.pop()
    if (
        parsed.scheme != "https"
        or parsed.netloc.lower() not in HOSTS
        or len(parts) != 2
        or unquote(parts[0]).lower() in NON_PRODUCTS
        or any(unquote(p) in ("", ".", "..") or re.search(r"[/\\\s?#]", unquote(p)) for p in parts)
    ):
        raise ValueError("Gunakan URL lengkap https://www.tokopedia.com/toko/produk")
    return "https://www.tokopedia.com/" + "/".join(parts)


def create_config(path: Path) -> None:
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("xb") as out:
        out.write((ASSETS / "products.example.csv").read_bytes())


def load_products(path: Path) -> list[Product]:
    jobs = []
    seen = set()
    targets = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        delimiter = ";" if ";" in stream.readline() else ","
        stream.seek(0)
        reader = csv.DictReader(stream, delimiter=delimiter)
        if not {"merek", "url", "target"}.issubset(reader.fieldnames or []):
            raise ValueError("Kolom wajib di CSV adalah merek, url, dan target.")
        for row in reader:
            line = f"{path} baris {reader.line_num}"
            if None in row:
                raise ValueError(f"{line} memiliki kolom berlebih. Periksa tanda kutip CSV.")
            fields = {k: (v or "").strip() for k, v in row.items()}
            if not fields["url"]:
                continue
            brand = fields["merek"]
            if not brand:
                raise ValueError(f"{line} membutuhkan merek.")
            try:
                url = canonical(fields["url"])
                target = int(fields["target"])
            except ValueError as error:
                raise ValueError(f"{line} • {error}") from error
            if target < 1:
                raise ValueError(f"{line} membutuhkan target positif.")
            if url in seen:
                raise ValueError(f"{line} berisi URL ganda.")
            if targets.setdefault(brand.casefold(), (brand, target)) != (brand, target):
                raise ValueError(f"{line} • gunakan ejaan merek dan target per merek yang sama.")
            seen.add(url)
            jobs.append(Product(brand, url, target, fields.get("nama_produk", ""), fields.get("toko", "")))
    if not jobs:
        raise ValueError(f"Isi minimal satu URL produk di {path}.")
    return jobs

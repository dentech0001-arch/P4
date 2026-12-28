"""Extract only review content and public product metadata."""

import re
from copy import deepcopy

from lxml import html

TEXT_IDS = (
    "lblItemUlasan", "reviewText", "reviewContent", "review-text",
    "review-content", "lblReviewContent", "txtReviewContent",
)
CSS = ", ".join(f'[data-testid="{key}"]' for key in TEXT_IDS) + ', [itemprop="reviewBody"]'
TEXT_XPATH = "//*[" + " or ".join(f'@data-testid="{key}"' for key in TEXT_IDS) + ' or @itemprop="reviewBody"]'
DATE = re.compile(
    r"(?:(?:sekitar )?\d+\s*(?:detik|menit|jam|hari|minggu|pekan|bulan|tahun|"
    r"seconds?|minutes?|hours?|days?|weeks?|months?|years?)\s*(?:yang lalu|lalu|ago)|"
    r"kemarin|hari ini|today|yesterday|baru saja|\d{1,2}[ /.-](?:[a-z]{3,10}|\d{1,2})"
    r"[ /.,-]+\d{2,4}|\d{4}-\d\d-\d\d)(?:[, ]+\d\d?[:.]\d\d.*)?",
    re.I,
)


def metadata(markup: str) -> tuple[str, str]:
    doc = html.fromstring(markup)

    def first(expr):
        for element in doc.xpath(expr):
            text = element if isinstance(element, str) else element.text_content()
            if text.strip():
                return text.strip()
        return ""

    product = (
        first('//*[@data-testid="lblPDPDetailProductName" or @data-testid="lblProductName"]')
        or first("//h1")
        or first('//meta[@property="og:title"]/@content')
    )
    shop = first(
        '//*[@data-testid="llbPDPFooterShopName" or @data-testid="lblPDPShopName"'
        ' or @data-testid="lnkShopName" or @data-testid="shopName"]'
    )
    return product, shop


def _text(node):
    clone = deepcopy(node)
    for element in clone.xpath('.//button|.//script|.//style|.//*[@aria-hidden="true"]|.//*[@hidden]'):
        if element.getparent() is not None:
            element.drop_tree()
    for line in clone.xpath(".//br"):
        line.tail = "\n" + (line.tail or "")
    return clone.text_content().strip()


def _card(node, nodes):
    card = node
    for parent in node.iterancestors():
        if parent.tag in ("html", "body", "main") or parent.get("id") == "review-feed":
            break
        if any(el != node and el in nodes and node not in el.iterancestors() for el in parent.iterdescendants()):
            break
        card = parent
        if parent.tag == "article" or parent.get("data-review-id") or parent.get("data-testid") in (
            "reviewCard", "divReviewItem", "review-item"
        ):
            break
    return card


def _rating(card):
    for tag in card.xpath('descendant-or-self::*[@data-rating or @itemprop="ratingValue" or @aria-label or @alt]'):
        value = tag.get("data-rating", "")
        if tag.get("itemprop") == "ratingValue":
            value = tag.get("content") or tag.text_content()
        if re.fullmatch("[1-5]", value.strip()):
            return value.strip()
        label = tag.get("aria-label") or tag.get("alt", "")
        if tag.get("data-testid") == "icnStarRating" or re.search(r"rating|bintang|star|dari 5|out of 5", label, re.I):
            match = re.search(r"(?<!\d)([1-5])(?!\d)", label)
            if match:
                return match[1]
    return ""


def _date(card, node):
    for element in card.xpath('.//time|.//*[@data-testid="lblDateUlasan" or @data-testid="reviewDate"]'):
        date = element.text_content().strip() or element.get("datetime", "")
        if date:
            return date
    for tag in card.xpath(".//*[self::span or self::p or self::div or self::small][not(*)]"):
        value = (tag.text or "").strip()
        if tag != node and node not in tag.iterancestors() and DATE.fullmatch(value):
            return value
    return ""


def parse(markup: str) -> list[dict]:
    doc = html.fromstring(markup or "<main></main>")
    candidates = doc.xpath('//*[@data-skrip-contoh="ya"]') or doc.xpath(TEXT_XPATH)
    nodes = [
        node for node in candidates
        if not node.xpath(
            'ancestor-or-self::*[@hidden or @aria-hidden="true" or '
            'contains(@data-testid,"SellerReply") or contains(@data-testid,"ReplyUlasan")]'
        )
    ]
    unique = set(nodes)
    rows = []
    for node in nodes:
        if any(parent in unique for parent in node.iterancestors()):
            continue
        body = _text(node)
        if not body:
            continue
        card = _card(node, unique)
        rating, date = _rating(card), _date(card, node)
        flags = []
        if not rating:
            flags.append("rating kosong")
        if not date:
            flags.append("tanggal kosong")
        if body.endswith(("...", "…")) or re.search("selengkapnya$", body, re.I):
            flags.append("cek teks terpotong")
        rows.append({
            "ulasan": body, "rating": rating, "tanggal_tampil": date,
            "ref": card.get("data-review-id") or node.get("data-review-id", ""),
            "catatan": " | ".join(flags),
        })
    return rows

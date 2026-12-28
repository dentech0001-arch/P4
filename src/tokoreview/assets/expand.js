sel => {
  const cards = new Set([...document.querySelectorAll(sel)].map(el =>
    el.closest('article,[data-review-id],[data-testid="reviewCard"]')).filter(Boolean));
  const pattern = /^(selengkapnya|baca selengkapnya|lihat selengkapnya|lihat lebih banyak|read more)$/i;
  for (const card of cards) {
    const controls = card.querySelectorAll('button,[role="button"],[data-testid*="ReadMore"]');
    const button = [...controls].find(x => x.getClientRects().length && pattern.test(x.innerText.trim()));
    if (button) button.click();
  }
}

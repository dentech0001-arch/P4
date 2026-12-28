sel => {
  const items = [...document.querySelectorAll(sel)].filter(el => el.getClientRects().length);
  const dialog = '[role="dialog"],[aria-modal="true"]';
  const node = items.find(el => el.closest(dialog)) || items[0];
  if (!node) return false;
  let scope = node.closest(dialog) || node.closest("#review-feed") || node.closest("section") || node.parentElement;

  function isNext(button) {
    if (!button.getClientRects().length) return false;
    const label = (button.getAttribute("aria-label") || button.title || button.innerText || "").trim();
    const named = /^(laman berikutnya|halaman (berikutnya|selanjutnya)|next page|next review|ulasan berikutnya|muat lebih banyak ulasan)(?:$|[ ,.:])/i;
    return named.test(label) || (/^(next|berikutnya|selanjutnya)$/i.test(label)
      && button.closest('nav,[class*="pagin" i],[data-testid*="pagin" i]'));
  }

  for (let level = 0; scope && level < 5; level++, scope = scope.parentElement) {
    const options = [...scope.querySelectorAll('button,a[role="button"],nav a')].filter(isNext);
    if (options.length > 1) return false;
    if (options.length === 1) {
      const button = options[0];
      if (button.matches(':disabled,[aria-disabled="true"],[disabled]')) return false;
      if (button.tagName === "A" && button.href && new URL(button.href, location.href).origin !== location.origin) {
        return false;
      }
      button.scrollIntoView({block: "center"});
      button.click();
      return true;
    }
    if (scope.matches('body,main,[role="dialog"],[aria-modal="true"]')) break;
  }
  return false;
}

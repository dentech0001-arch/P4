sel => {
  const visible = [...document.querySelectorAll(sel)].filter(n =>
    n.getClientRects().length && getComputedStyle(n).visibility !== "hidden" &&
    !n.closest('[hidden],[aria-hidden="true"],[data-testid*="SellerReply"],[data-testid*="ReplyUlasan"]')
  );
  const dialog = '[role="dialog"],[aria-modal="true"]';
  const feed = visible.find(n => n.closest(dialog))?.closest(dialog)
    || visible.find(n => n.closest("#review-feed"))?.closest("#review-feed");
  const items = visible.filter(n => (!feed || feed.contains(n)) &&
    !visible.some(other => other !== n && other.contains(n)));
  const fragments = items.map(node => {
    let card = node.closest('article,[data-review-id],[data-testid="reviewCard"],[data-testid="review-item"]');
    if (!card || items.some(other => other !== node && card.contains(other))) {
      card = node;
      for (let i = 0; i < 6; i++) {
        const parent = card.parentElement;
        if (!parent || parent === feed || parent.matches("main,body,html,section")
          || items.some(other => other !== node && parent.contains(other))) break;
        card = parent;
      }
    }
    // Mark only the selected node in each copy. The live DOM remains unchanged.
    const index = [...card.querySelectorAll("*")].indexOf(node);
    const clone = card.cloneNode(true);
    const target = node === card ? clone : clone.querySelectorAll("*")[index];
    target.setAttribute("data-skrip-contoh", "ya");
    clone.querySelectorAll("script,style,svg path").forEach(el => el.remove());
    return "<article>" + clone.outerHTML + "</article>";
  });
  return "<main>" + fragments.join("") + "</main>";
}

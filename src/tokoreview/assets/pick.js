() => new Promise(resolve => {
  function done(value) {
    clearTimeout(timer);
    document.removeEventListener("click", pick, true);
    resolve(value);
  }

  function pick(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
    let el = event.target;
    const card = el.closest('article,[data-review-id],[data-testid="reviewCard"],[data-testid="review-item"]');
    if (!card || el === card) return done("");

    let root = "article";
    if (card.tagName !== "ARTICLE") {
      root = card.hasAttribute("data-review-id")
        ? "[data-review-id]"
        : '[data-testid="' + CSS.escape(card.dataset.testid) + '"]';
    }
    if (el.dataset.testid) {
      return done(root + ' [data-testid="' + CSS.escape(el.dataset.testid) + '"]');
    }

    let path = "";
    while (el !== card) {
      const siblings = [...el.parentElement.children].filter(s => s.tagName === el.tagName);
      path = " > " + el.tagName + ":nth-of-type(" + (siblings.indexOf(el) + 1) + ")" + path;
      el = el.parentElement;
    }
    done(root + path);
  }

  const timer = setTimeout(() => done(""), 45000);
  document.addEventListener("click", pick, true);
})

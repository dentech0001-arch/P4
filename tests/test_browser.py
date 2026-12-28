"""Optional local Chromium test. No requests to Tokopedia."""

import os
import unittest

from playwright.sync_api import sync_playwright

from tokoreview.browser import SCRIPTS, snapshot
from tokoreview.config import ASSETS
from tokoreview.parser import CSS


@unittest.skipUnless(os.environ.get("TEST_BROWSER") == "1", "Set TEST_BROWSER=1 with Chromium installed")
class BrowserTests(unittest.TestCase):
    def test_dom_and_next(self):
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                page.route("**/*", lambda route: route.abort())
                page.set_content((ASSETS / "demo.html").read_text(encoding="utf-8"))
                page.evaluate("""() => {
                  const feed = document.getElementById("review-feed");
                  const next = document.createElement("button");
                  next.setAttribute("aria-label","Laman berikutnya");
                  next.textContent = ">";
                  next.onclick = () => {
                    feed.innerHTML = '<article><p itemprop="reviewBody">Baru</p></article>';
                  };
                  feed.appendChild(next);
                }""")
                page.evaluate(SCRIPTS["expand"], CSS)
                rows = snapshot(page)
                self.assertEqual(len(rows), 4)
                self.assertEqual(rows[0]["ref"], "demo-1")
                self.assertTrue(page.evaluate(SCRIPTS["next"], CSS))
                self.assertEqual(snapshot(page)[0]["ulasan"], "Baru")
                self.assertFalse(page.evaluate(SCRIPTS["next"], CSS))
            finally:
                browser.close()

    def test_local_dashboard_demo(self):
        import tempfile
        import threading
        from pathlib import Path

        from playwright.sync_api import expect
        from tokoreview.server import Dashboard

        with tempfile.TemporaryDirectory() as tmp, Dashboard(root=Path(tmp)) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with sync_playwright() as pw:
                    browser = pw.chromium.launch(headless=True)
                    page = browser.new_page(viewport={"width": 1366, "height": 768})
                    page.goto("http://" + server.host)
                    page.get_by_text("Coba demo", exact=True).click()
                    expect(page.locator("#total")).to_have_text("4", timeout=10000)
                    page.locator("#query").fill("lengket")
                    expect(page.locator("#total")).to_have_text("1")
                    with page.expect_download() as file:
                        page.locator("#download").click()
                    self.assertEqual(file.value.suggested_filename, "demo-ulasan.xlsx")
                    page.get_by_text("Kembali ke data asli", exact=True).click()
                    expect(page.locator("#total")).to_have_text("0")
                    page.set_viewport_size({"width": 390, "height": 840})
                    self.assertTrue(page.evaluate("document.body.scrollWidth <= window.innerWidth"))
                    browser.close()
            finally:
                server.shutdown()

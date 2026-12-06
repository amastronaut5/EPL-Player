"""Exercise the same browser flows a reviewer will use."""
import os
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    server = subprocess.Popen([
        sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(port),
    ], cwd=ROOT, env=os.environ | {"OPENBLAS_NUM_THREADS": "1"})
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(65):
            try:
                with urlopen(base + "/healthz", timeout=1):
                    break
            except OSError:
                if server.poll() is not None:
                    raise RuntimeError("Application exited during startup")
                time.sleep(.2)
        else:
            raise RuntimeError("Application did not become ready")
        with sync_playwright() as playwright:
            executable = os.environ.get("TOUCHLINE_BROWSER")
            options = {"executable_path": executable} if executable else {}
            browser = playwright.chromium.launch(**options)
            page = browser.new_page(viewport={"width": 1440, "height": 1040})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base)
            estimate = page.locator("#estimate-display strong")
            expect(estimate).to_contain_text("€")
            original = estimate.inner_text()
            expect(page.locator(".driver")).to_have_count(8)
            expect(page.locator(".peer-item")).to_have_count(4)
            if os.environ.get("TOUCHLINE_SCREENSHOT"):
                page.screenshot(path=os.environ["TOUCHLINE_SCREENSHOT"], full_page=True)
            page.get_by_label("Age", exact=True).fill("49")
            expect(page.locator("#stale-warning")).to_be_visible()
            page.get_by_role("button", name="Run valuation").click()
            expect(page.locator("#range-warning")).to_contain_text("Age")
            expect(page.locator("#result-mode")).to_have_text("What-if scenario")
            page.get_by_role("button", name="Reset profile").click()
            expect(estimate).to_have_text(original)
            expect(page.locator("#range-warning")).to_be_hidden()

            page.get_by_role("link", name="Player database").click()
            page.get_by_role("button", name="Next", exact=True).click()
            expect(page.locator("#pagination")).to_contain_text("Page 2")
            for name in ["Harry Kane", "Alexis Sanchez"]:
                page.get_by_label("Search players or clubs").fill(name)
                page.get_by_role("button", name=f"Shortlist {name}").click()
            page.get_by_role("link", name="Compare").click()
            expect(page.locator(".compare-item")).to_have_count(2)
            page.reload()
            expect(page.locator(".compare-item")).to_have_count(2)
            page.get_by_role("button", name="Remove Alexis Sanchez").click()
            expect(page.locator(".compare-item")).to_have_count(1)
            page.get_by_role("button", name="Open valuation").click()
            expect(estimate).to_contain_text("€")
            page.get_by_role("link", name="Model lab", exact=True).click()
            expect(page.get_by_text("Cross-validation leaderboard")).to_be_visible()
            expect(page.locator("#scatter")).to_be_visible()
            assert page.locator("#scatter").evaluate(
                "(c) => c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some(x => x > 0)"
            ), "Holdout chart must render"
            page.set_viewport_size({"width": 390, "height": 844})
            page.get_by_role("link", name="Valuation desk").click()
            expect(estimate).to_contain_text("€")
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth"), "Mobile page overflows"
            if os.environ.get("TOUCHLINE_MOBILE_SCREENSHOT"):
                page.screenshot(path=os.environ["TOUCHLINE_MOBILE_SCREENSHOT"], full_page=True)
            if errors:
                raise AssertionError(errors)
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()

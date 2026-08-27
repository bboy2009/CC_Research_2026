"""Optional external browser driver for the built-in PrototypeDesignV4 QA runner.

The application itself contains the scenario engine. This script opens the real React
UI in Chrome, clicks the UI QA runner, waits for all 26 scenarios plus the secure-
storage capacity guard, captures a screenshot, and exits non-zero on failure.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run V4 UI QA through the browser")
    parser.add_argument("--url", default="http://127.0.0.1:5173")
    parser.add_argument("--headed", action="store_true")
    parser.add_argument("--output", default="artifacts/v4-ui-qa")
    return parser.parse_args()


def main() -> int:
    args = _parse_args()
    try:
        from playwright.sync_api import sync_playwright  # type: ignore[import-not-found]
    except ImportError:
        print(
            "Playwright is optional and is not installed in this virtual environment.\n"
            "Install it with: python -m pip install playwright\n"
            "The built-in browser QA runner can still be used manually from Simulation tools.",
            file=sys.stderr,
        )
        return 2

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        try:
            browser = playwright.chromium.launch(channel="chrome", headless=not args.headed)
        except Exception:
            browser = playwright.chromium.launch(headless=not args.headed)
        page = browser.new_page(viewport={"width": 1800, "height": 1100})
        page.goto(args.url, wait_until="networkidle", timeout=60_000)

        qa = page.get_by_test_id("v4-qa-runner")
        qa.locator("summary").click()
        page.get_by_test_id("qa-run-all").click()
        page.get_by_test_id("qa-result-SEC").wait_for(timeout=240_000)

        rows = page.locator(".v4-qa-result")
        failures: list[str] = []
        for index in range(rows.count()):
            row = rows.nth(index)
            text = " ".join(row.inner_text().split())
            print(text)
            if "is-fail" in (row.get_attribute("class") or ""):
                failures.append(text)

        page.screenshot(path=str(output / "final-state.png"), full_page=True)
        browser.close()

    if failures:
        print(f"V4 UI QA FAILED: {len(failures)} scenario(s).", file=sys.stderr)
        return 1

    print("V4 UI QA PASSED: scenarios 01-26 plus secure-storage capacity guard.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

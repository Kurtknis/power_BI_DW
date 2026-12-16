"""Capture the MSC dashboard with Playwright after Streamlit is running."""

from __future__ import annotations

import asyncio
import os
import shutil
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
BASE_URL = os.getenv("DASHBOARD_URL", "http://127.0.0.1:8501")
OUT_DIR = ROOT / "docs" / "screenshots"


async def capture(page, name: str, full_page: bool = False) -> None:
    path = OUT_DIR / f"{name}.png"
    await page.screenshot(path=str(path), full_page=full_page)
    print(f"Saved {path.relative_to(ROOT)}")


async def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    async with async_playwright() as playwright:
        browser_path = shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")
        launch_options = {"headless": True}
        if browser_path:
            launch_options["executable_path"] = browser_path
        browser = await playwright.chromium.launch(**launch_options)
        page = await browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
        errors: list[str] = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        response = await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60_000)
        if response is None or response.status >= 400:
            raise RuntimeError(f"Dashboard returned an unsuccessful response: {None if response is None else response.status}")
        await page.get_by_text("Shipment Intelligence", exact=True).wait_for(timeout=60_000)
        await page.wait_for_timeout(5000)
        if await page.get_by_text("Exception", exact=False).count():
            raise RuntimeError("Streamlit displayed an exception; screenshot capture stopped.")

        await capture(page, "D1_dashboard_full", full_page=True)
        await capture(page, "D2_overview")
        await page.get_by_text("Komposisi Muatan dan Status", exact=True).scroll_into_view_if_needed()
        await page.wait_for_timeout(800)
        await capture(page, "D3_composition_and_status")
        await page.get_by_text("Model Data", exact=True).click()
        await page.wait_for_timeout(600)
        await page.get_by_text("Koneksi dan Asumsi", exact=True).click()
        await page.wait_for_timeout(600)
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(400)
        await capture(page, "D4_model_and_connection", full_page=True)
        await browser.close()
        if errors:
            raise RuntimeError("Browser JavaScript errors: " + " | ".join(errors))
    print(f"Screenshots ready in {OUT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())

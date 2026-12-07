"""
Playwright headless screenshot untuk semua state dashboard Toko Maju.
Menyimpan ke docs/screenshots/ .

Prasyarat:
    pip install playwright
    playwright install chromium

Jalankan setelah dashboard berjalan:
    streamlit run dashboard/app.py &
    python scripts/capture_dashboard.py
"""

import asyncio
import sys
import time
from pathlib import Path

BASE_URL  = "http://localhost:8501"
OUT_DIR   = Path(__file__).parent.parent / "docs" / "screenshots"
WAIT_MS   = 3500   # ms tunggu setelah aksi sebelum screenshot

try:
    from playwright.async_api import async_playwright, TimeoutError as PWTimeout
except ImportError:
    print("Playwright belum ter-install.")
    print("Jalankan: pip install playwright && playwright install chromium")
    sys.exit(1)


async def wait_ready(page, ms: int = WAIT_MS) -> None:
    """Tunggu network idle + delay tambahan agar chart Plotly selesai render."""
    await page.wait_for_load_state("networkidle", timeout=30_000)
    await page.wait_for_timeout(ms)


async def capture(page, name: str) -> None:
    path = OUT_DIR / f"{name}.png"
    await page.screenshot(path=str(path), full_page=False)
    print(f"  Disimpan: {path.name}")


async def capture_full(page, name: str) -> None:
    path = OUT_DIR / f"{name}.png"
    await page.screenshot(path=str(path), full_page=True)
    print(f"  Disimpan: {path.name} (full page)")


async def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    async with async_playwright() as pw:
        # Gunakan Chrome sistem jika Playwright chromium belum di-install
        import shutil
        chrome_path = (
            shutil.which("google-chrome")
            or shutil.which("chromium-browser")
            or shutil.which("chromium")
        )
        launch_kwargs = {"headless": True}
        if chrome_path:
            launch_kwargs["executable_path"] = chrome_path
        browser = await pw.chromium.launch(**launch_kwargs)
        ctx = await browser.new_context(
            viewport={"width": 1400, "height": 900},
            device_scale_factor=1.5,
        )
        page = await ctx.new_page()

        # --- D1: Dashboard penuh (default, semua filter aktif) ---
        print("Membuka dashboard ...")
        await page.goto(BASE_URL, wait_until="domcontentloaded")
        await wait_ready(page, 5000)
        print("Mengambil screenshot ...")

        await capture_full(page, "D1_dashboard_full")

        # --- D2: KPI cards (crop viewport ke baris atas) ---
        await page.set_viewport_size({"width": 1400, "height": 320})
        await page.wait_for_timeout(500)
        await capture(page, "D2_kpi_cards")
        await page.set_viewport_size({"width": 1400, "height": 900})

        # --- D3: Grafik tren bulanan ---
        # Scroll ke seksi tren
        await page.evaluate("window.scrollTo(0, 350)")
        await page.wait_for_timeout(600)
        await capture(page, "D3_tren_bulanan")

        # --- D4: Bar kategori ---
        await page.evaluate("window.scrollTo(0, 350)")
        await page.wait_for_timeout(400)
        await capture(page, "D4_bar_kategori")

        # --- D5: Distribusi (donut, kota, heatmap) ---
        await page.evaluate("window.scrollTo(0, 750)")
        await page.wait_for_timeout(600)
        await capture(page, "D5_distribusi")

        # --- D6: Tabel top-10 produk ---
        await page.evaluate("window.scrollTo(0, 1200)")
        await page.wait_for_timeout(500)
        await capture(page, "D6_tabel_produk")

        # --- D7: Expander Insight Bisnis ---
        await page.evaluate("window.scrollTo(0, 1700)")
        await page.wait_for_timeout(500)
        await capture(page, "D7_insight_bisnis")

        # --- D8: Expander Model Data ---
        # Klik expander Model Data
        try:
            model_btn = page.get_by_text("Model Data — Star Schema")
            await model_btn.click()
            await page.wait_for_timeout(1000)
            await page.evaluate("window.scrollTo(0, 2200)")
            await page.wait_for_timeout(500)
            await capture(page, "D8_model_data")
        except Exception as e:
            print(f"  Model Data expander: {e} — lewati")

        # --- D9: Expander Koneksi ---
        try:
            conn_btn = page.get_by_text("Koneksi Database")
            await conn_btn.click()
            await page.wait_for_timeout(800)
            await page.evaluate("window.scrollTo(0, 999999)")
            await page.wait_for_timeout(400)
            await capture(page, "D9_koneksi")
        except Exception as e:
            print(f"  Koneksi expander: {e} — lewati")

        # --- D10: State saat slicer aktif (filter tahun = 2024 saja) ---
        # Kembali ke atas
        await page.evaluate("window.scrollTo(0, 0)")
        await page.goto(BASE_URL, wait_until="domcontentloaded")
        await wait_ready(page, 4000)

        # Cari semua multiselect di sidebar dan hapus 2023 dari tahun
        try:
            # Klik × pada chip "2023" di multiselect tahun
            chips = await page.locator(
                "section[data-testid='stSidebar'] span[data-baseweb='tag']"
            ).all()
            if chips:
                # Chip pertama biasanya tahun pertama
                close_btn = chips[0].locator("span[role='presentation']")
                await close_btn.click()
                await wait_ready(page, 3000)
        except Exception as e:
            print(f"  Slicer click: {e}")

        await capture_full(page, "D10_slicer_tahun_aktif")

        await browser.close()

    print(f"\nSelesai. {len(list(OUT_DIR.glob('*.png')))} screenshot tersimpan di {OUT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())

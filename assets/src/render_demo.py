"""Re-render assets/demo.gif from assets/src/demo.html (sample data only).

Needs: pip install playwright && playwright install chromium; ffmpeg on PATH.
Usage: python assets/src/render_demo.py
"""
import asyncio, pathlib, subprocess, tempfile

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "demo.gif"
FPS, SECONDS = 20, 3

async def shoot(frames_dir):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 960, "height": 540})
        await page.goto((HERE / "demo.html").as_uri())
        await page.wait_for_timeout(300)
        for i in range(FPS * SECONDS):
            await page.evaluate(f"render({i / FPS})")      # the page draws itself at time t (seconds)
            await page.screenshot(path=str(frames_dir / f"f{i:03d}.png"))
        await browser.close()

with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    asyncio.run(shoot(d))
    pal = d / "pal.png"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(d / "f%03d.png"),
                    "-vf", "palettegen=max_colors=128:stats_mode=full", str(pal)], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(d / "f%03d.png"), "-i", str(pal),
                    "-lavfi", "paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", str(OUT)], check=True)
print("wrote", OUT)

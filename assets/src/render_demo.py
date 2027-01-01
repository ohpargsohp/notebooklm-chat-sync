"""Re-render assets/demo.gif from assets/src/demo.html (sample data only).

Needs: pip install playwright pillow && playwright install chromium  (uses ffmpeg if on PATH, otherwise Pillow).
Usage: python assets/src/render_demo.py
"""
import asyncio, pathlib, shutil, subprocess, tempfile

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "demo.gif"
FPS, SECONDS = 10, 11.2
FRAMES = int(round(FPS * SECONDS))


async def shoot(frames_dir):
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 960, "height": 540})
        await page.goto((HERE / "demo.html").as_uri())
        await page.wait_for_timeout(300)
        for i in range(FRAMES):
            await page.evaluate(f"render({i / FPS:.3f})")
            await page.screenshot(path=str(frames_dir / f"f{i:03d}.png"))
        await browser.close()


with tempfile.TemporaryDirectory() as d:
    d = pathlib.Path(d)
    asyncio.run(shoot(d))
    if shutil.which("ffmpeg"):
        pal = d / "pal.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(d / "f%03d.png"),
                        "-vf", "palettegen=max_colors=128:stats_mode=full", str(pal)], check=True)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(d / "f%03d.png"), "-i", str(pal),
                        "-lavfi", "paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", str(OUT)], check=True)
    else:
        from PIL import Image
        raw = [Image.open(d / f"f{i:03d}.png").convert("RGB") for i in range(FRAMES)]
        # Build one shared 128-color palette across key frames so colors stay crisp with zero flicker
        sample_idx = sorted({min(FRAMES - 1, int(FRAMES * k / 8)) for k in range(9)})
        sheet = Image.new("RGB", (960, 540 * len(sample_idx)))
        for row, idx in enumerate(sample_idx):
            sheet.paste(raw[idx], (0, row * 540))
        pal = sheet.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        qframes = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in raw]
        # Collapse identical consecutive frames into longer durations for a smaller, crisp GIF
        step_ms = int(round(1000 / FPS))
        kept, durs = [qframes[0]], [step_ms]
        for im in qframes[1:]:
            if im.tobytes() == kept[-1].tobytes():
                durs[-1] += step_ms
            else:
                kept.append(im)
                durs.append(step_ms)
        kept[0].save(OUT, save_all=True, append_images=kept[1:], duration=durs, loop=0, optimize=True)
print("wrote", OUT, f"({OUT.stat().st_size:,} bytes, {FRAMES} frames @ {FPS} fps)")

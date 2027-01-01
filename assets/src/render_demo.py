"""Re-render assets/demo.gif and/or assets/demo.mp4 from assets/src/demo.html (sample data only).

Needs: pip install playwright pillow && playwright install chromium
       For MP4: ffmpeg on PATH, or pip install imageio-ffmpeg.
Usage:
  python assets/src/render_demo.py           # renders assets/demo.gif (10 fps, 960x540)
  python assets/src/render_demo.py --mp4     # renders assets/demo.gif + assets/demo.mp4 (24 fps, 1920x1080 H.264 yuv420p)
  python assets/src/render_demo.py --mp4-only
"""
import asyncio, pathlib, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
OUT_GIF = HERE.parent / "demo.gif"
OUT_MP4 = HERE.parent / "demo.mp4"
SECONDS = 11.2


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return None


async def shoot(frames_dir, fps, scale=1):
    from playwright.async_api import async_playwright
    n = int(round(fps * SECONDS))
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 960, "height": 540}, device_scale_factor=scale)
        await page.goto((HERE / "demo.html").as_uri())
        await page.wait_for_timeout(300)
        for i in range(n):
            await page.evaluate(f"render({i / fps:.4f})")
            await page.screenshot(path=str(frames_dir / f"f{i:04d}.png"))
        await browser.close()
    return n


def build_gif(frames_dir, n, fps, ffmpeg):
    if ffmpeg:
        pal = frames_dir / "pal.png"
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"),
                        "-vf", "palettegen=max_colors=128:stats_mode=full", str(pal)], check=True)
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"),
                        "-i", str(pal), "-lavfi", "paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", str(OUT_GIF)], check=True)
    else:
        from PIL import Image
        raw = [Image.open(frames_dir / f"f{i:04d}.png").convert("RGB") for i in range(n)]
        sample_idx = sorted({min(n - 1, int(n * k / 8)) for k in range(9)})
        sheet = Image.new("RGB", (960, 540 * len(sample_idx)))
        for row, idx in enumerate(sample_idx):
            sheet.paste(raw[idx], (0, row * 540))
        pal = sheet.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        qframes = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in raw]
        step_ms = int(round(1000 / fps))
        kept, durs = [qframes[0]], [step_ms]
        for im in qframes[1:]:
            if im.tobytes() == kept[-1].tobytes():
                durs[-1] += step_ms
            else:
                kept.append(im)
                durs.append(step_ms)
        kept[0].save(OUT_GIF, save_all=True, append_images=kept[1:], duration=durs, loop=0, optimize=True)
    print("wrote", OUT_GIF, f"({OUT_GIF.stat().st_size:,} bytes, {n} frames @ {fps} fps)")


def build_mp4(frames_dir, n, fps, ffmpeg):
    if not ffmpeg:
        sys.exit("STOP: ffmpeg or imageio-ffmpeg is required to build MP4")
    # H.264 Baseline/High + yuv420p + faststart: natively playable on Reddit, Threads, X, Discord & mobile Safari
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error",
        "-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"),
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
        "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "slow",
        "-movflags", "+faststart",
        str(OUT_MP4),
    ], check=True)
    print("wrote", OUT_MP4, f"({OUT_MP4.stat().st_size:,} bytes, {n} frames @ {fps} fps, 1920x1080 H.264)")


def main():
    want_mp4 = "--mp4" in sys.argv or "--mp4-only" in sys.argv
    want_gif = "--mp4-only" not in sys.argv
    ffmpeg = find_ffmpeg()
    if want_gif:
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            n = asyncio.run(shoot(d, fps=10, scale=1))
            build_gif(d, n, fps=10, ffmpeg=ffmpeg)
    if want_mp4:
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            n = asyncio.run(shoot(d, fps=24, scale=2))
            build_mp4(d, n, fps=24, ffmpeg=ffmpeg)


if __name__ == "__main__":
    main()

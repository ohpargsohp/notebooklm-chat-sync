"""Re-render bilingual README animations from assets/src/demo.html and assets/src/demo_antigravity.html (sample data only).

Needs: pip install playwright pillow && playwright install chromium
       For MP4: ffmpeg on PATH, or pip install imageio-ffmpeg.
Usage:
  python assets/src/render_demo.py                 # renders demo.gif + demo-tw.gif + demo-antigravity.gif + demo-antigravity-tw.gif
  python assets/src/render_demo.py --mp4           # also renders 1080p H.264 demo.mp4 + demo-tw.mp4
  python assets/src/render_demo.py --mp4-only      # only renders demo.mp4 + demo-tw.mp4
"""
import asyncio, pathlib, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent

JOBS = [
    dict(name="demo", html="demo.html", query="?lang=en", w=960, h=540, sec=9.0, gif="demo.gif", mp4="demo.mp4"),
    dict(name="demo-tw", html="demo.html", query="?lang=tw", w=960, h=540, sec=9.0, gif="demo-tw.gif", mp4="demo-tw.mp4"),
    dict(name="agy", html="demo_antigravity.html", query="?lang=en", w=960, h=450, sec=4.5, gif="demo-antigravity.gif", mp4=None),
    dict(name="agy-tw", html="demo_antigravity.html", query="?lang=tw", w=960, h=450, sec=4.5, gif="demo-antigravity-tw.gif", mp4=None),
]


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return None


async def shoot(job, frames_dir, fps, scale=1):
    from playwright.async_api import async_playwright
    n = int(round(fps * job["sec"]))
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": job["w"], "height": job["h"]}, device_scale_factor=scale)
        await page.goto((HERE / job["html"]).as_uri() + job["query"])
        await page.wait_for_timeout(300)
        for i in range(n):
            await page.evaluate(f"render({i / fps:.4f})")
            await page.screenshot(path=str(frames_dir / f"f{i:04d}.png"))
        await browser.close()
    return n


def build_gif(out_path, frames_dir, n, fps, w, h, ffmpeg):
    if ffmpeg:
        pal = frames_dir / "pal.png"
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"),
                        "-vf", "palettegen=max_colors=128:stats_mode=full", str(pal)], check=True)
        subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"),
                        "-i", str(pal), "-lavfi", "paletteuse=dither=none:diff_mode=rectangle", "-loop", "0", str(out_path)], check=True)
    else:
        from PIL import Image
        raw = [Image.open(frames_dir / f"f{i:04d}.png").convert("RGB") for i in range(n)]
        sample_idx = sorted({min(n - 1, int(n * k / 8)) for k in range(9)})
        sheet = Image.new("RGB", (w, h * len(sample_idx)))
        for row, idx in enumerate(sample_idx):
            sheet.paste(raw[idx], (0, row * h))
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
        kept[0].save(out_path, save_all=True, append_images=kept[1:], duration=durs, loop=0, optimize=True)
    print("wrote", out_path, f"({out_path.stat().st_size:,} bytes, {n} frames @ {fps} fps)")


def build_mp4(out_path, frames_dir, n, fps, ffmpeg):
    if not ffmpeg:
        sys.exit("STOP: ffmpeg or imageio-ffmpeg is required to build MP4")
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error",
        "-framerate", str(fps), "-i", str(frames_dir / "f%04d.png"),
        "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
        "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "slow",
        "-movflags", "+faststart",
        str(out_path),
    ], check=True)
    print("wrote", out_path, f"({out_path.stat().st_size:,} bytes, {n} frames @ {fps} fps, 1920x1080 H.264)")


def main():
    want_mp4 = "--mp4" in sys.argv or "--mp4-only" in sys.argv
    want_gif = "--mp4-only" not in sys.argv
    ffmpeg = find_ffmpeg()
    for job in JOBS:
        if want_gif and job["gif"]:
            with tempfile.TemporaryDirectory() as d:
                d = pathlib.Path(d)
                n = asyncio.run(shoot(job, d, fps=10, scale=1))
                build_gif(OUT / job["gif"], d, n, fps=10, w=job["w"], h=job["h"], ffmpeg=ffmpeg)
        if want_mp4 and job["mp4"]:
            with tempfile.TemporaryDirectory() as d:
                d = pathlib.Path(d)
                n = asyncio.run(shoot(job, d, fps=24, scale=2))
                build_mp4(OUT / job["mp4"], d, n, fps=24, ffmpeg=ffmpeg)


if __name__ == "__main__":
    main()

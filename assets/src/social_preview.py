"""Render assets/social-preview.png (1280x640) for GitHub Social Preview / Open Graph cards.

Needs: pip install playwright && playwright install chromium
Usage: python assets/src/social_preview.py
"""
import asyncio, pathlib

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parent / "social-preview.png"

HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { width: 1280px; height: 640px; background: #080d1a; overflow: hidden; }
  body { font-family: "Segoe UI", Inter, -apple-system, Helvetica, Arial, sans-serif; color: #f1f5f9; -webkit-font-smoothing: antialiased; }
  .bg {
    position: absolute; inset: 0;
    background:
      radial-gradient(900px 460px at 18% 0%, rgba(56, 102, 235, .28) 0%, rgba(8, 13, 26, 0) 65%),
      radial-gradient(760px 460px at 88% 95%, rgba(20, 184, 166, .24) 0%, rgba(8, 13, 26, 0) 62%),
      linear-gradient(135deg, #0a1022 0%, #0d152c 55%, #091322 100%);
  }
  .grid-lines {
    position: absolute; inset: 0;
    background-image:
      linear-gradient(rgba(148, 163, 184, .05) 1px, transparent 1px),
      linear-gradient(90deg, rgba(148, 163, 184, .05) 1px, transparent 1px);
    background-size: 40px 40px;
  }
  .wrap {
    position: relative; z-index: 2; width: 1280px; height: 640px;
    padding: 58px 72px 54px; display: flex; flex-direction: column; justify-content: space-between;
  }
  .main { display: flex; align-items: center; justify-content: space-between; gap: 48px; flex: 1; }
  .left { width: 610px; }
  .eyebrow {
    display: inline-flex; align-items: center; gap: 9px;
    padding: 7px 14px; border-radius: 999px; font-size: 14px; font-weight: 700;
    letter-spacing: .5px; color: #a5b4fc; background: rgba(99, 102, 241, .16);
    border: 1px solid rgba(129, 140, 248, .38); margin-bottom: 22px;
  }
  .eyebrow-dot { width: 8px; height: 8px; border-radius: 50%; background: #4ade80; box-shadow: 0 0 10px #4ade80; }
  h1 {
    font-size: 56px; font-weight: 800; line-height: 1.08; letter-spacing: -1.2px; color: #ffffff;
    margin-bottom: 18px;
  }
  h1 span {
    background: linear-gradient(90deg, #93c5fd 0%, #5eead4 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }
  .sub {
    font-size: 21px; line-height: 1.48; color: #cbd5e1; font-weight: 400; margin-bottom: 28px;
  }
  .pills { display: flex; flex-wrap: wrap; gap: 10px; }
  .pill {
    font-size: 14px; font-weight: 600; color: #e2e8f0;
    background: rgba(15, 23, 48, .88); border: 1px solid #2b3c70;
    padding: 8px 14px; border-radius: 10px;
  }
  .pill b { color: #5eead4; margin-right: 5px; }

  /* Right flow card */
  .right {
    width: 478px; border-radius: 20px; background: rgba(15, 22, 43, .92);
    border: 1px solid #2c3e75; box-shadow: 0 24px 60px rgba(0, 0, 0, .5);
    padding: 20px 22px;
  }
  .flow-label {
    font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 1.2px;
    color: #93c5fd; margin-bottom: 10px;
  }
  .sources { display: grid; grid-template-columns: repeat(2, 1fr); gap: 9px; }
  .src {
    border-radius: 11px; background: #131d3d; border: 1px solid #2a3b70;
    padding: 10px 12px; display: flex; align-items: center; justify-content: space-between;
  }
  .src .dot { width: 9px; height: 9px; border-radius: 3px; display: inline-block; margin-right: 6px; vertical-align: 0; }
  .src .nm { font-size: 15px; font-weight: 700; color: #f8fafc; white-space: nowrap; }
  .src .dt { font-size: 11px; color: #94a3b8; white-space: nowrap; }
  .arrow-row {
    display: flex; align-items: center; justify-content: center; gap: 10px;
    margin: 10px 0; font-size: 12.5px; font-weight: 700; color: #60a5fa;
  }
  .mid {
    border-radius: 13px; background: linear-gradient(135deg, #172554 0%, #162a48 100%);
    border: 1px solid #3b63b8; padding: 14px 16px;
    display: flex; align-items: center; justify-content: space-between;
  }
  .mid-t { font-size: 14px; font-weight: 700; color: #ffffff; white-space: nowrap; }
  .mid-s { font-size: 12px; color: #bfdbfe; margin-top: 3px; }
  .mid-badge {
    font-size: 12px; font-weight: 700; color: #86efac; background: #0f2d22;
    border: 1px solid #1f6b4e; padding: 5px 10px; border-radius: 999px; white-space: nowrap;
  }
  .dest {
    border-radius: 14px; background: #0f2438; border: 1px solid #2dd4bf;
    padding: 16px 18px; display: flex; align-items: center; justify-content: space-between;
  }
  .dest-name { font-size: 20px; font-weight: 800; color: #ffffff; }
  .dest-sub { font-size: 13px; color: #99f6e4; margin-top: 3px; }
  .dest-stat {
    text-align: right; font-size: 13px; font-weight: 700; color: #5eead4;
    line-height: 1.45;
  }

  /* Bottom bar */
  .bottom {
    display: flex; align-items: center; justify-content: space-between;
    padding-top: 18px; border-top: 1px solid rgba(148, 163, 184, .18);
  }
  .cmd {
    font-family: Consolas, "Courier New", monospace; font-size: 16px; font-weight: 600;
    color: #e2e8f0; background: #0c1328; border: 1px solid #2a3b70;
    padding: 9px 16px; border-radius: 10px;
  }
  .cmd span { color: #5eead4; margin-right: 8px; }
  .meta { font-size: 15px; font-weight: 600; color: #94a3b8; }
  .meta b { color: #e2e8f0; }
</style>
</head>
<body>
<div class="bg"></div>
<div class="grid-lines"></div>
<div class="wrap">
  <div class="main">
    <div class="left">
      <div class="eyebrow"><span class="eyebrow-dot"></span>OPEN-SOURCE AGENT SKILL · CROSS-PLATFORM</div>
      <h1>NotebookLM<br><span>Chat Sync</span></h1>
      <p class="sub">Turn your Claude, ChatGPT, Gemini &amp; Antigravity history into one searchable NotebookLM knowledge base — sorted by topic, updated incrementally.</p>
      <div class="pills">
        <div class="pill"><b>✓</b>Incremental Ledger</div>
        <div class="pill"><b>✓</b>AI Topics + Excel Review</div>
        <div class="pill"><b>✓</b>Lint &amp; Dedup</div>
        <div class="pill"><b>✓</b>Safe Replace</div>
        <div class="pill"><b>✓</b>No Sync Server</div>
      </div>
    </div>
    <div class="right">
      <div class="flow-label">4 AI Sources · Self-testing &amp; local sync</div>
      <div class="sources">
        <div class="src">
          <div class="nm"><span class="dot" style="background:#f4a37a"></span>Claude</div>
          <div class="dt">Active branch</div>
        </div>
        <div class="src">
          <div class="nm"><span class="dot" style="background:#6ee7b7"></span>ChatGPT</div>
          <div class="dt">Auto back-off</div>
        </div>
        <div class="src">
          <div class="nm"><span class="dot" style="background:#93c5fd"></span>Gemini</div>
          <div class="dt">+ Canvas</div>
        </div>
        <div class="src">
          <div class="nm"><span class="dot" style="background:#c084fc"></span>Antigravity</div>
          <div class="dt">Local + Git</div>
        </div>
      </div>
      <div class="arrow-row">↓ &nbsp;Clean markup · Dedup · Approve in review.xlsx</div>
      <div class="mid">
        <div>
          <div class="mid-t">Claude Desktop · Antigravity · Local Agents</div>
          <div class="mid-s">You approve categories before anything uploads</div>
        </div>
        <div class="mid-badge">0 duplicates</div>
      </div>
      <div class="arrow-row">↓ &nbsp;Canary check · Verified counts · Safe --yes delete</div>
      <div class="dest">
        <div>
          <div class="dest-name">Google NotebookLM</div>
          <div class="dest-sub">Organized topic notebooks · Cross-AI citations</div>
        </div>
        <div class="dest-stat">EN / 繁中<br>MIT License</div>
      </div>
    </div>
  </div>
  <div class="bottom">
    <div class="cmd"><span>$</span>npx skills add ohpargsohp/notebooklm-chat-sync</div>
    <div class="meta"><b>github.com/ohpargsohp/notebooklm-chat-sync</b></div>
  </div>
</div>
</body>
</html>
"""


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(viewport={"width": 1280, "height": 640}, device_scale_factor=1)
        await page.set_content(HTML, wait_until="load")
        await page.wait_for_timeout(200)
        await page.screenshot(path=str(OUT))
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
    print("wrote", OUT, f"({OUT.stat().st_size:,} bytes)")

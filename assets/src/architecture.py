"""Generate unified light/dark architecture SVGs in English and Traditional Chinese:
  - assets/architecture.svg / assets/architecture-dark.svg
  - assets/architecture-tw.svg / assets/architecture-tw-dark.svg

Unified 4-source brand colors (shared with demo.gif, demo-antigravity.gif, social-preview.png):
  Claude = coral, ChatGPT = emerald, Gemini = blue, Antigravity = purple, NotebookLM/Git = teal.
Usage: python assets/src/architecture.py
"""
import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent
W, H = 1000, 654
FONT_EN = "Inter, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_TW = "'Microsoft JhengHei', 'PingFang TC', 'Noto Sans TC', 'Segoe UI', sans-serif"
MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES = {
    "light": dict(
        bg="#ffffff", zone="#f6f8fa", zstroke="#d0d7de", card="#ffffff", cstroke="#d0d7de",
        text="#1f2328", sub="#59636e", faint="#818b98", line="#8c959f",
        blue="#0969da", green="#1a7f37", teal="#0f766e", amber="#9a6700", amberbg="#fff8c5",
        greenbg="#dafbe1", chip="#eef1f4", purple="#7c3aed", purplebg="#f3e8ff",
        claude="#d96b38", chatgpt="#10a37f", gemini="#1a73e8", agy="#7c3aed",
    ),
    "dark": dict(
        bg="#0d1117", zone="#161b22", zstroke="#30363d", card="#0d1117", cstroke="#3d444d",
        text="#e6edf3", sub="#9198a1", faint="#6e7681", line="#6e7681",
        blue="#4493f8", green="#3fb950", teal="#2dd4bf", amber="#d29922", amberbg="#2d2410",
        greenbg="#12261a", chip="#21262d", purple="#c084fc", purplebg="#2a1942",
        claude="#f4a37a", chatgpt="#6ee7b7", gemini="#93c5fd", agy="#c084fc",
    ),
}

COPY = {
    "en": dict(
        font=FONT_EN,
        ai_head="YOUR AGENT'S AI PROVIDER",
        ai_l1="Sees titles and first messages to propose topics,",
        ai_l2="plus a three-chat spot check after upload",
        z_browser="YOUR BROWSER",
        z_browser_sub="under your own sign-in",
        fetch_title="Fetch script",
        fetch_bullets=["Self-test first", "Only new and changed", "Checkpointed in IndexedDB",
                       "Auto back-off on 429", "Stops if a site changes"],
        transfer="TRANSFER",
        cd_title="Claude Desktop", cd_pill="leaves your PC", cd_l1="Chunked through", cd_l2="Claude's cloud",
        la_title="Local agents", la_pill="stays on your PC", la_l1="DevTools MCP", la_l2="or console paste",
        oe_title="Official export", oe_sub="Claude · ChatGPT",
        ag_title="Antigravity", ag_pill="no browser", ag_l1="Local brain/ DB", ag_l2="chats/<uuid>.md",
        z_pc="YOUR COMPUTER",
        c1_t="Prepare", c1_l1="One format for all 4 AIs, markup stripped", c1_l2="Linter blocks dirty uploads; dupes flagged",
        c2_t="Plan & approve", c2_l1="Ledger diff: only new and changed chats", c2_l2="AI proposes topics, you approve review.xlsx",
        c3_t="Upload & replace", c3_l1="3-chat canary, then batch upload", c3_l2="Old copy deleted only after your --yes",
        loc_state="LOCAL STATE",
        z_nlm="YOUR NOTEBOOKLM",
        nb_prefix="AI｜",
        nbs=["Programming & tech", "Work & projects", "AI & Agents", "Life & hobbies"],
        nlm_sub1="your own categories", nlm_sub2="searchable · cited",
        lost1="ledger lost?", lost2="rebuild-ledger",
        git_head="OPTIONAL MULTI-PC · YOUR PRIVATE GIT REPO",
        ma_b="Mode A (backup PC):", ma_s="export --git-push (chats/<uuid>.md, no ledger/nlm)",
        mb_b="Mode B (any-PC sync):", mb_cmd="state-pull / state-push",
        mb_s="Shared state/ ledger + sanitized policy (conflict guard)",
        leg1="chat data", leg2="titles & 1st msg only", leg3="recovery / state sync",
        leg_right="4 AI sources · No sync server · Every delete needs your yes",
    ),
    "tw": dict(
        font=FONT_TW,
        ai_head="AGENT 背後的 AI 服務",
        ai_l1="只看標題與首句來建議主題分類，",
        ai_l2="外加上傳後 3 篇抽查驗證",
        z_browser="你的瀏覽器",
        z_browser_sub="使用你自己的帳號登入",
        fetch_title="增量抓取腳本",
        fetch_bullets=["先自我檢查再抓", "只抓新增與更新", "邊抓邊存 IndexedDB",
                       "遇限流 429 自動休息", "網站改版立刻停住"],
        transfer="資料匯入方式",
        cd_title="Claude 桌面版", cd_pill="經 Claude 雲端", cd_l1="分段回傳至本機", cd_l2="（雲端橋接）",
        la_title="本機 Agent", la_pill="全程留在本機", la_l1="DevTools MCP", la_l2="或貼到 Console",
        oe_title="官方匯出檔", oe_sub="Claude · ChatGPT",
        ag_title="Antigravity", ag_pill="免開瀏覽器", ag_l1="直讀本機 brain/ DB", ag_l2="chats/<uuid>.md",
        z_pc="你的電腦（核心引擎）",
        c1_t="轉換與清理", c1_l1="4 家 AI 統一格式、剝離網頁與系統標記", c1_l2="內建 lint 擋髒資料、跨 AI 去重比對",
        c2_t="比對與審核", c2_l1="比對帳本：只挑新增與續聊變動篇數", c2_l2="AI 建議分類，你在 review.xlsx 核准",
        c3_t="安全上傳換新", c3_l1="先試傳 3 篇抽查，通過再全量上傳", c3_l2="核對來源數，經你 --yes 才刪舊版",
        loc_state="本機狀態檔",
        z_nlm="你的 NOTEBOOKLM",
        nb_prefix="主題｜",
        nbs=["程式與雲端架構", "AI 與 Agent 工具", "工作與專案", "投資與生活 3C"],
        nlm_sub1="可自訂共用或分開", nlm_sub2="跨 AI 搜尋與引用",
        lost1="帳本遺失？", lost2="rebuild-ledger",
        git_head="選用多機同步 · 你自己的私有 GIT REPO",
        ma_b="模式 A（純備份副機）：", ma_s="export --git-push（只推 chats/*.md，免帳本/nlm）",
        mb_b="模式 B（雙機直傳）：", mb_cmd="state-pull / state-push",
        mb_s="共用 state/ 帳本與去路徑化規則（內建防分岔檢查）",
        leg1="對話資料", leg2="僅標題與首句", leg3="帳本重建／多機狀態",
        leg_right="4 大 AI 來源 · 無同步伺服器 · 刪除皆須明確同意",
    ),
}


def build(t, c):
    o = []
    a = o.append
    F = c["font"]

    def text(x, y, s, size=13, color=None, weight=400, anchor="start", mono=False, ls=0):
        a(f'<text x="{x}" y="{y}" font-family="{MONO if mono else F}" font-size="{size}" font-weight="{weight}" '
          f'fill="{color or t["text"]}" text-anchor="{anchor}"' + (f' letter-spacing="{ls}"' if ls else "") + f'>{escape(s)}</text>')

    def rect(x, y, w, h, fill, stroke, r=10, dash=None, sw=1):
        a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"'
          + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def path(d, color=None, dash=None, marker="arr"):
        a(f'<path d="{d}" fill="none" stroke="{color or t["line"]}" stroke-width="1.6"'
          + (f' stroke-dasharray="{dash}"' if dash else "") + (f' marker-end="url(#{marker})"' if marker else "") + "/>")

    def zone(x, y, w, h, label, accent):
        rect(x, y, w, h, t["zone"], t["zstroke"], r=14)
        a(f'<rect x="{x}" y="{y + 17}" width="3.5" height="15" rx="1.7" fill="{accent}"/>')
        text(x + 14, y + 29, label, size=11.5, color=t["sub"], weight=700, ls=0.8)

    def pill(cx, y, w, label, fg, bg):
        rect(cx - w / 2, y, w, 20, bg, fg, r=10)
        text(cx, y + 14, label, size=10.5, color=fg, weight=700, anchor="middle")

    def card(x, y, w, h, num, title, lines, accent):
        rect(x, y, w, h, t["card"], t["cstroke"])
        a(f'<circle cx="{x + 22}" cy="{y + 25}" r="11" fill="{accent}"/>')
        text(x + 22, y + 29.5, str(num), size=12, color=t["bg"], weight=700, anchor="middle")
        text(x + 42, y + 30, title, size=15.5, weight=700)
        for i, ln in enumerate(lines):
            text(x + 42, y + 54 + i * 19, ln, size=12.5, color=t["sub"])

    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
      f'aria-label="notebooklm-chat-sync architecture">')
    a("<defs>" + "".join(
        f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>'
        for mid, col in (("arr", t["line"]), ("arrp", t["purple"]), ("arrt", t["teal"]))) + "</defs>")
    rect(0.5, 0.5, W - 1, H - 1, t["bg"], t["zstroke"], r=16)

    # ── Agent's AI provider: metadata only ──────────────────────────────────────────────
    rect(404, 14, 396, 62, t["zone"], t["purple"], r=12, dash="5 4")
    text(420, 35, c["ai_head"], size=11.5, color=t["purple"], weight=700, ls=0.8)
    text(420, 54, c["ai_l1"], size=12, color=t["sub"])
    text(420, 69, c["ai_l2"], size=12, color=t["sub"])

    # ── Zone A: the user's browser ──────────────────────────────────────────────────────
    zone(16, 92, 224, 436, c["z_browser"], t["blue"])
    text(30, 140, c["z_browser_sub"], size=11.5, color=t["faint"])
    for i, (name, dom, col) in enumerate([
        ("Claude", "claude.ai", t["claude"]),
        ("ChatGPT", "chatgpt.com", t["chatgpt"]),
        ("Gemini", "gemini.google.com", t["gemini"]),
    ]):
        y = 154 + i * 48
        rect(28, y, 200, 38, t["card"], t["cstroke"], r=8)
        a(f'<rect x="38" y="{y + 14}" width="9" height="9" rx="2.5" fill="{col}"/>')
        text(53, y + 24, name, size=14, weight=700)
        text(218, y + 24, dom, size=10.5, color=t["faint"], anchor="end", mono=True)
    path("M128,298 L128,312")
    rect(28, 314, 200, 200, t["card"], t["cstroke"])
    text(40, 340, c["fetch_title"], size=15.5, weight=700)
    for i, ln in enumerate(c["fetch_bullets"]):
        a(f'<circle cx="44" cy="{364 + i * 30}" r="2.5" fill="{t["blue"]}"/>')
        text(54, 368 + i * 30, ln, size=12.5, color=t["sub"])

    # ── Transfer: browser paths, official exports, and local Antigravity ───────────────
    text(320, 124, c["transfer"], size=11, color=t["sub"], weight=700, anchor="middle", ls=0.8)
    rect(250, 136, 140, 96, t["card"], t["cstroke"])
    text(262, 158, c["cd_title"], size=13, weight=700)
    pill(318, 166, 112, c["cd_pill"], t["amber"], t["amberbg"])
    text(262, 204, c["cd_l1"], size=11.5, color=t["sub"])
    text(262, 221, c["cd_l2"], size=11.5, color=t["sub"])

    rect(250, 244, 140, 96, t["card"], t["cstroke"])
    text(262, 266, c["la_title"], size=13, weight=700)
    pill(318, 274, 112, c["la_pill"], t["green"], t["greenbg"])
    text(262, 312, c["la_l1"], size=11.5, color=t["sub"])
    text(262, 329, c["la_l2"], size=11.5, color=t["sub"])

    rect(250, 352, 140, 56, t["chip"], t["cstroke"], r=8, dash="4 3")
    text(262, 374, c["oe_title"], size=12.5, color=t["sub"], weight=600)
    text(262, 394, c["oe_sub"], size=11, color=t["faint"])

    rect(250, 420, 140, 102, t["card"], t["agy"], sw=1.4)
    a(f'<rect x="261" y="432" width="9" height="9" rx="2.5" fill="{t["agy"]}"/>')
    text(276, 442, c["ag_title"], size=13.5, weight=700)
    pill(318, 450, 112, c["ag_pill"], t["agy"], t["purplebg"])
    text(262, 488, c["ag_l1"], size=11.5, color=t["sub"])
    text(262, 505, c["ag_l2"], size=11, color=t["sub"], mono=True)

    path("M228,380 C242,380 236,184 248,184")
    path("M228,400 C242,400 236,292 248,292")

    # ── Zone B: the user's computer ─────────────────────────────────────────────────────
    zone(404, 92, 396, 436, c["z_pc"], t["green"])
    text(786, 121, "claude_sync.py + nlm", size=11.5, color=t["faint"], anchor="end", mono=True)
    card(418, 136, 368, 94, 1, c["c1_t"], [c["c1_l1"], c["c1_l2"]], t["blue"])
    card(418, 244, 368, 94, 2, c["c2_t"], [c["c2_l1"], c["c2_l2"]], t["amber"])
    card(418, 352, 368, 94, 3, c["c3_t"], [c["c3_l1"], c["c3_l2"]], t["teal"])
    path("M602,230 L602,242")
    path("M602,338 L602,350")
    rect(418, 460, 368, 54, t["chip"], t["cstroke"], r=8)
    text(432, 481, c["loc_state"], size=10.5, color=t["faint"], weight=700, ls=0.8)
    text(432, 500, "uploaded_ledger.json · policy.json · local_config.json", size=10.8, color=t["sub"], mono=True)

    # every transfer path joins one line into step 1
    a(f'<path d="M390,184 L398,184 M390,292 L398,292 M390,380 L398,380 M390,471 L398,471 M398,183 L398,471" fill="none" '
      f'stroke="{t["line"]}" stroke-width="1.6"/>')
    path("M398,183 L416,183")
    # titles and first messages to the agent's AI provider
    path("M786,291 L793,291 L793,80", color=t["purple"], dash="3 4", marker="arrp")

    # ── Zone C: NotebookLM ──────────────────────────────────────────────────────────────
    zone(814, 92, 170, 436, c["z_nlm"], t["teal"])
    for i, nb in enumerate(c["nbs"]):
        y = 136 + i * 54
        rect(826, y, 146, 44, t["card"], t["cstroke"], r=8)
        text(838, y + 17, c["nb_prefix"], size=10.5, color=t["faint"], weight=600)
        text(838, y + 34, nb, size=12, weight=700)
    text(899, 372, c["nlm_sub1"], size=11.5, color=t["faint"], anchor="middle")
    text(899, 389, c["nlm_sub2"], size=11.5, color=t["faint"], anchor="middle")
    path("M786,410 L824,410")
    text(805, 402, "nlm", size=11, color=t["sub"], anchor="middle", mono=True)
    path("M966,404 L966,487 L788,487", dash="5 4")
    text(892, 442, c["lost1"], size=11.5, color=t["sub"], anchor="middle")
    text(892, 459, c["lost2"], size=11.5, color=t["sub"], anchor="middle", mono=True)

    # ── Multi-PC Private Git Repo bridge (Mode A chats + Mode B shared ledger) ─────────
    rect(16, 544, 784, 66, t["zone"], t["teal"], r=12, dash="5 4")
    a(f'<rect x="16" y="558" width="3.5" height="38" rx="1.7" fill="{t["teal"]}"/>')
    text(30, 566, c["git_head"], size=11, color=t["teal"], weight=700, ls=0.8)
    text(30, 588, c["ma_b"], size=11.8, color=t["text"], weight=700)
    text(158 if c["font"] is FONT_EN else 166, 588, c["ma_s"], size=11.5, color=t["sub"])
    text(468, 566, c["mb_b"], size=11.8, color=t["text"], weight=700)
    text(608 if c["font"] is FONT_EN else 594, 566, c["mb_cmd"], size=11.2, color=t["teal"], weight=700, mono=True)
    text(468, 588, c["mb_s"], size=11.5, color=t["sub"])
    a(f'<path d="M320,524 L320,542" fill="none" stroke="{t["agy"]}" stroke-width="1.6" marker-start="url(#arrp)" marker-end="url(#arrp)"/>')
    a(f'<path d="M602,516 L602,542" fill="none" stroke="{t["teal"]}" stroke-width="1.6" stroke-dasharray="4 3" marker-start="url(#arrt)" marker-end="url(#arrt)"/>')

    # ── Legend ──────────────────────────────────────────────────────────────────────────
    y = 635
    a(f'<line x1="24" y1="{y - 4}" x2="50" y2="{y - 4}" stroke="{t["line"]}" stroke-width="1.6"/>')
    text(58, y, c["leg1"], size=11.5, color=t["sub"])
    a(f'<line x1="138" y1="{y - 4}" x2="164" y2="{y - 4}" stroke="{t["purple"]}" stroke-width="1.6" stroke-dasharray="3 4"/>')
    text(172, y, c["leg2"], size=11.5, color=t["sub"])
    a(f'<line x1="330" y1="{y - 4}" x2="356" y2="{y - 4}" stroke="{t["teal"]}" stroke-width="1.6" stroke-dasharray="5 4"/>')
    text(364, y, c["leg3"], size=11.5, color=t["sub"])
    text(W - 24, y, c["leg_right"], size=11.5, color=t["faint"], anchor="end")
    a("</svg>")
    return "\n".join(o)


TARGETS = [
    ("architecture.svg", "light", "en"),
    ("architecture-dark.svg", "dark", "en"),
    ("architecture-tw.svg", "light", "tw"),
    ("architecture-tw-dark.svg", "dark", "tw"),
]

for fname, theme_k, lang_k in TARGETS:
    (OUT / fname).write_text(build(THEMES[theme_k], COPY[lang_k]), encoding="utf-8")
    print("wrote", OUT / fname)

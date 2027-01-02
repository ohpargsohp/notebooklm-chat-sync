"""Generate assets/architecture.svg (light) and assets/architecture-dark.svg (dark) from one layout.

The canvas is 1000 px wide so the text stays readable at GitHub's README width.
Usage: python assets/src/architecture.py
"""
import pathlib
from xml.sax.saxutils import escape

OUT = pathlib.Path(__file__).resolve().parent.parent
W, H = 1000, 648
FONT = "Inter, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace"

THEMES = {
    "architecture.svg": dict(bg="#ffffff", zone="#f6f8fa", zstroke="#d0d7de", card="#ffffff", cstroke="#d0d7de",
                             text="#1f2328", sub="#59636e", faint="#818b98", line="#8c959f",
                             blue="#0969da", green="#1a7f37", teal="#0f766e", amber="#9a6700", amberbg="#fff8c5",
                             greenbg="#dafbe1", chip="#eef1f4", purple="#8250df"),
    "architecture-dark.svg": dict(bg="#0d1117", zone="#161b22", zstroke="#30363d", card="#0d1117", cstroke="#3d444d",
                                  text="#e6edf3", sub="#9198a1", faint="#6e7681", line="#6e7681",
                                  blue="#4493f8", green="#3fb950", teal="#2dd4bf", amber="#d29922", amberbg="#2d2410",
                                  greenbg="#12261a", chip="#21262d", purple="#ab7df8"),
}


def build(t):
    o = []
    a = o.append

    def text(x, y, s, size=13, color=None, weight=400, anchor="start", mono=False, ls=0):
        a(f'<text x="{x}" y="{y}" font-family="{MONO if mono else FONT}" font-size="{size}" font-weight="{weight}" '
          f'fill="{color or t["text"]}" text-anchor="{anchor}"' + (f' letter-spacing="{ls}"' if ls else "") + f'>{escape(s)}</text>')

    def rect(x, y, w, h, fill, stroke, r=10, dash=None, sw=1):
        a(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"'
          + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def path(d, color=None, dash=None, marker="arr"):
        a(f'<path d="{d}" fill="none" stroke="{color or t["line"]}" stroke-width="1.6"'
          + (f' stroke-dasharray="{dash}"' if dash else "") + (f' marker-end="url(#{marker})"' if marker else "") + "/>")

    def zone(x, y, w, h, label, accent):
        rect(x, y, w, h, t["zone"], t["zstroke"], r=14)
        a(f'<rect x="{x}" y="{y + 17}" width="3" height="15" rx="1.5" fill="{accent}"/>')
        text(x + 14, y + 29, label, size=11.5, color=t["sub"], weight=700, ls=1.1)

    def pill(cx, y, w, label, fg, bg):
        rect(cx - w / 2, y, w, 20, bg, fg, r=10)
        text(cx, y + 14, label, size=11, color=fg, weight=700, anchor="middle")

    def card(x, y, w, h, num, title, lines, accent):
        rect(x, y, w, h, t["card"], t["cstroke"])
        a(f'<circle cx="{x + 22}" cy="{y + 25}" r="11" fill="{accent}"/>')
        text(x + 22, y + 29.5, str(num), size=12, color=t["bg"], weight=700, anchor="middle")
        text(x + 42, y + 30, title, size=16, weight=700)
        for i, ln in enumerate(lines):
            text(x + 42, y + 54 + i * 19, ln, size=13, color=t["sub"])

    a(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
      f'aria-label="notebooklm-chat-sync architecture">')
    a("<defs>" + "".join(
        f'<marker id="{mid}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M0,0 L10,5 L0,10 z" fill="{col}"/></marker>' for mid, col in (("arr", t["line"]), ("arrp", t["purple"]))) + "</defs>")
    rect(0.5, 0.5, W - 1, H - 1, t["bg"], t["zstroke"], r=16)

    # ── Agent's AI provider: metadata only ──────────────────────────────────────────────
    rect(404, 14, 396, 62, t["zone"], t["purple"], r=12, dash="5 4")
    text(420, 36, "YOUR AGENT'S AI PROVIDER", size=11.5, color=t["purple"], weight=700, ls=1.1)
    text(420, 56, "Sees titles and first messages to propose topics,", size=12.5, color=t["sub"])
    text(420, 70, "plus a three-chat spot check after upload", size=12.5, color=t["sub"])

    # ── Zone A: the user's browser ──────────────────────────────────────────────────────
    zone(16, 92, 224, 436, "YOUR BROWSER", t["blue"])
    text(30, 140, "under your own sign-in", size=12, color=t["faint"])
    for i, (name, dom) in enumerate([("Claude", "claude.ai"), ("ChatGPT", "chatgpt.com"), ("Gemini", "gemini.google.com")]):
        y = 154 + i * 48
        rect(28, y, 200, 38, t["card"], t["cstroke"], r=8)
        text(40, y + 24, name, size=14, weight=700)
        text(218, y + 24, dom, size=11, color=t["faint"], anchor="end", mono=True)
    path("M128,298 L128,312")
    rect(28, 314, 200, 200, t["card"], t["cstroke"])
    text(40, 340, "Fetch script", size=16, weight=700)
    for i, ln in enumerate(["Self-test first", "Only new and changed", "Checkpointed as it goes",
                            "Backs off on rate limits", "Stops if a site changes"]):
        a(f'<circle cx="44" cy="{364 + i * 30}" r="2.5" fill="{t["blue"]}"/>')
        text(54, 368 + i * 30, ln, size=13, color=t["sub"])

    # ── Transfer: browser paths, official exports, and local Antigravity ───────────────
    text(320, 124, "TRANSFER", size=11.5, color=t["sub"], weight=700, anchor="middle", ls=1.1)
    rect(250, 136, 140, 96, t["card"], t["cstroke"])
    text(262, 158, "Claude Desktop", size=13.5, weight=700)
    pill(314, 166, 104, "leaves your PC", t["amber"], t["amberbg"])
    text(262, 204, "Chunked through", size=12, color=t["sub"])
    text(262, 221, "Claude's cloud", size=12, color=t["sub"])

    rect(250, 244, 140, 96, t["card"], t["cstroke"])
    text(262, 266, "Local agents", size=13.5, weight=700)
    pill(318, 274, 112, "stays on your PC", t["green"], t["greenbg"])
    text(262, 312, "DevTools MCP", size=12, color=t["sub"])
    text(262, 329, "or console paste", size=12, color=t["sub"])

    rect(250, 352, 140, 56, t["chip"], t["cstroke"], r=8, dash="4 3")
    text(262, 374, "Official export", size=12.5, color=t["sub"], weight=600)
    text(262, 394, "Claude · ChatGPT", size=11.5, color=t["faint"])

    rect(250, 420, 140, 102, t["card"], t["green"])
    text(262, 442, "Antigravity", size=13.5, weight=700)
    pill(318, 450, 112, "no browser", t["green"], t["greenbg"])
    text(262, 488, "Local brain/ DB", size=12, color=t["sub"])
    text(262, 505, "chats/<uuid>.md", size=11.5, color=t["sub"], mono=True)

    path("M228,380 C242,380 236,184 248,184")
    path("M228,400 C242,400 236,292 248,292")

    # ── Zone B: the user's computer ─────────────────────────────────────────────────────
    zone(404, 92, 396, 436, "YOUR COMPUTER", t["green"])
    text(786, 121, "claude_sync.py + nlm", size=12, color=t["faint"], anchor="end", mono=True)
    card(418, 136, 368, 94, 1, "Prepare", ["One format for every AI, markup stripped",
                                           "Linter blocks dirty uploads; duplicates flagged"], t["blue"])
    card(418, 244, 368, 94, 2, "Plan and approve", ["Ledger diff: only new and changed chats",
                                                    "Agent proposes topics, you approve them"], t["amber"])
    card(418, 352, 368, 94, 3, "Upload and replace", ["Three-chat canary, then background batch",
                                                      "Old copy deleted only after your yes"], t["teal"])
    path("M602,230 L602,242")
    path("M602,338 L602,350")
    rect(418, 460, 368, 54, t["chip"], t["cstroke"], r=8)
    text(432, 481, "LOCAL STATE", size=10.5, color=t["faint"], weight=700, ls=1.1)
    text(432, 500, "uploaded_ledger.json · policy.json · local_config.json", size=11, color=t["sub"], mono=True)
    # every transfer path joins one line into step 1
    a(f'<path d="M390,184 L398,184 M390,292 L398,292 M390,380 L398,380 M390,471 L398,471 M398,183 L398,471" fill="none" '
      f'stroke="{t["line"]}" stroke-width="1.6"/>')
    path("M398,183 L416,183")
    # titles and first messages to the agent's AI provider
    path("M786,291 L793,291 L793,80", color=t["purple"], dash="3 4", marker="arrp")

    # ── Zone C: NotebookLM ──────────────────────────────────────────────────────────────
    zone(814, 92, 170, 436, "YOUR NOTEBOOKLM", t["teal"])
    for i, nb in enumerate(["Programming & tech", "Work & projects", "Learning & research", "Life & hobbies"]):
        y = 136 + i * 54
        rect(826, y, 146, 44, t["card"], t["cstroke"], r=8)
        text(838, y + 17, "AI｜", size=10.5, color=t["faint"], weight=600)
        text(838, y + 34, nb, size=12.5, weight=700)
    text(899, 372, "your own categories", size=11.5, color=t["faint"], anchor="middle")
    text(899, 389, "searchable · cited", size=11.5, color=t["faint"], anchor="middle")
    path("M786,410 L824,410")
    text(805, 402, "nlm", size=11, color=t["sub"], anchor="middle", mono=True)
    path("M966,404 L966,487 L788,487", dash="5 4")
    text(892, 442, "ledger lost?", size=11.5, color=t["sub"], anchor="middle")
    text(892, 459, "rebuild-ledger", size=11.5, color=t["sub"], anchor="middle", mono=True)

    # ── Multi-PC Private Git Repo bridge (Mode A chats + Mode B shared ledger) ─────────
    rect(16, 544, 784, 62, t["zone"], t["teal"], r=12, dash="5 4")
    a(f'<rect x="16" y="558" width="3" height="34" rx="1.5" fill="{t["teal"]}"/>')
    text(30, 566, "OPTIONAL MULTI-PC · YOUR PRIVATE GIT REPO", size=11, color=t["teal"], weight=700, ls=1.0)
    text(30, 586, "Mode A (backup PC):", size=12, color=t["text"], weight=700)
    text(154, 586, "export --git-push (chats/<uuid>.md, no ledger/nlm)", size=12, color=t["sub"])
    text(472, 566, "Mode B (any-PC sync):", size=12, color=t["text"], weight=700)
    text(612, 566, "state-pull / state-push", size=11.5, color=t["teal"], weight=700, mono=True)
    text(472, 586, "Shared state/ ledger + sanitized policy (guard on conflict)", size=12, color=t["sub"])
    # Bidirectional connectors: Antigravity <-> chats/*.md, LOCAL STATE <-> state/
    a(f'<path d="M320,524 L320,542" fill="none" stroke="{t["teal"]}" stroke-width="1.6" marker-start="url(#arr)" marker-end="url(#arr)"/>')
    a(f'<path d="M602,516 L602,542" fill="none" stroke="{t["teal"]}" stroke-width="1.6" stroke-dasharray="4 3" marker-start="url(#arr)" marker-end="url(#arr)"/>')

    # ── Legend ──────────────────────────────────────────────────────────────────────────
    y = 630
    a(f'<line x1="24" y1="{y - 4}" x2="52" y2="{y - 4}" stroke="{t["line"]}" stroke-width="1.6"/>')
    text(60, y, "chat data", size=12, color=t["sub"])
    a(f'<line x1="140" y1="{y - 4}" x2="168" y2="{y - 4}" stroke="{t["purple"]}" stroke-width="1.6" stroke-dasharray="3 4"/>')
    text(176, y, "titles and first messages only", size=12, color=t["sub"])
    a(f'<line x1="368" y1="{y - 4}" x2="396" y2="{y - 4}" stroke="{t["line"]}" stroke-width="1.6" stroke-dasharray="5 4"/>')
    text(404, y, "recovery", size=12, color=t["sub"])
    text(W - 24, y, "No sync server of its own · every delete needs your yes", size=12, color=t["faint"], anchor="end")
    a("</svg>")
    return "\n".join(o)


for name, theme in THEMES.items():
    (OUT / name).write_text(build(theme), encoding="utf-8")
    print("wrote", OUT / name)

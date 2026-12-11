"""Claude / ChatGPT / Gemini conversations -> NotebookLM incremental sync (ledger based).  VERSION 2.6
  doctor | init [--root DIR] | rebuild-ledger [--root DIR] [--force] | known | import-official <zip|json>
  lint <export.json> [--max-ratio 0.02]          leftover web-UI markup (GenUI tags, templates, cite marks)?
  dupes <export.json> <other_export.json>...     same conversation already in another source's export? (ids -> <export>.dupes.json)
  plan <export.json> | assign <assign.json> <classification.json> [--create]
  upload <export.json> <assign.json> [--limit N] [--delete-old] [--reupload id1,id2] [--skip-lint]
  pending | delete-pending
  remove-dupes <ids.txt> [--yes]                  delete the NotebookLM sources of these conversations one by one and mark
                                                   them removed_dupe (sync skips them until they change); no --yes = dry run
Data root: --root > env CLAUDE_SYNC_ROOT > first <drive>:\\Data\\Claude (or ~/Data/Claude) that has a ledger.
"""
import json, os, re, subprocess, sys, csv, datetime, shutil, string, zipfile, collections
VERSION = "2.6"
LEDGER_REL = os.path.join("claude-chats-all", "uploaded_ledger.json")
CHUNK = 400000
env = dict(os.environ, PYTHONIOENCODING="utf-8")
safe = lambda s: re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s).strip()[:60] or "untitled"
now = lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
PART_RE = re.compile(r"（第(\d+)部分，共(\d+)部分）$")
SYNC_NB_RE = r"^(Claude｜|GCP｜|AI Claude|ChatGPT｜|Gemini｜)"   # notebook titles this workflow owns

def find_nlm():
    c = [os.environ.get("NLM_EXE"), shutil.which("nlm"),
         os.path.expanduser(os.path.join("~", ".local", "bin", "nlm.exe" if os.name == "nt" else "nlm"))]
    return next((p for p in c if p and os.path.exists(p)), None)
NLM = find_nlm()

def root_candidates():
    c = []
    if os.environ.get("CLAUDE_SYNC_ROOT"): c.append(os.environ["CLAUDE_SYNC_ROOT"])
    if os.name == "nt":
        sysd = os.environ.get("SystemDrive", "C:").rstrip("\\").upper()
        drives = [f"{d}:" for d in string.ascii_uppercase[2:] if os.path.exists(f"{d}:\\")]
        c += [os.path.join(d + "\\", "Data", "Claude") for d in drives if d != sysd]
        c += [os.path.join(sysd + "\\", "Data", "Claude"), os.path.join(os.path.expanduser("~"), "Data", "Claude")]
    else:
        c.append(os.path.expanduser("~/Data/Claude"))
    return c
def find_root():
    return next((r for r in root_candidates() if os.path.exists(os.path.join(r, LEDGER_REL))), None)
def default_new_root():
    return root_candidates()[0]
def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None
ROOT = arg("--root") or find_root()

def run(a, timeout=600):
    p = subprocess.run([NLM] + a, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout)
    return p.returncode, (p.stdout or "") + (p.stderr or "")
def lj(p): return json.load(open(p, encoding="utf-8"))
def arr(out): return json.loads(out[out.index("["):])
def sources(nb):
    rc, out = run(["source", "list", nb, "--json"]); return arr(out) if rc == 0 else None
def notebooks():
    rc, out = run(["notebook", "list", "--json"]); return {n["id"]: n["title"] for n in arr(out)}
def paths(root):
    return {"ledger": os.path.join(root, LEDGER_REL), "md": os.path.join(root, "claude-chats-all", "_sync"),
            "exports": os.path.join(root, "exports"), "scratch": os.path.join(root, "scratch"), "sync": os.path.join(root, "sync")}

def save(L, ledger):
    L["updated_at"] = now()
    os.makedirs(os.path.dirname(ledger), exist_ok=True)
    tmp = ledger + ".tmp"
    json.dump(L, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, ledger)
    with open(ledger[:-5] + ".csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["conversation_id", "對話名稱", "狀態", "筆記本", "來源數", "快照時間(UTC)", "待刪舊來源"])
        for e in L["conversations"]:
            w.writerow([e["id"], e["name"], e["status"], e.get("notebook", ""), len(e.get("sources", [])),
                        e["snapshot_at"], len(e.get("pending_delete", []))])

def doctor():
    r = {"script_version": VERSION, "os": os.name, "python": sys.version.split()[0], "python_ok": sys.version_info >= (3, 10)}
    r["nlm"] = NLM
    if not NLM:
        r["fix_nlm"] = ("uv tool install --python 3.12 notebooklm-mcp-cli   "
                        "(no uv? Windows: winget install -e --id astral-sh.uv ; macOS: brew install uv ; "
                        "or: python -m pip install --user uv)")
    else:
        rc, out = run(["login", "--check"], timeout=120)
        r["nlm_auth_ok"] = rc == 0
        if rc != 0: r["fix_auth"] = "user must run: nlm login   (Chrome opens, the user signs in to Google themselves)"
        else:
            try:
                nbs = notebooks(); r["notebooks"] = len(nbs)
                if len(nbs) >= 95: r["warn_notebook_cap"] = "near the 100-notebook limit (RESOURCE_EXHAUSTED at 100 observed)"
                r["sync_notebooks"] = sorted(t for t in nbs.values() if re.match(SYNC_NB_RE, t))
            except Exception as ex: r["notebook_list_error"] = str(ex)[:200]
    r["root"] = ROOT
    if ROOT:
        r["ledger_entries"] = len(lj(paths(ROOT)["ledger"])["conversations"]) if os.path.exists(paths(ROOT)["ledger"]) else 0
    else:
        r["root_proposed"] = default_new_root()
        r["fix_root"] = ("no ledger found on this machine. If NotebookLM already has synced notebooks: "
                         "python claude_sync.py rebuild-ledger --root <root_proposed>. Otherwise: init --root <root_proposed>.")
    print(json.dumps(r, ensure_ascii=False, indent=1))

def init(root):
    P = paths(root)
    for k in ("exports", "scratch", "sync", "md"): os.makedirs(P[k], exist_ok=True)
    me = os.path.abspath(__file__)
    if os.path.normcase(os.path.dirname(me)) != os.path.normcase(P["sync"]):
        shutil.copy2(me, os.path.join(P["sync"], "claude_sync.py"))
    pol = os.path.join(P["sync"], "policy.json")
    if not os.path.exists(pol):
        json.dump({"storage_root": root, "new_conversations": "upload, classified into an existing notebook",
                   "changed_conversations": "replace: upload new version, verify, then delete old source(s)",
                   "old_source_deletion": "ask the user once per run before deleting (permanent)",
                   "empty_conversations": "skip"}, open(pol, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("INIT OK", root, "| ledger exists:", os.path.exists(P["ledger"]))

def rebuild(root, force):
    P = paths(root)
    if os.path.exists(P["ledger"]) and not force:
        sys.exit("STOP: ledger already exists; use --force only if you really want to replace it.")
    init(root)
    titles = notebooks(); conv = {}; later = []; scanned = 0
    sync_first = sorted(titles.items(), key=lambda kv: not re.match(SYNC_NB_RE, kv[1]))  # sync notebooks win duplicates
    for nb, title in sync_first:
        for s in sources(nb) or []:
            ty = str(s.get("type", "")).lower()
            if any(k in ty for k in ("pdf", "web", "url", "youtube", "drive", "audio", "video", "image")): continue
            mp = PART_RE.search(s["title"])
            if mp and mp.group(1) != "1": later.append((nb, s, mp)); continue
            rc, out = run(["source", "content", s["id"], "--json"]); scanned += 1
            if rc != 0: continue
            head = out[:4000]
            m = re.search(r"(claude\.ai/chat/|chatgpt\.com/c/)([0-9a-f-]{36})|gemini\.google\.com/app/([0-9a-f]{16})", head)
            if not m: continue
            d = re.search(r"最後更新：(\d{4}-\d{2}-\d{2})", head)
            uid = ("gem-c_" + m.group(3)) if m.group(3) else ("gpt-" if "chatgpt" in m.group(1) else "") + m.group(2)
            name = PART_RE.sub("", s["title"])
            src = {"id": s["id"], "title": s["title"]}
            if uid in conv and conv[uid]["nb"] != nb:
                conv[uid].setdefault("duplicates", []).append({"nb": nb, "notebook": title, **src}); continue
            e = conv.setdefault(uid, {"id": uid, "name": name, "nb": nb, "notebook": title, "status": "uploaded",
                                      "snapshot_at": (d.group(1) + "T23:59:59Z") if d else "1970-01-01T00:00:00Z",
                                      "parts": int(mp.group(2)) if mp else 1, "sources": [], "rebuilt": True})
            e["sources"].append(src)
        print("SCANNED", title, "| conversations so far", len(conv), flush=True)
    for nb, s, mp in later:
        base = PART_RE.sub("", s["title"])
        for e in conv.values():
            if e["nb"] == nb and e["name"] == base and e["parts"] == int(mp.group(2)) and len(e["sources"]) < e["parts"]:
                e["sources"].append({"id": s["id"], "title": s["title"]}); break
    L = {"schema": 1, "rebuilt_at": now(), "note": "rebuilt from NotebookLM source contents; snapshot = header date 23:59:59Z",
         "conversations": sorted(conv.values(), key=lambda e: e["id"])}
    save(L, P["ledger"])
    dup = [e["name"] for e in conv.values() if e.get("duplicates")]
    print("REBUILT", len(conv), "conversations | sources read", scanned, "| duplicates in >1 notebook:", dup)

def import_official(src, root):
    if src.lower().endswith(".zip"):
        z = zipfile.ZipFile(src); name = next(n for n in z.namelist() if n.endswith("conversations.json"))
        data = json.loads(z.read(name).decode("utf-8"))
    else:
        data = lj(src)
    out = []
    for c in data:
        msgs = c.get("chat_messages", []) or []
        by = {m.get("uuid"): m for m in msgs}
        leaf = c.get("current_leaf_message_uuid")
        if leaf in by and any("parent_message_uuid" in m for m in msgs):
            chain, cur = [], by.get(leaf)
            while cur: chain.insert(0, cur); cur = by.get(cur.get("parent_message_uuid"))
        else:
            chain = sorted(msgs, key=lambda m: m.get("created_at", ""))
        nm = c.get("name") or "（未命名對話）"
        proj = (c.get("project") or {}).get("name") if isinstance(c.get("project"), dict) else None
        t = f'# {nm}\n- 專案：{proj or "未知"}\n- 最後更新：{c.get("updated_at", "")[:10]}\n- 連結：https://claude.ai/chat/{c["uuid"]}\n'
        for m in chain:
            txt = "\n".join(x.get("text", "") for x in (m.get("content") or []) if x.get("type") == "text") or m.get("text", "")
            att = "\n".join(f'【附件：{a.get("file_name", "")}】\n{a.get("extracted_content", "")}' for a in (m.get("attachments") or []))
            t += f'\n## {"🙋 使用者" if m.get("sender") == "human" else "🤖 Claude"}\n' + (att + "\n" if att else "") + f"{txt}\n"
        out.append({"id": c["uuid"], "name": nm, "updated_at": c.get("updated_at", ""), "project": proj or "未知",
                    "msgs": len(chain), "text": t})
    dst = os.path.join(paths(root)["exports"], f'claude_official_{datetime.date.today():%Y%m%d}.json')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False)
    print("IMPORTED", len(out), "conversations ->", dst)

def delete_each(srcs):
    """Delete sources ONE AT A TIME (實測 2026-12-08: a multi-id `nlm source delete` failed as a whole
    when the ids were in different notebooks). Returns (deleted, still_pending)."""
    gone, left = [], []
    for s in srcs:
        rc, out = run(["source", "delete", s["id"], "--confirm"])
        (gone if rc == 0 else left).append(s)
        if rc != 0: print("FAIL delete source", s.get("title"), s["id"], out[-200:])
    return gone, left

# ---- web-UI markup cleanup, shared by chatgpt_sync.py and gemini_sync.py (moved here in 2.6) ----
# Both ChatGPT and Gemini (實測 2026-12-08: 69/551 and 69/746 chats) put GenUI markup in model replies.
# Apply ONLY to model replies, never to the user's own text.
# ---- "GenUI" markup (2026): <box>, <row>, <card>, <Cite/>, {#each …} … in assistant text ----
# NotebookLM gets plain text: keep the words and data, drop layout, citations, widgets and scripts.
# Fenced ``` code is never touched (it may hold real XML/SVG/JSX).
GENUI_HINT = re.compile(r"<(box|row|grid|card|Cite|MemoryCite|FileCite|Entity|AsyncImage|CodeBlock|list-item|table-row|table-cell|caption|badge|icon|divider|radio-group|GenUI)\b|<Link\s+(url|title)=|<(text|title)\s+\w+=|\{#each |\{@(body|const|html)\b")
_LAYOUT = ("box|row|col|column|columns|stack|grid|grid-item|card|caption|title|text|badge|label|list|list-item|"
           "divider|spacer|icon|chip|tag|callout|section|header|footer|radio-group|radio|checkbox|slider|select|option|"
           "input|textarea|form|field|tabs|tab|accordion|details|summary|Bold|Text|List|Table|Link|Image|image|svg|g|path|rect|circle|line")
def _genui_plain(t):
    t = re.sub(r"<CodeBlock\b([^>]*)>\n?(.*?)\n?</CodeBlock>",
               lambda m: "```" + (re.search(r'language="([^"]*)"', m.group(1)) or [None, ""])[1] + "\n" + m.group(2) + "\n```", t, flags=re.S)
    t = re.sub(r"<svg\b.*?</svg>", "【圖示（未匯入）】", t, flags=re.S)
    t = re.sub(r"<(Cite|MemoryCite|FileCite)\b[^>]*/>", "", t)
    t = re.sub(r"<Link\b[^>]*?url=\"([^\"]*)\"[^>]*?title=\"([^\"]*)\"[^>]*/>", r"[\2](\1)", t)
    t = re.sub(r"<Link\b[^>]*?title=\"([^\"]*)\"[^>]*?url=\"([^\"]*)\"[^>]*/>", r"[\1](\2)", t)
    t = re.sub(r"<Link\b[^>]*?url=\"([^\"]*)\"[^>]*/>", r"\1", t)
    t = re.sub(r"<Entity\b[^>]*?value=\"([^\"]*)\"[^>]*/>", r"\1", t)
    t = re.sub(r"<AsyncImage\b[^>]*?query=\"([^\"]*)\"[^>]*/>", r"【圖片（未匯入）：\1】", t)
    t = re.sub(r"<AsyncImage\b[^>]*/>", "【圖片（未匯入）】", t)
    t = re.sub(r"<Entity\b[^>]*/>", "", t)                                  # value={turn…} = a search result we do not have
    t = re.sub(r"\{@(?:body\s+)?const\s+\w+\s*=\s*(\[.*?\])\s*;?\s*\}", lambda m: "資料：" + m.group(1), t, flags=re.S)   # quiz / list data: keep
    t = re.sub(r"^[ \t]*\{@(body|const|html|debug)\b[^\n]*\}[ \t]*$", "", t, flags=re.M)   # widget state code (useState …): drop
    t = re.sub(r"\{turn\w+(\.\w+)*\}", "", t)                               # {turn123product7.title} etc.
    t = re.sub(r"<button\b[^>]*>(.*?)</button>", "", t, flags=re.S)
    # {#each [data] as item} … {/each}: keep the data, drop the drawing
    # "as item", "as item, i", "as [a, b]", "as item (key)" — the old pattern only knew "as item" and the fallback below
    # then deleted the whole literal list (data loss found 2026-12-08 by checking that every plain line survived)
    t = re.sub(r"\{#each\s+(\[.*?\])\s+as\b[^}]*\}.*?\{/each\}", lambda m: "資料：" + m.group(1), t, flags=re.S)
    t = re.sub(r"\{#each\s+(\[.*?\])\s+as\b[^}]*\}", lambda m: "資料：" + m.group(1), t, flags=re.S)   # no {/each}: still keep the data
    t = re.sub(r"\{#(if|each|await)[^}]*\}|\{:(else|then|catch)[^}]*\}|\{/(if|each|await)\}", "", t)
    # tables: one cell per line -> | a | b |
    def _row(m):
        cells = re.findall(r"<table-cell\b[^>]*>(.*?)</table-cell>", m.group(1), flags=re.S)
        cells = [" ".join(x.split()) for x in cells]
        return "| " + " | ".join(cells) + " |\n"
    t = re.sub(r"<table-row\b[^>]*>(.*?)</table-row>", _row, t, flags=re.S)
    t = re.sub(r"</?(table|table-head|table-body)\b[^>]*>", "", t)
    t = re.sub(r"<list-item\b[^>]*>", "- ", t)
    t = re.sub(r"<(" + _LAYOUT + r")\b[^>\n]*?/>", "", t)            # self-closing layout tags
    t = re.sub(r"</?(" + _LAYOUT + r")\b[^>\n]*>", "", t)            # open / close layout tags
    t = re.sub(r"\{(item|row|x|i|d)\.[^{}]*\}|\{`[^`]*`\}|\{[A-Za-z_]\w*\}|\{new Date\(\)[^{}]*\}", "", t)   # leftover template expressions
    lines = [ln.strip() for ln in t.split("\n")]
    t = "\n".join(lines)
    return re.sub(r"\n{3,}", "\n\n", t)   # no .strip(): the newline before a ``` fence must survive (bug found 2026-12-08)

def clean_genui(t):
    if not t or not GENUI_HINT.search(t): return t
    parts = re.split(r"(```.*?```)", t, flags=re.S)                 # leave fenced code alone
    # markup OUTSIDE code decides (an <svg><text …> inside a code block is not a reason); then every non-code piece is cleaned
    if not any(GENUI_HINT.search(p) for p in parts if not p.startswith("```")): return t
    out = "".join(p if p.startswith("```") else _genui_plain(p) for p in parts)
    return out if out.strip() else ""

# ---- ChatGPT inline marks: private-use characters U+E200..U+E206 around cite / entity / url / image_group … ----
# Shape: \ue200<kind>\ue202<payload>[\ue202<payload2>]\ue201 , or \ue200memcite\ue201 ; \ue203 … \ue204 \ue206 mark cited spans.
# Found 2026-12-08 by claude_sync.py lint in 85/551 chats AFTER the GenUI cleanup (cite 1384, genui 745, filecite 404, entity 221 …).
MARK_RE = re.compile("\ue200(\\w+)(?:\ue202(.*?))?\ue201", re.S)
def _mark(m):
    kind, pay = m.group(1), m.group(2) or ""
    bits = pay.split("\ue202")
    def js(x):
        try: return json.loads(x)
        except Exception: return None
    if kind == "entity":
        v = js(pay); return v[1] if isinstance(v, list) and len(v) > 1 and isinstance(v[1], str) else ""
    if kind == "url" and len(bits) >= 2: return f"[{bits[0]}]({bits[1]})"
    if kind == "image_group":
        q = (js(pay) or {}).get("query") if isinstance(js(pay), dict) else None
        return "【圖片（未匯入）：" + "、".join(q) + "】" if isinstance(q, list) and q else "【圖片（未匯入）】"
    if kind == "product":
        v = js(pay); return v[1] if isinstance(v, list) and len(v) > 1 and isinstance(v[1], str) else ""
    if kind == "products":
        v = js(pay) or {}; sel = v.get("selections") if isinstance(v, dict) else None
        return "、".join(x[1] for x in sel if isinstance(x, list) and len(x) > 1) if isinstance(sel, list) else ""
    if kind == "video": return f"【影片：{bits[0]}】" if bits[0] else ""
    if kind == "visualize": return "【互動圖表（未匯入）】"
    if kind == "genui":   # citation / refs / ref / suggest_automation: drop; ask_user_input: the questions are real content
        v = js(pay); q = (v.get("ask_user_input") or {}).get("questions") if isinstance(v, dict) else None
        if isinstance(q, list):
            return "\n".join(f"【ChatGPT 提問】{x.get('question', '')}" + (f"（選項：{'／'.join(map(str, x.get('options') or []))}）" if x.get("options") else "")
                             for x in q if isinstance(x, dict))
        return ""
    return ""          # cite, filecite, memcite, genui (citation / suggest_automation …), anything new: drop
# older variant: the private-use chars already turned into U+FFFD: "\ufffdcite\xa0turn0search1\xa0"
FFFD_CITE_RE = re.compile(r"\ufffd\s*(?:cite|filecite|navlist)\s*(?:turn\d+[a-z]+\d+\s*)+")
def clean_marks(t):
    if not t or not re.search("[\ue200-\ue206\ufffd]", t): return t
    parts = re.split(r"(```.*?```)", t, flags=re.S)
    return "".join(re.sub("[\ue203\ue204\ue206]", "", p) if p.startswith("```")       # cited-span marks can sit inside code
                   else re.sub("[\ue200-\ue206]", "", FFFD_CITE_RE.sub("", MARK_RE.sub(_mark, p))) for p in parts)

def clean_markup(t):
    """GenUI tags + private-use inline marks -> plain text. Fenced ``` code is left alone."""
    return clean_marks(clean_genui(t))

# ---- lint: did web-UI markup leak into the text? (lesson 2026-12-08: 69/551 ChatGPT chats had GenUI tags,
# found only by reading uploaded sources). Checks text OUTSIDE ``` fences; real code inside fences is fine.
LINT_RE = re.compile(
    r"<(box|row|col|grid|card|Cite|MemoryCite|FileCite|Entity|AsyncImage|CodeBlock|list-item|table-row|table-cell|"
    r"badge|divider|radio-group|GenUI)\b[^>]*>|</(box|row|grid|card|CodeBlock|list-item|table-row)>|<Link\s+(url|title)="
    r"|\{#each |\{/each\}|\{@(body|const|html)\b|\{turn\d"
    r"|[\ue200-\ue206]|\bcite\u2060?turn\d|turn\d+(search|news|view|fetch)\d+"
    r"|googleusercontent\.com/immersive_entry_chip")
FENCE_RE = re.compile(r"```.*?(```|\Z)", re.S)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")   # 2026-12-11: discussing `<box>` in inline code was flagged as leftover markup
def lint_scan(X, min_hits=5):
    bad = []
    for x in X:
        t = INLINE_CODE_RE.sub("", FENCE_RE.sub("", x.get("text") or ""))   # a chat that DISCUSSES `<box>` is not leftover markup
        hits = [m.group(0) for m in LINT_RE.finditer(t)]
        if len(hits) >= min_hits: bad.append((x, hits))
    return bad
def lint(path, max_ratio):
    X = lj(path); bad = lint_scan(X)
    ratio = len(bad) / max(len(X), 1)
    for x, h in sorted(bad, key=lambda b: -len(b[1]))[:15]:
        print(f'MARKUP {len(h):4} {x["id"][:12]} {x["name"][:40]} | e.g. {", ".join(sorted(set(h))[:4])}')
    print(f"LINT {len(bad)}/{len(X)} conversations with >=5 leftover markup hits ({ratio:.1%}), limit {max_ratio:.0%}")
    if ratio > max_ratio:
        print("STOP: fix the converter (see SKILL.md 'markup cleanup'), re-convert, lint again. Do not upload this export.")
        sys.exit(1)
    print("LINT OK" + (" (a few flagged ones: open them and decide)" if bad else ""))

# ---- dupes: the same conversation coming in through two sources (實測 2026-12-08: 482 of 746 Gemini chats were
# word-for-word copies of ChatGPT chats, all dated 2026-12-04 — most likely the user's ChatGPT history imported into Gemini)
def _body_key(t, n=600):
    t = re.sub(r"^#[^\n]*\n(- [^\n]*\n)*", "", t or "")                 # header block
    t = re.sub(r"## [^\n]*\n", "", t)                                     # speaker lines (labels differ per source)
    return re.sub(r"\s+", "", t)[:n]
def dupes(path, others):
    X = lj(path); seen = {}
    for o in others:
        for y in lj(o):
            k = _body_key(y.get("text"))
            if len(k) >= 50: seen.setdefault(k, y)
    hit = [(x, seen[_body_key(x.get("text"))]) for x in X if _body_key(x.get("text")) in seen]
    for x, y in hit[:15]: print(f'DUPE {x["id"][:14]} {x["name"][:30]} == {y["id"][:14]} {y["name"][:30]}')
    print(f"DUPES {len(hit)}/{len(X)} conversations in {os.path.basename(path)} have the same opening text as one in the other export(s)")
    out = path[:-5] + ".dupes.json"; json.dump({x["id"]: y["id"] for x, y in hit}, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("IDS", out, "-> ask the user: keep both / skip these / remove the other copy (deleting needs a yes)")

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "doctor": return doctor()
    if cmd == "dupes" and len(sys.argv) > 3: return dupes(sys.argv[2], [a for a in sys.argv[3:] if not a.startswith("--")])
    if cmd == "lint" and len(sys.argv) > 2: return lint(sys.argv[2], float(arg("--max-ratio") or 0.02))
    if cmd in ("init", "rebuild-ledger", "import-official"):
        root = arg("--root") or ROOT or default_new_root()
        if cmd == "init": return init(root)
        if not NLM and cmd != "import-official": sys.exit("STOP: nlm not found. Run doctor for the fix.")
        if cmd == "rebuild-ledger": return rebuild(root, "--force" in sys.argv)
        return import_official(sys.argv[2], root)
    if not NLM: sys.exit("STOP: nlm not found. Run: python claude_sync.py doctor")
    if not ROOT or not os.path.exists(paths(ROOT)["ledger"]):
        sys.exit(f"STOP: no ledger found ({ROOT or 'no data root'}). Do NOT treat everything as new (would re-upload all).\n"
                 "Run: python claude_sync.py doctor  -> then rebuild-ledger (or init for a first-time setup).")
    P = paths(ROOT); LEDGER = P["ledger"]
    L = lj(LEDGER); idx = {e["id"]: e for e in L["conversations"]}

    if cmd == "known":
        g = {}
        for e in L["conversations"]:
            if e["status"] != "failed": g.setdefault(e["snapshot_at"], []).append(e["id"][:8])
        print(json.dumps({k: " ".join(v) for k, v in g.items()})); return

    if cmd == "plan":
        X = lj(sys.argv[2]); titles = notebooks(); assign = {}
        for x in X:
            e = idx.get(x["id"])
            if e is None or e["status"] == "failed": st = "NEW"
            elif x["updated_at"] > e["snapshot_at"]: st = "CHANGED"
            else: st = "UNCHANGED"
            if x.get("msgs", 1) == 0: st += "(EMPTY)"
            nb = (e or {}).get("nb", "")
            assign[x["id"]] = {"name": x["name"], "status": st, "nb": nb, "notebook": titles.get(nb, "")}
            if not st.startswith("UNCHANGED"):
                print(f'{st:10} {x["id"][:8]} {x["name"]} -> {titles.get(nb, "?? 待分類")}')
        out = sys.argv[2][:-5] + ".assign.json"
        json.dump({"conversations": assign, "notebooks": {v: k for k, v in titles.items()}},
                  open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("SUMMARY", {s: sum(1 for a in assign.values() if a["status"].startswith(s)) for s in ("NEW", "CHANGED", "UNCHANGED")})
        print("ASSIGN TEMPLATE", out); return

    if cmd == "assign":
        # classification.json: {conversation id (with or without gem-/gpt- prefix): notebook title, or "SKIP"}
        ap, cp, create = sys.argv[2], sys.argv[3], "--create" in sys.argv
        A, C = lj(ap), lj(cp)
        def look(cid):
            if cid in C: return C[cid]
            for p in ("gem-", "gpt-"):
                if cid.startswith(p) and cid[len(p):] in C: return C[cid[len(p):]]
        titles = notebooks(); by_title = {v: k for k, v in titles.items()}
        keep, out, skip, bad = {}, {}, [], []
        for cid, a in A["conversations"].items():
            st, t = a.get("status", ""), look(cid)
            if t is None and (st.startswith("UNCHANGED") or "EMPTY" in st): keep[cid] = a; continue
            if t is None and st.startswith("CHANGED") and a.get("nb") in titles: keep[cid] = a; continue
            if t is None: bad.append(cid)
            elif t in ("SKIP", "（建議不匯入）", "（不匯入）"): skip.append(cid)
            else: out[cid] = (a, t)
        if bad: sys.exit(f"STOP: {len(bad)} conversations have no classification; nothing saved. First: {bad[:5]}")
        if not out and not keep: sys.exit("STOP: nothing to assign; nothing saved")
        need = sorted({t for _, t in out.values()} - set(by_title))
        if need:
            if not create: sys.exit(f"STOP: notebooks not found (ask the user, then rerun with --create): {need}")
            if len(titles) + len(need) > 95:
                sys.exit(f"STOP: {len(titles)} + {len(need)} new notebooks > 95 (limit ~100). Ask the user which categories to merge.")
            for t in need:
                rc, o = run(["notebook", "create", t])
                if rc != 0: sys.exit(f"STOP: creating {t} failed: {o[-200:]}")
                print("CREATED", t, flush=True)
            titles = notebooks(); by_title = {v: k for k, v in titles.items()}
        A["conversations"] = {**keep, **{cid: {**a, "nb": by_title[t], "notebook": t} for cid, (a, t) in out.items()}}
        A["skipped"] = skip
        tmp = ap + ".tmp"; json.dump(A, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, ap)
        print("ASSIGNED", len(out), "| KEPT", len(keep), "| SKIPPED", len(skip))
        for k, v in collections.Counter(t for _, t in out.values()).most_common(): print(f"{v:5} {k}")
        return

    if cmd == "upload":
        X = lj(sys.argv[2]); A = lj(sys.argv[3])["conversations"]; delete_old = "--delete-old" in sys.argv
        # --reupload id1,id2,…: upload these again even if unchanged (e.g. the converter got better);
        # their old sources go to pending_delete exactly like a CHANGED conversation (deleted only with --delete-old or delete-pending)
        force = set(filter(None, (arg("--reupload") or "").split(",")))
        unknown = force - {x["id"] for x in X}
        if unknown: sys.exit(f"STOP --reupload ids not in the export: {sorted(unknown)[:5]}")
        limit = int(arg("--limit") or 0)   # upload only the first N, then stop: read them in NotebookLM before the full run
        if "--skip-lint" not in sys.argv:
            bad = lint_scan(X)
            if len(bad) / max(len(X), 1) > 0.02:
                sys.exit(f"STOP lint: {len(bad)}/{len(X)} conversations still carry web-UI markup. Run: python claude_sync.py lint {sys.argv[2]}\n"
                         "(--skip-lint only if the user has looked at the flagged ones and accepts them)")
        attempted = 0
        titles = notebooks(); day = datetime.date.today().strftime("%Y%m%d")
        os.makedirs(os.path.join(P["md"], day), exist_ok=True)
        for x in X:
            a = A.get(x["id"]); e = idx.get(x["id"])
            if not a: continue
            if e and x["updated_at"] <= e["snapshot_at"] and e["status"] in ("uploaded", "skipped_empty", "removed_dupe") and x["id"] not in force:
                continue
            if x.get("msgs", 1) == 0:
                ne = {"id": x["id"], "name": x["name"], "status": "skipped_empty", "snapshot_at": x["updated_at"], "via": "sync"}
                idx[x["id"]] = ne; L["conversations"] = list(idx.values()); save(L, LEDGER); print("EMPTY", x["name"]); continue
            if limit and attempted >= limit:
                print(f"LIMIT {limit} reached: open these in NotebookLM and check them before running without --limit"); break
            attempted += 1
            nb = a["nb"]
            if nb not in titles:
                print("FAIL no/unknown notebook", x["name"], nb); continue
            body = x["text"].split("\n", 1)
            text = body[0] + f"\n- 分類：{titles[nb]}\n" + (body[1] if len(body) > 1 else "")
            parts = [text[i:i + CHUNK] for i in range(0, len(text), CHUNK)] or [text]
            before = sources(nb)
            if before is None: print("FAIL cannot list", titles[nb]); continue
            before = {s["id"] for s in before}; ok = True
            for n, chunk in enumerate(parts, 1):
                suffix = f"（第{n}部分，共{len(parts)}部分）" if len(parts) > 1 else ""
                if n > 1: chunk = f'# {x["name"]}{suffix}\n\n（接續上一部分）\n\n' + chunk
                fn = os.path.join(P["md"], day, f'{safe(x["name"])}_{x["id"][:8]}{"_p%d" % n if len(parts) > 1 else ""}.md')
                open(fn, "w", encoding="utf-8").write(chunk)
                rc, out = run(["source", "add", nb, "--file", fn, "--title", x["name"] + suffix, "--wait", "--wait-timeout", "300"])
                if rc != 0: ok = False; print("FAIL add", x["name"], out[-200:].replace("\n", " ")); break
            after = sources(nb) or []
            new = [{"id": s["id"], "title": s["title"]} for s in after if s["id"] not in before]
            ne = dict(e or {}); ne.update({"id": x["id"], "name": x["name"], "nb": nb, "notebook": titles[nb],
                                           "parts": len(parts), "chars": len(x["text"]), "via": "sync"})
            if not ok or len(new) != len(parts):
                ne["last_error"] = f"{now()} upload incomplete ({len(new)}/{len(parts)})"
                ne.setdefault("orphan_sources", []).extend(new)
                if not e: ne.update({"status": "failed", "snapshot_at": "1970-01-01T00:00:00Z"})
                idx[x["id"]] = ne; L["conversations"] = list(idx.values()); save(L, LEDGER); continue
            old = (e or {}).get("sources", []) if (e or {}).get("status") == "uploaded" else []
            ne.update({"status": "uploaded", "snapshot_at": x["updated_at"], "sources": new, "uploaded_at": now()})
            ne.pop("last_error", None)
            if old:
                hist = ne.setdefault("history", [])
                if delete_old:
                    gone, left = delete_each(old)
                    if gone: hist.append({"replaced_at": now(), "deleted_old": gone})
                    if left: ne["pending_delete"] = ne.get("pending_delete", []) + left; print("WARN delete old failed", x["name"], len(left))
                else:
                    ne["pending_delete"] = ne.get("pending_delete", []) + old
                    hist.append({"replaced_at": now(), "old_pending": old})
            idx[x["id"]] = ne; L["conversations"] = list(idx.values()); save(L, LEDGER)
            print(("REPLACED " if old else "NEW ") + titles[nb], "|", x["name"], f"({len(parts)} part)", flush=True)
        print("DONE"); return

    if cmd == "remove-dupes" and len(sys.argv) > 2:
        want = [i for i in re.split(r"[,\s]+", open(sys.argv[2], encoding="utf-8-sig").read()) if i]
        todo = [idx[i] for i in want if i in idx and idx[i]["status"] == "uploaded"]
        print(f"REMOVE-DUPES {len(todo)} of {len(want)} ids are uploaded ({sum(len(e.get('sources', [])) for e in todo)} sources)")
        if "--yes" not in sys.argv:
            for e in todo[:10]: print("WOULD DELETE", e["name"], [s["id"][:8] for s in e.get("sources", [])])
            print("DRY RUN: add --yes after the user said yes"); return
        n = 0
        for e in todo:
            gone, left = delete_each(e.get("sources", []))
            e.setdefault("history", []).append({"deleted_at": now(), "deleted_dupe": gone})
            if left: e["sources"] = left; print("FAIL", e["name"], len(left))
            else: e["status"] = "removed_dupe"; e["sources"] = []; n += 1
            save(L, LEDGER)
        print(f"REMOVED {n}/{len(todo)} conversations"); return
    if cmd in ("pending", "delete-pending"):
        todo = [(e, s) for e in L["conversations"] for s in e.get("pending_delete", [])]
        for e, s in todo: print("PENDING", e["name"], "|", s["title"], s["id"])
        if cmd == "delete-pending" and todo:
            for e in L["conversations"]:
                if e.get("pending_delete"):
                    gone, left = delete_each(e.pop("pending_delete"))
                    if gone: e.setdefault("history", []).append({"deleted_at": now(), "deleted_old": gone})
                    if left: e["pending_delete"] = left; print("FAIL delete", e["name"], len(left))
            save(L, LEDGER)
        print("PENDING COUNT", len(todo)); return
    print(__doc__)

if __name__ == "__main__":
    main()

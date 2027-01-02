"""Claude / ChatGPT / Gemini / Antigravity -> NotebookLM incremental sync (ledger based).  VERSION 2.18.0
Same commands on Windows, macOS and Linux: everything OS-specific is inside this file (2.7).
Runs under any agent that can run commands on the user's computer (Claude, Antigravity, ChatGPT Work local…) (2.8).
  snippet <claude|chatgpt|gemini> [--auto-download] [--selftest-only] [--as-function]
                                                   write the browser script with KNOWN already filled in
                                                   -> <root>/scratch/<source>_snippet_ready.js (run it in the logged-in page)
                                                   --as-function (2.9.3): <source>_snippet_fn.js, one async function for a
                                                   "run a function in the page" tool (Chrome DevTools MCP evaluate_script)
  sync-chrome [--port 9222] [--chrome PATH] [--launcher-only] | sync-chrome --mcp-config | --status | --stop
                                                   (2.9.3) start / stop a Chrome with its own sync-only profile
                                                   (<root>/chrome-sync-profile) and remote debugging on 127.0.0.1:<port>,
                                                   for Chrome DevTools MCP --browser-url (no per-connection prompt)
                                                   --status (2.11): only looks, never starts anything
  sync-chrome --hold [--minutes 120] [--port 9222]  (2.13) the default for Antigravity: start that Chrome and keep this command running until the Chrome is
                                                   closed, `sync-chrome --stop` is run, or the time is up; then close it. For
                                                   agents that close what a command started when the command ends
  find-download <claude|chatgpt|gemini> [--dir D] [--since-min 240]
                                                   newest file the snippet downloaded -> <root>/exports/<source>/ (+ sha256)
  doctor                                          environment check; run the copy inside the skill folder and it also says
                                                   whether <root>/sync is older or newer than the skill (fix_scripts)
  setup-nlm [--apply] [--clean-old]               (2.18) cross-agent nlm setup: dry-run plan by default; with --apply installs nlm outside
                                                   Windows AppData (UV_TOOL_DIR + UV_PYTHON_INSTALL_DIR + --python-preference only-managed)
                                                   so Claude Desktop (MSIX) and Antigravity share one copy; --clean-old removes stale shadows
  sbom [--out DIR]                                (2.15) generate a local CycloneDX 1.5 SBOM (sbom-local.cdx.json) and human-readable
                                                   Excel workbook (sbom-local.xlsx) of this machine's installed nlm, openpyxl, MCP and scripts
  init [--root DIR] [--lang en|zh-TW] [--force]    first setup, or copy newer scripts over (never older ones unless --force)
  state-pull [git_repo] [--root DIR] [--force] [--no-git]
                                                   (2.17) Mode B multi-PC sync: pull shared ledger & policy from your Private Git Repo (remembers repo locally)
  state-push [git_repo] [--root DIR] [--host NAME] [--force] [--no-git]
                                                   (2.17) Mode B multi-PC sync: push updated ledger & sanitized policy to your Private Git Repo (stops on divergence)
  rebuild-ledger [--root DIR] [--force] [--allow-unreadable]
                                                   stops, keeping the old ledger, if any notebook or source cannot be read;
                                                   removed duplicates, empty and skipped chats are carried over from the old ledger
  known | import-official <zip|json>
  bg <command> [args…] [--name N] [--no-keep-awake]  run any command of this file (or "gemini_sync.py …" /
                                                   "chatgpt_sync.py …") detached in the background; log + status in
                                                   <root>/scratch/bg/. Keeps the computer from sleeping while it runs.
  bg-status [name] [--lines 15]                    running / done / died, exit code, last log lines
  nlm <args…> [--out FILE]                        run nlm (found even when it is not on PATH), e.g. nlm source list <nb> --json
                                                   --out: write nlm's output to FILE as UTF-8 (2.9; never use the shell's > / Out-File:
                                                   PowerShell re-decodes it with the console code page, e.g. cp950, and breaks Chinese)
  sha256 <file>…                                  same hash on every OS (no Get-FileHash / shasum / sha256sum)
  lint <export.json> [--max-ratio 0.02]          leftover web-UI markup (GenUI tags, templates, cite marks)?
  dupes <export.json> <other_export.json>...     same conversation already in another source's export? (ids -> <export>.dupes.json)
  plan <export.json> | assign <assign.json> <classification.json> [--create]
                                                   (2.12) chats classified as "SKIP" are remembered: they are not fetched or
                                                   listed again until the user continues them
  skips | unskip <id>… | unskip --all              (2.12) list the remembered skips / forget them (the chats count as new again)
  upload <export.json> <assign.json> [--limit N] [--delete-old --yes] [--reupload id1,id2] [--skip-lint]
  pending | delete-pending --yes                   (2.8: deleting needs --yes, after the user said yes; 2.14: deletes only what the previous pending / dry-run listed)
  leftovers [--yes]                               (2.11) sources that failed uploads left behind, checked against NotebookLM itself;
                                                   --yes deletes the ones the previous plain `leftovers` run listed
  remove-dupes <ids.txt> [--yes]                  delete the NotebookLM sources of these conversations one by one and mark
                                                   them removed_dupe (sync skips them until they change); no --yes = dry run
Data root: --root > env CLAUDE_SYNC_ROOT > first <drive>:\\Data\\Claude (or ~/Data/Claude) that has a ledger.
Options may stand anywhere, as "--limit 3" or "--limit=3"; an unknown command or option stops before anything is done (2.11).
Paths may be written with "/" on every OS (Python accepts D:/Data/Claude on Windows).
"""
import errno, json, os, re, subprocess, sys, csv, datetime, shutil, string, zipfile, collections, platform, hashlib, time, glob, sysconfig, tempfile, locale, uuid
VERSION = "2.18.0"
SKILL_VERSION = "4.4.2"   # the whole package (SKILL.md, plugin.json, README badge): doctor / init compare this, tests keep them equal
MIN_NLM_VERSION = "0.21.5"
CHROME_DEVTOOLS_MCP = "chrome-devtools-mcp@1.17.0"
LEDGER_REL = os.path.join("claude-chats-all", "uploaded_ledger.json")
CHUNK = 400000
env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
# Print UTF-8 whatever the console is (Windows cp950 / PowerShell): no PYTHONIOENCODING tricks needed by the caller.
for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
OS = {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")
safe = lambda s: re.sub(r'[\\/:*?"<>|\r\n\t]', "_", s).strip()[:60] or "untitled"
now = lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
PART_RE = re.compile(r"(?:（第(\d+)部分，共(\d+)部分）| \(part (\d+) of (\d+)\))$")
def part_of(title):
    """'… (part 2 of 3)' / '…（第2部分，共3部分）' -> (2, 3); None for a source that is not split."""
    m = PART_RE.search(title)
    return (int(m.group(1) or m.group(3)), int(m.group(2) or m.group(4))) if m else None
UPDATED_RE = re.compile(r"(?:最後更新：|Last updated: )(\d{4}-\d{2}-\d{2})")   # header line of every source, in either language
DEFAULT_PREFIXES = ["Claude｜", "ChatGPT｜", "Gemini｜", "Antigravity｜", "AI｜"]   # 2.8: overridable in policy.json "owned_notebook_prefixes"
DEFAULT_CATEGORIES = [   # 2.8: a generic starting point; the user's own list lives in policy.json "categories"
    {"name": "工作與專案", "covers": "工作任務、專案、會議、報告、主管與同事溝通"},
    {"name": "程式與技術", "covers": "寫程式、除錯、系統架構、雲端、資料庫、IT 維運"},
    {"name": "AI 與工具", "covers": "AI 使用技巧、提示詞、各種軟體與自動化工具"},
    {"name": "學習與研究", "covers": "課程、考試、證照、讀書筆記、知識性問題"},
    {"name": "寫作與溝通", "covers": "文章、翻譯、Email、簡報文字、潤稿"},
    {"name": "商業與理財", "covers": "投資、記帳、職涯、創業、市場分析"},
    {"name": "生活與興趣", "covers": "旅遊、美食、居家、3C、娛樂、運動"},
    {"name": "健康與個人", "covers": "健康、心理、感情、家庭（敏感，單獨一本方便整本刪除）"},
]

DEFAULT_CATEGORIES_EN = [
    {"name": "Work & projects", "covers": "work tasks, projects, meetings, reports, talking with managers and colleagues"},
    {"name": "Programming & tech", "covers": "coding, debugging, system architecture, cloud, databases, IT operations"},
    {"name": "AI & tools", "covers": "using AI, prompting, software and automation tools"},
    {"name": "Learning & research", "covers": "courses, exams, certifications, study notes, knowledge questions"},
    {"name": "Writing & communication", "covers": "articles, translation, email, slide text, editing"},
    {"name": "Business & money", "covers": "investing, budgeting, career, starting a business, market analysis"},
    {"name": "Life & hobbies", "covers": "travel, food, home, gadgets, entertainment, sport"},
    {"name": "Health & personal", "covers": "health, mental health, relationships, family (sensitive: its own notebook, easy to delete as a whole)"},
]
SKIP_WORDS = ("SKIP", "（建議不匯入）", "（不匯入）", "(skip)")   # what a classification may say instead of a notebook title

# ---- 2.10: the words this skill writes into sources and tables, in the user's language ----
# Key = the Traditional Chinese text (the original, still byte-identical for zh-TW); value = English.
EN = {
    "（未命名對話）": "(untitled chat)", "未知": "unknown", "無專案": "no project", "未命名": "untitled",
    "專案": "Project", "裝置": "Device", "工作區": "Workspace", "最後更新": "Last updated", "連結": "Link", "分類": "Category", "來源": "Source", "對話期間": "Chat period",
    "- {}：{}\n": "- {}: {}\n", "🙋 使用者": "🙋 User", "🙋 使用者（{}）": "🙋 User ({})",
    "（第{}部分，共{}部分）": " (part {} of {})", "（接續上一部分）": "(continued from the previous part)",
    "【附件：{}】": "[Attachment: {}]", "【附件：{}（檔案內容不在 ChatGPT 匯出裡）】": "[Attachment: {} (its content is not in the ChatGPT export)]",
    "【圖示（未匯入）】": "[icon, not imported]", "【圖片（未匯入）】": "[image, not imported]", "【圖片（未匯入）：{}】": "[image, not imported: {}]",
    "【圖片或媒體（未匯入）】": "[image or media, not imported]", "【影片：{}】": "[video: {}]", "【互動圖表（未匯入）】": "[interactive chart, not imported]",
    "資料：": "Data: ", "、": ", ", "【ChatGPT 提問】{}": "[ChatGPT asked] {}", "（選項：{}）": " (options: {})", "／": " / ",
    "> 引用：{} {}\n> {}": "> Quote: {} {}\n> {}",
    "【建議追問】": "[Suggested next questions]", "【建議追問：{}】": "[Suggested next question: {}]", "{}（{}）": "{} ({})",
    "【互動內容（未匯入）：{}】": "[interactive content, not imported: {}]",
    "【Canvas：{}】": "[Canvas: {}]", "【Canvas 結束】": "[end of Canvas]", "【Canvas：{}（後面有更新版，這裡省略）】": "[Canvas: {} (a newer version follows below)]",
    "【Canvas：{}（內容未取得）】": "[Canvas: {} (content not available)]",
    "ChatGPT 專案（{}）": "ChatGPT project ({})", "自訂 GPT（{}）": "Custom GPT ({})", "Gem（{}）": "Gem ({})", "Gemini 筆記本": "Gemini notebook",
    "（注意：這篇對話可能還有更早的回合沒有抓到）": "(Note: this chat may have earlier turns that were not fetched)",
    "對話名稱": "title", "狀態": "status", "筆記本": "notebook", "來源數": "sources", "快照時間(UTC)": "snapshot (UTC)", "待刪舊來源": "old sources to delete",
}
_LANG = [None]
def norm_lang(x):
    """'zh', 'zh-Hant', 'zh_TW.UTF-8' … -> zh-TW; anything else -> en (the two languages this skill can write)."""
    return "zh-TW" if str(x or "").lower().replace("_", "-").startswith(("zh", "chinese")) else "en"
def system_lang():
    if os.name == "nt":
        try:
            import ctypes
            return "zh-TW" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x04 else "en"
        except Exception: pass
    return norm_lang(next((os.environ[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG") if os.environ.get(k)), None) or locale.getlocale()[0])
def lang():
    """--lang > policy.json "language" > zh-TW for a data folder made before 2.10 (its sources are Chinese) > this computer's language."""
    if _LANG[0] is None:
        pol = os.path.join(paths(ROOT)["sync"], "policy.json") if ROOT else None
        if arg("--lang"): _LANG[0] = norm_lang(arg("--lang"))
        elif ROOT and not os.path.exists(pol) and os.path.exists(paths(ROOT)["ledger"]): _LANG[0] = "zh-TW"
        elif pol and os.path.exists(pol): _LANG[0] = norm_lang(lj(pol).get("language") or "zh-TW")
        else: _LANG[0] = system_lang()
    return _LANG[0]
def T(zh, *a):
    t = EN[zh] if lang() == "en" else zh
    return t.format(*a) if a else t
def head(label, value): return T("- {}：{}\n", T(label), value)

def find_nlm():
    c = [os.environ.get("NLM_EXE"), shutil.which("nlm"),
         os.path.expanduser(os.path.join("~", ".local", "bin", "nlm.exe" if os.name == "nt" else "nlm"))]
    return next((p for p in c if p and os.path.exists(p)), None)
NLM = find_nlm()
UV_TOOL = "notebooklm-mcp-cli"

def appdata_redirect():
    """2.9.4 (Windows): is this process's %APPDATA% silently redirected into an MSIX app's private folder?
    Tested 2026-12-14 under Claude Desktop: the process has NO package identity (GetCurrentPackageFullName says
    "not packaged"), yet a file written to %APPDATA% lands in %LOCALAPPDATA%\\Packages\\Claude_…\\LocalCache\\Roaming.
    Asking Windows is therefore useless; the only reliable test is to write a tiny file and see where it lands.
    Returns the package folder name, or None. The probe file is removed right away."""
    if os.name != "nt" or not os.environ.get("APPDATA") or not os.environ.get("LOCALAPPDATA"): return None
    name = f"nlm_sync_probe_{os.getpid()}.tmp"; probe = os.path.join(os.environ["APPDATA"], name)
    try:
        with open(probe, "w") as fh: fh.write("probe")
        hits = glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "Packages", "*", "LocalCache", "Roaming", name))
        return hits[0].split(os.sep + "Packages" + os.sep, 1)[1].split(os.sep, 1)[0] if hits else None
    except OSError: return None
    finally:
        try: os.remove(probe)
        except OSError: pass

def msix_nlm_copies():
    """2.9.2 (Windows): copies of nlm that live in an MSIX app's private AppData.
    Tested: Claude Desktop for Windows is an MSIX app, so `uv tool install` run from its computer bridge writes
    %APPDATA%\\uv into %LOCALAPPDATA%\\Packages\\<app>\\LocalCache\\Roaming\\uv, while ~/.local/bin/nlm.exe stays on the
    real disk. nlm then works inside that app only; everywhere else it fails with
    'uv trampoline failed to canonicalize script path'."""
    if os.name != "nt" or not os.environ.get("LOCALAPPDATA"): return []
    out = []
    for d in sorted(glob.glob(os.path.join(os.environ["LOCALAPPDATA"], "Packages", "*", "LocalCache", "Roaming", "uv", "tools", UV_TOOL))):
        pkg = d.split(os.sep + "Packages" + os.sep, 1)[1].split(os.sep, 1)[0]
        di = glob.glob(os.path.join(d, "Lib", "site-packages", "notebooklm_mcp_cli-*.dist-info"))
        ver = os.path.basename(di[0])[len("notebooklm_mcp_cli-"):-len(".dist-info")] if di else None
        out.append({"package": pkg, "path": d, "version": ver})
    return out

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
    if os.environ.get("CLAUDE_SYNC_ROOT"):   # 2.10: an explicit choice; never fall back to another drive's data
        return os.environ["CLAUDE_SYNC_ROOT"] if os.path.exists(os.path.join(os.environ["CLAUDE_SYNC_ROOT"], LEDGER_REL)) else None
    return next((r for r in root_candidates() if os.path.exists(os.path.join(r, LEDGER_REL))), None)
def default_new_root():
    return root_candidates()[0]
def arg(name):
    for i, a in enumerate(sys.argv):
        if a == name: return sys.argv[i + 1] if i + 1 < len(sys.argv) else sys.exit(f"STOP: {name} needs a value. Nothing was done.")
        if a.startswith(name + "="): return a[len(name) + 1:]
def parse_args(a, commands):
    """[command, …] -> (files, options), or stop. commands = {name: (min files, max files, {option: type, or None for a switch})}.
    2.11: a mistyped option used to be ignored (`--limit=3` uploaded everything, `sync-chrome --status` started a Chrome)."""
    cmd = a[0]; stop = lambda why: sys.exit(f"STOP: {why}. Nothing was done.")
    if cmd not in commands: stop(f"unknown command {cmd!r}. Commands: {' '.join(sorted(commands))}")
    lo, hi, opts = commands[cmd]; opts = {**opts, "--root": str, "--lang": str}; files, given, i = [], [], 1
    while i < len(a):
        name, eq, val = a[i].partition("="); i += 1
        if not name.startswith("--"): files.append(a[i - 1]); continue
        if name not in opts: stop(f"{cmd} has no option {name}. It takes: {' '.join(sorted(opts))}")
        given.append(name); ty = opts[name]
        if ty is None:
            if eq: stop(f"{name} takes no value")
            continue
        if not eq:
            if i >= len(a) or a[i].startswith("--"): stop(f"{name} needs a value")
            val = a[i]; i += 1
        try: ty(val)
        except ValueError: stop(f"{name} needs a number, not {val!r}")
        given.append(val)
    if len(files) < lo or (hi is not None and len(files) > hi):
        stop(f"{cmd} needs {lo if lo == hi else f'at least {lo}' if hi is None else f'{lo} to {hi}'} file(s) or name(s), got {len(files)}: {files}")
    return files, given
def check_args(commands):
    """Validate this command line and return its files; sys.argv becomes command, files, options, whatever order they were typed in."""
    if len(sys.argv) > 1 and (sys.argv[1] in ("-h", "--help", "help") or sys.argv[1] in commands and "--help" in sys.argv): sys.argv[1:] = []
    if len(sys.argv) < 2: return []
    files, given = parse_args(sys.argv[1:], commands); sys.argv[2:] = files + given
    return files
ROOT = arg("--root") or find_root()

def run(a, timeout=600):
    try: p = subprocess.run([NLM] + a, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=timeout)
    except subprocess.TimeoutExpired: return 124, f"timeout after {timeout} s: nlm {' '.join(a[:2])}"
    return p.returncode, (p.stdout or "") + (p.stderr or "")
RETRY_WAIT = float(os.environ.get("CLAUDE_SYNC_RETRY_WAIT", "5"))
def retry(fn, ok, tries=3):
    """Call fn until ok(result); NotebookLM answers 503 now and then. Returns the last result either way."""
    for i in range(tries):
        r = fn()
        if ok(r) or i == tries - 1: return r
        time.sleep(RETRY_WAIT * (i + 1))
def rt(p):
    """Read a text file whatever wrote it: UTF-8, UTF-8 with BOM (Notepad / Excel), or UTF-16
    (PowerShell 5 `>` redirect, e.g. `nlm notebook list --json > nb.json`)."""
    with open(p, "rb") as fh: b = fh.read()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"): return b.decode("utf-16")
    if len(b) >= 4 and b[1:4:2] == b"\x00\x00" and b[0] and b[2]: return b.decode("utf-16-le")   # UTF-16 without BOM
    return b.decode("utf-8-sig")
def lj(p): return json.loads(rt(p))
def dj(x, p, indent=None):
    """Write JSON next to p, then swap it in: a crash half-way never leaves a broken file."""
    with open(p + ".tmp", "w", encoding="utf-8") as fh: json.dump(x, fh, ensure_ascii=False, indent=indent)
    os.replace(p + ".tmp", p)
def arr(out): return json.loads(out[out.index("["):])
def sources(nb):
    """The notebook's sources, or None if NotebookLM did not give a readable list (never confuse that with "empty")."""
    rc, out = run(["source", "list", nb, "--json"])
    try: return arr(out) if rc == 0 else None
    except ValueError: return None
def notebooks():
    rc, out = run(["notebook", "list", "--json"]); return {n["id"]: n["title"] for n in arr(out)}
def paths(root):
    return {"ledger": os.path.join(root, LEDGER_REL), "md": os.path.join(root, "claude-chats-all", "_sync"),
            "exports": os.path.join(root, "exports"), "scratch": os.path.join(root, "scratch"), "sync": os.path.join(root, "sync")}

def policy(root=None):
    """<root>/sync/policy.json (written by init, edited by the user / agent). Missing keys fall back to defaults."""
    root = root or ROOT
    p = os.path.join(paths(root)["sync"], "policy.json") if root else None
    d = lj(p) if p and os.path.exists(p) else {}
    d.setdefault("owned_notebook_prefixes", DEFAULT_PREFIXES)
    d.setdefault("categories", DEFAULT_CATEGORIES_EN if lang() == "en" else DEFAULT_CATEGORIES)
    return d
def owned(title, root=None):
    """Is this a notebook this workflow manages? (prefixes from policy.json; rebuild-ledger and doctor rely on it)"""
    return any(title.startswith(x) for x in policy(root)["owned_notebook_prefixes"])

def save(L, ledger):
    L["updated_at"] = now()
    os.makedirs(os.path.dirname(ledger), exist_ok=True)
    dj(L, ledger, indent=1)
    with open(ledger[:-5] + ".csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["conversation_id"] + [T(x) for x in ("對話名稱", "狀態", "筆記本", "來源數", "快照時間(UTC)", "待刪舊來源")])
        cell = lambda v: "'" + v if v[:1] in ("=", "+", "-", "@") else v   # a chat title must not run as a formula in Excel
        for e in L["conversations"]:
            w.writerow([e["id"], cell(e["name"]), e["status"], cell(e.get("notebook", "")), len(e.get("sources", [])),
                        e["snapshot_at"], len(e.get("pending_delete", []))])

def install_hint(what):
    """The install command for this OS, picked from the package managers that are actually here (ask the user first)."""
    have = {m: bool(shutil.which(m)) for m in ("winget", "brew", "apt-get", "dnf", "uv")}
    py = f'"{sys.executable}"'
    # Debian / Ubuntu / Homebrew mark their Python as externally managed: plain `pip install --user` is refused there
    managed = " --break-system-packages" if os.path.exists(os.path.join(sysconfig.get_path("stdlib"), "EXTERNALLY-MANAGED")) else ""
    if what == "uv":
        if OS == "windows" and have["winget"]: return "winget install -e --id astral-sh.uv"
        if OS == "macos" and have["brew"]: return "brew install uv"
        return f"{py} -m pip install --user uv{managed}"
    if what == "nlm":
        uv = "uv" if have["uv"] else f"{py} -m uv"
        if OS == "windows":
            return (f"$env:UV_TOOL_DIR=\"$env:USERPROFILE\\.local\\uv-tools\"; "
                    f"$env:UV_PYTHON_INSTALL_DIR=\"$env:USERPROFILE\\.local\\uv-python\"; "
                    f"{uv} tool install --python 3.12 --python-preference only-managed notebooklm-mcp-cli")
        return f"{uv} tool install --python 3.12 notebooklm-mcp-cli"
    if what == "openpyxl": return f"{py} -m pip install --user openpyxl{managed}"

def _ver(x): return tuple(int(n) for n in re.findall(r"\d+", x or "0")[:3])
def scripts_of(d): return sorted(f for f in os.listdir(d) if f.endswith((".py", ".js"))) if os.path.isdir(d) else []
def scripts_state(src, dst):
    """2.10: is <root>/sync up to date with the skill folder? Before, only claude_sync.py's own version was compared, so an update
    that changed just a browser script (4.1.2: the Gemini list fix) was never noticed. Compares every file, ignoring CRLF / LF."""
    if not os.path.exists(os.path.join(dst, "claude_sync.py")): return {"state": "missing", "different": scripts_of(src)}
    def ver(d):
        m = re.search(r'^SKILL_VERSION = "([^"]+)"', rt(os.path.join(d, "claude_sync.py")), re.M)
        return m.group(1) if m else None        # None: installed by a skill older than 4.2.0
    def body(d, f):
        p = os.path.join(d, f)
        return open(p, "rb").read().replace(b"\r\n", b"\n") if os.path.exists(p) else None
    diff = [f for f in scripts_of(src) if body(src, f) != body(dst, f)]
    a, b = ver(src), ver(dst)
    state = "same" if not diff else "newer" if _ver(b) > _ver(a) else "outdated"
    return {"state": state, "different": diff, "skill": a, "installed": b or "before 4.2.0"}

def root_permissions_warning(path):
    """2.14: warn if the data folder is accessible to other local accounts (holds chat exports, ledger and sync scripts)."""
    if not path or not os.path.isdir(path): return None
    if OS != "windows":
        try: mode = os.stat(path).st_mode & 0o777
        except OSError: return None
        if mode & 0o077:
            return f'{path} is accessible to other local accounts (mode {oct(mode)[2:]}); on a shared computer run: chmod 700 "{path}"'
        return None
    try: p = subprocess.run(["icacls", path], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
    except (OSError, subprocess.TimeoutExpired): return None
    if p.returncode != 0: return None
    broad = []
    for line in p.stdout.splitlines():
        if re.search(r"\((?:DENY|N)\)", line, re.I): continue
        m = re.search(r"(Everyone|BUILTIN\\Users|NT AUTHORITY\\Authenticated Users):", line, re.I)
        if m and m.group(1) not in broad: broad.append(m.group(1))
    if broad:
        return (f"{path} is accessible to other local accounts ({', '.join(broad)}). It holds your chats and sync scripts. "
                f'On a shared computer, restrict it to your account (for example: icacls "{path}" /inheritance:d /remove "BUILTIN\\Users" "Authenticated Users" "Everyone").')
    return None

def _shared_uv_dirs():
    """Windows cross-agent UV directories outside AppData so MSIX containers (Claude Desktop) never redirect them."""
    base = os.path.expanduser(os.path.join("~", ".local"))
    return os.path.join(base, "uv-tools"), os.path.join(base, "uv-python")

def _nlm_target(exe_path):
    """Inspect a Windows uv trampoline executable (nlm.exe) for its embedded target python.exe path."""
    if OS != "windows" or not exe_path or not os.path.exists(exe_path): return None
    try:
        b = open(exe_path, "rb").read()
        hits = [h.decode("utf-8", "replace") for h in re.findall(rb"[A-Za-z]:\\[^\x00\r\n]{5,260}python[^\x00\r\n]*\.exe", b, re.I)]
        return hits[-1] if hits else None
    except OSError: return None

def _find_uv_cmd():
    """Return argv prefix to invoke uv (['uv'] or [python, '-m', 'uv']), or None if uv is unavailable."""
    if shutil.which("uv"): return ["uv"]
    try:
        p = subprocess.run([sys.executable, "-m", "uv", "--version"], capture_output=True, text=True, timeout=15)
        if p.returncode == 0: return [sys.executable, "-m", "uv"]
    except Exception: pass
    return None

def _running_nlm_locks():
    """On Windows, detect running notebooklm-mcp.exe processes that lock ~/.local/bin/notebooklm-mcp.exe (os error 32)."""
    if OS != "windows": return []
    try:
        p = subprocess.run(["tasklist", "/FI", "IMAGENAME eq notebooklm-mcp.exe", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        out = []
        for row in csv.reader(p.stdout.splitlines()):
            if len(row) >= 2 and row[0].lower() == "notebooklm-mcp.exe":
                out.append({"name": row[0], "pid": row[1]})
        return out
    except Exception: return []

def setup_nlm():
    """2.18: dry-run by default; --apply installs/migrates nlm outside Windows AppData (UV_TOOL_DIR + UV_PYTHON_INSTALL_DIR)
    so Claude Desktop (MSIX) and local agents (Antigravity, Claude Code, Codex...) share one copy without shadow conflicts."""
    apply_flag = "--apply" in sys.argv
    clean_old = "--clean-old" in sys.argv
    redirect = appdata_redirect() if OS == "windows" else None
    uv_cmd = _find_uv_cmd()
    tool_dir, py_dir = _shared_uv_dirs()
    cur_target = _nlm_target(NLM)
    msix = msix_nlm_copies()
    locks = _running_nlm_locks()
    appdata_old = os.path.join(os.environ.get("APPDATA", ""), "uv", "tools", UV_TOOL) if (OS == "windows" and os.environ.get("APPDATA")) else None
    old_copies = []
    if appdata_old and os.path.isdir(appdata_old) and os.path.normcase(os.path.abspath(appdata_old)) != os.path.normcase(os.path.abspath(os.path.join(tool_dir, UV_TOOL))):
        old_copies.append(appdata_old)
    old_copies += [c["path"] for c in msix if os.path.isdir(c["path"])]
    plan = {
        "os": OS,
        "apply": apply_flag,
        "clean_old": clean_old,
        "appdata_redirected": redirect or False,
        "uv_cmd": uv_cmd,
        "current_nlm": NLM,
        "current_nlm_target": cur_target,
        "in_appdata": bool(cur_target and "appdata" in cur_target.lower()),
        "target_uv_tool_dir": tool_dir if OS == "windows" else None,
        "target_uv_python_dir": py_dir if OS == "windows" else None,
        "msix_shadow_copies": msix,
        "blocking_processes": locks,
        "old_copies_to_clean": old_copies,
    }
    if OS == "windows":
        plan["powershell_steps"] = [
            f'[Environment]::SetEnvironmentVariable("UV_TOOL_DIR", "{tool_dir}", "User")',
            f'[Environment]::SetEnvironmentVariable("UV_PYTHON_INSTALL_DIR", "{py_dir}", "User")',
            f'"{sys.executable}" "{os.path.abspath(__file__)}" setup-nlm --apply' + (" --clean-old" if old_copies else ""),
        ]
    if not apply_flag:
        plan["note"] = ("Dry run (nothing changed). Close Claude Desktop first if blocking_processes is non-empty, "
                        "then rerun with --apply (and --clean-old to remove stale AppData/MSIX shadows). "
                        "Google login (~/.notebooklm-mcp-cli) is untouched. Details: references/host-env.md.")
        return print(json.dumps(plan, ensure_ascii=False, indent=1))
    if redirect:
        sys.exit(f"STOP: running inside MSIX container ({redirect}); writes here are redirected to LocalCache. "
                 f'Open a normal PowerShell window (outside Claude Desktop) and run:\n  "{sys.executable}" "{os.path.abspath(__file__)}" setup-nlm --apply'
                 + (" --clean-old" if clean_old else ""))
    if not uv_cmd:
        sys.exit(f"STOP: uv not found. Install uv first ({install_hint('uv')}), then rerun setup-nlm --apply.")
    if locks:
        pids = ", ".join(x["pid"] for x in locks)
        sys.exit(f"STOP: notebooklm-mcp.exe is currently running (PID: {pids}) and locks ~/.local/bin/notebooklm-mcp.exe (os error 32). "
                 "Close Claude Desktop (or any agent using NotebookLM MCP), then rerun setup-nlm --apply.")
    run_env = dict(env)
    if OS == "windows":
        run_env["UV_TOOL_DIR"] = tool_dir
        run_env["UV_PYTHON_INSTALL_DIR"] = py_dir
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "UV_TOOL_DIR", 0, winreg.REG_SZ, tool_dir)
                winreg.SetValueEx(k, "UV_PYTHON_INSTALL_DIR", 0, winreg.REG_SZ, py_dir)
            print(f"SET USER ENV UV_TOOL_DIR={tool_dir}")
            print(f"SET USER ENV UV_PYTHON_INSTALL_DIR={py_dir}")
        except Exception as ex:
            print(f"WARN: could not persist User env vars ({ex}); set UV_TOOL_DIR and UV_PYTHON_INSTALL_DIR in Windows Settings.")
        cmd = uv_cmd + ["tool", "install", "--force", "--python", "3.12", "--python-preference", "only-managed", UV_TOOL]
    else:
        cmd = uv_cmd + ["tool", "install", "--upgrade", "--python", "3.12", UV_TOOL]
    p = subprocess.run(cmd, env=run_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.exit(f"STOP: nlm install failed (exit {p.returncode}):\n{(p.stdout + p.stderr).strip()[-800:]}")
    new_nlm = find_nlm()
    if not new_nlm: sys.exit("STOP: install finished but nlm executable was not found.")
    p_ver = subprocess.run([new_nlm, "--version"], env=run_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p_ver.returncode != 0: sys.exit(f"STOP: new nlm did not start:\n{(p_ver.stdout + p_ver.stderr).strip()[-500:]}")
    new_target = _nlm_target(new_nlm)
    p_auth = subprocess.run([new_nlm, "login", "--check"], env=run_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    cleaned, clean_errors = [], []
    if clean_old and old_copies:
        for d in old_copies:
            try: shutil.rmtree(d); cleaned.append(d)
            except OSError as ex: clean_errors.append(f"{d}: {ex}")
    print(json.dumps({
        "ok": True,
        "nlm": new_nlm,
        "nlm_target": new_target,
        "in_appdata": bool(new_target and "appdata" in new_target.lower()),
        "nlm_version": p_ver.stdout.strip().splitlines()[0] if p_ver.stdout.strip() else "",
        "nlm_auth_ok": p_auth.returncode == 0,
        "cleaned_old_copies": cleaned,
        "clean_errors": clean_errors,
        "note": "Restart Claude Desktop / other agents once so they pick up the new UV_TOOL_DIR User env vars." if OS == "windows" else "Done.",
    }, ensure_ascii=False, indent=1))

def doctor():
    r = {"skill_version": SKILL_VERSION, "script_version": VERSION, "os": OS, "os_detail": platform.platform(), "python": sys.version.split()[0],
         "python_ok": sys.version_info >= (3, 10),
         "python_cmd": sys.executable,   # use exactly this to run the other scripts: no python / python3 / py guessing
         "shell_hint": {"windows": "PowerShell or cmd: quote paths with spaces; '/' works in paths",
                        "macos": "zsh", "linux": "bash"}[OS],
         "package_managers": [m for m in ("winget", "brew", "apt-get", "dnf", "uv") if shutil.which(m)]}
    r["nlm"] = NLM
    redirect = appdata_redirect()
    if OS == "windows": r["appdata_redirected"] = redirect or False
    if not NLM:
        cmd = ("" if shutil.which("uv") else f"first: {install_hint('uv')}  then: ") + install_hint("nlm")
        if redirect:
            # 2.9.4: anything this agent runs (any shell, any child process) writes %APPDATA% into the app's private folder,
            # so an install from here would only work inside that app (see platform-claude.md, MSIX section).
            r["fix_nlm"] = (f"This agent runs inside {redirect}, whose writes to %APPDATA% are redirected into its private folder, "
                            "so do NOT install nlm from here. Ask the user to open a normal PowerShell window themselves "
                            "(Start menu > PowerShell, not through this agent) and run: " + cmd +
                            "   Then run doctor again. Installed that way, nlm works for every agent on this computer, "
                            "this one included, and survives the app being reset or uninstalled.")
        else:
            r["fix_nlm"] = cmd + "   (ask the user before installing; --python 3.12 matters: 3.10 failed)"
    else:
        # 2.9.2: first check that nlm starts at all. Before, every failure showed up as nlm_auth_ok=false and agents
        # went off to refresh the sign-in or reinstall nlm when the real cause was the environment (see msix_nlm_copies).
        try: rc, out = run(["--version"], timeout=60)
        except Exception as ex: rc, out = -1, repr(ex)
        msix = msix_nlm_copies()
        if msix: r["nlm_msix_copies"] = msix
        if rc != 0:
            r["nlm_starts"] = False
            r["nlm_error"] = out.strip()[-300:]
            if msix and re.search(r"trampoline|canonicaliz", out, re.I):
                src = msix[0]["path"]; ver = msix[0]["version"] or "<same version>"
                r["nlm_cause"] = (f"nlm was installed from inside the MSIX app {msix[0]['package']} (e.g. Claude Desktop's "
                                  "computer bridge), so its files are only visible inside that app. Not a sign-in problem and "
                                  "nlm is not broken: do NOT run auth refresh / login, and do NOT reinstall with --force.")
                r["fix_nlm"] = ("Ask the user to pick one; it must be run from a normal PowerShell OUTSIDE that app "
                                "(inside it, writes to %APPDATA% are redirected back into the app's private copy; see references/host-env.md): "
                                f'(A, recommended — permanent fix outside AppData) close Claude Desktop, then run:  "{sys.executable}" "{os.path.abspath(__file__)}" setup-nlm --apply --clean-old   '
                                f'(B, copy & remove shadow) robocopy "{src}" "%APPDATA%\\uv\\tools\\{UV_TOOL}" /E  then delete "{src}"  '
                                f'(C, separate install) uv tool install {UV_TOOL}=={ver}  '
                                "Then run doctor again.")
            else:
                r["fix_nlm"] = ("nlm is installed but does not start (see nlm_error). Show the error to the user before changing "
                                "anything; do not reinstall with --force without asking. Not a sign-in problem, so auth refresh will not help.")
        else:
            r["nlm_starts"] = True
            m = re.search(r"\d+\.\d+[\w.]*", out)   # newer nlm prints "You are on the latest version." on a second line
            r["nlm_version"] = m.group(0) if m else out.strip()[:80]
            if re.match(r"\d+\.\d+", r["nlm_version"]) and _ver(r["nlm_version"]) < _ver(MIN_NLM_VERSION):
                up = install_hint("nlm").replace("tool install ", "tool install --upgrade ")
                r["warn_nlm_outdated"] = (
                    f"nlm {r['nlm_version']} is older than {MIN_NLM_VERSION}; upgrade it to get security fixes. "
                    + (f"Because this agent runs inside {redirect}, ask the user to run this in a normal PowerShell window: " if redirect else "Ask the user first, then run: ")
                    + up
                )
            if OS == "windows":
                tgt = _nlm_target(NLM)
                if tgt: r["nlm_target"] = tgt
            if msix:
                r["warn_nlm_duplicate_msix"] = (
                    "Duplicate nlm copy found inside MSIX LocalCache (nlm_msix_copies). "
                    "Future nlm upgrades from outside Claude Desktop can be shadowed by this stale copy when running inside Claude. "
                    f'Close Claude Desktop and run in a normal PowerShell: "{sys.executable}" "{os.path.abspath(__file__)}" setup-nlm --apply --clean-old '
                    "(details: references/host-env.md)."
                )
                r["note_nlm_msix"] = ("nlm also exists in an MSIX app's private storage (nlm_msix_copies). "
                                      "Moving nlm outside AppData with `setup-nlm --apply --clean-old` eliminates shadow copies across all agents (see references/host-env.md).")
            rc, out = run(["login", "--check"], timeout=120)
            r["nlm_auth_ok"] = rc == 0
            if rc != 0:
                r["fix_auth"] = ("first: python claude_sync.py nlm auth refresh  (reuses the saved Google sign-in), "
                                 "then nlm login --check; only if that fails: bg nlm login and the user signs in themselves")
                r["nlm_auth_error"] = out.strip()[-300:]
            else:
                try:
                    nbs = notebooks(); r["notebooks"] = len(nbs)
                    if len(nbs) >= 95: r["warn_notebook_cap"] = "near the 100-notebook limit (RESOURCE_EXHAUSTED at 100 observed)"
                    r["sync_notebooks"] = sorted(t for t in nbs.values() if owned(t))
                    r["owned_notebook_prefixes"] = policy()["owned_notebook_prefixes"]
                except Exception as ex: r["notebook_list_error"] = str(ex)[:200]
    r["root"] = ROOT; r["language"] = lang()
    sync = paths(ROOT or default_new_root())["sync"]
    if os.path.normcase(os.path.abspath(sync)) != os.path.normcase(HERE):   # this is the copy inside the skill folder
        r["installed_scripts"] = st = scripts_state(HERE, sync)
        if st["state"] in ("missing", "outdated"):
            r["fix_scripts"] = f'"{sys.executable}" "{os.path.abspath(__file__)}" init --root "{ROOT or default_new_root()}"'
        elif st["state"] == "newer":
            r["warn_scripts"] = (f"the scripts in {sync} ({st['installed']}) are newer than this skill folder ({st['skill']}): update the "
                                 "skill in this agent; keep using the installed scripts and do not run init --force")
    has_ledger = bool(ROOT and os.path.exists(paths(ROOT)["ledger"]))
    if ROOT:
        r["ledger_entries"] = len(lj(paths(ROOT)["ledger"])["conversations"]) if has_ledger else 0
        cfg = _read_local_cfg(ROOT)
        if cfg.get("shared_state_repo"):
            r["shared_state_repo"] = cfg["shared_state_repo"]
            r["note_shared_state"] = ("Multi-PC shared ledger enabled: run `claude_sync.py state-pull` before syncing "
                                      "and `claude_sync.py state-push` after upload / assign / delete-pending.")
        perm_warn = root_permissions_warning(ROOT)
        if perm_warn: r["warn_root_permissions"] = perm_warn
    else:
        r["root_proposed"] = default_new_root()
    if not has_ledger:
        r["fix_root"] = ("no ledger found on this machine. Multi-PC options: "
                         "(Mode A, backup-only PC for Antigravity) no ledger needed — run `antigravity_sync.py export <git_repo> --git-push`; "
                         "(Mode B, direct NotebookLM sync on this PC too) pull shared ledger & policy from your Private Git Repo: "
                         "`python claude_sync.py state-pull <git_repo> --root <root_proposed>`. "
                         "Single-PC: if NotebookLM already has synced notebooks run `rebuild-ledger --root <root_proposed>`; "
                         "otherwise run `init --root <root_proposed> --lang <en or zh-TW>`.")
    if os.path.isdir(os.path.join(ROOT or default_new_root(), "scratch", "bg")):
        r["bg_running"] = [j["name"] for j in jobs() if j["state"] in ("running", "starting")]
        week = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        r["bg_died"] = [j["name"] for j in jobs()[-10:] if j["state"] == "died" and j.get("started_at", "") > week]   # killed by sleep / reboot / closed app? Older ones are history (2.13.2)
    try: import openpyxl; r["openpyxl"] = True        # only needed where build_review_xlsx.py runs
    except ImportError:
        r["openpyxl"] = False
        r["fix_openpyxl"] = install_hint("openpyxl") + "   (ask the user first; the review spreadsheet needs it)"
    print(json.dumps(r, ensure_ascii=False, indent=1))

def init(root):
    P = paths(root)
    for k in ("exports", "scratch", "sync", "md"): os.makedirs(P[k], exist_ok=True)
    me = os.path.abspath(__file__); src_dir = os.path.dirname(me)
    if os.path.normcase(src_dir) != os.path.normcase(os.path.abspath(P["sync"])):
        st = scripts_state(src_dir, P["sync"])
        if st["state"] == "newer" and "--force" not in sys.argv:   # 2.10: an agent with an old skill copy must not undo an update
            print(f"KEPT the scripts in {P['sync']}: they are version {st['installed']}, this skill folder is {st['skill']}. "
                  "Update the skill in this agent (init --force would downgrade).")
        else:
            # 2.8: copy every script of the skill (converters, browser snippets), not only this file
            for f in scripts_of(src_dir): shutil.copy2(os.path.join(src_dir, f), os.path.join(P["sync"], f))
            print("COPIED scripts ->", P["sync"])
    pol = os.path.join(P["sync"], "policy.json")
    global ROOT
    ROOT = root; lang()
    if os.path.exists(pol) and arg("--lang"):
        d = lj(pol); d["language"] = lang()
        dj(d, pol, indent=1); print("LANGUAGE", d["language"])
    if not os.path.exists(pol):
        dj({"storage_root": root, "language": lang(), "new_conversations": "upload, classified into an existing notebook",
                   "changed_conversations": "replace: upload new version, verify, then delete old source(s)",
                   "old_source_deletion": "ask the user once per run before deleting (permanent)",
                   "empty_conversations": "skip",
                   "owned_notebook_prefixes": DEFAULT_PREFIXES,
                   "categories": DEFAULT_CATEGORIES_EN if lang() == "en" else DEFAULT_CATEGORIES},
                  pol, indent=1)
    if not os.path.exists(P["ledger"]):
        # 2.7: a first-time setup gets an empty ledger, otherwise plan/upload stop with "no ledger" right after init.
        # Only when NotebookLM has none of this workflow's notebooks; if it has some, rebuild-ledger is the safe path.
        synced = None   # unknown until NotebookLM answers: never guess "empty" (rule 6: would re-upload everything)
        if NLM:
            try: synced = [t for t in notebooks().values() if owned(t, root)]
            except Exception: pass
        if synced is None:
            print("INIT: could not list NotebookLM notebooks (nlm missing or not signed in), so no ledger was created. "
                  "Fix nlm (doctor), then run init again.")
        elif synced:
            print(f"INIT: NotebookLM already has {len(synced)} synced notebooks (e.g. {synced[:3]}): "
                  "NOT creating an empty ledger. Run: python claude_sync.py rebuild-ledger --root " + root)
        else:
            save({"schema": 1, "created_at": now(), "note": "empty ledger from init (no synced notebooks found)",
                  "conversations": []}, P["ledger"])
    print("INIT OK", root, "| ledger exists:", os.path.exists(P["ledger"]))

def chat_id(head):
    """The conversation ID in the link line of a source's header, as the ledger writes it; None for a source that is not ours."""
    m = re.search(r"(claude\.ai/chat/|chatgpt\.com/c/|antigravity://conversation/)([0-9a-f-]{36})|gemini\.google\.com/app/([0-9a-f]{16})", head)
    if not m: return None
    if m.group(3): return "gem-c_" + m.group(3)
    pre = "gpt-" if "chatgpt" in m.group(1) else ("agy-" if "antigravity" in m.group(1) else "")
    return pre + m.group(2)

def rebuild(root, force):
    P = paths(root)
    if os.path.exists(P["ledger"]) and not force:
        sys.exit("STOP: ledger already exists; use --force only if you really want to replace it.")
    # 2.11: removed duplicates, empty and skipped chats have no source in NotebookLM, so only the old ledger knows them.
    # Forgetting them made every removed duplicate look new, and the next sync would have uploaded them all again.
    baks = sorted(glob.glob(glob.escape(P["ledger"][:-5]) + ".bak_*.json"), key=os.path.getmtime)
    old = P["ledger"] if os.path.exists(P["ledger"]) else baks[-1] if baks else None
    try: gone = [e for e in lj(old)["conversations"] if e["status"] in ("removed_dupe", "skipped_empty", "skipped_user")] if old else []
    except (ValueError, KeyError, TypeError): old, gone = None, []
    init(root)
    titles = notebooks(); conv = {}; later = []; scanned = 0; unread = []
    sync_first = sorted(titles.items(), key=lambda kv: not owned(kv[1], root))  # sync notebooks win duplicates
    for nb, title in sync_first:
        L_ = retry(lambda: sources(nb), lambda r: r is not None)
        if L_ is None: unread.append(f"notebook {title} ({nb}): its sources cannot be listed"); continue
        for s in L_:
            ty = str(s.get("type", "")).lower()
            if any(k in ty for k in ("pdf", "web", "url", "youtube", "drive", "audio", "video", "image")): continue
            mp = part_of(s["title"])
            if mp and mp[0] != 1: later.append((nb, s, mp)); continue
            rc, out = retry(lambda: run(["source", "content", s["id"], "--json"]), lambda r: r[0] == 0); scanned += 1
            if rc != 0: unread.append(f"source {s['title']} ({s['id']}) in {title}: {out.strip()[-120:]}"); continue
            head = out[:4000]; uid = chat_id(head)
            if not uid: continue
            d = UPDATED_RE.search(head)
            name = PART_RE.sub("", s["title"])
            src = {"id": s["id"], "title": s["title"]}
            if uid in conv and conv[uid]["nb"] != nb:
                conv[uid].setdefault("duplicates", []).append({"nb": nb, "notebook": title, **src}); continue
            e = conv.setdefault(uid, {"id": uid, "name": name, "nb": nb, "notebook": title, "status": "uploaded",
                                      "snapshot_at": (d.group(1) + "T23:59:59Z") if d else "1970-01-01T00:00:00Z",
                                      "parts": mp[1] if mp else 1, "sources": [], "rebuilt": True})
            e["sources"].append(src)
        print("SCANNED", title, "| conversations so far", len(conv), flush=True)
    for nb, s, mp in later:
        base = PART_RE.sub("", s["title"])
        for e in conv.values():
            if e["nb"] == nb and e["name"] == base and e["parts"] == mp[1] and len(e["sources"]) < e["parts"]:
                e["sources"].append({"id": s["id"], "title": s["title"]}); break
    if unread:   # 2.10: a chat missing from the ledger would be uploaded a second time, so never save a partial one silently
        print(f"UNREADABLE {len(unread)}"); [print("  -", u) for u in unread[:30]]
        if "--allow-unreadable" not in sys.argv:
            sys.exit(f"STOP: {len(unread)} notebooks / sources could not be read after 3 tries; nothing saved"
                     + (", the old ledger is unchanged" if os.path.exists(P["ledger"]) else "") + ". Run rebuild-ledger again later. "
                     "Only if they stay unreadable (for example a source that failed to process): show the list to the user, then add "
                     "--allow-unreadable. Chats in them will count as new and be uploaded again.")
    if os.path.exists(P["ledger"]):
        bak = P["ledger"][:-5] + f".bak_{datetime.datetime.now():%Y%m%d_%H%M%S}.json"; shutil.copy2(P["ledger"], bak); print("OLD LEDGER kept as", bak)
    kept = [e for e in gone if e["id"] not in conv]; conv.update({e["id"]: e for e in kept}); found = len(conv) - len(kept)
    L = {"schema": 1, "rebuilt_at": now(), "note": "rebuilt from NotebookLM source contents; snapshot = header date 23:59:59Z",
         "conversations": sorted(conv.values(), key=lambda e: e["id"])}
    save(L, P["ledger"])
    dup = [e["name"] for e in conv.values() if e.get("duplicates")]
    print("REBUILT", found, "conversations | sources read", scanned, "| duplicates in >1 notebook:", dup)
    if old: print(f"KEPT {len(kept)} removed duplicates / empty / skipped chats from {old}")
    else: print("WARN: no readable old ledger or backup, so duplicates removed earlier with remove-dupes are unknown and will count as NEW. "
                "If several AIs are synced, run dupes before uploading (quality-checks.md).")

def import_official(src, root):
    if src.lower().endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            name = next(n for n in z.namelist() if n.endswith("conversations.json"))
            data = json.loads(z.read(name).decode("utf-8"))
    else:
        data = lj(src)
    out = []
    for c in data:
        msgs = c.get("chat_messages", []) or []
        by = {m.get("uuid"): m for m in msgs}
        leaf = c.get("current_leaf_message_uuid")
        if leaf in by and any("parent_message_uuid" in m for m in msgs):
            chain, cur, seen = [], leaf, set()
            while cur in by and cur not in seen: seen.add(cur); chain.insert(0, by[cur]); cur = by[cur].get("parent_message_uuid")   # seen: a damaged export can loop
        else:
            chain = sorted(msgs, key=lambda m: m.get("created_at", ""))
        nm = c.get("name") or T("（未命名對話）")
        proj = (c.get("project") or {}).get("name") if isinstance(c.get("project"), dict) else None
        t = f"# {nm}\n" + head("專案", proj or T("未知")) + head("最後更新", c.get("updated_at", "")[:10]) + head("連結", "https://claude.ai/chat/" + c["uuid"])
        for m in chain:
            txt = "\n".join(x.get("text", "") for x in (m.get("content") or []) if x.get("type") == "text") or m.get("text", "")
            att = "\n".join(T("【附件：{}】", a.get("file_name", "")) + "\n" + (a.get("extracted_content") or "") for a in (m.get("attachments") or []))
            t += f'\n## {T("🙋 使用者") if m.get("sender") == "human" else "🤖 Claude"}\n' + (att + "\n" if att else "") + f"{txt}\n"
        out.append({"id": c["uuid"], "name": nm, "updated_at": c.get("updated_at", ""), "project": proj or T("未知"),
                    "msgs": len(chain), "text": t})
    dst = os.path.join(paths(root)["exports"], f'claude_official_{datetime.date.today():%Y%m%d}.json')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    dj(out, dst)
    print("IMPORTED", len(out), "conversations ->", dst)
    print("NEXT  python claude_sync.py plan", dst)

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
    t = re.sub(r"<svg\b.*?</svg>", T("【圖示（未匯入）】"), t, flags=re.S)
    t = re.sub(r"<(Cite|MemoryCite|FileCite)\b[^>]*/>", "", t)
    t = re.sub(r"<Link\b[^>]*?url=\"([^\"]*)\"[^>]*?title=\"([^\"]*)\"[^>]*/>", r"[\2](\1)", t)
    t = re.sub(r"<Link\b[^>]*?title=\"([^\"]*)\"[^>]*?url=\"([^\"]*)\"[^>]*/>", r"[\1](\2)", t)
    t = re.sub(r"<Link\b[^>]*?url=\"([^\"]*)\"[^>]*/>", r"\1", t)
    t = re.sub(r"<Entity\b[^>]*?value=\"([^\"]*)\"[^>]*/>", r"\1", t)
    t = re.sub(r"<AsyncImage\b[^>]*?query=\"([^\"]*)\"[^>]*/>", lambda m: T("【圖片（未匯入）：{}】", m.group(1)), t)
    t = re.sub(r"<AsyncImage\b[^>]*/>", T("【圖片（未匯入）】"), t)
    t = re.sub(r"<Entity\b[^>]*/>", "", t)                                  # value={turn…} = a search result we do not have
    t = re.sub(r"\{@(?:body\s+)?const\s+\w+\s*=\s*(\[.*?\])\s*;?\s*\}", lambda m: T("資料：") + m.group(1), t, flags=re.S)   # quiz / list data: keep
    t = re.sub(r"^[ \t]*\{@(body|const|html|debug)\b[^\n]*\}[ \t]*$", "", t, flags=re.M)   # widget state code (useState …): drop
    t = re.sub(r"\{turn\w+(\.\w+)*\}", "", t)                               # {turn123product7.title} etc.
    t = re.sub(r"<button\b[^>]*>(.*?)</button>", "", t, flags=re.S)
    # {#each [data] as item} … {/each}: keep the data, drop the drawing
    # "as item", "as item, i", "as [a, b]", "as item (key)" — the old pattern only knew "as item" and the fallback below
    # then deleted the whole literal list (data loss found 2026-12-08 by checking that every plain line survived)
    t = re.sub(r"\{#each\s+(\[.*?\])\s+as\b[^}]*\}.*?\{/each\}", lambda m: T("資料：") + m.group(1), t, flags=re.S)
    t = re.sub(r"\{#each\s+(\[.*?\])\s+as\b[^}]*\}", lambda m: T("資料：") + m.group(1), t, flags=re.S)   # no {/each}: still keep the data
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
        return T("【圖片（未匯入）：{}】", T("、").join(q)) if isinstance(q, list) and q else T("【圖片（未匯入）】")
    if kind == "product":
        v = js(pay); return v[1] if isinstance(v, list) and len(v) > 1 and isinstance(v[1], str) else ""
    if kind == "products":
        v = js(pay) or {}; sel = v.get("selections") if isinstance(v, dict) else None
        return T("、").join(x[1] for x in sel if isinstance(x, list) and len(x) > 1) if isinstance(sel, list) else ""
    if kind == "video": return T("【影片：{}】", bits[0]) if bits[0] else ""
    if kind == "visualize": return T("【互動圖表（未匯入）】")
    if kind == "genui":   # citation / refs / ref / suggest_automation: drop; ask_user_input: the questions are real content
        v = js(pay); q = (v.get("ask_user_input") or {}).get("questions") if isinstance(v, dict) else None
        if isinstance(q, list):
            return "\n".join(T("【ChatGPT 提問】{}", x.get("question", "")) + (T("（選項：{}）", T("／").join(map(str, x.get("options") or []))) if x.get("options") else "")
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
    r"badge|divider|radio-group|GenUI|FollowUp|FollowUpPillGroup|Elicitation|ElicitationsGroup|EntityCard|TemplateWidget|GenerateWidget)\b[^>]*>|</(box|row|grid|card|CodeBlock|list-item|table-row)>|<Link\s+(url|title)="
    r"|\{#each |\{/each\}|\{@(body|const|html)\b|\{turn\d"
    r"|[\ue200-\ue206]|\bcite\u2060?turn\d|turn\d+(search|news|view|fetch)\d+"
    r"|googleusercontent\.com/immersive_entry_chip"
    r"|^[ \t]*</?[A-Z][a-z]+(?:[A-Z][a-z]+)+(?:\s+\w+=[^\n]*)?\s*/?>[ \t]*$", re.M)   # 2.12: any new <TwoWordComponent …> alone on a line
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
    out = path[:-5] + ".dupes.json"; dj({x["id"]: y["id"] for x, y in hit}, out, indent=1)
    print("IDS", out, "-> ask the user: keep both / skip these / remove the other copy (deleting needs a yes)")

# ---------- background jobs, keep-awake, hashing: the OS-specific parts live only here (2.7) ----------
HERE = os.path.dirname(os.path.abspath(__file__))
WRITERS = {"unskip", "upload", "delete-pending", "remove-dupes", "rebuild-ledger", "assign", "init", "leftovers", "state-pull", "state-push"}   # commands that write the ledger / assign file

_LOCK = []   # keeps the file open: the lock lasts as long as this process
def lock(root, cmd):
    """2.11: one writer at a time, in the foreground too. Two uploads at once each saved their own copy of the ledger and the later
    one erased the other's entries. The operating system holds the lock and frees it when this process ends, even if it is killed."""
    p = os.path.join(root, "scratch", "ledger.lock"); os.makedirs(os.path.dirname(p), exist_ok=True)
    fd = os.open(p, os.O_RDWR | os.O_CREAT)
    try:
        if os.name == "nt":
            import msvcrt   # a byte far behind the text, because Windows also blocks reading a locked byte
            os.lseek(fd, 1 << 20, os.SEEK_SET); msvcrt.locking(fd, msvcrt.LK_NBLCK, 1); os.lseek(fd, 0, os.SEEK_SET)
        else:
            import fcntl; fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as ex:
        if ex.errno in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
            sys.exit(f"STOP: another command is writing the ledger right now: {rt(p).strip() or 'unknown'}. Wait until it ends, then run this again. Nothing was done.")
        print(f"WARN: this disk does not support file locks ({ex}); make sure no other sync is running", flush=True)
    os.ftruncate(fd, 0); os.write(fd, f"{cmd} (process {os.getpid()}, since {now()})\n".encode()); _LOCK.append(fd)

def bg_dir():
    d = os.path.join(ROOT or default_new_root(), "scratch", "bg"); os.makedirs(d, exist_ok=True); return d

def pid_alive(pid):
    if not pid: return False
    if OS == "windows":
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p     # a HANDLE is pointer-sized on 64-bit Windows
        k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        h = k.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h: return False
        code = ctypes.c_ulong()
        ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
        return bool(ok) and code.value == 259     # STILL_ACTIVE
    try: os.kill(int(pid), 0)
    except PermissionError: return True
    except OSError: return False
    try:   # Linux: a killed process nobody reaped yet is a zombie ("Z") but still answers kill(0)
        with open(f"/proc/{int(pid)}/stat") as fh: return fh.read().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError: return True

def job_state(j):
    if j.get("status") == "stopped": return "stopped"
    if "exit_code" in j: return "done" if j["exit_code"] == 0 else "failed"
    return "running" if pid_alive(j.get("wrapper_pid")) else ("starting" if j.get("status") == "starting" else "died")

def jobs():
    out = []
    for f in sorted(os.listdir(bg_dir())):
        if f.endswith(".json"):
            try: j = lj(os.path.join(bg_dir(), f)); j["state"] = job_state(j); out.append(j)
            except Exception: pass
    return sorted(out, key=lambda j: j.get("started_at", ""))

def save_job(j):
    p = os.path.join(bg_dir(), j["name"] + ".json"); tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh: json.dump(j, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, p)

def target_argv(a):
    """'upload x y' -> this file; 'gemini_sync.py import f' -> that script next to this file."""
    if a and a[0].endswith(".py"): return [sys.executable, "-u", os.path.join(HERE, os.path.basename(a[0]))] + a[1:]
    return [sys.executable, "-u", os.path.abspath(__file__)] + a

def bg(a):
    a = [y for x in a for y in (x.split("=", 1) if x.startswith("--name=") else [x])]
    name, keep = arg("--name"), "--no-keep-awake" not in a
    a = [x for i, x in enumerate(a) if x != "--no-keep-awake" and x != "--name" and not (i and a[i - 1] == "--name")]
    if not a: sys.exit("usage: bg <command> [args…]   e.g. bg upload <export.json> <assign.json>")
    if a[0] != "nlm" and not a[0].endswith(".py"): a = a[:1] + sum(parse_args(a, COMMANDS), [])   # say it now, not in a log nobody reads
    if a[0] in WRITERS:
        busy = [j["name"] for j in jobs() if j["state"] in ("running", "starting") and j["argv"] and j["argv"][0] in WRITERS]
        if busy: sys.exit(f"STOP: {busy} is still running and also writes the ledger. Wait (bg-status) or bg-stop it first.")
    name = name or f'{re.sub(r"[^A-Za-z0-9_-]", "_", os.path.splitext(a[0])[0])}_{datetime.datetime.now():%Y%m%d_%H%M%S}'
    j = {"name": name, "argv": a, "cmd": target_argv(a), "cwd": os.getcwd(),   # caller's folder: relative paths mean what the caller meant
         "log": os.path.join(bg_dir(), name + ".log"),
         "started_at": now(), "keep_awake": keep, "status": "starting", "os": OS}
    save_job(j)
    kw = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=os.getcwd(), env=env, close_fds=True)
    wrap = [sys.executable, "-u", os.path.abspath(__file__), "_bgwrap", os.path.join(bg_dir(), name + ".json")]
    if OS == "windows":
        # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP (+ CREATE_BREAKAWAY_FROM_JOB so closing the calling shell does not kill it)
        try: subprocess.Popen(wrap, creationflags=0x8 | 0x200 | 0x01000000, **kw)
        except OSError: subprocess.Popen(wrap, creationflags=0x8 | 0x200, **kw)   # the caller's job object forbids breakaway
    else:
        subprocess.Popen(wrap, start_new_session=True, **kw)
    for _ in range(20):
        time.sleep(0.25); j = lj(os.path.join(bg_dir(), name + ".json"))
        if j.get("keep_awake_how") or "exit_code" in j: break
    print(json.dumps({"started": name, "state": job_state(j), "log": j["log"], "keep_awake": j.get("keep_awake_how"),
                      "check": f"python claude_sync.py bg-status {name}"}, ensure_ascii=False, indent=1))

def keep_awake(child_pid):
    """Stop the computer sleeping while child_pid runs. Returns (how, cleanup)."""
    if OS == "windows":
        import ctypes   # ES_CONTINUOUS | ES_SYSTEM_REQUIRED, held by this (waiting) thread until reset
        if ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x1):
            return "SetThreadExecutionState", lambda: ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        return "failed", lambda: None
    waiter = [sys.executable, "-c", f"import os,time\nwhile True:\n try: os.kill({child_pid},0)\n except OSError: break\n time.sleep(20)"]
    if OS == "macos" and shutil.which("caffeinate"): cmd, how = ["caffeinate", "-i", "-w", str(child_pid)], "caffeinate"
    elif OS == "linux" and shutil.which("systemd-inhibit"):
        cmd, how = ["systemd-inhibit", "--what=sleep:idle", "--who=notebooklm-chat-sync", "--why=sync running", "--mode=block"] + waiter, "systemd-inhibit"
    else: return "unavailable", lambda: None
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.5)
        if p.poll() not in (None, 0): return f"failed ({how} exit {p.returncode})", lambda: None
        return how, lambda: p.poll() is None and p.terminate()
    except OSError as ex: return f"failed ({ex})", lambda: None

def bgwrap(jp):
    j = lj(jp); j.update(status="running", wrapper_pid=os.getpid()); save_job(j)
    with open(j["log"], "a", encoding="utf-8", buffering=1) as log:
        log.write(f"# {now()} start {' '.join(j['argv'])}  (os={OS}, python={sys.executable})\n")
        try:
            child = subprocess.Popen(j["cmd"], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, cwd=j["cwd"],
                                     env=dict(env, CLAUDE_SYNC_BG_JOB=j["name"]))
        except OSError as ex:
            log.write(f"# could not start: {ex}\n"); j.update(exit_code=127, ended_at=now(), status="ended"); save_job(j); return
        how, undo = keep_awake(child.pid) if j.get("keep_awake") else ("off", lambda: None)
        j.update(child_pid=child.pid, keep_awake_how=how); save_job(j)
        rc = child.wait(); undo()
        log.write(f"# {now()} exit {rc}\n")
    j.update(exit_code=rc, ended_at=now(), status="ended"); save_job(j)

def bg_status(name, lines):
    J = jobs()
    if not J: print("NO BACKGROUND JOBS in", bg_dir()); return
    pick = next((j for j in J if j["name"] == name), None) if name else J[-1]
    if name and not pick: sys.exit(f"STOP: no job named {name}. Jobs: {[j['name'] for j in J][-10:]}")
    print("JOBS"); [print(f'  {j["state"]:8} {j["name"]:40} {" ".join(j["argv"])[:70]}') for j in J[-10:]]
    tail, counts = [], collections.Counter()
    if os.path.exists(pick["log"]):
        txt = rt(pick["log"]).splitlines(); tail = txt[-lines:]
        for l in txt:
            m = re.match(r"(NEW|REPLACED|FAIL|EMPTY|WARN|LIMIT|DONE|STOP)\b", l)
            if m: counts[m.group(1)] += 1
    print(json.dumps({"job": pick["name"], "state": pick["state"], "exit_code": pick.get("exit_code"),
                      "started_at": pick.get("started_at"), "ended_at": pick.get("ended_at"),
                      "keep_awake": pick.get("keep_awake_how"), "log": pick["log"], "log_counts": dict(counts)},
                     ensure_ascii=False, indent=1))
    print(f"--- last {len(tail)} log lines ---"); print("\n".join(tail))

def bg_stop(name):
    j = next((j for j in jobs() if j["name"] == name), None)
    if not j: sys.exit(f"STOP: no job named {name}")
    if j["state"] not in ("running", "starting"): print("NOT RUNNING", name, j["state"]); return
    for pid in (j.get("child_pid"), j.get("wrapper_pid")):
        if not pid or not pid_alive(pid): continue
        if OS == "windows": subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
        else:
            import signal
            try: os.kill(int(pid), signal.SIGTERM)
            except OSError: pass
    time.sleep(1)
    j = lj(os.path.join(bg_dir(), name + ".json"))
    if "exit_code" not in j: j.update(exit_code=-15, ended_at=now(), status="stopped"); save_job(j)
    print("STOPPED", name, "| already-written ledger entries stay; rerun the same command to continue (done items are skipped)")

# ---------- 2.8: browser snippets for agents that can't return data in chunks (Antigravity, ChatGPT Work, a user's own Console) ----------
SNIPPETS = {"claude": ("export_snippet.js", "claude_sync_"), "chatgpt": ("chatgpt_snippet.js", "chatgpt_sync_"),
            "gemini": ("gemini_snippet.js", "gemini_sync_")}
STATE_VAR = {"claude": "__cl", "chatgpt": "__gpt", "gemini": "__gem"}   # 2.9.3: progress object each snippet keeps on window
NEXT_STEP = {"claude": "claude_sync.py plan", "chatgpt": "chatgpt_sync.py import", "gemini": "gemini_sync.py import"}

def known_for(src, L):
    """Exactly what `known` / chatgpt_sync known / gemini_sync known print, so the snippet skips what is already uploaded."""
    g = {}
    for e in L["conversations"]:
        if e["status"] == "failed": continue
        i = e["id"]
        if src == "claude":
            if i.startswith(("gpt-", "gem-", "agy-")): continue   # 2.9.1: other sources' IDs never match a Claude UUID; they only bloat the script
            k = i[:8]
        elif src == "chatgpt" and i.startswith("gpt-"): k = i[4:][:8]
        elif src == "gemini" and i.startswith("gem-"): k = i[4:]
        else: continue
        g.setdefault(e["snapshot_at"], []).append(k)
    return {k: " ".join(v) for k, v in g.items()}

def make_snippet(src, L):
    if src not in SNIPPETS: sys.exit(f"STOP: source must be one of {list(SNIPPETS)}")
    fn = os.path.join(HERE, SNIPPETS[src][0])
    if not os.path.exists(fn): sys.exit(f"STOP: {fn} not found (run init so every script is copied next to claude_sync.py)")
    js = rt(fn); K = known_for(src, L)
    js, n = re.subn(r"const KNOWN = \{[^\n]*\};", lambda m: "const KNOWN = " + json.dumps(K, ensure_ascii=False) + ";", js, count=1)
    if n != 1: sys.exit("STOP: could not find the KNOWN line in " + fn)
    def fill(old, new):   # 2.13.1: say so if a line is not there (for example reformatted) instead of quietly keeping the default
        if js.count(old) != 1: sys.exit(f"STOP: could not find the line {old} in {fn}")
        return js.replace(old, new)
    if src == "claude": js = fill("const LANG = 'zh-TW';", f"const LANG = '{lang()}';")   # the other two get their words from the converters
    if "--auto-download" in sys.argv: js = fill("const AUTO_DOWNLOAD = false;", "const AUTO_DOWNLOAD = true;")
    if "--selftest-only" in sys.argv: js = fill("const SELFTEST_ONLY = false;", "const SELFTEST_ONLY = true;")
    out = os.path.join(paths(ROOT)["scratch"], f"{src}_snippet_ready.js"); os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh: fh.write("{\n" + js + "\n}\n")   # block scope: running it twice does not clash
    v = STATE_VAR[src]
    info = {"snippet": out, "bytes": os.path.getsize(out), "known_conversations": sum(len(v_.split()) for v_ in K.values()),
            "auto_download": "--auto-download" in sys.argv, "selftest_only": "--selftest-only" in sys.argv,
            "run_in": {"claude": "https://claude.ai", "chatgpt": "https://chatgpt.com", "gemini": "https://gemini.google.com/app"}[src],
            "then": f"python claude_sync.py find-download {src}"}
    if "--as-function" in sys.argv:
        # 2.9.3: tools such as Chrome DevTools MCP's evaluate_script take one function, not a script. Same code, wrapped in an
        # async function whose return value is the snippet's own "started …" line. The work keeps running in the page after it returns.
        lines = js.rstrip().split("\n")
        i = max(k for k, ln in enumerate(lines) if ln.startswith("'started"))
        lines[i] = "return " + lines[i]
        fn = os.path.join(paths(ROOT)["scratch"], f"{src}_snippet_fn.js")
        body = "async () => {\n" + "\n".join(lines) + "\n}\n"
        with open(fn, "w", encoding="utf-8") as fh: fh.write(body)
        # 2.10: the script carries every known chat ID (83 KB for 1,000+ Gemini chats). Passed by path it costs the agent no tokens.
        # Chrome DevTools MCP may always read the system temp folder, so a copy there needs no extra permission.
        # A new private folder each time (mkdtemp: only this user can enter): on a shared computer nobody else can swap a script
        # that will run in the user's signed-in page. Folders older than a day are cleaned up.
        for d in glob.glob(os.path.join(tempfile.gettempdir(), "notebooklm-chat-sync-*")):
            if os.path.isdir(d) and not os.path.islink(d) and time.time() - os.path.getmtime(d) > 86400: shutil.rmtree(d, ignore_errors=True)
        tmpd = tempfile.mkdtemp(prefix="notebooklm-chat-sync-")
        sp = os.path.join(tmpd, f"{src}_snippet_fn.js")
        with open(sp, "w", encoding="utf-8") as fh: fh.write(body)
        info.update({"source_path": sp, "function": fn, "function_bytes": os.path.getsize(fn),
                     "poll_function": (f"() => {{ const s = window.{v}; return s ? {{ status: s.status, todo: (s.todo || []).length, done: s.done, "
                                       f"saved_earlier: s.resumed || 0, fetched_now: s.fetched || 0, failed: (s.failed || []).length, "
                                       f"downloaded: s.downloaded || null, downloaded_chats: s.downloadedChats || 0 }} : 'not started'; }}"),
                     "report_function": f"() => window.{v}Report()",   # 2.13.2: safe to post in a public issue: no titles, text or IDs
                     "note": "evaluate_script with sourcePath = source_path (do NOT read the file into the conversation). Only if the tool has "
                             "no sourcePath parameter: pass the whole file as the function. Give pageId if the tool asks for one. Then run "
                             "poll_function every 30-60 s until status starts with done / paused / error"})
    print(json.dumps(info, ensure_ascii=False, indent=1))

def find_chrome():
    """2.9.3: Google Chrome's executable on this OS (None if not found)."""
    if OS == "windows":
        c = [os.path.join(os.environ.get(e, ""), "Google", "Chrome", "Application", "chrome.exe")
             for e in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if os.environ.get(e)]
    elif OS == "macos":
        c = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             os.path.expanduser("~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    else:
        c = [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    return next((x for x in c if x and os.path.exists(x)), None)

def devtools_up(port):
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2) as r: return json.loads(r.read().decode("utf-8"))
    except Exception: return None

def profile_open(prof):
    """Is a Chrome using this profile folder? Chrome keeps a lock file there: deleted on exit on Windows, a link to <host>-<pid> elsewhere."""
    if OS == "windows": return os.path.exists(os.path.join(prof, "lockfile"))
    try: return pid_alive(int(os.readlink(os.path.join(prof, "SingletonLock")).rsplit("-", 1)[1]))
    except (OSError, ValueError, IndexError): return False

def write_sync_chrome_launcher(root, port):
    """2.9.5: some agents (tested: Antigravity on Windows, 2026-12-16) close every program their terminal started once the
    command ends, even detached ones, so a sync Chrome started from inside them dies at once. A launcher the user
    double-clicks starts it outside the agent. We do not try to escape the agent's process control any other way."""
    me, py = os.path.abspath(__file__), sys.executable
    if OS == "windows":
        path = os.path.join(root, "sync", "start-sync-chrome.cmd")
        body = (f'@echo off\r\nchcp 65001 >nul\r\nrem notebooklm-chat-sync: start the sync-only Chrome (port {port}). Stop it with: '
                f'"{py}" "{me}" sync-chrome --port {port} --stop --root "{root}"\r\n'
                f'"{py}" "{me}" sync-chrome --port {port} --root "{root}"\r\ntimeout /t 8\r\n')
    else:
        path = os.path.join(root, "sync", "start-sync-chrome" + (".command" if OS == "macos" else ".sh"))
        body = f'#!/bin/sh\n# notebooklm-chat-sync: start the sync-only Chrome (port {port})\n"{py}" "{me}" sync-chrome --port {port} --root "{root}"\n'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh: fh.write(body)
    if OS != "windows": os.chmod(path, 0o755)
    return path

def close_chrome(pid, p=None):
    """Ask Chrome to close like the X button does, so it saves its cookies; force it only if it is still there after 8 seconds."""
    if OS == "windows": subprocess.run(["taskkill", "/PID", str(pid)], capture_output=True)
    else:
        try: os.kill(pid, 15)
        except ProcessLookupError: pass
    for _ in range(32):
        if (p.poll() is not None) if p else not pid_alive(pid): return
        time.sleep(0.25)
    if OS == "windows": subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try: os.kill(pid, 9)
        except ProcessLookupError: pass

ENDED = []
def hold_chrome(p, pidf, minutes):
    """2.13: stay until Chrome ends (its window closed, or --stop from another command), the time is up, or the agent ends this
    command (ENDED, set by the signal handler that is in place before Chrome starts); then clean up."""
    end, why = time.time() + minutes * 60, "Chrome was closed"
    try:
        while p.poll() is None:
            if ENDED: why = "this command was stopped"; break
            if time.time() > end: why = f"the time is up ({minutes} minutes)"; break
            time.sleep(0.5)
    finally:
        if p.poll() is None: close_chrome(p.pid, p)
        try:
            with open(pidf) as fh: mine = fh.read().strip() == str(p.pid)
            if mine: os.remove(pidf)
        except OSError: pass
        print("SYNC CHROME ENDED:", why, flush=True)

def sync_chrome():
    """2.9.3: a Chrome with a profile used only for syncing (the user signs in to the AI sites there once), started with
    remote debugging on 127.0.0.1 so Chrome DevTools MCP can attach with --browser-url and no per-connection prompt.
    Chrome refuses remote debugging on the user's default profile (Chrome 136+), which is why this profile is separate."""
    root = ROOT or default_new_root(); port = int(arg("--port") or policy(root).get("sync_chrome_port") or 9222)
    prof = os.path.join(root, "chrome-sync-profile"); pidf = os.path.join(root, "scratch", "sync-chrome.pid")
    if "--status" in sys.argv:
        up = devtools_up(port)
        return print(json.dumps({"running": bool(up), "port": port, "browser": (up or {}).get("Browser"), "profile": prof,
                                 "profile_open": profile_open(prof),
                                 "note": "running: a sync Chrome answers on this port (modes 1 and 2). profile_open: some Chrome has the "
                                         "sync profile open, also when the MCP server started it (mode 3, which uses no port)"}, ensure_ascii=False, indent=1))
    if "--stop" in sys.argv:
        if not os.path.exists(pidf): return print(json.dumps({"stopped": False, "reason": "no sync-chrome.pid (not started by sync-chrome)"}))
        with open(pidf) as fh: pid = int(fh.read().strip() or 0)
        close_chrome(pid)
        try: os.remove(pidf)
        except FileNotFoundError: pass     # the --hold command that started it was quicker
        return print(json.dumps({"stopped": True, "pid": pid, "devtools_still_up": bool(devtools_up(port))}))
    if "--mcp-config" in sys.argv:
        # 2.13: mode 2 with --hold is the default (tested in Antigravity on Windows, 2027-01-01, all the way to the upload).
        # 2.9.6 (mode 3): let Chrome DevTools MCP start the sync Chrome itself on the same profile. The MCP server is
        # started and kept alive by the agent app, not by its terminal, so this Chrome is not closed when a command ends
        # (the Antigravity problem behind the launcher). Nothing to start by hand on each run.
        args = ["-y", CHROME_DEVTOOLS_MCP, f"--userDataDir={prof}"]
        # 2.10: the MCP server normally starts Chrome with a dummy key store on macOS / Linux, so cookies saved by a normally started
        # Chrome (the launcher, used for the first sign-in) would be unreadable. Use the real key store in both. Windows is not affected.
        if OS != "windows": args += ["--ignoreDefaultChromeArg=--use-mock-keychain", "--ignoreDefaultChromeArg=--password-store=basic"]
        return print(json.dumps({
            "mcp_server": {"command": "npx", "args": ["-y", CHROME_DEVTOOLS_MCP, f"--browser-url=http://127.0.0.1:{port}"]},
            "profile": prof,
            "how": "after the user agrees, add this as the chrome-devtools MCP server in the agent (replacing --userDataDir / --autoConnect), "
                   "then reload MCP servers",
            "each_run": ["sync-chrome --hold   (leave it running, do not wait for it to end)", "sync-chrome --status   (until running is true)",
                         "fetch and download every source", "sync-chrome --stop"],
            "first_time": "the user signs in to the AI sites in the window --hold opens, once",
            "port": f"{port}; to use another one every time, put \"sync_chrome_port\" in policy.json",
            "fallback_mode_3": {"when": "only if the agent cannot leave a command running: the MCP server starts the Chrome itself",
            "mcp_server": {"command": "npx", "args": args},
            "first_time": "if this profile is not signed in yet, the user signs in to the AI sites in the window it opens. "
                          "If a site refuses to sign in there (some refuse browsers driven by automation), the user signs in "
                          "once with the launcher instead (sync-chrome --launcher-only), closes that window, and uses this mode "
                          "from then on. Never work around a site's sign-in check.",
            "conflict": "do not run the launcher's Chrome at the same time: one profile can be open in only one Chrome"},
        }, ensure_ascii=False, indent=1))
    launcher = write_sync_chrome_launcher(root, port)
    if "--launcher-only" in sys.argv:
        return print(json.dumps({"launcher": launcher, "port": port, "profile": prof,
                                 "next": "the user double-clicks the launcher (or runs it in a normal terminal) and, the first time, signs in "
                                         "to the AI sites in the Chrome window it opens; then check with: sync-chrome --port %d" % port}, ensure_ascii=False, indent=1))
    up = devtools_up(port)
    if up:
        return print(json.dumps({"running": True, "launcher": launcher, "port": port, "browser": up.get("Browser"), "profile": prof,
                                 "mcp_args": [CHROME_DEVTOOLS_MCP, f"--browser-url=http://127.0.0.1:{port}"]}, indent=1))
    hold = "--hold" in sys.argv
    if profile_open(prof):   # it would only open one more window in that Chrome, without the port
        sys.exit("STOP: another Chrome has the sync profile open, but not on this port: probably mode 3 (the MCP server started it) or another --port. "
                 "Ask the user to close that Chrome window, then run this again. Nothing was started.")
    exe = arg("--chrome") or find_chrome()
    if not exe: sys.exit("STOP: Google Chrome not found. Pass --chrome <path to chrome executable>.")
    os.makedirs(prof, exist_ok=True); os.makedirs(os.path.dirname(pidf), exist_ok=True)
    cmdl = [exe, f"--remote-debugging-port={port}", "--remote-debugging-address=127.0.0.1", f"--user-data-dir={prof}",
            "--no-first-run", "--no-default-browser-check", "https://gemini.google.com/app"]
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if hold:
        import signal
        for s in ("SIGTERM", "SIGINT", "SIGBREAK"):
            if hasattr(signal, s): signal.signal(getattr(signal, s), lambda *_: ENDED.append(1))
    if hold: p = subprocess.Popen(cmdl, **kw)     # an ordinary child: it is meant to end with this command
    elif OS == "windows":
        # 2.9.5: same as bg — try CREATE_BREAKAWAY_FROM_JOB too; fall back when the caller's job object forbids it
        try: p = subprocess.Popen(cmdl, creationflags=0x8 | 0x200 | 0x01000000, **kw)
        except OSError: p = subprocess.Popen(cmdl, creationflags=0x8 | 0x200, **kw)
    else: p = subprocess.Popen(cmdl, start_new_session=True, **kw)
    with open(pidf, "w") as fh: fh.write(str(p.pid))
    for _ in range(30):
        up = devtools_up(port)
        if up or ENDED or (hold and p.poll() is not None): break
        time.sleep(0.5)
    print(json.dumps({"running": bool(up), "pid": p.pid, "port": port, "browser": (up or {}).get("Browser"), "profile": prof,
                      "mcp_args": [CHROME_DEVTOOLS_MCP, f"--browser-url=http://127.0.0.1:{port}"],
                      "launcher": launcher, **({"hold": "this command keeps running on purpose; do not wait for it to end. Go on with other commands, "
                                 f"and run `sync-chrome --port {port} --stop` when the sync is finished"} if hold else {
                      "check_survival": "run `sync-chrome --port %d` again as a SEPARATE command: if it does not say running, "
                                        "this agent closes programs it started when the command ends (tested: Antigravity on Windows) "
                                        "-> use `sync-chrome --hold` instead, left running while the sync lasts" % port}),
                      "first_time": "the user signs in to gemini.google.com / chatgpt.com / claude.ai in THIS window themselves, once",
                      "security": "while it runs, any program on this computer can control this Chrome: use it only for syncing, "
                                  "and stop it afterwards (sync-chrome --stop)"}, ensure_ascii=False, indent=1), flush=True)
    if hold: hold_chrome(p, pidf, int(arg("--minutes") or 120))

def download_dirs():
    h = os.path.expanduser("~")
    c = [arg("--dir")] if arg("--dir") else []
    c += [os.path.join(h, "Downloads"), os.path.join(h, "下載"), os.path.join(h, "下载"), os.path.join(h, "ダウンロード")]
    return [d for d in c if d and os.path.isdir(d)]

def find_download(src):
    if src not in SNIPPETS: sys.exit(f"STOP: source must be one of {list(SNIPPETS)}")
    pre, since = SNIPPETS[src][1], float(arg("--since-min") or 240)
    cut = time.time() - since * 60
    hits = sorted((os.path.join(d, f) for d in download_dirs() for f in os.listdir(d)
                   if f.startswith(pre) and f.endswith(".json") and os.path.getmtime(os.path.join(d, f)) >= cut),
                  key=os.path.getmtime)
    if not hits:
        sys.exit(f"STOP: no {pre}*.json newer than {since:g} min in {download_dirs() or 'any Downloads folder'}. "
                 "Did the snippet finish (status done) and did the browser save the file? Pass --dir if it saves elsewhere.")
    f = hits[-1]
    try: d = lj(f)
    except Exception as ex: sys.exit(f"STOP: {f} is not valid JSON (download cut off?): {ex}")
    n = len(d["data"]) if isinstance(d, dict) and "data" in d else (len(d) if isinstance(d, list) else 0)
    dst_dir = os.path.join(paths(ROOT or default_new_root())["exports"], src); os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, f"{pre}{datetime.datetime.fromtimestamp(os.path.getmtime(f)):%Y%m%d_%H%M%S}.json")
    shutil.copy2(f, dst)
    h1, h2 = (file_sha256(x) for x in (f, dst))
    if h1 != h2: sys.exit("STOP: copy differs from the download (sha256); nothing to import")
    print(json.dumps({"found": f, "copied_to": dst, "conversations": n, "sha256": h1, "older_candidates": len(hits) - 1,
                      "next": f"python {NEXT_STEP[src]} {dst}"}, ensure_ascii=False, indent=1))
    if n == 0: print("WARN: the file holds 0 conversations (nothing new, or the snippet stopped early)")

def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def sha256(files):
    for f in files: print(file_sha256(f), os.path.getsize(f), f)

_DIST_QUERY = (
    "import importlib.metadata as m, json\n"
    "def lic(mt):\n"
    "    for k in ('License-Expression', 'License'):\n"
    "        v = (mt.get(k) or '').strip()\n"
    "        if v and v.upper() != 'UNKNOWN' and len(v) <= 80 and '\\n' not in v: return v\n"
    "    c = [x.split(' :: ')[-1].strip() for x in (mt.get_all('Classifier') or []) if x.startswith('License ::')]\n"
    "    return '; '.join(dict.fromkeys(c))[:80] if c else ''\n"
    "rows = []\n"
    "for d in m.distributions():\n"
    "    mt = d.metadata; nm = (mt.get('Name') or '').strip(); ver = (d.version or '').strip()\n"
    "    if nm: rows.append({'name': nm, 'version': ver, 'license': lic(mt), 'summary': (mt.get('Summary') or '').strip()[:160], 'purl': f'pkg:pypi/{nm}@{ver}'})\n"
    "rows.sort(key=lambda r: r['name'].lower())\n"
    "print(json.dumps(rows, ensure_ascii=False))\n"
)

def _nlm_python():
    """Find the Python executable inside the environment where nlm (notebooklm-mcp-cli) is installed."""
    cands = [os.environ.get("NLM_PYTHON")]
    if OS == "windows":
        tgt = _nlm_target(NLM)
        if tgt: cands.append(tgt)
        for d in (os.environ.get("UV_TOOL_DIR"), _shared_uv_dirs()[0]):
            if d: cands.append(os.path.join(d, UV_TOOL, "Scripts", "python.exe"))
        for e in ("APPDATA", "LOCALAPPDATA"):
            if os.environ.get(e): cands.append(os.path.join(os.environ[e], "uv", "tools", UV_TOOL, "Scripts", "python.exe"))
        for c in msix_nlm_copies(): cands.append(os.path.join(c["path"], "Scripts", "python.exe"))
    else:
        if os.environ.get("UV_TOOL_DIR"):
            cands.append(os.path.join(os.environ["UV_TOOL_DIR"], UV_TOOL, "bin", "python"))
        cands += [os.path.expanduser(f"~/.local/share/uv/tools/{UV_TOOL}/bin/python"),
                  os.path.expanduser(f"~/Library/Application Support/uv/tools/{UV_TOOL}/bin/python")]
    if NLM and os.path.exists(NLM):
        try:
            with open(NLM, "rb") as fh: first = fh.readline(300)
            if first.startswith(b"#!"):
                sh = first[2:].decode("utf-8", "ignore").strip().split()
                if sh and "python" in os.path.basename(sh[0]).lower(): cands.insert(1, sh[0])
                elif len(sh) >= 2 and os.path.basename(sh[0]) == "env" and "python" in sh[1].lower(): cands.insert(1, shutil.which(sh[1]))
        except OSError: pass
        cands.append(os.path.join(os.path.dirname(os.path.realpath(NLM)), "python.exe" if OS == "windows" else "python"))
    return next((p for p in cands if p and os.path.exists(p)), None)

def _query_python_dists(py):
    """Run importlib.metadata inside `py` and return sorted list of package dicts."""
    if not py: return []
    try:
        p = subprocess.run([py, "-c", _DIST_QUERY], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=30)
        return json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip().startswith("[") else []
    except Exception: return []

def _write_local_sbom_xlsx(sbom, scripts_info, nlm_pkgs, other_pkgs, out_path):
    """Write a 4-sheet human-readable Excel SBOM (Overview, CLI & MCP (nlm), Other Tools, Local Scripts)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.table import Table, TableStyleInfo
    bad = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="1E3A5F")
    head_font = Font(bold=True, color="FFFFFF")
    bold_font = Font(bold=True)
    wrap_top = Alignment(vertical="top", wrap_text=True)

    def header(ws, cols):
        ws.append(cols)
        for c in ws[1]: c.fill = head_fill; c.font = head_font; c.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 24; ws.freeze_panes = "A2"

    def row(ws, vals):
        ws.append([bad.sub(" ", v) if isinstance(v, str) else v for v in vals])
        for c in ws[ws.max_row]:
            if c.data_type == "f": c.data_type = "s"; c.quotePrefix = True
            c.alignment = wrap_top

    props = {p["name"]: p["value"] for p in sbom["metadata"].get("properties", [])}
    ws1 = wb.active; ws1.title = "Overview"
    header(ws1, ["Field", "Value"])
    for k, v in (
        ("Project", "notebooklm-chat-sync"),
        ("Skill Version", SKILL_VERSION),
        ("Core Script Version", VERSION),
        ("License", "MIT"),
        ("SBOM Standard", "CycloneDX 1.5 (local environment snapshot)"),
        ("Generated (UTC)", sbom["metadata"]["timestamp"]),
        ("Operating System", props.get("os", OS)),
        ("Python Version", props.get("python", sys.version.split()[0])),
        ("nlm (notebooklm-mcp-cli) Version", props.get("nlm_version", "not found")),
        ("CLI & MCP (nlm) Packages", len(nlm_pkgs)),
        ("Other Runtime / MCP Tools", len(other_pkgs)),
        ("Local Sync Scripts", len(scripts_info)),
        ("Machine-Readable SBOM", os.path.basename(out_path).replace(".xlsx", ".cdx.json")),
        ("Note", "Generated on this computer from actual installed environments (user home paths omitted for privacy)."),
    ):
        row(ws1, [k, v]); ws1.cell(ws1.max_row, 1).font = bold_font
    ws1.column_dimensions["A"].width = 34; ws1.column_dimensions["B"].width = 74
    t1 = Table(displayName="LocalSBOMOverview", ref=f"A1:B{ws1.max_row}")
    t1.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True); ws1.add_table(t1)

    ws2 = wb.create_sheet("CLI & MCP (nlm)")
    header(ws2, ["Package", "Version", "License", "Package URL (PURL)", "Summary"])
    for p in nlm_pkgs: row(ws2, [p["name"], p["version"], p["license"], p["purl"], p["summary"]])
    for col, w in zip("ABCDE", (28, 16, 26, 40, 58)): ws2.column_dimensions[col].width = w
    if ws2.max_row >= 2:
        t2 = Table(displayName="LocalSBOMNlm", ref=f"A1:E{ws2.max_row}")
        t2.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True); ws2.add_table(t2)

    ws3 = wb.create_sheet("Other Tools")
    header(ws3, ["Tool / Package", "Type", "Version", "License", "Package URL (PURL)", "Notes"])
    for p in other_pkgs: row(ws3, [p["name"], p["type"], p["version"], p["license"], p["purl"], p["notes"]])
    for col, w in zip("ABCDEF", (24, 14, 16, 22, 38, 56)): ws3.column_dimensions[col].width = w
    if ws3.max_row >= 2:
        t3 = Table(displayName="LocalSBOMOther", ref=f"A1:F{ws3.max_row}")
        t3.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True); ws3.add_table(t3)

    ws4 = wb.create_sheet("Local Scripts")
    header(ws4, ["Script", "Version", "Bytes", "SHA-256"])
    for s in scripts_info: row(ws4, [s["file"], s["version"], s["bytes"], s["sha256"]])
    for col, w in zip("ABCD", (30, 12, 12, 68)): ws4.column_dimensions[col].width = w
    if ws4.max_row >= 2:
        t4 = Table(displayName="LocalSBOMScripts", ref=f"A1:D{ws4.max_row}")
        t4.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True); ws4.add_table(t4)

    tmp = out_path + ".tmp"
    wb.save(tmp); wb.close(); os.replace(tmp, out_path)

def sbom_cmd():
    """2.15: generate local CycloneDX 1.5 JSON + human-readable Excel SBOM of this machine's nlm, openpyxl, MCP and scripts."""
    out_dir = arg("--out") or os.path.join(ROOT or default_new_root(), "scratch")
    os.makedirs(out_dir, exist_ok=True)
    sync_dir = paths(ROOT)["sync"] if ROOT and os.path.exists(os.path.join(paths(ROOT)["sync"], "claude_sync.py")) else HERE
    scripts_info = []
    for f in scripts_of(sync_dir):
        p = os.path.join(sync_dir, f)
        m = re.search(r"^(?:const )?VERSION = ['\"]([\d.]+)|VERSION ([\d.]+)", rt(p), re.M)
        scripts_info.append({"file": f, "version": (m.group(1) or m.group(2)) if m else "", "bytes": os.path.getsize(p), "sha256": file_sha256(p)})

    nlm_ver = "not found"
    if NLM:
        try:
            rc, out = run(["--version"], timeout=30)
            m = re.search(r"\d+\.\d+[\w.]*", out) if rc == 0 else None
            if m: nlm_ver = m.group(0)
        except Exception: pass
    nlm_py = _nlm_python()
    nlm_pkgs = _query_python_dists(nlm_py)

    other_pkgs = []
    try:
        import importlib.metadata as im
        for pkg, note in (("openpyxl", "Review spreadsheet & local SBOM Excel output"), ("et-xmlfile", "Dependency of openpyxl")):
            try:
                d = im.distribution(pkg); mt = d.metadata
                lic = (mt.get("License-Expression") or mt.get("License") or "").strip()
                if not lic or "\n" in lic or len(lic) > 80:
                    cls = [c.split(" :: ")[-1].strip() for c in (mt.get_all("Classifier") or []) if c.startswith("License ::")]
                    lic = "; ".join(dict.fromkeys(cls))[:80]
                other_pkgs.append({"name": pkg, "type": "library", "version": d.version, "license": lic,
                                   "purl": f"pkg:pypi/{pkg}@{d.version}", "notes": note})
            except im.PackageNotFoundError: pass
    except Exception: pass
    mcp_name, _, mcp_ver = CHROME_DEVTOOLS_MCP.partition("@")
    other_pkgs.append({"name": mcp_name, "type": "application", "version": mcp_ver, "license": "BSD-3-Clause",
                       "purl": f"pkg:npm/{mcp_name}@{mcp_ver}",
                       "notes": "Chrome DevTools MCP pinned by sync-chrome --mcp-config (bundled package, 0 runtime npm dependencies)"})

    ts = now()
    components = [
        {"type": "library", "name": p["name"], "version": p["version"], "purl": p["purl"],
         **({"licenses": [{"license": {"name": p["license"]}}]} if p["license"] else {}),
         **({"description": p["summary"]} if p["summary"] else {}),
         "properties": [{"name": "source", "value": "notebooklm-mcp-cli"}]}
        for p in nlm_pkgs
    ] + [
        {"type": p["type"], "name": p["name"], "version": p["version"], "purl": p["purl"],
         **({"licenses": [{"license": {"name": p["license"]}}]} if p["license"] else {}),
         "description": p["notes"], "properties": [{"name": "source", "value": "local-runtime"}]}
        for p in other_pkgs
    ]
    bom = {
        "bomFormat": "CycloneDX", "specVersion": "1.5", "serialNumber": f"urn:uuid:{uuid.uuid4()}", "version": 1,
        "metadata": {
            "timestamp": ts,
            "component": {"type": "application", "name": "notebooklm-chat-sync", "version": SKILL_VERSION,
                          "purl": f"pkg:github/ohpargsohp/notebooklm-chat-sync@v{SKILL_VERSION}", "licenses": [{"license": {"id": "MIT"}}]},
            "properties": [{"name": "os", "value": platform.platform()}, {"name": "python", "value": sys.version.split()[0]},
                           {"name": "nlm_version", "value": nlm_ver}],
        },
        "components": components,
    }
    json_path = os.path.join(out_dir, "sbom-local.cdx.json")
    dj(bom, json_path, indent=2)
    xlsx_path = os.path.join(out_dir, "sbom-local.xlsx")
    try:
        _write_local_sbom_xlsx(bom, scripts_info, nlm_pkgs, other_pkgs, xlsx_path)
    except ImportError:
        xlsx_path = None
    print(json.dumps({"json": json_path, "xlsx": xlsx_path, "scripts": len(scripts_info), "nlm_version": nlm_ver,
                      "nlm_packages": len(nlm_pkgs), "other_tools": len(other_pkgs), "mcp_pinned": CHROME_DEVTOOLS_MCP},
                     ensure_ascii=False, indent=1))

TEMP_NAME_RE = re.compile(r"_(gem-c_[0-9a-f]{2}|gpt-[0-9a-f]{4}|agy-[0-9a-f]{4}|[0-9a-f]{8})(_p\d+)?\.md$")   # a failed upload keeps upload's temporary file name
def leftovers(L, ledger):
    """2.11: sources a failed upload left in NotebookLM. The ledger alone cannot tell: it misses those of a timed-out run and keeps
    ones that are long gone. So: list the synced notebooks, take every source the ledger does not use, and see which chat it is."""
    seenf = os.path.join(paths(ROOT)["scratch"], "leftovers.json"); yes = "--yes" in sys.argv
    if yes and not os.path.exists(seenf): sys.exit("STOP: run leftovers without --yes first and show the user the list. Nothing was deleted.")
    E = L["conversations"]; idx = {e["id"]: e for e in E}
    used = {s["id"] for e in E for k in ("sources", "pending_delete", "duplicates") for s in e.get(k, [])}
    short = {i[:8] for i in idx}; failed = {s["id"]: e for e in E for s in e.get("orphan_sources", [])}
    names = {(e.get("nb"), e["name"]) for e in E}; nbs = {e.get("nb") for e in E}
    found, unknown, unread, there, listed = [], [], [], set(), set()
    N = {nb: t for nb, t in notebooks().items() if nb in nbs or owned(t)}
    print(f"CHECKING {len(N)} notebooks, a few seconds each", flush=True)
    for nb, title in N.items():
        S = retry(lambda: sources(nb), lambda r: r is not None)
        if S is None: unread.append(title); continue
        there |= {s["id"] for s in S}; listed.add(nb); later, odd = [], set()
        hit = lambda s, why: found.append({"id": s["id"], "title": s["title"], "notebook": title, "why": why})
        for s in S:
            if s["id"] in used: continue
            if s["id"] in failed: hit(s, "recorded as a failed upload"); continue
            tmp = TEMP_NAME_RE.search(s["title"])
            if tmp and tmp.group(1) in short: hit(s, "still has upload's temporary file name"); continue
            if any(k in str(s.get("type", "")).lower() for k in ("pdf", "web", "url", "youtube", "drive", "audio", "video", "image")): continue
            mp = part_of(s["title"])
            if mp and mp[0] > 1: later.append(s); continue
            rc, out = retry(lambda: run(["source", "content", s["id"], "--json"]), lambda r: r[0] == 0)
            if rc != 0: unread.append(f"{title} | {s['title']}"); continue
            uid = chat_id(out[:4000]); e = idx.get(uid)
            if not uid: continue   # the user's own source
            if e: hit(s, "a second copy of a chat the ledger has elsewhere" if e.get("sources") else "a copy of a chat the ledger has as " + e["status"])
            else: unknown.append(f"{title} | {s['title']}"); odd.add(PART_RE.sub("", s["title"]))
        for s in later:   # later parts carry no chat link, only the title
            base = PART_RE.sub("", s["title"])
            if (nb, base) in names and base not in odd: hit(s, "a part that no chat in the ledger uses")
    for f in found: print("LEFTOVER", f["notebook"], "|", f["title"], f["id"], "|", f["why"])
    for u in unknown: print("UNKNOWN", u, "| a chat that is not in the ledger: not a leftover, never deleted here")
    for u in unread: print("UNREADABLE", u, "| not checked, run leftovers again later")
    stale = 0
    for e in E:   # recorded leftovers that NotebookLM no longer has: forget them, so pending stops mentioning them
        if e.get("orphan_sources") and e.get("nb") in listed:
            keep = [s for s in e["orphan_sources"] if s["id"] in there]; stale += len(e["orphan_sources"]) - len(keep)
            e["orphan_sources"] = keep
            if not keep: del e["orphan_sources"]
    if stale: print(f"CLEANED {stale} records of leftovers that are already gone from NotebookLM"); save(L, ledger)
    if not yes:
        dj([f["id"] for f in found], seenf)
        if found: print("DRY RUN: nothing was deleted (NotebookLM has no trash). Show the list to the user; after a clear yes run: leftovers --yes")
    else:
        shown = set(lj(seenf)); new = [f for f in found if f["id"] not in shown]
        gone, left = delete_each([f for f in found if f["id"] in shown]); ids = {s["id"] for s in gone}
        for e in E:
            if e.get("orphan_sources"):
                e["orphan_sources"] = [s for s in e["orphan_sources"] if s["id"] not in ids]
                if not e["orphan_sources"]: del e["orphan_sources"]
        save(L, ledger); os.remove(seenf)
        print(f"DELETED {len(gone)} | failed {len(left)}")
        if new: print(f"NOT DELETED {len(new)}: not in the list the user saw. Run leftovers again and ask.")
        if left: sys.exit(1)
    print("LEFTOVER COUNT", len(found), f"| notebooks checked {len(listed)}", f"| not checked {len(unread)}" if unread else "")

def run_nlm():
    """Run nlm with the arguments as they are; --out FILE writes its output as UTF-8."""
    if not NLM: sys.exit("STOP: nlm not found. Run: python claude_sync.py doctor")
    a = sys.argv[2:]
    if "--out" in a:   # 2.9: Python writes the file itself, so the shell never re-encodes the text
        i = a.index("--out"); out = a[i + 1] if i + 1 < len(a) else sys.exit("STOP: --out needs a file name")
        a = a[:i] + a[i + 2:]
        p = subprocess.run([NLM] + a, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
        body = p.stdout
        if "--json" in a and body.lstrip()[:1] not in ("[", "{"):   # drop any banner lines before the JSON
            k = min([j for j in (body.find("["), body.find("{")) if j >= 0] or [0]); body = body[k:]
        with open(out, "w", encoding="utf-8") as fh: fh.write(body)
        print(f"WROTE {out} ({len(body)} chars, exit {p.returncode})")
        if p.stderr.strip(): print(p.stderr.strip()[-800:])
        sys.exit(p.returncode)
    sys.exit(subprocess.run([NLM] + a, env=env).returncode)

def show_known(L):
    """Every uploaded chat, grouped by snapshot time: what the browser script skips."""
    g = {}
    for e in L["conversations"]:
        if e["status"] != "failed": g.setdefault(e["snapshot_at"], []).append(e["id"][:8])
    print(json.dumps({k: " ".join(v) for k, v in g.items()}))

def skips(cmd, files, L, ledger):
    """List the chats the user decided not to import, or forget them (unskip)."""
    S = {e["id"]: e for e in L["conversations"] if e["status"] == "skipped_user"}
    if cmd == "skips":
        for e in S.values(): print("SKIP", e["id"], "|", e["name"])
        print("SKIP COUNT", len(S)); return
    ids = list(S) if "--all" in sys.argv else files
    bad = [i for i in ids if i not in S]
    if bad: sys.exit(f"STOP: not in the list of skipped chats: {bad[:5]}. Run skips to see the IDs. Nothing was done.")
    if not files and "--all" not in sys.argv: sys.exit("STOP: give the chat IDs that skips lists, or --all. Nothing was done.")
    L["conversations"] = [e for e in L["conversations"] if e["id"] not in set(ids)]; save(L, ledger)
    print(f"UNSKIPPED {len(ids)}: they count as new again in the next sync")

def plan(path, idx):
    """Compare an export with the ledger: NEW / CHANGED / UNCHANGED, and write the assign template."""
    X = lj(path); titles = notebooks(); assign = {}; again = 0
    for x in X:
        e = idx.get(x["id"])
        if e is None or e["status"] == "failed": st = "NEW"
        elif x["updated_at"] > e["snapshot_at"]: st = "NEW" if e["status"] == "skipped_user" else "CHANGED"
        else: st = "UNCHANGED"
        if x.get("msgs", 1) == 0: st += "(EMPTY)"
        nb = (e or {}).get("nb", "")
        assign[x["id"]] = {"name": x["name"], "status": st, "nb": nb, "notebook": titles.get(nb, ""), "updated_at": x["updated_at"]}
        if not st.startswith("UNCHANGED"):
            was = st == "NEW" and (e or {}).get("status") == "skipped_user"; again += was
            print(f'{st:10} {x["id"][:8]} {x["name"]} -> {titles.get(nb, "?? not classified yet")}' + (" (skipped before, continued since)" if was else ""))
    out = path[:-5] + ".assign.json"
    dj({"conversations": assign, "notebooks": {v: k for k, v in titles.items()}}, out, indent=1)
    print("SUMMARY", {s: sum(1 for a in assign.values() if a["status"].startswith(s)) for s in ("NEW", "CHANGED", "UNCHANGED")})
    if again: print(f"NOTE: {again} chats the user skipped before have new messages; ask again")
    print("ASSIGN TEMPLATE", out)

def assign(ap, cp, L, idx, ledger):
    """Put the confirmed notebook of every chat into the assign file; remember the skipped ones."""
    # classification.json: {conversation id (with or without gem-/gpt- prefix): notebook title, or "SKIP"}
    create = "--create" in sys.argv
    A, C = lj(ap), lj(cp)
    def look(cid):
        if cid in C: return C[cid]
        for p in ("gem-", "gpt-", "agy-"):
            if cid.startswith(p) and cid[len(p):] in C: return C[cid[len(p):]]
    titles = notebooks(); by_title = {v: k for k, v in titles.items()}
    keep, out, skip, bad = {}, {}, [], []
    for cid, a in A["conversations"].items():
        st, t = a.get("status", ""), look(cid)
        if t is None and (st.startswith("UNCHANGED") or "EMPTY" in st): keep[cid] = a; continue
        if t is None and st.startswith("CHANGED") and a.get("nb") in titles: keep[cid] = a; continue
        if t is None: bad.append(cid)
        elif t in SKIP_WORDS: skip.append(cid)
        else: out[cid] = (a, t)
    if bad: sys.exit(f"STOP: {len(bad)} conversations have no classification; nothing saved. First: {bad[:5]}")
    if not out and not keep and not skip: sys.exit("STOP: nothing to assign; nothing saved")
    need = sorted({t for _, t in out.values()} - set(by_title))
    unowned = [t for t in need if not owned(t)]
    if unowned and "--allow-unowned" not in sys.argv:   # 2.8: rebuild-ledger / doctor only recognise owned prefixes
        sys.exit(f"STOP: new notebooks {unowned} don't start with any prefix in policy.json owned_notebook_prefixes "
                 f"{policy()['owned_notebook_prefixes']}: rebuild-ledger would not find them later. Rename them, or add "
                 "the prefix to policy.json (ask the user), or rerun with --allow-unowned. Nothing saved.")
    if need:
        if not create: sys.exit(f"STOP: notebooks not found (ask the user, then rerun with --create): {need}")
        if len(titles) + len(need) > 95:
            sys.exit(f"STOP: {len(titles)} + {len(need)} new notebooks > 95 (limit ~100). Ask the user which categories to merge.")
        for t in need:
            rc, o = run(["notebook", "create", t])
            if rc != 0: sys.exit(f"STOP: creating {t} failed: {o[-200:]}")
            print("CREATED", t, flush=True)
        titles = notebooks(); by_title = {v: k for k, v in titles.items()}
    listed = A["conversations"]; A["conversations"] = {**keep, **{cid: {**a, "nb": by_title[t], "notebook": t} for cid, (a, t) in out.items()}}
    # 2.12: remember what the user decided not to import. Before, the same chats were fetched, converted and shown again on every run.
    # Like removed duplicates they come back when the user continues them: a "hello" chat may have become a real one.
    n = 0
    for cid in skip:
        a, e = listed[cid], idx.get(cid)
        if not a.get("updated_at") or (e and e["status"] not in ("failed", "skipped_user")): continue   # an uploaded chat stays as it is
        idx[cid] = {"id": cid, "name": a["name"], "status": "skipped_user", "snapshot_at": a["updated_at"], "via": "sync",
                    **{k: e[k] for k in ("nb", "orphan_sources") if e and e.get(k)}}; n += 1
    A["skipped"] = skip
    dj(A, ap, indent=1)
    if n: L["conversations"] = list(idx.values()); save(L, ledger); print(f"REMEMBERED {n} skipped chats: not fetched again until they are continued (undo: skips, unskip)")
    print("ASSIGNED", len(out), "| KEPT", len(keep), "| SKIPPED", len(skip))
    for k, v in collections.Counter(t for _, t in out.values()).most_common(): print(f"{v:5} {k}")

def upload(path, assign_path, L, idx, ledger):
    """Upload new and changed chats, check each one, and save the ledger after every chat."""
    X = lj(path); A = lj(assign_path)["conversations"]; md = paths(ROOT)["md"]; delete_old = "--delete-old" in sys.argv
    if delete_old and "--yes" not in sys.argv:   # 2.8: deletion is permanent; the flag alone is not consent
        sys.exit("STOP: --delete-old deletes the old NotebookLM sources permanently. Ask the user first, then add --yes.")
    # --reupload id1,id2,…: upload these again even if unchanged (e.g. the converter got better);
    # their old sources go to pending_delete exactly like a CHANGED conversation (deleted only with --delete-old or delete-pending)
    force = set(filter(None, (arg("--reupload") or "").split(",")))
    unknown = force - {x["id"] for x in X}
    if unknown: sys.exit(f"STOP --reupload ids not in the export: {sorted(unknown)[:5]}")
    limit = int(arg("--limit") or 0)   # upload only the first N, then stop: read them in NotebookLM before the full run
    if "--skip-lint" not in sys.argv:
        bad = lint_scan(X)
        if len(bad) / max(len(X), 1) > 0.02:
            sys.exit(f"STOP lint: {len(bad)}/{len(X)} conversations still carry web-UI markup. Run: python claude_sync.py lint {path}\n"
                     "(--skip-lint only if the user has looked at the flagged ones and accepts them)")
    attempted = 0; tally = collections.Counter()
    titles = notebooks(); day = datetime.date.today().strftime("%Y%m%d")
    os.makedirs(os.path.join(md, day), exist_ok=True)
    for x in X:
        a = A.get(x["id"]); e = idx.get(x["id"])
        if not a or (e and e["status"] == "skipped_user" and not a.get("nb")): continue
        if e and x["updated_at"] <= e["snapshot_at"] and e["status"] in ("uploaded", "skipped_empty", "removed_dupe") and x["id"] not in force:
            continue
        if x.get("msgs", 1) == 0:
            ne = {"id": x["id"], "name": x["name"], "status": "skipped_empty", "snapshot_at": x["updated_at"], "via": "sync"}
            idx[x["id"]] = ne; L["conversations"] = list(idx.values()); save(L, ledger); print("EMPTY", x["name"]); tally["empty"] += 1; continue
        if limit and attempted >= limit:
            print(f"LIMIT {limit} reached: open these in NotebookLM and check them before running without --limit"); break
        attempted += 1
        nb = a["nb"]
        if nb not in titles:
            print("FAIL no/unknown notebook", x["name"], nb); tally["failed"] += 1; continue
        body = x["text"].split("\n", 1)
        text = body[0] + "\n" + head("分類", titles[nb]) + (body[1] if len(body) > 1 else "")
        parts = [text[i:i + CHUNK] for i in range(0, len(text), CHUNK)] or [text]
        before = retry(lambda: sources(nb), lambda r: r is not None)
        if before is None: print("FAIL cannot list", titles[nb], "|", x["name"]); tally["failed"] += 1; continue
        before = {s["id"] for s in before}; ok = True
        for n, chunk in enumerate(parts, 1):
            suffix = T("（第{}部分，共{}部分）", n, len(parts)) if len(parts) > 1 else ""
            if n > 1: chunk = f'# {x["name"]}{suffix}\n\n{T("（接續上一部分）")}\n\n' + chunk
            fn = os.path.join(md, day, f'{safe(x["name"])}_{x["id"][:8]}{"_p%d" % n if len(parts) > 1 else ""}.md')
            with open(fn, "w", encoding="utf-8") as fh: fh.write(chunk)
            rc, out = run(["source", "add", nb, "--file", fn, "--title", x["name"] + suffix, "--wait", "--wait-timeout", "300"])
            if rc != 0: ok = False; print("FAIL add", x["name"], out[-200:].replace("\n", " ")); break
        after = retry(lambda: sources(nb), lambda r: r is not None)
        if after is None: print("FAIL cannot list", titles[nb], "after the upload |", x["name"]); after = []
        new = [{"id": s["id"], "title": s["title"]} for s in after if s["id"] not in before]
        ne = dict(e or {}); ne.update({"id": x["id"], "name": x["name"], "nb": nb, "notebook": titles[nb],
                                       "parts": len(parts), "chars": len(x["text"]), "via": "sync"})
        if not ok or len(new) != len(parts):
            ne["last_error"] = f"{now()} upload incomplete ({len(new)}/{len(parts)})"
            ne.setdefault("orphan_sources", []).extend(new)
            if not e or e["status"] == "skipped_user": ne.update({"status": "failed", "snapshot_at": "1970-01-01T00:00:00Z"})
            idx[x["id"]] = ne; L["conversations"] = list(idx.values()); save(L, ledger); tally["failed"] += 1
            if ok: print("FAIL verify", x["name"], f"({len(new)}/{len(parts)} sources found after upload)")
            continue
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
        idx[x["id"]] = ne; L["conversations"] = list(idx.values()); save(L, ledger)
        print(("REPLACED " if old else "NEW ") + titles[nb], "|", x["name"], f"({len(parts)} part)", flush=True)
        tally["replaced" if old else "new"] += 1
    print("DONE", " | ".join(f"{k} {tally[k]}" for k in ("new", "replaced", "empty", "failed")))
    if tally["failed"]: print("NEXT: run the same command again (finished chats are skipped), then leftovers: a failed upload can leave a source behind")
    if tally["failed"]: sys.exit(1)   # 2.10: a run with failures is not a success (bg-status then says "failed"); rerun to retry them

def remove_dupes(path, L, idx, ledger):
    """Delete the sources of these chats one by one and mark them removed_dupe."""
    want = [i for i in re.split(r"[,\s]+", rt(path)) if i]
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
        save(L, ledger)
    print(f"REMOVED {n}/{len(todo)} conversations")

def pending(cmd, L, ledger):
    """List the old versions waiting to be deleted; delete-pending --yes deletes only the ones the user saw."""
    seenf = os.path.join(paths(ROOT)["scratch"], "pending_delete.json"); yes = "--yes" in sys.argv
    todo = [(e, s) for e in L["conversations"] for s in e.get("pending_delete", [])]
    if cmd == "delete-pending" and todo and yes and not os.path.exists(seenf):
        sys.exit("STOP: run pending (or delete-pending without --yes) first and show the user the list. Nothing was deleted.")
    for e, s in todo: print("PENDING", e["name"], "|", s["title"], s["id"])
    if cmd == "pending" or (cmd == "delete-pending" and not yes):
        os.makedirs(os.path.dirname(seenf), exist_ok=True)
        dj([s["id"] for _, s in todo], seenf)
        if cmd == "delete-pending" and todo:   # 2.8: never delete without the user's yes
            print(f"DRY RUN: {len(todo)} old sources would be deleted permanently (NotebookLM has no trash). "
                  "Show the list to the user; after a clear yes run: delete-pending --yes")
    elif cmd == "delete-pending" and todo and yes:
        shown = set(lj(seenf)); skipped = 0
        for e in L["conversations"]:
            if not e.get("pending_delete"): continue
            mine = [s for s in e["pending_delete"] if s["id"] in shown]
            keep = [s for s in e["pending_delete"] if s["id"] not in shown]
            skipped += len(keep)
            if not mine: continue
            gone, left = delete_each(mine)
            if gone: e.setdefault("history", []).append({"deleted_at": now(), "deleted_old": gone})
            rem = left + keep
            if rem: e["pending_delete"] = rem
            else: e.pop("pending_delete", None)
            if left: print("FAIL delete", e["name"], len(left))
        save(L, ledger); os.remove(seenf)
        if skipped: print(f"NOT DELETED {skipped}: not in the list the user saw. Run pending again and ask.")
    elif cmd == "delete-pending" and not todo and yes and os.path.exists(seenf):
        os.remove(seenf)
    print("PENDING COUNT", len(todo))
    n = sum(len(e.get("orphan_sources", [])) for e in L["conversations"])
    if n: print(f"NOTE: failed uploads may have left {n} sources behind. Run leftovers: it checks NotebookLM and lists them.")

def _local_cfg_path(root):
    return os.path.join(paths(root)["sync"], "local_config.json")

def _read_local_cfg(root):
    p = _local_cfg_path(root)
    try: return lj(p) if os.path.exists(p) else {}
    except Exception: return {}

def _write_local_cfg(root, cfg):
    p = _local_cfg_path(root); os.makedirs(os.path.dirname(p), exist_ok=True)
    dj(cfg, p, indent=1)

def _run_git(repo, *args):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")

def _resolve_state_repo(files, root):
    repo = files[0] if files else _read_local_cfg(root).get("shared_state_repo")
    if not repo:
        sys.exit("STOP: give the path to your Private Git Repo (e.g. state-pull D:/Data/Antigravity-Backup). "
                 "Once linked, later state-pull / state-push commands remember it automatically.")
    return os.path.abspath(repo)

def state_pull(files, root):
    """2.17: Mode B multi-PC sync — pull shared uploaded_ledger.json & policy.json from a Private Git Repo."""
    repo = _resolve_state_repo(files, root)
    use_git = "--no-git" not in sys.argv
    if use_git:
        if not os.path.isdir(os.path.join(repo, ".git")):
            sys.exit(f"STOP: {repo} is not a git repository. Clone your Private Git Repo first.")
        rc, remotes = _run_git(repo, "remote")
        rc_u, _ = _run_git(repo, "rev-parse", "--verify", "@{u}") if (rc == 0 and remotes.strip()) else (1, "")
        if rc_u == 0:
            rc, out = _run_git(repo, "pull", "--rebase", "--autostash")
            if rc != 0: sys.exit(f"STOP: git pull --rebase failed:\n{out.strip()}")
            print("GIT PULL OK")
    st_dir = os.path.join(repo, "state")
    rem_ledger = os.path.join(st_dir, "uploaded_ledger.json")
    rem_policy = os.path.join(st_dir, "policy.json")
    rem_meta_p = os.path.join(st_dir, "state_meta.json")
    if not os.path.exists(rem_ledger):
        sys.exit(f"STOP: no shared ledger found at {rem_ledger}.\n"
                 "  - Mode B (direct NotebookLM sync on multiple PCs): run `python claude_sync.py state-push <repo>` on your primary PC first.\n"
                 "  - Mode A (backup-only PC for Antigravity chats): you do NOT need a ledger — just run `python antigravity_sync.py export <repo> --git-push`.")
    rem_L = lj(rem_ledger)
    rem_sha = file_sha256(rem_ledger)
    meta = lj(rem_meta_p) if os.path.exists(rem_meta_p) else {}
    P = paths(root)
    for k in ("exports", "scratch", "sync", "md"): os.makedirs(P[k], exist_ok=True)
    os.makedirs(os.path.dirname(P["ledger"]), exist_ok=True)
    cfg = _read_local_cfg(root)
    if os.path.exists(P["ledger"]):
        loc_sha = file_sha256(P["ledger"])
        if loc_sha != rem_sha:
            if "--force" not in sys.argv:
                last_sha = cfg.get("last_synced_ledger_sha256")
                if last_sha and loc_sha != last_sha:
                    sys.exit("STOP: local ledger has unpushed changes since your last sync. "
                             "Run `state-push` first, or pass --force to overwrite local with remote. Nothing was changed.")
                if not last_sha:
                    loc_L = lj(P["ledger"])
                    if len(loc_L.get("conversations", [])) > len(rem_L.get("conversations", [])) or (loc_L.get("updated_at", "") > rem_L.get("updated_at", "")):
                        sys.exit("STOP: existing local ledger looks newer or larger than remote state. "
                                 "Run `state-push` first, or pass --force to overwrite local with remote. Nothing was changed.")
            bak = P["ledger"][:-5] + datetime.datetime.now().strftime(".bak_before_pull_%Y%m%d_%H%M%S.json")
            shutil.copy2(P["ledger"], bak)
            print("BACKUP local ledger ->", bak)
    # Copy skill scripts to <root>/sync if missing (never downgrade newer installed scripts)
    me = os.path.abspath(__file__); src_dir = os.path.dirname(me)
    if os.path.normcase(src_dir) != os.path.normcase(os.path.abspath(P["sync"])):
        st = scripts_state(src_dir, P["sync"])
        if st["state"] in ("missing", "outdated"):
            for f in scripts_of(src_dir): shutil.copy2(os.path.join(src_dir, f), os.path.join(P["sync"], f))
            print("COPIED scripts ->", P["sync"])
    tmp = P["ledger"] + ".tmp"
    shutil.copy2(rem_ledger, tmp); os.replace(tmp, P["ledger"])
    if os.path.exists(rem_policy):
        pol_p = os.path.join(P["sync"], "policy.json")
        loc_pol = lj(pol_p) if os.path.exists(pol_p) else {}
        merged = dict(lj(rem_policy))
        merged["storage_root"] = loc_pol.get("storage_root") or root
        if "sync_chrome_port" in loc_pol: merged["sync_chrome_port"] = loc_pol["sync_chrome_port"]
        dj(merged, pol_p, indent=1)
    cfg.update({"shared_state_repo": repo, "last_synced_state_at": meta.get("updated_at") or now(),
                "last_synced_host": meta.get("host") or "", "last_synced_ledger_sha256": rem_sha})
    _write_local_cfg(root, cfg)
    n = len(rem_L.get("conversations", []))
    print(f"STATE-PULL OK {n} entries (from {meta.get('host') or 'unknown'} @ {meta.get('updated_at') or rem_L.get('updated_at', '')}) -> {root}")

def state_push(files, root):
    """2.17: Mode B multi-PC sync — push local uploaded_ledger.json & sanitized policy.json to a Private Git Repo."""
    P = paths(root)
    if not os.path.exists(P["ledger"]):
        sys.exit(f"STOP: no local ledger found at {P['ledger']}. Nothing to push.")
    repo = _resolve_state_repo(files, root)
    use_git = "--no-git" not in sys.argv
    has_remote, rc_u, remotes = False, 1, ""
    if use_git:
        if not os.path.isdir(os.path.join(repo, ".git")):
            sys.exit(f"STOP: {repo} is not a git repository. Initialize or clone your Private Git Repo first.")
        rc, remotes = _run_git(repo, "remote")
        has_remote = rc == 0 and bool(remotes.strip())
        rc_u, _ = _run_git(repo, "rev-parse", "--verify", "@{u}") if has_remote else (1, "")
        if has_remote and rc_u == 0:
            rc, out = _run_git(repo, "pull", "--rebase", "--autostash")
            if rc != 0: sys.exit(f"STOP: git pull --rebase failed:\n{out.strip()}")
    st_dir = os.path.join(repo, "state"); os.makedirs(st_dir, exist_ok=True)
    rem_ledger = os.path.join(st_dir, "uploaded_ledger.json")
    rem_policy = os.path.join(st_dir, "policy.json")
    rem_meta_p = os.path.join(st_dir, "state_meta.json")
    loc_sha = file_sha256(P["ledger"])
    cfg = _read_local_cfg(root)
    if os.path.exists(rem_ledger) and "--force" not in sys.argv:
        rem_sha = file_sha256(rem_ledger)
        last_sha = cfg.get("last_synced_ledger_sha256")
        if rem_sha != loc_sha and rem_sha != last_sha:
            meta = lj(rem_meta_p) if os.path.exists(rem_meta_p) else {}
            sys.exit(f"STOP: remote ledger in {st_dir} was updated by {meta.get('host') or 'another PC'} "
                     f"at {meta.get('updated_at') or 'unknown'} since your last state-pull. "
                     "Run `state-pull` first (or reconcile), or pass --force if you intentionally want to overwrite remote.")
    L = lj(P["ledger"]); n = len(L.get("conversations", []))
    tmp = rem_ledger + ".tmp"; shutil.copy2(P["ledger"], tmp); os.replace(tmp, rem_ledger)
    pol_p = os.path.join(P["sync"], "policy.json")
    if os.path.exists(pol_p):
        pol = dict(lj(pol_p))
        for k in ("storage_root", "sync_chrome_port"): pol.pop(k, None)   # machine-specific: never leak across PCs
        dj(pol, rem_policy, indent=1)
    host = arg("--host") or platform.node() or "unknown"; ts = now()
    dj({"host": host, "updated_at": ts, "entries": n, "ledger_sha256": loc_sha}, rem_meta_p, indent=1)
    if use_git:
        _run_git(repo, "add", "state")
        rc, st = _run_git(repo, "status", "--porcelain", "--", "state")
        if not st.strip():
            print("GIT: state unchanged")
        else:
            rc, out = _run_git(repo, "commit", "-m", f"state({host}): update ledger ({n} entries)")
            if rc != 0: sys.exit(f"STOP: git commit failed:\n{out.strip()}")
            print(f"GIT COMMIT OK ({n} entries)")
        if has_remote:
            push_args = ("push",) if rc_u == 0 else ("push", "-u", remotes.strip().splitlines()[0], "HEAD")
            rc, out = _run_git(repo, *push_args)
            if rc != 0: sys.exit(f"STOP: git push failed:\n{out.strip()}")
            print("GIT PUSH OK")
    cfg.update({"shared_state_repo": repo, "last_synced_state_at": ts,
                "last_synced_host": host, "last_synced_ledger_sha256": loc_sha})
    _write_local_cfg(root, cfg)
    print(f"STATE-PUSH OK {n} entries -> {st_dir} (host={host})")

COMMANDS = {   # name: (min files, max files, {option: type, None = switch}); bg and nlm pass their arguments on
    "snippet": (1, 1, {"--auto-download": None, "--selftest-only": None, "--as-function": None}),
    "sync-chrome": (0, 0, {"--port": int, "--chrome": str, "--launcher-only": None, "--mcp-config": None, "--status": None, "--stop": None,
                           "--hold": None, "--minutes": int}),
    "find-download": (1, 1, {"--dir": str, "--since-min": float}), "doctor": (0, 0, {}),
    "setup-nlm": (0, 0, {"--apply": None, "--clean-old": None}),
    "sbom": (0, 0, {"--out": str}), "init": (0, 0, {"--force": None}),
    "state-pull": (0, 1, {"--force": None, "--no-git": None}),
    "state-push": (0, 1, {"--force": None, "--no-git": None, "--host": str}),
    "rebuild-ledger": (0, 0, {"--force": None, "--allow-unreadable": None}), "known": (0, 0, {}), "import-official": (1, 1, {}),
    "bg-status": (0, 1, {"--lines": int}), "bg-stop": (1, 1, {}), "sha256": (1, None, {}),
    "lint": (1, 1, {"--max-ratio": float}), "dupes": (2, None, {}), "plan": (1, 1, {}),
    "assign": (2, 2, {"--create": None, "--allow-unowned": None}),
    "upload": (2, 2, {"--limit": int, "--delete-old": None, "--yes": None, "--reupload": str, "--skip-lint": None}),
    "pending": (0, 0, {}), "delete-pending": (0, 0, {"--yes": None}), "leftovers": (0, 0, {"--yes": None}),
    "remove-dupes": (1, 1, {"--yes": None}), "skips": (0, 0, {}), "unskip": (0, None, {"--all": None}),
}

def main():
    files = check_args(COMMANDS) if sys.argv[1:2] not in (["_bgwrap"], ["bg"], ["nlm"]) else []
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "_bgwrap": return bgwrap(sys.argv[2])
    if cmd == "bg": return bg(sys.argv[2:])
    if cmd == "bg-status": return bg_status(files[0] if files else None, int(arg("--lines") or 15))
    if cmd == "bg-stop": return bg_stop(sys.argv[2])
    if cmd == "sha256": return sha256(files)
    if cmd == "find-download": return find_download(sys.argv[2])
    if cmd == "sync-chrome": return sync_chrome()
    if cmd == "nlm": return run_nlm()
    if cmd in WRITERS and not os.environ.get("CLAUDE_SYNC_BG_JOB") and os.path.isdir(os.path.join(ROOT or default_new_root(), "scratch", "bg")):
        busy = [j["name"] for j in jobs() if j["state"] in ("running", "starting") and j["argv"] and j["argv"][0] in WRITERS]
        if busy: sys.exit(f"STOP: background job {busy} is writing the ledger right now. Wait for it (bg-status) or bg-stop it.")
    if cmd == "doctor": return doctor()
    if cmd == "setup-nlm": return setup_nlm()
    if cmd == "sbom": return sbom_cmd()
    if cmd == "dupes": return dupes(files[0], files[1:])
    if cmd == "lint": return lint(sys.argv[2], float(arg("--max-ratio") or 0.02))
    if cmd in ("init", "state-pull", "state-push", "rebuild-ledger", "import-official"):
        root = arg("--root") or ROOT or default_new_root()
        if cmd in WRITERS: lock(root, cmd)
        if cmd == "init": return init(root)
        if cmd == "state-pull": return state_pull(files, root)
        if cmd == "state-push": return state_push(files, root)
        if not NLM and cmd != "import-official": sys.exit("STOP: nlm not found. Run doctor for the fix.")
        if cmd == "rebuild-ledger": return rebuild(root, "--force" in sys.argv)
        return import_official(sys.argv[2], root)
    if not NLM: sys.exit("STOP: nlm not found. Run: python claude_sync.py doctor")
    if not ROOT or not os.path.exists(paths(ROOT)["ledger"]):
        sys.exit(f"STOP: no ledger found ({ROOT or 'no data root'}). Do NOT treat everything as new (would re-upload all).\n"
                 "Run: python claude_sync.py doctor  -> then rebuild-ledger (or init for a first-time setup).")
    LEDGER = paths(ROOT)["ledger"]
    if cmd in WRITERS: lock(ROOT, cmd)   # before the ledger is read
    L = lj(LEDGER); idx = {e["id"]: e for e in L["conversations"]}

    if cmd == "snippet": return make_snippet(sys.argv[2], L)
    if cmd == "leftovers": return leftovers(L, LEDGER)
    if cmd == "known": return show_known(L)
    if cmd in ("skips", "unskip"): return skips(cmd, files, L, LEDGER)
    if cmd == "plan": return plan(files[0], idx)
    if cmd == "assign": return assign(files[0], files[1], L, idx, LEDGER)
    if cmd == "upload": return upload(files[0], files[1], L, idx, LEDGER)
    if cmd == "remove-dupes": return remove_dupes(files[0], L, idx, LEDGER)
    if cmd in ("pending", "delete-pending"): return pending(cmd, L, LEDGER)
    print(__doc__)

if __name__ == "__main__":
    main()

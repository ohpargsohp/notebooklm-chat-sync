"""Antigravity local conversations -> clean Markdown (for multi-PC Private Git Repo) -> NotebookLM.  VERSION 1.0
Reuses claude_sync.py (same ledger, plan, review.xlsx, assign, upload, delete-pending, rebuild-ledger).

Two-PC workflow (Private Git Repo):
  PC A & PC B:  python antigravity_sync.py export <git_backup_dir> [--git-push] [--host NAME] [--ag-dir DIR]
                -> writes <git_backup_dir>/chats/<uuid>.md (only when changed; unique UUID per chat = zero merge conflicts)
  Primary PC:   python antigravity_sync.py import <git_backup_dir> [--git-pull] [--root DIR]
                -> <root>/exports/antigravity/antigravity_YYYYMMDD.json  (standard format for claude_sync.py)
  Stats:        python antigravity_sync.py stats <exports/antigravity/antigravity_*.json>

Then the normal flow on the Primary PC:
  python claude_sync.py lint <json>  ->  plan  ->  review.xlsx  ->  assign  ->  upload  ->  pending / delete-pending --yes
Ledger ids are "agy-<uuid>"; the source header link is antigravity://conversation/<uuid>.
"""
import collections, datetime, glob, json, os, platform, re, sqlite3, subprocess, sys, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import claude_sync as cs

VERSION = "1.0"
T, head = cs.T, cs.head
PREFIX = "agy-"
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
META_RE = re.compile(r"\n<!-- agy-meta: (\{[^\n]+\}) -->\s*$")
USER_REQ_RE = re.compile(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", re.S)
ADD_META_RE = re.compile(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", re.S)
SETTINGS_CHG_RE = re.compile(r"<USER_SETTINGS_CHANGE>.*?</USER_SETTINGS_CHANGE>", re.S)


def clean_user_content(text):
    """Strip Antigravity's <USER_REQUEST> / <ADDITIONAL_METADATA> / <USER_SETTINGS_CHANGE> wrappers."""
    if not text: return ""
    t = SETTINGS_CHG_RE.sub("", ADD_META_RE.sub("", text))
    m = USER_REQ_RE.search(t)
    if m: t = USER_REQ_RE.sub(lambda mm: mm.group(1), t)
    return t.strip()


def default_ag_dir():
    return os.environ.get("ANTIGRAVITY_DIR") or os.path.expanduser(os.path.join("~", ".gemini", "antigravity"))


def iso(t):
    """RFC3339 / SQLite datetime (with 0-9 fractional digits) or epoch -> 'YYYY-MM-DDTHH:MM:SS.ffffffZ' (UTC)."""
    if t in (None, ""): return "1970-01-01T00:00:00.000000Z"
    try:
        if isinstance(t, (int, float)):
            d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
        else:
            s = str(t).strip().replace(" ", "T").replace("Z", "+00:00")
            # Python 3.10 fromisoformat rejects >6 fractional digits (Antigravity writes 7)
            s = re.sub(r"(\.\d{6})\d+", r"\1", s)
            d = datetime.datetime.fromisoformat(s)
            if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
            d = d.astimezone(datetime.timezone.utc)
        return d.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    except Exception:
        return str(t)


def local_hm(ts_str):
    """ISO timestamp -> local 'YYYY-MM-DD HH:MM' for readable speaker headers."""
    if not ts_str: return ""
    try:
        s = re.sub(r"(\.\d{6})\d+", r"\1", str(ts_str).strip().replace(" ", "T").replace("Z", "+00:00"))
        d = datetime.datetime.fromisoformat(s)
        if d.tzinfo is None: d = d.replace(tzinfo=datetime.timezone.utc)
        return d.astimezone().strftime("%Y-%m-%d %H:%M")
    except Exception:
        return ""


def workspace_label(uris_raw):
    """Extract clean folder basenames from workspace_uris (JSON array or delimited string) without leaking full user paths."""
    if not uris_raw: return T("無專案")
    items = None
    s = str(uris_raw).strip()
    if s.startswith("["):
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list): items = [str(x) for x in parsed if x]
        except ValueError: pass
    if items is None: items = [p for p in re.split(r"[\s,;]+", s) if p]
    names = []
    for part in items:
        p = urllib.parse.unquote(urllib.parse.urlparse(part).path if "://" in part else part).rstrip("/\\")
        b = os.path.basename(p)
        if b and b not in names: names.append(b)
    return ", ".join(names) if names else T("無專案")


def load_summaries(ag_dir):
    """Read top-level conversations from conversation_summaries.db (read-only; falls back to scanning brain/)."""
    db = os.path.join(ag_dir, "conversation_summaries.db")
    out = {}
    if os.path.exists(db):
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            rows = con.execute(
                "SELECT conversation_id, title, last_modified_time, workspace_uris, parent_conversation_id, nesting_depth "
                "FROM conversation_summaries"
            ).fetchall()
            con.close()
            for cid, title, mtime, ws, parent, depth in rows:
                if parent or (depth or 0) > 0: continue   # skip subagents
                out[cid] = {"id": cid, "title": (title or "").strip(), "updated_at": iso(mtime), "workspace": workspace_label(ws)}
            return out
        except Exception as ex:
            print(f"WARN: could not read conversation_summaries.db ({ex}); scanning brain/ directly", flush=True)
    brain = os.path.join(ag_dir, "brain")
    if os.path.isdir(brain):
        for cid in os.listdir(brain):
            tx = os.path.join(brain, cid, ".system_generated", "logs", "transcript.jsonl")
            if UUID_RE.match(cid) and os.path.exists(tx):
                out[cid] = {"id": cid, "title": "", "updated_at": iso(os.path.getmtime(tx)), "workspace": T("無專案")}
    return out


def read_transcript(ag_dir, cid):
    """Extract clean (role, time_str, text, attachments) turns from transcript.jsonl (+ transcript_full.jsonl for truncated lines)."""
    logs = os.path.join(ag_dir, "brain", cid, ".system_generated", "logs")
    tx = os.path.join(logs, "transcript.jsonl")
    full = os.path.join(logs, "transcript_full.jsonl")
    if not os.path.exists(tx): return [], None
    full_lines = None

    def get_full_content(line_no, fallback):
        nonlocal full_lines
        if not os.path.exists(full): return fallback
        if full_lines is None:
            try:
                with open(full, encoding="utf-8", errors="replace") as fh: full_lines = fh.readlines()
            except OSError:
                full_lines = []
        if 0 <= line_no < len(full_lines):
            try:
                d = json.loads(full_lines[line_no])
                if isinstance(d.get("content"), str): return d["content"]
            except Exception: pass
        return fallback

    turns, last_ts = [], None
    with open(tx, encoding="utf-8", errors="replace") as fh:
        for idx, ln in enumerate(fh):
            if not ln.strip(): continue
            try: d = json.loads(ln)
            except Exception: continue
            ty = d.get("type")
            if ty not in ("USER_INPUT", "PLANNER_RESPONSE"): continue
            ts = d.get("created_at")
            if ts: last_ts = ts
            content = d.get("content")
            if not isinstance(content, str): content = ""
            if "content" in (d.get("truncated_fields") or []):
                content = get_full_content(idx, content)
            content = content.strip()
            atts = []
            if ty == "USER_INPUT":
                content = clean_user_content(content)
                for m in d.get("media") or []:
                    if isinstance(m, dict) and m.get("uri"):
                        atts.append(os.path.basename(str(m["uri"]).replace("\\", "/")))
                if not content and not atts: continue
                turns.append(("user", ts, content, atts))
            else:
                if not content: continue   # skip intermediate tool-call-only / thinking-only planner steps
                turns.append(("assistant", ts, content, []))
    return turns, last_ts


def render_markdown(meta, turns, host):
    """Render one Antigravity conversation as clean Markdown with rebuild-ledger anchors and metadata trailer."""
    cid = meta["id"]
    first_user = next((txt for role, _, txt, _ in turns if role == "user" and txt), "")
    title = meta["title"] or re.sub(r"\s+", " ", first_user).strip()[:60] or T("（未命名對話）")
    upd = meta["updated_at"]
    ws = meta["workspace"]
    out = (
        f"# 【Antigravity】{title}\n"
        + head("來源", "Antigravity")
        + head("裝置", host)
        + head("工作區", ws)
        + head("最後更新", upd[:10])
        + head("連結", f"antigravity://conversation/{cid}")
    )
    for role, ts, txt, atts in turns:
        att_txt = "\n".join(T("【附件：{}】", a) for a in atts)
        if role == "user":
            hm = local_hm(ts)
            who = T("🙋 使用者（{}）", hm) if hm else T("🙋 使用者")
            out += f"\n## {who}\n" + (att_txt + "\n" if att_txt else "") + (f"{txt}\n" if txt else "")
        else:
            out += f"\n## 🤖 Antigravity\n{txt}\n"
    trailer = json.dumps({"id": PREFIX + cid, "name": "【Antigravity】" + title, "updated_at": upd,
                          "project": ws, "host": host, "msgs": len(turns)}, ensure_ascii=False)
    return out + f"\n<!-- agy-meta: {trailer} -->\n"


def run_git(repo, *args):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def do_export(out_dir):
    ag_dir = cs.arg("--ag-dir") or default_ag_dir()
    host = cs.arg("--host") or platform.node() or "unknown"
    chats_dir = os.path.join(out_dir, "chats")
    os.makedirs(chats_dir, exist_ok=True)
    summaries = load_summaries(ag_dir)
    written, unchanged, empty = 0, 0, 0
    for cid, meta in sorted(summaries.items()):
        turns, last_ts = read_transcript(ag_dir, cid)
        if not turns: empty += 1; continue
        if last_ts and iso(last_ts) > meta["updated_at"]: meta["updated_at"] = iso(last_ts)
        md = render_markdown(meta, turns, host)
        dst = os.path.join(chats_dir, f"{cid}.md")
        if os.path.exists(dst) and cs.rt(dst) == md:
            unchanged += 1; continue
        tmp = dst + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as fh: fh.write(md)
        os.replace(tmp, dst)
        written += 1
    print(f"EXPORTED {written} changed | {unchanged} unchanged | {empty} empty -> {chats_dir} (host={host})")
    if "--git-push" in sys.argv:
        if not os.path.isdir(os.path.join(out_dir, ".git")):
            sys.exit(f"STOP: {out_dir} is not a git repository. Initialize or clone your Private Git Repo first.")
        rc, remotes = run_git(out_dir, "remote")
        has_remote = rc == 0 and bool(remotes.strip())
        rc_u, _ = run_git(out_dir, "rev-parse", "--verify", "@{u}") if has_remote else (1, "")
        if has_remote and rc_u == 0:
            rc, out = run_git(out_dir, "pull", "--rebase", "--autostash")
            if rc != 0: sys.exit(f"STOP: git pull --rebase failed:\n{out.strip()}")
        run_git(out_dir, "add", "chats")
        rc, st = run_git(out_dir, "status", "--porcelain", "--", "chats")
        if not st.strip():
            print("GIT: nothing new to commit")
        else:
            rc, out = run_git(out_dir, "commit", "-m", f"sync({host}): update {written} Antigravity conversations")
            if rc != 0: sys.exit(f"STOP: git commit failed:\n{out.strip()}")
            print(f"GIT COMMIT OK ({written} updated)")
        if has_remote:
            push_args = ("push",) if rc_u == 0 else ("push", "-u", remotes.strip().splitlines()[0], "HEAD")
            rc, out = run_git(out_dir, *push_args)
            if rc != 0: sys.exit(f"STOP: git push failed:\n{out.strip()}")
            print("GIT PUSH OK")


def parse_md(path):
    """Parse one exported <uuid>.md back into claude_sync.py's standard export entry."""
    raw = cs.rt(path)
    m = META_RE.search(raw)
    if m:
        meta = json.loads(m.group(1))
        text = raw[:m.start()] + "\n"
        return {"id": meta["id"], "name": meta["name"], "updated_at": meta["updated_at"],
                "project": meta.get("project") or T("無專案"), "host": meta.get("host") or "",
                "msgs": int(meta.get("msgs", 0)), "text": text}
    # Fallback for hand-edited .md without trailer
    stem = os.path.splitext(os.path.basename(path))[0]
    cid = PREFIX + stem if UUID_RE.match(stem) else PREFIX + stem
    first = raw.splitlines()[0].lstrip("# ").strip() if raw.splitlines() else T("（未命名對話）")
    dm = cs.UPDATED_RE.search(raw[:1000])
    upd = (dm.group(1) + "T23:59:59.000000Z") if dm else iso(os.path.getmtime(path))
    msgs = len(re.findall(r"^## (?:🙋|🤖) ", raw, re.M))
    return {"id": cid, "name": first, "updated_at": upd, "project": T("無專案"), "host": "", "msgs": msgs, "text": raw}


def do_import(src_dir, root):
    if "--git-pull" in sys.argv:
        if not os.path.isdir(os.path.join(src_dir, ".git")):
            sys.exit(f"STOP: {src_dir} is not a git repository.")
        rc, out = run_git(src_dir, "pull", "--rebase", "--autostash")
        if rc != 0: sys.exit(f"STOP: git pull --rebase failed:\n{out.strip()}")
        print("GIT PULL OK")
    chats_dir = os.path.join(src_dir, "chats") if os.path.isdir(os.path.join(src_dir, "chats")) else src_dir
    files = sorted(glob.glob(os.path.join(chats_dir, "*.md")))
    if not files: sys.exit(f"STOP: no .md files found in {chats_dir}")
    conv = sorted((parse_md(f) for f in files), key=lambda x: x["updated_at"], reverse=True)
    dst_dir = os.path.join(cs.paths(root)["exports"], "antigravity"); os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, f"antigravity_{datetime.date.today():%Y%m%d}.json")
    if os.path.exists(dst): dst = dst[:-5] + datetime.datetime.now().strftime("_%H%M%S.json")
    cs.dj(conv, dst)
    hosts = dict(collections.Counter(x.get("host") or "unknown" for x in conv))
    print("IMPORTED", len(conv), "conversations | empty", sum(1 for x in conv if x["msgs"] == 0), "| hosts", hosts, "->", dst)
    print("NEXT  python claude_sync.py plan", dst)


def stats(f):
    X = cs.lj(f)
    print("TOTAL", len(X), "| EMPTY", sum(1 for x in X if x["msgs"] == 0), "| CHARS", sum(len(x["text"]) for x in X),
          "| >400k chars (will split)", sum(1 for x in X if len(x["text"]) > cs.CHUNK))
    print("BY HOST", dict(collections.Counter(x.get("host") or "unknown" for x in X).most_common()))
    print("BY PROJECT", dict(collections.Counter(x["project"] for x in X).most_common()))
    for x in sorted(X, key=lambda x: len(x["text"]), reverse=True)[:5]:
        print("LONGEST", len(x["text"]), x["name"])


COMMANDS = {
    "export": (1, 1, {"--ag-dir": str, "--host": str, "--git-push": None}),
    "import": (1, 1, {"--git-pull": None}),
    "stats": (1, 1, {}),
}


def main():
    files = cs.check_args(COMMANDS)
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "export": return do_export(files[0])
    if cmd == "import": return do_import(files[0], cs.arg("--root") or cs.ROOT or cs.default_new_root())
    if cmd == "stats": return stats(files[0])
    print(__doc__)


if __name__ == "__main__":
    main()

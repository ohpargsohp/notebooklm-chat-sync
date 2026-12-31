"""Gemini (gemini.google.com) conversations -> NotebookLM.  Reuses claude_sync.py (ledger, plan, upload, delete).  VERSION 1.5
  import <json|folder> [--root DIR]   output of gemini_snippet.js (a list, or {"data":[...]} batches; a folder merges
                                      every gemini_part_*.json / gemini_sync_*.json in it)
                                      -> <root>/exports/gemini/gemini_YYYYMMDD.json  (same shape as the Claude export)
  known                               Gemini ids already in the ledger -> paste into gemini_snippet.js KNOWN
  stats <exports/gemini/gemini_*.json>
Then:  python claude_sync.py plan <gemini_YYYYMMDD.json>  ->  classify  ->  upload  ->  pending / delete-pending
Ledger ids are "gem-c_<16 hex>"; the source header link is https://gemini.google.com/app/<16 hex>.
"""
import json, os, re, sys, glob, datetime, collections, html
from html.parser import HTMLParser
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import claude_sync as cs

VERSION = "1.5"
T, head = cs.T, cs.head   # the words written into sources, in the user's language (claude_sync.lang)
PREFIX = "gem-"
CHIP_RE = re.compile(r"https?://googleusercontent\.com/immersive_entry_chip/\d+")
OTHER_PH_RE = re.compile(r"https?://googleusercontent\.com/[a-z_]+/\d+")

def iso(ts):
    """[seconds, nanos] or seconds -> 'YYYY-MM-DDTHH:MM:SS.ffffffZ' (UTC)."""
    if not ts: return "1970-01-01T00:00:00.000000Z"
    if isinstance(ts, list): ms = int(ts[0]) * 1000 + (int(ts[1]) // 1_000_000 if len(ts) > 1 and ts[1] else 0)
    else: ms = int(float(ts) * 1000)
    # integer milliseconds: exactly the same rounding as the browser side (ts[0]*1000 + floor(nanos/1e6))
    d = datetime.datetime.fromtimestamp(ms // 1000, datetime.timezone.utc) + datetime.timedelta(milliseconds=ms % 1000)
    return d.strftime("%Y-%m-%dT%H:%M:%S.%fZ")

def local(sec):
    """1.3: this computer's own time zone (was fixed to UTC+8)."""
    return datetime.datetime.fromtimestamp(sec).astimezone().strftime("%Y-%m-%d %H:%M") if sec else ""

class _Text(HTMLParser):
    SKIP = {"style", "script", "svg", "head"}
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "table", "pre", "hr"}
    def __init__(self):
        super().__init__(); self.out = []; self.skip = 0
    def handle_starttag(self, tag, a):
        if tag in self.SKIP: self.skip += 1
        elif tag in self.BLOCK: self.out.append("\n")
        if tag in ("h1", "h2", "h3") and not self.skip: self.out.append("#" * int(tag[1]) + " ")
        if tag == "li" and not self.skip: self.out.append("- ")
        if tag in ("td", "th") and not self.skip: self.out.append(" | ")
    def handle_endtag(self, tag):
        if tag in self.SKIP and self.skip: self.skip -= 1
        elif tag in self.BLOCK: self.out.append("\n")
    def handle_data(self, d):
        if not self.skip: self.out.append(d)

def html_to_text(h):
    p = _Text(); p.feed(h); p.close()
    t = html.unescape("".join(p.out))
    t = re.sub(r"[ \t ]+", " ", t)
    t = re.sub(r"\n[ \t]+", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()

def canvas_body(v):
    c = v.get("content") or ""
    f = (v.get("file") or "").lower()
    if v.get("plain"): return c   # already converted to text in the browser
    if f.endswith((".html", ".htm")) or re.match(r"\s*<(!doctype|html)", c, re.I): return html_to_text(c)
    ext = os.path.splitext(f)[1].lstrip(".")
    if ext and ext not in ("md", "txt", "doc", "docx"): return f"```{ext}\n{c}\n```"
    return c

# ---- 1.5: Gemini's own page components (<FollowUp …/>, <Step …>, <Chart …/> …), found 2026-12-31 in 105 uploaded chats ----
# Rule: keep every word the user could see on the page, drop only the markup (and the hidden text a button would have sent).
_ATTRS = r"(?:[^<>\"]|\"[^\"]*\")*"
UI_RE = re.compile(r"<(?P<end>/?)(?P<tag>FollowUpPillGroup|FollowUp|ElicitationsGroup|Elicitations|Elicitation|StyleElicitation|Suggestion|Sequence|Steps|Step|"
                   r"TimelineEvent|Timeline|EntityCard|Carousel|BentoCard|Bento|Expansion|WritingBlock|GenerateWidget|TemplateWidget|FinanceWidget|"
                   r"AsyncImageGroup|Image|Chart)\b(?P<attrs>" + _ATTRS + r")>")
# Code is left alone: fences that start a line (a stray ``` inside a sentence is no fence) and `inline code`. One scan finds code and tags in
# reading order, so a backtick inside an attribute does not hide the tag, and a tag inside code is not one.
SCAN_RE = re.compile(r"^[ \t>]*(?:[-*+]|\d+\.)?[ \t]*(?P<f>`{3,}|~{3,})[^`\n]*\n(?:(?:.*?\n)??[ \t>]*(?P=f)[`~]*[ \t]*$|.*\Z)|"
                     r"(?<!`)(?P<q>`{1,2})(?!`)[^\n]*?(?<!`)(?P=q)(?!`)|" + UI_RE.pattern, re.S | re.M)
def _ui(m):
    tag, rest, a = m.group("tag"), m.group("attrs"), {}
    if not tag: return m.group(0)     # code
    if m.group("end"): return "\x02" if tag == "Expansion" else "\x04"
    for k, v in re.findall(r"(\w+)=\"([^\"]*)\"", rest):
        v = html.unescape(v).strip()
        if v and v not in a.get(k, ""): a[k] = f"{a[k]} — {v}" if a.get(k) else v     # some tags carry two titles: keep both
    one = lambda *ks: next((a[k] for k in ks if a.get(k)), "")
    braces = re.search(r"\w+=\{(.*)\}", rest, re.S); braces = braces.group(1) if braces else ""
    try: data = json.loads(braces)
    except ValueError: data = None
    two = lambda x, y: f"**{x}**" + (f" — {y}" if y else "") if x else y
    if tag in ("FollowUp", "ElicitationsGroup", "Elicitations"):
        t = one("label", "message", "query"); return T("【建議追問：{}】", t) if t else T("【建議追問】")
    if tag in ("Elicitation", "Suggestion"): return "- " + one("label", "prompt", "query")
    if tag == "FollowUpPillGroup":
        L = [x.get("label") or x.get("query") or "" for x in data if isinstance(x, dict)] if isinstance(data, list) else []
        return T("【建議追問】") + "".join("\n- " + x for x in L if x) if L else m.group(0)
    if tag in ("Step", "TimelineEvent", "BentoCard"): return two(one("title", "heading"), one("subtitle", "time", "subheading"))
    if tag == "EntityCard": return two(one("title"), "")
    if tag == "Expansion": return one("term") + "\x01"
    if tag in ("GenerateWidget", "TemplateWidget", "FinanceWidget"):
        t = one("title", "header_title"); return T("【互動內容（未匯入）：{}】", t) if t else T("【互動圖表（未匯入）】")
    if tag == "Image" or tag == "AsyncImageGroup":
        if tag == "Image" and not a: return m.group(0)
        t = one("caption", "alt", "query") or (T("、").join(x for x in data if isinstance(x, str)) if isinstance(data, list) else "")
        return T("【圖片（未匯入）：{}】", t) if t else T("【圖片（未匯入）】")
    if tag == "Chart": return T("資料：") + braces if braces else m.group(0)   # the numbers behind the chart
    return "\x04"        # Sequence, Steps, Timeline, Carousel, Bento, WritingBlock, StyleElicitation: only a frame around text that stays
def clean_ui(t):
    if not UI_RE.search(t): return t
    out = SCAN_RE.sub(_ui, t)
    out = re.sub("\x01([^\x01\x02]*)\x02", lambda m: T("{}（{}）", "", m.group(1)), out)
    # \x04 = a removed tag: its line goes too, and the blank lines around it become one
    out = re.sub(r"(?m)(?:^[ \t\x04]*\n)+", lambda m: m.group(0) if "\x04" not in m.group(0) else
                 "\n" if any("\x04" not in l for l in m.group(0).split("\n")[:-1]) else "", out)
    return re.sub("[\x01\x02\x04]", "", out)

def load_raw(src):
    files = []
    if os.path.isdir(src):
        files = sorted(glob.glob(os.path.join(src, "gemini_part_*.json")) + glob.glob(os.path.join(src, "gemini_sync_*.json")))
    else:
        files = [src]
    best = {}
    for f in files:
        d = cs.lj(f)   # 1.2: UTF-8 / BOM / UTF-16 all fine
        if isinstance(d, dict): d = d.get("data") or []
        for c in d:
            if isinstance(c, dict) and c.get("id") and c.get("turns") is not None:
                if c["id"] not in best or iso(c.get("ts")) >= iso(best[c["id"]].get("ts")): best[c["id"]] = c
    return list(best.values())

def convert(c):
    cid = c["id"]; short = cid[2:] if cid.startswith("c_") else cid
    title = (c.get("title") or "").strip() or T("（未命名對話）")
    gem = c.get("gem") or ""
    proj = T("Gem（{}）", gem[:12]) if gem and not gem.startswith("notebooks/") else T("Gemini 筆記本" if gem else "無專案")
    turns = c.get("turns") or []
    times = [t["time"] for t in turns if t.get("time")]
    # Canvas: keep only the last version of each file, where it last appears
    last_seen = {}
    for i, t in enumerate(turns):
        for v in t.get("canv") or []: last_seen[v.get("file")] = i
    upd = iso(c.get("ts"))
    out = (f"# 【Gemini】{title}\n" + head("來源", "Gemini") + head("專案", proj) + head("最後更新", upd[:10])
           + head("對話期間", f"{local(min(times)) if times else '?'} ～ {local(max(times)) if times else '?'}")
           + head("連結", f"https://gemini.google.com/app/{short}"))
    n = 0
    for i, t in enumerate(turns):
        canv_list = t.get("canv") or []
        canv = {v.get("file"): v for v in canv_list}
        chips = {ch.get("url"): ch for ch in t.get("chips") or []}
        used = set()
        def chip_sub(m):
            ch = chips.get(m.group(0)); f = ch and ch.get("file")
            if not f:   # no chip metadata in this turn -> chip/N is the N-th Canvas of the turn
                k = int(m.group(0).rsplit("/", 1)[1]); f = canv_list[k].get("file") if k < len(canv_list) else None
            v = canv.get(f); used.add(f)
            name = (ch and ch.get("title")) or (v and v.get("title")) or "Canvas"
            if v and last_seen.get(f) == i: return "\n" + T("【Canvas：{}】", name) + f"\n{canvas_body(v)}\n" + T("【Canvas 結束】") + "\n"
            if v: return T("【Canvas：{}（後面有更新版，這裡省略）】", name)
            return T("【Canvas：{}（內容未取得）】", name)
        reply = CHIP_RE.sub(chip_sub, cs.clean_markup(clean_ui(t.get("reply") or "")))   # 1.1: clean GenUI tags / inline marks first, so Canvas bodies are never touched
        for f, v in canv.items():   # Canvas edited in this turn but not referenced by a chip
            if f not in used and last_seen.get(f) == i:
                reply += "\n\n" + T("【Canvas：{}】", v.get("title") or f) + f"\n{canvas_body(v)}\n" + T("【Canvas 結束】") + "\n"
        reply = OTHER_PH_RE.sub(T("【圖片或媒體（未匯入）】"), reply).strip()
        user = (t.get("user") or "").strip()
        files = "\n".join(T("【附件：{}】", x) for x in t.get("files") or [])
        if user or files:
            out += "\n## " + T("🙋 使用者（{}）", local(t.get("time"))) + "\n" + (files + "\n" if files else "") + user + "\n"
        if reply:
            out += f"\n## 🤖 Gemini\n{reply}\n"
        if user or reply: n += 1
    if c.get("more"): out += "\n" + T("（注意：這篇對話可能還有更早的回合沒有抓到）") + "\n"
    return {"id": PREFIX + cid, "name": "【Gemini】" + title, "updated_at": upd, "project": proj, "msgs": n, "text": out}

def do_import(src, root):
    conv = sorted((convert(c) for c in load_raw(src)), key=lambda x: x["updated_at"], reverse=True)
    dst_dir = os.path.join(cs.paths(root)["exports"], "gemini"); os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, f"gemini_{datetime.date.today():%Y%m%d}.json")
    if os.path.exists(dst): dst = dst[:-5] + datetime.datetime.now().strftime("_%H%M%S.json")
    cs.dj(conv, dst)
    print("IMPORTED", len(conv), "conversations | empty", sum(1 for x in conv if x["msgs"] == 0), "->", dst)
    print("NEXT  python claude_sync.py plan", dst)

def known():
    if not cs.ROOT or not os.path.exists(cs.paths(cs.ROOT)["ledger"]):
        sys.exit("STOP: no ledger found. Run: python claude_sync.py doctor")
    g = {}
    for e in cs.lj(cs.paths(cs.ROOT)["ledger"])["conversations"]:
        if e["id"].startswith(PREFIX) and e["status"] != "failed":
            g.setdefault(e["snapshot_at"], []).append(e["id"][len(PREFIX):])
    print(json.dumps({k: " ".join(v) for k, v in g.items()}))

def stats(f):
    X = cs.lj(f)
    print("TOTAL", len(X), "| EMPTY", sum(1 for x in X if x["msgs"] == 0), "| CHARS", sum(len(x["text"]) for x in X),
          "| >400k chars (will split)", sum(1 for x in X if len(x["text"]) > cs.CHUNK))
    print("BY PROJECT", dict(collections.Counter(x["project"] for x in X).most_common()))
    for x in sorted(X, key=lambda x: len(x["text"]), reverse=True)[:5]:
        print("LONGEST", len(x["text"]), x["name"])

COMMANDS = {"import": (1, 1, {}), "known": (0, 0, {}), "stats": (1, 1, {})}

def main():
    cs.check_args(COMMANDS)
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "import" and len(sys.argv) > 2:
        return do_import(sys.argv[2], cs.arg("--root") or cs.ROOT or cs.default_new_root())
    if cmd == "known": return known()
    if cmd == "stats" and len(sys.argv) > 2: return stats(sys.argv[2])
    print(__doc__)

if __name__ == "__main__":
    main()

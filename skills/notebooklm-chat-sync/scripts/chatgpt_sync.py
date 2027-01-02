"""ChatGPT conversations -> NotebookLM.  Reuses claude_sync.py (same ledger, plan, upload, delete).  VERSION 1.6
  import <zip|folder|json> [--root DIR]  official export (conversations.json / conversations-NNN.json)
                                         or the output of chatgpt_snippet.js
                                         -> <root>/exports/chatgpt_YYYYMMDD.json  (same shape as the Claude export)
  known                                  ChatGPT ids already in the ledger -> paste into chatgpt_snippet.js KNOWN
  stats <exports/chatgpt_*.json>         counts: total / empty / by project / by month / longest
Then the normal flow:  python claude_sync.py plan <chatgpt_YYYYMMDD.json>  ->  upload  ->  pending / delete-pending
Ledger ids are "gpt-<uuid>" so they never collide with Claude ids.
"""
import json, os, re, sys, zipfile, datetime, glob, collections
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import claude_sync as cs

VERSION = "1.6"
T, head = cs.T, cs.head   # the words written into sources, in the user's language (claude_sync.lang)
PREFIX = "gpt-"
CONV_FILE_RE = re.compile(r"(^|[\\/])conversations(-\d+)?\.json$")
SKIP_TYPES = {"thoughts", "reasoning_recap", "user_editable_context", "model_editable_context",
              "system_error", "tether_browsing_display", "execution_output"}

def iso(t):
    """epoch float or ISO string -> 'YYYY-MM-DDTHH:MM:SS.ffffffZ' (UTC), so string comparison is time order."""
    if t in (None, ""): return "1970-01-01T00:00:00.000000Z"
    try:
        if isinstance(t, (int, float)):
            d = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
        else:
            d = datetime.datetime.fromisoformat(str(t).replace("Z", "+00:00")).astimezone(datetime.timezone.utc)
        return d.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
    except Exception:
        return str(t)

def load_raw(src):
    """Return a list of raw ChatGPT conversation objects (export shape: title, update_time, mapping, current_node)."""
    blobs = []
    if os.path.isdir(src):
        files = [f for f in glob.glob(os.path.join(src, "**", "*.json"), recursive=True) if CONV_FILE_RE.search(f)]
        blobs = [cs.rt(f) for f in sorted(files)]
    elif src.lower().endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            names = sorted(n for n in z.namelist() if CONV_FILE_RE.search(n))
            if not names: sys.exit("STOP: no conversations.json / conversations-NNN.json inside the zip")
            blobs = [z.read(n).decode("utf-8") for n in names]
    else:
        blobs = [cs.rt(src)]
    out = []
    for b in blobs:
        d = json.loads(b)
        if isinstance(d, dict): d = d.get("conversations") or d.get("items") or [d]
        out += [c for c in d if isinstance(c, dict) and "mapping" in c]
    best = {}
    for c in out:   # same conversation in two shards / two files -> keep the newest
        cid = c.get("conversation_id") or c.get("id")
        if cid and (cid not in best or iso(c.get("update_time")) > iso(best[cid].get("update_time"))):
            best[cid] = c
    return list(best.values())

def branch(c):
    """The thread the user last saw: walk parent links back from current_node."""
    mp = c.get("mapping") or {}
    cur, seen, chain = c.get("current_node"), set(), []
    while cur and cur in mp and cur not in seen:
        seen.add(cur); chain.append(mp[cur]); cur = mp[cur].get("parent")
    if not chain:   # no usable current_node -> fall back to time order of every node
        chain = sorted(mp.values(), key=lambda n: ((n.get("message") or {}).get("create_time") or 0))
        return [n["message"] for n in chain if n.get("message")]
    return [n["message"] for n in reversed(chain) if n.get("message")]

def msg_text(m):
    c = m.get("content") or {}
    ct = c.get("content_type")
    if ct in SKIP_TYPES: return ""
    if ct == "code":
        t = c.get("text") or ""
        return f"```{c.get('language') or ''}\n{t}\n```" if t.strip() else ""
    if ct == "tether_quote":
        return T("> 引用：{} {}\n> {}", c.get("title", ""), c.get("url", ""), c.get("text", ""))
    out = []
    for p in c.get("parts") or []:
        if isinstance(p, str): out.append(p)
        elif isinstance(p, dict):
            if "image" in str(p.get("content_type", "")): out.append(T("【圖片（未匯入）】"))
            elif isinstance(p.get("text"), str): out.append(p["text"])
    if not out and isinstance(c.get("text"), str): out.append(c["text"])
    return "\n".join(x for x in out if x.strip())

# GenUI tags and inline marks are cleaned by claude_sync.clean_markup (shared with gemini_sync.py)
from claude_sync import clean_genui, clean_marks, clean_markup

def canvas_text(m):
    """ChatGPT Canvas: the document lives in an assistant message sent to canmore.*"""
    c = m.get("content") or {}
    raw = c.get("text") or "".join(p for p in c.get("parts") or [] if isinstance(p, str))
    try: d = json.loads(raw or "{}")
    except Exception: return ""
    if not isinstance(d, dict): return ""
    body = d.get("content") or "\n".join(u.get("replacement", "") for u in d.get("updates", []) if isinstance(u, dict))
    return T("【Canvas：{}】", d.get("name") or T("未命名")) + "\n" + body if body else ""

def project_of(c):
    if c.get("_project_name"): return c["_project_name"]
    g = c.get("gizmo_id") or ""
    if g.startswith("g-p-"): return T("ChatGPT 專案（{}）", g[:14])
    if g: return T("自訂 GPT（{}）", g[:14])
    return T("無專案")

def convert(c):
    cid = c.get("conversation_id") or c.get("id")
    title = (c.get("title") or "").strip() or T("（未命名對話）")
    upd = iso(c.get("update_time") or c.get("create_time"))
    proj = project_of(c)
    t = (f"# 【ChatGPT】{title}\n" + head("來源", "ChatGPT") + head("專案", proj) + head("最後更新", upd[:10])
         + head("連結", f"https://chatgpt.com/c/{cid}"))
    n = 0
    for m in branch(c):
        role = (m.get("author") or {}).get("role")
        meta = m.get("metadata") or {}
        if meta.get("is_visually_hidden_from_conversation"): continue
        rcpt = m.get("recipient") or "all"
        if role == "assistant" and rcpt.startswith("canmore."): txt = canvas_text(m)
        elif role in ("user", "assistant") and rcpt == "all": txt = clean_markup(msg_text(m)) if role == "assistant" else msg_text(m)
        else: continue
        att = "\n".join(T("【附件：{}（檔案內容不在 ChatGPT 匯出裡）】", a.get("name", "")) for a in meta.get("attachments") or [])
        if not txt and not att: continue
        n += 1
        t += f"\n## {T('🙋 使用者') if role == 'user' else '🤖 ChatGPT'}\n" + (att + "\n" if att else "") + f"{txt}\n"
    return {"id": PREFIX + cid, "name": "【GPT】" + title, "updated_at": upd, "project": proj, "msgs": n, "text": t}

def do_import(src, root):
    raw = load_raw(src)
    conv = sorted((convert(c) for c in raw), key=lambda x: x["updated_at"], reverse=True)
    dst_dir = os.path.join(cs.paths(root)["exports"], "chatgpt"); os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, f"chatgpt_{datetime.date.today():%Y%m%d}.json")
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
            g.setdefault(e["snapshot_at"], []).append(e["id"][len(PREFIX):][:8])
    print(json.dumps({k: " ".join(v) for k, v in g.items()}))

def stats(f):
    X = cs.lj(f)
    print("TOTAL", len(X), "| EMPTY", sum(1 for x in X if x["msgs"] == 0),
          "| CHARS", sum(len(x["text"]) for x in X))
    print("BY PROJECT", dict(collections.Counter(x["project"] for x in X).most_common()))
    print("BY MONTH", dict(sorted(collections.Counter(x["updated_at"][:7] for x in X).items())))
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

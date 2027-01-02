"""Reassemble chunks returned by window.__gemChunk(i) / __clChunk(i) / __gptChunk(i).  VERSION 1.5

usage: python3 collect_chunks.py <expected_b64_len> <chunks> <out.json> [tag] [--dir DIR]…

Where the harness saves large tool results differs between Claude apps and versions, so 1.3 looks in all known places
(newest file wins) and you can add more with --dir or the env var CLAUDE_TOOL_RESULTS_DIR:
  /tmp/claude-tool-results/**          (Cowork-style sessions; files named …javascript_tool….txt, JSON [{"text": …}])
  ~/.claude/projects/**/tool-results/** (Claude Code-style sessions; plain text files with random names)
Each file may be JSON ([{"type":"text","text":…}] or a JSON string) or plain text; all three are read.

Chunk text is 'CHUNK:<tag>:<i>|<base64…>' (v1.1+, snippets that print a tag) or the old 'CHUNK<i>|<base64…>'.
Give the tag that __xxxPackAll() returned: only chunks of that batch are used, so an earlier batch's
chunk 0..N left in the same session can never be mixed in. Without a tag only old-style chunks in
…javascript_tool… files are read (random file names are only safe with a tag).
A short last chunk may be padded as '…|<base64>#PAD#####…' so the harness still saves it to a file
(results under ~100K characters are shown inline and never reach a file). Base64 never contains '#',
so everything from the first '#' on is dropped.
Stops (exit != 0) on a missing chunk, a wrong total length, or bad gzip/JSON; writes nothing then."""
import json, glob, os, re, sys, base64, gzip
for _s in (sys.stdout, sys.stderr):   # print UTF-8 whatever the console is: a chat title must not crash an English Windows (cp1252)
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

if not sys.argv[1:] or any(a in ("-h", "--help") for a in sys.argv[1:]):
    print(__doc__); sys.exit(0)
args = [a for i, a in enumerate(sys.argv[1:], 1) if a != "--dir" and sys.argv[i - 1] != "--dir"]
extra = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == "--dir" and i + 1 < len(sys.argv)]
if len(args) < 3:
    sys.exit("STOP: usage: collect_chunks.py <expected_b64_len> <chunks> <out.json> [tag] [--dir DIR]...")
try: want_len, n = int(args[0]), int(args[1])
except ValueError: sys.exit("STOP: expected_b64_len and chunks must be integers. Nothing was written.")
out = args[2]
tag = args[3] if len(args) > 3 else None
pat = re.compile(r"CHUNK:([A-Za-z0-9_.-]+):(\d+)\|") if tag else re.compile(r"CHUNK(\d+)\|")

roots = extra + [d for d in os.environ.get("CLAUDE_TOOL_RESULTS_DIR", "").split(os.pathsep) if d]
roots += ["/tmp/claude-tool-results"] + glob.glob(os.path.expanduser("~/.claude/projects/**/tool-results"), recursive=True)
files = {f for r in roots if os.path.isdir(r) for ext in ("txt", "json") for f in glob.glob(os.path.join(r, "**", "*." + ext), recursive=True)}
files = sorted(files, key=os.path.getmtime)   # newest wins

def text_of(f):
    with open(f, encoding="utf-8", errors="replace") as fh: raw = fh.read()
    try:
        j = json.loads(raw)
        if isinstance(j, list) and j and isinstance(j[0], dict): raw = j[0].get("text", "")
        elif isinstance(j, str): raw = j
    except Exception: pass
    t = raw.split("\n\n(captured at origin")[0].strip()
    if t.startswith('"') and t.endswith('"'): t = t[1:-1]
    return t

got, seen_in = {}, {}
for f in files:
    if not tag and "javascript_tool" not in os.path.basename(f): continue
    try: t = text_of(f)
    except Exception: continue
    m = pat.search(t[:400])                 # the marker sits at (or right after a short prefix near) the start
    if not m or "truncated" in t[-200:]: continue
    body = re.split(r"[#\"\s]", t[m.end():], maxsplit=1)[0]   # drop #PAD padding / closing quote / trailing text
    if tag:
        if m.group(1) != tag: continue
        i = int(m.group(2))
    else:
        i = int(m.group(1))
    got[i] = body; seen_in[i] = f
missing = [i for i in range(n) if i not in got]
if missing:
    sys.exit(f"STOP missing chunks {missing}" + (f" (tag {tag})" if tag else "") +
             f"\nsearched {len(files)} files under: {[r for r in roots if os.path.isdir(r)]}. "
             "If the harness saves results somewhere else, pass --dir <that folder>.")
b64 = "".join(got[i] for i in range(n))
if len(b64) != want_len: sys.exit(f"STOP length {len(b64)} != {want_len}")
try: d = json.loads(gzip.decompress(base64.b64decode(b64)).decode("utf-8"))
except Exception as e: sys.exit(f"STOP cannot decode: {e}")
tmp = out + ".tmp"
with open(tmp, "w", encoding="utf-8") as fh: json.dump(d, fh, ensure_ascii=False)
os.replace(tmp, out)   # closed first: Windows cannot replace an open file
cnt = len(d["data"]) if isinstance(d, dict) and "data" in d else (len(d) if isinstance(d, list) else "?")
print("OK items", cnt, "->", out, "| chunk files from:", sorted({os.path.dirname(f) for f in seen_in.values()}))

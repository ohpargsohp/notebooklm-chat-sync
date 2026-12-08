"""Reassemble chunks returned by window.__gemChunk(i) / __clChunk(i) / __gptChunk(i)
(the harness saves large tool results as files under /tmp/claude-tool-results). VERSION 1.2

usage: python3 collect_chunks.py <expected_b64_len> <chunks> <out.json> [tag]

Chunk text is 'CHUNK:<tag>:<i>|<base64…>' (v1.1, snippets that print a tag) or the old 'CHUNK<i>|<base64…>'.
Give the tag that __xxxPackAll() returned: only chunks of that batch are used, so an earlier batch's
chunk 0..N left in the same session can never be mixed in. Without a tag only old-style chunks are read.
A short last chunk may be padded as '…|<base64>#PAD#####…' so the harness still saves it to a file
(results under ~100K characters are shown inline and never reach /tmp/claude-tool-results). Base64 never
contains '#', so everything from the first '#' on is dropped.
Stops (exit != 0) on a missing chunk, a wrong total length, or bad gzip/JSON; writes nothing then."""
import json, glob, os, re, sys, base64, gzip

want_len, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
tag = sys.argv[4] if len(sys.argv) > 4 else None
pat = re.compile(r"CHUNK:([A-Za-z0-9_.-]+):(\d+)\|") if tag else re.compile(r"CHUNK(\d+)\|")
got = {}
files = sorted(glob.glob("/tmp/claude-tool-results/*/*javascript_tool*.txt"), key=os.path.getmtime)   # newest wins
for f in files:
    try: t = json.load(open(f))[0]["text"].split("\n\n(captured at origin")[0]
    except Exception: continue
    if t.startswith('"') and t.endswith('"'): t = t[1:-1]
    m = pat.match(t)
    if not m or "truncated" in t[-200:]: continue
    body = t[m.end():].split("#", 1)[0]   # drop #PAD padding
    if tag:
        if m.group(1) != tag: continue
        got[int(m.group(2))] = body
    else:
        got[int(m.group(1))] = body
missing = [i for i in range(n) if i not in got]
if missing: sys.exit(f"STOP missing chunks {missing}" + (f" (tag {tag})" if tag else ""))
b64 = "".join(got[i] for i in range(n))
if len(b64) != want_len: sys.exit(f"STOP length {len(b64)} != {want_len}")
try: d = json.loads(gzip.decompress(base64.b64decode(b64)).decode("utf-8"))
except Exception as e: sys.exit(f"STOP cannot decode: {e}")
tmp = out + ".tmp"
json.dump(d, open(tmp, "w", encoding="utf-8"), ensure_ascii=False); os.replace(tmp, out)
cnt = len(d["data"]) if isinstance(d, dict) and "data" in d else (len(d) if isinstance(d, list) else "?")
print("OK items", cnt, "->", out)

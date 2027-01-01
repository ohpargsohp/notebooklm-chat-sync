"""A stand-in for `nlm` (output shapes copied from notebooklm-mcp-cli 0.21.5) that stores notebooks in $FAKE_NLM_DB.

$FAKE_NLM_FAIL makes one thing fail, like NotebookLM does now and then:
  list:<notebook title>   content:<part of a source title>   add:<part of a source title>   auth
  half:<part of a source title>       adding fails, but the source stays, titled with the uploaded file's name
  list-with:<part of a source title>  a notebook cannot be listed any more once it has this source
$FAKE_NLM_SLOW: seconds each call takes
"""
import json, os, sys, time, uuid


def main():
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding="utf-8")
    a, path, fail = sys.argv[1:], os.environ["FAKE_NLM_DB"], os.environ.get("FAKE_NLM_FAIL", "")
    db = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}

    def save():
        with open(path, "w", encoding="utf-8") as fh: json.dump(db, fh, ensure_ascii=False)
    def out(x): print(json.dumps(x, indent=2, ensure_ascii=False))
    def die(msg): print(msg, file=sys.stderr); sys.exit(1)

    time.sleep(float(os.environ.get("FAKE_NLM_SLOW", "0")))
    kind, value = (fail.split(":", 1) + [""])[:2]
    cmd = " ".join(a[:2])
    if a[:1] == ["--version"]:
        ver = os.environ.get("FAKE_NLM_VERSION", "0.21.5")
        print(f"nlm version {ver}\nYou are on the latest version.")
    elif a[:1] == ["login"]: die("Authentication failed") if kind == "auth" else print("ok")
    elif kind == "auth": die("Authentication failed")
    elif cmd == "notebook list": out([{"id": k, "title": v["title"], "source_count": len(v["sources"])} for k, v in db.items()])
    elif cmd == "notebook create": db[str(uuid.uuid4())] = {"title": a[2], "sources": []}; save(); print("created")
    elif cmd == "source list":
        if kind == "list" and db[a[2]]["title"] == value: die("503 Service Unavailable")
        if kind == "list-with" and any(value in s["title"] for s in db[a[2]]["sources"]): die("503 Service Unavailable")
        out([{"id": s["id"], "title": s["title"], "type": "text", "url": "", "status": 2} for s in db[a[2]]["sources"]])
    elif cmd == "source add":
        title = a[a.index("--title") + 1]
        if kind == "add" and value in title: die("503 Service Unavailable")
        with open(a[a.index("--file") + 1], encoding="utf-8") as fh: text = fh.read()
        if kind == "half" and value in title:
            db[a[2]]["sources"].append({"id": str(uuid.uuid4()), "title": os.path.basename(a[a.index("--file") + 1]), "content": ""}); save(); die("processing failed")
        db[a[2]]["sources"].append({"id": str(uuid.uuid4()), "title": title, "content": text}); save(); print("Added source")
    elif cmd == "source content":
        s = next((s for v in db.values() for s in v["sources"] if s["id"] == a[2]), None)
        if not s or (kind == "content" and value in s["title"]): die("timed out")
        out({"title": s["title"], "content": s["content"], "char_count": len(s["content"])})
    elif cmd == "source delete":
        if len([x for x in a[2:] if not x.startswith("-")]) != 1: die("one id per call")
        for v in db.values(): v["sources"] = [s for s in v["sources"] if s["id"] != a[2]]
        save(); print("Deleted")
    else: die(f"fake-nlm: unknown command {a}")

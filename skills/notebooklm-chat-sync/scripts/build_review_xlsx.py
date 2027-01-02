"""Build the classification review workbook (any source), and read the user's changes back. Needs openpyxl.  VERSION 1.6
Runs wherever Python runs: the agent's workspace or the user's computer (any agent platform).
usage: python3 build_review_xlsx.py <export.json> <classification.json> <out.xlsx> [--existing nb_list.json] [--hide id1,id2] [--lang en|zh-TW]
       python3 build_review_xlsx.py --read <review.xlsx> <classification.json>      (1.4: --read may stand anywhere)
                       (1.2) copies every filled "Change to" / "改成" cell into classification.json (old file kept as .bak) and prints
                       what changed. The user can edit the .xlsx in Excel, Numbers, LibreOffice or Google Sheets
                       (download it back as .xlsx); on Claude a Sheets artifact works too.
  export.json          a standard export (list of {id, name, text, ...}) from claude/chatgpt/gemini import
  classification.json  {conversation id: notebook title or "SKIP"}; ids may omit the gem-/gpt- prefix
  nb_list.json         optional output of `nlm notebook list --json` (adds "existing sources" per notebook)
  --hide               ids whose title and first message are sensitive: shown as a neutral placeholder
  An <out.xlsx> that already exists is never overwritten: it is renamed to <out>.bak_<time>.xlsx first (1.4).
Language (1.3): --lang, else "language" in the policy.json next to this script, else the language of the export.
Sheets: Overview / 總覽 (count per notebook), Details / 明細 (one row per conversation, sorted by notebook, with a
        "Change to" / 改成 dropdown), Options / 選項 (hidden list behind the dropdown: Excel caps inline lists at 255 characters).
Import the result into a Sheets artifact (importFile); over 500 cells a file is the recommended way in.
"""
import datetime, json, os, re, sys, collections
for _s in (sys.stdout, sys.stderr):   # print UTF-8 whatever the console is: a chat title must not crash an English Windows (cp1252)
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass
try:
    from openpyxl import Workbook
    from openpyxl.worksheet.datavalidation import DataValidation
    from openpyxl.worksheet.table import Table, TableStyleInfo
except ImportError:
    sys.exit("STOP: this needs the Python package openpyxl. Ask the user, then run the command that `claude_sync.py doctor` gives as fix_openpyxl.")

SKIP_WORDS = ("SKIP", "（建議不匯入）", "（不匯入）", "(skip)")
WORDS = {
    "zh-TW": dict(skip="（建議不匯入）", overview="總覽", details="明細", options="選項", hidden="（敏感主題，標題省略）",
                  h1=["筆記本", "這次要放入", "筆記本現有來源", "狀態"], has="已有", new="新建", total="合計（匯入）", nnew=" 本新建",
                  h2=["要放入的筆記本", "標題", "第一句話", "改成（要改才填）", "對話 ID"]),
    "en": dict(skip="(skip)", overview="Overview", details="Details", options="Options", hidden="(sensitive topic, title hidden)",
               h1=["Notebook", "Chats to add", "Sources already there", "Status"], has="exists", new="new", total="Total to import", nnew=" new",
               h2=["Goes to notebook", "Title", "First message", "Change to (only if needed)", "Chat ID"]),
}
def words(X=()):
    """--lang > policy.json next to this script > the language the export is written in."""
    l, pol = arg("--lang"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "policy.json")
    if not l and os.path.exists(pol): l = json.loads(rt(pol)).get("language") or "zh-TW"
    if not l: l = "zh-TW" if any("\n- 最後更新：" in (x.get("text") or "")[:2000] for x in X) else "en"
    return WORDS["zh-TW" if l.lower().startswith("zh") else "en"]
BAD_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")   # not allowed in an .xlsx file: openpyxl refuses the whole sheet
def add_rows(ws, rows, formulas=()):
    """Append rows of plain text. A chat title starting with = stays text instead of becoming a live formula (1.3)."""
    for r in rows:
        ws.append([BAD_CHARS.sub(" ", v) if isinstance(v, str) else v for v in r])
        for c in ws[ws.max_row]:
            if c.data_type == "f" and c.column not in formulas: c.data_type = "s"; c.quotePrefix = True
def parse(a):
    """-> (files, options). 1.4: `… review.xlsx --read` used to be taken for "build" and overwrote the sheet the user had just edited."""
    files, opt, i = [], {}, 0
    while i < len(a):
        name, eq, val = a[i].partition("="); i += 1
        if not name.startswith("--"): files.append(a[i - 1]); continue
        if name in ("--read", "--help") and not eq: opt[name] = True; continue
        if name not in ("--existing", "--hide", "--lang"): sys.exit(f"STOP: no option {a[i - 1]}. It takes: --read --existing --hide --lang. Nothing was changed.")
        if not eq:
            if i >= len(a) or a[i].startswith("--"): sys.exit(f"STOP: {name} needs a value. Nothing was changed.")
            val = a[i]; i += 1
        opt[name] = val
    return files, opt
FILES, OPT = parse(sys.argv[1:])
arg = OPT.get

def first_user_line(text):
    m = re.search(r"## 🙋 (?:使用者|User)[^\n]*\n(.*?)(?:\n## |\Z)", text, re.S)
    s = re.sub(r"【附件：[^】]*】|\[Attachment: [^\]]*\]", "", m.group(1)) if m else ""
    return re.sub(r"\s+", " ", s).strip()[:60]

def rt(p):
    """UTF-8, UTF-8 BOM or UTF-16 (a PowerShell `>` redirect) all read the same (1.1)."""
    with open(p, "rb") as fh: b = fh.read()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"): return b.decode("utf-16")
    if len(b) >= 4 and b[1:4:2] == b"\x00\x00" and b[0] and b[2]: return b.decode("utf-16-le")
    return b.decode("utf-8-sig", errors="replace")

def main():
    X = json.loads(rt(FILES[0]))
    C = json.loads(rt(FILES[1]))
    out = FILES[2]; w_ = words(X); SKIP = w_["skip"]
    hide = set((arg("--hide") or "").split(",")) - {""}
    existing = {}
    if arg("--existing"):
        t = rt(arg("--existing"))
        existing = {n["title"]: n.get("source_count", 0) for n in json.loads(t[t.index("["):])}
    def look(cid):
        for k in (cid, cid[4:] if cid[:4] in ("gem-", "gpt-", "agy-") else None):
            if k and k in C: return C[k]
    rows, missing = [], []
    for x in X:
        nb = look(x["id"])
        if nb is None: missing.append(x["id"]); continue
        if nb in SKIP_WORDS: nb = SKIP
        bare = x["id"][4:] if x["id"][:4] in ("gem-", "gpt-", "agy-") else x["id"]
        sens = x["id"] in hide or bare in hide
        rows.append([nb, w_["hidden"] if sens else x["name"], "" if sens else first_user_line(x["text"]), x["id"]])
    if missing: sys.exit(f"STOP: {len(missing)} conversations have no classification. First: {missing[:5]}")
    cnt = collections.Counter(r[0] for r in rows)
    order = [n for n, _ in cnt.most_common() if n != SKIP] + ([SKIP] if SKIP in cnt else [])
    rank = {n: i for i, n in enumerate(order)}
    rows.sort(key=lambda r: (rank[r[0]], r[1]))

    wb = Workbook(); ws = wb.active; ws.title = w_["overview"]
    ws.append(w_["h1"])
    for n in order:
        if n == SKIP: continue
        add_rows(ws, [[n, cnt[n], existing.get(n, 0), w_["has"] if n in existing else w_["new"]]])
    last = ws.max_row
    if last >= 2:
        ws.append([w_["total"], f"=SUM(B2:B{last})", None, f'=COUNTIF(D2:D{last},"{w_["new"]}")&"{w_["nnew"]}"'])
    else:
        ws.append([w_["total"], 0, None, f'0{w_["nnew"]}'])
    if SKIP in cnt: ws.append([SKIP, cnt[SKIP], None, None])
    for c, w in zip("ABCD", (36, 12, 15, 14)): ws.column_dimensions[c].width = w
    ws.freeze_panes = "A2"
    if last >= 2:   # 1.5: Excel flags a Table with 0 data rows (A1:D1) as corrupt when every chat is SKIP
        t = Table(displayName="Summary", ref=f"A1:D{last}"); t.tableStyleInfo = TableStyleInfo(name="TableStyleLight1"); ws.add_table(t)

    d = wb.create_sheet(w_["details"])
    d.append(w_["h2"])
    add_rows(d, ([r[0], r[1], r[2], None, r[3]] for r in rows))
    n = d.max_row
    opts = order + sorted(t for t in existing if t not in order)   # 1.2: existing notebooks are choices too
    s = wb.create_sheet(w_["options"]); add_rows(s, ([o] for o in opts)); s.sheet_state = "hidden"
    dv = DataValidation(type="list", formula1=f"{w_['options']}!$A$1:$A${len(opts)}", allow_blank=True)
    d.add_data_validation(dv); dv.add(f"D2:D{n}")
    for c, w in zip("ABCDE", (32, 40, 46, 30, 26)): d.column_dimensions[c].width = w
    d.freeze_panes = "A2"
    t2 = Table(displayName="Detail", ref=f"A1:E{n}"); t2.tableStyleInfo = TableStyleInfo(name="TableStyleLight1"); d.add_table(t2)
    if os.path.exists(out): keep_old(out)
    try: wb.save(out)
    except PermissionError: sys.exit(f"STOP: cannot write {out}. Is it open in Excel? Close it and run this again.")
    print("REVIEW", out, "| rows", n - 1, "| notebooks", len(order) - (SKIP in cnt), "| skipped", cnt.get(SKIP, 0))

def keep_old(out):
    """The old sheet may hold changes nobody has read back yet: set it aside instead of overwriting it, and say so."""
    from openpyxl import load_workbook
    try:
        wb = load_workbook(out, read_only=True, data_only=True); filled = 0
        for w in WORDS.values():
            if w["details"] in wb.sheetnames: filled = sum(1 for r in wb[w["details"]].iter_rows(min_row=2, min_col=4, max_col=4, values_only=True) if r[0])
        wb.close()
    except Exception: filled = None   # not a readable workbook: still kept
    stem = f"{os.path.splitext(out)[0]}.bak_{datetime.datetime.now():%Y%m%d_%H%M%S}"; n = 1; bak = stem + ".xlsx"
    while os.path.exists(bak): n += 1; bak = f"{stem}_{n}.xlsx"
    try: os.replace(out, bak)
    except OSError: sys.exit(f"STOP: {out} already exists and cannot be set aside. Is it open in Excel? Close it and run this again. Nothing was changed.")
    print("OLD SHEET kept as", bak)
    if filled: print(f'WARN: it holds {filled} changes made by the user. If they were not read back yet: build_review_xlsx.py --read "{bak}" <classification.json>, then build again')

def read_back(xlsx, cls_path):
    from openpyxl import load_workbook
    wb = load_workbook(xlsx, data_only=True)
    try:
        w_ = next((w for w in WORDS.values() if w["details"] in wb.sheetnames), None)   # whichever language it was built in
        if not w_: sys.exit(f"STOP: no sheet named {[w['details'] for w in WORDS.values()]} in {xlsx}: {wb.sheetnames}")
        ws = wb[w_["details"]]
        head = [str(c.value or "").strip() for c in ws[1]]
        try: i_new, i_id, i_title = head.index(w_["h2"][3]), head.index(w_["h2"][4]), head.index(w_["h2"][1])
        except ValueError: sys.exit(f"STOP: sheet {w_['details']} does not have the expected columns: {head}")
        C = json.loads(rt(cls_path)); changes = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            new, cid = (row[i_new] or ""), (row[i_id] or "")
            new, cid = str(new).strip(), str(cid).strip()
            if not new or not cid: continue
            key = cid if cid in C else (cid[4:] if cid[:4] in ("gem-", "gpt-", "agy-") and cid[4:] in C else cid)
            if C.get(key) != new: changes.append((key, C.get(key), new, row[i_title])); C[key] = new
    finally:
        wb.close()
    if changes:
        stem = f"{cls_path}.bak_{datetime.datetime.now():%Y%m%d_%H%M%S}"; n = 1; bak = stem + ".json"
        while os.path.exists(bak): n += 1; bak = f"{stem}_{n}.json"
        with open(bak, "w", encoding="utf-8") as fh: fh.write(rt(cls_path))
        tmp = cls_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh: json.dump(C, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, cls_path)
    for k, old, new, t in changes: print(f"CHANGED {k[:12]} {t} : {old} -> {new}")
    print("READ-BACK", len(changes), "changes ->", cls_path if changes else "(nothing to save)")

if __name__ == "__main__":
    if not sys.argv[1:] or arg("--help"): print(__doc__); sys.exit()
    if arg("--read"):
        x = [f for f in FILES if f.lower().endswith(".xlsx")]; c = [f for f in FILES if f not in x]
        if len(x) != 1 or len(c) != 1: sys.exit("STOP: --read needs exactly two files: --read <review.xlsx> <classification.json>. Nothing was changed.")
        read_back(x[0], c[0])
    elif len(FILES) != 3 or not FILES[2].lower().endswith(".xlsx"):
        sys.exit("STOP: usage: build_review_xlsx.py <export.json> <classification.json> <out.xlsx> [--existing nb_list.json] [--hide ids]   or   --read <review.xlsx> <classification.json>. Nothing was changed.")
    else: main()

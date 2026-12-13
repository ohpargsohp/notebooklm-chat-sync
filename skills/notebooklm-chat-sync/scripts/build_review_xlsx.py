"""Build the classification review workbook (any source), and read the user's changes back. Needs openpyxl.  VERSION 1.2
Runs wherever Python runs: the agent's workspace or the user's computer (any agent platform).
usage: python3 build_review_xlsx.py <export.json> <classification.json> <out.xlsx> [--existing nb_list.json] [--hide id1,id2]
       python3 build_review_xlsx.py --read <review.xlsx> <classification.json>
                       (1.2) copies every filled "改成" cell into classification.json (old file kept as .bak) and prints
                       what changed. The user can edit the .xlsx in Excel, Numbers, LibreOffice or Google Sheets
                       (download it back as .xlsx); on Claude a Sheets artifact works too.
  export.json          a standard export (list of {id, name, text, ...}) from claude/chatgpt/gemini import
  classification.json  {conversation id: notebook title or "（建議不匯入）"}; ids may omit the gem-/gpt- prefix
  nb_list.json         optional output of `nlm notebook list --json` (adds "existing sources" per notebook)
  --hide               ids whose title and first message are sensitive: shown as a neutral placeholder
Sheets: 總覽 (count per notebook), 明細 (one row per conversation, sorted by notebook, with a 改成 dropdown),
        選項 (hidden list behind the dropdown: Excel caps inline lists at 255 characters).
Import the result into a Sheets artifact (importFile); over 500 cells a file is the recommended way in.
"""
import json, re, sys, collections
from openpyxl import Workbook
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.worksheet.table import Table, TableStyleInfo

SKIP = "（建議不匯入）"
def arg(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None

def first_user_line(text):
    m = re.search(r"## 🙋 使用者[^\n]*\n(.*?)(?:\n## |\Z)", text, re.S)
    s = re.sub(r"【附件：[^】]*】", "", m.group(1)) if m else ""
    return re.sub(r"\s+", " ", s).strip()[:60]

def rt(p):
    """UTF-8, UTF-8 BOM or UTF-16 (a PowerShell `>` redirect) all read the same (1.1)."""
    b = open(p, "rb").read()
    if b[:2] in (b"\xff\xfe", b"\xfe\xff"): return b.decode("utf-16")
    if len(b) >= 4 and b[1:4:2] == b"\x00\x00" and b[0] and b[2]: return b.decode("utf-16-le")
    return b.decode("utf-8-sig", errors="replace")

def main():
    X = json.loads(rt(sys.argv[1]))
    C = json.loads(rt(sys.argv[2]))
    out = sys.argv[3]
    hide = set((arg("--hide") or "").split(",")) - {""}
    existing = {}
    if arg("--existing"):
        t = rt(arg("--existing"))
        existing = {n["title"]: n.get("source_count", 0) for n in json.loads(t[t.index("["):])}
    def look(cid):
        for k in (cid, cid[4:] if cid[:4] in ("gem-", "gpt-") else None):
            if k and k in C: return C[k]
    rows, missing = [], []
    for x in X:
        nb = look(x["id"])
        if nb is None: missing.append(x["id"]); continue
        bare = x["id"][4:] if x["id"][:4] in ("gem-", "gpt-") else x["id"]
        sens = x["id"] in hide or bare in hide
        rows.append([nb, "（敏感主題，標題省略）" if sens else x["name"], "" if sens else first_user_line(x["text"]), x["id"]])
    if missing: sys.exit(f"STOP: {len(missing)} conversations have no classification. First: {missing[:5]}")
    cnt = collections.Counter(r[0] for r in rows)
    order = [n for n, _ in cnt.most_common() if n != SKIP] + ([SKIP] if SKIP in cnt else [])
    rank = {n: i for i, n in enumerate(order)}
    rows.sort(key=lambda r: (rank[r[0]], r[1]))

    wb = Workbook(); ws = wb.active; ws.title = "總覽"
    ws.append(["筆記本", "這次要放入", "筆記本現有來源", "狀態"])
    for n in order:
        if n == SKIP: continue
        ws.append([n, cnt[n], existing.get(n, 0), "已有" if n in existing else "新建"])
    last = ws.max_row
    ws.append(["合計（匯入）", f"=SUM(B2:B{last})", None, f'=COUNTIF(D2:D{last},"新建")&" 本新建"'])
    if SKIP in cnt: ws.append([SKIP, cnt[SKIP], None, None])
    for c, w in zip("ABCD", (36, 12, 15, 14)): ws.column_dimensions[c].width = w
    ws.freeze_panes = "A2"
    t = Table(displayName="Summary", ref=f"A1:D{last}"); t.tableStyleInfo = TableStyleInfo(name="TableStyleLight1"); ws.add_table(t)

    d = wb.create_sheet("明細")
    d.append(["要放入的筆記本", "標題", "第一句話", "改成（要改才填）", "對話 ID"])
    for r in rows: d.append([r[0], r[1], r[2], None, r[3]])
    n = d.max_row
    opts = order + sorted(t for t in existing if t not in order)   # 1.2: existing notebooks are choices too
    s = wb.create_sheet("選項"); [s.append([o]) for o in opts]; s.sheet_state = "hidden"
    dv = DataValidation(type="list", formula1=f"選項!$A$1:$A${len(opts)}", allow_blank=True)
    d.add_data_validation(dv); dv.add(f"D2:D{n}")
    for c, w in zip("ABCDE", (32, 40, 46, 30, 26)): d.column_dimensions[c].width = w
    d.freeze_panes = "A2"
    t2 = Table(displayName="Detail", ref=f"A1:E{n}"); t2.tableStyleInfo = TableStyleInfo(name="TableStyleLight1"); d.add_table(t2)
    wb.save(out)
    print("REVIEW", out, "| rows", n - 1, "| notebooks", len(order) - (SKIP in cnt), "| skipped", cnt.get(SKIP, 0))

def read_back(xlsx, cls_path):
    from openpyxl import load_workbook
    ws = load_workbook(xlsx, data_only=True)["明細"]
    head = [str(c.value or "").strip() for c in ws[1]]
    try: i_new, i_id, i_title = head.index("改成（要改才填）"), head.index("對話 ID"), head.index("標題")
    except ValueError: sys.exit(f"STOP: sheet 明細 does not have the expected columns: {head}")
    C = json.loads(rt(cls_path)); changes = []
    for row in ws.iter_rows(min_row=2, values_only=True):
        new, cid = (row[i_new] or ""), (row[i_id] or "")
        new, cid = str(new).strip(), str(cid).strip()
        if not new or not cid: continue
        key = cid if cid in C else (cid[4:] if cid[:4] in ("gem-", "gpt-") and cid[4:] in C else cid)
        if C.get(key) != new: changes.append((key, C.get(key), new, row[i_title])); C[key] = new
    if changes:
        with open(cls_path + ".bak", "w", encoding="utf-8") as fh: fh.write(rt(cls_path))
        with open(cls_path, "w", encoding="utf-8") as fh: json.dump(C, fh, ensure_ascii=False, indent=1)
    for k, old, new, t in changes: print(f"CHANGED {k[:12]} {t} : {old} -> {new}")
    print("READ-BACK", len(changes), "changes ->", cls_path if changes else "(nothing to save)")

if __name__ == "__main__":
    if len(sys.argv) > 3 and sys.argv[1] == "--read": read_back(sys.argv[2], sys.argv[3])
    else: main()

"""Used by release.yml: check that this commit can be released, then write the zip, SBOM (JSON + Excel), checksums and notes to dist/.

python .github/release.py 4.3.5      the version the person typed; it must be the version of the files and have a section in CHANGELOG.md
"""
import datetime, hashlib, json, os, re, subprocess, sys, uuid, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = "skills/notebooklm-chat-sync"


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as fh: return fh.read()


def section(version, text):
    """-> (title, notes) of "## v4.3.5 — Title" in CHANGELOG.md."""
    m = re.search(rf"^## (v{re.escape(version)} — [^\n]+)\n(.*?)(?=^## v|\Z)", text, re.M | re.S)
    if not m or not m.group(2).strip(): sys.exit(f"STOP: CHANGELOG.md has no section '## v{version} — Title' with text")
    return m.group(1).strip(), m.group(2).strip() + "\n"


def zip_inventory(zip_path):
    """Return sorted list of (path, ext_type, bytes, sha256) for every file bundled inside the release zip."""
    rows = []
    with zipfile.ZipFile(zip_path) as z:
        for info in sorted(z.infolist(), key=lambda i: i.filename):
            if info.is_dir(): continue
            data = z.read(info.filename)
            ext = os.path.splitext(info.filename)[1].lstrip(".").upper() or "FILE"
            rows.append((info.filename, ext, len(data), hashlib.sha256(data).hexdigest()))
    return rows


def build_sbom(version, zip_sha256, min_nlm="0.21.5", mcp_pkg="chrome-devtools-mcp@1.17.0"):
    """Minimal CycloneDX 1.5 JSON SBOM describing the release archive and its direct runtime/external dependencies."""
    mcp_name, _, mcp_ver = mcp_pkg.partition("@")
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f'https://github.com/ohpargsohp/notebooklm-chat-sync/releases/tag/v{version}')}",
        "version": 1,
        "metadata": {
            "timestamp": ts,
            "component": {
                "type": "application",
                "name": "notebooklm-chat-sync",
                "version": version,
                "purl": f"pkg:github/ohpargsohp/notebooklm-chat-sync@v{version}",
                "licenses": [{"license": {"id": "MIT"}}],
                "hashes": [{"alg": "SHA-256", "content": zip_sha256}],
            },
        },
        "components": [
            {
                "type": "library",
                "name": "openpyxl",
                "purl": "pkg:pypi/openpyxl",
                "scope": "optional",
                "description": "Direct Python dependency for building and reading review.xlsx (installed by the user, not bundled in the zip).",
            },
            {
                "type": "application",
                "name": "notebooklm-mcp-cli",
                "version": min_nlm,
                "purl": f"pkg:pypi/notebooklm-mcp-cli@{min_nlm}",
                "scope": "required",
                "description": f"External CLI (nlm) installed by the user to upload to Google NotebookLM; minimum recommended version {min_nlm}.",
            },
            {
                "type": "application",
                "name": mcp_name,
                "version": mcp_ver,
                "purl": f"pkg:npm/{mcp_name}@{mcp_ver}",
                "scope": "optional",
                "description": "Optional MCP server pinned by sync-chrome --mcp-config for local agents.",
            },
        ],
    }


def write_sbom_xlsx(sbom, out_path, bundled_files=()):
    """Write a human-readable Excel SBOM (Overview, Components, Bundled Files) alongside sbom.cdx.json."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.table import Table, TableStyleInfo

    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="1E3A5F")
    head_font = Font(bold=True, color="FFFFFF")
    bold_font = Font(bold=True)
    wrap_top = Alignment(vertical="top", wrap_text=True)

    def style_header(ws, cols):
        ws.append(cols)
        for c in ws[1]:
            c.fill = head_fill; c.font = head_font; c.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 24
        ws.freeze_panes = "A2"

    def append_text_row(ws, values):
        ws.append(values)
        for c in ws[ws.max_row]:
            if c.data_type == "f": c.data_type = "s"; c.quotePrefix = True
            c.alignment = wrap_top

    meta = sbom["metadata"]
    comp = meta["component"]
    zip_hash = (comp.get("hashes") or [{}])[0].get("content", "")
    lic = (comp.get("licenses") or [{}])[0].get("license", {}).get("id", "")

    # Sheet 1: Overview
    ws1 = wb.active; ws1.title = "Overview"
    style_header(ws1, ["Field", "Value"])
    overview_rows = [
        ("Project", comp.get("name", "")),
        ("Version", comp.get("version", "")),
        ("License", lic),
        ("SBOM Standard", f'{sbom.get("bomFormat", "")} {sbom.get("specVersion", "")}'),
        ("Serial Number", sbom.get("serialNumber", "")),
        ("Generated (UTC)", meta.get("timestamp", "")),
        ("Package URL (PURL)", comp.get("purl", "")),
        ("Release Archive", "notebooklm-chat-sync.zip"),
        ("Archive SHA-256", zip_hash),
        ("Machine-Readable SBOM", "sbom.cdx.json"),
        ("Bundled Files in Zip", len(bundled_files)),
        ("Third-Party Libraries Bundled", "0 (plain-text Python/JS/Markdown only; external tools are installed by the user)"),
    ]
    for k, v in overview_rows:
        append_text_row(ws1, [k, v])
        ws1.cell(ws1.max_row, 1).font = bold_font
    ws1.column_dimensions["A"].width = 30
    ws1.column_dimensions["B"].width = 76
    t1 = Table(displayName="SBOMOverview", ref=f"A1:B{ws1.max_row}")
    t1.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws1.add_table(t1)

    # Sheet 2: Components
    ws2 = wb.create_sheet("Components")
    style_header(ws2, ["Name", "Type", "Version / Min Version", "Scope", "Bundled in Zip?", "Package URL (PURL)", "Description"])
    for c in sbom.get("components", []):
        append_text_row(ws2, [
            c.get("name", ""),
            c.get("type", ""),
            c.get("version") or "(user-installed)",
            c.get("scope", ""),
            "No (user-installed)",
            c.get("purl", ""),
            c.get("description", ""),
        ])
    for col, w in zip("ABCDEFG", (24, 14, 22, 12, 20, 38, 62)):
        ws2.column_dimensions[col].width = w
    if ws2.max_row >= 2:
        t2 = Table(displayName="SBOMComponents", ref=f"A1:G{ws2.max_row}")
        t2.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
        ws2.add_table(t2)

    # Sheet 3: Bundled Files
    ws3 = wb.create_sheet("Bundled Files")
    style_header(ws3, ["File Path in Zip", "Type", "Bytes", "SHA-256"])
    for fp, ext, size, digest in bundled_files:
        append_text_row(ws3, [fp, ext, size, digest])
    for col, w in zip("ABCD", (56, 10, 12, 68)):
        ws3.column_dimensions[col].width = w
    if ws3.max_row >= 2:
        t3 = Table(displayName="SBOMBundledFiles", ref=f"A1:D{ws3.max_row}")
        t3.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
        ws3.add_table(t3)

    wb.save(out_path)
    wb.close()


def main(version):
    version = version.strip().lstrip("v")
    core = read(SKILL + "/scripts/claude_sync.py")
    have = re.search(r'^SKILL_VERSION = "([\d.]+)"', core, re.M).group(1)
    if version != have: sys.exit(f"STOP: you typed {version}, but the files say {have}")
    min_nlm = re.search(r'^MIN_NLM_VERSION = "([\d.]+)"', core, re.M).group(1)
    mcp_pkg = re.search(r'^CHROME_DEVTOOLS_MCP = "([^"]+)"', core, re.M).group(1)
    title, notes = section(version, read("CHANGELOG.md"))
    dist = os.path.join(ROOT, "dist"); os.makedirs(dist, exist_ok=True); z = os.path.join(dist, "notebooklm-chat-sync.zip")
    subprocess.run(["git", "archive", "--format=zip", "--prefix=notebooklm-chat-sync/", "-o", z, f"HEAD:{SKILL}"], cwd=ROOT, check=True)
    with open(z, "rb") as fh: digest = hashlib.sha256(fh.read()).hexdigest()
    bundled = zip_inventory(z)
    sbom = build_sbom(version, digest, min_nlm=min_nlm, mcp_pkg=mcp_pkg)
    sbom_path = os.path.join(dist, "sbom.cdx.json")
    sbom_text = json.dumps(sbom, ensure_ascii=False, indent=2) + "\n"
    with open(sbom_path, "w", encoding="utf-8", newline="\n") as fh: fh.write(sbom_text)
    sbom_digest = hashlib.sha256(sbom_text.encode("utf-8")).hexdigest()
    xlsx_path = os.path.join(dist, "sbom.xlsx")
    write_sbom_xlsx(sbom, xlsx_path, bundled_files=bundled)
    with open(xlsx_path, "rb") as fh: xlsx_digest = hashlib.sha256(fh.read()).hexdigest()
    footer = (
        f"\nSHA-256 of `notebooklm-chat-sync.zip`: `{digest}`\n"
        f"SHA-256 of `sbom.cdx.json`: `{sbom_digest}`\n"
        f"SHA-256 of `sbom.xlsx`: `{xlsx_digest}`\n\n"
        "Verify build provenance: `gh attestation verify notebooklm-chat-sync.zip --repo ohpargsohp/notebooklm-chat-sync`\n"
    )
    for name, text in (("title.txt", title), ("notes.md", notes + footer)):
        with open(os.path.join(dist, name), "w", encoding="utf-8", newline="\n") as fh: fh.write(text)
    print(title); print(digest); print(sbom_digest); print(xlsx_digest)


if __name__ == "__main__": main(sys.argv[1])

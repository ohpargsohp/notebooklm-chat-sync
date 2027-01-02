"""Local environment SBOM generator (CycloneDX 1.5 JSON + 4-sheet Excel).  VERSION 1.0
Invoked via `python claude_sync.py sbom [--out DIR]`.
"""
import json, os, platform, re, shutil, subprocess, sys, uuid

VERSION = "1.0"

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


def _nlm_python(cs):
    """Find the Python executable inside the environment where nlm (notebooklm-mcp-cli) is installed."""
    cands = [os.environ.get("NLM_PYTHON")]
    if cs.OS == "windows":
        tgt = cs._nlm_target(cs.NLM)
        if tgt: cands.append(tgt)
        for d in (os.environ.get("UV_TOOL_DIR"), cs._shared_uv_dirs()[0]):
            if d: cands.append(os.path.join(d, cs.UV_TOOL, "Scripts", "python.exe"))
        for e in ("APPDATA", "LOCALAPPDATA"):
            if os.environ.get(e): cands.append(os.path.join(os.environ[e], "uv", "tools", cs.UV_TOOL, "Scripts", "python.exe"))
        for c in cs.msix_nlm_copies(): cands.append(os.path.join(c["path"], "Scripts", "python.exe"))
    else:
        if os.environ.get("UV_TOOL_DIR"):
            cands.append(os.path.join(os.environ["UV_TOOL_DIR"], cs.UV_TOOL, "bin", "python"))
        cands += [os.path.expanduser(f"~/.local/share/uv/tools/{cs.UV_TOOL}/bin/python"),
                  os.path.expanduser(f"~/Library/Application Support/uv/tools/{cs.UV_TOOL}/bin/python")]
    if cs.NLM and os.path.exists(cs.NLM):
        try:
            with open(cs.NLM, "rb") as fh: first = fh.readline(300)
            if first.startswith(b"#!"):
                sh = first[2:].decode("utf-8", "ignore").strip().split()
                if sh and "python" in os.path.basename(sh[0]).lower(): cands.insert(1, sh[0])
                elif len(sh) >= 2 and os.path.basename(sh[0]) == "env" and "python" in sh[1].lower(): cands.insert(1, shutil.which(sh[1]))
        except OSError: pass
        cands.append(os.path.join(os.path.dirname(os.path.realpath(cs.NLM)), "python.exe" if cs.OS == "windows" else "python"))
    return next((p for p in cands if p and os.path.exists(p)), None)


def _query_python_dists(cs, py):
    """Run importlib.metadata inside `py` and return sorted list of package dicts."""
    if not py: return []
    try:
        p = subprocess.run([py, "-c", _DIST_QUERY], capture_output=True, text=True, encoding="utf-8", errors="replace", env=cs.env, timeout=30)
        return json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip().startswith("[") else []
    except Exception: return []


def _write_local_sbom_xlsx(cs, sbom, scripts_info, nlm_pkgs, other_pkgs, out_path):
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
        ("Skill Version", cs.SKILL_VERSION),
        ("Core Script Version", cs.VERSION),
        ("License", "MIT"),
        ("SBOM Standard", "CycloneDX 1.5 (local environment snapshot)"),
        ("Generated (UTC)", sbom["metadata"]["timestamp"]),
        ("Operating System", props.get("os", cs.OS)),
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


def run_sbom(cs):
    """Generate local CycloneDX 1.5 JSON + human-readable Excel SBOM of this machine's nlm, openpyxl, MCP and scripts."""
    out_dir = cs.arg("--out") or os.path.join(cs.ROOT or cs.default_new_root(), "scratch")
    os.makedirs(out_dir, exist_ok=True)
    sync_dir = cs.paths(cs.ROOT)["sync"] if cs.ROOT and os.path.exists(os.path.join(cs.paths(cs.ROOT)["sync"], "claude_sync.py")) else cs.HERE
    scripts_info = []
    for f in cs.scripts_of(sync_dir):
        p = os.path.join(sync_dir, f)
        m = re.search(r"^(?:const )?VERSION = ['\"]([\d.]+)|VERSION ([\d.]+)", cs.rt(p), re.M)
        scripts_info.append({"file": f, "version": (m.group(1) or m.group(2)) if m else "", "bytes": os.path.getsize(p), "sha256": cs.file_sha256(p)})

    nlm_ver = "not found"
    if cs.NLM:
        try:
            rc, out = cs.run(["--version"], timeout=30)
            m = re.search(r"\d+\.\d+[\w.]*", out) if rc == 0 else None
            if m: nlm_ver = m.group(0)
        except Exception: pass
    nlm_py = _nlm_python(cs)
    nlm_pkgs = _query_python_dists(cs, nlm_py)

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
    mcp_name, _, mcp_ver = cs.CHROME_DEVTOOLS_MCP.partition("@")
    other_pkgs.append({"name": mcp_name, "type": "application", "version": mcp_ver, "license": "BSD-3-Clause",
                       "purl": f"pkg:npm/{mcp_name}@{mcp_ver}",
                       "notes": "Chrome DevTools MCP pinned by sync-chrome --mcp-config (bundled package, 0 runtime npm dependencies)"})

    ts = cs.now()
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
            "component": {"type": "application", "name": "notebooklm-chat-sync", "version": cs.SKILL_VERSION,
                          "purl": f"pkg:github/ohpargsohp/notebooklm-chat-sync@v{cs.SKILL_VERSION}", "licenses": [{"license": {"id": "MIT"}}]},
            "properties": [{"name": "os", "value": platform.platform()}, {"name": "python", "value": sys.version.split()[0]},
                           {"name": "nlm_version", "value": nlm_ver}],
        },
        "components": components,
    }
    json_path = os.path.join(out_dir, "sbom-local.cdx.json")
    cs.dj(bom, json_path, indent=2)
    xlsx_path = os.path.join(out_dir, "sbom-local.xlsx")
    try:
        _write_local_sbom_xlsx(cs, bom, scripts_info, nlm_pkgs, other_pkgs, xlsx_path)
    except ImportError:
        xlsx_path = None
    print(json.dumps({"json": json_path, "xlsx": xlsx_path, "scripts": len(scripts_info), "nlm_version": nlm_ver,
                      "nlm_packages": len(nlm_pkgs), "other_tools": len(other_pkgs), "mcp_pinned": cs.CHROME_DEVTOOLS_MCP},
                     ensure_ascii=False, indent=1))

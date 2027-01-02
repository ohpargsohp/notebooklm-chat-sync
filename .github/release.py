"""Used by release.yml: check that this commit can be released, then write the zip, deep SBOM (JSON + Excel with CVE scan), checksums and notes to dist/.

python .github/release.py 5.0.1 [--nlm-python PATH] [--offline]
"""
import datetime, hashlib, json, os, re, subprocess, sys, uuid, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = "skills/notebooklm-chat-sync"
SCRIPTS = os.path.join(ROOT, SKILL, "scripts")
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)
import sbom_local as sb


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as fh: return fh.read()


def section(version, text):
    """-> (title, notes) of "## v5.0.1 — Title" in CHANGELOG.md."""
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


def collect_release_components(min_nlm="0.21.5", mcp_pkg="chrome-devtools-mcp@1.17.0", nlm_python=None, openpyxl_python=None, offline=False):
    """Drill down into all external runtime ecosystems:
      1. notebooklm-mcp-cli==<min_nlm> transitive PyPI tree (from isolated venv `--nlm-python`)
      2. openpyxl transitive PyPI tree (from release runner Python)
      3. chrome-devtools-mcp@<ver> npm package + bundled third-party packages inside its tarball
    Returns (components, edges, counts, mcp_note).
    """
    nlm_dists = sb.query_python_dists(nlm_python) if nlm_python else []
    nlm_comps, nlm_edges = sb.resolve_python_tree(nlm_dists, "notebooklm-mcp-cli", include_all_if_missing=True)
    if not nlm_comps:
        nlm_purl = f"pkg:pypi/notebooklm-mcp-cli@{min_nlm}"
        nlm_comps = [{
            "name": "notebooklm-mcp-cli", "version": min_nlm, "ecosystem": "PyPI", "type": "application",
            "depth": "direct", "parent": "notebooklm-chat-sync", "license": "MIT", "purl": nlm_purl,
            "summary": f"External CLI (nlm) installed by the user; minimum recommended version {min_nlm}.", "scope": "required",
        }]
        nlm_edges = {nlm_purl: []}

    ox_dists = sb.query_python_dists(openpyxl_python or sys.executable)
    ox_comps, ox_edges = sb.resolve_python_tree(ox_dists, "openpyxl")
    if not ox_comps:
        ox_purl = "pkg:pypi/openpyxl@3.1.5"
        ox_comps = [{
            "name": "openpyxl", "version": "3.1.5", "ecosystem": "PyPI", "type": "library",
            "depth": "direct", "parent": "notebooklm-chat-sync", "license": "MIT", "purl": ox_purl,
            "summary": "Direct Python dependency for building and reading review.xlsx and Excel SBOM.", "scope": "optional",
        }]
        ox_edges = {ox_purl: []}

    mcp_comps, mcp_edges, mcp_note = sb.inspect_npm_package(mcp_pkg, offline=offline)

    components, seen = [], set()
    for c in nlm_comps + ox_comps + mcp_comps:
        if c["purl"] not in seen:
            seen.add(c["purl"])
            components.append(c)
    edges = {**nlm_edges, **ox_edges, **mcp_edges}
    counts = {"nlm": len(nlm_comps), "openpyxl": len(ox_comps), "mcp": len(mcp_comps), "total": len(components)}
    return components, edges, counts, mcp_note


def build_sbom(version, zip_sha256, min_nlm="0.21.5", mcp_pkg="chrome-devtools-mcp@1.17.0",
               components=None, edges=None, vulnerabilities=None, scan_status="skipped (offline mode)",
               nlm_python=None, offline=True):
    """Build a CycloneDX 1.5 JSON SBOM with full transitive/bundled components, dependency graph, and OSV CVEs."""
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    serial = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, f'https://github.com/ohpargsohp/notebooklm-chat-sync/releases/tag/v{version}')}"
    if components is None:
        components, edges, counts, mcp_note = collect_release_components(
            min_nlm=min_nlm, mcp_pkg=mcp_pkg, nlm_python=nlm_python, offline=offline
        )
    else:
        edges = edges or {}
        mcp_note = "provided"
        counts = {"total": len(components)}
    if vulnerabilities is None:
        vulnerabilities, scan_status = sb.scan_osv(components, offline=offline)
    return sb.build_cyclonedx(
        app_version=version,
        components=components,
        edges=edges,
        vulnerabilities=vulnerabilities,
        scan_status=scan_status,
        ts=ts,
        serial_number=serial,
        zip_sha256=zip_sha256,
        extra_props=[
            ("min_nlm_version", min_nlm),
            ("mcp_pinned", mcp_pkg),
            ("mcp_inspect", mcp_note),
            ("resolved_components", counts.get("total", len(components))),
        ],
    )


def write_sbom_xlsx(sbom, out_path, bundled_files=(), components=None, vulnerabilities=None, scan_status=None, counts=None, mcp_note=""):
    """Write the 4-sheet Release Excel SBOM (Overview, Vulnerabilities (CVE), Components (All), Bundled Files)."""
    meta = sbom["metadata"]
    comp = meta["component"]
    props = {p["name"]: p["value"] for p in meta.get("properties", [])}
    zip_hash = (comp.get("hashes") or [{}])[0].get("content", "")
    lic = (comp.get("licenses") or [{}])[0].get("license", {}).get("id", "")
    scan_status = scan_status or props.get("cve_scan_status", "unknown")

    if components is None:
        components = []
        for c in sbom.get("components", []):
            cp = {p["name"]: p["value"] for p in c.get("properties", [])}
            cl = (c.get("licenses") or [{}])[0].get("license", {})
            components.append({
                "name": c.get("name", ""),
                "version": c.get("version", ""),
                "ecosystem": cp.get("ecosystem", ""),
                "depth": cp.get("dependency_depth", "direct"),
                "parent": cp.get("parent", "notebooklm-chat-sync"),
                "license": cl.get("name") or cl.get("id") or "",
                "purl": c.get("purl", ""),
                "summary": c.get("description", ""),
            })
    if vulnerabilities is None:
        by_purl = {c["purl"]: c for c in components}
        vulnerabilities = []
        for v in sbom.get("vulnerabilities", []):
            ref = (v.get("affects") or [{}])[0].get("ref", "")
            cc = by_purl.get(ref, {})
            sev = ((v.get("ratings") or [{}])[0].get("severity") or "unknown").upper()
            osv_id = next((r["id"] for r in v.get("references", []) if r.get("source", {}).get("name") == "OSV"), v.get("id", ""))
            vulnerabilities.append({
                "severity": sev, "cve_id": v.get("id", ""), "osv_id": osv_id,
                "package": cc.get("name", ""), "version": cc.get("version", ""),
                "fixed_in": (v.get("recommendation") or "").replace(f"Upgrade {cc.get('name', '')} to ", ""),
                "ecosystem": cc.get("ecosystem", ""), "parent": cc.get("parent", ""),
                "purl": ref, "summary": v.get("description", ""), "url": (v.get("source") or {}).get("url", ""),
            })

    sev = sb.summarize_severities(vulnerabilities)
    sev_line = f"{len(vulnerabilities)} total (CRITICAL {sev['CRITICAL']} / HIGH {sev['HIGH']} / MEDIUM {sev['MEDIUM']} / LOW {sev['LOW']})"
    if counts:
        comp_line = f"{counts['total']} ({counts['nlm']} via notebooklm-mcp-cli, {counts['openpyxl']} via openpyxl, {counts['mcp']} via {props.get('mcp_pinned', 'chrome-devtools-mcp')})"
    else:
        comp_line = str(len(components))

    overview_rows = [
        ("Project", comp.get("name", "")),
        ("Version", comp.get("version", "")),
        ("License", lic),
        ("SBOM Standard", f'{sbom.get("bomFormat", "")} {sbom.get("specVersion", "")} (deep transitive & bundled drill-down)'),
        ("Serial Number", sbom.get("serialNumber", "")),
        ("Generated (UTC)", meta.get("timestamp", "")),
        ("Package URL (PURL)", comp.get("purl", "")),
        ("Release Archive", "notebooklm-chat-sync.zip"),
        ("Archive SHA-256", zip_hash),
        ("Machine-Readable SBOM", "sbom.cdx.json"),
        ("Total Resolved External Components", comp_line),
        ("MCP Tarball Drill-Down", mcp_note or props.get("mcp_inspect", "")),
        ("CVE Scan Status", scan_status),
        ("Vulnerabilities Found (OSV.dev)", sev_line),
        ("Bundled Files in Zip", len(bundled_files)),
        ("Third-Party Libraries Bundled in Zip", "0 (zip contains plain-text Python/JS/Markdown only; external tools above are user-installed)"),
    ]
    sb.write_sbom_xlsx(
        sbom, components, vulnerabilities, scan_status, out_path,
        overview_rows=overview_rows,
        fourth_sheet_title="Bundled Files",
        fourth_headers=["File Path in Zip", "Type", "Bytes", "SHA-256"],
        fourth_rows=[[fp, ext, size, digest] for fp, ext, size, digest in bundled_files],
    )


def main(version, nlm_python=None, offline=False):
    version = version.strip().lstrip("v")
    core = read(SKILL + "/scripts/chat_sync.py")
    have = re.search(r'^SKILL_VERSION = "([\d.]+)"', core, re.M).group(1)
    if version != have: sys.exit(f"STOP: you typed {version}, but the files say {have}")
    min_nlm = re.search(r'^MIN_NLM_VERSION = "([\d.]+)"', core, re.M).group(1)
    mcp_pkg = re.search(r'^CHROME_DEVTOOLS_MCP = "([^"]+)"', core, re.M).group(1)
    title, notes = section(version, read("CHANGELOG.md"))
    dist = os.path.join(ROOT, "dist"); os.makedirs(dist, exist_ok=True); z = os.path.join(dist, "notebooklm-chat-sync.zip")
    subprocess.run(["git", "archive", "--format=zip", "--prefix=notebooklm-chat-sync/", "-o", z, f"HEAD:{SKILL}"], cwd=ROOT, check=True)
    with open(z, "rb") as fh: digest = hashlib.sha256(fh.read()).hexdigest()
    bundled = zip_inventory(z)

    components, edges, counts, mcp_note = collect_release_components(
        min_nlm=min_nlm, mcp_pkg=mcp_pkg, nlm_python=nlm_python, offline=offline
    )
    vulnerabilities, scan_status = sb.scan_osv(components, offline=offline)
    sbom = build_sbom(
        version, digest, min_nlm=min_nlm, mcp_pkg=mcp_pkg,
        components=components, edges=edges, vulnerabilities=vulnerabilities, scan_status=scan_status,
        offline=offline,
    )
    sbom_path = os.path.join(dist, "sbom.cdx.json")
    sbom_text = json.dumps(sbom, ensure_ascii=False, indent=2) + "\n"
    with open(sbom_path, "w", encoding="utf-8", newline="\n") as fh: fh.write(sbom_text)
    sbom_digest = hashlib.sha256(sbom_text.encode("utf-8")).hexdigest()

    xlsx_path = os.path.join(dist, "sbom.xlsx")
    write_sbom_xlsx(
        sbom, xlsx_path, bundled_files=bundled, components=components,
        vulnerabilities=vulnerabilities, scan_status=scan_status, counts=counts, mcp_note=mcp_note,
    )
    with open(xlsx_path, "rb") as fh: xlsx_digest = hashlib.sha256(fh.read()).hexdigest()

    sev = sb.summarize_severities(vulnerabilities)
    if vulnerabilities:
        affected_pkgs = sorted({f"`{v['package']}@{v['version']}` ({v['parent']})" for v in vulnerabilities})
        cve_line = (
            f"OSV.dev CVE scan: **{len(vulnerabilities)} advisories** "
            f"(CRITICAL {sev['CRITICAL']} / HIGH {sev['HIGH']} / MEDIUM {sev['MEDIUM']} / LOW {sev['LOW']}) "
            f"in {', '.join(affected_pkgs)} — see `sbom.xlsx` (`Vulnerabilities (CVE)` sheet) and `sbom.cdx.json`."
        )
    else:
        cve_line = f"OSV.dev CVE scan: **0 known vulnerabilities** ({scan_status})."

    footer = (
        f"\n### SBOM & Vulnerability Summary\n"
        f"- **Resolved external components:** {counts['total']} "
        f"(`{counts['nlm']}` PyPI via `notebooklm-mcp-cli=={min_nlm}`, "
        f"`{counts['openpyxl']}` PyPI via `openpyxl`, "
        f"`{counts['mcp']}` npm/bundled via `{mcp_pkg}`)\n"
        f"- **{cve_line}**\n\n"
        f"SHA-256 of `notebooklm-chat-sync.zip`: `{digest}`\n"
        f"SHA-256 of `sbom.cdx.json`: `{sbom_digest}`\n"
        f"SHA-256 of `sbom.xlsx`: `{xlsx_digest}`\n\n"
        "Verify build provenance: `gh attestation verify notebooklm-chat-sync.zip --repo ohpargsohp/notebooklm-chat-sync`\n"
    )
    for name, text in (("title.txt", title), ("notes.md", notes + footer)):
        with open(os.path.join(dist, name), "w", encoding="utf-8", newline="\n") as fh: fh.write(text)
    print(title); print(digest); print(sbom_digest); print(xlsx_digest)
    print(f"COMPONENTS={counts['total']} VULNS={len(vulnerabilities)} SCAN={scan_status}")


if __name__ == "__main__":
    args = sys.argv[1:]
    ver = args[0]
    nlm_py = None
    off = "--offline" in args
    if "--nlm-python" in args:
        nlm_py = args[args.index("--nlm-python") + 1]
    main(ver, nlm_python=nlm_py, offline=off)

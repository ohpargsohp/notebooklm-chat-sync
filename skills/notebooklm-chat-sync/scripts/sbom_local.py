"""Deep SBOM & OSV.dev CVE scanner (CycloneDX 1.5 JSON + 4-sheet Excel).  VERSION 2.0
Used by both `python chat_sync.py sbom [--out DIR] [--offline]` and `.github/release.py`.

Drills down into:
  1. PyPI transitive dependency trees (notebooklm-mcp-cli & openpyxl via importlib.metadata)
  2. npm package runtime dependencies + bundled third-party packages inside tarballs (THIRD_PARTY_NOTICES / bundled-packages.json)
  3. Live vulnerability lookup via OSV.dev batch API (maps GHSA/PYSEC -> CVE IDs, severity, CVSS, fixed version)
"""
import io, json, os, platform, re, shutil, subprocess, sys, tarfile, urllib.request, uuid

VERSION = "2.0"

_DIST_QUERY = r"""
import importlib.metadata as m, json, re

def norm(name):
    return re.sub(r"[-_.]+", "-", (name or "").strip()).lower()

def lic(mt):
    for k in ("License-Expression", "License"):
        v = (mt.get(k) or "").strip()
        if v and v.upper() != "UNKNOWN" and len(v) <= 80 and "\n" not in v:
            return v
    c = [x.split(" :: ")[-1].strip() for x in (mt.get_all("Classifier") or []) if x.startswith("License ::")]
    return "; ".join(dict.fromkeys(c))[:80] if c else ""

def req_names(d):
    out = []
    for raw in (d.requires or []):
        if "; extra ==" in raw or "; extra==" in raw or "extra ==" in raw:
            continue
        m0 = re.match(r"^\s*([A-Za-z0-9][A-Za-z0-9._-]*)", raw)
        if m0:
            n = norm(m0.group(1))
            if n not in out:
                out.append(n)
    return out

rows = []
for d in m.distributions():
    mt = d.metadata
    nm = (mt.get("Name") or "").strip()
    ver = (d.version or "").strip()
    if nm:
        rows.append({
            "name": nm,
            "norm": norm(nm),
            "version": ver,
            "license": lic(mt),
            "summary": (mt.get("Summary") or "").strip()[:160],
            "purl": f"pkg:pypi/{nm}@{ver}",
            "requires": req_names(d),
        })
rows.sort(key=lambda r: r["name"].lower())
print(json.dumps(rows, ensure_ascii=False))
"""

_SEMVER_RE = re.compile(r"^\d+\.\d+\.\d+")
_SEV_RANK = {"CRITICAL": 0, "HIGH": 1, "MODERATE": 2, "MEDIUM": 2, "LOW": 3, "UNKNOWN": 4}
_SEV_CDX = {"CRITICAL": "critical", "HIGH": "high", "MODERATE": "medium", "MEDIUM": "medium", "LOW": "low"}


def _norm_py(name):
    return re.sub(r"[-_.]+", "-", (name or "").strip()).lower()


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


def query_python_dists(py, env=None):
    """Run importlib.metadata inside `py` and return sorted list of distribution dicts."""
    if not py: return []
    try:
        p = subprocess.run([py, "-c", _DIST_QUERY], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=45)
        return json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip().startswith("[") else []
    except Exception:
        return []


def resolve_python_tree(dists, root_pkg, parent_label=None, include_all_if_missing=False):
    """Walk transitive dependencies starting from `root_pkg` inside `dists`.

    Returns (components, edges) where `components` are enriched dicts with depth/parent/ecosystem/depends_on.
    If `root_pkg` is absent and `include_all_if_missing` is True, includes all non-pip/wheel dists in `dists`.
    """
    by_norm = {d.get("norm") or _norm_py(d["name"]): d for d in dists}
    root_n = _norm_py(root_pkg)
    label = parent_label or root_pkg
    skip_tooling = {"pip", "setuptools", "wheel", "pkg-resources"}

    ordered = []
    if root_n in by_norm:
        seen = {root_n}
        queue = [(root_n, "direct")]
        while queue:
            cur, depth = queue.pop(0)
            d = by_norm[cur]
            ordered.append((d, depth))
            for req in d.get("requires", []):
                if req in by_norm and req not in seen:
                    seen.add(req)
                    queue.append((req, "transitive"))
        # Include any extra packages installed in a dedicated tool venv (e.g. optional extras) if caller asked
        if include_all_if_missing:
            for k, d in sorted(by_norm.items()):
                if k not in seen and k not in skip_tooling:
                    seen.add(k)
                    ordered.append((d, "transitive"))
    elif include_all_if_missing:
        for k, d in sorted(by_norm.items()):
            if k not in skip_tooling:
                ordered.append((d, "transitive"))

    root_ver = by_norm[root_n]["version"] if root_n in by_norm else ""
    parent_tag = f"{label}@{root_ver}" if root_ver else label

    comps = []
    edges = {}
    for d, depth in ordered:
        purl = d.get("purl") or f"pkg:pypi/{d['name']}@{d['version']}"
        dep_purls = [by_norm[r]["purl"] for r in d.get("requires", []) if r in by_norm]
        edges[purl] = dep_purls
        comps.append({
            "name": d["name"],
            "version": d["version"],
            "ecosystem": "PyPI",
            "type": "application" if (depth == "direct" and root_n == "notebooklm-mcp-cli") else "library",
            "depth": depth,
            "parent": "notebooklm-chat-sync" if depth == "direct" else parent_tag,
            "license": d.get("license", ""),
            "purl": purl,
            "summary": d.get("summary", ""),
            "scope": "required" if root_n == "notebooklm-mcp-cli" else "optional",
        })
    return comps, edges


def parse_third_party_notices(text):
    """Parse Chromium/ChromeDevTools THIRD_PARTY_NOTICES blocks into [{name, version, license, url}]."""
    out, seen = [], set()
    for block in re.split(r"(?m)(?=^Name:\s)", text or ""):
        nm = re.search(r"(?m)^Name:\s*(.+)$", block)
        vr = re.search(r"(?m)^Version:\s*(.+)$", block)
        if not (nm and vr):
            continue
        name, ver = nm.group(1).strip(), vr.group(1).strip()
        if not name or not ver or ver.lower() in ("n/a", "unknown", "0"):
            continue
        key = (name, ver)
        if key in seen:
            continue
        seen.add(key)
        lic = re.search(r"(?m)^License:\s*(.+)$", block)
        url = re.search(r"(?m)^URL:\s*(.+)$", block)
        out.append({
            "name": name,
            "version": ver,
            "license": lic.group(1).strip()[:80] if lic else "",
            "url": url.group(1).strip() if url else "",
        })
    return out


def inspect_npm_package(pkg_spec, offline=False, timeout=25):
    """Inspect a pinned npm package (e.g. 'chrome-devtools-mcp@1.17.0') and drill into bundled third-party packages.

    Returns (components, edges, note). Never raises on network error; falls back to top-level component.
    """
    name, _, ver = pkg_spec.partition("@")
    top_purl = f"pkg:npm/{name}@{ver}" if ver else f"pkg:npm/{name}"
    top = {
        "name": name,
        "version": ver,
        "ecosystem": "npm",
        "type": "application",
        "depth": "direct",
        "parent": "notebooklm-chat-sync",
        "license": "BSD-3-Clause" if name == "chrome-devtools-mcp" else "",
        "purl": top_purl,
        "summary": "Optional MCP server pinned by sync-chrome --mcp-config for local agents.",
        "scope": "optional",
    }
    if offline or not ver:
        return [top], {top_purl: []}, "offline (bundled npm packages not expanded)"
    try:
        reg_url = f"https://registry.npmjs.org/{name}/{ver}"
        with urllib.request.urlopen(reg_url, timeout=timeout) as r:
            meta = json.loads(r.read().decode("utf-8"))
        if meta.get("license"):
            lic = meta["license"]
            top["license"] = lic.get("type", "") if isinstance(lic, dict) else str(lic)
        if meta.get("description"):
            top["summary"] = str(meta["description"])[:160]
        tb_url = (meta.get("dist") or {}).get("tarball")
        bundled = []
        if tb_url:
            with urllib.request.urlopen(tb_url, timeout=timeout) as r:
                tb_bytes = r.read()
            with tarfile.open(fileobj=io.BytesIO(tb_bytes), mode="r:gz") as tf:
                names = tf.getnames()
                tpn_member = next((n for n in names if n.endswith("THIRD_PARTY_NOTICES")), None)
                bp_member = next((n for n in names if n.endswith("bundled-packages.json")), None)
                seen = set()
                if tpn_member:
                    tpn_text = tf.extractfile(tpn_member).read().decode("utf-8", "replace")
                    for p in parse_third_party_notices(tpn_text):
                        seen.add((p["name"], p["version"]))
                        bundled.append(p)
                if bp_member:
                    bp_data = json.loads(tf.extractfile(bp_member).read().decode("utf-8", "replace"))
                    if isinstance(bp_data, dict):
                        for k, v in bp_data.items():
                            short = k.rsplit("/", 1)[-1] if k.startswith("http") else k
                            if not any(s[0] == short and s[1] == str(v) for s in seen):
                                seen.add((short, str(v)))
                                bundled.append({"name": short, "version": str(v), "license": "", "url": k if k.startswith("http") else ""})
        # Also include any declared runtime npm dependencies
        for dep_name, dep_ver in sorted((meta.get("dependencies") or {}).items()):
            clean_v = str(dep_ver).lstrip("^~>=< ")
            bundled.append({"name": dep_name, "version": clean_v, "license": "", "url": ""})

        comps = [top]
        child_purls = []
        seen_purls = {top_purl}
        for b in sorted(bundled, key=lambda x: (x["name"].lower(), x["version"])):
            is_semver = bool(_SEMVER_RE.match(b["version"]))
            eco = "npm" if is_semver else "generic"
            encoded_name = b["name"].replace("@", "%40") if eco == "npm" and b["name"].startswith("@") else b["name"]
            purl = f"pkg:{eco}/{encoded_name}@{b['version']}"
            if purl in seen_purls:
                continue
            seen_purls.add(purl)
            child_purls.append(purl)
            comps.append({
                "name": b["name"],
                "version": b["version"],
                "ecosystem": eco,
                "type": "library",
                "depth": "bundled",
                "parent": pkg_spec,
                "license": b.get("license", ""),
                "purl": purl,
                "summary": f"Bundled inside {pkg_spec}" + (f" ({b['url']})" if b.get("url") else ""),
                "scope": "optional",
            })
        return comps, {top_purl: child_purls}, f"expanded {len(child_purls)} bundled/runtime packages from npm tarball"
    except Exception as ex:
        return [top], {top_purl: []}, f"npm inspect unavailable ({ex})"


def _extract_osv_vuln(detail, comp):
    """Normalize an OSV vulnerability detail record for one affected component."""
    vid = detail.get("id", "")
    aliases = list(detail.get("aliases") or [])
    cves = [a for a in ([vid] + aliases) if a.startswith("CVE-")]
    cve_str = ", ".join(dict.fromkeys(cves))
    db_spec = detail.get("database_specific") or {}
    sev = str(db_spec.get("severity") or "").upper()
    cvss_list = detail.get("severity") or []
    cvss_vec = cvss_list[0].get("score", "") if cvss_list else ""
    if not sev:
        sev = "UNKNOWN"
    fixed_versions = []
    for aff in detail.get("affected") or []:
        pkg = aff.get("package") or {}
        if pkg.get("name") and _norm_py(pkg["name"]) != _norm_py(comp["name"]) and pkg["name"] != comp["name"]:
            continue
        for rg in aff.get("ranges") or []:
            for ev in rg.get("events") or []:
                if ev.get("fixed") and ev["fixed"] not in fixed_versions:
                    fixed_versions.append(ev["fixed"])
    # Prefer fixed versions sharing the installed major version when multiple branches exist
    inst_major = comp["version"].split(".", 1)[0]
    same_major = [v for v in fixed_versions if v.split(".", 1)[0] == inst_major]
    fixed_display = ", ".join(same_major or fixed_versions[-3:]) or "(no fix released yet)"
    summary = (detail.get("summary") or detail.get("details") or "").strip().splitlines()[0][:200] if (detail.get("summary") or detail.get("details")) else ""
    return {
        "osv_id": vid,
        "cve_id": cve_str or vid,
        "aliases": aliases,
        "severity": sev,
        "cvss": cvss_vec,
        "package": comp["name"],
        "version": comp["version"],
        "fixed_in": fixed_display,
        "ecosystem": comp["ecosystem"],
        "parent": comp["parent"],
        "purl": comp["purl"],
        "summary": summary,
        "url": f"https://osv.dev/vulnerability/{vid}" if vid else "",
    }


def scan_osv(components, offline=False, timeout=25):
    """Query OSV.dev batch API for all PyPI & npm components. Returns (vulnerabilities, status_text)."""
    if offline:
        return [], "skipped (offline mode)"
    queryable = [c for c in components if c.get("ecosystem") in ("PyPI", "npm") and c.get("version") and _SEMVER_RE.match(c["version"].replace(".post", ".").replace(".dev", ".")) or (c.get("ecosystem") == "PyPI" and c.get("version"))]
    # Deduplicate by (ecosystem, name, version) for querying, map back to all matching components
    uniq_keys, key_to_comps = [], {}
    for c in queryable:
        k = (c["ecosystem"], c["name"], c["version"])
        if k not in key_to_comps:
            uniq_keys.append(k)
            key_to_comps[k] = []
        key_to_comps[k].append(c)
    if not uniq_keys:
        return [], "completed (0 queryable packages)"
    try:
        hit_map = {}   # osv_id -> list of comps
        for i in range(0, len(uniq_keys), 500):
            batch = uniq_keys[i:i + 500]
            payload = {"queries": [{"package": {"name": nm, "ecosystem": eco}, "version": ver} for eco, nm, ver in batch]}
            req = urllib.request.Request(
                "https://api.osv.dev/v1/querybatch",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "User-Agent": "notebooklm-chat-sync-sbom/2.0"},
            )
            with urllib.request.urlopen(req, timeout=timeout) as r:
                res = json.loads(r.read().decode("utf-8"))
            for idx, item in enumerate(res.get("results") or []):
                for v in item.get("vulns") or []:
                    vid = v.get("id")
                    if not vid:
                        continue
                    hit_map.setdefault(vid, []).extend(key_to_comps[batch[idx]])
        vulns = []
        for vid in sorted(hit_map):
            req = urllib.request.Request(f"https://api.osv.dev/v1/vulns/{vid}", headers={"User-Agent": "notebooklm-chat-sync-sbom/2.0"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                detail = json.loads(r.read().decode("utf-8"))
            seen_purls = set()
            for comp in hit_map[vid]:
                if comp["purl"] in seen_purls:
                    continue
                seen_purls.add(comp["purl"])
                vulns.append(_extract_osv_vuln(detail, comp))
        vulns.sort(key=lambda v: (_SEV_RANK.get(v["severity"], 9), v["package"].lower(), v["cve_id"]))
        return vulns, f"completed via OSV.dev ({len(uniq_keys)} packages queried)"
    except Exception as ex:
        return [], f"unavailable ({ex})"


def build_cyclonedx(app_version, components, edges, vulnerabilities, scan_status, ts, serial_number=None, zip_sha256=None, extra_props=None):
    """Build a complete CycloneDX 1.5 JSON dict with transitive components, dependency graph, and vulnerabilities."""
    by_purl_vulns = {}
    for v in vulnerabilities:
        by_purl_vulns.setdefault(v["purl"], []).append(v["cve_id"])

    app_ref = f"pkg:github/ohpargsohp/notebooklm-chat-sync@v{app_version}"
    cdx_comps = []
    direct_refs = []
    for c in components:
        cves = by_purl_vulns.get(c["purl"], [])
        if c.get("depth") == "direct":
            direct_refs.append(c["purl"])
        props = [
            {"name": "ecosystem", "value": c.get("ecosystem", "")},
            {"name": "dependency_depth", "value": c.get("depth", "")},
            {"name": "parent", "value": c.get("parent", "")},
            {"name": "cve_count", "value": str(len(cves))},
        ]
        if cves:
            props.append({"name": "cve_ids", "value": ", ".join(cves)})
        entry = {
            "bom-ref": c["purl"],
            "type": c.get("type", "library"),
            "name": c["name"],
            "version": c["version"],
            "purl": c["purl"],
            "scope": c.get("scope", "optional"),
            "properties": props,
        }
        if c.get("license"):
            entry["licenses"] = [{"license": {"name": c["license"]}}]
        if c.get("summary"):
            entry["description"] = c["summary"]
        cdx_comps.append(entry)

    dep_graph = [{"ref": app_ref, "dependsOn": sorted(set(direct_refs))}]
    for ref, children in sorted(edges.items()):
        dep_graph.append({"ref": ref, "dependsOn": sorted(set(children))})

    cdx_vulns = []
    for v in vulnerabilities:
        rating = {"severity": _SEV_CDX.get(v["severity"], "unknown")}
        if v.get("cvss"):
            rating["vector"] = v["cvss"]
            rating["method"] = "CVSSv4" if v["cvss"].startswith("CVSS:4") else ("CVSSv31" if v["cvss"].startswith("CVSS:3.1") else "CVSSv3")
        refs = [{"id": a, "source": {"name": "NVD" if a.startswith("CVE-") else "OSV"}} for a in v.get("aliases") or [] if a != v["cve_id"]]
        if v["osv_id"] and v["osv_id"] != v["cve_id"]:
            refs.append({"id": v["osv_id"], "source": {"name": "OSV", "url": v["url"]}})
        cdx_vulns.append({
            "id": v["cve_id"],
            "source": {"name": "OSV", "url": v["url"]},
            "references": refs,
            "ratings": [rating],
            "description": v["summary"],
            "recommendation": f"Upgrade {v['package']} to {v['fixed_in']}" if v.get("fixed_in") else "",
            "affects": [{"ref": v["purl"]}],
        })

    app_comp = {
        "bom-ref": app_ref,
        "type": "application",
        "name": "notebooklm-chat-sync",
        "version": app_version,
        "purl": app_ref,
        "licenses": [{"license": {"id": "MIT"}}],
    }
    if zip_sha256:
        app_comp["hashes"] = [{"alg": "SHA-256", "content": zip_sha256}]

    meta_props = [{"name": "cve_scan_status", "value": scan_status}, {"name": "cve_total", "value": str(len(vulnerabilities))}]
    for k, val in (extra_props or []):
        meta_props.append({"name": k, "value": str(val)})

    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "serialNumber": serial_number or f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {"timestamp": ts, "component": app_comp, "properties": meta_props},
        "components": cdx_comps,
        "dependencies": dep_graph,
        "vulnerabilities": cdx_vulns,
    }


def write_sbom_xlsx(sbom, components, vulnerabilities, scan_status, out_path, overview_rows, fourth_sheet_title, fourth_headers, fourth_rows):
    """Write a 4-sheet human-readable Excel SBOM:
      1. Overview (summary + CVE severity counts)
      2. Vulnerabilities (CVE) (severity-colored CVE table)
      3. Components (All) (full direct + transitive + bundled drill-down with CVE columns)
      4. Bundled Files / Local Scripts (archive or local script inventory with SHA-256)
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.table import Table, TableStyleInfo

    bad = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")
    wb = Workbook()
    head_fill = PatternFill("solid", fgColor="1E3A5F")
    head_font = Font(bold=True, color="FFFFFF")
    bold_font = Font(bold=True)
    wrap_top = Alignment(vertical="top", wrap_text=True)
    sev_fills = {
        "CRITICAL": PatternFill("solid", fgColor="FCA5A5"),
        "HIGH": PatternFill("solid", fgColor="FDBA74"),
        "MODERATE": PatternFill("solid", fgColor="FDE68A"),
        "MEDIUM": PatternFill("solid", fgColor="FDE68A"),
        "LOW": PatternFill("solid", fgColor="BFDBFE"),
        "CLEAN": PatternFill("solid", fgColor="BBF7D0"),
    }

    def header(ws, cols):
        ws.append(cols)
        for c in ws[1]:
            c.fill = head_fill; c.font = head_font; c.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 24
        ws.freeze_panes = "A2"

    def add_row(ws, vals):
        ws.append([bad.sub(" ", v) if isinstance(v, str) else v for v in vals])
        for c in ws[ws.max_row]:
            if c.data_type == "f": c.data_type = "s"; c.quotePrefix = True
            c.alignment = wrap_top

    # Sheet 1: Overview
    ws1 = wb.active; ws1.title = "Overview"
    header(ws1, ["Field", "Value"])
    for k, v in overview_rows:
        add_row(ws1, [k, v])
        ws1.cell(ws1.max_row, 1).font = bold_font
    ws1.column_dimensions["A"].width = 36
    ws1.column_dimensions["B"].width = 78
    t1 = Table(displayName="SBOMOverview", ref=f"A1:B{ws1.max_row}")
    t1.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
    ws1.add_table(t1)

    # Sheet 2: Vulnerabilities (CVE)
    ws2 = wb.create_sheet("Vulnerabilities (CVE)")
    header(ws2, ["Severity", "CVE ID", "OSV / GHSA ID", "Package", "Version", "Fixed In", "Ecosystem", "Brought In By (Parent)", "Summary", "Advisory URL"])
    if vulnerabilities:
        for v in vulnerabilities:
            add_row(ws2, [v["severity"], v["cve_id"], v["osv_id"], v["package"], v["version"], v["fixed_in"], v["ecosystem"], v["parent"], v["summary"], v["url"]])
            fill = sev_fills.get(v["severity"])
            if fill:
                ws2.cell(ws2.max_row, 1).fill = fill
                ws2.cell(ws2.max_row, 1).font = bold_font
    else:
        status_tag = "CLEAN" if scan_status.startswith("completed") else "UNKNOWN"
        msg = "No known vulnerabilities found across all resolved packages." if status_tag == "CLEAN" else f"CVE scan did not complete: {scan_status}"
        add_row(ws2, [status_tag, "-", "-", "-", "-", "-", "-", "-", msg, "https://osv.dev/"])
        if status_tag == "CLEAN":
            ws2.cell(ws2.max_row, 1).fill = sev_fills["CLEAN"]
            ws2.cell(ws2.max_row, 1).font = bold_font
    for col, w in zip("ABCDEFGHIJ", (13, 18, 22, 22, 14, 18, 12, 28, 56, 44)):
        ws2.column_dimensions[col].width = w
    if ws2.max_row >= 2:
        t2 = Table(displayName="SBOMVulnerabilities", ref=f"A1:J{ws2.max_row}")
        t2.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
        ws2.add_table(t2)

    # Sheet 3: Components (All) — full drill-down with CVE columns
    by_purl_vulns = {}
    for v in vulnerabilities:
        by_purl_vulns.setdefault(v["purl"], []).append(v["cve_id"])
    ws3 = wb.create_sheet("Components (All)")
    header(ws3, ["Brought In By (Parent)", "Depth", "Ecosystem", "Package", "Version", "License", "CVE Count", "CVE IDs", "Package URL (PURL)", "Summary / Notes"])
    depth_ord = {"direct": 0, "transitive": 1, "bundled": 2}
    sorted_comps = sorted(components, key=lambda c: (0 if c["parent"] == "notebooklm-chat-sync" else 1, c["parent"].lower(), depth_ord.get(c["depth"], 9), c["name"].lower()))
    for c in sorted_comps:
        cves = by_purl_vulns.get(c["purl"], [])
        add_row(ws3, [c["parent"], c["depth"], c["ecosystem"], c["name"], c["version"], c["license"], len(cves), ", ".join(cves) if cves else "-", c["purl"], c["summary"]])
        if cves:
            ws3.cell(ws3.max_row, 7).fill = sev_fills["HIGH"]
            ws3.cell(ws3.max_row, 7).font = bold_font
    for col, w in zip("ABCDEFGHIJ", (28, 12, 12, 28, 16, 26, 11, 24, 44, 52)):
        ws3.column_dimensions[col].width = w
    if ws3.max_row >= 2:
        t3 = Table(displayName="SBOMComponents", ref=f"A1:J{ws3.max_row}")
        t3.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
        ws3.add_table(t3)

    # Sheet 4: Bundled Files (Release) or Local Scripts (Local)
    ws4 = wb.create_sheet(fourth_sheet_title)
    header(ws4, fourth_headers)
    for r in fourth_rows:
        add_row(ws4, r)
    widths = (56, 10, 12, 68) if len(fourth_headers) == 4 and fourth_headers[0].startswith("File") else (30, 12, 12, 68)
    for col, w in zip("ABCD", widths):
        ws4.column_dimensions[col].width = w
    if ws4.max_row >= 2:
        t4 = Table(displayName="SBOMInventory", ref=f"A1:D{ws4.max_row}")
        t4.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=True)
        ws4.add_table(t4)

    tmp = out_path + ".tmp"
    wb.save(tmp); wb.close(); os.replace(tmp, out_path)


def summarize_severities(vulnerabilities):
    counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "UNKNOWN": 0}
    for v in vulnerabilities:
        s = v.get("severity", "UNKNOWN").upper()
        if s == "MODERATE": s = "MEDIUM"
        counts[s if s in counts else "UNKNOWN"] += 1
    return counts


def run_sbom(cs):
    """Generate deep local CycloneDX 1.5 JSON + 4-sheet Excel SBOM with transitive drill-down and OSV CVE scan."""
    out_dir = cs.arg("--out") or os.path.join(cs.ROOT or cs.default_new_root(), "scratch")
    offline = ("--offline" in sys.argv) or (os.environ.get("SBOM_OFFLINE") == "1")
    os.makedirs(out_dir, exist_ok=True)
    sync_dir = cs.paths(cs.ROOT)["sync"] if cs.ROOT and os.path.exists(os.path.join(cs.paths(cs.ROOT)["sync"], "chat_sync.py")) else cs.HERE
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
    nlm_dists = query_python_dists(nlm_py, env=cs.env)
    nlm_comps, nlm_edges = resolve_python_tree(nlm_dists, "notebooklm-mcp-cli", include_all_if_missing=True)

    local_dists = query_python_dists(sys.executable, env=cs.env)
    openpyxl_comps, openpyxl_edges = resolve_python_tree(local_dists, "openpyxl")

    mcp_comps, mcp_edges, mcp_note = inspect_npm_package(cs.CHROME_DEVTOOLS_MCP, offline=offline)

    # Combine & deduplicate by PURL while keeping distinct parent trees clear
    components = []
    seen = set()
    for c in nlm_comps + openpyxl_comps + mcp_comps:
        if c["purl"] not in seen:
            seen.add(c["purl"])
            components.append(c)
    edges = {**nlm_edges, **openpyxl_edges, **mcp_edges}

    vulns, scan_status = scan_osv(components, offline=offline)
    sev = summarize_severities(vulns)
    ts = cs.now()
    bom = build_cyclonedx(
        app_version=cs.SKILL_VERSION,
        components=components,
        edges=edges,
        vulnerabilities=vulns,
        scan_status=scan_status,
        ts=ts,
        extra_props=[
            ("os", platform.platform()),
            ("python", sys.version.split()[0]),
            ("nlm_version", nlm_ver),
            ("mcp_inspect", mcp_note),
        ],
    )
    json_path = os.path.join(out_dir, "sbom-local.cdx.json")
    cs.dj(bom, json_path, indent=2)
    xlsx_path = os.path.join(out_dir, "sbom-local.xlsx")
    sev_line = f"{len(vulns)} total (CRITICAL {sev['CRITICAL']} / HIGH {sev['HIGH']} / MEDIUM {sev['MEDIUM']} / LOW {sev['LOW']})"
    overview_rows = [
        ("Project", "notebooklm-chat-sync"),
        ("Skill Version", cs.SKILL_VERSION),
        ("Core Script Version", cs.VERSION),
        ("License", "MIT"),
        ("SBOM Standard", "CycloneDX 1.5 (deep transitive & bundled drill-down)"),
        ("Generated (UTC)", ts),
        ("Operating System", platform.platform()),
        ("Python Version", sys.version.split()[0]),
        ("nlm (notebooklm-mcp-cli) Version", nlm_ver),
        ("Total Resolved Components", f"{len(components)} ({len(nlm_comps)} via notebooklm-mcp-cli, {len(openpyxl_comps)} via openpyxl, {len(mcp_comps)} via {cs.CHROME_DEVTOOLS_MCP})"),
        ("MCP Tarball Drill-Down", mcp_note),
        ("CVE Scan Status", scan_status),
        ("Vulnerabilities Found (OSV.dev)", sev_line),
        ("Local Sync Scripts", len(scripts_info)),
        ("Machine-Readable SBOM", os.path.basename(json_path)),
        ("Note", "Generated on this computer from actual installed environments (user home paths omitted for privacy)."),
    ]
    try:
        write_sbom_xlsx(
            bom, components, vulns, scan_status, xlsx_path,
            overview_rows=overview_rows,
            fourth_sheet_title="Local Scripts",
            fourth_headers=["Script", "Version", "Bytes", "SHA-256"],
            fourth_rows=[[s["file"], s["version"], s["bytes"], s["sha256"]] for s in scripts_info],
        )
    except ImportError:
        xlsx_path = None
    print(json.dumps({
        "json": json_path,
        "xlsx": xlsx_path,
        "scripts": len(scripts_info),
        "nlm_version": nlm_ver,
        "nlm_packages": len(nlm_comps),
        "openpyxl_packages": len(openpyxl_comps),
        "mcp_packages": len(mcp_comps),
        "total_components": len(components),
        "cve_scan": scan_status,
        "vulnerabilities": len(vulns),
        "severities": sev,
        "mcp_pinned": cs.CHROME_DEVTOOLS_MCP,
    }, ensure_ascii=False, indent=1))

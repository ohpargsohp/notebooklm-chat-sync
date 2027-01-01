"""Used by release.yml: check that this commit can be released, then write the zip, SBOM, checksums and notes to dist/.

python .github/release.py 4.3.4      the version the person typed; it must be the version of the files and have a section in CHANGELOG.md
"""
import datetime, hashlib, json, os, re, subprocess, sys, uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = "skills/notebooklm-chat-sync"


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as fh: return fh.read()


def section(version, text):
    """-> (title, notes) of "## v4.3.4 — Title" in CHANGELOG.md."""
    m = re.search(rf"^## (v{re.escape(version)} — [^\n]+)\n(.*?)(?=^## v|\Z)", text, re.M | re.S)
    if not m or not m.group(2).strip(): sys.exit(f"STOP: CHANGELOG.md has no section '## v{version} — Title' with text")
    return m.group(1).strip(), m.group(2).strip() + "\n"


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
    sbom_path = os.path.join(dist, "sbom.cdx.json")
    sbom_text = json.dumps(build_sbom(version, digest, min_nlm=min_nlm, mcp_pkg=mcp_pkg), ensure_ascii=False, indent=2) + "\n"
    with open(sbom_path, "w", encoding="utf-8", newline="\n") as fh: fh.write(sbom_text)
    sbom_digest = hashlib.sha256(sbom_text.encode("utf-8")).hexdigest()
    footer = (
        f"\nSHA-256 of `notebooklm-chat-sync.zip`: `{digest}`\n"
        f"SHA-256 of `sbom.cdx.json`: `{sbom_digest}`\n\n"
        "Verify build provenance: `gh attestation verify notebooklm-chat-sync.zip --repo ohpargsohp/notebooklm-chat-sync`\n"
    )
    for name, text in (("title.txt", title), ("notes.md", notes + footer)):
        with open(os.path.join(dist, name), "w", encoding="utf-8", newline="\n") as fh: fh.write(text)
    print(title); print(digest); print(sbom_digest)


if __name__ == "__main__": main(sys.argv[1])

"""Used by release.yml: check that this commit can be released, then write the zip, its checksum and the notes to dist/.

python .github/release.py 4.3.3      the version the person typed; it must be the version of the files and have a section in CHANGELOG.md
"""
import hashlib, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = "skills/notebooklm-chat-sync"


def read(p):
    with open(os.path.join(ROOT, p), encoding="utf-8") as fh: return fh.read()


def section(version, text):
    """-> (title, notes) of "## v4.3.3 — Title" in CHANGELOG.md."""
    m = re.search(rf"^## (v{re.escape(version)} — [^\n]+)\n(.*?)(?=^## v|\Z)", text, re.M | re.S)
    if not m or not m.group(2).strip(): sys.exit(f"STOP: CHANGELOG.md has no section '## v{version} — Title' with text")
    return m.group(1).strip(), m.group(2).strip() + "\n"


def main(version):
    version = version.strip().lstrip("v")
    have = re.search(r'^SKILL_VERSION = "([\d.]+)"', read(SKILL + "/scripts/claude_sync.py"), re.M).group(1)
    if version != have: sys.exit(f"STOP: you typed {version}, but the files say {have}")
    title, notes = section(version, read("CHANGELOG.md"))
    dist = os.path.join(ROOT, "dist"); os.makedirs(dist, exist_ok=True); z = os.path.join(dist, "notebooklm-chat-sync.zip")
    subprocess.run(["git", "archive", "--format=zip", "--prefix=notebooklm-chat-sync/", "-o", z, f"HEAD:{SKILL}"], cwd=ROOT, check=True)
    with open(z, "rb") as fh: digest = hashlib.sha256(fh.read()).hexdigest()
    for name, text in (("title.txt", title), ("notes.md", f"{notes}\nSHA-256 of `notebooklm-chat-sync.zip`: `{digest}`\n")):
        with open(os.path.join(dist, name), "w", encoding="utf-8", newline="\n") as fh: fh.write(text)
    print(title); print(digest)


if __name__ == "__main__": main(sys.argv[1])

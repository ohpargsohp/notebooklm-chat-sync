# AGENTS.md — Contributor & Coding-Agent Guide

> **Scope:** This file is for AI coding agents and developers **modifying this repository**.
> For agents **running the sync workflow** on a user's chats, read [`skills/notebooklm-chat-sync/SKILL.md`](skills/notebooklm-chat-sync/SKILL.md) instead.

## Repository map
- `skills/notebooklm-chat-sync/` — The distributable Agent Skill (`SKILL.md`, `INSTALL.md`, `references/`, `scripts/`, all paired with `-TW.md` Traditional Chinese files).
- `skills/notebooklm-chat-sync/scripts/claude_sync.py` — Core cross-platform CLI entrypoint shared by all 4 sources (Claude, ChatGPT, Gemini, Antigravity) and all host OSes; delegates shared-host operations to `host_env.py` and local SBOM generation to `sbom_local.py`.
- `assets/src/` — Reproducible generators for `assets/architecture*.svg`, `assets/demo*.gif|mp4`, and `assets/social-preview.png`. Never hand-edit generated files in `assets/`.
- `tests/` — Cross-platform Python suite (`tests/test_sync.py` + `tests/fake_nlm`) and Node browser-snippet suite (`tests/snippets.test.js`).

## Mandatory invariants (enforced by CI)
1. **Keep versions in lockstep (`test_versions_agree`):** Whenever `SKILL_VERSION` in `skills/notebooklm-chat-sync/scripts/claude_sync.py` changes, update:
   - `.claude-plugin/plugin.json` (`version`)
   - `skills/notebooklm-chat-sync/SKILL.md` & `SKILL-TW.md` (frontmatter `metadata.version` and H1 heading)
   - `README.md` & `README-TW.md` (`release-v<X.Y.Z>-` badge)
   - `CHANGELOG.md` (add top `## v<X.Y.Z> — ...` section; `.github/release.py` extracts release notes from it)
2. **Script version table (`test_script_table_matches_the_scripts`):** Updating `VERSION` in any `.py` or `.js` script under `scripts/` requires updating its row in `SKILL.md` (and `SKILL-TW.md`).
3. **Strict EN / zh-TW documentation parity:**
   - Every `.md` under `skills/notebooklm-chat-sync/` and `references/` must have a matching `-TW.md` with the **exact same number of Markdown headings** (`^#+ `).
   - `README.md` and `README-TW.md` must match in counts of headings, table rows, list items, fenced code blocks, `<img ` tags, and `✅🟡⚪` marks (`test_both_readmes_say_the_same`).
   - All relative links across docs, READMEs, and `llms.txt` must resolve to existing files.
4. **Architecture discipline:**
   - Keep cross-agent / OS host rules inside `host_env.py` (invoked by `claude_sync.py`: `doctor`, `setup-nlm`, `state-pull`/`state-push`, `sync-chrome`) and the on-demand `references/host-env.md` (do not duplicate MSIX/multi-PC rules across platform files).
   - Preserve Windows safety rules: never recommend shell `>` / `Out-File` for `nlm` output (always `--out`), never auto-delete NotebookLM sources without explicit `--yes`, and never bypass browser security prompts or CAPTCHAs.
5. **Privacy red line:** Never commit real user chat titles, personal file paths, real NotebookLM IDs, or credentials. All tests, demos, and diagrams must use synthetic sample data only.

## Local verification (run before every commit)
```bash
python -m pip install ./tests/fake_nlm openpyxl
python -m unittest discover -s tests
node --test tests/snippets.test.js
```
Regenerate visuals only when changing `assets/src/`:
```bash
python assets/src/architecture.py
python assets/src/render_demo.py --mp4
python assets/src/social_preview.py
```

## Releases
Never create GitHub releases manually. Push verified commits to `main`, then trigger **Actions → `release` → Run workflow** with the target version (`X.Y.Z`) so CI re-runs the full Windows/macOS/Linux matrix and attaches `notebooklm-chat-sync.zip`, `sbom.cdx.json`, `sbom.xlsx`, and GitHub Build Provenance Attestations.

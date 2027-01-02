# Changelog

Newest first. Earlier versions: [Releases](https://github.com/ohpargsohp/notebooklm-chat-sync/releases).

## v5.1.0 — User-Chosen Neutral Data Folder (`NotebookLM-Chat-Sync`) & Cross-Agent Config Pointer

Removes the last historical `Data/Claude` default path assumption so every user can store sync data in any folder they choose, remembered automatically across all desktop agents — with zero migration required for existing users.

### New & Improved
- **Cross-agent root pointer (`~/.notebooklm-chat-sync/config.json`):**
  - Stored outside Windows `%APPDATA%` (next to `~/.notebooklm-mcp-cli/`), so Claude Desktop (MSIX), Antigravity, Claude Code, and PowerShell all share the exact same chosen folder without setting environment variables.
  - Written automatically on `init --root <dir>`, `state-pull --root <dir>`, and `rebuild-ledger --root <dir>` (skipped when overridden by `CHAT_SYNC_ROOT` / `CLAUDE_SYNC_ROOT`).
- **Neutral defaults & clean layout (`chat_sync.py` `3.1.0`, `host_env.py` `1.2`):**
  - Default suggestion (`root_proposed`) is now `X:/NotebookLM-Chat-Sync` (first non-system drive on Windows) or `~/NotebookLM-Chat-Sync` (single-drive Windows / macOS / Linux), and `doctor` prompts your agent to ask you where to store data on first setup.
  - New roots store their ledger cleanly at `<root>/state/uploaded_ledger.json` (matching the Private Git Repo `state/` structure).
- **100% automatic legacy compatibility:** existing `Data/Claude` roots and `<root>/claude-chats-all/uploaded_ledger.json` ledgers continue to be auto-detected and used in-place without moving or renaming any files.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your existing data folder, ledger, and settings stay untouched. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v5.0.1 — Deep Transitive/Bundled SBOM & OSV.dev CVE Scanning

Upgrades both the **GitHub Release SBOM** (`sbom.cdx.json` + `sbom.xlsx`) and the **local SBOM** (`chat_sync.py sbom`) from shallow top-level listings to full transitive & bundled dependency drill-down with live OSV.dev vulnerability scanning.

### New & Fixed
- **Full dependency drill-down (`sbom_local.py` `2.0`, shared by `.github/release.py` & `chat_sync.py sbom`):**
  - Walks the complete transitive PyPI dependency trees of `notebooklm-mcp-cli` (~83 packages, installed in an isolated venv during `release.yml`) and `openpyxl` (`et-xmlfile`), recording exact versions, licenses, PURLs, parent trees, and CycloneDX `dependencies` edges.
  - Drills inside the pinned `chrome-devtools-mcp@1.17.0` npm tarball (`THIRD_PARTY_NOTICES` & `bundled-packages.json`) to surface all **50 bundled third-party packages** (such as `puppeteer-core`, `@modelcontextprotocol/core`, `ws`, `yargs`, `zod`, `acorn`, `CodeMirror`).
- **Live OSV.dev CVE scanning (with honest offline mode):**
  - Batch-queries `api.osv.dev/v1/querybatch` + `/v1/vulns/<id>` across all resolved PyPI and npm packages, mapping GHSA/PYSEC advisories to **CVE IDs**, severity (`CRITICAL`/`HIGH`/`MEDIUM`/`LOW`), CVSS vectors, fixed versions, and advisory links.
  - Emits official CycloneDX 1.5 `vulnerabilities` records in JSON and a dedicated severity-colored **`Vulnerabilities (CVE)`** sheet plus per-package `CVE Count` / `CVE IDs` columns in **`Components (All)`** in Excel (already catching 4 HIGH CVEs in `chrome-devtools-mcp@1.17.0`'s bundled `ws@8.23.1`, fixed in `ws@8.23.4`).
  - Supports `--offline` (`SBOM_OFFLINE=1`), clearly marking scan status as `skipped (offline mode)` instead of falsely reporting 0 CVEs.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are preserved. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v5.0.0 — Core CLI Renamed to `chat_sync.py` (Seamless `claude_sync.py` Alias) & `claude_snippet.js`

Retires the historical `claude_sync.py` and `export_snippet.js` names so the multi-AI codebase matches its 4-source architecture (Claude, ChatGPT, Gemini, Antigravity) cleanly — with zero breaking migration for existing users.

### Breaking-Free Rename & Improvements
- **Core CLI renamed to `chat_sync.py` (`3.0.0`):** all docs, READMEs, `AGENTS.md`, `llms.txt`, helper modules (`host_env.py` `1.1`, `sbom_local.py` `1.1`), converters (`chatgpt_sync.py` `1.7`, `gemini_sync.py` `1.6`, `antigravity_sync.py` `1.1`), `build_review_xlsx.py` (`1.7`), architecture SVGs, and Antigravity demos now use `chat_sync.py`.
- **Transparent backward compatibility:**
  - `claude_sync.py` (`3.0.0`) remains as a lightweight shim delegating all CLI commands and Python imports to `chat_sync.py`, so existing commands, launchers, and cross-PC setups continue working untouched.
  - Supports `CHAT_SYNC_ROOT` and `CHAT_SYNC_RETRY_WAIT` while falling back to legacy `CLAUDE_SYNC_ROOT` / `CLAUDE_SYNC_RETRY_WAIT` and existing `Data/Claude` data roots automatically.
  - Upgrade/downgrade detection (`scripts_state`) seamlessly handles upgrades from v4.x (`claude_sync.py` only) to v5.0.0 and blocks accidental downgrades from older skill copies.
- **Claude browser snippet renamed to `claude_snippet.js` (`2.7`):** matches `chatgpt_snippet.js` (`1.8`) and `gemini_snippet.js` (`2.10`).

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your existing data folder, ledger, and settings are preserved automatically. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.4.3 — Modular Host/SBOM Split, Mode B Drift Detection & Faster CI

Extracts the shared host environment and local SBOM generator into dedicated leaf modules (`host_env.py`, `sbom_local.py`), adds offline multi-PC Mode B ledger drift detection to `doctor`, hardens `setup-nlm --clean-old`, trims redundant historical logs from `platform-local.md`, adds contributor guides (`AGENTS.md`, `llms.txt`), and optimizes the CI matrix to prevent macOS runner queue timeouts.

### New & Improved
- **Offline Mode B ledger drift detection (`doctor` / `host_env.py` 1.0):**
  - Emits **`warn_state_unpushed`** when a Mode B machine's local `uploaded_ledger.json` differs from the last synced snapshot (`last_synced_ledger_sha256`), reminding your agent to run `state-push`.
  - Emits **`fix_state_pull`** when the local Private Git Repo clone already holds a newer `state/uploaded_ledger.json` than the last pull, catching stale ledgers immediately without network calls.
- **Controlled modular split (`claude_sync.py` 2.19.0 → `host_env.py` 1.0 + `sbom_local.py` 1.0):**
  - Slims `claude_sync.py` by ~30% (~2,050 → ~1,420 lines) with zero breaking CLI changes (`claude_sync.py` remains the single entrypoint, and `init` copies all modules to `<root>/sync/` automatically).
- **Safer `setup-nlm --clean-old`:** skips directories that disappear after deleting a parent/overlay path (fixing spurious Windows `WinError 2` on MSIX shadow paths).
- **Leaner docs & AI coding-agent discoverability:** trimmed redundant test-date prose from `references/platform-local.md` & `-TW.md` (already archived in `testing.md`), added `AGENTS.md` and `llms.txt` with automated link checks, and tuned `.github/workflows/tests.yml` so `macos-latest` runs Python 3.14 (keeping full Windows/macOS/Linux + Python 3.10/3.14 coverage while avoiding GitHub free-tier macOS VM queue timeouts).

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.4.2 — Cross-Agent Shared Host Layer (`setup-nlm`), Bilingual Demos & README Overhaul

Solves the Windows Claude Desktop (MSIX) vs Antigravity `nlm` sharing conflict permanently, adds a clean on-demand shared-host reference (`references/host-env.md`), and ships a complete EN/zh-TW visual and README refresh.

### New
- **One-command cross-agent `nlm` setup (`claude_sync.py setup-nlm`, v2.18.0):**
  - Dry-run by default; with `--apply` on Windows persists `UV_TOOL_DIR=~/.local/uv-tools` and `UV_PYTHON_INSTALL_DIR=~/.local/uv-python` (both required so `pyvenv.cfg` never points back into `%APPDATA%`), installs with `--python 3.12 --python-preference only-managed` (bypassing the broken Windows Store `WindowsApps\python3.exe` stub), checks for `notebooklm-mcp.exe` file locks before overwriting, preserves existing Google sign-in, and removes stale `%APPDATA%` / MSIX `LocalCache` shadows with `--clean-old`.
  - `doctor` now reports `nlm_target` and raises **`warn_nlm_duplicate_msix`** when a stale MSIX shadow copy could override future upgrades inside Claude Desktop.
  - `sbom` (`_nlm_python()`) now resolves `nlm` environments located in `UV_TOOL_DIR` or `~/.local/uv-tools` automatically.
- **On-demand shared-host reference (`references/host-env.md` & `-TW.md`):** single source of truth for cross-agent `nlm`, MSIX, multi-PC Mode A/B, and `sync-chrome` rules — loaded only when `doctor` flags an issue (0 extra tokens on healthy runs).
- **Bilingual EN/zh-TW visuals & streamlined READMEs:** 3-beat hero demos (`demo.gif`/`demo-tw.gif` + 1080p MP4s), dedicated Antigravity multi-PC 3s demos (`demo-antigravity.gif`/`-tw.gif`), unified EN/zh-TW light/dark architecture SVGs, and rewritten `README.md` / `README-TW.md`.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.4.1 — Multi-PC Shared Ledger Sync (Mode A & Mode B) & 4-Source Visuals

Handles both multi-PC workflows directly inside the skill (`SKILL.md`, `doctor`, and `claude_sync.py`), cleans Antigravity system wrapper tags, and brings all README visuals up to date with all 4 AI sources.

### New
- **Multi-PC Mode A & Mode B built into `claude_sync.py` (`2.17.0`) and `SKILL.md`:**
  - **Mode A (backup-only secondary PC):** secondary machines run `antigravity_sync.py export <private_git_repo> --git-push` with zero ledger and zero `nlm` required; the primary PC imports and uploads everything.
  - **Mode B (direct NotebookLM sync from any PC):** new `claude_sync.py state-pull [git_repo]` and `claude_sync.py state-push [git_repo]` commands sync `state/uploaded_ledger.json` and sanitized `state/policy.json` (preserving each PC's local `storage_root` and `sync_chrome_port`) through your Private Git Repo, with automatic backups, remote-divergence guard on push, and unpushed-changes guard on pull.
  - **`doctor` multi-PC awareness:** detects linked `shared_state_repo` (via local-only `local_config.json`) and surfaces Mode A + Mode B options in `fix_root` when a new computer has no local ledger yet.
- **Antigravity transcript cleanup (`antigravity_sync.py`):** strips `<USER_REQUEST>`, `<ADDITIONAL_METADATA>`, and `<USER_SETTINGS_CHANGE>` system wrapper tags from `USER_INPUT` turns.
- **4-source docs & visuals:** updated `README.md`, `README-TW.md`, `architecture.svg` / `architecture-dark.svg`, `demo.gif`, `demo.mp4`, and `social-preview.png` for Claude, ChatGPT, Gemini, and Antigravity.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.4.0 — Antigravity Local Sync & Multi-PC Private Git Repo Workflow

Adds Google Antigravity as a 4th supported conversation source — reading local transcripts directly (no browser needed) and supporting multi-PC backup via a Private Git Repo before syncing into NotebookLM.

### New
- **`antigravity_sync.py` (`1.0`):**
  - `export <git_backup_dir> [--git-push]` reads `~/.gemini/antigravity/conversation_summaries.db` (read-only) and `transcript.jsonl` / `transcript_full.jsonl`, filters out subagents and intermediate tool/thinking noise, and writes clean `<uuid>.md` files (unique UUID per chat = zero merge conflicts across multiple PCs).
  - `import <git_backup_dir> [--git-pull]` pulls all machines' Markdown files and outputs the standard format for `claude_sync.py` (`plan` → `review.xlsx` → `assign` → `upload`).
- **Full `agy-` prefix support (`claude_sync.py` 2.16.0, `build_review_xlsx.py` 1.6):** recognizes `antigravity://conversation/<uuid>` in `rebuild-ledger`, `leftovers`, `assign`, `review.xlsx`, and adds `Antigravity｜` to default owned prefixes.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.3.7 — Local Environment SBOM Command (`claude_sync.py sbom`)

Adds a `sbom` command so any user or security reviewer can generate an exact, machine-specific SBOM of every transitive package installed inside their local `nlm` (`notebooklm-mcp-cli`) environment, `openpyxl`, pinned `chrome-devtools-mcp`, and local sync scripts.

### New
- **`python claude_sync.py sbom [--out DIR]` (`claude_sync.py` 2.15.0):**
  - Inspects the actual Python environment behind `nlm` (supports `uv` tools, Windows MSIX copies, and standard venv/pip installs), local `openpyxl` / `et-xmlfile`, pinned `chrome-devtools-mcp@1.17.0`, and all local `.py`/`.js` sync scripts with live SHA-256 digests.
  - Writes both machine-readable **`sbom-local.cdx.json`** (CycloneDX 1.5) and human-readable **`sbom-local.xlsx`** with four filtered sheets (`Overview`, `CLI & MCP (nlm)`, `Other Tools`, `Local Scripts`), omitting user home paths for privacy.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.3.6 — Human-Readable Excel SBOM

Adds an Excel SBOM (`sbom.xlsx`) alongside the machine-readable CycloneDX JSON SBOM (`sbom.cdx.json`) on every release, so security reviewers and everyday users can inspect release contents and dependencies directly in Excel.

### New
- **Human-readable Excel SBOM (`sbom.xlsx`):** ships with every release and includes three structured sheets (`Overview`, `Components`, and `Bundled Files` listing every plain-text file inside `notebooklm-chat-sync.zip` with its byte size and SHA-256).
- **Verified & attested:** `sbom.xlsx` is included in GitHub Build Provenance Attestations, SHA-256 release digests, and post-upload download verification in `.github/workflows/release.yml`.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.3.5 — Review Sheet Fix, Cleaner Skill Docs & Dependabot

Fixes an Excel corruption edge case on all-`SKIP` batches, tightens script safety and agent readability, and brings the release zip in sync with the streamlined docs.

### Fixed
- **All-`SKIP` review sheet (`build_review_xlsx.py` 1.5):** when every chat in a batch is marked `SKIP`, `Overview` no longer writes a reversed `=SUM(B2:B1)` formula or an empty `Table(A1:D1)` that triggered Excel's file-repair prompt.
- **Atomic `--read` and timestamped backups (`build_review_xlsx.py` 1.5):** writes via `.tmp` + `os.replace`, closes the workbook cleanly, and keeps timestamped `.bak_*.json` backups instead of overwriting `.bak` on repeat reads.
- **Clean argument checks in `collect_chunks.py` (1.5):** prints usage on `--help` / missing arguments instead of raising an `IndexError`, with new unit tests covering `#PAD` trimming and multi-batch `tag` isolation.
- **Resource and memory hygiene (`claude_sync.py` 2.14.1, `chatgpt_sync.py` 1.6):** `find-download` now hashes downloads via 1 MB streaming instead of loading both files fully into RAM; official export zip readers now close zip handles with `with`.

### Changed
- **Easier for AI agents to follow:** added a 6-step **Quick flow** cheatsheet to `SKILL.md` / `SKILL-TW.md`, split the site-change diagnosis & 11-step re-survey SOP out of `sources.md` into `references/site-changed.md` (~31% fewer tokens on normal fetches), and updated all three browser scripts' self-test error messages (`2.6` / `1.7` / `2.9`) to point directly to `references/site-changed.md`.
- **Streamlined README & new 4-scene Demo (`demo.gif` / 1080p `demo.mp4` / `social-preview.png`)** now included on `main`.
- **Automated CI dependency updates:** added `.github/dependabot.yml` to track weekly updates for SHA-pinned GitHub Actions.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.3.4 — Security Hardening, Verified Releases & Antigravity ChatGPT

Hardens local security checks and release verification, and promotes Google Antigravity ChatGPT support to verified.

### New
- **`SECURITY.md` and Private Vulnerability Reporting:** documents supported versions, security model, and private reporting through GitHub Security Advisories.
- **Release SBOM and Build Provenance Attestation:** releases now include a CycloneDX 1.5 SBOM (`sbom.cdx.json`) alongside `notebooklm-chat-sync.zip`, plus GitHub Build Provenance Attestations verifiable with `gh attestation verify`.
- **`doctor` warns on outdated `nlm` (`warn_nlm_outdated`):** flags `notebooklm-mcp-cli` older than `0.21.5` with the upgrade command (respecting Windows MSIX redirection).
- **`doctor` warns on broad data-folder permissions (`warn_root_permissions`):** detects when `<root>` is accessible to other local accounts (`icacls` on Windows, mode bits on macOS/Linux) and prints the command to lock it down.

### Changed
- **Pinned `chrome-devtools-mcp@1.17.0`:** `sync-chrome --mcp-config`, `sync-chrome`, and local platform docs now pin the tested `1.17.0` release instead of pulling `@latest` unverified on every run.
- **`delete-pending --yes` deletes only what the user saw:** mirrors `leftovers` by recording the exact source IDs printed by `pending` or dry-run `delete-pending`. Any newer pending source added later is left untouched until shown and confirmed.
- **Google Antigravity ChatGPT support updated to ✅:** confirmed with real ChatGPT uploads using the v4.3.3 browser script (replacement shares the exact same verified code path as Claude and Gemini).
- **Terms of service reminder** added to `README.md` and `README-TW.md`.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.3.3 — Reports You Can Safely Share

Preparation for more users: if something breaks on your side, you can now report it without showing your chats.

### New
- **A report that is safe to post in a public issue.** Ask your agent for it, or type `__clReport()` (Claude), `__gptReport()` (ChatGPT) or `__gemReport()` (Gemini) in the browser Console. It holds the version, the checks, the counts and your browser, but no chat titles, text, account or IDs.
- **Two issue forms:** "a site changed or the self-test failed" and "it works / does not work on my platform".

### Changed
- **The checks of the self-test no longer contain chat titles.** They say "chat 1" and "text of 12 characters" instead. The separate `sample`, with a real title and the start of one chat, is still there for your own comparison. Do not post it.
- `doctor` lists interrupted background jobs of the last 7 days only.

### For contributors
- Releases are built and published by a GitHub Actions workflow that a person starts by hand. It runs all tests again on the commit it packs.
- The layout of the browser scripts is checked in CI.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

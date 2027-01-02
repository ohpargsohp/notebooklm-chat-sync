<div align="center">

# NotebookLM Chat Sync

**Turn your Claude, ChatGPT, Gemini, and Antigravity chats into one searchable NotebookLM knowledge base — sorted by topic, synced incrementally, never duplicated.**

[![Release](https://img.shields.io/badge/release-v4.4.3-2ea44f)](https://github.com/ohpargsohp/notebooklm-chat-sync/releases)
[![Tests](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml/badge.svg)](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-cross--platform-6366f1)](skills/notebooklm-chat-sync/SKILL.md)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**English** · [繁體中文](README-TW.md)

<img src="assets/demo.gif" width="860" alt="Three-beat demo with sample data: 1. One prompt fetches only new and updated chats across Claude, ChatGPT, Gemini and local Antigravity; 2. Dirty web and system tags are cleaned and linted, and you approve or edit topics in review.xlsx; 3. Verified upload to NotebookLM topic notebooks, safe --yes deletion, and multi-PC shared ledger sync">

<sub>Sample data demo · [Quick start](#quick-start) · [Architecture](#architecture) · [Antigravity &amp; multi-PC](#antigravity-and-multi-pc-sync) · [Environments](#supported-environments) · [Privacy](#privacy-and-safety) · [Install guide](skills/notebooklm-chat-sync/INSTALL.md)</sub>

</div>

---

**NotebookLM Chat Sync** is an open-source [Agent Skill](https://agentskills.io) that delegates your cross-AI chat backups to the desktop AI agent you already use. Tell your agent *"Sync my Gemini chats to NotebookLM"* (or Claude, ChatGPT, or Antigravity): it fetches only new or continued chats, cleans markup noise, proposes topics in an Excel review sheet, uploads after your approval, and safely replaces outdated copies.

## Quick start

**Needs:** a desktop AI agent that runs local commands, Python 3.10+, and Chrome or Edge signed in to your web AI accounts *(local Antigravity chats require no browser)*.

1. **Install the skill** (Google Antigravity; other agents in the fold-out below):
   ```bash
   npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
   ```
2. **Tell your agent:**
   > *Sync my ChatGPT chats to NotebookLM* &nbsp;(or Claude, Gemini, or Antigravity)

On first run, the agent checks your host (`doctor`), asks before installing missing tools ([`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) and `openpyxl`), and agrees your notebook layout and category list (`policy.json`).

<details>
<summary><b>Other agents, cross-agent <code>nlm</code> setup &amp; updating</b></summary>

| Agent | How to install |
| :--- | :--- |
| **Claude Desktop** | Download `notebooklm-chat-sync.zip` from the [latest release](https://github.com/ohpargsohp/notebooklm-chat-sync/releases/latest) and upload in Skills settings |
| **Claude Code** | Copy [`skills/notebooklm-chat-sync`](skills/notebooklm-chat-sync) to `~/.claude/skills/notebooklm-chat-sync/` |
| **ChatGPT desktop (Work, local)** | Skills → Create → Upload, then run in local mode |
| **Codex · Cursor · Gemini CLI** | `npx skills add ohpargsohp/notebooklm-chat-sync` and pick your agent |

Manual tool setup (if you prefer installing yourself):
- `nlm`: run `python <skill>/scripts/claude_sync.py setup-nlm --apply --clean-old` in a normal PowerShell / terminal, then `nlm login` *(on Windows, this places `nlm` and Python 3.12 outside `AppData` so Claude Desktop MSIX and Antigravity share one copy cleanly)*
- `openpyxl`: `python -m pip install --user openpyxl`

**Updating:** reinstall the skill the same way, then tell your agent *"Check that the sync scripts are up to date"*. Your ledger and settings are preserved. Full guide: [`INSTALL.md`](skills/notebooklm-chat-sync/INSTALL.md).

</details>

## Why this skill

| Capability | What it prevents or saves |
| :--- | :--- |
| **Four AI sources, one knowledge base** | Unifies Claude, ChatGPT, Gemini (including Canvas drafts), and local Antigravity transcripts into shared or per-AI topic notebooks, in English or Traditional Chinese. |
| **Incremental &amp; resumable** | Tracks every chat ID in a local ledger. Skips unchanged chats, checkpoints web fetches in IndexedDB, backs off automatically on HTTP 429, and rebuilds the ledger from NotebookLM if lost. |
| **Clean &amp; deduplicated** | Strips hidden web-UI components (`<box>`, `<Cite/>`, invisible citations) and agent system tags (`<USER_SETTINGS_CHANGE>`), blocks dirty uploads via a linter, and catches cross-AI duplicates. |
| **Human-approved before upload** | AI proposes categories in `review.xlsx`; edit any topic or mark `SKIP` (remembered so skipped chats aren't re-fetched unless you continue them). |
| **Safe by default &amp; cross-agent ready** | Self-tests every web site before fetching, canary-checks 3 uploads first, requires explicit `--yes` to delete old copies, and shares one `nlm` + multi-PC ledger cleanly across agents. |

## Architecture

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
  <img src="assets/architecture.svg" width="960" alt="Architecture diagram showing browser fetch under your own sign-in (Claude, ChatGPT, Gemini), local Antigravity transcripts, optional multi-PC Private Git Repo bridge (Mode A chats and Mode B shared ledger), local cleaning/lint/review.xlsx, and verified upload to Google NotebookLM through nlm.">
</picture>

1. **Fetch or export** — Self-testing browser scripts read only new/changed web chats under your own sign-in (Claude / ChatGPT also support official export zips; Antigravity reads local transcripts directly with no browser).
2. **Clean, plan &amp; approve** — `claude_sync.py` normalizes all 4 sources into one format, strips markup, diffs against your ledger, and builds `review.xlsx` for your approval.
3. **Upload, verify &amp; sync state** — Uploads 3 chats as a canary first, then the rest; verifies counts, deletes old copies only after your explicit `--yes`, and optionally pushes the updated ledger to your Private Git Repo (`state-push`).

Adapts automatically to **Claude Desktop** ([`platform-claude.md`](skills/notebooklm-chat-sync/references/platform-claude.md)) and **local agents** ([`platform-local.md`](skills/notebooklm-chat-sync/references/platform-local.md)), with cross-agent host rules isolated in [`host-env.md`](skills/notebooklm-chat-sync/references/host-env.md) (loaded only when `doctor` flags an issue).

## Antigravity and multi-PC sync

<img src="assets/demo-antigravity.gif" width="860" alt="Three-second Antigravity multi-PC demo: PC A and PC B read local brain/ transcripts with no browser, push conflict-free chats/<uuid>.md (Mode A) and shared state/ ledger + sanitized policy via state-pull / state-push (Mode B) through your Private Git Repo, and sync cleanly to the same Google NotebookLM">

Google Antigravity works as **both a desktop sync agent and a 4th conversation source**:

- **Direct local transcripts (no browser):** `antigravity_sync.py` reads `~/.gemini/antigravity/conversation_summaries.db` (read-only) and `brain/<uuid>/.../transcript.jsonl` (+ `transcript_full.jsonl` for truncated turns). Subagents, thinking/tool logs, and `<USER_REQUEST>` / `<ADDITIONAL_METADATA>` / `<USER_SETTINGS_CHANGE>` system tags are stripped automatically; attachments keep filenames only.
- **When acting as your Windows sync agent:** Antigravity closes detached child processes when a terminal command ends, so web fetching uses `sync-chrome --hold` and NotebookLM uploads run in the foreground.
- **Two multi-PC modes via your own Private Git Repo** (one `chats/<uuid>.md` per chat = zero merge conflicts):

| Multi-PC mode | Best for | What each computer runs | Ledger &amp; guardrails |
| :--- | :--- | :--- | :--- |
| **Mode A · Backup-only PC** | Work / travel PC backs up Antigravity chats; primary PC handles NotebookLM | Secondary PC: `antigravity_sync.py export <repo> --git-push` (no ledger, no `nlm`) · Primary PC: `import --git-pull` + normal sync | Single ledger on primary PC; zero divergence risk |
| **Mode B · Any-PC direct sync** | Two separate Antigravity PCs syncing to the **same** NotebookLM directly | Any PC: `claude_sync.py state-pull` (1 s) → normal sync → `claude_sync.py state-push` (take turns, never concurrently) | Shared `state/uploaded_ledger.json` + sanitized `state/policy.json` (machine paths/port stay in local `local_config.json`), auto-backup + conflict guard |

```bash
# Mode A — Secondary PC backup only (no ledger, no nlm needed):
python antigravity_sync.py export D:/Data/Antigravity-Backup --git-push

# Mode B — Direct NotebookLM sync on any PC (seed once on primary PC with state-push):
python claude_sync.py state-pull D:/Data/Antigravity-Backup   # 1 s on a new PC (skips 40-min rebuild-ledger)
python antigravity_sync.py import D:/Data/Antigravity-Backup --git-pull
# ... run normal lint -> plan -> review.xlsx -> assign -> upload -> delete-pending ...
python claude_sync.py state-push                              # stops automatically if remote diverged
```

Once linked, `doctor` detects `shared_state_repo` automatically and reminds your agent to `state-pull` before and `state-push` after every sync. Details: [`sources.md`](skills/notebooklm-chat-sync/references/sources.md) · [`host-env.md`](skills/notebooklm-chat-sync/references/host-env.md).

## Supported environments

Requires a **desktop agent that runs commands on your computer** (web chat and cloud-only agents cannot run `nlm`).

✅ **End-to-end verified** on a real account · 🟡 **Partially tested** · ⚪ **Compatible by design (untested)**

| Agent | Claude | ChatGPT | Gemini | Antigravity | Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Claude Desktop** (Windows) | ✅ | ✅ | ✅ | ⚪ | MSIX app — use `setup-nlm` outside Claude so all agents share one `nlm` |
| **Google Antigravity** (Windows) | ✅ | ✅ | ✅ | ✅ | Daily driver; sync-only Chrome (`--hold`), local transcripts + Private Git Repo, foreground uploads |
| **Other local Agent Skills tools** | ⚪ | ⚪ | ⚪ | ⚪ | Claude Code · ChatGPT Work (local) · Codex CLI · Cursor · Gemini CLI |

**Sharing `nlm` across Windows agents (Claude Desktop MSIX + Antigravity):** Windows MSIX silently redirects `%APPDATA%` writes inside Claude Desktop, causing `canonicalize` errors or stale shadow copies on future upgrades. Close Claude Desktop once and run in a normal PowerShell:

```powershell
python <root>/sync/claude_sync.py setup-nlm --apply --clean-old
```

This persists `UV_TOOL_DIR=~/.local/uv-tools` and `UV_PYTHON_INSTALL_DIR=~/.local/uv-python` outside `AppData`, keeps your Google login intact, and removes stale shadows (`doctor` also catches duplicates via `warn_nlm_duplicate_msix`). Real-account use so far is on **Windows**; CI runs on **Windows, macOS, and Linux** on every change ([`testing.md`](skills/notebooklm-chat-sync/references/testing.md)).

## Privacy and safety

**No sync server** and no telemetry. All scripts are readable plain text. Here is every place your data travels:

| Step | What leaves your computer | Destination |
| :--- | :--- | :--- |
| Fetch | Requests for your own web chats (Antigravity: local disk only) | The chat site itself (or stays local) |
| Export → disk | **Claude Desktop:** whole export in chunks · **Local agents:** nothing | Claude's cloud workspace · stays local |
| Classification | Chat title and your first message (first 2 turns if unclear) | Your agent's AI provider |
| Canary check | Text of 3 uploaded chats; titles in review sheet / reports | Your agent's AI provider |
| Upload | Full text of each approved chat | Your Google NotebookLM |
| Multi-PC backup &amp; state *(optional)* | Clean Antigravity Markdown (`chats/`), plus ledger &amp; sanitized policy (`state/` in Mode B) | Your own **Private** Git Repo (never public) |
| Local config &amp; single-PC state | Nothing (`local_config.json` never leaves your PC) | Your computer |

Mark sensitive chats `SKIP` in `review.xlsx` (or run fetching via a local agent to keep raw exports off Claude's cloud). For vulnerability reporting, release provenance attestations, and CycloneDX + Excel SBOMs (`claude_sync.py sbom`), see [`SECURITY.md`](SECURITY.md).

## Limitations

- Syncs text and the currently shown branch only; images and attachments keep file names.
- Web fetching uses each site's internal API; site changes are caught by the self-test before upload. [Report issues](https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose) with the privacy-safe report (no titles, text, or IDs).
- NotebookLM caps accounts at ~100 notebooks; the skill warns and stops creating new ones at 95.
- Do not upload to NotebookLM from two computers concurrently; use Mode A (backup-only PC) or Mode B (`state-pull` / `state-push`, taking turns).
- **Terms of service:** Fetching reads your own signed-in chats through each site's web interface, and uploads use the unofficial `nlm` CLI. Check each provider's terms and use this only on your own accounts.

## Docs &amp; development

[`SKILL.md`](skills/notebooklm-chat-sync/SKILL.md) · [`INSTALL.md`](skills/notebooklm-chat-sync/INSTALL.md) · [`host-env.md`](skills/notebooklm-chat-sync/references/host-env.md) · [`sources.md`](skills/notebooklm-chat-sync/references/sources.md) · [`classification.md`](skills/notebooklm-chat-sync/references/classification.md) · [`quality-checks.md`](skills/notebooklm-chat-sync/references/quality-checks.md) · [`site-changed.md`](skills/notebooklm-chat-sync/references/site-changed.md) · [`testing.md`](skills/notebooklm-chat-sync/references/testing.md) · [`adding-a-source.md`](skills/notebooklm-chat-sync/references/adding-a-source.md)

<details>
<summary><b>Repository layout, tests &amp; assets</b></summary>

```text
skills/notebooklm-chat-sync/
├── SKILL.md, INSTALL.md          agent workflow and install guide (+ -TW versions)
├── references/                   platform guides, host-env, sources, checks, site-changed, testing
└── scripts/                      claude_sync.py, host_env.py, sbom_local.py, source converters, *_snippet.js, xlsx builder
assets/                           bilingual EN/zh-TW demos (GIF/MP4), light/dark architecture SVGs & social preview (assets/src/)
tests/                            cross-platform test suite with tests/fake_nlm
```

Run tests locally (no account needed):

```bash
python -m pip install ./tests/fake_nlm openpyxl
python -m unittest discover -s tests
node --test tests/snippets.test.js
```

Regenerate visuals from sample data:

```bash
python assets/src/architecture.py        # EN & zh-TW architecture SVGs (light + dark)
python assets/src/render_demo.py --mp4   # EN & zh-TW hero demos (GIF + 1080p MP4) + Antigravity 3s demos (GIF)
python assets/src/social_preview.py      # 1280x640 social-preview.png
```

</details>

## Credits and license

- Uploads to NotebookLM via [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli).
- Created by Gregory under the [MIT License](LICENSE).
- Not affiliated with or endorsed by Anthropic, OpenAI, or Google. Claude, ChatGPT, Gemini, Antigravity, and NotebookLM are trademarks of their respective owners.

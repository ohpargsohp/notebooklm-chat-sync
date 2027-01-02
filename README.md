<div align="center">

# NotebookLM Chat Sync

**Your Claude, ChatGPT, Gemini and Antigravity history as one searchable NotebookLM knowledge base — sorted by topic, updated incrementally, never duplicated.**

[![Release](https://img.shields.io/badge/release-v4.4.1-2ea44f)](https://github.com/ohpargsohp/notebooklm-chat-sync/releases)
[![Tests](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml/badge.svg)](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-cross--platform-6366f1)](skills/notebooklm-chat-sync/SKILL.md)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**English** · [繁體中文](README-TW.md)

<img src="assets/demo.gif" width="860" alt="Three-beat demo with sample data: 1. One prompt fetches only new and updated chats across Claude, ChatGPT, Gemini and local Antigravity; 2. Dirty web and system tags are cleaned and linted, and you approve or edit topics in review.xlsx; 3. Verified upload to NotebookLM topic notebooks, safe --yes deletion, and multi-PC shared ledger sync">

<sub>Demo with sample data · [Quick start](#quick-start) · [How it works](#how-it-works) · [Antigravity &amp; multi-PC](#antigravity-and-multi-pc-sync) · [Supported environments](#supported-environments) · [Privacy](#privacy-and-safety) · [Install guide](skills/notebooklm-chat-sync/INSTALL.md)</sub>

</div>

---

**NotebookLM Chat Sync** is an [Agent Skill](https://agentskills.io) that hands your AI chat backups to the desktop AI agent you already use. Say *"Sync my Gemini chats to NotebookLM"* (or Claude, ChatGPT, or local Antigravity): the agent fetches only new and updated chats, proposes topics in a review spreadsheet, uploads after your approval, and safely replaces outdated copies.

## Quick start

**Needs:** a desktop AI agent that runs local commands, Python 3.10+, and Chrome or Edge signed in to your web AI accounts (Antigravity chats are read directly from local transcripts, no browser required).

1. **Install the skill** (Google Antigravity; other agents below):
   ```bash
   npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
   ```
2. **Tell your agent:**
   > *Sync my ChatGPT chats to NotebookLM* &nbsp;(or Claude, Gemini, or Antigravity)

On the first run, the agent checks your environment (`doctor`), asks before installing missing tools ([`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) and `openpyxl`), and agrees your notebook layout and category list (`policy.json`).

<details>
<summary><b>Other agents, manual tool install &amp; updating</b></summary>

| Agent | How to install |
| :--- | :--- |
| **Claude Desktop** | Download `notebooklm-chat-sync.zip` from the [latest release](https://github.com/ohpargsohp/notebooklm-chat-sync/releases/latest) and upload in Skills settings |
| **Claude Code** | Copy [`skills/notebooklm-chat-sync`](skills/notebooklm-chat-sync) to `~/.claude/skills/notebooklm-chat-sync/` |
| **ChatGPT desktop (Work, local)** | Skills → Create → Upload, then run in local mode |
| **Codex · Cursor · Gemini CLI** | `npx skills add ohpargsohp/notebooklm-chat-sync` and pick your agent |

Manual tool setup (if you prefer installing yourself):
- `nlm`: `uv tool install --python 3.12 notebooklm-mcp-cli`, then `nlm login` *(Windows + Claude Desktop: run this in a normal PowerShell window so every agent can use `nlm`)*
- `openpyxl`: `python -m pip install --user openpyxl`

**Updating:** reinstall the skill the same way, then tell your agent *"Check that the sync scripts are up to date"*. Your ledger and settings are kept. Full guide: [`INSTALL.md`](skills/notebooklm-chat-sync/INSTALL.md).

</details>

## Highlights

| Feature | Why it matters |
| :--- | :--- |
| **Four AI sources, one knowledge base** | Syncs Claude, ChatGPT, Gemini (including Canvas) and local Antigravity chats (including multi-PC backup via a Private Git Repo) into shared or separate topic notebooks, with English or Traditional Chinese labels. |
| **Incremental &amp; resumable** | Tracks every chat ID in a local ledger. Skips unchanged chats, checkpoints in IndexedDB, handles rate limits, and rebuilds the ledger from NotebookLM if lost. |
| **Clean &amp; deduplicated** | Strips hidden web-UI markup and invisible citations, blocks dirty uploads with a built-in linter, and catches cross-AI duplicates. |
| **You decide before upload** | AI proposes topics in `review.xlsx`; edit any category or mark `SKIP` (remembered so skipped chats aren't re-fetched). |
| **Safe by default** | Self-tests every site before fetching so site changes fail loudly. Canary-checks 3 chats first, verifies counts, and deletes old copies only after your explicit `--yes`. |

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
  <img src="assets/architecture.svg" width="960" alt="Architecture diagram showing browser fetch under your own sign-in (Claude, ChatGPT, Gemini) or local Antigravity transcripts via Private Git Repo, local conversion/lint/ledger planning, review.xlsx confirmation, and verified upload to Google NotebookLM through nlm.">
</picture>

1. **Fetch** — A self-testing browser script reads only new and changed web chats under your own sign-in (Claude / ChatGPT also support official export zips; Antigravity reads local transcripts directly and optionally merges multiple PCs via a Private Git Repo).
2. **Clean, plan &amp; review** — `claude_sync.py` normalizes format, strips web/system markup, diffs against the ledger, and builds `review.xlsx` for your approval.
3. **Upload &amp; replace** — Uploads 3 chats first as a canary, then the rest; verifies source counts and deletes old copies only after you confirm the exact list.

Adapts automatically to **Claude Desktop** ([`platform-claude.md`](skills/notebooklm-chat-sync/references/platform-claude.md)) and **local agents** ([`platform-local.md`](skills/notebooklm-chat-sync/references/platform-local.md)).

## Antigravity and multi-PC sync

<img src="assets/demo-antigravity.gif" width="860" alt="Three-second Antigravity multi-PC demo: PC A and PC B read local brain/ transcripts with no browser, push conflict-free chats/<uuid>.md (Mode A) and shared state/ ledger + sanitized policy via state-pull / state-push (Mode B) through your Private Git Repo, and sync cleanly to the same Google NotebookLM">

Google Antigravity works as **both a sync agent and a 4th conversation source**, with a different pipeline from browser-based AIs:

- **Direct local transcripts (no browser needed):** `antigravity_sync.py` reads `~/.gemini/antigravity/conversation_summaries.db` (read-only) and `brain/<uuid>/.../transcript.jsonl` (+ `transcript_full.jsonl` for truncated turns). It automatically excludes subagents, thinking/tool logs, and `<USER_REQUEST>` / `<ADDITIONAL_METADATA>` / `<USER_SETTINGS_CHANGE>` system wrapper tags, keeping only clean prompts, visible replies, and attachment filenames.
- **When running as your agent on Windows:** Antigravity closes detached processes started by its terminal when a command ends, so web fetching uses `sync-chrome --hold` and NotebookLM uploads run in the foreground.
- **Two multi-PC modes via your own Private Git Repo** (one `chats/<uuid>.md` file per chat = zero merge conflicts):

| Multi-PC mode | Best for | What each computer runs | Ledger &amp; safety |
| :--- | :--- | :--- | :--- |
| **Mode A · Backup-only secondary PC** | Work / travel PC backs up Antigravity chats; primary PC uploads everything | Secondary PC: `antigravity_sync.py export <repo> --git-push` (no ledger, no `nlm`) · Primary PC: `import --git-pull` + normal sync | Single ledger on primary PC; zero divergence risk |
| **Mode B · Any-PC direct sync** | Two separate Antigravity PCs syncing to the **same** NotebookLM directly | Any PC: `claude_sync.py state-pull` (1 s) → normal sync → `claude_sync.py state-push` (take turns, never concurrently) | Shared `state/uploaded_ledger.json` + sanitized `state/policy.json` (each PC keeps its own paths/port in `local_config.json`), auto-backup + divergence/clobber guards |

```bash
# Mode A — Secondary PC backup only (no ledger, no nlm needed):
python antigravity_sync.py export D:/Data/Antigravity-Backup --git-push

# Mode B — Direct NotebookLM sync on any PC (seed once on primary PC with state-push):
python claude_sync.py state-pull D:/Data/Antigravity-Backup   # 1 s on a new PC (skips 40-min rebuild-ledger)
python antigravity_sync.py import D:/Data/Antigravity-Backup --git-pull
# ... run normal lint -> plan -> review.xlsx -> assign -> upload -> delete-pending ...
python claude_sync.py state-push                              # stops automatically if remote diverged
```

Once linked, `doctor` detects `shared_state_repo` automatically and reminds the agent to `state-pull` before and `state-push` after every sync. Full details: [`sources.md`](skills/notebooklm-chat-sync/references/sources.md).

## Supported environments

Requires a **desktop agent that runs commands on your computer** (web chat and cloud-only agents cannot run `nlm`).

✅ **End-to-end verified** on a real account · 🟡 **Partially tested** · ⚪ **Compatible by design (untested)**

| Agent | Claude | ChatGPT | Gemini | Antigravity | Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Claude Desktop** (Windows) | ✅ | ✅ | ✅ | ⚪ | Install `nlm` from a normal PowerShell window (MSIX app) |
| **Google Antigravity** (Windows) | ✅ | ✅ | ✅ | ✅ | In regular use; manages sync-only Chrome (`--hold`), reads local Antigravity transcripts (+ Private Git Repo), uploads in foreground |
| **Other local Agent Skills tools** | ⚪ | ⚪ | ⚪ | ⚪ | Claude Code · ChatGPT Work (local) · Codex CLI · Cursor · Gemini CLI |

Real-account use so far is on **Windows**; automated tests run on **Windows, macOS and Linux** on every change. Full log: [`testing.md`](skills/notebooklm-chat-sync/references/testing.md).

## Privacy and safety

**No sync server** and no telemetry. All scripts are readable plain text. Here is every place your data travels:

| Step | What leaves your computer | Destination |
| :--- | :--- | :--- |
| Fetch | Requests for your own web chats (Antigravity: local disk or your Private Git Repo) | The chat site itself (or stays local / your private repo) |
| Export → disk | **Claude Desktop:** whole export in chunks · **Local agents:** nothing | Claude's cloud workspace · stays local |
| Classification | Chat title and your first message (first 2 turns if unclear) | Your agent's AI provider |
| Canary check | Text of 3 uploaded chats; titles in review sheet / reports | Your agent's AI provider |
| Upload | Full text of each approved chat | Your Google NotebookLM |
| Multi-PC backup &amp; state *(optional)* | Clean Antigravity Markdown (`chats/`), plus ledger &amp; sanitized policy (`state/` in Mode B) | Your own **Private** Git Repo (never public) |
| Ledger &amp; settings | Nothing (single-PC) · `local_config.json` never leaves your PC | Your computer |

Mark sensitive chats `SKIP` in `review.xlsx` (or run fetching via a local agent to keep raw exports off Claude's cloud). To report a vulnerability or verify release provenance and SBOM, see [`SECURITY.md`](SECURITY.md).

## Limitations

- Syncs text and the currently shown branch only; images and attachments keep file names.
- Uses each site's internal web API; site changes are caught by the self-test before upload. [Report issues](https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose) with the privacy-safe report (no titles, text or IDs).
- NotebookLM caps accounts at ~100 notebooks; the skill warns and stops creating new ones at 95.
- Do not run NotebookLM uploads from two computers concurrently; use Mode A (backup-only secondary PCs) or Mode B (`state-pull` / `state-push` through your Private Git Repo, taking turns). Without a shared repo, copy `<root>` or run `rebuild-ledger` when switching machines.
- **Terms of service:** Fetching reads your own signed-in chats through each site's web interface, and uploads use the unofficial `nlm` CLI. Check each provider's terms of service and use this only on your own accounts.

## Docs &amp; development

[`SKILL.md`](skills/notebooklm-chat-sync/SKILL.md) · [`INSTALL.md`](skills/notebooklm-chat-sync/INSTALL.md) · [`sources.md`](skills/notebooklm-chat-sync/references/sources.md) · [`classification.md`](skills/notebooklm-chat-sync/references/classification.md) · [`quality-checks.md`](skills/notebooklm-chat-sync/references/quality-checks.md) · [`testing.md`](skills/notebooklm-chat-sync/references/testing.md) · [`adding-a-source.md`](skills/notebooklm-chat-sync/references/adding-a-source.md)

<details>
<summary><b>Repository layout, tests &amp; assets</b></summary>

```text
skills/notebooklm-chat-sync/
├── SKILL.md, INSTALL.md          agent workflow and install guide (+ -TW versions)
├── references/                   platform guides, source notes, checks, test status
└── scripts/                      claude_sync.py, chatgpt/gemini/antigravity converters, *_snippet.js, xlsx builder
assets/                           bilingual EN/zh-TW demos (GIF/MP4), light/dark architecture SVGs & social preview (generators in assets/src/)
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
- Not affiliated with or endorsed by Anthropic, OpenAI or Google. Claude, ChatGPT, Gemini, Antigravity and NotebookLM are trademarks of their respective owners.

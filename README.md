# NotebookLM Chat Sync

[![Release: v3.4.2](https://img.shields.io/badge/Release-v3.4.2-2ea44f.svg)](https://github.com/ohpargsohp/notebooklm-chat-sync/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![Claude Plugin](https://img.shields.io/badge/Claude-Plugin%20%2F%20Skill-D97757.svg)](.claude-plugin/plugin.json)

> **Turn your scattered Claude, ChatGPT, and Gemini chat histories into a unified, searchable Google NotebookLM knowledge base — incrementally, safely, and automatically.**

An open-source incremental sync pipeline and Claude Plugin / Skill that archives conversations from **Claude**, **ChatGPT**, and **Gemini** into **Google NotebookLM** with pre-flight browser self-tests, GenUI/markup linting, cross-source deduplication, crash-resilient IndexedDB persistence, AI-assisted semantic classification, spreadsheet review, and safe source replacement.

> 🌐 Skill Runbooks: **[English (`SKILL.md`)](skills/notebooklm-chat-sync/SKILL.md)** | **[繁體中文 (`SKILL.zh-TW.md`)](skills/notebooklm-chat-sync/SKILL.zh-TW.md)**

---

## What's New in v3.4.2

- **Fix Inline-Code False Positives in `lint` (`claude_sync.py`)**:
  - `lint_scan()` now ignores single-backtick inline code (e.g., `` `<box>` ``) in addition to fenced ```` ``` ```` code blocks, preventing conversations that *discuss* markup tags from falsely tripping the 2% lint threshold (especially in small incremental sync batches), while preserving full detection of real leftover markup.

### Highlights from v3.4.1

- **Safe Cross-Source Duplicate Cleanup (`remove-dupes`)**:
  - New `python claude_sync.py remove-dupes <ids.txt> [--yes]` command removes confirmed cross-platform duplicate sources from NotebookLM **one by one** (dry run by default; requires explicit `--yes`).
  - Records an audit entry in ledger `history` and marks deleted duplicates as `removed_dupe` so subsequent syncs skip them automatically — while still surfacing them as `CHANGED` if the conversation is later updated.
- **True vs. Diverged Duplicate Guidance**:
  - Updated `SKILL.md` / `SKILL.zh-TW.md` to distinguish true duplicates (≤ 500 chars diff, such as attachment names/formatting) from diverged copies (> 500 extra chars where chatting continued on another platform, kept by default).

### Highlights from v3.4.0

- **Shared Web-UI Markup Cleanup & Pre-Upload Linter (`claude_sync.py` 2.6)**:
  - Strips ChatGPT/Gemini GenUI tags (`<box>`, `<Cite/>`, `{#each}`, `<table-row>`, `<CodeBlock>`) and invisible private-use citation glyphs (`U+E200..U+E206`) while leaving fenced ```` ``` ```` code blocks untouched.
  - New `lint` subcommand automatically scans converted exports outside code fences before `upload` starts and halts if > 2% of conversations still contain leftover markup.
- **Cross-Platform Duplicate Detection (`dupes`)**:
  - Compares normalized opening body text across exports from multiple AI platforms (e.g., catching ChatGPT histories previously imported into Gemini) and outputs `<export>.dupes.json` before upload.
- **Canary Uploads & Converter Upgrades (`--limit 3`, `--reupload`)**:
  - Upload 3 sources first, verify formatting in NotebookLM, then run the full background batch; use `--reupload id1,id2,...` to safely refresh already-synced sources after converter upgrades.
- **Long-Run ChatGPT Hardening (`chatgpt_snippet.js` 1.2)**:
  - Built-in HTTP 429 cooldown & retry loop (auto-sleeps on consecutive rate limits, retries blocked chats, supports graceful stop via `window.__gpt.stop = true`).
  - On-the-fly payload slimming before writing to IndexedDB `gptSync2` (tested: 223 chats shrunk from **138 MB → 8.8 MB** with byte-identical converted Markdown).
  - Per-batch pack tracking (`_packed` + `__gptMarkPacked(tag)`) so multi-batch transfers never duplicate or require pasting IDs manually.
- **Short Chunk Padding (`collect_chunks.py` 1.2 + all 3 snippets)**:
  - Pads short final chunks with `#PAD###…` so tool harnesses always persist them to disk, then strips `#PAD` cleanly during reassembly.

---

## Why This Exists

- **Official exports and manual copy-paste don't scale**: Google Takeout splits Gemini chats into disconnected prompts rather than full conversations, and manually copying hundreds of multi-turn chats (plus Canvas documents) is slow and error-prone.
- **One-off exporters ignore updates and UI noise**: Most export scripts dump raw JSON once without tracking incremental updates, cleaning hidden GenUI/citation markup, or safely replacing superseded sources in NotebookLM.
- **Unofficial web endpoints fail silently**: When platforms change internal RPCs or payload shapes, naive scrapers often "succeed" with empty results instead of raising errors.

**`notebooklm-chat-sync`** addresses all three with a hardened five-stage relay architecture.

---

## Key Features

- **Multi-Platform Unified Schema**
  - Supports **Claude (`claude.ai`)**, **ChatGPT (`chatgpt.com`)**, and **Gemini (`gemini.google.com`)**, with a documented extension checklist for onboarding additional AI platforms.
  - Normalizes all sources into `{id, name, updated_at, msgs, text}` with platform prefixes (`gem-`, `gpt-`, UUID) to guarantee collision-free IDs.
  - Strips Gemini Canvas HTML to clean plain text (keeping only the latest revision) and runs shared `clean_markup()` across ChatGPT and Gemini replies while preserving code blocks.
- **Pre-Flight Self-Tests, Linting & Circuit Breakers**
  - Every browser extractor centralizes fragile endpoint IDs and payload indices in a top-level `CFG` block for easy maintenance.
  - Runs automated pre-flight checks before fetching (auth tokens, list response, ID format, timestamp sanity, and live sample read; supports `SELFTEST_ONLY = true`).
  - Halts automatically on silent anomalies: sharp drops in conversation count, shifted active-reply pointers (`chosen`), missing Canvas payloads, > 20% read failure rates, or > 2% pre-upload markup lint failures.
- **Crash-Resilient Extraction & Safe Transfer**
  - Persists each fetched conversation immediately to browser `IndexedDB` (with on-the-fly slimming and automatic 429 cooldown/retry for ChatGPT).
  - Supports `gzip + Base64` chunked transfer with per-batch `tag` isolation, `#PAD` short-chunk padding, integrity verification (chunk count, byte length, decompression, SHA256), and atomic writes (`os.replace`).
- **Human-in-the-Loop Classification & Cross-Source Dedup**
  - Detects cross-platform duplicates via `dupes` before classification.
  - Uses semantic review of each chat's title and opening prompt instead of brittle keyword rules, and generates an Excel workbook (`build_review_xlsx.py`) with a summary tab and dropdown overrides for user approval.
- **Ledger Tracking & Disaster Recovery**
  - Tracks every uploaded conversation in a local ledger (`uploaded_ledger.json`) so subsequent runs only process `NEW` and `CHANGED` chats.
  - **Safe replacement**: Uploads the new version first, verifies the source count, and queues the old source for deletion only after explicit confirmation (NotebookLM has no trash bin).
  - **Self-healing ledger (`rebuild-ledger`)**: Preserves update-date and source-URL anchors at the top of every uploaded document, allowing full ledger reconstruction directly from NotebookLM if local state is ever lost.

---

## Architecture

```mermaid
flowchart LR
    S1["Stage 1: Browser Extract\nSelf-Test + Slimming + IndexedDB"] --> S2["Stage 2: Transfer\nDownload / Tagged #PAD Chunks"]
    S2 --> S3["Stage 3: Normalize & Lint\nUnified JSON + clean_markup + dupes"]
    S3 --> S4["Stage 4: Classify & Review\nAI + Excel Approval"]
    S4 --> S5["Stage 5: Canary & Upload\n--limit 3 -> Batch + Ledger"]
```

| Stage | Environment | Scripts | Responsibility |
| :--- | :--- | :--- | :--- |
| **1. Extract** | Logged-in Browser | `gemini_snippet.js`, `export_snippet.js`, `chatgpt_snippet.js` | Pre-flight self-tests, fetch `NEW` + `CHANGED`, 429 cooldown, IndexedDB persistence |
| **2. Transfer** | Browser → Local Disk | `collect_chunks.py` | Reassemble tagged gzip+Base64 chunks (strip `#PAD`), verify integrity, atomic write |
| **3. Normalize** | Local Machine | `gemini_sync.py`, `chatgpt_sync.py`, `claude_sync.py` | Translate payloads, run `clean_markup()`, verify with `lint` & `dupes` |
| **4. Classify** | AI Agent + User | `build_review_xlsx.py`, `claude_sync.py assign` | Build review spreadsheet with dropdowns; validate and lock notebook assignments |
| **5. Upload** | Local Machine | `claude_sync.py` + `nlm` | Canary `--limit 3`, background upload, count check, `--reupload`, safe old-source cleanup |

---

## Repository Structure

```text
notebooklm-chat-sync/
├── .claude-plugin/
│   └── plugin.json                        # Claude Plugin manifest (v3.4.2)
├── skills/
│   └── notebooklm-chat-sync/
│       ├── SKILL.md                       # Complete Agent runbook, safety rules & recovery SOP (English)
│       ├── SKILL.zh-TW.md                 # Complete Agent runbook (Traditional Chinese)
│       └── scripts/
│           ├── claude_sync.py             # Core CLI v2.6 (doctor, init, rebuild-ledger, lint, dupes, remove-dupes, plan, assign, upload, pending, delete-pending)
│           ├── gemini_snippet.js          # Gemini extractor v2.3 (CFG, 11-point self-test, Canvas/chosen checks, IndexedDB, #PAD)
│           ├── gemini_sync.py             # Gemini -> standard JSON converter v1.1 (Canvas dedup, shared clean_markup)
│           ├── export_snippet.js          # Claude extractor v2.1 (CFG, 7-point self-test, IndexedDB, #PAD)
│           ├── chatgpt_snippet.js         # ChatGPT extractor v1.2 (CFG, 6-point self-test, 429 cooldown, slimming, pack tracking, #PAD)
│           ├── chatgpt_sync.py            # ChatGPT -> standard JSON converter v1.2 (shared clean_markup)
│           ├── collect_chunks.py          # Tagged chunk reassembler v1.2 (#PAD stripping, atomic write)
│           └── build_review_xlsx.py       # Excel classification review sheet builder v1.0
├── .gitignore
├── LICENSE
└── README.md
```

---

## Prerequisites

1. **Python 3.10+** (**Python 3.12** recommended)
2. **NotebookLM CLI (`nlm`)** via [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli):
   ```bash
   # Install uv if needed, then install notebooklm-mcp-cli with Python 3.12
   uv tool install --python 3.12 notebooklm-mcp-cli

   # Authenticate with your Google account in the browser
   nlm login
   nlm login --check
   ```
3. **openpyxl** (for generating Excel review sheets):
   ```bash
   pip install openpyxl
   ```
4. **Runtime**: A desktop AI agent with local shell/file access and browser automation (e.g., Claude Desktop with local device tools), or manual local execution of the scripts below.

---

## Quick Start

### Option 1: Use as a Claude Plugin / Skill (Recommended)

1. Clone this repository and install `.claude-plugin/` or copy `skills/notebooklm-chat-sync/` into your Claude plugins/skills directory.
2. Open a session with local machine + browser access enabled and prompt:
   > "Sync my Gemini (or Claude / ChatGPT) conversations to NotebookLM."
3. The agent follows [`skills/notebooklm-chat-sync/SKILL.md`](skills/notebooklm-chat-sync/SKILL.md) to verify your environment, extract incremental updates, lint & deduplicate, build a classification review sheet for your approval, canary-test 3 uploads, and upload the rest in the background.

### Option 2: Run the CLI Pipeline Directly

Copy `skills/notebooklm-chat-sync/scripts/` into your sync directory (default: first non-system drive `X:\Data\Claude\sync\` on Windows or `~/Data/Claude/sync/` on macOS/Linux; override with `CLAUDE_SYNC_ROOT` or `--root`):

```bash
# 1. Check Python, nlm auth, notebook count, and ledger status
python claude_sync.py doctor

# 2. Initialize a new ledger (or rebuild from existing synced NotebookLM notebooks)
python claude_sync.py init
# python claude_sync.py rebuild-ledger

# 3. Export known chat IDs & snapshot timestamps for incremental extraction
python gemini_sync.py known

# 4. Paste KNOWN into gemini_snippet.js (or chatgpt_snippet.js / export_snippet.js) and run in tab
#    (Tip: set SELFTEST_ONLY = true first to verify endpoints without fetching)

# 5. Convert extracted JSON to the unified schema, inspect stats, lint, and check cross-source dupes
python gemini_sync.py import raw_gemini.json
python gemini_sync.py stats standard_gemini.json
python claude_sync.py lint standard_gemini.json
python claude_sync.py dupes standard_gemini.json standard_chatgpt.json

# 6. Plan incremental changes (NEW / CHANGED / UNCHANGED)
python claude_sync.py plan standard_gemini.json

# 7. Assign target notebooks after reviewing classification.json
python claude_sync.py assign standard_gemini.assign.json classification.json
# Pass --create to create missing notebooks (auto-stops near the 95-notebook threshold)

# 8. Canary-upload 3 sources first, verify in NotebookLM, then run the full batch
python claude_sync.py upload standard_gemini.json standard_gemini.assign.json --limit 3
python claude_sync.py upload standard_gemini.json standard_gemini.assign.json
# Use --reupload id1,id2,... to refresh already-uploaded sources after converter upgrades

# 9. Review and safely delete superseded old sources or confirmed cross-source duplicates
python claude_sync.py pending
python claude_sync.py delete-pending
python claude_sync.py remove-dupes dupe_ids.txt        # dry run first
python claude_sync.py remove-dupes dupe_ids.txt --yes  # delete one-by-one and mark removed_dupe
```

---

## Caveats & Safety Notes

- **Unofficial Web Endpoints**: The browser scripts call internal web endpoints already used by each web app rather than public APIs, so platform updates may break them. Always run `SELFTEST_ONLY = true` after major UI changes and update the `CFG` block following the recovery SOP in `SKILL.md`.
- **ChatGPT Browser Rate Limits**: For large initial backfills (≥ ~200 chats), prefer ChatGPT's official **Settings → Data Controls → Export Data** zip; browser extraction hits HTTP 429 after ~80–90 chats (~48 chats per 40-minute cooldown cycle thereafter).
- **NotebookLM Notebook Limit**: NotebookLM enforces a cap of roughly **100 notebooks**. `claude_sync.py` warns and pauses new notebook creation at 95 notebooks.
- **No Trash Bin in NotebookLM**: Deletion is permanent. By design, this pipeline uploads and verifies new versions first, and deletes superseded sources one by one only after explicit user approval.
- **Single-Machine Ledger**: Because `uploaded_ledger.json` lives locally, avoid running concurrent syncs from multiple machines. When migrating machines, copy the sync folder or run `rebuild-ledger`.
- **Privacy & Compliance**: All extraction and conversion happen locally inside your own logged-in browser and machine — no third-party relay servers are involved. Please review and comply with each platform's Terms of Service.

---

## Credits & Author

- **Author**: Gregory
- Built on top of [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) for NotebookLM CLI automation.

## License

Released under the [MIT License](LICENSE).

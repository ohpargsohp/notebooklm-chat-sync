# NotebookLM Chat Sync

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![Claude Plugin](https://img.shields.io/badge/Claude-Plugin%20%2F%20Skill-D97757.svg)](.claude-plugin/plugin.json)

> **Turn your scattered Claude, ChatGPT, and Gemini chat histories into a unified, searchable Google NotebookLM knowledge base — incrementally, safely, and automatically.**

An open-source incremental sync pipeline and Claude Plugin / Skill that archives conversations from **Claude**, **ChatGPT**, and **Gemini** into **Google NotebookLM** with pre-flight browser self-tests, crash-resilient IndexedDB persistence, AI-assisted semantic classification, spreadsheet review, and safe source replacement.

> 🌐 Skill Runbooks: **[English (`SKILL.md`)](skills/notebooklm-chat-sync/SKILL.md)** | **[繁體中文 (`SKILL.zh-TW.md`)](skills/notebooklm-chat-sync/SKILL.zh-TW.md)**

---

## Visual Preview

### 1. Human-in-the-Loop Classification Review (`build_review_xlsx.py`)
AI classifies each `NEW` chat semantically by reading its title and opening prompt, then generates a spreadsheet with dropdown overrides so you confirm every destination before upload:

![Classification Review Spreadsheet Demo](docs/images/review-spreadsheet-demo.png)

### 2. Synced Multi-AI NotebookLM Workspace & Disaster-Recovery Anchors
Every source is verified before and after upload, tagged by platform, and stamped with update/URL anchors so `rebuild-ledger` can reconstruct your entire ledger directly from NotebookLM if local files are ever lost:

![Synced NotebookLM Knowledge Base Demo](docs/images/notebooklm-workspace-demo.png)

---

## Why This Exists

- **Official exports and manual copy-paste don't scale**: Google Takeout splits Gemini chats into disconnected prompts rather than full conversations, and manually copying hundreds of multi-turn chats (plus Canvas documents) is slow and error-prone.
- **One-off exporters ignore updates**: Most export scripts dump everything once without tracking what has already been uploaded, what was updated later, or how to safely replace superseded sources in NotebookLM.
- **Unofficial web endpoints fail silently**: When platforms change internal RPCs or payload shapes, naive scrapers often "succeed" with empty results instead of raising errors.

**`notebooklm-chat-sync`** addresses all three with a five-stage relay architecture.

---

## Key Features

- **Multi-Platform Unified Schema**
  - Supports **Claude (`claude.ai`)**, **ChatGPT (`chatgpt.com`)**, and **Gemini (`gemini.google.com`)**, with a documented extension checklist for adding more AI platforms.
  - Normalizes all sources into `{id, name, updated_at, msgs, text}` with platform prefixes (`gem-`, `gpt-`, UUID) to guarantee collision-free IDs.
  - Converts Gemini Canvas HTML into clean plain text and keeps only the latest revision when a Canvas document was edited multiple times.
- **Pre-Flight Self-Tests & Circuit Breakers**
  - Every browser extractor centralizes fragile endpoint IDs and payload indices in a top-level `CFG` block for easy maintenance.
  - Runs automated pre-flight checks before fetching (auth tokens, list response, ID format, timestamp sanity, and live sample read; supports `SELFTEST_ONLY = true` for dry diagnostics).
  - Halts automatically on silent anomalies: sharp drops in conversation count, shifted active-reply pointers (`chosen`), missing Canvas payloads, or failure rates above 20%.
- **Crash-Resilient Extraction & Safe Transfer**
  - Persists each fetched conversation immediately to browser `IndexedDB`; if a tab freezes or reloads, rerunning resumes cleanly without re-fetching completed chats.
  - Supports `gzip + Base64` chunked transfer with per-batch `tag` isolation, integrity verification (chunk count, byte length, decompression, SHA256), and atomic writes (`os.replace`) for restricted in-app browsers where downloads and clipboard APIs are blocked.
- **Human-in-the-Loop Classification**
  - Uses semantic review of each chat's title and opening prompt instead of brittle keyword rules.
  - Generates an Excel workbook (`build_review_xlsx.py`) with a summary tab and dropdown selectors so you can review and adjust notebook assignments before anything is uploaded.
- **Ledger Tracking & Disaster Recovery**
  - Tracks every uploaded conversation in a local ledger (`uploaded_ledger.json`) so subsequent runs only process `NEW` and `CHANGED` chats.
  - **Safe replacement**: Uploads the new version first, verifies the source count, and queues the old source for deletion only after explicit confirmation (NotebookLM has no trash bin).
  - **Self-healing ledger (`rebuild-ledger`)**: Preserves update-date and source-URL anchors at the top of every uploaded document, allowing full ledger reconstruction directly from NotebookLM if local state is ever lost.

---

## Architecture

```mermaid
flowchart LR
    S1["Stage 1: Browser Extract\nSelf-Test + IndexedDB"] --> S2["Stage 2: Transfer\nDownload / Tagged Chunks"]
    S2 --> S3["Stage 3: Normalize\nUnified JSON + Anchors"]
    S3 --> S4["Stage 4: Classify & Review\nAI + Excel Approval"]
    S4 --> S5["Stage 5: Upload & Ledger\nnlm CLI + Safe Replace"]
```

| Stage | Environment | Scripts | Responsibility |
| :--- | :--- | :--- | :--- |
| **1. Extract** | Logged-in Browser | `gemini_snippet.js`, `export_snippet.js`, `chatgpt_snippet.js` | Run pre-flight self-tests, fetch `NEW` + `CHANGED` chats, persist to IndexedDB |
| **2. Transfer** | Browser → Local Disk | `collect_chunks.py` | Reassemble tagged gzip+Base64 chunks, verify integrity, write atomically |
| **3. Normalize** | Local Machine | `gemini_sync.py`, `chatgpt_sync.py` | Translate platform payloads & Canvas HTML into the unified JSON schema |
| **4. Classify** | AI Agent + User | `build_review_xlsx.py`, `claude_sync.py assign` | Build review spreadsheet with dropdowns; validate and lock notebook assignments |
| **5. Upload** | Local Machine | `claude_sync.py` + `nlm` | Upload in background, verify source counts, record ledger, safely delete old versions |

---

## Repository Structure

```text
notebooklm-chat-sync/
├── .claude-plugin/
│   └── plugin.json                        # Claude Plugin manifest
├── docs/
│   └── images/
│       ├── review-spreadsheet-demo.png    # Classification review workbook preview
│       └── notebooklm-workspace-demo.png  # Synced knowledge base & anchor preview
├── skills/
│   └── notebooklm-chat-sync/
│       ├── SKILL.md                       # Complete Agent runbook, safety rules & recovery SOP (English)
│       ├── SKILL.zh-TW.md                 # Complete Agent runbook (Traditional Chinese)
│       └── scripts/
│           ├── claude_sync.py             # Core CLI (doctor, init, rebuild-ledger, plan, assign, upload, pending, delete-pending)
│           ├── gemini_snippet.js          # Gemini extractor (v2.2: CFG, 9-point self-test, Canvas/chosen checks, IndexedDB)
│           ├── gemini_sync.py             # Gemini -> standard JSON converter
│           ├── export_snippet.js          # Claude extractor (v2.0: CFG, 7-point self-test, IndexedDB)
│           ├── chatgpt_snippet.js         # ChatGPT extractor (v1.1: CFG, 6-point self-test, IndexedDB)
│           ├── chatgpt_sync.py            # ChatGPT -> standard JSON converter
│           ├── collect_chunks.py          # Tagged chunk reassembler (v1.1)
│           └── build_review_xlsx.py       # Excel classification review sheet builder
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
3. The agent follows [`skills/notebooklm-chat-sync/SKILL.md`](skills/notebooklm-chat-sync/SKILL.md) to verify your environment, extract incremental updates, build a classification review sheet for your approval, and upload in the background.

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

# 4. Paste the output into KNOWN in gemini_snippet.js and run in a logged-in Gemini tab
#    (Tip: set SELFTEST_ONLY = true first to verify endpoints without fetching)

# 5. Convert extracted JSON to the unified schema and inspect stats
python gemini_sync.py import raw_gemini.json
python gemini_sync.py stats standard_gemini.json

# 6. Plan incremental changes (NEW / CHANGED / UNCHANGED)
python claude_sync.py plan standard_gemini.json

# 7. Assign target notebooks after reviewing classification.json
python claude_sync.py assign standard_gemini.assign.json classification.json
# Pass --create to create missing notebooks (auto-stops near the 95-notebook threshold)

# 8. Upload to NotebookLM with before/after source-count verification
python claude_sync.py upload standard_gemini.json standard_gemini.assign.json

# 9. Review and safely delete superseded old sources one by one
python claude_sync.py pending
python claude_sync.py delete-pending
```

---

## Caveats & Safety Notes

- **Unofficial Web Endpoints**: The browser scripts call internal web endpoints already used by each web app rather than public APIs, so platform updates may break them. Always run `SELFTEST_ONLY = true` after major UI changes and update the `CFG` block following the recovery SOP in `SKILL.md`.
- **NotebookLM Notebook Limit**: NotebookLM enforces a cap of roughly **100 notebooks**. `claude_sync.py` warns and pauses new notebook creation at 95 notebooks.
- **Permanent Deletion**: NotebookLM has no trash bin. By design, this pipeline uploads and verifies new versions first, and deletes superseded sources one by one only after explicit user approval.
- **Single-Machine Ledger**: Because `uploaded_ledger.json` lives locally, avoid running concurrent syncs from multiple machines. When migrating machines, copy the sync folder or run `rebuild-ledger`.
- **Privacy & Compliance**: All extraction and conversion happen locally inside your own logged-in browser and machine — no third-party relay servers are involved. Please review and comply with each platform's Terms of Service.

---

## Credits & Author

- **Author**: Gregory
- Built on top of [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) for NotebookLM CLI automation.

## License

Released under the [MIT License](LICENSE).

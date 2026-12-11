---
name: "notebooklm-chat-sync"
description: >-
  Incrementally sync Claude, ChatGPT, and Gemini (or other AI) conversations to
  Google NotebookLM: verify and bootstrap the environment, upload only new chats,
  safely replace updated ones, classify semantically for user confirmation before
  uploading, and run pre-flight browser self-tests. Use when the user asks to sync
  Claude, ChatGPT, or Gemini chats to NotebookLM.
---

# AI Chat → NotebookLM Incremental Sync (Universal v3.4)

> 🌐 Language versions: **English (this file)** | [繁體中文 (`SKILL.zh-TW.md`)](./SKILL.zh-TW.md)

Supports **Claude**, **ChatGPT**, and **Gemini**, and includes an extension checklist for onboarding additional AI platforms.
Makes no assumptions about a specific machine: always starts with an environment check, fixes what can be automated, and asks the user only for steps that require human interaction (login, OAuth, permissions).
Reply in the user's language in clear, plain prose, and tag technical claims as **Verified / Inferred / Assumed**.

All helper scripts live in this skill's `scripts/` directory (full inventory at the end). Copy them into `<root>/sync/` on the user's machine rather than retyping code manually.

---

## Core Rules (Non-Negotiable)

1. **Keep data off the system drive**: On Windows, default to `<first-non-system-drive>:\Data\Claude`; on single-drive Windows or macOS/Linux, use `~/Data/Claude`. Override via `CLAUDE_SYNC_ROOT` or `--root`. Put all temporary files in `<root>/scratch`.
2. **Deduplicate strictly by conversation ID, never by title** (*Verified*: two distinct chats with the same title collide when matched by title).
3. **Safe replacement for updated chats**: Upload the new version first → verify source count increased → mark the old version as `pending_delete`. If the new upload fails, never touch the old source.
4. **Deletions are permanent** (NotebookLM has no trash bin): Always ask for explicit confirmation before deleting any source or notebook.
5. **Skip empty conversations**.
6. **If the ledger is missing, never re-upload everything as new**: Run `rebuild-ledger` first to reconstruct the ledger from existing NotebookLM sources.
7. **Never bypass login, password, or file-save dialogs**: Let the user sign in directly. If a browser restriction blocks a transfer method, switch to an approved fallback (see **Transferring Data**).
8. **Ask before installing software**: List package names and official sources (`winget` / `brew` / `apt` / `pip` / `uv`) before installing.
9. **Confirm classifications before uploading**: Present proposed categories in a spreadsheet (`build_review_xlsx.py`) and proceed only after user confirmation.
10. **Ask on first run whether to mix or separate notebooks by AI platform**: Persist the user's preference in `<root>/sync/policy.json` (`notebook_layout`) and follow it thereafter (e.g., separate `Gemini｜<Category>` notebooks vs. shared notebooks).
11. **Fail closed on any assignment/overwrite mismatch**: Never save empty or partial assignment files; always use `claude_sync.py assign`, which aborts cleanly without writing on mismatch.
12. **Persist browser extraction incrementally to IndexedDB**: Never keep hundreds of fetched chats only in page memory (*Verified*: a tab freeze wiped 646 chats held in memory).
13. **Lint before upload, then canary-upload 3 chats before running full batch**: Web UI markup (GenUI tags like `<box>`, `<Cite/>`, `{#each}`, and invisible private-use citation glyphs `U+E200..U+E206`) leaks into replies if not stripped. `claude_sync.py` 2.6 runs `lint` automatically before `upload` and halts if > 2% of conversations contain leftover markup.
14. **Verify every lossy transform with before/after diff checks** (slimming, markup cleanup, truncation): Convert the same dataset with old and new logic and verify four invariants:
    - Unaffected conversations remain byte-identical; every modified conversation was actually flagged as containing markup.
    - Every plain-text line (without `<>{}`) from the old output still exists in the new output.
    - Fenced code block (```` ``` ````) count is unchanged and no opening fence gets glued to the end of the preceding line.
    - Non-empty turn count (`msgs`) is unchanged.
15. **Never improvise ad-hoc browser resume scripts**: Tune rate-limit pacing, cooldowns, and resume behavior strictly via the official script's `CFG` block so self-tests and structural checks are never bypassed.
16. **Scheduled reminder messages (`send_later`) must state facts only**: Record progress and next verification steps — never write "user approved" or "confirmed deletion" in a scheduled prompt. Explicit user consent in the live conversation is always required.

---

## Architecture: Five-Stage Relay (Shared Across All Sources)

Chat data lives inside a logged-in browser tab, the upload CLI (`nlm`) runs on the user's local machine, and the agent orchestrates the workflow. Because no single runtime touches both ends directly, the pipeline uses five stages:

| Stage | Where | Purpose | Scripts |
| :--- | :--- | :--- | :--- |
| **1. Extract** | Browser (in-app or Chrome) | Fetch only `NEW` + `CHANGED` via page internal APIs | `<source>_snippet.js` |
| **2. Transfer** | Browser → Agent → Local | Try in order: direct download → tagged chunked transfer | `collect_chunks.py` |
| **3. Normalize** | Local Machine | Convert platform payloads into unified JSON schema | `<source>_sync.py import` |
| **4. Classify & Review** | Agent + User | Semantic classification + Excel confirmation | `build_review_xlsx.py`, `claude_sync.py assign` |
| **5. Upload & Ledger** | Local Machine | Background upload, count verification, ledger recording | `claude_sync.py upload` |

### Unified Standard Schema (Required Output of Every Converter)

A JSON list where each entry has `{id, name, updated_at, msgs, text}`:

- `id`: Globally unique; non-Claude sources use a prefix (`gpt-` for ChatGPT, `gem-` for Gemini) so IDs never collide with Claude UUIDs.
- `name`: Source title prefixed with the platform tag (`【GPT】`, `【Gemini】`) for quick recognition in NotebookLM.
- `updated_at`: UTC ISO-8601 timestamp matching the browser script's comparison precision (integer milliseconds for Gemini) to avoid false `CHANGED` detections.
- `msgs`: Count of non-empty turns (`0` is skipped as empty).
- `text`: Starts with `# 【Source】Title`, followed **mandatorily** by the two anchor lines `- 最後更新：YYYY-MM-DD` and `- 連結：<original-chat-url>`. `rebuild-ledger` reads these two lines back from NotebookLM if the local ledger is ever lost.

### Checklist for Adding a New AI Platform (e.g., Perplexity)

1. Inspect network traffic on a logged-in tab to identify the internal "list conversations" and "read one conversation" endpoints, pagination tokens, user prompt field, and active rendered reply pointer.
2. Follow `gemini_snippet.js` to write `<source>_snippet.js`: fetch only `NEW` + `CHANGED`, store per-chat in IndexedDB, use 2 concurrent workers with HTTP 429 backoff, and expose `__<src>PackAll()` / `__<src>Chunk(i)`.
   - Centralize all endpoint IDs, request payloads, and field selectors inside a top-level `CFG` object.
   - Include a pre-flight self-test verifying login, list endpoint, ID regex, timestamps, and live sample read. Abort if list size drops drastically compared to the ledger. **Fail loudly rather than succeeding with empty data.**
   - Probe up to the first 5 chats and pass as soon as 1 complete Q&A turn is found (avoids false alarms when the latest chat is blank or image-only).
   - **Audit every fallback default**: any silent fallback (e.g., defaulting to `candidates[0]` when `chosen` is missing, or empty Canvas array) hides API drift. Verify pointers in self-test or cross-check against content markers and aggregate anomaly stats during full runs.
3. Follow `gemini_sync.py` to write `<source>_sync.py` implementing `import`, `known`, and `stats`.
4. Register the new URL regex & ID prefix in `claude_sync.py` (`rebuild()`, `assign` `look()`, and `SYNC_NB_RE`).
5. Run `claude_sync.py lint` on converted output to detect any new platform-specific UI markup, strip it in the converter, and add its pattern to `LINT_RE`.
6. Smoke-test with `upload --limit 3`, inspect rendered content in NotebookLM, and only then run a full sync.

---

## Step 0: Environment Check & Bootstrap (Run in Order Every Time)

| # | Dependency | How to Check | How to Fix |
| :--- | :--- | :--- | :--- |
| **a** | Local shell access | Check available local execution tool (`device_bash`, Desktop Commander, or local terminal); detect OS & shell | If unavailable → ask user to open the conversation in a desktop client connected to their machine |
| **b** | Python ≥ 3.10 | `python --version` (`py -3` on Windows; `python3` on macOS/Linux) | Ask first, then install via `winget install -e --id Python.Python.3.12` (Windows) / `brew install python@3.12` (macOS) / `sudo apt-get install -y python3` (Linux) |
| **c** | Sync scripts | Check `<root>/sync/claude_sync.py` & `<root>/claude-chats-all/uploaded_ledger.json` | If missing or older than `scripts/claude_sync.py`, back up old files and copy current `scripts/` into `<root>/sync/`. Keep `gemini_sync.py` and `chatgpt_sync.py` alongside `claude_sync.py` |
| **d** | Full diagnostics | `python claude_sync.py doctor` | Follow any `fix_*` guidance in the JSON output |
| **e** | `nlm` (`notebooklm-mcp-cli`) | `doctor.nlm` is `null` | Ask first: ensure `uv` is installed, then run `uv tool install --python 3.12 notebooklm-mcp-cli` (*Verified*: must pin `--python 3.12`) |
| **f** | NotebookLM auth | `doctor.nlm_auth_ok` | If `false`: run `nlm auth refresh` first, then `nlm login --check`. Only if still failing, launch `nlm login` so the user can sign in (cookies expire ~every 2–4 weeks) |
| **g** | Ledger | `doctor.root`, `doctor.ledger_entries` | If `root` is `null`: if `sync_notebooks` is non-empty, run `rebuild-ledger --root <root_proposed>` in background; otherwise run `init --root <root_proposed>` |
| **h** | Source site login | In browser tab verify: Claude `fetch('/api/organizations')`, ChatGPT `fetch('/api/auth/session')` has `accessToken`, Gemini `window.WIZ_global_data.SNlM0e` exists | Ask user to sign in directly in the browser tab. Without browser tools, fall back to the platform's official export |
| **i** | Notebook capacity | `doctor.notebooks` (`warn_notebook_cap` triggers at 95) | NotebookLM hits `RESOURCE_EXHAUSTED` around 100 notebooks. `assign --create` stops at 95; ask the user which notebooks to merge before creating more |
| **j** | Local folder write access | Verify `<root>` is authorized for writing | Request folder access while the user is present at the desktop |

### Platform Tips
- **Windows PowerShell**: Set `$env:PYTHONIOENCODING="utf-8"; [Console]::OutputEncoding=[Text.Encoding]::UTF8` before running Python to prevent CJK encoding errors. Note that PowerShell `>` writes UTF-16; prefer `| Out-File -Encoding utf8`.
- Write non-ASCII scripts/data to `.py` or `.json` files instead of passing Unicode inline on the command line.

---

## Transferring Data (Browser → Local Machine)

Try in this order:

1. **Direct Browser Download**: Works in standard Chrome extensions (`window.__clDownload()` / `window.__gptDownload()`). **Blocked in embedded in-app browsers** (*Verified*).
2. **Tagged Chunked Transfer (Verified reliable in embedded browsers)**:
   - Compress payload in-page via `gzip` → `Base64`, split into 240,000-character chunks (safely below ~262 KB per-tool-call output limits).
   - Call `JSON.stringify(await window.__xxxPackAll())` (`__gemPackAll` / `__clPackAll` / `__gptPackAll`) to obtain `b64` length, `chunks` count, and the batch `tag`.
   - Fetch chunks with `window.__xxxChunk(i)` (up to 10 in parallel).
   - Reassemble and validate with:
     ```bash
     python3 collect_chunks.py <expected_b64_len> <chunks> <out.json> <tag>
     ```
     Always pass `<tag>` so chunks from an earlier run in the same session can never mix into the current batch. Stops with non-zero exit if any chunk is missing, total length mismatches, or gzip/JSON decoding fails; writes atomically via `.tmp` + `os.replace`.
   - **Short last chunk padding (`#PAD`)**: Tool outputs under ~100K chars are printed inline instead of saved to `/tmp/claude-tool-results/`. All three snippets (`gemini_snippet.js` 2.3, `export_snippet.js` 2.1, `chatgpt_snippet.js` 1.2) pad short chunks with `#PAD###…` to 200K chars; `collect_chunks.py` 1.2 strips everything from `#` onward (Base64 never contains `#`).
   - **Batch pack tracking (`chatgpt_snippet.js` 1.2+)**: `__gptPackAll()` packs only unpacked chats by default; call `await window.__gptMarkPacked('<tag>')` only after reassembly and SHA256 verification succeed. Pass `{ all: true }` to repack everything.
   - Write to `<root>/exports/<source>/` and verify SHA256 hashes on both ends.
3. **Do NOT use the clipboard** (*Verified*: modern Clipboard API is denied, `execCommand('copy')` blocks simulated clicks and freezes the page on multi-MB payloads).
4. **Do NOT spin up a localhost receiver** or bypass browser security controls (Rule 7).

---

## Shared Pipeline (Once Raw Data Is in `<root>/exports/<source>/`)

1. **Normalize & Lint**: Run `python <source>_sync.py import <file>` (skip for Claude browser exports, which already output standard format), then `stats`, then **`python claude_sync.py lint <standard.json>`**.
   - `lint` scans outside ```` ``` ```` code fences and single-backtick inline code (e.g. `` `<box>` ``) for leftover GenUI tags, template syntax, and private-use citation marks — preventing false positives when a chat merely *discusses* those tags (especially impactful in small incremental batches). Flags any chat with ≥ 5 hits and exits non-zero if > 2% of conversations are flagged.
2. **Plan & Cross-Source Dedup**: Run `python claude_sync.py plan <standard.json>` to compute `NEW` / `CHANGED` / `UNCHANGED` and generate `.assign.json`.
   - When syncing ≥ 2 AI platforms, run **`python claude_sync.py dupes <current.json> <other.json> ...`** to detect cross-platform duplicates (compares first 600 normalized body characters, outputs `<file>.dupes.json`) and ask the user whether to keep both, skip duplicates, or remove the other copy.
   - **Distinguish true duplicates from diverged copies**: Matching opening text does not guarantee identical endings. Compare unique trailing text: differences ≤ 500 chars (e.g., attachment names or minor formatting) count as true duplicates; copies with > 500 extra chars (e.g., continued in the other AI) should be listed for the user and kept by default.
   - **Removing confirmed duplicates (`remove-dupes`)**: After explicit user approval, run `python claude_sync.py remove-dupes <ids.txt>` (defaults to dry run), then re-run with `--yes`. Sources are deleted one by one and marked `removed_dupe` in the ledger so future syncs skip them unless the chat is updated later (which triggers `CHANGED`).
   - **Stop and inspect if `NEW` or `CHANGED` spikes into dozens or hundreds**: Platforms occasionally batch-reset timestamps, or a batch of chats may have been imported from another AI platform.
3. **Classify**: Inspect each `NEW` chat's title and opening user message semantically (never rely on keyword rules) and write `classification.json` (`{chat_id: notebook_title}`).
   - Blank, trivial, exploratory custom-GPT ("what can you do?") chats, or unwanted chats → `"（建議不匯入）"`.
   - Unusual, vague, or test-like titles → inspect the first two turns before deciding.
   - Chats involving third-party privacy or sensitive personal content → suggest skip and pass `--hide <ids>` when generating the spreadsheet.
   - **Report notebook capacity up front**: State current notebook count vs. ~100 cap (and confirm per-notebook source limit for the user's plan before placing > 50 sources in one notebook).
   - `CHANGED` chats stay in their original notebooks automatically.
4. **User Confirmation**:
   ```bash
   python3 build_review_xlsx.py <standard.json> classification.json review.xlsx --existing nb_list.json --hide <ids>
   ```
   Present the workbook (Summary + Details tabs with dropdown overrides). Apply any user edits back to `classification.json`, and **re-read the spreadsheet once more right before running `assign`** in case the user edited it after replying.
5. **Assign Notebooks**:
   ```bash
   python claude_sync.py assign <assign.json> classification.json
   ```
   If target notebooks don't exist yet, the command lists them and exits without writing; ask the user before re-running with `--create`. Automatically halts if any entry mismatches or if notebook count would exceed 95.
6. **Upload (Canary First, Then Background)**:
   - **Canary run first**: Run `python claude_sync.py upload <standard.json> <assign.json> --limit 3`, inspect all 3 uploaded sources via `nlm source content <id> --json` (UTF-8, formatting, no leftover markup), and only then launch the full background batch (already-uploaded chats are skipped automatically).
   - `upload` runs `lint` automatically before starting (Rule 13); only pass `--skip-lint` if the user explicitly reviewed and accepted flagged chats.
   - **Re-uploading after converter improvements**: Use `upload ... --reupload id1,id2,...` to upload refreshed copies of already-synced chats; old sources are queued into `pending_delete` just like `CHANGED`.
   - Windows:
     ```powershell
     Start-Process python -ArgumentList '-u','<root>\sync\claude_sync.py','upload','<standard.json>','<assign.json>' `
       -WorkingDirectory '<root>\sync' `
       -RedirectStandardOutput '<root>\scratch\upload_YYYYMMDD.log' `
       -RedirectStandardError '<root>\scratch\upload_YYYYMMDD.log.err' `
       -WindowStyle Hidden -PassThru
     ```
   - macOS / Linux: `nohup python3 -u ... > log 2> log.err &` (*Inferred*).
   - ~15–18 seconds per source (*Verified*). Verifies notebook source counts before and after every upload; failed chats can simply be retried by re-running `upload`.
   - Spot-check one uploaded source with `nlm source content <id> --json` to confirm formatting and UTF-8 rendering.
7. **Delete Superseded Sources**:
   - Run `python claude_sync.py pending` → confirm with user → run `python claude_sync.py delete-pending`.
   - **Always delete one source ID at a time** (*Verified*: passing multiple IDs across different notebooks to `nlm source delete` fails the entire batch). `claude_sync.py` v2.4+ deletes one-by-one automatically.
8. **Verify & Report**:
   - Count `NEW` / `FAIL` from the log and retry failures.
   - **Check for failed upload remnants**: Timed-out or HTTP 503 uploads sometimes leave behind temporary sources ending in `.md` (e.g., `..._gem-c_3f.md`). List any `.md`-suffixed sources via `nlm source list <nb> --json`, confirm with the user, and delete one by one.
   - Reconcile per-notebook source counts against `nlm notebook list --json`.
   - Run a sample `nlm notebook query <id> "<question>"` to verify citations resolve to newly uploaded sources.

---

## Source-Specific Notes

### Claude (`claude.ai`)
- Run `python claude_sync.py known`, paste into `KNOWN` in `scripts/export_snippet.js`, and execute on a logged-in `claude.ai` tab. Organization ID is auto-detected.
- **v2.0**: Runs a 7-point self-test (check #6 projects list is warning-only), runs asynchronously with IndexedDB (`clSync`), and exposes `__clPackAll()` / `__clChunk(i)` / `__clDownload()`.
- Detects broken active-branch resolution (`current_leaf_message_uuid`); aborts if ≥ 2 chats fail branch reconstruction.
- Offline fallback: Claude **Settings → Privacy → Export Data**, then `python claude_sync.py import-official <zip>`.

### ChatGPT (`chatgpt.com`)
- ID prefix `gpt-`, source prefix `【GPT】`, URL `https://chatgpt.com/c/<uuid>`.
- **Large initial sync (≥ ~200 chats) or archived chats**: Prefer ChatGPT **Settings → Data Controls → Export Data**, then `python chatgpt_sync.py import <zip>`.
- **Browser rate limits** (*Verified* across 551 chats): First ~80–90 chats succeed before HTTP 429; after a 40-minute cooldown, ~48 chats succeed per round (~7 hours total for 551 chats). Great for small incremental runs; use official export for large backfills.
- **Incremental browser fetch (`chatgpt_snippet.js` v1.2)**:
  - 6-point pre-flight self-test (*Verified* on live account; check #5 project list is warning-only).
  - **Built-in 429 cooldown & retry**: After `STREAK` (5) consecutive rate-limited chats, sleeps `COOLDOWN_MS` (40 min) and retries failed chats, up to `MAX_COOLDOWNS` (8) rounds before pausing at `paused-429`. Set `window.__gpt.stop = true` to stop gracefully.
  - **On-the-fly slimming**: Strips unused raw metadata before writing to IndexedDB `gptSync2` (*Verified*: 223 chats reduced from 138 MB → 8.8 MB with byte-identical converted Markdown).
  - **Batch pack tracking**: `__gptPackAll()` packs only unpacked chats; call `__gptMarkPacked(tag)` after SHA256 verification.
- **Web UI markup cleanup (`claude_sync.clean_markup`, shared by ChatGPT & Gemini)**:
  - Strips GenUI layout tags (`<box>`, `<row>`, `<grid>`, `<card>`, `<Cite/>`, `<Entity/>`, `<AsyncImage/>`, `<CodeBlock>`, `<table-row>`, `{#each}`, `{@const}`) and private-use inline citation markers (`U+E200..U+E206`), converting tables to Markdown, `CodeBlock` to fenced code, `url` to `[name](url)`, and `ask_user_input` prompts to readable text, while leaving fenced code blocks untouched.

### Gemini (`gemini.google.com`)
- ID format `gem-c_<16-hex>`, source prefix `【Gemini】`, URL `https://gemini.google.com/app/<16-hex>`.
- **Internal RPCs** (*Verified*, centralized in `CFG` at top of `scripts/gemini_snippet.js`):
  - `MaZiqc`: List conversations (`[100, token, [1|0, null, 1]]`; `1` = pinned, `0` = regular, 100/page).
  - `hNvQHb`: Read conversation turns (`[id, 1000, token, 1, [0], [4], null, 1]`; up to 100 turns/page, paginate backward via token).
  - Turns arrive newest-first: `t[2][0][0]` = user text, `t[3][3]` = displayed reply ID, `t[4]` = timestamp, `c[30]` = Canvas documents.
- **Canvas & markup handling**: Strips Canvas HTML to clean plain text via regex (avoids TrustedTypes blocking `DOMParser`), retains only the final revision of multi-edit Canvas docs, and runs shared `claude_sync.clean_markup()` on Gemini replies (`gemini_sync.py` 1.1) before inserting Canvas bodies.
- Skips chats already linked to Gemini native notebooks (`gem` starting with `notebooks/`).

#### Gemini Pre-Flight Self-Test (`window.__gemSelfTest()`, v2.2)

| # | Check | Failure Meaning |
| :--- | :--- | :--- |
| **1** | Auth globals (`SNlM0e`, `cfb2h`, `FdrFJe`) present | Not logged in, or Google renamed WIZ globals |
| **2** | List RPC responds with ≥ 1 item on page 1 | List RPC ID changed or response wrapper changed |
| **3** | First 5 IDs match `^c_[0-9a-f]{16}$` | List ID index shifted |
| **4** | Titles are strings | List title index shifted |
| **5** | Timestamps fall between 2023-01-01 and now | Timestamp index or unit changed |
| **6–9** | Probe up to first 5 chats; ≥ 1 has valid turns, user text, reply text, and timestamps | Read RPC ID changed or turn field indices shifted |
| **10** | `t[3][3]` matches an entry in candidate replies | Active-reply pointer shifted (prevents silent fallback) |
| **11** | Replies with Canvas chip markers (`immersive_entry_chip`) yield non-empty `c[30]` | Canvas index shifted (prevents silent empty Canvas) |

Additional runtime circuit breakers: halts if total list count is `0`, drops below 50% of known ledger count, > 5% timestamps are `NaN`, > 20% reads fail, > 5% turns miss `t[3][3]`, or any Canvas-marked reply fails to extract Canvas content even after retry.

#### Recovery SOP When a Platform UI/API Changes
1. **Stop immediately** — do not pack or upload. Explain which self-test check failed.
2. **Rule out login expiration** if check #1 failed (refresh tab and re-run `SELFTEST_ONLY = true`).
3. **Capture network traffic** (`batchexecute` for Gemini, or JSON endpoints for Claude/ChatGPT) while refreshing the sidebar and opening one chat.
4. **Verify manually** with a single `fetch()` call in the tab.
5. **Re-map field indices/names** against what is visible on screen.
6. **Edit only the `CFG` block** at the top of `<source>_snippet.js`, bump the version, and record the verified date.
7. **Re-run self-test** until all checks pass, show 1–2 `sample` snippets to the user for visual verification, smoke-test 3 chats end-to-end, and update `SKILL.md`.

---

## Sample Category Taxonomy (Customize Per User)

Use directly for shared notebooks, or replace the prefix per platform (e.g., `Gemini｜Cloud & Infrastructure`) when keeping platforms separated:

| Notebook (Example) | Scope |
| :--- | :--- |
| `Claude｜Cloud & Infrastructure` | Kubernetes, containers, cloud architecture, CI/CD, observability |
| `Claude｜Systems & Middleware` | Linux, OS operations, server tuning, runtime troubleshooting |
| `Claude｜Automation & Dev Tools` | Python/Shell scripts, Git workflows, developer tooling |
| `Claude｜Security & Compliance` | InfoSec, IAM, audits, encryption, hardening |
| `Claude｜Networking` | DNS, routing, load balancing, firewalls, TCP/IP |
| `Claude｜AI & Prompt Engineering` | AI tools, agent workflows, prompt design, model evaluation |
| `Claude｜Career & Communication` | Presentations, resumes, team communication, project planning |
| `Claude｜Thinking & General Knowledge` | Mental models, reading notes, history, current affairs |
| `Claude｜Spreadsheets & Office` | Excel, BI dashboards, slides, charts, document formatting |
| `Claude｜Devices & Tech Support` | Windows/macOS, browsers, home Wi-Fi, mobile devices |
| `Claude｜Finance & Investing` | Market analysis, ETFs, financial statements, personal finance |
| `Claude｜Life, Travel & Hobbies` | Home life, gaming, media, travel planning, language learning |
| `Claude｜Personal & Health` | Health, wellness, family (isolated for easy bulk management/deletion) |

---

## Scripts Inventory

| Script | Version | Target Location | Purpose |
| :--- | :---: | :--- | :--- |
| `claude_sync.py` | 2.6 | `<root>/sync/` | Core engine (`doctor`, `init`, `rebuild-ledger`, `known`, `import-official`, **`lint`**, **`dupes`**, **`remove-dupes`**, `plan`, `assign`, `upload` with `--limit` / `--reupload` / auto-lint, `pending`, `delete-pending`) + shared `clean_markup()` |
| `export_snippet.js` | 2.1 | `<root>/sync/` | Claude browser extractor (`CFG`, 7-point self-test, IndexedDB, `#PAD` chunking) |
| `chatgpt_sync.py` | 1.2 | `<root>/sync/` | ChatGPT export/browser payload → standard format (shared GenUI & inline-mark cleanup) |
| `chatgpt_snippet.js` | 1.2 | `<root>/sync/` | ChatGPT browser extractor (`CFG`, 6-point self-test, 429 auto-cooldown, on-the-fly slimming, pack tracking, `#PAD` chunking) |
| `gemini_sync.py` | 1.1 | `<root>/sync/` | Gemini browser payload → standard format (Canvas dedup, HTML stripping, shared `clean_markup()`) |
| `gemini_snippet.js` | 2.3 | `<root>/sync/` | Gemini browser extractor (`CFG`, 11-point self-test, Canvas/chosen checks, IndexedDB, `#PAD` chunking) |
| `collect_chunks.py` | 1.2 | Agent workspace | Reassembles tagged gzip+Base64 chunks, strips `#PAD`, verifies integrity & writes atomically |
| `build_review_xlsx.py` | 1.0 | Agent workspace | Generates Excel classification review workbook (`openpyxl`) |

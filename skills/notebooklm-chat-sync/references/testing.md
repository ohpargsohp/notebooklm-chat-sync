# Test status

**When to read this**: the user asks "has this been tested on my platform?", or on first use on a new platform or operating system.

## By AI platform
Three levels, the same ones the README uses:
- **End-to-end verified**: the whole workflow (fetch → classify → upload → replace the old version) has run on a real account.
- **Partially tested**: some steps have run on a real account; the rest has not.
- **Compatible (untested)**: designed for it, but nothing has run there yet.

| Platform | Status |
|---|---|
| Claude desktop (cloud + computer bridge) | **End-to-end verified** for all three sources in the author's environment (Windows) |
| Claude Code / Claude in local mode | Compatible (untested); same workflow as `platform-local.md` |
| Google Antigravity (Windows) | **Claude: end-to-end verified** (2026-12-14: fetch, upload and replacement reported by the author's Antigravity session; the ledger shows the upload). **Gemini: partially tested** (2026-12-14: fetch through Chrome DevTools MCP `--autoConnect`, self-test passed; that run hit the list bug fixed in snippet 2.5, and no Gemini upload has run from Antigravity yet). **ChatGPT: compatible (untested)**. Also tested: install with `npx skills add … -g -a antigravity --copy` → `~/.gemini/config/skills/` (listed in a new conversation); **not working there: background jobs and the `sync-chrome` Chrome are closed when the command that started them ends** (`bg` smoke test stayed `died`, 2026-12-13; `sync-chrome` 2026-12-16), so uploads run in the foreground and the sync Chrome is started by the user with the launcher. Its built-in browser cannot run custom JS and is not signed in, so fetching uses option A2 or B. `nlm` installed through Claude Desktop did not start there until the MSIX fix in `platform-claude.md` |
| ChatGPT Work in local mode | Compatible (untested): the upload format and whether the Chrome plugin can run page JS both need checking; same fallback |
| Other tools that support Agent Skills (Codex CLI, Cursor, Gemini CLI…) | Compatible (untested) |

Suggested order on first use on a new platform: `doctor` → the smoke test in Step 0, item k → run `snippet <source> --selftest-only` in the page and confirm `selftest-passed` → a small sync (`upload --limit 3`).

## Features (author's environment)
- **Tested**:
  - `doctor`, `init`, `known`, `plan`, stopping when the ledger is missing, auto-detecting the claude.ai account.
  - ChatGPT full workflow (2026-12-08): fetching several hundred chats from a real account (hitting rate limits, resting and resuming), slimming, chunked transfer, conversion, classification review, background upload.
  - `lint`: on the same 551 chats, 27% with no cleaning, 15% with only GenUI cleaned, 0% fully cleaned. Gemini 746 chats: 9.2% before cleaning, 0% after; Claude 272 chats were 0% to begin with (no false positives).
  - Before/after comparison (the four checks of rule 14): ChatGPT 551 chats and Gemini 746 chats; every plain-text line survived (apart from the one loop label mentioned in `sources.md`), no glued code blocks, unchanged turn counts.
  - `dupes`: found 487 Gemini chats duplicating ChatGPT ones. `upload --limit`, the lint check before `upload`, and `--reupload`: tested with a fake nlm.
  - `chatgpt_snippet.js` 1.2: tested with fake responses — re-fetching after a rate-limit rest (20/20 chats), stopping at `paused-429` when blocked continuously, identical conversion after slimming, packing only untransferred chats, `#PAD`.
  - `rebuild-ledger` rebuilt 310/310.
  - Self-tests (2026-12-08):
    - Gemini v2.2 and Claude v2.0: passed on the real sites.
    - ChatGPT v1.1: passed on a real account (v1.2's self-test is unchanged).
    - All three were tested with fake responses to stop on simulated site changes; `collect_chunks.py` was tested to take only one batch when given a tag, and its output feeds `plan` / `import` correctly.
  - Gemini full workflow: fetching several hundred chats, chunked transfer, conversion, classification review, background upload (2026-12-08, about 18 seconds per chat, 0 failures in the first 60).
  - `assign`'s stop conditions: missing classification, missing notebook, `--create`, keeping CHANGED / UNCHANGED / empty. Tested with a fake nlm.
  - `build_review_xlsx.py`: tested with 746 real chats.
  - Cross-platform features (2026-12-13, Linux, fake nlm): `bg upload` background upload (also from another folder with relative paths), a second ledger-writing job is refused while one runs (both background and foreground), rerunning after `bg-stop` resumes, a force-killed process shows as `died`, `bg` running another script, the `nlm` pass-through, `sha256` matching `sha256sum`, reading classification files in UTF-16 (with and without BOM) and UTF-8 with BOM, correct Chinese output on a non-UTF-8 console (2.6 crashed), `init` creating an empty ledger when never synced and refusing when synced notebooks exist or nlm is unavailable, `collect_chunks.py` 1.3 reassembling from two folders and three file formats while excluding an older batch.
  - **v4.0 additions (2026-12-13, Linux, fake nlm and a browser simulated in node)**: `init` copies every script and writes a generic `policy.json`; the `KNOWN` that `snippet` fills in for all three sources matches each converter's own `known` output, and the generated files pass `node --check`; `AUTO_DOWNLOAD` downloads on `done` / ChatGPT `paused-429` and not on `error` (all three scripts); `find-download` picks the newest file and stops on broken JSON or when nothing is found; `build_review_xlsx.py --read` reads back the 改成 column and keeps a `.bak`; `assign --create` refuses new notebooks without an owned prefix; `delete-pending` without `--yes` only lists, and `upload --delete-old` without `--yes` stops.
  - **2026-12-13, real Windows machine (Claude cloud + computer bridge)**: `bg upload` uploaded 205 chats in the background with 0 failures, and `SetThreadExecutionState` kept the computer awake; Gemini increment of 221 chats fetched (all 11 self-test checks passed, 0 failures) → chunked return in 12 chunks → conversion → lint 0% → classification → upload, with every notebook's source count matching the expected figure; `delete-pending --yes` deleted 4 old sources one by one and the current versions stayed; the UTF-8 file written by `nlm … --out` had correct Chinese text. The same day also confirmed that PowerShell's `| Out-File` garbles Python's Chinese output through cp950 (hence always `--out`).
  - **2.9.6 (2026-12-31, Linux)**: `sync-chrome --mcp-config` prints the mode 3 MCP entry (`chrome-devtools-mcp --userDataDir=<root>/chrome-sync-profile`), so the MCP server starts the sync Chrome and no launcher is needed. Not yet tested in Antigravity: whether that Chrome stays open between commands and whether the sites accept sign-in there.
  - **v4.1.5 (2026-12-16, Linux, Node with stubbed browser APIs)**: each browser script now has one `const VERSION` used by both its self-test result and its `started …` line (before, the self-test reported an older number: Claude 2.0 instead of 2.2, ChatGPT 1.2 instead of 1.3, Gemini 2.2 instead of 2.5). Checked for all three scripts, as a block and as `--as-function`: `started v2.2 / v1.3 / v2.5` and self-test `version` 2.2 / 1.3 / 2.5.
  - **2.9.5 (2026-12-16)**: on the real Windows machine `sync-chrome --launcher-only` wrote `start-sync-chrome.cmd` (UTF-8 code page, the exact Python and script paths, port 9223) without starting Chrome. Starting the sync Chrome from that file and Antigravity attaching to it are not tested yet. Correction: the 2026-12-13 Antigravity `bg` smoke test was earlier read as a pass from its log alone; its job file shows it never finished (`died`).
  - **v4.1.3 (2026-12-16, documentation only)**: support is now reported in three levels (end-to-end verified / partially tested / compatible) per platform and source, and the privacy section now states exactly what leaves the computer at each step. No code changed.
  - **gemini_snippet 2.5 (2026-12-14, real account)**: list merged from three filters in repeated rounds: 1,100 chats in two identical rounds, every uploaded chat present; 163 chats never synced before (4 task-mode, the rest lost to early paging), all read with 0 failures, 925 turns, 0 reply-pointer or Canvas anomalies.
  - **2.9.4 (2026-12-14)**: on the real Windows machine, a shell started through Claude Desktop had no package identity yet its `%APPDATA%` writes were redirected into `Claude_…\LocalCache` (probe file, then removed); `doctor`'s `appdata_redirected` probe and its two `fix_nlm` variants tested on Linux with a simulated redirect (the probe file is always removed).
  - **2.9.3 (2026-12-14, Linux)**: `snippet --as-function` for all three sources, run as a function in Node with stubbed browser APIs: each returns its `started …` line and, offline, stops at the self-test without downloading; `sync-chrome` with a stub Chrome: starts it with its own profile on 127.0.0.1, reuses a running one, `--stop` closes the port, `--stop` without a started one does nothing.
  - **2.9.1 / 2.9.2 (2026-12-13)**: the Claude browser script no longer carries ChatGPT / Gemini IDs (81 KB → 18 KB on the author's ledger, real Claude sync of 5 chats); `doctor` separates "nlm does not start" from "not signed in" and names the MSIX cause (tested on Linux with fake nlm launchers for the three cases; the MSIX cause itself was observed on the real Windows machine from Antigravity).
- **Not tested**: `bg-stop` on Windows (`taskkill`); `caffeinate` on macOS; `systemd-inhibit` on a physical Linux machine (the test container had no systemd, so only "failure does not block the run" was tested). On first use in these environments, run Step 0, item k.
- **Not tested (older items)**: the automatic install commands, the `import-official` format, the ChatGPT official export zip, `chatgpt_snippet.js`'s rest mechanism on the real site, downloads in a real Chrome. Verify with a small run first.
- **v4.0, not tested**: automatic download on a real site, the flow where the user pastes into the Console, and the full workflow on Antigravity and ChatGPT Work.
- A rebuilt ledger uses 23:59:59Z on the "last updated" date in each source's header as the snapshot time. A chat updated again later on the same UTC day may be missed (inferred; unlikely).
- When the user has also put the same chat into another notebook by hand, rebuilding prefers notebooks whose names start with a prefix in `owned_notebook_prefixes` in `policy.json` and records the others as duplicates; nothing is deleted.
- For large files (PDFs over about 3 MB), use `nlm source add --file`, or compress them first with qpdf.
- The old `scratch/build_ledger_INITIAL_ONLY.py` must not be run again; always rebuild with `rebuild-ledger`.

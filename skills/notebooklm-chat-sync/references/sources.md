# How each source is fetched (browser script details)

When to read this: when fetching chats from a source (self-test failures and site-change re-survey live in `references/site-changed.md`).
Always generate the script with `python claude_sync.py snippet <claude|chatgpt|gemini> [--auto-download]` (it fills in `KNOWN` and wraps the code in `{ }`); never paste `KNOWN` by hand.
How the result gets to the computer depends on your platform's `platform-*.md`: the Claude cloud uses chunked return (no `--auto-download`); other platforms add `--auto-download` so the script downloads its own result, then run `find-download`.

Some strings below are written in Chinese because the scripts produce them exactly like that; an English gloss follows each one.

### Claude (claude.ai)
- Run `python claude_sync.py snippet claude [--auto-download]` and execute the resulting `claude_snippet_ready.js` in a signed-in claude.ai page. The account ID is detected automatically; only NEW + CHANGED chats are fetched.
- Since v2.0 it works the same way as Gemini:
  - A self-test of 7 checks runs first (check 6, the project list, only warns and does not block).
  - It runs in the background; poll `status`, `done`, `todo.length` and `failed` on `window.__cl`. Older versions ran synchronously and returned at the end, which hit the javascript tool's 45-second limit once there were many chats.
  - Progress (all three sources): `todo.length` = `done` once finished; `done` counts `resumed` (already saved in the browser by an earlier run) + `fetched` (read in this run) + `failed`. `fetched` 0 with `resumed` above 0 is normal: everything had been read before.
  - Every chat is saved to IndexedDB (`clSync`), so an interrupted run resumes where it stopped.
- When finished: in the Claude cloud (built-in browser) use `__clPackAll()` + `__clChunk(i)` for chunked return; in a browser that can download, call `window.__clDownload()` or use `--auto-download` from the start. Both outputs are already in the standard format and go straight to `plan`.
- The fields have names (`chat_messages`, `current_leaf_message_uuid`…), which is more stable than Gemini's positional arrays (inferred), but they can still change. The most dangerous failure is "cannot find the current branch": older versions then produced 0 messages and silently skipped the chat as empty. The self-test now blocks this, and during a real run, 2 or more chats that cannot be stitched together mark the run as an error.
- Tested 2026-12-08: all 7 checks passed on the real site; with fake responses, "newest chat is empty" correctly moved on to the next chat, and "leaf field renamed" and "list format changed" both stopped the run.
- Without a browser, use the official export instead: claude.ai Settings → Privacy → Export data, download the zip and run `import-official <zip>` (the format is inferred; spot-check the result the first time).
- Only the currently shown branch is collected. Claude docs and presentations are not included.

### ChatGPT (chatgpt.com)
- List IDs are prefixed `gpt-`, source titles start with 【GPT】, and links are `https://chatgpt.com/c/<uuid>`.
- **For many chats (roughly 200+) or a first sync, the official export is recommended**: ChatGPT Settings → Data controls → Export data. Download the zip from the email (the link expires), put it in `<root>/exports/chatgpt/` and run `chatgpt_sync.py import <zip>`. Archived chats are only available in the official export.
- **The browser route gets rate-limited** (tested 2026-12-08, 551 chats):
  - At first about 80–90 chats could be read in a row, then every request returned 429. After a 40-minute rest, each round read about 48 more.
  - The 551 chats took about 7 hours in total. The browser is convenient for small increments (a few dozen chats); for hundreds, waiting for the official export is faster.
- **Use the browser for routine increments**: run `python claude_sync.py snippet chatgpt [--auto-download]` in a signed-in chatgpt.com page; if you can read page state, poll `status`, `done`, `todo.length`, `failed` and `cooldowns` on `window.__gpt`.
  - A self-test of 6 checks runs first (check 5, the project list, only warns). Tested 2026-12-08: passed on a real account.
  - **v1.2 automatic rests**: after 5 consecutive 429 responses it rests 40 minutes and then continues, re-fetching the blocked chats; after at most 8 rests it stops at `paused-429` (everything fetched so far is saved; sending the same script again resumes). The settings are `PACE_MS`, `STREAK`, `COOLDOWN_MS` and `MAX_COOLDOWNS` in `CFG`. To stop midway: `window.__gpt.stop = true`. Do not shorten the intervals yourself.
  - **v1.2 slims data as it fetches**: each chat keeps only the fields the converter uses (current branch, role, recipient, content text, attachment names); messages the converter would drop are kept only as empty shells. Tested: 223 chats went from 138 MB to 8.8 MB, and conversions of 4 real chats plus synthetic data were identical character for character. The slimming rules must match `convert()` in `chatgpt_sync.py`: change one and you must change the other and redo the comparison (rule 14). Data is stored in a new IndexedDB, `gptSync2`.
  - When finished: in the Claude cloud use `__gptPackAll()` + `__gptChunk(i)` for chunked return, then `__gptMarkPacked(tag)` after success; in a browser that can download, use `window.__gptDownload()` or `--auto-download` (which also downloads what has been fetched when the run pauses at `paused-429`; since v1.5 only the chats of this run, not everything ever fetched). Both outputs go to `chatgpt_sync.py import`.
- **Web markup inside replies** (tested 2026-12-08; the cleaner is `clean_markup()` in `claude_sync.py`, shared by ChatGPT and Gemini):
  - GenUI layout tags: `<box>`, `<row>`, `<grid>`, `<card>`, `<Cite/>`, `<Entity/>`, `<AsyncImage/>`, `<CodeBlock>`, `<table-row>`, plus template syntax `{#each …}…{/each}` and `{@body const …}`. Found in 69 of 551 chats. Rules: keep the text and data, turn tables into markdown, turn `CodeBlock` into ``` code blocks, replace images with 【圖片（未匯入）】 ("image, not imported"), and drop citations and buttons.
  - Invisible citation characters: `cite`, `filecite`, `memcite`, `genui`, `entity`, `url`, `image_group`, `product`… wrapped in private-use characters U+E200–U+E206. Found in 94 of 551 chats. Rules: drop citations; keep the name for `entity`; turn `url` into `[name](URL)`; keep ChatGPT's multiple-choice questions back to the user (`ask_user_input` in `genui`) as 【ChatGPT 提問】…（選項：…） ("ChatGPT asks … (options: …)"). An older format that has already degraded to `�cite turn0search1` is removed too.
  - Nothing inside code blocks (```) is touched, except stray citation-position characters. Only replies with markup *outside* code are cleaned; `<svg><text …>` inside code does not count.
  - Known loss: small labels that appear in only one item of a `{#each}` loop (for example a single item's subtitle); the list data itself is kept as 資料：[…] ("data: […]").
  - When ChatGPT introduces new markup: lint will catch it → add a rule as above → convert with old and new versions and compare → replace what was already uploaded with `--reupload`.
- Only the current branch is collected. Hidden messages, reasoning and tool calls are not. Canvas is collected. Images and uploaded files keep only their file names.
- Project names: the browser route fills them in from the sidebar's project list; the official export has only an ID, written as ChatGPT 專案（g-p-…） ("ChatGPT project (g-p-…)").
- **Custom GPT names currently show only as an ID** (自訂 GPT（g-…）, "custom GPT (g-…)"). To show the name, it could be looked up in the page via `/backend-api/gizmos/<id>` (inferred, not tested); write it back to `_project_name` only if the lookup succeeds, otherwise keep the ID.

### Gemini (gemini.google.com)
- List IDs are `gem-c_<16 hex>`, source titles start with 【Gemini】, and links are `https://gemini.google.com/app/<16 hex>`.
- Internal API (tested 2026-12-08). All RPC names and field positions are kept in the `CFG` block at the top of `gemini_snippet.js`; when the site changes, edit only that block:
  - `MaZiqc` lists chats with parameters `[100, token, filter]`, 100 per page. Snippet 2.5 pages through three filters and merges them: `[null,null,1,null,null,null,null,null,null,1]` (field 10 set: the "all recent" list Gemini's newer sidebar uses, the only one that includes task-mode chats), `[1,null,1]` (pinned) and `[0,null,1]` (regular).
  - `hNvQHb` reads one chat with parameters `[id, 1000, token, 1, [0], [4], null, 1]`. At most 100 turns per call; with a token it pages back to older turns.
  - Turns come newest first. `t[2][0][0]` is the user's text, `t[3][3]` is the reply shown on screen, `t[4]` is the time, and `c[30]` holds the full Canvas text.
- Steps:
  1. Open `https://gemini.google.com/app` in a signed-in browser.
  2. Run `python claude_sync.py snippet gemini [--auto-download]` and execute the resulting script. It **runs the self-test first automatically** (see below) and stops if anything fails (with `--auto-download`, it then downloads nothing).
  3. Poll `status`, `done`, `todo.length` and `failed` on `window.__gem`. Tested: 746 chats in about 20 minutes, two workers, zero 429s.
     - If `status` is `error: …` → always stop: do not pack and do not upload. Look at `window.__gem.selftest` and read `references/site-changed.md`.
     - If `status` is `done` but more than 1/5 of the chats failed, the script marks the run as an error instead; stop then too.
  4. Claude cloud: get the b64 length and chunk count with `JSON.stringify(await window.__gemPackAll())`, then return `window.__gemChunk(i)` in chunks as described in `platform-claude.md`. Other platforms: with `--auto-download` the script downloads `gemini_sync_YYYYMMDD.json` by itself when `done` (v2.4+), or call `window.__gemDownload()` manually.
  5. After converting, run `gemini_sync.py stats`: if more than one in ten chats are empty (normal is about 10 in 746, tested), stop and investigate; a field used to read chats may have moved without everything being empty yet.
- Canvas: the HTML is turned into plain text inside the page (DOMParser is blocked by TrustedTypes, so it uses regex). When one Canvas has several versions, only the last is kept. Some turns lack Canvas chip data; those are matched by order instead.
- Chats already placed in Gemini's own notebooks (their `gem` field is `notebooks/…`) are not fetched; they already sync to NotebookLM natively.
- Chats in "task" mode (list field `c[21]` contains `remy_actor`) appear only in the "all recent" list, and are read normally with `hNvQHb` (tested 2026-12-14; before snippet 2.5 they were never fetched).
- Timestamps are unreliable: on 2026-12-04 about 540 chats all got that day's date (tested). Most of them were word-for-word identical to ChatGPT chats, so importing another AI's history into Gemini is more likely than Google resetting times (inferred). The 對話期間 ("conversation period") line is only indicative; the list's timestamps can still be used to tell whether a chat was updated later.
- **Gemini replies can contain GenUI markup too** (tested 2026-12-08: 73 of 746 chats, mostly from the imported ChatGPT batch above). Since `gemini_sync.py` 1.1 it uses the same cleaner as ChatGPT (`claude_sync.clean_markup`), applied only to Gemini's replies; Canvas content is left alone.
- **Gemini's own page components** (found 2026-12-31 in 128 of 1,159 chats; cleaned since `gemini_sync.py` 1.5 by `clean_ui()`): `<FollowUp/>`, `<ElicitationsGroup>`, `<Sequence>`/`<Step>`, `<EntityCard/>`, `<Image/>`, `<Chart/>`, `<GenerateWidget>`, `<TemplateWidget>` and others. Rule: keep every word the user could see (button labels, step titles, captions, chart data) and drop the markup and the hidden `query` a button would send. Code is not touched. A new component is caught by lint (any `<TwoWordName …>` alone on a line).
- Chats uploaded before 1.5 keep the old markup until they are uploaded again: convert the old raw export (`<root>/exports/gemini/gemini_sync_*.json`) with the new version, then use `--reupload` with the IDs whose text changed (`quality-checks.md`). Ask the user first.
- **Paging the list stops early at random** (tested 2026-12-14: the same filter returned 700, 948, 1000 and 1100 chats on the same evening; the author's account had about 150 chats that had never been synced because of it). That is what the earlier "fluctuation" (647 → 747 on the same day) was. Snippet 2.5 therefore pages the list in repeated rounds until the merged total stops growing and at least 98% of the already-uploaded chats appear (`LIST_PASSES`, `KNOWN_COVER`); `window.__gem.listPasses` shows each round's total and `known_missing` how many uploaded chats were still absent.

#### When the site changes (self-test fails)
If any source stops with `status: "error: …"` (self-test failed, >1/5 failed, or Canvas missing), stop immediately and read `references/site-changed.md` for the Gemini 11-check breakdown, the 11-step re-survey SOP, and how to generate the privacy-safe issue report (`__clReport()`, `__gptReport()`, `__gemReport()`).

### Antigravity (local transcripts + multi-PC Private Git Repo)
- No browser fetch needed: Antigravity stores local transcripts under `~/.gemini/antigravity/brain/<uuid>/.system_generated/logs/transcript.jsonl` and titles/metadata in `conversation_summaries.db` (read read-only; subagents are automatically excluded via `parent_conversation_id == ""` and `nesting_depth == 0`).
- Ledger IDs are `agy-<uuid>`, source titles start with `【Antigravity】`, and links are `antigravity://conversation/<uuid>` (recognized by `rebuild-ledger` and `leftovers`).
- Only `USER_INPUT` prompts (plus attachment basenames, never full local paths) and visible `PLANNER_RESPONSE` replies are kept; intermediate tool logs and thinking blocks are omitted, and truncated lines are automatically read from `transcript_full.jsonl`.
- **Multi-PC workflows (Private Git Repo — NEVER push private chats or ledger to a public repo):**
  - **Mode A (Backup-only secondary PCs, Primary PC uploads — simplest, zero divergence risk):**
    1. On **secondary PCs** (no ledger and no `nlm` needed): `python antigravity_sync.py export <private_git_repo_dir> --git-push` writes `<repo>/chats/<uuid>.md` only when changed (unique UUIDs = zero merge conflicts) and pushes to your Private Git Repo.
    2. On the **Primary PC**: `python antigravity_sync.py export <private_git_repo_dir> --git-push`, then `python antigravity_sync.py import <private_git_repo_dir> --git-pull` pulls all machines' `.md` files into `<root>/exports/antigravity/antigravity_YYYYMMDD.json` and continues the standard `claude_sync.py` workflow (`lint` → `plan` → `review.xlsx` → `assign` → `upload` → `pending` / `delete-pending --yes`).
  - **Mode B (Direct NotebookLM sync from ANY PC via shared ledger — take turns, never run concurrently):**
    1. On the **Primary PC** (once, to seed shared state): `python claude_sync.py state-push <private_git_repo_dir>` saves `state/uploaded_ledger.json`, sanitized `state/policy.json` (strips machine-specific `storage_root` & `sync_chrome_port`), and `state/state_meta.json` into the Private Git Repo, and remembers `<private_git_repo_dir>` locally in `<root>/sync/local_config.json`.
    2. On **any other PC** (no 40-min `rebuild-ledger` needed): clone the Private Git Repo and run `python claude_sync.py state-pull <private_git_repo_dir> --root <root_proposed>` to pull the shared ledger & policy in 1 second.
    3. On **every sync run on any PC**: run `python claude_sync.py state-pull` before syncing (for Claude, ChatGPT, Gemini, or Antigravity) and `python claude_sync.py state-push` after `upload` / `assign` / `delete-pending`. Both commands stop before overwriting if remote diverged or local has unpushed changes.

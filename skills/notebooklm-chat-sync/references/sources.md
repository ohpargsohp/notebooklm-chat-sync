# How each source is fetched (browser script details)

When to read this: when fetching chats from a source, or when a source's self-test fails.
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
     - If `status` is `error: …` → always stop: do not pack and do not upload. Look at `window.__gem.selftest` to see which check failed and follow "When the site changes" below.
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

#### Self-test (`window.__gemSelfTest()`, run automatically before every fetch since snippet v2.1)
Why it exists: when an internal API changes, the usual result is not an error but "finished successfully, with empty or misaligned data". For example, when the list response became empty, the old version reported "done, no new chats" and everything looked fine. So before a real fetch, always confirm that the RPC names still work and the fields are still in place.

| # | Check | Failure means |
|---|---|---|
| 1 | The three sign-in token variables (`SNlM0e`, `cfb2h`, `FdrFJe`) are present | Not signed in, or Google renamed the variables |
| 2 | The list RPC responds and the first page has at least 1 chat | The list RPC name stopped working or its response format changed |
| 3 | The first 5 IDs are all `c_` + 16 hex characters | List field positions moved |
| 4 | Titles are strings | Same as above |
| 5 | Times fall between 2023-01-01 and now | The time field moved or changed format |
| 6–9 | Try reading the first 5 chats one by one; pass as soon as **one** has turns, user text, a reply and plausible times. A newest chat that happens to be empty or image-only does not cause a false failure | All 5 fail → the read RPC stopped working or its fields moved |
| 10 | In the turns read, `t[3][3]` (the index of the reply shown on screen) always matches a candidate (tested 416/416) | The pointer moved. The code would silently fall back to the first candidate; currently every turn has only 1 candidate (all 416 tested turns), so it would not pick the wrong one for now, but do not count on it |
| 11 | If a reply contains a Canvas marker, `c[30]` must have content (tested 22/22). Skipped if the chats tried happen to have no Canvas; checked again during the real run | The Canvas field moved and would silently become "no Canvas" |

During the real run, three more guards stop it if any fails:
- The list total is 0.
- The list total is less than half the number of already-uploaded chats (normal fluctuation was 647↔747 in testing, hence the half threshold).
- More than 5% of the chats have unreadable times.

And three more guards:
- A chat whose turns are all empty is recorded as failed; if more than 1/5 fail, the whole run is marked as an error.
- If more than 5% of turns cannot be matched via `t[3][3]`, the whole run is marked as an error.
- If any reply mentions a Canvas whose content cannot be fetched, it is re-read once; if it still fails it is recorded as failed (tagged `[site change?]`) and the whole run is marked as an error.

To check without fetching: set `SELFTEST_ONLY` to `true` (or generate the script with `snippet … --selftest-only`), send it, and poll `window.__gem.status` for `selftest-passed`. Tested 2026-12-08: v2.2 passed every check on the real site, and fake responses covering 9 situations (empty newest chat, image-only, all empty, empty list, shifted fields, shifted `t[3][3]`, shifted Canvas, and more) all produced the correct result.

#### When the site changes (any source's self-test fails): re-survey, get the user's confirmation, then run in full
Gemini is the example below. Claude and ChatGPT return JSON with field names, so steps 3–5 are usually just "find out what the field was renamed to", which is simpler than Gemini's positions. Either way, only the `CFG` block at the top of each script changes.
1. **Stop first**: no packing, no uploading. Tell the user in plain words which check failed and what it means, and that you will re-survey the site.
2. **Rule out sign-in problems first**: if check 1 failed, ask the user to refresh that browser and make sure they are signed in, then run the self-test again.
3. **Record the network requests**: open Gemini in the browser, look at the network requests and filter for `batchexecute` (Claude: `read_network_requests`; other platforms: their browser tool, or ask the user to help via the DevTools Network tab).
   - Refresh the page (the chat list on the left loads) → find the `rpcids` used for the list.
   - Open a chat → find the `rpcids` used to read it.
   - Note the URL parameters and the parameter format inside the POST body's `f.req`.
4. **Call it again to confirm**: in the page, `fetch` once with the new RPC name and parameter format (with a platform tool that can run JS in the page, or by asking the user to paste into the Console) and see whether data comes back.
5. **Re-map the fields**: compare the response with what is on screen and find where each field now lives:
   - List: which field matches the titles in the left-hand list, and which is the time.
   - One chat: which field is the user's own message, and which is the reply shown on screen. Gemini generates several candidate replies at once; find which field selects the one displayed.
6. **Edit only the `CFG` block**: update RPC names, parameter formats and field positions, bump the version number, and note the new test date in a comment.
7. **Run the self-test again**; continue only when every check passes.
8. **Ask the user to confirm**: pick 1–2 chats and show the user the self-test's `sample` (title, first message, start of the reply), and ask them to compare with what Gemini shows.
9. **Test small**: fetch only 3 chats and go through conversion, `lint` and `upload --limit 3`, then inspect the content in NotebookLM. Run in full only when all of that is right.
10. **Update the skill**: write the new RPC names, fields and the date of this change back into this section, and update `scripts/gemini_snippet.js`.

11. **Offer to report it**, so other users get the fix: run `report_function` from the `snippet` output (`__clReport()`, `__gptReport()`, `__gemReport()`) and show the user the result with the link https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose. The report holds the version, the checks, the counts and the browser, but no titles, text or IDs. Never add `selftest.sample`, `todo` or `failed`: those hold real titles. The user posts it; do not post it yourself unless the user asks.

If re-surveying finds no working RPC (for example Google switched to a completely different mechanism), stop and tell the user that the Gemini route is unavailable for now. Never run on guessed fields.

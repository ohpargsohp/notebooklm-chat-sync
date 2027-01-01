# When a site changes (self-test failure & re-survey SOP)

**When to read this**: only when a browser script stops with `status: "error: …"` (self-test failed, or >1/5 chats failed), or when the user wants a privacy-safe report to file an issue.

## Gemini self-test reference (`window.__gemSelfTest()`)
Why it exists: when an internal API changes, the usual result is not an error but "finished successfully, with empty or misaligned data". For example, when the list response became empty, the old version reported "done, no new chats" and everything looked fine. Every browser script therefore verifies endpoints and field positions before fetching.

| # | Check | Failure means |
|---|---|---|
| 1 | The three sign-in token variables (`SNlM0e`, `cfb2h`, `FdrFJe`) are present | Not signed in, or Google renamed the variables |
| 2 | The list RPC responds and the first page has at least 1 chat | The list RPC name stopped working or its response format changed |
| 3 | The first 5 IDs are all `c_` + 16 hex characters | List field positions moved |
| 4 | Titles are strings | Same as above |
| 5 | Times fall between 2023-01-01 and now | The time field moved or changed format |
| 6–9 | Try reading the first 5 chats one by one; pass as soon as **one** has turns, user text, a reply and plausible times. A newest chat that happens to be empty or image-only does not cause a false failure | All 5 fail → the read RPC stopped working or its fields moved |
| 10 | In the turns read, `t[3][3]` (the index of the reply shown on screen) always matches a candidate (tested 416/416) | The pointer moved. The code would silently fall back to the first candidate; do not count on it |
| 11 | If a reply contains a Canvas marker, `c[30]` must have content (tested 22/22). Skipped if the chats tried happen to have no Canvas; checked again during the real run | The Canvas field moved and would silently become "no Canvas" |

During the real run, six more guards stop the run if triggered:
- The list total is 0, or less than half the number of already-uploaded chats (normal fluctuation was 647↔747 in testing).
- More than 5% of the chats have unreadable times, or more than 5% of turns cannot be matched via `t[3][3]`.
- A chat whose turns are all empty is recorded as failed; if more than 1/5 fail, the whole run is marked as an error.
- If any reply mentions a Canvas whose content cannot be fetched even after one retry, it is tagged `[site change?]` and the whole run is marked as an error.

To test without fetching: generate with `snippet <source> --selftest-only`, run it in the page, and poll `status` for `selftest-passed`.

## Re-survey SOP (any source): investigate, confirm with the user, then run in full
Gemini is the example below. Claude and ChatGPT return JSON with field names, so steps 3–5 are usually just "find out what the field was renamed to", which is simpler than Gemini's positional arrays. Either way, only the `CFG` block at the top of each script changes.

1. **Stop first**: no packing, no uploading. Tell the user in plain words which check failed and what it means, and that you will re-survey the site.
2. **Rule out sign-in problems first**: if check 1 failed, ask the user to refresh that browser and make sure they are signed in, then run the self-test again.
3. **Record the network requests**: open the site in the browser, inspect network requests and filter for `batchexecute` (Gemini), `/api/organizations` (Claude), or `/backend-api` (ChatGPT) — using the platform's browser tool or asking the user via DevTools Network tab:
   - Refresh the page (the chat list loads) → find the `rpcids` / endpoint used for the list.
   - Open a chat → find the `rpcids` / endpoint used to read one chat.
   - Note the URL parameters and POST body (`f.req` for Gemini).
4. **Call it once to confirm**: `fetch` once in the page with the new RPC/endpoint and parameter format and verify data comes back.
5. **Re-map the fields**: compare the response with what is on screen and locate each field:
   - List: title and timestamp fields.
   - Single chat: user message, reply shown on screen (the candidate-reply selector for Gemini), and Canvas field.
6. **Edit only the `CFG` block**: update RPC/endpoint names, parameter formats and field positions, bump the version number, and note the new test date in a comment.
7. **Run the self-test again**; continue only when every check passes.
8. **Ask the user to confirm**: pick 1–2 chats and show the user the self-test's `sample` (title, first message, start of the reply) to verify against what the site displays.
9. **Test small**: fetch only 3 chats and go through conversion, `lint` and `upload --limit 3`, then inspect the content in NotebookLM. Run in full only when all of that is right.
10. **Update the skill**: write the new RPC names, fields and test date into `references/sources.md`, and update `scripts/<source>_snippet.js`.
11. **Offer to report it**, so other users get the fix: run `report_function` from the `snippet` output (`__clReport()`, `__gptReport()`, `__gemReport()`) and show the user the result with https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose. The report holds the version, the checks, the counts and the browser, but no titles, text or IDs. Never add `selftest.sample`, `todo` or `failed`: those hold real titles. The user posts it; do not post it yourself unless the user asks.

If re-surveying finds no working RPC (for example Google switched to a completely different mechanism), stop and tell the user that the route is unavailable for now. Never run on guessed fields.

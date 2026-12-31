# Adding a new AI source

**When to read this**: to support an AI other than Claude / ChatGPT / Gemini (for example Perplexity).

**Standard format (every source's converter must output this)**: a list where each item is `{id, name, updated_at, msgs, text}`.
- `id`: globally unique. Non-Claude sources get a prefix (ChatGPT `gpt-`, Gemini `gem-`) so they never collide with Claude's UUIDs.
- `name`: the source title with a source tag in front (`【GPT】`, `【Gemini】`), so it is recognisable at a glance in NotebookLM.
- `updated_at`: a UTC ISO string. Its precision must match how the browser script compares timestamps (Gemini uses whole milliseconds), or chats will be wrongly flagged as updated.
- `msgs`: the number of turns with content; 0 is treated as empty and skipped.
- `text`: first line `# 【Source】Title`, followed by **two required lines**: `- Last updated: YYYY-MM-DD` and `- Link: <original chat URL>` (zh-TW: `- 最後更新：…`, `- 連結：…`). Write them with `cs.head("最後更新", …)` and `cs.head("連結", …)` and every other fixed phrase with `cs.T(…)`, which pick the language (add the English to `EN` in `claude_sync.py`). These lines are anchors: if the ledger is lost, `rebuild-ledger` uses them to rebuild it from NotebookLM, so the labels must be written exactly as shown.


**Checklist for adding a new AI source** (for example Perplexity):
1. In a signed-in page, watch the network requests to find the internal APIs for "list chats" and "read one chat". Note how paging works and which fields hold the user's text and the reply shown on screen.
2. Write `<source>_snippet.js` on the skeleton of `gemini_snippet.js`: fetch only NEW + CHANGED, store in IndexedDB, two workers, retries on 429, functions for packing and chunking, a `__xxxDownload()` function and an `AUTO_DOWNLOAD` switch (for platforms that cannot return data in chunks), and a single line `const KNOWN = {…};` (the `snippet` command fills in the already-uploaded chats there).
   - Keep the internal API names, parameters and field positions together in the `CFG` block at the top of the file.
   - A self-test is mandatory: before the real fetch, verify sign-in, the chat list, the ID format, timestamps, and that reading one chat yields text; stop if anything fails. Also stop if the chat list is much shorter than last time. The principle: **better to fail loudly and stop than to "succeed" with empty data**.
   - The test read must **try the first few chats and pass once one complete exchange is found**, not just the newest chat: the newest may happen to be empty or image-only (tested: about 1% of Gemini chats have no user text), and checking only one would stop the run for nothing.
   - **Verify every place where the code falls back to a default when something is not found**: fallbacks hide site changes. For example, when Gemini's on-screen reply cannot be found the code falls back to the first candidate, and when the Canvas field disappears it becomes "no Canvas"; neither raises an error. Either verify these in the self-test (does the pointer match?) or find cross-evidence (if the reply contains a Canvas marker, the Canvas content must not be empty), and count them during the real run too.
3. Write `<source>_sync.py` on the model of `gemini_sync.py`: provide `import` / `known` / `stats`, outputting the standard format.
4. In `claude_sync.py`: add the new source's link format to the regex in `rebuild()`, mapped to its ID prefix; add the prefix to `look()` in `assign`; add the source to `known_for()` and `SNIPPETS`; add its notebook prefix to `DEFAULT_PREFIXES`.
5. Run `claude_sync.py lint` on the converted output first: new sources often have their own layout markup or citation characters. Strip any new pattern lint finds in the converter and add the pattern to `LINT_RE`.
6. Test small with `upload --limit 3`, inspect the content format in NotebookLM, then run the full upload.

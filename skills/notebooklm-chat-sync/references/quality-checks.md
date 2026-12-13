# Quality checks: lint, cross-source duplicates, converter changes

**When to read this**: lint failed, you need the cross-source duplicate check, or a converter changed and chats must be re-uploaded.

## lint (always before uploading; rule 13)
`python claude_sync.py lint <standard-format.json>`
- Looks only at text outside code blocks (```) and inline code (single backticks) for web-layout markup, template syntax and invisible citation characters. A chat with 5 or more hits is listed; if such chats exceed 2% it exits with code 1, and the converter must be fixed and the data converted again.
- Open the few listed chats (under 2%): the chat may genuinely be about HTML / JSX (fine), or it may contain a new kind of markup (must be fixed).
- With very few chats, a single chat can exceed 2%: check whether that chat is *discussing* such markup; if so, `--skip-lint` is acceptable with the user's agreement.
- Tested (several hundred ChatGPT chats): without stripping GenUI markup about 27% had leftovers; with GenUI stripped about 15% still did (invisible citation characters); with both stripped, 0%.
- The cleaning rules are in `clean_markup()` in `claude_sync.py` (shared by ChatGPT and Gemini); details are in the ChatGPT section of `sources.md`.

## Cross-source duplicates
When more than one source has been synced: `python claude_sync.py dupes <this batch's standard-format.json> <other sources' standard-format.json> …`
- Compares the first 600 characters of each chat (ignoring the title, timestamps and speaker labels), lists matches and saves them to `<file name>.dupes.json`.
- **"Duplicate" comes in two kinds**: an identical opening does not mean the rest is identical. Check how much of the copy is missing from the other side: if the difference is only attachment names or a few layout lines (under 500 characters), it is a true duplicate; if the copy has 500+ extra characters (for example the conversation continued in the other AI), list it for the user and keep it by default.
- When there are duplicates, ask the user: keep both, skip them this time, or delete the other copy (deleting needs a separate yes; rule 4).
- After the user agrees to delete copies: `python claude_sync.py remove-dupes <ids.txt>`, look at the dry run first, then add `--yes`. It deletes one source at a time and records each chat as `removed_dupe` in the ledger, so later syncs skip it; if that chat is updated later, it is uploaded again as CHANGED.
- Tested: in one user's Gemini history, several hundred chats were word-for-word identical to ChatGPT chats and all appeared on the same day; most likely the other AI's history had been imported into Gemini (inferred).

## A sudden surge of CHANGED or NEW
If dozens or hundreds appear at once, stop and investigate: the source site may have reset timestamps in bulk, the user may have imported old history from another AI (check with `dupes` above), or the site's chat list may now show older chats it did not list before (tested: one Gemini list grew from 746 to 947 chats between two runs; the 200 extra were genuine older chats, with only 2 duplicating ChatGPT). Do not upload everything straight away.

## Re-uploading after a converter fix
- `upload … --reupload id1,id2,…` (write the IDs to a file if there are many). These chats are uploaded again even if unchanged; the old copies go on the pending-deletion list and, like CHANGED chats, are only deleted after the user agrees.
- Which ones to re-upload: convert with both the old and the new converter; the chats whose `text` differs.

## Conversions that can lose information: compare before and after (the four checks of rule 14)
1. The number of unaffected chats must match exactly, and every changed chat must be on the list of chats that had markup to begin with.
2. **Every plain-text line of the old version (lines without `<>{}`) must still be found in the new version** (it may have been merged into a table row or a "資料：[…]" ("data: […]") line, but the words must be there).
3. The number of code blocks (```) is unchanged, and no ``` has been glued onto the end of the previous line.
4. The number of turns (`msgs`) is unchanged.
Lesson learned: the first GenUI cleaner checked only the number of code blocks and missed two bugs: a per-segment `.strip()` ate the newline before code blocks (gluing them to the previous line), and `{#each [list] as x, i}` deleted a whole list of data. Both were caught only by check 2.

# Platform: Claude desktop / claude.ai (cloud + computer bridge)

**When to read this**: your tools include `device_*` (for example `mcp__remote-devices__device_bash`, `device_commit_files`) or Desktop Commander. In other words, **you run in the cloud and the user's computer is connected through a bridge**.
If your shell itself runs on the user's computer (Claude Code, Claude desktop in local mode), read `platform-local.md` instead.

## Capability map
| Capability named in SKILL.md | What to use here |
|---|---|
| Run commands on the user's computer | `device_bash`; if absent, Desktop Commander's `start_process` |
| Write files from the cloud back to the user's computer | `device_commit_files` (first check with `get_device_info` whether `connectedFolders` includes `<root>`; if not, ask for `<root>` with `device_request_folder_access`. The prompt times out when the user is away from the computer, so ask while they are at the desktop app) |
| Run JS in a signed-in page | The built-in browser's javascript tool, or Claude in Chrome (the user's real Chrome) |
| Ask the user | `AskUserQuestion` |
| Schedule a follow-up check | `send_later` (facts only; see rule 16) |
| Classification review | `build_review_xlsx.py` produces the xlsx. You can also import it as a Sheets spreadsheet (`importFile`) so the user edits it in the conversation, then read the 改成 ("change to") column back with `readSheets`. When the user says "start the import", read the sheet once more before running `assign`, since they may have edited it outside the conversation |

Tip: Desktop Commander's `write_file` does not overwrite existing files by default; pass `mode: "rewrite"` explicitly to overwrite.

## Fetching: generate the script
Run `python claude_sync.py snippet <claude|chatgpt|gemini>` (**without** `--auto-download`, because the built-in browser cannot download), read the resulting `<root>/scratch/<source>_snippet_ready.js`, send it whole to the signed-in page with the javascript tool, then poll `status` on `window.__cl` / `__gpt` / `__gem`. Details in `sources.md`.

## Transferring data: browser → cloud → user's computer (try in this order)
1. **Browser download**: with Claude in Chrome you can add `--auto-download` or call `window.__xxxDownload()`; the file lands in the user's Downloads folder, and then you run `python claude_sync.py find-download <source>` on the computer. **The built-in browser cannot download** (tested: neither script-triggered nor real clicks saved anything).
2. **Chunked return (tested reliable in the built-in browser)**:
   - The page gzips the data, base64-encodes it, and cuts it into chunks of 240,000 characters (the remote tool's per-call output limit is about 262 KB; tested).
   - First call `JSON.stringify(await window.__xxxPackAll())` (`__gemPackAll` / `__clPackAll` / `__gptPackAll`) to get the `b64` length, the number of `chunks` and this batch's `tag`.
   - Call `window.__xxxChunk(i)` for each chunk; up to 10 can run in parallel. Results that are too large get saved to a file, which is exactly what you want. Where they are saved depends on the Claude environment: some use `/tmp/claude-tool-results/`, others `~/.claude/projects/…/tool-results/` (tested: cloud chats use the latter, with random file names). `collect_chunks.py` looks in both; if it finds nothing, it lists where it looked and you can point it elsewhere with `--dir <folder>`.
   - Run `python3 collect_chunks.py <total b64 length> <chunk count> /mnt/user-data/outputs/<name>.json <tag>`: it takes only this batch's chunks and checks for missing chunks, the total length and decompression; if anything is wrong it stops without writing a file.
   - **Always pass the tag**: within one session, chunks 0, 1, 2… from an earlier batch are still in the scratch folder with the same numbers. Without the tag two batches could be stitched together. In environments with random file names, nothing can be found without the tag at all.
   - Write the file to `<root>/exports/<source>/` with `device_commit_files`, then compare SHA256: `sha256sum <file>` in the cloud and `python claude_sync.py sha256 <file>` on the computer. Continue only if they match.
   - Tested: 746 chats, 14.6 MB → 46 chunks, transferred in about 3 minutes.
   - **A last chunk that is too short is displayed inline instead of being saved to a file** (tested: output under roughly 100,000 characters is not saved), and collect then reports a missing chunk. All three snippets' `__xxxChunk(i)` pad short chunks with `#PAD###…` up to 200,000 characters, and `collect_chunks.py` cuts everything from the first `#` (base64 never contains `#`).
   - **Record what has been transferred** (ChatGPT): when transferring in several batches, `__gptPackAll()` packs only what has not been transferred yet. Only after reassembly and a matching SHA256, call `await window.__gptMarkPacked('<tag>')` to mark the batch as transferred; it refuses a wrong tag. To transfer everything again, use `__gptPackAll({ all: true })`.
3. **Do not use the clipboard** (tested): `navigator.clipboard` is refused, and `execCommand('copy')` only works on a real click by the user. Pushing 12 MB at once also froze the page and lost all the data.
4. **Do not open a localhost receiver** or use any other way around security features (rule 7).

## Windows: Claude Desktop is an MSIX app (tested 2026-12-13)
Claude Desktop for Windows is installed as an MSIX package. Every command it runs on the computer through the bridge runs inside that package's container, and Windows silently redirects whatever the container writes to `%APPDATA%` into the package's private folder `%LOCALAPPDATA%\Packages\<package>\LocalCache\Roaming\`.

Tested 2026-12-14: a shell started through the bridge (Claude → cmd → node → PowerShell) reports **no package identity** (`GetCurrentPackageFullName` says "not packaged"), yet a file it writes to `%APPDATA%` lands in `Claude_…\LocalCache\Roaming\`, and inside the container both copies show up as one merged `%APPDATA%`. So asking Windows "am I packaged?" does not detect this; `doctor` writes a tiny probe file instead, removes it at once, and reports the result as `appdata_redirected`.

What this does to `nlm` when it is installed from Claude (`uv tool install …`):
- The tool environment lands in `…\LocalCache\Roaming\uv\tools\notebooklm-mcp-cli\`, while `~\.local\bin\nlm.exe` (not under `AppData`) stays on the real disk. `nlm.exe` is a small launcher with the path `%APPDATA%\uv\tools\notebooklm-mcp-cli\Scripts\python.exe` written into it.
- Inside Claude that path resolves (the container redirects it), so everything works. Anywhere else on the same computer (Antigravity, a normal PowerShell, another agent) the path does not exist, and `nlm` fails with `uv trampoline failed to canonicalize script path`.
- The Google sign-in is stored in `~\.notebooklm-mcp-cli\`, which is outside `AppData`, so it is shared and nobody needs to sign in again.

What to do:
- **Standard step on Windows (also for users who only use Claude)**: before the first sync, ask the user to open a normal PowerShell window themselves (Start menu → PowerShell) and install `nlm` there; `doctor`'s `fix_nlm` gives the exact command when `appdata_redirected` is set. Nothing the agent runs can do this for them: every process it starts is redirected (tested). Installed that way, `nlm` lives on the real disk, works for every agent on the computer, and survives Claude being reset or uninstalled (which empties `LocalCache`). Claude still reaches it through the merged view (inferred from the probe above; not yet tested on a computer without a private copy). This costs the user one or two pasted lines, once.
- macOS / Linux: Claude Desktop is not MSIX there, so none of this applies; the agent installs `nlm` as usual after asking.
- If it was already installed through Claude, `doctor` reports `nlm_cause` and `fix_nlm` when run elsewhere. The fix (copying the folder to the real `%APPDATA%`, or a junction) **must be run outside Claude**: run from Claude's own shell, the writes are redirected back into the private copy and nothing changes on the real disk (inferred, consistent with the tests above). Never reinstall with `--force` and never refresh the sign-in for this error.
- **Lesson for diagnosing**: what Claude's bridge shell sees in `%APPDATA%` is the container's view, not the real disk. Before concluding that a file exists or is missing, check from outside the container too.

## Install
Zip the whole `notebooklm-chat-sync` folder (or use the `.skill` file) and upload it in Claude's Skills settings. Claude Code: put it at `~/.claude/skills/notebooklm-chat-sync/`.

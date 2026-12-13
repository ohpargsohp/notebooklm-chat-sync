# Platform: the agent runs directly on the user's computer (Antigravity, ChatGPT Work local, Claude Code, Codex…)

**When to read this**: your shell is the user's own computer (`doctor` reports their OS and home folder) and there is no separate "computer bridge" tool.
This is simpler than the Claude cloud: **no chunked return, and no writing files from the cloud back to the computer**. The script downloads its own result file and Python reads it directly.

## Capability map
| Capability named in SKILL.md | What to use here |
|---|---|
| Run commands on the user's computer | The platform's own terminal / command tool |
| Run JS in a signed-in page | The platform's browser tool, if it can run custom JS in a page **where the user is signed in**; otherwise ask the user to paste the script into the Console themselves (option B below) |
| Get the file from the browser to Python | The script downloads it → `python claude_sync.py find-download <source>` |
| Ask the user | The platform's question UI; if there is none, ask in plain text and wait for the answer |
| Schedule a follow-up check | Use the platform's scheduling feature if it has one (facts only; see rule 16). If not, tell the user: "Come back later and say 'check the upload progress', and I'll run `bg-status`." |
| Classification review | `build_review_xlsx.py` produces an xlsx. Ask the user to open it in Excel / Numbers / LibreOffice / Google Sheets, make changes in the 改成 ("change to") column, and save it back as xlsx; then run `python build_review_xlsx.py --read <review.xlsx> classification.json` to read the changes back |

## Fetching
1. `python claude_sync.py snippet <claude|chatgpt|gemini> --auto-download`
   → writes `<root>/scratch/<source>_snippet_ready.js` (already filled in with what has been uploaded before, wrapped in `{ }`, and set to download its own result when finished).
2. Run the whole content of that file in a page **where the user is signed in**, in one of two ways:
   - **A. The platform's browser tool can run JS in a signed-in page**: have it run the whole file. If possible, read `status` on `window.__cl` / `__gpt` / `__gem` afterwards to follow progress.
   - **B. It can't (or the user prefers to do it themselves)**: ask the user to paste it. Walk them through it in plain words:
     1. Open claude.ai / chatgpt.com / gemini.google.com in their usual Chrome (or Edge) and make sure they are signed in.
     2. Open `<source>_snippet_ready.js`, select all, and copy.
     3. In that tab press F12 → the "Console" tab. The first time code is pasted, Chrome asks you to type `allow pasting` and press Enter.
     4. Paste and press Enter. Keep the tab open.
     5. It is done when the Console shows `[sync] 已下載 …` ("downloaded"). If it shows `[sync] 沒有下載：error…` ("not downloaded"), ask the user to paste that line to you (and follow "When the site changes" in `sources.md`).
     - To check first that the script works for this account: generate it with `snippet … --selftest-only`, then type `window.__gem.status` (or `__cl`, `__gpt`) in the Console and check that it says `selftest-passed`.
3. Wait for it to finish. A small incremental run takes a few minutes; many ChatGPT chats get rate-limited and can take several hours (the script rests and resumes by itself; see `sources.md`).
4. `python claude_sync.py find-download <source>`: finds the newest file in the Downloads folder, copies it to `<root>/exports/<source>/`, compares SHA256 and tells you the next command. If nothing is found, the download may not be finished yet, or the browser saves somewhere else: point it there with `--dir <folder>`.
5. Continue with the shared workflow in SKILL.md (convert → lint → plan → classification review → upload).

**Safety note (explain this to the user)**: the script uses the site's own internal API to read the user's own chats in their own browser, under their own sign-in, and saves the result only as a file on their computer; nothing is sent anywhere else. The script is a plain, readable text file the user can open and inspect first.

## Platform notes (untested items are marked; on first use run the smoke test in SKILL.md Step 0, item k)
### Google Antigravity
- Install location: project level `<project>/.agents/skills/notebooklm-chat-sync/` (older versions also read `.agent/skills/`). The official docs are inconsistent about the global location: both `~/.gemini/antigravity/skills/` and `~/.gemini/config/skills/` have appeared. **How to verify**: after installing, ask the agent "list the skills you can use" and check that `notebooklm-chat-sync` appears.
- Install with the skills CLI (tested 2026-12-13, Windows, skills CLI 1.10.1): `npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` put the whole folder (including `scripts/` and `references/`) in `~/.gemini/config/skills/`, and a new Antigravity conversation listed the skill. Use `--copy` on Windows (links into the skills folder are reported not to work there). Without `-g` it installs into the current folder.
- If `nlm` fails with `uv trampoline failed to canonicalize script path`, it was most likely installed through Claude Desktop on Windows (see `platform-claude.md`, "Windows: Claude Desktop is an MSIX app") and `doctor` says what to do. It is not a sign-in problem: do not refresh the sign-in or reinstall with `--force` (tested 2026-12-13).
- Browser: the `/browser` subagent drives a local Chrome and can run custom JS in a page, but by default asks the user to approve each run (the Browser JavaScript Execution Policy setting). The Chrome it opens may not have the user's sign-ins (inferred): if self-test item 1 (sign-in) fails, use option B.

### ChatGPT Work (ChatGPT desktop)
- **Only Local mode works**: cloud Work and the web app cannot reach the user's computer, files or nlm, so this skill cannot run there; tell the user directly.
- Install: in the desktop app, Skills → Create → Upload from your computer (whether it accepts a zip or a folder is untested). Codex CLI's user-level location is `~/.agents/skills/`.
- Browser: the Chrome plugin uses the user's regular Chrome; whether it can run arbitrary page JS is untested. If it can't, use option B.

### Claude Code / Claude desktop in local mode
- The shell is the user's computer, so follow this file. Claude in Chrome can run JS in the user's real Chrome, and downloads work too (inferred).

### Other tools that support Agent Skills (Codex CLI, Gemini CLI, Cursor…)
- As long as they can run commands on the user's computer, follow this file; for the browser step, option B always works.

## Not supported
Environments with no way to run commands on the user's computer (plain chat, web apps, agents that run in the cloud) cannot run this skill: nlm and the Google sign-in are on the user's computer. Tell the user plainly and suggest a desktop agent that can run locally.

# Platform: the agent runs directly on the user's computer (Antigravity, ChatGPT Work local, Claude Code, Codex…)

**When to read this**: your shell is the user's own computer (`doctor` reports their OS and home folder) and there is no separate "computer bridge" tool.
This is simpler than the Claude cloud: **no chunked return, and no writing files from the cloud back to the computer**. The script downloads its own result file and Python reads it directly.

## Capability map
| Capability named in SKILL.md | What to use here |
|---|---|
| Run commands on the user's computer | The platform's own terminal / command tool |
| Run JS in a signed-in page | The platform's browser tool, if it can run custom JS in a page **where the user is signed in** (option A); otherwise Chrome DevTools MCP if the agent can add MCP servers (option A2); otherwise the user pastes the script into the Console (option B) |
| Get the file from the browser to Python | The script downloads it → `python claude_sync.py find-download <source>` |
| Ask the user | The platform's question UI; if there is none, ask in plain text and wait for the answer |
| Schedule a follow-up check | Use the platform's scheduling feature if it has one (facts only; see rule 16). If not, tell the user: "Come back later and say 'check the upload progress', and I'll run `bg-status`." |
| Classification review | `build_review_xlsx.py` produces an xlsx. Ask the user to open it in Excel / Numbers / LibreOffice / Google Sheets, make changes in the "Change to" (改成) column, and save it back as xlsx; then run `python build_review_xlsx.py --read <review.xlsx> classification.json` to read the changes back |

## Fetching
1. `python claude_sync.py snippet <claude|chatgpt|gemini> --auto-download`
   → writes `<root>/scratch/<source>_snippet_ready.js` (already filled in with what has been uploaded before, wrapped in `{ }`, and set to download its own result when finished).
2. Run the whole content of that file in a page **where the user is signed in**, in one of two ways:
   - **A. The platform's browser tool can run JS in a signed-in page**: have it run the whole file. If possible, read `status` on `window.__cl` / `__gpt` / `__gem` afterwards to follow progress.
   - **A2. The agent can add MCP servers**: drive Chrome through Chrome DevTools MCP; see "Option A2" below. Fully automatic in mode 2.
   - **B. Neither works (or the user prefers to do it themselves)**: ask the user to paste it. Walk them through it in plain words:
     1. Open claude.ai / chatgpt.com / gemini.google.com in their usual Chrome (or Edge) and make sure they are signed in.
     2. Open `<source>_snippet_ready.js`, select all, and copy.
     3. In that tab press F12 → the "Console" tab. The first time code is pasted, Chrome asks you to type `allow pasting` and press Enter.
     4. Paste and press Enter. Keep the tab open.
     5. It is done when the Console shows `[sync] downloaded …`. If it shows `[sync] NOT downloaded: error…`, ask the user to paste that line to you (and follow "When the site changes" in `sources.md`).
     - To check first that the script works for this account: generate it with `snippet … --selftest-only`, then type `window.__gem.status` (or `__cl`, `__gpt`) in the Console and check that it says `selftest-passed`.
3. Wait for it to finish. A small incremental run takes a few minutes; many ChatGPT chats get rate-limited and can take several hours (the script rests and resumes by itself; see `sources.md`).
4. `python claude_sync.py find-download <source>`: finds the newest file in the Downloads folder, copies it to `<root>/exports/<source>/`, compares SHA256 and tells you the next command. If nothing is found, the download may not be finished yet, or the browser saves somewhere else: point it there with `--dir <folder>`.
5. Continue with the shared workflow in SKILL.md (convert → lint → plan → classification review → upload).

## Option A2: Chrome DevTools MCP (any local agent that can add MCP servers)
Chrome DevTools MCP (`chrome-devtools-mcp`, by the Chrome team) gives the agent an `evaluate_script` tool that runs a function in a Chrome page. It needs Node.js (`npx`) and Chrome 144 or newer. Generate the script in function form: `python claude_sync.py snippet <source> --auto-download --as-function` → the output gives `source_path` (the script, in the system temp folder, which this MCP server may always read) and a `poll_function`.

**Default: mode 2 with `--hold`** (see below): the agent opens and closes a sync-only Chrome by itself. In Antigravity use it without asking which mode to use. Setup, once: `python claude_sync.py sync-chrome --mcp-config` prints the MCP entry; ask the user before changing the MCP settings. Offer mode 1 only if the user prefers their everyday Chrome, and mode 3 only if the agent cannot leave a command running:

| | Mode 1: the user's own Chrome (`--autoConnect`) | Mode 2: a sync-only Chrome (`--browser-url`) |
|---|---|---|
| Sign-in | Already there (the user's everyday Chrome) | The user signs in once in that window; it is kept |
| Per run | **Chrome asks the user to allow every new debugging connection.** This prompt is a Chrome security feature: never try to avoid it | No prompt: fully automatic |
| What the agent can reach while connected | Every tab and site in the user's everyday Chrome (bank, work…) | Only that profile, which holds just the AI sites |
| Risk | Low: each connection needs the user's click | While the sync Chrome runs, any program on this computer can control it. Use that profile for syncing only, and stop it afterwards |

**Mode 1 setup**: in Chrome open `chrome://inspect/#remote-debugging` and enable it; MCP server args `["chrome-devtools-mcp@1.17.0", "--autoConnect"]`. Tested 2026-12-13 (Antigravity, Windows): the server found Chrome and then waited for the user's click; a connection attempt times out after about 60 seconds if nobody clicks "Allow" (the dialog can be hidden behind other windows).

**Mode 2 setup** (Chrome refuses remote debugging on the user's default profile, so this uses a separate one):
1. `python claude_sync.py sync-chrome` starts Chrome with the profile `<root>/chrome-sync-profile` and remote debugging on `127.0.0.1:9222` (`--port` to change), and prints the MCP args `["chrome-devtools-mcp@1.17.0", "--browser-url=http://127.0.0.1:9222"]`.
2. First time only: the user signs in to gemini.google.com / chatgpt.com / claude.ai **in that window, themselves**. Do not type passwords for them. If a site shows a human check, the user solves it; never try to get around it (rule 7).
3. Each run: `sync-chrome` (reuses a running one) → steps below → `python claude_sync.py sync-chrome --stop`.
4. **Check that the Chrome survived your command**: run `sync-chrome --status` as a separate command (it only looks, it never starts anything). If it does not report `"running": true`, this agent closes every program its terminal started once the command ends, even detached ones (tested: Antigravity on Windows, 2026-12-16; the same thing kills `bg` jobs there). Then use **`--hold`** below. Only if neither that nor mode 3 works, run `sync-chrome --launcher-only` and ask the user to **double-click** the file it reports (`<root>/sync/start-sync-chrome.cmd` on Windows, `.command` on macOS, `.sh` on Linux), or run it in a normal terminal; started that way it does not belong to the agent. Do not try other ways to escape the agent's process control (scheduled tasks, WMI and the like): it is the host app's decision (rule 7).

**Mode 2 with `--hold`: the default** (2.13; nothing to double-click, also in agents that close what a command started when the command ends; tested in Antigravity on Windows, 2027-01-01):
1. Run `python claude_sync.py sync-chrome --hold` in the terminal **without waiting for it to end** (start it as a background / long-running command of the agent's own terminal tool). The port must be the one in the MCP server's `--browser-url`: 9222 unless `sync_chrome_port` in `policy.json` or `--port` says otherwise. The command prints `"running": true` and then stays open on purpose: the Chrome belongs to it, so it is not closed while it runs. This stays inside the agent's process control; it does not escape it.
2. Check with `sync-chrome --status` in a separate command, then do the steps below for each source.
3. When all sources are fetched and downloaded: `python claude_sync.py sync-chrome --stop`. The Chrome closes and the first command ends by itself with `SYNC CHROME ENDED`. It also ends when the user closes the window, or after 120 minutes (`--minutes`).
4. If it says another Chrome has the sync profile open, ask the user to close that window. If the agent cannot leave a command running, use mode 3 or the launcher (double-click) instead.
5. If a site shows a human check, the user solves it in that window; never try to get around it (rule 7).

**Mode 3: the MCP server starts the sync Chrome itself** (2.9.6; the fallback when the agent cannot leave a command running):
1. `python claude_sync.py sync-chrome --mcp-config` prints this entry under `fallback_mode_3`: `npx -y chrome-devtools-mcp@1.17.0 --userDataDir=<root>/chrome-sync-profile`. Put it in the agent's MCP settings in place of `--browser-url` / `--autoConnect` (in Antigravity: `mcp_config.json`; ask the user before changing it), then reload the MCP servers.
2. Nothing to start on each run: Chrome opens with that profile the first time a browser tool is used. It belongs to the MCP server, which the agent app starts and keeps running, not to a terminal command, so it is not closed when a command ends (tested in Antigravity on Windows, 2026-12-31: started by the MCP server, still open minutes later across several commands).
3. Same profile as mode 2, so a profile already signed in there stays signed in. If it is not signed in, the user signs in in the window that opens. Some sites refuse to sign in to a browser started by automation tools: then the user signs in once through the launcher (`sync-chrome --launcher-only`), closes that window, and mode 3 reuses the sign-in. On macOS / Linux the printed entry also has two `--ignoreDefaultChromeArg` options, so that both use the same key store and the sign-in can be read (checked on Linux, not yet on a real Mac). Never work around a site's sign-in check (rule 7).
4. One profile can be open in only one Chrome: do not run the launcher's Chrome and mode 3 at the same time.
5. A site may show a human check in this Chrome because a program started it (seen on claude.ai, 2026-12-31, after it had worked earlier the same day). The user can solve it there. If it keeps coming back, use mode 2 (`--hold`) for that site, where the user can complete the check in an ordinarily started Chrome. Never change options to hide that a program controls the browser.

**Run (all modes)**: open or select a tab on the source site (`new_page` / `select_page`) → `evaluate_script` with **`sourcePath` = `source_path`** and the tab's `pageId` (it returns `started …` at once and keeps working in the page) → every 30–60 s `evaluate_script` with `poll_function` until `status` starts with `done`, `paused` or `error` (stop on `error` and follow "When the site changes" in `sources.md`) → `find-download <source>`. **Do not open the script file or paste it into the call**: it lists every chat already uploaded (83 KB on the author's ledger), so passing the path saves tens of thousands of tokens per run. Only if the tool has no `sourcePath` parameter, pass the file's content as the function. Do not return the data through the tool: an export can be over 10 MB, so the script downloads it. If `find-download` finds nothing, ask where that Chrome saves downloads and pass `--dir`.

Status: Mode 1 connection tested up to the permission prompt; `--as-function` and `sync-chrome` tested on Linux with stubs (2026-12-14). Mode 3 tested on a real account (Antigravity, Windows, 2026-12-31): Chrome opened with the sync profile, the Claude sign-in was still valid, and new chats were fetched and downloaded. `sourcePath` tested with Chrome DevTools MCP 1.17.0 on Linux (2026-12-31).

**Safety note (explain this to the user)**: the script uses the site's own internal API to read the user's own chats in their own browser, under their own sign-in, and saves the result only as a file on their computer; nothing is sent anywhere else. The script is a plain, readable text file the user can open and inspect first.

## Platform notes (untested items are marked; on first use run the smoke test in SKILL.md Step 0, item k)
### Google Antigravity
- Install location: project level `<project>/.agents/skills/notebooklm-chat-sync/` (older versions also read `.agent/skills/`). The official docs are inconsistent about the global location: both `~/.gemini/antigravity/skills/` and `~/.gemini/config/skills/` have appeared. **How to verify**: after installing, ask the agent "list the skills you can use" and check that `notebooklm-chat-sync` appears.
- Install with the skills CLI (tested 2026-12-13, Windows, skills CLI 1.10.1): `npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` put the whole folder (including `scripts/` and `references/`) in `~/.gemini/config/skills/`, and a new Antigravity conversation listed the skill. Use `--copy` on Windows (links into the skills folder are reported not to work there). Without `-g` it installs into the current folder.
- If `nlm` fails with `uv trampoline failed to canonicalize script path`, it was most likely installed through Claude Desktop on Windows (see `platform-claude.md`, "Windows: Claude Desktop is an MSIX app") and `doctor` says what to do. It is not a sign-in problem: do not refresh the sign-in or reinstall with `--force` (tested 2026-12-13).
- **Programs started from its terminal do not outlive the command** (tested 2026-12-13 and 2026-12-16, Windows): the `bg` smoke test stayed `died` (its `doctor` never finished), and a `sync-chrome` Chrome was closed as soon as the command ended. So in Antigravity: run uploads in the foreground in batches (`upload … --limit 50`, rerun until nothing is left; already uploaded chats are skipped), and for the sync-only Chrome use mode 2 with `--hold`, the default here (tested 2027-01-01: Chrome opened, Claude chats fetched, a continued chat replaced in NotebookLM, Chrome closed). If the MCP setting still says `--userDataDir` (mode 3), offer once to change it to `--browser-url`. Mode 1 (`--autoConnect`) is not affected, because it attaches to the user's own Chrome.
- Browser (tested 2026-12-13, Antigravity app on Windows): its built-in browser uses a separate profile without the user's sign-ins, and its browser agent cannot run custom JS in a page, so option A does not work there. Use option A2 (the Antigravity app can add MCP servers and picked up `chrome-devtools-mcp` without a restart) or option B. The Antigravity IDE documents a "Browser JavaScript Execution" setting that asks before each run; that variant is untested.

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

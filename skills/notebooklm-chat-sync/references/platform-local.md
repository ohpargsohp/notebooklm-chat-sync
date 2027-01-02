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
     5. It is done when the Console shows `[sync] downloaded …`. If it shows `[sync] NOT downloaded: error…`, ask the user to paste that line to you (and read `references/site-changed.md`).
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

**Mode 1 setup**: in Chrome open `chrome://inspect/#remote-debugging` and enable it; MCP server args `["chrome-devtools-mcp@1.17.0", "--autoConnect"]`. Connection attempts time out after ~60 seconds if nobody clicks "Allow" (the dialog can hide behind other windows).

**Mode 2 setup** (Chrome refuses remote debugging on the user's default profile, so this uses a separate one):
1. `python claude_sync.py sync-chrome` starts Chrome with the profile `<root>/chrome-sync-profile` and remote debugging on `127.0.0.1:9222` (`--port` to change), and prints the MCP args `["chrome-devtools-mcp@1.17.0", "--browser-url=http://127.0.0.1:9222"]`.
2. First time only: the user signs in to gemini.google.com / chatgpt.com / claude.ai **in that window, themselves**. Do not type passwords for them. If a site shows a human check, the user solves it; never try to get around it (rule 7).
3. Each run: `sync-chrome` (reuses a running one) → steps below → `python claude_sync.py sync-chrome --stop`.
4. **Check that the Chrome survived your command**: run `sync-chrome --status` as a separate command (it only looks, never starts anything). If it does not report `"running": true`, this agent closes child processes when a command ends (e.g. Antigravity on Windows) — use **`--hold`** below. Only if neither `--hold` nor mode 3 works, run `sync-chrome --launcher-only` and ask the user to **double-click** the generated launcher (`start-sync-chrome.cmd` / `.command` / `.sh`), or run it in a normal terminal. Never use scheduled tasks, WMI, or similar to escape the host app's process control (rule 7).

**Mode 2 with `--hold`: the default**:
1. Start `python claude_sync.py sync-chrome --hold` as a background / long-running terminal command **without waiting for it to end**. Port must match `--browser-url` (default `9222`, override via `policy.json` `sync_chrome_port` or `--port`). It prints `"running": true` and stays alive so the Chrome stays open within the agent's process control.
2. Confirm with `sync-chrome --status` in a separate command, then fetch each source below.
3. Once all sources are downloaded, run `python claude_sync.py sync-chrome --stop`. Chrome closes and the first command exits cleanly with `SYNC CHROME ENDED` (also exits if the user closes Chrome or after 120 minutes / `--minutes`).
4. If another Chrome holds the sync profile, ask the user to close it. If the agent cannot keep a command running, fall back to mode 3 or the double-click launcher.
5. If a site shows a human check, the user solves it in that window; never try to bypass it (rule 7).

**Mode 3: the MCP server starts the sync Chrome itself** (fallback when the agent cannot keep a command running):
1. `python claude_sync.py sync-chrome --mcp-config` prints `fallback_mode_3`: `npx -y chrome-devtools-mcp@1.17.0 --userDataDir=<root>/chrome-sync-profile`. Ask the user before updating MCP settings (e.g. `mcp_config.json`), then reload MCP servers.
2. Chrome launches automatically on the first browser tool call and stays open across commands because it belongs to the MCP server.
3. Reuses the same `<root>/chrome-sync-profile` as mode 2. If a site refuses sign-in inside an automated browser, have the user sign in once via `sync-chrome --launcher-only`, close that window, and let mode 3 reuse the session (on macOS/Linux the printed config adds `--ignoreDefaultChromeArg` flags for keystore compatibility). Never work around sign-in checks (rule 7).
4. One profile can only be open in one Chrome at a time: never run the launcher Chrome and mode 3 concurrently.
5. If a site repeatedly shows a human check because Chrome was launched by MCP automation, switch to mode 2 (`--hold`) for that site. Never alter flags to hide automation.

**Run (all modes)**: open or select a tab on the source site (`new_page` / `select_page`) → `evaluate_script` with **`sourcePath` = `source_path`** and the tab's `pageId` (returns `started …` immediately while working in-page) → poll every 30–60 s with `poll_function` until `status` starts with `done`, `paused`, or `error` (stop on `error` and read `references/site-changed.md`) → `find-download <source>`. **Do not open or inline the script file**: it contains all known chat IDs, so `sourcePath` saves tens of thousands of tokens per run (inline only if the MCP tool lacks `sourcePath`). Never return export JSON through the tool (exports can exceed 10 MB; let the script download). If `find-download` misses the file, pass `--dir`.

**Safety note (explain this to the user)**: the script uses the site's own internal API under the user's own sign-in and saves only to a local file; nothing is sent elsewhere, and the script is readable plain text.

## Platform notes (full test history in `references/testing.md`; on first use run Step 0, item k)
### Google Antigravity
- Install location: project level `<project>/.agents/skills/notebooklm-chat-sync/`; global install with `npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` places the skill in `~/.gemini/config/skills/` (use `--copy` on Windows; verify by asking the agent to list available skills).
- If `nlm` fails with `uv trampoline failed to canonicalize script path`, or `doctor` reports `warn_nlm_duplicate_msix`, read **`references/host-env.md`** and run `python claude_sync.py setup-nlm` → close Claude Desktop → `setup-nlm --apply --clean-old` in a normal PowerShell. Do not refresh Google sign-in for this error.
- **Terminal child processes end when the command finishes** (so `bg` jobs and detached `sync-chrome` are terminated): run uploads in the foreground in batches (`upload … --limit 50`, rerunning until done), and use mode 2 with `--hold` for sync Chrome (if MCP still uses `--userDataDir`, offer once to switch to `--browser-url`). Mode 1 (`--autoConnect`) is unaffected.
- Browser: Antigravity's built-in browser uses a separate profile without user sign-ins and cannot execute arbitrary page JS (option A does not apply). Use option A2 (`chrome-devtools-mcp`) or option B.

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

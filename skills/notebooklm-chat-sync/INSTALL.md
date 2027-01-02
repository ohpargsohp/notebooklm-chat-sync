# notebooklm-chat-sync: installation guide (for people)

Syncs your Claude, ChatGPT, Gemini and local Antigravity chat history into NotebookLM notebooks, sorted by category. Later runs upload only new chats, and chats you have continued since are replaced with their new version. Before anything is uploaded, the categories are shown to you as a spreadsheet to confirm.

A Traditional Chinese version of this guide is in `INSTALL-TW.md`.

## What you need
- A desktop AI agent that **can run commands on your computer**: Claude desktop or Claude Code, Google Antigravity, ChatGPT desktop's Work (local mode), Codex, and so on.
  Web apps, plain chat and agents that run in the cloud **will not work**: the upload tool and your Google sign-in live on your computer.
- Python 3.10 or newer (if it is missing, the agent will ask before installing it).
- nlm (`notebooklm-mcp-cli`): a third-party command-line tool for NotebookLM that uses your own Google sign-in (the agent will ask before installing it). **Windows with multiple agents (e.g. Claude Desktop + Antigravity)**: run `python <skill>/scripts/chat_sync.py setup-nlm --apply --clean-old` in a normal PowerShell window (after closing Claude Desktop) so `nlm` and its Python 3.12 live outside `AppData` (`~/.local/uv-tools` & `~/.local/uv-python`) and are shared cleanly by every AI app without MSIX shadow conflicts.
- openpyxl (a Python package, for the review spreadsheet). The agent checks for it and asks before installing: `python -m pip install --user openpyxl`.
- Chrome or Edge, signed in to claude.ai / chatgpt.com / gemini.google.com (not needed if you only sync local Antigravity transcripts).

## Install
The folder must be named `notebooklm-chat-sync`, with `SKILL.md` directly inside it.

| Platform | How to install |
|---|---|
| Claude desktop | Zip the whole folder and upload it in Claude's Skills settings |
| Claude Code | Put it at `~/.claude/skills/notebooklm-chat-sync/` |
| Google Antigravity | Put it in your project at `.agents/skills/notebooklm-chat-sync/`. To make it available in every project, put it in the global skills folder (the official docs have shown both `~/.gemini/antigravity/skills/` and `~/.gemini/config/skills/`; use whichever your version reads) |
| ChatGPT desktop (Work) | Skills → Create → Upload from your computer; use it in Work's Local mode |
| Codex CLI | Put it at `~/.agents/skills/notebooklm-chat-sync/` |
| Other tools that support Agent Skills | Put it in that tool's skills folder |

Once installed, ask the agent "list the skills you can use" and check that `notebooklm-chat-sync` is there.

**Updating**: install the new version the same way, then tell the agent "check that the sync scripts are up to date". It compares every script in your data folder with the new skill and copies the newer ones; your ledger and settings are kept.

## First run
Tell the agent: "sync my ChatGPT chats to NotebookLM" (or Claude, or Gemini). It will:
1. Check the environment (Python, nlm, NotebookLM sign-in) and ask you before installing anything that is missing.
2. Ask whether chats from different AIs should share one set of notebooks or each get their own, and which categories to use (it starts from a generic example).
3. Produce a browser script. If the agent's browser tool can run it, the agent does; if not, it shows you how to paste it into your browser's Console (F12) yourself.
4. Show you the categories in a spreadsheet, and upload only after you approve.
5. Always ask you before deleting any old version of a source.

## Safety and privacy
- The browser script uses each site's own internal API to read **your own** chats in **your own browser, under your own sign-in**. The script is plain text, so you can open and read it first. The skill runs no server of its own and sends nothing anywhere except to the chat site and your NotebookLM.
- **What leaves your computer, and where it goes** (the same table is in the README under "Privacy and safety"):

| Step | What is sent | Where |
|---|---|---|
| Fetch | Requests for your own chats | The chat site itself (claude.ai, chatgpt.com, gemini.google.com) |
| Moving the export to your computer | **Claude Desktop: the whole export** (chunked transfer). Local agents: nothing, the browser saves the file directly | Claude Desktop: Claude's cloud workspace. Local agents: stays on your computer |
| Classification | Each chat's title and your first message; for unclear titles, the first two turns | The AI service behind your agent (for example Anthropic, Google or OpenAI) |
| Checking uploads | The text of a few uploaded sources (the 3-chat spot check), titles in the review sheet and reports | The AI service behind your agent |
| Upload | The full text of each chat | Your own Google NotebookLM |
| Ledger, exports, settings | Stay in your data folder | Your computer |

- So "no sync server in between" is true; "nothing ever passes through a cloud service" is not. Chats marked to skip in the review sheet are not uploaded to NotebookLM, but by then the AI has already seen their title and first message. On Claude Desktop, use a local agent for the fetch step to keep the raw export off Claude's cloud.
- NotebookLM has no trash, so deletion is permanent. Every delete step in this skill needs your explicit consent, and the code itself refuses to delete without `--yes`.
- When a site changes, the script may stop working. It runs a self-test first and stops if anything fails, so it never uploads broken data.

## Where things are stored
- On first setup, the agent asks where you want to store your data folder — the default suggestion is `D:/NotebookLM-Chat-Sync` (Windows, on the first non-system drive) or `~/NotebookLM-Chat-Sync` (single-drive Windows / macOS / Linux). Your chosen path is saved automatically in `~/.notebooklm-chat-sync/config.json` so every agent finds it without environment variables (override anytime with `--root` or `CHAT_SYNC_ROOT`; existing `Data/Claude` folders continue to work automatically).
- Your ledger lives in `<data folder>/state/uploaded_ledger.json` (legacy `<data folder>/claude-chats-all/uploaded_ledger.json` is auto-detected), and your settings live in `<data folder>/sync/policy.json`.

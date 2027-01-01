<div align="center">

# NotebookLM Chat Sync

**Your Claude, ChatGPT and Gemini history as one searchable NotebookLM knowledge base — sorted by topic, updated incrementally, never duplicated.**

[![Release](https://img.shields.io/badge/release-v4.3.4-2ea44f)](https://github.com/ohpargsohp/notebooklm-chat-sync/releases)
[![Tests](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml/badge.svg)](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-cross--platform-6366f1)](skills/notebooklm-chat-sync/SKILL.md)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

**English** · [繁體中文](README-TW.md)

<img src="assets/demo.gif" width="860" alt="Three-second demo with sample data: the user asks the agent to sync; Claude, ChatGPT and Gemini fetch only new and updated chats; the user approves the proposed topics; the chats land in topic notebooks in NotebookLM with 15 added, 3 replaced and 0 failed">

<sub>Demo with sample data · [Install](#install) · [How it works](#how-it-works) · [Privacy](#privacy-and-safety) · [Full install guide](skills/notebooklm-chat-sync/INSTALL.md)</sub>

</div>

---

Your AI conversations are spread across three apps, and none of them can search or cite across the others. NotebookLM can, but importing hundreds of chats by hand is impractical, and re-importing creates duplicates.

**NotebookLM Chat Sync** is an [Agent Skill](https://agentskills.io) that hands the whole job to the desktop AI agent you already use. Say *"Sync my Gemini chats to NotebookLM"*: the agent fetches only what changed, proposes a topic for each chat, waits for your approval, uploads, and replaces outdated copies — with a local ledger so the next run picks up exactly where this one stopped.

## Highlights

| Feature | What you get |
| :--- | :--- |
| **Three AIs, one knowledge base** | Claude, ChatGPT and Gemini (including Gemini Canvas) go into topic notebooks — shared across AIs or kept separate, with your own category names in any language. The review sheet and source labels come in English and Traditional Chinese. |
| **Incremental, never duplicated** | Every chat is tracked by its ID in a local ledger. Later runs upload only new chats; a chat you continued replaces its old copy instead of adding a second one. |
| **AI proposes, you decide** | The agent suggests a topic for every new chat in `review.xlsx`. Nothing is uploaded until you confirm or edit the sheet. |
| **Clean sources** | Strips hidden web-UI markup and invisible citation characters, blocks dirty uploads with a built-in linter, and flags the same chat imported from two AIs. |
| **Fails loudly, not silently** | A self-test checks sign-in, endpoints and response fields before every fetch. If a site changes, the run stops instead of uploading broken or empty chats. |
| **Built for long runs** | Chats are checkpointed in the browser as they arrive, rate limits trigger an automatic back-off and retry, interrupted runs resume, and a lost ledger can be rebuilt from NotebookLM. |
| **Safe by default** | NotebookLM has no trash, so every delete is a dry run until you say yes and the command carries `--yes`. New copies are uploaded and verified before old ones are removed. |

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
  <img src="assets/architecture.svg" width="960" alt="Architecture. In your browser, under your own sign-in, a self-testing fetch script reads only new and changed chats from claude.ai, chatgpt.com and gemini.google.com. The data reaches your computer either through Claude's cloud in chunks (Claude Desktop) or by direct download (local agents), or from an official export zip. On your computer, claude_sync.py prepares the chats, compares them with the ledger, lets the agent propose topics for your approval, then uploads through nlm to topic notebooks in Google NotebookLM and replaces old copies only after your yes. Your agent's AI provider sees only titles and first messages, plus a three-chat spot check. A lost ledger can be rebuilt from NotebookLM.">
</picture>

1. **Fetch** — A browser script runs on each chat site under your own sign-in, self-tests first, and collects only new and changed chats. Claude and ChatGPT can also be read from their official data export.
2. **Prepare, plan and approve** — `claude_sync.py` converts every source to one format, cleans and lints it, compares it with the ledger, and builds a review sheet of proposed topics for you to approve.
3. **Upload and replace** — Three chats go first as a canary, then the rest in the background. Source counts are verified, and old copies are deleted only after your explicit yes.

The skill adapts to how your agent runs: **Claude Desktop** works through its cloud-to-computer bridge, while **local agents** (Antigravity, Claude Code, Codex…) download straight to disk. Details: [`platform-claude.md`](skills/notebooklm-chat-sync/references/platform-claude.md) · [`platform-local.md`](skills/notebooklm-chat-sync/references/platform-local.md).

## Supported environments

The skill needs a **desktop AI agent that can run commands on your computer**, because the NotebookLM tool (`nlm`) and your Google sign-in live there. Web chat and cloud-only agents cannot run it.

Support is reported honestly, per platform and per source:
✅ **end-to-end verified** on a real account (fetch → classify → upload → replace) ·
🟡 **partially tested** ·
⚪ **compatible by design, not yet tested**

| Agent | Claude | ChatGPT | Gemini | Notes |
| :--- | :---: | :---: | :---: | :--- |
| **Claude Desktop** (Windows) | ✅ | ✅ | ✅ | Install `nlm` from a normal terminal on Windows (Claude Desktop is an MSIX app) |
| **Google Antigravity** (Windows) | ✅ | ✅ | ✅ | In regular use. It opens and closes a sync-only Chrome by itself; uploads run in the foreground. ChatGPT: new chats fetched and uploaded with the v4.3.3 script; replacement shares the same code verified on Claude and Gemini |
| **Claude Code** | ⚪ | ⚪ | ⚪ | Same workflow as other local agents |
| **ChatGPT desktop (Work, local mode)** | ⚪ | ⚪ | ⚪ | Local mode only |
| **Codex CLI · Cursor · Gemini CLI** | ⚪ | ⚪ | ⚪ | Any tool that reads the Agent Skills format |

Real-account use so far has been on **Windows**. The scripts are also tested automatically on **Windows, macOS and Linux** for every change, with a stand-in for NotebookLM; on macOS and Linux nobody has reported a full run on a real account yet. Dates and details: [`testing.md`](skills/notebooklm-chat-sync/references/testing.md).

## Install

**You need** Python 3.10+, and Chrome or Edge signed in to the chat sites you want to sync. Your agent checks for the rest and asks before installing it:

| Tool | For | Install by hand |
| :--- | :--- | :--- |
| [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) (`nlm`) | Uploading to NotebookLM | `uv tool install --python 3.12 notebooklm-mcp-cli`, then `nlm login` to sign in with your Google account |
| `openpyxl` | The review spreadsheet | `python -m pip install --user openpyxl` |

Then add the skill to your agent:

| Agent | How |
| :--- | :--- |
| **Google Antigravity** | `npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` |
| **Other Agent Skills tools** | `npx skills add ohpargsohp/notebooklm-chat-sync` and pick your agent |
| **Claude Desktop** | Download `notebooklm-chat-sync.zip` from the [latest release](https://github.com/ohpargsohp/notebooklm-chat-sync/releases/latest) and upload it in Claude's Skills settings |
| **Claude Code** | Copy the [`skills/notebooklm-chat-sync`](skills/notebooklm-chat-sync) folder to `~/.claude/skills/notebooklm-chat-sync/` |
| **ChatGPT desktop (Work)** | Skills → Create → Upload, then use Work's local mode |

Check that it worked by asking your agent *"List the skills you can use"*. Full guide: [`INSTALL.md`](skills/notebooklm-chat-sync/INSTALL.md) · [繁體中文](skills/notebooklm-chat-sync/INSTALL-TW.md).

**Updating:** install again the same way, then tell your agent *"Check that the sync scripts are up to date"*. Your ledger and settings are kept.

> **Windows + Claude Desktop:** run the `uv tool install` command yourself in a normal PowerShell window. Anything Claude Desktop installs under `AppData` is visible only inside Claude; installed from a normal terminal, `nlm` works for every agent on the computer.

## Usage

Tell your agent:

> *Sync my ChatGPT chats to NotebookLM* &nbsp;(or Claude, or Gemini)

On the first run it checks your environment (`doctor`), asks whether different AIs should share notebooks, and agrees a category list with you (saved in `policy.json`). Every run after that:

1. fetches new and changed chats in your browser,
2. shows you the proposed topics in `review.xlsx`,
3. uploads after you approve — three first, then the rest,
4. asks before removing any outdated copy,
5. reports what was added, replaced and failed.

## Privacy and safety

The skill runs **no server of its own** and sends no telemetry. The scripts are plain, readable text. Your chat text does reach some cloud services, and this is exactly which ones:

| Step | What leaves your computer | Where it goes |
| :--- | :--- | :--- |
| Fetch | Requests for your own chats | The chat site itself |
| Export → computer | **Claude Desktop:** the whole export, in chunks · **Local agents:** nothing | Claude's cloud workspace · stays local |
| Classification | Title and your first message (first two turns if the title is unclear) | Your agent's AI provider |
| Upload check | The text of three uploaded chats; titles in the review sheet and reports | Your agent's AI provider |
| Upload | The full text of each approved chat | Your own Google NotebookLM |
| Ledger, exports, settings | Nothing | Your computer |

Chats you do not want in NotebookLM can be marked *skip* in the review sheet; by then the AI has already seen their title and first message. Skipped chats are remembered: they are not fetched again until you continue them. On Claude Desktop, running the fetch from a local agent keeps the raw export off Claude's cloud. To report a security issue or verify release provenance and SBOM, see [`SECURITY.md`](SECURITY.md).

## Limitations

- Syncs text and the currently shown branch of each chat. Images and attachments keep their file names only.
- Fetching uses each site's internal web API. A site redesign can break it; the self-test catches this before anything is uploaded. Please [report it](https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose): ask your agent for "the report I can post in an issue". It holds no chat titles, text or IDs.
- NotebookLM allows about 100 notebooks per account. The skill warns at 95 and stops creating new ones.
- Run syncs from one computer at a time. To switch, copy the data folder or run `rebuild-ledger`.
- **Terms of service:** Fetching reads your own signed-in chats through each site's web interface, and uploads use the unofficial `nlm` CLI. Check each provider's terms of service and use this only on your own accounts.

## Documentation

| Document | For |
| :--- | :--- |
| [`SKILL.md`](skills/notebooklm-chat-sync/SKILL.md) | The agent: the full workflow and ground rules |
| [`INSTALL.md`](skills/notebooklm-chat-sync/INSTALL.md) · [`INSTALL-TW.md`](skills/notebooklm-chat-sync/INSTALL-TW.md) | People: installation and first run |
| [`sources.md`](skills/notebooklm-chat-sync/references/sources.md) | How each site is read, and what to do when one changes |
| [`classification.md`](skills/notebooklm-chat-sync/references/classification.md) | Categories, notebook names and review rules |
| [`quality-checks.md`](skills/notebooklm-chat-sync/references/quality-checks.md) | The checks that keep sources clean |
| [`testing.md`](skills/notebooklm-chat-sync/references/testing.md) | What has been tested, where and when |
| [`adding-a-source.md`](skills/notebooklm-chat-sync/references/adding-a-source.md) | Adding another AI (for example Perplexity) |

<details>
<summary><b>Repository layout and development</b></summary>

```text
skills/notebooklm-chat-sync/
├── SKILL.md, INSTALL.md          agent instructions and human install guide (+ -TW versions)
├── references/                   platform guides, source notes, checks, test status
└── scripts/
    ├── claude_sync.py            core: doctor, plan, assign, upload, ledger, background jobs
    ├── chatgpt_sync.py           ChatGPT export / browser data → standard format
    ├── gemini_sync.py            Gemini browser data → standard format
    ├── *_snippet.js              self-testing browser scripts for each site
    ├── collect_chunks.py         reassembles chunked data (Claude Desktop)
    └── build_review_xlsx.py      the review spreadsheet
assets/                           README images; sources in assets/src/
tests/                            automatic tests; tests/fake_nlm stands in for NotebookLM
```

Run the tests (no account needed, nothing leaves your computer):

```bash
python -m pip install ./tests/fake_nlm openpyxl
python -m unittest discover -s tests
node --test tests/snippets.test.js
```

The README images are generated from code with sample data, so they can be redrawn after any change:

```bash
python assets/src/architecture.py   # architecture.svg + architecture-dark.svg
python assets/src/render_demo.py    # demo.gif (needs Playwright and ffmpeg)
```

</details>

## Credits and license

- Uploads to NotebookLM through [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli).
- Created by Gregory. Released under the [MIT License](LICENSE).
- Not affiliated with or endorsed by Anthropic, OpenAI or Google. Claude, ChatGPT, Gemini and NotebookLM are trademarks of their respective owners.

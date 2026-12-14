# NotebookLM Chat Sync

[![Release: v4.1.2](https://img.shields.io/badge/Release-v4.1.2-2ea44f.svg)](https://github.com/ohpargsohp/notebooklm-chat-sync/releases)
[![Agent Skills](https://img.shields.io/badge/Cross--Platform-Agent%20Skill-6366f1.svg)](skills/notebooklm-chat-sync/SKILL.md)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

> **Turn your scattered Claude, ChatGPT, and Gemini chat history into a single, searchable Google NotebookLM knowledge base — organized by topic and updated incrementally.**

A cross-platform **Agent Skill** (with built-in CLI tools) that lets your desktop AI agent fetch your past conversations, organize them into notebooks with your approval, and keep NotebookLM cleanly in sync over time.

> 📖 Guides: **[Install Guide (`INSTALL.md`)](skills/notebooklm-chat-sync/INSTALL.md)** · **[Agent Skill (`SKILL.md`)](skills/notebooklm-chat-sync/SKILL.md)** · **[繁體中文安裝指南 (`INSTALL-TW.md`)](skills/notebooklm-chat-sync/INSTALL-TW.md)**

---

## What It Can Do

- **Unify 3 AI Platforms in One Place**: Archive conversations from **Claude**, **ChatGPT**, and **Gemini** (including Gemini Canvas) into topic-based NotebookLM notebooks — either shared across AIs or separated by platform.
- **Sync Incrementally, Never Duplicate**: Tracks every conversation by ID so future runs upload **only new chats** and cleanly **replace updated chats** once you approve.
- **AI-Sorted, Human-Approved**: Your agent reads each new chat and proposes categories in an Excel spreadsheet (`review.xlsx`) with dropdowns — nothing is uploaded until you review and confirm.
- **Keep Sources Clean**: Automatically strips hidden web-UI markup and citation noise, flags cross-platform duplicates, and lets you safely remove duplicate copies one by one.
- **Run Unattended & Recover Easily**: Handles long uploads in the background while keeping your machine awake, resumes cleanly after interruptions, and can rebuild its local ledger directly from NotebookLM if ever lost.

---

## Supported Environments

This skill requires a **desktop AI agent that can run commands on your computer** (Windows, macOS, or Linux), because the NotebookLM upload tool (`nlm`) and your Google sign-in live locally.

| Environment | Supported | Notes |
| :--- | :---: | :--- |
| **Claude Desktop** | ✅ | Upload the skill folder as a `.zip` in Skills settings (with local computer access) |
| **Claude Code** | ✅ | Drop into `~/.claude/skills/notebooklm-chat-sync/` |
| **Google Antigravity** | ✅ | Project `.agents/skills/` or global skills folder |
| **ChatGPT Desktop (Work)** | ✅ | **Local mode only** (Skills → Create → Upload) |
| **Codex CLI / Cursor / Gemini CLI** | ✅ | Any local tool supporting the Agent Skills standard |
| **Web-only chat / Cloud-only agents** | ❌ | Cannot reach local files, `nlm`, or your local Google sign-in |

**Prerequisites**:
- **Python 3.10+** (Python 3.12 recommended)
- **[`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli)** (`nlm`) — your agent will ask before installing it if missing
- **Chrome or Edge** signed in to `claude.ai`, `chatgpt.com`, and/or `gemini.google.com` *(official data export `.zip` is also supported for Claude & ChatGPT)*

---

## Key Features

- **Cross-Platform Agent Skill (v4.1)**: Auto-detects whether your agent runs locally or via a cloud-to-desktop bridge and adapts transfer, download, and background jobs automatically.
- **Flexible Browser Automation (Built-in, Chrome DevTools MCP, or Console)**: Supports agent browser tools, automated fetching via **Chrome DevTools MCP** (with an isolated `sync-chrome` profile or `--autoConnect`), or a simple DevTools Console paste fallback.
- **Pre-Flight Self-Tests**: Verifies sign-in, endpoints, and response fields before fetching — stops loudly on website changes instead of uploading broken or empty chats.
- **Crash-Resilient Fetching**: Saves each chat to browser `IndexedDB` as it goes, slims large ChatGPT payloads on the fly, and automatically cools down and retries on HTTP 429 rate limits.
- **Quality & Duplicate Guardrails**: Built-in markup linter blocks dirty uploads automatically; cross-source duplicate detection catches chats imported across platforms; canary `--limit 3` mode lets you verify formatting before full batches.
- **Safe Replacement & Permanent-Delete Protection**: Uploads and verifies the new version first before queuing old sources; every deletion requires explicit user confirmation and `--yes`.
- **Customizable Policy (`policy.json`)**: Choose shared vs. per-AI notebooks, customize categories in any language, and define your own notebook-name prefixes.
- **Extensible**: Add new AI platforms (e.g., Perplexity) by following [`references/adding-a-source.md`](skills/notebooklm-chat-sync/references/adding-a-source.md).

---

## Architecture

The pipeline adapts automatically to how your desktop agent runs — **Cloud + Bridge** (Claude Desktop) vs. **Local Agent** (Google Antigravity, Claude Code, Codex CLI, ChatGPT Work Local) — and merges both paths into the same local sync engine:

```mermaid
flowchart TB
    subgraph Sources["1. Your AI Chat History"]
        direction LR
        CL["Claude (claude.ai)"]
        GPT["ChatGPT (chatgpt.com)"]
        GEM["Gemini (gemini.google.com)"]
    end

    subgraph CloudPath["Path A: Cloud + Computer Bridge (Claude Desktop)"]
        C1["In-App Browser JS\nSelf-Test + IndexedDB"]
        C2["Tagged Chunked Transfer\ncollect_chunks.py -> device_commit_files"]
        C1 --> C2
    end

    subgraph LocalPath["Path B: Local Desktop Agent (Antigravity / Claude Code / Codex / ChatGPT Work)"]
        L1["Chrome DevTools MCP (sync-chrome / --autoConnect)\nor DevTools Console Paste"]
        L2["Direct File Download\nclaude_sync.py find-download (No Chunking)"]
        L1 --> L2
    end

    subgraph Core["2. Shared Local Sync Engine (claude_sync.py)"]
        N1["Normalize, Lint & Dedup\nUnified JSON + Ledger Diff"]
        N2["AI Classify & Review\nreview.xlsx / In-Chat Sheets"]
        N3["Background Upload & Verify\nCanary -> Batch -> Safe Cleanup"]
        N1 --> N2 --> N3
    end

    subgraph Target["3. Google NotebookLM"]
        NB["Organized Notebooks\nSearchable · Cited · Always Up to Date"]
    end

    Sources --> CloudPath
    Sources --> LocalPath
    C2 --> N1
    L2 --> N1
    N3 --> NB
    NB -. "rebuild-ledger (Disaster Recovery)" .-> N1
```

### Claude Desktop vs. Local Agents (e.g., Google Antigravity)

| Aspect | Claude Desktop (Cloud + Bridge) | Local Agents (Antigravity / Claude Code / Codex) |
| :--- | :--- | :--- |
| **Execution Model** | Cloud agent bridged to your PC (Windows MSIX container) | Runs directly on your OS shell and filesystem |
| **Browser Extraction** | Built-in browser JS tool (cannot download directly) | **Chrome DevTools MCP** (`sync-chrome` / `--autoConnect`) or Console paste |
| **Data Transfer** | Gzip + Base64 chunked transfer → cloud reassembly → bridge writeback | Direct browser download → `find-download` (no chunking) |
| **Category Review** | `review.xlsx` or in-chat Sheets editing | Local `review.xlsx` → `build_review_xlsx.py --read` |
| **Install & Gotchas** | Upload `.zip` in Skills; install `nlm` in a normal terminal on Windows (MSIX isolation) | One-line `npx skills add ... --copy` (Antigravity) or drop into skills folder; zero MSIX issues |

---

## Quick Start

1. **Install the skill** into your desktop AI agent (see the full table in [`skills/notebooklm-chat-sync/INSTALL.md`](skills/notebooklm-chat-sync/INSTALL.md)).
2. **Verify discovery** by asking your agent:
   > *"List the skills you can use"* → confirm `notebooklm-chat-sync` appears.
3. **Run your first sync** by telling your agent:
   > *"Sync my ChatGPT chats to NotebookLM"* *(or Claude / Gemini)*

Your agent will walk you through environment setup (`doctor`), notebook preferences (`policy.json`), browser extraction, spreadsheet category approval, and background upload automatically.

---

## Safety & Privacy

- **100% Local Data Path**: Browser scripts read only your own chats under your own sign-in and save them directly on your computer — no third-party relay servers. All scripts are readable plain text.
- **Explicit Consent Before Deletion**: NotebookLM has no trash bin, so every delete command defaults to dry run and refuses to delete without your confirmation and `--yes`.
- **Notebook Limit Aware**: NotebookLM caps out at roughly **100 notebooks**; the tool warns and pauses creation at 95.
- **Single-Machine Ledger**: Avoid running syncs from two computers simultaneously; when switching machines, copy your data folder or run `rebuild-ledger`.

---

## Credits & License

- **Author**: Gregory
- **NotebookLM CLI**: Powered by [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli)
- **License**: Released under the [MIT License](LICENSE)

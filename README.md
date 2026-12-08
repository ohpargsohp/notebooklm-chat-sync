# NotebookLM Chat Sync

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/)
[![Claude Plugin](https://img.shields.io/badge/Claude-Plugin%20%2F%20Skill-D97757.svg)](.claude-plugin/plugin.json)

> **Turn your scattered Claude, ChatGPT, and Gemini chat histories into a unified, searchable Google NotebookLM knowledge base — incrementally, safely, and automatically.**
>
> 將分散在 **Claude、ChatGPT、Gemini** 的歷史對話，透過增量同步、AI 語意分類審核與防呆檢核機制，自動歸檔為 **Google NotebookLM** 個人知識庫的開源工具與 Claude Plugin / Skill。

---

## Why This Exists / 解決什麼痛點？

- **Google Takeout & manual copy-paste don't scale**：Google Takeout 會把 Gemini 對話拆散成零散提問，無法還原成完整聊天室；手動複製上百篇對話（含多回合與 Canvas 文件）耗時且容易漏掉。
- **One-off exporters ignore updates**：多數開源匯出工具只管「整包匯出」，無法追蹤哪些對話已上傳、哪些後來有續聊更新，更沒有安全換版與防誤刪機制。
- **Unofficial web APIs fail silently**：網頁內部端點改版時常不報錯、而是靜默回傳空內容或錯位欄位，導致誤以為「沒有新對話」。

**`notebooklm-chat-sync`** 用五段接力架構一次解決以上問題。

---

## Key Features / 核心特色

- **Multi-Platform Unified Schema（三平台統一格式）**
  - 支援 **Claude (`claude.ai`)**、**ChatGPT (`chatgpt.com`)**、**Gemini (`gemini.google.com`)**，並預留擴充介面可接入其他 AI 平台。
  - 所有來源統一轉為標準格式 `{id, name, updated_at, msgs, text}`，搭配 ID 前綴（`gem-`、`gpt-`、UUID）確保全域不撞號。
  - 自動將 Gemini Canvas HTML 轉為乾淨純文字，同一份 Canvas 多版本修訂僅保留最終版。
- **Pre-Flight Self-Test & Circuit Breakers（啟動前健檢與異常熔斷）**
  - 三家瀏覽器腳本皆將脆弱的端點代號與欄位索引集中在 `CFG` 區塊，改版時只需修改設定區。
  - 正式抓取前自動執行多項健檢（登入憑證、清單回應、ID 格式、時間區間、實讀抽驗問答，支援 `SELFTEST_ONLY = true` 單獨測試）。
  - 內建多道熔斷：清單數量暴跌、回覆版本指標（`chosen`）位移、Canvas 內容漏抓、或失敗率超過 20% 即立即停機不上傳。
- **Crash-Resilient Extraction & Safe Transfer（斷點續傳與無損搬運）**
  - 瀏覽器端每讀完一篇即寫入 `IndexedDB`，頁面卡死或重整重跑會自動續傳，不重抓已完成篇數。
  - 內建 `gzip + Base64` 帶批次標籤（`tag`）的分段回傳機制與原子寫檔（`os.replace`），克服內建瀏覽器封鎖下載與剪貼簿的限制，並以 SHA256 驗證完整性。
- **Human-in-the-Loop Classification（AI 語意分類 ＋ 人工確認）**
  - 跳脫容易誤判的關鍵字規則，由 AI 閱讀標題與首句進行語意分類，並透過 `build_review_xlsx.py` 產出含總覽與下拉選單的審核試算表，確認無誤後才執行上傳。
- **Ledger Tracking & Disaster Recovery（帳本記帳與災難重建）**
  - 本機帳本（`uploaded_ledger.json`）逐篇即時記錄，增量同步只處理 `NEW` 與 `CHANGED`。
  - **安全換版**：先上傳新版並核對來源數，確認成功才把舊版標為待刪；因為 NotebookLM 沒有垃圾桶，刪除前必先逐筆確認。
  - **可重建帳本（`rebuild-ledger`）**：每篇來源開頭保留「最後更新」與「原對話連結」錨點，就算本機帳本遺失，也能從 NotebookLM 反向完整重建。

---

## Architecture / 五段接力架構

```mermaid
flowchart LR
    S1["Stage 1: Browser Extract\nSelf-Test + IndexedDB"] --> S2["Stage 2: Transfer\nDownload / Tagged Chunks"]
    S2 --> S3["Stage 3: Normalize\nUnified JSON + Anchors"]
    S3 --> S4["Stage 4: Classify & Review\nAI + Excel Approval"]
    S4 --> S5["Stage 5: Upload & Ledger\nnlm CLI + Safe Replace"]
```

| Stage | Where It Runs | Scripts | What It Does |
| :--- | :--- | :--- | :--- |
| **1. Extract** | Logged-in Browser | `gemini_snippet.js`, `export_snippet.js`, `chatgpt_snippet.js` | Run pre-flight self-test, fetch only `NEW` + `CHANGED`, persist to IndexedDB |
| **2. Transfer** | Browser → Local Disk | `collect_chunks.py` | Reassemble tagged gzip+Base64 chunks, verify length/decompression, atomic write |
| **3. Normalize** | Local Machine | `gemini_sync.py`, `chatgpt_sync.py` | Convert raw payloads & Canvas HTML into unified standard JSON |
| **4. Classify** | AI Agent + Human | `build_review_xlsx.py`, `claude_sync.py assign` | Generate Excel review sheet with dropdowns; validate notebook assignments |
| **5. Upload** | Local Machine | `claude_sync.py` + `nlm` | Background upload, verify source counts, update ledger, safe old-source deletion |

---

## Repository Structure / 專案結構

```text
notebooklm-chat-sync/
├── .claude-plugin/
│   └── plugin.json                        # Claude Plugin manifest
├── skills/
│   └── notebooklm-chat-sync/
│       ├── SKILL.md                       # Complete Agent runbook, safety rules & recovery SOP
│       └── scripts/
│           ├── claude_sync.py             # Core CLI (doctor, init, rebuild-ledger, plan, assign, upload, pending, delete-pending)
│           ├── gemini_snippet.js          # Gemini extractor (v2.2: CFG, 9-point self-test, Canvas/chosen checks, IndexedDB)
│           ├── gemini_sync.py             # Gemini -> standard JSON converter
│           ├── export_snippet.js          # Claude extractor (v2.0: CFG, 7-point self-test, IndexedDB)
│           ├── chatgpt_snippet.js         # ChatGPT extractor (v1.1: CFG, 6-point self-test, IndexedDB)
│           ├── chatgpt_sync.py            # ChatGPT -> standard JSON converter
│           ├── collect_chunks.py          # Tagged chunk reassembler (v1.1)
│           └── build_review_xlsx.py       # Excel classification review sheet builder
├── .gitignore
├── LICENSE
└── README.md
```

---

## Prerequisites / 環境需求

1. **Python 3.10+**（建議 **Python 3.12**）
2. **NotebookLM CLI (`nlm`)**：使用開源專案 [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli)
   ```bash
   # Install uv if needed, then install notebooklm-mcp-cli with Python 3.12
   uv tool install --python 3.12 notebooklm-mcp-cli

   # Sign in to your Google account in the browser
   nlm login
   nlm login --check
   ```
3. **openpyxl**（若需產生審核用 Excel）：
   ```bash
   pip install openpyxl
   ```
4. **執行環境**：支援本機終端機／檔案存取與瀏覽器控制的桌面 AI Agent（例如 Claude Desktop 搭配本機連接工具），或於本機手動執行各階段腳本。

---

## Quick Start / 快速開始

### Method 1: Use as a Claude Plugin / Skill（推薦）

1. 下載或 Clone 本專案，將 `.claude-plugin/` 或 `skills/notebooklm-chat-sync/` 安裝至你的 Claude Plugin / Skill 目錄。
2. 確認桌面版可操作本機指令與瀏覽器後，直接輸入：
   > **「同步 Gemini（或 Claude / ChatGPT）對話到 NotebookLM」**
3. Agent 會依照 [`skills/notebooklm-chat-sync/SKILL.md`](skills/notebooklm-chat-sync/SKILL.md) 自動完成環境健檢、抓取、分類製表、等你確認後再背景上傳。

### Method 2: Run Scripts Directly on Local Machine（手動 CLI 流程）

將 `skills/notebooklm-chat-sync/scripts/` 複製到你的同步目錄（預設為第一個非系統碟的 `X:\Data\Claude\sync\` 或 `~/Data/Claude/sync/`，亦可用 `CLAUDE_SYNC_ROOT` 或 `--root` 指定）：

```bash
# 1. Check Python, nlm auth, notebook count, and ledger status
python claude_sync.py doctor

# 2. Initialize a new ledger (or rebuild from existing synced NotebookLM notebooks)
python claude_sync.py init
# python claude_sync.py rebuild-ledger

# 3. Export known chat IDs & snapshot timestamps for incremental extraction
python gemini_sync.py known

# 4. Paste the output into KNOWN in gemini_snippet.js and run in a logged-in Gemini tab
#    (Tip: set SELFTEST_ONLY = true first to verify endpoints without downloading)

# 5. Convert extracted JSON to standard format and inspect stats
python gemini_sync.py import raw_gemini.json
python gemini_sync.py stats standard_gemini.json

# 6. Plan incremental changes (NEW / CHANGED / UNCHANGED)
python claude_sync.py plan standard_gemini.json

# 7. Assign notebooks after reviewing classification.json
python claude_sync.py assign standard_gemini.assign.json classification.json
# Add --create if new notebooks need to be created (auto-stops near 95 notebooks)

# 8. Upload to NotebookLM with source-count verification
python claude_sync.py upload standard_gemini.json standard_gemini.assign.json

# 9. Review and safely delete superseded old sources one-by-one
python claude_sync.py pending
python claude_sync.py delete-pending
```

---

## Caveats & Safety Notes / 注意事項與限制

- **Unofficial Web Endpoints**：瀏覽器抓取腳本呼叫的是各平台網頁既有的內部介面（非公開 API），平台改版時可能失效。請務必先以 `SELFTEST_ONLY = true` 測試，若健檢失敗請依 `SKILL.md` 中的改版排查流程更新 `CFG` 區塊。
- **NotebookLM Notebook Cap**：實測 NotebookLM 約有 **100 本** 筆記本上限；`claude_sync.py` 會在達到 95 本時自動警告並暫停新建。
- **No Trash Bin in NotebookLM**：刪除來源為永久不可逆操作，工具預設採「先傳新版、驗證成功、詢問確認、逐筆刪除舊版」策略。
- **Single-Machine Sync Only**：帳本存於本機硬碟，請勿在多台電腦同時執行同步以免帳本分岔；換機時請複製同步資料夾或執行 `rebuild-ledger`。
- **Privacy & Compliance**：所有資料處理皆在你本機與個人已登入瀏覽器完成，不經任何第三方中繼伺服器；使用前請自行評估並遵守各平台服務條款。

---

## Credits & Author

- **Author**: Gregory
- Powered by [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) for NotebookLM CLI automation.

## License

Released under the [MIT License](LICENSE).

<div align="center">

# NotebookLM Chat Sync

**把你在 Claude、ChatGPT、Gemini 與 Antigravity 的對話，變成可以搜尋的 NotebookLM 知識庫：按主題分類、只同步變動、不重複。**

[![Release](https://img.shields.io/badge/release-v4.4.1-2ea44f)](https://github.com/ohpargsohp/notebooklm-chat-sync/releases)
[![Tests](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml/badge.svg)](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-cross--platform-6366f1)](skills/notebooklm-chat-sync/SKILL-TW.md)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[English](README.md) · **繁體中文**

<img src="assets/demo-tw.gif" width="860" alt="三段式繁中示範（範例資料）：1. 一句話跨 Claude、ChatGPT、Gemini 與本機 Antigravity 增量抓取；2. 自動清理網頁與系統標記並通過 lint，你在 review.xlsx 核准分類或標記 SKIP；3. 安全上傳到 NotebookLM 主題筆記本、經確認才刪舊版，並同步雙機共用帳本">

<sub>示範用的是範例資料 · [快速開始](#快速開始) · [運作方式](#運作方式) · [Antigravity 與多機架構](#antigravity-現況與多機架構) · [支援環境](#支援環境) · [隱私與安全](#隱私與安全) · [完整安裝指南](skills/notebooklm-chat-sync/INSTALL-TW.md)</sub>

</div>

---

**NotebookLM Chat Sync** 是一個 [Agent Skill](https://agentskills.io)，把跨平台 AI 對話備份交給你平常在用的桌面版 AI agent。只要說「*同步 Gemini 對話到 NotebookLM*」（或 Claude、ChatGPT、本機 Antigravity），它就會只抓新對話與有更新的對話、做成確認表給你核准、上傳，再安全換掉過時的舊版。

## 快速開始

**需求：** 能在你電腦執行指令的桌面版 AI agent、Python 3.10+，以及已登入網頁版 AI 的 Chrome 或 Edge（同步 Antigravity 對話直接讀取本機紀錄，不需要瀏覽器）。

1. **安裝 skill**（Google Antigravity；其他 agent 見下方折疊區）：
   ```bash
   npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
   ```
2. **跟你的 agent 說：**
   > *同步 ChatGPT 對話到 NotebookLM*（也可以是 Claude、Gemini 或 Antigravity）

第一次執行時，agent 會檢查環境（`doctor`）、先問你再安裝缺少的工具（[`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) 與 `openpyxl`），並和你確認筆記本擺法與分類清單（存成 `policy.json`）。

<details>
<summary><b>其他 agent、手動安裝工具與更新方式</b></summary>

| Agent | 安裝方式 |
| :--- | :--- |
| **Claude 桌面版** | 到[最新發布頁](https://github.com/ohpargsohp/notebooklm-chat-sync/releases/latest)下載 `notebooklm-chat-sync.zip`，在 Skills 設定上傳 |
| **Claude Code** | 把 [`skills/notebooklm-chat-sync`](skills/notebooklm-chat-sync) 複製到 `~/.claude/skills/notebooklm-chat-sync/` |
| **ChatGPT 桌面版（Work 本機）** | Skills → Create → Upload，接著使用本機模式 |
| **Codex · Cursor · Gemini CLI** | `npx skills add ohpargsohp/notebooklm-chat-sync`，再選擇你的 agent |

手動安裝工具（如果你想自己裝）：
- `nlm`：`uv tool install --python 3.12 notebooklm-mcp-cli`，接著 `nlm login` *（Windows + Claude 桌面版請在一般 PowerShell 執行，才能讓所有 agent 共用 `nlm`）*
- `openpyxl`：`python -m pip install --user openpyxl`

**更新：** 用同樣方式再裝一次 skill，再跟 agent 說「*檢查同步程式是不是最新的*」，帳本與設定都會保留。完整步驟見 [`INSTALL-TW.md`](skills/notebooklm-chat-sync/INSTALL-TW.md)。

</details>

## 核心特色

| 特色 | 為什麼實用 |
| :--- | :--- |
| **四種 AI 來源，一個知識庫** | 整合 Claude、ChatGPT、Gemini（含 Canvas）與本機 Antigravity 對話（支援透過 Private Git Repo 匯流多台電腦），可共用或分開主題筆記本，支援英文與繁體中文標籤。 |
| **增量同步、斷點續傳** | 本機帳本用對話 ID 追蹤，略過未變動對話、瀏覽器端邊抓邊存 IndexedDB、遇限流自動休息，帳本遺失可從 NotebookLM 重建。 |
| **乾淨去雜訊、跨 AI 去重** | 自動清除隱藏網頁標記與引用符號，內建 lint 擋下髒資料，並抓出從其他 AI 重複匯入的對話。 |
| **上傳前由你決定** | AI 在 `review.xlsx` 建議分類；你可自由改分類或標成 `SKIP`（會記住，之後不再重抓）。 |
| **預設就安全** | 抓取前先自我檢查，網站改版立刻停住；先試傳 3 篇抽查、核對來源數，刪除舊版必須明確 `--yes`。 |

## 運作方式

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-tw-dark.svg">
  <img src="assets/architecture-tw.svg" width="960" alt="繁中架構圖：在登入瀏覽器增量抓取 Claude、ChatGPT、Gemini，或直讀本機 Antigravity 紀錄，搭配私有 Git Repo 模式 A／B 雙機同步，經 review.xlsx 核准後透過 nlm 安全上傳至 Google NotebookLM。">
</picture>

1. **抓取**：自我檢查瀏覽器腳本在你自己的登入狀態下只抓新增與變動網頁對話（Claude／ChatGPT 也支援官方匯出 zip；Antigravity 直接讀取本機紀錄，並支援用私有 Git Repo 匯流多台電腦）。
2. **清理、規劃、審核**：`claude_sync.py` 統一格式、清除網頁與系統標記、比對帳本，產出 `review.xlsx` 等你確認。
3. **上傳並換新版**：先傳 3 篇抽查再全量上傳，核對來源數，且只在你確認過清單後才刪除對應舊版。

會自動配合 **Claude 桌面版**（[`platform-claude-TW.md`](skills/notebooklm-chat-sync/references/platform-claude-TW.md)）與**本機 agent**（[`platform-local-TW.md`](skills/notebooklm-chat-sync/references/platform-local-TW.md)）運作。

## Antigravity 現況與多機架構

<img src="assets/demo-antigravity-tw.gif" width="860" alt="Antigravity 多機 3 秒示範：電腦 A 與電腦 B 免開瀏覽器直讀本機 brain/ 紀錄，透過你的私有 Git Repo 以模式 A（chats/<uuid>.md 零衝突）與模式 B（state-pull／state-push 共用帳本防分岔）同步至同一個 Google NotebookLM">

Google Antigravity 同時是**執行同步的桌面 agent**，也是**第 4 個對話來源**，運作方式與網頁版 AI 不同：

- **直接讀本機紀錄（免開瀏覽器）：** `antigravity_sync.py` 以唯讀模式讀取 `~/.gemini/antigravity/conversation_summaries.db` 與 `brain/<uuid>/.../transcript.jsonl`（長文自動從 `transcript_full.jsonl` 補回），自動排除子代理、工具／思考過程 log，並剝離 `<USER_REQUEST>`／`<ADDITIONAL_METADATA>`／`<USER_SETTINGS_CHANGE>` 系統標記，只留乾淨問答與附件檔名。
- **在 Windows 上當 agent 執行的實測現況：** Antigravity 終端機指令結束時會一併關掉子行程，因此抓網頁 AI 時以 `sync-chrome --hold` 維持同步用 Chrome，NotebookLM 上傳則在前景執行（Claude、ChatGPT、Gemini、Antigravity 四來源皆已端對端實測通過）。
- **透過自己的私有 Git Repo 支援兩種多機模式**（每篇對話獨立 `chats/<uuid>.md`＝零合併衝突）：

| 多機模式 | 適用情境 | 各電腦執行方式 | 帳本與防呆機制 |
| :--- | :--- | :--- | :--- |
| **模式 A · 純備份副機** | 工作／外出機只備份 Antigravity 對話，回主電腦統一進 NotebookLM | 副機：`antigravity_sync.py export <repo> --git-push`（免 ledger、免 `nlm`）· 主機：`import --git-pull` 接續同步 | 帳本只在主機維護，零分岔風險 |
| **模式 B · 雙機共用帳本直傳** | 兩台不同 Antigravity 電腦都要直接同步到**同一個** NotebookLM | 任一台：`claude_sync.py state-pull`（1 秒）→ 正常同步 → `claude_sync.py state-push`（輪流跑、勿同時上傳） | 私有 Repo 共用 `state/uploaded_ledger.json` 與去路徑化 `state/policy.json`（各機磁碟路徑／埠號留在本機 `local_config.json`），內建自動備份與防分岔／防覆蓋檢查 |

```bash
# 模式 A — 副機純備份（免 ledger、免裝 nlm）：
python antigravity_sync.py export D:/Data/Antigravity-Backup --git-push

# 模式 B — 任一台電腦直接上傳 NotebookLM（主機首次先跑一次 state-push）：
python claude_sync.py state-pull D:/Data/Antigravity-Backup   # 新電腦 1 秒拉回帳本（免等 40 分鐘 rebuild-ledger）
python antigravity_sync.py import D:/Data/Antigravity-Backup --git-pull
# ... 照常執行 lint -> plan -> review.xlsx -> assign -> upload -> delete-pending ...
python claude_sync.py state-push                              # 遠端已變動時自動停下防覆蓋
```

綁定一次後，`doctor` 會自動偵測 `shared_state_repo`，提醒 agent 每次同步前先 `state-pull`、完成後 `state-push`。完整細節見 [`sources-TW.md`](skills/notebooklm-chat-sync/references/sources-TW.md)。

## 支援環境

需要**能在你電腦執行指令的桌面版 agent**（網頁版與純雲端 agent 無法執行 `nlm`）。

✅ **真實帳號完整實測** · 🟡 **部分實測** · ⚪ **設計上相容（未實測）**

| Agent | Claude | ChatGPT | Gemini | Antigravity | 說明 |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Claude 桌面版**（Windows） | ✅ | ✅ | ✅ | ⚪ | Windows 請在一般 PowerShell 安裝 `nlm`（MSIX 封裝） |
| **Google Antigravity**（Windows） | ✅ | ✅ | ✅ | ✅ | 日常使用中；自動開關同步專用 Chrome（`--hold`）、直接讀本機對話（含私有 Git Repo），上傳於前景執行 |
| **其他本機 Agent Skills 工具** | ⚪ | ⚪ | ⚪ | ⚪ | Claude Code · ChatGPT Work（本機）· Codex CLI · Cursor · Gemini CLI |

目前真實帳號使用皆在 **Windows**；每次修改都會在 **Windows、macOS、Linux** 自動測試。完整紀錄見 [`testing-TW.md`](skills/notebooklm-chat-sync/references/testing-TW.md)。

## 隱私與安全

**沒有自己的同步伺服器**，也不回傳任何遙測資料，所有程式皆為可讀純文字。資料流向完全透明：

| 步驟 | 哪些資料離開你的電腦 | 目的地 |
| :--- | :--- | :--- |
| 抓取 | 讀取你自己網頁對話的請求（Antigravity：讀本機磁碟或你的私有 Git Repo） | 該對話網站本身（或留在本機／你的私有 Repo） |
| 匯出檔 → 硬碟 | **Claude 桌面版：** 整份分段傳送 · **本機 agent：** 不離開 | Claude 雲端工作區 · 留在本機 |
| 分類 | 對話標題與你的第一句話（標題不明確時加前兩回合） | agent 背後的 AI 服務 |
| 抽查驗證 | 3 篇已上傳對話內文；確認表與報告中的標題 | agent 背後的 AI 服務 |
| 上傳 | 每篇你核准的對話全文 | 你自己的 Google NotebookLM |
| 多機備份與共用帳本 *（選用）* | 乾淨 Antigravity Markdown（`chats/`），模式 B 另含帳本與去路徑化 `policy.json`（`state/`） | 你自己的**私有（Private）** Git Repo（切勿公開） |
| 帳本與設定 | 無（單機）· 本機 `local_config.json` 永不上傳 | 你的電腦 |

敏感對話可在 `review.xlsx` 標成 `SKIP`（或改由本機 agent 抓取，讓原始匯出檔不經過 Claude 雲端）。回報漏洞或驗證發布檔來源證明與 SBOM，請見 [`SECURITY.md`](SECURITY.md)。

## 限制

- 只同步文字與目前顯示的分支；圖片與附件只保留檔名。
- 抓取使用各網站內部網頁 API，改版時自我檢查會在上傳前攔截；遇問題歡迎附上無個資報告至 [Issues 回報](https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose)。
- NotebookLM 單一帳號約上限 100 本筆記本，達 95 本時會警告並停止新增。
- 兩台電腦切勿同時上傳 NotebookLM；多機環境請用模式 A（副機只備份）或模式 B（透過私有 Git Repo 輪流 `state-pull`／`state-push`）。無共用 Repo 換機時，請複製 `<root>` 或執行 `rebuild-ledger`。
- **服務條款提醒：** 抓取是透過各網站的網頁介面讀取你自己的對話，上傳則透過非官方的 `nlm` 工具。使用前請自行留意各平台的服務條款，並只用於你自己的帳號。

## 文件與開發

[`SKILL-TW.md`](skills/notebooklm-chat-sync/SKILL-TW.md) · [`INSTALL-TW.md`](skills/notebooklm-chat-sync/INSTALL-TW.md) · [`sources-TW.md`](skills/notebooklm-chat-sync/references/sources-TW.md) · [`classification-TW.md`](skills/notebooklm-chat-sync/references/classification-TW.md) · [`quality-checks-TW.md`](skills/notebooklm-chat-sync/references/quality-checks-TW.md) · [`testing-TW.md`](skills/notebooklm-chat-sync/references/testing-TW.md) · [`adding-a-source-TW.md`](skills/notebooklm-chat-sync/references/adding-a-source-TW.md)

<details>
<summary><b>專案結構、測試與視覺資源</b></summary>

```text
skills/notebooklm-chat-sync/
├── SKILL.md, INSTALL.md          agent 流程與人類安裝指南（皆含 -TW 中文版）
├── references/                   平台說明、來源筆記、品質檢查、測試紀錄
└── scripts/                      claude_sync.py、ChatGPT／Gemini／Antigravity 轉換器、*_snippet.js、xlsx 工具
assets/                           中英文雙語示範動畫（GIF／MP4）、日夜間雙語架構 SVG 與 Social Preview（產生腳本在 assets/src/）
tests/                            跨平台自動測試套件（含 tests/fake_nlm）
```

本機執行測試（不需要真實帳號）：

```bash
python -m pip install ./tests/fake_nlm openpyxl
python -m unittest discover -s tests
node --test tests/snippets.test.js
```

用範例資料重畫圖片與示範動畫：

```bash
python assets/src/architecture.py        # 產出中英文日夜間 4 張架構 SVG
python assets/src/render_demo.py --mp4   # 產出中英文主示範（GIF＋1080p MP4）與 Antigravity 3 秒示範（GIF）
python assets/src/social_preview.py      # 產出 1280x640 social-preview.png
```

</details>

## 致謝與授權

- 透過 [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) 上傳到 NotebookLM。
- 作者 Gregory，以 [MIT 授權](LICENSE)釋出。
- 與 Anthropic、OpenAI、Google 無關，亦未獲其背書。Claude、ChatGPT、Gemini、Antigravity、NotebookLM 為各自擁有者之商標。

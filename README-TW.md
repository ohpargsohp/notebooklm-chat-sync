<div align="center">

# NotebookLM Chat Sync

**把你在 Claude、ChatGPT、Gemini 的對話，變成可以搜尋的 NotebookLM 知識庫：按主題分類、只同步變動、不重複。**

[![Release](https://img.shields.io/badge/release-v4.3.4-2ea44f)](https://github.com/ohpargsohp/notebooklm-chat-sync/releases)
[![Tests](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml/badge.svg)](https://github.com/ohpargsohp/notebooklm-chat-sync/actions/workflows/tests.yml)
[![Agent Skill](https://img.shields.io/badge/Agent%20Skill-cross--platform-6366f1)](skills/notebooklm-chat-sync/SKILL-TW.md)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[English](README.md) · **繁體中文**

<img src="assets/demo.gif" width="860" alt="三秒示範（範例資料）：使用者請 agent 同步；Claude、ChatGPT、Gemini 只抓新的和有更新的對話；使用者核准建議的分類；對話放進 NotebookLM 的主題筆記本，新增 15 篇、取代 3 篇、失敗 0 篇">

<sub>示範用的是範例資料 · [安裝](#安裝) · [運作方式](#運作方式) · [隱私](#隱私與安全) · [詳細安裝指南](skills/notebooklm-chat-sync/INSTALL-TW.md)</sub>

</div>

---

你的 AI 對話散在三個 app 裡，沒有一個能跨到另外兩個去搜尋或引用。NotebookLM 做得到，但幾百篇對話用手動匯入不切實際，重匯一次又會出現重複的。

**NotebookLM Chat Sync** 是一個 [Agent Skill](https://agentskills.io)，把整件事交給你平常在用的桌面版 AI agent。跟它說「*同步 Gemini 對話到 NotebookLM*」，它就會只抓有變動的對話、幫每篇建議分類、等你核准、上傳，再把過時的舊版換掉。進度記在你電腦上的帳本裡，下次會從這次停下來的地方接著做。

## 特色

| 特色 | 你會得到什麼 |
| :--- | :--- |
| **三個 AI，一個知識庫** | Claude、ChatGPT、Gemini（包含 Gemini Canvas）都放進主題筆記本。可以三個 AI 共用，也可以分開；分類名稱自己取，什麼語言都行。確認表和來源標籤有英文和繁體中文。 |
| **只同步有變動的，不會重複** | 帳本用對話 ID 記住每一篇。之後只上傳新的對話；你續聊過的對話會取代舊版，不會多出第二份。 |
| **AI 建議，你決定** | agent 會在 `review.xlsx` 幫每篇新對話建議分類。你確認或修改之前，什麼都不會上傳。 |
| **乾淨的來源** | 清掉網頁介面的隱藏標記和看不見的引用符號，內建檢查會擋下沒清乾淨的內容，也會標出從兩個 AI 重複匯入的同一篇對話。 |
| **出錯會明講** | 每次抓取前先自我檢查登入狀態、網址和回應欄位。網站改版時會直接停下來，不會上傳壞掉或空白的對話。 |
| **撐得住長時間執行** | 對話邊抓邊存在瀏覽器裡，被限流會自動等待再重試，中斷了可以接著做，帳本不見了也能從 NotebookLM 重建。 |
| **預設就安全** | NotebookLM 沒有垃圾桶，所以每次刪除都只先列出來，要你同意、指令也帶上 `--yes` 才會真的刪。新版上傳並確認成功後，才會移除舊版。 |

## 運作方式

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/architecture-dark.svg">
  <img src="assets/architecture.svg" width="960" alt="架構圖。在你的瀏覽器、你自己的登入狀態下，會先自我檢查的抓取腳本只讀 claude.ai、chatgpt.com、gemini.google.com 上新的和有更新的對話。資料到你電腦有三條路：Claude 桌面版分段經過 Claude 的雲端、本機 agent 直接下載，或使用官方匯出的 zip。在你的電腦上，claude_sync.py 整理對話、和帳本比對、由 agent 建議分類並等你核准，再透過 nlm 上傳到 Google NotebookLM 的主題筆記本，經你同意後才換掉舊版。agent 背後的 AI 服務只看得到標題和第一句話，以及三篇抽查的內容。帳本不見時可以從 NotebookLM 重建。">
</picture>

1. **抓取**：瀏覽器腳本在各個對話網站、用你自己的登入狀態執行，先自我檢查，再只抓新的和有更新的對話。Claude 和 ChatGPT 也可以改用官方匯出的資料。
2. **整理、規劃、核准**：`claude_sync.py` 把每個來源轉成同一種格式，清理並檢查，跟帳本比對，再產生一份建議分類的確認表給你核准。
3. **上傳並換新版**：先傳三篇確認沒問題，其餘的再接著上傳。傳完會核對來源數量，舊版要你明確同意才會刪除。

這個 skill 會配合 agent 的執行方式：**Claude 桌面版**透過雲端和電腦之間的橋接；**本機 agent**（Antigravity、Claude Code、Codex 等）直接下載到硬碟。詳細說明：[`platform-claude-TW.md`](skills/notebooklm-chat-sync/references/platform-claude-TW.md) · [`platform-local-TW.md`](skills/notebooklm-chat-sync/references/platform-local-TW.md)。

## 支援的環境

需要一個**能在你電腦上執行指令的桌面版 AI agent**，因為上傳工具（`nlm`）和你的 Google 登入都在你的電腦上。網頁版聊天和只在雲端執行的 agent 不能用。

支援程度按平台和來源分開標，照實寫：
✅ **完整流程實測**：在真實帳號上跑過抓取 → 分類 → 上傳 → 換新版 ·
🟡 **部分實測** ·
⚪ **設計上相容，還沒測過**

| Agent | Claude | ChatGPT | Gemini | 說明 |
| :--- | :---: | :---: | :---: | :--- |
| **Claude 桌面版**（Windows） | ✅ | ✅ | ✅ | Windows 請在一般終端機安裝 `nlm`（Claude 桌面版是 MSIX 應用程式） |
| **Google Antigravity**（Windows） | ✅ | ✅ | ✅ | 日常使用中。會自己開、自己關同步專用的 Chrome；上傳在前景執行。ChatGPT 已實測用 v4.3.3 腳本抓取與上傳新對話，換新版共用 Claude 與 Gemini 實測過的同一段程式 |
| **Claude Code** | ⚪ | ⚪ | ⚪ | 流程和其他本機 agent 相同 |
| **ChatGPT 桌面版（Work，本機模式）** | ⚪ | ⚪ | ⚪ | 只支援本機模式 |
| **Codex CLI · Cursor · Gemini CLI** | ⚪ | ⚪ | ⚪ | 任何讀得懂 Agent Skills 格式的工具 |

目前真實帳號的使用都在 **Windows** 上。每次修改後，程式也會在 **Windows、macOS、Linux** 自動測試（用模擬的 NotebookLM）；macOS 和 Linux 還沒有人回報用真實帳號完整跑過。日期和細節見 [`testing-TW.md`](skills/notebooklm-chat-sync/references/testing-TW.md)。

## 安裝

**你需要** Python 3.10 以上，以及已經登入對話網站的 Chrome 或 Edge。其他工具由 agent 檢查，缺了會先問你再裝：

| 工具 | 用途 | 自己安裝 |
| :--- | :--- | :--- |
| [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli)（`nlm`） | 上傳到 NotebookLM | `uv tool install --python 3.12 notebooklm-mcp-cli`，再用 `nlm login` 登入你的 Google 帳號 |
| `openpyxl` | 分類確認表 | `python -m pip install --user openpyxl` |

接著把 skill 加到你的 agent：

| Agent | 做法 |
| :--- | :--- |
| **Google Antigravity** | `npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` |
| **其他支援 Agent Skills 的工具** | `npx skills add ohpargsohp/notebooklm-chat-sync`，再選你的 agent |
| **Claude 桌面版** | 到[發布頁](https://github.com/ohpargsohp/notebooklm-chat-sync/releases/latest)下載 `notebooklm-chat-sync.zip`，在 Claude 的 Skills 設定上傳 |
| **Claude Code** | 把 [`skills/notebooklm-chat-sync`](skills/notebooklm-chat-sync) 資料夾複製到 `~/.claude/skills/notebooklm-chat-sync/` |
| **ChatGPT 桌面版（Work）** | Skills → Create → Upload，再使用 Work 的本機模式 |

想確認有沒有裝好，就問 agent「*列出你可以用的 skill*」。完整步驟見 [`INSTALL-TW.md`](skills/notebooklm-chat-sync/INSTALL-TW.md)。

**更新**：用同樣的方法再裝一次，然後跟 agent 說「*檢查同步程式是不是最新的*」。帳本和設定都會保留。

> **Windows + Claude 桌面版：** 請自己在一般的 PowerShell 視窗執行 `uv tool install` 那行指令。Claude 桌面版裝在 `AppData` 裡的東西只有 Claude 看得到；從一般終端機安裝，電腦上的每個 agent 都能用 `nlm`。

## 使用方式

跟你的 agent 說：

> *同步 ChatGPT 對話到 NotebookLM*（也可以是 Claude 或 Gemini）

第一次執行時，它會檢查環境（`doctor`）、問你不同 AI 的對話要不要放在同一批筆記本，再跟你討論分類清單（存在 `policy.json`）。之後每次執行都會：

1. 在你的瀏覽器抓新的和有更新的對話，
2. 用 `review.xlsx` 給你看建議的分類，
3. 你核准後才上傳，先傳三篇，再傳其餘的，
4. 移除過時的舊版之前先問你，
5. 回報新增、取代、失敗各幾篇。

## 隱私與安全

這個 skill **沒有自己的伺服器**，也不會回傳使用資料。程式都是看得懂的純文字。不過對話內容確實會到達某些雲端服務，完整清單如下：

| 步驟 | 哪些資料會離開你的電腦 | 送到哪裡 |
| :--- | :--- | :--- |
| 抓取 | 讀取你自己對話的請求 | 對話網站本身 |
| 匯出檔 → 電腦 | **Claude 桌面版：** 整份匯出檔，分段傳送 · **本機 agent：** 不送 | Claude 的雲端工作區 · 留在本機 |
| 分類 | 標題和你的第一句話（標題看不出內容時，加上前兩回合） | agent 背後的 AI 服務 |
| 上傳檢查 | 三篇已上傳對話的內文；確認表和報告裡的標題 | agent 背後的 AI 服務 |
| 上傳 | 每篇核准過的對話全文 | 你自己的 Google NotebookLM |
| 帳本、匯出檔、設定 | 不送 | 你的電腦 |

不想放進 NotebookLM 的對話，可以在確認表標成*略過*；但那時 AI 已經看過它的標題和第一句話。略過的對話會記住，除非你又繼續聊，否則之後不會再抓。使用 Claude 桌面版時，抓取這一步改用本機 agent，原始匯出檔就不會經過 Claude 的雲端。回報安全漏洞，或驗證發布檔的來源證明與 SBOM，請見 [`SECURITY.md`](SECURITY.md)。

## 限制

- 只同步文字，以及每篇對話目前顯示的那個分支。圖片和附件只保留檔名。
- 抓取用的是各網站的內部網頁 API，網站改版就可能失效；自我檢查會在上傳之前發現。遇到時歡迎[回報](https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose)：跟 AI 說「給我可以貼到 Issue 的報告」，裡面不會有對話標題、內容或編號。
- NotebookLM 每個帳號大約能有 100 本筆記本。到 95 本時會提醒你，並停止新增。
- 一次只在一台電腦上同步。要換電腦，就複製整個資料夾，或執行 `rebuild-ledger`。
- **服務條款提醒：** 抓取是透過各網站的網頁介面讀取你自己的對話，上傳則透過非官方的 `nlm` 工具。使用前請自行留意各平台的服務條款，並只用於你自己的帳號。

## 文件

| 文件 | 給誰看、講什麼 |
| :--- | :--- |
| [`SKILL-TW.md`](skills/notebooklm-chat-sync/SKILL-TW.md) | 完整流程和基本規則（agent 實際讀的是英文版 [`SKILL.md`](skills/notebooklm-chat-sync/SKILL.md)） |
| [`INSTALL-TW.md`](skills/notebooklm-chat-sync/INSTALL-TW.md) | 給人看的安裝和第一次使用說明 |
| [`sources-TW.md`](skills/notebooklm-chat-sync/references/sources-TW.md) | 每個網站怎麼讀、改版時怎麼辦 |
| [`classification-TW.md`](skills/notebooklm-chat-sync/references/classification-TW.md) | 分類、筆記本名稱、確認規則 |
| [`quality-checks-TW.md`](skills/notebooklm-chat-sync/references/quality-checks-TW.md) | 讓來源保持乾淨的檢查 |
| [`testing-TW.md`](skills/notebooklm-chat-sync/references/testing-TW.md) | 測過什麼、在哪裡測、什麼時候測 |
| [`adding-a-source-TW.md`](skills/notebooklm-chat-sync/references/adding-a-source-TW.md) | 怎麼加入別的 AI（例如 Perplexity） |

<details>
<summary><b>專案結構與開發</b></summary>

```text
skills/notebooklm-chat-sync/
├── SKILL.md, INSTALL.md          給 agent 的指示、給人的安裝指南（都有 -TW 中文版）
├── references/                   平台說明、來源筆記、檢查、測試狀態
└── scripts/
    ├── claude_sync.py            核心：環境檢查、規劃、分類、上傳、帳本、背景工作
    ├── chatgpt_sync.py           ChatGPT 匯出檔／瀏覽器資料 → 標準格式
    ├── gemini_sync.py            Gemini 瀏覽器資料 → 標準格式
    ├── *_snippet.js              各網站的瀏覽器腳本，會先自我檢查
    ├── collect_chunks.py         組回分段傳送的資料（Claude 桌面版）
    └── build_review_xlsx.py      分類確認表
assets/                           README 的圖；原始檔在 assets/src/
tests/                            自動測試；tests/fake_nlm 代替 NotebookLM
```

執行測試（不需要帳號，資料不會離開你的電腦）：

```bash
python -m pip install ./tests/fake_nlm openpyxl
python -m unittest discover -s tests
node --test tests/snippets.test.js
```

README 的圖是用程式和範例資料產生的，修改後可以重畫：

```bash
python assets/src/architecture.py   # architecture.svg + architecture-dark.svg
python assets/src/render_demo.py    # demo.gif（需要 Playwright 和 ffmpeg）
```

</details>

## 致謝與授權

- 透過 [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) 上傳到 NotebookLM。
- 作者 Gregory，以 [MIT 授權](LICENSE)釋出。
- 和 Anthropic、OpenAI、Google 沒有關係，也沒有得到它們的認可。Claude、ChatGPT、Gemini、NotebookLM 是各自擁有者的商標。

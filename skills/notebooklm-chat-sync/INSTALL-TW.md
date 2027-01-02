# notebooklm-chat-sync 安裝說明（給人看的）

把 Claude、ChatGPT、Gemini 與本機 Antigravity 的對話，依分類同步到 NotebookLM 的筆記本。之後再跑只會傳新的；有更新的對話會換成新版。上傳前會先把分類做成試算表給你確認。

Syncs your Claude / ChatGPT / Gemini / Antigravity chat history into NotebookLM notebooks by category, incrementally, with a review step before anything is uploaded. Works with desktop agents that support Agent Skills and can run commands on your computer.

## 你需要
- 一個**能在你電腦上執行指令**的桌面 AI agent：Claude 桌面版或 Claude Code、Google Antigravity、ChatGPT 桌面版的 Work（本機模式）、Codex 等。
  網頁版、純聊天或雲端執行的 agent **不能用**：上傳工具和你的 Google 登入都在你的電腦上。
- Python 3.10 以上（沒有的話 agent 會問你要不要裝）。
- nlm（`notebooklm-mcp-cli`）：第三方的 NotebookLM 指令列工具，會用你自己的 Google 登入（agent 會問你要不要裝）。**Windows 同時使用多個 Agent（如 Claude 桌面版 + Antigravity）**：關閉 Claude 桌面版後，在一般 PowerShell 執行 `python <skill>/scripts/chat_sync.py setup-nlm --apply --clean-old`，讓 `nlm` 與 Python 3.12 裝在 `AppData` 之外（`~/.local/uv-tools` 與 `~/.local/uv-python`），所有 AI App 共用同一份且零 MSIX 影子衝突。
- openpyxl（Python 套件，做分類確認表用）。agent 會檢查，沒有的話先問你再裝：`python -m pip install --user openpyxl`。
- 已經登入 claude.ai／chatgpt.com／gemini.google.com 的 Chrome 或 Edge（若只同步本機 Antigravity 對話則不需要瀏覽器）。

## 安裝
資料夾名稱必須是 `notebooklm-chat-sync`（裡面要直接看到 `SKILL.md`）。

| 平台 | 怎麼裝 |
|---|---|
| Claude 桌面版 | 把整個資料夾壓成 zip，在 Claude 的 Skills 設定上傳 |
| Claude Code | 放到 `~/.claude/skills/notebooklm-chat-sync/` |
| Google Antigravity | 放到專案的 `.agents/skills/notebooklm-chat-sync/`；要所有專案都能用，放到全域 skills 資料夾（官方文件出現過 `~/.gemini/antigravity/skills/` 和 `~/.gemini/config/skills/` 兩種寫法，請以你的版本為準） |
| ChatGPT 桌面版（Work） | Skills → Create → Upload from your computer；使用時選 Work 的本機（Local）模式 |
| Codex CLI | 放到 `~/.agents/skills/notebooklm-chat-sync/` |
| 其他支援 Agent Skills 的工具 | 放到該工具的 skills 資料夾 |

裝好之後，可以問 agent「列出你可用的 skills」，確認有 `notebooklm-chat-sync`。

**更新**：用同樣的方法裝新版，再跟 agent 說「檢查同步程式是不是最新的」。它會把你資料夾裡的每支程式跟新 skill 比對，只換成較新的；上傳紀錄和設定都會保留。

## 第一次使用
對 agent 說：「同步我的 ChatGPT 對話到 NotebookLM」（或 Claude、Gemini）。它會：
1. 檢查環境（Python、nlm、NotebookLM 登入），缺什麼先問你再裝。
2. 問你：不同 AI 的對話要混在同一組筆記本，還是各自一組；要用哪些分類（會先給你一份通用範例）。
3. 產生一段瀏覽器腳本。agent 的瀏覽器工具能用就由它執行；不能的話，它會教你自己貼到瀏覽器的 Console（F12）。
4. 把分類做成試算表給你確認，你說好了才上傳。
5. 舊版本的來源要刪除前，一定會先問你。

## 安全與隱私
- 瀏覽器腳本用各網站自己的內部 API，在**你自己的瀏覽器、你自己的登入狀態**下讀**你自己的**對話。腳本是純文字，可以先打開來看。這個 skill 沒有自己的伺服器，除了對話網站和你的 NotebookLM，不會把資料送到別的地方。
- **哪些資料會離開你的電腦、送到哪裡**（README 的「隱私與安全」也有同一張表）：

| 步驟 | 送出什麼 | 送到哪裡 |
|---|---|---|
| 抓取 | 讀你自己對話的請求 | 對話網站本身（claude.ai、chatgpt.com、gemini.google.com） |
| 把抓到的資料搬到電腦 | **Claude 桌面版：整份匯出檔**（分段傳送）。本機 agent：不送，瀏覽器直接存成檔案 | Claude 桌面版：Claude 的雲端工作區。本機 agent：留在你的電腦 |
| 分類 | 每篇的標題和你的第一句話；標題看不出內容的，再加前兩回合 | 你所用 agent 背後的 AI 服務（例如 Anthropic、Google、OpenAI） |
| 檢查上傳結果 | 幾份已上傳來源的內文（先傳 3 篇抽看那一步）、確認表和報告裡的標題 | 你所用 agent 背後的 AI 服務 |
| 上傳 | 每篇對話的全文 | 你自己的 Google NotebookLM |
| 帳本、匯出檔、設定 | 留在你的資料夾 | 你的電腦 |

- 所以「中間沒有任何同步伺服器」是真的；「完全不經過雲端服務」不是。在確認表標成略過的對話不會上傳到 NotebookLM，但那時 AI 已經看過它的標題和第一句話。用 Claude 桌面版時，抓取這一步改用本機 agent，原始匯出檔就不會經過 Claude 的雲端。
- NotebookLM 沒有垃圾桶，刪除是永久的。這個 skill 的刪除指令都要你明確同意，程式本身也要加 `--yes` 才會刪。
- 網站改版時腳本可能失效，它會先自我檢查，沒過就停下來，不會上傳錯誤的資料。

## 檔案在哪
- 第一次設定時 agent 會先問你要把資料放哪裡，預設建議為 `D:/NotebookLM-Chat-Sync`（Windows 第一個非系統碟）或 `~/NotebookLM-Chat-Sync`（單碟 Windows／macOS／Linux）。選好後會自動記在 `~/.notebooklm-chat-sync/config.json`，各個 agent 免設環境變數就能自動找到（也隨時可用 `--root` 或 `CHAT_SYNC_ROOT` 覆寫；既有的 `Data/Claude` 舊資料夾會自動相容免搬檔）。
- 帳本放在 `<資料夾>/state/uploaded_ledger.json`（舊版 `<資料夾>/claude-chats-all/uploaded_ledger.json` 自動相容），設定（混放或分開、分類、筆記本開頭）在 `<資料夾>/sync/policy.json`。

# notebooklm-chat-sync 安裝說明（給人看的）

把 Claude、ChatGPT、Gemini 的對話，依分類同步到 NotebookLM 的筆記本。之後再跑只會傳新的；有更新的對話會換成新版。上傳前會先把分類做成試算表給你確認。

Syncs your Claude / ChatGPT / Gemini chat history into NotebookLM notebooks by category, incrementally, with a review step before anything is uploaded. Works with desktop agents that support Agent Skills and can run commands on your computer.

## 你需要
- 一個**能在你電腦上執行指令**的桌面 AI agent：Claude 桌面版或 Claude Code、Google Antigravity、ChatGPT 桌面版的 Work（本機模式）、Codex 等。
  網頁版、純聊天或雲端執行的 agent **不能用**：上傳工具和你的 Google 登入都在你的電腦上。
- Python 3.10 以上（沒有的話 agent 會問你要不要裝）。
- nlm（`notebooklm-mcp-cli`）：第三方的 NotebookLM 指令列工具，會用你自己的 Google 登入（agent 會問你要不要裝）。**Windows 加 Claude 桌面版**：agent 會請你自己開一般的 PowerShell 視窗執行安裝指令，因為 Claude 桌面版裝在 `AppData` 底下的東西，只有 Claude 自己看得到。這樣裝的話，你電腦上每個 AI App 都能用。
- 已經登入 claude.ai／chatgpt.com／gemini.google.com 的 Chrome 或 Edge。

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

## 第一次使用
對 agent 說：「同步我的 ChatGPT 對話到 NotebookLM」（或 Claude、Gemini）。它會：
1. 檢查環境（Python、nlm、NotebookLM 登入），缺什麼先問你再裝。
2. 問你：不同 AI 的對話要混在同一組筆記本，還是各自一組；要用哪些分類（會先給你一份通用範例）。
3. 產生一段瀏覽器腳本。agent 的瀏覽器工具能用就由它執行；不能的話，它會教你自己貼到瀏覽器的 Console（F12）。
4. 把分類做成試算表給你確認，你說好了才上傳。
5. 舊版本的來源要刪除前，一定會先問你。

## 安全與隱私
- 瀏覽器腳本用各網站自己的內部 API，在**你自己的瀏覽器、你自己的登入狀態**下讀**你自己的**對話，結果只存成你電腦上的檔案。腳本是純文字，可以先打開來看。
- 對話內容會上傳到你自己的 NotebookLM。同時也會經過你所用 AI agent 的服務（它要讀標題來分類）。
- NotebookLM 沒有垃圾桶，刪除是永久的。這個 skill 的刪除指令都要你明確同意，程式本身也要加 `--yes` 才會刪。
- 網站改版時腳本可能失效，它會先自我檢查，沒過就停下來，不會上傳錯誤的資料。

## 檔案在哪
- 資料預設放在 `D:/Data/Claude`（Windows，第一個非系統碟）或 `~/Data/Claude`（macOS／Linux），可以用環境變數 `CLAUDE_SYNC_ROOT` 改。
- 你的設定（混放或分開、分類、筆記本開頭）在 `<資料夾>/sync/policy.json`。

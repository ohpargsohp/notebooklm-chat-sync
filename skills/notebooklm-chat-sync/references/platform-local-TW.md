# 平台：agent 直接跑在使用者電腦上（Antigravity、ChatGPT Work 本機、Claude Code、Codex…）

**什麼時候讀這份**：你的 shell 就是使用者自己的電腦（`doctor` 回報的是他的作業系統和家目錄），而且沒有另外的「電腦橋接」工具。
這種平台比 Claude 雲端簡單：**不用分段回傳、不用把檔案從雲端寫回電腦**。腳本跑完自己下載成檔案，Python 直接讀。

## 能力對照
| SKILL.md 說的能力 | 在這裡用什麼 |
|---|---|
| 在使用者電腦執行指令 | 平台本身的終端機／指令工具 |
| 在已登入的頁面跑 JS | 平台的瀏覽器工具（如果它能在**使用者已登入**的頁面執行自訂 JS，方式 A）；不行的話，agent 能加 MCP 伺服器就用 Chrome DevTools MCP（方式 A2）；都不行就請使用者自己貼到 Console（方式 B） |
| 檔案從瀏覽器到 Python | 腳本自己下載 → `python claude_sync.py find-download <來源>` |
| 問使用者 | 平台的提問介面；沒有就用文字問，等他回答再往下 |
| 排程回來驗收 | 平台有排程功能就用（內容只寫事實，見鐵則 16）；沒有就告訴使用者：「之後回來說『看上傳進度』，我會跑 `bg-status`。」 |
| 分類確認 | `build_review_xlsx.py` 做出 xlsx，請使用者用 Excel／Numbers／LibreOffice／Google Sheets 打開，在「改成」欄改完存回 xlsx，再跑 `python build_review_xlsx.py --read <review.xlsx> classification.json` 讀回 |

## 抓取流程
1. `python claude_sync.py snippet <claude|chatgpt|gemini> --auto-download`
   → 產生 `<root>/scratch/<來源>_snippet_ready.js`（已經填好「哪些已經傳過」、包好 `{ }`、跑完會自己下載）。
2. 在**使用者已登入**的頁面執行這個檔案的全部內容，二選一：
   - **A. 平台的瀏覽器工具能在已登入頁面跑 JS**：讓它執行整個檔案內容。可以的話，之後讀 `window.__cl`／`__gpt`／`__gem` 的 `status` 看進度。
   - **A2. agent 能加 MCP 伺服器**：透過 Chrome DevTools MCP 操作 Chrome，見下面「方式 A2」。用模式 2 可以完全自動。
   - **B. 都不行（或使用者比較放心自己來）**：請使用者自己貼。步驟用白話講給他聽：
     1. 用平常的 Chrome（或 Edge）打開 claude.ai／chatgpt.com／gemini.google.com，確認已登入。
     2. 打開 `<來源>_snippet_ready.js`，全選、複製。
     3. 在那個分頁按 F12 → 「Console」分頁。第一次貼程式碼時，Chrome 會要求先輸入 `allow pasting` 再按 Enter。
     4. 貼上，按 Enter。分頁不要關。
     5. 看到 `[sync] downloaded …` 就完成了；看到 `[sync] NOT downloaded: error…`，請他把那行訊息貼給你（讀 `references/site-changed-TW.md`）。
     - 想先確認腳本對這個帳號有效：`snippet … --selftest-only`，Console 打 `window.__gem.status`（或 `__cl`、`__gpt`），看是不是 `selftest-passed`。
3. 等它跑完。少量增量幾分鐘就好；ChatGPT 篇數多會被限流，可能要好幾個小時（腳本會自己休息再續抓，見 `sources.md`）。
4. `python claude_sync.py find-download <來源>`：從下載資料夾找到最新的檔，複製到 `<root>/exports/<來源>/`，比對 SHA256，告訴你下一步指令。找不到時：檔案可能還沒下載完，或瀏覽器存到別的地方，用 `--dir <資料夾>` 指給它。
5. 接著照 SKILL.md 的共用流程（轉換 → lint → plan → 分類確認 → 上傳）。

## 方式 A2：Chrome DevTools MCP（任何能加 MCP 伺服器的本機 agent）
Chrome DevTools MCP（`chrome-devtools-mcp`，Chrome 團隊出的）會給 agent 一個 `evaluate_script` 工具，可以在 Chrome 頁面裡執行一個函式。需要 Node.js（`npx`）和 Chrome 144 以上。腳本要產生成函式版：`python claude_sync.py snippet <來源> --auto-download --as-function` → 輸出會給 `source_path`（腳本，放在系統暫存資料夾，這個 MCP 伺服器一定讀得到）和一個 `poll_function`。

**預設用模式 2 加 `--hold`**（見下面）：agent 自己開、自己關同步專用的 Chrome。在 Antigravity 直接用這個，不用問使用者要哪一種。只要設定一次：`python claude_sync.py sync-chrome --mcp-config` 會印出 MCP 設定；改使用者的 MCP 設定之前先問過。使用者想用平常的 Chrome 時才用模式 1，agent 沒辦法讓指令一直開著時才用模式 3：

| | 模式 1：使用者自己的 Chrome（`--autoConnect`） | 模式 2：同步專用的 Chrome（`--browser-url`） |
|---|---|---|
| 登入 | 本來就有（使用者平常用的 Chrome） | 使用者在那個視窗自己登入一次，之後會保留 |
| 每次執行 | **每次建立新的除錯連線，Chrome 都會請使用者按允許。** 這是 Chrome 的安全設計，絕對不要想辦法避開 | 不會跳視窗，可以完全自動 |
| 連線期間 agent 碰得到什麼 | 使用者平常 Chrome 裡所有分頁和網站（網銀、公司系統…） | 只有這個設定檔，裡面只登入了 AI 網站 |
| 風險 | 低：每次連線都要使用者點一下 | 同步用的 Chrome 開著時，這台電腦上任何程式都能控制它。這個設定檔只拿來同步，用完就關掉 |

**模式 1 設定**：在 Chrome 打開 `chrome://inspect/#remote-debugging` 並啟用；MCP 伺服器參數 `["chrome-devtools-mcp@1.17.0", "--autoConnect"]`。沒人按「允許」的話，約 60 秒後逾時（對話框可能被其他視窗蓋住）。

**模式 2 設定**（Chrome 不允許在使用者的預設設定檔開遠端除錯，所以要用另一個設定檔）：
1. `python claude_sync.py sync-chrome` 會用 `<root>/chrome-sync-profile` 這個設定檔啟動 Chrome，遠端除錯開在 `127.0.0.1:9222`（要換就用 `--port`），並印出 MCP 參數 `["chrome-devtools-mcp@1.17.0", "--browser-url=http://127.0.0.1:9222"]`。
2. 只有第一次：使用者**自己**在那個視窗登入 gemini.google.com／chatgpt.com／claude.ai。不要替他輸入密碼。網站如果跳出人機驗證，由使用者自己完成，絕對不要想辦法繞過（鐵則 7）。
3. 每次執行：`sync-chrome`（已經開著就沿用）→ 下面的步驟 → `python claude_sync.py sync-chrome --stop`。
4. **確認 Chrome 在指令結束後還活著**：另外再下一次 `sync-chrome --status`（只查看，不啟動）。若未回報 `"running": true`，代表這個 agent 會在指令結束時關閉子行程（例如 Windows 上的 Antigravity），請改用下方 **`--hold`**。只有 `--hold` 與模式 3 都不可用時，才跑 `sync-chrome --launcher-only` 請使用者**雙擊**啟動檔（`start-sync-chrome.cmd`／`.command`／`.sh`）或在一般終端機執行。切勿用排程工作、WMI 等方式繞過宿主程式的行程管控（鐵則 7）。

**模式 2 加 `--hold`：預設方法**：
1. 在終端機以背景／長駐指令啟動 `python claude_sync.py sync-chrome --hold`，**不要等它結束**。連接埠需與 `--browser-url` 一致（預設 `9222`，可用 `policy.json` 的 `sync_chrome_port` 或 `--port` 改）。它印出 `"running": true` 後會留在前景，讓 Chrome 在 agent 的管控範圍內持續開著。
2. 另開指令執行 `sync-chrome --status` 確認，再依序抓取各來源。
3. 全部下載完成後執行 `python claude_sync.py sync-chrome --stop`，Chrome 會關閉、第一個指令印出 `SYNC CHROME ENDED` 正常結束（使用者手動關視窗或超過 120 分鐘／`--minutes` 也會結束）。
4. 若有別的 Chrome 佔用同步設定檔，請使用者先關閉。若 agent 無法長駐指令，改用模式 3 或雙擊啟動檔。
5. 遇人機驗證由使用者在該視窗自行點選，切勿繞過（鐵則 7）。

**模式 3：讓 MCP 伺服器自己開同步專用 Chrome**（agent 無法長駐指令時的備案）：
1. `python claude_sync.py sync-chrome --mcp-config` 印出的 `fallback_mode_3` 為 `npx -y chrome-devtools-mcp@1.17.0 --userDataDir=<root>/chrome-sync-profile`。改動 MCP 設定（如 `mcp_config.json`）前先問使用者，改完重載 MCP 伺服器。
2. 首次呼叫瀏覽器工具時 Chrome 會自動啟動，因隸屬 MCP 伺服器，不會在指令結束時被關。
3. 共用模式 2 的 `<root>/chrome-sync-profile`。若網站拒絕自動化瀏覽器登入，請使用者先用 `sync-chrome --launcher-only` 登入一次並關閉視窗，再由模式 3 沿用（macOS／Linux 設定會自動附帶 `--ignoreDefaultChromeArg` 以共用金鑰庫）。切勿繞過登入檢查（鐵則 7）。
4. 同一設定檔一次只能開在一個 Chrome：勿同時開啟啟動檔 Chrome 與模式 3。
5. 若因自動化啟動而反覆跳人機驗證，該網站改用模式 2（`--hold`）。切勿改參數隱藏自動化標記。

**執行（三種模式都一樣）**：在來源網站開啟或選取分頁（`new_page`／`select_page`）→ 用 `evaluate_script` 傳入 **`sourcePath` = `source_path`** 與 `pageId`（會立即回傳 `started …` 並在頁面內續跑）→ 每 30–60 秒用 `poll_function` 輪詢，直到 `status` 開頭為 `done`、`paused` 或 `error`（遇 `error` 停下並讀 `references/site-changed-TW.md`）→ `find-download <來源>`。**不要打開或把腳本貼進呼叫**：內含所有已知對話 ID，傳路徑每次可省數萬 token（僅在工具不支援 `sourcePath` 時改傳內容）。不要透過工具回傳資料（匯出檔可能超過 10 MB，一律由腳本下載）。若 `find-download` 找不到檔案，用 `--dir` 指定路徑。

**安全說明（跟使用者講清楚）**：腳本只在使用者自己的瀏覽器與登入狀態下呼叫網站內部 API，結果只存成本機檔案、不傳往別處，且腳本為可讀純文字。

## 各平台備註（完整測試紀錄見 `references/testing-TW.md`；首次使用請跑第 0 步 k 冒煙測試）
### Google Antigravity
- 安裝位置：專案層級 `<專案>/.agents/skills/notebooklm-chat-sync/`；全域可用 `npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` 裝進 `~/.gemini/config/skills/`（Windows 必加 `--copy`；放好後問 agent 列出可用 skills 驗證）。
- 若 `nlm` 報 `uv trampoline failed to canonicalize script path` 或 `doctor` 出現 `warn_nlm_duplicate_msix`，讀 **`references/host-env-TW.md`** 並執行 `python claude_sync.py setup-nlm` → 關閉 Claude 桌面版 → 在一般 PowerShell 執行 `setup-nlm --apply --clean-old`。這不是登入問題，勿為此刷新登入。
- **終端機子行程會在指令結束時關閉**（`bg` 與分離式 `sync-chrome` 都會被關）：上傳改用前景分批執行（`upload … --limit 50`，重跑到完），同步專用 Chrome 改用模式 2 加 `--hold`（若 MCP 仍是 `--userDataDir`，問一次是否改成 `--browser-url`）。模式 1（`--autoConnect`）不受影響。
- 瀏覽器：Antigravity 內建瀏覽器採獨立設定檔、無登入狀態，也不能執行任意頁面 JS（不適用方式 A），請改用方式 A2（`chrome-devtools-mcp`）或方式 B。

### ChatGPT Work（ChatGPT 桌面版）
- **只有「本機（Local）模式」能用**：雲端 Work 和網頁版碰不到使用者的電腦、檔案和 nlm，這個 skill 在那裡跑不起來，要直接跟使用者說明。
- 安裝：桌面版 Skills → Create → Upload from your computer（接受 zip 還是資料夾，未實測）。Codex CLI 的使用者層級位置是 `~/.agents/skills/`。
- 瀏覽器：Chrome plugin 用的是使用者平常的 Chrome；能不能執行任意頁面 JS 未實測。不行就走 B。

### Claude Code／Claude 桌面版本機模式
- shell 就是使用者電腦，照這份做。Claude in Chrome 能在使用者真的 Chrome 跑 JS，下載也能用（推論）。

### 其他支援 Agent Skills 的工具（Codex CLI、Gemini CLI、Cursor…）
- 只要能在使用者電腦執行指令，照這份做；瀏覽器那段一律可以走 B。

## 不支援的情況
沒有辦法在使用者電腦執行指令的環境（純聊天、網頁版、雲端執行的 agent），這個 skill 無法運作：nlm 和 Google 登入都在使用者電腦上。直接跟使用者說明，建議改用支援本機執行的桌面版 agent。

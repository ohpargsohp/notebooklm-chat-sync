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

**模式 1 設定**：在 Chrome 打開 `chrome://inspect/#remote-debugging` 並啟用；MCP 伺服器參數 `["chrome-devtools-mcp@1.17.0", "--autoConnect"]`。2026-12-13 實測（Antigravity，Windows）：伺服器找得到 Chrome，接著等使用者按允許；沒人按「允許」的話，大約 60 秒後連線逾時（那個對話框可能被其他視窗蓋住）。

**模式 2 設定**（Chrome 不允許在使用者的預設設定檔開遠端除錯，所以要用另一個設定檔）：
1. `python claude_sync.py sync-chrome` 會用 `<root>/chrome-sync-profile` 這個設定檔啟動 Chrome，遠端除錯開在 `127.0.0.1:9222`（要換就用 `--port`），並印出 MCP 參數 `["chrome-devtools-mcp@1.17.0", "--browser-url=http://127.0.0.1:9222"]`。
2. 只有第一次：使用者**自己**在那個視窗登入 gemini.google.com／chatgpt.com／claude.ai。不要替他輸入密碼。網站如果跳出人機驗證，由使用者自己完成，絕對不要想辦法繞過（鐵則 7）。
3. 每次執行：`sync-chrome`（已經開著就沿用）→ 下面的步驟 → `python claude_sync.py sync-chrome --stop`。
4. **確認 Chrome 在你的指令結束後還活著**：另外再下一次 `sync-chrome --status`（只查看，不會啟動任何東西）。如果沒有回報 `"running": true`，代表這個 agent 會在指令結束時關掉它的終端機啟動的所有程式，連分離的也一樣（實測：Windows 上的 Antigravity，2026-12-16；那裡的 `bg` 背景工作也是這樣被關掉）。這時改用下面的 **`--hold`**。`--hold` 和模式 3 都不能用時，才改跑 `sync-chrome --launcher-only`，請使用者**雙擊**它回報的檔案（Windows 是 `<root>/sync/start-sync-chrome.cmd`，macOS 是 `.command`，Linux 是 `.sh`），或在一般終端機執行；這樣啟動的 Chrome 不屬於 agent。不要用其他方法繞過 agent 的程式管控（排程工作、WMI 之類）：那是宿主程式的決定（鐵則 7）。

**模式 2 加 `--hold`：預設方法**（2.13；不用雙擊任何東西，「指令一結束就關掉它開的程式」的 agent 也能用；2027-01-01 在 Windows 的 Antigravity 實測）：
1. 在終端機執行 `python claude_sync.py sync-chrome --hold`，**不要等它結束**（用 agent 自己的終端機工具，當成背景或長時間執行的指令來開）。連接埠要跟 MCP 設定裡 `--browser-url` 的一樣：預設 9222，可以用 `policy.json` 的 `sync_chrome_port` 或 `--port` 改。它印出 `"running": true` 之後會故意一直開著：Chrome 屬於這個指令，指令還在，Chrome 就不會被關。這是在 agent 的管控範圍內做，沒有繞過它。
2. 另外下一個指令 `sync-chrome --status` 確認，再照下面的步驟抓每個來源。
3. 全部抓完、下載完之後：`python claude_sync.py sync-chrome --stop`。Chrome 會關掉，第一個指令也會自己結束，印出 `SYNC CHROME ENDED`。使用者關掉視窗，或超過 120 分鐘（`--minutes`）也會結束。
4. 如果它說有別的 Chrome 正在用同步的設定檔，請使用者關掉那個視窗。如果這個 agent 沒辦法讓指令一直開著，就改用模式 3 或雙擊啟動檔。
5. 網站跳出「確認你是人類」時，由使用者在那個視窗自己點，不要想辦法繞過（鐵則 7）。

**模式 3：讓 MCP 伺服器自己開同步專用 Chrome**（2.9.6；agent 沒辦法讓指令一直開著時的備案）：
1. `python claude_sync.py sync-chrome --mcp-config` 印出的 `fallback_mode_3` 就是這個設定：`npx -y chrome-devtools-mcp@1.17.0 --userDataDir=<root>/chrome-sync-profile`。把它放進 agent 的 MCP 設定，取代 `--browser-url`／`--autoConnect`（Antigravity 是 `mcp_config.json`；改之前先問使用者），再重新載入 MCP 伺服器。
2. 每次執行都不用先開東西：第一次用到瀏覽器工具時，Chrome 會用這個設定檔自己打開。它屬於 MCP 伺服器，而 MCP 伺服器是 agent 程式自己啟動、一直開著的，不是終端機指令，所以指令結束時不會被關掉（2026-12-31 在 Windows 的 Antigravity 實測：由 MCP 伺服器開啟，跑過好幾個指令、幾分鐘後都還開著）。
3. 和模式 2 用同一個設定檔，所以在那裡登入過的會繼續有效。如果還沒登入，使用者在打開的視窗裡自己登入。有些網站不讓自動化工具開的瀏覽器登入：這時請使用者用啟動檔（`sync-chrome --launcher-only`）登入一次、關掉那個視窗，模式 3 就會沿用登入狀態。macOS／Linux 印出的設定會多兩個 `--ignoreDefaultChromeArg`，讓兩邊用同一個金鑰庫，才讀得到登入（Linux 檢查過，還沒在真的 Mac 上試）。絕對不要想辦法繞過網站的登入檢查（鐵則 7）。
4. 同一個設定檔一次只能被一個 Chrome 打開：啟動檔開的 Chrome 和模式 3 不要同時用。
5. 因為這個 Chrome 是程式開的，網站可能會跳出「確認你是人類」（2026-12-31 在 claude.ai 遇到，同一天稍早還可以用）。使用者可以在那裡自己點。如果一直重複跳出來，這個網站就改用模式 2（`--hold`），讓使用者在一般方式開啟的 Chrome 裡完成驗證。絕對不要改設定去隱藏「瀏覽器由程式控制」這件事。

**執行（三種模式都一樣）**：在來源網站開一個分頁或選取現有分頁（`new_page`／`select_page`）→ 用 `evaluate_script`，**`sourcePath` 填 `source_path`**，並給分頁的 `pageId`（它會馬上回傳 `started …`，工作在頁面裡繼續跑）→ 每 30–60 秒用 `poll_function` 執行一次 `evaluate_script`，直到 `status` 開頭是 `done`、`paused` 或 `error`（遇到 `error` 就停，讀 `references/site-changed-TW.md`）→ `find-download <來源>`。**不要打開腳本檔，也不要把內容貼進呼叫裡**：裡面列了所有已上傳的對話（作者的清單是 83 KB），只給路徑每次可以省幾萬 token。工具沒有 `sourcePath` 參數時，才把檔案內容當成函式傳進去。不要透過工具把資料傳回來：一次匯出可能超過 10 MB，所以讓腳本自己下載。如果 `find-download` 找不到檔案，問使用者那個 Chrome 把下載存在哪裡，再用 `--dir` 指定。

狀態：模式 1 的連線實測到跳出允許視窗為止；`--as-function` 和 `sync-chrome` 在 Linux 用假的程式測過（2026-12-14）。模式 3 在真實帳號實測過（Windows 的 Antigravity，2026-12-31）：Chrome 用同步設定檔打開，Claude 的登入還在，抓到新對話並下載成檔案。`sourcePath` 用 Chrome DevTools MCP 1.17.0 在 Linux 測過（2026-12-31）。

**安全說明（跟使用者講清楚）**：腳本用的是那個網站自己的內部 API，在使用者自己的瀏覽器、自己的登入狀態下讀他自己的對話，結果只存成他電腦上的檔案，不會送到別的地方。腳本是開放的文字檔，使用者可以先打開看。

## 各平台備註（未實測的都標了，第一次用請先做 SKILL.md 第 0 步 k 的冒煙測試）
### Google Antigravity
- 安裝位置：專案層級 `<專案>/.agents/skills/notebooklm-chat-sync/`（舊版也認 `.agent/skills/`）。全域位置官方文件寫法不一致：`~/.gemini/antigravity/skills/` 和 `~/.gemini/config/skills/` 都出現過。**驗證方法**：放好之後問 agent「列出你可用的 skills」，看有沒有 `notebooklm-chat-sync`。
- 用 skills CLI 安裝（2026-12-13 實測，Windows、skills CLI 1.10.1）：`npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` 把整個資料夾（含 `scripts/`、`references/`）裝到 `~/.gemini/config/skills/`，開新的 Antigravity 對話就列得出這個 skill。Windows 上要加 `--copy`（有人回報捷徑方式在 Windows 上不能用）。沒加 `-g` 會裝在目前所在的資料夾。
- 如果 `nlm` 報 `uv trampoline failed to canonicalize script path`，或 `doctor` 出現 `warn_nlm_duplicate_msix`，請讀 **`references/host-env-TW.md`**，執行 `python claude_sync.py setup-nlm`（乾跑）→ 關閉 Claude 桌面版後在一般 PowerShell 執行 `setup-nlm --apply --clean-old`。這不是登入問題，不要為此刷新登入。
- **從它的終端機啟動的程式，指令一結束就會被關掉**（2026-12-13、2026-12-16 實測，Windows）：`bg` 冒煙測試一直是 `died`（裡面的 `doctor` 沒跑完），`sync-chrome` 開的 Chrome 也在指令結束時被關掉。所以在 Antigravity 裡：上傳改在前景分批跑（`upload … --limit 50`，重跑到沒有剩下為止，已上傳的會自動略過）；同步專用 Chrome 用模式 2 加 `--hold`，這是這裡的預設（2027-01-01 實測：Chrome 自己打開、抓到 Claude 對話、把一篇續聊的對話換成新版、Chrome 自己關掉）。MCP 設定還是 `--userDataDir`（模式 3）時，問一次使用者要不要改成 `--browser-url`。模式 1（`--autoConnect`）不受影響，因為它連的是使用者自己的 Chrome。
- 瀏覽器（2026-12-13 實測，Windows 版 Antigravity App）：內建瀏覽器用的是另一個設定檔，沒有使用者的登入；瀏覽器代理也不能在頁面執行自訂 JS，所以方式 A 在這裡行不通。請用方式 A2（Antigravity App 可以加 MCP 伺服器，加上 `chrome-devtools-mcp` 後不用重開就生效）或方式 B。Antigravity IDE 的文件提到一個「Browser JavaScript Execution」設定，每次執行前會先問，這個版本沒測過。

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

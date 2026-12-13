# 平台：Claude 桌面版／claude.ai（雲端＋電腦橋接）

**什麼時候讀這份**：你的工具裡有 `device_*`（例如 `mcp__remote-devices__device_bash`、`device_commit_files`）或 Desktop Commander。也就是說，**你在雲端，使用者的電腦是透過橋接連進來的**。
如果你的 shell 本身就跑在使用者電腦上（Claude Code、Claude 桌面版本機模式），改讀 `platform-local.md`。

## 能力對照
| SKILL.md 說的能力 | 在這裡用什麼 |
|---|---|
| 在使用者電腦執行指令 | `device_bash`；沒有就用 Desktop Commander 的 `start_process` |
| 把雲端的檔案寫回使用者電腦 | `device_commit_files`（先用 `get_device_info` 看 `connectedFolders` 有沒有 `<root>`，沒有就 `device_request_folder_access` 要 `<root>`。使用者不在電腦前時提示會逾時，要等他在桌面版前面再要） |
| 在已登入的頁面跑 JS | 內建瀏覽器的 javascript 工具；或 Claude in Chrome（使用者真的 Chrome） |
| 問使用者 | `AskUserQuestion` |
| 排程回來驗收 | `send_later`（內容只寫事實，見鐵則 16） |
| 分類確認 | `build_review_xlsx.py` 做出 xlsx；可以上傳成 Sheets 試算表（`importFile`）給使用者在對話裡改，改完用 `readSheets` 讀回「改成」欄。使用者說「開始匯入」時，跑 `assign` 之前再讀一次表，他可能在對話之外改過 |

小技巧：Desktop Commander 的 `write_file` 預設不覆蓋已存在的檔，要覆蓋就明確帶 `mode: "rewrite"`。

## 抓取：產生腳本
`python claude_sync.py snippet <claude|chatgpt|gemini>`（**不加** `--auto-download`，因為內建瀏覽器不能下載），把產生的 `<root>/scratch/<來源>_snippet_ready.js` 讀出來，用 javascript 工具在已登入頁面整段送出，再輪詢 `window.__cl`／`__gpt`／`__gem` 的 `status`。細節看 `sources.md`。

## 搬運資料：瀏覽器 → 雲端 → 使用者電腦（依序嘗試）
1. **瀏覽器下載**：用 Claude in Chrome 時，可以加 `--auto-download` 或呼叫 `window.__xxxDownload()`，檔案會到使用者的下載資料夾，再在電腦上跑 `python claude_sync.py find-download <來源>`。**內建瀏覽器不能下載**（實測：程式觸發和真實點擊都存不到）。
2. **分段回傳（內建瀏覽器實測可靠）**：
   - 頁面把要搬的資料 gzip → base64，切成每段 240,000 字（遠端工具單次輸出上限約 262KB，實測）。
   - 先呼叫 `JSON.stringify(await window.__xxxPackAll())`（`__gemPackAll`／`__clPackAll`／`__gptPackAll`），拿到 `b64` 長度、`chunks` 段數和這一批的 `tag`。
   - 對每段呼叫 `window.__xxxChunk(i)`，一次可以平行 10 個。輸出太大會被存成檔案，這正是要的。存在哪裡看你在哪個 Claude 環境：有的在 `/tmp/claude-tool-results/`，有的在 `~/.claude/projects/…/tool-results/`（實測：雲端對話是後者，檔名是亂碼）。`collect_chunks.py` 兩個地方都會找；都找不到時，它會列出找過哪裡，你再用 `--dir <資料夾>` 指給它。
   - 跑 `python3 collect_chunks.py <b64總長> <段數> /mnt/user-data/outputs/<檔名>.json <tag>`：只收這一批的段，檢查缺段、總長度、解壓，任一項不對就停，不寫檔。
   - **一定要帶 tag**：同一個 session 裡，前一批的第 0、1、2…段還在暫存資料夾裡，段號會重複。沒有 tag 就可能把兩批拼在一起。檔名是亂碼的環境，沒有 tag 根本讀不到。
   - `device_commit_files` 寫到 `<root>/exports/<來源>/`，再比對 SHA256：雲端跑 `sha256sum <檔>`，電腦上跑 `python claude_sync.py sha256 <檔>`，兩邊一樣才往下。
   - 實測：746 篇、14.6MB → 46 段，約 3 分鐘傳完。
   - **最後一段太短會被直接顯示、不存成檔案**（實測：約 10 萬字以下的輸出不會存檔），collect 就會說缺段。三支 snippet 的 `__xxxChunk(i)` 都會把短段補上 `#PAD###…` 到 20 萬字，`collect_chunks.py` 會把 `#` 之後全部切掉（base64 裡不會有 `#`）。
   - **記錄哪些已經搬走**（ChatGPT）：分好幾批搬時，`__gptPackAll()` 預設只打包還沒搬走的。組回、比對 SHA256 成功後，才呼叫 `await window.__gptMarkPacked('<tag>')` 記成已搬走；tag 不對它會拒絕。要重搬全部就用 `__gptPackAll({ all: true })`。
3. **不要用剪貼簿**（實測）：`navigator.clipboard` 被拒；`execCommand('copy')` 只有使用者本人點擊有效。一次塞 12MB 還會讓頁面整個卡死、資料全失。
4. **不要開 localhost 接收器**或其他繞過安全機制的方法（鐵則 7）。

## Windows：Claude 桌面版是 MSIX 程式（2026-12-13 實測）
Windows 版 Claude 桌面版是用 MSIX 套件安裝的。它透過橋接在電腦上執行的每個指令，都跑在這個套件的容器裡；容器寫進 `%APPDATA%` 的東西，Windows 會不聲不響地轉到套件自己的私人資料夾 `%LOCALAPPDATA%\Packages\<套件>\LocalCache\Roaming\`。

2026-12-14 實測：透過橋接開的 shell（Claude → cmd → node → PowerShell）**沒有套件身分**（`GetCurrentPackageFullName` 回「不屬於任何套件」），但它寫進 `%APPDATA%` 的檔案還是落在 `Claude_…\LocalCache\Roaming\`；在容器裡看，兩邊會合併成同一個 `%APPDATA%`。所以問 Windows「我是不是套件」偵測不到這件事；`doctor` 改成寫一個很小的測試檔、馬上刪掉，結果記在 `appdata_redirected`。

在 Claude 裡安裝 `nlm`（`uv tool install …`）會發生什麼：
- 工具環境被放進 `…\LocalCache\Roaming\uv\tools\notebooklm-mcp-cli\`，但 `~\.local\bin\nlm.exe`（不在 `AppData` 底下）留在真實硬碟上。`nlm.exe` 是一個小轉接器，裡面寫死了 `%APPDATA%\uv\tools\notebooklm-mcp-cli\Scripts\python.exe` 這個路徑。
- 在 Claude 裡面，這個路徑會被容器轉過去，所以一切正常。同一台電腦的其他地方（Antigravity、一般的 PowerShell、其他 agent）這個路徑不存在，`nlm` 會報 `uv trampoline failed to canonicalize script path`。
- Google 登入資料存在 `~\.notebooklm-mcp-cli\`，不在 `AppData` 底下，所以兩邊共用，不用重新登入。

怎麼處理：
- **Windows 的標準步驟（只用 Claude 的人也一樣）**：第一次同步前，請使用者自己開一般的 PowerShell 視窗（開始功能表 → PowerShell），在那裡安裝 `nlm`；`appdata_redirected` 有值時，`doctor` 的 `fix_nlm` 會給出確切指令。agent 沒辦法代勞：它啟動的每個程式都會被轉向（實測）。這樣裝的 `nlm` 在真實硬碟上，這台電腦上每個 agent 都能用，Claude 被重設或解除安裝（`LocalCache` 會被清空）也不受影響。Claude 透過合併畫面一樣讀得到（依上面的測試推論；還沒在沒有私人副本的電腦上測過）。代價是使用者要自己貼一兩行，只有一次。
- macOS／Linux：那裡的 Claude 桌面版不是 MSIX，以上都不適用；agent 照平常方式、問過後安裝 `nlm`。
- 如果已經透過 Claude 裝了，在別的地方跑 `doctor` 會回報 `nlm_cause` 和 `fix_nlm`。修法（把資料夾複製到真實的 `%APPDATA%`，或建立 junction）**一定要在 Claude 外面執行**：在 Claude 自己的 shell 裡跑，寫入會被轉回私人那份，真實硬碟上什麼都沒變（推論，與上面的實測一致）。遇到這個錯誤，絕對不要用 `--force` 重裝，也不要去更新登入。
- **診斷的教訓**：Claude 橋接 shell 看到的 `%APPDATA%` 是容器裡的畫面，不是真實硬碟。要下「檔案存在／不存在」的結論之前，也要從容器外面看一次。

## 安裝
把整個 `notebooklm-chat-sync` 資料夾壓成 zip（或 `.skill`），在 Claude 的 Skills 設定上傳。Claude Code：放到 `~/.claude/skills/notebooklm-chat-sync/`。

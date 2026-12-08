---
name: "notebooklm-chat-sync"
description: 把 Claude、ChatGPT、Gemini（或其他 AI）的對話增量同步到 NotebookLM：檢查並補齊環境、只傳新的、有更新的換新版、先分類給使用者確認再上傳。說「同步 Claude／ChatGPT／Gemini 對話到 NotebookLM」時用。
---

# AI 對話 → NotebookLM 增量同步（通用版 v3.3）

支援 Claude、ChatGPT、Gemini，並可以照「新增來源」清單接上其他 AI。
不假設任何一台特定電腦：每次都先做環境檢查，缺什麼補什麼，補不了的（登入、授權）才請使用者做。
用繁體中文、口語、詳細回報。技術結論標註「實測／推論／假設」。

程式都在這個 skill 的 `scripts/` 資料夾（清單見最後一節）。要用時整份複製到使用者電腦的 `<root>\sync\`。
做法：把檔案放進 `/mnt/user-data/outputs/` 再用 `device_commit_files`，或用能寫檔的本機工具寫入。不要手抄程式碼。

## 鐵則
1. **資料不放系統碟**。Windows 預設用第一個非系統碟的 `X:\Data\Claude`；只有一個碟或 macOS／Linux 用 `~/Data/Claude`。可用環境變數 `CLAUDE_SYNC_ROOT` 或 `--root` 指定。暫存一律放 `<root>\scratch`。
2. **只上傳沒傳過的**：以對話 ID 判斷，不用標題（實測：兩份同名對話用標題配對會配反）。
3. **有更新的舊對話換新版**：先傳新版 → 驗證來源數 → 才把舊版記成待刪。新版失敗就不動舊版。
4. **刪除是永久的**（NotebookLM 沒有垃圾桶）：刪來源、刪筆記本前一定先問，拿到明確的「好」才刪。
5. **空白對話跳過**。
6. **找不到上傳清單（ledger）時，絕不把全部當新的重傳**。先用 `rebuild-ledger` 從 NotebookLM 重建。
7. **登入、密碼、存檔視窗由使用者自己操作**，不要繞過瀏覽器或 App 的安全機制。被擋了就換方法，不要硬闖（見「搬運資料」）。
8. **安裝軟體前先問**：列出要裝什麼、從哪裡裝，只用 winget／brew／apt／pip／uv 等官方來源。
9. **分類先給使用者確認，確認後才上傳**：用試算表呈現（`build_review_xlsx.py`），使用者說「確認」或改完才往下。
10. **不同 AI 來源要混放還是分開，第一次就問使用者**，答案寫進 `<root>\sync\policy.json` 的 `notebook_layout`，之後照做。實測：使用者要求 Gemini 另外放「Gemini｜分類」筆記本，不跟 Claude 混。
11. **任何「填寫／覆寫」步驟只要對不上就停，不存檔**。實測教訓：第一版填分類的腳本對不上時存了空結果，把整份 assign 清空，只能重跑 `plan`。現在一律用 `claude_sync.py assign`，它會擋。
12. **瀏覽器端抓的資料要邊抓邊存**（IndexedDB），不要只放頁面記憶體。實測：頁面卡死，記憶體裡 646 篇全失。

## 架構：五段接力（所有來源共用）
資料只在「已登入的瀏覽器」裡讀得到，上傳工具 `nlm` 只在使用者電腦上，Claude 在雲端。三方沒有一個能同時碰到兩頭，所以設計成接力：

| 段 | 在哪裡 | 做什麼 | 用的檔案 |
|---|---|---|---|
| 1 抓取 | 瀏覽器（內建或 Chrome） | 用網頁自己的內部 API 只抓 NEW + CHANGED | `<來源>_snippet.js` |
| 2 搬運 | 瀏覽器 → 雲端 → 使用者電腦 | 依序嘗試：下載 → 分段回傳（見下節） | `collect_chunks.py` |
| 3 轉換 | 使用者電腦 | 轉成標準格式 | `<來源>_sync.py import` |
| 4 分類確認 | 雲端 + 使用者 | Claude 逐篇分類，做成試算表給使用者確認 | `build_review_xlsx.py`、`claude_sync.py assign` |
| 5 上傳記帳 | 使用者電腦 | 背景上傳、驗證、記進 ledger | `claude_sync.py upload` |

**標準格式（所有來源的轉換器都要輸出這個）**：一個 list，每筆是 `{id, name, updated_at, msgs, text}`。
- `id`：全域唯一，非 Claude 來源要加前綴（ChatGPT `gpt-`、Gemini `gem-`），不會跟 Claude 的 UUID 撞號。
- `name`：來源標題，前面加來源標記（`【GPT】`、`【Gemini】`），在 NotebookLM 裡一眼分得出。
- `updated_at`：UTC ISO 字串。各來源的精度要跟瀏覽器腳本的比對方式一致（Gemini 取整數毫秒），否則會誤判成「有更新」。
- `msgs`：有內容的回合數，0 會被當成空白跳過。
- `text`：第一行 `# 【來源】標題`，接著**一定要有** `- 最後更新：YYYY-MM-DD` 和 `- 連結：<原對話網址>` 兩行。這兩行是錨點：ledger 不見時，`rebuild-ledger` 靠它們從 NotebookLM 重建。

**新增一個 AI 來源的清單**（例如 Perplexity）：
1. 在已登入頁面看網路請求，找出「對話清單」和「讀一篇」的內部 API，記下分頁方式、哪一格是使用者文字和畫面上那個回答。
2. 照 `gemini_snippet.js` 的骨架寫 `<來源>_snippet.js`：只抓 NEW + CHANGED、存 IndexedDB、兩條 worker、有 429 重試、提供打包與分段函式。
   - 內部 API 的代號、參數、欄位位置都集中放在檔案最上面的 `CFG` 區塊。
   - 一定要有自我檢查：正式抓之前先驗證登入、清單、ID 格式、時間、讀一篇有文字，不過就停。清單篇數比上次少太多也要停。原則是**寧可報錯停下，也不要「成功」跑出空資料**。
   - 試讀要**試前幾篇、找到 1 篇完整問答就過**，不要只看最新一篇：最新的可能剛好是空白或只傳圖片（實測 Gemini 746 篇裡有 7 篇沒有使用者文字），只看 1 篇會誤判停機。
   - **程式裡每個「找不到就退回預設值」的地方都要驗**：退回機制會把改版藏起來。例如 Gemini 找不到畫面上那個回答時會退回第一個候選，Canvas 欄位不見時會變成「沒有 Canvas」，兩種都不會報錯。要嘛在自我檢查裡驗（指標對不對得到），要嘛找一個交叉證據（回答裡有 Canvas 標記，Canvas 內容就不能是空的），正式跑時也要統計。
3. 照 `gemini_sync.py` 寫 `<來源>_sync.py`：提供 `import`／`known`／`stats`，輸出標準格式。
4. 在 `claude_sync.py` 的 `rebuild()` 裡，把新來源的連結格式加進 regex，對應到 ID 前綴；`assign` 的 `look()` 加上前綴；`SYNC_NB_RE` 加上筆記本開頭。
5. 先用 3 篇真資料小量測試，抽看 NotebookLM 裡的內容格式，再全量跑。

## 第 0 步：環境檢查與自動補齊（每次都做，照順序）
| # | 依賴 | 怎麼檢查 | 缺了怎麼補 |
|---|---|---|---|
| a | 能在使用者電腦執行指令 | 看 session 有沒有 `device_bash`、Desktop Commander 的 `start_process`、或本機 Bash。用它查 OS 和 shell | 都沒有 → 請使用者在 Claude 桌面版開這個對話並連接電腦 |
| b | Python ≥ 3.10 | `python --version`（Windows 也試 `py -3`；mac／Linux 試 `python3`） | 問過後裝：Windows `winget install -e --id Python.Python.3.12`；macOS `brew install python@3.12`；Linux `sudo apt-get install -y python3`（推論，未實測） |
| c | 資料夾與程式 | 找 `<root>\sync\claude_sync.py`、`<root>\claude-chats-all\uploaded_ledger.json` | 沒有程式，或 `doctor` 的 `script_version` 比 `scripts/claude_sync.py` 舊 → 先備份舊檔，再把 `scripts/` 裡要用的檔案複製到 `<root>\sync\`。`gemini_sync.py`、`chatgpt_sync.py` 要跟 `claude_sync.py` 放同一個資料夾（它們會 import 它） |
| d | 總檢查 | `python claude_sync.py doctor` → JSON：版本、nlm、登入、筆記本數、資料位置、清單筆數 | 照 `fix_*` 欄位處理 |
| e | nlm（notebooklm-mcp-cli） | doctor 的 `nlm` 是 null | 問過後：先有 uv（Windows `winget install -e --id astral-sh.uv`／macOS `brew install uv`／`python -m pip install --user uv`），再 `uv tool install --python 3.12 notebooklm-mcp-cli`。一定要 `--python 3.12`（實測：預設挑到 3.10 會裝失敗） |
| f | NotebookLM 登入 | doctor 的 `nlm_auth_ok` | false → **先跑 `nlm auth refresh`**，會用已存的 Google 登入自動更新（實測 2026-12-03、12-08 都成功）。再 `nlm login --check`。還失敗才背景跑 `nlm login`，請使用者自己登入。cookie 約 2–4 週過期 |
| g | 上傳清單 | doctor 的 `root`、`ledger_entries` | `root` 是 null：以前同步過（doctor 的 `sync_notebooks` 有東西）→ 背景跑 `rebuild-ledger --root <root_proposed>`（76 本實測約 40 分鐘）；完全沒有 → `init --root <root_proposed>` |
| h | 來源網站登入 | 在瀏覽器頁面用 javascript 工具測：Claude `fetch('/api/organizations')`、ChatGPT `fetch('/api/auth/session')` 有 accessToken、Gemini `window.WIZ_global_data.SNlM0e` 存在 | 沒登入 → 請使用者在那個瀏覽器登入。沒有瀏覽器工具 → 改走該來源的官方匯出 |
| i | 筆記本容量 | doctor 的 `notebooks`；到 95 本會出現 `warn_notebook_cap` | 實測到 100 本時建立會回 `RESOURCE_EXHAUSTED`。`assign --create` 超過 95 本會自己停。要新增前先問使用者要合併哪些，不要自己刪 |
| j | 資料夾存取權（雲端寫回電腦用） | `get_device_info` 的 `connectedFolders` 有沒有 `<root>` | 用 `device_request_folder_access` 要 `<root>`。使用者不在電腦前時提示會逾時，要等他在桌面版前面再要 |

執行小技巧：
- Windows PowerShell 跑 Python 前設 `$env:PYTHONIOENCODING="utf-8"; [Console]::OutputEncoding=[Text.Encoding]::UTF8`，否則中文亂碼或 cp950 錯誤。PowerShell 的 `>` 重導會寫成 UTF-16，Python 讀的時候要用 `encoding="utf-16"`，或改用 `| Out-File -Encoding utf8`。
- 中文內容寫成 .py 檔再執行，不要塞在指令列。
- Desktop Commander 的 `write_file` 預設不覆蓋已存在的檔，要覆蓋就明確帶 `mode: "rewrite"`。

## 搬運資料：依序嘗試（瀏覽器 → 使用者電腦）
1. **瀏覽器下載**：腳本觸發下載，請使用者存到 `<root>\exports\<來源>\`。**內建瀏覽器不能下載**（實測：程式觸發和真實點擊都存不到）。Claude in Chrome 的下載可以用（推論，未實測）。
2. **分段回傳（內建瀏覽器實測可靠）**：
   - 頁面把要搬的資料 gzip → base64，切成每段 240,000 字（遠端工具單次輸出上限約 262KB，實測）。
   - 先呼叫 `JSON.stringify(await window.__xxxPackAll())`（`__gemPackAll`／`__clPackAll`／`__gptPackAll`），拿到 `b64` 長度、`chunks` 段數和這一批的 `tag`。
   - 對每段呼叫 `window.__xxxChunk(i)`，一次可以平行 10 個。輸出太大會被存成 `/tmp/claude-tool-results/` 下的檔案，這正是要的。
   - 跑 `python3 collect_chunks.py <b64總長> <段數> /mnt/user-data/outputs/<檔名>.json <tag>`：只收這一批的段，檢查缺段、總長度、解壓，任一項不對就停，不寫檔。
   - **一定要帶 tag**：同一個 session 裡，前一批的第 0、1、2…段還在暫存資料夾裡，段號會重複。沒有 tag 就可能把兩批拼在一起（長度檢查通常會擋下來，但不要靠它）。
   - `device_commit_files` 寫到 `<root>\exports\<來源>\`（需要第 0 步 j），再在電腦上比對 SHA256。
   - 實測：746 篇、14.6MB → 46 段，約 3 分鐘傳完。
3. **不要用剪貼簿**（實測）：`navigator.clipboard` 被拒；`execCommand('copy')` 只有使用者本人點擊有效，模擬點擊第二次起被 App 擋。一次塞 12MB 還會讓頁面整個卡死、資料全失。
4. **不要開 localhost 接收器**或其他繞過安全機制的方法（鐵則 7）。

## 共用流程（資料已經在 `<root>\exports\<來源>\` 之後）
1. **轉換**：`python <來源>_sync.py import <檔>`（Claude 的匯出已是標準格式，跳過），再 `stats` 看總數、空白數、最長的幾篇。
2. **規劃**：`python claude_sync.py plan <標準格式.json>` → 列出 NEW／CHANGED／UNCHANGED，產生 `.assign.json`。
   - **CHANGED 突然出現幾十、幾百篇就先停下來查**：可能是來源網站大量重設了時間戳記（實測：Gemini 2026-12-04 一次重設 538 篇）。
3. **分類**：列出每篇 NEW 的標題和使用者第一句話，由你逐篇判斷（不要用關鍵字規則），寫成 `classification.json`：`{對話ID: 筆記本名稱}`。
   - 空白、只有一兩個字、成人內容、被拒絕的請求 → `"（建議不匯入）"`。
   - 標題本身就敏感的（例如涉及個人隱私）→ 記下 ID，做表時用 `--hide` 隱藏。
   - CHANGED 不用分類，會放回原本那本。
4. **給使用者確認**：`python3 build_review_xlsx.py <標準格式.json> classification.json review.xlsx --existing nb_list.json --hide <ids>`。
   - `nb_list.json` 是 `nlm notebook list --json` 的輸出。
   - 把 xlsx 上傳成 Sheets 試算表（`importFile`），請使用者看「總覽」和「明細」，要改的在「改成」欄選。
   - 使用者改了就讀回「改成」欄，更新 `classification.json`。
5. **填筆記本**：`python claude_sync.py assign <assign.json> classification.json`。
   - 有筆記本不存在時，它會列出來並停下：問過使用者後，加 `--create` 重跑。
   - 對不上、或超過 95 本，都會停而且不存檔。
6. **上傳（背景）**：
   - Windows：`Start-Process python -ArgumentList '-u','<root>\sync\claude_sync.py','upload','<標準格式.json>','<assign.json>' -WorkingDirectory <root>\sync -RedirectStandardOutput <root>\scratch\upload_YYYYMMDD.log -RedirectStandardError <root>\scratch\upload_YYYYMMDD.log.err -WindowStyle Hidden -PassThru`
   - mac／Linux：`nohup python3 -u ... > log 2> log.err &`（推論，未實測）。
   - 實測約 15–18 秒一份。上傳前後各數一次來源，對不上就記成失敗，可以重複跑。
   - 先抽一份來源，用 `nlm source content <id> --json` 看格式和中文是否正確。
   - 超過 30 分鐘的，用 `send_later` 排一個回來驗收的時間。並提醒使用者：電腦要開著、不要睡眠、Claude 桌面版要開著。
7. **刪舊版**：`python claude_sync.py pending` → 問使用者 → 同意後 `delete-pending`。
   - **刪來源一律一份一份刪**（實測 2026-12-08）：`nlm source delete <id1> <id2> <id3> --confirm` 一次給多個 ID，而且這些來源分在不同筆記本時，整批回 `Error: Failed to delete sources.`，一份都沒刪。改成每次只給一個 ID 就全部成功。`claude_sync.py` 2.4 起，`delete-pending` 和 `upload --delete-old` 都已經改成一份一份刪，刪失敗的會留在待刪清單，下次再處理。
   - 自己手動下 `nlm source delete` 時（例如清理下面說的「失敗殘留」），也一樣一次只給一個 ID。
   - 刪完用 `nlm source list <筆記本> --json` 確認：要刪的不見了，正式版還在。
8. **驗收回報**：
   - 從 log 數 NEW／FAIL，有 FAIL 就重跑 upload（已傳好的會自動跳過）。
   - **找失敗殘留**（實測 2026-12-08）：上傳失敗時（例如等 300 秒逾時、伺服器 503、NotebookLM 處理失敗），NotebookLM 常常還是會留下一份來源，標題是暫存檔名，結尾像 `_gem-c_3f.md`。重跑成功後就會多一份重複的。用 `nlm source list <筆記本> --json` 找標題結尾是 `.md` 的來源，列表給使用者看，同意後才一份一份刪（鐵則 4）。log 裡失敗那行的 Hint 有時也會直接給出殘留來源的 ID。
   - `nlm notebook list --json` 比對各本來源數。預期數 = 對話篇數 + 被切成多部分多出來的數量（log 裡 `(2 part)` 這種） + 原本就在的舊來源。多出來的要一個一個解釋清楚，通常就是上面的失敗殘留。
   - 同一本出現同名來源時，先查原始資料是不是本來就有幾篇同名的不同對話（例如多篇都叫「Performance Optimization」），不要直接當重複刪掉。
   - 在 Windows 的 Desktop Commander shell 裡，`nlm` 可能不在 PATH，直接用完整路徑 `%USERPROFILE%\.local\bin\nlm.exe`（`claude_sync.py` 自己找得到，不受影響）。
   - 挑一本 `nlm notebook query <id> "問題"`，確認會引用到新來源。
   - 用表格回報：新增、換新、各放哪本、刪了什麼、失敗幾份。

## 各來源怎麼抓

### Claude（claude.ai）
- 先跑 `python claude_sync.py known`，把輸出貼進 `scripts/export_snippet.js` 的 `KNOWN`，整段包在 `{ }` 裡，在已登入的 claude.ai 頁面送出。帳號 ID 會自動偵測，只抓 NEW + CHANGED。
- v2.0 起和 Gemini 同一套做法：
  - 先自我檢查，7 項（第 6 項專案清單只是警告，不擋）。
  - 背景執行，輪詢 `window.__cl` 的 `status`、`done`、`todo.length`、`failed`。舊版是同步跑完才回傳，篇數一多就會撞到 javascript 工具 45 秒的上限。
  - 每篇存進 IndexedDB（`clSync`），中斷重跑會接續。
- 抓完後：內建瀏覽器用 `__clPackAll()` + `__clChunk(i)` 分段回傳，組回來就是標準格式，直接給 `plan`；用 Claude in Chrome 可以改呼叫 `window.__clDownload()` 下載。
- 欄位都有名字（`chat_messages`、`current_leaf_message_uuid`…），比 Gemini 的位置陣列穩（推論），但一樣會改。最危險的是「找不到目前分支」：舊版會變成 0 則訊息，被當成空白對話默默跳過。現在自我檢查會擋；正式跑時有 2 篇以上接不起來，就標成 error。
- 實測 2026-12-08：真實頁面 7 項全部通過，假回應測過「最新一篇空白」會改讀下一篇、「leaf 欄位改名」和「清單格式改變」都會停。
- 沒有瀏覽器時改走官方匯出：claude.ai「設定 → 隱私 → 匯出資料」，下載 zip 後跑 `import-official <zip>`（格式是推論，第一次用要抽檢）。
- 只收目前顯示的那條分支。Claude Docs 和簡報不會跟著進來。

### ChatGPT（chatgpt.com）
- 清單 ID 前綴 `gpt-`，來源標題開頭「【GPT】」，連結 `https://chatgpt.com/c/<uuid>`。
- **第一次（或要補封存對話、專案對話）用官方匯出**：ChatGPT「設定 → 資料控制 → 匯出資料」，收信下載 zip（連結有時效），放進 `<root>\exports\chatgpt\`，跑 `chatgpt_sync.py import <zip>`。
- **平常增量用瀏覽器**：`chatgpt_sync.py known` 的輸出貼進 `chatgpt_snippet.js` 的 `KNOWN`，背景跑，輪詢 `window.__gpt`。
  - v1.1 起先自我檢查，6 項（第 5 項專案清單只是警告）。每篇存進 IndexedDB（`gptSync`）。
  - 抓完後：內建瀏覽器用 `__gptPackAll()` + `__gptChunk(i)` 分段回傳；Chrome 用 `window.__gptDownload()` 下載。兩種輸出都給 `chatgpt_sync.py import`。
  - 只有假回應測試，真實帳號的自我檢查**未實測**。第一次跑先用 `SELFTEST_ONLY = true`，對照 `sample` 確認讀到的內容跟畫面一樣。
- 一直出現 429 → 停下來，隔幾小時再跑，或改走官方匯出。不要縮短間隔。
- 只收目前分支。隱藏思考、工具呼叫不收。Canvas 會收。圖片和上傳檔只留檔名。
- 封存對話只有官方匯出有。專案名稱：瀏覽器路線抓得到就用；官方匯出只有代碼，會寫成「ChatGPT 專案（g-p-…）」。
- 測試狀態：只用合成資料實測過，真實帳號未實測，第一次先小量跑。

### Gemini（gemini.google.com）
- 清單 ID 是 `gem-c_<16碼>`，來源標題開頭「【Gemini】」，連結 `https://gemini.google.com/app/<16碼>`。
- 內部 API（實測 2026-12-08）。這些代號和欄位位置全部集中在 `gemini_snippet.js` 最上面的 `CFG` 區塊，改版時只改那裡：
  - `MaZiqc` 列清單，參數 `[100, token, [1|0, null, 1]]`，1 是釘選、0 是一般，每頁 100。
  - `hNvQHb` 讀一篇，參數 `[id, 1000, token, 1, [0], [4], null, 1]`。一次最多 100 回合，有 token 就往更舊的翻。
  - 回合由新到舊。`t[2][0][0]` 是使用者文字，`t[3][3]` 是畫面上那個回答，`t[4]` 是時間，`c[30]` 是 Canvas 全文。
- 步驟：
  1. 在內建瀏覽器開 `https://gemini.google.com/app`，確認已登入。
  2. 把 `gemini_sync.py known` 的輸出貼進 `gemini_snippet.js` 的 `KNOWN`，整段包在 `{ }` 裡送出。腳本會**先自動跑自我檢查**（見下面），不過就停。
  3. 輪詢 `window.__gem` 的 `status`、`done`、`todo.length`、`failed`。實測 746 篇約 20 分鐘，兩條 worker、0 次 429。
     - `status` 是 `error: …` → 一律停下來，不往下打包、不上傳。看 `window.__gem.selftest` 是哪一項沒過，照「Gemini 改版時」處理。
     - `status` 是 `done`，但 `failed` 超過 1/5 時，腳本會改標成 error，也要停。
  4. `JSON.stringify(await window.__gemPackAll())` 取得 b64 長度和段數，再照「搬運資料」第 2 種方法分段回傳 `window.__gemChunk(i)`。
  5. 轉換後跑 `gemini_sync.py stats`：空白對話超過一成（實測正常約 10 篇／746）就停下來查，可能是讀一篇的欄位移動了，只是還沒到全空。
- Canvas：HTML 在頁面裡先轉純文字（DOMParser 被 TrustedTypes 擋，所以用 regex）。同一份 Canvas 有多個版本時只留最後一版。有的回合沒有 Canvas 晶片資料，會改成依順序對應。
- 已放進 Gemini 原生筆記本的對話（`gem` 欄位是 `notebooks/…`）不抓，它們本來就會同步到 NotebookLM。
- 「任務」模式的對話不在 `MaZiqc` 清單裡（推論），抓不到。
- 時間戳記不可信：Google 2026-12-04 大量重設過（實測），「對話期間」只能參考。清單時間仍可用來判斷之後有沒有更新。
- 清單筆數會浮動（實測：同一天 647 → 747），每次以當次清單為準。

#### 自我檢查（`window.__gemSelfTest()`，snippet v2.1 起每次自動先跑）
為什麼需要：內部 API 改版時，常常不是報錯，而是「成功跑完、但資料是空的或錯位的」。例如清單回傳變空時，舊版會顯示「完成，沒有新對話」，看起來一切正常。所以正式抓之前一定先確認「代號還有效、欄位還在原位」。

| # | 檢查 | 不過代表 |
|---|---|---|
| 1 | 登入憑證三個變數（`SNlM0e`、`cfb2h`、`FdrFJe`）都在 | 沒登入，或 Google 換了變數名稱 |
| 2 | 清單 RPC 有回應，第一頁至少 1 篇 | 清單代號失效或回傳格式變了 |
| 3 | 前 5 篇的 ID 都是 `c_` 加 16 碼 | 清單欄位位置移動 |
| 4 | 標題是文字 | 同上 |
| 5 | 時間在 2023-01-01 到現在之間 | 時間欄位移動或格式改變 |
| 6–9 | 前 5 篇逐篇試讀，**找到 1 篇**「有回合、有使用者文字、有回答、時間合理」就過。最新一篇剛好是空白或只傳圖片也不會誤判 | 5 篇都不行 → 讀一篇的代號失效或欄位移動 |
| 10 | 試讀的回合裡，`t[3][3]`（畫面上那個回答的編號）都對得到候選清單（實測 416/416） | 指標移位。程式會默默退回第一個候選；現在每個回合只有 1 個候選（實測 416 回合都是），所以暫時不會抓錯，但不能賭 |
| 11 | 回答裡有 Canvas 標記，`c[30]` 就要有內容（實測 22/22）。試讀的幾篇剛好沒有 Canvas 時略過，正式跑時再驗 | Canvas 欄位移位，會默默變成「沒有 Canvas」 |

正式跑的過程中還有三道防呆，任何一道沒過都會停：
- 清單總數是 0。
- 清單總數不到已上傳篇數的一半（正常浮動實測 647↔747，所以門檻設一半）。
- 超過 5% 的對話時間讀不出來。

另外三道防呆：
- 抓到的回合文字全空，記成失敗；失敗超過 1/5，整批標成 error。
- 超過 5% 的回合對不到 `t[3][3]`，整批標成 error。
- 有任何一篇回答提到 Canvas、但抓不到 Canvas 內容：先重讀一次，還是一樣就記成失敗（標 `[改版?]`），整批標成 error。

只想檢查、不抓資料時：把 `SELFTEST_ONLY` 改成 `true` 再送出，輪詢 `window.__gem.status` 是不是 `selftest-passed`。實測 2026-12-08：v2.2 在真實頁面全部通過；假回應測過 9 種情況（空白最新篇、只傳圖片、全部空白、清單變空、欄位位移、`t[3][3]` 移位、Canvas 移位等），結果都正確。

#### 網頁改版時（任何來源的自我檢查沒過）：重新探勘，給使用者確認後才全量跑
下面以 Gemini 為例。Claude、ChatGPT 的回傳是有欄位名稱的 JSON，第 3–5 步通常只是「找出欄位改成什麼名字」，比 Gemini 對位置簡單。改的一樣只有各腳本最上面的 `CFG` 區塊。
1. **先停**：不打包、不上傳。用白話跟使用者說哪一項沒過、代表什麼，並說明接下來要重新探勘。
2. **先排除登入問題**：第 1 項沒過時，先請使用者在內建瀏覽器重新整理、確認已登入，再跑一次自我檢查。
3. **錄網路請求**：在內建瀏覽器開 Gemini，用 `read_network_requests` 篩 `batchexecute`。
   - 重新整理頁面（左側清單會載入）→ 找出清單用的 `rpcids`。
   - 點開一篇對話 → 找出讀一篇用的 `rpcids`。
   - 記下網址參數，和 POST 內容 `f.req` 裡的參數格式。
4. **重打一次確認**：用 `javascript_tool` 照新的代號和參數格式 `fetch` 一次，看拿不拿得到資料。
5. **重新對欄位**：把回傳內容跟畫面上看到的比對，找出每個欄位現在在哪一格：
   - 清單：哪一格的值跟左側清單的標題一樣、哪一格是時間。
   - 一篇：哪一格是自己問的那句話、哪一格是畫面上顯示的那個回答。Gemini 一次會產生好幾個候選回答，要找出用哪一格挑出畫面上顯示的那一個。
6. **只改 `CFG` 區塊**：更新代號、參數格式、欄位位置，版本號加一，在註解寫上新的實測日期。
7. **再跑自我檢查**，9 項全過才往下。
8. **給使用者確認**：挑 1–2 篇，把自我檢查的 `sample`（標題、第一句話、回答開頭）列給使用者，請他對照 Gemini 畫面確認一樣。
9. **小量測試**：先只抓 3 篇，走完轉換和上傳，抽看 NotebookLM 裡的內容格式。都對了才全量跑。
10. **更新 skill**：把新的代號、欄位和這次的改版日期寫回這一節，並更新 `scripts/gemini_snippet.js`。

如果重新探勘找不到可用的代號（例如 Google 改成完全不同的機制），就停下來告訴使用者：Gemini 這條路暫時不能用。不要用猜的欄位硬跑。

## 預設分類表範例（請依個人需求自訂；實際筆記本以 `nlm notebook list` 為準）
混放時直接用下面的名稱；若不同 AI 分開放，可把前綴換成來源前綴（例如 `Gemini｜雲端與基礎架構`、`ChatGPT｜軟體開發與自動化`）。

| 筆記本（範例） | 放什麼 |
|---|---|
| Claude｜雲端與基礎架構 | Kubernetes、容器、雲端架構、CI/CD、監控與維運 |
| Claude｜系統與中介軟體 | Linux、作業系統指令、伺服器設定、效能調校 |
| Claude｜自動化腳本與工具開發 | Python／Shell 工具、RPA、Git 操作、開發工具 |
| Claude｜資安與合規 | 資訊安全、權限管理、合規稽核、加密與防護 |
| Claude｜網路架構 | DNS、路由、負載平衡、防火牆、TCP/IP 與拓樸設計 |
| Claude｜AI 與提示工程 | AI 工具、Prompt Engineering、Agent 工作流、模型應用 |
| Claude｜職場溝通與職涯 | 簡報報告、履歷面試、團隊溝通、專案管理 |
| Claude｜思考方法與知識雜談 | 思考框架、一般知識、閱讀筆記、歷史與時事 |
| Claude｜報表與辦公軟體 | Excel、BI 工具、簡報製作、圖表與文件排版 |
| Claude｜電腦與 3C 問題 | Windows／macOS、瀏覽器、筆電、家用網路與手機 |
| Claude｜投資理財 | 投資分析、ETF、財報與個人理財 |
| Claude｜生活、娛樂與旅遊 | 居家生活、遊戲、影音、旅遊規劃與語言學習 |
| Claude｜個人隱私與健康 | 健康、心理與家庭等敏感主題（獨立一本，方便整本管理或刪除） |

**分類原則**：
- 「幫我驗證這篇文章」「優化說法」「重畫架構圖」常是技術內容，要看內文而不是只看標題。
- 薪資談判屬於職涯，不屬於投資；家用 WiFi／路由器屬於 3C，不屬於企業網路架構。
- 新主題放不進現有分類時，先問使用者要不要開新本（注意 NotebookLM 約 100 本的容量上限）。

## 已知限制與測試狀態
- **實測過**：
  - `doctor`、`init`、`known`、`plan`、找不到清單會停住、自動偵測 claude.ai 帳號。
  - `rebuild-ledger` 重建 310/310。
  - 自我檢查（2026-12-08）：
    - Gemini v2.2、Claude v2.0：真實頁面通過。
    - ChatGPT v1.1：只用假回應測過。
    - 三支都用假回應測過改版情境會停，`collect_chunks.py` 測過帶 tag 只收同一批、組回來給 `plan`／`import` 都接得上。
  - Gemini 全流程：746 篇抓取、分段搬運、轉換、分類確認、19 本筆記本、背景上傳（2026-12-08，約 18 秒一份、前 60 份 0 失敗）。
  - `assign` 的停止條件：缺分類、缺筆記本、`--create`、CHANGED／UNCHANGED／空白保留。用假的 nlm 測過。
  - `build_review_xlsx.py`：用 746 篇真資料測過。
- **未實測**：自動安裝指令、macOS／Linux 路徑與背景指令、`import-official` 的格式、真實 ChatGPT 帳號、Chrome 下載。第一次用要先小量驗證。
- 重建清單的快照時間用來源開頭「最後更新」日期的 23:59:59Z。同一個 UTC 日之後又更新的，可能漏接（推論，機率低）。
- 同一份對話也被使用者手動放進別的筆記本時，重建以 `SYNC_NB_RE` 開頭的筆記本為主，其他記成 duplicates，不會刪。
- 大檔（超過約 3 MB 的 PDF）用 `nlm source add --file`，或先用 qpdf 壓縮。
- 只同步文字和目前顯示的分支。圖片、附件只留檔名。
- 兩台電腦不要同時跑，清單會分岔。換電腦時，複製整個資料夾或重建清單。
- 舊版的 `scratch\build_ledger_INITIAL_ONLY.py` 不可再跑；要重建一律用 `rebuild-ledger`。

## scripts/ 檔案清單
| 檔案 | 版本 | 放哪裡 | 作用 |
|---|---|---|---|
| `claude_sync.py` | 2.4 | `<root>\sync\` | 核心：doctor、init、rebuild-ledger、known、import-official、plan、**assign**、upload、pending、delete-pending |
| `export_snippet.js` | 2.0 | `<root>\sync\` | 在 claude.ai 頁面執行，抓 Claude 對話 |
| `chatgpt_sync.py` | 1.0 | `<root>\sync\` | ChatGPT 官方匯出或瀏覽器資料 → 標準格式 |
| `chatgpt_snippet.js` | 1.1 | `<root>\sync\` | 在 chatgpt.com 頁面執行 |
| `gemini_sync.py` | 1.0 | `<root>\sync\` | Gemini 瀏覽器資料 → 標準格式（Canvas、HTML 轉文字） |
| `gemini_snippet.js` | 2.2 | `<root>\sync\` | 在 gemini.google.com 頁面執行：**自我檢查**、`CFG` 集中設定、IndexedDB、翻頁、打包與分段 |
| `collect_chunks.py` | 1.1 | 雲端工作目錄 | 把分段回傳的資料組回來並驗證（帶 tag 只收同一批） |
| `build_review_xlsx.py` | 1.0 | 雲端工作目錄（需要 openpyxl） | 產生分類確認試算表 |

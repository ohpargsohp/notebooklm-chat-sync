# 各來源怎麼抓（瀏覽器腳本細節）

讀這份的時機：要抓某個來源的對話時（自我檢查失敗與網頁改版重查 SOP 已獨立到 `references/site-changed-TW.md`）。
腳本一律用 `python claude_sync.py snippet <claude|chatgpt|gemini> [--auto-download]` 產生（已經填好 `KNOWN`、包好 `{ }`），不要手動貼 `KNOWN`。
跑完的資料怎麼送到電腦，看你所在平台的 `platform-*.md`：Claude 雲端用分段回傳（不加 `--auto-download`）；其他平台加 `--auto-download`，跑完自己下載，再 `find-download`。

### Claude（claude.ai）
- `python claude_sync.py snippet claude [--auto-download]`，在已登入的 claude.ai 頁面執行產生的 `claude_snippet_ready.js`。帳號 ID 會自動偵測，只抓 NEW + CHANGED。
- v2.0 起和 Gemini 同一套做法：
  - 先自我檢查，7 項（第 6 項專案清單只是警告，不擋）。
  - 背景執行，輪詢 `window.__cl` 的 `status`、`done`、`todo.length`、`failed`。舊版是同步跑完才回傳，篇數一多就會撞到 javascript 工具 45 秒的上限。
  - 進度（三個來源都一樣）：跑完時 `done` 會等於 `todo.length`；`done` = `resumed`（以前就抓好、存在瀏覽器裡的）+ `fetched`（這次抓的）+ `failed`。`fetched` 是 0 而 `resumed` 大於 0 是正常的，代表之前都抓好了。
  - 每篇存進 IndexedDB（`clSync`），中斷重跑會接續。
- 抓完後：Claude 雲端（內建瀏覽器）用 `__clPackAll()` + `__clChunk(i)` 分段回傳；能下載的瀏覽器呼叫 `window.__clDownload()`，或一開始就用 `--auto-download`。兩種輸出都是標準格式，直接給 `plan`。
- 欄位都有名字（`chat_messages`、`current_leaf_message_uuid`…），比 Gemini 的位置陣列穩（推論），但一樣會改。最危險的是「找不到目前分支」：舊版會變成 0 則訊息，被當成空白對話默默跳過。現在自我檢查會擋；正式跑時有 2 篇以上接不起來，就標成 error。
- 實測 2026-12-08：真實頁面 7 項全部通過，假回應測過「最新一篇空白」會改讀下一篇、「leaf 欄位改名」和「清單格式改變」都會停。
- 沒有瀏覽器時改走官方匯出：claude.ai「設定 → 隱私 → 匯出資料」，下載 zip 後跑 `import-official <zip>`（格式是推論，第一次用要抽檢）。
- 只收目前顯示的那條分支。Claude Docs 和簡報不會跟著進來。

### ChatGPT（chatgpt.com）
- 清單 ID 前綴 `gpt-`，來源標題開頭「【GPT】」，連結 `https://chatgpt.com/c/<uuid>`。
- **篇數多（約 200 篇以上）或第一次同步，建議用官方匯出**：ChatGPT「設定 → 資料控制 → 匯出資料」，收信下載 zip（連結有時效），放進 `<root>/exports/chatgpt/`，跑 `chatgpt_sync.py import <zip>`。封存對話只有官方匯出有。
- **瀏覽器路線會被限流**（實測 2026-12-08，551 篇）：
  - 一開始大約可以連讀 80–90 篇，之後一直回 429。休息 40 分鐘後，每輪大約再讀 48 篇。
  - 551 篇總共花了約 7 小時。少量增量（幾十篇）用瀏覽器很方便；幾百篇就等官方匯出比較快。
- **平常增量用瀏覽器**：`python claude_sync.py snippet chatgpt [--auto-download]`，在已登入的 chatgpt.com 執行；能讀頁面狀態時輪詢 `window.__gpt` 的 `status`、`done`、`todo.length`、`failed`、`cooldowns`。
  - 先自我檢查，6 項（第 5 項專案清單只是警告）。實測 2026-12-08 真實帳號通過。
  - **v1.2 自動休息**：連續 5 篇被 429 擋，就休息 40 分鐘再續抓，被擋掉的會補抓；最多休息 8 次，還不行就停在 `paused-429`（已抓的都存好了，重送同一段就會接續）。參數在 `CFG` 的 `PACE_MS`、`STREAK`、`COOLDOWN_MS`、`MAX_COOLDOWNS`。要中途停：`window.__gpt.stop = true`。不要自己縮短間隔。
  - **v1.2 邊抓邊瘦身**：每篇只留轉換會用到的欄位（目前分支、角色、收件者、內容文字、附件檔名），轉換會丟掉的訊息只留空殼。實測 223 篇 138MB → 8.8MB；用 4 篇真資料和合成資料比對，轉出來逐字相同。瘦身規則和 `chatgpt_sync.py` 的 `convert()` 必須一致，改一邊就要改另一邊，並重做比對（鐵則 14）。存在新的 IndexedDB `gptSync2`。
  - 抓完後：Claude 雲端用 `__gptPackAll()` + `__gptChunk(i)` 分段回傳，成功後 `__gptMarkPacked(tag)`；能下載的瀏覽器用 `window.__gptDownload()` 或 `--auto-download`（限流暫停 `paused-429` 時也會先把已抓的下載下來）。兩種輸出都給 `chatgpt_sync.py import`。
- **回答裡的網頁標記**（實測 2026-12-08；清理程式在 `claude_sync.py` 的 `clean_markup()`，ChatGPT 和 Gemini 共用）：
  - GenUI 排版標籤：`<box>`、`<row>`、`<grid>`、`<card>`、`<Cite/>`、`<Entity/>`、`<AsyncImage/>`、`<CodeBlock>`、`<table-row>`，加上模板語法 `{#each …}…{/each}`、`{@body const …}`。551 篇裡有 69 篇。規則：留文字和資料、表格轉成 markdown、`CodeBlock` 轉成 ``` 程式碼區塊、圖片換成「【圖片（未匯入）】」、引用和按鈕拿掉。
  - 看不見的引用符號：私用區字元 U+E200–U+E206 包住的 `cite`、`filecite`、`memcite`、`genui`、`entity`、`url`、`image_group`、`product`… 551 篇裡有 94 篇。規則：引用拿掉；`entity` 留名稱；`url` 變成 `[名稱](網址)`；ChatGPT 反問使用者的選項題（`genui` 的 `ask_user_input`）保留成「【ChatGPT 提問】…（選項：…）」。另有舊格式已經變成 `�cite turn0search1`，也會拿掉。
  - 程式碼區塊（```）裡面一律不動，只拿掉混進去的引用位置符號。只有「程式碼以外」出現標記的回答才會被清；程式碼裡的 `<svg><text …>` 不算。
  - 已知會丟的：`{#each}` 迴圈裡只出現在某一項的小標籤（例如「目前既有專業定位」），清單資料本身會保留成「資料：[…]」。
  - ChatGPT 以後再出新標記時：lint 會抓到 → 照上面的做法加規則 → 新舊各轉一次比對 → 用 `--reupload` 換掉已經傳上去的。
- 只收目前分支。隱藏訊息、思考過程、工具呼叫不收。Canvas 會收。圖片和上傳檔只留檔名。
- 專案名稱：瀏覽器路線從側邊欄的專案清單補上；官方匯出只有代碼，會寫成「ChatGPT 專案（g-p-…）」。
- **自訂 GPT 的名稱目前只會顯示代碼**（「自訂 GPT（g-…）」）。如果要顯示名稱，可以在頁面用 `/backend-api/gizmos/<id>` 查（推論，未實測）；查得到才寫回 `_project_name`，查不到就維持代碼。

### Gemini（gemini.google.com）
- 清單 ID 是 `gem-c_<16碼>`，來源標題開頭「【Gemini】」，連結 `https://gemini.google.com/app/<16碼>`。
- 內部 API（實測 2026-12-08）。這些代號和欄位位置全部集中在 `gemini_snippet.js` 最上面的 `CFG` 區塊，改版時只改那裡：
  - `MaZiqc` 列清單，參數 `[100, token, 篩選條件]`，每頁 100。腳本 2.5 起三種篩選都翻一次再合併：`[null,null,1,null,null,null,null,null,null,1]`（第 10 欄打開：Gemini 新版側邊欄用的「全部最近對話」，只有它會列出任務模式的對話）、`[1,null,1]`（釘選）、`[0,null,1]`（一般）。
  - `hNvQHb` 讀一篇，參數 `[id, 1000, token, 1, [0], [4], null, 1]`。一次最多 100 回合，有 token 就往更舊的翻。
  - 回合由新到舊。`t[2][0][0]` 是使用者文字，`t[3][3]` 是畫面上那個回答，`t[4]` 是時間，`c[30]` 是 Canvas 全文。
- 步驟：
  1. 在已登入的瀏覽器開 `https://gemini.google.com/app`。
  2. `python claude_sync.py snippet gemini [--auto-download]`，執行產生的腳本。腳本會**先自動跑自我檢查**（見下面），不過就停（`--auto-download` 時也不會下載）。
  3. 輪詢 `window.__gem` 的 `status`、`done`、`todo.length`、`failed`。實測 746 篇約 20 分鐘，兩條 worker、0 次 429。
     - `status` 是 `error: …` → 一律停下來，不往下打包、不上傳。看 `window.__gem.selftest`，並讀 `references/site-changed-TW.md`。
     - `status` 是 `done`，但 `failed` 超過 1/5 時，腳本會改標成 error，也要停。
  4. Claude 雲端：`JSON.stringify(await window.__gemPackAll())` 取得 b64 長度和段數，再照 `platform-claude.md` 分段回傳 `window.__gemChunk(i)`。其他平台：`--auto-download` 會在 `done` 時自己下載 `gemini_sync_YYYYMMDD.json`（v2.4 起），或手動呼叫 `window.__gemDownload()`。
  5. 轉換後跑 `gemini_sync.py stats`：空白對話超過一成（實測正常約 10 篇／746）就停下來查，可能是讀一篇的欄位移動了，只是還沒到全空。
- Canvas：HTML 在頁面裡先轉純文字（DOMParser 被 TrustedTypes 擋，所以用 regex）。同一份 Canvas 有多個版本時只留最後一版。有的回合沒有 Canvas 晶片資料，會改成依順序對應。
- 已放進 Gemini 原生筆記本的對話（`gem` 欄位是 `notebooks/…`）不抓，它們本來就會同步到 NotebookLM。
- 「任務」模式的對話（清單欄位 `c[21]` 含 `remy_actor`）只出現在「全部最近對話」清單裡，用 `hNvQHb` 照常讀得到（2026-12-14 實測；腳本 2.5 之前從來沒抓到過）。
- 時間戳記不可信：2026-12-04 有約 540 篇的時間都變成那一天（實測）。其中大部分跟 ChatGPT 的對話一字不差，所以比較可能是「把別家 AI 的紀錄匯入 Gemini」，而不是 Google 重設時間（推論）。「對話期間」只能參考；清單時間仍可用來判斷之後有沒有更新。
- **Gemini 的回答也會有 GenUI 標記**（實測 2026-12-08：746 篇裡 73 篇，大多是上面那批 ChatGPT 匯入的）。`gemini_sync.py` 1.1 起和 ChatGPT 共用同一套清理（`claude_sync.clean_markup`），只清 Gemini 的回答，Canvas 內容不動。
- **Gemini 自己的網頁元件**（2026-12-31 在 1,159 篇裡找到 128 篇；`gemini_sync.py` 1.5 起由 `clean_ui()` 清理）：`<FollowUp/>`、`<ElicitationsGroup>`、`<Sequence>`／`<Step>`、`<EntityCard/>`、`<Image/>`、`<Chart/>`、`<GenerateWidget>`、`<TemplateWidget>` 等。規則：使用者在畫面上看得到的字都留著（按鈕文字、步驟標題、圖說、圖表數據），只拿掉標記，以及按鈕背後看不到的 `query`。程式碼不動。以後出現新的元件，lint 會抓到（單獨一行的 `<兩個單字組成的名稱 …>`）。
- 1.5 之前上傳的對話，標記還會留在 NotebookLM，要重傳才會乾淨：用新版轉換舊的原始匯出檔（`<root>/exports/gemini/gemini_sync_*.json`），再對內容有變的 ID 用 `--reupload`（見 `quality-checks-TW.md`）。先問過使用者。
- **清單翻頁會隨機提早結束**（2026-12-14 實測：同一個晚上、同樣的篩選，分別回了 700、948、1000、1100 篇；作者帳號因此有約 150 篇從沒同步過）。之前看到的「篇數浮動」（同一天 647 → 747）就是這個。所以腳本 2.5 會重複翻幾輪，直到合併後的篇數不再變多、而且已上傳過的對話至少 98% 都出現在清單裡為止（`LIST_PASSES`、`KNOWN_COVER`）；`window.__gem.listPasses` 記每輪的總數，`known_missing` 是還缺幾篇已上傳的。

#### 網頁改版時（自我檢查沒過）
任何來源停在 `status: "error: …"`（自我檢查失敗、失敗超過 1/5 篇或 Canvas 抓不到）時，立刻停止並讀 `references/site-changed-TW.md`，裡面有 Gemini 11 項檢查對照表、11 步重新探勘 SOP，以及無個資回報報告（`__clReport()`、`__gptReport()`、`__gemReport()`）的做法。

### Antigravity（本機對話紀錄＋多機 Private Git Repo）
- 不需要開瀏覽器抓取：Antigravity 本機就把對話存在 `~/.gemini/antigravity/brain/<uuid>/.system_generated/logs/transcript.jsonl`，標題與中繼資料在 `conversation_summaries.db`（以唯讀模式開啟，並透過 `parent_conversation_id == ""` 與 `nesting_depth == 0` 自動過濾掉子代理對話）。
- 清單 ID 是 `agy-<uuid>`，來源標題開頭「【Antigravity】」，連結為 `antigravity://conversation/<uuid>`（`rebuild-ledger` 與 `leftovers` 皆支援）。
- 只保留 `USER_INPUT`（附件僅留檔名、不洩漏本機完整路徑）與有回覆文字的 `PLANNER_RESPONSE`，自動濾掉思考過程與工具呼叫 log；被截斷的長內容會自動從 `transcript_full.jsonl` 補回。
- **多台電腦同步流程（使用 Private Git Repo，切勿推送對話或帳本到公開 Repo）：**
  - **模式 A（副機只備份、主機統一上傳 NotebookLM — 最單純、零分岔風險）：**
    1. 在**副機**（不需 ledger 也不必裝 `nlm`）：`python antigravity_sync.py export <私人備份repo目錄> --git-push`，只針對有變動的對話寫出 `<repo>/chats/<uuid>.md`（每篇 UUID 唯一＝零合併衝突）並推送到 Private Git Repo。
    2. 在**主同步電腦**：跑 `antigravity_sync.py export <repo> --git-push`，再跑 `python antigravity_sync.py import <私人備份repo目錄> --git-pull` 拉回所有電腦的 `.md` 轉成標準 JSON，接著照常執行 `claude_sync.py` 共用流程（`lint` → `plan` → `review.xlsx` → `assign` → `upload` → `pending`／`delete-pending --yes`）。
  - **模式 B（任意一台電腦都能直接上傳 NotebookLM — 透過私有 Git Repo 共用帳本，輪流同步、不可同時跑）：**
    1. 在**主機**（首次啟用）：`python claude_sync.py state-push <私人備份repo目錄>`，把 `state/uploaded_ledger.json`、去本機路徑化後的 `state/policy.json`（排除 `storage_root` 與 `sync_chrome_port`）與 `state/state_meta.json` 推入私有 Repo，並把 repo 路徑記在本機 `<root>/sync/local_config.json`。
    2. 在**其他電腦**（免等 40 分鐘 `rebuild-ledger`）：clone 私有 Repo 後執行 `python claude_sync.py state-pull <私人備份repo目錄> --root <root_proposed>`，1 秒拉回共用帳本與分類規則。
    3. **之後任何一台電腦每次同步**（不限 Antigravity，Claude／ChatGPT／Gemini 也適用）：開始前先跑 `python claude_sync.py state-pull`，上傳／`assign`／刪舊版完成後跑 `python claude_sync.py state-push`。若偵測到遠端已被別台更新或本機有未推變更，兩支指令都會自動停下防覆蓋。

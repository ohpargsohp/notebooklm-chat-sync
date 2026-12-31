# 各來源怎麼抓（瀏覽器腳本細節）

讀這份的時機：要抓某個來源的對話、或某個來源的自我檢查沒過時。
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
     - `status` 是 `error: …` → 一律停下來，不往下打包、不上傳。看 `window.__gem.selftest` 是哪一項沒過，照「Gemini 改版時」處理。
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
- 有任何一篇回答提到 Canvas、但抓不到 Canvas 內容：先重讀一次，還是一樣就記成失敗（標 `[site change?]`），整批標成 error。

只想檢查、不抓資料時：把 `SELFTEST_ONLY` 改成 `true` 再送出，輪詢 `window.__gem.status` 是不是 `selftest-passed`。實測 2026-12-08：v2.2 在真實頁面全部通過；假回應測過 9 種情況（空白最新篇、只傳圖片、全部空白、清單變空、欄位位移、`t[3][3]` 移位、Canvas 移位等），結果都正確。

#### 網頁改版時（任何來源的自我檢查沒過）：重新探勘，給使用者確認後才全量跑
下面以 Gemini 為例。Claude、ChatGPT 的回傳是有欄位名稱的 JSON，第 3–5 步通常只是「找出欄位改成什麼名字」，比 Gemini 對位置簡單。改的一樣只有各腳本最上面的 `CFG` 區塊。
1. **先停**：不打包、不上傳。用白話跟使用者說哪一項沒過、代表什麼，並說明接下來要重新探勘。
2. **先排除登入問題**：第 1 項沒過時，先請使用者在那個瀏覽器重新整理、確認已登入，再跑一次自我檢查。
3. **錄網路請求**：在瀏覽器開 Gemini，看網路請求並篩 `batchexecute`（Claude：`read_network_requests`；其他平台用它的瀏覽器工具，沒有就請使用者開 DevTools 的 Network 分頁協助）。
   - 重新整理頁面（左側清單會載入）→ 找出清單用的 `rpcids`。
   - 點開一篇對話 → 找出讀一篇用的 `rpcids`。
   - 記下網址參數，和 POST 內容 `f.req` 裡的參數格式。
4. **重打一次確認**：在頁面裡照新的代號和參數格式 `fetch` 一次（用平台能在頁面跑 JS 的工具，或請使用者貼到 Console），看拿不拿得到資料。
5. **重新對欄位**：把回傳內容跟畫面上看到的比對，找出每個欄位現在在哪一格：
   - 清單：哪一格的值跟左側清單的標題一樣、哪一格是時間。
   - 一篇：哪一格是自己問的那句話、哪一格是畫面上顯示的那個回答。Gemini 一次會產生好幾個候選回答，要找出用哪一格挑出畫面上顯示的那一個。
6. **只改 `CFG` 區塊**：更新代號、參數格式、欄位位置，版本號加一，在註解寫上新的實測日期。
7. **再跑自我檢查**，9 項全過才往下。
8. **給使用者確認**：挑 1–2 篇，把自我檢查的 `sample`（標題、第一句話、回答開頭）列給使用者，請他對照 Gemini 畫面確認一樣。
9. **小量測試**：先只抓 3 篇，走完轉換、`lint` 和 `upload --limit 3`，抽看 NotebookLM 裡的內容格式。都對了才全量跑。
10. **更新 skill**：把新的代號、欄位和這次的改版日期寫回這一節，並更新 `scripts/gemini_snippet.js`。
11. **問使用者要不要回報**，讓其他人也能拿到修正：執行 `snippet` 輸出裡的 `report_function`（`__clReport()`、`__gptReport()`、`__gemReport()`），把結果和連結 https://github.com/ohpargsohp/notebooklm-chat-sync/issues/new/choose 給使用者。報告裡只有版本、檢查結果、篇數和瀏覽器，沒有標題、內容或編號。不要附上 `selftest.sample`、`todo`、`failed`，那些有真的標題。由使用者自己貼，除非他要求，不要代貼。

如果重新探勘找不到可用的代號（例如 Google 改成完全不同的機制），就停下來告訴使用者：Gemini 這條路暫時不能用。不要用猜的欄位硬跑。

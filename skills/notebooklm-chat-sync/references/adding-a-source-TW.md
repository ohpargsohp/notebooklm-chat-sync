# 新增一個 AI 來源

**什麼時候讀這份**：要支援 Claude／ChatGPT／Gemini 以外的 AI（例如 Perplexity）時。

**標準格式（所有來源的轉換器都要輸出這個）**：一個 list，每筆是 `{id, name, updated_at, msgs, text}`。
- `id`：全域唯一，非 Claude 來源要加前綴（ChatGPT `gpt-`、Gemini `gem-`），不會跟 Claude 的 UUID 撞號。
- `name`：來源標題，前面加來源標記（`【GPT】`、`【Gemini】`），在 NotebookLM 裡一眼分得出。
- `updated_at`：UTC ISO 字串。各來源的精度要跟瀏覽器腳本的比對方式一致（Gemini 取整數毫秒），否則會誤判成「有更新」。
- `msgs`：有內容的回合數，0 會被當成空白跳過。
- `text`：第一行 `# 【來源】標題`，接著**一定要有** `- 最後更新：YYYY-MM-DD` 和 `- 連結：<原對話網址>` 兩行（英文是 `- Last updated: ` 和 `- Link: `）。用 `cs.head("最後更新", …)`、`cs.head("連結", …)` 寫，其他固定文字用 `cs.T(…)`，會自動選語言（英文加在 `claude_sync.py` 的 `EN`）。這兩行是錨點：ledger 不見時，`rebuild-ledger` 靠它們從 NotebookLM 重建。


**新增一個 AI 來源的清單**（例如 Perplexity）：
1. 在已登入頁面看網路請求，找出「對話清單」和「讀一篇」的內部 API，記下分頁方式、哪一格是使用者文字和畫面上那個回答。
2. 照 `gemini_snippet.js` 的骨架寫 `<來源>_snippet.js`：只抓 NEW + CHANGED、存 IndexedDB、兩條 worker、有 429 重試、提供打包與分段函式、`__xxxDownload()` 和 `AUTO_DOWNLOAD` 開關（給不能分段回傳的平台），以及一行 `const KNOWN = {…};`（`snippet` 指令靠它填入已傳過的對話）。
   - 內部 API 的代號、參數、欄位位置都集中放在檔案最上面的 `CFG` 區塊。
   - 一定要有自我檢查：正式抓之前先驗證登入、清單、ID 格式、時間、讀一篇有文字，不過就停。清單篇數比上次少太多也要停。原則是**寧可報錯停下，也不要「成功」跑出空資料**。
   - 試讀要**試前幾篇、找到 1 篇完整問答就過**，不要只看最新一篇：最新的可能剛好是空白或只傳圖片（實測：Gemini 約 1% 的對話沒有使用者文字），只看 1 篇會誤判停機。
   - **程式裡每個「找不到就退回預設值」的地方都要驗**：退回機制會把改版藏起來。例如 Gemini 找不到畫面上那個回答時會退回第一個候選，Canvas 欄位不見時會變成「沒有 Canvas」，兩種都不會報錯。要嘛在自我檢查裡驗（指標對不對得到），要嘛找一個交叉證據（回答裡有 Canvas 標記，Canvas 內容就不能是空的），正式跑時也要統計。
3. 照 `gemini_sync.py` 寫 `<來源>_sync.py`：提供 `import`／`known`／`stats`，輸出標準格式。
4. 在 `claude_sync.py` 的 `rebuild()` 裡，把新來源的連結格式加進 regex，對應到 ID 前綴；`assign` 的 `look()` 加上前綴；`known_for()` 和 `SNIPPETS` 加上新來源；`DEFAULT_PREFIXES` 加上筆記本開頭。
5. 轉出來先跑 `claude_sync.py lint`：新來源的網頁常有自己的排版標記或引用符號，lint 抓到的新樣式要在轉換器裡清掉，並把樣式加進 `LINT_RE`。
6. 先用 `upload --limit 3` 小量測試，抽看 NotebookLM 裡的內容格式，再全量跑。

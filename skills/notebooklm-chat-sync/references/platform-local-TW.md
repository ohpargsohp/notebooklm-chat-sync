# 平台：agent 直接跑在使用者電腦上（Antigravity、ChatGPT Work 本機、Claude Code、Codex…）

**什麼時候讀這份**：你的 shell 就是使用者自己的電腦（`doctor` 回報的是他的作業系統和家目錄），而且沒有另外的「電腦橋接」工具。
這種平台比 Claude 雲端簡單：**不用分段回傳、不用把檔案從雲端寫回電腦**。腳本跑完自己下載成檔案，Python 直接讀。

## 能力對照
| SKILL.md 說的能力 | 在這裡用什麼 |
|---|---|
| 在使用者電腦執行指令 | 平台本身的終端機／指令工具 |
| 在已登入的頁面跑 JS | 平台的瀏覽器工具（如果它能在**使用者已登入**的頁面執行自訂 JS）；不行就請使用者自己貼到 Console（見下面 B） |
| 檔案從瀏覽器到 Python | 腳本自己下載 → `python claude_sync.py find-download <來源>` |
| 問使用者 | 平台的提問介面；沒有就用文字問，等他回答再往下 |
| 排程回來驗收 | 平台有排程功能就用（內容只寫事實，見鐵則 16）；沒有就告訴使用者：「之後回來說『看上傳進度』，我會跑 `bg-status`。」 |
| 分類確認 | `build_review_xlsx.py` 做出 xlsx，請使用者用 Excel／Numbers／LibreOffice／Google Sheets 打開，在「改成」欄改完存回 xlsx，再跑 `python build_review_xlsx.py --read <review.xlsx> classification.json` 讀回 |

## 抓取流程
1. `python claude_sync.py snippet <claude|chatgpt|gemini> --auto-download`
   → 產生 `<root>/scratch/<來源>_snippet_ready.js`（已經填好「哪些已經傳過」、包好 `{ }`、跑完會自己下載）。
2. 在**使用者已登入**的頁面執行這個檔案的全部內容，二選一：
   - **A. 平台的瀏覽器工具能在已登入頁面跑 JS**：讓它執行整個檔案內容。可以的話，之後讀 `window.__cl`／`__gpt`／`__gem` 的 `status` 看進度。
   - **B. 不行（或使用者比較放心自己來）**：請使用者自己貼。步驟用白話講給他聽：
     1. 用平常的 Chrome（或 Edge）打開 claude.ai／chatgpt.com／gemini.google.com，確認已登入。
     2. 打開 `<來源>_snippet_ready.js`，全選、複製。
     3. 在那個分頁按 F12 → 「Console」分頁。第一次貼程式碼時，Chrome 會要求先輸入 `allow pasting` 再按 Enter。
     4. 貼上，按 Enter。分頁不要關。
     5. 看到 `[sync] 已下載 …` 就完成了；看到 `[sync] 沒有下載：error…`，請他把那行訊息貼給你（照 `sources.md` 的「網頁改版時」處理）。
     - 想先確認腳本對這個帳號有效：`snippet … --selftest-only`，Console 打 `window.__gem.status`（或 `__cl`、`__gpt`），看是不是 `selftest-passed`。
3. 等它跑完。少量增量幾分鐘就好；ChatGPT 篇數多會被限流，可能要好幾個小時（腳本會自己休息再續抓，見 `sources.md`）。
4. `python claude_sync.py find-download <來源>`：從下載資料夾找到最新的檔，複製到 `<root>/exports/<來源>/`，比對 SHA256，告訴你下一步指令。找不到時：檔案可能還沒下載完，或瀏覽器存到別的地方，用 `--dir <資料夾>` 指給它。
5. 接著照 SKILL.md 的共用流程（轉換 → lint → plan → 分類確認 → 上傳）。

**安全說明（跟使用者講清楚）**：腳本用的是那個網站自己的內部 API，在使用者自己的瀏覽器、自己的登入狀態下讀他自己的對話，結果只存成他電腦上的檔案，不會送到別的地方。腳本是開放的文字檔，使用者可以先打開看。

## 各平台備註（未實測的都標了，第一次用請先做 SKILL.md 第 0 步 k 的冒煙測試）
### Google Antigravity
- 安裝位置：專案層級 `<專案>/.agents/skills/notebooklm-chat-sync/`（舊版也認 `.agent/skills/`）。全域位置官方文件寫法不一致：`~/.gemini/antigravity/skills/` 和 `~/.gemini/config/skills/` 都出現過。**驗證方法**：放好之後問 agent「列出你可用的 skills」，看有沒有 `notebooklm-chat-sync`。
- 用 skills CLI 安裝（2026-12-13 實測，Windows、skills CLI 1.10.1）：`npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy` 把整個資料夾（含 `scripts/`、`references/`）裝到 `~/.gemini/config/skills/`，開新的 Antigravity 對話就列得出這個 skill。Windows 上要加 `--copy`（有人回報捷徑方式在 Windows 上不能用）。沒加 `-g` 會裝在目前所在的資料夾。
- 如果 `nlm` 報 `uv trampoline failed to canonicalize script path`，最可能是它在 Windows 上透過 Claude 桌面版安裝的（見 `platform-claude-TW.md`「Windows：Claude 桌面版是 MSIX 程式」），`doctor` 會說怎麼處理。這不是登入問題：不要更新登入，也不要用 `--force` 重裝（2026-12-13 實測）。
- 瀏覽器：`/browser` 子 agent 會操作本機 Chrome，能在頁面執行自訂 JS，但預設每次都要使用者核准（設定裡的 Browser JavaScript Execution Policy）。它開的 Chrome 不一定有使用者的登入（推論）：自我檢查第 1 項（登入）沒過就改走 B。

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

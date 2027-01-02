# 測試狀態

**什麼時候讀這份**：使用者問「這在我的平台測過嗎」、或第一次在新平台／新作業系統使用時。

## 各 AI 平台
分三個等級，跟 README 用的一樣：
- **完整流程實測**：整套流程（抓取 → 分類 → 上傳 → 換掉舊版）在真實帳號上跑過。
- **部分實測**：部分步驟在真實帳號上跑過，其他還沒。
- **設計上相容（未實測）**：照設計應該能用，但還沒在那裡跑過。

| 平台 | 狀態 |
|---|---|
| Claude 桌面版（雲端＋電腦橋接） | 作者環境（Windows）三個來源都**完整流程實測** |
| Claude Code／Claude 本機模式 | 設計上相容（未實測）；流程同 `platform-local-TW.md` |
| Google Antigravity（Windows） | **Claude、ChatGPT、Gemini、Antigravity：完整流程實測**，日常使用中（2026-12-14 到 2027-01-02，一個真實帳號）：四個來源都有實測抓取與上傳新對話（ChatGPT 包含 2026-12-16 以及 2026-12-31／2027-01-01 用 v4.3.3 腳本上傳；Antigravity 於 2027-01-02 透過私有 Git Repo 完整匯入 3 本 `Antigravity｜` 專屬筆記本），很多天都有把續聊過的換成新版並刪掉舊版（四個來源共用同一段換新版程式）；上傳紀錄最後是失敗 0、待刪 0。網頁抓取用過 `--autoConnect`（模式 1）、模式 3（2026-12-31），2027-01-01 起預設用模式 2 加 `--hold`（Antigravity 本機對話直接讀取紀錄）。安裝用 `npx skills add … -g -a antigravity --copy` → `~/.gemini/config/skills/` 測過。**在那裡不能用的：它的終端機啟動的東西，指令一結束就會被關掉**（`bg` 背景工作、`sync-chrome`），所以上傳在前景跑，需要 Chrome 的期間讓 `--hold` 一直開著。它的內建瀏覽器不能跑自訂 JS、也沒有登入，所以網頁抓取要用方式 A2 或 B |
| ChatGPT Work 本機模式 | 設計上相容（未實測）：上傳格式、Chrome plugin 能否跑頁面 JS 都要驗；保底同上 |
| 其他支援 Agent Skills 的工具（Codex CLI、Cursor、Gemini CLI…） | 設計上相容（未實測） |

在新平台第一次用，建議順序：`doctor` → 第 0 步 k 冒煙測試 → `snippet <來源> --selftest-only` 在頁面跑、確認 `selftest-passed` → 少量同步（`upload --limit 3`）。

## 功能（作者環境）
- **實測過**：
  - `doctor`、`init`、`known`、`plan`、找不到清單會停住、自動偵測 claude.ai 帳號。
  - ChatGPT 全流程（2026-12-08）：真實帳號數百篇抓取（遇限流、休息續抓）、瘦身、分段搬運、轉換、分類確認、背景上傳。
  - `lint`：同一批 551 篇，沒清標記 27%、只清 GenUI 15%、全清 0%。Gemini 746 篇清理前 9.2%、清理後 0%；Claude 272 篇本來就 0%（沒有誤報）。
  - 清理前後比對（鐵則 14 的四項）：ChatGPT 551 篇、Gemini 746 篇，每行純文字都在（只有上面說的 1 個迴圈小標籤）、沒有黏住的程式碼區塊、回合數不變。
  - `dupes`：Gemini 對 ChatGPT 找到 487 篇重複。`upload --limit`、`upload` 前的 lint 檢查、`--reupload`：用假的 nlm 測過。
  - `chatgpt_snippet.js` 1.2：用假回應測過限流休息後補抓（20/20 篇）、一直被擋會停在 `paused-429`、瘦身後轉換逐字相同、只打包未搬走的、`#PAD`。
  - `rebuild-ledger` 重建 310/310。
  - 自我檢查（2026-12-08）：
    - Gemini v2.2、Claude v2.0：真實頁面通過。
    - ChatGPT v1.1：真實帳號通過（v1.2 的自我檢查沒改）。
    - 三支都用假回應測過改版情境會停，`collect_chunks.py` 測過帶 tag 只收同一批、組回來給 `plan`／`import` 都接得上。
  - Gemini 全流程：數百篇抓取、分段搬運、轉換、分類確認、背景上傳（2026-12-08，約 18 秒一份、前 60 份 0 失敗）。
  - `assign` 的停止條件：缺分類、缺筆記本、`--create`、CHANGED／UNCHANGED／空白保留。用假的 nlm 測過。
  - `build_review_xlsx.py`：用 746 篇真資料測過。
  - 跨平台功能（2026-12-13，Linux、用假的 nlm）：`bg upload` 背景上傳（從別的資料夾、用相對路徑也對）、兩個寫清單的工作同時跑會被擋（背景和前景都擋）、`bg-stop` 後重跑會接續、行程被強制結束會顯示 `died`、`bg` 跑別的腳本、`nlm` 轉送、`sha256` 跟 `sha256sum` 一樣、讀 UTF-16（有／沒有 BOM）和 UTF-8 BOM 的分類檔、非 UTF-8 主控台下中文正常輸出（2.6 會當掉）、`init` 在沒同步過時建空清單、有同步筆記本或 nlm 不能用時拒絕建立、`collect_chunks.py` 1.3 從兩個資料夾、三種檔案格式組回並排除舊批次。
  - **v5.1.0（2027-01-03）**：中立預設資料夾（`NotebookLM-Chat-Sync` ＋ `<root>/state/uploaded_ledger.json`）搭配跨 Agent 通用指標檔（`~/.notebooklm-chat-sync/config.json`，位於 Windows `AppData` 之外），任何自選資料夾首次設定後皆自動記住免設環境變數，同時完整向下相容既有的 `Data/Claude/claude-chats-all/uploaded_ledger.json`——通過跨平台 CI 與實機既有 `D:/Data/Claude` 驗證。
  - **v5.0.1（2027-01-03）**：深層依賴展開與 OSV.dev CVE 掃描（`sbom_local.py` `2.0`，供本機 `chat_sync.py sbom` 與 `.github/release.py`／`release.yml` 共用）：遞迴展開 `notebooklm-mcp-cli` 與 `openpyxl` 的完整 PyPI 相依樹、拆解 `chrome-devtools-mcp@1.17.0` tarball 內嵌的 50 個第三方套件（`THIRD_PARTY_NOTICES`／`bundled-packages.json`）、批次查詢 OSV.dev CVE／嚴重度／修復版本（實測即抓出內嵌 `ws@8.23.1` 的 4 個 HIGH CVE），並產出含 `dependencies` 與 `vulnerabilities` 的 CycloneDX 1.5 JSON 與四分頁 Excel（`Overview`、`Vulnerabilities (CVE)`、`Components (All)`、`Bundled Files`／`Local Scripts`）——通過單元測試與實機驗證。
  - **v5.0.0（2027-01-03）**：核心 CLI 正式由 `claude_sync.py` 正名為 `chat_sync.py`（`3.0.0`），保留 `claude_sync.py` 作為無痛向下相容別名；Claude 抓取腳本正名為 `claude_snippet.js`（`2.7`）；新增 `CHAT_SYNC_ROOT`／`CHAT_SYNC_RETRY_WAIT`（完全向下相容 `CLAUDE_SYNC_*` 與既有 `Data/Claude` 資料夾），並同步更新中英文架構圖與 Antigravity 示範動畫——通過 Windows、macOS、Linux CI 與實機 Windows 驗證。
  - **v4.4.3（2027-01-02）**：核心模組拆分（由 `claude_sync.py` 2.19.0 抽出 `host_env.py` 1.0 與 `sbom_local.py` 1.0，CLI 入口零改動）、`doctor` 離線模式 B 帳本落差偵測（`warn_state_unpushed` 與 `fix_state_pull`）、`setup-nlm --clean-old` 略過已被移除的 MSIX 影子目錄、精簡 `platform-local.md`／`-TW.md`，並調整 CI 矩陣（`macos-latest` 跑 Python 3.14）——通過跨平台 CI（Windows、macOS、Linux）與實機 Windows 驗證。
  - **v4.4.2（2027-01-02）**：跨 Agent 主機共用層（`claude_sync.py setup-nlm`、`warn_nlm_duplicate_msix`、`_nlm_target`、`_nlm_python()` 支援 `UV_TOOL_DIR`，以及按需載入的 `references/host-env-TW.md`）於跨平台 CI（Windows、macOS、Linux）與真實 Windows 電腦實測驗證：確認同時設定 `UV_TOOL_DIR=~/.local/uv-tools`、`UV_PYTHON_INSTALL_DIR=~/.local/uv-python` 與 `--python-preference only-managed` 產出的 `nlm 0.21.5` 在 `nlm.exe` 與 `pyvenv.cfg` 皆 0 處指回 `AppData`、沿用既有 Google 登入（84 本筆記本），並能提前攔截執行中的 `notebooklm-mcp.exe` 鎖檔（`os error 32`）。
  - **v4.4.1（2027-01-02）**：多機**模式 B**（`claude_sync.py state-pull`／`state-push`、`local_config.json`、去本機路徑化 `state/policy.json`、覆蓋前自動備份、推送防分岔保護、拉取防覆蓋未推變更保護，以及 `doctor` 的 `shared_state_repo` 與模式 A／B `fix_root` 導引）於跨平台 CI（Windows、macOS、Linux）模擬雙機共用 bare Git repo 全數測過，並於真實 Windows 主機完成初始共用帳本推送。
  - **v4.4.0（2027-01-02）**：`antigravity_sync.py` 在跨平台 CI（Windows、macOS、Linux）以模擬 `conversation_summaries.db`、`transcript_full.jsonl` 截斷補回、子代理過濾、`<USER_REQUEST>`／`<ADDITIONAL_METADATA>`／`<USER_SETTINGS_CHANGE>` 系統標記剝離、雙機 `--git-push` 到共用 bare repo 零衝突、`--git-pull` 匯入、上傳與 `rebuild-ledger`（`agy-<uuid>`）全數測過；並於真實 Windows 帳號完成端對端實測：44 篇頂層真實對話匯出至私有 Git Repo（排除 58 篇子代理與 7 篇空對話，lint 0.0%）、17 篇略過記帳、27 篇成功上傳至 3 本新 `Antigravity｜` 筆記本（0 失敗，長篇自動拆 2 份）、1 篇續聊自動替換並刪除舊版（`delete-pending --yes`，待刪 0），實測 NotebookLM 查詢可精準引用來源。
  - **v4.3.7（2027-01-02）**：`claude_sync.py sbom` 在跨平台 CI（Windows、macOS、Linux）與真實 Windows 電腦實測通過（掃描本機 `nlm 0.21.5` 的 uv 環境共 83 個 Python 套件，加上 `openpyxl`、鎖定的 `chrome-devtools-mcp@1.17.0` 與本機 8 支腳本 SHA-256，輸出 `sbom-local.cdx.json` 與四分頁 `sbom-local.xlsx`）。
  - **v4.3.5（2027-01-02）**：整批對話全標 `SKIP` 的 `review.xlsx` 產生（不建立無效 `A1:D1` 表格與反向 `SUM` 公式）、`--read` 原子寫入與時間戳 `.bak_*.json` 備份保留、`collect_chunks.py` 參數防呆與含 `#PAD`／多批次 `tag` 重組、`find-download` 串流 SHA-256，以及 `SKILL.md` 日常速查流與 `references/site-changed.md` 拆檔——皆通過跨平台 CI（Windows、macOS、Linux）驗證。
  - **v4.3.4（2027-01-01）**：安全強化與發布驗證在 CI（Windows、macOS、Linux）測過：`doctor` 會在 `nlm < 0.21.5` 時顯示 `warn_nlm_outdated`、資料夾權限過寬時顯示 `warn_root_permissions`；`sync-chrome --mcp-config` 鎖定 `chrome-devtools-mcp@1.17.0`；`delete-pending --yes` 只會刪掉前一次 `pending` 或不加 `--yes` 的 `delete-pending` 列出過的來源；`.github/release.py` 產生 CycloneDX 1.5 SBOM（`sbom.cdx.json`）並搭配 GitHub Build Provenance Attestation。也在真實 Windows 電腦上以 `nlm 0.21.5` 與 v4.3.3 ChatGPT 腳本驗證過。
  - **v4.3.3（2027-01-01）**：三支腳本的公開報告和自我檢查項目都沒有標題、內容或編號，用模擬網站測過，包含欄位改變、回應不是 JSON 的情況。ChatGPT v4.3.3 瀏覽器腳本也在真實網站跑過。
  - **v4.3.2（2027-01-01）**：功能沒有改變。三支瀏覽器腳本只是把長行展開，用語法分析比對過，跟原本是同一個程式。`claude_sync.py` 的 `main()` 裡比較長的幾段搬成獨立函式，其他函式都沒動，只有 `make_snippet` 多了一道檢查：要填入的那一行找不到時會停下來。
  - **v4.3.1（2027-01-01）**：`sync-chrome --hold` 用假的 Chrome 測過（從別的指令停止、時間到、指令被結束、設定檔已經被開著），也在 Windows 用真的 Chrome 測過：指令還在時一直開著，`--stop` 2.6 秒正常關閉。同一台電腦上從 Antigravity 執行也成功：Chrome 自己打開、抓到 Claude 對話、把一篇續聊的對話換成新版、Chrome 自己關掉。
  - **v4.3.0（2026-12-31）**：Gemini 網頁元件的清理，用 1,159 篇真實對話比對新舊版：1,031 篇完全相同，128 篇有變而且都是有標記的；沒有掉任何一行文字，畫面上看得到的 1,410 個標題和按鈕文字都在，標記一個不剩，回合數相同；lint 列出的從 63 篇降到 1 篇，ChatGPT 556 篇、Claude 322 篇都是 0（沒有誤報）。用假的 nlm 和模擬網站，在 Windows、macOS、Linux 測過：略過的對話會記住、繼續聊會重新出現、可以取消、重建清單後還在；三支瀏覽器腳本的完整抓取流程，包含 Gemini 的三種清單、翻頁、Canvas、畫面上的那個回答，ChatGPT 的分支、瘦身、專案、限流休息，以及續抓、下載和進度數字。還沒在真的網站上跑：2.4／1.5／2.7 版的瀏覽器腳本（只改了計數和 ChatGPT 的下載範圍）。
  - **v4.2.1（2026-12-31，假的 nlm，Windows、macOS、Linux）**：兩個前景上傳同時跑（第二個會停下，紀錄不會少）、上傳被強制關掉後會自動解鎖；`leftovers` 找得到四種殘留（暫存檔名、記錄過的失敗、傳完但無法核對、沒人用的後半部分），不會列出使用者自己的來源和不認得的對話，`--yes` 只刪列出過的；`rebuild-ledger` 會保留刪掉的重複對話，清單不見時從備份帶回；打錯的指令和參數；改過的確認表不會因為 `--read` 放錯位置或重新產生而消失。這些測試在 4.2.0 的程式上都會失敗。在真的 Windows 電腦上用真實清單的副本測過：`leftovers` 約 2.5 分鐘查完 48 本筆記本（0 份殘留，清掉 13 筆過期紀錄）、第二個寫入指令會被擋、`sync-chrome --status` 看得出設定檔正被 Chrome 開著、確認表被別的程式開著時會停下並說明原因。還沒測：在真的 NotebookLM 帳號上執行 `leftovers --yes`。
  - **v4.2.0（2026-12-31）**：`tests/` 的自動測試（假的 nlm；瀏覽器腳本對著模擬的 claude.ai 跑）每次改程式都會在 Windows、macOS、Linux 執行。涵蓋三個來源從匯入到換新版、背景上傳、英文和繁中、`rebuild-ledger` 遇到讀不到的筆記本或來源（什麼都不存）、只改瀏覽器腳本的更新、舊 skill 想蓋掉新版、上傳失敗、確認表裡的特殊標題。繁中輸出和 4.1.6 逐字相同（用自編的對話比對轉換程式）。全新安裝：在乾淨的家目錄用 `npx skills add` 裝到 Antigravity、Claude Code、Codex、Cursor、Gemini CLI 都成功；nlm 0.21.5 的指令和輸出格式對照過它的原始碼。
  - **2.9.6（2026-12-31，Linux）**：`sync-chrome --mcp-config` 會印出模式 3 的 MCP 設定（`chrome-devtools-mcp --userDataDir=<root>/chrome-sync-profile`），由 MCP 伺服器自己開同步專用 Chrome，不用再雙擊啟動檔。同一天在 Windows 的 Antigravity 實測：Chrome 在指令之間一直開著，Claude 的登入也還在。
  - **v4.1.5（2026-12-16，Linux，Node＋假的瀏覽器 API）**：三支瀏覽器腳本各自只有一個 `const VERSION`，自我檢查結果和 `started …` 訊息都用它（之前自我檢查回報的是舊號碼：Claude 報 2.0 而不是 2.2，ChatGPT 報 1.2 而不是 1.3，Gemini 報 2.2 而不是 2.5）。三支都測過，一般區塊和 `--as-function` 兩種形式：`started v2.2／v1.3／v2.5`，自我檢查 `version` 2.2／1.3／2.5。
  - **2.9.5（2026-12-16）**：在實機 Windows 上 `sync-chrome --launcher-only` 寫出了 `start-sync-chrome.cmd`（UTF-8 字碼頁、實際的 Python 和腳本路徑、port 9223），沒有啟動 Chrome。從這個檔案開同步專用 Chrome、Antigravity 再連上它，都還沒測。更正：2026-12-13 Antigravity 的 `bg` 冒煙測試，之前只看 log 就當成通過；看工作檔才發現它沒跑完（`died`）。
  - **v4.1.3（2026-12-16，只改文件）**：支援程度改成三個等級（完整流程實測／部分實測／設計上相容），按平台和來源分開標；隱私說明改成逐步寫清楚哪些資料會離開電腦。程式沒有改。
  - **gemini_snippet 2.5（2026-12-14，真實帳號）**：三種篩選、重複翻頁合併：兩輪都是 1,100 篇，已上傳的一篇不缺；找到 163 篇從沒同步過的對話（4 篇任務模式，其餘是翻頁提早結束漏掉的），全部讀取 0 失敗、925 回合，回答指標和 Canvas 0 異常。
  - **2.9.4（2026-12-14）**：Windows 實機上，透過 Claude 桌面版開的 shell 沒有套件身分，但寫進 `%APPDATA%` 的檔案還是被轉到 `Claude_…\LocalCache`（用測試檔驗證後刪除）；`doctor` 的 `appdata_redirected` 探測和兩種 `fix_nlm`，在 Linux 用模擬的轉向測過（測試檔每次都有刪掉）。
  - **2.9.3（2026-12-14，Linux）**：三個來源的 `snippet --as-function`，在 Node 裡用假的瀏覽器 API 當函式執行：都會回傳各自的 `started …`，離線時在自我檢查就停、不會下載；`sync-chrome` 用假的 Chrome 測：用自己的設定檔在 127.0.0.1 啟動、已經開著就沿用、`--stop` 會關掉連接埠、沒啟動過時 `--stop` 什麼都不做。
  - **2.9.1／2.9.2（2026-12-13）**：Claude 的瀏覽器腳本不再帶入 ChatGPT／Gemini 的 ID（作者的帳本從 81 KB 降到 18 KB，真實同步 5 篇 Claude 對話）；`doctor` 分得出「nlm 起不來」和「沒登入」，並指出 MSIX 原因（在 Linux 用三種假 nlm 測過；MSIX 原因本身是在 Windows 實機從 Antigravity 觀察到的）。
- **未實測**：Windows 的 `bg-stop`（`taskkill`）；macOS 的 `caffeinate`；Linux 實體機的 `systemd-inhibit`（測試的容器裡沒有 systemd，所以只測到「失敗也不擋流程」）。第一次在這些環境用，先做第 0 步 k。
- **未實測（舊的）**：自動安裝指令、`import-official` 的格式、ChatGPT 官方匯出 zip、`chatgpt_snippet.js` 的休息機制在真實頁面跑、真實 Chrome 的下載。第一次用要先小量驗證。
- **v4.0 新增（2026-12-13，Linux、用假的 nlm 和 node 模擬瀏覽器）**：`init` 把全部腳本複製過去並寫入通用 `policy.json`；`snippet` 三個來源填入的 `KNOWN` 跟各轉換器自己的 `known` 輸出一致、產生的檔通過 `node --check`；`AUTO_DOWNLOAD` 在 `done`／ChatGPT `paused-429` 時下載、`error` 時不下載（三支腳本）；`find-download` 挑最新的檔、壞掉的 JSON 會停、找不到會停；`build_review_xlsx.py --read` 讀回改成欄並留 `.bak`；`assign --create` 擋下不符合筆記本開頭的新筆記本；`delete-pending` 沒 `--yes` 只列不刪、`upload --delete-old` 沒 `--yes` 會停。
- **2026-12-13 Windows 實機（Claude 雲端＋電腦橋接）**：`bg upload` 背景上傳 205 篇、0 失敗，`SetThreadExecutionState` 防睡眠生效；Gemini 增量 221 篇抓取（自我檢查 11 項全過、0 失敗）→ 分段回傳 12 段 → 轉換 → lint 0% → 分類 → 上傳，各筆記本來源數與預期完全一致；`nlm … --out` 寫出的 UTF-8 檔中文正確。同一天也確認：PowerShell 的 `| Out-File` 會把 Python 輸出的中文用 cp950 轉成亂碼（所以一律用 `--out`）。
- **還沒測的**：使用者自己貼到 Console 的流程、ChatGPT Work 的完整流程、全新電腦第一次登入 Google。
- 重建清單的快照時間用來源開頭「最後更新」日期的 23:59:59Z。同一個 UTC 日之後又更新的，可能漏接（推論，機率低）。
- 同一份對話也被使用者手動放進別的筆記本時，重建以 `policy.json` 的 `owned_notebook_prefixes` 開頭的筆記本為主，其他記成 duplicates，不會刪。
- 大檔（超過約 3 MB 的 PDF）用 `nlm source add --file`，或先用 qpdf 壓縮。
- 舊版的 `scratch/build_ledger_INITIAL_ONLY.py` 不可再跑；要重建一律用 `rebuild-ledger`。

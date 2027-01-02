# 共用主機環境：跨 Agent 與多機共用規則

**什麼時候讀這份**：只有在 `doctor` 回報 `fix_nlm`、`warn_nlm_duplicate_msix`、`appdata_redirected`、`fix_root`、`warn_state_unpushed`、`fix_state_pull`，或第一次在 Windows 上讓多個 Agent（例如 Claude Desktop + Google Antigravity）或多台電腦共用時才讀。平常環境健康的日常同步直接跳過即可（0 token 負擔）。

## 設計原則：共用資料與工具一律放 `AppData` 之外
任何要跨桌面 Agent（MSIX／非 MSIX）或跨電腦共用的檔案，都不能放在 Windows `AppData` 或單一 App 的私有容器裡：
- CLI 入口：`~/.local/bin/`（`nlm.exe`）
- `uv` 工具環境與託管 Python（Windows）：`~/.local/uv-tools/`（`UV_TOOL_DIR`）與 `~/.local/uv-python/`（`UV_PYTHON_INSTALL_DIR`）
- Google NotebookLM 登入憑證：`~/.notebooklm-mcp-cli/`（本來就在 `AppData` 外，遷移 `nlm` 不必重新登入）
- 資料夾路徑指標：`~/.notebooklm-chat-sync/config.json`（記住你選的 `<root>`，所有 Agent 免設環境變數即可共用）
- 同步資料與帳本：`<root>`（由使用者自選，預設建議 `D:/NotebookLM-Chat-Sync` 或 `~/NotebookLM-Chat-Sync`，自動相容舊版 `Data/Claude`），各機專屬設定放在不共用出去的 `<root>/sync/local_config.json`
- 多機同步中繼（選用）：你自己的**私有（Private）** Git Repo（`chats/<uuid>.md` ＋ 選配 `state/`）

## Windows：讓 Claude 桌面版（MSIX）與本機 Agent 共用同一份 `nlm`
### 為什麼會衝突（實測）
Windows 版 Claude 桌面版是 MSIX 封裝程式，它透過電腦橋接啟動的每個 shell 都跑在 MSIX 容器內，對 `%APPDATA%` 的寫入會被 Windows 靜默重導至 `%LOCALAPPDATA%\Packages\Claude_<id>\LocalCache\Roaming\`。
- `uv` 預設把**工具環境**（`%APPDATA%\uv\tools\`）與**託管 Python 3.12**（`%APPDATA%\uv\python\`）都放在 `%APPDATA%` 底下，而 `nlm.exe` 留在真實磁碟 `~/.local/bin/nlm.exe` 且內部寫死了 `%APPDATA%` 路徑。
- **只在 Claude 裡裝過**：Claude 裡能跑，Antigravity／Claude Code／一般 PowerShell 全部炸 `uv trampoline failed to canonicalize script path`。
- **兩邊都裝過**：Claude 的 `LocalCache` 留著一份舊影子；因 MSIX 容器優先疊加 `LocalCache`，之後在 Antigravity 升級 `nlm` 時，Claude 仍可能被舊影子遮住（`doctor` 會報 `warn_nlm_duplicate_msix`）。

### 一次根治：單一指令（`setup-nlm`）
先跑 `python chat_sync.py setup-nlm` 看乾跑計畫（自動檢查 `appdata_redirected`、目前 `nlm` 指向、MSIX 影子副本與 `notebooklm-mcp.exe` 鎖檔行程）。

確認後執行安裝／遷移（2027-01-02 Windows 實測通過）：
1. **先完全關閉 Claude Desktop**（以及任何正在跑 `notebooklm-mcp.exe` 的 Agent，否則 Windows 會鎖住 `~/.local/bin/notebooklm-mcp.exe` 報 `os error 32`）。
2. 開啟**一般 PowerShell 視窗**（開始功能表 → PowerShell，切勿在 Claude 內部執行），跑這一行：
   ```powershell
   python <root>/sync/chat_sync.py setup-nlm --apply --clean-old
   ```
   它會自動完成所有細節：
   - 寫入永久使用者環境變數 `UV_TOOL_DIR=%USERPROFILE%\.local\uv-tools` 與 `UV_PYTHON_INSTALL_DIR=%USERPROFILE%\.local\uv-python`（兩個都要設，只設第一個會讓 `pyvenv.cfg` 仍指回 `%APPDATA%\uv\python`）。
   - 執行 `uv tool install --force --python 3.12 --python-preference only-managed notebooklm-mcp-cli`（加 `--python-preference only-managed` 避開 Windows Store 的 `WindowsApps\python3.exe` 假替身 `os error 1`）。
   - 自動驗證 `nlm --version` 與 `nlm login --check`（既有 Google 登入保留不變）。
   - 加上 `--clean-old` 會在驗證新版可啟動後，清除 `%APPDATA%\uv\tools\notebooklm-mcp-cli` 與 `Packages\Claude_*\LocalCache\Roaming\uv\tools\notebooklm-mcp-cli` 舊影子。
3. 重開 Claude Desktop 一次，讓它載入新的使用者環境變數即可共用同一份 `nlm`。

在 **macOS 與 Linux** 上 Claude 桌面版不是 MSIX，`setup-nlm --apply` 直接執行標準 `uv tool install --upgrade --python 3.12 notebooklm-mcp-cli`。

## 多台電腦共用帳本（模式 A vs 模式 B）
兩台電腦切勿同時上傳 NotebookLM。透過你自己的**私有（Private）** Git Repo 二選一（切勿用公開 Repo）：

| 模式 | 適用情境 | 副機執行 | 主機／任一台執行 |
|---|---|---|---|
| **模式 A · 純備份副機** | 副機只備份本機 Antigravity 對話，回主機統一上傳 | `antigravity_sync.py export <repo> --git-push`（免帳本、免 `nlm`） | `antigravity_sync.py import <repo> --git-pull` 接續同步 |
| **模式 B · 雙機直傳** | 兩台以上電腦各自直接同步到同一個 NotebookLM（輪流跑） | `chat_sync.py state-pull <repo>`（1 秒，免等 40 分鐘重建）→ 正常同步 → `chat_sync.py state-push` | 相同（`doctor` 會從 `local_config.json` 自動偵測 `shared_state_repo`） |

`state-pull` 與 `state-push` 在遠端分岔或本機有未推變更時都會自動停止防覆蓋，且各台電腦的 `storage_root`、`sync_chrome_port`、`shared_state_repo` 只留在本機。`doctor` 也會離線比對本機帳本與本機 Repo clone：若本機有未推變更會報 `warn_state_unpushed`，若本機 clone 已有新版帳本會報 `fix_state_pull`。

## 共用瀏覽器同步設定檔
同一個 `<root>/chrome-sync-profile` 一次只能被一個 Chrome 開啟。啟動前用 `python chat_sync.py sync-chrome --status` 檢查，抓完後用 `sync-chrome --stop` 關閉 `--hold`。

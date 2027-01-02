# Shared host environment: multi-agent & multi-PC rules

**When to read this**: only when `doctor` reports `fix_nlm`, `warn_nlm_duplicate_msix`, `appdata_redirected`, `fix_root`, `warn_state_unpushed`, `fix_state_pull`, or when setting up `nlm` across multiple agents (e.g. Claude Desktop + Google Antigravity on Windows) or multiple computers. On routine syncs with a healthy environment, skip this file.

## Design principle: keep shared state outside AppData
Anything shared across desktop agents (MSIX and non-MSIX) or across computers must stay outside Windows `AppData` and outside any single app's private container:
- CLI launchers: `~/.local/bin/` (`nlm.exe`)
- `uv` tool environments & managed Python (Windows): `~/.local/uv-tools/` (`UV_TOOL_DIR`) and `~/.local/uv-python/` (`UV_PYTHON_INSTALL_DIR`)
- Google NotebookLM sign-in: `~/.notebooklm-mcp-cli/` (shared automatically; never lost when migrating `nlm`)
- Data folder pointer: `~/.notebooklm-chat-sync/config.json` (remembers your chosen `<root>` across all agents without env vars)
- Sync data & ledger: `<root>` (user-chosen; default suggestion `D:/NotebookLM-Chat-Sync` or `~/NotebookLM-Chat-Sync`; legacy `Data/Claude` auto-detected), with machine-only settings in `<root>/sync/local_config.json`
- Multi-PC bridge (optional): your own **Private** Git repo (`chats/<uuid>.md` + optional `state/`)

## Windows: sharing `nlm` between Claude Desktop (MSIX) and local agents
### Why it breaks (tested)
Claude Desktop for Windows is an MSIX package. Every shell started through its computer bridge runs inside the MSIX container, which silently redirects writes to `%APPDATA%` into `%LOCALAPPDATA%\Packages\Claude_<id>\LocalCache\Roaming\`.
- By default, `uv` installs **both** the tool venv (`%APPDATA%\uv\tools\`) **and** its managed Python 3.12 (`%APPDATA%\uv\python\`) inside `%APPDATA%`, while `nlm.exe` lands on the real disk at `~/.local/bin/nlm.exe` with the `%APPDATA%` path embedded inside it.
- **Installed from Claude**: `nlm` works inside Claude only; Antigravity, Claude Code and normal PowerShell fail with `uv trampoline failed to canonicalize script path`.
- **Installed in both places**: a stale copy remains in Claude's `LocalCache`. Because MSIX overlays `LocalCache` on top of real `%APPDATA%`, future upgrades from Antigravity or PowerShell can be shadowed by the older copy inside Claude (`doctor` flags this as `warn_nlm_duplicate_msix`).

### Permanent fix: one command (`setup-nlm`)
Run `python chat_sync.py setup-nlm` first to inspect the dry-run plan (checks `appdata_redirected`, current `nlm` target, MSIX shadow copies, and running `notebooklm-mcp.exe` locks).

To install or migrate cleanly (tested 2027-01-02 on Windows):
1. **Close Claude Desktop** (and any app running `notebooklm-mcp.exe` — Windows locks `~/.local/bin/notebooklm-mcp.exe` with `os error 32` while an MCP server holds it).
2. Open a **normal PowerShell window** (Start menu → PowerShell, never inside Claude Desktop) and run:
   ```powershell
   python <root>/sync/chat_sync.py setup-nlm --apply --clean-old
   ```
   What this does deterministically:
   - Persists `UV_TOOL_DIR=%USERPROFILE%\.local\uv-tools` and `UV_PYTHON_INSTALL_DIR=%USERPROFILE%\.local\uv-python` as User environment variables (both are required: setting only `UV_TOOL_DIR` leaves `pyvenv.cfg` pointing back into `%APPDATA%\uv\python`).
   - Runs `uv tool install --force --python 3.12 --python-preference only-managed notebooklm-mcp-cli` (`--python-preference only-managed` avoids tripping over the Windows Store `WindowsApps\python3.exe` stub).
   - Verifies `nlm --version` and `nlm login --check` (existing Google sign-in in `~/.notebooklm-mcp-cli` stays valid).
   - With `--clean-old`, removes stale copies under `%APPDATA%\uv\tools\notebooklm-mcp-cli` and `Packages\Claude_*\LocalCache\Roaming\uv\tools\notebooklm-mcp-cli`.
3. Restart Claude Desktop once so it inherits the new User environment variables.

On **macOS and Linux**, Claude Desktop is not MSIX, so `setup-nlm --apply` runs a normal `uv tool install --upgrade --python 3.12 notebooklm-mcp-cli`.

## Multi-PC ledger sync (Mode A vs Mode B)
Never run NotebookLM uploads from two computers at the same time. Pick one mode using your own **Private** Git repo (never a public repo):

| Mode | When to use | Secondary PC runs | Primary / any PC runs |
|---|---|---|---|
| **Mode A · Backup-only PC** | Secondary PC only backs up local Antigravity chats; primary PC handles NotebookLM | `antigravity_sync.py export <repo> --git-push` (no ledger, no `nlm`) | `antigravity_sync.py import <repo> --git-pull` + normal sync |
| **Mode B · Any-PC direct sync** | Two or more PCs sync directly to the same NotebookLM (taking turns) | `chat_sync.py state-pull <repo>` (1 s, skips 40-min `rebuild-ledger`) → normal sync → `chat_sync.py state-push` | Same (`doctor` detects `shared_state_repo` from `local_config.json`) |

Both `state-pull` and `state-push` stop without overwriting if remote diverged or local has unpushed changes, and keep machine-specific settings (`storage_root`, `sync_chrome_port`, `shared_state_repo`) local on each PC. `doctor` also checks offline drift against your local repo clone, raising `warn_state_unpushed` if your local ledger has unpushed edits and `fix_state_pull` if the local clone already has a newer ledger.

## Shared browser sync profile
Only one Chrome instance can open `<root>/chrome-sync-profile` at a time. Check `python chat_sync.py sync-chrome --status` before launching, and stop `--hold` with `sync-chrome --stop` once downloads complete.

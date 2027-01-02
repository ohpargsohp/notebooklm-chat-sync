"""Shared cross-agent & multi-PC host environment layer (mirrors references/host-env.md).  VERSION 1.2
Owns: setup-nlm (Windows AppData-free UV install + MSIX shadow cleanup), sync-chrome (--hold / --mcp-config),
and Mode B multi-PC shared state (state-pull / state-push / drift detection for doctor).
Invoked through chat_sync.py so every CLI command stays unified.
"""
import csv, datetime, json, os, platform, re, shutil, subprocess, sys, time

VERSION = "1.2"
ENDED = []


# ---------- Cross-agent nlm setup (Windows MSIX / UV_TOOL_DIR) ----------
def shared_uv_dirs():
    """Windows cross-agent UV directories outside AppData so MSIX containers (Claude Desktop) never redirect them."""
    base = os.path.expanduser(os.path.join("~", ".local"))
    return os.path.join(base, "uv-tools"), os.path.join(base, "uv-python")


def nlm_target(cs, exe_path):
    """Inspect a Windows uv trampoline executable (nlm.exe) for its embedded target python.exe path."""
    if cs.OS != "windows" or not exe_path or not os.path.exists(exe_path): return None
    try:
        b = open(exe_path, "rb").read()
        hits = [h.decode("utf-8", "replace") for h in re.findall(rb"[A-Za-z]:\\[^\x00\r\n]{5,260}python[^\x00\r\n]*\.exe", b, re.I)]
        return hits[-1] if hits else None
    except OSError: return None


def find_uv_cmd():
    """Return argv prefix to invoke uv (['uv'] or [python, '-m', 'uv']), or None if uv is unavailable."""
    if shutil.which("uv"): return ["uv"]
    try:
        p = subprocess.run([sys.executable, "-m", "uv", "--version"], capture_output=True, text=True, timeout=15)
        if p.returncode == 0: return [sys.executable, "-m", "uv"]
    except Exception: pass
    return None


def running_nlm_locks(cs):
    """On Windows, detect running notebooklm-mcp.exe processes that lock ~/.local/bin/notebooklm-mcp.exe (os error 32)."""
    if cs.OS != "windows": return []
    try:
        p = subprocess.run(["tasklist", "/FI", "IMAGENAME eq notebooklm-mcp.exe", "/FO", "CSV", "/NH"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=15)
        out = []
        for row in csv.reader(p.stdout.splitlines()):
            if len(row) >= 2 and row[0].lower() == "notebooklm-mcp.exe":
                out.append({"name": row[0], "pid": row[1]})
        return out
    except Exception: return []


def setup_nlm(cs):
    """Dry-run by default; --apply installs/migrates nlm outside Windows AppData (UV_TOOL_DIR + UV_PYTHON_INSTALL_DIR)
    so Claude Desktop (MSIX) and local agents (Antigravity, Claude Code, Codex...) share one copy without shadow conflicts."""
    apply_flag = "--apply" in sys.argv
    clean_old = "--clean-old" in sys.argv
    redirect = cs.appdata_redirect() if cs.OS == "windows" else None
    uv_cmd = find_uv_cmd()
    tool_dir, py_dir = shared_uv_dirs()
    cur_target = nlm_target(cs, cs.NLM)
    msix = cs.msix_nlm_copies()
    locks = running_nlm_locks(cs)
    appdata_old = os.path.join(os.environ.get("APPDATA", ""), "uv", "tools", cs.UV_TOOL) if (cs.OS == "windows" and os.environ.get("APPDATA")) else None
    old_copies = []
    if appdata_old and os.path.isdir(appdata_old) and os.path.normcase(os.path.abspath(appdata_old)) != os.path.normcase(os.path.abspath(os.path.join(tool_dir, cs.UV_TOOL))):
        old_copies.append(appdata_old)
    old_copies += [c["path"] for c in msix if os.path.isdir(c["path"])]
    cs_file = os.path.abspath(cs.__file__)
    plan = {
        "os": cs.OS,
        "apply": apply_flag,
        "clean_old": clean_old,
        "appdata_redirected": redirect or False,
        "uv_cmd": uv_cmd,
        "current_nlm": cs.NLM,
        "current_nlm_target": cur_target,
        "in_appdata": bool(cur_target and "appdata" in cur_target.lower()),
        "target_uv_tool_dir": tool_dir if cs.OS == "windows" else None,
        "target_uv_python_dir": py_dir if cs.OS == "windows" else None,
        "msix_shadow_copies": msix,
        "blocking_processes": locks,
        "old_copies_to_clean": old_copies,
    }
    if cs.OS == "windows":
        plan["powershell_steps"] = [
            f'[Environment]::SetEnvironmentVariable("UV_TOOL_DIR", "{tool_dir}", "User")',
            f'[Environment]::SetEnvironmentVariable("UV_PYTHON_INSTALL_DIR", "{py_dir}", "User")',
            f'"{sys.executable}" "{cs_file}" setup-nlm --apply' + (" --clean-old" if old_copies else ""),
        ]
    if not apply_flag:
        plan["note"] = ("Dry run (nothing changed). Close Claude Desktop first if blocking_processes is non-empty, "
                        "then rerun with --apply (and --clean-old to remove stale AppData/MSIX shadows). "
                        "Google login (~/.notebooklm-mcp-cli) is untouched. Details: references/host-env.md.")
        return print(json.dumps(plan, ensure_ascii=False, indent=1))
    if redirect:
        sys.exit(f"STOP: running inside MSIX container ({redirect}); writes here are redirected to LocalCache. "
                 f'Open a normal PowerShell window (outside Claude Desktop) and run:\n  "{sys.executable}" "{cs_file}" setup-nlm --apply'
                 + (" --clean-old" if clean_old else ""))
    if not uv_cmd:
        sys.exit(f"STOP: uv not found. Install uv first ({cs.install_hint('uv')}), then rerun setup-nlm --apply.")
    if locks:
        pids = ", ".join(x["pid"] for x in locks)
        sys.exit(f"STOP: notebooklm-mcp.exe is currently running (PID: {pids}) and locks ~/.local/bin/notebooklm-mcp.exe (os error 32). "
                 "Close Claude Desktop (or any agent using NotebookLM MCP), then rerun setup-nlm --apply.")
    run_env = dict(cs.env)
    if cs.OS == "windows":
        run_env["UV_TOOL_DIR"] = tool_dir
        run_env["UV_PYTHON_INSTALL_DIR"] = py_dir
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "UV_TOOL_DIR", 0, winreg.REG_SZ, tool_dir)
                winreg.SetValueEx(k, "UV_PYTHON_INSTALL_DIR", 0, winreg.REG_SZ, py_dir)
            print(f"SET USER ENV UV_TOOL_DIR={tool_dir}")
            print(f"SET USER ENV UV_PYTHON_INSTALL_DIR={py_dir}")
        except Exception as ex:
            print(f"WARN: could not persist User env vars ({ex}); set UV_TOOL_DIR and UV_PYTHON_INSTALL_DIR in Windows Settings.")
        cmd = uv_cmd + ["tool", "install", "--force", "--python", "3.12", "--python-preference", "only-managed", cs.UV_TOOL]
    else:
        cmd = uv_cmd + ["tool", "install", "--upgrade", "--python", "3.12", cs.UV_TOOL]
    p = subprocess.run(cmd, env=run_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        sys.exit(f"STOP: nlm install failed (exit {p.returncode}):\n{(p.stdout + p.stderr).strip()[-800:]}")
    new_nlm = cs.find_nlm()
    if not new_nlm: sys.exit("STOP: install finished but nlm executable was not found.")
    p_ver = subprocess.run([new_nlm, "--version"], env=run_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p_ver.returncode != 0: sys.exit(f"STOP: new nlm did not start:\n{(p_ver.stdout + p_ver.stderr).strip()[-500:]}")
    new_target = nlm_target(cs, new_nlm)
    p_auth = subprocess.run([new_nlm, "login", "--check"], env=run_env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    cleaned, clean_errors = [], []
    if clean_old and old_copies:
        for d in old_copies:
            if not os.path.exists(d): continue   # already removed via shared junction/overlay
            try: shutil.rmtree(d); cleaned.append(d)
            except OSError as ex: clean_errors.append(f"{d}: {ex}")
    print(json.dumps({
        "ok": True,
        "nlm": new_nlm,
        "nlm_target": new_target,
        "in_appdata": bool(new_target and "appdata" in new_target.lower()),
        "nlm_version": p_ver.stdout.strip().splitlines()[0] if p_ver.stdout.strip() else "",
        "nlm_auth_ok": p_auth.returncode == 0,
        "cleaned_old_copies": cleaned,
        "clean_errors": clean_errors,
        "note": "Restart Claude Desktop / other agents once so they pick up the new UV_TOOL_DIR User env vars." if cs.OS == "windows" else "Done.",
    }, ensure_ascii=False, indent=1))


# ---------- Sync-only Chrome for Chrome DevTools MCP ----------
def find_chrome(cs):
    """Google Chrome's executable on this OS (None if not found)."""
    if cs.OS == "windows":
        c = [os.path.join(os.environ.get(e, ""), "Google", "Chrome", "Application", "chrome.exe")
             for e in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA") if os.environ.get(e)]
    elif cs.OS == "macos":
        c = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             os.path.expanduser("~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")]
    else:
        c = [shutil.which(n) for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    return next((x for x in c if x and os.path.exists(x)), None)


def devtools_up(port):
    import urllib.request
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=2) as r: return json.loads(r.read().decode("utf-8"))
    except Exception: return None


def profile_open(cs, prof):
    """Is a Chrome using this profile folder?"""
    if cs.OS == "windows": return os.path.exists(os.path.join(prof, "lockfile"))
    try: return cs.pid_alive(int(os.readlink(os.path.join(prof, "SingletonLock")).rsplit("-", 1)[1]))
    except (OSError, ValueError, IndexError): return False


def write_sync_chrome_launcher(cs, root, port):
    """Double-click launcher fallback for agents that terminate child processes when a command ends."""
    me, py = os.path.abspath(cs.__file__), sys.executable
    if cs.OS == "windows":
        path = os.path.join(root, "sync", "start-sync-chrome.cmd")
        body = (f'@echo off\r\nchcp 65001 >nul\r\nrem notebooklm-chat-sync: start the sync-only Chrome (port {port}). Stop it with: '
                f'"{py}" "{me}" sync-chrome --port {port} --stop --root "{root}"\r\n'
                f'"{py}" "{me}" sync-chrome --port {port} --root "{root}"\r\ntimeout /t 8\r\n')
    else:
        path = os.path.join(root, "sync", "start-sync-chrome" + (".command" if cs.OS == "macos" else ".sh"))
        body = f'#!/bin/sh\n# notebooklm-chat-sync: start the sync-only Chrome (port {port})\n"{py}" "{me}" sync-chrome --port {port} --root "{root}"\n'
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh: fh.write(body)
    if cs.OS != "windows": os.chmod(path, 0o755)
    return path


def close_chrome(cs, pid, p=None):
    """Ask Chrome to close cleanly so cookies are flushed; force-kill only after 8 seconds."""
    if cs.OS == "windows": subprocess.run(["taskkill", "/PID", str(pid)], capture_output=True)
    else:
        try: os.kill(pid, 15)
        except ProcessLookupError: pass
    for _ in range(32):
        if (p.poll() is not None) if p else not cs.pid_alive(pid): return
        time.sleep(0.25)
    if cs.OS == "windows": subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    else:
        try: os.kill(pid, 9)
        except ProcessLookupError: pass


def hold_chrome(cs, p, pidf, minutes):
    """Keep sync-chrome alive until closed, --stop, timeout, or command termination."""
    end, why = time.time() + minutes * 60, "Chrome was closed"
    try:
        while p.poll() is None:
            if ENDED: why = "this command was stopped"; break
            if time.time() > end: why = f"the time is up ({minutes} minutes)"; break
            time.sleep(0.5)
    finally:
        if p.poll() is None: close_chrome(cs, p.pid, p)
        try:
            with open(pidf) as fh: mine = fh.read().strip() == str(p.pid)
            if mine: os.remove(pidf)
        except OSError: pass
        print("SYNC CHROME ENDED:", why, flush=True)


def sync_chrome(cs):
    """Manage a sync-only Chrome profile on 127.0.0.1 for Chrome DevTools MCP (--hold / --mcp-config / --status / --stop)."""
    root = cs.ROOT or cs.default_new_root(); port = int(cs.arg("--port") or cs.policy(root).get("sync_chrome_port") or 9222)
    prof = os.path.join(root, "chrome-sync-profile"); pidf = os.path.join(root, "scratch", "sync-chrome.pid")
    if "--status" in sys.argv:
        up = devtools_up(port)
        return print(json.dumps({"running": bool(up), "port": port, "browser": (up or {}).get("Browser"), "profile": prof,
                                 "profile_open": profile_open(cs, prof),
                                 "note": "running: a sync Chrome answers on this port (modes 1 and 2). profile_open: some Chrome has the "
                                         "sync profile open, also when the MCP server started it (mode 3, which uses no port)"}, ensure_ascii=False, indent=1))
    if "--stop" in sys.argv:
        if not os.path.exists(pidf): return print(json.dumps({"stopped": False, "reason": "no sync-chrome.pid (not started by sync-chrome)"}))
        with open(pidf) as fh: pid = int(fh.read().strip() or 0)
        close_chrome(cs, pid)
        try: os.remove(pidf)
        except FileNotFoundError: pass
        return print(json.dumps({"stopped": True, "pid": pid, "devtools_still_up": bool(devtools_up(port))}))
    if "--mcp-config" in sys.argv:
        args = ["-y", cs.CHROME_DEVTOOLS_MCP, f"--userDataDir={prof}"]
        if cs.OS != "windows": args += ["--ignoreDefaultChromeArg=--use-mock-keychain", "--ignoreDefaultChromeArg=--password-store=basic"]
        return print(json.dumps({
            "mcp_server": {"command": "npx", "args": ["-y", cs.CHROME_DEVTOOLS_MCP, f"--browser-url=http://127.0.0.1:{port}"]},
            "profile": prof,
            "how": "after the user agrees, add this as the chrome-devtools MCP server in the agent (replacing --userDataDir / --autoConnect), "
                   "then reload MCP servers",
            "each_run": ["sync-chrome --hold   (leave it running, do not wait for it to end)", "sync-chrome --status   (until running is true)",
                         "fetch and download every source", "sync-chrome --stop"],
            "first_time": "the user signs in to the AI sites in the window --hold opens, once",
            "port": f"{port}; to use another one every time, put \"sync_chrome_port\" in policy.json",
            "fallback_mode_3": {"when": "only if the agent cannot leave a command running: the MCP server starts the Chrome itself",
            "mcp_server": {"command": "npx", "args": args},
            "first_time": "if this profile is not signed in yet, the user signs in to the AI sites in the window it opens. "
                          "If a site refuses to sign in there (some refuse browsers driven by automation), the user signs in "
                          "once with the launcher instead (sync-chrome --launcher-only), closes that window, and uses this mode "
                          "from then on. Never work around a site's sign-in check.",
            "conflict": "do not run the launcher's Chrome at the same time: one profile can be open in only one Chrome"},
        }, ensure_ascii=False, indent=1))
    launcher = write_sync_chrome_launcher(cs, root, port)
    if "--launcher-only" in sys.argv:
        return print(json.dumps({"launcher": launcher, "port": port, "profile": prof,
                                 "next": "the user double-clicks the launcher (or runs it in a normal terminal) and, the first time, signs in "
                                         "to the AI sites in the Chrome window it opens; then check with: sync-chrome --port %d" % port}, ensure_ascii=False, indent=1))
    up = devtools_up(port)
    if up:
        return print(json.dumps({"running": True, "launcher": launcher, "port": port, "browser": up.get("Browser"), "profile": prof,
                                 "mcp_args": [cs.CHROME_DEVTOOLS_MCP, f"--browser-url=http://127.0.0.1:{port}"]}, indent=1))
    hold = "--hold" in sys.argv
    if profile_open(cs, prof):
        sys.exit("STOP: another Chrome has the sync profile open, but not on this port: probably mode 3 (the MCP server started it) or another --port. "
                 "Ask the user to close that Chrome window, then run this again. Nothing was started.")
    exe = cs.arg("--chrome") or find_chrome(cs)
    if not exe: sys.exit("STOP: Google Chrome not found. Pass --chrome <path to chrome executable>.")
    os.makedirs(prof, exist_ok=True); os.makedirs(os.path.dirname(pidf), exist_ok=True)
    cmdl = [exe, f"--remote-debugging-port={port}", "--remote-debugging-address=127.0.0.1", f"--user-data-dir={prof}",
            "--no-first-run", "--no-default-browser-check", "https://gemini.google.com/app"]
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if hold:
        import signal
        for s in ("SIGTERM", "SIGINT", "SIGBREAK"):
            if hasattr(signal, s): signal.signal(getattr(signal, s), lambda *_: ENDED.append(1))
    if hold: p = subprocess.Popen(cmdl, **kw)
    elif cs.OS == "windows":
        try: p = subprocess.Popen(cmdl, creationflags=0x8 | 0x200 | 0x01000000, **kw)
        except OSError: p = subprocess.Popen(cmdl, creationflags=0x8 | 0x200, **kw)
    else: p = subprocess.Popen(cmdl, start_new_session=True, **kw)
    with open(pidf, "w") as fh: fh.write(str(p.pid))
    for _ in range(30):
        up = devtools_up(port)
        if up or ENDED or (hold and p.poll() is not None): break
        time.sleep(0.5)
    print(json.dumps({"running": bool(up), "pid": p.pid, "port": port, "browser": (up or {}).get("Browser"), "profile": prof,
                      "mcp_args": [cs.CHROME_DEVTOOLS_MCP, f"--browser-url=http://127.0.0.1:{port}"],
                      "launcher": launcher, **({"hold": "this command keeps running on purpose; do not wait for it to end. Go on with other commands, "
                                 f"and run `sync-chrome --port {port} --stop` when the sync is finished"} if hold else {
                      "check_survival": "run `sync-chrome --port %d` again as a SEPARATE command: if it does not say running, "
                                        "this agent closes programs it started when the command ends (tested: Antigravity on Windows) "
                                        "-> use `sync-chrome --hold` instead, left running while the sync lasts" % port}),
                      "first_time": "the user signs in to gemini.google.com / chatgpt.com / claude.ai in THIS window themselves, once",
                      "security": "while it runs, any program on this computer can control this Chrome: use it only for syncing, "
                                  "and stop it afterwards (sync-chrome --stop)"}, ensure_ascii=False, indent=1), flush=True)
    if hold: hold_chrome(cs, p, pidf, int(cs.arg("--minutes") or 120))


# ---------- Mode B Multi-PC shared state (Private Git Repo) ----------
def local_cfg_path(cs, root):
    return os.path.join(cs.paths(root)["sync"], "local_config.json")


def read_local_cfg(cs, root):
    p = local_cfg_path(cs, root)
    try: return cs.lj(p) if os.path.exists(p) else {}
    except Exception: return {}


def write_local_cfg(cs, root, cfg):
    p = local_cfg_path(cs, root); os.makedirs(os.path.dirname(p), exist_ok=True)
    cs.dj(cfg, p, indent=1)


def run_git(repo, *args):
    p = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def resolve_state_repo(cs, files, root):
    repo = files[0] if files else read_local_cfg(cs, root).get("shared_state_repo")
    if not repo:
        sys.exit("STOP: give the path to your Private Git Repo (e.g. state-pull D:/Data/Antigravity-Backup). "
                 "Once linked, later state-pull / state-push commands remember it automatically.")
    return os.path.abspath(repo)


def state_health(cs, root):
    """Offline drift check for doctor(): detect unpushed local ledger edits or newer shared state in local repo clone."""
    cfg = read_local_cfg(cs, root)
    repo = cfg.get("shared_state_repo")
    if not repo: return {}
    out = {
        "shared_state_repo": repo,
        "note_shared_state": ("Multi-PC shared ledger enabled: run `chat_sync.py state-pull` before syncing "
                              "and `chat_sync.py state-push` after upload / assign / delete-pending."),
    }
    ledger_p = cs.paths(root)["ledger"]
    last_sha = cfg.get("last_synced_ledger_sha256")
    loc_sha = cs.file_sha256(ledger_p) if os.path.exists(ledger_p) else None
    rem_ledger = os.path.join(repo, "state", "uploaded_ledger.json")
    rem_meta_p = os.path.join(repo, "state", "state_meta.json")
    rem_sha = cs.file_sha256(rem_ledger) if os.path.exists(rem_ledger) else None
    if loc_sha and last_sha and loc_sha != last_sha:
        out["warn_state_unpushed"] = (
            "Local ledger has changes not pushed to shared_state_repo yet. "
            "Run `python chat_sync.py state-push` so your other PC gets the latest entries."
        )
    if rem_sha and loc_sha and rem_sha != loc_sha and (not last_sha or rem_sha != last_sha):
        meta = cs.lj(rem_meta_p) if os.path.exists(rem_meta_p) else {}
        out["fix_state_pull"] = (
            f"Shared state in {os.path.join(repo, 'state')} is newer than this machine's last pull "
            f"(from {meta.get('host') or 'another PC'} @ {meta.get('updated_at') or 'unknown'}). "
            "Run `python chat_sync.py state-pull` before plan/upload."
        )
    return out


def state_pull(cs, files, root):
    """Mode B multi-PC sync — pull shared uploaded_ledger.json & policy.json from a Private Git Repo."""
    repo = resolve_state_repo(cs, files, root)
    use_git = "--no-git" not in sys.argv
    if use_git:
        if not os.path.isdir(os.path.join(repo, ".git")):
            sys.exit(f"STOP: {repo} is not a git repository. Clone your Private Git Repo first.")
        rc, remotes = run_git(repo, "remote")
        rc_u, _ = run_git(repo, "rev-parse", "--verify", "@{u}") if (rc == 0 and remotes.strip()) else (1, "")
        if rc_u == 0:
            rc, out = run_git(repo, "pull", "--rebase", "--autostash")
            if rc != 0: sys.exit(f"STOP: git pull --rebase failed:\n{out.strip()}")
            print("GIT PULL OK")
    st_dir = os.path.join(repo, "state")
    rem_ledger = os.path.join(st_dir, "uploaded_ledger.json")
    rem_policy = os.path.join(st_dir, "policy.json")
    rem_meta_p = os.path.join(st_dir, "state_meta.json")
    if not os.path.exists(rem_ledger):
        sys.exit(f"STOP: no shared ledger found at {rem_ledger}.\n"
                 "  - Mode B (direct NotebookLM sync on multiple PCs): run `python chat_sync.py state-push <repo>` on your primary PC first.\n"
                 "  - Mode A (backup-only PC for Antigravity chats): you do NOT need a ledger — just run `python antigravity_sync.py export <repo> --git-push`.")
    rem_L = cs.lj(rem_ledger)
    rem_sha = cs.file_sha256(rem_ledger)
    meta = cs.lj(rem_meta_p) if os.path.exists(rem_meta_p) else {}
    P = cs.paths(root)
    for k in ("exports", "scratch", "sync", "md"): os.makedirs(P[k], exist_ok=True)
    os.makedirs(os.path.dirname(P["ledger"]), exist_ok=True)
    cfg = read_local_cfg(cs, root)
    if os.path.exists(P["ledger"]):
        loc_sha = cs.file_sha256(P["ledger"])
        if loc_sha != rem_sha:
            if "--force" not in sys.argv:
                last_sha = cfg.get("last_synced_ledger_sha256")
                if last_sha and loc_sha != last_sha:
                    sys.exit("STOP: local ledger has unpushed changes since your last sync. "
                             "Run `state-push` first, or pass --force to overwrite local with remote. Nothing was changed.")
                if not last_sha:
                    loc_L = cs.lj(P["ledger"])
                    if len(loc_L.get("conversations", [])) > len(rem_L.get("conversations", [])) or (loc_L.get("updated_at", "") > rem_L.get("updated_at", "")):
                        sys.exit("STOP: existing local ledger looks newer or larger than remote state. "
                                 "Run `state-push` first, or pass --force to overwrite local with remote. Nothing was changed.")
            bak = P["ledger"][:-5] + datetime.datetime.now().strftime(".bak_before_pull_%Y%m%d_%H%M%S.json")
            shutil.copy2(P["ledger"], bak)
            print("BACKUP local ledger ->", bak)
    src_dir = os.path.dirname(os.path.abspath(cs.__file__))
    if os.path.normcase(src_dir) != os.path.normcase(os.path.abspath(P["sync"])):
        st = cs.scripts_state(src_dir, P["sync"])
        if st["state"] in ("missing", "outdated"):
            for f in cs.scripts_of(src_dir): shutil.copy2(os.path.join(src_dir, f), os.path.join(P["sync"], f))
            print("COPIED scripts ->", P["sync"])
    tmp = P["ledger"] + ".tmp"
    shutil.copy2(rem_ledger, tmp); os.replace(tmp, P["ledger"])
    if os.path.exists(rem_policy):
        pol_p = os.path.join(P["sync"], "policy.json")
        loc_pol = cs.lj(pol_p) if os.path.exists(pol_p) else {}
        merged = dict(cs.lj(rem_policy))
        merged["storage_root"] = loc_pol.get("storage_root") or root
        if "sync_chrome_port" in loc_pol: merged["sync_chrome_port"] = loc_pol["sync_chrome_port"]
        cs.dj(merged, pol_p, indent=1)
    cfg.update({"shared_state_repo": repo, "last_synced_state_at": meta.get("updated_at") or cs.now(),
                "last_synced_host": meta.get("host") or "", "last_synced_ledger_sha256": rem_sha})
    write_local_cfg(cs, root, cfg)
    cs.save_global_root(root)
    n = len(rem_L.get("conversations", []))
    print(f"STATE-PULL OK {n} entries (from {meta.get('host') or 'unknown'} @ {meta.get('updated_at') or rem_L.get('updated_at', '')}) -> {root}")


def state_push(cs, files, root):
    """Mode B multi-PC sync — push local uploaded_ledger.json & sanitized policy.json to a Private Git Repo."""
    P = cs.paths(root)
    if not os.path.exists(P["ledger"]):
        sys.exit(f"STOP: no local ledger found at {P['ledger']}. Nothing to push.")
    repo = resolve_state_repo(cs, files, root)
    use_git = "--no-git" not in sys.argv
    has_remote, rc_u, remotes = False, 1, ""
    if use_git:
        if not os.path.isdir(os.path.join(repo, ".git")):
            sys.exit(f"STOP: {repo} is not a git repository. Initialize or clone your Private Git Repo first.")
        rc, remotes = run_git(repo, "remote")
        has_remote = rc == 0 and bool(remotes.strip())
        rc_u, _ = run_git(repo, "rev-parse", "--verify", "@{u}") if has_remote else (1, "")
        if has_remote and rc_u == 0:
            rc, out = run_git(repo, "pull", "--rebase", "--autostash")
            if rc != 0: sys.exit(f"STOP: git pull --rebase failed:\n{out.strip()}")
    st_dir = os.path.join(repo, "state"); os.makedirs(st_dir, exist_ok=True)
    rem_ledger = os.path.join(st_dir, "uploaded_ledger.json")
    rem_policy = os.path.join(st_dir, "policy.json")
    rem_meta_p = os.path.join(st_dir, "state_meta.json")
    loc_sha = cs.file_sha256(P["ledger"])
    cfg = read_local_cfg(cs, root)
    if os.path.exists(rem_ledger) and "--force" not in sys.argv:
        rem_sha = cs.file_sha256(rem_ledger)
        last_sha = cfg.get("last_synced_ledger_sha256")
        if rem_sha != loc_sha and rem_sha != last_sha:
            meta = cs.lj(rem_meta_p) if os.path.exists(rem_meta_p) else {}
            sys.exit(f"STOP: remote ledger in {st_dir} was updated by {meta.get('host') or 'another PC'} "
                     f"at {meta.get('updated_at') or 'unknown'} since your last state-pull. "
                     "Run `state-pull` first (or reconcile), or pass --force if you intentionally want to overwrite remote.")
    L = cs.lj(P["ledger"]); n = len(L.get("conversations", []))
    tmp = rem_ledger + ".tmp"; shutil.copy2(P["ledger"], tmp); os.replace(tmp, rem_ledger)
    pol_p = os.path.join(P["sync"], "policy.json")
    if os.path.exists(pol_p):
        pol = dict(cs.lj(pol_p))
        for k in ("storage_root", "sync_chrome_port"): pol.pop(k, None)
        cs.dj(pol, rem_policy, indent=1)
    host = cs.arg("--host") or platform.node() or "unknown"; ts = cs.now()
    cs.dj({"host": host, "updated_at": ts, "entries": n, "ledger_sha256": loc_sha}, rem_meta_p, indent=1)
    if use_git:
        run_git(repo, "add", "state")
        rc, st = run_git(repo, "status", "--porcelain", "--", "state")
        if not st.strip():
            print("GIT: state unchanged")
        else:
            rc, out = run_git(repo, "commit", "-m", f"state({host}): update ledger ({n} entries)")
            if rc != 0: sys.exit(f"STOP: git commit failed:\n{out.strip()}")
            print(f"GIT COMMIT OK ({n} entries)")
        if has_remote:
            push_args = ("push",) if rc_u == 0 else ("push", "-u", remotes.strip().splitlines()[0], "HEAD")
            rc, out = run_git(repo, *push_args)
            if rc != 0: sys.exit(f"STOP: git push failed:\n{out.strip()}")
            print("GIT PUSH OK")
    cfg.update({"shared_state_repo": repo, "last_synced_state_at": ts,
                "last_synced_host": host, "last_synced_ledger_sha256": loc_sha})
    write_local_cfg(cs, root, cfg)
    print(f"STATE-PUSH OK {n} entries -> {st_dir} (host={host})")

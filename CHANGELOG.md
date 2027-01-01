# Changelog

Newest first. Earlier versions: [Releases](https://github.com/ohpargsohp/notebooklm-chat-sync/releases).

## v4.3.4 — Security Hardening, Verified Releases & Antigravity ChatGPT

Hardens local security checks and release verification, and promotes Google Antigravity ChatGPT support to verified.

### New
- **`SECURITY.md` and Private Vulnerability Reporting:** documents supported versions, security model, and private reporting through GitHub Security Advisories.
- **Release SBOM and Build Provenance Attestation:** releases now include a CycloneDX 1.5 SBOM (`sbom.cdx.json`) alongside `notebooklm-chat-sync.zip`, plus GitHub Build Provenance Attestations verifiable with `gh attestation verify`.
- **`doctor` warns on outdated `nlm` (`warn_nlm_outdated`):** flags `notebooklm-mcp-cli` older than `0.21.5` with the upgrade command (respecting Windows MSIX redirection).
- **`doctor` warns on broad data-folder permissions (`warn_root_permissions`):** detects when `<root>` is accessible to other local accounts (`icacls` on Windows, mode bits on macOS/Linux) and prints the command to lock it down.

### Changed
- **Pinned `chrome-devtools-mcp@1.17.0`:** `sync-chrome --mcp-config`, `sync-chrome`, and local platform docs now pin the tested `1.17.0` release instead of pulling `@latest` unverified on every run.
- **`delete-pending --yes` deletes only what the user saw:** mirrors `leftovers` by recording the exact source IDs printed by `pending` or dry-run `delete-pending`. Any newer pending source added later is left untouched until shown and confirmed.
- **Google Antigravity ChatGPT support updated to ✅:** confirmed with real ChatGPT uploads using the v4.3.3 browser script (replacement shares the exact same verified code path as Claude and Gemini).
- **Terms of service reminder** added to `README.md` and `README-TW.md`.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

## v4.3.3 — Reports You Can Safely Share

Preparation for more users: if something breaks on your side, you can now report it without showing your chats.

### New
- **A report that is safe to post in a public issue.** Ask your agent for it, or type `__clReport()` (Claude), `__gptReport()` (ChatGPT) or `__gemReport()` (Gemini) in the browser Console. It holds the version, the checks, the counts and your browser, but no chat titles, text, account or IDs.
- **Two issue forms:** "a site changed or the self-test failed" and "it works / does not work on my platform".

### Changed
- **The checks of the self-test no longer contain chat titles.** They say "chat 1" and "text of 12 characters" instead. The separate `sample`, with a real title and the start of one chat, is still there for your own comparison. Do not post it.
- `doctor` lists interrupted background jobs of the last 7 days only.

### For contributors
- Releases are built and published by a GitHub Actions workflow that a person starts by hand. It runs all tests again on the commit it packs.
- The layout of the browser scripts is checked in CI.

### Update
```
npx skills add ohpargsohp/notebooklm-chat-sync -g -a antigravity --copy
```
Then tell your agent: *"Check that the sync scripts are up to date."* Your ledger and settings are kept. For Claude Desktop, upload `notebooklm-chat-sync.zip` in the Skills settings.

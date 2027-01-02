# Security Policy

## Supported Versions

Security fixes are released on the latest `5.x` version.

| Version | Supported |
| :--- | :---: |
| `5.x` (latest) | ✅ |
| `< 5.0` | ❌ |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues.

Use GitHub's **Private vulnerability reporting** instead:
1. Open the repository's **Security** tab → **Advisories** → **Report a vulnerability**.
2. Describe the issue, affected version, and reproduction steps.
3. **Never include real chat contents, chat titles, account emails, or browser cookies** in a report.

## Security Model and Operational Notes

- **No sync server:** All scripts are plain text and run locally under your OS account. See the "Privacy and safety" table in [README.md](README.md) for what leaves your computer at each step.
- **Local data folder permissions:** Your data root (`<root>`, chosen on first setup — e.g. `D:\NotebookLM-Chat-Sync` or `~/NotebookLM-Chat-Sync`, remembered in `~/.notebooklm-chat-sync/config.json`) stores chat exports, the upload ledger, and the sync-only Chrome profile. On a shared computer, restrict folder permissions to your own user account (`chat_sync.py doctor` warns when other local accounts have access).
- **Sync-only Chrome debugging port:** `sync-chrome` binds remote debugging to `127.0.0.1` only. While it runs, local processes under your user can control that browser profile — use that profile only for syncing and stop it afterwards (`sync-chrome --stop`).
- **External tools:**
  - Keep [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) (`nlm`) at **0.21.5 or newer** (`doctor` warns if it is older).
  - `sync-chrome --mcp-config` pins `chrome-devtools-mcp@1.17.0` instead of pulling `@latest` unverified on every launch.
- **Deep SBOM & CVE scanning (release + local):**
  - Every GitHub Release (`v5.0.1+`) drills down into the full transitive dependency trees of `notebooklm-mcp-cli`, `openpyxl`, and the bundled third-party packages inside `chrome-devtools-mcp` (`THIRD_PARTY_NOTICES` / `bundled-packages.json`), queries **OSV.dev** for known CVEs across all resolved packages, and publishes both **`sbom.cdx.json`** (CycloneDX 1.5 with `dependencies` + `vulnerabilities`) and a 4-sheet **`sbom.xlsx`** (`Overview`, `Vulnerabilities (CVE)`, `Components (All)`, `Bundled Files`).
  - Run `python chat_sync.py sbom` (`--offline` to skip network checks) on your own computer to run the exact same deep drill-down and OSV.dev CVE scan against your actually installed `nlm`, `openpyxl`, pinned `chrome-devtools-mcp`, and local scripts (`sbom-local.cdx.json` + `sbom-local.xlsx`).
- **Verified releases:** Every GitHub release is built in GitHub Actions with SHA-256 digests and GitHub Build Provenance Attestations. Verify a downloaded zip with:

```bash
gh attestation verify notebooklm-chat-sync.zip --repo ohpargsohp/notebooklm-chat-sync
```

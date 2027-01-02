# Security Policy

## Supported Versions

Security fixes are released on the latest `4.x` version.

| Version | Supported |
| :--- | :---: |
| `4.x` (latest) | ✅ |
| `< 4.0` | ❌ |

## Reporting a Vulnerability

Please **do not** report security vulnerabilities through public GitHub issues.

Use GitHub's **Private vulnerability reporting** instead:
1. Open the repository's **Security** tab → **Advisories** → **Report a vulnerability**.
2. Describe the issue, affected version, and reproduction steps.
3. **Never include real chat contents, chat titles, account emails, or browser cookies** in a report.

## Security Model and Operational Notes

- **No sync server:** All scripts are plain text and run locally under your OS account. See the "Privacy and safety" table in [README.md](README.md) for what leaves your computer at each step.
- **Local data folder permissions:** Your data root (`<root>`, e.g. `D:\Data\Claude` or `~/Data/Claude`) stores chat exports, the upload ledger, and the sync-only Chrome profile. On a shared computer, restrict folder permissions to your own user account (`claude_sync.py doctor` warns when other local accounts have access).
- **Sync-only Chrome debugging port:** `sync-chrome` binds remote debugging to `127.0.0.1` only. While it runs, local processes under your user can control that browser profile — use that profile only for syncing and stop it afterwards (`sync-chrome --stop`).
- **External tools:**
  - Keep [`notebooklm-mcp-cli`](https://github.com/jacob-bd/notebooklm-mcp-cli) (`nlm`) at **0.21.5 or newer** (`doctor` warns if it is older).
  - `sync-chrome --mcp-config` pins `chrome-devtools-mcp@1.17.0` instead of pulling `@latest` unverified on every launch.
- **Local environment SBOM:** Because `nlm` (`notebooklm-mcp-cli`) and `openpyxl` are installed separately on each user's computer, run `python claude_sync.py sbom` (starting with `v4.3.7`) to generate a machine-accurate `sbom-local.cdx.json` and 4-sheet `sbom-local.xlsx` covering every transitive package installed inside your local `nlm` environment, `openpyxl`, pinned `chrome-devtools-mcp`, and local sync script SHA-256 digests.
- **Verified releases:** Starting with `v4.3.4`, every GitHub release is built in GitHub Actions, ships a machine-readable CycloneDX SBOM (`sbom.cdx.json`), a human-readable Excel SBOM (`sbom.xlsx`, starting with `v4.3.6`), and SHA-256 digests, plus GitHub Build Provenance Attestations. Verify a downloaded zip with:

```bash
gh attestation verify notebooklm-chat-sync.zip --repo ohpargsohp/notebooklm-chat-sync
```

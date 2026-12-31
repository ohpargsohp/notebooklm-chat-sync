# Changelog

Newest first. Earlier versions: [Releases](https://github.com/ohpargsohp/notebooklm-chat-sync/releases).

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

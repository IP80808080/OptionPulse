---
description: Add an entry under CHANGELOG [Unreleased]
argument-hint: added|changed|fixed <description>
allowed-tools: Read, Edit
---
Add to `docs/CHANGELOG.md` under `[Unreleased]`: **$ARGUMENTS**
- Right subsection (✨ Added / 🔧 Changed / 🐛 Fixed).
- For 🔧 Changed, phrase as before→after.
- Link any ADR or PRB id involved.
Do not bump the version here — that happens at `/release`.

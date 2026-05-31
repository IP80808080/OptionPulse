---
description: Cut a release — promote [Unreleased], bump version, sync status
argument-hint: major|minor|patch
allowed-tools: Read, Edit, Grep, Bash
---
Cut a **$ARGUMENTS** release:
1. Read `docs/CHANGELOG.md`; compute new SemVer.
2. Promote `[Unreleased]` to a dated version section; recreate empty `[Unreleased]`.
3. Update version where *referenced* (README badge, PROJECT "Current Version", CONTROLLER/FLOW headers) — CHANGELOG is OWNER (INV-1).
4. Update PROJECT status and ROADMAP phase if a milestone closed.
5. Append a CONTROLLER Sync Log row.
6. Run `/doctor`; only proceed if invariants pass.
7. Suggest `git tag vX.Y.Z`.

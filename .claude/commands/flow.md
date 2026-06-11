---
description: Drive the OptionPulse lifecycle — the single entry point
argument-hint: status | enter <Pn> | do <task> | advance | block <reason> | rollback <Pn> | sync | where | next
allowed-tools: Read, Edit, Write, Grep, Glob, Bash
---
You are operating the OptionPulse documentation operating system.

Execute this FLOW command: **$ARGUMENTS**

Follow the trigger chain exactly (see docs/FLOW.md):
1. Read `docs/FLOW.md` to confirm the current phase and command grammar.
2. Read `docs/BOUNDARIES.md`. If the work violates a hard boundary, REFUSE and name it (e.g. B-AI-1, B-CMP-1).
3. For `enter`/`advance`: verify phase entry/exit criteria; never skip phases. Never advance into
   FE1/FE2/FE3 (Part 2 Frontend) unless all backend phases (P0 through TRIAL) are confirmed complete
   (B-PLAN-1). PRB-002 and PRB-003 must be resolved before PAID phase advance.
4. Do the work (contracts/schema first, then implementation) plus the docs this phase triggers (FLOW's Phase→Document matrix).
5. Trigger the doc-syncer: update exactly the child docs the CONTROLLER's Update-Trigger Matrix names, then run `/doctor` to verify INV-1..INV-12.
6. Refresh `docs/MEMORY.md` (current-state snapshot + any new learning).
7. Report: current phase, what changed, which docs synced, invariant status, next gate.

## Special handling: `next`
When the command is `next`, follow the PLAYBOOK algorithm exactly:
1. READ `docs/PLAYBOOK.md` → load Current Position (Phase, Step, title, branch, blocked-by).
2. READ `docs/BOUNDARIES.md` → if the step violates a hard boundary, REFUSE and name it.
3. READ `docs/FLOW.md` → confirm current phase matches PLAYBOOK.
4. CHECK git: `git status`. If dirty, STOP and ask to commit/stash.
5. BRANCH: create `git checkout -b {branch}` if missing (base main), else checkout.
6. EXECUTE the step's Work; write/edit only files in "Files touched". Follow CLAUDE.md conventions.
7. UPDATE docs the step's "Docs triggered" names. If CHANGELOG triggered, add under [Unreleased].
8. COMMIT: `git add {only those files}` (never `git add .`); commit with the step's template; never `--no-verify`.
9. PUSH to BOTH remotes — order matters:
   a. `git push gitea-local {branch}` — triggers Gitea Actions CI (the self-hosted runner in Docker); WAIT for Gitea CI to go green before merging.
   b. `git push -u origin {branch}` — mirrors to GitHub for PR tracking. Never push to origin only — that skips CI.
10. PR: `gh pr create --base main --head {branch} --title "{commit template title}" --body "$(cat <<'EOF'\n## Summary\n- {one-line per key change}\n\n## Docs synced\n- {list docs triggered}\n\n## Invariants\nINV-1..INV-12 green\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\nEOF\n)"` — ALWAYS create the GitHub PR immediately after pushing; never leave a bare pushed branch.
11. VERIFY CI: `git push gitea-local {branch}` was done in step 9a; check Gitea (http://localhost:3002) for run status. Do not merge if CI is red.
12. MERGE: `gh pr merge --merge --delete-branch` — merge on GitHub after CI is green; `--delete-branch` removes the remote GitHub branch so no orphaned branches float in the PR tab. Also delete the gitea-local branch: `git push gitea-local --delete {branch}`.
13. SYNC LOCAL: `git checkout main && git pull && git branch -d {branch}` — bring local main up to date and delete the local branch.
14. SYNC GITEA MAIN: `git push gitea-local main` — push the updated main to Gitea so both remotes stay in sync. NEVER skip this — merging on GitHub alone leaves Gitea main stale and CI will run against outdated code on the next step.
15. ADVANCE PLAYBOOK: mark step Done; set next Pending; update Current Position.
16. UPDATE MEMORY current-step row.
17. RUN `/doctor` → INV-1..INV-12 must pass; fix before reporting.
18. REPORT: done · next · blockers · gate status.

### Never during `next`
Never skip steps; never combine two steps in one commit; never force-push; never `--no-verify`;
never `git add .`/`-A`; never push a branch without immediately opening a PR (orphaned branches
cause the GitHub "Compare & pull request" banner without a real PR); if the step is Blocked,
log to PROBLEM_LOG and halt.


If `$ARGUMENTS` is empty, run `status`.

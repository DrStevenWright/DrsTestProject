---
name: sync-xr-project
description: Carry shared changes from DrsXrTestProject over to DrsXrProject (config, .gitignore/.gitattributes, shared CLAUDE.md/README/GitWorkflow text, submodule pointers), or check the two projects for drift. Use whenever the user asks to propagate, port, carry over, mirror or sync changes to DrsXrProject, to bring DrsXrProject up to date or in step with the test project, or to check or diff the two projects, including for a given commit range, PR or date.
---

# Sync DrsXrTestProject → DrsXrProject

DrsXrProject is a separate UE 5.8 project created from DrsXrTestProject without the test tooling. The two share config, docs and submodules, and their docs are word-for-word identical except where a project genuinely differs. Shared changes land in the test project first and are carried over by hand. The aim is for DrsXrProject to match the test project's **committed** state, apart from the expected differences in [`rules.json`](rules.json).

## How it works

[`scripts/compare.py`](scripts/compare.py) reads both projects' `HEAD` trees, never their working trees. It renames `DrsXrTestProject` to `DrsXrProject` (paths and text), and removes the expected differences: skipped paths, identity values, test-only lines. Whatever is left is drift. It also compares the three submodule pointers. It labels each drifting file from history:

- **CARRY:** the test project changed it in range, and DrsXrProject didn't.
- **ASK:** DrsXrProject changed it itself, both projects changed it, or it is older drift.

The default range starts at the last sync. That is the newest DrsXrProject commit with a `Synced-From: DrsXrTestProject@<sha>` trailer. With no trailer yet, the script proposes the last test-project commit before DrsXrProject was created and marks it `PROPOSED`. Confirm that start point with the user before acting on its labels.

Run it from the test project's root (`--xr` if DrsXrProject is not its sibling):

```
python -I .claude/skills/sync-xr-project/scripts/compare.py [--from SHA | --since DATE | --pr N] [--to REV] [-v]
```

Its output is short: one line each for the range, pointers out of step and the counts, plus a diff per drifting file. `-v` adds the commits, uncommitted, in-step and skipped files.

## Modes

- **Check** ("check", "diff", "drift"): run the script and report. Change nothing.
- **Sync** (default): make DrsXrProject match. Carry every drifting hunk, subject to the steps below.
- **Range**: `--from <sha>` (exclusive), `--since <date>`, or `--pr <n>`. A PR is squash-merged, so it is a single commit. Carry only the hunks those commits introduced. Check each one against `git show <commit> -- <file>`. Leave other drift alone and list it.

## Steps

1. Run the script. If DrsXrProject has uncommitted changes in a file you would touch, stop and ask.
2. Read the submodule pointers:
   - **behind**: carry the bump.
   - **ahead**: report it and touch nothing.
   - **diverged**, or a commit the test project never pointed at: report it, propose the nearest earlier test-project pointer, and ask.
   - **unknown**: fetch inside the test project's submodule and run again.
3. Sort every hunk, file and pointer into **carry**, **skip** or **ask**:
   - **Carry:** shared config (`DefaultEngine.ini`, `DefaultInput.ini`, `DefaultDeviceProfiles.ini`, `Android/AndroidEngine.ini`, other shared `Config/*.ini`); `.gitignore`, `.gitattributes` and `.gitmodules`; the shared text of `CLAUDE.md`, `README.md` and `Docs/GitWorkflow.md`; `Source/` module files; submodule bumps.
   - **Skip:** MCP tooling, `.claude/`, `UETestTool.ini`, and project identity (`ProjectID`, `SecurityToken`, `com.drs.xrtest`, names, descriptions).
   - **Ask:** anything the script labels ASK; a file that exists in only one project; a hunk that mixes shared and test-only text; anything unclear.
4. Show the sorted plan and wait for a yes. In check mode, stop here.
5. Apply the carried changes to DrsXrProject, and leave them **unstaged**:
   - **Text:** edit the files to match the script's `expected` side for each carried hunk. Keep each file's own line endings. Never apply DrsXrProject-only identity text from the test project.
   - **Submodule bump:** `git -C <DrsXrProject>/<submodule> fetch`, then `checkout <sha>`. Never `git add`, `git apply --index` or `--3way`.
6. Run the script again with `--worktree`, which reads DrsXrProject's uncommitted files, and confirm that the carried drift is gone.
7. Report in a few lines, without repeating the script's output or listing skipped files:
   - what was carried
   - anything you skipped on your own judgement, and anything waiting on an answer
   - the `Synced-From:` trailer, for both the commit and the PR description (DrsXrProject is squash-merged). With nothing to carry, an empty commit (`--allow-empty`) can hold it.

   The user commits it themself.

## Keeping rules.json right

When the user confirms that a difference is permanent, propose a rule for it. Use the narrowest one that fits:

- `replace`: literal test text → DrsXrProject text, written after the rename
- `ignore`: a regex dropped on both sides
- `testOnly`: a regex dropped from the test side
- a `skipPaths` glob

A rule that no longer matches is listed under "Rules that matched nothing". That means the test project has changed text that one project owns: ask whether DrsXrProject needs the same change, then update the rule.

#!/usr/bin/env python3
# Copyright (c) Dr Steven Wright. Licensed under the MIT License.
"""Compare the committed state of DrsXrTestProject and DrsXrProject.

Reads both projects' HEAD trees (never the working trees), renames
DrsXrTestProject to DrsXrProject, removes the expected differences listed in
rules.json and prints what is left as drift. Each drifting file is labelled from
history: which test-project commits since the last sync touched it, and whether
DrsXrProject changed it itself.

Usage:
  compare.py [--test PATH] [--xr PATH] [--rules PATH]
             [--from SHA | --since DATE | --pr N] [--to REV] [--worktree]

--worktree reads DrsXrProject's working tree instead of its HEAD, to check
changes that were applied but not yet committed.
"""
import argparse
import difflib
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

TRAILER = "Synced-From"


def git(repo, *args, check=True, binary=False):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if check and result.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed in {repo}:\n{result.stderr.decode(errors='replace')}")
    if binary:
        return result.stdout
    return result.stdout.decode("utf-8", errors="replace").strip() if result.returncode == 0 else None


def tree(repo, rev):
    """Map path -> (type, sha) for every entry in rev's tree."""
    out = git(repo, "ls-tree", "-r", "-z", rev, binary=True).decode("utf-8")
    entries = {}
    for item in filter(None, out.split("\0")):
        meta, path = item.split("\t", 1)
        _, kind, sha = meta.split()
        entries[path] = (kind, sha)
    return entries


def worktree_tree(repo):
    """Like tree(), but for the working tree: files on disk, submodules at their checked-out commit."""
    out = git(repo, "ls-files", "-z", binary=True).decode("utf-8")
    entries = {}
    for path in filter(None, out.split("\0")):
        full = Path(repo) / path
        if (full / ".git").exists():
            entries[path] = ("commit", git(full, "rev-parse", "HEAD"))
        elif full.is_file():
            entries[path] = ("blob", None)
    return entries


def worktree_blob(repo, path):
    data = (Path(repo) / path).read_bytes()
    if b"\0" in data:
        # Committed binaries are LFS pointers, so compare the file as the pointer it would make.
        pointer = f"version https://git-lfs.github.com/spec/v1\noid sha256:{hashlib.sha256(data).hexdigest()}\nsize {len(data)}\n"
        return pointer, False
    return data.decode("utf-8", errors="replace"), b"\r\n" in data


def rename(text, rules):
    for old, new in rules["rename"]:
        text = text.replace(old, new)
    return text


def skip_reason(path, rules):
    for rule in rules["skipPaths"]:
        if fnmatch.fnmatch(path, rule["glob"]) or path == rule["glob"].rstrip("/*"):
            return rule["why"]
    return None


def normalise(text):
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.rstrip() + "\n"


def transform(text, fileRules, side, unmatched):
    """Apply a file's rules to one side; record rules that matched nothing."""
    for rule in fileRules:
        kind = rule["kind"]
        if kind == "replace" and side == "test":
            if rule["test"] in text:
                text = text.replace(rule["test"], rule["xr"])
            else:
                unmatched.append(rule)
        elif kind == "ignore":
            text = re.sub(rule["regex"], "", text)
        elif kind == "testOnly" and side == "test":
            text, count = re.subn(rule["regex"], "", text)
            if count == 0:
                unmatched.append(rule)
    return normalise(text)


def blob(repo, sha):
    data = git(repo, "cat-file", "-p", sha, binary=True)
    if b"\0" in data:
        return None, False
    return data.decode("utf-8", errors="replace"), b"\r\n" in data


def find_sync(test, xr, to):
    """Return (testSha, xrSha, how) for the last sync point."""
    log = git(xr, "log", "--format=%H%x1f%B%x1e")
    for record in filter(None, log.split("\x1e")):
        sha, body = record.strip().split("\x1f", 1)
        match = re.search(rf"^{TRAILER}: DrsXrTestProject@([0-9a-f]{{7,40}})", body, re.M)
        if match:
            return git(test, "rev-parse", match.group(1)), sha, f"{TRAILER} trailer in DrsXrProject {sha[:7]}"
    root = git(xr, "rev-list", "--max-parents=0", "HEAD").splitlines()[-1]
    date = git(xr, "log", "-1", "--format=%cI", root)
    candidate = git(test, "rev-list", "-1", f"--before={date}", to)
    return candidate, root, f"PROPOSED: no {TRAILER} trailer yet; last test-project commit before DrsXrProject was created ({date})"


def short_log(repo, rng, path=None):
    args = ["log", "--format=%h %ad %s", "--date=short", rng]
    if path:
        args += ["--", path]
    out = git(repo, *args, check=False)
    return out.splitlines() if out else []


def ancestry(repo, a, b):
    """Describe a relative to b inside a submodule checkout."""
    if not Path(repo).exists() or git(repo, "cat-file", "-e", f"{a}^{{commit}}", check=False) is None \
            or git(repo, "cat-file", "-e", f"{b}^{{commit}}", check=False) is None:
        return "unknown (commit missing locally: fetch the submodule)"
    if subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", a, b]).returncode == 0:
        return "behind"
    if subprocess.run(["git", "-C", str(repo), "merge-base", "--is-ancestor", b, a]).returncode == 0:
        return "ahead"
    return "diverged"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", help="DrsXrTestProject root (default: repo containing the cwd)")
    parser.add_argument("--xr", help="DrsXrProject root (default: sibling of the test project)")
    parser.add_argument("--rules", default=str(Path(__file__).resolve().parent.parent / "rules.json"))
    parser.add_argument("--from", dest="base", help="exclusive start of the test-project range")
    parser.add_argument("--since", help="start the range at the first test-project commit on or after this date")
    parser.add_argument("--pr", help="use a squash-merged test-project PR (needs gh)")
    parser.add_argument("--to", default="HEAD", help="end of the test-project range (default HEAD)")
    parser.add_argument("--worktree", action="store_true", help="read DrsXrProject's working tree, not its HEAD")
    args = parser.parse_args()

    test = Path(args.test or git(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
    xr = Path(args.xr).resolve() if args.xr else test.parent / "DrsXrProject"
    rules = json.loads(Path(args.rules).read_text(encoding="utf-8"))
    if not (xr / ".git").exists():
        sys.exit(f"DrsXrProject not found at {xr}; pass --xr")

    # Range for history labels.
    syncTest, syncXr, syncHow = find_sync(test, xr, args.to)
    to = git(test, "rev-parse", args.to)
    if args.pr:
        pr = json.loads(subprocess.run(["gh", "pr", "view", args.pr, "--json", "mergeCommit,title,state"],
                                       cwd=test, capture_output=True, text=True, check=True).stdout)
        if not pr.get("mergeCommit"):
            sys.exit(f"PR {args.pr} is {pr.get('state')} with no merge commit")
        to = pr["mergeCommit"]["oid"]
        base, how = f"{to}^", f"PR {args.pr}: {pr['title']}"
    elif args.since:
        first = git(test, "rev-list", "--reverse", f"--since={args.since}", to).splitlines()
        base, how = (f"{first[0]}^" if first else to), f"commits since {args.since}"
    elif args.base:
        base, how = args.base, f"given range {args.base}..{args.to}"
    else:
        base, how = syncTest, f"since last sync ({syncHow})"
    rng = f"{base}..{to}"

    print("# DrsXrTestProject -> DrsXrProject\n")
    print(f"Test project: {test} @ {to[:7]}   DrsXrProject: {xr} @ {git(xr, 'rev-parse', '--short', 'HEAD')}")
    print(f"Range: {rng}  ({how})")
    for side, repo in (("Test project", test), ("DrsXrProject", xr)):
        dirty = git(repo, "status", "--porcelain", "--ignore-submodules=dirty")
        if dirty:
            print(f"Note: {side} has uncommitted changes (ignored; only HEAD is compared):")
            print("\n".join("  " + line for line in dirty.splitlines()))
    commits = short_log(test, rng)
    print(f"\n## Test-project commits in range ({len(commits)})\n")
    print("\n".join(f"- {c}" for c in commits) or "- none")

    testTree, xrTree = tree(test, to), (worktree_tree(xr) if args.worktree else tree(xr, "HEAD"))
    mapped = {}
    skipped = []
    for path in testTree:
        why = skip_reason(path, rules)
        if why:
            skipped.append((path, why))
        else:
            mapped[rename(path, rules)] = path
    xrPaths = {p for p in xrTree if not skip_reason(p, rules)}

    # Submodule pointers.
    print("\n## Submodule pointers\n")
    for xrPath, testPath in sorted(mapped.items()):
        if testTree[testPath][0] != "commit":
            continue
        tSha, xSha = testTree[testPath][1], xrTree.get(xrPath, (None, None))[1]
        if tSha == xSha:
            print(f"- {xrPath}: in step at {tSha[:7]}")
        else:
            state = ancestry(test / testPath, xSha, tSha) if xSha else "missing in DrsXrProject"
            print(f"- {xrPath}: DrsXrProject {xSha[:7] if xSha else '-'} vs test {tSha[:7]} -> DrsXrProject is {state}")

    # Files.
    drift, eolOnly, staleRules = [], [], []
    for xrPath, testPath in sorted(mapped.items()):
        kind, tSha = testTree[testPath]
        if kind != "blob" or xrPath not in xrTree:
            continue
        xSha = xrTree[xrPath][1]
        tText, tCr = blob(test, tSha)
        xText, xCr = worktree_blob(xr, xrPath) if args.worktree else blob(xr, xSha)
        if args.worktree:
            xCr = tCr  # the checkout converts line endings, so they say nothing here
            tSha = None  # binary files: compare content, not ids
        if tText is None or xText is None:
            if tSha != xSha:
                drift.append((xrPath, testPath, ["(binary files differ)"]))
            continue
        fileRules = rules["files"].get(xrPath, [])
        unmatched = []
        t = transform(rename(tText.replace("\r\n", "\n"), rules), fileRules, "test", unmatched)
        x = transform(xText.replace("\r\n", "\n"), fileRules, "xr", [])
        staleRules += [(xrPath, r) for r in unmatched]
        if t == x:
            if tCr != xCr:
                eolOnly.append(f"{xrPath} (test {'CRLF' if tCr else 'LF'}, DrsXrProject {'CRLF' if xCr else 'LF'})")
            continue
        diff = list(difflib.unified_diff(x.splitlines(), t.splitlines(),
                                         f"DrsXrProject/{xrPath}", f"expected (from test {testPath})", lineterm="", n=1))
        drift.append((xrPath, testPath, diff))

    print(f"\n## Drift ({len(drift)} files)\n")
    if not drift:
        print("None: every shared file matches once the expected differences are removed.\n")
    for xrPath, testPath, diff in drift:
        testCommits = short_log(test, rng, testPath)
        xrCommits = short_log(xr, f"{syncXr}..HEAD", xrPath)
        if testCommits and not xrCommits:
            label = "CARRY: changed in the test project in range"
        elif xrCommits and not testCommits:
            label = "ASK: changed in DrsXrProject since the sync, not in the test project"
        elif xrCommits and testCommits:
            label = "ASK: changed on both sides"
        else:
            label = "ASK: older drift, not changed in range on either side"
        if any(p == xrPath for p, _ in staleRules):
            label = "ASK: a rule for this file matched nothing, so this may be project identity text"
        print(f"### {xrPath}\n\n{label}")
        for c in testCommits:
            print(f"- test: {c}")
        for c in xrCommits:
            print(f"- DrsXrProject: {c}")
        print("\n```diff\n" + "\n".join(diff) + "\n```\n")

    onlyTest = sorted(set(mapped) - set(xrTree))
    onlyXr = sorted(xrPaths - set(mapped))
    print("## Files on one side only\n")
    print("\n".join([f"- only in test: {p}" for p in onlyTest] + [f"- only in DrsXrProject: {p}" for p in onlyXr]) or "- none")

    print("\n## Line endings only\n")
    print("\n".join(f"- {e}" for e in eolOnly) or "- none")

    print("\n## Rules that matched nothing (update rules.json or treat as drift)\n")
    print("\n".join(f"- {p}: {r['kind']} ({r['why']})" for p, r in staleRules) or "- none")

    changed = set(git(test, "diff", "--name-only", base, to).splitlines()) if commits else set()
    print("\n## Skipped test-project changes in range\n")
    lines = [f"- {p}: {why}" for p, why in skipped if p in changed]
    print("\n".join(lines) or "- none")

    drifting = {d[1] for d in drift}
    inStep = sorted(p for p in mapped.values() if p in changed and p not in drifting)
    print("\n## Shared files changed in range and already in step\n")
    print("(Already carried over, or only expected differences changed.)")
    print("\n".join(f"- {p}" for p in inStep) or "- none")

    print(f"\nSuggested trailer for the DrsXrProject commit that takes this sync:\n{TRAILER}: DrsXrTestProject@{to[:7]}")
    print("Put it in the PR description too: the squash merge makes that the commit message on main.")


if __name__ == "__main__":
    main()

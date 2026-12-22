#!/usr/bin/env python3
"""Keep RT-HOPEFULLY/ append-only (owner's instruction of 2026-12-05).

The folder records predictions, the process that produced them, why they were wrong, and the fixes. Nothing in it is
ever rewritten or replaced. A correction is a new dated file that says what it corrects and why.

The rule, applied to the git history of the folder:
  * a path that was ever committed must still exist at the checked revision, with the same content and mode;
  * only regular files are allowed (mode 100644 or 100755). A symbolic link or a submodule would let what a file says
    change without git seeing the folder change;
  * the one exception to "same content" is RT-HOPEFULLY/LEDGER.csv, which may only gain lines at the end:
      - in a commit that is not a merge, the ledger of its parent must be an exact prefix of its ledger, so no line is
        edited, inserted in the middle or reordered, even if a later commit undoes it;
      - a merge may interleave the lines of its parents, in either order, but every parent's lines must all be there in
        their original order, and a line that no parent had may only come after all the others;
      - every earlier version must still be there, in order, at the checked revision;
      - the old text must have ended with a newline, so a line is never extended, and the file must be valid CSV with
        one record on each line, so a line cannot be extended by a later append through an open quote;
  * no two paths may differ only in case (they would collide on macOS and Windows), and no other top-level folder may
    share the name RT-HOPEFULLY in a different case.

Modes:
  --history  every commit that touched the folder, on every side branch reachable from HEAD, compared with HEAD
             (pytest, CI).
  --staged   the index compared with HEAD (git pre-commit hook), so a bad change is stopped before it is committed.
             While a merge is in progress it is compared with every merged-in commit too. Git runs `pre-commit` for an
             ordinary commit and a conflicted merge, and `pre-merge-commit` for a merge that needs no resolution, so
             .githooks has both. For such a clean merge git has not yet written MERGE_HEAD, so the hook cannot see the
             merged-in commit. `pre-merge-commit` therefore passes --merge: the ledger need only keep HEAD's lines in
             order (the other parent may have put its own among them), and everything else is compared with HEAD as
             usual, so an edit or a symbolic link that the merged-in side brought in is refused. A file that the merge
             drops from the merged-in side is caught only by --history, in pytest and in CI.
  --merge    with --staged only: the commit being made is a merge whose merged-in commits are not known yet.

Known limits: a rewrite of history (force-push, rebase of published commits) removes the evidence this check reads.
A draft that has never been pushed may be rewritten: `git reset --soft <last pushed commit>` and commit again. Do not use
`git commit --amend` (the hook compares with the commit being amended, so it refuses whenever the amend rewrites what that
commit added) and do not use `--no-verify` (it also switches off the privacy check in the same hook). Git runs no
pre-commit hook for `git revert`, `git cherry-pick` or the commits a rebase replays, so a bad change made that way is
caught only by --history: run `python -m pytest -q` before every push, as AGENTS.md requires, and CI runs it again.
A squash merge turns a branch into one plain commit on main, which must then be a pure append to main's ledger, and a
rebase replays commits one at a time: whenever a ledger conflict is resolved, in a merge, a squash or a replayed commit,
put the mainline's lines first and your own after, and prefer merge commits for pull requests that touch the folder.
Because a merge may interleave the ledger lines of its parents, the order of the final file is not always the order in
which the lines were written; the event_utc column is the time. The ledger repeats the SHA-256 of every file it lists, so a copy
of the repository made earlier can be compared with it. A shallow clone holds too little history to prove anything: the
history mode checks what it can see and says so on stderr, and CI checks out the full history for this reason
(.github/workflows/tests.yml).
"""
from __future__ import annotations

import argparse
import csv
import io
import subprocess
import sys
from collections import Counter
from pathlib import Path

FOLDER = "RT-HOPEFULLY"
LEDGER = f"{FOLDER}/LEDGER.csv"
APPEND_ONLY = {LEDGER}
REGULAR_MODES = {"100644", "100755"}
MODE_NAMES = {"120000": "a symbolic link", "160000": "a submodule"}

Tree = dict[str, tuple[str, str]]  # path -> (mode, blob id)


def git(root: Path, *args: str, text: bool = True) -> str | bytes:
    done = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=root, capture_output=True)
    if done.returncode != 0:
        raise SystemExit(f"check_rt_hopefully: git {' '.join(args)} failed: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout.decode("utf-8", errors="replace") if text else done.stdout


def repo_root() -> Path:
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit("check_rt_hopefully: not inside a git checkout")
    return Path(done.stdout.strip())


def tree_at(root: Path, rev: str) -> Tree:
    """Path -> (mode, blob id) of every entry under the folder at a revision."""
    out = git(root, "ls-tree", "-r", "-z", rev, "--", FOLDER)
    paths: Tree = {}
    for item in out.split("\0"):
        if item:
            meta, path = item.split("\t", 1)
            mode, _, blob = meta.split()
            paths[path] = (mode, blob)
    return paths


def index_tree(root: Path) -> Tree:
    """Path -> (mode, blob id) of every entry under the folder in the index."""
    out = git(root, "ls-files", "-s", "-z", "--", FOLDER)
    paths: Tree = {}
    for item in out.split("\0"):
        if item:
            meta, path = item.split("\t", 1)
            mode, blob, _ = meta.split()
            paths[path] = (mode, blob)
    return paths


def blob_bytes(root: Path, blob: str) -> bytes:
    return git(root, "cat-file", "blob", blob, text=False)  # type: ignore[return-value]


def is_subsequence(old: list[bytes], new: list[bytes]) -> bool:
    """True when every line of `old` is in `new`, in the same order (other lines may sit between them)."""
    position = iter(new)
    return all(any(line == candidate for candidate in position) for line in old)


def ledger_problem(before: bytes, after: bytes, mode: str, label: str) -> str | None:
    """Why the ledger text `after` is not `before` with lines added, or None.
    mode "prefix": `before` must be an exact prefix of `after`. mode "subsequence": every line of `before` must be in
    `after` in order, with the header first (for a version that is compared with a later one across merges)."""
    if before and not before.endswith(b"\n"):
        return f"{LEDGER}: as of {label} its last line had no newline, so a later append changes that line"
    if mode == "prefix":
        if not after.startswith(before):
            return f"{LEDGER}: changed since {label} other than by adding lines at the end"
        return None
    old, new = before.splitlines(keepends=True), after.splitlines(keepends=True)
    if old and (not new or new[0] != old[0]):
        return f"{LEDGER}: its header line changed since {label}"
    if not is_subsequence(old, new):
        return f"{LEDGER}: a line present as of {label} is missing, changed or out of order now"
    return None


def ledger_format_problem(text: bytes, label: str) -> str | None:
    """The ledger must be CSV with the same number of fields in every record and exactly one record on each line."""
    try:
        rows = list(csv.reader(io.StringIO(text.decode("utf-8"), newline=""), strict=True))
    except (csv.Error, UnicodeDecodeError) as error:
        return f"{LEDGER}: {label} is not valid CSV ({error}), so a later line could change an earlier record"
    if any(len(row) != len(rows[0]) for row in rows):
        return f"{LEDGER}: {label} has records with different numbers of fields (or a blank line)"
    lines = text.count(b"\n") + (0 if text.endswith(b"\n") else 1) if text else 0
    if len(rows) != lines:
        return f"{LEDGER}: {label} has a record that spans more than one line"
    return None


def merge_problem(parents: list[bytes], after: bytes, label: str) -> str | None:
    """A merge may interleave its parents' lines, but must keep each parent's lines in order and may add its own lines
    only after all of them."""
    for number, before in enumerate(parents):
        problem = ledger_problem(before, after, "subsequence", f"parent {number + 1} of {label}")
        if problem:
            return problem
    allowed: Counter[bytes] = Counter()
    for before in parents:
        for line, count in Counter(before.splitlines(keepends=True)).items():
            allowed[line] = max(allowed[line], count)
    added = False
    for line in after.splitlines(keepends=True):
        if allowed[line] > 0:
            allowed[line] -= 1
            if added:
                return f"{LEDGER}: {label} added a line of its own before a line that a parent had; its own lines belong at the end"
        else:
            added = True
    return None


def violations(root: Path, old: Tree, new: Tree, label: str, ledger_mode: str) -> list[str]:
    """What breaks the rule when the tree `old` (an earlier state) is compared with `new` (the later one)."""
    problems = []
    for path, (mode, blob) in sorted(old.items()):
        if path not in new:
            problems.append(f"{path}: committed in {label} but deleted or renamed since")
            continue
        new_mode, new_blob = new[path]
        if new_blob != blob:
            if path in APPEND_ONLY:
                problem = ledger_problem(blob_bytes(root, blob), blob_bytes(root, new_blob), ledger_mode, label)
                if problem:
                    problems.append(problem)
            else:
                problems.append(f"{path}: changed since {label}")
        elif new_mode != mode:
            problems.append(f"{path}: its file mode changed since {label}")
    return problems


def irregular_files(tree: Tree) -> list[str]:
    return [f"{path}: is {MODE_NAMES.get(mode, f'mode {mode}')}; only regular files are allowed here, because what a link "
            f"points to can change without git seeing this folder change"
            for path, (mode, _) in sorted(tree.items()) if mode not in REGULAR_MODES]


def case_collisions(tree: Tree) -> list[str]:
    seen: dict[str, list[str]] = {}
    for path in tree:
        seen.setdefault(path.lower(), []).append(path)
    return [f"{' and '.join(sorted(paths))}: differ only in case, so they collide on macOS and Windows"
            for paths in seen.values() if len(paths) > 1]


def lookalike_folders(paths: list[str]) -> list[str]:
    """Top-level names that are RT-HOPEFULLY in another case: on macOS and Windows they are the same folder."""
    tops = {path.split("/", 1)[0] for path in paths if path}
    return [f"{top}/: has the name of {FOLDER}/ in another case, so the two are one folder on macOS and Windows"
            for top in sorted(tops) if top != FOLDER and top.lower() == FOLDER.lower()]


def ledger_at(root: Path, rev: str) -> bytes:
    entry = tree_at(root, rev).get(LEDGER)
    return blob_bytes(root, entry[1]) if entry else b""


def step_problems(root: Path, commit: str) -> list[str]:
    """The ledger change that one commit made. A commit that is not a merge may only append to its parent's ledger. A
    merge is judged by merge_problem."""
    tree = tree_at(root, commit)
    if LEDGER not in tree:
        return []
    after = blob_bytes(root, tree[LEDGER][1])
    parents = str(git(root, "rev-list", "--parents", "-n", "1", commit)).split()[1:]  # true parents, not rewritten
    label = f"commit {commit[:9]}"
    problems = [problem for problem in [ledger_format_problem(after, label)] if problem]
    if len(parents) >= 2:
        problem = merge_problem([ledger_at(root, parent) for parent in parents], after, label)
    else:
        problem = ledger_problem(ledger_at(root, parents[0]) if parents else b"", after, "prefix",
                                 f"the parent of {label}")
    if problem:
        problems.append(problem)
    return problems


def merge_heads(root: Path) -> list[str]:
    """The commits being merged in, when a merge is in progress (several for an octopus merge)."""
    path = root / str(git(root, "rev-parse", "--git-path", "MERGE_HEAD")).strip()
    return path.read_text(encoding="utf-8").split() if path.is_file() else []


def is_shallow(root: Path) -> bool:
    return str(git(root, "rev-parse", "--is-shallow-repository")).strip() == "true"


def shallow_warning(root: Path) -> str:
    if not is_shallow(root):
        return ""
    return ("this is a shallow clone: commits before its oldest one cannot be checked, so the append-only rule is only "
            "proven for the history that is here")


def unique(problems: list[str]) -> list[str]:
    return list(dict.fromkeys(problems))


def check_history(root: Path) -> list[str]:
    head = tree_at(root, "HEAD")
    tops = [name for name in str(git(root, "ls-tree", "--name-only", "-z", "HEAD")).split("\0") if name]
    commits = str(git(root, "rev-list", "--reverse", "--full-history", "HEAD", "--", FOLDER)).split()
    problems = irregular_files(head) + case_collisions(head) + lookalike_folders(tops)
    if LEDGER in head:
        problem = ledger_format_problem(blob_bytes(root, head[LEDGER][1]), "the ledger at HEAD")
        if problem:
            problems.append(problem)
    for commit in commits:
        problems += violations(root, tree_at(root, commit), head, f"commit {commit[:9]}", ledger_mode="subsequence")
        problems += step_problems(root, commit)
    return unique(problems)


def check_staged(root: Path, merge_unknown: bool = False) -> list[str]:
    has_head = subprocess.run(["git", "rev-parse", "--verify", "-q", "HEAD"], cwd=root, capture_output=True).returncode == 0
    staged = index_tree(root)
    tops = [name for name in str(git(root, "ls-files", "-z")).split("\0") if name]
    problems = irregular_files(staged) + case_collisions(staged) + lookalike_folders(tops)
    text = blob_bytes(root, staged[LEDGER][1]) if LEDGER in staged else None
    if text is not None:
        if text and not text.endswith(b"\n"):
            problems.append(f"{LEDGER}: the staged ledger does not end with a newline, so the next append would change its last line")
        problem = ledger_format_problem(text, "the staged ledger")
        if problem:
            problems.append(problem)
    if has_head:
        merging = merge_heads(root)
        if not merging and merge_unknown:
            # pre-merge-commit for a merge with nothing to resolve: git has not written MERGE_HEAD, so the other parents are
            # unknown. HEAD's ledger lines must stay in order; the other parent may have put its own among them.
            problems += violations(root, tree_at(root, "HEAD"), staged, "HEAD", ledger_mode="subsequence")
        elif not merging:
            problems += violations(root, tree_at(root, "HEAD"), staged, "HEAD", ledger_mode="prefix")
        else:
            # The new commit joins HEAD and every merged-in commit. None of their files may be dropped, and the ledger is
            # judged as a merge.
            revs = ["HEAD", *merging]
            for rev in revs:
                problems += violations(root, tree_at(root, rev), staged, rev, ledger_mode="subsequence")
            if text is not None:
                problem = merge_problem([ledger_at(root, rev) for rev in revs], text, "this merge")
                if problem:
                    problems.append(problem)
    return unique(problems)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--history", action="store_true", help="every commit that touched the folder, against HEAD")
    mode.add_argument("--staged", action="store_true", help="the index against HEAD (pre-commit hook)")
    parser.add_argument("--merge", action="store_true",
                        help="with --staged: a merge whose merged-in commits are not known yet (pre-merge-commit hook)")
    args = parser.parse_args(argv)
    if args.merge and not args.staged:
        parser.error("--merge goes with --staged")
    root = repo_root()
    problems = check_staged(root, merge_unknown=args.merge) if args.staged else check_history(root)
    if args.history and shallow_warning(root):
        print(f"check_rt_hopefully: warning: {shallow_warning(root)}", file=sys.stderr)
    if problems:
        print(f"{FOLDER} is append-only (owner's instruction of 2026-12-05):", file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        print("Add a new dated file that says what it corrects and why; add ledger lines only at the end.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

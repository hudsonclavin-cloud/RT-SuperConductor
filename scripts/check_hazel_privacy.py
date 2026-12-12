#!/usr/bin/env python3
"""Refuse commits that break the candidate-results privacy rule in AGENTS.md (owner's decisions of 2026-11-19 and
2026-12-04: results from Hazel, and from any other machine, stay private).

The path rule is the firm backstop. The content rule is a best-effort tripwire for the common accident.

  path rule     blocks candidate-result paths: data/raw/, results/ (except results/zr6ga2ni/ and results/README.md),
                phonon and electron-phonon output file names (lambda, a2F, alpha2F, *.dyn*, *.a2Fsave, matdyn.*, *.freq, *.fc, ph.out,
                *.epw.out, elph_dir/, *.phsave/, _ph0/), and a result-like file (report*.json, out, dat, tgz, xml, pdf...)
                whose path names a guarded candidate. tests/fixtures/ is exempt.
  content rule  blocks an added line that names a guarded candidate and gives a Tc, lambda or omega_log number within
                40 characters of the label. precheck.csv may not gain a Tc or lambda column.
  guarded names the name and formula columns of data/benchmarks/candidates/precheck.csv, and the directory names under
                data/benchmarks/candidates/ (the published benchmark, zr6ga2ni, is excluded).

Modes:
  --staged   (git pre-commit hook) path rule on staged files, content rule on staged added lines.
  --tracked  (pytest, CI) path rule on every tracked file.

Known limits: a value on a different line from the name is missed: a table row under a Tc column, a CSV row, a
heading with a bullet below it. A header-row heuristic was tried and dropped, because 28 of 35 hits on the existing
tree were machine-learning ranking tables, where a candidate legitimately sits next to a predicted Tc. Binary files
and UTF-16 text are not read. A candidate with neither a precheck row nor a candidates/ directory is not guarded by
name. A commit made through the GitHub API skips the hook, and so does `git commit --no-verify`; CI runs pytest, so
only the path rule stands there. Commit messages and pull request text are not scanned. A value in a paragraph
under a heading that names the candidate is missed (a block-level variant was measured on 2026-12-04: it flagged
10 existing blocks and still missed the case that prompted it, because the name was in the heading above). The
rule does not stop a session from writing such text; AGENTS.md and review do.
"""
from __future__ import annotations

import argparse
import csv
import re
import subprocess
import sys
from pathlib import Path

EXEMPT_PREFIXES = ("tests/fixtures/", "results/zr6ga2ni/")
EXEMPT_FILES = ("results/readme.md",)
PRECHECK = "data/benchmarks/candidates/precheck.csv"
CANDIDATE_DIR = "data/benchmarks/candidates"
NOT_CANDIDATES = {"pp"}
BENCHMARK = {"zr6ga2ni"}  # already published, exempt
# Files that hold example strings for the checker itself.
CONTENT_EXEMPT = ("tests/test_hazel_privacy_check.py", "scripts/check_hazel_privacy.py")

OUTPUT_NAME = re.compile(
    r"(^|/)(elph_dir/|_ph0/|[^/]*\.phsave/|[^/]*\.a2fsave(/|$)|[^/]*\.dyn\d*(\.[^/]*)?$|matdyn\.(freq|modes|eig|dos)[^/]*$"
    r"|[^/]*\.freq(\.[^/]*)?$|[^/]*\.fc$|[^/]*\.epw\.out$|ph\.out(\.\d+)?$|elph\.inp_lambda[^/]*$"
    r"|(lambda|a2f|alpha2f)(?!\.(?:py|md|sh|yml|yaml|toml|js|ts|ipynb)$)(\.[\w.]+)?$)")
RESULT_EXT = re.compile(r"(\.(out|dat|tgz|gz|xml|freq|fc|npz|npy|h5|pdf|xlsx|dyn\d*)|report[^/]*\.json)$")
LABEL_TEXT = (r"(?:\bT_?c(?![a-z])|\bT\$_c\$|λ|\blambda|\bω_?log|\bw_?log|\bomega_?log|critical temperature"
              r"|transition temperature|e-?ph coupling|electron-phonon coupling)")
LABEL = re.compile(LABEL_TEXT, re.IGNORECASE)
VALUE = re.compile(LABEL_TEXT + r"[^\d\n]{0,40}(?<![\w.])\.?\d", re.IGNORECASE)


def blocked_path(path: str, names: frozenset[str] | set[str] = frozenset()) -> str | None:
    """Return the reason a repo-relative path must not be committed, or None."""
    p = path.replace("\\", "/").lower()
    if p.startswith("./"):
        p = p[2:]
    if p.startswith(EXEMPT_PREFIXES) or p in EXEMPT_FILES:
        return None
    if p.startswith("data/raw/"):
        return "data/raw/ holds raw candidate output (data/raw/hazel/ or data/raw/local/)"
    if p.startswith("results/"):
        return "results/ holds candidate results (only results/zr6ga2ni/ and results/README.md may be committed)"
    if OUTPUT_NAME.search(p):
        return "the file name looks like a phonon or electron-phonon output (lambda, a2F, .dyn, .freq, matdyn, ph.out, elph_dir and the like)"
    if not p.startswith(CANDIDATE_DIR + "/") and RESULT_EXT.search(p):
        for name in sorted(names):
            if re.search(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", p):
                return f"a result-like file whose path names the guarded candidate '{name}'"
    return None


def guarded_names(root: Path) -> tuple[set[str], list[str]]:
    """Lower-case candidate names and formulas, and any problem that leaves the guard list unreliable."""
    names: set[str] = set()
    problems: list[str] = []
    csv_path = root / PRECHECK
    if csv_path.is_file():
        try:
            with csv_path.open(newline="", encoding="utf-8-sig") as handle:
                reader = csv.DictReader(handle)
                if not {"name", "formula"} <= set(reader.fieldnames or []):
                    problems.append(f"{PRECHECK} has no name and formula columns, so the content rule cannot guard names")
                for row in reader:
                    for key in ("name", "formula"):
                        value = (row.get(key) or "").strip().lower()
                        if len(value) >= 3:
                            names.add(value)
        except (UnicodeDecodeError, csv.Error) as error:
            problems.append(f"{PRECHECK} could not be read ({error}), so the content rule cannot guard names")
        if not names and not problems:
            problems.append(f"{PRECHECK} gave no candidate names, so the content rule cannot guard names")
    candidates = root / CANDIDATE_DIR
    if candidates.is_dir():
        for child in candidates.iterdir():
            label = child.name.lower()
            if child.is_dir() and len(label) >= 3 and label not in NOT_CANDIDATES:
                names.add(label)
    return names - BENCHMARK, problems


def name_pattern(name: str) -> re.Pattern:
    return re.compile(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])")


def value_line(line: str, names: set[str]) -> str | None:
    """Return the guarded name when the line names a candidate and gives a Tc, lambda or omega_log number."""
    lower = line.lower()
    for name in sorted(names):
        if name_pattern(name).search(lower) and VALUE.search(line):
            return name
    return None


def content_problems(path: str, lines: list[str], names: set[str]) -> list[str]:
    """Problems in the added lines of one file."""
    key = path.replace("\\", "/").lower()
    if key in CONTENT_EXEMPT:
        return []
    if key == PRECHECK:
        return [f"{path}: an added line has a Tc or lambda label; precheck.csv holds frequencies only"
                for line in lines if LABEL.search(line)][:1]
    for line in lines:
        hit = value_line(line, names)
        if hit:
            return [f"{path}: an added line gives a Tc, lambda or omega_log value next to the candidate '{hit}'"]
    return []


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=root, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise SystemExit(f"check_hazel_privacy: git {' '.join(args)} failed: {done.stderr.strip()}")
    return done.stdout


def repo_root() -> Path:
    done = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit("check_hazel_privacy: not inside a git checkout")
    return Path(done.stdout.strip())


def added_lines(root: Path) -> dict[str, list[str]]:
    """Staged added lines by file, from a zero-context diff. Header lines are told from content by hunk state."""
    out = git(root, "diff", "--cached", "-U0", "--no-color", "--no-ext-diff", "--src-prefix=a/", "--dst-prefix=b/",
              "--diff-filter=ACMR")
    lines: dict[str, list[str]] = {}
    current = None
    in_hunk = False
    for raw in out.splitlines():
        if raw.startswith("diff --git "):
            current, in_hunk = None, False
        elif not in_hunk and raw.startswith("+++ "):
            target = raw[4:].split("\t")[0]
            if target.startswith('"b/'):
                current = target[3:].rstrip('"')
            elif target.startswith("b/"):
                current = target[2:]
            else:
                current = None
            if current is not None:
                lines.setdefault(current, [])
        elif raw.startswith("@@"):
            in_hunk = True
        elif in_hunk and raw.startswith("+") and current is not None:
            lines[current].append(raw[1:])
    return lines


def check_paths(paths: list[str], names: set[str]) -> list[str]:
    problems = []
    for path in paths:
        reason = blocked_path(path, names)
        if reason:
            problems.append(f"{path}: {reason}")
    return problems


def check_staged(root: Path) -> list[str]:
    names, problems = guarded_names(root)
    staged = git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").split("\0")
    problems += check_paths([n for n in staged if n], names)
    for path, lines in added_lines(root).items():
        problems += content_problems(path, lines, names)
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--staged", action="store_true", help="check the staged changes (pre-commit hook)")
    mode.add_argument("--tracked", action="store_true", help="check the path rule on every tracked file")
    args = parser.parse_args(argv)
    root = repo_root()
    if args.staged:
        problems = check_staged(root)
    else:
        names, problems = guarded_names(root)
        problems = [p for p in problems if "gave no candidate names" not in p] + check_paths(
            [n for n in git(root, "ls-files", "-z").split("\0") if n], names)
    if problems:
        print("Candidate-results privacy check failed (AGENTS.md, owner's decisions of 2026-11-19 and 2026-12-04):",
              file=sys.stderr)
        for problem in problems:
            print(f"  {problem}", file=sys.stderr)
        print("Candidate results stay under data/raw/hazel/ or data/raw/local/ (ignored) until NC State's Office of Research "
              "Commercialization has reviewed them. Ask the owner; do not reword around this check.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

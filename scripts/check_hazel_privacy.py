#!/usr/bin/env python3
"""Refuse commits that break the candidate-results privacy rule in AGENTS.md (owner's decisions of 2026-11-19 and
2026-12-04: results from Hazel, and from any other machine, stay private).

The path rule is the firm backstop. The content rule is a best-effort tripwire for the common accident.

  path rule     blocks candidate-result paths: data/raw/, results/ (except results/zr6ga2ni/ and results/README.md),
                phonon and electron-phonon output file names (lambda, a2F, alpha2F, *.dyn*, *.a2Fsave, matdyn.*, *.freq, *.fc, ph.out,
                *.epw.out, elph_dir/, *.phsave/, _ph0/), and a result-like file (report*.json, out, dat, tgz, xml, pdf...)
                whose path names a guarded candidate. tests/fixtures/ is exempt.
                Under data/benchmarks/candidates/ it is an allowlist (added 2026-12-12): a candidate folder may hold only
                its inputs (<name>.cif, package.json, chain.conf, smoke-edits.tsv, run/*.in); the
                folder pp/ only *.upf; the folder itself only precheck.csv and pp-available.txt. Anything else there is
                refused, whatever its name, because a run writes its outputs into the folder it ran in (report.json,
                scf.out, run.tgz, scratch folders). The published benchmark folder, zr6ga2ni, is exempt from the
                allowlist (not from the output-name patterns). data/training/hazel-* is refused: it is where
                scripts/promote_dft_results.py writes the records of reviewed results (hazel-epw-records.json).
                Any path with a part that starts with hazel-eph- is refused, except under the two folders exempt from
                every path rule (tests/fixtures/ and results/zr6ga2ni/): scripts/bridge_phonon_records.py, scripts/eph_gpu.py
                and scripts/eph_read.py give that name to what they make from our own phonon runs.
                A PRECHECK_FAILED.txt is not an input: it carries pre-check numbers, and a pre-check for a candidate
                computed after 2026-11-19 is not ruled on (AGENTS.md), so a new one is refused; the three that are
                already public stay (PUBLIC_PRECHECK_NOTES, matched on the exact path as git writes it). Their text may
                not change: both modes read the index entry of each (git ls-files -s, git cat-file blob) and refuse
                one that is not a regular file or whose text (line endings made LF) differs from the pinned SHA-256
                (PUBLIC_PRECHECK_NOTE_SHA256). No entry passes (a deletion), and so does the same text added again (a
                merge brings it in as an add). --tracked, run by pytest and CI, finds a change that came by a route that
                runs no pre-commit hook.
                .gitignore holds nearly the same lists so that `git add -A` does not stage them; it is case-sensitive and
                the hook is not, and the two differ in a few places that the 2026-12-12 section of
                docs/hazel-candidates.md lists. The hook is the backstop.
  content rule  blocks an added line that names a guarded candidate and gives a Tc, lambda or omega_log number within
                40 characters of the label. precheck.csv may not gain a Tc or lambda column. It also blocks an added line
                that holds the id of one of our own phonon records (hazel-eph:<name>:<hash>) or a result file's count of
                private training rows ("private_rows"), so a renamed text copy of either is still refused. Not caught by
                content: a renamed binary file (.npz, .gz), and values copied out of these files into a table or a text
                that holds neither the id nor that line.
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
import hashlib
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
# What may be committed under data/benchmarks/candidates/ (lower case; see the docstring). Keep .gitignore in step.
CANDIDATE_TOP_FILES = {"precheck.csv", "pp-available.txt"}
CANDIDATE_PACKAGE_FILES = {"package.json", "chain.conf", "smoke-edits.tsv"}
# Pre-check notes that were already public when the owner widened the rule (2026-12-04), at their exact, case-sensitive
# paths. They hold pre-check numbers; deleting them would not undo the disclosure, so they stay. Any other
# PRECHECK_FAILED.txt is a new pre-check row, which AGENTS.md says to ask the owner about first. Keep .gitignore in step.
# The value is the SHA-256 of the note's text with line endings made LF. --tracked (pytest and CI) compares it, so a change
# that reaches the repository by a route that runs no pre-commit hook (cherry-pick, revert, rebase, a fast-forward merge,
# --no-verify) is still found. Each note was last committed before the owner's decision of 2026-12-04 14:51 UTC.
PUBLIC_PRECHECK_NOTE_SHA256 = {
    "data/benchmarks/candidates/namgpb2tet/PRECHECK_FAILED.txt":
        "fbdf114d0cf3abcfa360805db0cf1629090d371449a1489f7134c32b2f77e501",
    "data/benchmarks/candidates/re3ir/PRECHECK_FAILED.txt":
        "323ea55f40ff179526a4224d24df2ed6f14b0d4205576413e3987641dadfe9f2",
    "data/benchmarks/candidates/srauh3/PRECHECK_FAILED.txt":
        "d074e6fa1d842a0bacf73946fdbae410b028e1569245cf71ae490ae64a637450",
}
PUBLIC_PRECHECK_NOTES = frozenset(PUBLIC_PRECHECK_NOTE_SHA256)
HAZEL_RECORDS_PREFIX = "data/training/hazel-"
# Folders, records and bundles made from our own phonon runs (scripts/bridge_phonon_records.py, scripts/eph_gpu.py)
EPH_RECORDS = re.compile(r"(^|/)hazel-eph-")
EPH_RECORD_LINE = re.compile(r"hazel-eph:[a-z0-9-]+:[0-9a-f]{12}|\"private_rows\"\s*:\s*[1-9]")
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


def candidate_folder_reason(p: str) -> str | None:
    """Reason a lower-case repo-relative path under data/benchmarks/candidates/ is not an input file, or None."""
    prefix = CANDIDATE_DIR + "/"
    if not p.startswith(prefix):
        return None
    parts = p[len(prefix):].split("/")
    top = parts[0]
    if top in BENCHMARK:
        return None  # the published benchmark
    if len(parts) == 1:
        if top in CANDIDATE_TOP_FILES:
            return None
    elif top == "pp":
        if len(parts) == 2 and parts[1].endswith(".upf") and parts[1] != ".upf":
            return None
    elif len(parts) == 2:
        if parts[1] == f"{top}.cif" or parts[1] in CANDIDATE_PACKAGE_FILES:
            return None
        if parts[1] == "precheck_failed.txt":
            return ("a PRECHECK_FAILED.txt carries pre-check numbers, and a pre-check for a candidate computed after "
                    "2026-11-19 is not ruled on (AGENTS.md): ask the owner before adding one")
    elif len(parts) == 3 and parts[1] == "run" and parts[2].endswith(".in") and parts[2] != ".in":
        return None
    return ("a candidate folder holds input files only (<name>.cif, package.json, chain.conf, smoke-edits.tsv, "
            "run/*.in); this file is not one of them, so it may be a result")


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
    if p.startswith(HAZEL_RECORDS_PREFIX):
        return "data/training/hazel-* holds the records of reviewed candidate results (promote_dft_results.py writes it); keep it uncommitted"
    if EPH_RECORDS.search(p):
        return "hazel-eph-* holds records of our own phonon runs, or a bundle or run made from them; keep it uncommitted"
    if path in PUBLIC_PRECHECK_NOTES:  # the raw path, as git writes it: no case, "./" or backslash spelling is exempt
        return None
    reason = candidate_folder_reason(p)
    if reason:
        return reason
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
    if any(EPH_RECORD_LINE.search(line) for line in lines):
        return [f"{path}: an added line holds a record of one of our own phonon runs, or the result of a network trained on one"]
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
              "--diff-filter=ACMRT")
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


def check_public_notes(root: Path) -> list[str]:
    """Problems with the three public pre-check notes as the index holds them (what is staged, or tracked): an entry that is
    not a regular file (a link, a submodule), an unresolved merge entry, or text that differs from what was public. No entry
    is allowed (a deletion is), and so is the same text added again (a merge brings it in as an add). It reads the index, not
    the working tree, so a file deleted on disk but still in the index is still checked."""
    problems = []
    reason = ("a public pre-check note must not change (it must be a regular file with the text that was public): new "
              "numbers in it would be a new disclosure, and a pre-check for a candidate computed after 2026-11-19 is not "
              "ruled on (AGENTS.md): ask the owner")
    listing = git(root, "ls-files", "-s", "-z", "--", *sorted(PUBLIC_PRECHECK_NOTE_SHA256))
    for record in listing.split("\0"):
        if not record:
            continue
        meta, _, path = record.partition("\t")
        mode, oid, stage = meta.split()
        want = PUBLIC_PRECHECK_NOTE_SHA256.get(path)
        if want is None:
            continue
        if mode != "100644" or stage != "0":
            problems.append(f"{path}: {reason} (mode {mode}, merge stage {stage})")
            continue
        # --no-replace-objects: a local `git replace` ref must not make other text read as the pinned text
        blob = subprocess.run(["git", "--no-replace-objects", "cat-file", "blob", oid], cwd=root, capture_output=True)
        if blob.returncode != 0 or hashlib.sha256(blob.stdout.replace(b"\r\n", b"\n")).hexdigest() != want:
            problems.append(f"{path}: {reason}")
    return problems


def check_paths(paths: list[str], names: set[str]) -> list[str]:
    problems = []
    for path in paths:
        reason = blocked_path(path, names)
        if reason:
            problems.append(f"{path}: {reason}")
    return problems


def check_staged(root: Path) -> list[str]:
    names, problems = guarded_names(root)
    staged = git(root, "diff", "--cached", "--name-only", "--diff-filter=ACMRT", "-z").split("\0")
    problems += check_paths([n for n in staged if n], names)
    problems += check_public_notes(root)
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
            [n for n in git(root, "ls-files", "-z").split("\0") if n], names) + check_public_notes(root)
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

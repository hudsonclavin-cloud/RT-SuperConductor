"""RT-HOPEFULLY/ is append-only (scripts/check_rt_hopefully.py), and its ledger matches what the folder holds."""
import csv
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_hazel_privacy as privacy  # noqa: E402
import check_rt_hopefully as chk  # noqa: E402

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
FOLDER = ROOT / "RT-HOPEFULLY"
PRIVATE_PREFIX = "data/raw/local/rt-hopefully/"
HEADER = b"event_utc,entry,event,file,sha256,note\n"


def git(repo, *args, check=True):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false",
                           *args], cwd=repo, check=check, capture_output=True, text=True)


def commit(repo, message="c"):
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "symbolic-ref", "HEAD", "refs/heads/main")
    base = tmp_path / "RT-HOPEFULLY"
    (base / "entries/a").mkdir(parents=True)
    (base / "LEDGER.csv").write_bytes(HEADER)
    (base / "entries/a/prediction.md").write_text("the claim\n", encoding="utf-8")
    commit(tmp_path, "first")
    return tmp_path


def append_ledger(repo, line):
    with (repo / "RT-HOPEFULLY/LEDGER.csv").open("ab") as handle:
        handle.write(line.encode() + b"\n")


# --- the real folder ---------------------------------------------------------------------------------------------

def test_the_real_history_follows_the_rule():
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    if os.environ.get("CI") == "true":
        assert not chk.is_shallow(ROOT), "CI must check out the full history (fetch-depth: 0), or this test proves nothing"
    assert chk.check_history(ROOT) == []


def ledger_rows():
    with (FOLDER / "LEDGER.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def ledger_problems(rows, held, private_present=None):
    """Problems between ledger rows and the hashes of the tracked files. A row for a private values file may point at a
    file that is not here; if it is here, the hash must match."""
    problems, listed = [], {}
    for row in rows:
        name = row["file"]
        if name in listed:
            problems.append(f"{name} is in the ledger twice")
        listed[name] = row["sha256"]
        if name.startswith(PRIVATE_PREFIX):
            if private_present and name in private_present and private_present[name] != row["sha256"]:
                problems.append(f"{name} differs from its ledger hash")
        elif name not in held:
            problems.append(f"{name} is in the ledger but is not a tracked entry or data file")
        elif held[name] != row["sha256"]:
            problems.append(f"{name} differs from its ledger hash")
    for name in held:
        if name not in listed:
            problems.append(f"{name} is not in the ledger")
    return problems


def held_hashes():
    return {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for sub in ("entries", "data") for p in (FOLDER / sub).rglob("*") if p.is_file()}


def test_the_ledger_has_its_columns_and_ends_with_a_newline():
    data = (FOLDER / "LEDGER.csv").read_bytes()
    assert data.endswith(b"\n")
    assert data.splitlines(keepends=True)[0] == HEADER


def test_every_entry_and_data_file_is_in_the_ledger_once_with_its_hash():
    assert ledger_problems(ledger_rows(), held_hashes()) == []


def test_a_private_values_row_may_point_at_a_file_that_is_not_here():
    row = {"file": PRIVATE_PREFIX + "x/values.json", "sha256": "abc"}
    assert ledger_problems([row], {}) == []
    assert ledger_problems([row], {}, {row["file"]: "abc"}) == []
    assert ledger_problems([row], {}, {row["file"]: "different"})


def test_the_ledger_test_catches_a_changed_a_missing_and_a_repeated_row():
    held = {"RT-HOPEFULLY/entries/a/p.md": "h1"}
    good = {"file": "RT-HOPEFULLY/entries/a/p.md", "sha256": "h1"}
    assert ledger_problems([good], held) == []
    assert ledger_problems([{**good, "sha256": "other"}], held)
    assert ledger_problems([], held)
    assert ledger_problems([good, good], held)
    assert ledger_problems([{"file": "RT-HOPEFULLY/entries/a/gone.md", "sha256": "x"}], held)


def test_every_entry_has_a_prediction_and_a_process_file():
    entries = [p for p in (FOLDER / "entries").iterdir() if p.is_dir()]
    assert entries
    for entry in entries:
        assert (entry / "prediction.md").is_file() and (entry / "process.md").is_file(), entry.name


def test_the_template_has_the_five_files():
    names = {p.name for p in (FOLDER / "TEMPLATE-v1").iterdir()}
    assert names == {"prediction.md", "process.md", "outcome.md", "postmortem.md", "fix.md"}


def test_no_entry_file_quotes_a_candidate_value_next_to_a_label():
    """The folder holds claims and reasons; numbers for candidates live under data/raw/local/ (RT-HOPEFULLY/README.md)."""
    names, _ = privacy.guarded_names(ROOT)
    for path in FOLDER.rglob("*"):
        if path.is_file():
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                assert not privacy.value_line(line, names), f"{path.relative_to(ROOT)}:{number}"


def test_the_readme_asks_for_a_nonce_and_does_not_record_a_size():
    text = (FOLDER / "README.md").read_text(encoding="utf-8")
    assert "nonce" in text and "not its size" in text


def test_the_template_does_not_ask_for_a_size_in_the_ledger():
    """README rule 6 records the hash and nothing else about the private file; the template must say the same."""
    text = (FOLDER / "TEMPLATE-v1" / "prediction.md").read_text(encoding="utf-8")
    assert "SHA-256" in text and "size" not in text.lower()


def test_the_readme_gives_the_way_to_rewrite_an_unpushed_draft_and_forbids_no_verify():
    text = (FOLDER / "README.md").read_text(encoding="utf-8")
    assert "git reset --soft" in text and "--no-verify" in text and "--amend" in text


# --- the checker, on small repositories --------------------------------------------------------------------------

@needs_git
def test_adding_files_and_ledger_lines_is_allowed(repo):
    base = repo / "RT-HOPEFULLY"
    (base / "entries/a/process.md").write_text("how\n", encoding="utf-8")
    (base / "entries/b").mkdir()
    (base / "entries/b/prediction.md").write_text("another\n", encoding="utf-8")
    append_ledger(repo, "2026-12-05T00:00:00Z,a,opened,RT-HOPEFULLY/entries/a/process.md,x,n")
    assert chk.check_staged(repo) == []
    commit(repo, "more")
    assert chk.check_history(repo) == []


@needs_git
def test_editing_a_committed_file_is_caught_before_and_after_the_commit(repo):
    (repo / "RT-HOPEFULLY/entries/a/prediction.md").write_text("a changed claim\n", encoding="utf-8")
    git(repo, "add", "-A")
    assert any("prediction.md" in p and "changed" in p for p in chk.check_staged(repo))
    git(repo, "commit", "-q", "-m", "bad")
    assert any("prediction.md" in p for p in chk.check_history(repo))


@needs_git
def test_a_change_that_is_later_reverted_still_shows_in_the_history(repo):
    path = repo / "RT-HOPEFULLY/entries/a/prediction.md"
    path.write_text("changed\n", encoding="utf-8")
    commit(repo, "bad")
    path.write_text("the claim\n", encoding="utf-8")
    commit(repo, "revert")
    assert any("prediction.md" in p for p in chk.check_history(repo))


@needs_git
def test_deleting_or_renaming_is_caught(repo):
    base = repo / "RT-HOPEFULLY/entries/a"
    (base / "prediction.md").rename(base / "renamed.md")
    git(repo, "add", "-A")
    assert any("prediction.md" in p and "deleted or renamed" in p for p in chk.check_staged(repo))
    (base / "renamed.md").unlink()
    git(repo, "add", "-A")
    assert any("prediction.md" in p for p in chk.check_staged(repo))


@needs_git
def test_a_mode_change_is_caught(repo):
    git(repo, "update-index", "--chmod=+x", "RT-HOPEFULLY/entries/a/prediction.md")
    assert any("file mode changed" in p for p in chk.check_staged(repo))


@needs_git
def test_two_paths_that_differ_only_in_case_are_caught(repo):
    blob = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=repo, input="x\n", capture_output=True, text=True,
                          check=True).stdout.strip()
    git(repo, "update-index", "--add", "--cacheinfo", f"100644,{blob},RT-HOPEFULLY/entries/a/Prediction.md")
    assert any("differ only in case" in p for p in chk.check_staged(repo))


@needs_git
def test_editing_a_ledger_line_is_caught_in_both_modes(repo):
    ledger = repo / "RT-HOPEFULLY/LEDGER.csv"
    append_ledger(repo, "2026-12-05T00:00:00Z,a,opened,f,h,n")
    commit(repo, "line")
    ledger.write_bytes(ledger.read_bytes().replace(b",opened,", b",outcome,"))
    git(repo, "add", "-A")
    assert any("LEDGER.csv" in p and "other than by adding lines" in p for p in chk.check_staged(repo))
    git(repo, "commit", "-q", "-m", "bad")
    assert any("LEDGER.csv" in p for p in chk.check_history(repo))


@needs_git
def test_extending_a_ledger_line_with_no_newline_is_caught(repo):
    ledger = repo / "RT-HOPEFULLY/LEDGER.csv"
    with ledger.open("ab") as handle:
        handle.write(b"2026-12-05T00:00:00Z,a,opened,f,h,n")  # no newline
    git(repo, "add", "-A")
    assert any("does not end with a newline" in p for p in chk.check_staged(repo))
    git(repo, "commit", "-q", "-m", "unterminated")
    with ledger.open("ab") as handle:
        handle.write(b" and more\n")
    git(repo, "add", "-A")
    assert any("LEDGER.csv" in p and "no newline" in p for p in chk.check_staged(repo))


@needs_git
def test_files_outside_the_folder_are_not_looked_at(repo):
    (repo / "other.txt").write_text("x\n", encoding="utf-8")
    commit(repo, "other")
    (repo / "other.txt").write_text("y\n", encoding="utf-8")
    git(repo, "add", "-A")
    assert chk.check_staged(repo) == [] and chk.check_history(repo) == []


@needs_git
def test_a_repository_with_no_commit_yet_passes_the_staged_check(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "RT-HOPEFULLY").mkdir()
    (tmp_path / "RT-HOPEFULLY/LEDGER.csv").write_bytes(HEADER)
    git(tmp_path, "add", "-A")
    assert chk.check_staged(tmp_path) == []


@needs_git
def test_a_file_added_on_a_side_branch_and_dropped_by_a_merge_is_caught(repo):
    git(repo, "checkout", "-q", "-b", "side")
    (repo / "RT-HOPEFULLY/entries/b").mkdir()
    (repo / "RT-HOPEFULLY/entries/b/prediction.md").write_text("side\n", encoding="utf-8")
    commit(repo, "side adds b")
    git(repo, "checkout", "-q", "main")
    (repo / "RT-HOPEFULLY/entries/a/process.md").write_text("main\n", encoding="utf-8")
    commit(repo, "main moves on")
    git(repo, "merge", "-q", "-s", "ours", "side", "-m", "drop the side branch")
    assert not (repo / "RT-HOPEFULLY/entries/b/prediction.md").exists()
    assert any("entries/b/prediction.md" in p and "deleted" in p for p in chk.check_history(repo))


@needs_git
def test_a_merge_in_progress_that_drops_the_merged_in_side_is_caught_before_it_is_committed(repo):
    git(repo, "checkout", "-q", "-b", "side")
    (repo / "RT-HOPEFULLY/entries/b").mkdir()
    (repo / "RT-HOPEFULLY/entries/b/prediction.md").write_text("side\n", encoding="utf-8")
    commit(repo, "side adds b")
    git(repo, "checkout", "-q", "main")
    (repo / "RT-HOPEFULLY/entries/a/process.md").write_text("main\n", encoding="utf-8")
    commit(repo, "main moves on")
    git(repo, "merge", "-q", "-s", "ours", "--no-commit", "side")
    assert any("entries/b/prediction.md" in p and "deleted or renamed" in p for p in chk.check_staged(repo))


@needs_git
def test_two_branches_that_each_append_a_ledger_line_are_not_a_false_alarm(repo):
    git(repo, "checkout", "-q", "-b", "side")
    append_ledger(repo, "2026-12-05T01:00:00Z,s,opened,RT-HOPEFULLY/entries/s/prediction.md,s,side line")
    commit(repo, "side line")
    git(repo, "checkout", "-q", "main")
    append_ledger(repo, "2026-12-05T02:00:00Z,m,opened,RT-HOPEFULLY/entries/m/prediction.md,m,main line")
    commit(repo, "main line")
    merged = git(repo, "merge", "--no-ff", "--no-edit", "side", check=False)
    assert merged.returncode != 0, "the two appended lines should conflict"
    # The first parent's lines stay first and the merged-in line follows.
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(
        HEADER + b"2026-12-05T02:00:00Z,m,opened,RT-HOPEFULLY/entries/m/prediction.md,m,main line\n"
        b"2026-12-05T01:00:00Z,s,opened,RT-HOPEFULLY/entries/s/prediction.md,s,side line\n")
    git(repo, "add", "-A")
    assert chk.check_staged(repo) == []
    git(repo, "commit", "-q", "--no-edit")
    assert chk.check_history(repo) == []


@needs_git
def test_a_merge_that_loses_a_ledger_line_is_caught(repo):
    git(repo, "checkout", "-q", "-b", "side")
    append_ledger(repo, "2026-12-05T01:00:00Z,s,opened,f,s,side line")
    commit(repo, "side line")
    git(repo, "checkout", "-q", "main")
    append_ledger(repo, "2026-12-05T02:00:00Z,m,opened,f,m,main line")
    commit(repo, "main line")
    git(repo, "merge", "--no-ff", "--no-edit", "side", check=False)
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(HEADER + b"2026-12-05T02:00:00Z,m,opened,f,m,main line\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-edit")
    assert any("LEDGER.csv" in p and "missing, changed or out of order" in p for p in chk.check_history(repo))


@needs_git
def test_a_shallow_clone_is_reported_as_unable_to_prove_the_rule(repo, tmp_path_factory):
    (repo / "RT-HOPEFULLY/entries/a/prediction.md").write_text("edited\n", encoding="utf-8")
    commit(repo, "bad edit")
    clone = tmp_path_factory.mktemp("shallow")
    git(clone, "clone", "-q", "--depth", "1", f"file://{repo}", str(clone / "c"))
    assert chk.shallow_warning(clone / "c")
    assert chk.shallow_warning(repo) == ""
    assert chk.check_history(clone / "c") == []  # the bad commit is out of sight, and the warning says so
    assert any("prediction.md" in p for p in chk.check_history(repo))


def two_branches_that_each_appended(repo):
    """`main` appended line A, `side` appended line B, both from the same base. Leaves main checked out."""
    git(repo, "checkout", "-q", "-b", "side")
    append_ledger(repo, "2026-12-05T01:00:00Z,s,opened,f,s,line B")
    commit(repo, "side appends B")
    git(repo, "checkout", "-q", "main")
    append_ledger(repo, "2026-12-05T02:00:00Z,m,opened,f,m,line A")
    commit(repo, "main appends A")


LINE_A = b"2026-12-05T02:00:00Z,m,opened,f,m,line A\n"
LINE_B = b"2026-12-05T01:00:00Z,s,opened,f,s,line B\n"


@needs_git
def test_merging_in_either_direction_is_not_a_false_alarm_and_does_not_lock_the_history(repo):
    """A feature branch merges main (B then A), and main then merges the feature branch. Both are ordinary."""
    two_branches_that_each_appended(repo)
    git(repo, "checkout", "-q", "side")
    git(repo, "merge", "--no-ff", "--no-edit", "main", check=False)
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(HEADER + LINE_B + LINE_A)
    git(repo, "add", "-A")
    assert chk.check_staged(repo) == []
    git(repo, "commit", "-q", "--no-edit")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "--no-ff", "--no-edit", "side")
    assert (repo / "RT-HOPEFULLY/LEDGER.csv").read_bytes() == HEADER + LINE_B + LINE_A
    assert chk.check_history(repo) == []


def squash_a_branch_that_merged_main(repo, ledger_after_merge):
    """`side` merges main and resolves the ledger as given, then main squash-merges `side` (a plain commit on main)."""
    two_branches_that_each_appended(repo)
    git(repo, "checkout", "-q", "side")
    git(repo, "merge", "--no-ff", "--no-edit", "main", check=False)
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(ledger_after_merge)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--no-edit")
    git(repo, "checkout", "-q", "main")
    git(repo, "merge", "--squash", "side")
    git(repo, "commit", "-q", "-m", "squash side")


@needs_git
def test_a_squash_merge_is_fine_when_the_branch_put_the_mainlines_ledger_lines_first(repo):
    squash_a_branch_that_merged_main(repo, HEADER + LINE_A + LINE_B)
    assert chk.check_history(repo) == []


@needs_git
def test_a_squash_merge_fails_the_history_if_the_branch_put_its_own_ledger_line_first(repo):
    """This is why the README says to resolve with the mainline's lines first: a squash is a plain commit on main."""
    squash_a_branch_that_merged_main(repo, HEADER + LINE_B + LINE_A)
    assert any("LEDGER.csv" in p and "other than by adding lines" in p for p in chk.check_history(repo))


@needs_git
def test_a_line_that_only_the_merge_adds_may_come_at_the_end_but_not_in_the_middle(repo):
    two_branches_that_each_appended(repo)
    git(repo, "merge", "--no-ff", "--no-edit", "side", check=False)
    ledger = repo / "RT-HOPEFULLY/LEDGER.csv"
    own = b"2026-12-05T03:00:00Z,x,note,f,x,the merge noted something\n"
    ledger.write_bytes(HEADER + LINE_A + LINE_B + own)
    git(repo, "add", "-A")
    assert chk.check_staged(repo) == []
    ledger.write_bytes(HEADER + LINE_A + own + LINE_B)
    git(repo, "add", "-A")
    assert any("added a line of its own" in p for p in chk.check_staged(repo))


@needs_git
def test_a_merge_that_edits_one_of_the_parents_lines_is_caught(repo):
    two_branches_that_each_appended(repo)
    git(repo, "merge", "--no-ff", "--no-edit", "side", check=False)
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(HEADER + LINE_A + LINE_B.replace(b"line B", b"edited"))
    git(repo, "add", "-A")
    assert any("LEDGER.csv" in p for p in chk.check_staged(repo))


@needs_git
def test_a_ledger_that_is_not_one_csv_record_per_line_is_refused(repo):
    ledger = repo / "RT-HOPEFULLY/LEDGER.csv"
    for bad in (b"2026-12-05T00:00:00Z,a,opened,f,h,\"an open quote\n",   # a quote that never closes
                b"2026-12-05T00:00:00Z,a,opened,f,h\n",                   # five fields
                b"2026-12-05T00:00:00Z,a,opened,f,h,\"two\nlines\"\n",    # a record that spans two lines
                b"\n"):                                                   # a blank line
        ledger.write_bytes(HEADER + bad)
        git(repo, "add", "-A")
        assert any("LEDGER.csv" in p for p in chk.check_staged(repo)), bad
    ledger.write_bytes(HEADER + b"2026-12-05T00:00:00Z,a,opened,f,h,\"a note, with a comma\"\n")
    git(repo, "add", "-A")
    assert chk.check_staged(repo) == []


def test_both_hooks_exist_are_executable_and_run_the_two_checks():
    hooks = ROOT / ".githooks"
    for name in ("pre-commit", "pre-merge-commit"):
        assert os.access(hooks / name, os.X_OK), name
    assert "check_rt_hopefully.py" in (hooks / "pre-commit").read_text(encoding="utf-8")
    assert "check_hazel_privacy.py" in (hooks / "pre-commit").read_text(encoding="utf-8")
    assert "pre-commit" in (hooks / "pre-merge-commit").read_text(encoding="utf-8")


def install_hooks(repo):
    """Copy the real hooks and the two checkers into a scratch repository and commit them. core.hooksPath is not set."""
    (repo / ".githooks").mkdir()
    (repo / "scripts").mkdir()
    for name in ("pre-commit", "pre-merge-commit"):
        shutil.copy2(ROOT / ".githooks" / name, repo / ".githooks" / name)
    for name in ("check_rt_hopefully.py", "check_hazel_privacy.py"):
        shutil.copy2(ROOT / "scripts" / name, repo / "scripts" / name)
    (repo / "data/benchmarks/candidates").mkdir(parents=True)
    shutil.copy2(ROOT / "data/benchmarks/candidates/precheck.csv", repo / "data/benchmarks/candidates/precheck.csv")
    commit(repo, "hooks and scripts")


@needs_git
def test_a_clean_merge_of_a_branch_that_already_merged_main_passes_the_real_hooks(repo):
    """The hook must not false-alarm on an ordinary merge: a feature branch merges main (ledger B then A), then main
    merges the feature branch. Git runs pre-merge-commit for the second one, before it has written MERGE_HEAD."""
    install_hooks(repo)
    two_branches_that_each_appended(repo)
    git(repo, "config", "core.hooksPath", ".githooks")
    git(repo, "checkout", "-q", "side")
    git(repo, "merge", "--no-ff", "--no-edit", "main", check=False)  # conflicts on the ledger
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(HEADER + LINE_B + LINE_A)
    git(repo, "add", "-A")
    assert git(repo, "commit", "-q", "--no-edit", check=False).returncode == 0  # pre-commit, MERGE_HEAD present
    git(repo, "checkout", "-q", "main")
    done = git(repo, "merge", "--no-ff", "--no-edit", "side", check=False)  # pre-merge-commit, MERGE_HEAD absent
    assert done.returncode == 0, done.stderr
    assert (repo / "RT-HOPEFULLY/LEDGER.csv").read_bytes() == HEADER + LINE_B + LINE_A
    assert chk.check_history(repo) == []


@needs_git
def test_the_merge_flag_needs_only_heads_ledger_lines_to_stay_in_order(repo):
    """With --merge the other parents are unknown: HEAD's lines may have the other side's lines among them."""
    append_ledger(repo, LINE_A.decode().rstrip("\n"))
    commit(repo, "A")
    ledger = repo / "RT-HOPEFULLY/LEDGER.csv"
    ledger.write_bytes(HEADER + LINE_B + LINE_A)
    git(repo, "add", "-A")
    assert chk.check_staged(repo, merge_unknown=True) == []
    assert any("other than by adding lines" in p for p in chk.check_staged(repo))       # a plain commit may not do this
    ledger.write_bytes(HEADER + LINE_B)                                                  # HEAD's line is gone
    git(repo, "add", "-A")
    assert any("out of order" in p or "missing" in p for p in chk.check_staged(repo, merge_unknown=True))
    ledger.write_bytes(HEADER + LINE_A.replace(b"line A", b"edited"))                    # HEAD's line is edited
    git(repo, "add", "-A")
    assert chk.check_staged(repo, merge_unknown=True)


def test_the_merge_flag_goes_only_with_the_staged_mode():
    with pytest.raises(SystemExit):
        chk.main(["--history", "--merge"])


@needs_git
def test_a_clean_merge_that_brings_in_an_edit_is_stopped_by_the_real_hook(repo):
    """Git runs pre-merge-commit, not pre-commit, for a merge with nothing to resolve. Run the real hook scripts through git."""
    install_hooks(repo)
    git(repo, "checkout", "-q", "-b", "side")
    (repo / "RT-HOPEFULLY/entries/a/prediction.md").write_text("a changed claim\n", encoding="utf-8")
    commit(repo, "side edits a committed file")
    git(repo, "checkout", "-q", "main")
    (repo / "unrelated.txt").write_text("x\n", encoding="utf-8")
    commit(repo, "main moves on")
    before = git(repo, "rev-parse", "HEAD").stdout
    git(repo, "config", "core.hooksPath", ".githooks")
    done = git(repo, "merge", "--no-ff", "--no-edit", "side", check=False)
    assert done.returncode != 0, "the merge should have been refused"
    assert "prediction.md" in done.stderr and "changed since HEAD" in done.stderr
    assert git(repo, "rev-parse", "HEAD").stdout == before  # no merge commit was made


@needs_git
def test_a_clean_merge_that_drops_a_file_is_not_visible_to_the_hook_but_is_caught_by_the_history(repo):
    """Git does not write MERGE_HEAD before pre-merge-commit for a merge with nothing to resolve, so the hook cannot see
    what the merged-in side held. Say so in a test, so that nobody relies on the hook for it."""
    git(repo, "checkout", "-q", "-b", "side")
    (repo / "RT-HOPEFULLY/entries/b").mkdir()
    (repo / "RT-HOPEFULLY/entries/b/prediction.md").write_text("side\n", encoding="utf-8")
    commit(repo, "side adds b")
    git(repo, "checkout", "-q", "main")
    (repo / "RT-HOPEFULLY/entries/a/process.md").write_text("main\n", encoding="utf-8")
    commit(repo, "main moves on")
    git(repo, "merge", "-s", "ours", "--no-edit", "side")
    assert chk.merge_heads(repo) == []  # no MERGE_HEAD once the merge is committed; during the hook it was not there either
    assert any("entries/b/prediction.md" in p and "deleted" in p for p in chk.check_history(repo))


@needs_git
def test_a_ledger_line_inserted_in_the_middle_is_caught_in_the_history(repo):
    append_ledger(repo, "2026-12-05T01:00:00Z,a,opened,f,1,first")
    append_ledger(repo, "2026-12-05T03:00:00Z,a,opened,f,3,third")
    commit(repo, "two lines")
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(
        HEADER + b"2026-12-05T01:00:00Z,a,opened,f,1,first\n2026-12-05T02:00:00Z,a,opened,f,2,slipped in\n"
        b"2026-12-05T03:00:00Z,a,opened,f,3,third\n")
    commit(repo, "insert in the middle")
    assert any("LEDGER.csv" in p and "other than by adding lines" in p for p in chk.check_history(repo))


@needs_git
def test_reordered_ledger_lines_are_caught_in_the_history(repo):
    append_ledger(repo, "2026-12-05T01:00:00Z,a,opened,f,1,first")
    append_ledger(repo, "2026-12-05T02:00:00Z,a,opened,f,2,second")
    commit(repo, "two lines")
    (repo / "RT-HOPEFULLY/LEDGER.csv").write_bytes(
        HEADER + b"2026-12-05T02:00:00Z,a,opened,f,2,second\n2026-12-05T01:00:00Z,a,opened,f,1,first\n")
    commit(repo, "reorder")
    problems = chk.check_history(repo)
    assert any("LEDGER.csv" in p and "other than by adding lines" in p for p in problems)
    assert any("out of order" in p for p in problems)


@needs_git
def test_a_ledger_edit_that_is_later_undone_still_shows_in_the_history(repo):
    ledger = repo / "RT-HOPEFULLY/LEDGER.csv"
    append_ledger(repo, "2026-12-05T01:00:00Z,a,opened,f,1,first")
    commit(repo, "line")
    good = ledger.read_bytes()
    ledger.write_bytes(good.replace(b",first", b",edited"))
    commit(repo, "edit")
    ledger.write_bytes(good)
    commit(repo, "undo")
    assert any("LEDGER.csv" in p for p in chk.check_history(repo))


@pytest.mark.skipif(not hasattr(os, "symlink"), reason="needs symbolic links")
@needs_git
def test_a_symbolic_link_is_refused_so_that_a_file_cannot_change_behind_git(repo):
    (repo / "docs").mkdir()
    (repo / "docs/target.md").write_text("one\n", encoding="utf-8")
    os.symlink("../../../docs/target.md", repo / "RT-HOPEFULLY/entries/a/linked.md")
    git(repo, "add", "-A")
    assert any("linked.md" in p and "a symbolic link" in p for p in chk.check_staged(repo))
    git(repo, "commit", "-q", "-m", "link")
    (repo / "docs/target.md").write_text("two\n", encoding="utf-8")
    commit(repo, "edit the target")
    assert any("linked.md" in p and "a symbolic link" in p for p in chk.check_history(repo))


@needs_git
def test_a_submodule_entry_is_refused(repo):
    git(repo, "update-index", "--add", "--cacheinfo",
        "160000,1111111111111111111111111111111111111111,RT-HOPEFULLY/entries/a/sub")
    assert any("sub" in p and "a submodule" in p for p in chk.check_staged(repo))


@needs_git
def test_a_folder_that_differs_from_the_name_only_in_case_is_refused(repo):
    (repo / "rt-hopefully").mkdir()
    (repo / "rt-hopefully/x.md").write_text("x\n", encoding="utf-8")
    git(repo, "add", "-A")
    assert any("rt-hopefully/" in p and "another case" in p for p in chk.check_staged(repo))
    git(repo, "commit", "-q", "-m", "lookalike")
    assert any("rt-hopefully/" in p for p in chk.check_history(repo))

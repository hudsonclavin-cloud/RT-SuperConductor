"""The Hazel privacy check (scripts/check_hazel_privacy.py) blocks candidate results and quoted values."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_hazel_privacy as chk  # noqa: E402

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
NAMES = {"lirun", "namgpb2", "sbte2", "fakecand"}


@pytest.mark.parametrize("path", [
    "data/raw/hazel/namgpb2-full-results.tgz", "results/namgpb2/report.json", "results/csir2p2/lambda",
    "Results/NaMgPb2/report.json", "results\\y.json", "notes/elph_dir/a2Fq2r.50.1", "x/lirun.gamma.dyn",
    "x/sbte2.dyn1", "x/sbte2.dyn1.xml", "x/lirun.dyn.gz", "x/lambda.dat", "x/lambda.tgz", "x/a2F.dat",
    "x/a2F.dos1", "x/alpha2F.dat", "x/lirun.a2Fsave", "x/matdyn.freq.gp", "x/lirun.freq", "x/lirun.fc",
    "x/lirun.epw.out", "x/ph.out", "x/elph.inp_lambda.1", "run/lirun.phsave/dynmat.1.0.xml",
    "notes/lirun_report.json", "results-backup/lirun/report.json", "scratch/lirun/a.dat"])
def test_candidate_paths_are_blocked(path):
    assert chk.blocked_path(path, NAMES)


@pytest.mark.parametrize("path", [
    "results/zr6ga2ni/report.json", "results/README.md", "tests/fixtures/phonon/ligair-smoke-coarse.dyn1",
    "docs/hazel-candidates.md", "scripts/phonon_chain_report.py", "data/benchmarks/candidates/precheck.csv",
    "data/benchmarks/candidates/lirun/run/matdyn.in", "data/benchmarks/candidates/lirun/package.json",
    "docs/gate-checks-lirun.json", "scripts/lambda_scan.py", "scripts/a2f.py"])
def test_ordinary_paths_are_allowed(path):
    assert chk.blocked_path(path, NAMES) is None


def test_the_tracked_tree_has_no_blocked_path():
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    assert chk.main(["--tracked"]) == 0


def test_guarded_names_come_from_the_precheck_table_and_the_candidate_folders():
    names, problems = chk.guarded_names(ROOT)
    assert not problems
    assert {"re3ir", "sbte2"} <= names
    assert "zr6ga2ni" not in names and "pp" not in names


@pytest.mark.parametrize("line", [
    "LiRuN: Tc = 5 K", "lirun lambda 0.45", "The NaMgPb2 λ ≈ 0.6 is high", "SbTe2 (Tc of 3 K)",
    "| LiRuN | omega_log 210 |", '{"lirun": {"Tc": 5.1}}', "lirun Tc_AD = 5 K", "lirun Tc(Allen-Dynes) = 5 K",
    "lirun λ_ep = 0.6", "lirun lambda_ep = 0.6", "lirun ω_log = 210", "lirun wlog = 210", "lirun tc = 5 K",
    "lirun TC = 5", "lirun Tc is about 5 K", "lirun critical temperature 5 K", "lirun e-ph coupling 0.6",
    "lirun Tc = .5", "lirun T$_c$ = 5 K"])
def test_a_value_next_to_a_guarded_name_is_caught(line):
    assert chk.value_line(line, NAMES)


@pytest.mark.parametrize("line", [
    "LiRuN passes the pre-check; lowest counted mode 62.1 cm-1", "Tc and lambda are not reported for LiRuN",
    "LiRuNx lambda 0.3", "NbN Tc = 16 K", "results/sbte2 is the lambda folder", "the lambda file for sbte2"])
def test_other_lines_are_not_flagged(line):
    assert chk.value_line(line, NAMES) is None


def test_the_published_benchmark_is_not_guarded():
    names, _ = chk.guarded_names(ROOT)
    assert chk.value_line("Zr6Ga2Ni lambda = 1.2", names) is None


def test_precheck_may_not_gain_a_tc_column():
    assert chk.content_problems("data/benchmarks/candidates/precheck.csv", ["lirun,LiRuN,0 0 0,5.1,tc"], NAMES)
    assert not chk.content_problems("data/benchmarks/candidates/precheck.csv",
                                    ["lirun,LiRuN,0 0 0,12x8x4,package,62.1,no"], NAMES)


def test_the_checkers_own_example_strings_are_exempt():
    assert not chk.content_problems("tests/test_hazel_privacy_check.py", ["lirun Tc = 5"], NAMES)


def run_staged(repo, *config):
    """Run the staged check, with optional git config entries such as diff.noprefix=true."""
    env = dict(os.environ)
    if config:
        env["GIT_CONFIG_COUNT"] = str(len(config))
        for i, item in enumerate(config):
            key, value = item.split("=", 1)
            env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "check_hazel_privacy.py"), "--staged"],
                          cwd=repo, capture_output=True, text=True, env=env)


def stage(repo, relpath, text, binary=False):
    target = repo / relpath
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text if binary else text.encode("utf-8"))
    subprocess.run(["git", "add", "-f", relpath], cwd=repo, check=True)


def make_repo(tmp_path, csv_bytes=b"name,formula\nfakecand,FaKeCd2\n"):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "data/benchmarks/candidates").mkdir(parents=True)
    (tmp_path / "data/benchmarks/candidates/precheck.csv").write_bytes(csv_bytes)
    return tmp_path


@needs_git
def test_the_staged_check_in_a_real_repo(tmp_path):
    repo = make_repo(tmp_path)
    stage(repo, "docs/notes.md", "fakecand passes the pre-check at 62 cm-1\n")
    assert run_staged(repo).returncode == 0

    stage(repo, "docs/notes.md", "fakecand passes the pre-check at 62 cm-1\nFaKeCd2 Tc = 4 K\n")
    done = run_staged(repo)
    assert done.returncode == 1 and "fakecd2" in done.stderr.lower()

    subprocess.run(["git", "reset", "-q"], cwd=repo, check=True)
    stage(repo, "results/fakecand/report.json", "{}\n")
    done = run_staged(repo)
    assert done.returncode == 1 and "results/fakecand/report.json" in done.stderr


@needs_git
def test_a_bom_in_the_precheck_table_does_not_switch_the_guard_off(tmp_path):
    repo = make_repo(tmp_path, b"\xef\xbb\xbfname,formula\nfakecand,FaKeCd2\n")
    stage(repo, "docs/notes.md", "fakecand Tc = 5 K\n")
    done = run_staged(repo)
    assert done.returncode == 1 and "next to the candidate 'fakecand'" in done.stderr


@needs_git
@pytest.mark.parametrize("csv_bytes", [b"nom;formule\nfakecand;FaKeCd2\n", b"name,formula\n", b"\xff\xfe\x00bad"])
def test_a_broken_precheck_table_fails_closed(tmp_path, csv_bytes):
    repo = make_repo(tmp_path, csv_bytes)
    stage(repo, "docs/notes.md", "nothing here\n")
    done = run_staged(repo)
    assert done.returncode == 1 and "precheck.csv" in done.stderr


@needs_git
def test_the_parser_survives_diff_prefix_settings(tmp_path):
    repo = make_repo(tmp_path)
    stage(repo, "docs/notes.md", "fakecand Tc = 5 K\n")
    assert run_staged(repo, "diff.noprefix=true").returncode == 1
    assert run_staged(repo, "diff.mnemonicPrefix=true").returncode == 1


@needs_git
def test_a_candidate_folder_is_guarded_without_a_precheck_row(tmp_path):
    repo = make_repo(tmp_path)
    (repo / "data/benchmarks/candidates/newcand").mkdir()
    stage(repo, "docs/notes.md", "newcand Tc = 5 K\n")
    assert run_staged(repo).returncode == 1


@needs_git
def test_a_renamed_file_with_a_value_is_checked(tmp_path):
    repo = make_repo(tmp_path)
    stage(repo, "docs/a.md", "plain text about fakecand\n" * 3)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x", "--no-verify"],
                   cwd=repo, check=True)
    subprocess.run(["git", "mv", "docs/a.md", "docs/b.md"], cwd=repo, check=True)
    stage(repo, "docs/b.md", "plain text about fakecand\n" * 3 + "fakecand lambda = 0.5\n")
    assert run_staged(repo).returncode == 1


# --- A candidate folder holds inputs only (2026-12-12) ------------------------------------------------------------------
CAND = "data/benchmarks/candidates"


@pytest.mark.parametrize("path", [
    f"{CAND}/lirun/report.json", f"{CAND}/lirun/run/scf.out", f"{CAND}/lirun/run/scf_fit.out",
    f"{CAND}/lirun/run.tgz", f"{CAND}/lirun/run/tmp/lirun.save/data-file-schema.xml",
    f"{CAND}/lirun/CHAIN_MODE.txt", f"{CAND}/lirun/notes.md", f"{CAND}/lirun/lirun-relaxed.cif",
    f"{CAND}/lirun/run/ph.out", f"{CAND}/lirun/run/lirun.save/charge-density.dat",
    f"{CAND}/brandnew/report.json", f"{CAND}/brandnew/run/scf.out",
    # a pre-check note carries pre-check numbers; only the three that were already public are exempt, at their exact paths
    f"{CAND}/lirun/PRECHECK_FAILED.txt", f"{CAND}/brandnew/PRECHECK_FAILED.txt", f"{CAND}/srauh3/precheck_failed.txt",
    f"{CAND}/Re3Ir/PRECHECK_FAILED.txt", f"{CAND}/srauh3/PRECHECK_FAILED.TXT", f"{CAND}/srauh3/sub/PRECHECK_FAILED.txt",
    f"{CAND}/srauh3/PRECHECK_FAILED.txt.bak", f"{CAND}/re3ir/run/PRECHECK_FAILED.txt",
    # the exemption is the raw path git writes: a "./" or backslash spelling of an exempt path is not exempt
    f"./{CAND}/re3ir/PRECHECK_FAILED.txt", "data\\benchmarks\\candidates\\re3ir\\PRECHECK_FAILED.txt",
    # an input name in the wrong place is not an input
    f"{CAND}/lirun/run/tmp/scf.in", f"{CAND}/lirun/run/sub/scf.in", f"{CAND}/lirun/scf.in", f"{CAND}/lirun/run.in",
    f"{CAND}/lirun/run/scf.in.bak", f"{CAND}/lirun/run/.in", f"{CAND}/lirun/package.json/x", f"{CAND}/package.json",
    f"{CAND}/lirun/Package.json.", f"{CAND}/lirun/run/scf.IN.txt", f"{CAND}/other.cif", f"{CAND}/notes.md",
    f"{CAND}/pp/notes.txt", f"{CAND}/pp/sub/x.upf", f"{CAND}/pp/.upf", f"{CAND}/zr6ga2ni-copy/report.json",
    # spelling variants
    "Data/Benchmarks/Candidates/LiRuN/Report.json", "data\\benchmarks\\candidates\\lirun\\run\\scf.out",
    f"./{CAND}/lirun/report.json",
    # the records file that promote_dft_results.py writes by default, and renamed copies of it
    "data/training/hazel-epw-records.json", "data/training/hazel-epw-records-2.json", "Data/Training/Hazel-EPW-Records.json"])
def test_a_candidate_folder_accepts_inputs_only(path):
    assert chk.blocked_path(path, NAMES)


@pytest.mark.parametrize("path", [
    f"{CAND}/lirun/lirun.cif", f"{CAND}/lirun/package.json", f"{CAND}/lirun/chain.conf",
    f"{CAND}/lirun/smoke-edits.tsv", f"{CAND}/lirun/run/scf.in",
    f"{CAND}/srauh3/PRECHECK_FAILED.txt", f"{CAND}/re3ir/PRECHECK_FAILED.txt", f"{CAND}/namgpb2tet/PRECHECK_FAILED.txt",
    f"{CAND}/lirun/run/scf_fit.in", f"{CAND}/lirun/run/ph.in", f"{CAND}/lirun/run/q2r.in",
    f"{CAND}/lirun/run/matdyn.in", f"{CAND}/brandnew/brandnew.cif", f"{CAND}/brandnew/run/scf.in",
    f"{CAND}/pp/Zr_ONCV_PBE_sr.upf", f"{CAND}/precheck.csv", f"{CAND}/pp-available.txt",
    # the published benchmark is exempt from the allowlist
    f"{CAND}/zr6ga2ni/run/report.json", f"{CAND}/zr6ga2ni/run/tmp/zr6ga2ni.save/data-file-schema.xml",
    f"{CAND}/zr6ga2ni/zr6ga2ni.cif", "data/training/harmonized_supercon.csv", "data/training/README.md"])
def test_the_inputs_of_a_candidate_folder_are_allowed(path):
    assert chk.blocked_path(path, NAMES) is None


def test_the_benchmark_is_exempt_from_the_allowlist_but_not_from_the_output_names():
    assert chk.blocked_path(f"{CAND}/zr6ga2ni/run/ph.out", NAMES)
    assert chk.blocked_path(f"{CAND}/zr6ga2ni/lambda", NAMES)


def test_no_tracked_pre_check_note_is_missing_from_the_public_list():
    """A tracked PRECHECK_FAILED.txt that is not in PUBLIC_PRECHECK_NOTES would also fail the tracked-tree check; this names why."""
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    files = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True).stdout.split("\0")
    notes = {f for f in files if f.lower().endswith("precheck_failed.txt")}
    assert notes and notes <= chk.PUBLIC_PRECHECK_NOTES


def test_every_tracked_file_in_a_candidate_folder_passes_the_allowlist():
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    files = subprocess.run(["git", "ls-files", "-z", CAND], cwd=ROOT, capture_output=True, text=True).stdout.split("\0")
    files = [f for f in files if f]
    assert len(files) > 50  # the tree really has packages, so this is not a vacuous pass
    assert [f for f in files if chk.blocked_path(f, NAMES)] == []


@needs_git
@pytest.mark.parametrize("relpath", [f"{CAND}/fakecand/report.json", f"{CAND}/fakecand/run/scf.out",
                                     f"{CAND}/fakecand/PRECHECK_FAILED.txt", f"{CAND}/fakecand/run.tgz", f"{CAND}/fakecand/run/tmp/x.save/data-file-schema.xml",
                                     "data/training/hazel-epw-records.json"])
def test_the_staged_check_refuses_a_result_file_in_a_candidate_folder(tmp_path, relpath):
    repo = make_repo(tmp_path)
    stage(repo, relpath, "{}\n")
    done = run_staged(repo)
    assert done.returncode == 1 and relpath in done.stderr


PUBLIC_NOTE = f"{CAND}/re3ir/PRECHECK_FAILED.txt"


def commit_unchecked(repo, message):
    """Set up a fixture commit in a scratch repository (the real repository's hook is never skipped)."""
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", message, "--no-verify"],
                   cwd=repo, check=True)


@needs_git
def test_the_staged_check_refuses_a_change_to_a_public_pre_check_note(tmp_path):
    """The three public notes may stay, but their text may not change: new numbers there would be a new disclosure."""
    repo = make_repo(tmp_path)
    stage(repo, PUBLIC_NOTE, "old text\n")
    done = run_staged(repo)  # an add at an exempt path is a change too
    assert done.returncode == 1 and "must not change" in done.stderr and PUBLIC_NOTE in done.stderr
    commit_unchecked(repo, "the note as it was")
    stage(repo, PUBLIC_NOTE, "old text\nanother line\n")  # a modification
    done = run_staged(repo)
    assert done.returncode == 1 and "must not change" in done.stderr
    subprocess.run(["git", "reset", "-q", "--hard"], cwd=repo, check=True)
    stage(repo, f"{CAND}/srauh3/other.txt", "text\n")  # a rename onto the note's path
    commit_unchecked(repo, "another file")
    subprocess.run(["git", "mv", "-f", f"{CAND}/srauh3/other.txt", PUBLIC_NOTE], cwd=repo, check=True)
    done = run_staged(repo)
    assert done.returncode == 1 and "must not change" in done.stderr
    subprocess.run(["git", "reset", "-q", "--hard"], cwd=repo, check=True)
    subprocess.run(["git", "rm", "-q", PUBLIC_NOTE], cwd=repo, check=True)  # removing a note is allowed
    assert run_staged(repo).returncode == 0


@needs_git
def test_the_real_hook_refuses_a_change_to_a_public_pre_check_note(tmp_path):
    repo = make_repo(tmp_path)
    install_real_hooks(repo)
    stage(repo, PUBLIC_NOTE, "old text\n")
    commit_unchecked(repo, "the note as it was")
    stage(repo, PUBLIC_NOTE, "old text\nanother line\n")
    done = commit_with_hooks(repo, "an edit")
    assert done.returncode != 0 and "must not change" in done.stderr
    subprocess.run(["git", "reset", "-q", "--hard"], cwd=repo, check=True)
    stage(repo, f"{CAND}/fakecand/PRECHECK_FAILED.txt", "a new one\n")
    done = commit_with_hooks(repo, "a new note")
    assert done.returncode != 0 and f"{CAND}/fakecand/PRECHECK_FAILED.txt" in done.stderr


def test_the_public_pre_check_notes_match_their_pinned_text():
    """--tracked (pytest, CI) is what finds a change that came by a route that runs no pre-commit hook."""
    assert chk.check_public_notes(ROOT) == []
    assert set(chk.PUBLIC_PRECHECK_NOTES) == set(chk.PUBLIC_PRECHECK_NOTE_SHA256) and len(chk.PUBLIC_PRECHECK_NOTES) == 3


@needs_git
def test_a_changed_or_linked_public_note_is_reported(tmp_path, monkeypatch):
    """check_public_notes reads the index entry (mode and text), not the file on disk."""
    import hashlib
    note = f"{CAND}/re3ir/PRECHECK_FAILED.txt"
    monkeypatch.setattr(chk, "PUBLIC_PRECHECK_NOTE_SHA256", {note: hashlib.sha256(b"a\nb\n").hexdigest()})
    repo = make_repo(tmp_path)
    assert chk.check_public_notes(repo) == []  # no entry: a deletion is allowed
    stage(repo, note, b"a\nb\n", binary=True)
    assert chk.check_public_notes(repo) == []  # the pinned text
    stage(repo, note, b"a\r\nb\r\n", binary=True)
    assert chk.check_public_notes(repo) == []  # line endings are not a change
    stage(repo, note, b"a\nb\nanother line\n", binary=True)
    problems = chk.check_public_notes(repo)
    assert len(problems) == 1 and "must not change" in problems[0]
    (repo / note).unlink()  # gone from the disk, still in the index: still checked
    assert len(chk.check_public_notes(repo)) == 1
    subprocess.run(["git", "rm", "-q", "--cached", note], cwd=repo, check=True)
    assert chk.check_public_notes(repo) == []
    outside = repo / "elsewhere.txt"
    outside.write_bytes(b"a\nb\n")  # a link to text that matches is still a link
    os.symlink(outside, repo / note)
    subprocess.run(["git", "add", "-f", note], cwd=repo, check=True)
    problems = chk.check_public_notes(repo)
    assert len(problems) == 1 and "120000" in problems[0]
    subprocess.run(["git", "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},{note}"], cwd=repo, check=True)
    problems = chk.check_public_notes(repo)  # a submodule entry carries no text
    assert len(problems) == 1 and "160000" in problems[0]


@needs_git
def test_a_replace_ref_cannot_make_other_text_read_as_the_pinned_text(tmp_path, monkeypatch):
    import hashlib
    note = f"{CAND}/re3ir/PRECHECK_FAILED.txt"
    monkeypatch.setattr(chk, "PUBLIC_PRECHECK_NOTE_SHA256", {note: hashlib.sha256(b"a\nb\n").hexdigest()})
    repo = make_repo(tmp_path)
    oid = lambda: subprocess.run(["git", "rev-parse", f":{note}"], cwd=repo, capture_output=True, text=True).stdout.strip()
    stage(repo, note, b"a\nb\n", binary=True)
    pinned = oid()
    stage(repo, note, b"edited text\n", binary=True)
    edited = oid()
    subprocess.run(["git", "replace", edited, pinned], cwd=repo, check=True)
    shown = subprocess.run(["git", "cat-file", "blob", edited], cwd=repo, capture_output=True).stdout
    assert shown == b"a\nb\n"  # the replace ref is in effect for an ordinary read
    assert len(chk.check_public_notes(repo)) == 1  # and the check does not read through it


@needs_git
def test_an_unmerged_entry_of_a_public_note_is_reported(tmp_path, monkeypatch):
    """Git refuses a commit with unmerged entries before any hook runs, so only --tracked can reach this branch."""
    import hashlib
    note = f"{CAND}/re3ir/PRECHECK_FAILED.txt"
    monkeypatch.setattr(chk, "PUBLIC_PRECHECK_NOTE_SHA256", {note: hashlib.sha256(b"a\nb\n").hexdigest()})
    repo = make_repo(tmp_path)
    oid = subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=repo, input=b"a\nb\n", capture_output=True,
                         check=True).stdout.decode().strip()
    subprocess.run(["git", "update-index", "--index-info"], cwd=repo, input=f"100644 {oid} 2\t{note}\n".encode(), check=True)
    problems = chk.check_public_notes(repo)  # the pinned text, but at merge stage 2
    assert len(problems) == 1 and "merge stage 2" in problems[0]


@needs_git
def test_the_same_text_added_again_is_accepted_and_a_gitlink_is_not(tmp_path):
    repo = make_repo(tmp_path)
    for rel in sorted(chk.PUBLIC_PRECHECK_NOTES):
        stage(repo, rel, (ROOT / rel).read_bytes(), binary=True)
    done = run_staged(repo)
    assert done.returncode == 0, done.stderr
    subprocess.run(["git", "update-index", "--add", "--cacheinfo", f"160000,{'1' * 40},{PUBLIC_NOTE}"], cwd=repo, check=True)
    done = run_staged(repo)
    assert done.returncode == 1 and "must not change" in done.stderr


@needs_git
def test_a_merge_that_brings_in_a_public_note_unchanged_is_accepted(tmp_path):
    """Merging a branch that holds the notes into a main that has moved on stages them as adds: not a change (F17)."""
    repo = make_repo(tmp_path)
    install_real_hooks(repo)
    stage(repo, "docs/a.md", "plain\n")
    commit_unchecked(repo, "base")
    subprocess.run(["git", "checkout", "-q", "-b", "side"], cwd=repo, check=True)
    note = sorted(chk.PUBLIC_PRECHECK_NOTES)[0]
    stage(repo, note, (ROOT / note).read_bytes(), binary=True)
    commit_unchecked(repo, "the note")
    subprocess.run(["git", "checkout", "-q", "-"], cwd=repo, check=True)
    stage(repo, "docs/b.md", "plain\n")
    commit_unchecked(repo, "the other branch moves on")
    done = subprocess.run(["git", "merge", "--no-edit", "side"], cwd=repo, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


@needs_git
def test_the_tracked_check_finds_a_changed_public_note(tmp_path):
    """The route the hook does not see: a note changed in a commit made without it, found by --tracked."""
    repo = make_repo(tmp_path)
    install_real_hooks(repo)
    stage(repo, PUBLIC_NOTE, "another text\n")
    commit_unchecked(repo, "a note with other text")
    done = subprocess.run([sys.executable, str(repo / "scripts" / "check_hazel_privacy.py"), "--tracked"], cwd=repo,
                          capture_output=True, text=True)
    assert done.returncode == 1 and "public pre-check note must not change" in done.stderr


@needs_git
def test_a_type_change_is_checked_like_any_other_change(tmp_path):
    """A regular file replaced by a link, or a link by a regular file, is staged as a type change (T)."""
    repo = make_repo(tmp_path)
    install_real_hooks(repo)
    pkg = f"{CAND}/fakecand/package.json"
    stage(repo, pkg, "{}\n")
    commit_unchecked(repo, "a regular file")
    (repo / pkg).unlink()
    os.symlink("/etc/hostname", repo / pkg)
    subprocess.run(["git", "add", "-f", pkg], cwd=repo, check=True)
    commit_unchecked(repo, "now a link")
    (repo / pkg).unlink()
    stage(repo, pkg, "fakecand lambda = 0.5\n")  # a link turned back into a regular file, with a value in it
    status = subprocess.run(["git", "diff", "--cached", "--name-status"], cwd=repo, capture_output=True, text=True).stdout
    assert status.startswith("T"), status
    done = commit_with_hooks(repo, "a type change that carries a value")
    assert done.returncode != 0 and pkg in done.stderr and "fakecand" in done.stderr.lower(), done.stderr
    subprocess.run(["git", "reset", "-q", "--hard"], cwd=repo, check=True)
    (repo / PUBLIC_NOTE).parent.mkdir(parents=True, exist_ok=True)
    stage(repo, PUBLIC_NOTE, "old text\n")
    commit_unchecked(repo, "the note as it was")
    (repo / PUBLIC_NOTE).unlink()
    os.symlink("/etc/hostname", repo / PUBLIC_NOTE)
    subprocess.run(["git", "add", "-f", PUBLIC_NOTE], cwd=repo, check=True)
    done = commit_with_hooks(repo, "a public note turned into a link")
    assert done.returncode != 0 and "must not change" in done.stderr


@needs_git
def test_the_staged_check_accepts_the_inputs_of_a_candidate_folder(tmp_path):
    repo = make_repo(tmp_path)
    for relpath in (f"{CAND}/fakecand/fakecand.cif", f"{CAND}/fakecand/package.json", f"{CAND}/fakecand/chain.conf",
                    f"{CAND}/fakecand/smoke-edits.tsv", f"{CAND}/fakecand/run/scf.in", f"{CAND}/fakecand/run/ph.in"):
        stage(repo, relpath, "x\n")
    done = run_staged(repo)
    assert done.returncode == 0, done.stderr


def install_real_hooks(repo):
    """Copy the real hooks and both checkers into a scratch repository and turn them on, as README.md says to."""
    (repo / ".githooks").mkdir()
    (repo / "scripts").mkdir()
    for name in ("pre-commit", "pre-merge-commit"):
        shutil.copy2(ROOT / ".githooks" / name, repo / ".githooks" / name)
    for name in ("check_rt_hopefully.py", "check_hazel_privacy.py"):
        shutil.copy2(ROOT / "scripts" / name, repo / "scripts" / name)
    for key, value in (("core.hooksPath", ".githooks"), ("user.name", "t"), ("user.email", "t@t")):
        subprocess.run(["git", "config", key, value], cwd=repo, check=True)


def commit_with_hooks(repo, message):
    return subprocess.run(["git", "commit", "-q", "-m", message], cwd=repo, capture_output=True, text=True)


@needs_git
def test_the_real_hook_refuses_a_result_in_a_candidate_folder_and_accepts_its_inputs(tmp_path):
    """Run git itself with the hooks installed (a call of the check function would not show a broken hook)."""
    repo = make_repo(tmp_path)
    install_real_hooks(repo)
    stage(repo, f"{CAND}/fakecand/run/scf.in", "x\n")
    stage(repo, f"{CAND}/fakecand/fakecand.cif", "x\n")
    done = commit_with_hooks(repo, "inputs")
    assert done.returncode == 0, done.stderr

    stage(repo, f"{CAND}/fakecand/run/scf.out", "x\n")
    done = commit_with_hooks(repo, "an output")
    assert done.returncode != 0 and f"{CAND}/fakecand/run/scf.out" in done.stderr
    subprocess.run(["git", "reset", "-q"], cwd=repo, check=True)

    stage(repo, "data/training/hazel-epw-records.json", "[]\n")
    done = commit_with_hooks(repo, "records")
    assert done.returncode != 0 and "data/training/hazel-epw-records.json" in done.stderr


# Records of our own phonon runs, and bundles and network runs made from them (scripts/bridge_phonon_records.py)
EPH_PATHS = ["hazel-eph-20270101-120000/records.json", "docs/hazel-eph-x/check/table.csv.gz", "data/training/hazel-eph-a/records.json",
             "data/benchmarks/local-gpu/hazel-eph-run/result.json", "data/benchmarks/local-gpu/hazel-eph-check.npz",
             "Data/Hazel-EPH-x/train/structures-hazel.jsonl.gz", "x\\hazel-eph-x\\records.json"]
EPH_LINE = '  "mat_id": "hazel-eph:some-name:0123456789ab",'


@pytest.mark.parametrize("path", EPH_PATHS)
def test_records_of_our_own_phonon_runs_are_blocked_anywhere(path):
    assert chk.blocked_path(path, NAMES)


@pytest.mark.parametrize("path", ["scripts/bridge_phonon_records.py", "tests/test_bridge_phonon_records.py",
                                  "data/benchmarks/local-gpu/eph-20261128/result.json", "docs/hazel-ephemera.md"])
def test_the_bridge_itself_and_the_public_runs_are_not_blocked(path):
    assert chk.blocked_path(path, NAMES) is None


@pytest.mark.parametrize("line", [EPH_LINE, "hazel-eph:x:0123456789ab,Fake,0.6", ' "private_rows": 1,', '"private_rows":12'])
def test_a_renamed_copy_of_a_record_is_caught_by_its_text(line):
    assert chk.content_problems("notes/renamed.json", ["{", line], NAMES)


@pytest.mark.parametrize("line", ['"private_rows": 0', "private_rows counts them", "hazel-eph:<name>:<hash>", "hazel-eph-x"])
def test_text_about_the_records_is_not_caught(line):
    assert not chk.content_problems("docs/x.md", [line], NAMES)


def test_the_bridge_writes_the_id_the_check_looks_for():
    """The two files hold the form of the id separately; this fails if one of them changes."""
    source = (ROOT / "scripts/bridge_phonon_records.py").read_text(encoding="utf-8")
    assert "f\"hazel-eph:{re.sub('[^a-z0-9]+', '-', name.lower())}:{digest.hexdigest()[:12]}\"" in source
    assert 'PRIVATE_PREFIX = "hazel-eph-"' in (ROOT / "scripts/eph_gpu.py").read_text(encoding="utf-8")


@needs_git
def test_the_real_hook_refuses_the_records_of_our_own_phonon_runs(tmp_path):
    repo = make_repo(tmp_path)
    install_real_hooks(repo)
    for relpath, text in (("data/hazel-eph-x/records.json", "{}\n"), ("data/hazel-eph-x/train/table.csv.gz", "x\n"),
                          ("notes/renamed.json", EPH_LINE + "\n"), ("data/benchmarks/local-gpu/new/result.json", '{"private_rows": 1}\n')):
        stage(repo, relpath, text)
        done = commit_with_hooks(repo, "records")
        assert done.returncode != 0 and relpath in done.stderr, relpath
        subprocess.run(["git", "reset", "-q"], cwd=repo, check=True)
    stage(repo, "notes/renamed.json", "{}\n")                    # the same file without a record passes
    assert commit_with_hooks(repo, "no record").returncode == 0


def test_the_guard_names_the_folders_where_the_private_name_is_not_refused():
    """The path rule passes the two exempt folders before it looks for hazel-eph-; its description must say so."""
    said = " ".join(chk.__doc__.split())
    start = said.index("Any path with a part that starts with hazel-eph-")
    for prefix in chk.EXEMPT_PREFIXES:
        assert chk.blocked_path(prefix + "hazel-eph-x/records.json") is None
        assert prefix in said[start:start + 200]


@pytest.mark.parametrize("path, line", [("docs/renamed.npz", ""), ("data/copied/table.csv.gz", ""), ("docs/renamed.csv", "shortlist 3 pool,mp-2,FaKeCd2,17.77")])
def test_what_the_document_lists_as_not_caught_is_not_caught(path, line):
    """A gap that is closed one day fails here, so that the list in docs/eph-surrogate.md is changed with it."""
    assert chk.blocked_path(path) is None and not chk.content_problems(path, [line], {"fakecand", "FaKeCd2"})
    text = (ROOT / "docs/eph-surrogate.md").read_text(encoding="utf-8")
    listed = text[text.index("**Not caught by the privacy check:**"):]
    assert "a renamed `.npz` or `.gz` file" in listed and "a renamed\n    copy of the `.csv` that `eph_read.py` writes" in listed


def test_no_file_of_the_repository_holds_a_record_line():
    """--tracked reads names only. This reads the text too: a renamed copy that got in shows here, and so does an example in
    a script, a test or a document that would block its own commit."""
    found = []
    for folder in ("scripts", "tests", "docs", "data/benchmarks", "data/training", "RT-HOPEFULLY"):
        for path in sorted((ROOT / folder).rglob("*")):
            name = path.relative_to(ROOT).as_posix()
            if path.suffix in (".py", ".md", ".json", ".jsonl", ".csv", ".txt") and "hazel-eph-" not in name and name not in chk.CONTENT_EXEMPT:
                found += [name] if chk.EPH_RECORD_LINE.search(path.read_text(encoding="utf-8", errors="replace")) else []
    assert not found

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

"""Results for candidate compounds must not be committable (owner's decisions of 2026-11-19 and 2026-12-04, AGENTS.md)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_hazel_privacy as chk  # noqa: E402

CAND = "data/benchmarks/candidates"


def ignored(path: str) -> bool:
    return subprocess.run(["git", "check-ignore", "-q", path], cwd=ROOT).returncode == 0


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="needs a git checkout")
@pytest.mark.parametrize("path", ["results/namgpb2/report.json", "results/csir2p2/lambda", "results/sbte2/sbte2.dyn1",
                                  "results/limgpb2/report.json", "data/raw/hazel/namgpb2-full-results.tgz"])
def test_candidate_results_are_ignored_by_git(path):
    assert ignored(path)


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="needs a git checkout")
def test_the_benchmark_and_the_readme_can_still_be_committed():
    assert not ignored("results/zr6ga2ni/report.json")
    assert not ignored("results/README.md")


# Files a run writes into a candidate folder, and the records file of reviewed results (2026-12-12). git must ignore them,
# so that `git add -A` does not stage them, and the privacy check must refuse them, because `git add -f` skips the ignore.
RESULT_FILES = [f"{CAND}/lirun/report.json", f"{CAND}/lirun/run/scf.out", f"{CAND}/lirun/run/scf_fit.out",
                f"{CAND}/lirun/run.tgz", f"{CAND}/lirun/run/tmp/lirun.save/data-file-schema.xml",
                f"{CAND}/lirun/CHAIN_MODE.txt", f"{CAND}/brandnew/run/ph.out", f"{CAND}/lirun/run/tmp/scf.in",
                # a new pre-check note carries pre-check numbers, which are not ruled on (AGENTS.md)
                f"{CAND}/lirun/PRECHECK_FAILED.txt", f"{CAND}/brandnew/PRECHECK_FAILED.txt",
                "data/training/hazel-epw-records.json",
                # records of our own phonon runs, and bundles and runs made from them (scripts/bridge_phonon_records.py)
                "hazel-eph-x/records.json", "docs/hazel-eph-x/check/table.csv.gz", "data/benchmarks/local-gpu/hazel-eph-run/result.json",
                "data/benchmarks/local-gpu/hazel-eph-check.npz"]
INPUT_FILES = [f"{CAND}/lirun/lirun.cif", f"{CAND}/lirun/package.json", f"{CAND}/lirun/chain.conf",
               f"{CAND}/lirun/smoke-edits.tsv", f"{CAND}/lirun/run/scf.in",
               # the three pre-check notes that were already public (an exact-path exemption)
               f"{CAND}/srauh3/PRECHECK_FAILED.txt", f"{CAND}/re3ir/PRECHECK_FAILED.txt",
               f"{CAND}/namgpb2tet/PRECHECK_FAILED.txt", f"{CAND}/lirun/run/scf_fit.in", f"{CAND}/lirun/run/ph.in", f"{CAND}/lirun/run/q2r.in",
               f"{CAND}/lirun/run/matdyn.in", f"{CAND}/brandnew/brandnew.cif", f"{CAND}/brandnew/run/scf.in",
               f"{CAND}/pp/Zr_ONCV_PBE_sr.upf", f"{CAND}/precheck.csv", f"{CAND}/pp-available.txt",
               f"{CAND}/zr6ga2ni/run/report.json", f"{CAND}/zr6ga2ni/run/tmp/zr6ga2ni.save/data-file-schema.xml",
               "data/training/harmonized_supercon.csv"]


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="needs a git checkout")
@pytest.mark.parametrize("path", RESULT_FILES)
def test_a_result_file_in_a_candidate_folder_is_ignored_and_refused(path):
    assert ignored(path)
    assert chk.blocked_path(path)


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="needs a git checkout")
@pytest.mark.parametrize("path", INPUT_FILES)
def test_an_input_file_of_a_candidate_folder_is_neither_ignored_nor_refused(path):
    assert not ignored(path)
    assert chk.blocked_path(path) is None


@pytest.mark.skipif(shutil.which("git") is None or not (ROOT / ".git").exists(), reason="needs a git checkout")
def test_no_tracked_file_is_ignored():
    """An ignore pattern wider than the tree would hide a tracked file's changes from `git status` and `git add -A`."""
    done = subprocess.run(["git", "ls-files", "-ci", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0
    assert done.stdout.split() == []

"""The gate (`python -m pytest -q`) must not collect files under data/raw/, which git ignores (AGENTS.md, F25),
and must not keep the folder of a test that passed (pyproject.toml; AGENTS.md, F43)."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _tree(tmp_path: Path) -> Path:
    shutil.copy(ROOT / "conftest.py", tmp_path / "conftest.py")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    bad = "def test_must_not_run():\n    raise AssertionError('collected from data/raw')\n"
    for rel in ("data/raw/local/run/test_helper.py", "data/raw/hazel/test_x.py",
                "data/raw/local/a/b/c/check_test.py", "data/raw/test_top.py"):
        p = tmp_path / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(bad)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_ok():\n    pass\n")
    (tmp_path / "data" / "test_beside_raw.py").write_text("def test_beside():\n    pass\n")
    return tmp_path


def _collect(cwd: Path) -> str:
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
                       cwd=cwd, capture_output=True, text=True)
    return r.stdout + r.stderr


def test_files_under_data_raw_are_not_collected(tmp_path):
    out = _collect(_tree(tmp_path))
    assert "test_ok" in out and "test_beside" in out, out
    assert "data/raw" not in out and "must_not_run" not in out, out


def test_without_the_conftest_they_would_be(tmp_path):
    root = _tree(tmp_path)
    (root / "conftest.py").unlink()
    assert "data/raw/local/run/test_helper.py" in _collect(root)


def test_the_real_gate_collects_nothing_under_data_raw():
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider"],
                         cwd=ROOT, capture_output=True, text=True).stdout
    assert "tests/" in out
    assert not [l for l in out.splitlines() if l.startswith("data/raw/")]


TWO_TESTS = ("def test_passes(tmp_path):\n    (tmp_path / 'made').write_text('x')\n\n\n"
             "def test_fails(tmp_path):\n    (tmp_path / 'made').write_text('x')\n    assert False\n")


def _left_behind(tmp_path: Path, pyproject: str) -> list[str]:
    """Run one passing and one failing test under this pyproject.toml; the files their folders still hold."""
    root, base = tmp_path / "tree", tmp_path / "base"
    root.mkdir()
    (root / "pyproject.toml").write_text(pyproject)
    (root / "test_two.py").write_text(TWO_TESTS)
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={base}"],
                       cwd=root, capture_output=True, text=True)
    assert r.returncode == 1 and "1 failed, 1 passed" in r.stdout, r.stdout + r.stderr
    return sorted(p.relative_to(base).as_posix() for p in base.rglob("made"))


def test_the_folder_of_a_test_that_passed_is_not_kept(tmp_path):
    assert _left_behind(tmp_path, (ROOT / "pyproject.toml").read_text()) == ["test_fails0/made"]


def test_without_the_setting_it_would_be(tmp_path):
    text = (ROOT / "pyproject.toml").read_text()
    setting = 'tmp_path_retention_policy = "failed"\n'
    assert text.count(setting) == 1
    assert _left_behind(tmp_path, text.replace(setting, "")) == ["test_fails0/made", "test_passes0/made"]

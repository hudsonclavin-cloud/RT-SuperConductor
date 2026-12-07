"""The gate (`python -m pytest -q`) must not collect files under data/raw/, which git ignores (AGENTS.md, F25)."""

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

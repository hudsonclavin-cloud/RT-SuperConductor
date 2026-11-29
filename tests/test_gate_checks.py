"""scripts/gate_checks.py summarize: an earlier summary under docs/ is never replaced (AGENTS.md)."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gate_checks as G  # noqa: E402


@pytest.fixture
def empty_work(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "WORK", tmp_path / "work")                   # no runs: an empty summary
    monkeypatch.setattr(G, "OUT", tmp_path / "docs" / "gate-checks.json")
    (tmp_path / "docs").mkdir()
    return tmp_path


def test_writes_a_new_file(empty_work):
    out = G.cmd_summarize()
    assert json.loads(G.OUT.read_text()) == out


def test_same_content_is_not_a_change(empty_work):
    G.cmd_summarize()
    before = G.OUT.read_text()
    G.cmd_summarize()
    assert G.OUT.read_text() == before


def test_refuses_to_replace_an_earlier_summary(empty_work):
    G.OUT.write_text('{"earlier": true}\n')
    with pytest.raises(SystemExit, match="refusing to replace"):
        G.cmd_summarize()
    assert G.OUT.read_text() == '{"earlier": true}\n'
    dated = empty_work / "docs" / "gate-checks-2026-11-29.json"
    out = G.cmd_summarize(dated)
    assert json.loads(dated.read_text()) == out


def test_dated_summary_is_reproduced(tmp_path):
    """The dated file is what summarize gives on the finished runs, when they are on this machine."""
    if not (G.WORK / "la3cr2n6" / "afm_checker.out").is_file():
        pytest.skip("gate-check runs are git-ignored and not on this machine")
    out = G.cmd_summarize(tmp_path / "now.json")
    dated = ROOT / "docs/gate-checks-2026-11-29-all-orders.json"
    assert out == json.loads(dated.read_text())
    assert (tmp_path / "now.json").read_bytes() == dated.read_bytes()


def test_line_endings_count_as_a_change(empty_work):
    G.cmd_summarize()
    G.OUT.write_bytes(G.OUT.read_bytes().replace(b"\n", b"\r\n"))
    with pytest.raises(SystemExit, match="refusing to replace"):
        G.cmd_summarize()


def test_missing_folder_is_made(empty_work):
    out = G.cmd_summarize(empty_work / "new" / "dir" / "s.json")
    assert json.loads((empty_work / "new" / "dir" / "s.json").read_text()) == out


@pytest.mark.parametrize("argv", [["Summarize"], ["summarize", "a.json", "b.json"], ["summarize", ""], ["build", "x"]])
def test_command_line_rejects_bad_arguments(argv):
    import subprocess
    run = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/gate_checks.py"), *argv],
                         capture_output=True, text=True, timeout=60)
    assert run.returncode != 0 and "usage:" in run.stderr

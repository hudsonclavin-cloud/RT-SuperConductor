"""scripts/phonon_mode_table.py: one q-point's frequencies from two runs, side by side. All values are made up."""
import ast
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_phonon_runs as compare  # noqa: E402
import phonon_mode_table as M  # noqa: E402
import test_compare_phonon_runs as TC  # noqa: E402

SCRIPT = ROOT / "scripts/phonon_mode_table.py"
Q = (0.0, 0.0, -0.5)
FIRST = [61.0, 72.5, 90.0, 118.25, 150.0, 201.5]
SECOND = [61.05, 72.5, 91.66, 118.15, 150.1001, 197.9177]


def tool(*paths):
    done = subprocess.run([sys.executable, str(SCRIPT), *map(str, paths)], capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


@pytest.fixture
def pair(tmp_path):
    a, b = tmp_path / "a.dyn3", tmp_path / "b.dyn3"
    a.write_text(TC.dyn(Q, FIRST))
    b.write_text(TC.dyn(Q, SECOND))
    return a, b


def test_the_table_lists_every_mode_and_marks_those_over_the_limit(pair):
    code, out, err = tool(*pair)
    assert (code, err) == (0, "")
    assert out.splitlines() == [
        f"q = 0.0000000 0.0000000 -0.5000000; first: {pair[0]}; second: {pair[1]}",
        " mode      first     second      moved   (cm-1)",
        "    1    61.0000    61.0500    +0.0500",
        "    2    72.5000    72.5000    +0.0000",
        "    3    90.0000    91.6600    +1.6600  <-- over 0.1",
        "    4   118.2500   118.1500    -0.1000",
        "    5   150.0000   150.1001    +0.1001  <-- over 0.1",
        "    6   201.5000   197.9177    -3.5823  <-- over 0.1",
        "6 modes paired in rising order; 3 moved by more than 0.1 cm-1; largest move 3.5823 cm-1; "
        "mean move -0.3120 cm-1",
        "Modes are paired by rising frequency, so where two modes change places between the runs a line does not "
        "follow one mode. This table is no verdict."]


def test_its_largest_move_is_the_comparison_tool_s_worst_difference(pair):
    paired, _, _ = M.rows(*pair)
    assert M.summary(paired)["worst"] == compare.compare_q_point(*pair)["worst_cm1"]
    assert M.summary(paired)["over"] == sum(abs(d) > 0.1 * (1 + compare.ROUNDING) for _, _, _, d in paired) == 3


def test_modes_that_change_places_are_paired_by_rising_frequency(tmp_path):
    a, b = tmp_path / "a.dyn3", tmp_path / "b.dyn3"
    a.write_text(TC.dyn(Q, [100.0, 105.0]))
    b.write_text(TC.dyn(Q, [108.0, 101.0]))                   # the first mode rose past the second
    _, out, _ = tool(a, b)
    assert "    1   100.0000   101.0000    +1.0000" in out and "    2   105.0000   108.0000    +3.0000" in out


def test_the_translations_of_a_zone_centre_file_are_listed_apart(tmp_path):
    a, b = tmp_path / "a.dyn1", tmp_path / "b.dyn1"
    a.write_text(TC.dyn((0.0, 0.0, 0.0), [80.0, 120.0, 160.0], (1.5, 1.5, 1.5)))
    b.write_text(TC.dyn((0.0, 0.0, 0.0), [80.0, 120.5, 160.0], (2.25, 2.25, 2.25)))
    code, out, _ = tool(a, b)
    lines = out.splitlines()
    assert code == 0 and lines[-3].startswith("3 modes paired in rising order; 1 moved by more than 0.1 cm-1")
    assert lines[-1] == ("zone-centre translations, not counted above: first 1.5000, 1.5000, 1.5000; "
                         "second 2.2500, 2.2500, 2.2500")


@pytest.mark.parametrize("fault, said", [
    ("other_q", "are for different q-points"),
    ("fewer", "modes besides translations"),
    ("twice", "the same file was given twice"),
    ("missing", "is not a file"),
    ("not_dyn", "no q-point or no modes could be read"),
])
def test_two_files_that_cannot_be_put_side_by_side_give_no_table(pair, tmp_path, fault, said):
    a, b = pair
    if fault == "other_q":
        b.write_text(TC.dyn((0.5, 0.0, 0.0), SECOND))
    elif fault == "fewer":
        b.write_text(TC.dyn(Q, SECOND[:-1]))
    elif fault == "twice":
        b = a
    elif fault == "missing":
        b = tmp_path / "none.dyn3"
    elif fault == "not_dyn":
        b.write_text("not a dynamical matrix\n")
    code, out, err = tool(a, b)
    assert code == 2 and out == "" and err.startswith("could not compare: ") and said in err, (code, out, err)


def test_a_fault_of_the_tool_ends_with_3(pair, monkeypatch, capsys):
    monkeypatch.setattr(M, "table", lambda a, b: 1 / 0)
    assert M.run([str(pair[0]), str(pair[1])]) == 3 and "ZeroDivisionError" in capsys.readouterr().err


def test_the_script_uses_no_syntax_newer_than_python_3_8_and_the_standard_library_only():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"argparse", "sys", "traceback", "pathlib", "compare_phonon_runs"}

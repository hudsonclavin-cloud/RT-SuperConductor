"""scripts/hpc/phonon_convergence_table.py: how each piece of a ph.x run reached its stopping test.

The two real outputs are aluminium runs of ph.x 7.6 (tests/fixtures/phonon/); the others are made up in the
lines ph.x writes, by tests/test_threshold_check.py's builder.
"""
import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import test_threshold_check as TT  # noqa: E402

SCRIPT = ROOT / "scripts/hpc/phonon_convergence_table.py"
_spec = importlib.util.spec_from_file_location("phonon_convergence_table", SCRIPT)
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
FIXTURES = ROOT / "tests/fixtures/phonon"
SPLIT, KILLED = FIXTURES / "al.split-q5.ph.out", FIXTURES / "al.base-killed-in-q2.ph.out"


def tool(*paths):
    done = subprocess.run([sys.executable, str(SCRIPT), *map(str, paths)], capture_output=True, text=True)
    return done.returncode, done.stdout, done.stderr


def test_a_real_resumed_run_is_read_as_ph_x_printed_it():
    read = C.read(SPLIT)
    assert (read["version"], read["started"], read["starts"]) == ("7.6", "11Dec2026 at 5: 6:19", 1)
    assert read["threshold"] == 1e-14 and read["grid"] == (15, 15, 15) and dict(read["alpha_mix"]) == {0.3: 7}
    assert read["job_done"] and not read["no_convergence"] and len(read["q_points"]) == 1
    q = read["q_points"][0]
    assert q["q"] == (0.75, -0.25, 0.75) and q["representations"] == 3 and q["kept"] == 2
    assert q["pieces"] == [{"representation": 3, "modes": 1, "iterations": 7, "seconds": 3.4, "first": 2.394e-07,
                            "last": 7.277e-18, "lowest": 7.277e-18, "status": "converged"}]
    assert C.totals(read) == {"pieces": 1, "converged": 1, "modes": 1, "iterations": 7, "seconds": 3.4,
                              "highest_last": 7.277e-18}


def test_the_real_run_went_on_above_its_threshold_and_stopped_at_the_first_value_below_it():
    """What the docstring says of the printed value, seen in an output: 1.064E-14 was not enough for 1.0E-14."""
    lines = [line for line in SPLIT.read_text().splitlines() if "|ddv_scf|^2" in line]
    values = [float(line.split("=")[-1]) for line in lines]
    assert values[-2:] == [1.064e-14, 7.277e-18] and all(value >= 1e-14 for value in values[:-1])
    assert C.read(SPLIT)["threshold"] == 1e-14


def test_the_table_of_the_real_resumed_run():
    code, out, err = tool(SPLIT)
    assert (code, err) == (0, "")
    assert out.splitlines() == [
        f"== {SPLIT}",
        "ph.x 7.6, started 11Dec2026 at 5: 6:19; asked for |ddv_scf|^2 below 1.000E-14; FFT grid 15 x 15 x 15",
        "q-point 1 of this file, q = 0.7500000 -0.2500000 0.7500000: 3 pieces, 2 of them kept from an earlier run",
        " piece  modes  iterations    seconds  first error   last error  lowest error  note",
        "     3      1           7        3.4    2.394E-07    7.277E-18     7.277E-18",
        "total: 1 pieces worked on, 1 converged, 1 modes, 7 iterations, 3.4 s; highest last error 7.277E-18; "
        "alpha_mix 0.300 on 7 iterations; JOB DONE"]


def test_a_real_run_killed_in_its_second_q_point_shows_the_unfinished_piece():
    code, out, _ = tool(KILLED)
    lines = out.splitlines()
    assert code == 0 and lines[2].startswith("q-point 1 of this file, q = 0.0000000 0.0000000 0.0000000: 1 pieces")
    assert lines[4].split()[:3] == ["1", "3", "5"]                       # the zone centre's one piece has three modes
    assert lines[-2].endswith("not finished when the file ended") and lines[-1].endswith("no JOB DONE")
    assert "2 pieces worked on, 1 converged, 4 modes" in lines[-1] and "alpha_mix 0.700 on 7 iterations" in lines[-1]


def test_a_piece_whose_last_value_is_not_its_lowest_is_marked(tmp_path):
    path = tmp_path / "ph.out"
    path.write_text(TT.ph_out("1.0E-14", 0.7, pieces=2, last=9e-8))      # the builder's second value is 6.4E-11
    code, out, _ = tool(path)
    rows = [line for line in out.splitlines() if line.endswith("last is not the lowest")]
    assert code == 0 and len(rows) == 2 and "9.000E-08     6.400E-11" in rows[0]
    assert "highest last error 9.000E-08" in out


def test_a_run_that_prints_no_alpha_mix_says_so(tmp_path):
    path = tmp_path / "ph.out"
    path.write_text("\n".join(line.replace("alpha_mix =  0.700 ", "") for line in TT.ph_out("1.0E-14", 0.7).splitlines()))
    code, out, err = tool(path)
    assert (code, err) == (0, "") and "; alpha_mix not printed; JOB DONE" in out.splitlines()[-1]
    assert dict(C.read(path)["alpha_mix"]) == {}


def test_no_convergence_is_marked(tmp_path):
    path = tmp_path / "ph.out"
    text = TT.ph_out("1.0E-14", 0.7, pieces=2)
    cut = text.index("     Representation #   2")
    path.write_text(text[:cut] + text[cut:].replace("     Convergence has been achieved ",
                                                    "     No convergence has been achieved ", 1))
    code, out, _ = tool(path)
    assert code == 0 and sum(line.endswith("NO CONVERGENCE") for line in out.splitlines()) == 1
    assert "2 pieces worked on, 1 converged" in out
    assert C.read(path)["no_convergence"]


def test_a_file_with_two_starts_says_so(tmp_path):
    path = tmp_path / "ph.out"
    path.write_text(TT.ph_out("1.0E-18", 0.3, starts=2))
    code, out, _ = tool(path)
    assert code == 0 and "(the file holds 2 starts; this is the first)" in out and "below 1.000E-18" in out


def test_a_file_that_is_missing_or_not_from_ph_x_is_not_read_and_nothing_is_printed(tmp_path):
    other = tmp_path / "scf.out"
    other.write_text("\n     Program PWSCF v.7.6 starts on 12Dec2026 at  1: 2: 3 \n\n   JOB DONE.\n")
    for paths, said in (((tmp_path / "none",), "is not a file"), ((other,), "does not say that ph.x wrote it"),
                        ((SPLIT, other), "does not say that ph.x wrote it"), ((tmp_path,), "is not a file")):
        code, out, err = tool(*paths)
        assert code == 2 and out == "" and err.startswith("could not read: ") and said in err, (code, out, err)


def test_several_files_are_each_given_their_table():
    code, out, _ = tool(SPLIT, KILLED)
    assert code == 0 and [line for line in out.splitlines() if line.startswith("== ")] == [f"== {SPLIT}", f"== {KILLED}"]
    assert out.count("total: ") == 2


def test_it_prints_what_ph_x_printed_and_no_frequency(tmp_path):
    path = tmp_path / "ph.out"
    path.write_text(SPLIT.read_text() + "\n     freq (    1) =       1.855823 [THz] =      61.903620 [cm-1]\n")
    code, out, _ = tool(path)
    assert code == 0 and "61.9" not in out and "cm-1" not in out and "THz" not in out


def test_a_fault_of_the_tool_ends_with_3(monkeypatch, capsys):
    monkeypatch.setattr(C, "table", lambda run: 1 / 0)
    assert C.run([str(SPLIT)]) == 3 and "ZeroDivisionError" in capsys.readouterr().err


def test_the_script_uses_no_syntax_newer_than_python_3_8_and_the_standard_library_only():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"argparse", "math", "re", "sys", "traceback", "collections", "pathlib", "progress_page"}

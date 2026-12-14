"""scripts/compare_phonon_runs.py: two phonon runs under the limits fixed in docs/hazel-candidates.md."""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_phonon_runs as C  # noqa: E402

SCRIPT = ROOT / "scripts/compare_phonon_runs.py"
GAMMA, AWAY = (0.0, 0.0, 0.0), (0.0, 0.0, 0.5)
OPTICAL = [100.0, 150.0, 200.0]                   # the three modes of a two-atom cell that are not translations
SIX = [50.0, 60.0, 70.0, 110.0, 160.0, 210.0]
ROWS = [(0.005, 0.7000, 250.0), (0.010, 0.7100, 240.0)]     # broadening in Ry, lambda, omega_log in K


def dyn(q, frequencies, translations=()):
    """A .dyn file of a two-atom cell of equal masses. `translations` move both atoms together, the rest move them
    against each other, as ph.x writes the modes of such a cell at the zone centre."""
    lines = ["Dynamical matrix file", "a test cell",
             "  1    2   2   7.6300000   0.0000000   0.0000000   0.0000000   0.0000000   0.0000000",
             "           1  'X      '    24590.765679071552     ",
             "    1    1      0.0000000000      0.0000000000      0.0000000000",
             "    2    1      0.5000000000      0.5000000000      0.5000000000", "",
             "     Dynamical  Matrix in cartesian axes", "", "     q = ( {:14.9f} {:14.9f} {:14.9f} ) ".format(*q), "",
             "     Diagonalizing the dynamical matrix", "", "     q = ( {:14.9f} {:14.9f} {:14.9f} ) ".format(*q), "",
             " " + "*" * 74]
    modes = sorted([(value, 1.0) for value in translations] + [(value, -1.0) for value in frequencies])
    for number, (value, second) in enumerate(modes, start=1):
        first = [0.707107 if axis == number % 3 else 0.0 for axis in range(3)]
        lines.append(f"     freq ({number:5d}) = {value / 33.35641:14.6f} [THz] = {value:14.6f} [cm-1]")
        for sign in (1.0, second):
            lines.append(" ( " + "  ".join(f"{sign * x:9.6f}  0.000000" for x in first) + " ) ")
    return "\n".join(lines + [" " + "*" * 74, ""])


def couplings(rows):
    return "  Electron-phonon coupling constant, lambda \n\n" + "".join(
        f" Broadening {width:8.4f} lambda {lam:12.4f} dos(Ef)  2.5714 omega_ln [K] {omega:11.4f}\n"
        for width, lam, omega in rows)


def make_run(folder, rows=ROWS, optical=OPTICAL, translations=(1.7, 1.7, 1.7), six=SIX):
    run = folder / "run"
    run.mkdir(parents=True)
    (run / "x.dyn0").write_text("   1   1   2\n   2\n   0.0E+00   0.0E+00   0.0E+00\n   0.0E+00   0.0E+00   0.5E+00\n")
    (run / "x.dyn1").write_text(dyn(GAMMA, optical, translations))
    (run / "x.dyn2").write_text(dyn(AWAY, six))
    (run / "lambda").write_text(couplings(rows))
    return run


def compare(*args):
    done = subprocess.run([sys.executable, str(SCRIPT)] + [str(arg) for arg in args], capture_output=True, text=True)
    return done.returncode, done.stdout


def test_the_limits_are_the_ones_the_plan_fixed():
    """They were written down before any result (docs/hazel-candidates.md) and are not options of the script."""
    assert (C.LAMBDA_REL_LIMIT, C.OMEGA_LOG_REL_LIMIT, C.FREQUENCY_LIMIT_CM1) == (0.005, 0.005, 0.1)
    plan = (ROOT / "docs/hazel-candidates.md").read_text(encoding="utf-8")
    assert "within 0.5% at every broadening" in plan and "agree within 0.1 cm⁻¹" in plan
    assert "--limit" not in SCRIPT.read_text(encoding="utf-8") and "--tol" not in SCRIPT.read_text(encoding="utf-8")


def test_the_test_cell_reads_as_three_translations_and_three_modes():
    found = C.report.modes(dyn(GAMMA, OPTICAL, (1.7, 1.7, 1.7)))
    assert [item["translation"] for item in found] == [True] * 3 + [False] * 3
    assert C.report.frequencies(dyn(AWAY, SIX)) == SIX


def test_two_runs_that_agree_are_within_and_no_value_of_either_is_printed(tmp_path):
    a = make_run(tmp_path / "a")
    b = make_run(tmp_path / "b", rows=[(0.005, 0.7010, 250.5), (0.010, 0.7090, 239.8)],
                 optical=[100.03, 149.98, 200.0], translations=(-0.5, -0.5, -0.5), six=[50.0, 60.0, 70.05, 110.0, 160.0, 210.0])
    code, out = compare(a, b)
    assert code == 0 and out.splitlines()[-1] == "RESULT: within the limits"
    assert "lambda: 2 broadenings; worst relative difference 1.43e-03, at 0.005 Ry (limit 0.005): within" in out
    assert "omega_log: 2 broadenings; worst relative difference 2.00e-03, at 0.005 Ry (limit 0.005): within" in out
    assert "q-point 1: 3 modes; worst difference 0.0300 cm-1 (limit 0.1): within" in out
    assert "q-point 2: 6 modes; worst difference 0.0500 cm-1 (limit 0.1): within" in out
    assert "first 1.7000, 1.7000, 1.7000; second -0.5000, -0.5000, -0.5000" in out
    for value in ("0.7000", "0.7010", "0.7100", "0.7090", "250.0", "250.5", "240.0", "239.8", "100.0", "149.98", "70.05"):
        assert value not in out                                      # differences only


@pytest.mark.parametrize("change, line", [
    ({"rows": [(0.005, 0.7000, 250.0), (0.010, 0.7136, 240.0)]}, "lambda"),          # 0.51 % at the second broadening
    ({"rows": [(0.005, 0.7000, 251.3), (0.010, 0.7100, 240.0)]}, "omega_log"),       # 0.52 % at the first
    ({"optical": [100.0, 150.11, 200.0]}, "q-point 1"),
    ({"six": [50.0, 60.0, 70.0, 110.0, 160.0, 210.2]}, "q-point 2"),
])
def test_each_limit_alone_puts_a_pair_outside(tmp_path, change, line):
    code, out = compare(make_run(tmp_path / "a"), make_run(tmp_path / "b", **change))
    assert code == 1 and out.splitlines()[-1] == "RESULT: OUTSIDE the limits"
    judged = [text for text in out.splitlines()[:-1] if ": within" in text or ": OUTSIDE" in text]
    copies = [text for text in out.splitlines()[:-1] if text.endswith(C.SAME_FILE)]   # files the change left alone
    assert [text.split(":")[0] for text in judged if "OUTSIDE" in text] == [line] and len(judged) + len(copies) == 4


def test_a_difference_equal_to_its_limit_is_within_and_a_little_more_is_not(tmp_path):
    a = make_run(tmp_path / "a")
    edge = make_run(tmp_path / "edge", rows=[(0.005, 0.7035, 251.25), (0.010, 0.7100, 240.0)], optical=[100.1, 150.0, 200.0])
    assert 0.7035 - 0.7 > 0.005 * 0.7                                # floating point alone would call it outside
    code, out = compare(a, edge)
    assert code == 0 and out.count("5.00e-03") == 2 and "0.1000 cm-1" in out
    for name, change in (("l", {"rows": [(0.005, 0.7036, 250.0), (0.010, 0.7100, 240.0)]}),
                         ("w", {"rows": [(0.005, 0.7000, 251.26), (0.010, 0.7100, 240.0)]}),
                         ("f", {"optical": [100.1001, 150.0, 200.0]})):
        assert compare(a, make_run(tmp_path / name, **change))[0] == 1


def test_a_relative_difference_is_taken_against_the_smaller_value():
    assert C.relative_difference(1.0, 1.005) == pytest.approx(0.005)
    assert C.relative_difference(1.005, 1.0) == pytest.approx(0.005)            # the order does not matter
    assert C.relative_difference(0.0, 0.0) == 0.0 and C.relative_difference(0.0, 0.1) == float("inf")
    assert C.verdict(float("inf"), 0.005) == "OUTSIDE" and C.verdict(0.0, 0.005) == "within"


def test_the_translations_carry_no_limit(tmp_path):
    a = make_run(tmp_path / "a", translations=(1.7, 1.7, 1.7))
    b = make_run(tmp_path / "b", translations=(-9.4, 11.9, 11.9))               # far more than 0.1 cm-1 apart
    code, out = compare(a, b)
    assert code == 0 and "first 1.7000, 1.7000, 1.7000; second -9.4000, 11.9000, 11.9000" in out


def test_modes_that_move_together_are_excused_only_at_the_zone_centre(tmp_path):
    """Away from the zone centre the same pattern is an ordinary acoustic mode and is compared."""
    a, b = tmp_path / "a.dyn", tmp_path / "b.dyn"
    a.write_text(dyn(AWAY, OPTICAL, (30.0, 40.0, 50.0)))
    b.write_text(dyn(AWAY, OPTICAL, (30.0, 40.0, 50.5)))
    code, out = compare("--dyn", a, b)
    assert code == 1 and "frequencies: 6 modes; worst difference 0.5000 cm-1 (limit 0.1): OUTSIDE" in out
    assert "translations" not in out


def test_one_q_point_alone_can_be_compared_and_says_what_it_left_out(tmp_path):
    a, b = make_run(tmp_path / "a"), make_run(tmp_path / "b", optical=[100.02, 150.0, 200.0], translations=(0.2, 0.2, 0.2))
    code, out = compare("--dyn", a / "x.dyn1", b / "x.dyn1")
    assert code == 0 and "frequencies: 3 modes; worst difference 0.0200 cm-1 (limit 0.1): within" in out
    assert out.splitlines()[-1] == ("RESULT: within the limits (the frequencies of one q-point only; lambda and "
                                    "omega_log were not compared)")
    (b / "lambda").unlink()                                                    # not needed for one q-point
    assert compare("--dyn", a / "x.dyn1", b / "x.dyn1")[0] == 0


def test_identical_files_are_named_so_a_comparison_that_tests_nothing_shows(tmp_path):
    """Two joins share the files of every q-point but the one that was run twice; a join compared with a copy of
    itself would agree everywhere, and the output has to show that it did so trivially."""
    a = make_run(tmp_path / "a")
    b = make_run(tmp_path / "b", optical=[100.02, 150.0, 200.0])
    code, out = compare(a, b)
    assert code == 0 and out.splitlines()[-1] == "RESULT: within the limits"
    assert "q-point 2: 6 modes; the same file in both runs, so this line tests nothing" in out
    assert "lambda: 2 broadenings; the same file in both runs, so this line tests nothing" in out
    assert "omega_log: 2 broadenings; the same file in both runs, so this line tests nothing" in out
    assert "q-point 1: 3 modes; worst difference 0.0200 cm-1 (limit 0.1): within" in out
    same = [text for text in out.splitlines() if "the same file in both runs" in text]
    assert len(same) == 3 and not any("within" in text or "OUTSIDE" in text for text in same)
    assert "the same file" not in [text for text in out.splitlines() if text.startswith("q-point 1")][0]


def test_a_copy_does_not_hide_a_difference_elsewhere(tmp_path):
    """Lines that test nothing count as no failure, and do not turn another line's OUTSIDE into a pass."""
    a = make_run(tmp_path / "a")
    b = make_run(tmp_path / "b", optical=[100.5, 150.0, 200.0])
    code, out = compare(a, b)
    assert code == 1 and out.splitlines()[-1] == "RESULT: OUTSIDE the limits"
    assert "q-point 1: 3 modes; worst difference 0.5000 cm-1 (limit 0.1): OUTSIDE" in out


def spoil(run, what):
    if what == "no lambda":
        (run / "lambda").unlink()
    elif what == "no q-point file":
        (run / "x.dyn2").unlink()
    elif what == "no dyn0":
        (run / "x.dyn0").unlink()
    elif what == "two dyn0":
        (run / "y.dyn0").write_text((run / "x.dyn0").read_text())
    elif what == "unreadable dyn0":
        (run / "x.dyn0").write_text("   1   1   2\n   two\n")
    elif what == "another q-point":
        (run / "x.dyn2").write_text(dyn((0.0, 0.0, 0.25), SIX))
    elif what == "other broadenings":
        (run / "lambda").write_text(couplings([(0.005, 0.7, 250.0), (0.020, 0.71, 240.0)]))
    elif what == "a broadening fewer":
        (run / "lambda").write_text(couplings(ROWS[:1]))
    elif what == "a value that is not a number":
        (run / "lambda").write_text(couplings(ROWS).replace("0.7100", "   NaN"))
    elif what == "an empty lambda file":
        (run / "lambda").write_text("")
    elif what == "a mode fewer":
        (run / "x.dyn2").write_text(dyn(AWAY, SIX[:5]))
    elif what == "two translations":
        (run / "x.dyn1").write_text(dyn(GAMMA, OPTICAL + [5.0], (1.7, 1.7)))
    elif what == "no modes":
        (run / "x.dyn1").write_text("Dynamical matrix file\n")
    elif what == "a q-point more":
        (run / "x.dyn0").write_text((run / "x.dyn0").read_text().replace("\n   2\n", "\n   3\n") + "   0.0E+00   0.0E+00   0.25E+00\n")
        (run / "x.dyn3").write_text(dyn((0.0, 0.0, 0.25), SIX))
    else:
        raise AssertionError(what)


@pytest.mark.parametrize("what, said", [
    ("no lambda", "lambda is not a file"), ("no q-point file", "lacks x.dyn2"), ("no dyn0", "expected one <prefix>.dyn0"),
    ("two dyn0", "expected one <prefix>.dyn0"), ("unreadable dyn0", "the number of q-points could not be read"),
    ("another q-point", "are for different q-points"), ("other broadenings", "the broadenings differ"),
    ("a broadening fewer", "the broadenings differ"), ("a value that is not a number", "1 of the 2 broadenings"),
    ("an empty lambda file", "0 of the 0 broadenings"), ("a mode fewer", "modes besides translations"),
    ("two translations", "2 translations were found, not three"), ("no modes", "no q-point or no modes"),
    ("a q-point more", "q-points and"),
])
@pytest.mark.parametrize("spoiled", ["first", "second"])
def test_what_cannot_be_compared_is_not_called_a_failure_of_the_runs(tmp_path, what, said, spoiled):
    a, b = make_run(tmp_path / "a"), make_run(tmp_path / "b")
    spoil(a if spoiled == "first" else b, what)
    code, out = compare(a, b)
    assert code == 2 and out.startswith("RESULT: could not compare: ") and said in out
    assert "within" not in out and "OUTSIDE" not in out                         # no partial verdict before the refusal


def test_the_same_folder_or_file_twice_is_refused(tmp_path):
    a = make_run(tmp_path / "a")
    assert compare(a, a) == (2, "RESULT: could not compare: the same folder was given twice\n")
    assert compare(a, tmp_path / "a" / "." / "run")[0] == 2                     # however the path is spelt
    assert compare("--dyn", a / "x.dyn1", a / "x.dyn1") == (2, "RESULT: could not compare: the same file was given twice\n")
    assert compare(a, tmp_path / "nowhere")[0] == 2 and compare("--dyn", a / "x.dyn1", a / "x.dyn9")[0] == 2


def test_a_one_atom_cell_has_nothing_to_compare_at_the_zone_centre(tmp_path):
    """Aluminium, the cell the join was tested on: its three zone-centre modes are all translations."""
    gamma = (ROOT / "tests/fixtures/phonon/al.gamma.dyn").read_text(encoding="utf-8")
    a, b = tmp_path / "a.dyn", tmp_path / "b.dyn"
    a.write_text(gamma)
    b.write_text(gamma.replace("1.748443", "-0.495983"))
    code, out = compare("--dyn", a, b)
    assert code == 0 and "frequencies: no modes besides the three translations" in out
    assert "first 1.7484, 1.7484, 1.7484; second -0.4960, -0.4960, -0.4960" in out


def test_a_file_that_is_there_and_cannot_be_opened_is_no_verdict(tmp_path, monkeypatch, capsys):
    """Made up with a patched read: the user that runs the tests may be root, who can open every file."""
    a, b = make_run(tmp_path / "a"), make_run(tmp_path / "b")
    real = Path.read_text

    def denied(self, *args, **kwargs):
        if self == b / "x.dyn2":
            raise PermissionError(13, "Permission denied", str(self))
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", denied)
    assert C.run([str(a), str(b)]) == 2
    out = capsys.readouterr().out
    assert out.startswith("RESULT: could not compare: ") and "x.dyn2" in out
    assert "within" not in out and "OUTSIDE" not in out


def test_a_fault_of_the_tool_never_ends_with_the_status_of_outside(tmp_path, monkeypatch, capsys):
    a, b = make_run(tmp_path / "a"), make_run(tmp_path / "b")

    def broken(*args):
        raise RuntimeError("a fault of the tool")

    monkeypatch.setattr(C, "compare_runs", broken)
    assert C.run([str(a), str(b)]) == 3
    captured = capsys.readouterr()
    assert captured.out == "RESULT: no verdict: the comparison tool itself failed (see the traceback)\n"
    assert "RuntimeError: a fault of the tool" in captured.err
    assert SCRIPT.read_text(encoding="utf-8").rstrip().endswith("sys.exit(run())")      # the script goes through run()


def test_a_command_line_that_cannot_be_read_ends_with_2(tmp_path):
    assert compare()[0] == 2 and compare(tmp_path)[0] == 2 and compare("--nothing", tmp_path, tmp_path)[0] == 2

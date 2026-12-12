"""scripts/join_phonon_q_points.py: q-points that ran in separate folders, joined into one run folder for the chain."""
import ast
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import join_phonon_q_points as J  # noqa: E402
import phonon_chain_report as R  # noqa: E402

SCRIPT = ROOT / "scripts/join_phonon_q_points.py"
CHAIN = ROOT / "scripts/hpc/submit_phonon_chain.sh"
FIXTURES = ROOT / "tests/fixtures/phonon"
BENCHMARK = ROOT / "data/benchmarks/candidates/zr6ga2ni"       # the published benchmark, not a candidate

VECTORS = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.5), (0.5, 0.0, 0.0)]
PIECES = [3, 2, 4]                                               # irreducible representations of each q-point
STEMS = ["a2Fq2r.51", "a2Fq2r.52", "elph.inp_lambda"]
PH_IN = """phonons and electron-phonon coupling
 &inputph
    prefix   = 'x'
    outdir   = './tmp'
    fildyn   = 'x.dyn'
    fildvscf = 'dvscf'
    ldisp    = .true.
    nq1 = 1
    nq2 = 1
    nq3 = 3
    tr2_ph   = 1.0d-14
    trans    = .true.
    electron_phonon = 'interpolated'
    el_ph_sigma  = 0.005
    el_ph_nsigma = 10
    recover  = .true.
 /
"""
# what the sed of the folder recipe puts in place of the recover line (docs/hazel-candidates.md, "The folder recipe")
RECIPE = "recover  = .false.\n    start_q  = {n}\n    last_q   = {n}\n    alpha_mix(1) = 0.3\n    nmix_ph  = 8"


def q_line(vector):
    return "     q = ( {:14.9f} {:14.9f} {:14.9f} ) ".format(*vector)


def dyn_text(vector, k):
    return "\n".join(["Dynamical matrix file", "", q_line(vector), "",
                      f"     freq (    1) =       {k}.234567 [THz] =      {k}41.170000 [cm-1]", ""])


def coupling_text(stem, vector, k):
    if stem == "elph.inp_lambda":
        return "{:15.6f}{:15.6f}{:15.6f}    10     3\n  0.25{}365E-05\n".format(*vector, k)
    return "\n".join([f" 0.0{k}5 7.7 10", "", "     Dynamical  Matrix in cartesian axes", "", q_line(vector), ""])


def section(vector, total, kept=0, converged=None, failed=False):
    """One q-point's part of a ph.out, in the lines ph.x 7.6 writes (tests/fixtures/phonon/al.split-q5.ph.out)."""
    converged = total - kept if converged is None else converged
    lines = ["", "     Calculation of q = {:12.7f}{:12.7f}{:12.7f}".format(*vector), "",
             f"     There are {total:4d} irreducible representations", ""]
    for n in range(1, total + 1):
        lines += [f"     Representation {n:5d}      1 modes -  {'Done' if n <= kept else 'To be done'}", ""]
    for n in range(kept + 1, kept + converged + 1):
        lines += [f"     Representation # {n:3d} mode # {n:3d}", "", "     End of self-consistent calculation", "",
                  "     Convergence has been achieved ", ""]
    if failed:
        lines += ["     End of self-consistent calculation", "", "     No convergence has been achieved ", ""]
    return "\n".join(lines)


def ph_out(sections, version="7.6", processes=4, pools=4, done=True):
    head = ["", f"     Program PHONON v.{version} starts on 12Dec2026 at  1: 2: 3 ", "",
            "     Parallel version (MPI & OpenMP), running on       4 processor cores",
            f"     Number of MPI processes:             {processes:5d}", "     Threads/MPI process:                     1", "",
            f"     K-points division:     npool     =  {pools:6d}", "",
            "     Saving dvscf to file. Distribute only q points, not irreducible representations.", ""]
    tail = ["", "=" + "-" * 78 + "=", "   JOB DONE.", "=" + "-" * 78 + "=", ""] if done else [""]
    return "\n".join(head) + "".join(sections) + "\n".join(tail)


def write_results(run, k, vectors=VECTORS, stems=STEMS, prefix="x"):
    (run / f"{prefix}.dyn{k}").write_text(dyn_text(vectors[k - 1], k))
    (run / "elph_dir").mkdir(exist_ok=True)
    for stem in stems:
        (run / "elph_dir" / f"{stem}.{k}").write_text(coupling_text(stem, vectors[k - 1], k))


def dyn0_text(vectors, grid="   1   1   3"):
    return "\n".join([grid, f"{len(vectors):4d}"] + ["".join(f"{x:24.15E}" for x in vector) for vector in vectors]) + "\n"


def make_base(root, name="x-full-nk4"):
    """A pooled run as the stopped benchmark run is: q-point 1 finished, then "No convergence" in q-point 2."""
    base = root / name
    run = base / "run"
    (run / "tmp/x.save").mkdir(parents=True)
    (run / "tmp/_ph0/x.phsave").mkdir(parents=True)
    (base / "pp").mkdir()
    (base / "logs").mkdir()
    (base / "pp/X_ONCV_PBE_sr.upf").write_text("<UPF version=\"2.0.1\">\n")
    (base / "package.json").write_text('{"name": "x", "formula": "X"}\n')
    (base / "CHAIN_MODE.txt").write_text("mode=full\n")
    for name in ("rtsc-x-scf-fit.1000.out", "rtsc-x-scf.1001.out", "rtsc-x-ph.1002.out", "rtsc-x-ph.1002.err",
                 "rtsc-x-q2r.1003.out"):
        (base / "logs" / name).write_text("")
    for name in ("scf.in", "scf_fit.in", "q2r.in", "matdyn.in", "scf.out", "scf_fit.out"):
        (run / name).write_text(f"the base's {name}\n")
    (run / "ph.in").write_text(PH_IN)
    (run / "tmp/x.a2Fsave").write_text("the fit mesh's eigenvalues\n")
    (run / "tmp/x.xml").write_text("<a/>\n")
    (run / "tmp/x.wfc1").write_bytes(b"\x00" * 64)                     # ph.x's own copy of the wavefunctions
    (run / "tmp/x.save/data-file-schema.xml").write_text("<qes:espresso>one ground state</qes:espresso>\n")
    (run / "tmp/x.save/wfc1.dat").write_bytes(b"\x01" * 256)
    (run / "tmp/_ph0/x.phsave/status_run.xml").write_text("<scratch/>\n")
    (run / "x.dyn0").write_text(dyn0_text(VECTORS))
    write_results(run, 1)
    (run / "ph.out").write_text(ph_out([section(VECTORS[0], PIECES[0]),
                                        section(VECTORS[1], PIECES[1], converged=1, failed=True)]))
    return base


def make_split(root, base, k, kept=0, set_aside=(), name=None, prefix="x"):
    """A folder for q-point k, made from the base by the copy and the sed of the folder recipe, with ph.x's results."""
    split = root / (name or f"x-q{k}-a")
    (split / "run/tmp").mkdir(parents=True)
    (split / "logs").mkdir()
    shutil.copytree(base / "pp", split / "pp")
    for name in ("package.json", "CHAIN_MODE.txt"):
        shutil.copy2(base / name, split / name)
    for path in (base / "run").glob("*.in"):
        shutil.copy2(path, split / "run" / path.name)
    for path in (base / "run/tmp").iterdir():
        if path.name != "_ph0":
            (shutil.copytree if path.is_dir() else shutil.copy2)(path, split / "run/tmp" / path.name)
    text = (split / "run/ph.in").read_text()
    assert text.count("recover  = .true.") == 1
    (split / "run/ph.in").write_text(text.replace("recover  = .true.", RECIPE.format(n=k)))
    shutil.copy2(base / "run" / f"{prefix}.dyn0", split / "run" / f"{prefix}.dyn0")   # ph.x writes it in every folder
    return split


def finish_split(split, k, kept=0, set_aside=(), job=None):
    write_results(split / "run", k)
    (split / "run/ph.out").write_text(ph_out([section(VECTORS[k - 1], PIECES[k - 1], kept=kept)]))
    for name in set_aside:                                  # an earlier run's output, copied aside before a resume
        (split / "run" / f"ph.out.{name}").write_text(ph_out([section(VECTORS[k - 1], PIECES[k - 1], converged=kept)],
                                                             done=False))
    job = job or 2000 + k
    (split / "logs" / f"rtsc-{split.name}-ph.{job}.out").write_text("")
    (split / "logs" / f"rtsc-{split.name}-ph.{job}.err").write_text("")
    return split


@pytest.fixture
def folders(tmp_path):
    """(the base, [the folder of each q-point]): q-point 1 from the base, 2 resumed once, 3 in one go."""
    base = make_base(tmp_path)
    q2 = finish_split(make_split(tmp_path, base, 2), 2, kept=1, set_aside=["test-a-3h"])
    q3 = finish_split(make_split(tmp_path, base, 3), 3)
    return base, [base, q2, q3]


def snapshot(root):
    """{relative path: sha256} of every file under root, and the folders, so that any change shows."""
    found = {}
    for path in sorted(root.rglob("*")):
        found[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "folder"
    return found


def join(*args, home="/nonexistent-home"):
    done = subprocess.run([sys.executable, str(SCRIPT)] + [str(arg) for arg in args], capture_output=True, text=True,
                          env={"PATH": os.environ["PATH"], "HOME": str(home)})
    return done.returncode, done.stdout, done.stderr


def refused(tmp_path, base, sources, said, at=None):
    """The join is refused with `said`, names the q-point when the fault is one q-point's, and creates nothing."""
    before = snapshot(tmp_path)
    for check_only in (True, False):
        code, out, err = join(*(["--check"] if check_only else []), tmp_path / "x-joined", base, *sources)
        assert code == 1 and out == "", (code, out, err)
        assert err.startswith("refusing: ") and said in err and len(err.splitlines()) == 1, err
        if at is not None:
            assert err.startswith(f"refusing: q-point {at}: "), err
        else:
            assert not err.startswith("refusing: q-point "), err
    assert snapshot(tmp_path) == before


# --- reading real ph.x output ---------------------------------------------------------------------------------

def test_a_real_resumed_q_point_reads_as_finished():
    """ph.x 7.6 on aluminium, started with start_q = last_q = 5 and resumed twice: two pieces kept, one converged."""
    state = J.q_point_state(FIXTURES / "al.split-q5.ph.out", (0.75, -0.25, 0.75))
    assert state == {"program": "PHONON", "version": "7.6", "mpi_processes": 4, "pools": 4,
                     "pieces": {"kept": 2, "converged": 1, "of": 3}}


def test_a_real_run_killed_inside_its_second_q_point_gives_the_first_and_refuses_the_second():
    killed = FIXTURES / "al.base-killed-in-q2.ph.out"
    assert J.q_point_state(killed, (0.0, 0.0, 0.0))["pieces"] == {"kept": 0, "converged": 1, "of": 1}
    with pytest.raises(J.Refused, match="0 pieces kept and 0 converged .* which is not all 2"):
        J.q_point_state(killed, (-0.25, 0.25, -0.25))
    with pytest.raises(J.Refused, match="0 times, not once"):
        J.q_point_state(killed, (0.5, -0.5, 0.5))                                # it never reached this one


def test_the_synthetic_output_has_the_lines_of_the_real_one():
    """The refusals below are tested on text written here, so its lines must be the ones ph.x writes."""
    real = (FIXTURES / "al.split-q5.ph.out").read_text().splitlines()
    made = ph_out([section((0.75, -0.25, 0.75), 3, kept=2)]).splitlines()
    for line in ("     Calculation of q =    0.7500000  -0.2500000   0.7500000", "     There are    3 irreducible representations",
                 "     Representation     1      1 modes -  Done", "     Representation     3      1 modes -  To be done",
                 "     Convergence has been achieved ", "   JOB DONE.", "     K-points division:     npool     =       4"):
        assert line in real and line in made, line
    assert [line for line in real if "Number of MPI processes" in line] == \
           [line for line in made if "Number of MPI processes" in line]
    assert [line.split("starts")[0] for line in real if "Program PHONON" in line] == ["     Program PHONON v.7.6 "] == \
           [line.split("starts")[0] for line in made if "Program PHONON" in line]


def test_the_ph_in_of_every_package_can_be_read():
    packages = sorted((ROOT / "data/benchmarks/candidates").glob("*/run/ph.in"))
    assert len(packages) >= 10
    for path in packages:
        settings = J.ph_settings(path)
        assert settings["recover"] == ".true." and "tr2_ph" in settings and "start_q" not in settings, path
        changed = path.read_text().replace("recover  = .true.", RECIPE.format(n=3))        # the recipe's sed applies
        assert changed != path.read_text(), path


def test_the_recipe_changes_only_what_may_differ(tmp_path):
    (tmp_path / "a.in").write_text(PH_IN)
    (tmp_path / "b.in").write_text(PH_IN.replace("recover  = .true.", RECIPE.format(n=2)))
    a, b = J.ph_settings(tmp_path / "a.in"), J.ph_settings(tmp_path / "b.in")
    assert {name for name in set(a) | set(b) if a.get(name) != b.get(name)} == set(J.ALLOWED_TO_DIFFER)
    assert b["alpha_mix(1)"] == "0.3" and b["start_q"] == b["last_q"] == "2" and b["nmix_ph"] == "8"
    assert "tr2_ph" not in J.ALLOWED_TO_DIFFER and "el_ph_sigma" not in J.ALLOWED_TO_DIFFER


def test_values_are_compared_as_numbers_where_they_are_numbers():
    assert J.same_value("1.0d-14", "1.0E-14") and J.same_value("0.005", "5.0d-3") and J.same_value(".TRUE.", ".true.")
    assert not J.same_value("1.0d-14", "1.0d-12") and not J.same_value("1.0d-14", None) and J.same_value(None, None)
    assert not J.same_value("'x.dyn'", "'y.dyn'")


# --- the good path --------------------------------------------------------------------------------------------

def test_check_runs_every_test_and_creates_nothing(tmp_path, folders):
    base, sources = folders
    before = snapshot(tmp_path)
    code, out, err = join("--check", tmp_path / "x-joined", base, *sources)
    assert (code, err) == (0, "")
    assert out.splitlines()[-1] == f"ready: nothing was created. Without --check this makes {tmp_path / 'x-joined'}"
    assert snapshot(tmp_path) == before


def test_the_table_has_one_row_per_q_point_and_nothing_the_calculation_found(tmp_path, folders):
    base, sources = folders
    code, out, err = join("--check", tmp_path / "x-joined", base, *sources)
    rows = [line for line in out.splitlines() if line.startswith("| ")]
    assert rows[2:] == [
        "| 1 | `x-full-nk4` | 7.6 | 4 | 4 | 0 + 3 = 3 | default | default | 1.0d-14 | 1002 | none |",
        "| 2 | `x-q2-a` | 7.6 | 4 | 4 | 1 + 1 = 2 | 0.3 | 8 | 1.0d-14 | 2002 | ph.out.test-a-3h |",
        "| 3 | `x-q3-a` | 7.6 | 4 | 4 | 0 + 4 = 4 | 0.3 | 8 | 1.0d-14 | 2003 | none |"]
    assert rows[0].count("|") == rows[1].count("|") == rows[2].count("|") == 12
    digest = hashlib.sha256((base / "run/tmp/x.a2Fsave").read_bytes()).hexdigest()
    assert f"3 q-points, 3 coupling files each; one ground state, fit mesh and q grid in every folder; " \
           f"tmp/x.a2Fsave sha256 {digest}" in out
    for value in ("234567", "41.17", "365E-05", "[cm-1]", "THz"):                # the fake frequencies and couplings
        assert value not in out


def test_the_join_takes_each_q_point_from_its_own_folder(tmp_path, folders):
    base, sources = folders
    before = snapshot(tmp_path)
    joined = tmp_path / "x-joined"
    code, out, err = join(joined, base, *sources)
    assert (code, err) == (0, "")
    assert out.splitlines()[-1] == (f"made {joined}: 4 x.dyn files, 9 coupling files, JOIN.json. Next: the chain on "
                                    "it with START_AT=q2r")
    made = snapshot(joined)
    assert sorted(made) == sorted([
        "CHAIN_MODE.txt", "JOIN.json", "logs", "package.json", "pp", "pp/X_ONCV_PBE_sr.upf", "run", "run/elph_dir",
        "run/elph_dir/a2Fq2r.51.1", "run/elph_dir/a2Fq2r.51.2", "run/elph_dir/a2Fq2r.51.3",
        "run/elph_dir/a2Fq2r.52.1", "run/elph_dir/a2Fq2r.52.2", "run/elph_dir/a2Fq2r.52.3",
        "run/elph_dir/elph.inp_lambda.1", "run/elph_dir/elph.inp_lambda.2", "run/elph_dir/elph.inp_lambda.3",
        "run/matdyn.in", "run/ph.in", "run/ph.q1.in", "run/ph.q1.out", "run/ph.q2.in", "run/ph.q2.out",
        "run/ph.q2.out.test-a-3h", "run/ph.q3.in", "run/ph.q3.out", "run/q2r.in", "run/scf.in", "run/scf.out",
        "run/scf_fit.in", "run/scf_fit.out", "run/tmp", "run/tmp/x.a2Fsave", "run/tmp/x.save",
        "run/tmp/x.save/data-file-schema.xml", "run/tmp/x.save/wfc1.dat", "run/tmp/x.wfc1", "run/tmp/x.xml",
        "run/x.dyn0", "run/x.dyn1", "run/x.dyn2", "run/x.dyn3"])
    assert "run/ph.out" not in made and not any("_ph0" in name for name in made)   # no ph.x ran in the joined folder
    origin = {1: base, 2: sources[1], 3: sources[2]}
    for k, source in origin.items():
        taken = {f"run/x.dyn{k}": f"run/x.dyn{k}", f"run/ph.q{k}.in": "run/ph.in", f"run/ph.q{k}.out": "run/ph.out"}
        taken.update({f"run/elph_dir/{stem}.{k}": f"run/elph_dir/{stem}.{k}" for stem in STEMS})
        for name, was in taken.items():
            assert made[name] == before[f"{source.name}/{was}"], name
    assert made["run/ph.q2.out.test-a-3h"] == before["x-q2-a/run/ph.out.test-a-3h"]
    for name in ("pp/X_ONCV_PBE_sr.upf", "package.json", "CHAIN_MODE.txt", "run/scf.in", "run/scf_fit.in", "run/q2r.in",
                 "run/matdyn.in", "run/ph.in", "run/scf.out", "run/scf_fit.out", "run/x.dyn0", "run/tmp/x.a2Fsave",
                 "run/tmp/x.save/data-file-schema.xml", "run/tmp/x.save/wfc1.dat", "run/tmp/x.wfc1", "run/tmp/x.xml"):
        assert made[name] == before[f"x-full-nk4/{name}"], name
    after = snapshot(tmp_path)
    assert {name: digest for name, digest in after.items() if not name.startswith("x-joined")} == before   # sources untouched
    assert not [name for name in after if ".partial-" in name]


def test_join_json_records_where_each_file_came_from(tmp_path, folders):
    base, sources = folders
    joined = tmp_path / "x-joined"
    assert join(joined, base, *sources)[0] == 0
    record = json.loads((joined / "JOIN.json").read_text())
    made = snapshot(joined)
    assert record["made_by"] == "scripts/join_phonon_q_points.py" and record["prefix"] == "x"
    assert record["base"] == str(base.resolve())
    assert record["same_in_every_folder"] == {name: made[name] for name in (
        "run/scf.in", "run/scf_fit.in", "run/q2r.in", "run/matdyn.in", "run/x.dyn0", "run/tmp/x.a2Fsave",
        "run/tmp/x.save/data-file-schema.xml", "pp/X_ONCV_PBE_sr.upf")}
    assert [(row["q_point"], row["from"], row["q"]) for row in record["q_points"]] == [
        (k, str(source.resolve()), list(VECTORS[k - 1])) for k, source in enumerate(sources, start=1)]
    files = {name: digest for row in record["q_points"] for name, digest in row["files"].items()}
    assert files == {name[len("run/"):]: digest for name, digest in made.items()
                     if digest != "folder" and (name.startswith("run/elph_dir/") or name.startswith("run/ph.q")
                                                or (name.startswith("run/x.dyn") and name != "run/x.dyn0"))}
    q2 = record["q_points"][1]
    assert q2["pieces"] == {"kept": 1, "converged": 1, "of": 2} and q2["ph_jobs"] == ["2002"]
    assert q2["set_aside"] == ["ph.out.test-a-3h"] and q2["settings"]["alpha_mix(1)"] == "0.3"
    assert record["q_points"][0]["settings"] == {"tr2_ph": "1.0d-14", "recover": ".true.", "start_q": "default",
                                                 "last_q": "default", "alpha_mix(1)": "default", "nmix_ph": "default"}
    text = (joined / "JOIN.json").read_text()
    for value in ("234567", "41.17", "365E-05"):
        assert value not in text


def test_check_and_the_join_print_the_same_table(tmp_path, folders):
    base, sources = folders
    checked = join("--check", tmp_path / "x-joined", base, *sources)[1].splitlines()
    made = join(tmp_path / "x-joined", base, *sources)[1].splitlines()
    assert checked[:-1] == made[:-1] and len(checked) == 7


def test_a_second_join_can_take_a_q_point_from_another_folder(tmp_path, folders):
    """The plan's second join: q-point 1 from a folder of its own instead of the base."""
    base, sources = folders
    q1 = finish_split(make_split(tmp_path, base, 1, name="x-q1-a"), 1, job=2001)
    (q1 / "run/x.dyn1").write_text(dyn_text(VECTORS[0], 1).replace("141.17", "141.19"))     # a rerun differs a little
    first, second = tmp_path / "x-joined", tmp_path / "x-joined-g"
    assert join(first, base, *sources)[0] == 0
    code, out, err = join(second, base, q1, *sources[1:])
    assert (code, err) == (0, "") and "| 1 | `x-q1-a` | 7.6 | 4 | 4 | 0 + 3 = 3 | 0.3 | 8 | 1.0d-14 | 2001 | none |" in out
    a, b = snapshot(first), snapshot(second)
    assert sorted(a) == sorted(b)
    assert sorted(name for name in a if a[name] != b[name]) == [
        "JOIN.json", "run/ph.q1.in", "run/ph.q1.out", "run/x.dyn1"]


def test_folders_can_be_given_as_relative_paths(tmp_path, folders):
    base, sources = folders
    done = subprocess.run([sys.executable, str(SCRIPT), "x-joined", base.name] + [source.name for source in sources],
                          cwd=tmp_path, capture_output=True, text=True, env={"PATH": os.environ["PATH"], "HOME": "/nonexistent-home"})
    assert done.returncode == 0 and (tmp_path / "x-joined/JOIN.json").is_file()
    record = json.loads((tmp_path / "x-joined/JOIN.json").read_text())
    assert record["base"] == str(base.resolve()) and record["q_points"][2]["from"] == str(sources[2].resolve())


# --- refusals: where the join would go ------------------------------------------------------------------------

def test_a_join_folder_that_exists_is_never_written_into(tmp_path, folders):
    base, sources = folders
    (tmp_path / "x-joined").mkdir()
    refused(tmp_path, base, sources, "already exists; a joined folder is never written into")
    (tmp_path / "x-joined").rmdir()
    (tmp_path / "x-joined").write_text("a file\n")
    refused(tmp_path, base, sources, "already exists")
    (tmp_path / "x-joined").unlink()
    (tmp_path / "x-joined").symlink_to(tmp_path / "nowhere")                     # a link that points at nothing
    refused(tmp_path, base, sources, "already exists")


def test_a_q_point_s_own_folder_cannot_be_the_join(tmp_path, folders):
    base, sources = folders
    before = snapshot(tmp_path)
    for target in (sources[1], base):
        code, out, err = join(target, base, *sources)
        assert code == 1 and "already exists" in err
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize("where", ["x-full-nk4/joined", "x-full-nk4/run/tmp/joined", "x-full-nk4/run/joined",
                                   "x-q2-a/joined", "x-q3-a/run/elph_dir/joined", "link-to-base/joined",
                                   "x-q3-a/../x-full-nk4/run/tmp/joined"])
def test_the_join_does_not_go_inside_a_folder_it_joins_from(tmp_path, folders, where):
    """Found in review: a join folder inside the base's tmp/ was copied into itself until the path ran out."""
    base, sources = folders
    (tmp_path / "link-to-base").symlink_to(base, target_is_directory=True)
    before = snapshot(tmp_path)
    for check_only in (True, False):
        code, out, err = join(*(["--check"] if check_only else []), tmp_path / where, base, *sources)
        assert (code, out) == (1, ""), (code, out, err)
        assert "one of the folders to join from; give a folder beside them" in err and len(err.splitlines()) == 1
    assert snapshot(tmp_path) == before


def test_a_join_beside_the_folders_is_not_taken_for_one_inside_them(tmp_path, folders):
    base, sources = folders
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "link-out").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    for where in ("x-full-nk4-joined", "x-q2-a.joined", "x-full-nk", "link-out/x-joined", "x-q2-a/../x-joined"):
        assert join("--check", tmp_path / where, base, *sources)[0] == 0, where
    assert join(base / ".." / "link-out" / "x-joined", base, *sources)[0] == 0
    assert (tmp_path / "elsewhere/x-joined/JOIN.json").is_file()


def test_home_is_followed_through_a_link_and_a_home_of_slash_is_no_home(tmp_path, folders):
    base, sources = folders
    (tmp_path / "home-link").symlink_to(tmp_path, target_is_directory=True)
    code, out, err = join("--check", tmp_path / "x-joined", base, *sources, home=tmp_path / "home-link")
    assert (code, out) == (1, "") and "join_dir is under $HOME" in err
    code, out, err = join("--check", tmp_path / "home-link" / "x-joined", base, *sources, home=tmp_path)
    assert (code, out) == (1, "") and "join_dir is under $HOME" in err
    assert join("--check", tmp_path / "x-joined", base, *sources, home="/")[0] == 0
    assert join("--check", tmp_path / "x-joined", base, *sources, home="")[0] == 0


def test_the_join_does_not_go_under_home_or_into_a_missing_folder(tmp_path, folders):
    base, sources = folders
    before = snapshot(tmp_path)
    for home in (tmp_path, tmp_path / "x-joined", str(tmp_path) + "/"):
        code, out, err = join(tmp_path / "x-joined", base, *sources, home=home)
        assert (code, out) == (1, "") and "join_dir is under $HOME; use the work area" in err
    for elsewhere in (str(tmp_path) + "-other", str(tmp_path)[:-1], str(tmp_path / "x-join")):   # same first letters only
        assert join("--check", tmp_path / "x-joined", base, *sources, home=elsewhere)[0] == 0, elsewhere
    code, out, err = join(tmp_path / "missing" / "x-joined", base, *sources)
    assert (code, out) == (1, "") and f"{tmp_path / 'missing'} is not a folder" in err
    code, out, err = join(tmp_path / "x-joined", base, sources[0], sources[1], tmp_path / "x-q9-a")
    assert (code, out) == (1, "") and f"{tmp_path / 'x-q9-a'} is not a folder" in err
    assert snapshot(tmp_path) == before


# --- refusals: the base ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("gone, said", [
    ("pp", "is not a run folder of the chain with a ground state"), ("run/tmp", "is not a run folder of the chain"),
    ("package.json", "package.json is missing"), ("CHAIN_MODE.txt", "CHAIN_MODE.txt is missing"),
    ("run/scf.out", "scf.out is missing"), ("run/scf_fit.out", "scf_fit.out is missing"),
    ("run/x.dyn0", "expected one <prefix>.dyn0"), ("pp/X_ONCV_PBE_sr.upf", "holds no pseudopotential"),
    ("run/scf_fit.in", "lacks run/scf_fit.in"), ("run/tmp/x.a2Fsave", "lacks run/tmp/x.a2Fsave"),
    ("run/tmp/x.save/data-file-schema.xml", "lacks run/tmp/x.save/data-file-schema.xml"),
])
def test_a_base_without_a_finished_ground_state_is_refused(tmp_path, gone, said):
    base = make_base(tmp_path)
    target = base / gone
    shutil.rmtree(target) if target.is_dir() else target.unlink()
    refused(tmp_path, base, [base, base, base], said)


def test_a_base_whose_ph_in_is_gone_is_refused(tmp_path, folders):
    base, sources = folders
    (base / "run/ph.in").unlink()
    refused(tmp_path, base, sources, "ph.in is missing")


@pytest.mark.parametrize("text, said", [
    ("   1   1   3\n", "the q-points could not be read"), ("   1   1   3\n   three\n", "the q-points could not be read"),
    ("   1   1   3\n   3\n   0.0 0.0 0.0\n   0.0 0.0 0.5\n", "the q-points could not be read"),      # one line short
    ("   1   1   3\n   3\n   0.0 0.0 0.0\n   0.0 0.0\n   0.5 0.0 0.0\n", "the q-points could not be read"),
    ("   1   1   3\n   0\n", "the q-points could not be read"), ("", "the q-points could not be read"),
])
def test_a_q_point_list_that_cannot_be_read_is_refused(tmp_path, folders, text, said):
    base, sources = folders
    for folder in {base, *sources}:
        (folder / "run/x.dyn0").write_text(text)
    refused(tmp_path, base, sources, said)


def test_two_q_point_lists_in_one_folder_are_refused(tmp_path, folders):
    base, sources = folders
    shutil.copy2(base / "run/x.dyn0", base / "run/y.dyn0")
    refused(tmp_path, base, sources, "expected one <prefix>.dyn0 in")


def test_one_folder_is_needed_for_every_q_point(tmp_path, folders):
    base, sources = folders
    refused(tmp_path, base, sources[:2], "x.dyn0 lists 3 q-points and 2 folders were given for them")
    refused(tmp_path, base, sources + [sources[2]], "x.dyn0 lists 3 q-points and 4 folders were given for them")


# --- refusals: one ground state, one fit mesh, one q grid, one set of phonon settings ---------------------------

@pytest.mark.parametrize("name", ["run/scf.in", "run/scf_fit.in", "run/q2r.in", "run/matdyn.in", "run/x.dyn0",
                                  "run/tmp/x.a2Fsave", "run/tmp/x.save/data-file-schema.xml", "pp/X_ONCV_PBE_sr.upf"])
@pytest.mark.parametrize("how", ["changed", "gone"])
def test_a_folder_that_does_not_share_the_base_s_ground_state_and_inputs_is_refused(tmp_path, folders, name, how):
    """Two ground states can give the same a2Fsave and still differ (seen on aluminium), so the record of the
    ground state itself, data-file-schema.xml, is compared too."""
    base, sources = folders
    target = sources[2] / name
    target.write_bytes(target.read_bytes() + b"\n") if how == "changed" else target.unlink()
    refused(tmp_path, base, sources, f"{target} is missing or differs from {base / name}", at=3)


@pytest.mark.parametrize("old, new, names", [
    ("tr2_ph   = 1.0d-14", "tr2_ph   = 1.0d-12", "tr2_ph"), ("el_ph_sigma  = 0.005", "el_ph_sigma  = 0.01", "el_ph_sigma"),
    ("el_ph_nsigma = 10", "el_ph_nsigma = 5", "el_ph_nsigma"), ("    trans    = .true.\n", "", "trans"),
    ("    nq3 = 3\n", "    nq3 = 3\n    max_seconds = 100\n", "max_seconds"),
    ("    nq3 = 3\n", "    nq3 = 3\n    start_irr = 1\n    last_irr = 1\n", "last_irr, start_irr"),
    ("fildvscf = 'dvscf'", "fildvscf = 'other'", "fildvscf"), ("electron_phonon = 'interpolated'", "electron_phonon = 'lambda_tetra'", "electron_phonon"),
])
def test_a_phonon_setting_that_may_not_differ_is_refused(tmp_path, folders, old, new, names):
    base, sources = folders
    path = sources[1] / "run/ph.in"
    text = path.read_text()
    assert text.count(old) == 1
    path.write_text(text.replace(old, new))
    refused(tmp_path, base, sources, f"differs from {base / 'run/ph.in'} in {names}; only recover, start_q, last_q, "
            "alpha_mix(1), nmix_ph may differ", at=2)


def test_the_same_setting_written_another_way_is_accepted(tmp_path, folders):
    base, sources = folders
    path = sources[1] / "run/ph.in"
    path.write_text(path.read_text().replace("tr2_ph   = 1.0d-14", "TR2_PH=1.0E-14,  ! as tight as the base")
                    .replace("ldisp    = .true.", "ldisp = .TRUE."))
    assert join("--check", tmp_path / "x-joined", base, *sources)[0] == 0


@pytest.mark.parametrize("old, new, said", [
    ("    nq1 = 1\n    nq2 = 1\n", "    nq1 = 1, nq2 = 1\n", "cannot read the line 'nq1 = 1, nq2 = 1'"),
    ("    nq3 = 3\n", "    nq3 = 3\n    nq3 = 3\n", "sets nq3 twice"), ("\n /\n", "\n", "no complete &inputph namelist"),
    (" &inputph\n", " &input_ph\n", "no complete &inputph namelist"), ("    nq3 = 3\n", "    nq3 3\n", "cannot read the line 'nq3 3'"),
])
def test_a_ph_in_that_cannot_be_read_is_refused_and_not_guessed_at(tmp_path, folders, old, new, said):
    base, sources = folders
    path = sources[2] / "run/ph.in"
    assert path.read_text().count(old) == 1
    path.write_text(path.read_text().replace(old, new))
    refused(tmp_path, base, sources, said, at=3)


# --- refusals: the results of each q-point ---------------------------------------------------------------------

def test_folders_in_the_wrong_order_are_refused(tmp_path, folders):
    base, sources = folders
    refused(tmp_path, base, [base, sources[2], sources[1]], "x.dyn2 is missing", at=2)
    refused(tmp_path, base, [sources[1], base, sources[2]], "x.dyn1 is missing", at=1)


def test_the_base_cannot_give_the_q_point_it_stopped_in(tmp_path, folders):
    """As in the stopped benchmark run: the pooled run printed "No convergence" in q-point 2 and still JOB DONE."""
    base, sources = folders
    refused(tmp_path, base, [base, base, sources[2]], "x.dyn2 is missing", at=2)
    write_results(base / "run", 2)                                   # even with files of that q-point lying there
    refused(tmp_path, base, [base, base, sources[2]], '"No convergence has been achieved" at the q-point', at=2)


def test_a_dyn_file_of_another_q_point_under_this_number_is_refused(tmp_path, folders):
    base, sources = folders
    (sources[1] / "run/x.dyn2").write_text(dyn_text(VECTORS[2], 2))
    refused(tmp_path, base, sources, f"x.dyn2 is not for the q-vector {VECTORS[1]} that x.dyn0 lists", at=2)
    (sources[1] / "run/x.dyn2").write_text("Dynamical matrix file\n")
    refused(tmp_path, base, sources, "x.dyn2 is not for the q-vector", at=2)


@pytest.mark.parametrize("stem", STEMS)
def test_a_coupling_file_of_another_q_point_under_this_number_is_refused(tmp_path, folders, stem):
    """The bad join of the aluminium test: q-point 3's coupling files copied under q-point 2's names would change
    lambda and leave every frequency as it was."""
    base, sources = folders
    path = sources[1] / "run/elph_dir" / f"{stem}.2"
    path.write_text(coupling_text(stem, VECTORS[2], 3))
    refused(tmp_path, base, sources, f"{path} is not for the q-vector {VECTORS[1]} that the q-point list gives: it names "
            f"{VECTORS[2]}", at=2)
    path.write_text("nothing that names a q-vector\n")
    refused(tmp_path, base, sources, f"{path} is not for the q-vector {VECTORS[1]} that the q-point list gives: it names None", at=2)
    path.write_text("")
    refused(tmp_path, base, sources, "it names None", at=2)


def test_a_q_point_without_its_coupling_files_or_with_another_set_is_refused(tmp_path, folders):
    base, sources = folders
    elph = sources[2] / "run/elph_dir"
    (elph / "a2Fq2r.52.3").unlink()
    refused(tmp_path, base, sources, f"{elph} holds 2 files for it, not the same 3 as for q-point 1", at=3)
    (elph / "a2Fq2r.52.3").write_text(coupling_text("a2Fq2r.52", VECTORS[2], 3))
    (elph / "a2Fq2r.53.3").write_text(coupling_text("a2Fq2r.53", VECTORS[2], 3))
    refused(tmp_path, base, sources, f"{elph} holds 4 files for it, not the same 3 as for q-point 1", at=3)
    (elph / "a2Fq2r.53.3").unlink()
    (elph / "a2Fq2r.52.3").rename(elph / "a2Fq2r.59.3")                      # three files, but not the same three
    refused(tmp_path, base, sources, f"{elph} holds 3 files for it, not the same 3 as for q-point 1", at=3)
    shutil.rmtree(elph)
    refused(tmp_path, base, sources, f"{elph} has no files for q-point 3", at=3)
    elph.mkdir()
    refused(tmp_path, base, sources, f"{elph} has no files for q-point 3", at=3)


def rewrite(split, k, **how):
    text = how.pop("text", None)
    (split / "run/ph.out").write_text(text if text is not None else ph_out([section(VECTORS[k - 1], PIECES[k - 1], **how)]))


@pytest.mark.parametrize("change, said", [
    ({"converged": 3}, "0 pieces kept and 3 converged at the q-point (0.5, 0.0, 0.0), which is not all 4"),       # killed
    ({"kept": 2, "converged": 1}, "2 pieces kept and 1 converged"), ({"kept": 4, "converged": 1}, "4 pieces kept and 1 converged"),
    ({"converged": 3, "failed": True}, '"No convergence has been achieved" at the q-point (0.5, 0.0, 0.0)'),
    ({"failed": True}, '"No convergence has been achieved"'),                            # whatever else the count says
])
def test_a_q_point_whose_pieces_are_not_all_there_is_refused(tmp_path, folders, change, said):
    base, sources = folders
    rewrite(sources[2], 3, **change)
    refused(tmp_path, base, sources, said, at=3)


def test_a_run_that_stopped_after_its_last_piece_and_before_the_end_is_refused(tmp_path, folders):
    """All pieces converged, but ph.x did not get to JOB DONE: the coupling files may be cut short."""
    base, sources = folders
    (sources[2] / "run/ph.out").write_text(ph_out([section(VECTORS[2], 4)], done=False))
    refused(tmp_path, base, sources, 'does not go on after the q-point (0.5, 0.0, 0.0): no next q-point and no "JOB DONE"', at=3)


@pytest.mark.parametrize("text, said", [
    (ph_out([section(VECTORS[1], 2)]), "starts the q-point (0.5, 0.0, 0.0) 0 times, not once"),            # another q-point's run
    (ph_out([section(VECTORS[2], 4), section(VECTORS[2], 4)]), "starts the q-point (0.5, 0.0, 0.0) 2 times, not once"),
    (ph_out([section(VECTORS[2], 4)]).replace("     There are    4 irreducible representations\n", ""),
     "does not give the number of irreducible representations of the q-point (0.5, 0.0, 0.0) once"),
    (ph_out([section(VECTORS[2], 4)]).replace("     There are    4 irreducible representations\n",
                                              "     There are    4 irreducible representations\n" * 2),
     "does not give the number of irreducible representations of the q-point (0.5, 0.0, 0.0) once"),
    (ph_out([section(VECTORS[2], 4)]).replace("     Representation     4      1 modes -  To be done", "     Representation     4      1 modes -  Not done in this run"),
     "lists 3 representations for the q-point (0.5, 0.0, 0.0), not 4"),
    (ph_out([section(VECTORS[2], 4)]).replace("Program PHONON v.7.6 starts", "A program starts"), "does not say which program wrote it"),
    ("", "starts the q-point (0.5, 0.0, 0.0) 0 times, not once"),
])
def test_a_ph_out_that_does_not_show_the_q_point_finished_is_refused(tmp_path, folders, text, said):
    base, sources = folders
    rewrite(sources[2], 3, text=text)
    refused(tmp_path, base, sources, said, at=3)


def test_a_missing_ph_out_or_dyn_file_is_refused(tmp_path, folders):
    base, sources = folders
    (sources[2] / "run/ph.out").unlink()
    refused(tmp_path, base, sources, f"{sources[2] / 'run/ph.out'} is missing", at=3)
    rewrite(sources[2], 3)
    (sources[2] / "run/x.dyn3").unlink()
    refused(tmp_path, base, sources, f"{sources[2] / 'run/x.dyn3'} is missing", at=3)


def test_the_set_aside_output_of_an_earlier_run_does_not_stand_in_for_ph_out(tmp_path, folders):
    """After a resume ph.out holds the last run only. If that run was killed, the earlier output does not rescue it."""
    base, sources = folders
    rewrite(sources[1], 2, kept=1, converged=0)
    refused(tmp_path, base, sources, "1 pieces kept and 0 converged at the q-point (0.0, 0.0, 0.5), which is not all 2", at=2)


def test_outputs_of_two_versions_of_ph_x_are_not_joined(tmp_path, folders):
    base, sources = folders
    (sources[2] / "run/ph.out").write_text(ph_out([section(VECTORS[2], 4)], version="7.4.1"))
    refused(tmp_path, base, sources, "the ph.out files were written by different programs or versions: "
            "[('PHONON', '7.4.1'), ('PHONON', '7.6')]")


def test_a_q_point_finished_in_the_middle_of_a_longer_run_is_accepted(tmp_path, folders):
    """Not the last q-point of its output: ph.x went on to the next one, so this one's files are complete."""
    base, sources = folders
    (sources[1] / "run/ph.out").write_text(ph_out([section(VECTORS[1], 2), section(VECTORS[2], 4, converged=1)], done=False))
    code, out, err = join("--check", tmp_path / "x-joined", base, *sources)
    assert (code, err) == (0, "") and "| 2 | `x-q2-a` | 7.6 | 4 | 4 | 0 + 2 = 2 |" in out


@pytest.mark.parametrize("dropped, cells", [(("Number of MPI processes", "npool"), "not stated | not stated"),
                                            (("npool",), "4 | not stated"), (("Number of MPI processes",), "not stated | 4")])
def test_a_count_that_ph_out_does_not_state_is_not_made_up(tmp_path, folders, dropped, cells):
    """ph.x prints the pool line only above one pool, and the MPI line only in a build with OpenMP
    (Modules/environment.f90 at tag qe-7.6), so a missing line does not mean 1."""
    base, sources = folders
    text = "\n".join(line for line in ph_out([section(VECTORS[2], 4)]).splitlines()
                     if not any(word in line for word in dropped)) + "\n"
    rewrite(sources[2], 3, text=text)
    code, out, err = join("--check", tmp_path / "x-joined", base, *sources)
    assert (code, err) == (0, "") and f"| 3 | `x-q3-a` | 7.6 | {cells} | 0 + 4 = 4 |" in out
    assert "| 2 | `x-q2-a` | 7.6 | 4 | 4 |" in out


def test_join_json_records_a_count_that_was_not_stated_as_null(tmp_path, folders):
    base, sources = folders
    text = "\n".join(line for line in ph_out([section(VECTORS[2], 4)]).splitlines() if "npool" not in line) + "\n"
    rewrite(sources[2], 3, text=text)
    assert join(tmp_path / "x-joined", base, *sources)[0] == 0
    rows = json.loads((tmp_path / "x-joined/JOIN.json").read_text())["q_points"]
    assert (rows[2]["mpi_processes"], rows[2]["pools"], rows[1]["pools"]) == (4, None, 4)


def test_job_numbers_come_from_the_ph_logs_only(tmp_path, folders):
    base, sources = folders
    for name in ("rtsc-x-q3-a-ph.1999.err", "rtsc-x-q3-a-ph.local.out", "rtsc-x-q3-a-q2r.5000.out", "rtsc-x-q3-a-ph.77.txt"):
        (sources[2] / "logs" / name).write_text("")
    shutil.rmtree(sources[1] / "logs")
    out = join("--check", tmp_path / "x-joined", base, *sources)[1]
    assert "| 1.0d-14 | 1999, 2003 | none |" in out and "| 1.0d-14 | none in logs/ | ph.out.test-a-3h |" in out


# --- a copy that fails ----------------------------------------------------------------------------------------

def spoiled_copy(monkeypatch, wanted, spoil):
    """Every copy the tool makes is the real one, and the copy named `wanted` is then damaged."""
    real_file, real_tree = shutil.copy2, shutil.copytree

    def copy2(source, target, **kwargs):
        made = real_file(source, target, **kwargs)
        if Path(str(target)).name == wanted:
            spoil(Path(str(target)))
        return made

    def copytree(source, target, **kwargs):
        made = real_tree(source, target, **kwargs)
        for path in sorted(Path(str(target)).rglob(wanted)):
            spoil(path)
        return made
    monkeypatch.setattr(J.shutil, "copy2", copy2)
    monkeypatch.setattr(J.shutil, "copytree", copytree)


@pytest.mark.parametrize("wanted, spoil, said", [
    ("x.dyn2", lambda path: path.write_text("cut"), "x.dyn2 is not a faithful copy of"),
    ("a2Fq2r.52.3", lambda path: path.write_bytes(path.read_bytes()[:-1] + b"X"), "a2Fq2r.52.3 is not a faithful copy of"),
    ("scf.out", lambda path: path.write_text(""), "scf.out is not a faithful copy of"),
    ("wfc1.dat", lambda path: path.write_bytes(b"\x01" * 255), "wfc1.dat is not the size of"),
    ("x.wfc1", lambda path: path.write_bytes(b""), "x.wfc1 is not the size of"),
    ("x.a2Fsave", lambda path: path.write_bytes(path.read_bytes()[:-1] + b"X"), "x.a2Fsave is not a faithful copy of"),
    ("data-file-schema.xml", lambda path: path.write_bytes(path.read_bytes()[:-1] + b"X"), "data-file-schema.xml is not a faithful copy of"),
    ("X_ONCV_PBE_sr.upf", lambda path: path.write_bytes(path.read_bytes()[:-1] + b"X"), "X_ONCV_PBE_sr.upf is not a faithful copy of"),
    ("ph.q2.out.test-a-3h", lambda path: path.unlink(), "ph.q2.out.test-a-3h"),
])
def test_a_copy_that_does_not_match_its_source_leaves_no_joined_folder(tmp_path, folders, monkeypatch, capsys, wanted, spoil, said):
    base, sources = folders
    before = snapshot(tmp_path)
    monkeypatch.setenv("HOME", "/nonexistent-home")
    spoiled_copy(monkeypatch, wanted, spoil)
    joined = tmp_path / "x-joined"
    code = J.main([str(joined), str(base)] + [str(source) for source in sources])
    err = capsys.readouterr().err
    partial = tmp_path / f"x-joined.partial-{os.getpid()}"
    assert code == 3 and not joined.exists() and partial.is_dir()
    assert err.startswith("FAILED while copying: ") and said in err
    assert err.splitlines()[-1] == f"{joined} was not made; what was copied is in {partial}"
    assert len(err.splitlines()) == 2
    assert not (partial / "JOIN.json").exists()                                 # the record is written last
    after = snapshot(tmp_path)
    assert {name: digest for name, digest in after.items() if not name.startswith("x-joined")} == before


def test_a_failed_join_can_be_run_again_once_its_partial_folder_is_looked_at(tmp_path, folders, monkeypatch, capsys):
    base, sources = folders
    monkeypatch.setenv("HOME", "/nonexistent-home")
    args = [str(tmp_path / "x-joined"), str(base)] + [str(source) for source in sources]
    with monkeypatch.context() as patch:
        spoiled_copy(patch, "x.dyn3", lambda path: path.write_text("cut"))
        assert J.main(args) == 3
    assert J.main(args) == 3 and "FAILED while copying" in capsys.readouterr().err    # the partial folder is in the way
    shutil.rmtree(tmp_path / f"x-joined.partial-{os.getpid()}")
    assert J.main(args) == 0 and (tmp_path / "x-joined/JOIN.json").is_file()


def test_a_join_that_cannot_start_says_that_nothing_was_copied(tmp_path, folders, monkeypatch, capsys):
    base, sources = folders
    monkeypatch.setenv("HOME", "/nonexistent-home")

    def no_room(*args, **kwargs):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(J.Path, "mkdir", no_room)
    before = snapshot(tmp_path)
    assert J.main([str(tmp_path / "x-joined"), str(base)] + [str(source) for source in sources]) == 3
    err = capsys.readouterr().err
    assert "No space left on device" in err and err.splitlines()[-1] == f"{tmp_path / 'x-joined'} was not made; nothing was copied"
    monkeypatch.undo()
    assert snapshot(tmp_path) == before


# --- the tools and the chain ----------------------------------------------------------------------------------

def test_the_tools_use_no_syntax_newer_than_python_3_8():
    """The Python on Hazel has not been read. This checks grammar only, not which library calls exist."""
    for name in ("join_phonon_q_points.py", "compare_phonon_runs.py", "phonon_chain_report.py"):
        ast.parse((ROOT / "scripts" / name).read_text(encoding="utf-8"), feature_version=(3, 8))
    for name in ("join_phonon_q_points.py", "compare_phonon_runs.py"):
        imported = {node.names[0].name.split(".")[0] for node in ast.walk(ast.parse((ROOT / "scripts" / name).read_text()))
                    if isinstance(node, ast.Import)}
        assert imported <= {"argparse", "hashlib", "json", "os", "re", "shutil", "sys", "time", "traceback", "phonon_chain_report"}


def chain(run_dir, home, **extra):
    env = {"PATH": os.environ["PATH"], "HOME": str(home), "DRY_RUN": "1", "CHAIN_MODE": "full", **extra}
    return subprocess.run([str(CHAIN), str(BENCHMARK), str(run_dir), "compute", "normal", "16"], env=env,
                          capture_output=True, text=True)


def test_the_chain_takes_a_joined_folder_of_the_benchmark_at_q2r(tmp_path):
    """The benchmark's own inputs through the chain, the recipe and the join: six q-points, no ph.x and no results."""
    import test_phonon_candidate as chain_tests

    work, home = tmp_path / "rtsc", tmp_path / "home"
    base = work / "zr6ga2ni-full-nk4"
    assert chain(base, home).returncode == 0
    run = base / "run"
    grid = [int(J.ph_settings(run / "ph.in")[name]) for name in ("nq1", "nq2", "nq3")]
    vectors = [(0.0, 0.0, 0.0), (0.0, 0.0, 0.25), (0.0, 0.0, -0.5), (0.5, 0.0, 0.0), (0.5, 0.0, 0.25), (0.5, 0.0, -0.5)]
    assert grid == [2, 2, 4]
    (run / "tmp/zr6ga2ni.save").mkdir(parents=True)
    (run / "tmp/_ph0").mkdir()
    (run / "tmp/zr6ga2ni.a2Fsave").write_text(chain_tests._a2fsave(5, 7, R.input_mesh(run / "scf_fit.in")))
    (run / "tmp/zr6ga2ni.save/data-file-schema.xml").write_text("<qes:espresso/>\n")
    for name in ("scf.out", "scf_fit.out"):
        (run / name).write_text(chain_tests.qe_output("PWSCF"))
    (run / "zr6ga2ni.dyn0").write_text(dyn0_text(vectors, "   2   2   4"))
    write_results(run, 1, vectors, prefix="zr6ga2ni")
    (run / "ph.out").write_text(ph_out([section(vectors[0], 3), section(vectors[1], 2, converged=1, failed=True)]))
    sources = [base]
    for k in range(2, 7):
        split = make_split(work, base, k, name=f"zr6ga2ni-q{k}-a", prefix="zr6ga2ni")
        resumed = chain(split, home, START_AT="ph")                       # the recipe's job: the chain's ph step
        assert resumed.returncode == 0 and "rtsc-zr6ga2ni-ph" in resumed.stderr, resumed.stderr
        write_results(split / "run", k, vectors, prefix="zr6ga2ni")
        (split / "run/ph.out").write_text(ph_out([section(vectors[k - 1], 2)]))
        sources.append(split)
    joined = work / "zr6ga2ni-joined"
    code, out, err = join(joined, base, *sources, home=home)
    assert (code, err) == (0, ""), err
    assert len([line for line in out.splitlines() if line.startswith("| ")]) == 8
    submitted = chain(joined, home, START_AT="q2r")
    assert submitted.returncode == 0, submitted.stderr
    jobs = [line for line in submitted.stderr.splitlines() if "sbatch" in line]
    assert len(jobs) == 3 and all(f"rtsc-zr6ga2ni-{step}" in job for step, job in zip(("q2r", "matdyn", "report"), jobs))
    assert R.fit_mesh_check(joined / "run", "zr6ga2ni")["matches"] is True
    def joined_files():                           # all but the list of staged inputs, which every submission rewrites
        return {name: digest for name, digest in snapshot(joined).items() if not name.startswith("run/logs")}

    before = joined_files()
    for step in ("scf", "ph"):                    # pw.x or ph.x here would write over what was joined
        refused_there = chain(joined, home, START_AT=step)
        assert refused_there.returncode == 9 and "sbatch" not in refused_there.stderr
        assert "was joined from other runs (JOIN.json)" in refused_there.stderr
        assert "Only q2r, matdyn and report run in a joined folder." in refused_there.stderr
    for step in (None, "scf-fit"):                # a fresh start is refused as into any folder that holds a run
        fresh = chain(joined, home, **({"START_AT": step} if step else {}))
        assert fresh.returncode == 8 and "sbatch" not in fresh.stderr
    for step, count in (("matdyn", 2), ("report", 1)):
        later = chain(joined, home, START_AT=step)
        assert later.returncode == 0 and later.stderr.count("sbatch") == count
    assert joined_files() == before
    for split in sources[1:]:                     # a q-point's own folder is not a joined one: ph still runs there
        assert chain(split, home, START_AT="ph").returncode == 0

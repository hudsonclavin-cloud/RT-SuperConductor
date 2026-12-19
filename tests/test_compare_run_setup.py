"""scripts/hpc/compare_run_setup.py: what differs between two run folders besides their results.

The folders are the three that tests/test_threshold_check.py builds and finishes (the published benchmark's
inputs, made-up outputs); sacct and sinfo are stubs.
"""
import ast
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))

import test_threshold_check as TT  # noqa: E402

SCRIPT = ROOT / "scripts/hpc/compare_run_setup.py"
PREFIX = TT.PREFIX
TAGS = "32 intel,cascadelake,gold6226,avx,avx2,avx512,sse4_1,sse4_2,ib"       # what sinfo printed on 2026-12-15


class Setup:
    def __init__(self, tmp_path):
        self.bench = TT.Bench(tmp_path)
        self.bench.ran()
        self.stub = self.bench.stub
        for key in TT.KEYS:
            (self.folder(key) / "run/tmp" / f"{PREFIX}.save/charge-density.hdf5").write_bytes(b"\x07" * 512)

    def folder(self, key):
        return self.bench.work / TT.T.folder(key)

    def slurm(self, nodes, tags=None):
        """Put sinfo on PATH, and give sacct and sinfo something to print for each run's job and node."""
        (self.stub / "sinfo").write_text('#!/bin/bash\nprev=; node=\nfor a in "$@"; do [ "$prev" = -n ] && node=$a; '
                                         'prev=$a; done\ncat "$STUB/sinfo.$node" 2>/dev/null; exit 0\n')
        (self.stub / "sinfo").chmod(0o755)
        for key, node in nodes.items():
            (self.stub / f"sacct.{TT.JOBS[key]}").write_text(
                f"{TT.JOBS[key]}|COMPLETED|2026-12-15T10:00:00|03:05:00|{node}\n")
            (self.stub / f"sinfo.{node}").write_text(f"{node} {(tags or {}).get(node, TAGS)}\n")

    def tool(self, *arguments):
        env = {"PATH": f"{self.stub}{os.pathsep}{os.environ['PATH']}", "STUB": str(self.stub)}
        done = subprocess.run([sys.executable, str(SCRIPT), *map(str, arguments)], capture_output=True, text=True, env=env)
        return done.returncode, done.stdout, done.stderr


@pytest.fixture
def setup(tmp_path):
    return Setup(tmp_path)


def test_the_tight_pair_differs_in_the_mixing_and_in_nothing_else_that_is_compared(setup):
    td, ta = setup.folder("td"), setup.folder("ta")
    inputs = len(list((td / "run").glob("*.in"))) - 1 + sum(path.is_file() for path in (td / "pp").rglob("*"))
    code, out, err = setup.tool(td, ta)
    assert (code, err) == (0, "")
    assert out.splitlines() == [
        f"first: {td}", f"second: {ta}",
        "ph.in: 2 settings differ",
        "  alpha_mix(1): first not set; second 0.3",
        "  nmix_ph: first not set; second 8",
        f"other inputs: {inputs} files by SHA-256: the same",
        "ground state: 4 files, 3 by SHA-256 and 1 by size: the same",
        "how ph.x ran: DIFFER: alpha_mix",
        "  program: PHONON v.7.6",
        "  MPI processes: 4",
        "  threads per MPI process: 1",
        "  pools: 4",
        "  R & G space division: not printed",
        "  FFT grid: 15 x 15 x 15",
        "  convergence threshold: 1.000E-18",
        "  alpha_mix: first 0.700 on 54 iterations; second 0.300 on 54 iterations",
        "  pieces listed: 0 Done, 18 To be done",
        "when: first started 15Dec2026 at 21: 3: 7; second started 15Dec2026 at 21: 3: 9",    # TT.STARTED: each its own
        "where: not looked up (sinfo not on PATH)",
        "DIFFERENCES: ph.in, how ph.x ran"]
    assert inputs > 4


def test_a_folder_and_its_copy_differ_in_nothing(setup, tmp_path):
    copy = tmp_path / "copy"
    shutil.copytree(setup.folder("r"), copy)
    code, out, _ = setup.tool(setup.folder("r"), copy)
    lines = out.splitlines()
    assert code == 0 and lines[-1] == "DIFFERENCES: none in what was compared"
    assert lines[2] == "ph.in: the same settings" and "how ph.x ran: the same" in lines
    assert "  alpha_mix: 0.700 on 54 iterations" in lines and "  convergence threshold: 1.000E-14" in lines


def test_the_loose_and_the_tight_run_differ_in_the_threshold(setup):
    code, out, _ = setup.tool(setup.folder("r"), setup.folder("td"))
    assert code == 0 and "  tr2_ph: first 1.0d-14; second 1.0d-18" in out
    assert "  convergence threshold: first 1.000E-14; second 1.000E-18" in out
    assert out.splitlines()[-1] == "DIFFERENCES: ph.in, how ph.x ran"


@pytest.mark.parametrize("fault, hash_all, said", [
    ("density", False, f"ground state: 4 files, 3 by SHA-256 and 1 by size: DIFFER: {PREFIX}.save/charge-density.hdf5"),
    ("schema", False, f"DIFFER: {PREFIX}.save/data-file-schema.xml"),
    ("a2fsave", False, f"DIFFER: {PREFIX}.a2Fsave"),
    ("wfc_bytes", False, "ground state: 4 files, 3 by SHA-256 and 1 by size: the same"),      # the limit of a size check
    ("wfc_bytes", True, f"ground state: 4 files, 4 by SHA-256 and 0 by size: DIFFER: {PREFIX}.save/wfc1.dat"),
    ("wfc_size", False, f"DIFFER: {PREFIX}.save/wfc1.dat"),
    ("extra", False, f"ground state: 5 files, 3 by SHA-256 and 2 by size: DIFFER: {PREFIX}.save/wfc2.dat (only in the second)"),
    ("gone", False, f"DIFFER: {PREFIX}.save/charge-density.hdf5 (only in the first)"),
])
def test_a_ground_state_file_that_differs_is_named(setup, fault, hash_all, said):
    save = setup.folder("ta") / "run/tmp" / f"{PREFIX}.save"
    if fault == "density":
        (save / "charge-density.hdf5").write_bytes(b"\x08" * 512)
    elif fault == "schema":
        (save / "data-file-schema.xml").write_text("<qes:espresso>another</qes:espresso>\n")
    elif fault == "a2fsave":
        (save.parent / f"{PREFIX}.a2Fsave").write_text("another fit\n")
    elif fault == "wfc_bytes":
        (save / "wfc1.dat").write_bytes(b"\x02" * (save / "wfc1.dat").stat().st_size)
    elif fault == "wfc_size":
        (save / "wfc1.dat").write_bytes(b"\x01" * 10)
    elif fault == "extra":
        (save / "wfc2.dat").write_bytes(b"\x01" * 256)
    elif fault == "gone":
        (save / "charge-density.hdf5").unlink()
    code, out, _ = setup.tool(*(["--hash-all"] if hash_all else []), setup.folder("td"), setup.folder("ta"))
    assert code == 0 and said in out, out
    assert ("ground state" in out.splitlines()[-1]) == ("the same" not in said)


def test_another_input_or_pseudopotential_is_named(setup):
    ta = setup.folder("ta")
    (ta / "run/scf.in").write_text((ta / "run/scf.in").read_text() + " ! changed\n")
    upf = sorted(path for path in (ta / "pp").rglob("*") if path.is_file())[0]
    upf.write_text(upf.read_text() + "\n")
    code, out, _ = setup.tool(setup.folder("td"), ta)
    assert code == 0 and f"DIFFER: {upf.relative_to(ta)}, run/scf.in" in out
    assert out.splitlines()[-1] == "DIFFERENCES: ph.in, other inputs, how ph.x ran"


def test_how_ph_x_ran_names_another_number_of_processes(setup):
    td = setup.folder("td")
    (td / "run/ph.out").write_text(TT.ph_out("1.0E-18", 0.7, processes=8))
    code, out, _ = setup.tool(td, setup.folder("ta"))
    assert code == 0 and "how ph.x ran: DIFFER: MPI processes, alpha_mix" in out
    assert "  MPI processes: first 8; second 4" in out


@pytest.mark.parametrize("nodes, tags, head, differs", [
    ({"td": "c025n04", "ta": "c025n04"}, None, "where: the same nodes; sinfo prints the same for them", False),
    ({"td": "c025n02", "ta": "c026n02"}, None, "where: different nodes; sinfo prints the same for them", False),
    ({"td": "c025n02", "ta": "c101n01"}, {"c101n01": "64 amd,epyc"},
     "where: different nodes; sinfo prints different things for them", True),
])
def test_where_shows_each_job_and_node_and_counts_only_what_sinfo_prints(setup, nodes, tags, head, differs):
    setup.slurm(nodes, tags)
    code, out, _ = setup.tool(setup.folder("td"), setup.folder("ta"))
    lines = out.splitlines()
    assert code == 0 and head in lines
    assert f"  first: job 3012|COMPLETED|2026-12-15T10:00:00|03:05:00|{nodes['td']}" in lines
    assert f"  first: node {nodes['td']} {TAGS}" in lines
    assert f"  second: node {nodes['ta']} {(tags or {}).get(nodes['ta'], TAGS)}" in lines
    assert lines[-1] == "DIFFERENCES: ph.in, how ph.x ran" + (", where" if differs else "")


def test_where_says_so_when_sacct_prints_nothing_or_a_folder_has_no_job_log(setup):
    setup.slurm({"td": "c025n04"})
    (setup.stub / f"sacct.{TT.JOBS['ta']}").write_text("")
    code, out, _ = setup.tool(setup.folder("td"), setup.folder("ta"))
    assert code == 0 and "where: could not be compared" in out and "  second: sacct printed nothing for the jobs 3016" in out
    for path in (setup.folder("ta") / "logs").glob("*-ph.*"):
        path.unlink()
    code, out, _ = setup.tool(setup.folder("td"), setup.folder("ta"))
    assert code == 0 and "  second: no ph job log under logs/" in out and "where" not in out.splitlines()[-1]


@pytest.mark.parametrize("fault, said", [
    ("twice", "the same folder was given twice"),
    ("no_ph_in", "run/ph.in is not a file"),
    ("no_ph_out", "run/ph.out is not a file"),
    ("not_ph_x", "does not say that ph.x wrote it"),
    ("prefix", "the two folders have different prefixes"),
    ("unreadable", "cannot read the line"),
])
def test_a_folder_that_cannot_be_read_gives_no_comparison(setup, fault, said):
    td, ta = setup.folder("td"), setup.folder("ta")
    if fault == "twice":
        ta = td
    elif fault == "no_ph_in":
        (ta / "run/ph.in").unlink()
    elif fault == "no_ph_out":
        (ta / "run/ph.out").unlink()
    elif fault == "not_ph_x":
        (ta / "run/ph.out").write_text("nothing\n")
    elif fault == "prefix":
        (ta / "run/ph.in").write_text((ta / "run/ph.in").read_text().replace("prefix   = 'zr6ga2ni'", "prefix   = 'other'"))
    elif fault == "unreadable":
        (ta / "run/ph.in").write_text((ta / "run/ph.in").read_text().replace("nq3 = 4", "nq3 = 4 = 4"))
    code, out, err = setup.tool(td, ta)
    assert code == 2 and out == "" and err.startswith("could not compare: ") and said in err, (code, out, err)


def test_it_reads_no_result(setup):
    """The same output with every .dyn file, coupling file and lambda gone, and no frequency in it."""
    before = setup.tool(setup.folder("td"), setup.folder("ta"))
    for key in ("td", "ta"):
        run = setup.folder(key) / "run"
        shutil.rmtree(run / "elph_dir")
        for path in run.glob(f"{PREFIX}.dyn*"):
            path.unlink()
    after = setup.tool(setup.folder("td"), setup.folder("ta"))
    assert after == before and before[0] == 0 and "cm-1" not in before[1] and "lambda" not in before[1]


def test_the_script_uses_no_syntax_newer_than_python_3_8_and_the_standard_library_only():
    tree = ast.parse(SCRIPT.read_text(encoding="utf-8"), feature_version=(3, 8))
    imported = {node.names[0].name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import)}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported <= {"argparse", "re", "shutil", "subprocess", "sys", "traceback", "collections", "pathlib",
                         "join_phonon_q_points", "phonon_convergence_table"}

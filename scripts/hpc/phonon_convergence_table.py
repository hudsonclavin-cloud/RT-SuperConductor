#!/usr/bin/env python3
"""How each piece of one or more ph.x runs reached its stopping test: a table per ph.out, and one line per file.

    python3 scripts/hpc/phonon_convergence_table.py <run>/run/ph.out [<other run>/run/ph.out ...]

For each file it prints what ph.x itself printed, and nothing it worked out about the material: the program and
when it started, the stopping test it was asked for ("convergence threshold"), the FFT grid, and for every piece
(irreducible representation) its number of modes, the iterations it took, the seconds since the piece before it
ended, and the first printed, the last and the lowest |ddv_scf|^2. A note marks a piece whose last value is not its
lowest, one that did not converge, and one that ph.x was still working on when the file ended. The line of
totals gives the pieces, modes, iterations and seconds, the highest last value, and each mixing factor
(alpha_mix) with the number of iterations that printed it.

It prints no frequency, no lambda and no omega_log, and it gives no verdict: its exit status is 0 when every
file was read, 2 when a file is missing or holds no ph.x output, and 3 when this tool itself failed.

What ph.x 7.6 tests (read in its source at the tag qe-7.6, LR_Modules/mix_pot.f90 and
LR_Modules/dfpt_kernels.f90; only that a piece stops at its first printed value below the threshold was
checked against an output, on one piece of the aluminium fixture of tests/test_phonon_convergence_table.py). With D the
difference between the potential response that comes out of an iteration and the one that went in, taken over
the M numbers that are mixed (M = 2 x modes x grid points for a run without PAW, spin polarisation or
spinors), mix_potential computes
dr2 = (|D| / M)^2 and calls the piece converged when dr2 < modes x tr2_ph. The value printed as |ddv_scf|^2 is
dr2 / modes, so a piece passes when its printed value is below tr2_ph. Because |D| is divided by M and not by
the square root of M, the same tr2_ph lets through a root-mean-square mismatch that grows with the square root
of the number of grid points.

"seconds" come from ph.x's "total cpu time" column, which in outputs of this build follows the elapsed time
since ph.x started (docs/hazel-candidates.md, "Pool test and two benchmark runs, 2026-12-10"); the first
piece's seconds therefore include everything ph.x did before it.

Standard library only; it reads ph.out with the parser of scripts/hpc/progress_page.py.
"""
import argparse
import math
import re
import sys
import traceback
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import progress_page as page  # noqa: E402

PROGRAM = re.compile(r"Program\s+(\S+)\s+v\.(\S+)\s+starts on\s+(\S+)\s+at\s+([\d: ]+?)\s*$", re.M)
FFT_GRID = re.compile(r"FFT grid:\s*\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)")
LISTED = re.compile(r"^\s*Representation\s+(\d+)\s+(\d+)\s+modes?\s+-\s+\S")
ALPHA = re.compile(r"alpha_mix\s*=\s*([\d.]+)\s+\|ddv_scf\|\^2")


class CannotRead(Exception):
    """The file is missing or is not a ph.x output. This says nothing about the run."""


def modes_listed(text):
    """[{representation: modes}] for each "Calculation of q" in the file, in the order ph.x wrote them."""
    found = []
    for line in text.splitlines():
        if page.RE_CALC_Q.match(line):
            found.append({})
        listed = LISTED.match(line)
        if listed and found:
            found[-1][int(listed.group(1))] = int(listed.group(2))
    return found


def read(path):
    """What one ph.out says about its own convergence. No frequency is read."""
    if not path.is_file():
        raise CannotRead(f"{path} is not a file")
    text = path.read_text(encoding="utf-8", errors="replace")
    program = PROGRAM.search(text)
    if program is None or program.group(1) != "PHONON":
        raise CannotRead(f"{path} does not say that ph.x wrote it")
    parsed, listed = page.parse_ph_out(text), modes_listed(text)
    grid = FFT_GRID.search(text)
    q_points = []
    for index, q in enumerate(parsed.qpoints):
        pieces = []
        for piece in q.pieces:
            pieces.append({"representation": piece.rep, "modes": listed[index].get(piece.rep),
                           "iterations": len(piece.ddv), "seconds": piece.duration,
                           "first": piece.ddv[0] if piece.ddv else None,
                           "last": piece.ddv[-1] if piece.ddv else None,
                           "lowest": min(piece.ddv) if piece.ddv else None, "status": piece.status})
        q_points.append({"q": q.coords, "representations": q.n_irr, "kept": q.done_before, "pieces": pieces})
    return {"path": path, "version": program.group(2), "started": f"{program.group(3)} at {program.group(4).strip()}",
            "starts": len(PROGRAM.findall(text)), "threshold": parsed.threshold,
            "grid": tuple(int(x) for x in grid.groups()) if grid else None,
            "alpha_mix": Counter(float(x) for x in ALPHA.findall(text)), "q_points": q_points,
            "job_done": parsed.job_done, "no_convergence": parsed.failed}


def pieces_of(run):
    return [piece for q in run["q_points"] for piece in q["pieces"]]


def totals(run):
    """The line of totals as numbers: what a caller may test without reading the table."""
    pieces = pieces_of(run)
    lasts = [piece["last"] for piece in pieces if piece["last"] is not None]
    seconds = [piece["seconds"] for piece in pieces if piece["seconds"] is not None]
    return {"pieces": len(pieces), "converged": sum(piece["status"] == "converged" for piece in pieces),
            "modes": sum(piece["modes"] or 0 for piece in pieces),
            "iterations": sum(piece["iterations"] for piece in pieces), "seconds": sum(seconds),
            "highest_last": max(lasts) if lasts else None}


def sci(value):
    return "-" if value is None else ("not a number" if not math.isfinite(value) else f"{value:.3E}")


def note(piece):
    if piece["status"] == "failed":
        return "NO CONVERGENCE"
    if piece["status"] != "converged":
        return "not finished when the file ended"
    if piece["last"] is not None and piece["lowest"] is not None and piece["last"] > piece["lowest"]:
        return "last is not the lowest"
    return ""


def table(run):
    grid = "not found" if run["grid"] is None else " x ".join(str(n) for n in run["grid"])
    lines = [f"== {run['path']}",
             f"ph.x {run['version']}, started {run['started']}"
             + (f" (the file holds {run['starts']} starts; this is the first)" if run["starts"] != 1 else "")
             + f"; asked for |ddv_scf|^2 below {sci(run['threshold'])}; FFT grid {grid}"]
    for number, q in enumerate(run["q_points"], start=1):
        lines.append(f"q-point {number} of this file, q = " + " ".join(f"{x:.7f}" for x in q["q"])
                     + f": {q['representations']} pieces" + (f", {q['kept']} of them kept from an earlier run"
                                                               if q["kept"] else ""))
        lines.append(" piece  modes  iterations    seconds  first error   last error  lowest error  note")
        for piece in q["pieces"]:
            seconds = "-" if piece["seconds"] is None else f"{piece['seconds']:.1f}"
            lines.append(f" {piece['representation']:5d}  {str(piece['modes'] or '?'):>5}  {piece['iterations']:10d}"
                         f"  {seconds:>9}  {sci(piece['first']):>11}  {sci(piece['last']):>11}"
                         f"  {sci(piece['lowest']):>12}  {note(piece)}".rstrip())
    total = totals(run)
    mixing = (", ".join(f"{alpha:.3f} on {count}" for alpha, count in sorted(run["alpha_mix"].items())) + " iterations"
              if run["alpha_mix"] else "not printed")
    lines.append(f"total: {total['pieces']} pieces worked on, {total['converged']} converged, {total['modes']} modes, "
                 f"{total['iterations']} iterations, {total['seconds']:.1f} s; highest last error "
                 f"{sci(total['highest_last'])}; alpha_mix {mixing}; "
                 + ("JOB DONE" if run["job_done"] else "no JOB DONE"))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="How each piece of one or more ph.x runs reached its stopping test.")
    parser.add_argument("ph_out", type=Path, nargs="+")
    args = parser.parse_args(argv)
    try:
        runs = [read(path) for path in args.ph_out]          # read everything before printing anything
    except (CannotRead, OSError) as problem:
        print(f"could not read: {problem}", file=sys.stderr)
        return 2
    for run in runs:
        print("\n".join(table(run)))
    return 0


def run(argv=None):
    try:
        return main(argv)
    except Exception:      # noqa: BLE001 - a fault of this tool says nothing about the runs
        traceback.print_exc()
        return 3


if __name__ == "__main__":
    sys.exit(run())

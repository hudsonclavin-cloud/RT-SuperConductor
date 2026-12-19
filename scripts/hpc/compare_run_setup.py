#!/usr/bin/env python3
"""What differs between two phonon run folders besides their results: inputs, ground state, how ph.x ran, where.

    python3 scripts/hpc/compare_run_setup.py [--hash-all] <first folder> <second folder>

Each folder is one the chain made (scripts/hpc/submit_phonon_chain.sh): <folder>/run/ph.in, run/ph.out,
run/tmp/<prefix>.save, pp/ and logs/. It prints, under six headings:

    ph.in          the settings of the &inputph namelist that differ
    other inputs   the other run/*.in files and the files of pp/, by SHA-256
    ground state   run/tmp/<prefix>.a2Fsave and the files of run/tmp/<prefix>.save: data-file-schema.xml and
                   charge-density.* by SHA-256, the others (the wavefunctions) by size, or all of them by
                   SHA-256 with --hash-all, which reads every byte of the wavefunction files
    how ph.x ran   the lines of ph.out that name the program and its version, the MPI processes, the threads,
                   the pools and the "R & G space division", the FFT grid, the convergence threshold, each
                   alpha_mix with the number of iterations that printed it, and the pieces listed as "Done" or
                   "To be done"
    when           the time each ph.out says ph.x started; shown, never counted as a difference
    where          for the ph jobs named by the logs (logs/rtsc-<name>-ph.<job>.out or .err), what sacct prints
                   as JobID, State, Start, Elapsed and NodeList, and what sinfo prints as "%N %c %f" for each
                   node; skipped with a note when sacct or sinfo is not on PATH; the line says whether the two
                   lists of nodes are the same, and only a difference in what sinfo printed for the nodes (after
                   the node's name) counts as a difference; the job lines are only shown

The last line begins "DIFFERENCES:" and names the headings under which the two folders differ, or says that
none was found in what was compared. It is no verdict on either run and it reads no frequency, no lambda and no
coupling value. What it does not compare: the other files of run/tmp (among them _ph0 and the wavefunction
files outside <prefix>.save), the environment the jobs ran in, and anything a folder does not hold.

Exit status: 0 the comparison was printed; 2 a folder or one of its files could not be read (the message says
which), or usage; 3 this tool itself failed.

Standard library only; it runs sacct and sinfo, which only read.
"""
import argparse
import re
import shutil
import subprocess
import sys
import traceback
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/hpc"))
import join_phonon_q_points as join  # noqa: E402
import phonon_convergence_table as convergence  # noqa: E402

RAN = (("program", re.compile(r"Program\s+(\S+\s+v\.\S+)\s+starts")),
       ("MPI processes", re.compile(r"Number of MPI processes:\s+(\d+)")),
       ("threads per MPI process", re.compile(r"Threads/MPI process:\s+(\d+)")),
       ("pools", re.compile(r"K-points division:\s+npool\s+=\s+(\d+)")),
       ("R & G space division", re.compile(r"R & G space division:\s+(.+?)\s*$", re.M)))
LISTED = re.compile(r"^\s*Representation\s+\d+\s+\d+\s+modes?\s+-\s+(Done|To be done)\s*$", re.M)
BY_HASH = re.compile(r"^(data-file-schema\.xml|charge-density\..+)$")


class CannotRead(Exception):
    pass


def prefix_of(folder):
    settings = join.ph_settings(folder / "run/ph.in")
    if "prefix" not in settings:
        raise CannotRead(f"{folder / 'run/ph.in'} sets no prefix")
    return settings["prefix"].strip("'\"")


def same_or(names):
    return "the same" if not names else "DIFFER: " + ", ".join(names)


def ph_in(a, b):
    first, second = join.ph_settings(a / "run/ph.in"), join.ph_settings(b / "run/ph.in")
    differing = sorted(key for key in set(first) | set(second) if not join.same_value(first.get(key), second.get(key)))
    lines = [f"  {key}: first {first.get(key, 'not set')}; second {second.get(key, 'not set')}" for key in differing]
    return ["ph.in: " + (f"{len(differing)} settings differ" if differing else "the same settings")] + lines, bool(differing)


def files_differing(pairs, by_hash):
    """Names whose two files are not both there, or differ in SHA-256 (by_hash(name)) or else in size."""
    differing = []
    for name, (first, second) in sorted(pairs.items()):
        if first is None or second is None:
            differing.append(f"{name} (only in the {'second' if first is None else 'first'})")
        elif (join.sha256(first) != join.sha256(second)) if by_hash(name) else \
                (first.stat().st_size != second.stat().st_size):
            differing.append(name)
    return differing


def paired(first_root, second_root, paths_a, paths_b):
    names = {str(path.relative_to(first_root)) for path in paths_a} | {str(path.relative_to(second_root)) for path in paths_b}
    return {name: ((first_root / name) if (first_root / name).is_file() else None,
                   (second_root / name) if (second_root / name).is_file() else None) for name in names
            if (first_root / name).is_file() or (second_root / name).is_file()}


def files_under(folder):
    return sorted(path for path in folder.rglob("*") if path.is_file()) if folder.is_dir() else []


def other_inputs(a, b):
    pairs = paired(a, b, [p for p in (a / "run").glob("*.in") if p.name != "ph.in"] + files_under(a / "pp"),
                   [p for p in (b / "run").glob("*.in") if p.name != "ph.in"] + files_under(b / "pp"))
    differing = files_differing(pairs, lambda name: True)
    return [f"other inputs: {len(pairs)} files by SHA-256: {same_or(differing)}"], bool(differing)


def ground_state(a, b, prefix, hash_all):
    tmp_a, tmp_b = a / "run/tmp", b / "run/tmp"
    pairs = paired(tmp_a, tmp_b, files_under(tmp_a / f"{prefix}.save") + [tmp_a / f"{prefix}.a2Fsave"],
                   files_under(tmp_b / f"{prefix}.save") + [tmp_b / f"{prefix}.a2Fsave"])
    hashed = lambda name: hash_all or name == f"{prefix}.a2Fsave" or bool(BY_HASH.match(Path(name).name))  # noqa: E731
    differing = files_differing(pairs, hashed)
    by_hash = sum(1 for name in pairs if hashed(name))
    return [f"ground state: {len(pairs)} files, {by_hash} by SHA-256 and {len(pairs) - by_hash} by size: "
            f"{same_or(differing)}"], bool(differing)


def how_it_ran(folder):
    path = folder / "run/ph.out"
    if not path.is_file():
        raise CannotRead(f"{path} is not a file")
    text = path.read_text(encoding="utf-8", errors="replace")
    read = convergence.read(path)
    facts = {}
    for name, pattern in RAN:
        found = sorted(set(pattern.findall(text)))
        facts[name] = ", ".join(found) if found else "not printed"
    facts["FFT grid"] = "not printed" if read["grid"] is None else " x ".join(str(n) for n in read["grid"])
    facts["convergence threshold"] = convergence.sci(read["threshold"])
    facts["alpha_mix"] = ", ".join(f"{alpha:.3f} on {count} iterations"
                                   for alpha, count in sorted(read["alpha_mix"].items())) or "none printed"
    listed = Counter(LISTED.findall(text))
    facts["pieces listed"] = f"{listed['Done']} Done, {listed['To be done']} To be done"
    return facts, f"{read['started']}" + (f" ({read['starts']} starts in the file)" if read["starts"] != 1 else "")


def ran(a, b):
    (first, started_a), (second, started_b) = how_it_ran(a), how_it_ran(b)
    differing = [name for name in first if first[name] != second[name]]
    lines = ["how ph.x ran: " + same_or(differing)]
    lines += [f"  {name}: {first[name]}" if first[name] == second[name] else
              f"  {name}: first {first[name]}; second {second[name]}" for name in first]
    return lines + [f"when: first started {started_a}; second started {started_b}"], bool(differing)


def ph_jobs(folder):
    found = {join.PH_JOB_LOG.search(path.name).group(1) for path in (folder / "logs").glob("*")
             if join.PH_JOB_LOG.search(path.name)} if (folder / "logs").is_dir() else set()
    return sorted(found, key=int)


def printed(command):
    done = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    return [line.strip() for line in done.stdout.splitlines() if line.strip()] if done.returncode == 0 else None


def where_of(folder):
    """(lines to show, what to compare) for one folder's ph jobs; the second is None when nothing could be looked up."""
    jobs = ph_jobs(folder)
    if not jobs:
        return ["no ph job log under logs/"], None
    rows = printed(["sacct", "-X", "-n", "-P", "-j", ",".join(jobs), "--format=JobID,State,Start,Elapsed,NodeList"])
    if not rows:
        return [f"sacct {'failed' if rows is None else 'printed nothing'} for the jobs {', '.join(jobs)}"], None
    nodes = sorted({row.split("|")[4] for row in rows if row.count("|") == 4 and row.split("|")[4]})
    features = []
    for node in nodes:
        features += printed(["sinfo", "-N", "-h", "-n", node, "-o", "%N %c %f"]) or [f"{node}: sinfo printed nothing"]
    features = sorted(set(features))
    return [f"job {row}" for row in rows] + [f"node {line}" for line in features], (nodes, features)


def where(a, b):
    missing = [tool for tool in ("sacct", "sinfo") if shutil.which(tool) is None]
    if missing:
        return [f"where: not looked up ({' and '.join(missing)} not on PATH)"], False
    (lines_a, seen_a), (lines_b, seen_b) = where_of(a), where_of(b)
    if seen_a is None or seen_b is None:
        head, differs = "where: could not be compared", False
    else:
        nodes = "the same nodes" if seen_a[0] == seen_b[0] else "different nodes"
        kinds = [line.split(" ", 1)[1] if " " in line else line for line in seen_a[1] + seen_b[1]]
        differs = len(set(kinds)) > 1
        head = f"where: {nodes}; sinfo prints {'different things' if differs else 'the same'} for them"
    return [head] + [f"  first: {line}" for line in lines_a] + [f"  second: {line}" for line in lines_b], differs


def compare(a, b, hash_all):
    for folder in (a, b):
        if not (folder / "run/ph.in").is_file():
            raise CannotRead(f"{folder / 'run/ph.in'} is not a file")
    prefix = prefix_of(a)
    if prefix_of(b) != prefix:
        raise CannotRead(f"the two folders have different prefixes: {prefix} and {prefix_of(b)}")
    lines, differing = [f"first: {a}", f"second: {b}"], []
    for heading, part in (("ph.in", lambda: ph_in(a, b)), ("other inputs", lambda: other_inputs(a, b)),
                          ("ground state", lambda: ground_state(a, b, prefix, hash_all)),
                          ("how ph.x ran", lambda: ran(a, b)), ("where", lambda: where(a, b))):
        found, differs = part()
        lines += found
        if differs:
            differing.append(heading)
    lines.append("DIFFERENCES: " + (", ".join(differing) if differing else "none in what was compared"))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="What differs between two phonon run folders besides their results.")
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    parser.add_argument("--hash-all", action="store_true", help="compare every ground-state file by SHA-256")
    args = parser.parse_args(argv)
    try:
        if args.first.resolve() == args.second.resolve():
            raise CannotRead("the same folder was given twice")
        lines = compare(args.first.resolve(), args.second.resolve(), args.hash_all)
    except (CannotRead, convergence.CannotRead, join.Refused, OSError) as problem:
        print(f"could not compare: {problem}", file=sys.stderr)
        return 2
    print("\n".join(lines))
    return 0


def run(argv=None):
    try:
        return main(argv)
    except Exception:      # noqa: BLE001 - a fault of this tool says nothing about the two runs
        traceback.print_exc()
        return 3


if __name__ == "__main__":
    sys.exit(run())

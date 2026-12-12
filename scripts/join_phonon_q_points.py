#!/usr/bin/env python3
"""Join the q-points of one phonon calculation that ran in separate folders into one run folder for the chain.

    python3 scripts/join_phonon_q_points.py [--check] <join_dir> <base_dir> <q1_dir> <q2_dir> ... <qN_dir>

<base_dir> is a run folder of scripts/hpc/submit_phonon_chain.sh in which both ground-state steps finished and ph.x
started. <qK_dir> is the folder whose ph.x finished q-point K: <base_dir> itself, or a folder made from it by the
recipe in docs/hazel-candidates.md ("Plan to run q-points 3 to 6 side by side") with start_q = last_q = K. Give one
folder per q-point, in the order of <prefix>.dyn0.

It refuses, before it creates anything, unless all of this holds:
- every folder has the same scf.in, scf_fit.in, q2r.in, matdyn.in, <prefix>.dyn0, pseudopotentials,
  tmp/<prefix>.a2Fsave and tmp/<prefix>.save/data-file-schema.xml as <base_dir> (by SHA-256), so the q-points share
  one ground state, one fit mesh and one q grid;
- every ph.in equals <base_dir>'s except in recover, start_q, last_q, alpha_mix(1) and nmix_ph;
- one version of ph.x wrote every ph.out;
- <qK_dir> holds <prefix>.dynK for the K-th q-vector of <prefix>.dyn0, the same set of elph_dir files as every
  other q-point, each naming that q-vector too, and a ph.out in which that q-point finished: its pieces kept from
  an earlier run ("Done") and those that converged in this one add up to its irreducible representations, with no
  "No convergence", and ph.x went on to the next q-point or to "JOB DONE".

--check stops there. Without it the folder is then made at <join_dir>, which must not exist and must not lie
inside the base or a q-point's folder: the base's inputs, ground-state outputs, pseudopotentials and tmp/ (without
ph.x's own scratch, tmp/_ph0), its <prefix>.dyn0, and from each <qK_dir> the dynK file, the elph_dir files of
q-point K, ph.in as ph.qK.in, ph.out as ph.qK.out and every set-aside ph.out.<name> as ph.qK.out.<name>. Every
copy is compared with its source by SHA-256, except the files of tmp/: those are compared by size, which catches a
copy cut short and not one changed in place, and the two of them that the checks above rest on
(<prefix>.a2Fsave and data-file-schema.xml) by SHA-256 as well. On aluminium the chain's later steps gave the
same results from a join without the others.
JOIN.json records which folder each q-point came from and the SHA-256 of each of its files. The folder is built
under a temporary name and renamed at the end, so a <join_dir> that exists is complete.

It prints one row per q-point (the table that stands in for the report's ph.out field) and nothing the
calculation found: no frequency and no lambda. The chain then runs on <join_dir> with START_AT=q2r.

Exit status: 0 made (with --check: ready to be made); 1 refused, and nothing was created; 2 usage; 3 a copy
failed, <join_dir> was not made, and the message names the partial folder or says that nothing was copied.
Standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

ALLOWED_TO_DIFFER = ("recover", "start_q", "last_q", "alpha_mix(1)", "nmix_ph")
SAME_INPUTS = ("scf.in", "scf_fit.in", "q2r.in", "matdyn.in")
SAME_Q = 2e-6                      # ph.out prints q-vectors with seven decimals

Q_IN_DYN = re.compile(r"q\s*=\s*\(\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*\)")
CALCULATION = re.compile(r"^\s*Calculation of q =\s*([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)\s*$", re.M)
IRREPS = re.compile(r"There are\s+(\d+)\s+irreducible representations")
LISTED = re.compile(r"^\s*Representation\s+\d+\s+\d+\s+modes?\s+-\s+(Done|To be done)\s*$", re.M)
PROGRAM = re.compile(r"Program\s+(\S+)\s+v\.(\S+)\s+starts")
MPI_PROCESSES = re.compile(r"Number of MPI processes:\s+(\d+)")
POOLS = re.compile(r"K-points division:\s+npool\s+=\s+(\d+)")
PH_JOB_LOG = re.compile(r"-ph\.(\d+)\.(?:out|err)$")


class Refused(Exception):
    """A check failed. Nothing has been created."""


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def text_of(path):
    if not path.is_file():
        raise Refused(f"{path} is missing")
    return path.read_text(encoding="utf-8", errors="replace")


def inside(path, folder):
    """True if `path` is `folder` or lies in it, with links followed in both (the path itself need not exist)."""
    path, folder = os.path.realpath(str(path)), os.path.realpath(str(folder))
    return path == folder or path.startswith(folder.rstrip(os.sep) + os.sep)


def same_q(a, b):
    return all(abs(x - y) <= SAME_Q for x, y in zip(a, b))


def q_vectors(dyn0):
    """The q-vectors a <prefix>.dyn0 lists: the grid on line 1, their number on line 2, then one per line."""
    lines = text_of(dyn0).splitlines()
    try:
        count = int(lines[1].split()[0])
        vectors = [tuple(float(x.replace("D", "E")) for x in lines[2 + i].split()[:3]) for i in range(count)]
    except (IndexError, ValueError):
        raise Refused(f"the q-points could not be read from {dyn0}")
    if count < 1 or any(len(vector) != 3 for vector in vectors):
        raise Refused(f"the q-points could not be read from {dyn0}")
    return vectors


def prefix_of(run):
    zero = sorted(run.glob("*.dyn0"))
    if len(zero) != 1:
        raise Refused(f"expected one <prefix>.dyn0 in {run}, found {len(zero)}")
    return zero[0].name[:-len(".dyn0")]


def ph_settings(path):
    """The &inputph namelist of a ph.in as {name: value}, one assignment per line as the packages write it."""
    inside, found = False, {}
    for raw in text_of(path).splitlines():
        line = raw.split("!")[0].strip()
        if line.lower().startswith("&inputph"):
            inside = True
            continue
        if inside and line == "/":
            return found
        if not inside or not line:
            continue
        if line.count("=") != 1:
            raise Refused(f"cannot read the line {raw.strip()!r} of {path}")
        name, value = (part.strip() for part in line.split("="))
        name, value = name.lower().replace(" ", ""), value.rstrip(",").strip()
        if name in found:
            raise Refused(f"{path} sets {name} twice")
        found[name] = value
    raise Refused(f"no complete &inputph namelist in {path}")


def same_value(a, b):
    """Two namelist values, compared as numbers where both are numbers (1.0d-14 and 1.0e-14 are the same)."""
    if a is None or b is None:
        return a is b
    try:
        return float(a.lower().replace("d", "e")) == float(b.lower().replace("d", "e"))
    except ValueError:
        return a.lower() == b.lower()


def q_point_state(ph_out, vector):
    """What a ph.out says about the q-point at `vector`: its pieces, and whether ph.x finished it."""
    text = text_of(ph_out)
    starts = [(match.start(), tuple(float(x) for x in match.groups())) for match in CALCULATION.finditer(text)]
    hits = [i for i, (_, found) in enumerate(starts) if same_q(found, vector)]
    if len(hits) != 1:
        raise Refused(f"{ph_out} starts the q-point {vector} {len(hits)} times, not once")
    last = hits[0] + 1 == len(starts)
    section = text[starts[hits[0]][0]:len(text) if last else starts[hits[0] + 1][0]]
    counts, listed = IRREPS.findall(section), LISTED.findall(section)
    if len(counts) != 1:
        raise Refused(f"{ph_out} does not give the number of irreducible representations of the q-point {vector} once")
    total, kept, converged = int(counts[0]), listed.count("Done"), section.count("Convergence has been achieved")
    if len(listed) != total:
        raise Refused(f"{ph_out} lists {len(listed)} representations for the q-point {vector}, not {total}")
    if "No convergence has been achieved" in section:
        raise Refused(f"{ph_out} has \"No convergence has been achieved\" at the q-point {vector}")
    if kept + converged != total:
        raise Refused(f"{ph_out}: {kept} pieces kept and {converged} converged at the q-point {vector}, "
                      f"which is not all {total}")
    if last and "JOB DONE" not in section:
        raise Refused(f"{ph_out} does not go on after the q-point {vector}: no next q-point and no \"JOB DONE\"")
    program, processes, pools = PROGRAM.search(text), MPI_PROCESSES.search(text), POOLS.search(text)
    if program is None:
        raise Refused(f"{ph_out} does not say which program wrote it")
    return {"program": program.group(1), "version": program.group(2),
            "mpi_processes": int(processes.group(1)) if processes else None,      # None: ph.out has no such line
            "pools": int(pools.group(1)) if pools else None,                      # ph.x prints it only above one pool
            "pieces": {"kept": kept, "converged": converged, "of": total}}


def coupling_q(path):
    """The q-vector a coupling file names: on the first line of elph.inp_lambda.K, and as the first "q = ( ... )"
    of an a2Fq2r file, which carries that q-point's dynamical matrix. None if neither can be read."""
    text = text_of(path)
    if path.name.startswith("elph.inp_lambda."):
        try:
            return tuple(float(x) for x in text.splitlines()[0].split()[:3])
        except (IndexError, ValueError):
            return None
    found = Q_IN_DYN.search(text)
    return tuple(float(x) for x in found.groups()) if found else None


def elph_files(run, k, vector):
    """{name without the .K: path} of the coupling files of q-point K, each of which must name its q-vector."""
    folder = run / "elph_dir"
    found = {path.name[:-len(f".{k}")]: path for path in sorted(folder.glob(f"*.{k}"))} if folder.is_dir() else {}
    if not found:
        raise Refused(f"{folder} has no files for q-point {k}")
    for path in found.values():
        named = coupling_q(path)
        if named is None or len(named) != 3 or not same_q(named, vector):
            raise Refused(f"{path} is not for the q-vector {vector} that the q-point list gives: it names {named}")
    return found


def shared_files(folder, prefix):
    """{label: path} of what every folder must share with the base."""
    run = folder / "run"
    shared = {f"run/{name}": run / name for name in SAME_INPUTS}
    shared[f"run/{prefix}.dyn0"] = run / f"{prefix}.dyn0"
    shared[f"run/tmp/{prefix}.a2Fsave"] = run / "tmp" / f"{prefix}.a2Fsave"
    shared[f"run/tmp/{prefix}.save/data-file-schema.xml"] = run / "tmp" / f"{prefix}.save" / "data-file-schema.xml"
    return shared


def check(base, sources):
    """Every check, with nothing written. Returns the plan: what to copy from where, and the rows of the table."""
    for needed in ("pp", "run", "run/tmp"):
        if not (base / needed).is_dir():
            raise Refused(f"{base / needed} is missing: {base} is not a run folder of the chain with a ground state")
    for needed in ("package.json", "CHAIN_MODE.txt", "run/scf.out", "run/scf_fit.out", "run/ph.in"):
        if not (base / needed).is_file():
            raise Refused(f"{base / needed} is missing")
    prefix = prefix_of(base / "run")
    vectors = q_vectors(base / "run" / f"{prefix}.dyn0")
    if len(sources) != len(vectors):
        raise Refused(f"{prefix}.dyn0 lists {len(vectors)} q-points and {len(sources)} folders were given for them")
    pseudopotentials = sorted(path for path in (base / "pp").iterdir() if path.is_file())
    if not pseudopotentials:
        raise Refused(f"{base / 'pp'} holds no pseudopotential")
    base_shared = {label: sha256(path) if path.is_file() else None for label, path in shared_files(base, prefix).items()}
    base_shared.update({f"pp/{path.name}": sha256(path) for path in pseudopotentials})
    missing = [label for label, digest in base_shared.items() if digest is None]
    if missing:
        raise Refused(f"{base} lacks {', '.join(missing)}")
    base_settings = ph_settings(base / "run" / "ph.in")
    rows, stems = [], None
    for k, (source, vector) in enumerate(zip(sources, vectors), start=1):
        run = source / "run"
        try:
            for label in base_shared:
                path = source / label
                if not path.is_file() or sha256(path) != base_shared[label]:
                    raise Refused(f"{path} is missing or differs from {base / label}")
            settings = ph_settings(run / "ph.in")
            differing = sorted(name for name in set(base_settings) | set(settings) if name not in ALLOWED_TO_DIFFER
                               and not same_value(base_settings.get(name), settings.get(name)))
            if differing:
                raise Refused(f"{run / 'ph.in'} differs from {base / 'run' / 'ph.in'} in {', '.join(differing)}; "
                              f"only {', '.join(ALLOWED_TO_DIFFER)} may differ")
            dyn = run / f"{prefix}.dyn{k}"
            found = Q_IN_DYN.search(text_of(dyn))
            if found is None or not same_q(tuple(float(x) for x in found.groups()), vector):
                raise Refused(f"{dyn} is not for the q-vector {vector} that {prefix}.dyn0 lists")
            couplings = elph_files(run, k, vector)
            if stems is None:
                stems = sorted(couplings)
            elif sorted(couplings) != stems:
                raise Refused(f"{run / 'elph_dir'} holds {len(couplings)} files for it, not the same {len(stems)} "
                              "as for q-point 1")
            state = q_point_state(run / "ph.out", vector)
        except Refused as problem:
            raise Refused(f"q-point {k}: {problem}")
        logs = source / "logs"
        jobs = sorted({match.group(1) for match in map(PH_JOB_LOG.search, os.listdir(logs)) if match}, key=int) \
            if logs.is_dir() else []
        set_aside = sorted(path for path in run.glob("ph.out.*") if path.is_file())
        copies = {f"{prefix}.dyn{k}": dyn, f"ph.q{k}.in": run / "ph.in", f"ph.q{k}.out": run / "ph.out"}
        copies.update({f"elph_dir/{path.name}": path for path in couplings.values()})
        copies.update({f"ph.q{k}.out.{path.name[len('ph.out.'):]}": path for path in set_aside})
        rows.append({"q_point": k, "q": list(vector), "from": str(source.resolve()), "folder": source.resolve().name,
                     **state, "settings": {name: settings.get(name, "default") for name in ("tr2_ph",) + ALLOWED_TO_DIFFER},
                     "ph_jobs": jobs, "set_aside": [path.name for path in set_aside], "copies": copies})
    versions = sorted({(row["program"], row["version"]) for row in rows})
    if len(versions) != 1:
        raise Refused(f"the ph.out files were written by different programs or versions: {versions}")
    return {"prefix": prefix, "same_in_every_folder": base_shared, "rows": rows, "coupling_files_per_q_point": len(stems)}


def stated(count):
    """A count read from ph.out, or "not stated" when ph.out has no line for it: no number is made up for the table."""
    return "not stated" if count is None else str(count)


def table(plan):
    lines = ["| q-point | Folder | ph.x | MPI processes | Pools | Pieces kept + converged | `alpha_mix(1)` | `nmix_ph` "
             "| `tr2_ph` | `ph` jobs | Set-aside outputs |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for row in plan["rows"]:
        pieces, settings = row["pieces"], row["settings"]
        lines.append(f"| {row['q_point']} | `{row['folder']}` | {row['version']} | {stated(row['mpi_processes'])} | {stated(row['pools'])} "
                     f"| {pieces['kept']} + {pieces['converged']} = {pieces['of']} | {settings['alpha_mix(1)']} "
                     f"| {settings['nmix_ph']} | {settings['tr2_ph']} | {', '.join(row['ph_jobs']) or 'none in logs/'} "
                     f"| {', '.join(row['set_aside']) or 'none'} |")
    return "\n".join(lines)


def copy_checked(source, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(str(source), str(target))
    digest = sha256(target)
    if digest != sha256(source):
        raise OSError(f"{target} is not a faithful copy of {source}")
    return digest


def build(plan, base, partial):
    """Make the joined folder at `partial`. Raises OSError if a copy fails or does not match its source."""
    prefix, run = plan["prefix"], partial / "run"
    (run / "elph_dir").mkdir(parents=True)
    (partial / "logs").mkdir()
    shutil.copytree(str(base / "pp"), str(partial / "pp"))
    for name in ("package.json", "CHAIN_MODE.txt"):
        copy_checked(base / name, partial / name)
    inputs = sorted(path for path in (base / "run").glob("*.in") if path.is_file())
    for path in inputs + [base / "run" / "scf.out", base / "run" / "scf_fit.out", base / "run" / f"{prefix}.dyn0"]:
        copy_checked(path, run / path.name)
    (run / "tmp").mkdir()
    for path in sorted((base / "run" / "tmp").iterdir()):
        if path.name == "_ph0":                      # ph.x's own scratch: the joined folder runs no ph.x
            continue
        if path.is_dir():
            shutil.copytree(str(path), str(run / "tmp" / path.name))
        else:
            shutil.copy2(str(path), str(run / "tmp" / path.name))
    for source in (base / "run" / "tmp").rglob("*"):           # the ground state is large: sizes, then two hashes below
        relative = source.relative_to(base / "run" / "tmp")
        if relative.parts[0] != "_ph0" and source.is_file() and (run / "tmp" / relative).stat().st_size != source.stat().st_size:
            raise OSError(f"{run / 'tmp' / relative} is not the size of {source}")
    for label, digest in plan["same_in_every_folder"].items():
        if sha256(partial / label) != digest:
            raise OSError(f"{partial / label} is not a faithful copy of {base / label}")
    record = {"made_by": "scripts/join_phonon_q_points.py", "made_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "prefix": prefix, "base": str(base.resolve()), "same_in_every_folder": plan["same_in_every_folder"],
              "q_points": []}
    for row in plan["rows"]:
        files = {name: copy_checked(source, run / name) for name, source in sorted(row["copies"].items())}
        record["q_points"].append({**{name: value for name, value in row.items() if name not in ("copies", "folder")},
                                   "files": files})
    (partial / "JOIN.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(description="Join q-points that ran in separate folders into one run folder.")
    parser.add_argument("--check", action="store_true", help="run every check and print the table; create nothing")
    parser.add_argument("join_dir", type=Path)
    parser.add_argument("base_dir", type=Path)
    parser.add_argument("q_dirs", type=Path, nargs="+", help="one folder per q-point, in the order of <prefix>.dyn0")
    args = parser.parse_args(argv)
    join = Path(os.path.abspath(str(args.join_dir)))
    try:
        home = os.environ.get("HOME")
        if home and os.path.realpath(home) != os.sep and inside(join, home):       # as the chain refuses its run_dir
            raise Refused("join_dir is under $HOME; use the work area")
        if join.exists() or join.is_symlink():
            raise Refused(f"{join} already exists; a joined folder is never written into")
        if not join.parent.is_dir():
            raise Refused(f"{join.parent} is not a folder")
        for folder in [args.base_dir] + args.q_dirs:
            if not folder.is_dir():
                raise Refused(f"{folder} is not a folder")
            if inside(join, folder):       # the copy of the base's tmp/ would otherwise find itself and copy that too
                raise Refused(f"{join} is inside {folder}, one of the folders to join from; give a folder beside them")
        plan = check(args.base_dir, args.q_dirs)
    except Refused as problem:
        print(f"refusing: {problem}", file=sys.stderr)
        return 1
    rows, prefix = plan["rows"], plan["prefix"]
    print(table(plan))
    print(f"{len(rows)} q-points, {plan['coupling_files_per_q_point']} coupling files each; one ground state, fit mesh and "
          f"q grid in every folder; tmp/{prefix}.a2Fsave sha256 {plan['same_in_every_folder'][f'run/tmp/{prefix}.a2Fsave']}")
    if args.check:
        print(f"ready: nothing was created. Without --check this makes {join}")
        return 0
    partial = join.parent / f"{join.name}.partial-{os.getpid()}"
    try:
        build(plan, args.base_dir, partial)
        os.rename(str(partial), str(join))
    except OSError as problem:
        left = f"what was copied is in {partial}" if partial.exists() else "nothing was copied"
        print(f"FAILED while copying: {problem}\n{join} was not made; {left}", file=sys.stderr)
        return 3
    dyn = len(list((join / "run").glob(f"{prefix}.dyn*")))
    print(f"made {join}: {dyn} {prefix}.dyn files, {len(list((join / 'run' / 'elph_dir').iterdir()))} coupling files, "
          f"JOIN.json. Next: the chain on it with START_AT=q2r")
    return 0


if __name__ == "__main__":
    sys.exit(main())

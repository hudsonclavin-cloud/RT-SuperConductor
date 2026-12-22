#!/usr/bin/env python3
"""Rerun q-points 3 and 6 of the Zr6Ga2Ni benchmark under the default mixing, compare them, then apply rule 1.

    python3 scripts/hpc/mixing_check.py prepare <rtsc_dir>
    python3 scripts/hpc/mixing_check.py submit --dry-run <rtsc_dir>
    python3 scripts/hpc/mixing_check.py submit <rtsc_dir>
    python3 scripts/hpc/mixing_check.py check <rtsc_dir>

<rtsc_dir> holds the benchmark's run folders (on Hazel, $WORK/rtsc). The rules it applies were written in
docs/hazel-candidates.md ("Mixing reruns of q-points 3 and 6, and rule 1 on both joins, 2026-12-14") before
either rerun was submitted.

prepare makes zr6ga2ni-q3-d and zr6ga2ni-q6-d from zr6ga2ni-full-nk4 by the folder recipe of that file ("The
folder recipe"), with recover = .false. and start_q = last_q = N, and without the recipe's alpha_mix(1) and
nmix_ph lines, so that ph.x runs under its default mixing as Gamma did in zr6ga2ni-full-nk4. Before it creates
anything it refuses unless the base's ph.in holds the line "recover  = .true." once, and the ph.in of
zr6ga2ni-qN-a is exactly the base's with the recipe's edit, so that the rerun differs from that run in the two
mixing lines only. Each folder is built under the name <folder>.partial and renamed when its copies have been
checked: inputs, pseudopotentials, tmp/<prefix>.a2Fsave and tmp/<prefix>.save/data-file-schema.xml by SHA-256,
the other files of tmp/ by size. A folder that exists is left alone.

submit runs scripts/hpc/submit_phonon_chain.sh on each folder with CHAIN_MODE=full START_AT=ph NK=4,
LAUNCHER="mpirun -np 16" and the time limit below, as the q-points of 2026-12-12 were run, writes what the chain
prints to stdout to <folder>.ids as soon as it names a ph job, and gives scancel the q2r, matdyn and report jobs
that the chain queues behind ph, because they would act on one q-point. --dry-run passes DRY_RUN=1 to the chain
and submits and cancels nothing and writes no .ids file; the chain's staging still writes
run/logs/staging-manifest.txt in each folder. A folder whose .ids exists is left alone, so a second submit sends nothing twice.
Before it submits anything it refuses a folder that has no ph.in, already holds a phonon run, is not the base
with the edit above, or lacks the base's inputs, pseudopotentials, package files, tmp/<prefix>.a2Fsave and
tmp/<prefix>.save/data-file-schema.xml byte for byte.

check reads each rerun's ph job with sacct. A job that is queued or running is waited for. A job that ended in
any state but COMPLETED gives no evidence, as does one whose folder fails any of these checks: the base's
inputs, pseudopotentials, package files, <prefix>.dyn0, tmp/<prefix>.a2Fsave and
tmp/<prefix>.save/data-file-schema.xml byte for byte (the other ground-state files are not compared); ph.in the base's with
only recover, start_q and last_q changed; the .dyn file for the right q-vector; that q-point's coupling files,
each naming its q-vector; and, by join_phonon_q_points.q_point_state, a ph.out that names its program, starts
the q-point once, gives its number of pieces once and lists that many, has each piece kept or converged, has no
"No convergence" and has "JOB DONE" when the q-point is the last in it. Two of the join tool's checks are not made: one ph.x version for both runs,
and the same set of coupling files as the -a folder. The rerun's zr6ga2ni.dynN is then compared with zr6ga2ni-qN-a's by
scripts/compare_phonon_runs.py's own reader: all modes, within 0.1 cm-1. Only when both reruns agree does it go
on: it checks that zr6ga2ni-joined and zr6ga2ni-joined-g hold zr6ga2ni-qN-a's .dynN and coupling files for both
q-points, then reads each join's run/report.json, recomputes the report with scripts/phonon_chain_report.py and
refuses to judge if the two differ. It then applies rule 1 to each: a full run, no imaginary mode, the coupling
computed on the fit mesh, and lambda at 0.020 Ry from 0.56 to 0.84. The owner's rule of 2026-12-14 is that both
must pass. Before that point it prints no lambda; after it, it prints each join's lambda, omega_log and lowest
mode, and the relative difference of the two lambdas.

The last line of check's output begins "RESULT:". Read the verdict from that line together with the exit
status, never from the status alone:
    0 both joins pass rule 1;  1 a join fails rule 1;  2 cannot judge (the message says why), or usage;
    3 not yet: a rerun is queued or running;  4 a rerun is OUTSIDE 0.1 cm-1: no lambda read;
    5 a rerun gave no evidence: no lambda read;  6 this tool failed.
prepare and submit: 0 done;  1 refused, and nothing was created or submitted;  2 usage;
    3 a copy failed (the .partial folder is named) or the chain or scancel failed (the message says which jobs
    were submitted);  6 this tool failed.

Standard library only. It runs on the login node: copying and sbatch only, no calculation.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import compare_phonon_runs as compare  # noqa: E402
import join_phonon_q_points as join  # noqa: E402
import phonon_chain_report as report  # noqa: E402

PREFIX = "zr6ga2ni"
PACKAGE = ROOT / "data/benchmarks/candidates" / PREFIX
CHAIN = ROOT / "scripts/hpc/submit_phonon_chain.sh"
Q_POINTS = (3, 6)
LIMITS = {3: "06:00:00", 6: "13:00:00"}      # about twice what each took under alpha_mix(1) = 0.3, nmix_ph = 8
RECOVER = "recover  = .true."
EDIT = "recover  = .false.\n    start_q  = {n}\n    last_q   = {n}"
MIXING = "\n    alpha_mix(1) = 0.3\n    nmix_ph  = 8"      # what the recipe of 2026-12-11 added after EDIT
RULE1_LAMBDA = (0.56, 0.84)                                 # Bercx et al.'s 0.70, plus or minus 20 %, inclusive
WAITING = {"PENDING", "RUNNING", "REQUEUED", "REQUEUE_HOLD", "REQUEUE_FED", "CONFIGURING", "COMPLETING",
           "SUSPENDED", "RESIZING", "SIGNALING", "STAGE_OUT"}
JOINS = ("joined", "joined-g")


class Refused(Exception):
    pass


class Failed(Exception):
    pass


def name(kind, n=None):
    return {"base": f"{PREFIX}-full-nk4", "a": f"{PREFIX}-q{n}-a", "d": f"{PREFIX}-q{n}-d"}[kind]


def rerun_ph_in(rtsc, n):
    """The rerun's ph.in: the base's with the recipe's edit and without its two mixing lines. Checked, not written."""
    base_ph, a_ph = rtsc / name("base") / "run/ph.in", rtsc / name("a", n) / "run/ph.in"
    base_text = join.text_of(base_ph)
    if base_text.count(RECOVER) != 1:
        raise join.Refused(f"{base_ph} holds the line {RECOVER!r} {base_text.count(RECOVER)} times, not once")
    if join.text_of(a_ph) != base_text.replace(RECOVER, EDIT.format(n=n) + MIXING):
        raise join.Refused(f"{a_ph} is not {base_ph} with the recipe's edit for q-point {n}, so a rerun made from "
                           "the base would differ from it in more than the mixing")
    return base_text.replace(RECOVER, EDIT.format(n=n))


def check_settings(base, folder, n):
    """The folder's ph.in sets what the base's does, except recover, start_q and last_q, and leaves the mixing alone."""
    path = folder / "run/ph.in"
    have, want = join.ph_settings(path), dict(join.ph_settings(base / "run/ph.in"))
    want.update({"recover": ".false.", "start_q": str(n), "last_q": str(n)})
    for mixing in ("alpha_mix(1)", "nmix_ph"):
        if mixing in have or mixing in want:
            raise join.Refused(f"{path if mixing in have else base / 'run/ph.in'} sets {mixing}: "
                               "the rerun is for the default mixing")
    differing = sorted(key for key in set(have) | set(want) if not join.same_value(have.get(key), want.get(key)))
    if differing:
        raise join.Refused(f"{path} differs from what the rerun needs in {', '.join(differing)}")


def files_under(folder):
    return sorted(path for path in folder.rglob("*") if path.is_file())


def check_same_ground(base, folder, with_dyn0):
    """The folder holds the base's inputs, pseudopotentials, package files, a2Fsave and data-file-schema.xml,
    byte for byte.
    <prefix>.dyn0 only once ph.x has written it (with_dyn0)."""
    shared = dict(join.shared_files(base, PREFIX))
    if not with_dyn0:
        del shared[f"run/{PREFIX}.dyn0"]
    shared.update({name: base / name for name in ("package.json", "CHAIN_MODE.txt")})
    shared.update({str(path.relative_to(base)): path for path in files_under(base / "pp")})
    for label, path in sorted(shared.items()):
        if not (folder / label).is_file() or join.sha256(folder / label) != join.sha256(path):
            raise join.Refused(f"{folder / label} is missing or differs from {path}")


def build(base, partial, text, n):
    try:
        (partial / "run/tmp").mkdir(parents=True)
        (partial / "logs").mkdir()
        shutil.copytree(base / "pp", partial / "pp")
        for item in ("package.json", "CHAIN_MODE.txt"):
            shutil.copy2(base / item, partial / item)
        for path in sorted((base / "run").glob("*.in")):
            shutil.copy2(path, partial / "run" / path.name)
        for path in sorted((base / "run/tmp").iterdir()):
            if path.name != "_ph0":
                (shutil.copytree if path.is_dir() else shutil.copy2)(path, partial / "run/tmp" / path.name)
        (partial / "run/ph.in").write_text(text, encoding="utf-8")
    except OSError as error:
        raise Failed(f"q{n}: copying into {partial} failed ({error}); it is left as it is, for you to remove")
    by_hash = [base / "package.json", base / "CHAIN_MODE.txt"] + files_under(base / "pp") \
        + [path for path in sorted((base / "run").glob("*.in")) if path.name != "ph.in"] \
        + [base / "run/tmp" / f"{PREFIX}.a2Fsave", base / "run/tmp" / f"{PREFIX}.save/data-file-schema.xml"]
    for source in files_under(base / "run/tmp"):
        relative = source.relative_to(base)
        if relative.parts[2] == "_ph0":
            continue
        copy = partial / relative
        if not copy.is_file() or copy.stat().st_size != source.stat().st_size:
            raise Failed(f"q{n}: {copy} is missing or not the size of {source}; {partial} is left as it is")
    for source in by_hash:
        copy = partial / source.relative_to(base)
        if not copy.is_file() or join.sha256(copy) != join.sha256(source):
            raise Failed(f"q{n}: {copy} is missing or differs from {source}; {partial} is left as it is")
    try:
        check_settings(base, partial, n)
    except join.Refused as problem:
        raise Failed(f"q{n}: {problem}; {partial} is left as it is")


def prepare(rtsc):
    base = rtsc / name("base")
    for needed in ("pp", "run/tmp"):
        if not (base / needed).is_dir():
            raise join.Refused(f"{base / needed} is missing")
    for needed in ("package.json", "CHAIN_MODE.txt", f"run/tmp/{PREFIX}.a2Fsave",
                   f"run/tmp/{PREFIX}.save/data-file-schema.xml"):
        if not (base / needed).is_file():
            raise join.Refused(f"{base / needed} is missing")
    if join.text_of(base / "CHAIN_MODE.txt").splitlines()[:1] != ["mode=full"]:
        raise join.Refused(f"{base / 'CHAIN_MODE.txt'} does not say mode=full")
    plans = []
    for n in Q_POINTS:
        target = rtsc / name("d", n)
        partial = target.with_name(target.name + ".partial")
        if os.path.lexists(target):
            print(f"q{n}: {target} already exists, left alone")
            continue
        if os.path.lexists(partial):
            raise join.Refused(f"{partial} is left from an attempt that did not finish; look at it, remove it, "
                               "and run prepare again")
        plans.append((n, target, partial, rerun_ph_in(rtsc, n)))
    for n, target, partial, text in plans:
        build(base, partial, text, n)
        partial.rename(target)
        print(f"q{n}: made {target}")


def jobs_in(text):
    """{step: job} from the lines "<step> <job>" that the chain prints to stdout."""
    return dict(line.split() for line in text.splitlines() if len(line.split()) == 2)


def submit(rtsc, dry_run):
    base = rtsc / name("base")
    folders = []
    for n in Q_POINTS:
        target, ids = rtsc / name("d", n), rtsc / f"{name('d', n)}.ids"
        if os.path.lexists(ids):
            print(f"q{n}: {ids} exists, so its rerun was submitted already; left alone")
            continue
        if not (target / "run/ph.in").is_file():
            raise join.Refused(f"{target / 'run/ph.in'} is missing: run prepare first")
        rerun_ph_in(rtsc, n)
        check_settings(base, target, n)
        check_same_ground(base, target, with_dyn0=False)
        if (target / "run/tmp/_ph0").exists() or (target / "run/ph.out").exists():
            raise join.Refused(f"{target} already holds a phonon run (run/tmp/_ph0 or run/ph.out) but no {ids.name}")
        folders.append((n, target, ids))
    submitted = []
    for n, target, ids in folders:
        env = {key: value for key, value in os.environ.items() if key not in ("DRY_RUN", "LOCAL", "PH_TIME")}
        env.update(CHAIN_MODE="full", START_AT="ph", NK="4", PH_TIME=LIMITS[n], LAUNCHER="mpirun -np 16")
        if dry_run:
            env["DRY_RUN"] = "1"
        print(f"== q{n}: {target}, time limit {LIMITS[n]}", flush=True)
        done = subprocess.run([str(CHAIN), str(PACKAGE), str(target), "compute", "normal", "16"], env=env,
                              stdout=subprocess.PIPE, text=True)
        print(done.stdout, end="", flush=True)
        if dry_run:
            if done.returncode != 0:
                raise Failed(f"q{n}: the chain's dry run ended with status {done.returncode}")
            continue
        jobs = jobs_in(done.stdout)
        if jobs.get("ph", "").isdigit():          # kept even if the chain failed later, so ph is not sent twice
            ids.write_text(done.stdout, encoding="utf-8")
            submitted.append(f"q{n} ph job {jobs['ph']}")
        behind = [jobs[step] for step in ("q2r", "matdyn", "report") if jobs.get(step, "").isdigit()]
        if behind:                                # they would run q2r.x and matdyn.x on one q-point
            cancelled = subprocess.run(["scancel"] + behind)
            if cancelled.returncode != 0:
                raise Failed(f"q{n}: scancel {' '.join(behind)} ended with status {cancelled.returncode}; "
                             f"submitted: {', '.join(submitted)}. Look at squeue before doing anything else")
            print(f"q{n}: cancelled the jobs queued behind ph: {' '.join(behind)}", flush=True)
        if done.returncode != 0 or not jobs.get("ph", "").isdigit():
            raise Failed(f"q{n}: the chain ended with status {done.returncode}"
                         + ("" if jobs.get("ph", "").isdigit() else " and printed no ph job number")
                         + f"; submitted: {', '.join(submitted) or 'no ph job that this tool saw'}. "
                         "Look at squeue before doing anything else")
        print(f"q{n}: ph job {jobs['ph']} submitted, its job numbers kept in {ids}", flush=True)


def job_state(job):
    done = subprocess.run(["sacct", "-X", "-n", "-P", "-j", job, "--format=State,Elapsed"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    if done.returncode != 0 or len(lines) != 1:
        raise Refused(f"sacct gave no single state for job {job} (status {done.returncode}); try again in a minute")
    state, _, elapsed = lines[0].partition("|")
    return state.split()[0] if state.split() else "", elapsed.strip()


def rerun(rtsc, n):
    """{'outcome': waiting, no evidence, agree or OUTSIDE, ...} for q-point n's rerun."""
    base, a, d = rtsc / name("base"), rtsc / name("a", n), rtsc / name("d", n)
    ids = rtsc / f"{name('d', n)}.ids"
    if not ids.is_file():
        raise Refused(f"{ids} is missing: q-point {n}'s rerun has not been submitted by this tool")
    job = jobs_in(ids.read_text(encoding="utf-8")).get("ph", "")
    if not job.isdigit():
        raise Refused(f"{ids} gives no ph job number")
    rerun_ph_in(rtsc, n)                          # zr6ga2ni-qN-a is still the base with the recipe's edit
    state, elapsed = job_state(job)
    row = {"n": n, "job": job, "state": state, "elapsed": elapsed}
    if state in WAITING:
        return dict(row, outcome="waiting")
    if state != "COMPLETED":
        return dict(row, outcome="no evidence", why=f"the job ended {state or 'in no state sacct names'}")
    try:
        vector = join.q_vectors(base / "run" / f"{PREFIX}.dyn0")[n - 1]
        check_same_ground(base, d, with_dyn0=True)
        check_settings(base, d, n)
        dyn = d / "run" / f"{PREFIX}.dyn{n}"
        found = join.Q_IN_DYN.search(join.text_of(dyn))
        if found is None or not join.same_q(tuple(float(x) for x in found.groups()), vector):
            raise join.Refused(f"{dyn} is not for the q-vector {vector}")
        join.elph_files(d / "run", n, vector)
        pieces = join.q_point_state(d / "run/ph.out", vector)["pieces"]
    except join.Refused as problem:
        return dict(row, outcome="no evidence", why=str(problem))
    try:
        result = compare.compare_q_point(a / "run" / f"{PREFIX}.dyn{n}", dyn)
    except compare.CannotCompare as problem:
        raise Refused(str(problem))
    if result["identical_files"]:
        raise Refused(f"{dyn} is byte for byte {name('a', n)}'s: it is not the output of a separate run")
    agree = compare.verdict(result["worst_cm1"], compare.FREQUENCY_LIMIT_CM1) == "within"
    return dict(row, outcome="agree" if agree else "OUTSIDE", pieces=pieces, modes=result["modes"],
                worst=result["worst_cm1"])


def describe(row):
    head = f"q-point {row['n']}: job {row['job']} {row['state'] or '(no state)'}"
    if row["elapsed"]:
        head += f" after {row['elapsed']}"
    if row["outcome"] == "waiting":
        return head + ": waiting"
    if row["outcome"] == "no evidence":
        return head + f": no evidence: {row['why']}"
    pieces = row["pieces"]
    return (head + f"; pieces {pieces['kept']} + {pieces['converged']} = {pieces['of']}; {row['modes']} modes; worst "
            f"difference from {name('a', row['n'])} {row['worst']:.4f} cm-1 (limit {compare.FREQUENCY_LIMIT_CM1}): "
            f"{'within' if row['outcome'] == 'agree' else 'OUTSIDE'}")


def rule1(run):
    """(passes, headline, lines) for one join; the saved report.json must agree with a fresh one."""
    saved = json.loads(join.text_of(run / "report.json"))
    fresh = report.report(run)
    for key in ("mode", "imaginary_mode", "lowest_frequency_cm1", "headline"):
        if saved.get(key) != fresh.get(key):
            raise Refused(f"{run / 'report.json'} differs from a fresh report of {run} in {key}")
    if (saved.get("coupling_fit_mesh") or {}).get("matches") != fresh["coupling_fit_mesh"]["matches"]:
        raise Refused(f"{run / 'report.json'} differs from a fresh report of {run} in coupling_fit_mesh")
    head, reasons = fresh.get("headline"), []
    if fresh["mode"] != "full":
        reasons.append(f"its mode is {fresh['mode']}, not full")
    if fresh["imaginary_mode"] is not False:
        reasons.append("it has an imaginary mode" if fresh["imaginary_mode"] else "its frequencies could not be read")
    if fresh["coupling_fit_mesh"]["matches"] is not True:
        reasons.append("its coupling is not shown to be on the fit mesh")
    if head is None:
        reasons.append("it has no lambda table")
    elif abs(head["broadening_ry"] - report.HEADLINE_BROADENING_RY) > 1e-9:
        reasons.append(f"its headline broadening is {head['broadening_ry']} Ry, not 0.020")
    elif not RULE1_LAMBDA[0] <= head["lambda"] <= RULE1_LAMBDA[1]:
        reasons.append(f"lambda is outside {RULE1_LAMBDA[0]} to {RULE1_LAMBDA[1]}")
    return not reasons, head, fresh, reasons


def check(rtsc):
    rows = [rerun(rtsc, n) for n in Q_POINTS]
    for row in rows:
        print(describe(row))
    outside = [row["n"] for row in rows if row["outcome"] == "OUTSIDE"]
    waiting = [row["n"] for row in rows if row["outcome"] == "waiting"]
    empty = [row["n"] for row in rows if row["outcome"] == "no evidence"]
    listed = lambda numbers: " and ".join(f"q-point {n}" for n in numbers)  # noqa: E731
    if outside:
        print(f"RESULT: OUTSIDE: {listed(outside)} moved by more than {compare.FREQUENCY_LIMIT_CM1} cm-1 under the "
              "default mixing; no lambda read. The owner decides what follows")
        return 4
    if waiting:
        print(f"RESULT: not yet: {listed(waiting)} still queued or running")
        return 3
    if empty:
        print(f"RESULT: no evidence from {listed(empty)}; no lambda read. The owner decides what follows")
        return 5
    for join_name in JOINS:                       # the files compared are the ones each join holds
        run = rtsc / f"{PREFIX}-{join_name}" / "run"
        for n in Q_POINTS:
            source = rtsc / name("a", n) / "run"
            pairs = [(source / f"{PREFIX}.dyn{n}", run / f"{PREFIX}.dyn{n}")]
            pairs += [(path, run / "elph_dir" / path.name) for path in sorted((source / "elph_dir").glob(f"*.{n}"))]
            for theirs, held in pairs:
                if not held.is_file() or join.sha256(held) != join.sha256(theirs):
                    raise Refused(f"{held} is missing or is not {theirs}: the join did not take q-point {n} from "
                                  f"{name('a', n)}, so the reruns say nothing about it")
    print("Both reruns agree. Rule 1 on both joins (the owner's rule of 2026-12-14: both must pass):")
    results = {}
    for join_name in JOINS:
        run = rtsc / f"{PREFIX}-{join_name}" / "run"
        passes, head, fresh, reasons = rule1(run)
        results[join_name] = (passes, head)
        figures = "no lambda table" if head is None else (
            f"lambda {head['lambda']:.4f} at {head['broadening_ry']:.3f} Ry, omega_log {head['omega_log_k']:.1f} K")
        lowest = fresh["lowest_frequency_cm1"]
        lowest = "not read" if lowest is None else f"{lowest:.1f} cm-1"
        print(f"{PREFIX}-{join_name}: {figures}, lowest mode {lowest}: "
              + ("passes" if passes else "fails: " + "; ".join(reasons)))
    heads = [head for _, head in results.values()]
    if all(head is not None for head in heads):
        print(f"relative difference of the two lambdas: {compare.relative_difference(heads[0]['lambda'], heads[1]['lambda']):.2%}")
    if all(passes for passes, _ in results.values()):
        print("RESULT: PASSES: both joins pass rule 1, under the deviation recorded on 2026-12-14")
        return 0
    print("RESULT: FAILS: " + " and ".join(f"{PREFIX}-{j}" for j, (passes, _) in results.items() if not passes)
          + " fails rule 1")
    return 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=("prepare", "submit", "check"))
    parser.add_argument("rtsc_dir", type=Path, help="the folder that holds the benchmark's run folders")
    parser.add_argument("--dry-run", action="store_true", help="submit only: DRY_RUN=1 for the chain")
    args = parser.parse_args(argv)
    if args.dry_run and args.step != "submit":
        parser.error("--dry-run goes with submit only")
    rtsc = args.rtsc_dir.resolve()
    if not rtsc.is_dir():
        parser.error(f"{args.rtsc_dir} is not a folder")
    try:
        if args.step == "prepare":
            prepare(rtsc)
        elif args.step == "submit":
            submit(rtsc, args.dry_run)
        else:
            return check(rtsc)
    except (join.Refused, Refused) as problem:
        if args.step == "check":
            print(f"RESULT: cannot judge: {problem}")
            return 2
        print(f"refusing: {problem}", file=sys.stderr)
        return 1
    except Failed as problem:
        print(f"FAILED: {problem}", file=sys.stderr)
        return 3
    except Exception:  # noqa: BLE001 - any other fault is the tool's, and must not read as a verdict
        traceback.print_exc()
        if args.step == "check":
            print("RESULT: this tool failed (traceback above); no verdict")
        return 6
    return 0


if __name__ == "__main__":
    sys.exit(main())

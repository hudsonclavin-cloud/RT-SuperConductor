#!/usr/bin/env python3
"""One run of Γ (q-point 1) of the Zr6Ga2Ni benchmark alone, at the looser stopping test, against zr6ga2ni-q1-td.

    python3 scripts/hpc/gamma_loose_check.py prepare <rtsc_dir>
    python3 scripts/hpc/gamma_loose_check.py submit --dry-run <rtsc_dir>
    python3 scripts/hpc/gamma_loose_check.py submit <rtsc_dir>
    python3 scripts/hpc/gamma_loose_check.py check [--modes] <rtsc_dir>

<rtsc_dir> holds the benchmark's run folders (on Hazel, $WORK/rtsc). The rules it applies were written in
docs/hazel-candidates.md ("Γ alone at the looser stopping test, 2026-12-19") before the run was submitted. At Γ,
zr6ga2ni-q1-td (ph.x's default mixing, Γ alone, tr2_ph = 1.0d-18, on a cascadelake node) moved by up to 1.7065
cm-1 from zr6ga2ni-full-nk4 (the default mixing, Γ computed first in a run over all six q-points, tr2_ph =
1.0d-14, on another cascadelake node), as gamma_threshold_check.py printed on 2026-12-19. The run is:

    zr6ga2ni-q1-ld   the base's ph.in with the recipe's edit for q-point 1, tr2_ph = 1.0d-14: default mixing

so its ph.in differs from zr6ga2ni-q1-td's in the tr2_ph line alone, and from zr6ga2ni-full-nk4's in the recipe's
edit alone (recover = .false., start_q = 1, last_q = 1).

This script runs scripts/hpc/threshold_check.py's own code, which it does not change. It loads that file as a
module of its own (threshold_check_for_gamma_loose, so that no other import of the file is touched) and sets four
of its names: N to 1, RUNS to the one run above, EARLIER_WORST to 3.0913, and wanted_ph_in to this script's
function of that name. Its submit is then used as it stands: what it checks before anything is sent, what it
withholds from the chain and passes on, the chain's dry run and the comparison of the ph job's options with the
ones the run is to have (--constraint=cascadelake and a time limit of 08:00:00 among them), the .submitting and
.ids files, and its exit statuses are that script's, described in its docstring. So is its reading of a
finished run (run_state). tests/test_threshold_check.py pins the SHA-256 of threshold_check.py, and
tests/test_gamma_loose_check.py checks that this script runs that file.

wanted_ph_in refuses unless the base's ph.in holds "recover  = .true." once and "tr2_ph   = 1.0d-14" once,
zr6ga2ni-q1-a's ph.in is exactly the base's with the recipe's edit for q-point 1 (mixing_check.py's rerun_ph_in),
and zr6ga2ni-q1-td's ph.in is exactly the new run's with its tr2_ph line changed to 1.0d-18. prepare makes the
folder from zr6ga2ni-full-nk4 as gamma_threshold_check.py's prepare makes its two: the same checks of the base
before anything is created, mixing_check.py's build, and the ph.in written and read back.

check first reads again the files that gamma_threshold_check.py compared on 2026-12-19: the base's zr6ga2ni.dyn0
must give Γ as its first q-vector, and the zr6ga2ni.dyn1 files must still differ at their worst mode by what was
printed then: zr6ga2ni-full-nk4 and zr6ga2ni-q1-a by 3.0913 cm-1, zr6ga2ni-full-nk4 and zr6ga2ni-q1-td by 1.7065,
zr6ga2ni-q1-td and zr6ga2ni-q1-ta by 0.0466; otherwise nothing is judged. The run's program, version, MPI
processes, pools and threads per process must be the ones zr6ga2ni-q1-td's ph.out gives for Γ; zr6ga2ni-full-nk4's
are printed beside them and are not required to match. The run is read by threshold_check.py's run_state (its
zr6ga2ni.dyn1 for the q-vector of Γ, Γ's coupling files, the "convergence threshold" of 1.0E-14, alpha_mix 0.7 on
every iteration, every piece's last |ddv_scf|^2 not above the threshold, and a ph.out that is not byte for byte
zr6ga2ni-q1-a's). It gives no evidence either when its ph.out is byte for byte the ph.out of zr6ga2ni-full-nk4,
zr6ga2ni-full, zr6ga2ni-smoke, zr6ga2ni-q1-td or zr6ga2ni-q1-ta (a run of its own prints its own start time), or
its zr6ga2ni.dyn1 is byte for byte that of zr6ga2ni-full-nk4, zr6ga2ni-full, zr6ga2ni-smoke, zr6ga2ni-q1-a,
zr6ga2ni-q1-td or zr6ga2ni-q1-ta (even an unchanged repeat at q-point 3 wrote figures of its own, 0.0001 cm-1 from
its run's). All but zr6ga2ni-smoke are the benchmark's run folders in <rtsc_dir> that docs/hazel-candidates.md
shows as having begun Γ; zr6ga2ni-smoke is the folder its first planned commands name for a smoke run of the
benchmark, which it does not show was made, and is looked for in case it was. Left out are zr6ga2ni-nk4, a
timing copy stopped at its one-hour limit before Γ ended, and the joined folders, whose Γ files are copies of
zr6ga2ni-full-nk4's or zr6ga2ni-q1-a's and so are caught by the comparison of contents.

It prints a line for the run, the setup line, the line of the files read again, and then the two comparisons,
each by scripts/compare_phonon_runs.py's own reader (the 24 modes besides the three translations, worst
difference) and each followed by the six translations, printed with no limit on them: zr6ga2ni-q1-ld against
zr6ga2ni-q1-td, read against 0.5 cm-1, and zr6ga2ni-q1-ld against zr6ga2ni-full-nk4, with no limit on it. --modes
adds scripts/phonon_mode_table.py's table for each of the two, with zr6ga2ni-q1-ld as the first file against
zr6ga2ni-q1-td and as the second against zr6ga2ni-full-nk4. In both lines the translations named first are
zr6ga2ni-q1-ld's. It reads no lambda and no coupling value.

The result is read from the worst difference of zr6ga2ni-q1-ld against zr6ga2ni-q1-td as printed, with four
decimals: above 0.55 is ABOVE 0.5, below 0.45 is BELOW 0.5, and from 0.45 to 0.55, both included, NEAR 0.5.
The last line of check's output begins "RESULT:". Read the verdict from that line together with the exit
status, never from the status alone:
    0 ABOVE 0.5;  4 BELOW 0.5;  7 NEAR 0.5;  2 cannot judge (the message says why), or usage;
    3 not yet: the run is queued or running;  5 the run gave no evidence;  6 this tool failed.
prepare and submit: as threshold_check.py's (0 done; 1 refused; 2 usage; 3 a copy, a ph.in, the chain, its dry
run or scancel failed, or another submit was at work; 6 this tool failed; 130 interrupted from the keyboard).

Standard library only. It runs on the login node: copying and sbatch only, no calculation.
"""
import argparse
import importlib.util
import os
import sys
import traceback
from pathlib import Path

THRESHOLD_CHECK = Path(__file__).resolve().with_name("threshold_check.py")
_spec = importlib.util.spec_from_file_location("threshold_check_for_gamma_loose", THRESHOLD_CHECK)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
mixing, join, compare, mode_table = T.mixing, T.join, T.compare, T.mode_table
Refused, Failed = T.Refused, T.Failed

PREFIX = T.PREFIX
N = 1                                               # Γ
# key: (what the line of output calls it, the mixing lines of 2026-12-11, tr2_ph, alpha_mix on every iteration, limit)
RUNS = {"ld": ("loose, default mixing, Γ alone", False, T.LOOSE, 0.7, "08:00:00")}
EARLIER_WORST = "3.0913"                            # zr6ga2ni-full-nk4 against zr6ga2ni-q1-a, as printed on 2026-12-14
# The worst differences gamma_threshold_check.py printed on 2026-12-19, of the zr6ga2ni.dyn1 files of two folders.
PRINTED = ((("base", "a"), EARLIER_WORST), (("base", "td"), "1.7065"), (("td", "ta"), "0.0466"))
READ_AT, BAND = 0.5, (0.45, 0.55)                   # cm-1; a worst difference that prints as 0.4500 or 0.5500 is NEAR
GAMMA = (0.0, 0.0, 0.0)


def folder(key):
    return T.folder(key)


# Earlier folders that are not of q-point 1 alone; their files are looked for only as copies (zr6ga2ni-smoke
# only in case it was made: the record does not show it run).
OTHER_RUNS = {"full": "zr6ga2ni-full", "smoke": "zr6ga2ni-smoke"}


def run_of(key):
    """The run folder of a key: "base" is zr6ga2ni-full-nk4, a key of OTHER_RUNS its folder there, any other key
    the folder T.folder names."""
    if key == "base":
        return mixing.name("base")
    return OTHER_RUNS.get(key) or folder(key)


def wanted_ph_in(rtsc):
    """{key: the ph.in the run needs}, after checking that the base, zr6ga2ni-q1-a and zr6ga2ni-q1-td are what
    they were."""
    base_ph = rtsc / mixing.name("base") / "run/ph.in"
    base_text = join.text_of(base_ph)
    default = mixing.rerun_ph_in(rtsc, N)          # refuses unless q1-a's ph.in is the base's with the recipe's edit
    loose = T.TR2_LINE.format(T.LOOSE)
    if base_text.count(loose) != 1:
        raise join.Refused(f"{base_ph} holds the line {loose!r} {base_text.count(loose)} times, not once")
    tight_ph = rtsc / folder("td") / "run/ph.in"
    if join.text_of(tight_ph) != default.replace(loose, T.TR2_LINE.format(T.TIGHT)):
        raise join.Refused(f"{tight_ph} is not this run's ph.in with its tr2_ph line changed to {T.TIGHT}")
    return {key: default.replace(loose, T.TR2_LINE.format(tr2)) for key, (_, _, tr2, _, _) in RUNS.items()}


T.N, T.RUNS, T.EARLIER_WORST, T.wanted_ph_in = N, RUNS, EARLIER_WORST, wanted_ph_in


def prepare(rtsc):
    base = rtsc / mixing.name("base")
    for needed in ("pp", "run/tmp"):
        if not (base / needed).is_dir():
            raise join.Refused(f"{base / needed} is missing")
    for needed in ("package.json", "CHAIN_MODE.txt", f"run/tmp/{PREFIX}.a2Fsave",
                   f"run/tmp/{PREFIX}.save/data-file-schema.xml"):
        if not (base / needed).is_file():
            raise join.Refused(f"{base / needed} is missing")
    if join.text_of(base / "CHAIN_MODE.txt").splitlines()[:1] != ["mode=full"]:
        raise join.Refused(f"{base / 'CHAIN_MODE.txt'} does not say mode=full")
    wanted, default, plans = wanted_ph_in(rtsc), mixing.rerun_ph_in(rtsc, N), []
    for key in RUNS:
        target = rtsc / folder(key)
        partial = target.with_name(target.name + ".partial")
        if os.path.lexists(target):
            print(f"{key}: {target} already exists, left alone")
            continue
        if os.path.lexists(partial):
            raise join.Refused(f"{partial} is left from an attempt that did not finish; look at it, remove it, "
                               "and run prepare again")
        plans.append((key, target, partial))
    for key, target, partial in plans:
        mixing.build(base, partial, default, N)    # copies, checks the copies, default-mixing ph.in at 1.0d-14
        ph_in = partial / "run/ph.in"
        try:
            ph_in.write_text(wanted[key], encoding="utf-8")
        except OSError as error:
            raise Failed(f"{key}: writing {ph_in} failed ({error}); {partial} is left as it is")
        if join.text_of(ph_in) != wanted[key]:
            raise Failed(f"{key}: {ph_in} is not what was written; {partial} is left as it is")
        partial.rename(target)
        print(f"{key}: made {target} (tr2_ph = {RUNS[key][2]}, default mixing)")


def show(line, result):
    """The comparison's line, then the two runs' translations with no limit on them."""
    print(line)
    if result["translations"]:
        first, second = (", ".join(f"{value:.4f}" for value in values) for values in result["translations"])
        print(f"  zone-centre translations in cm-1, printed with no limit on them: first {first}; second {second}")


def copied(rtsc, run):
    """Why the run's files are not its own, or "" when no copy is found."""
    for name, others, why in (
            ("ph.out", ("base", "full", "smoke", "td", "ta"), "a run of its own prints its own start time"),
            (f"{PREFIX}.dyn{N}", ("base", "full", "smoke", "a", "td", "ta"),
             "even an unchanged repeat at q-point 3 wrote figures of its own, 0.0001 cm-1 from its run's")):
        mine = (run / name).read_bytes()
        for other in others:
            theirs = rtsc / run_of(other) / "run" / name
            if theirs.is_file() and theirs.read_bytes() == mine:
                return (f"{run / name} is byte for byte the {name} of {run_of(other)}; {why}, so this file is not "
                        "counted as this run's")
    return ""


def check(rtsc, modes):
    wanted = wanted_ph_in(rtsc)
    runs = {key: rtsc / run_of(key) / "run" for key in ("base", "a", "td", "ta")}
    vector = join.q_vectors(runs["base"] / f"{PREFIX}.dyn0")[N - 1]
    if not join.same_q(vector, GAMMA):
        raise Refused(f"{runs['base'] / f'{PREFIX}.dyn0'} gives {vector} as its first q-vector, not Γ")
    dyn = {key: run / f"{PREFIX}.dyn{N}" for key, run in runs.items()}
    for (first, second), printed in PRINTED:
        now = f"{T.difference(dyn[first], dyn[second])['worst_cm1']:.4f}"
        if now != printed:
            raise Refused(f"{run_of(first)} and {run_of(second)} now differ by {now} cm-1 at their worst mode, not by the "
                          f"{printed} printed on 2026-12-19: they are not the files this run was set against")
    _, reference = T.setup_of(runs["td"] / "ph.out", vector)
    try:
        _, base_setup = T.setup_of(runs["base"] / "ph.out", vector)
    except join.Refused as problem:
        base_setup = f"not read: {problem}"
    row = T.run_state(rtsc, "ld", wanted, vector, reference)
    if row["outcome"] == "done":
        why = copied(rtsc, rtsc / folder("ld") / "run")
        if why:
            row = dict(row, outcome="no evidence", why=why)
    print(T.describe(row))
    print(f"program, version, MPI processes, pools and threads per process: {folder('td')} {reference}; "
          f"{mixing.name('base')} {base_setup}"
          + ("" if base_setup == reference else " (they differ; printed, with no verdict on it)"))
    print("read again, worst differences as printed on 2026-12-19: "
          + "; ".join(f"{run_of(first)} against {run_of(second)} {printed} cm-1" for (first, second), printed in PRINTED))
    if row["outcome"] == "waiting":
        print(f"RESULT: not yet: {folder('ld')} still queued or running")
        return 3
    if row["outcome"] == "no evidence":
        print(f"RESULT: no evidence from {folder('ld')}. The owner decides what follows")
        return 5
    alone = T.difference(row["dyn"], dyn["td"])
    worst = float(f"{alone['worst_cm1']:.4f}")
    show(f"tr2_ph alone in ph.in, {folder('ld')} against {folder('td')}: {alone['modes']} modes; worst difference "
         f"{worst:.4f} cm-1 (read against {READ_AT}; from {BAND[0]} to {BAND[1]} not told apart)", alone)
    route = T.difference(row["dyn"], dyn["base"])
    show(f"Γ alone against Γ in the all-q run, {folder('ld')} against {mixing.name('base')}: {route['modes']} modes; "
         f"worst difference {route['worst_cm1']:.4f} cm-1 (no limit applies)", route)
    if modes:
        for first, second in ((row["dyn"], dyn["td"]), (dyn["base"], row["dyn"])):
            print("\n".join(mode_table.table(first, second)))
    said = (f"{folder('ld')} and {folder('td')}, whose ph.in files differ in their tr2_ph line alone, differ at Γ by "
            f"{worst:.4f} cm-1 at their worst mode")
    end = "No limit or rule is changed by this. The owner decides what follows"
    if worst > BAND[1]:
        print(f"RESULT: ABOVE 0.5: {said}, above {BAND[1]}. {end}")
        return 0
    if worst < BAND[0]:
        print(f"RESULT: BELOW 0.5: {said}, below {BAND[0]}. {end}")
        return 4
    print(f"RESULT: NEAR 0.5: {said}, from {BAND[0]} to {BAND[1]}, where the readings are not told apart. {end}")
    return 7


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=("prepare", "submit", "check"))
    parser.add_argument("rtsc_dir", type=Path, help="the folder that holds the benchmark's run folders")
    parser.add_argument("--dry-run", action="store_true", help="submit only: DRY_RUN=1 for the chain")
    parser.add_argument("--modes", action="store_true", help="check only: add the mode-by-mode tables")
    args = parser.parse_args(argv)
    if args.dry_run and args.step != "submit":
        parser.error("--dry-run goes with submit only")
    if args.modes and args.step != "check":
        parser.error("--modes goes with check only")
    rtsc = args.rtsc_dir.resolve()
    if not rtsc.is_dir():
        parser.error(f"{args.rtsc_dir} is not a folder")
    try:
        if args.step == "prepare":
            prepare(rtsc)
        elif args.step == "submit":
            T.submit(rtsc, args.dry_run)
        else:
            return check(rtsc, args.modes)
    except (join.Refused, Refused) as problem:
        if args.step == "check":
            print(f"RESULT: cannot judge: {problem}")
            return 2
        print(f"refusing: {problem}", file=sys.stderr)
        return 1
    except Failed as problem:
        print(f"FAILED: {problem}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print("INTERRUPTED. If this was a submit, a .submitting file is left beside the folder it was working on: "
              "look at squeue before doing anything else", file=sys.stderr)
        return 130
    except Exception:  # noqa: BLE001 - any other fault is the tool's, and must not read as a verdict
        traceback.print_exc()
        if args.step == "check":
            print("RESULT: this tool failed (traceback above); no verdict")
        return 6
    return 0


if __name__ == "__main__":
    sys.exit(main())

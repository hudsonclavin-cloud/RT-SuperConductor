#!/usr/bin/env python3
"""Two runs of Γ (q-point 1) of the Zr6Ga2Ni benchmark under the tighter stopping test, and their comparison.

    python3 scripts/hpc/gamma_threshold_check.py prepare <rtsc_dir>
    python3 scripts/hpc/gamma_threshold_check.py submit --dry-run <rtsc_dir>
    python3 scripts/hpc/gamma_threshold_check.py submit <rtsc_dir>
    python3 scripts/hpc/gamma_threshold_check.py check [--modes] <rtsc_dir>

<rtsc_dir> holds the benchmark's run folders (on Hazel, $WORK/rtsc). The rules it applies were written in
docs/hazel-candidates.md ("Stopping-test runs of Γ, 2026-12-17") before either run was submitted. At Γ,
zr6ga2ni-full-nk4 (ph.x's default mixing, Γ computed first in a run over all six q-points) and zr6ga2ni-q1-a
(alpha_mix(1) = 0.3, nmix_ph = 8, Γ alone), both with tr2_ph = 1.0d-14, differed by 3.0913 cm-1 at their worst
mode besides the three translations (2026-12-14). The two runs are:

    zr6ga2ni-q1-td   the base's ph.in with the recipe's edit for q-point 1 and tr2_ph = 1.0d-18: default mixing
    zr6ga2ni-q1-ta   the ph.in of zr6ga2ni-q1-a with tr2_ph = 1.0d-18: alpha_mix(1) = 0.3, nmix_ph = 8

This script runs scripts/hpc/threshold_check.py's own code, which it does not change. It loads that file as a
module of its own (threshold_check_for_gamma, so that no other import of the file is touched) and sets four of
its names: N to 1, RUNS to the two runs above, EARLIER_WORST to 3.0913, and wanted_ph_in to this script's
function of that name. Its submit is then used as it stands: what it checks before anything is sent, what it
withholds from the chain and passes on, the chain's dry run and the comparison of the ph job's options with the
ones each run is to have (--constraint=cascadelake and a time limit of 14:00:00 among them), the .submitting and
.ids files, and its exit statuses are that script's, described in its docstring. So is its reading of a
finished run (run_state), with the two earlier runs named below in place of zr6ga2ni-q3-a and zr6ga2ni-q3-d.
tests/test_threshold_check.py pins the SHA-256 of threshold_check.py, and tests/test_gamma_threshold_check.py
checks that this script runs that file.

prepare makes the two folders from zr6ga2ni-full-nk4 as threshold_check.py's prepare makes its three: the same
checks of the base before anything is created, mixing_check.py's build with the default-mixing ph.in for q-point
1 at the looser test (which build checks against the base's settings), and then each run's own ph.in, written
and read back. wanted_ph_in refuses unless the base's ph.in holds "recover  = .true." once and
"tr2_ph   = 1.0d-14" once and zr6ga2ni-q1-a's ph.in is exactly the base's with the recipe's edit for q-point 1
(mixing_check.py's rerun_ph_in). There is no earlier run of Γ alone under the default mixing, so no such run's
ph.in is checked.

check first reads the two earlier runs again: the base's zr6ga2ni.dyn0 must give Γ as its first q-vector, and
zr6ga2ni-full-nk4's and zr6ga2ni-q1-a's zr6ga2ni.dyn1 must still differ by 3.0913 cm-1 at their worst mode,
or nothing is judged. A run's program, version, MPI processes, pools and threads per process must be the ones
zr6ga2ni-q1-a's ph.out gives for Γ. zr6ga2ni-full-nk4's are printed beside them and are not required to match:
that run was not set going as these were, and a difference is printed, with no verdict on it. Each run is then
read by threshold_check.py's run_state, as described in that script's docstring for q-point 3, here for Γ
(zr6ga2ni.dyn1 for the q-vector of Γ, Γ's coupling files, the "convergence threshold" of 1.0E-18, the run's
alpha_mix on every iteration, every piece's last |ddv_scf|^2 not above the threshold), and a run whose ph.out is
byte for byte the ph.out of zr6ga2ni-full-nk4 gives no evidence as well (run_state already compares it with
zr6ga2ni-q1-a's and with the other run's).

It prints one line per run and then the comparisons that can be made, each by scripts/compare_phonon_runs.py's
own reader (the 24 modes besides the three translations, worst difference, limit 0.1 cm-1), each followed by
the six translations, printed with no limit on them: the earlier pair, zr6ga2ni-full-nk4 against zr6ga2ni-q1-a;
the tight pair, zr6ga2ni-q1-td against zr6ga2ni-q1-ta; and, with no limit on them, how far each mixing moved
when the test was tightened (zr6ga2ni-q1-td against zr6ga2ni-full-nk4, zr6ga2ni-q1-ta against zr6ga2ni-q1-a).
--modes adds scripts/phonon_mode_table.py's table for the tight pair and for each of the two moves. It reads no
lambda and no coupling value.

The last line of check's output begins "RESULT:". Read the verdict from that line together with the exit
status, never from the status alone:
    0 CLOSES;  4 DOES NOT CLOSE;  2 cannot judge (the message says why), or usage;
    3 not yet: a run is queued or running;  5 a run gave no evidence;  6 this tool failed.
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
_spec = importlib.util.spec_from_file_location("threshold_check_for_gamma", THRESHOLD_CHECK)
T = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(T)
mixing, join, compare, mode_table = T.mixing, T.join, T.compare, T.mode_table
Refused, Failed = T.Refused, T.Failed

PREFIX = T.PREFIX
N = 1                                               # Γ
# key: (what the line of output calls it, the mixing lines of 2026-12-11, tr2_ph, alpha_mix on every iteration, limit)
RUNS = {"td": ("tight, default mixing", False, T.TIGHT, 0.7, "14:00:00"),
        "ta": ("tight, 0.3 mixing", True, T.TIGHT, 0.3, "14:00:00")}
EARLIER_WORST = "3.0913"                            # zr6ga2ni-full-nk4 against zr6ga2ni-q1-a, as printed on 2026-12-14
GAMMA = (0.0, 0.0, 0.0)


def folder(key):
    return T.folder(key)


def wanted_ph_in(rtsc):
    """{key: the ph.in each run needs}, after checking that the base and zr6ga2ni-q1-a are what they were."""
    base_ph = rtsc / mixing.name("base") / "run/ph.in"
    base_text = join.text_of(base_ph)
    default = mixing.rerun_ph_in(rtsc, N)          # refuses unless q1-a's ph.in is the base's with the recipe's edit
    loose = T.TR2_LINE.format(T.LOOSE)
    if base_text.count(loose) != 1:
        raise join.Refused(f"{base_ph} holds the line {loose!r} {base_text.count(loose)} times, not once")
    recipe = base_text.replace(mixing.RECOVER, mixing.EDIT.format(n=N) + mixing.MIXING)     # q1-a's ph.in
    return {key: (recipe if with_mixing else default).replace(loose, T.TR2_LINE.format(tr2))
            for key, (_, with_mixing, tr2, _, _) in RUNS.items()}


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
        print(f"{key}: made {target} (tr2_ph = {RUNS[key][2]}, "
              f"{'alpha_mix(1) = 0.3, nmix_ph = 8' if RUNS[key][1] else 'default mixing'})")


def show(line, result):
    """The comparison's line, then the two runs' translations with no limit on them."""
    print(line)
    if result["translations"]:
        first, second = (", ".join(f"{value:.4f}" for value in values) for values in result["translations"])
        print(f"  zone-centre translations in cm-1, printed with no limit on them: first {first}; second {second}")


def check(rtsc, modes):
    wanted = wanted_ph_in(rtsc)
    base, a = rtsc / mixing.name("base") / "run", rtsc / folder("a") / "run"
    vector = join.q_vectors(base / f"{PREFIX}.dyn0")[N - 1]
    if not join.same_q(vector, GAMMA):
        raise Refused(f"{base / f'{PREFIX}.dyn0'} gives {vector} as its first q-vector, not Γ")
    base_dyn, a_dyn = base / f"{PREFIX}.dyn{N}", a / f"{PREFIX}.dyn{N}"
    earlier = T.difference(base_dyn, a_dyn)
    if f"{earlier['worst_cm1']:.4f}" != EARLIER_WORST:
        raise Refused(f"{mixing.name('base')} and {folder('a')} now differ by {earlier['worst_cm1']:.4f} cm-1 at their "
                      f"worst mode, not by the {EARLIER_WORST} of 2026-12-14: they are not the files these runs were "
                      "set against")
    _, reference = T.setup_of(a / "ph.out", vector)
    try:
        _, base_setup = T.setup_of(base / "ph.out", vector)
    except join.Refused as problem:
        base_setup = f"not read: {problem}"
    rows = {key: T.run_state(rtsc, key, wanted, vector, reference) for key in RUNS}
    for key, row in rows.items():
        ph_out = rtsc / folder(key) / "run/ph.out"
        if row["outcome"] == "done" and ph_out.read_bytes() == (base / "ph.out").read_bytes():
            rows[key] = dict(row, outcome="no evidence", why=f"{ph_out} is byte for byte the ph.out of "
                             f"{mixing.name('base')}; a run of its own prints its own start time, so this file was "
                             "not written by this run")
    for row in rows.values():
        print(T.describe(row))
    print(f"program, version, MPI processes, pools and threads per process: {folder('a')} {reference}; "
          f"{mixing.name('base')} {base_setup}"
          + ("" if base_setup == reference else " (they differ; printed, with no verdict on it)"))
    show(T.judged(f"earlier pair, {mixing.name('base')} against {folder('a')}", earlier)[1], earlier)
    done = {key: row["dyn"] for key, row in rows.items() if row["outcome"] == "done"}
    closes, tables = None, []
    if "td" in done and "ta" in done:
        result = T.difference(done["td"], done["ta"])
        closes, line = T.judged(f"tight pair, {folder('td')} against {folder('ta')}", result)
        show(line, result)
        tables.append((done["td"], done["ta"]))
    for key, loose_dyn, name in (("td", base_dyn, mixing.name("base")), ("ta", a_dyn, folder("a"))):
        if key in done:
            result = T.difference(loose_dyn, done[key])
            show(f"moved when the test was tightened, {folder(key)} against {name}: worst difference "
                 f"{result['worst_cm1']:.4f} cm-1 (no limit applies)", result)
            tables.append((loose_dyn, done[key]))
    if modes:
        for first, second in tables:
            print("\n".join(mode_table.table(first, second)))
    listed = lambda outcome: ", ".join(folder(key) for key, row in rows.items() if row["outcome"] == outcome)  # noqa: E731
    if listed("waiting"):
        print(f"RESULT: not yet: {listed('waiting')} still queued or running")
        return 3
    if listed("no evidence"):
        print(f"RESULT: no evidence from {listed('no evidence')}. The owner decides what follows")
        return 5
    limit = compare.FREQUENCY_LIMIT_CM1
    if closes:
        print(f"RESULT: CLOSES: at tr2_ph = {T.TIGHT} the two mixings agree at Γ within {limit} cm-1. No limit or "
              "rule is changed by this. The owner decides what follows")
        return 0
    print(f"RESULT: DOES NOT CLOSE: at tr2_ph = {T.TIGHT} the two mixings still differ at Γ by more than {limit} "
          "cm-1. No limit or rule is changed by this. The owner decides what follows")
    return 4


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

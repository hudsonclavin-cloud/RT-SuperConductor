#!/usr/bin/env python3
"""Three runs of q-point 3 of the Zr6Ga2Ni benchmark that test ph.x's stopping test, and the comparison of them.

    python3 scripts/hpc/threshold_check.py prepare <rtsc_dir>
    python3 scripts/hpc/threshold_check.py submit --dry-run <rtsc_dir>
    python3 scripts/hpc/threshold_check.py submit <rtsc_dir>
    python3 scripts/hpc/threshold_check.py check [--modes] <rtsc_dir>

<rtsc_dir> holds the benchmark's run folders (on Hazel, $WORK/rtsc). The rules it applies were written in
docs/hazel-candidates.md ("Stopping-test runs of q-point 3, 2026-12-15") before any of the three was submitted.
On 2026-12-15 zr6ga2ni-q3-a (alpha_mix(1) = 0.3, nmix_ph = 8) and zr6ga2ni-q3-d (ph.x's default mixing), both with
tr2_ph = 1.0d-14, differed by 3.5823 cm-1 at their worst mode. The three runs are:

    zr6ga2ni-q3-r    the ph.in of zr6ga2ni-q3-d, byte for byte: does an unchanged run repeat itself?
    zr6ga2ni-q3-td   the ph.in of zr6ga2ni-q3-d with tr2_ph = 1.0d-18
    zr6ga2ni-q3-ta   the ph.in of zr6ga2ni-q3-a with tr2_ph = 1.0d-18: do the two mixings meet under the
                     tighter test?

prepare makes the three folders from zr6ga2ni-full-nk4 with scripts/hpc/mixing_check.py's build, which copies
and checks as that script's prepare does, and then writes each run's ph.in and reads it back. Before it creates
anything it refuses unless: the base holds pp/, run/tmp/, package.json, a CHAIN_MODE.txt whose first line is
mode=full, tmp/<prefix>.a2Fsave and tmp/<prefix>.save/data-file-schema.xml; the base's ph.in holds
"recover  = .true." once and "tr2_ph   = 1.0d-14" once; the ph.in of zr6ga2ni-q3-a and of zr6ga2ni-q3-d are
exactly the base's with the edits recorded for them (submit and check begin with these checks of the three ph.in
files too); and no <folder>.partial is left from an attempt that did not finish. A folder that exists is left
alone.

submit runs scripts/hpc/submit_phonon_chain.sh on each folder with the arguments compute, normal and 16
(partition, QOS, tasks) and with CHAIN_MODE=full START_AT=ph NK=4, LAUNCHER="mpirun -np 16" and the run's time
limit as PH_TIME, as the reruns of 2026-12-14 were run, with OMP_THREADS=1, the chain's default, and with
CONSTRAINT=cascadelake (NODE_TYPE below), which the reruns were not given: the feature that sinfo printed for the
nodes both earlier runs of q-point 3 ran on, in a partition that holds three node types. None of the
fifteen settings the chain reads from its environment (CHAIN_SETTINGS below) is passed on from the caller's
shell. Neither are nine variables that bash takes in when it starts a script (SHELL_STARTUP below: BASH_ENV, which
names a file that bash runs first and which could set any of the fifteen again, and BASHOPTS, BASH_COMPAT,
CDPATH, FUNCNEST, POSIXLY_CORRECT, POSIX_PEDANTIC, SHELLOPTS and TMOUT), nor the functions the shell exports
(BASH_FUNC_*); submit prints the names of those of the nine, and of the functions, that the shell sets, and
withholds the fifteen without a line. The rest of the shell's environment is passed on as it stands, PATH and
LD_PRELOAD with it, and each job inherits it (the chain gives sbatch --export=ALL). While the shell sets an
SBATCH_* variable, SLURM_CLUSTERS or SLURM_HINT, submit refuses, with --dry-run as well: sbatch reads these as
options of each job it is given, and the chain's dry run does not print them. Any other SLURM_* variable that
the shell sets is passed on and named in a line of its own: SLURM_CONF, for one, names the configuration file
that sbatch reads, which this tool neither reads nor compares. Before anything is sent it runs
the chain's own dry run (DRY_RUN=1) on each of the three folders with the command and the environment that the
real run will be given, and refuses unless the jobs that run would send are ph, q2r, matdyn and report and the
ph job's options are exactly these: --parsable, the job name, the partition compute, the QOS normal, one node,
16 tasks, the run's time limit, the run folder, --export with OMP_NUM_THREADS=1, the two log files,
--constraint=cascadelake, and the
command "mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out" (so the chain gives sbatch no --mem and no dependency
for it). That compares what the dry run prints, no more: what sbatch adds from its configuration (the site's, or
the file that SLURM_CONF names) is not in it, and the dry run is the chain script run by bash with the shell's
PATH, so a program standing in for one that the chain calls would not show there and could send a job in a dry
run.
Before it runs the chain for real on a folder it creates <folder>.submitting, whose one line names the machine,
the process number and a random mark of this submit, and it stops, sending nothing for that folder, if the file
is there already or if <folder>.ids has appeared since it looked, so that of two submits started at once one
stops (this rests on the file system refusing to create a file that exists). Before the chain is started it
removes the file it has just created in two cases: <folder>.ids has appeared, or the chain cannot be started at
all. As soon as what the chain has printed to stdout names a ph job it creates <folder>.ids from that, never
writing over one that is there, and it writes the file again with each later line; it gives scancel the q2r,
matdyn and report jobs that the chain queues behind ph. When the chain has ended with status 0 and has named its
ph job, scancel has not failed and <folder>.ids is this submit's own, it removes <folder>.submitting if the
file still holds the line it wrote and no more (read as text, so a copy of that line with other line endings
counts as the same). A file that is gone by then (someone removed it) is noted and
is no fault, the run being recorded in <folder>.ids. When the chain is killed or fails, names no ph job, or
scancel fails, the file is left: if someone had removed it meanwhile it is created again, and if it holds
anything but what this submit wrote, a line is added to it, so that no other submit takes the file for its own
and removes it. After Ctrl-C or a dropped login it stays as it was, with nothing added, so if another submit's
file stood in its place by then, that submit removes it when it ends well. It is left because sbatch can have taken a
job whose number the chain never printed, and while one is left beside any of the three folders submit refuses
and sends nothing; the refusal quotes the file's first line and says how many more it has, so that a submit
still at work can be told from one that was cut off. Two more cases end in a failure, and each means that a
second submit may have sent the same run, as happened in two reviews when a .submitting file was removed while
the submit that had created it was still at work. If another submit's <folder>.ids is there when this one
comes to create its own, this one writes its ph job's number into <folder>.submitting (the one place it writes
over that file), names the job and the scancel command for it, and fails; if scancel or the chain has failed
as well, the message is that failure's and gives no scancel command, and the file is what says that the job is
in no .ids file. If <folder>.submitting holds
anything but this submit's own line when this one comes to remove it, this one leaves it and fails, its own ph
job being the one in <folder>.ids. Between the moment a submit reads that file and the moment it removes it, a
line that another adds, or what another writes over it at a second send, is lost with the file; that gap is
not closed.
--dry-run shows the lines of the three dry runs, applies the same comparison, calls neither sbatch nor
scancel itself and writes no .ids and no .submitting file; the chain's staging still writes
run/logs/staging-manifest.txt in each folder, in a dry run and before a real submit. A folder whose .ids exists
is left alone. Before it submits anything it refuses a folder that has no
ph.in or whose ph.in is not the one this run needs, that already holds a phonon run (run/tmp/_ph0 or
run/ph.out), or that lacks the base's inputs, pseudopotentials, package.json, CHAIN_MODE.txt,
tmp/<prefix>.a2Fsave and tmp/<prefix>.save/data-file-schema.xml byte for byte.

check first reads zr6ga2ni-q3-a and zr6ga2ni-q3-d again and refuses to judge unless their worst difference still
prints as 3.5823 cm-1 and their ph.out files name one program version, one number of MPI processes, one number
of pools and one number of threads per process. It then reads each run's ph job, the one named in its .ids file, with sacct; a missing .ids
file, one that names no ph job, or a sacct that fails or prints anything but one line of three fields for the
job is "cannot judge". A job that is queued or running is waited for. A job that ended in any state but COMPLETED gives no
evidence, as does a run that fails any of these: the files named under submit and <prefix>.dyn0 byte for byte
the base's; ph.in the one this run needs; a log of that job's ph step under logs/ (<name>-ph.<job>.out or
.err); the .dyn3 file for the right q-vector; q-point 3's coupling files, each naming its q-vector; by
join_phonon_q_points.q_point_state, a ph.out that names the program that wrote it, starts the q-point once,
gives its number of pieces once and lists that many, has each piece converged in this run (none kept from an
earlier one), has no "No convergence" and, the q-point being the last in the file, has "JOB DONE"; the program,
version, MPI processes, pools and threads per process of the two earlier runs; a ph.out that is not byte for
byte the ph.out of zr6ga2ni-q3-a, of zr6ga2ni-q3-d or of another of the three runs; and, by
phonon_convergence_table.read, one start of ph.x, the "convergence threshold" this run was to ask for, as many
pieces with iterations as the q-point lists, all of them converged, every piece's last |ddv_scf|^2 printed and
not above that threshold (ph.x prints three decimals, so a value just below it can print as equal to it), and
on every iteration the alpha_mix this run was to use. The other ground-state files are not compared.

It prints one line per run and then the comparisons that can be made, each by scripts/compare_phonon_runs.py's
own reader (all modes of q-point 3, worst difference, limit 0.1 cm-1): the earlier pair; the repeat against
zr6ga2ni-q3-d; the tight pair, zr6ga2ni-q3-td against zr6ga2ni-q3-ta; and, with no limit on them, how far each
mixing moved when the test was tightened. Two .dyn files that are byte for byte the same count as within the
limit here, because a run that repeats exactly writes the same file. What ties a folder's outputs to its job
is only this: sacct gives the job as COMPLETED, a log of it is under logs/, and its ph.out is no copy of another
folder's. That guards against a mistake, not against a folder edited on purpose. Each run's line gives the start
time its ph.out prints, to set beside sacct's. --modes adds scripts/phonon_mode_table.py's table for the repeat
and for the tight pair. It reads no lambda and no coupling value.

The last line of check's output begins "RESULT:". Read the verdict from that line together with the exit
status, never from the status alone:
    0 CLOSES AND REPEATS;  1 CLOSES, DOES NOT REPEAT;  4 DOES NOT CLOSE (the line says whether the repeat held);
    2 cannot judge (the message says why), or usage;  3 not yet: a run is queued or running;
    5 a run gave no evidence;  6 this tool failed.
prepare and submit: 0 done;  1 refused, and no folder was created and nothing submitted;  2 usage;
    3 a copy or the writing of a ph.in failed (the .partial folder is named), or the chain, its dry run or
    scancel failed, or another submit was at work on a folder (for a real submit the message says which ph
    jobs this one submitted);  6 this tool failed;
    130 interrupted from the keyboard.

Standard library only. It runs on the login node: copying and sbatch only, no calculation.
"""
import argparse
import os
import re
import shlex
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/hpc"))
import compare_phonon_runs as compare  # noqa: E402
import join_phonon_q_points as join  # noqa: E402
import mixing_check as mixing  # noqa: E402
import phonon_convergence_table as convergence  # noqa: E402
import phonon_mode_table as mode_table  # noqa: E402

PREFIX = mixing.PREFIX
N = 3                                              # the q-point
LOOSE, TIGHT = "1.0d-14", "1.0d-18"
TR2_LINE = "tr2_ph   = {}"
# key: (what the line of output calls it, the mixing lines of 2026-12-11, tr2_ph, alpha_mix on every iteration, limit)
RUNS = {"r": ("repeat", False, LOOSE, 0.7, "06:00:00"),             # zr6ga2ni-q3-d took 03:09:53
        "td": ("tight, default mixing", False, TIGHT, 0.7, "14:00:00"),
        "ta": ("tight, 0.3 mixing", True, TIGHT, 0.3, "14:00:00")}
EARLIER_WORST = "3.5823"                           # zr6ga2ni-q3-a against zr6ga2ni-q3-d, as printed on 2026-12-15
TASKS, POOLS = "16", "4"                           # MPI processes and k-point pools, as in the two earlier runs
# Every setting scripts/hpc/submit_phonon_chain.sh reads from its environment. None is passed on from the caller's
# shell; submit sets the ones the rules state (tests/test_threshold_check.py checks this list against the chain).
CHAIN_SETTINGS = ("ALLOW_FAILED", "ALLOW_UNVERIFIED", "CHAIN_MODE", "CONSTRAINT", "DRY_RUN", "FIT_TIME", "LAUNCHER",
                  "LOCAL", "MEM", "NK", "OMP_THREADS", "PH_TIME", "SCF_TIME", "SMOKE_PH_TIME", "START_AT")
# The node feature each of the three ph jobs is held to (sbatch --constraint): what sinfo printed, among other
# features, for the nodes that zr6ga2ni-q3-a and zr6ga2ni-q3-d ran on. The partition compute also holds nodes
# without it (read on 2026-12-16), and the time limits were set from runs on nodes with it.
NODE_TYPE = "cascadelake"
# What bash takes in from its environment when it starts a script, each seen to change what a script does (bash
# 5.2.21): shell options (two names), the compatibility level, a file that is run first, where a relative cd goes,
# how deep one function may call another, POSIX mode (two names), and a time limit on read. With the functions a
# shell exports (BASH_FUNC_*), none of them reaches the chain, its jobs or scancel.
SHELL_STARTUP = ("BASHOPTS", "BASH_COMPAT", "BASH_ENV", "CDPATH", "FUNCNEST", "POSIXLY_CORRECT", "POSIX_PEDANTIC",
                 "SHELLOPTS", "TMOUT")
# sbatch reads every SBATCH_* variable as an option of the job it is given, and these two as --clusters and --hint
# (its manual page, "INPUT ENVIRONMENT VARIABLES"). The chain's dry run prints none of them, so submit refuses.
SBATCH_ALSO = ("SLURM_CLUSTERS", "SLURM_HINT")
THREADS = re.compile(r"Threads/MPI process:\s+(\d+)")
STARTED = re.compile(r"Program\s+\S+\s+v\.\S+\s+starts on\s+(\S+)\s+at\s+([0-9: ]+)")
Refused, Failed = mixing.Refused, mixing.Failed


def folder(key):
    return f"{PREFIX}-q{N}-{key}"


def fortran(value):
    return float(value.replace("d", "e"))


def wanted_ph_in(rtsc):
    """{key: the ph.in each run needs}, after checking that the base and the two earlier runs are what they were."""
    base_ph = rtsc / mixing.name("base") / "run/ph.in"
    base_text = join.text_of(base_ph)
    default = mixing.rerun_ph_in(rtsc, N)          # refuses unless q3-a's ph.in is the base's with the recipe's edit
    earlier = rtsc / folder("d") / "run/ph.in"
    if join.text_of(earlier) != default:
        raise join.Refused(f"{earlier} is not {base_ph} with the edit recorded for q-point {N}'s default-mixing rerun")
    loose = TR2_LINE.format(LOOSE)
    if base_text.count(loose) != 1:
        raise join.Refused(f"{base_ph} holds the line {loose!r} {base_text.count(loose)} times, not once")
    recipe = base_text.replace(mixing.RECOVER, mixing.EDIT.format(n=N) + mixing.MIXING)     # q3-a's ph.in
    return {key: (recipe if with_mixing else default).replace(loose, TR2_LINE.format(tr2))
            for key, (_, with_mixing, tr2, _, _) in RUNS.items()}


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
    wanted, plans = wanted_ph_in(rtsc), []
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
        mixing.build(base, partial, wanted["r"], N)        # copies, checks the copies, default-mixing ph.in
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


def plan_faults(key, target, said):
    """How the jobs in the lines of the chain's dry run differ from the ones this run is to have; empty if not at all.

    The chain prints one line "sbatch <options> --wrap="<command>"" for each job it would send. The ph job's options
    are compared one by one, and an option this list does not hold is a difference too (--mem, for one).
    """
    try:
        lines = [shlex.split(line) for line in said.splitlines() if line.startswith("sbatch ")]
    except ValueError:
        return ["its sbatch lines cannot be read"]
    names = [" ".join(word[len("--job-name="):] for word in line if word.startswith("--job-name=")) for line in lines]
    steps = [f"rtsc-{PREFIX}-{step}" for step in ("ph", "q2r", "matdyn", "report")]
    if names != steps:
        return [f"it would send the jobs {', '.join(names) or 'none'}, not {', '.join(steps)}"]
    words = [word.split("=", 1) + [""] for word in lines[0][1:]]
    given = {word[0]: word[1] for word in words}
    wanted = {"--parsable": "", "--job-name": steps[0], "--partition": "compute", "--qos": "normal", "--nodes": "1",
              "--ntasks": TASKS, "--time": RUNS[key][4], "--chdir": f"{target}/run",
              "--export": "ALL,OMP_NUM_THREADS=1", "--output": f"{target}/logs/%x.%j.out",
              "--error": f"{target}/logs/%x.%j.err", "--constraint": NODE_TYPE,
              "--wrap": f"mpirun -np {TASKS} ph.x -nk {POOLS} -in ph.in > ph.out"}
    faults = [f"{name} is {given[name]!r}, not {value!r}" if name in given else f"{name} is not given"
              for name, value in wanted.items() if given.get(name) != value]
    faults += [f"{name} is given" for name in given if name not in wanted]
    return faults + (["an option is given twice"] if len(given) != len(words) else [])


def reads(marker):
    """What a .submitting file says, for a message: its first line, cut at 200 characters, and how many more it has."""
    try:
        lines = marker.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return "it cannot be read"
    if not lines:
        return "it is empty"
    more = f" (and {len(lines) - 1} more: read the file)" if len(lines) > 1 else ""
    return "its first line is: " + "".join(c if c.isprintable() else "?" for c in lines[0][:200]) + more


def release(marker, mine):
    """Remove a .submitting file if it still holds the line this submit wrote into it and no more. Says which it
    found: "mine" (removed), "gone" (no file was there: removed by hand meanwhile) or "other" (left as it is:
    another submit's file, or this one's with a line that another has added)."""
    try:
        if marker.read_text(encoding="utf-8", errors="replace") != mine:
            return "other"
        marker.unlink()
    except FileNotFoundError:
        return "gone"
    except OSError:
        return "other"
    return "mine"


def leave(marker, own, line):
    """After a failure: see that a .submitting file is there which no submit will remove. If the file still holds
    what this submit last wrote into it and no more, it is left as it is. If it is gone it is created with the
    line, and if it holds anything else the line is added to it: a file that is another submit's own would be
    removed by that submit when it ends well, and a file with a line added is no submit's own."""
    try:
        if marker.read_text(encoding="utf-8", errors="replace") == own:
            return
    except OSError:
        pass
    try:
        with open(marker, "a", encoding="utf-8") as handle:
            handle.write(line)
    except IsADirectoryError:                     # a folder of that name stops the next submit as a file does
        pass


def submit(rtsc, dry_run):
    base, wanted, folders = rtsc / mixing.name("base"), wanted_ph_in(rtsc), []
    for key in RUNS:                               # every check of all three comes before anything is sent
        marker = rtsc / f"{folder(key)}.submitting"
        if os.path.lexists(marker):
            raise join.Refused(f"{marker} is left: another submit is at work now, or one was cut off or its chain or "
                               f"scancel failed, so jobs of {folder(key)} may be queued or running that this tool did "
                               "not record or did not cancel. Look at squeue, and at 'If a submit is cut off' in "
                               f"docs/hazel-candidates.md, before doing anything else. Of the file: {reads(marker)}")
    options = sorted(name for name in os.environ if name.startswith("SBATCH_") or name in SBATCH_ALSO)
    if options:                                    # their names, not their values
        raise join.Refused(f"the shell sets {', '.join(options)}. sbatch reads these as options of every job it is "
                           "given, and the chain's dry run does not print them, so what they would change cannot be "
                           "compared with the jobs these runs are to have. Nothing was sent. See 'If submit names "
                           "variables that sbatch reads' in docs/hazel-candidates.md")
    for key in RUNS:
        target, ids = rtsc / folder(key), rtsc / f"{folder(key)}.ids"
        if os.path.lexists(ids):
            print(f"{key}: {ids} exists, so this run was submitted already; left alone")
            continue
        if not (target / "run/ph.in").is_file():
            raise join.Refused(f"{target / 'run/ph.in'} is missing: run prepare first")
        if join.text_of(target / "run/ph.in") != wanted[key]:
            raise join.Refused(f"{target / 'run/ph.in'} is not the ph.in the run {key!r} needs")
        mixing.check_same_ground(base, target, with_dyn0=False)
        if (target / "run/tmp/_ph0").exists() or (target / "run/ph.out").exists():
            raise join.Refused(f"{target} already holds a phonon run (run/tmp/_ph0 or run/ph.out) but no {ids.name}")
        folders.append((key, target, ids))
    withheld = sorted(name for name in os.environ if name in SHELL_STARTUP or name.startswith("BASH_FUNC_"))
    if withheld:                                   # their names, not their values
        print(f"note: the shell sets {', '.join(withheld)}, which bash would take in when it starts the chain script; "
              "not passed on to the chain or to its jobs", flush=True)
    passed = sorted(name for name in os.environ if name.startswith("SLURM_"))      # the two refused are not set here
    if passed:                                     # no options of a job, so not refused; not compared either
        print(f"note: the shell sets {', '.join(passed)}; passed on to the chain and to its jobs. sbatch may read "
              "some of these (SLURM_CONF names its configuration file), and the chain's dry run does not show what "
              "they change", flush=True)
    plans = []
    for key, target, ids in folders:               # the chain's own dry run of all three, before anything is sent
        env = {name: value for name, value in os.environ.items()
               if name not in CHAIN_SETTINGS + SHELL_STARTUP and not name.startswith("BASH_FUNC_")}
        env.update(CHAIN_MODE="full", START_AT="ph", NK=POOLS, PH_TIME=RUNS[key][4], LAUNCHER=f"mpirun -np {TASKS}",
                   OMP_THREADS="1", CONSTRAINT=NODE_TYPE)
        command = [str(mixing.CHAIN), str(mixing.PACKAGE), str(target), "compute", "normal", TASKS]
        tried = subprocess.run(command, env=dict(env, DRY_RUN="1"), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               text=True)                # the real run below is given this command and this
        # environment without DRY_RUN; by then this dry run has written the folder's staging manifest
        if dry_run:
            print(f"== {key}: {target}, time limit {RUNS[key][4]}", flush=True)
        if dry_run or tried.returncode != 0:
            print(tried.stdout, end="", flush=True)
        if tried.returncode != 0:
            raise Failed(f"{key}: the chain's dry run ended with status {tried.returncode}"
                         + ("" if dry_run else "; nothing was sent"))
        faults = plan_faults(key, target, tried.stdout)
        if faults:
            raise join.Refused(f"{key}: the chain would not send the ph job this run is to have: {'; '.join(faults)}. "
                               "Nothing was sent. The chain script or the package's chain.conf has changed, or "
                               "something that is passed on to the chain's shell changes what it does")
        plans.append((key, target, ids, env, command))
    if dry_run:
        return
    submitted = []
    began = f"machine {os.uname().nodename}, process {os.getpid()}, mark {os.urandom(8).hex()}"
    mine = f"submit began on {began}; see 'If a submit is cut off' in docs/hazel-candidates.md\n"
    left = f"left by the submit of {began}, which failed after its own file had been removed or changed\n"
    for key, target, ids, env, command in plans:
        limit, marker = RUNS[key][4], rtsc / f"{folder(key)}.submitting"
        sent_so_far = f"submitted by this one: {', '.join(submitted) or 'nothing'}"
        try:                                       # created, never written over: of two submits at once one stops here
            with open(marker, "x", encoding="utf-8") as handle:
                handle.write(mine)
        except FileExistsError:
            raise Failed(f"{key}: {marker} has appeared since this submit looked for it, so another submit is at work on "
                         f"{folder(key)} or was cut off there. This one sent nothing for it; {sent_so_far}. Look at "
                         "squeue before doing anything else") from None
        if os.path.lexists(ids):                   # another submit sent this run and finished while this one prepared
            release(marker, mine)
            raise Failed(f"{key}: {ids} has appeared since this submit looked for it, so another submit has sent this "
                         f"run. This one sent nothing for it; {sent_so_far}. Look at squeue before doing anything else")
        # from here the marker stays unless the chain ends well and both files are still this submit's own
        print(f"== {key}: {target}, time limit {limit}", flush=True)
        try:
            chain = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, text=True, bufsize=1)
        except OSError:                            # the chain did not start, so it sent nothing
            release(marker, mine)
            raise
        said, recorded, own = "", None, mine       # recorded: whether the .ids file is this submit's own
        for line in chain.stdout:
            print(line, end="", flush=True)
            said += line
            if mixing.jobs_in(said).get("ph", "").isdigit():
                if recorded is None:               # at once; created, never written over, as the marker is
                    try:
                        with open(ids, "x", encoding="utf-8") as handle:
                            handle.write(said)
                        recorded = True
                    except FileExistsError:        # another submit has sent this run too and recorded its own
                        recorded = False
                elif recorded:                     # and again with each line after it
                    ids.write_text(said, encoding="utf-8")
        status = chain.wait()
        jobs = mixing.jobs_in(said)
        sent = jobs.get("ph", "").isdigit()       # its .ids is kept even if the chain failed later, so ph is not sent twice
        if sent:
            submitted.append(f"{key} ph job {jobs['ph']}")
        clash = sent and not recorded             # another submit's .ids was there when this one came to create its own
        if clash:                                 # the one place a marker is written over: it then names the job
            own = (f"the submit of {began} sent ph job {jobs['ph']} for this run, which is in no .ids file: "
                   f"another submit had written {ids.name} first\n")
            marker.write_text(own, encoding="utf-8")
        behind = [jobs[step] for step in ("q2r", "matdyn", "report") if jobs.get(step, "").isdigit()]
        if behind:                                # they would run q2r.x and matdyn.x on one q-point
            cancelled = subprocess.run(["scancel"] + behind, env=env)
            if cancelled.returncode != 0:
                leave(marker, own, left)
                raise Failed(f"{key}: scancel {' '.join(behind)} ended with status {cancelled.returncode}; "
                             f"submitted: {', '.join(submitted)}. {marker} is left. Look at squeue before doing "
                             "anything else")
            print(f"{key}: cancelled the jobs queued behind ph: {' '.join(behind)}", flush=True)
        if status != 0 or not sent:               # sbatch may have taken a job whose number the chain never printed
            leave(marker, own, left)
            raise Failed(f"{key}: the chain ended with status {status}"
                         + ("" if sent else " and printed no ph job number")
                         + f"; submitted: {', '.join(submitted) or 'no ph job that this tool saw'}. {marker} is left: "
                         "what the chain sent is not known. Look at squeue before doing anything else")
        if clash:
            raise Failed(f"{key}: {ids} was written by another submit while this one sent the same run, so the run "
                         f"has been sent twice. This one's ph job {jobs['ph']} is in no .ids file: cancel it with "
                         f"scancel {jobs['ph']}. Submitted: {', '.join(submitted)}. {marker} is left and names that "
                         "job. Look at squeue before doing anything else")
        found = release(marker, mine)             # the chain ended well, and what it printed is all it sent
        if found == "other":
            raise Failed(f"{key}: {marker} no longer holds the line this submit wrote into it and no more "
                         f"({reads(marker)}): another submit has written there, and may have sent this run as well "
                         f"or left a job of it that no file names. This one's ph job {jobs['ph']} is the one in {ids}; "
                         f"submitted: {', '.join(submitted)}. {marker} is left. Look at squeue before doing anything "
                         "else")
        if found == "gone":                       # safe: .ids was created first, and a later submit stops at it
            print(f"{key}: note: {marker} was removed while this submit ran; the run is recorded in {ids}", flush=True)
        print(f"{key}: ph job {jobs['ph']} submitted, its job numbers kept in {ids}", flush=True)


def job_state(job):
    done = subprocess.run(["sacct", "-X", "-n", "-P", "-j", job, "--format=State,Elapsed,NodeList"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    lines = [line for line in done.stdout.splitlines() if line.strip()]
    if done.returncode != 0 or len(lines) != 1 or lines[0].count("|") != 2:
        raise Refused(f"sacct gave no single state for job {job} (status {done.returncode}); try again in a minute")
    state, elapsed, node = lines[0].split("|")
    return state.split()[0] if state.split() else "", elapsed.strip(), node.strip()


def jobs_logged(target):
    """The ph jobs that left a log in the folder's logs/ (<job name>-ph.<job>.out or .err, as the chain names them)."""
    logs = target / "logs"
    return {found.group(1) for found in map(join.PH_JOB_LOG.search, (path.name for path in logs.glob("*")))
            if found} if logs.is_dir() else set()


def setup_of(ph_out, vector):
    """(program, version, MPI processes, pools, threads per process) of the ph.out that ran this q-point."""
    state = join.q_point_state(ph_out, vector)
    threads = THREADS.search(join.text_of(ph_out))         # None: ph.out has no such line (a build without OpenMP)
    return state, (state["program"], state["version"], state["mpi_processes"], state["pools"],
                   int(threads.group(1)) if threads else None)


def started(ph_out):
    """The date and time ph.x prints as its start, for the reader to set beside sacct's; '' if it prints none."""
    found = STARTED.search(join.text_of(ph_out))
    return f"{found.group(1)} {found.group(2).replace(' ', '')}" if found else ""


def run_state(rtsc, key, wanted, vector, reference):
    """{'outcome': waiting, no evidence or done, ...} for one of the three runs."""
    label, _, tr2, alpha, _ = RUNS[key]
    base, target, ids = rtsc / mixing.name("base"), rtsc / folder(key), rtsc / f"{folder(key)}.ids"
    if not ids.is_file():
        raise Refused(f"{ids} is missing: the run {key!r} has not been submitted by this tool")
    job = mixing.jobs_in(ids.read_text(encoding="utf-8")).get("ph", "")
    if not job.isdigit():
        raise Refused(f"{ids} gives no ph job number")
    state, elapsed, node = job_state(job)
    row = {"key": key, "label": label, "job": job, "state": state, "elapsed": elapsed, "node": node}
    if state in mixing.WAITING:
        return dict(row, outcome="waiting")
    if state != "COMPLETED":
        return dict(row, outcome="no evidence", why=f"the job ended {state or 'in no state sacct names'}")
    try:
        mixing.check_same_ground(base, target, with_dyn0=True)
        if join.text_of(target / "run/ph.in") != wanted[key]:
            raise join.Refused(f"{target / 'run/ph.in'} is not the ph.in the run {key!r} needs")
        if job not in jobs_logged(target):
            raise join.Refused(f"{target / 'logs'} holds no log of job {job}, so nothing shows that the job ran there")
        dyn = target / "run" / f"{PREFIX}.dyn{N}"
        found = join.Q_IN_DYN.search(join.text_of(dyn))
        if found is None or not join.same_q(tuple(float(x) for x in found.groups()), vector):
            raise join.Refused(f"{dyn} is not for the q-vector {vector}")
        join.elph_files(target / "run", N, vector)
        ph_out = target / "run/ph.out"
        said, setup = setup_of(ph_out, vector)
        if said["pieces"]["kept"]:
            raise join.Refused(f"{ph_out} kept {said['pieces']['kept']} pieces from an earlier run")
        if setup != reference:
            raise join.Refused(f"{ph_out} gives the program, version, MPI processes, pools and threads per process as "
                               f"{setup}, and the two earlier runs as {reference}")
        for other in ("a", "d") + tuple(name for name in RUNS if name != key):
            others = rtsc / folder(other) / "run/ph.out"
            if others.is_file() and others.read_bytes() == ph_out.read_bytes():
                raise join.Refused(f"{ph_out} is byte for byte the ph.out of {folder(other)}; a run of its own prints "
                                   "its own start time, so this file was not written by this run")
        try:
            read = convergence.read(ph_out)
        except convergence.CannotRead as problem:
            raise join.Refused(str(problem))
        total, asked = convergence.totals(read), fortran(tr2)
        if read["starts"] != 1:
            raise join.Refused(f"{ph_out} holds {read['starts']} starts of ph.x, not one")
        if read["threshold"] is None or abs(read["threshold"] - asked) > 1e-6 * asked:
            raise join.Refused(f"{ph_out} gives its convergence threshold as {convergence.sci(read['threshold'])}, "
                               f"not {convergence.sci(asked)}")
        if total["converged"] != total["pieces"] or total["pieces"] != said["pieces"]["of"]:
            raise join.Refused(f"{ph_out}: {total['converged']} of {total['pieces']} pieces with iterations converged, "
                               f"and the q-point has {said['pieces']['of']}")
        lasts = [piece["last"] for piece in convergence.pieces_of(read)]
        if None in lasts:
            raise join.Refused(f"{ph_out}: {lasts.count(None)} of its pieces print no |ddv_scf|^2")
        if not max(lasts) <= asked:               # ph.x prints three decimals: a value just below can print as equal
            raise join.Refused(f"{ph_out}: a piece's last |ddv_scf|^2 is {convergence.sci(max(lasts))}, "
                               f"above {convergence.sci(asked)}")
        if set(read["alpha_mix"]) != {alpha}:
            raise join.Refused(f"{ph_out} prints alpha_mix as {sorted(read['alpha_mix'])}, not {alpha} alone")
    except join.Refused as problem:
        return dict(row, outcome="no evidence", why=str(problem))
    return dict(row, outcome="done", dyn=dyn, pieces=total["pieces"], iterations=total["iterations"],
                highest_last=total["highest_last"], asked=asked, alpha=alpha, started=started(ph_out))


def describe(row):
    head = f"{row['label']} ({folder(row['key'])}): job {row['job']} {row['state'] or '(no state)'}"
    if row["elapsed"]:
        head += f" after {row['elapsed']}"
    if row["outcome"] == "waiting":
        return head + ": waiting"
    if row["node"]:
        head += f" on {row['node']}"
    if row["outcome"] == "no evidence":
        return head + f": no evidence: {row['why']}"
    return (head + f"; ph.out says ph.x started {row['started'] or '(no start line)'}; {row['pieces']} pieces converged "
            f"in {row['iterations']} iterations; alpha_mix {row['alpha']:.3f}; highest last |ddv_scf|^2 "
            f"{convergence.sci(row['highest_last'])}, asked for {convergence.sci(row['asked'])}")


def difference(first, second):
    try:
        return compare.compare_q_point(first, second)
    except compare.CannotCompare as problem:
        raise Refused(str(problem))


def judged(name, result):
    """(within?, the line) for a comparison under the limit."""
    within = compare.verdict(result["worst_cm1"], compare.FREQUENCY_LIMIT_CM1) == "within"
    same = "; the two files are byte for byte the same" if result["identical_files"] else ""
    return within, (f"{name}: {result['modes']} modes; worst difference {result['worst_cm1']:.4f} cm-1 "
                    f"(limit {compare.FREQUENCY_LIMIT_CM1}): {'within' if within else 'OUTSIDE'}{same}")


def check(rtsc, modes):
    wanted = wanted_ph_in(rtsc)
    base, a, d = rtsc / mixing.name("base"), rtsc / folder("a") / "run", rtsc / folder("d") / "run"
    vector = join.q_vectors(base / "run" / f"{PREFIX}.dyn0")[N - 1]
    a_dyn, d_dyn = a / f"{PREFIX}.dyn{N}", d / f"{PREFIX}.dyn{N}"
    earlier = difference(a_dyn, d_dyn)
    if f"{earlier['worst_cm1']:.4f}" != EARLIER_WORST:
        raise Refused(f"{folder('a')} and {folder('d')} now differ by {earlier['worst_cm1']:.4f} cm-1 at their worst "
                      f"mode, not by the {EARLIER_WORST} of 2026-12-15: they are not the files these runs were set against")
    (_, reference), (_, other) = setup_of(a / "ph.out", vector), setup_of(d / "ph.out", vector)
    if reference != other:
        raise Refused(f"{folder('a')} and {folder('d')} give their program, version, MPI processes, pools and threads "
                      f"per process as {reference} and {other}")
    rows = {key: run_state(rtsc, key, wanted, vector, reference) for key in RUNS}
    for row in rows.values():
        print(describe(row))
    done = {key: row["dyn"] for key, row in rows.items() if row["outcome"] == "done"}
    print(judged(f"earlier pair, {folder('a')} against {folder('d')}", earlier)[1])
    repeats = closes = None
    tables = []
    if "r" in done:
        repeats, line = judged(f"repeat, {folder('r')} against {folder('d')}", difference(d_dyn, done["r"]))
        print(line)
        tables.append((d_dyn, done["r"]))
    if "td" in done and "ta" in done:
        closes, line = judged(f"tight pair, {folder('td')} against {folder('ta')}", difference(done["td"], done["ta"]))
        print(line)
        tables.append((done["td"], done["ta"]))
    for key, loose_dyn, name in (("td", d_dyn, folder("d")), ("ta", a_dyn, folder("a"))):
        if key in done:
            print(f"moved when the test was tightened, {folder(key)} against {name}: worst difference "
                  f"{difference(loose_dyn, done[key])['worst_cm1']:.4f} cm-1 (no limit applies)")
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
    repeat = (f"the unchanged run repeated {folder('d')} within {limit} cm-1" if repeats else
              f"the unchanged run moved by more than {limit} cm-1 from {folder('d')}")
    if closes:
        print(f"RESULT: CLOSES{' AND REPEATS' if repeats else ', DOES NOT REPEAT'}: at tr2_ph = {TIGHT} the two "
              f"mixings agree within {limit} cm-1, and {repeat}. No limit or rule is changed by this. "
              "The owner decides what follows")
        return 0 if repeats else 1
    print(f"RESULT: DOES NOT CLOSE, {'REPEATS' if repeats else 'DOES NOT REPEAT'}: at tr2_ph = {TIGHT} the two "
          f"mixings still differ by more than {limit} cm-1, and {repeat}. No limit or rule is changed by this. "
          "The owner decides what follows")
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
            submit(rtsc, args.dry_run)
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

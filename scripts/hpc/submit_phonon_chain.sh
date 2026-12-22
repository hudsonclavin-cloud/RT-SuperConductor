#!/usr/bin/env bash
# Run one candidate's phonon and electron-phonon package as a chain of six Slurm jobs:
#   dense ground state -> ground state -> phonons with electron-phonon coupling
#   -> force constants -> a2F and lambda -> report.
# The method is Quantum ESPRESSO's interpolated electron-phonon coupling (ph.x,
# q2r.x, matdyn.x). It uses no Wannier functions. Packages are made by
# scripts/prepare_phonon_candidate.py and live in data/benchmarks/candidates/.
#
# Run on the LOGIN node, with the QE environment's bin directory on PATH.
#
# Usage:
#   scripts/hpc/submit_phonon_chain.sh <package_dir> <run_dir> <partition> <qos> [ntasks]
#
# CHAIN_MODE=smoke (default) applies the package's smoke-edits.tsv to the copies
# in <run_dir>: coarse meshes that run every program quickly and check the setup,
# not the physics. CHAIN_MODE=full runs the package unchanged.
#
# The other switches work as in submit_epw_chain.sh: DRY_RUN=1 prints the sbatch
# commands; LAUNCHER="mpirun -np 8" replaces srun; PH_TIME overrides the phonon
# job's time limit; START_AT=<step> resumes an existing run directory at
# scf-fit, scf, ph, q2r, matdyn or report; LOCAL=1 runs the steps in order with
# mpirun and no scheduler (a personal machine only, never a Hazel login node).
#
# MEM=16G adds --mem=16G to every job (Slurm's default memory is used if unset).
#
# CONSTRAINT=<feature> adds --constraint=<feature> to every job, so that each runs only
# on nodes that sinfo lists with that feature (one partition can hold several node
# types). Unset, a job takes any node of the partition, as before.
#
# Every job runs with OMP_NUM_THREADS=1, one OpenMP thread per MPI rank, because the
# QE build uses both MPI and OpenMP and a job can otherwise start as many threads per
# rank as the node has cores, which slows it and makes every time estimate optimistic
# (docs/hazel-candidates.md, "Raised, not fixed here" under the LiRuN package).
# OMP_THREADS=<n> overrides it. The shell's own OMP_NUM_THREADS is ignored on purpose:
# a site module may set it for other work.
#
# NK=<n> runs pw.x and ph.x with -nk <n> k-point pools (n must divide ntasks). Unset,
# they run in one pool, as before. More pools scale better over k-points but each pool
# holds its own copy of the wavefunctions, so memory per node grows with n.
#
# chain.conf may also set FIT_TIME, SCF_TIME and SMOKE_PH_TIME (defaults 01:50:00,
# 01:00:00 and 01:50:00) for packages too large for the defaults. The same names
# set in the environment win over chain.conf, as PH_TIME does for the phonon job.
#
# Only scf_fit.in may set la2F. A coarse scf.in that sets it overwrites the fit
# mesh's <prefix>.a2Fsave, and ph.x then takes the coupling from the coarse mesh
# without any error (docs/hazel-candidates.md, correction of 2026-11-29). So the
# chain refuses (exit 7) inputs that get this wrong: the package's, the run
# directory's copies after the smoke edits, and on a resume at scf or later (the
# fit run has then written the file) an a2Fsave that does not hold the fit mesh.
# An a2Fsave that is missing or cannot be read, or a scf_fit.in whose mesh cannot
# be read, is refused in the same way, because the chain then cannot tell which
# mesh the coupling used. At scf and ph there is no way round that: ph.x reads
# the file. At q2r, matdyn or report, ALLOW_UNVERIFIED=1 lets the steps run, and
# the report then calls the coupling unverified. A fresh start (no START_AT) into
# a run directory that already holds an earlier run's tmp/ or elph_dir/ is
# refused (exit 8): ph.x's recover would reuse its results.
#
# A run directory made by scripts/join_phonon_q_points.py (it holds JOIN.json) has
# its phonon results from other folders, one per q-point. Only q2r, matdyn and
# report run in it. START_AT=scf or ph is refused there (exit 9): pw.x or ph.x
# would write over what was joined.
#
# ph.in sets recover = .true., so a phonon job that hits its time limit, or is
# preempted on partner nodes, can be resubmitted with START_AT=ph and continues
# where it stopped.
set -euo pipefail

usage="usage: submit_phonon_chain.sh <package_dir> <run_dir> <partition> <qos> [ntasks]"
package="${1:?$usage}"
run_dir="${2:?$usage}"
partition="${3:?partition required (see docs/hazel-runbook.md, section 3)}"
qos="${4:?qos required}"
ntasks="${5:-16}"
# Same rule as OMP_THREADS and NK below: bash arithmetic reads 08 as octal and wraps past 2^64.
case "$ntasks" in ''|*[!0-9]*|0*) echo "ntasks must be a positive integer without a leading zero, not '$ntasks'" >&2; exit 2 ;; esac
[ "${#ntasks}" -le 4 ] || { echo "ntasks is too large: '$ntasks'" >&2; exit 2; }
repo_root="$(cd "$(dirname "$0")/../.." && pwd)"
[ -f "$package/chain.conf" ] || { echo "not a candidate package (no chain.conf): $package" >&2; exit 2; }
package="$(cd "$package" && pwd)"
FULL_PH_TIME="24:00:00"
env_fit_time="${FIT_TIME:-}" env_scf_time="${SCF_TIME:-}" env_smoke_ph_time="${SMOKE_PH_TIME:-}"
FIT_TIME="01:50:00"
SCF_TIME="01:00:00"
SMOKE_PH_TIME="01:50:00"
# shellcheck source=/dev/null
. "$package/chain.conf"
FIT_TIME="${env_fit_time:-$FIT_TIME}" SCF_TIME="${env_scf_time:-$SCF_TIME}"
SMOKE_PH_TIME="${env_smoke_ph_time:-$SMOKE_PH_TIME}"
: "${CHAIN_NAME:?chain.conf must set CHAIN_NAME}" "${PREFIX:?chain.conf must set PREFIX}"
: "${RUN_DIR:?chain.conf must set RUN_DIR}" "${COPY_ITEMS:?chain.conf must set COPY_ITEMS}"
dry_run="${DRY_RUN:-0}"
local_run="${LOCAL:-0}"
mode="${CHAIN_MODE:-smoke}"
case "$mode" in
  smoke) ph_time="${PH_TIME:-$SMOKE_PH_TIME}" ;;
  full)  ph_time="${PH_TIME:-$FULL_PH_TIME}" ;;
  *) echo "CHAIN_MODE must be smoke or full, not '$mode'" >&2; exit 2 ;;
esac
if [ "$local_run" = 1 ]; then
  launcher="${LAUNCHER:-mpirun -np $ntasks}"
else
  launcher="${LAUNCHER:-srun}"
fi
omp_threads="${OMP_THREADS:-1}"
# A positive integer of at most four digits with no leading zero: bash reads 08 as octal.
case "$omp_threads" in ''|*[!0-9]*|0*) echo "OMP_THREADS must be a positive integer without a leading zero, not '$omp_threads'" >&2; exit 2 ;; esac
[ "${#omp_threads}" -le 4 ] || { echo "OMP_THREADS is too large: '$omp_threads'" >&2; exit 2; }
export OMP_NUM_THREADS="$omp_threads"
pool_flag=""
if [ -n "${NK:-}" ]; then
  case "$NK" in *[!0-9]*|0*) echo "NK must be a positive integer without a leading zero, not '$NK'" >&2; exit 2 ;; esac
  [ "${#NK}" -le 4 ] || { echo "NK is too large: '$NK'" >&2; exit 2; }
  # Checked against the task count, not the rank count of a custom LAUNCHER, which is not parsed.
  [ $((ntasks % NK)) -eq 0 ] || { echo "NK=$NK must divide the number of tasks ($ntasks)" >&2; exit 2; }
  pool_flag=" -nk $NK"
fi

# A package that failed its stability pre-check carries PRECHECK_FAILED.txt
# (docs/hazel-candidates.md). A full run of it is refused unless ALLOW_FAILED=1.
if [ -f "$package/PRECHECK_FAILED.txt" ]; then
  if [ "$mode" = full ] && [ "${ALLOW_FAILED:-0}" != 1 ]; then
    echo "refusing: this candidate failed its stability pre-check:" >&2
    sed 's/^/  /' "$package/PRECHECK_FAILED.txt" >&2
    echo "set ALLOW_FAILED=1 to run it anyway" >&2
    exit 6
  fi
  echo "note: this candidate failed its stability pre-check (see PRECHECK_FAILED.txt)" >&2
fi

# True if a pw.x input sets la2F to true in any spelling a namelist reads as true
# (.true., .t., T, true), also after a comma on a shared line; ! comments are ignored.
la2f_true() { sed 's/!.*//' "$1" | grep -qiE '(^|[,[:space:]])la2f[[:space:]]*=[[:space:]]*\.?t'; }
check_la2f() {  # check_la2f <folder holding scf.in and scf_fit.in>
  if la2f_true "$1/scf.in"; then
    echo "refusing: $1/scf.in sets la2F, which would overwrite the fit mesh's $PREFIX.a2Fsave;" >&2
    echo "  only scf_fit.in may set it (docs/hazel-candidates.md, correction of 2026-11-29)" >&2
    exit 7
  fi
  la2f_true "$1/scf_fit.in" || {
    echo "refusing: $1/scf_fit.in must set la2F = .true. for the interpolated coupling" >&2; exit 7; }
}

case "$run_dir" in
  "$HOME"|"$HOME"/*) echo "refusing: run_dir is under \$HOME; use the work area" >&2; exit 3 ;;
esac
for exe in pw.x ph.x q2r.x matdyn.x python3; do
  command -v "$exe" >/dev/null || [ "$dry_run" = 1 ] || { echo "$exe not on PATH; activate the QE environment first" >&2; exit 2; }
done

steps=(scf-fit scf ph q2r matdyn report)
start_at="${START_AT:-scf-fit}"
case " ${steps[*]} " in
  *" $start_at "*) ;;
  *) echo "START_AT must be one of: ${steps[*]}" >&2; exit 2 ;;
esac

if [ "$start_at" != scf-fit ]; then
  [ -d "$run_dir/$RUN_DIR" ] || { echo "START_AT=$start_at needs an existing run directory: $run_dir" >&2; exit 2; }
  if [ -e "$run_dir/JOIN.json" ]; then
    case "$start_at" in
      q2r|matdyn|report) ;;
      *) echo "refusing: $run_dir was joined from other runs (JOIN.json), and START_AT=$start_at would write over them." >&2
         echo "  Only q2r, matdyn and report run in a joined folder." >&2
         exit 9 ;;
    esac
  fi
  echo "resuming at $start_at; inputs in $run_dir are left as they are" >&2
else
  check_la2f "$package/$RUN_DIR"
  for stale in tmp elph_dir; do
    if [ -e "$run_dir/$RUN_DIR/$stale" ]; then
      echo "refusing: $run_dir already holds an earlier run ($RUN_DIR/$stale)." >&2
      echo "  Use a new run_dir, or START_AT to resume that run." >&2
      exit 8
    fi
  done
  mkdir -p "$run_dir"
  for item in $COPY_ITEMS; do
    cp -r "$package/$item" "$run_dir/"
  done
  cp "$package/package.json" "$run_dir/"
  mkdir -p "$run_dir/logs"
  swap() {  # swap <file> <old> <new>: one exact replacement, or stop
    local file="$1" old="$2" new="$3" count
    count="$(grep -cF -- "$old" "$file" || true)"
    [ "$count" = 1 ] || { echo "smoke edit failed: expected one '$old' in $file, found $count" >&2; exit 5; }
    python3 - "$file" "$old" "$new" <<'PY'
import sys
path, old, new = sys.argv[1:4]
text = open(path, encoding="utf-8").read()
open(path, "w", encoding="utf-8").write(text.replace(old, new))
PY
    echo "$file: '$old' -> '$new'" >> "$run_dir/CHAIN_MODE.txt"
  }
  echo "mode=$mode" > "$run_dir/CHAIN_MODE.txt"
  if [ "$mode" = smoke ]; then
    while IFS=$'\t' read -r edit_file edit_old edit_new; do
      case "$edit_file" in ""|"#"*) continue ;; esac
      swap "$run_dir/$edit_file" "$edit_old" "$edit_new"
    done < "$package/smoke-edits.tsv"
  fi
fi
# The files that will run: the copies after the smoke edits, or a resumed run's own inputs.
check_la2f "$run_dir/$RUN_DIR"
case "$start_at" in
  scf|ph|q2r|matdyn|report)  # the fit run is done: its a2Fsave must be there and hold the fit mesh
    python3 - "$repo_root/scripts" "$run_dir/$RUN_DIR" "$PREFIX" "$start_at" "${ALLOW_UNVERIFIED:-0}" <<'PY' || exit 7
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import phonon_chain_report as report
prefix, start_at, allowed = sys.argv[3], sys.argv[4], sys.argv[5] == "1"
check = report.fit_mesh_check(Path(sys.argv[2]), prefix)
if check["matches"] is False:
    sys.exit(f"refusing: tmp/{prefix}.a2Fsave holds the mesh {check['a2fsave_mesh']}, not the fit mesh "
             f"{check['scf_fit_mesh']}; start again in a new run_dir")
if check["matches"] is None:   # one of the two could not be read, so the mesh the coupling used is not known
    unread = [what for what, mesh in ((f"tmp/{prefix}.a2Fsave is missing or its mesh cannot be read", check["a2fsave_mesh"]),
                                      ("the mesh in scf_fit.in cannot be read", check["scf_fit_mesh"])) if mesh is None]
    cannot = f"cannot check that tmp/{prefix}.a2Fsave holds the fit mesh ({'; '.join(unread)})"
    if start_at in ("scf", "ph"):
        sys.exit(f"refusing: {cannot}, and ph.x reads the coupling's dense eigenvalues from that file; "
                 "start again in a new run_dir")
    if not allowed:
        sys.exit(f"refusing: {cannot}, so the report would call the coupling unverified; put the file from this "
                 f"run's fit step back, or set ALLOW_UNVERIFIED=1 to run {start_at} and the later steps anyway")
    print(f"note: {cannot}; the report will call the coupling unverified (ALLOW_UNVERIFIED=1)", file=sys.stderr)
PY
    ;;
esac
"$repo_root/scripts/hpc/stage_inputs.sh" "$run_dir/$RUN_DIR" scf_fit scf ph q2r matdyn

previous=""
started=0
submit() {  # submit <name> <ntasks> <time> <command>
  local name="$1" n="$2" time="$3" cmd="$4"
  [ "$name" = "$start_at" ] && started=1
  [ "$started" = 1 ] || { echo "$name skipped (START_AT=$start_at)"; return 0; }
  local dep=()
  [ -n "$previous" ] && dep=(--dependency="afterok:$previous")
  local args=(--parsable --job-name="rtsc-$CHAIN_NAME-$name" --partition="$partition" --qos="$qos"
              --nodes=1 --ntasks="$n" --time="$time" --chdir="$run_dir/$RUN_DIR"
              --export="ALL,OMP_NUM_THREADS=$omp_threads"
              --output="$run_dir/logs/%x.%j.out" --error="$run_dir/logs/%x.%j.err" "${dep[@]}")
  [ -n "${MEM:-}" ] && args+=(--mem="$MEM")
  [ -n "${CONSTRAINT:-}" ] && args+=(--constraint="$CONSTRAINT")
  cmd="${cmd//srun /$launcher }"
  if [ "$local_run" = 1 ]; then
    if [ "$dry_run" = 1 ]; then
      echo "(cd $run_dir/$RUN_DIR && $cmd)" >&2
    else
      local began=$SECONDS
      ( cd "$run_dir/$RUN_DIR" && bash -euo pipefail -c "$cmd" ) \
        > "$run_dir/logs/rtsc-$CHAIN_NAME-$name.local.out" 2> "$run_dir/logs/rtsc-$CHAIN_NAME-$name.local.err" \
        || { echo "$name FAILED; see $run_dir/logs/rtsc-$CHAIN_NAME-$name.local.err" >&2; exit 4; }
      echo "$name finished in $((SECONDS - began)) s" >&2
    fi
    previous="local-$name"
  elif [ "$dry_run" = 1 ]; then
    echo "sbatch ${args[*]} --wrap=\"$cmd\"" >&2
    previous="dry-$name"
  else
    previous="$(sbatch "${args[@]}" --wrap="$cmd")"
  fi
  echo "$name $previous"
}

submit scf-fit "$ntasks" "$FIT_TIME" "srun pw.x$pool_flag -in scf_fit.in > scf_fit.out"
submit scf     "$ntasks" "$SCF_TIME" "srun pw.x$pool_flag -in scf.in > scf.out"
submit ph      "$ntasks" "$ph_time" "srun ph.x$pool_flag -in ph.in > ph.out"
submit q2r     1         00:20:00 "q2r.x -in q2r.in > q2r.out"
submit matdyn  1         00:50:00 "matdyn.x -in matdyn.in > matdyn.out"
submit report  1         00:05:00 "python3 $repo_root/scripts/phonon_chain_report.py . > report.json"

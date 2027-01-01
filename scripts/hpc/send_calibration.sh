#!/bin/bash
# Send the eight-compound calibration panel (docs/calibration-panel.md) to Hazel, with the settings of the candidate
# sweep of 2026-12-27. Run it on the login node, inside the clone, with the QE environment first on PATH.
#
#   scripts/hpc/send_calibration.sh <folder>       shows what would be sent, sends nothing
#   scripts/hpc/send_calibration.sh <folder> go    sends it; sent again, it skips every compound that has a run folder
#   scripts/hpc/send_calibration.sh <folder> resume <name>    goes on with a phonon step that ended early, once
#
# Each compound is one chain of six jobs in <folder>/<name>. The job numbers go to <folder>/ids/<name>.
set -u
names="zrsbru liga2rh liga2ir ligepd2 ysn3 zrs tialpt ti2ga"
case "$#:${2:-}" in
  1:|2:go) ;;
  3:resume) case " $names " in *" $3 "*) ;; *) echo "STOP: $3 is not one of: $names" >&2; exit 2 ;; esac ;;
  *) echo "usage: send_calibration.sh <folder> [go | resume <name>]" >&2; exit 2 ;;
esac
repo=$(cd "$(dirname "$0")/../.." && pwd)
case "$1" in /*) out=$1 ;; *) echo "STOP: give the folder's full path" >&2; exit 2 ;; esac
case "$out/" in "$repo"/*) echo "STOP: the runs must not go inside the repository" >&2; exit 2 ;; esac
for x in pw.x ph.x q2r.x matdyn.x mpirun sbatch; do
  command -v $x > /dev/null || { echo "STOP: $x is not on PATH; run the setup line first" >&2; exit 2; }
done
umask 077; mkdir -p "$out/ids" || exit 2
if [ $# -gt 1 ]; then   # one sender at a time: mkdir succeeds for one of two started together
  mkdir "$out/sending" 2> /dev/null || { echo "STOP: $out/sending is there, so another send is running or one was cut off;" \
    "look at squeue before you remove that folder" >&2; exit 2; }
  trap 'rmdir "$out/sending"' EXIT
fi
# Only the settings below reach the chain: whatever else it or sbatch would read from this shell is cleared.
unset START_AT LOCAL MEM ALLOW_FAILED ALLOW_UNVERIFIED OMP_THREADS SMOKE_PH_TIME DRY_RUN BASH_ENV "${!SBATCH_@}"
export CHAIN_MODE=full NK=4 PH_TIME=96:00:00 FIT_TIME=08:00:00 SCF_TIME=04:00:00 LAUNCHER="mpirun -np 16" CONSTRAINT=cascadelake
chain() { bash "$repo/scripts/hpc/submit_phonon_chain.sh" "$repo/data/benchmarks/calibration/$1" "$2" compute normal 16; }
if [ "${2:-}" = resume ]; then
  ids="$out/ids/$3"; ph=$(awk '$1=="ph"{print $2}' "$ids" 2> /dev/null)
  [ -n "$ph" ] || { echo "STOP: no phonon job is recorded for $3" >&2; exit 1; }
  [ ! -e "$ids.resume" ] || { echo "STOP: a resume of $3 was tried before, and the rule allows one; if that one sent" \
    "nothing, look at $ids.resume and squeue first" >&2; exit 1; }
  grep -qs "JOB DONE" "$out/$3/run/scf.out" && [ -s "$out/$3/run/ph.out" ] || {
    echo "STOP: $3 has no finished ground state or its phonon step never began, so there is nothing to resume" >&2; exit 1; }
  state=$(sacct -X -n -j "$ph" -o State%20 | awk 'NR==1{print $1}')
  case "$state" in
    TIMEOUT|FAILED|NODE_FAIL|OUT_OF_MEMORY|CANCELLED*) ;;
    COMPLETED) ! grep -q "JOB DONE" "$out/$3/run/ph.out" || { echo "STOP: the phonon step of $3 finished" >&2; exit 1; } ;;
    *) echo "STOP: the phonon job of $3 is ${state:-unknown to sacct}, which is not a job that ended early" >&2; exit 1 ;;
  esac
  scancel $(awk '$1=="q2r"||$1=="matdyn"||$1=="report"{print $2}' "$ids")   # they wait for the job that ended early
  cp "$out/$3/run/ph.out" "$out/$3/run/ph.out.first"
  START_AT=ph chain "$3" "$out/$3" > "$ids.resume"; rc=$?; cat "$ids.resume"; exit $rc
fi
bad=0
for n in $names; do
  if [ -e "$out/$n" ]; then
    k=$(grep -cE ' [0-9]+$' "$out/ids/$n" 2> /dev/null)
    echo "$n: sent before, ${k:-0} of 6 jobs"; [ "${k:-0}" = 6 ] || bad=1
  elif [ "${2:-}" = go ]; then
    chain "$n" "$out/$n" > "$out/ids/$n" 2> "$out/ids/$n.err"; rc=$?
    k=$(grep -cE ' [0-9]+$' "$out/ids/$n"); echo "$n: $k of 6 jobs sent, phonon job $(awk '$1=="ph"{print $2}' "$out/ids/$n")"
    [ $rc = 0 ] && [ "$k" = 6 ] || { tail -n 3 "$out/ids/$n.err"; bad=1; }
  else
    t=$(mktemp -d "$out/dry.XXXXXX") || exit 2
    DRY_RUN=1 chain "$n" "$t/x" > "$t/out" 2> "$t/err"; rc=$?
    if [ $rc = 0 ] && [ "$(grep -c '^sbatch' "$t/err")" = 6 ]; then echo "$n: ready, 6 jobs"
    else echo "$n: NOT READY"; tail -n 3 "$t/err"; bad=1; fi
    rm -rf "$t"
  fi
done
if [ $bad = 0 ]; then echo "all fine"; else echo "SOMETHING WAS SKIPPED OR FAILED: see the lines above"; fi
exit $bad

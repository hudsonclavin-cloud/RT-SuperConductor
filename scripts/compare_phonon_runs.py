#!/usr/bin/env python3
"""Compare two phonon runs of the same calculation under limits that were fixed before the result.

    python3 scripts/compare_phonon_runs.py <run_a>/run <run_b>/run     # two finished chains
    python3 scripts/compare_phonon_runs.py --dyn <a>.dynN <b>.dynN      # the frequencies of one q-point only

The measure is the one in docs/hazel-candidates.md ("`decider`'s advice (2026-12-11), and what was changed in it"):
lambda and omega_log agree within 0.5 % at every broadening, and the frequencies agree within 0.1 cm-1. The three
whole-crystal translations at the zone centre are left out of that and printed with no limit on them: they show how
nearly the acoustic sum rule is met, not whether two runs agree. The frequencies of every q-point are compared, so
for two joins that share the files of some q-points those q-points differ by nothing. A line for two files that are
byte for byte the same says "the same file in both runs, so this line tests nothing" in place of a verdict, because
a file compared with a copy of itself cannot disagree (until 2026-12-14 it said "within; the two files are
identical", which read as a result).

A relative difference is taken against the smaller of the two values, the strictest reading of "within 0.5 %". A
difference equal to its limit is within it; the comparison allows one part in a thousand million for rounding in
the arithmetic, so that two printed values exactly 0.5 % apart are not thrown out by it.

It prints differences only: never lambda, omega_log or a frequency, apart from those translations. Two runs can so
be judged to agree before anyone has read their lambda.

Exit status: 0 within the limits; 1 outside them; 2 the two could not be compared (a file missing or unreadable,
a run folder without exactly one <prefix>.dyn0, different q-points or broadenings, a different number of q-points
or of modes, the same folder or file given twice, or a zone-centre file in which it does not find exactly three
translations) or the command line could not be read; 3 this tool itself failed in a way it could catch, which is
no verdict. A verdict is the last line, which begins "RESULT:", together with the status. A run that prints no
such line gives no verdict, whatever its status (seen with the output closed, with a closed pipe and with --help).
The limits are constants on purpose: they are not changed after a result (same section).

Standard library only, like scripts/phonon_chain_report.py, whose readers it uses.
"""
import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import phonon_chain_report as report  # noqa: E402

LAMBDA_REL_LIMIT = 0.005
OMEGA_LOG_REL_LIMIT = 0.005
FREQUENCY_LIMIT_CM1 = 0.1
ROUNDING = 1e-9                    # relative slack on a limit, for floating-point arithmetic only
SAME_Q = 2e-6                      # two q-vectors printed with six or more decimals are the same within this
SAME_FILE = "the same file in both runs, so this line tests nothing"


class CannotCompare(Exception):
    """The two runs cannot be put side by side. This is not a verdict on either of them."""


def relative_difference(a, b):
    """|a - b| over the smaller magnitude: zero for equal values, infinite if only one of them is zero."""
    if a == b:
        return 0.0
    smaller = min(abs(a), abs(b))
    return float("inf") if smaller == 0 else abs(a - b) / smaller


def read(path):
    if not path.is_file():
        raise CannotCompare(f"{path} is not a file")
    return path.read_text(encoding="utf-8", errors="replace")


def q_point(path):
    """One .dyn file: its q-vector, the zone-centre translations and the other frequencies in rising order."""
    text = read(path)
    vector = report.Q_POINT.search(text)
    found = report.modes(text)
    if vector is None or not found:
        raise CannotCompare(f"no q-point or no modes could be read from {path}")
    translations = [item["cm1"] for item in found if item["translation"]]
    at_gamma = found[0]["at_gamma"]
    if at_gamma and len(translations) != 3:
        raise CannotCompare(f"{path} is a zone-centre file in which {len(translations)} translations were found, not three")
    return {"q": tuple(float(x) for x in vector.groups()), "at_gamma": at_gamma, "translations": translations,
            "frequencies": sorted(item["cm1"] for item in found if not item["translation"]),
            "bytes": path.read_bytes()}


def compare_q_point(path_a, path_b):
    a, b = q_point(path_a), q_point(path_b)
    if any(abs(x - y) > SAME_Q for x, y in zip(a["q"], b["q"])):
        raise CannotCompare(f"{path_a} and {path_b} are for different q-points: {a['q']} and {b['q']}")
    if len(a["frequencies"]) != len(b["frequencies"]):
        raise CannotCompare(f"{path_a} has {len(a['frequencies'])} modes besides translations and {path_b} has "
                            f"{len(b['frequencies'])}")
    worst = max([abs(x - y) for x, y in zip(a["frequencies"], b["frequencies"])] or [0.0])
    return {"modes": len(a["frequencies"]), "worst_cm1": worst, "identical_files": a["bytes"] == b["bytes"],
            "translations": (a["translations"], b["translations"]) if a["at_gamma"] else None}


def q_point_files(run):
    """{N: path of <prefix>.dynN} for every q-point that <prefix>.dyn0 counts."""
    zero = sorted(run.glob("*.dyn0"))
    if len(zero) != 1:
        raise CannotCompare(f"expected one <prefix>.dyn0 in {run}, found {len(zero)}")
    prefix = zero[0].name[:-len(".dyn0")]
    lines = read(zero[0]).splitlines()
    try:
        count = int(lines[1].split()[0])
    except (IndexError, ValueError):
        raise CannotCompare(f"the number of q-points could not be read from {zero[0]}")
    files = {n: run / f"{prefix}.dyn{n}" for n in range(1, count + 1)}
    missing = [path.name for path in files.values() if not path.is_file()]
    if missing:
        raise CannotCompare(f"{run} lacks {', '.join(missing)}")
    return files


def lambda_rows(run):
    path = run / "lambda"
    text = read(path)
    rows = report.lambda_table(text)
    printed = sum(1 for line in text.splitlines() if "Broadening" in line)
    if not rows or len(rows) != printed:
        raise CannotCompare(f"{len(rows)} of the {printed} broadenings in {path} could be read")
    return rows, path.read_bytes()


def compare_couplings(run_a, run_b):
    (rows_a, bytes_a), (rows_b, bytes_b) = lambda_rows(run_a), lambda_rows(run_b)
    widths_a, widths_b = [row["broadening_ry"] for row in rows_a], [row["broadening_ry"] for row in rows_b]
    if widths_a != widths_b:
        raise CannotCompare(f"the broadenings differ: {widths_a} in {run_a} and {widths_b} in {run_b}")
    out = {"broadenings": len(rows_a), "identical_files": bytes_a == bytes_b}
    for name, key in (("lambda", "lambda"), ("omega_log", "omega_log_k")):
        differences = [relative_difference(a[key], b[key]) for a, b in zip(rows_a, rows_b)]
        worst = max(differences)
        out[name] = {"worst": worst, "at_ry": widths_a[differences.index(worst)]}
    return out


def verdict(value, limit):
    return "within" if value <= limit * (1 + ROUNDING) else "OUTSIDE"


def describe_q_point(label, result):
    if result["identical_files"]:
        print(f"{label}: {result['modes']} modes; {SAME_FILE}")
        return True
    if result["modes"] == 0:
        print(f"{label}: no modes besides the three translations")
        return True
    state = verdict(result["worst_cm1"], FREQUENCY_LIMIT_CM1)
    print(f"{label}: {result['modes']} modes; worst difference {result['worst_cm1']:.4f} cm-1 "
          f"(limit {FREQUENCY_LIMIT_CM1}): {state}")
    return state == "within"


def describe_translations(result):
    if result["translations"]:
        first, second = (", ".join(f"{value:.4f}" for value in values) for values in result["translations"])
        print(f"zone-centre translations in cm-1, printed with no limit on them: first {first}; second {second}")


def compare_runs(run_a, run_b):
    if run_a.resolve() == run_b.resolve():
        raise CannotCompare("the same folder was given twice")
    files_a, files_b = q_point_files(run_a), q_point_files(run_b)
    if sorted(files_a) != sorted(files_b):
        raise CannotCompare(f"{run_a} has {len(files_a)} q-points and {run_b} has {len(files_b)}")
    couplings = compare_couplings(run_a, run_b)
    results = {n: compare_q_point(files_a[n], files_b[n]) for n in sorted(files_a)}   # read everything before printing
    ok = True
    for name, limit in (("lambda", LAMBDA_REL_LIMIT), ("omega_log", OMEGA_LOG_REL_LIMIT)):
        if couplings["identical_files"]:
            print(f"{name}: {couplings['broadenings']} broadenings; {SAME_FILE}")
            continue
        state = verdict(couplings[name]["worst"], limit)
        ok &= state == "within"
        print(f"{name}: {couplings['broadenings']} broadenings; worst relative difference "
              f"{couplings[name]['worst']:.2e}, at {couplings[name]['at_ry']:.3f} Ry (limit {limit}): {state}")
    for n, result in results.items():
        ok &= describe_q_point(f"q-point {n}", result)
    for result in results.values():
        describe_translations(result)
    return ok


def main(argv=None):
    parser = argparse.ArgumentParser(description="Compare two phonon runs under limits fixed before the result.")
    parser.add_argument("--dyn", action="store_true", help="the two paths are .dyn files of one q-point; "
                        "only its frequencies are compared")
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.dyn:
            if args.first.resolve() == args.second.resolve():
                raise CannotCompare("the same file was given twice")
            result = compare_q_point(args.first, args.second)
            ok = describe_q_point("frequencies", result)
            describe_translations(result)
            scope = " (the frequencies of one q-point only; lambda and omega_log were not compared)"
        else:
            ok = compare_runs(args.first, args.second)
            scope = ""
    except (CannotCompare, OSError) as problem:      # OSError: a file that is there and cannot be opened
        print(f"RESULT: could not compare: {problem}")
        return 2
    print(f"RESULT: {'within the limits' if ok else 'OUTSIDE the limits'}{scope}")
    return 0 if ok else 1


def run(argv=None):
    """main(), with a fault of this tool kept apart from a verdict: it ends with 3, never with the 1 of "outside"."""
    try:
        return main(argv)
    except Exception:      # noqa: BLE001 - whatever went wrong here says nothing about the two runs
        traceback.print_exc()
        print("RESULT: no verdict: the comparison tool itself failed (see the traceback)")
        return 3


if __name__ == "__main__":
    sys.exit(run())

#!/usr/bin/env python3
"""List the frequencies of one q-point from two runs side by side, mode by mode, with how far each moved.

    python3 scripts/phonon_mode_table.py <first>.dynN <second>.dynN

It reads the two files with the reader of scripts/compare_phonon_runs.py and pairs the modes as that tool does:
each file's frequencies in rising order, first with first. Where two modes change places between the runs the
pairing is therefore not mode for mode, and the line under the table says so. The three whole-crystal
translations of a zone-centre file are listed apart and are not counted.

It gives no verdict. A verdict under the limit that was fixed before the result comes from
scripts/compare_phonon_runs.py --dyn, which prints differences only. This tool prints the frequencies
themselves, so for a candidate compound its output is a result and stays where AGENTS.md keeps such results.

Exit status: 0 the table was printed; 2 the two files could not be put side by side (the message says why) or
the command line could not be read; 3 this tool itself failed.

Standard library only.
"""
import argparse
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare_phonon_runs as compare  # noqa: E402


def rows(path_a, path_b):
    """[(mode number, first, second, second - first)] in rising order, and the two lists of translations."""
    a, b = compare.q_point(path_a), compare.q_point(path_b)
    if any(abs(x - y) > compare.SAME_Q for x, y in zip(a["q"], b["q"])):
        raise compare.CannotCompare(f"{path_a} and {path_b} are for different q-points: {a['q']} and {b['q']}")
    if len(a["frequencies"]) != len(b["frequencies"]):
        raise compare.CannotCompare(f"{path_a} has {len(a['frequencies'])} modes besides translations and {path_b} "
                                    f"has {len(b['frequencies'])}")
    paired = [(n, x, y, y - x) for n, (x, y) in enumerate(zip(a["frequencies"], b["frequencies"]), start=1)]
    return paired, (a["translations"], b["translations"]), a["q"]


def summary(paired):
    moved = [abs(d) for _, _, _, d in paired]
    over = sum(compare.verdict(m, compare.FREQUENCY_LIMIT_CM1) == "OUTSIDE" for m in moved)
    return {"modes": len(paired), "over": over, "worst": max(moved or [0.0]),
            "mean": sum(d for _, _, _, d in paired) / len(paired) if paired else 0.0}


def table(path_a, path_b):
    paired, translations, q = rows(path_a, path_b)
    limit = compare.FREQUENCY_LIMIT_CM1
    lines = ["q = " + " ".join(f"{x:.7f}" for x in q) + f"; first: {path_a}; second: {path_b}",
             " mode      first     second      moved   (cm-1)"]
    for n, x, y, d in paired:
        flag = f"  <-- over {limit}" if compare.verdict(abs(d), limit) == "OUTSIDE" else ""
        lines.append(f" {n:4d}  {x:9.4f}  {y:9.4f}  {d:+9.4f}{flag}")
    found = summary(paired)
    lines.append(f"{found['modes']} modes paired in rising order; {found['over']} moved by more than {limit} cm-1; "
                 f"largest move {found['worst']:.4f} cm-1; mean move {found['mean']:+.4f} cm-1")
    lines.append("Modes are paired by rising frequency, so where two modes change places between the runs a line "
                 "does not follow one mode. This table is no verdict.")
    if translations[0] or translations[1]:
        first, second = (", ".join(f"{value:.4f}" for value in values) for values in translations)
        lines.append(f"zone-centre translations, not counted above: first {first}; second {second}")
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description="The frequencies of one q-point from two runs, mode by mode.")
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.first.resolve() == args.second.resolve():
            raise compare.CannotCompare("the same file was given twice")
        lines = table(args.first, args.second)
    except (compare.CannotCompare, OSError) as problem:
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

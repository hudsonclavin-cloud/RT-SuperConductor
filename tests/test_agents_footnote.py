"""The footnote of past failures in AGENTS.md keeps its shape (owner's instruction of 2026-12-05).

This guards against honest mistakes, not against someone hiding an entry on purpose. It checks structure only: the
entries are numbered F1, F2, ... without a gap or a repeat, their dates are real and do not go backwards, every entry
from F20 on says what it cost (`Cost:`), what we do now (`Now:`) and names a guard (`Guard:`), and a line that looks like
an entry is exactly one entry in the accepted form. Markup that nobody writes by accident (HTML tags, say) is not
chased. The test cannot see a reworded entry or a wrong claim. Those stay with the `reviewer` agent, and "append-only"
for the older entries stays a rule that a person and a review enforce (see F23 in AGENTS.md).

AGENTS.md lets older entries move, word for word, into files under `docs/`, leaving a one-line pointer. The pointer this
test accepts is `- Moved to `docs/<file>`: F1 to F10, F12`; the file must exist and hold each entry it names, so a move
is not mistaken for a deletion and a deletion is not mistaken for a move (a guard that fails on a legitimate move gets
bypassed: F15).
"""
import datetime
import re
import unicodedata
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HEADING = "# Footnote: failures of the past"
# The one accepted form of an entry: ASCII only, no leading zero, bullet at column 0.
ENTRY = re.compile(r"^- \*\*F([1-9][0-9]*) \(([0-9]{4}-[0-9]{2}-[0-9]{2})\)\.\*\* ")
# What counts as an attempt at an entry, after NFKC and with format characters (zero-width and the like) removed, so a
# full-width F or a zero-width space cannot hide one: a line that starts with an optional bullet and then bold text that
# begins like an id (LEADING_ID, whatever the bullet, indentation or spacing), or bold text tight against an id anywhere
# on the line (INLINE_ID, an entry glued onto another). Bold is `**` or `__`. A line with an attempt must be exactly one
# ENTRY. INLINE_ID takes no space after the marks on purpose: a body may start with a plain mention of another entry,
# as F9's does (".** F4 happened"). A body may mention an entry as F<n> but not as **F<n> or __F<n>.
LEADING_ID = re.compile(r"^\s*(?:[-*+•]\s*)?(?:\*\*|__)\s*[Ff]\s*\d")
INLINE_ID = re.compile(r"(?:\*\*|__)[Ff]\s*\d")
# The bold forgotten or cut to one mark: an optional bullet, at most two marks, then F<digits> and an opening bracket
# (`- F24 (2026-12-05). ...`, `- *F24 (2026-12-05).* ...`). A line in the section that starts like that is read as an entry.
UNBOLD_ID = re.compile(r"^\s*(?:[-*+•]\s*)?[*_]{0,2}\s*[Ff]\s*\d+\s*[*_]{0,2}\s*\(")
POINTER = re.compile(r"^- Moved to `(docs/[^`\s]+)`: (.+)$")
MOVED_IDS = re.compile(r"F([1-9][0-9]*)(?: to F([1-9][0-9]*))?")
POINTER_FORM = "- Moved to `docs/<file>`: F<a> to F<b>"
FIRST_ENTRY_WITH_PARTS = 20
PARTS = ("Cost:", "Now:", "Guard:")


def _entry_numbers_in(path: Path) -> set[int]:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return set()
    return {int(m.group(1)) for line in lines for m in [ENTRY.match(line)] if m}


def parse(text: str, root: Path = ROOT):
    """(entries here, entries moved to docs/ as {number: path}, messages) for the footnote section of `text`."""
    lines = text.splitlines()
    if lines.count(HEADING) != 1:
        return [], {}, [f"expected exactly one heading {HEADING!r}, found {lines.count(HEADING)}"]
    start = lines.index(HEADING) + 1
    entries, moved, out = [], {}, []
    in_fence = False
    for number, line in enumerate(lines[start:], start + 1):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        if line.startswith("# ") and not in_fence:  # the next section ends this one
            break
        pointer = POINTER.match(line)
        if pointer:
            path = pointer.group(1)
            if ".." in Path(path).parts:
                out.append(f"line {number}: the pointer path {path} leaves docs/")
                continue
            held = _entry_numbers_in(root / path)
            for m in MOVED_IDS.finditer(pointer.group(2)):
                first = int(m.group(1))
                last = int(m.group(2) or first)
                if last < first:
                    out.append(f"line {number}: the range F{first} to F{last} runs backwards")
                    continue
                for n in range(first, last + 1):
                    if n in moved:
                        out.append(f"line {number}: F{n} is moved twice")
                    if n not in held:
                        out.append(f"line {number}: F{n} is said to be in {path}, which does not hold it")
                    moved[n] = path
            continue
        shape = "".join(c for c in unicodedata.normalize("NFKC", line) if unicodedata.category(c) != "Cf")
        ids = len(INLINE_ID.findall(shape)) or int(bool(LEADING_ID.match(shape) or UNBOLD_ID.match(shape)))
        if ids:
            match = ENTRY.match(line)
            if ids != 1 or not match:
                out.append(
                    f"line {number}: not exactly one entry in the form '- **F<n> (<date>).** ' at column 0 "
                    "(a body may mention an entry as F<n>, not as **F<n> or __F<n>)")
                continue
            entries.append((int(match.group(1)), match.group(2), line, number))

    here = [n for n, *_ in entries]
    for (n, _, _, number), previous in zip(entries[1:], here):
        if n <= previous:
            out.append(f"line {number}: entry F{n} after F{previous} (a repeat or a reorder)")
    for n in sorted(set(here) & set(moved)):
        out.append(f"F{n} is both in the footnote and said to be moved to {moved[n]}")
    everything = set(here) | set(moved)
    if not everything:
        out.append("the footnote has no entries")
    else:
        for n in sorted(set(range(1, max(everything) + 1)) - everything):
            out.append(f"F{n} is missing; if it was moved to docs/, leave a pointer: {POINTER_FORM}")

    previous_date = None
    for n, date, line, number in entries:
        try:
            day = datetime.date.fromisoformat(date)
        except ValueError:
            out.append(f"line {number}: F{n} has a date that is not real: {date}")
            continue
        if previous_date is not None and day < previous_date:
            out.append(f"line {number}: F{n} is dated {date}, earlier than the entry before it")
        previous_date = day
        if n >= FIRST_ENTRY_WITH_PARTS:
            for part in PARTS:
                # A sentence of its own: after a full stop. Mentioning the word in passing (as F23 does) is not enough.
                if f". {part} " not in line:
                    out.append(f"line {number}: F{n} has no '{part}' sentence")
    return entries, moved, out


def problems(text: str, root: Path = ROOT) -> list[str]:
    """Everything wrong with the footnote section of `text`, as short messages (empty when it is fine)."""
    return parse(text, root)[2]


def highest_entry(text: str, root: Path = ROOT) -> int:
    entries, moved, _ = parse(text, root)
    return max([n for n, *_ in entries] + list(moved), default=0)


def entry(n: int, date: str = "2026-12-05", parts: str = "Cost: x. Now: y. Guard: none.") -> str:
    return f"- **F{n} ({date}).** Something failed. {parts}"


def section(*entry_lines: str, before: str = "", after: str = "") -> str:
    return "\n".join(["# Title", before, HEADING, "", *entry_lines, after, ""])


def test_the_footnote_in_agents_md_is_well_formed():
    assert problems((ROOT / "AGENTS.md").read_text(encoding="utf-8")) == []


def test_the_footnote_has_not_lost_entries():
    # A floor, not a ceiling: the footnote only grows. F23 is the entry that introduced this test. The highest number
    # counts entries moved to docs/ as well, so moving old entries out (with a pointer) does not trip it.
    assert highest_entry((ROOT / "AGENTS.md").read_text(encoding="utf-8")) >= 23


def test_a_good_footnote_passes():
    good = section(*[entry(n, parts="") if n < FIRST_ENTRY_WITH_PARTS else entry(n) for n in range(1, 24)])
    assert problems(good) == []


@pytest.mark.parametrize("numbers", [[1, 3], [1, 2, 2], [2, 1], [1, 2, 4, 3]])
def test_a_gap_a_repeat_or_a_reorder_is_caught(numbers):
    assert problems(section(*[entry(n, parts="") for n in numbers]))


def test_a_date_that_goes_backwards_is_caught():
    assert problems(section(entry(1, "2026-12-05", ""), entry(2, "2026-12-04", "")))


def test_a_date_that_is_not_real_is_caught():
    assert problems(section(entry(1, "2026-02-30", "")))


@pytest.mark.parametrize("missing", PARTS)
def test_a_new_entry_without_cost_now_or_guard_is_caught(missing):
    parts = " ".join(part + " x." for part in PARTS if part != missing)
    messages = problems(section(*[entry(n, parts="") for n in range(1, 20)], entry(20, parts=parts)))
    assert any(missing in message for message in messages)


def test_old_entries_are_not_required_to_have_the_three_parts():
    assert problems(section(*[entry(n, parts="") for n in range(1, 20)])) == []


@pytest.mark.parametrize("bad_line", [
    "- **F2 2026-12-05.** missing the brackets",
    "- **F2 (2026-12-05)** missing the full stop",
    "- **f2 (2026-12-05).** lower case",
    "- **F2 (05-12-2026).** wrong date order",
])
def test_a_malformed_entry_line_is_caught(bad_line):
    assert problems(section(entry(1, parts=""), bad_line))


def test_a_missing_or_doubled_heading_is_caught():
    assert problems("# Something else\n- **F1 (2026-12-05).** x\n")
    assert problems(section(entry(1, parts="")) + "\n" + HEADING + "\n" + entry(2, parts=""))


def test_an_entry_before_the_heading_is_not_counted():
    # An F-entry placed above the heading must not satisfy the numbering of the section below it.
    assert problems("- **F1 (2026-12-05).** stray\n" + section(entry(2, parts="")))


def test_the_section_ends_at_the_next_heading():
    text = section(entry(1, parts=""), after="# Another section\n- **F9 (2026-12-05).** not part of the footnote")
    assert problems(text) == []


@pytest.mark.parametrize("bad", [
    " - **F2 (2026-12-05).** one leading space",
    "\t- **F2 (2026-12-05).** a tab",
    "* **F2 (2026-12-05).** a star bullet",
    "+ **F2 (2026-12-05).** a plus bullet",
    "**F2 (2026-12-05).** no bullet",
    "- **Ｆ" "2 (2026-12-05).** full-width F",
    "- **F２ (2026-12-05).** full-width digit",
    "- **F٢ (2026-12-05).** Arabic-Indic digit",
    "- **F02 (2026-12-05).** leading zero",
    "- **F 2 (2026-12-05).** space inside the id",
    "- ** F2 (2026-12-05).** space after the stars",
    "- **F2 (2026-12-05).**no space after the closing stars",
    "- **​F2 (2026-12-05).** zero-width space after the stars",
    "- **F‍2 (2026-12-05).** zero-width joiner inside the id",
    "- **F⁠2 (2026-12-05).** word joiner inside the id",
    "- **­F2 (2026-12-05).** soft hyphen after the stars",
    "- __F2 (2026-12-05).__ bold written with underscores",
    "- __F2 (2026-12-05).** underscores opening, stars closing",
    "- F2 (2026-12-05). the bold forgotten",
    "- *F2 (2026-12-05).* one star each side",
    "- *F2 (2026-12-05).** one star then two",
    "F2 (2026-12-05). no bullet and no bold",
    "- F 2 (2026-12-05). no bold and a space in the id",
])
def test_an_entry_that_is_not_in_the_exact_form_is_caught_wherever_it_is(bad):
    # Appended as the last entry, with nothing after it to expose a gap: the shape check alone must catch it.
    assert problems(section(entry(1, parts=""), bad)), bad


def test_an_entry_glued_onto_the_end_of_another_is_caught():
    glued = entry(1, parts="") + " - **F2 (2026-12-05).** second entry on the same line"
    assert problems(section(glued))


def test_a_valid_entry_after_a_stray_line_in_the_section_is_still_numbered_from_one():
    assert problems(section("some prose", entry(1, parts=""), "more prose", entry(2, parts=""))) == []


def test_a_body_that_mentions_another_entry_in_plain_text_is_fine():
    body = "- **F2 (2026-12-05).** F1 happened again, as F1 did. Cost: x. Now: y. Guard: none."
    assert problems(section(entry(1, parts=""), body)) == []


@pytest.mark.parametrize("body", ["`**F1` in backticks", "bold **F1** in the body"])
def test_a_body_that_quotes_the_id_with_stars_is_rejected_with_a_hint(body):
    messages = problems(section(entry(1, parts=""), f"- **F2 (2026-12-05).** {body}"))
    assert messages and any("F<n>" in message for message in messages)


def test_a_heading_line_inside_a_code_fence_does_not_end_the_section():
    fenced = section(entry(1, parts=""), "```", "# a comment in a code block", "```", entry(2, parts=""),
                     "- **F3 (2026-12-05).** written after the fence and checked: missing parts is fine before F20")
    assert problems(fenced) == []
    late = section(entry(1, parts=""), "```", "# a comment", "```", "- **f2 (2026-12-05).** bad, after the fence")
    assert problems(late)


# --- moving older entries to docs/ (AGENTS.md allows it, with a one-line pointer) ---------------------------------

def _moved_setup(tmp_path, held=range(1, 11), name="failures-1.md"):
    docs = tmp_path / "docs"
    docs.mkdir(exist_ok=True)
    (docs / name).write_text("\n".join(entry(n, parts="") for n in held) + "\n", encoding="utf-8")
    return f"docs/{name}"


def test_entries_moved_to_docs_with_a_pointer_pass(tmp_path):
    path = _moved_setup(tmp_path)
    text = section(f"- Moved to `{path}`: F1 to F10", *[entry(n, parts="") for n in range(11, 14)])
    assert problems(text, tmp_path) == []
    assert highest_entry(text, tmp_path) == 13


def test_entries_moved_by_topic_pass_with_several_ranges_and_files(tmp_path):
    first = _moved_setup(tmp_path, held=[1, 2, 5], name="a.md")
    second = _moved_setup(tmp_path, held=[3, 4], name="b.md")
    text = section(f"- Moved to `{first}`: F1 to F2, F5", f"- Moved to `{second}`: F3 to F4", entry(6, parts=""))
    assert problems(text, tmp_path) == []


def test_old_entries_removed_without_a_pointer_are_caught(tmp_path):
    text = section(*[entry(n, parts="") for n in range(11, 14)])
    messages = problems(text, tmp_path)
    assert any("F1 is missing" in m and "Moved to" in m for m in messages)


def test_a_pointer_to_a_file_that_does_not_exist_is_caught(tmp_path):
    text = section("- Moved to `docs/nowhere.md`: F1 to F3", entry(4, parts=""))
    assert problems(text, tmp_path)


def test_a_pointer_that_claims_an_entry_the_file_does_not_hold_is_caught(tmp_path):
    path = _moved_setup(tmp_path, held=[1, 2, 3, 4, 5, 6, 8, 9, 10])  # F7 is not there
    text = section(f"- Moved to `{path}`: F1 to F10", entry(11, parts=""))
    assert any("F7" in m for m in problems(text, tmp_path))


def test_an_entry_both_kept_and_moved_is_caught(tmp_path):
    path = _moved_setup(tmp_path, held=[1, 2])
    text = section(f"- Moved to `{path}`: F1 to F2", entry(2, parts=""), entry(3, parts=""))
    assert problems(text, tmp_path)


def test_an_entry_moved_twice_is_caught(tmp_path):
    path = _moved_setup(tmp_path, held=[1, 2, 3])
    text = section(f"- Moved to `{path}`: F1 to F3", f"- Moved to `{path}`: F3", entry(4, parts=""))
    assert problems(text, tmp_path)


@pytest.mark.parametrize("path", ["docs/../AGENTS.md", "docs/../../etc/passwd"])
def test_a_pointer_that_leaves_docs_is_caught(tmp_path, path):
    (tmp_path / "AGENTS.md").write_text(entry(1, parts="") + "\n", encoding="utf-8")
    assert problems(section(f"- Moved to `{path}`: F1", entry(2, parts="")), tmp_path)


def test_a_pointer_outside_docs_is_not_a_pointer(tmp_path):
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "x.md").write_text(entry(1, parts="") + "\n", encoding="utf-8")
    assert problems(section("- Moved to `other/x.md`: F1", entry(2, parts="")), tmp_path)


def test_a_backwards_range_is_caught(tmp_path):
    path = _moved_setup(tmp_path, held=[1, 2, 3])
    assert problems(section(f"- Moved to `{path}`: F3 to F1", entry(4, parts="")), tmp_path)

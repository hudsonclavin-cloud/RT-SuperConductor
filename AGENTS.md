# Repository contribution workflow

- Start each task from a fresh `origin/main`: fetch it, create a new work branch from it, and keep changes isolated to that branch.
- Before pushing, fetch `origin/main`, rebase the work branch onto it, and run `python -m pytest -q`.
- Never delete files or content under `docs/`. Preserve existing documentation when editing it.
- Keep one open question per pull request so review and follow-up stay focused.
- Results for candidate compounds (the ones named in `data/benchmarks/candidates/precheck.csv` or under `data/benchmarks/candidates/`, and any other the project proposes as a superconductor) stay private, whichever machine produced them (Hazel, this container, a laptop; smoke or full runs): do not commit or push them (reports, `lambda` files, phonon files, Tc, λ or ω_log values, or text quoting them) until the owner says NC State's Office of Research Commercialization has reviewed them. Keep Hazel results under `data/raw/hazel/` and results from any other machine under `data/raw/local/` (both ignored). Exempt: the Zr6Ga2Ni benchmark (already published) and values calculated or published by others. What was already public on 2026-12-04 stays as it is, because deleting it would not undo the disclosure; the 2026-11-19 decision says so of the single-point stability pre-checks in `data/benchmarks/candidates/precheck.csv`. Not ruled on, so ask the owner before adding new ones: pre-check rows for candidates computed after 2026-11-19, and the electron-phonon network's predicted Tc values for candidates. Owner's decisions of 2026-11-19 (Hazel results) and 2026-12-04 (widened to every run); see `docs/hazel-candidates.md`.

# Review and decision tiers

The main session writes code and analysis. Two project agents in `.claude/agents/` check it. Run a tier whenever its trigger fires. Running one at other times is fine.

- `reviewer` (Opus, read-only) runs after the rebase and `python -m pytest -q` that the second rule requires and before any push that changes code or reports a result, including any measured result (an AUC, a phonon frequency, a pass or fail under the -5 cm-1 rule), and before any change to this file, to `scripts/check_hazel_privacy.py` or to `.githooks/`. Give it the files and the claim, not your conclusion. Name a candidate's result by its file path, never by its value, in a review, a commit message or a pull request. Fix what it confirms, and say so when you decline a finding.
- `decider` (Fable, advisory) runs before: a compute campaign that would take more than a day of wall time; a change to a pass/fail rule or to the ranking of record; a reversal of an earlier owner decision; two rounds in which the main session and `reviewer` still disagree. Give it a one-page brief with the options, the evidence and the cost of each. It advises. The owner decides.
- Neither agent approves releasing candidate results. That stays the owner's call after NC State's Office of Research Commercialization has reviewed them.
- `git config core.hooksPath .githooks` turns on the pre-commit privacy check. Run it once in each clone and in each fresh cloud container.

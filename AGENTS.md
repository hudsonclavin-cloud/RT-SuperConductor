# Repository contribution workflow

- Start each task from a fresh `origin/main`: fetch it, create a new work branch from it, and keep changes isolated to that branch.
- Before pushing, fetch `origin/main`, rebase the work branch onto it, and run `python -m pytest -q`.
- Never delete files or content under `docs/`. Preserve existing documentation when editing it.
- Keep one open question per pull request so review and follow-up stay focused.
- Hazel results for candidate compounds stay private: do not commit or push them (reports, `lambda` files, phonon files, Tc values, or text quoting them) until the owner says NC State's Office of Research Commercialization has reviewed them. Keep them under `data/raw/hazel/` (ignored). The Zr6Ga2Ni benchmark, an already-published compound, is exempt. Owner's decision of 2026-11-19; see `docs/hazel-candidates.md`.

# Review and decision tiers

The main session writes code and analysis. Two project agents in `.claude/agents/` check it. Run a tier whenever its trigger fires. Running one at other times is fine.

- `reviewer` (Opus, read-only) runs after the rebase and `python -m pytest -q` that the second rule requires and before any push that changes code or reports a result, including any measured result (an AUC, a phonon frequency, a pass or fail under the -5 cm-1 rule), and before any change to this file, to `scripts/check_hazel_privacy.py` or to `.githooks/`. Give it the files and the claim, not your conclusion. Name a candidate's result by its file path, never by its value, in a review, a commit message or a pull request. Fix what it confirms, and say so when you decline a finding.
- `decider` (Fable, advisory) runs before: a compute campaign that would take more than a day of wall time; a change to a pass/fail rule or to the ranking of record; a reversal of an earlier owner decision; two rounds in which the main session and `reviewer` still disagree. Give it a one-page brief with the options, the evidence and the cost of each. It advises. The owner decides.
- Neither agent approves releasing Hazel results. That stays the owner's call after NC State's Office of Research Commercialization has reviewed them.
- `git config core.hooksPath .githooks` turns on the pre-commit privacy check. Run it once in each clone and in each fresh cloud container.

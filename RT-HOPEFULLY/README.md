# RT-HOPEFULLY

Predictions for compounds we hope could be room-temperature superconductors, the process and network that produced
each one, why it was wrong when it was, and the new data or network parts that answer the failure. The goal behind it
is a superconductor at 273–298 K and ambient pressure (`README.md` at the repository root; `docs/founding-charter.md`).

**This folder is append-only.** Opened by the owner's instruction of 2026-12-05.

## The rules

1. **Never edit, rename or delete a committed file here.** To correct one, add a new dated file that names the file it
   corrects and says why. The old text stays, so the record shows what we believed and when. This README is no
   exception: a change to the rules is a new file, `RULES-AMENDMENT-<date>.md`, and the owner decides it. A draft
   that has never been pushed may be rewritten: `git reset --soft <last pushed commit>`, then commit again, so that the
   hook compares the folder with what was published. `git commit --amend` is refused when it rewrites what the commit added,
   because the hook compares with the commit being amended, and `--no-verify` is not an answer: it also switches off the privacy check. Once a file has
   been pushed, the rule applies to it.
2. **`LEDGER.csv` gains lines at the end and nothing else.** One line for every file added under `entries/` or
   `data/`, with its SHA-256. A change of state (a result arrives, a fix is made) is a new line, not an edited one. A merge of two branches that each
   added lines may interleave them, so the `event_utc` column is the time and the order of the file is not. Whenever you resolve a ledger conflict (in a merge,
   in a squash, or in a commit that a rebase replays), put the mainline's lines first and your own after. A squash merge
   makes a plain commit on main, which must be a pure append to main's ledger, and a squash of a ledger that interleaves
   the other way would fail the history check for ever. Prefer merge commits for pull requests that touch this folder.
3. **Templates are versioned the same way.** `TEMPLATE-v1/` stays as it is; an improved template is `TEMPLATE-v2/`, and
   an entry names the version it used.
4. **`scripts/check_rt_hopefully.py` enforces rules 1 and 2.** It runs in the pre-commit hook and in `pytest`, and CI
   checks out the full history so that it can. It cannot see a force-push or a rewritten history, and in a shallow
   clone it checks only what is there and says so. Git runs no pre-commit hook for `git revert`, `git cherry-pick` or
   the commits a rebase replays, so a change made that way is caught by `pytest` and CI, not by the hook: run
   `python -m pytest -q` before every push. That is why the ledger repeats every hash: a copy of the
   repository made earlier can be compared with it.
5. **Say whether the prediction came first.** An entry opened *before* the test is `pre-registered`. One opened after
   the result is `retrospective`, and says so in its first lines. Only a pre-registered entry is evidence that we
   predicted something. A retrospective one is a record of what the repository already said.
6. **Numbers for candidate compounds stay private by default.** The repository is public, and `AGENTS.md` keeps
   candidate results private until NC State's Office of Research Commercialization has reviewed them, and says the
   network's predicted Tc values for candidates are not ruled on. So an entry names the claim (a threshold, a pressure,
   a pass or fail rule) and puts the numbers in `data/raw/local/rt-hopefully/<entry>/values.json`, which git ignores.
   - **The file carries a random 128-bit `"nonce"`** (`python3 -c "import secrets; print(secrets.token_hex(16))"`).
     Without it, a SHA-256 of a short JSON of guessable numbers can be brute-forced, and the ledger would give the
     numbers away. Keep the nonce in the file and nowhere else.
   - **The ledger records that file's SHA-256 on the day the entry is opened, and nothing else about it** (not its size).
     Its `file` column holds the path `data/raw/local/rt-hopefully/<entry>/values.json`, which is not tracked.
   - If the owner later releases the numbers, the file is added under `entries/<entry>/` as a new file, and its hash
     must match the ledger line from the start. Values calculated or published by *others* may be cited with their
     source.

## What an entry holds

`entries/<date opened>-<compound>/`

| File | Written when | What it says |
| --- | --- | --- |
| `prediction.md` | Before the test, if it can be | The claim in a form that can fail: compound, structure, pressure, temperature, threshold, the test, what counts as a miss, and our stated probability that it is right |
| `process.md` | With the prediction | How we got there: the repository commit, the ranking or network used and its version, the training data and split, the nomination route, the checks run, and what the process did not look at |
| `outcome-<date>.md` | When a result arrives | What was measured or calculated, by what method, with what limits. Not interpretation |
| `postmortem-<date>.md` | After an outcome that disagrees | Why we were wrong, in the failure modes below, with the evidence for each |
| `fix-<date>.md` | After the post-mortem | The new training data or network part that answers the failure, how it will be tested on rows it was not built from, and what it would take to drop it |

### Failure modes for a post-mortem

Name every one that applies, and say how you know. [Speculative] is a legitimate label.

1. **Label or data.** A wrong, duplicated or contaminated label; a duplicate that leaked across a split.
2. **Representation.** The model could not see what mattered (composition only, no structure, no pressure).
3. **Target.** It answered a different question from the one we care about (superconducts at all, against Tc above a
   threshold; stable at 40 GPa, against stable at 1 atm).
4. **Distribution shift.** The compound is far from the training chemistry (`scripts/novelty_check.py` classes
   `new parent` and `new system`).
5. **Missing physics.** Dynamical stability, anharmonicity, magnetism, pressure, an unconverged mesh.
6. **Selection.** The best of thousands is where optimism concentrates; a ranking's top is not a random draw from it.
7. **Method.** The check itself (DFT, Eliashberg, a pre-check at one q-point) is a proxy for the experiment.

## The loop, and how it fails

prediction → test → outcome → post-mortem → fix → **evaluation on rows the fix was not built from** → the next
prediction.

- **Leakage.** A failed prediction used to design a fix cannot also be used as evidence that the fix works. Every
  `fix-` file names the held-out rows it will be judged on, before it is judged.
- **Overfitting to our own checker.** The checks we run (a phonon pre-check, an Eliashberg estimate) are calculations,
  not experiments. A network trained to agree with them learns their errors too.
- **Denominators.** Record every prediction, including the ones that were right. A hit rate needs the misses in it.
- **A change to the ranking of record or to a pass/fail rule goes to the `decider` agent first**, as `AGENTS.md`
  says. A fix here that does not change either is a candidate, not a replacement.

## What to expect

[Certain] No superconductor at 273–298 K and ambient pressure is known. [Likely] Most entries will end in a
post-mortem, and that is the folder doing its job: a record of what failed and why is what makes the next prediction
better. Do not read a long list of post-mortems as failure of the project.

`data/` holds small tables that came out of a fix and are meant to be reused.

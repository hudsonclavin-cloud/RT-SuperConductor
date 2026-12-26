# Does a pretrained force model help the electron-phonon network? Plan and rules, 2026-12-26

**Main idea.** Each atom of the recorded network (`docs/eph-surrogate.md`)
also gets the 256 numbers that Orb-v3 computes for it. Orb-v3 is a force
model trained on millions of crystals. Nothing else differs between the two
networks of a pair. One night on
the owner's laptop then shows whether the error falls, and whether the
network gets better at spotting the best materials.

The owner approved the build on 2026-12-26. The rules below were written
and committed before any network was trained on these data with Orb's
numbers. Only the tests had trained small ones, on made-up data.

## Why this change

Read from the committed test predictions of the recorded run
(`data/benchmarks/local-gpu/eph-20261128/`):

- **Hydrogen compounds are the weak spot [Certain].** They are 27% of the
  test rows and 60% of the Tc error.
- **λ is the bottleneck [Certain].** With the true λ and the network's own
  ω_log, the Tc error is 1.1 to 1.2 K instead of 2.1 K, depending on
  which form of the Tc formula is used.
- **The best materials are played down [Certain].** For calculated Tc of
  20 K or more, the network is 8.6 K too low on average. It puts 60% of
  them at 20 K or more.

Published evidence, [arXiv 2612.19415](https://arxiv.org/abs/2612.19415)
(11 December 2026, its Tables 4 and 5), on an earlier release of the same
kind of calculated Tc:

| Test in the paper | From scratch | With Orb's numbers, frozen |
| --- | --- | --- |
| Tc error, ordinary test rows | 0.82 ± 0.09 K | 0.64 ± 0.08 K |
| Tc error, the hidden top 5% | 7.99 ± 0.33 K | 4.77 ± 0.29 K |
| Hidden top 5% predicted above the threshold | 5.1% | 49.1% |

**Strongest argument against:** the paper compares single networks, trained
on 7,425 rows. Ours is an average of five tuned ones, on about twice as
many rows. It may already know most of what Orb would add.

## What changes, and what does not

- **Orb's numbers:** the last per-atom layer of `orb-v3-direct-inf-mpa-20250404`
  (Apache-2.0; file SHA-256
  `787f52b555ad42c34da00cbbeaa969e93ad2fe74dcda76d2c16b8ddf9b298602`),
  computed once and stored in one byte each. They are standardised over the
  atoms of the training rows.
- **Averaged over 12 turns.** Orb's numbers change when a crystal is only
  turned in space, although λ cannot depend on that. On 120 crystals (789
  atoms) the typical change was 56% of a number's spread for one
  orientation, and 1.8% after averaging over the 12 turns of a tetrahedron
  [Certain]. In a check on 17 crystals Orb's energies moved by only 0.0004
  eV an atom, so the turning itself was done correctly. Without the
  average, the network could learn how a database happens to orient its
  cells, and lose that on compounds from another one.
- **Two differences from the paper.** It describes no such average. And it
  trains a small readout on Orb's numbers alone, where here they are added
  to a network that also sees the crystal.
- **How they go in:** through one linear layer that starts at zero, added
  to the atom's starting vector. Both networks of a pair therefore start
  identical. A test checks that with Orb's numbers set to zero the two
  stay identical, bit for bit, through training.
- **Unchanged:** `scripts/eph_gpu.py`, `scripts/structure_gpu_train.py`,
  the targets, the loss, the training schedule, and the rows of the
  recorded run (`export --weak exclude`). One small thing differs from the
  recorded run, for both arms alike: cell volume and site inputs are scaled
  over the crystals of this file, which are not all those of the recorded one.

## The networks

The five networks of the recorded ensemble (numbers 29, 1, 26, 19 and 7),
with their recorded settings and seeds. No settings are searched. Each is
trained four times:

| Set | Without Orb | With Orb |
| --- | --- | --- |
| **main**: the usual rows, less the locked band | 5 networks | 5 networks |
| **top**: the same, with the best materials hidden | 5 networks | 5 networks |

- **Locked band.** Whole chemical systems of the fit rows are taken out
  when the SHA-256 of `eph-lock-2|` and the element set, read as a number
  from 0 to 1, is below 0.15. That is 2,527 rows in 1,475 systems, 645
  rows with hydrogen, and it leaves 15,592 fit rows.
  They were training rows of the recorded run. No network was ever scored
  on them or chosen by them, and every network here is trained without
  them.
- **The hidden best.** T*, the line, is set so that the best 5% of the
  training rows (fit and validation) lie at or above it, by calculated Tc:
  32.1 K. In the "top" set, every row at or above T* is taken out of
  training. The question is whether the networks, which have never seen
  anything that good, still pick such rows out of rows they never trained
  on. The locked band holds only 70 of them, so this test uses the locked
  and the recorded test rows together: 153 hidden ones among 5,830.
- **Validation rows** choose each network's best epoch, as before.
- **The recorded test rows** are partly used up: the errors above were read
  from them, and they are part of why Orb was chosen. For the error test
  they only check that the baseline still works. For the finding test they
  are scored as well. No network here is trained on them or chosen by them.

## Rules

The locked rows are scored once, at the end, by the script. Just before
that, every network must repeat its recorded validation error, or nothing is
scored. The five
networks of a set are averaged, separately for each arm.

**Which run counts:** the first full run that ends with a verdict other than
VOID. A later full run is reported beside it and does not replace it. After a
VOID, the cause is found and written down before a new run starts.

**The run counts** only if the Tc error of the plain "main" networks on the
recorded test rows is between 1.88 and 2.33 K. That is the 95% interval of
the recorded 2.10 K, when whole chemical systems are resampled.

**Error passes** if all three hold for the "main" networks on the locked
rows:
- Orb's Tc error is at most 0.90 times the plain one;
- the 95% interval of that ratio lies below 1 (10,000 resamples of whole
  chemical systems);
- Orb has the lower error in at least 4 of the 5 pairs of single networks.

**Finding passes** if both hold. K is the number of locked and recorded test
rows at or above T*, and "found" is the share of them among the K rows ranked
highest:
- the "top" networks with Orb find at least 10 percentage points more than
  the ones without;
- the 95% interval of that gain lies above 0 (the same kind of resamples).

This ranks, where the paper counts predictions above its threshold. A
network that only guesses higher everywhere scores better by the paper's
count and not by this one. The paper's count is reported too.

The first line that fits is the verdict:

| Verdict | When | What follows |
| --- | --- | --- |
| **VOID** | the run does not count | Find out why. Nothing is read from it |
| **SPLIT** | error passes and finding is clearly worse, or finding passes and error is clearly worse (95% interval on the wrong side) | Not adopted. Read where the two disagree |
| **ADOPT** | error passes | Propose retraining on all rows and scoring the made metals again. `decider` first, because that changes how Hazel candidates are ordered; then the owner |
| **SPOTS** | finding passes | Not adopted from this run. Propose one repeat of the finding test with new seeds and a new locked band |
| **SMALL** | the error ratio's interval lies below 1, but error does not pass | Probably a gain (the interval leaves out training luck), but one that is too small or not steady over the five pairs. Not adopted. Go on to the next idea |
| **NO GAIN** | anything else | Drop Orb's frozen numbers. Go on to the next idea |

The next idea is training on the full coupling spectrum, α²F, and the
density of states, which the same Alexandria files hold.

**Reported without deciding:** the share of hidden rows predicted at or
above T*, the same share for the other rows, the λ error, the error on
hydrogen compounds, and the AUC for Tc ≥ 10 K.

**How the bars compare with training luck [Speculative].** Only the
recorded run's average and its spread were kept, not its single networks.
Drawing two averages of five from that spread, on the recorded test rows,
moves the error ratio by about 0.01 and the found share by about 0.025 (one
standard deviation). The bars of 0.10 are well outside both.

## Chances [Speculative]

| Verdict | Chance |
| --- | --- |
| ADOPT | 35% |
| SPOTS | 17% |
| SMALL | 15% |
| NO GAIN | 27% |
| SPLIT | 3% |
| VOID | 3% |

## Limits

- **Orb has probably seen many of these crystals [Likely].** It was trained
  on energies and forces of Materials Project and Alexandria structures,
  never on λ or Tc. For a compound that neither database holds, the gain
  may be smaller than measured here.
- **The turning effect is reduced, not gone:** 1.8% of the spread remains.
- **The interval does not cover training luck.** It resamples chemical
  systems, not seeds. The 4-of-5 rule is a rough guard against that.
- **Not separated:** whether a gain comes from the crystal's structure or
  only from what Orb knows about each element. That matters for
  understanding, not for the verdict.
- **Calculated Tc only.** No measurement enters, and a better score here is
  a better copy of calculations.

## Time

[Certain] The five networks took 61.9 minutes in the recorded run
(`members.json`). The same settings took between 33 and 91 minutes for five
over all the networks trained that night, depending on when each stopped.
[Likely] With about 14% fewer fit rows, the 20 networks here take about 3.5
hours, and between 2 and 6. A stopped run goes on where it was when the same
command is given again; the network it was training is trained again.

Orb's numbers were computed in the cloud container (float16-type
arithmetic, bfloat16, whose rounding was about 2% of a number's spread for
one orientation, before averaging). The laptop needs neither Orb nor its
older PyTorch.

## Privacy

The run scores public Alexandria rows, and no candidate list. Some of those
rows may be compounds that the project names as candidates, and new
network values for them are not ruled on (`AGENTS.md`). The run therefore
stays in `runs/`, which git ignores. Averages such as the errors above may be
recorded here. The per-row file is committed only if the owner says so.

## Commands

The data file is `data/processed/local-gpu/eph-orb.npz` (git ignores that
folder), SHA-256
`0688eb60303afe3402ca1c40e5e5db758a665beefc42eeb51cfcdca0361842de`.
The script refuses any other. It was made with the `features` and `export`
steps of `scripts/eph_orb.py` from the reduced Alexandria files
(`scripts/alexandria_eph_2025.py`). Its test rows and targets equal the
recorded run's, which `export` checks. It is 28.8 MB and holds 23,786 rows
with 179,741 atoms.

[Certain] Checked on 14 crystals drawn at random from the finished file (99
atoms): made again from their structures, Orb's numbers differ from the
stored ones by 1.4% of their spread (median over the 256; the worst one by
4.9%). That is the one-byte rounding and the way crystals are batched. With
each crystal turned at random first, they change by 1.8%.

Put the data file in `data/processed/local-gpu/` first. `python` below is
the one of an environment with PyTorch; on the owner's laptop that is
`.\.venv\Scripts\python.exe` in the repository folder.

    python scripts/eph_orb.py train --out runs/orb-rehearsal --profile smoke --device cuda
    python scripts/eph_orb.py train --out runs/orb-20261226 --device cuda
    python scripts/eph_orb.py judge runs/orb-20261226/share/predictions.npz

The rehearsal takes a minute or two and never touches the locked rows. The
verdict is in `share/result.json`.

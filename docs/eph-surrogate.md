# Can a network predict what a Hazel calculation would say? Plan, fixed before training

**Main idea:** train crystal-graph networks overnight on the owner's GPU to
reproduce the electron-phonon calculations of the Alexandria 2025 phonon
release. Then use them to rank the 27,000 Materials Project metals by
calculated Tc, before Hazel time is spent.

Written 2026-11-27, before any network has been trained on these targets.
Owner's request the same day: "a 6-hour training run, … create a script
for tonight". Script: `scripts/eph_gpu.py`.

## Why this and not a rerun

- **A rerun would repeat a negative result.** The 8-hour run of
  2026-11-22 (`docs/overnight-gpu.md`) trained structure networks on the
  measured labels. None beat cycle 6. Retraining the same models on the
  same rows would reproduce that.
- **This target is different.** It is the calculation Hazel runs
  (density-functional perturbation theory: λ, ωlog, Tc), not the
  literature's yes or no.
  - A model of the literature can only rank compounds like the ones
    already measured.
  - A model of the calculation can score any structure, including ones
    nobody has measured.
- **There are three times more rows than before.** 23,786 calculations,
  against the 7,000-odd of the release used in `docs/physics-proxy2.md`.

## Data

- **Source:** Alexandria `pbesol_ph` 2025.08.11 (CC BY 4.0), reduced by
  `scripts/alexandria_eph_2025.py`.
  - QE DFPT, PBEsol, harmonic phonons.
  - Tc is by Allen–Dynes at μ* = 0.10.
- **Rows:** dynamically stable entries with a Tc, without the
  `docs/alexandria-eph-2025.json` flags (λ > 5 or ωlog < 100 K).
- **Targets:** λ, ln ωlog and ln(1 + Tc).
- **Split, fixed at export:**
  - whole chemical systems (element sets) go to fit (75%), validation
    (10%) or test (15%), by a hash of the element set;
  - no test compound has a same-element sibling in training;
  - a random split would overstate accuracy, because polymorphs and
    near-identical cells would sit on both sides.
- **Candidates:** the two lists of the 2026-11-22 structure bundle. They
  are 26,911 made metals and the 571 compounds of the shortlist 3 pool,
  with their Materials Project structures.

## Training

- **Encoder:** the CGCNN of `scripts/structure_gpu_train.py`, with a
  three-output head.
- **Members:** networks are trained one after another until the time
  budget (6 h) is used.
  - The first half explores settings: depth, width, learning rate,
    batch, dropout and weight decay, with one seed each.
  - The second half trains more seeds of the three best.
- **Choosing members:** validation rows only, by the mean squared error
  of ln(1 + Tc). The five best are averaged.
- **Scoring:** the test rows are scored once, at the end, by the script
  itself.
- **A disclosure.** The first CPU rehearsal here, a 2-epoch model on
  400 rows, scored the test rows before this was caught: AUC 0.80 for
  Tc ≥ 10 K. Nothing was chosen from it. The thresholds below were
  written before it ran. Rehearsals now score validation rows instead.

## Reading, fixed now

**Measures, on the test rows:**
- Tc mean absolute error (K), against the error of always predicting the
  fit rows' median;
- Spearman correlation of Tc;
- AUC for calculated Tc ≥ 10 K and ≥ 20 K;
- λ and ln ωlog errors.

| Result | What follows |
| --- | --- |
| AUC (Tc ≥ 10 K) at least 0.85, **and** Tc error at most 0.7 × the median baseline's | The ensemble's calculated-Tc ranking is used to order Hazel candidates within the rung-4 and room-temperature tracks. Its top made metals not already in Alexandria are read and proposed as Hazel candidates |
| Anything else | Not used to order Hazel work. The result is recorded, and the next step is decided from what failed |

**In both cases:**
- The ensemble's outputs are **calculations predicted, not measurements**.
  They never become labels for the ranking of record.
- A candidate already in Alexandria (same composition) uses Alexandria's
  own value, not the network's.
- A candidate whose structure is unlike the training set (more sites than
  any training cell, or a large ensemble spread) is marked as such.

## Predictions [Speculative]

| Outcome | Chance |
| --- | --- |
| AUC (Tc ≥ 10 K) at least 0.85 | 65% |
| Tc error at most 0.7 × baseline | 60% |
| Both, so the ensemble is used | 50% |
| Any of the 26,911 made metals predicted at 77 K or more, with a small spread | 15% |

**Why not higher.**
- [Likely] Calculated Tc depends on soft phonon modes, which small
  changes in structure move a lot. A graph network sees the structure,
  not the phonons.
- [Likely] The candidates are not like the training rows. Alexandria's
  phonon entries are small, mostly hypothetical cells. The made metals are
  known compounds, many with larger cells.
- [Certain] The test split holds out whole chemical systems, which is
  harder than the random splits most published results use.

## Caveats

- **Functional mismatch.** Alexandria is PBEsol, and the Hazel chain is
  PBE (`docs/hazel-candidates.md`). [Likely] λ differs by a few percent
  between them, more where a soft mode sits near an instability.
- **Not a room-temperature finder by itself.** Conventional
  (phonon-driven) superconductors predicted at ambient pressure top out
  well below room temperature in every large calculated set so far
  [Likely]. This tool spends Hazel time better. It does not change that
  physics.

## Amendments before training (2026-11-28)

Written after an independent review of the script. No network had been
trained on these targets yet, and nothing below was chosen from a result.

1. **The laptop is kept awake, and time is counted as training time.**
   - The review found that nothing stopped Windows from sleeping, and that
     the budget ran on the wall clock. One idle sleep would have used up
     the 6 h. The script would then have spent the one test scoring on a
     few early networks, and a rerun could not recover.
   - Now the script asks Windows not to sleep, as the 2026-11-22 driver
     did.
   - Any gap far longer than a usual epoch (more than 10 times, and more
     than 2 min) is charged as one usual epoch.
   - **Owner:** keep the lid open, or set "When I close the lid" to "Do
     nothing" while plugged in. The sleep request does not cover a closed
     lid.
2. **The test rows can only be scored once.** A finished run (with
   `share/result.json`) refuses to train or score again. A resume must
   have the same profile, bundle, seed, epochs and patience as the run it
   continues.
3. **A crash cannot break a resume.** Files are written whole or not at
   all, and an unreadable member is trained again.
4. **Settings are drawn without repeats.** Each of the 432 combinations is
   used once, in a seeded order. The three settings given more seeds are
   therefore always three different ones.
5. **Predicted Tc below 0 K counts as 0 K** in the Tc error. Tc is never
   negative. This can only lower the error, and the rule above is
   unchanged.
6. **Outputs for the morning:**
   - column names, and the spread named in its units (ln(1 + Tc));
   - each candidate's number of sites, and how many fit rows contain its
     rarest element;
   - the largest training cell's size, in `result.json`;
   - a log in `share/log.txt`.
7. **Reported only, read in the morning: a transfer check.** Some
   candidates' compositions are also in Alexandria's validation or test
   rows. For those, the prediction on the Materials Project structure is
   compared with Alexandria's own value. This shows how much is lost
   between PBEsol cells and Materials Project cells. It does not change
   the rule above.

Not changed: the 300-epoch cosine schedule with patience 30. A reviewer
flagged it, and the verifier measured no gain from shortening it. Each
member keeps its best-validation epoch either way.

## Result, 2026-11-28 (run of 2026-11-27 to 28, scored once by the script)

**Main idea:** the network reproduces Alexandria's calculated Tc on whole
held-out chemical systems, so the plan's rule says to use it. Applied to the
26,911 made compounds, it finds **nothing that a calculation would put above
19 K** once insulators, magnetic compounds and compounds unlike the training
set are removed. It is a tool for spending Hazel time. It does not find a
room-temperature superconductor among known compounds.

Record: `data/benchmarks/local-gpu/eph-20261128/` (the run), the reading in
`docs/eph-surrogate.json` and `docs/eph-surrogate-candidates.csv`, by
`scripts/eph_read.py`. The run: 41 networks in 5.75 h on an RTX 5070 laptop
GPU, five averaged.

### The plan's rule

| Measure (3,303 test rows, 1,894 chemical systems) | Result | Needed |
| --- | --- | --- |
| AUC, calculated Tc ≥ 10 K | **0.951** (95% interval 0.940–0.959) | at least 0.85 |
| Tc error | **2.10 K**, 0.39 × the median baseline (interval 0.36–0.42) | at most 0.7 × 5.38 K = 3.76 K |
| Spearman correlation of Tc | 0.895 | not set |
| AUC, Tc ≥ 20 K | 0.961 | not set |
| λ error, ln ωlog error | 0.11, 0.12 | not set |

**Both conditions are met. The ensemble is used.** Intervals resample whole
chemical systems; they are reported only.

**Predictions against outcomes:**
- AUC at least 0.85: 65%; happened, by a wide margin.
- Error at most 0.7 × baseline: 60%; happened.
- Both: 50%; happened.
- Any made metal at 77 K or more with a small spread: 15%; did not happen.

### Reported only

- **The spread says when to trust a prediction.** Test AUC for Tc ≥ 10 K is
  0.994 in the third of rows where the five networks agree most, 0.975 in the
  middle third and 0.879 in the third where they disagree most. Errors are
  0.54, 1.80 and 3.94 K.
- **The top end.** Three test rows have calculated Tc of at least 77 K. All
  three were predicted at 40 K or more.
- **Transfer to Materials Project cells, the plan's check 7.** 549 candidate
  compositions are also in Alexandria's held-out systems. The prediction on
  the Materials Project cell against Alexandria's own value: Spearman 0.84,
  error 0.91 K against 1.80 K for the median, AUC 0.95 for Tc ≥ 10 K (only
  26 of the 549 are above 10 K). [Likely] The PBEsol and Materials Project
  cells do not matter much for ranking.
- **The ranking is coarse below a few K.** [Likely] The network tells 10 K
  from 1 K. It does not tell 0.1 K from 1 K, where its error is about the
  size of the values.

### The candidates: what the first list got wrong

The first list put 28 K to 47 K compounds at the top. They were lithium
oxides and Mg(BC)2, which have band gaps of 1.6 to 3.8 eV in Materials
Project. The "made metals" list is not limited to metallic compounds:
**8,759 of its 26,911 have a Materials Project band gap above zero.** The network has
only ever seen metals, so its output for an insulator is meaningless, and its
spread did not warn of it. 66 of the top 100 were insulators.

Two flags were therefore **added after seeing that list** (not metallic, and
magnetic in Materials Project, because Alexandria's calculations are not
spin-polarised [Likely]). The three flags fixed in advance are unchanged.

| Funnel | Compounds |
| --- | --- |
| Made compounds listed | 26,911 |
| Not metallic in Materials Project | 8,759 |
| Magnetic in Materials Project | 3,793 |
| Flagged by the three pre-set rules | 6,748 |
| Flagged by any rule (overlapping) | 14,070 |
| Already in Alexandria (its own value is used) | 3,445 |
| Matching a known superconductor | 1,892 |
| **New and unflagged** | **9,185** |
| of those: predicted at least 10 K / 20 K / 40 K | **12 / 0 / 0** |

- **The strongest new ones** are 8 to 19 K: La3(CrN3)2 (19.0 K),
  NaVO2 (16.2), SrRhF6 (13.8), CeB4 (13.0), Ce2CrN3 (12.4), AlV6Sn (12.1),
  Li2Ta3N5 (12.0), Cr2GeC (11.2), V6GaGe (11.2), LaCeOs4 (10.7), LiRuN
  (10.5) and Cr3IrN (10.3).
- **Read these with suspicion.** [Likely] Cr, V, Mn and Ce compounds are
  where a calculation without spin fluctuations is most too high, and the
  oxide and fluoride entries (NaVO2, SrRhF6) are probably Mott or magnetic
  insulators that Materials Project calls metals. None is a Hazel
  candidate until someone has read why.
- **Mg(BC)2** (47 K before the metallic flag) is a calculated semiconductor.
  It belongs to the LiBC family of the room-temperature track (C2, Li0.5BC),
  where doping is what would make it metallic. That is a reason to read the
  track, not evidence for it.

### The queue

| Compound | Network Tc (K) | Spread | Alexandria | Pool rank in the ranking of record |
| --- | --- | --- | --- | --- |
| ScTaN2 | 12.8 | 0.18 | entry flagged unreliable | 13 |
| LiRuN | 10.5 | 0.32 | none | 62 |
| Re3Ir | 4.1 | 0.11 | none | 4 |
| Nb2GeC | 2.4 | 0.14 | 1.4 | 12 |
| V2GaN | 1.6 | 0.41 (high) | 0.9 | 6 |
| NaMgPb2 | 1.3 | 0.21 | none | 2 |
| SbTe2 | 0.9 | 0.17 | imaginary mode | 1 |
| SrAl3Ag | 0.2 | 0.07 | 0.14 | 44 |
| LiGaIr | 0.1 | 0.08 | none | 35 |
| TaNbRe2 | 0.0 | 0.07 | 0.0 | 20 |

- **The two rankings answer different questions.** The ranking of record
  scores the chance of a *measured* superconductor. The network scores a
  *calculated* Tc. A compound can be a real superconductor with a small
  calculated Tc, which is what Hazel would then show.
- **What the network says about the queue** [Likely]: most of it is a
  one-to-few-kelvin calculation. Of the pool, ScTaN2 (12.8 K) and LiRuN
  (10.5 K) stand out. Nb2ReRu, TaTiRu2, Ta2ReRu and Ti3Pb already have
  Alexandria values (10.1, 8.7, 6.4 and 5.6 K).
- **No change to the queue is made here.** It is the owner's decision, and
  the Hazel runs test the calculation itself, which the network only
  imitates.

### Where calculated Tc above 77 K sits

Alexandria's own calculations: 24 stable, unflagged compositions with
Allen–Dynes Tc of at least 77 K. They are hydrides (H6KPt, H6NiRb, H6CsNi,
H6CuLi2, H3AlK, H6Mg2Pt, H4Pd and others) and boron–carbon frameworks (C8B2X,
CB, C7B5, B2Be4N2). KInH3 and SrAuH3 of the room-temperature track are
in the same perovskite-hydride family as H3AlK (87.6 K).
- [Certain] These are calculations on cells that are mostly hypothetical.
- [Likely] They are the right place to test how far a PBE Hazel run
  agrees with a published PBEsol calculation at the high end.
- **No made compound in the 26,911 is predicted anywhere near them.**

### What follows

1. The ensemble orders Hazel candidates within the rung-4 and
   room-temperature tracks, as the plan said.
2. A reading of the 12 new compounds at 10 K or more, for magnetism and
   for what is already known, comes before any of them is proposed.
3. The Alexandria high-Tc entries are the next thing to compare with a
   Hazel run, once the benchmark has run on Hazel.

### Correction and a gap, 2026-11-28 (after the literature reading)

Found by `docs/eph-candidate-reading.md`.
- **ScTaN2 was mislabelled above.** The queue table calls its Alexandria
  entry "flagged unreliable". It is not.
  - Alexandria has two dynamically stable ScTaN2 entries with λ = 0.05 and
    0.07, too small for the Allen–Dynes formula to give a Tc: a calculated
    Tc of about 0 K.
  - A published DFPT run agrees (Li et al., PRB 2026, Tc 0.0 K).
  - Experiment finds a semiconductor or semimetal.
  - So the network's 12.8 K for ScTaN2 is simply wrong.
  - `scripts/eph_read.py` now reads such entries as 0 K. No count in the
    funnel changes.
  - The transfer check becomes 587 compositions: Spearman 0.835, error
    0.86 K against 1.70 K for the median, AUC 0.954.
- **The training rows had a hole at the weakest coupling.**
  - 447 dynamically stable entries (λ ≤ 0.11) have no Allen–Dynes Tc, and
    `cmd_export` dropped them. The network never saw a Tc = 0 metal or
    semimetal, and the test rows left them out too.
  - [Speculative] The effect on the reported AUC is small (1.7% of stable
    entries), but it is not measured.
  - Either a next run includes them at Tc = 0, or the saved networks are
    scored on them as a reported-only check.
- **Of the 13 compounds read, 2 survive as conditional candidates**
  (La3Cr2N6, Li2Ta3N5). The network's errors sit where its training could
  not reach: magnetism, insulators that Materials Project calls metals, weak
  coupling, and hypothetical orderings.

### Planned: scoring the networks on the weak-coupling rows (reported only), written 2026-11-28 before it runs

- **What.** `python scripts/eph_gpu.py predict` on
  `data/benchmarks/local-gpu/eph-weak.npz`, on the owner's laptop, where
  the networks are saved.
  - The bundle holds **442** stable Alexandria entries too weak for an
    Allen–Dynes Tc (λ ≤ 0.107, calculated Tc 0 K).
  - That is 447 less 5 with ωlog below 100 K. 52 of them are in test
    chemical systems.
- **Scaling.** `predict` takes the target scaling and the per-graph input
  scaling from the training bundle. On a 100-row check against a rehearsal
  run here, it reproduced the run's own predictions exactly.
- **Reading.**
  - Reported only: the plan's rule has been applied, and this changes no
    decision already taken.
  - If adding the 52 test-system rows to the test rows lowers the AUC
    (Tc ≥ 10 K) by more than 0.02, the 0.951 above is called optimistic
    here.
  - If 10% or more of the 442 are predicted at 10 K or more, the network's
    10 K list is called unreliable for weak-coupling compounds. The ScTaN2
    kind would then be a common error, not a single case.
- **Either way,** `export` now includes these rows at Tc = 0 by default
  (`--weak exclude` rebuilds the old bundle), so any next run trains on
  them.

**Predictions [Speculative]:**

| Outcome | Chance |
| --- | --- |
| Median predicted Tc of the 442 below 1 K | 70% |
| Under 5% of them predicted at 10 K or more | 65% |
| AUC with the 52 added falls by less than 0.01 | 70% |

### Correction, 2026-11-29: the "magnetic in Materials Project" flag missed calculated moments

**Main idea:** the flag read only Materials Project's `is_magnetic` field.
That field is False for every row whose ordering is "Unknown", even when
the calculation found a moment. La3(CrN3)2 has 2.69 μB per cell and was not
flagged. Its gate check then found it ferromagnetic in PBE
(`docs/eph-candidate-reading.md`).

- **Change:** `scripts/eph_read.py` now also flags a total moment above
  10⁻³ μB per cell. That is the threshold `scripts/build_untested_pool.py`
  already uses.
- **Files:** the corrected reading is in `docs/eph-surrogate-2026-11-29.json`
  and `docs/eph-surrogate-candidates-2026-11-29.csv`. The first reading's
  files are kept unchanged.
- **Effect on the funnel table above**, which is kept as it was:

| Funnel | Before | After |
| --- | --- | --- |
| Magnetic in Materials Project | 3,793 | 9,769 |
| Flagged by any rule (overlapping) | 14,070 | 17,408 |
| **New and unflagged** | 9,185 | 6,437 |
| of those: predicted at least 10 K | 12 | **4** |
| Highest new unflagged prediction | 19.0 K | 13.0 K |

- **The 4 that remain at 10 K or more:** CeB4 (13.0 K), Li2Ta3N5 (12.0),
  LaCeOs4 (10.7) and LiRuN (10.5).
- **The 8 now flagged** carry Materials Project moments: La3(CrN3)2, NaVO2,
  SrRhF6, Ce2CrN3, AlV6Sn, Cr2GeC, V6GaGe and Cr3IrN. The literature reading
  had already set aside 7 of them, for magnetism or other reasons. The eighth,
  La3(CrN3)2, failed its gate.
- **Threshold sensitivity:** of the rows not marked `is_magnetic`, 6,544 have
  a moment above 10⁻³ μB per cell, and 4,339 have one above 0.1. Some of
  the smallest moments may be numerical noise. A flag is a warning, not an
  exclusion.
- **[Likely] Lesson:** a network trained only on non-magnetic calculations
  ranks compounds with a high d density of states at the Fermi level near
  the top. Those are the compounds most likely to be magnetic. The moment
  flag should be checked before any reading or gate.

## Our own phonon runs: the bridge, 2026-12-26

**Main idea:** `scripts/bridge_phonon_records.py` turns a finished chain
folder into rows in the form this network's reader takes. Until now nothing
did: `eph_gpu.py` read the Alexandria release only, and the chain's
`report.json` went no further. The bridge's main use is comparing a
calculation with the prediction, not retraining.

**What a label is**, read from three files of the release (010, 050 and 092,
950 entries with a λ):

- **Broadening:** 0.030 Ry (`a2F.dos6`), not the 0.020 Ry of `report.json`'s
  headline [Certain for most entries]. Integrating the released a2F at
  0.030 Ry gives the released λ with a median difference of 0.05% or less in
  each file. At 0.020 Ry the median difference is 3.6% to 5.7%.
  - The match is not exact everywhere: 63 of 761 entries of files 010 and 050
    and 55 of 189 of file 092 differ by more than 1%. The cause is not known.
    Leaving out frequencies below 1 meV brings about a third of the 63 within
    1%.
- **Tc:** Allen–Dynes at μ* = 0.10 **with** the strong-coupling factors f1
  and f2. `report.json` uses the form without them, which the release calls
  TcMcMillan. The two differ by a median of 4.8% and by up to 28% (file 092).
  The factors need ω2, which `report.json` does not hold, so the bridge reads
  the a2F file.
- **Cell:** the primitive one (603 of 603 looked at).
- **Not the same:** the release uses PBEsol, our chain PBE, with other
  pseudopotentials, cutoffs and meshes.

**What the bridge does with a run:**

| Outcome | When |
| --- | --- |
| refused | Smoke run, unfinished, another QE version, coupling not shown to be on the fit mesh, not at zero pressure, or files that contradict each other. Also a Zr6Ga2Ni run the repository has not accepted (below): its λ is not read |
| unstable | A mode below −5 cm⁻¹. Kept as a record. The network cannot use it: its rows are stable entries only and it has no output for stability |
| held | A candidate, unless every Zr6Ga2Ni run given to the command is accepted and passes rule 1 of `docs/hazel-candidates.md`; or one whose `tr2_ph` is looser than that run's |
| check | May be compared with a prediction, may not train: a benchmark, no accepted `review.json`, an element set in the validation or test split, or a structure the release already holds |
| train | None of the above |

**Which benchmark runs are accepted:** those whose fingerprint is in
`ACCEPTED_BENCHMARKS` in `scripts/bridge_phonon_records.py`. The fingerprint is
one SHA-256 over the run's `report.json`, its `ph.in` and, for joined q-points,
`JOIN.json`. To read it, give the benchmark folder to `collect` as an ordinary
folder: it is refused, and the reason names the fingerprint. The list is empty
today, so every candidate is held, whatever a folder says.

- Only the owner adds to it, after rule 1 has been read the way
  `docs/hazel-candidates.md` says ("The rules, written before either rerun was
  submitted" and what followed them there: both joins had to pass, and after
  the reruns came back OUTSIDE no λ is read).
- The same commit writes the fingerprint into `docs/hazel-candidates.md`, beside
  the decision. A test fails when the list holds one that is not there.
- The other checks still run on an accepted folder: full mode, no imaginary
  mode, coupling on the fit mesh, λ at 0.020 Ry from 0.56 to 0.84.

**Two values of λ, and why their difference stops nothing.** `matdyn.x` adds
up the same coupling twice: as the integral of a2F (the label), with
tetrahedra, and as a simple sum over q-points (the `lambda` file)
[Certain: `PHonon/PH/matdyn.f90` at tag `qe-7.6`, lines 2611 to 2645]. The
first version of the bridge refused a run when they differed by more than 5%.
In the release that limit falls on strong coupling. Rows of 41 of the 93 3D
files that this network's reader keeps, 10,741 with a positive sum:

| Released λ | Rows | Differ by more than 5% |
| --- | --- | --- |
| below 0.25 | 1,793 | 3.9% |
| 0.25 to 0.5 | 3,992 | 3.0% |
| 0.5 to 0.75 | 2,411 | 5.2% |
| 0.75 to 1 | 1,297 | 8.7% |
| 1 to 1.5 | 991 | 21% |
| 1.5 to 2 | 193 | 46% |
| 2 to 5 | 64 | 78% |
| all | 10,741 | 7.2% |

- **What it depends on** is the part of λ that comes from the lowest
  frequencies, not λ itself. Where less than 3% of λ lies below 40 K
  (28 cm⁻¹), 1.2% of 9,184 rows differ by more than 5% (0.5% of those with λ
  of 1 to 1.5). Where more than 20% does, 92% of 382 rows differ, and at least
  87% in every range of λ; in 99% of those the integral is the smaller one.
- **What the bridge does now:** a difference above 5% is written as a flag
  into `records.json`, for the person who fills in `review.json`. The rates in
  the table are how often a released row would carry that flag.
- **What it still refuses:** a ratio (integral over sum) outside 0.24 to 9.5.
  The released rows run from 0.249 to 9.49, so this refuses none of them, at
  any λ. Six more rows have a sum at or below zero; such a run is flagged.
- **Added instead:** the a2F file must add up, within 0.1%, to the λ that
  `matdyn.x` wrote on its last line, so a file that was cut off or changed is
  refused. The release does not hold that line, so there is no rate for it; two
  aluminium runs agree to 1e-6.

**Would a few rows change the network?** Not measurably [Likely]. Five rows are 0.03% of the
18,119 fit rows, and every row has the same weight. Changing only the random
seed moves the validation error by 3% to 4% (standard deviation over 6 or 7
seeds, `data/benchmarks/local-gpu/eph-20261128/members.json`). Giving five
rows a large weight would fit five answers and not improve the rest [Likely].

**What a few rows can do** is test the network and our method:

- `eph_gpu.py export-check`, `predict` and then `bridge_phonon_records.py
  residuals` place each difference among the network's own errors on its test
  rows. Nothing is retrained and no test row is scored again. The predictions
  hold the SHA-256 of their run's `test_predictions.npz`, and `residuals`
  refuses the test rows of another run.
- Five rows show a common offset only if it is large: about 0.18 in λ or 0.45
  in ln(1 + Tc), two standard errors, if the errors are like those on the test
  rows.
- A run on a structure the release already holds gives the offset between our
  method and theirs directly, with no network error in it. `records.json`
  lists the released values beside ours. That comes before any training row:
  a row with a systematic offset teaches the offset.

**Privacy:** the records, bundles and network runs made from our own
calculations carry the name `hazel-eph-…`. `.gitignore` ignores it and
`scripts/check_hazel_privacy.py` refuses it. A network trained on a candidate's
result nearly repeats that result when it predicts the candidate [Likely], so
its `share/` folder is private too; `eph_gpu.py` refuses an `--out` without
that name.

- **Scripts that write from a run's predictions** ask for the run's own note
  first (`run_note` in `eph_gpu.py`). `scripts/eph_read.py` reads a private run
  only into names that start with `hazel-eph-`. `structure_gpu.py compare`,
  `local_gpu.py compare`, `blend_ranking.py`, `lockbox_blend.py score` and
  `nemad_outside_test.py score` refuse one. A folder without its note
  (`result.json`, `run.json` or `summary.json`) counts as private.
- **On the screen** the commands show counts, file names and why a folder was
  refused. A reason that says something of the result goes to `records.json`
  only, and so does every outcome. For a private bundle, `train` and `predict`
  print no score, and `train` writes no `live.jsonl` and nothing to the phone
  display. A count can still tell something: with one candidate,
  `export-check` writes one row only when no imaginary mode was found.
- **Not caught by the privacy check:**
  - a renamed `.npz` or `.gz` file, so also a private `share/` folder copied
    under another name without its `result.json`;
  - a table made from private predictions under another name, such as a renamed
    copy of the `.csv` that `eph_read.py` writes: it holds no record id;
  - a value typed into a document, unless it stands beside a guarded name with
    a label the check knows;
  - anything under `tests/fixtures/` or `results/zr6ga2ni/`, which are exempt
    from the path rule, the `hazel-eph-` name included.

**Not tested:** the bridge has read made-up runs, and two aluminium test runs
whose inputs were given a pressure line and an angstrom cell first. It has read
no Hazel result, and the duplicate search has not run on the real release
table. With PyTorch, on the CPU, a two-network rehearsal and predictions from
it ran on the committed weak-coupling rows with made-up targets, marked as
private; nothing ran on a GPU.

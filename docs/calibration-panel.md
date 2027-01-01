# The benchmark failed, and an eight-compound calibration panel, 2027-01-01

Written before any of the eight runs was sent. The rule below does not change after a result; a correction would be a
dated addition that says so.

## The benchmark (Zr6Ga2Ni) fails rule 1

The fresh full run of 2026-12-27 (`tr2_ph = 1.0d-18`, `alpha_mix(1) = 0.3`, `nmix_ph = 8`, 16 processes, 4 pools,
cascadelake nodes) finished all its steps, with 6 of 6 q-points and the coupling on the fit mesh.

| | Ours | Bercx et al. |
| --- | --- | --- |
| λ (ours at 0.020 Ry) | 0.8562 | 0.7019 |
| ωlog (K) | 129.9 | 147.1 |
| Allen-Dynes Tc at μ* = 0.13 (K) | 5.74 | 3.95 |
| Lowest counted mode (cm⁻¹) | 20.9 | none imaginary |

λ by broadening, 0.005 to 0.050 Ry: 0.8551, 0.8975, 0.8834, 0.8562, 0.8312, 0.8088, 0.7884, 0.7700, 0.7539, 0.7401.

- **Verdict under rule 1 (`docs/hazel-candidates.md`): it fails.** λ is 0.016 above the upper limit of 0.84. [Certain]
- The band was not widened. It already allowed for the other functional and pseudopotentials (rule 1, first note).
- **Seen after the result:** λ·ωlog² is 0.95 of the published one, so the excess in λ has the size that our softer
  phonons would give. PBE usually gives larger cells and softer phonons than PBEsol [Likely]. The meshes or the
  smearing could do it too, and nothing here tells them apart.
- Nine candidate runs were sent with it. Eight have finished and one reached its time limit. **None has been read**, and
  by rule 1 their numbers are not used.

## The panel

One compound cannot show whether our λ is off by a steady factor or by a different amount each time. Eight more
compounds that Bercx et al. calculated can. They are run with the method the nine candidates had: PBE, the same family of
pseudopotentials, 90 Ry, smearing 0.02 Ry and the same phonon settings. Their k meshes have a spacing of 0.11 to 0.15 Å⁻¹.
That is the spacing of Zr6Ga2Ni, LiGaIr and SbTe2 (0.14 to 0.15), but finer than that of cubic NaMgPb2 and LiMgPb2 (0.18)
and of CsIr2P2 (0.21 to 0.28).

| Compound | Space group | Atoms | Published λ | Published ωlog (K) | Published Tc, Allen-Dynes (K) | Measured Tc (K) |
| --- | --- | --- | --- | --- | --- | --- |
| LiGePd2 | 225 | 4 | 0.603 | 114 | 1.9 | 1.96 |
| Ti2Ga | 194 | 6 | 0.694 | 199 | 5.2 | not measured |
| TiAlPt | 194 | 6 | 0.753 | 146 | 4.7 | not measured |
| LiGa2Ir | 225 | 4 | 0.839 | 102 | 4.3 | 2.94 |
| LiGa2Rh | 225 | 4 | 0.876 | 116 | 5.4 | 2.4 |
| ZrSbRu | 216 | 3 | 0.965 | 158 | 8.9 | not measured |
| YSn3 | 221 | 4 | 1.111 | 85 | 6.0 | 7.0 |
| ZrS | 129 | 4 | 1.128 | 147 | 10.7 | not measured |

All values are from `docs/bercx-made-metals-join.csv`. They were chosen for small cells, for a spread in λ, and, for
four, for a measured Tc. On 2027-01-01 the owner answered a message that named the eight and said
the pass rule would be written before anything runs with "Build the eight".
**Not ruled on:** the limits below and what they let through, which are the main session's. Rule 1 says that after a failure
the candidates' numbers are not used, so the part under "If CONSISTENT" changes rule 1 and needs the owner's yes before
any candidate is opened.

**`decider`, 2027-01-01:** its first report advised rerunning Zr6Ga2Ni alone, in PBEsol and in PBE with a denser mesh
(60%), and said that a second published compound would change its view. Its second report, on a draft of the rule below,
put 75% on the rule being right after three changes, all made here: no number is shown before the stop condition is met;
an unstable compound counts against the panel; ωlog gets the same limit as λ, and a candidate must pass with and without
the correction. Its strongest argument against was that hiding the numbers slows the owner down. This is a summary.

**`reviewer`, 2027-01-01,** found that the meshes of three candidates are coarser than the panel's, which cut the covered
compounds from five to two.

Packages: `data/benchmarks/calibration/`, made by `scripts/prepare_calibration.py`. Each cell was relaxed with the
package's own settings from the Materials Project structure.

## The rule

For each compound, the ratio is our value over the published one: λ at 0.020 Ry, and ωlog. A compound gives a value only
from a full, finished run with every q-point and the coupling on the fit mesh.

**CONSISTENT** needs all five:

1. At least 7 of the 8 compounds give a value.
2. No compound has a counted mode below −5 cm⁻¹, even if its run gives no value otherwise. Bercx et al. found all eight
   stable, so an unstable one is a disagreement and not a missing value.
3. For λ, the standard deviation of ln(ratio) is at most 0.15.
4. For λ, no compound's ln(ratio) is more than 0.30 from the average.
5. For ωlog, the standard deviation of ln(ratio) is at most 0.15.

Anything else is **NOT CONSISTENT**. `scripts/calibration_read.py` applies the rule, and shows no number until every compound
has either a usable report or an unstable mode.

**When waiting stops:** a compound whose phonon step stops early for any reason (time limit, error, no convergence) is
resumed once with the same settings (`scripts/hpc/send_calibration.sh <folder> resume <name>`). If it still has not
finished, the panel is read with `--final` and that compound gives no value.

**If CONSISTENT, and the owner agrees:**

- **Covered: LiGaIr and SbTe2.** They have 6 and 3 atoms and the panel's mesh spacing. They are opened together and judged:
  λ and ωlog are divided by the panel's average ratios, and a compound passes only if the candidate rule (no mode below
  −5 cm⁻¹, Tc of at least 2 K at μ* = 0.13) holds **both** for its own values and for the corrected ones. The corrected λ
  must also be within the panel's published range, 0.60 to 1.13.
- **SbTe2 stays provisional even then.** Spin-orbit coupling is left out of every run here and likely matters for SbTe2
  (`docs/hazel-candidates.md`). The panel leaves it out too and has no tellurium compound, so it does not test that.
- λ and ωlog each get a 90% range: the corrected value times and divided by exp(t·SD·√(1 + 1/n)), where t is Student's
  95th percentile for n − 1 degrees of freedom (1.895 for n = 8). If Tc at the low end of both is below 2 K, the result
  is called "near the line" and not a pass.
- **Covered only after a rerun: cubic NaMgPb2, LiMgPb2 and CsIr2P2**, with a k mesh of at most 0.15 Å⁻¹. The runs they
  have used coarser meshes and stay closed until then.
- **Not covered, so they cannot pass on this panel: KInH3, Mg2RhH6, SrB3C3 and LiRuN.** The panel has no compound with
  hydrogen, boron, carbon or nitrogen. Their numbers stay "method not validated" and are shown only beside published
  calculations.
- Rule 1's failure stays on the record. The panel gives a correction; it does not turn that failure into a pass.

**If NOT CONSISTENT:** the nine are not used. The method is changed to the published recipe (PBEsol with PseudoDojo
pseudopotentials), which needs its own test before any candidate is run with it.

## What this can and cannot show

- It compares two calculations. Neither is a measurement. For the four measured compounds the published Allen-Dynes Tc is
  0.86 to 2.25 times the measured one. Our own Tc for them is reported, with no limit on it.
- **Strongest argument against it:** it is a second chance after a failure. That is why the failure stands, the rule came
  first, and the nine stay closed until the panel is read.
- With 8 compounds the rule is not sharp. If λ's true spread is 0.10 it passes about 97% of the time by point 3 alone, at
  0.15 about 57%, at 0.20 about 21%, and at 0.25 about 7% (chi-squared, normal errors assumed).

**Predictions [Speculative].** CONSISTENT 50% (the owner was told 60% before points 2 and 5 were added). Average λ ratio
above 1: 80%. Average λ ratio from 1.05 to 1.30: 65%. At least one of the eight with a mode below −5 cm⁻¹: 25%.

**Time [Likely].** In the sweep, most cells of this size took between 4 and 24 hours in `ph.x` on 16 cores. One ran into the
96-hour limit, so a run here may need a resume. Waiting in the queue is not included.

**Privacy.** The eight are published compounds. Whether our own values for them may be made public is not ruled on, so
they stay under `data/raw/hazel/` until the owner says otherwise. The privacy check accepts input files only under
`data/benchmarks/calibration/`, and `.gitignore` follows it in most places. Neither catches a panel result saved
elsewhere in the repository.

## Added 2027-01-01: the owner agrees to open two candidates if the panel passes

The owner was asked, after the rule was pushed (`9c3f945`) and before any of the eight had a result: "If the eight pass, do
you allow LiGaIr and SbTe2 to be opened and judged with the corrected numbers, with the benchmark's fail staying on
record?" The answer: "Allow opening both".

- This settles whether these two may be opened and judged. It covers no other candidate. The limits stay the main session's.
  The message the owner answered listed the panel's pass limits, but not the 90% range, "near the line" or the 0.60 to
  1.13 range.
- It is not a release. What is opened stays private until the owner says NC State's Office of Research Commercialization
  has reviewed it (`AGENTS.md`).
- `scripts/calibration_open.py` does the opening as the rule says, and was written before any result. It gives no number
  or verdict for a candidate unless the panel is CONSISTENT and both runs can be read. An unstable mode or a Tc below 2 K
  by a candidate's own values is a fail, whatever the correction says. If neither holds and the corrected λ is outside
  0.60 to 1.13, the candidate is called "not covered", which is neither a pass nor a fail.

## Owed to the footnote of `AGENTS.md`

Entry F53 is on the branch `hazel-training-bridge`, which is not merged, so these wait here until it is:

- The private folder `data/raw/local/` was lost when the cloud container was replaced, around 2027-01-01. It held private
  checks that existed nowhere else. Now: private notes are sent to the owner as a file when they are written.
- A command given to the owner fed `sacct` a word from the chain's closing `OK:` line, so it printed an error and no job
  states. Now: job numbers are taken only from lines that hold a name and a number, and the command is tried on a file
  written by the script that makes it.
- The draft of the rule above called the panel's meshes like the candidates' without a check, and for three they are not.
  Now: the spacing of both is computed from the input files before one run is used to judge another.
- The ten runs were sent before the benchmark had passed, and it failed, so the other nine cannot be used as they stand.
  The owner was told of this risk before sending.

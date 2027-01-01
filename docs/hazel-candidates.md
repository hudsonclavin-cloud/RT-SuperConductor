# Hazel candidate packages: phonons and electron-phonon coupling for rung 4

**Main idea:** each candidate is a folder of ready Quantum ESPRESSO inputs. One
command on Hazel submits six chained jobs and ends with `report.json`, which
says whether the compound has an imaginary phonon mode and what its calculated
Tc is. Run the benchmark (Zr6Ga2Ni) first: it has a published answer, so it
tests the method before the method is trusted on a compound nobody has made.

Written 2026-11-16 10:23 UTC, before any full-settings result exists. Nothing here
has run on Hazel. The chain was rehearsed on this session's machine only
(results at the end).

## What is in the package

| Folder in `data/benchmarks/candidates/` | Compound | Role | Structure | Atoms | Status |
| --- | --- | --- | --- | --- | --- |
| `zr6ga2ni` | Zr6Ga2Ni | Benchmark: Bercx et al. calculated λ = 0.70, isotropic Tc 5.5 K (`docs/bercx-published-check.md`) | P-62m | 9 | ready |
| `re3ir` | Re3Ir | Rung 4 candidate, pool rank 19 | Pm-3m (Cu3Au type) | 4 | ready. **Update 2026-11-16 15:07 UTC: failed the pre-check (see the last section); do not submit a full run** |
| `sbte2` | SbTe2 | Rung 4 candidate, pool rank 39 | P-3m1 (CdI2 type) | 3 | ready |

Each folder holds:

- `run/scf_fit.in`, `run/scf.in`, `run/ph.in`, `run/q2r.in`, `run/matdyn.in`:
  the five inputs, at full settings;
- `smoke-edits.tsv`: the coarse meshes a smoke run swaps in;
- `chain.conf`: what the job script copies and the phonon job's time limit;
- `package.json`: the relaxed cell, the meshes and a checksum for every input;
- `<name>.cif`: the relaxed structure, for viewing.

The pseudopotentials are in `data/benchmarks/candidates/pp/` (norm-conserving
ONCV, PBE, scalar-relativistic). They are in the repository because compute
nodes have no internet.

## What was left out, and why

The literature check (`docs/rung4-plan.md`) left six shortlisted compounds
that nobody was found to have made. Two are packaged. The other four:

| Compound | Why it is not packaged |
| --- | --- |
| La3Pb | No lanthanum pseudopotential in the set I could download. It can be added if a La file from the same family is supplied. |
| NaYbPb2, CaYbPb2 | Ytterbium's 4f electrons. A standard calculation of this kind is not reliable for them, and the physics proxy already failed on f-element compounds. |
| AcYbTl2 | Actinium is radioactive, so no lab would make it, and it has the same f-electron problem. |

## Method, and what it cannot tell you

- **Programs:** `pw.x`, `ph.x`, `q2r.x` and `matdyn.x` from Quantum ESPRESSO
  7.6, the version `scripts/hpc/setup_qe_env.sh` installs.
- **Route:** `ph.x` with `electron_phonon = 'interpolated'`, then `q2r.x` and
  `matdyn.x` with `la2F`. This uses no Wannier functions.
  - The niobium and tantalum benchmarks failed their band and symmetry checks
    in the Wannier step (`docs/hazel-runbook.md`, section 7). This route has
    no such step to tune.
  - [Likely] It is also less precise than a converged EPW run, because the
    coupling is interpolated from a coarse phonon grid.
- **Settings:** plane-wave cutoff 90 Ry, Marzari-Vanderbilt smearing 0.02 Ry,
  PBE. Each structure was relaxed here with the same settings, to a residual
  pressure under 0.1 kbar.
- **Limits.**
  - [Certain] This route has not been benchmarked in this project. That is
    what Zr6Ga2Ni is for.
  - [Certain] Spin-orbit coupling is left out. [Likely] It matters for SbTe2,
    because Sb and Te are heavy and Sb2Te3's bands depend on it.
  - [Certain] The calculation assumes the ordered structure in the table.
    [Likely] A lab melting 75% Re with 25% Ir would get a disordered hexagonal
    alloy, not ordered Re3Ir (see "Second read"). The calculation says
    nothing about that alloy.
  - Calculated Tc ran 1.1 to 2.8 times above measured in the Bercx comparison,
    so read it as an upper bound.

## Rules, written before any full-settings result

1. **Benchmark rule (Zr6Ga2Ni).** The method passes if λ at the 0.020 Ry
   broadening is within ±20% of Bercx et al.'s 0.70, that is 0.56 to 0.84, and
   no phonon mode is imaginary.
   - The band is wider than Stage 1's ±15% because Bercx et al. used PBEsol
     and different pseudopotentials.
   - If the benchmark fails, the candidates' numbers are not used. They are
     reported as "method not validated".
2. **Candidate rule (rung 4, step 5, unchanged).** A candidate goes forward
   only with no imaginary mode (nothing below −5 cm⁻¹) and an Allen-Dynes Tc
   of at least 2 K at μ* = 0.13, at the 0.020 Ry broadening.
3. **Smoke runs give no verdict.** Their meshes are too coarse.

**Predictions [Speculative].**

| Outcome | Chance |
| --- | --- |
| Zr6Ga2Ni passes the benchmark rule | 55% |
| Re3Ir has an imaginary mode at full settings | 55% |
| SbTe2 has an imaginary mode at full settings | 45% |
| At least one of the two candidates passes the candidate rule | 25% |

What I had already seen when writing these: the Re3Ir rehearsal's first three
phonon points on smoke meshes, which show a threefold mode at −39 cm⁻¹ at the
zone centre. A coarse mesh produced a false imaginary mode for niobium before
(`docs/hazel-runbook.md`, PBEsol follow-up), so this moves the Re3Ir number
only a little above even. No Zr6Ga2Ni or SbTe2 phonon had been run.

## Running it on Hazel

Do sections 3 to 5 of `docs/hazel-runbook.md` first (first login, the conda
environment, the hello-world job). Then, on the login node:

1. Get the repository and activate the environment.
   ```bash
   cd /share/<group>/<unity_id> && git clone https://github.com/hudsonclavin-cloud/RT-SuperConductor.git
   ```
   ```bash
   cd RT-SuperConductor && conda activate rtsc-qe
   ```
2. See what would be submitted. Nothing runs.
   ```bash
   DRY_RUN=1 scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni /share/<group>/<unity_id>/rtsc/zr6ga2ni-smoke compute normal 16
   ```
3. Smoke run: coarse meshes, to check that every program starts and the jobs
   chain. Use the partition and QOS that `sa` showed you.
   ```bash
   scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni /share/<group>/<unity_id>/rtsc/zr6ga2ni-smoke compute normal 16
   ```
4. Watch it.
   ```bash
   squeue -u $USER
   ```
5. When the last job has gone from the queue, read the report.
   ```bash
   cat /share/<group>/<unity_id>/rtsc/zr6ga2ni-smoke/run/report.json
   ```
   A smoke report should say `"verdict": "smoke run: checks the tools only, no verdict"`
   and list ten rows under `lambda_by_broadening`. If a job failed, its
   messages are in `logs/` in the run directory.
6. Full run of the benchmark. A new run directory, and `CHAIN_MODE=full`.
   ```bash
   CHAIN_MODE=full scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni /share/<group>/<unity_id>/rtsc/zr6ga2ni-full compute normal 16
   ```
7. If the benchmark passes rule 1, run the two candidates the same way, with
   `re3ir` and `sbte2` in place of `zr6ga2ni`.
   - **Update 2026-11-16 15:07 UTC:** run `sbte2` only. Re3Ir failed its
     pre-check, and the job script refuses a full run of it.
8. Copy each `report.json` (and `run/lambda`, `run/*.dyn*`, `run/scf.out`) back
   into the repository under `results/<name>/`. The work area is wiped after
   about 30 days.

**If the phonon job hits its time limit**, resubmit from that step. It
continues where it stopped:

```bash
CHAIN_MODE=full START_AT=ph scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni /share/<group>/<unity_id>/rtsc/zr6ga2ni-full compute normal 16
```

**Time.** [Speculative] On 16 cores a smoke run should take under an hour in
total, and a full run 5 to 20 hours, nearly all of it in the phonon job. These
are scaled from the rehearsal on 2 cores, not measured on Hazel.

## Reading `report.json`

| Field | Meaning |
| --- | --- |
| `lowest_frequency_cm1`, `imaginary_mode` | The lowest phonon frequency at any calculated point. Below −5 cm⁻¹ counts as imaginary: the structure is not stable as drawn. |
| `lambda_by_broadening` | λ and ωlog at ten broadenings. If λ changes a lot between rows, the result is not converged. |
| `headline` | The 0.020 Ry row, with Allen-Dynes Tc at μ* = 0.10 and 0.13. |
| `scf_pressure_kbar`, `scf_total_force_ry_bohr` | Should be near zero. They check the cell is relaxed. |
| `verdict` | The candidate rule applied. For the benchmark, apply rule 1 by hand to `headline.lambda`. |
| `coupling_fit_mesh` | Added 2026-11-29. The k mesh inside `tmp/<prefix>.a2Fsave` against the one in `scf_fit.in`. λ and Tc count, for the benchmark's rule 1 too, only when `matches` is true. Keep `tmp/` until the report has run: without it the verdict is "coupling unverified". |

## Second read of the two candidates

One more low-tier reader each, independent of the first
(`data/benchmarks/rung4/second-read.csv`). Both read titles and abstracts
only.

| Compound | Found as made? | What the reader did find |
| --- | --- | --- |
| Re3Ir | No | Rhenium and iridium form disordered solid solutions, cubic on the iridium side and hexagonal on the rhenium side. No ordered compound near 75% rhenium was reported, and no superconductivity for any Re-Ir alloy. |
| SbTe2 | No | Every result was Sb2Te3. It superconducts only under pressure (about 7 K above 30 GPa, Zhu et al. 2013). |

- [Likely] Neither compound has been made. Two short searches finding nothing
  is weak evidence, and neither reader checked a phase-diagram database.
- [Likely] For Re3Ir the more important finding is the solid solution. The
  ordered structure the calculation assumes may not be what forms.

## Rehearsal on this machine, 2026-11-16 10:48 UTC

The Re3Ir package ran through all six steps in smoke mode on 2 cores, with
the same job script and `LOCAL=1` in place of the scheduler.

| Step | Result |
| --- | --- |
| Dense ground state, ground state | Finished in about 4 and 1 minutes. |
| Phonons (4 points, coarse meshes) | About 2 hours 10 minutes in total. The job was cut off at this machine's 2-hour limit and resumed with `START_AT=ph`; it continued at the fourth point and did not start over. |
| Force constants, a2F and λ, report | 2, 32 and 2 seconds. |

**What the rehearsal fixed.**

- **The report lost the package.** The job runs it from inside `run/` with the
  path `.`, and it then looked for `package.json` in the wrong folder, so the
  formula was missing and a smoke run was not labelled as one. Fixed, with a
  test.
- **The report's reading of the λ table** was written from the documentation.
  It matches what `matdyn.x` really writes. The test now uses real lines.
- **Zr6Ga2Ni had lost its symmetry.** The Materials Project's rounded
  coordinates gave 2 symmetry operations instead of 12, which makes every
  step several times more expensive. The generator now symmetrises a
  structure before relaxing it.

- **SbTe2's phonon step would have crashed on Hazel.** `ph.x` stopped with
  "divide_class: Wrong classes for D_3d" because the cell was drawn in the
  Materials Project's orientation, not Quantum ESPRESSO's. The pre-check
  below found it (11:00 UTC). The generator now writes hexagonal cells in
  Quantum ESPRESSO's orientation, and SbTe2's inputs were regenerated. The
  atoms and the physics are unchanged.

**What the smoke numbers show, and do not.** Re3Ir on the coarse meshes has
imaginary modes at two of its four points: −39 cm⁻¹ (threefold) at the zone
centre and −89 cm⁻¹ at the zone corner. Its λ of 2.6 comes from those soft
modes and means nothing. [Speculative] Two points agreeing makes a real
instability more likely than the single point I had seen when I wrote the
prediction, but rule 3 stands: no verdict from a smoke run.

**Rehearsed end to end: Re3Ir only.** For Zr6Ga2Ni and SbTe2 the ground
state and the start of the phonon step (where `ph.x` checks the symmetry) were
run here; the later steps were not. Zr6Ga2Ni's relaxation converged at 13:12
UTC with 12 symmetry operations, zero residual pressure and a total force of
0.00007 Ry/bohr. Its last step, saving the wavefunctions, failed because this
machine's disk was full; the relaxed cell and the final pressure were already
written, and the package needs nothing else from it.

**Not rehearsed:** the Slurm path itself (`sbatch`, job dependencies). The
EPW chain uses the same submit function and has not run on Hazel either. The
dry run in step 2 above is the first check of it.

## Stability pre-check at single points, planned 2026-11-16 10:48 UTC, before any result

**Why.** Hazel time is better spent on candidates that are not already known
to be unstable. One phonon point at full ground-state settings is cheap enough
to run here.

**What.** For Re3Ir and SbTe2: the package's own `scf.in` unchanged (full
k mesh), then `ph.x` at the zone centre only, with no electron-phonon step.
(Note, 2026-11-29: the `la2F` line was later removed from every package's
`scf.in`. It only writes an extra eigenvalue file, so it has no effect on the
frequencies or on any pre-check. See the correction of 2026-11-29.)
For Re3Ir also the zone corner (½ ½ ½), where the smoke run was softest.

**Rule.**

- A mode below −5 cm⁻¹ at full settings means the candidate fails the
  candidate rule now. It is still left in the package, marked as failed, and
  not submitted.
- No imaginary mode at these points proves nothing about the other points.
  The candidate stays in the queue for Hazel.

**Prediction [Speculative].** Re3Ir imaginary at one of its two points: 60%.
SbTe2 imaginary at the zone centre: 20% (instabilities in layered compounds
are more often away from the centre).

## Pre-check at the zone centre: results, and a correction to the rule, 2026-11-16 14:44 UTC

Written while Re3Ir's zone-corner run was still going, so that result is not
known here. The correction below cannot affect it: it applies at the zone
centre only.

**Results at full ground-state settings (cm⁻¹).**

| Compound | Raw output from `ph.x` | With the acoustic sum rule (`dynmat.x`) | Unstable at the centre? |
| --- | --- | --- | --- |
| Re3Ir | 11.8 (×3), 77.9 (×3), 114.4 (×3), 126.6 (×3) | 0 (×3), 76.9 (×3), 113.8 (×3), 126.1 (×3) | No |
| SbTe2 | −10.7 (×2), 3.8, 74.0 (×2), 92.0 (×2), 109.9, 141.2 | 0 (×3), 74.6 (×2), 92.7 (×2), 109.7, 141.3 | No |

- **Re3Ir.** The threefold mode that sat at −39 cm⁻¹ on the smoke meshes is at
  +78 cm⁻¹ on the full mesh. It was an artifact of the coarse mesh, as
  niobium's was.
- **SbTe2.** No optical mode is soft. Predicted 20% unstable here; it is not.

**Correction to the rule (made after seeing SbTe2's numbers; labelled so).**

- The rule said "a mode below −5 cm⁻¹ fails". Read literally, SbTe2's −10.7
  cm⁻¹ fails it. That reading is wrong, and the rule was badly written.
- [Certain] Those three modes are the whole crystal sliding in one direction.
  In the output file every atom moves the same way by the same amount (0.574
  to 0.579). Sliding a crystal costs no energy, so their true frequency is
  exactly zero. `ph.x` does not impose this; the later steps do.
- The rule now reads: **a mode below −5 cm⁻¹ fails, except the three
  whole-crystal translations at the zone centre.** A soft mode of any other
  kind at the centre still fails, and so does any soft mode away from it.
- `scripts/phonon_chain_report.py` had the same fault and would have marked
  SbTe2 as failed on Hazel. It now leaves those three modes out, lists them
  under `zone_centre_translations_cm1`, and has tests for both directions
  (a translation is excused; a soft optical mode at the centre is not).
- Changing a rule after a result is what the rules are meant to prevent. The
  owner can veto this one. The evidence is the atom displacements above and
  the `dynmat.x` column, both from files in this session's scratch space.

**What this does not show.** One point per compound. Neither result says the
compound is stable elsewhere in the zone.

## Pre-check at Re3Ir's zone corner: it fails, 2026-11-16 15:07 UTC

**Result.** At the zone corner (½ ½ ½), with the package's own ground-state
settings, Re3Ir has one mode at **−62.5 cm⁻¹**. The other eleven are between
84 and 148 cm⁻¹. All the numbers are in
`data/benchmarks/candidates/precheck.csv`.

| Point | Smoke meshes (k 6³) | Full settings (k 12³) |
| --- | --- | --- |
| Zone centre, lowest mode that counts | −39.0 | +77.9 |
| Zone corner, lowest mode | −88.8 | −62.5 |

**Verdict under the rule: Re3Ir fails the candidate rule.** The prediction
gave 60% to an imaginary mode at one of the two points.

- In the unstable mode the three rhenium atoms move and the iridium atom
  stays still. This is not a translation and it is not at the zone centre,
  so the correction in the section above does not touch it.
- [Likely] The instability is real at these settings. It means ordered Re3Ir
  in this structure would distort into a larger cell. Together with the second
  reader's finding (rhenium and iridium form disordered alloys), it says this
  structure is probably not what forms.
- [Speculative] It might not survive a denser k mesh. The zone-centre mode
  moved by 117 cm⁻¹ between the two meshes, and this one moved by 26 in the
  stable direction. I put about 25% on a denser mesh removing it. That was
  not tested: one more point at k 18³ is about five hours on this machine.

**What changed in the repository.**

- `data/benchmarks/candidates/re3ir/PRECHECK_FAILED.txt` records the result.
  The package itself is unchanged.
- `scripts/hpc/submit_phonon_chain.sh` refuses a full run of a package that
  carries that file, unless `ALLOW_FAILED=1` is set. A smoke run still
  works, because Re3Ir is the one package rehearsed end to end.

**Where rung 4 stands.**

- Of six never-made shortlist compounds, four could not be calculated, one
  has failed, and one (SbTe2) is still open after a single point.
- The prediction "at least one of the two candidates passes the candidate
  rule" was 25%. [Speculative] With Re3Ir out it is about 15%.
- [Likely] The next shortlist needs two filters before ranking, not after: a
  stability check like this one, and what a lab can make (no radioactive
  elements, and a phase diagram that shows a compound and not a solid
  solution).

## Update, 2026-11-16 19:11 UTC: Hazel storage granted

The HPC staff granted a Research Storage folder and sent their own Quantum
ESPRESSO test commands. What changes for the steps in "Running it on Hazel"
is in `docs/hazel-runbook.md` ("Update, 2026-11-16 19:11 UTC"). In short:

- Install the environment in Research Storage, run in `/share`, and copy
  each finished run directory to Research Storage as well as its report into
  the repository.
- `MEM=16G` in front of the submit command requests memory; the partner
  nodes need `PH_TIME=01:55:00` and resubmission with `START_AT=ph`.
- Access ends 2027-05-07.

## Update, 2026-11-17 17:00 UTC: the report now recognises translations for atoms of any mass

**What was wrong.** The rule sets aside the three whole-crystal translations
at the zone centre. The report recognised one only if every atom moved by
nearly the same amount. In NaMgPb2 and LiMgPb2 the atoms differ a lot in
mass and ph.x leaves the translations impure, so they were not set aside
(`docs/rung4-shortlist2.md`). Had they come out negative, the report would
have called a stable compound unstable.

**The fix.** The report reads each atom's mass from the file's header and
measures how much of a mode is the crystal sliding as a whole: the
mass-weighted overlap with a pure translation. An optical mode at the zone
centre carries no net momentum, whatever the masses, so its overlap is near
zero.

| File (zone centre) | Overlap of the three lowest modes | Largest overlap of any other mode |
| --- | --- | --- |
| NaMgPb2 | 0.996 | 0.07 |
| LiMgPb2 | 0.999 | 0.04 |
| CsIr2P2 | 0.996 to 1.000 | 0.09 |

- A mode counts as a translation at 0.9 or more, and only at the zone
  centre.
- The three real files are test fixtures (`tests/fixtures/phonon/`). The
  tests check that the translations are found, that a soft optical mode
  still counts, and that the same pattern away from the zone centre still
  counts.
- No verdict changes. With the fix the lowest counted modes at the zone
  centre are 60.4 (NaMgPb2), 72.3 (LiMgPb2) and 50.8 cm⁻¹ (CsIr2P2), the
  same as the sum-rule check gave.
- Files without a header fall back to the earlier test.

## Rehearsal of the new packages on this machine, 2026-11-17 19:31 UTC

**Main result:** the whole six-step chain now runs end to end, in smoke
mode, for NaMgPb2 and SbTe2 as well as Re3Ir. Nothing had to be fixed. The
same job script was used with `LOCAL=1` in place of the scheduler, on 4
cores.

| Step | NaMgPb2 | SbTe2 |
| --- | --- | --- |
| Dense ground state | 52 s | 188 s |
| Ground state | 12 s | 36 s |
| Phonons with electron-phonon coupling (coarse meshes) | 22 min (3 points) | 91 min (4 points) |
| Force constants | 2 s | 2 s |
| a2F and λ | 10 s | 14 s |
| Report | 2 s | under 1 s |
| **Whole chain** | **24 min** | **95 min** |

- SbTe2's phonon step shared the processors with other work for part of
  its run, so 91 minutes overstates it.
- Each report says `"verdict": "smoke run: checks the tools only, no
  verdict"`, as it should.

**The report's new translation test, on real chain output.**

| Compound | Translations set aside (cm⁻¹) | Lowest counted mode (cm⁻¹) | Imaginary? |
| --- | --- | --- | --- |
| NaMgPb2 | 21.8, 21.8, 21.8 | 38.0 | No |
| SbTe2 | −11.3, −11.3, 16.4 | 37.4 | No |

- [Certain] For SbTe2 two translations are at −11.3 cm⁻¹, below the −5
  limit. The report set them aside and did not call the compound unstable.
  That is the case the fix of the same day was written for.

**What the smoke numbers show, and do not.** λ came out at 0.85 for NaMgPb2
and 0.39 for SbTe2. NaMgPb2's ranges from 0.81 to 3.06 across the ten
broadenings, which means it is not converged on these coarse meshes. Rule 3
stands: no verdict from a smoke run.

**Not yet rehearsed:** CsIr2P2 (running), LiMgPb2 and Zr6Ga2Ni. Zr6Ga2Ni has
nine atoms; its smoke run may be too long for this machine's two-hour limit
on a job and will be continued from saved work as needed. The Slurm path
itself still cannot be rehearsed here.

## Rehearsal: CsIr2P2 also runs end to end, 2026-11-17 23:54 UTC

The CsIr2P2 package completed all six steps in smoke mode, with nothing to
fix. It is the first body-centred tetragonal cell to go through the last
three steps (force constants, λ, report).

| Step | CsIr2P2 |
| --- | --- |
| Dense ground state, ground state | 5 min and 84 s |
| Phonons with electron-phonon coupling (4 points, coarse meshes) | about 4.8 hours on 4 cores |
| Force constants, a2F and λ, report | 1 s, 9 s, under 1 s |

- The phonon step was cut three times by this machine's two-hour limit on a
  job and continued from saved work each time. On Hazel's ordinary nodes it
  would run through; on the partner nodes it needs the same resubmission
  with `START_AT=ph`.
- Report: translations set aside at −7.8, 11.7 and 11.7 cm⁻¹; lowest
  counted mode 28.0 cm⁻¹; no imaginary mode; verdict "smoke run: checks the
  tools only, no verdict".
- Smoke λ is 0.60 and ranges from 0.29 to 1.73 across broadenings: not
  converged, and no verdict.

**Rehearsed end to end so far:** Re3Ir, NaMgPb2, SbTe2, CsIr2P2. LiMgPb2
and the Zr6Ga2Ni benchmark are running.

**For planning Hazel time.** [Speculative] CsIr2P2's full run (finer
meshes and more phonon points; I have not counted them) is the most expensive of the candidates:
roughly 20 to 40 times this smoke run in processor time. On 16 cores that
is a day or more, so it belongs on the ordinary nodes, not the two-hour
partner queue.

## Rehearsal: LiMgPb2 passes; Zr6Ga2Ni under way, 2026-11-18 02:01 UTC

- **LiMgPb2** ran all six steps in smoke mode with nothing to fix: dense
  ground state 30 s, ground state 11 s, phonons about 13 minutes (after one
  container restart), then seconds for the rest. Translations set aside at
  14.7 cm⁻¹ (×3); lowest counted mode 43.7 cm⁻¹; no imaginary mode.
- **Rehearsed end to end:** Re3Ir, NaMgPb2, LiMgPb2, SbTe2, CsIr2P2. Every
  candidate package has now been through the whole chain once.
- **Zr6Ga2Ni, the benchmark, is running.** Its two ground-state steps took
  13 minutes and 3 minutes on 4 cores. The smoke phonon step has two points;
  the first has 18 mode groups at about 15 minutes each.

**For planning Hazel time.** [Speculative] From that pace, the benchmark's
smoke run needs about 10 hours of 4 cores here, so roughly 2 to 3 hours on
16 Hazel cores. That is longer than the "under an hour" guessed above, and
it does not fit one two-hour job on the partner nodes. Submit the smoke run
on the ordinary nodes (`compute normal 16`), or expect one resubmission
with `START_AT=ph` on the partner nodes.

## Correction to the benchmark's smoke-run time, and a better first job, 2026-11-18 04:02 UTC

**What was wrong.** The section above says the Zr6Ga2Ni smoke run needs
"about 10 hours of 4 cores here, so roughly 2 to 3 hours on 16 Hazel
cores". That was scaled from its first six mode groups, which were the
cheap ones. The original text is kept.

**What the run shows now.** Ten of the 18 mode groups at the first of two
points are done. The first six took about 15 minutes each on 4 cores; the
next four, which each hold two modes, took about 30 minutes each.

- [Speculative] Whole smoke phonon step here: about 15 hours of 4 cores.
  On 16 Hazel cores that is roughly 4 to 6 hours, if it scales reasonably.
- [Certain] That is too long for a first check of the tools.

**A better first job on Hazel: the NaMgPb2 smoke run.** What a smoke run
checks (that every program starts, that the jobs chain, that the report is
written) does not depend on the compound. NaMgPb2's whole chain took 24
minutes on 4 cores here, so a few minutes on 16.

| Order on Hazel | Job | Why |
| --- | --- | --- |
| 1 | `DRY_RUN=1` of the NaMgPb2 package | Nothing runs; shows what would be submitted |
| 2 | NaMgPb2 smoke run | Minutes. Checks the tools, the scheduler and the chain |
| 3 | Zr6Ga2Ni **full** run, ordinary nodes | The benchmark. Its smoke run is optional: it costs hours and checks little that step 2 and this machine's rehearsal have not |
| 4 | Candidates, if the benchmark passes rule 1 | CsIr2P2 full, then SbTe2, then cubic NaMgPb2 last (changed 2026-11-19: the cubic form is probably not NaMgPb2's stable one; see `docs/rung4-shortlist2.md`, "Alexandria check"). Tetragonal NaMgPb2 packaged 2026-11-19; it failed its pre-check, so the order is unchanged (last section) |

- Use `data/benchmarks/candidates/namgpb2` in place of
  `data/benchmarks/candidates/zr6ga2ni` in steps 2 to 5 of "Running it on
  Hazel" above.
- The Zr6Ga2Ni smoke chain is still being run here to its end, so that the
  benchmark package is known to complete all six steps before Hazel time is
  spent on it.

## Rehearsal: the Zr6Ga2Ni benchmark runs end to end, 2026-11-18 09:45 UTC

**Main result:** the benchmark package completed all six steps in smoke
mode, with nothing to fix. Every package in the Hazel queue has now been
through the whole chain on this machine.

| Step | Zr6Ga2Ni (4 cores) |
| --- | --- |
| Dense ground state, ground state | 13 min and 3 min |
| Phonons with electron-phonon coupling (2 points, 18 mode groups each) | about 9.2 hours, in five stretches |
| Force constants, a2F and λ, report | 2 s, 61 s, under 1 s |
| **Whole chain** | **about 9.5 hours** |

- The phonon step was cut four times by this machine's two-hour limit and
  continued from saved work each time. Each cut lost the mode group in
  progress, and one stretch shared the processors with a test run, so 9.5
  hours overstates the computing needed.
- Report: translations set aside at −13.3 (×2) and 14.0 cm⁻¹; lowest counted
  mode 31.8 cm⁻¹; no imaginary mode; verdict "smoke run: checks the tools
  only, no verdict".
- Smoke λ is 1.03, ranging from 0.78 to 1.38 across broadenings. The
  published value is 0.70. [Certain] This is not a result: the smoke run
  uses 2 phonon points and coarse meshes, and rule 3 allows no verdict from
  it. The benchmark is judged on the full run only.

**One measured time, in place of the two estimates above.** The benchmark's
smoke run took about 9.5 hours on 4 cores here, about 38 core-hours.
[Speculative] On 16 Hazel cores that is 2.5 to 4 hours. My first estimate
(2 to 3 hours) was nearer than my correction (4 to 6 hours); both were
scaled from too little of the run. The advice in the section above stands:
smoke-test with NaMgPb2, then run the benchmark in full on the ordinary
nodes.

**Rehearsed end to end:** Zr6Ga2Ni, NaMgPb2, LiMgPb2, SbTe2, CsIr2P2 and
Re3Ir. **Still not rehearsed, and not possible here:** the Slurm path.

## Update, 2026-11-18 16:59 UTC: the report shows which Quantum ESPRESSO ran

`report.json` now has a `quantum_espresso` section, read from the first
and last lines that every Quantum ESPRESSO program writes ("Program PWSCF
v.7.6 starts…", "Number of MPI processes", "JOB DONE."). For each of the
five steps it records the program, its version, how many MPI processes it
ran on, and whether it finished; then:

| Field | Must be |
| --- | --- |
| `is_quantum_espresso` | true: every output was written by a QE program |
| `matches_validated_version` | true: every step ran 7.6, the version all benchmarks here used |
| `all_finished` | true: all five steps printed "JOB DONE" |
| `mpi_processes` of the ground-state and phonon steps | the cores requested (16 on Hazel). 1 means the parallel launch failed |

- Checked on the NaMgPb2 rehearsal here: all five steps 7.6, finished,
  4 processes for the parallel steps and 1 for the two serial ones.
- Before any λ from Hazel is read, these must hold. Otherwise the number is
  not used.

## Candidate results stay private, 2026-11-19 00:34 UTC

**The owner's decision (2026-11-19):** Hazel results for the candidate
compounds (NaMgPb2, CsIr2P2, SbTe2, LiMgPb2) are not committed or published
until NC State's Office of Research Commercialization has reviewed them.

**Why.** NC State's patent policy (POL 10.00.01) counts an invention made
with "substantial use of University resources" as the university's, and
defines resources as anything "available to the INVENTOR because of the
INVENTOR'S affiliation with the University" (§2.7, §5.1). Hazel is such a
resource. The same policy asks inventors to report a publication "sufficiently
in advance" because publication "can be an immediate bar to patentability in
most foreign countries" (§6.2). This repository is public.

**What changes.**

- Step 8 of "Running it on Hazel" above (copy each report into
  `results/<name>/`) now applies to the benchmark, Zr6Ga2Ni, only. It is an
  already-published compound and is exempt.
- Candidate results are kept under `data/raw/hazel/`, which git ignores.
  `.gitignore` also ignores everything under `results/` except the
  benchmark, and `AGENTS.md` carries the rule for later sessions.
- What is already public stays as it is: the candidates' names (since
  2026-11-06 and 2026-11-16), their packages, and the single-point stability
  pre-checks. Nothing here deletes it, and deleting it would not undo the
  disclosure.

## Tetragonal NaMgPb2: packaged, failed its pre-check, not queued, 2026-11-20 01:35 UTC

**Main idea:** NaMgPb2 now has a package for its layered form,
`namgpb2tet`, which both Alexandria and the check here put below the cubic
one in energy. It passed the stability pre-check at Γ and A and failed at
M (½ ½ 0), −14.5 cm⁻¹. It is not submitted. Details:
`docs/rung4-shortlist2.md`, "Tetragonal NaMgPb2".

| Folder in `data/benchmarks/candidates/` | Compound | Structure | Atoms | Status |
| --- | --- | --- | --- | --- |
| `namgpb2tet` | NaMgPb2, layered form | P4/mmm, from Alexandria `agm001144382` | 4 | **failed the pre-check at M**; carries `PRECHECK_FAILED.txt`, so a full run is refused. Rehearsed end to end in smoke mode |

**Candidate order after the benchmark passes (unchanged):** CsIr2P2, then
SbTe2, then cubic NaMgPb2 last.

- The cubic NaMgPb2 smoke run stays the first Hazel job. It checks the
  tools, and that does not depend on which form is stable.
- [Likely] The failure is a further point against the cubic package too:
  NaMgPb2's lowest-energy form is probably a distorted structure that
  neither package holds.
- The first version of this section (2026-11-19, written before M had
  finished) put the tetragonal package second in the queue. That is
  withdrawn.

## Update, 2026-11-22: the request to the Office of Research Commercialization is sent

The owner reports that the email to NC State's Office of Research
Commercialization has been sent. Nothing changes until the Office says it
has reviewed the results:
- Hazel results for candidate compounds stay under `data/raw/hazel/`.
- They are not committed or quoted (AGENTS.md).
- The Zr6Ga2Ni benchmark stays exempt.

The queue is also unchanged: CsIr2P2, then SbTe2, then cubic NaMgPb2.
Cycle 6 moved CsIr2P2 from cycle 3's top 50 to 107th of shortlist 3's 571.
That is a mark against it, not a reason to reorder: it is in the queue
for its family and its calculation (`docs/rung4-shortlist3.md`).

## LiGaIr added to the Hazel queue, 2026-11-23 18:14 UTC

**Main idea:** the owner asked for LiGaIr to be queued (2026-11-23). It
passed its stability pre-check at all four points, and its package ran
the whole six-step chain here in smoke mode with nothing to fix.

| Folder in `data/benchmarks/candidates/` | Compound | Structure | Atoms | Status |
| --- | --- | --- | --- | --- |
| `ligair` | LiGaIr, rank 35 of shortlist 3's 571 (`docs/rung4-shortlist3.md`) | P6₃/mmc, from the Materials Project (`mp-aaacqrxq`), relaxed at the package settings | 6 | **queued.** Passed the pre-check at Γ, A, M and L (lowest counted mode 42.4 cm⁻¹, at M). Rehearsed end to end in smoke mode |

**Package**
- Meshes: k 12×12×8 for the ground state, 24×24×16 for the dense ground
  state, q 4×4×2 for phonons, 24×24×16 for the interpolation.
- 90 Ry; phonon job limit 24 hours.
- The package's `run/scf.in` is the file the pre-check used, unchanged.
  - Note, 2026-11-29: except for the `la2F` line, removed later, which has
    no effect on the frequencies (correction of 2026-11-29).
- The pseudopotentials are the shared ONCV set in `pp/`.

**Smoke rehearsal on this machine** (`LOCAL=1`, 4 cores, coarse meshes)

| Step | Time |
| --- | --- |
| Dense ground state | 217 s |
| Ground state | 51 s |
| Phonons with electron-phonon coupling (4 coarse points) | 3 h 49 min |
| Force constants | 2 s |
| a2F and λ | 34 s |
| Report | 3 s |
| **Whole chain** | **about 3 h 55 min** |

- The report says `"verdict": "smoke run: checks the tools only, no
  verdict"`, as it should.
- Its zone-centre translations (−5.7, −5.7, −4.2 cm⁻¹) were set aside, and
  no mode was called imaginary.
- The smoke coupling numbers are not quoted. Smoke runs give no verdict,
  and candidate coupling values stay out of the repository under the
  2026-11-19 rule.

**Time on Hazel** [Speculative, scaled from the full-mesh pre-check here]
- The full phonon step has about 8 to 10 irreducible points on the 4×4×2
  grid. The four pre-check points took 2 to 6 hours each on 4 cores.
- Estimate: 12 to 24 hours on 16 cores.
- If the job hits its 24-hour limit, resubmit with `START_AT=ph`. It
  continues where it stopped.

**Candidate order after the benchmark passes (changed 2026-11-23):**
CsIr2P2, then **LiGaIr**, then SbTe2, then cubic NaMgPb2 last.
- LiGaIr goes ahead of SbTe2 because it passed its pre-check at four
  points against SbTe2's one.
- Its relative LiGa2Ir has been made and superconducts at 2.94 K.
- It stays behind CsIr2P2, which was queued first for its family.
- The order before this change is kept above, in "Tetragonal NaMgPb2" and
  "Update, 2026-11-22".

**Commands on Hazel**, the same as for every candidate ("Running it on
Hazel", steps 1 to 8):

```bash
DRY_RUN=1 scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/ligair /share/<group>/<unity_id>/rtsc/ligair-full compute normal 16
```
```bash
CHAIN_MODE=full scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/ligair /share/<group>/<unity_id>/rtsc/ligair-full compute normal 16
```

Its `report.json` and output files go under `results/ligair/`, which Git
ignores. Like every candidate result, they stay private until NC State's
Office of Research Commercialization has reviewed them.

## Queue order changed by the owner, 2026-11-27

The ranking of record is now the blend of cycle 6 and TabICLv2
(`docs/lockbox-blend.md`). The owner approved the reordering proposed from
it.

**Candidate order after the benchmark passes (changed 2026-11-27):**
SbTe2, then LiGaIr, then CsIr2P2, then cubic NaMgPb2 last.

| Candidate | Rank under the blend (shortlist 3, 571 compounds) | Rank under cycle 6 |
| --- | --- | --- |
| SbTe2 | 1 | 1 |
| LiGaIr | 64 | 36 |
| CsIr2P2 | 141 | 106 |
| Cubic NaMgPb2 | 12 | 2 |

- The Zr6Ga2Ni benchmark still runs first, and the cubic NaMgPb2 smoke run
  stays the first Hazel job, to check the tools.
- Cubic NaMgPb2 stays last, despite its rank. Its cubic form is probably not
  NaMgPb2's stable structure (2026-11-19 and 2026-11-20 sections above).
- Nothing else changes. Candidate results stay private under
  `data/raw/hazel/` (AGENTS.md).

## Room-temperature track, approved by the owner 2026-11-27

**Main idea:** a second track that points the pipeline at the chemistries
theory flags for high Tc at or near ambient pressure: hydrides and
boron-carbon frameworks.
- **It calibrates first.** It starts with three published compounds whose
  measured answer is known, so the method's error on these chemistries is
  measured before any candidate number is read.
- **Where the compounds came from:** `docs/training-data-sources.md`
  (round 2).
- **When it runs:** it starts once the Zr6Ga2Ni benchmark passes, and runs
  alongside the current queue if the allocation allows.

Written before any package is built or run. Nothing here has run anywhere.

**Order**

| # | Compound | Pressure | Role | What is known [from the papers] |
| --- | --- | --- | --- | --- |
| C1 | Mg2RhH6 (Fm-3m, 9 atoms) | about 50 GPa | Calibration: a hydride with a measured Tc | Measured onset 18–29 K at 30–74 GPa (29 K at 53 GPa); published calculations about 60 K |
| C2 | Ordered Li0.5BC | 0 | Calibration: a predicted high Tc that measured nothing | Calculated about 65 K; measured, no superconductivity |
| C3 | SrB3C3 (Pm-3n, 14 atoms) | 40 GPa | Calibration: a covalent B-C framework with a measured Tc | Measured about 20 K at 40 GPa |
| R1 | SrAuH3 (Pm-3m, 5 atoms) | 0 | Candidate | Calculated 132 K (Allen-Dynes); stable only above about 7 GPa |
| R2 | KInH3 (Pm-3m, 5 atoms) | 0 | Candidate | Calculated 73 K; its dynamical stability at 0 GPa is disputed |
| R3 | LiZrH6Ru (F-43m, 9 atoms) | 0 | Candidate: the one on the convex hull | Calculated 17–32 K |

**Rules**
1. **Calibration result:** calculated Tc (Allen-Dynes, μ* = 0.13, 0.020 Ry
   broadening) divided by measured Tc, for C1 and C3.
   - For C2 it is the calculated Tc itself. A high value shows how large a
     false positive the method can give.
2. **Candidates** go forward only if:
   - they have no imaginary mode (nothing below −5 cm⁻¹), and
   - their calculated Tc is still above 77 K after dividing by the
     calibration ratio.
3. **Smoke runs give no verdict.**

**Predictions [Speculative]**

| Outcome | Chance |
| --- | --- |
| C1: calculated / measured between 1.3 and 3 | 65% |
| C2: calculated Tc above 30 K (the false positive reproduced) | 70% |
| C3: calculated / measured between 1 and 2.5 | 55% |
| R1 (SrAuH3) has an imaginary mode at 0 GPa in a harmonic run | 50% |
| R2 (KInH3) has an imaginary mode at 0 GPa | 55% |
| R3 (LiZrH6Ru) has no imaginary mode | 75% |
| Any candidate passes rule 2 | 10% |

**Building the packages: what is still needed**
- **Pseudopotentials** for H, Rh, B, C, Au, K, In and Ru, from the same ONCV
  set as the others. All are listed upstream (`pp-available.txt`).
- **Structures:**
  - Mg2RhH6: Mg 8c, Rh 4a, H 24e, x about 0.26, relaxed at pressure here.
  - Li0.5BC: ordered model, from the published supplementary data.
  - SrB3C3: Pm-3n, published.
  - SrAuH3: Sr 1b, Au 1a, H 3d, a = 3.828 Å, published.
  - KInH3: cubic perovskite.
  - LiZrH6Ru: the GNoME CIF, which is under CC BY-NC.
- **Pressure.** C1 and C3 need a variable-cell relaxation at pressure (`press`
  in `pw.x`). The current packages do not have this, so the job script needs
  a pressure option.
- **Limits:**
  - [Certain] The chain is harmonic. Hydrogen needs anharmonic phonons, and
    published anharmonic corrections change hydride Tc by tens of percent.
  - The calibration ratio is the guard against this.
- **Privacy.** AGENTS.md exempts only the Zr6Ga2Ni benchmark. The calibration
  compounds are published, but their results stay private under
  `data/raw/hazel/` unless the owner extends the exemption to them.
  Candidate results stay private under the same rule.

## Re-ranked by expected Tc, owner approved 2026-11-27: proposed queue order

**Why:**
- The 10 K test (`docs/high-tc-target.md`) found that ranking by chance of
  superconducting, the order used until now, scores AUC 0.67 on the
  high-Tc question.
- Ranking by expected Tc (probability × predicted Tc) scores 0.94.
- The owner approved re-ranking shortlist 3 by expected Tc and a proposed
  queue order.

**The queued and packaged candidates, by expected Tc** (571 in shortlist 3):

| Candidate | Rank by chance | Rank by expected Tc | Predicted Tc |
| --- | --- | --- | --- |
| LiMgPb2 (packaged, pre-checked, not queued) | 9 | 7 | 5.0 K |
| Cubic NaMgPb2 | 12 | 9 | 5.0 K |
| LiGaIr | 64 | 30 | 4.3 K |
| SbTe2 | 1 | 33 | 3.5 K |
| CsIr2P2 | 141 | 143 | 2.5 K |

**Proposed order after the Zr6Ga2Ni benchmark:**
1. LiGaIr.
2. SbTe2.
3. CsIr2P2.
4. Cubic NaMgPb2, last, as before: its cubic form is probably not the stable
   structure.

LiMgPb2 has the same structural concern as NaMgPb2, so it stays out.

**The new top of the list, for packaging next** (each needs the literature
check first):

| Compound | Rank by expected Tc | Predicted Tc |
| --- | --- | --- |
| Nb2GeC | 1 | 7.6 K |
| ScTaN2 | 2 | 8.4 K |
| V2GaN | 3 | 7.5 K |
| LiRuN | 4 | 7.0 K |
| TaNbRe2 | 5 | 5.9 K |

- [Certain] Every predicted Tc here is below 10 K. Rung 4 looks for new
  superconductors in known families. The room-temperature track is the
  route to high Tc.
- This order is a proposal; the queue above stays as it was until the owner
  confirms it.

**Room-temperature track: packages built so far (2026-11-27)**

| Package | Relaxed here (PBE, ONCV, 90 Ry) | Alexandria (PBEsol) | Status |
| --- | --- | --- | --- |
| `kinh3` | a = 4.264 Å, relaxation 23 min, residual 0.01 kbar | a = 4.185 Å (+1.9%) | built |
| `srauh3` | a = 4.381 Å, relaxation 81 min, residual 0.09 kbar | a = 4.26 Å (+2.8%) | built |
| `lib2c2` | a = 2.711 Å, **c = 7.268 Å**; 14 steps, residual 1.04 kbar | a = 2.713 Å, c = 6.383 Å (**c +14%**) | **built but not usable**: plain PBE has no van der Waals attraction, so the layered cell swells along c. To be relaxed again with a D3 correction |
| `mg2rhh6` (50 GPa), `srb3c3` (40 GPa) | relaxing | — | pending |

- **Why the cells differ.** PBE cells come out a few per cent larger than
  PBEsol ones.
- **Why it matters.** For hydrides a looser cell softens the hydrogen modes,
  which can shift both the stability verdict and λ. This is one reason the
  calibration compounds run first.
- **Before Hazel.** No pre-check has been run on these packages yet.

## Reordered by the electron-phonon network, owner approved 2026-11-28

The owner's words: "Yes use the new networks to reorder." The network and
its limits: `docs/eph-surrogate.md`. The reading of its top compounds:
`docs/eph-candidate-reading.md`. Nothing here has run on Hazel.

**1. Rung 4, next to package.** This replaces the expected-Tc list of
2026-11-27 above.

| # | Compound | Network Tc (calculated, predicted) | Gate before packaging |
| --- | --- | --- | --- |
| 1 | La3Cr2N6 | 19.0 K | Spin-polarised SCF: the non-magnetic state must be lowest |
| 2 | Li2Ta3N5 | 12.0 K | Density of states: it must stay metallic |
| 3 | LiRuN | 10.5 K | Spin-polarised SCF. It is hypothetical, so no experiment can test its result until someone makes it |

- **Taken off the list:**
  - ScTaN2: a measured semiconductor. Alexandria gives λ = 0.05–0.07, and
    a published DFPT run gives Tc = 0.0 K.
  - Nb2GeC, V2GaN and TaNbRe2: Alexandria has already calculated them (1.4,
    0.85 and 0.0 K), so a Hazel run would only repeat that calculation.
- **When a gated compound goes ahead.** Once it passes its gate, is
  packaged and passes the local pre-check, it goes ahead of the four
  packaged compounds below.

**2. The four packaged rung-4 compounds keep their order:** LiGaIr, SbTe2,
CsIr2P2, then cubic NaMgPb2 last.
- The network puts all four at 1.3 K or less. That is below what it can
  separate, so it gives no reason to reorder them.
- **Their role changes.** They are now the low-end test of the network,
  and still the test of the ranking of record, which scores the chance of a
  measured superconductor, not a calculated Tc.
- **SbTe2:** Alexandria's PBEsol phonons have an imaginary mode.

**3. Room-temperature track.**
- The calibration compounds C1–C3 still run first. They measure the
  method's error.
- The candidates follow Alexandria's own values, as the plan says for
  compositions Alexandria has:
  1. **KInH3 first:** stable at 0 GPa in Alexandria, λ = 1.33, Allen–Dynes
     Tc 66 K at μ* = 0.10 and 59 K at 0.13.
  2. **SrAuH3 second:** an imaginary mode at 0 GPa in Alexandria, the
     outcome this track gave 50%.
  3. **LiZrH6Ru third:** still no structure.
- For comparison only, Alexandria at 0 GPa (the calibration runs are at
  pressure): Mg2RhH6 52 K, SrB3C3 32 K, LiB2C2 29 K, all Allen–Dynes at
  μ* = 0.10.

**4. The network's predictions, recorded before any Hazel run.** These are
predictions, not Hazel results. When Hazel results arrive, the comparison
stays private under `data/raw/hazel/` with the results (AGENTS.md).

| Compound | λ | ωlog (K) | Tc (K) | Spread, ln(1 + Tc) |
| --- | --- | --- | --- | --- |
| LiGaIr | 0.29 | 162 | 0.12 | 0.08 |
| SbTe2 | 0.44 | 102 | 0.87 | 0.17 |
| CsIr2P2 | 0.33 | 167 | 0.17 | 0.11 |
| Cubic NaMgPb2 | 0.47 | 114 | 1.28 | 0.21 |
| LiMgPb2 (packaged, not queued) | 0.50 | 111 | 1.44 | 0.26 |
| La3Cr2N6 | 0.92 | 290 | 19.0 | 0.24 |
| Li2Ta3N5 | 0.74 | 290 | 12.0 | 0.14 |
| LiRuN | 0.79 | 271 | 10.5 | 0.32 |

**Correction, 2026-11-29: the two room-temperature relaxations had not run.**
- The 2026-11-27 table above says `mg2rhh6` and `srb3c3` were "relaxing".
  They were not: both launches failed at once (`mpirun` refused to run as
  root), leaving empty outputs.
- They are now queued, at 500 and 400 kbar, after the two gate checks in
  `docs/eph-candidate-reading.md` (`scripts/gate_checks.py`).

**Gate result, 2026-11-29: Li2Ta3N5 passes its metallicity gate.**
- Density of states at the Fermi level: 1.64 states/eV per formula unit in
  PBE, against 0.5 needed. Details and caveats: `docs/eph-candidate-reading.md`.
- Main caveat: Ta–Ta pairing could open a small gap in the real material.
- The package relaxation is queued.
- La3Cr2N6's gate is running.

**Gate result, 2026-11-29: La3Cr2N6 fails its magnetism gate. It is off
the queue.**
- PBE puts the ferromagnetic state 56 meV per Cr below the non-magnetic one,
  with Cr moments of about 0.9–1.1 μB.
  - Update, 2026-11-29 21:22 UTC: a layer-alternating antiferromagnet lies
    lower still, 74 meV per Cr below the non-magnetic state. The fail
    stands.
- Details and caveats: `docs/eph-candidate-reading.md`.
- Li2Ta3N5 now leads the gated list. LiRuN, third, is non-magnetic in the
  Materials Project record but still needs its own spin-polarised check
  before packaging.

**Room-temperature track, 2026-11-29: the two calibration packages are built.**

| Package | Relaxed here (PBE, ONCV, 90 Ry) | Relaxation | Status |
| --- | --- | --- | --- |
| `mg2rhh6` (500 kbar) | Fm-3m, 9 atoms; primitive a = 4.177 Å (conventional 5.907 Å), 51.5 Å³ | 6 BFGS steps; residual 499.8 kbar against the 500 target | built |
| `srb3c3` (400 kbar) | Pm-3n, 14 atoms; a = 4.660 Å, 101.2 Å³ | 4 BFGS steps; residual 400.0 kbar | built |

- The meshes are as in `scripts/prepare_phonon_candidate.py`: Mg2RhH6
  k 8×8×8 and q 4×4×4; SrB3C3 k 8×8×8 and q 2×2×2.
- As with the other room-temperature packages, no local pre-check or smoke
  rehearsal has been run on these two yet.
  - Update, 2026-11-29 22:19 UTC: both have now been smoke-rehearsed here
    (last section). No pre-check at full settings has been run.

**Li2Ta3N5 package built, 2026-11-29 15:36 UTC.**

| Package | Relaxed here (PBE, ONCV, 90 Ry) | Relaxation | Status |
| --- | --- | --- | --- |
| `li2ta3n5` | C2/m, 20 atoms; conventional a = 9.857, b = 4.214, c = 9.668 Å, β = 90.99°; 200.77 Å³ per primitive cell, 0.95% above the Materials Project input | 11 BFGS steps across four 110-minute windows; final pressure 0.01 kbar | built; independent checks running |

- The meshes are as in `scripts/prepare_phonon_candidate.py`: k 10×10×4,
  q 2×2×1, fit mesh 20×20×8.
- **One threshold was changed during the run, and is recorded here.**
  - In the fourth window the pressure threshold went from 0.1 kbar to
    0.5 kbar, the Quantum ESPRESSO default.
  - The reason: for five steps the remaining pressure error had swung
    between 0.25 and 0.46 kbar while energy and forces were already
    converged.
  - [Certain] It made no difference. The converged step's pressure error
    was 0.083 kbar, inside the original 0.1.
  - The original input is kept next to the run as `relax.in.thr0.1`.
- Each self-consistent step took about 25 minutes on 4 cores here. That
  makes it the costliest package so far.
- No local pre-check or smoke rehearsal has been run on it yet.

## Correction, 2026-11-29: the coarse ground state overwrote the fit mesh's coupling file

**Main idea:** in every package, λ would have come from the coarse k mesh,
not the fit mesh. No error would have shown. The fix is in place for all
14 packages, including the Zr6Ga2Ni benchmark. No Hazel run has used the old
inputs.

**What was wrong.**
- Both `run/scf_fit.in` and `run/scf.in` set `la2F = .true.`
  (`scripts/prepare_phonon_candidate.py`).
- pw.x writes `<prefix>.a2Fsave`, the eigenvalues that ph.x interpolates
  the coupling onto, whenever `la2F` is set.
- The chain runs the fit run first and the coarse run second, in the same
  folder. So the coarse run overwrote the fit mesh's file.
- ph.x with `electron_phonon = 'interpolated'` then read the coarse mesh as
  its fit mesh. It raises no error, because the coarse mesh is also a
  multiple of the q mesh.
- So the fit run was wasted, and `fit_k_mesh` in `package.json` misstated
  the mesh that λ used.
- Quantum ESPRESSO's own example (PHonon example03) sets `la2F` in the fit
  run only.

**Evidence [Certain].**
- In the LiGaIr smoke rehearsal, the file `ligair.a2Fsave` holds 21
  k-points on a 6×6×4 mesh. That is the coarse run (21 points). The fit run
  had 95 points on 12×12×8.
- The file's time stamp is the moment the coarse run finished, before ph.x
  started.
- After the fix, the Re3Ir smoke inputs were run here: fit run (12×12×12,
  84 points), then coarse run (6×6×6, 20 points). The file still holds the
  12×12×12 mesh.

**What it affected.**
- Every package's planned λ and Tc. None has been computed on Hazel.
- The λ of every local smoke rehearsal, such as Zr6Ga2Ni's smoke λ of 1.03
  above. Smoke values were never results under rule 3, and they stay
  unquoted for the candidates.
- Not the phonon frequencies, and so not the pre-checks or any imaginary-mode
  verdict. `la2F` only writes an extra file of eigenvalues.

**The fix.**
- The generator now sets `la2F` in the fit run only. The line was removed
  from all 14 packages' `run/scf.in`. Regenerating `li2ta3n5` from its
  relaxation gives the same file byte for byte.
- `scripts/hpc/submit_phonon_chain.sh` refuses, with exit code 7, any
  package whose `scf.in` sets `la2F` or whose `scf_fit.in` does not.
- `scripts/phonon_chain_report.py` now records `coupling_fit_mesh`: the
  mesh inside `tmp/<prefix>.a2Fsave` against the one in `scf_fit.in`. A
  full run where they differ gets the verdict "invalid coupling". Its
  frequencies still stand.
  - On the old LiGaIr rehearsal it reads 6×6×4 against 12×12×8, a mismatch.
  - On the fixed Re3Ir run it reads 12×12×12 against 12×12×12, a match.
- Tests: `tests/test_phonon_candidate.py`.
- **For the owner:** any copy of the packages made before this commit should
  be replaced from the repository before a Hazel run. The chain would refuse
  an old copy anyway, if it is run with the new script.

**How it was found:** two of the independent checks of the Li2Ta3N5
package found it separately (package fidelity and Hazel cost). The smoke
rehearsals could not show it: they checked that every step ran, not which
mesh λ used.

## Li2Ta3N5 package: independent checks, cost, and status, 2026-11-29

**Main idea:** the package copies the relaxed structure faithfully. But it
is far costlier than any other package, and the 2×2×1 q mesh cannot settle
the dimer-gap risk. It is not queued. It has no local pre-check, which the
rule above requires ("passes the local pre-check, it goes ahead").

**What the three checks confirmed [Certain].**
- The lattice rows match the relaxation's final block character for
  character. The positions agree to 5×10⁻¹⁰, rounded to 9 decimals.
- The pseudopotential checksums match `package.json` and the files the
  relaxation used. The cell is right-handed.
- Each smoke edit matches exactly once.
- The relaxation is one trajectory across its four windows. Its last step
  meets all the original thresholds. The final run with a fresh basis gives
  0.01 kbar.

**Cost, from this machine's timings [Likely, scaled; Hazel's cores assumed
as fast as these].**

| Step | Estimate on 16 cores | Limit now |
| --- | --- | --- |
| Fit run (852 irreducible k-points against 117) | 1.2–2.4 h | 6 h (was a fixed 1 h 50 min) |
| Phonons: 3 irreducible q-points, 60 modes each | 56–230 h, central about 120 h | 96 h, the normal QOS maximum (was 48 h) |
| Smoke run (Γ only, 4×4×2) | 3–5 h | 8 h (was 1 h 50 min) |

- So even at 96 hours, expect one or two resubmissions with `START_AT=ph`.
  `recover = .true.` makes that safe. After a timeout, the chain's waiting
  q2r, matdyn and report jobs must be cancelled by hand.
- [Speculative] Memory: about 45–55 GB per node at 16 processes, mostly
  the fit run's wavefunctions and ph.x's coupling matrix. MEM=16G would
  fail. The Hazel node's memory should be checked first.
- For scale: LiGaIr's phonon step was estimated at 12 to 24 hours.
  Li2Ta3N5 is roughly 5 to 10 times costlier.
- The new time limits are package settings (`fit_time`, `smoke_ph_time`
  and `ph_time` in `scripts/prepare_phonon_candidate.py`), read from
  `chain.conf`. The other packages keep the old defaults.

**What the phonon run can and cannot show.**
- The 2×2×1 mesh samples Γ and two zone-boundary points in the a–b
  plane, and nothing along c.
- It would catch an unstable mode there. It cannot see a pairing that
  modulates along c, that doubles a single axis, or that is incommensurate.
- So a clean result would not clear the dimer-gap risk.

**Status: not queued. The owner's call.**
- The rule needs a local pre-check first. At the zone centre at full
  settings, 60 modes on 117 k-points, that is about 41 hours on this
  machine's 4 cores [Speculative, scaled from the LiGaIr pre-check]. That
  is about 23 of this machine's 110-minute windows.
- The literature search found no measurement that would settle the
  metal-or-semiconductor question (`docs/eph-candidate-reading.md`).

## The `la2F` fix: independent review and hardening, 2026-11-29

**Main idea:** three independent reviewers could not refute the fix. They
read the Quantum ESPRESSO 7.6 source, which matches the installed build. The
gaps they found were in the safeguards around it, and those are now closed.

**What the source confirms [Certain, QE 7.6].**
- pw.x uses `la2F` in one place only: `IF ( la2F ) CALL a2Fsave()`
  (`PW/src/punch.f90`). A coarse run without it leaves the fit mesh's file
  alone, and ph.x never reads pw.x's `la2F`.
- ph.x (`PHonon/PH/elphon.f90`, `elphsum`) computes the coupling matrix
  elements on the coarse mesh. It interpolates them onto the fit mesh, and
  takes the Fermi level, the density of states and the double-delta weights
  from the fit mesh's eigenvalues.
  - This is more exact than the earlier wording "λ is computed on the fit
    mesh".
- It needs the fit mesh to be a whole multiple of the coarse mesh, and a
  multiple of the q mesh. The program stops if the q condition fails. If the
  coarse-mesh condition fails, the results are silently wrong.
  - All 14 packages meet both, in full and smoke mode: the fit mesh is
    exactly twice the coarse one, and the q mesh divides both.
- q2r.x and matdyn.x have their own `la2F` switches, which are unaffected.
- The file's layout is as the report reads it. Its second number counts
  every k-point (`nkstot`), doubled for spin polarisation. On both real
  files the weights sum to 2.

**Gaps found, and what was done.**
- **The guard checked the package, not the folder that runs.** An old run
  folder resumed with `START_AT` passed.
  - Now the chain checks the run folder's own copies after the smoke edits,
    on fresh runs and resumes alike.
  - On a resume at `ph` or later, it also refuses an `a2Fsave` that does not
    hold the fit mesh.
- **A fresh start into a folder with an earlier run** could let ph.x's
  `recover` reuse old coupling results, and the report would then call them
  valid. That was already possible before this fix.
  - Now such a start is refused, with exit code 8, when the folder holds
    `tmp/` or `elph_dir/`.
- **The guard's pattern missed other spellings** a namelist reads as true
  (`.t.`, `T`, `true`, and settings sharing a line). It now matches them
  and ignores `!` comments.
- **The report passed silently when the evidence was missing.** That covered
  `tmp/` deleted before the report, a cut-short file, and an unusual
  `K_POINTS` line.
  - A full run without a readable mesh check now gets "coupling unverified"
    instead of a Tc verdict.
  - A cut-short file now reads as no mesh rather than a wrong one.
  - More `K_POINTS` spellings are read.
  - Keep `tmp/` until the report has run. The report guide above has a new
    row for this.
- **The new time limits could not be overridden** from the environment.
  Now `FIT_TIME`, `SCF_TIME` and `SMOKE_PH_TIME` in the environment win over
  `chain.conf`, as `PH_TIME` does.
  - Li2Ta3N5's 6-hour fit run still cannot use the 2-hour partner-node
    route. It needs the `compute`/`normal` QOS.
- The owner note above said "the chain would refuse an old copy anyway".
  That held only for an old package copy. It now also holds for an old run
  folder.
- Tests: an LiGaIr `a2Fsave` from QE 7.6, as a fixture; every la2F
  spelling; resumes; stale folders; every package in both modes.
  `tests/test_phonon_candidate.py`.

**Still open.** No run since the fix has taken the coupling through the fit
mesh to the end. The Re3Ir smoke run here is in its phonon step. When it
finishes, its report will be checked for `matches: true`. Its λ will not be
quoted.

**Closed, 2026-11-29: a run with the fixed inputs has taken the coupling
through the fit mesh to the end.** This was the Re3Ir smoke run here, in QE
7.6, on one core. Re3Ir failed its stability pre-check, so the run tests the
tools only.
- Its inputs have the fix: `scf.in` has no `la2F`, and `scf_fit.in` has it.
  The run folder and its smoke edits were made by a chain dry run
  (`DRY_RUN=1`) at 16:30 UTC.
- All five steps finished: scf_fit, scf, ph, q2r and matdyn.
- Most steps ran by hand, outside the chain.
  - The two ground-state runs were run by hand, 16:30 to 16:38.
  - The chain (`LOCAL=1 START_AT=ph`) then started ph.x at 16:38. It ran
    the version of the script committed six minutes later as a45627d
    (16:44), without the resume check and the run-folder checks that the
    hardening added (5e52e70, 17:14).
    So those checks did not guard this run. They were run on its files
    afterwards (below).
  - ph.x was stopped once, after 2 hours, by the limit on background
    commands in this session. It was on the third of its four q-points
    (representation 4 of 9). It was resumed by hand from its saved state
    (`recover`), finished that q-point and computed the fourth.
  - q2r.x, matdyn.x and the report were then run by hand.
- The report's `coupling_fit_mesh` reads `a2fsave_mesh` [12, 12, 12] and
  `scf_fit_mesh` [12, 12, 12], so `matches` is true.
  - The report reads the file itself: `tmp/re3ir.a2Fsave` holds 84
    k-points, the fit run's count.
  - The coarse scf (6×6×6, 20 k-points) ran after the fit run (12×12×12,
    84 k-points) and did not write the file. The file's time stamp is the
    fit run's end, before the coarse run started.
  - The LiGaIr rehearsal, made before the fix, reads [6, 6, 4] against
    [12, 12, 8], so `matches` is false.
- The current chain's resume check, run afterwards as a dry run
  (`DRY_RUN=1`) on a copy of this run's inputs and `a2Fsave`:
  - with the real `re3ir.a2Fsave`, `START_AT=ph` and `START_AT=report`
    pass (exit 0);
  - with the LiGaIr coarse file in its place, `START_AT=ph` refuses with
    exit 7: "holds the mesh [6, 6, 4], not the fit mesh [12, 12, 12]".
- The verdict reads "smoke run: checks the tools only, no verdict", the
  fixed text for any smoke run. Its λ and phonon results stay out of the
  repository, under the 2026-11-19 rule.
- What this does not show [Certain]:
  - A full-mode run on Hazel. ph.x and the report's mesh check are the same
    code, but the meshes are larger. No full-mode run has been made here
    or recorded from Hazel since the fix.
  - The Slurm chain. Its jobs, their dependencies and a resubmission with
    `START_AT=ph` after a time-out were not exercised; the Slurm path is
    still not rehearsed (see above).
  - The full-mode verdicts. A smoke report's verdict does not depend on
    `matches`, so no real full-mode run has produced the "invalid coupling"
    or "coupling unverified" verdicts. They have run only in the tests and,
    for "invalid coupling", in one reviewer's check on LiGaIr files
    relabelled as full mode.

## Rehearsal: the two calibration packages run end to end, 2026-11-29 22:19 UTC

**Main idea:** `mg2rhh6` and `srb3c3` each ran all six steps in smoke mode
here, with nothing to fix. They are the first packages to run the hardened
chain (commit 5e52e70) from a fresh start to the report.

| Package | Fit run | Ground state | Phonons (smoke q-points) | q2r, matdyn, report | Whole chain |
| --- | --- | --- | --- | --- | --- |
| `mg2rhh6` | 27 s (8×8×8, 29 k) | 10 s (4×4×4, 8 k) | 1,341 s (2×2×2, 3 points) | 29 s | 23 min |
| `srb3c3` | 287 s (8×8×8, 35 k) | 35 s (4×4×4, 10 k) | 1,414 s (zone centre only) | 54 s | 30 min |

- **How it ran:** QE 7.6 with `LOCAL=1 CHAIN_MODE=smoke`. pw.x and ph.x ran
  on 4 MPI processes, one thread each; q2r.x and matdyn.x ran on one.
  - It ran from a copy of `scripts/` taken at f66a72c, so that edits to the
    repository during the run could not reach it. That copy's chain and
    report are the same as 5e52e70's.
- **What the chain checked on the way:**
  - the package's `scf.in` without `la2F`, and its `scf_fit.in` with it;
  - a fresh run folder;
  - each smoke edit applied exactly once;
  - the run folder's own copies after the smoke edits;
  - input staging: inputs and pseudopotentials present.
  - The `a2Fsave` resume check runs only on `START_AT=ph` or later, so it
    did not run here.
- **The report:** both read `all_finished` true and
  `coupling_fit_mesh.matches` true, with [8, 8, 8] against [8, 8, 8]. The
  verdict is the fixed smoke text, "smoke run: checks the tools only, no
  verdict".
- **Memory:** pw.x estimated more than 30 MB (Mg2RhH6) and 78 MB (SrB3C3)
  per process in the fit run, the larger of its two runs. ph.x estimated
  more than 15 MB for Mg2RhH6 and printed no estimate for SrB3C3. QE's
  estimates are lower bounds. Peak memory was not measured. These are
  smoke meshes; the full fit mesh holds several times more k-points.
- **What stays private:** frequencies, the stability fields and λ. The
  calibration compounds' results stay out of the repository under the
  2026-11-19 rule, as the room-temperature section above says.

**For planning Hazel time [Speculative, within a factor of about 3].**
These are scalings from the smoke runs by k-points and q-points, not
measurements.
- The phonon time follows the irreducible k-points summed over the
  irreducible q-points. The Mg2RhH6 smoke run took 34 to 45 s per such
  k-point at each of its three points.
- **Mg2RhH6 full phonons:** 8 irreducible q-points on 4×4×4, with about
  580 irreducible k-points in all on the 8×8×8 coarse mesh, against 34 in
  the smoke run. That is about 17 times the smoke work: about 6 hours of
  4 cores here, or 1.5 to 3 hours on 16 Hazel cores.
- **SrB3C3 full phonons:** 4 irreducible q-points on 2×2×2. R keeps the
  full cubic symmetry, like the zone centre (35 k-points each); X and M
  have lower symmetry (75 each). That is about 220 k-points against 10 in
  the smoke run, about 22 times the smoke work: about 9 hours of 4 cores
  here, or 2 to 4 hours on 16 Hazel cores.
- So the two should take similar times, within a factor of about 1.5.
  These counts are a reviewer's, from the packages' symmetry, and were
  not run.
- Both fit inside the packages' 24-hour `FULL_PH_TIME`. The fit runs
  (16×16×16) should take well under the 1 hour 50 minute `FIT_TIME`
  default on 16 cores.
- **Not yet done:** a pre-check at full settings for either package.

## Queue update, 2026-12-01: Li2Ta3N5 set aside; LiRuN's gate next

- **The owner's decision (2026-12-01):** Li2Ta3N5 is set aside. Its package
  (`data/benchmarks/candidates/li2ta3n5/`) stays built and is not queued.
  Its local pre-check is not run.
- LiRuN, third on the gated list, has its magnetism gate run here next. The
  plan, rule and prediction were written before any result:
  `docs/eph-candidate-reading.md`, "Li2Ta3N5 set aside; the LiRuN gate
  planned".
- Update, 2026-12-01 22:43 UTC: **LiRuN passed its magnetism gate.** All eight
  spin-polarised runs lost their moment and ended non-magnetic
  (`docs/gate-checks-lirun.json`; write-up in `docs/eph-candidate-reading.md`,
  "LiRuN gate result"). Its relaxation at the package settings started at
  22:42 UTC. The package follows, as for Li2Ta3N5.

## LiRuN package built; zone-centre pre-check started, 2026-12-02

**LiRuN package built, 2026-12-02 00:44 UTC** (rebuilt 01:39 UTC; see below).

| Package | Relaxed here (PBE, ONCV, 90 Ry) | Relaxation | Status |
| --- | --- | --- | --- |
| `lirun` | Pnma, 12 atoms; a = 2.935, b = 4.735, c = 9.731 Å; 135.24 Å³, 0.82% below the Materials Project input | 20 BFGS steps across two 110-minute windows; final pressure 0.00 kbar (stress components 0.05, 0.03, −0.08 kbar) after the final run with a fresh basis | built; independent checks to rerun; zone-centre pre-check running |

- The meshes are as in `scripts/prepare_phonon_candidate.py`: k 12×8×4,
  q 4×2×1, fit mesh 24×16×8.
- The phonon job limit is 96 hours and the smoke phonon limit 6 hours
  (`chain.conf`). The fit run keeps the default 1 h 50 min.
- No threshold was changed during the relaxation. It ran with the package's
  pseudopotentials, cutoff and k mesh, not spin-polarised.
- **The container restarted between 01:00 and 01:35 UTC.**
  - The restart erased this machine's scratch space, the ignored
    `data/raw/` folder and the package, which had not yet been committed.
    That took the relaxation's output files, the gate runs' output files
    and the local Quantum ESPRESSO install with them.
  - The package was rebuilt with the same command from the relaxation's
    final-coordinates block, which this session's transcript kept verbatim.
  - [Certain] The rebuilt `chain.conf`, `package.json`, `smoke-edits.tsv`
    and five `run/*.in` files match the listing of the originals, also kept
    in the transcript, byte for byte. `lirun.cif` was not in that listing.
    It is written from the same inputs.
  - The relaxation numbers in the table come from the same transcript. The
    output files themselves are gone.
  - The gate's results are kept in `docs/gate-checks-lirun.json`, committed
    on 2026-12-01.
- **Magnetism at the relaxed cell.** The gate ran at the Materials
  Project's unrelaxed cell. The ferromagnetic start was run again at the
  relaxed cell, with otherwise the gate's own settings (starting moment 0.6,
  k 12×7×4, 0.01 Ry), from 00:46 to 00:59 UTC.
  - It lost its moment, as at the unrelaxed cell: total and absolute
    magnetization 0.00 μB per cell, and every site moment 0.0000.
  - The other seven spin-polarised runs were not repeated.

**Zone-centre pre-check: plan, written before any result.**
- **The owner's request (2026-12-02):** "run the LiRuN pre-check at the zone
  centre".
- **Method:** as before. The package's own `run/scf.in`, unchanged except
  for the pseudopotential path. Then `ph.x` at Γ only, with no
  electron-phonon step, `tr2_ph` 1e-14. Then `dynmat.x` with the acoustic
  sum rule (`asr = 'crystal'`), as a cross-check on the three translations.
- **Rule:** unchanged. A mode below −5 cm⁻¹ fails, except the three
  whole-crystal translations at the zone centre.
- **Started 01:42 UTC** on this machine's 4 cores, in 110-minute windows.
  `ph.x` resumes with `recover = .true.` after each pause.
- **Cost [Speculative].**
  - At Γ the full point group (D2h) keeps the 105 k-points of the ground
    state. Its 36 modes fall into 36 one-dimensional irreducible
    representations.
  - Estimate: 5 to 10 hours, about three to six windows. That is far below
    Li2Ta3N5's 41 hours.
- **Prediction [Speculative]:** a pass at the zone centre, 88%.
  - For: all seven earlier zone-centre pre-checks at full settings passed
    (`data/benchmarks/candidates/precheck.csv`). LiRuN is a metal, which
    tends to screen the polar distortions that drive zone-centre
    instabilities.
  - Against: Pnma with 12 atoms and free coordinates on every site has
    more low-lying optical modes than the earlier small cells.
- **What a pass means, and does not mean.**
  - A pass meets the pre-check as this file states it for Li2Ta3N5 ("at the
    zone centre at full settings"). Queuing LiRuN stays the owner's call.
  - It says nothing about the zone boundary. LiGaIr was checked at every
    boundary point; LiRuN's X, Y, S and Z are not checked here.
  - It does not show that LiRuN can be made. It has never been made.
  - It does not give its coupling or Tc. Those would come from a full Hazel
    run, and stay private under the 2026-11-19 rule.

## LiRuN package: independent checks, cost, and status, 2026-12-02 03:00 UTC

**Main idea:** the package copies the relaxed structure faithfully and
passes every check the chain applies. Three findings matter more than the
details:
- **Small pockets.** In PBE, LiRuN is a low-carrier metal, with small hole
  and electron pockets. On the 12×8×4 mesh they are no deeper than the
  package's 0.02 Ry smearing.
- **Nothing computed at q_z = ½.** The phonon run computes no point with
  q_z = ½. The repo's force-field screen found its lowest frequency,
  +20.3 cm⁻¹ and stable, at Z = (0 0 ½), the zone-boundary point nearest Γ.
  That screen failed its validation.
- **Smoke limit raised.** By a [Speculative] scaled estimate, the 6-hour
  smoke phonon limit had too little margin. It is now 12 hours.

**Status:** built and checked. The zone-centre pre-check is running (4 of
36 modes done at 02:59 UTC). LiRuN is not queued; queuing it is the
owner's call after the pre-check.

**How it was checked.** Five independent checks ran from 01:44 to 02:42
UTC, then a completeness critic.
- They raised 20 problems. A skeptic re-examined each of the 13 that were
  not cosmetic; the 7 cosmetic ones were not re-examined.
- They edited nothing in the repository or the pre-check.
- Two readers then reviewed this write-up against the evidence before
  commit.
- **One change to the pre-check afterwards** (02:44 UTC): its `dynmat.in`
  got `filout = 'lirun.gamma.modes'`. `dynmat.x`'s default output file is
  `dynmat.out`, the same file its screen output is saved to. Nothing else
  in the pre-check changed.

**Axis labels used below.** In the package's axes (a = 2.935, b = 4.735,
c = 9.731 Å): X = (½ 0 0), Y = (0 ½ 0), Z = (0 0 ½), S = (½ ½ 0),
U = (½ 0 ½), T = (0 ½ ½), R = (½ ½ ½). `lirun.cif` uses the standard Pnma
setting: its a, b and c are the package's c, a and b.

**What the checks confirmed [Certain].**
- **Structure.** The lattice rows equal the relaxation's final block
  exactly. Every position agrees to 5×10⁻¹⁰, a correct rounding to 9
  decimals. `lirun.cif` is the same structure.
- **The rebuild.**
  - The generator's own functions, run on the saved final block, reproduce
    all five `run/*.in` files and `lirun.cif` byte for byte.
  - Diffed directly against the pre-restart listing, the eight listed files
    were identical.
  - Since the smoke-limit change below, `chain.conf` differs from that
    listing in `SMOKE_PH_TIME` only.
- **The relaxed structure is a stationary point, checked again here.** The
  pre-check's ground state at the packaged structure reproduced the
  relaxation's final run:
  - total energy −949.50305432 Ry, identical;
  - total force 0.000106 Ry/bohr;
  - pressure 0.00 kbar.
  So the lost output files are not needed to show this.
- Symmetry: Pnma kept, at tolerances from 10⁻⁷ to 10⁻¹ Å.
- **Pseudopotentials.** The checksums match `package.json`. The relaxation
  read the same directory and, [Likely], the same bytes: the three files
  are unchanged in Git since before it started.
- Of the two `pw.x` inputs, only `scf_fit.in` sets `la2F`. (`q2r.in` and
  `matdyn.in` also set it, as the coupling step needs.) Each smoke edit
  matches once.
- **Chain.** `DRY_RUN=1` exits cleanly in smoke and full mode, and again
  after the smoke-limit change, with the smoke phonon job at 12:00:00.
  - The three `la2F` refusals (exit 7) and the stale-run refusal (exit 8)
    fire when their conditions are planted in a scratch copy. The package
    passes them.
  - The other refusals (exits 2, 3, 5 and 6) were not planted.
- The tests pick up the new package automatically
  (`tests/test_phonon_candidate.py`).
- **Counts.** spglib gives the following. The 585, the six q-points and
  the four smoke q-points are the code comment's figures, and all match.
  - Irreducible k-points: 105 for 12×8×4 (Quantum ESPRESSO prints the
    same), 585 for the fit mesh and 24 for the smoke mesh.
  - Irreducible q-points: six on 4×2×1 (Γ, (¼ 0 0), X, Y, (¼ ½ 0), S) and
    four on 2×2×1 (Γ, X, Y, S).
- **Gate.** `docs/gate-checks-lirun.json` supports the comment's "every
  collinear order tried ended with no moment".

**LiRuN's small pockets.** The figures come from the pre-check's ground
state, on the 12×8×4 mesh. The critic found them, and they were checked
again here.
- [Certain] **Band edges.**
  - Hole bands top out at +0.165 and +0.248 eV above the Fermi level.
  - An electron band bottoms out at −0.067 eV.
  - The next band up starts 0.029 eV above the Fermi level.
  - The true band edges between mesh points may lie further out.
  - On this mesh the top hole band and the electron band touch. So whether
    LiRuN is a semimetal in the strict sense is not settled.
- [Certain] **Carriers.**
  - Only 28 of 6,090 eigenvalues lie within 0.1 eV of the Fermi level.
  - A step count gives 0.14 holes and 0.05 electrons per 12-atom cell. In
    a compensated semimetal the two would be equal, so this mesh is too
    coarse to count them well.
- [Certain] **Density of states at the Fermi level.**
  - It is 2.6–2.8 states/eV per cell, counting both spins. That uses a
    Gaussian exp(−(E/σ)²) with σ = 0.05–0.27 eV; with σ as a standard
    deviation, 0.27 eV gives 3.3.
  - That is 0.65–0.70 per formula unit and 0.22–0.23 per atom.
  - This is not low by itself: Li2Ta3N5 had about 0.16 per atom.
  - It is not directly comparable with Li2Ta3N5's gate, which used a
    tetrahedron density of states and a no-gap test.
- **What sets LiRuN apart** is not that density but where it sits: in
  small pockets holding about 0.05–0.14 carriers per cell.
- [Likely] **Consequences.**
  - The package's smearing, 0.02 Ry (0.27 eV), is about as deep as the
    pockets. The report's headline coupling broadening is the same size.
  - So the phonons and the coupling may depend on the smearing. No earlier
    package was checked for this.
  - A wide smearing spreads occupations over the whole depth of the
    pockets. That can overstate metallic screening at Γ, and wash out
    softening from the Fermi surface at q ≠ 0.
  - So a zone-centre pass at 0.02 Ry may be weaker evidence here than for
    compounds with larger Fermi surfaces (not checked for the earlier
    packages).
  - The ground-state mesh is also sparse for pockets this small: 209
    k-points per Å⁻³, about 35% fewer than Li2Ta3N5's 324, and the 4th
    sparsest of the 15 packages.
- **Correction to the plan above.** Its prediction cites "LiRuN is a
  metal, which tends to screen the polar distortions".
  - That reason is weaker than it looks: how strongly LiRuN screens
    depends on the smearing.
  - The 88% is left as recorded, because it was set before any result.
    With one of its two reasons weakened, it may be optimistic.
- **The network's 10.5 K.** The electron-phonon network's prediction for
  LiRuN is a machine-learning estimate, already listed in
  `docs/eph-candidate-reading.md`, not a Hazel result. It does not use the
  band structure. [Speculative] Which way the small pockets move the real
  coupling is not known.
- **Not run (the owner's call):** the zone-centre point again at 0.01 Ry on
  a denser k mesh. It would show whether the frequencies depend on the
  smearing.

**What LiRuN's phonon run can and cannot show.**
- [Certain] The 4×2×1 q mesh computes Γ, (¼ 0 0), X, Y, (¼ ½ 0) and S.
  - It computes nothing with q_z = ½ (Z, U, T, R).
  - The report judges stability only from the points it computed.
- The plan above says "X, Y, S and Z are not checked here". That is about
  the local pre-check. Hazel's run will compute X, Y and S, but not Z.
- **The force-field screen.**
  - [Certain] The CHGNet screen of shortlist 2
    (`data/benchmarks/rung4/shortlist2-screened.csv`, row 33) gives LiRuN's
    lowest mode as +20.3 cm⁻¹ at (0 0 ½), against +28.5 cm⁻¹ at Γ. None of
    its 8 points was unstable.
  - [Likely] (0 0 ½) there is Z along the package's long c axis.
  - [Likely] It is weak evidence. The screen failed its validation: it
    flagged 17 of 60 made compounds, against a 20% limit
    (`docs/rung4-shortlist2.md`, "Step 7").
  - Because it errs towards soft modes, its stable +20.3 cm⁻¹ at Z leans
    towards stability, but cannot establish it.
- [Speculative] **Why the computed points do not cover Z.**
  - If the slabs were only weakly coupled, Γ, X, Y and S would bound the
    frequencies at q_z = ½.
  - But Li–N bonds of 2.08–2.10 Å link the slabs, so that bound is loose.
  - An instability at Z, U, T or R would double the cell along c, for
    example one driven by the Fermi surface. It would go unseen.
- The package keeps 4×2×1. A 4×2×2 mesh would have 12 irreducible points,
  about twice the cost.
- **Not run (the owner's call):** a local pre-check point at Z. Being away
  from Γ, it costs about 1 to 1.4 times as much per mode, roughly 10 to 14
  hours on these 4 cores [Speculative].

**Cost on Hazel, 16 cores [Speculative, scaled from the local zone-centre
pre-check].**
- **Measured here:** the first three modes at Γ took 16.0, 18.3 and 15.8
  minutes on 4 cores with 4 k-point pools. They needed 9, 10 and 9
  iterations, about 111 s each after a shorter first one.
- **The scaling assumes:**
  - Hazel's cores are as fast as these;
  - a parallel efficiency of 0.5–0.9 for 16 processes in one k-point pool;
  - 8–11 iterations per mode;
  - 1.2–1.4 times the cost per mode and k-point away from Γ, from the
    LiGaIr pre-check;
  - 1.05–1.3 times for the electron-phonon step.

| Step | Estimate on 16 cores | Limit |
| --- | --- | --- |
| Fit run (585 k-points) | 12–22 min | 1 h 50 min (default) |
| Ground state | 2–4 min | 1 h (default) |
| Phonons, six q-points | 23–80 h, central about 40 h | 96 h |
| Smoke phonons (Γ, X, Y, S on 6×4×2) | 3–9.5 h, central about 5 h | **12 h (was 6 h)** |

- **Smoke limit.** It was raised from 6 to 12 hours.
  - 6 hours was only about 1.2 times the central estimate, and below the
    9.5-hour high end. 12 hours covers the high end.
  - The package was rebuilt with `python3
    scripts/prepare_phonon_candidate.py package lirun <saved final block>`.
    Only `chain.conf` changed.
- **Phonon time.** The code comment's earlier 15–45 h was low throughout.
  - 96 hours covers the new 23–80 h range, with about 1.2 times margin at
    the top.
  - If Hazel's cores or scaling are worse than assumed, one resubmission
    with `START_AT=ph` may be needed.
- **Memory [Speculative].**
  - About 9.5–11 GB per node for the fit run, and 7–10 GB for the phonons.
  - That is under the `MEM=16G` in "Update, 2026-11-16 19:11 UTC: Hazel
    storage granted", by about 1.5 times for the fit run.
  - The chain requests memory only when `MEM` is set. Hazel's default per
    job was not checked.

**The zone-centre pre-check's cost, measured so far.**
- [Likely] At the first three modes' mean of 16.7 minutes, the 36 modes
  need about 10 hours of `ph.x` (9.5–11 hours at 16–18 minutes per mode).
- That is six or seven 110-minute windows. They would end around 12:00 to
  12:45 UTC if each window starts as soon as the last ends, and later for
  any gap. Each window is restarted by hand.
- So the run lands at or just past the top of the plan's "5 to 10 hours,
  about three to six windows". The lower half of that range was too
  optimistic.

**Corrections to the section above, and to the code comment** (the section
is kept as written and corrected here).
- **Status.** The independent checks have now run. The smoke phonon limit
  is now 12 hours, not 6.
- **The "metal" reason** for the 88% prediction is weakened (see "LiRuN's
  small pockets").
- **The 5–10 hour estimate** is at its top end (see the measured cost).
- **"X, Y, S and Z are not checked here"** refers to the pre-check only.
  Hazel will not compute Z either.
- **Site moments.**
  - The relaxed-cell ferromagnetic re-check's output file was lost in the
    restart.
  - The surviving excerpt shows site moments only for atoms 1 to 6 (four Li
    and two of the four Ru), all 0.0000. The command that displayed them
    cut the block off.
  - The absolute magnetization of 0.00 μB per cell bounds every other site
    below 0.005 μB.
  - The text above says "every site moment 0.0000", which goes beyond what
    survives.
- **Rebuild time.** The package files were rewritten at 01:41 UTC, not
  01:39. They were rewritten again at 02:44 UTC for the 12-hour smoke
  limit; only `chain.conf` changed.
- **The code comment** (`scripts/prepare_phonon_candidate.py`, from commit
  a803d7d).
  - It now gives the relaxed cell's Ru–Ru distances: 2.79 and 2.93 Å (2.80
    and 2.95 Å at the Materials Project cell).
  - It explains nq3 = 1 by q spacing, not by a gap between slabs. Li bonds
    to N of both neighbouring slabs, at 2.08 and 2.10 Å.

**Raised, not fixed here (a separate question).** The chain's Slurm jobs
do not set `OMP_NUM_THREADS=1`, and the Quantum ESPRESSO build uses both
MPI and OpenMP.
- If Hazel does not bind each process to one core, every job could start
  too many threads, and every time estimate would be optimistic.
- This affects every package, not just LiRuN.

## LiRuN pre-check at Z planned, before any result, 2026-12-02 07:00 UTC

**Main idea:** the owner asked (2026-12-02) for the pre-check at Z = (0 0 ½)
as well. Hazel's 4×2×1 run computes no point with q_z = ½. Of the
force-field screen's 8 points, its lowest frequency (+20.3 cm⁻¹, stable)
was at Z. This plan and its prediction are written before the Z run starts,
and before the zone-centre result is known. Three independent reviewers and
a skeptic for each problem they raised checked it, and the scripts, before
commit.

**Method.** The same as at the zone centre.
- The package's `run/scf.in`, unchanged except for an absolute path to the
  same `pp/` files: relaxed cell, k 12×8×4, 90 Ry, 0.02 Ry smearing.
- Then `ph.x` at Z only, `tr2_ph` 10⁻¹⁴, with no electron-phonon step.
- [Certain] The cell's axes lie along x, y and z, so Z is q = (0, 0,
  0.150807470142) in units of 2π/a. That is half of c* to 12 decimals, with
  a = 2.934957589 Å and c = 9.730809708 Å. In the standard Pnma setting of
  `lirun.cif` the same point is labelled X = (½ 0 0).
- [Certain] It is the point the screen called (0 0 ½). The screen and the
  package standardize the cell with the same pymatgen call
  (`scripts/rung4_shortlist2.py`, line 115;
  `scripts/prepare_phonon_candidate.py`, line 201). Run again here, it puts
  this cell's long axis third. This settles the "[Likely]" in "What
  LiRuN's phonon run can and cannot show". The cell actually screened was
  lost in the restart, so it could not be re-read.
- `dynmat.x` diagonalizes the matrix again as a cross-check. It applies no
  sum rule, because none applies away from the zone centre.
- The run goes in 110-minute windows on 4 cores and resumes with `recover`
  after each pause.
- **What the output should show when it starts [Likely].**
  - q printed as (0, 0, 0.1508075).
  - 9 symmetry operations "with q -> -q+G".
  - 210 k-points: the 105 k and the 105 k + q.
  - 18 representations of two modes each. In Pnma every mode at this point
    comes in a degenerate pair, so a soft mode would show as two equal
    frequencies.
  - Any other count would mean the point or the symmetry is not as planned.

**When it runs.**
- The 4 cores are all in use by the zone-centre run: 19 of its 36 modes
  were done at 06:52 UTC. Running both at once would not finish either
  sooner, and would delay the zone-centre result.
- So Z starts in the window in which the zone-centre run ends, expected
  around 11:00–11:30 UTC.
- From the next window on, a wrapper in the scratch space
  (`chain-gamma-then-z.sh`) does this.
  - It continues the zone-centre run.
  - If that run finishes inside the window, the wrapper deletes the run's
    scratch and starts Z with the time left. The results stay in
    `ph.out`, `lirun.gamma.dyn` and `lirun.gamma.modes`.
  - It refuses to start while any pre-check process is running.

**Rule** (unchanged since 2026-11-16): a mode below −5 cm⁻¹ fails. Only the
three whole-crystal translations at the zone centre are excused, so at Z
all 36 modes count.

**Cost [Speculative].**
- Z is a zone-boundary point that keeps the whole point group (D2h, 8
  operations). So `ph.x` keeps the zone centre's 105 k-points, and also
  computes the 105 points k + q.
- The zone-centre run has averaged about 16 minutes per mode so far. Away
  from the zone centre a mode costs about 1.2 to 1.4 times as much per
  k-point (from the LiGaIr pre-check; see "LiRuN package: independent
  checks, cost, and status").
- So Z's `ph.x` needs about 11.5 to 13.5 hours, plus about 8 minutes for its
  own ground state: about 12 to 14 hours, seven or eight windows.
- If each window starts as soon as the last ends, it ends between about
  23:00 UTC on 2 December and 01:30 UTC on 3 December.
- **Scratch space.**
  - The zone-centre run uses 5 GB, and Z may need about twice that.
  - A LiGaIr point once filled this machine's disk
    (`docs/rung4-shortlist3.md`). So the zone-centre scratch is deleted
    before Z starts.

**Prediction [Speculative]: a pass at Z, 75%.**
- For:
  - The CHGNet screen gave +20.3 cm⁻¹ at Z, stable.
    - [Likely] The screen errs towards soft modes, so a stable call there
      leans towards stability.
    - But it is weak evidence. The screen failed its validation: it flagged
      17 of 60 made compounds, against a 20% limit (`docs/rung4-shortlist2.md`,
      "Step 7").
    - That validation measured only over-flagging, so how often its stable
      calls are wrong is not known.
  - 7 of the 9 earlier zone-boundary points at package settings passed
    (`precheck.csv`). They come from six compounds; Re3Ir and tetragonal
    NaMgPb2 each failed at one.
  - Li–N bonds of 2.08–2.10 Å tie each slab to both of its neighbours, so
    the slabs cannot move against each other freely.
- Against:
  - Z was picked partly because it is the screen's softest point.
    - Re3Ir's corner was also picked as the softest point of a coarse run,
      and it failed.
    - But that corner was already imaginary before the full check: −88.8
      cm⁻¹ in its smoke run (DFT, k 6³).
    - So Re3Ir shows that picking the softest point matters. It is weak
      precedent for a point that no coarse run has found soft.
  - LiRuN has never been made. Its 12-atom cell has free coordinates on
    every site, so [Speculative] more low-lying modes than the earlier
    small cells.
  - An instability that doubles the cell along c would show at Z, U, T or
    R. Z is the only one of those checked anywhere.
- The 0.02 Ry smearing is about as deep as LiRuN's pockets (see "LiRuN's
  small pockets"). It would blur any softening driven by the Fermi surface.
  So a pass here is weaker evidence against that kind of instability than
  against others.

**What a result means.**
- **Fail** (any mode below −5 cm⁻¹): LiRuN fails the candidate rule now. As
  for Re3Ir, the package stays, a `PRECHECK_FAILED.txt` is added, and it is
  not submitted.
- **Pass:** Z is covered. The other points with q_z = ½ (U, T and R) stay
  unchecked, both here and on Hazel. Queuing LiRuN stays the owner's call.
- Neither result gives LiRuN's coupling or Tc.
- If the zone-centre run fails the rule first, Z still runs, as asked,
  unless the owner stops it.
- If the zone-centre job itself crashes, the wrapper stops before Z. Z
  then has to be started by hand.

## Update, 2026-12-02 09:30 UTC: Z runs here, and only after a zone-centre pass

- **The owner's decision (2026-12-02):** "keep it here, stop Z if Γ fails".
  - Both pre-checks stay on this machine, and Z does not run if the
    zone-centre run fails.
  - This replaces "If the zone-centre run fails the rule first, Z still
    runs, as asked, unless the owner stops it" in the plan above.
  - It also changes "If the zone-centre job itself crashes ... Z then has to
    be started by hand": Z now waits until the zone-centre run has
    completed and passed.
- **How the wrapper applies it.** It starts Z only on a clear pass of the
  zone-centre run, checked by a script in the scratch space
  (`gate_gamma.py`). A clear pass needs all of these:
  - **From the raw `ph.x` output** (`lirun.gamma.dyn`), where the rule is
    read, as in `precheck.csv`:
    - 36 modes at q = 0;
    - exactly three of them translations, by the report's own test: the
      mass-weighted overlap with a whole-crystal slide is at least 0.9,
      with the masses read from the file's header (see the 2026-11-17
      update). A file without masses is unclear; the report's older
      fallback test is not used;
    - every other mode at or above −5 cm⁻¹.
  - **From `dynmat.x`, with the sum rule applied, as an extra condition:**
    - 36 modes;
    - the three closest to zero below 1 cm⁻¹ in size;
    - every other mode at or above −5 cm⁻¹;
    - its output no older than the `.dyn` file.
- **When it took effect.** The window now running (started 08:46 UTC) runs
  the fixed wrapper and the guarded queue; both were in place before it
  started. No version of the gate has run yet. The wrapper calls the gate
  only when the zone-centre run ends, so the version in the scratch space at
  that moment decides.
- **Why the raw check comes first.** Independent reviewers found the first
  version of the gate unsafe before it ever ran.
  - It judged the counted modes only after the sum rule. On the raw output
    it only checked that no more than three modes were below −5 cm⁻¹,
    without telling translations from other modes. So a translation below
    −5 cm⁻¹ could hide an optical mode below it.
  - [Likely] The sum rule can move a raw soft mode from just below −5 cm⁻¹
    to above it.
  - In synthetic tests (made-up files), two such cases gave "clear pass"
    although they fail the rule. The fixed gate rejects both.
    - It still passes a normal case, and a case like SbTe2's, with two of
      its translations at −10.7 cm⁻¹ (paired with the normal case's
      `dynmat.x` output).
    - A second review fuzzed it with 400 random cases and found no false
      pass.
  - The gate has not yet read a real 36-mode file. The report functions it
    calls read the real `ph.x` files in `tests/fixtures/phonon/` correctly.
    This `dynmat.x` build was run once on one of them and gave the format
    the gate reads.
- **Anything else leaves Z unstarted:** a fail, or a result the script
  cannot call clearly. That covers output it cannot read, other than three
  translations, `dynmat.x` disagreeing with the raw check, and `dynmat.x`
  output older than the `.dyn` file.
  - The zone-centre result is then judged by hand under the rule, as for the
    earlier pre-checks: the raw `ph.x` frequencies, translations found by the
    same test, and `dynmat.x` as a cross-check.
  - The verdict is written here and in `precheck.csv`.
  - Z is started by hand only if that verdict is a pass. It then continues
    with its own queue in later windows, not the wrapper.
- **The verdict always comes from reading the output under the rule.** The
  script only decides whether Z may start at once, and with it whether the
  zone-centre scratch is deleted at once.
- **The zone-centre scratch** (`lirun/tmp`, about 5 GB).
  - The wrapper deletes it only after a clear pass, and before Z starts.
  - On a fail, an unclear result or a crash it is kept.
  - If the result is then judged a pass by hand, it is deleted before Z is
    started by hand. After a fail it stays until the owner decides.
- **After a crash** (the wrapper exits 1), nothing is rerun until the output
  has been read.
  - The zone-centre queue now refuses to restart a run that ended without a
    clean finish or a pause. Before, it would have started `ph.x` again from
    the first mode and overwritten its output. The Z queue has had the same
    guard from the start.
  - A `dynmat.x` failure shows as exit 4 (unclear), and `dynmat.x` is then
    rerun by hand. A Z crash shows as exit 11.
- **The gate and the wrapper live only in the scratch space.** If a restart
  erases it, Z does not start by itself.
- **The 75% prediction for Z is kept as written, with this scoring note.**
  - It was set when Z was to run whatever the zone-centre result.
  - It is scored only if Z runs to a result. If Z does not run, it is left
    unscored: it counts neither as a pass nor as a fail.
  - The figure scored stays 75%.
  - [Speculative] Given a zone-centre pass, a pass at Z is if anything a
    little more likely, because a structure that is stable at the centre is
    less likely to be unstable elsewhere. If the two results are not
    negatively related, that chance lies between 75% (if they are
    independent) and about 85% (0.75 ÷ 0.88, if every pass at Z comes with
    a pass at the centre). This range is not a new prediction.

## LiRuN passes the pre-check at the zone centre; Z under way, 2026-12-02 12:45 UTC

**Main idea:** LiRuN passes at the zone centre. The lowest counted mode is
+62.1 cm⁻¹, far above the −5 cm⁻¹ line. The three translations, which the
rule leaves out, are at −4.2, +7.0 and +12.0 cm⁻¹. The 88% prediction came
true. Z then started on its own at 11:43 UTC: the wrapper starts it only on
a clear pass at the zone centre, which is how the 09:30 update applies the
owner's decision ("keep it here, stop Z if Γ fails").

**Result [Certain]** (raw `ph.x` output, `lirun.gamma.dyn`, read under the
rule).
- 36 modes at q = 0 in 36 one-dimensional representations of D2h, and 105
  k-points, as planned. (`ph.x` prints "9 Sym.Ops. (with q -> -q+G)": the
  8 operations of D2h plus q → −q+G.)
- **The three translations**, by the report's own test (mass-weighted
  overlap at least 0.9, masses from the file's header): −4.2, +7.0 and
  +12.0 cm⁻¹.
  - Their overlaps are 1.0000, 1.0000 and 0.9999. The highest of the other
    33 modes is 0.014, so the split is clear.
  - They are left out, as the rule says. Even the lowest of them is above
    −5 cm⁻¹, so no raw mode of any kind is below the line, and the pass
    does not rest on the translation exception.
- **The 33 counted modes** run from +62.1 to +673.0 cm⁻¹. None is below
  −5 cm⁻¹. The two lowest are 62.1 and 64.1 cm⁻¹.
- **`dynmat.x`** with the sum rule (`asr = 'crystal'`) agrees.
  - It brings the three translations to 0.00 cm⁻¹ (under 10⁻⁴ in size).
  - It leaves the lowest counted mode at 62.1 cm⁻¹.
  - Matched by eigenvector, the largest change is the 269.8 cm⁻¹ mode, the
    one with the most translation character (0.014). It drops 4.5 cm⁻¹ to
    265.3 cm⁻¹, below the unchanged 268.6 cm⁻¹ mode. Every other counted
    mode moves less than 0.8 cm⁻¹.
- The frequencies are in `data/benchmarks/candidates/precheck.csv`, as for
  the earlier pre-checks.
- This is a pre-check frequency, not a Hazel result. It gives no coupling
  and no Tc.

**What this pass does not show.**
- As noted in "LiRuN's small pockets", the 0.02 Ry smearing is about as deep
  as LiRuN's pockets. So a zone-centre pass may be weaker evidence here
  than for compounds with larger Fermi surfaces. The check that would settle
  this (the zone centre again at 0.01 Ry on a denser k mesh) has not been
  run; that is the owner's call.
- It says nothing about the zone boundary. Z is still running. X, Y and S
  are not checked locally, and U, T and R are checked nowhere.
- It does not show that LiRuN can be made.
- LiRuN is not queued. Queuing it stays the owner's call.

**The gate's first real run.** At 11:43:38 UTC `gate_gamma.py` read the
same two files and called a clear pass. Its printed numbers match those
above. The wrapper (`chain-gamma-then-z.sh`) then deleted the zone-centre
scratch (`lirun/tmp`) and started Z's queue in the time left in the window
(`chain.log`: "gamma clear pass: Z may start", "gamma scratch deleted").
The verdict here comes from the reading above, not from the gate.

**The 88% prediction: a pass, as predicted.** One outcome says little about
calibration. All eight zone-centre pre-checks at full settings have now
passed (`precheck.csv`).

**Cost, measured.**
- Ground state 01:42–01:50 UTC (8 minutes). Then `ph.x` in six windows,
  01:50 to 11:43 UTC: 9.9 hours of `ph.x` wall time (from the windows'
  start and end times), 16.5 minutes per mode on average. The whole run
  took 10.0 hours.
- Modes finished per window: 5, 7, 8, 5, 7 and the last 4.
- That is inside the revised estimate (9.5 to 11 hours, six or seven
  windows) and at the top of the plan's first estimate (5 to 10 hours).

**Z, so far.**
- [Certain] Its output matches the four planned checks:
  - q = (0, 0, 0.1508075);
  - 9 symmetry operations "with q -> -q+G";
  - 210 k-points;
  - 18 representations of two modes each.
- Its own ground state ran 11:43 to 11:51 UTC. The queue then gave `ph.x`
  the rest of the window less its 5-minute margin, a limit of 1557 s. `ph.x`
  checks that limit only between iterations, so it ran 1705 s and paused
  at 12:19:36 UTC.
  - By then the first representation's sixth iteration was already below
    `tr2_ph`. The resumed run marked it converged at once and moved on to
    the second.
  - The pause shows in `ph.out.0` as "Maximum CPU time exceeded". That is
    the marker the queue checks (`queue.log`: "ph paused at the window").
- **Z now runs without the wrapper.** The next window was started by hand at
  12:19:51 UTC, with `recover = .true.`. It runs Z's own queue
  (`lirun-z/queue.sh`) directly, because the wrapper's only remaining step
  would be to re-run the gate.
  - This changes the 09:30 update's "A Z crash shows as exit 11", which was
    the wrapper's code. Z's windows are now logged only in
    `lirun-z/queue.log`.
  - There, a pause shows as "paused at the window" (exit 3) and a crash as
    "FAILED ... queue stopped" (exit 1). A run that ended without a clean
    finish is not restarted ("check by hand", exit 1).
- [Speculative] **When Z ends.**
  - Iterations take about 255 to 305 s for a two-mode representation. Per
    mode and iteration that is about 1.15 to 1.4 times the zone centre's
    111 s for a one-mode representation, close to the 1.2–1.4 assumed.
  - The first representation took 6 iterations. The zone centre's modes
    took 9 on average.
  - At 6 to 9 iterations of 255 to 300 s, the 17 representations left need
    about 7 to 13 hours from 12:20 UTC. Z would end between about 19:30 UTC
    on 2 December and 01:30 UTC on 3 December. More iterations or gaps
    between windows would make it later.
- **Scoring.** Z is running. Under the scoring note in the 09:30 update,
  the 75% prediction is scored, at 75%, only if Z runs to a result. If Z
  stops without one (a crash, a lost scratch space, or a stop by the
  owner), it stays unscored: neither a pass nor a fail.

**Correction.** The section "Update, 2026-12-02 09:30 UTC" was written and
committed at about 09:04 UTC, not 09:30. Its content is unchanged.

**Files.** The zone-centre outputs (`ph.out*`, `lirun.gamma.dyn`,
`lirun.gamma.modes`) stay in this machine's scratch space, not in the
repository. A container restart would erase them. The frequencies survive
in `precheck.csv`.

## LiRuN passes the pre-check at Z; both local points are done, 2026-12-03 08:19 UTC

**Main idea:** LiRuN passes at Z. All 36 modes are positive, and the lowest
is +33.6 cm⁻¹, far above the −5 cm⁻¹ line. At q ≠ 0 there are no whole-crystal
translations, so the rule leaves nothing out: all 36 modes count. The 75%
prediction came true. With the zone centre (62.1 cm⁻¹ lowest counted mode),
both local points now pass. This is a
pre-check frequency, not a Hazel result. It gives no coupling and no Tc.
Queuing LiRuN stays the owner's call.

**Result [Certain]** (raw `ph.x` output; the `dynmat.x` modes file agrees
with `ph.out` to 0.000 cm⁻¹).
- q = (0, 0, 0.1508075) in 2π/a, which is ½ c* of the package axes. Output
  matches the four planned checks: 9 symmetry operations "with q -> -q+G",
  210 k-points, 18 representations of two modes each.
- 36 modes, none negative. The lowest are 33.6, 48.6 and 87.6 cm⁻¹, and the
  highest is 667.2 cm⁻¹. Each frequency appears twice, once per mode of its
  two-mode representation: 18 pairs. All 36 are in
  `data/benchmarks/candidates/precheck.csv`.
- Settings: the package `scf.in` with one change, the `pseudo_dir` path
  (checked with `diff`). Mesh 12×8×4, `ecutwfc` 90 Ry, `degauss` 0.02 Ry,
  `conv_thr` 1e-12, `tr2_ph` 1e-14.
- The CHGNet screen gave +20.3 cm⁻¹ at Z (stable). The lowest DFT mode is
  +33.6 cm⁻¹: the same sign.

**What this pass does not show.**
- The 0.02 Ry smearing is about as deep as LiRuN's pockets, so the same
  caveat as at the zone centre applies. The check that would settle it (0.01
  Ry on a denser mesh) has not been run; that is the owner's call.
- Z is covered. The other points with q_z = ½ (U, T and R) are checked
  nowhere. X, Y and S are not checked locally either.
- It does not show that LiRuN can be made. LiRuN is not queued.

**The 75% prediction: a pass, as predicted.** Scored at 75%, because Z ran
to a result (the 09:30 update's scoring note). One outcome says little about
calibration. By the plan's count, 7 of the 9 earlier zone-boundary points at
package settings passed; with this one it is 8 of 10. The outcome fits both
ends of the note's range (75% if the two results are independent, about 85%
if every pass at Z comes with a pass at the centre), so it does not separate
them.

**Cost, measured.**
- Ground state 11:43 to 11:51 UTC on 2 December. Then `ph.x` from 11:51 UTC
  on 2 December to 08:16 UTC on 3 December: 20.4 hours elapsed, including
  the interruptions below. `ph.x` took 312 iterations in all over the 18
  representations. The last window took 1 hour 4 minutes of wall time.
- That is about 34 minutes per mode, 2.1 times the zone centre's 16.5.

**The end estimate was wrong, and why [Certain].**
- The 12:45 UTC section on 2 December assumed 6 to 9 iterations per
  representation and an end between about 19:30 UTC on 2 December and 01:30
  UTC on 3 December. The iterations ran from 5 to 28 per representation
  (mean 17.3), and Z ended at 08:16 UTC on 3 December, 6.8 hours after the
  late end of that range.
- The estimate rested on the first representation (6 iterations, the low
  end) and the zone centre's average (9, the high end). The first three took
  6 each. The next two took 22, and two later ones took 28. One
  representation is a poor basis for the rest; the running mean was the
  better guide.
- [Likely] The interruptions explain little of the gap. Each cost at most
  one iteration plus a relaunch delay of one to four minutes, so at most
  about half an hour in all.

**Interruptions.**
- Four container restarts killed `ph.x` (about 00:05, 01:02, 03:23 and 05:23
  UTC on 3 December). Each time Z was relaunched from its recover files.
- At 07:11 UTC the relaunch failed within a second. I had switched the shared
  working tree to `origin/main` to start other work, which removed the
  pseudopotential files in `data/benchmarks/candidates/pp/` that `ph.x`
  reads at every start. I put the tree back at 07:12 and relaunched; the
  recover files were untouched, and about a minute was lost. `queue.log`
  labels that 07:12 line "container restart", which is wrong. Other branch
  work now uses a separate git worktree, so a running job's inputs stay put.

**Files.** The Z outputs (`ph.out*`, `lirun.z.dyn`, `lirun.z.modes`) and the
scripts (`queue.sh`, `continue-z.sh`) stay in this machine's scratch space,
not in the repository. A container restart would erase them. The
frequencies survive in `precheck.csv`.

## Hazel run readiness, six days out, 2026-12-03 23:54 UTC

**Main idea:** everything that can be checked without Hazel has been
checked. What decides the week can only be learned on Hazel, and the first
steps learn it in minutes: what the account may request, whether QE starts,
and how 16 ranks scale. The plan below puts those first. The one likely way
to lose days is LiRuN's phonon job reaching its 96-hour limit. That costs a
requeue, not the work done.

**Assumption.** "Six days" is taken as the date the real runs start. This
file does not say what sets that date. Nothing below assumes the owner's
Hazel hours, the limit on concurrent jobs, or how far sections 3 to 5 of
`docs/hazel-runbook.md` have got.

**Checked here [Certain].**
- `DRY_RUN=1` of the chain for the benchmark and every package in the queue
  below prints six well-formed `sbatch` lines.
- `python -m pytest -q` passes on the branch.
- The thread and pool changes below were reviewed twice by a separate agent.
  The first review found three faults (octal and overlong values for `NK`
  and `OMP_THREADS`, and an untested `LOCAL` branch). The second found that
  the task count had the same octal fault. All are fixed, and each fix has a
  test that fails without it.

**Not checked from here.** Slurm itself, Hazel's QE build, the account's
`long` QOS and hour budget, the cores' speed against this machine, default
memory per job, and the limit on concurrent jobs.

**Changed in the chain script (`scripts/hpc/submit_phonon_chain.sh`).**
- Every job now carries `--export=ALL,OMP_NUM_THREADS=1`, and a `LOCAL=1`
  run sets it too. The shell's own value is ignored on purpose. [Likely]
  Without it, a site module that sets the thread count to the node's core
  count would start 16 threads under each of 16 ranks. This was not seen on
  Hazel; it is a guard. `OMP_THREADS=<n>` overrides it.
- `NK=<n>` adds `-nk <n>` to the two `pw.x` jobs and to `ph.x`, and must
  divide the number of tasks. Without `NK` nothing changes. Both switches
  take a positive integer of at most four digits with no leading zero,
  because bash reads `08` as octal, and so does the task count. `NK` is
  checked against the task count, not against the rank count of a custom
  `LAUNCHER`, which the script does not parse. Values bash accepted before
  are now refused if they have a leading zero (`01`) or, for the task count,
  five or more digits. Every call in this file passes `16` and still works.
- No pool setting has been measured for 16 ranks. Pools raise memory per
  rank [Speculative]; check `seff` after the first jobs.

**Gaps found.**
1. **LiB2C2 (the second calibration point) is unusable.** Plain PBE swells
   its c axis by 14% (see the room-temperature table above). It needs a
   D3 re-relaxation, and `scripts/prepare_phonon_candidate.py` has no
   van der Waals option. So the calibration track has two points, Mg2RhH6
   and SrB3C3, until that is built. The chain script still accepts
   `lib2c2`: it carries no `PRECHECK_FAILED.txt`, so a submission would run.
   Do not submit it.
2. **No single-point pre-check is recorded for `kinh3`, `mg2rhh6`,
   `srauh3` or `srb3c3`** in `data/benchmarks/candidates/precheck.csv`.
   A package that is unstable at Γ would spend its Hazel hours for nothing.
3. **LiRuN is not queued.** It passed both local points. Queuing it is the
   owner's call.
4. **A timed-out job leaves its dependants waiting.** The jobs after `ph`
   use `afterok`, so a time-out leaves them pending, never run. After a
   time-out, cancel the dependants with `scancel`, then resubmit with
   `START_AT=ph`. The resubmission creates a new chain.
5. **Where results go.** Step 8 of "Running it on Hazel" applies to the
   benchmark only. Candidate reports and files go under `data/raw/hazel/`
   (see "Candidate results stay private").

**LiRuN's phonon time, with the Z measurement in.** The table above assumed
1.2 to 1.4 times the Γ cost per mode away from Γ. Z took 2.06 times. Scaling
the committed estimates by the ratio for five non-Γ points,
(1 + 5 × 2.06) / (1 + 5 × 1.3) = 1.5, gives these:

| Step | Committed estimate | Scaled by 1.5 | Limit |
| --- | --- | --- | --- |
| Phonons, six q-points, 16 cores | 23–80 h, central 40 h | about 35–120 h, central 60 h | 96 h |
| Smoke phonons (3 non-Γ points, so 1.47) | 3–9.5 h, central 5 h | about 4.4–14 h, central 7.3 h | 12 h |

- **Break-even.** The full job reaches 96 h if everything else is a further
  1.6 times slower than the committed central estimate. The smoke job
  reaches 12 h at 1.6 times.
- **Probability [Speculative].** Roughly one in six to one in three that the
  full phonon job needs a second submission. I could not narrow it. The
  two things that decide it, how the cores compare with this machine and
  how well 16 ranks in one pool scale, are both unmeasured.
- **Cost of a miss.** A time-out loses at most the iteration in progress
  (a forced kill was tested through five resumes). The price is a new place
  in the queue, plus the cleanup in gap 4.
- **Option.** If `sqos` shows a `long` QOS for the account, LiRuN can ask for
  more than 96 hours there. The chain needs `CHAIN_MODE=full` and
  `PH_TIME`, and `QOS` is an argument.

**Proposed order** (the owner decides; this repeats the recorded queue and
adds the checks).
1. Runbook sections 3 to 5, if not done. On the login node run `sa`,
   `sqos`, `si`, and write down the partitions, QOS limits, cores per node,
   hours, and the limit on concurrent jobs. Run once per clone:
   `git config core.hooksPath .githooks`.
2. Cubic NaMgPb2 (`namgpb2`): `DRY_RUN=1`, then its smoke run. It takes
   minutes and shows whether QE, MPI and the chain work. Keep its files
   under `data/raw/hazel/`.
3. Optional, on `compute_partners` with QOS `short` (under 2 hours,
   preemptible): a copy of the benchmark with `NK=4 PH_TIME=01:00:00`,
   against one with no `NK`. Compare the time per iteration in the two
   `ph.out` files. This is the only way to learn the pool effect before
   LiRuN. The benchmark is exempt from the privacy rule.
4. Zr6Ga2Ni full run. Its smoke run is optional (4 to 6 hours on 16 cores).
5. Only if the benchmark passes rule 1: the calibration points and the
   candidates, in the recorded order. LiRuN goes ahead of the four older
   rung-4 packages only if the owner queues it.

**What would change this.** An account with no `long` QOS and a 96-hour
ceiling, together with a LiRuN smoke phonon job that takes more than about
11 hours (1.5 times its central estimate), would make a second LiRuN
submission the expected case. A first benchmark job that fails to start QE
would move every date.

**Open questions for the owner.** Is LiRuN to be queued? Do you want local
Γ pre-checks at full settings for the four room-temperature packages
before the run? Does the smoke-run λ line at line 421 of this file (in
"Rehearsal of the new packages on this machine") count under the privacy
rule?

## Owner decisions, 2026-12-04: LiRuN queued, pre-checks first, one λ line private

The owner answered the three open questions in "Hazel run readiness, six
days out". Nothing here has run on Hazel.

1. **LiRuN is queued.** Its recorded position stands: ahead of the four older
   rung-4 packages (LiGaIr, SbTe2, CsIr2P2, cubic NaMgPb2 last), because it
   passed its gate and both local pre-check points. The owner did not say
   where it goes relative to the room-temperature candidates. The recorded
   rule only places it ahead of the four older packages, and that is what
   stands. Its first Hazel job is its smoke run, as for the other packages.
2. **Full-settings pre-checks run here, before the Hazel run, for `kinh3`,
   `mg2rhh6`, `srauh3` and `srb3c3`.** The rule is the one in "Stability
   pre-check at single points": the package's own `scf.in`, then `ph.x` at one
   q-point, no electron-phonon step, and a mode below −5 cm⁻¹ fails (the three
   zone-centre translations are left out). The plan, the points and the cost
   follow in a later section, once one package has been timed.
3. **The smoke-run λ line at line 421 of this file counts under the privacy
   rule.**
   - It stays in the file: `AGENTS.md` forbids deleting content under
     `docs/`, and the owner did not waive that.
   - It is already public. The commit that holds it, `cbb1892`, is on
     `origin/main`. Removing it now would not undo that, which is the
     reasoning of 2026-11-19 ("Candidate results stay private") above.
   - From now on no new text quotes a candidate's λ or Tc from any run on
     this machine either. Frequencies from the single-point pre-checks stay
     in `precheck.csv`, by precedent.
   - The ORC review should list this line with the rest.
   - **Open:** line 450 gives a smoke λ for CsIr2P2 of the same kind. The
     privacy check does not flag it, because the value and the compound are
     not on the same line. The owner has not ruled on it. Lines 535 and
     1018 concern Zr6Ga2Ni, which is exempt.
   - **Open:** `AGENTS.md` says "Hazel results", which does not cover a λ
     from this machine. Widening it changes the rule and the checker, so it
     needs the owner's wording and a review first.

**Hazel setup.** The owner can log in now. The first-login steps, the
environment, `sa`/`sqos`/`si` and the first two jobs are not done yet. They
are planned for the days before 9 December.

## Room-temperature pre-checks, first results: KInH3 passes, SrAuH3 fails, 2026-12-04 10:20 UTC

**Main idea:** KInH3 passes at four high-symmetry points, so it stays in the
queue. SrAuH3 fails at 0 GPa, in the package's arrangement and in the
published one. The package holds a far higher-energy arrangement than the
published compound, so its first failure, taken alone, said little. A
zone-centre check alone would have passed the published arrangement.
Frequencies only; no coupling and no Tc. The owner's decision of 2026-12-04
(item 2) asked for these. Mg2RhH6 and SrB3C3 are still running; their
results will be appended.

**Method [Certain].** The rule of "Stability pre-check at single points":
the package's own `scf.in` (only `pseudo_dir` made absolute), then `ph.x`
at one q-point with no electron-phonon step. A mode below −5 cm⁻¹ fails;
the three zone-centre translations are left out, found by the report's own
overlap test. Run here on 4 cores in 4 pools, QE 7.6. Frequencies are in
`data/benchmarks/candidates/precheck.csv` (nine new rows). The raw
`ph.x` output stays in this machine's scratch space.

**KInH3 passes at Γ, X, M and R [Certain].** Lowest counted mode, cm⁻¹:

| Point (2π/a) | Γ (0 0 0) | X (½ 0 0) | M (½ ½ 0) | R (½ ½ ½) |
| --- | --- | --- | --- | --- |
| Lowest counted mode | 86.2 | 63.7 | 73.6 | 92.0 |
| Wall time, ground state and 15 modes | 13 min | 27 min | 29 min | 11 min |

- At Γ the three translations come out at 3.7 cm⁻¹, left out by the rule.
- The 4×4×4 mesh has ten inequivalent q-points. Six were not checked
  ((¼ 0 0), (¼ ¼ 0), (¼ ¼ ¼), (½ ¼ 0), (½ ¼ ¼), (½ ½ ¼)). The track's prior
  for an imaginary mode in KInH3 was 55%. Four clean points do not settle
  the other six. [Likely] the likeliest sites in a cubic perovskite are the
  zone-boundary points, but that is not checked here.
- **Cost.** Each point took 10–30 minutes on 4 cores. By those timings the
  six remaining points are a few hours in all.

**SrAuH3 fails at 0 GPa [Certain for the numbers].**
- **As packaged**, at R: six modes below −5 cm⁻¹, the lowest −719.5 cm⁻¹. The
  cell was converged (residual pressure 0.09 kbar).
- **The package's arrangement is not the published one [Certain].** The
  package copies Alexandria's entry `agm002494931`
  (`scripts/prepare_phonon_candidate.py`, lines 117–120): Sr at the origin
  with the hydrogen octahedron around Sr, Au at the body centre. The
  published structure recorded in "Room-temperature track" has Au at 1a and
  Sr at 1b, with the octahedron around Au.
- **The published arrangement is far lower in energy [Certain, PBE, these
  pseudopotentials].** Relaxed here at 0 GPa it gives a = 3.969 Å and a total
  energy 0.301 Ry (4.1 eV) per formula unit below the package's, at the same
  cutoff, k mesh and smearing, both at about zero pressure. Its relaxed a is
  3.7% above the 3.828 Å recorded for the published structure. The pressure
  and method of that value are not recorded here, so this is not a check.
- **The published arrangement is unstable at 0 GPa too [Certain for the
  numbers].** At X, M and R, one to two modes between −487 and −449 cm⁻¹. At
  Γ it is clean (lowest counted mode 76.4 cm⁻¹, translations 12.7).
  - This agrees with the literature note that SrAuH3 is stable only above
    about 7 GPa [from the papers, not rechecked].
  - The Alexandria imaginary mode at 0 GPa, recorded above, belongs to the
    package's arrangement.
- **What follows.** `srauh3` now carries a `PRECHECK_FAILED.txt`, so the
  chain script refuses a full run of it, and the test covers it. It leaves
  the queue under the rule of 2026-11-16, and KInH3 is the first room-
  temperature candidate.
- **Open, the owner's call:** R1 was meant as an ambient-pressure
  candidate. A pressure run in the published arrangement would need the
  package rebuilt from that arrangement and relaxed at pressure (the builder
  already has a pressure option). The relaxation took 3 minutes and the four
  points 1.5 hours here. I have not done it.

**Limits [Certain].** One functional (PBE), ONCV pseudopotentials, harmonic
phonons, and hydrogen needs anharmonic corrections. A pre-check proves
nothing at q-points it did not visit.

**Updates to earlier text** (the earlier lines stay as written).
- The room-temperature package table: `srauh3` is "built", and it is now also
  marked failed at 0 GPa (see above). `kinh3` stays "built".
- "Reordered by the electron-phonon network", item 3: SrAuH3 is not run second.
  It is off the queue under the rule of 2026-11-16, and KInH3 is the first
  room-temperature candidate.
- "Hazel run readiness", gap 2: single-point pre-checks now exist for `kinh3`
  and `srauh3`. `mg2rhh6` and `srb3c3` are still running.

## Privacy rule widened to every machine, owner decision, 2026-12-04 14:51 UTC

The owner answered the two open items in "Owner decisions, 2026-12-04".
Nothing here has run on Hazel.

1. **Line 450 counts under the privacy rule**, like line 421. It gives a
   smoke-run λ for CsIr2P2. Both lines stay in this file, because `AGENTS.md`
   forbids deleting content under `docs/` and the owner did not waive that.
   Both are already public: the commit that holds them, `cbb1892`, is on
   `origin/main`, so the ORC review should list them with the rest. Lines 535
   and 1018 concern Zr6Ga2Ni, which is exempt.
   - **Open, not ruled on:** the same commit, and earlier ones, also hold
     smoke-run phonon frequencies for NaMgPb2, SbTe2, CsIr2P2 and LiMgPb2 in
     the translation tables and bullets at about lines 411 to 414, 446 to 448
     and 466 to 467 (a review of 2026-12-04 found them). They are results of
     the same kind as the two λ lines, from smoke runs on this machine, and the
     owner has named only the λ lines. The privacy check does not flag them.
     They stay in the file for the same reason. The owner decides whether the
     ORC list should include them.
   - **Open, not ruled on, found by a second review:** more smoke-run text of
     the same kind, which the owner has not ruled on, at lines 213 to 215
     (Re3Ir frequencies and a smoke λ,
     the same kind as lines 421 and 450),
     669 (LiGaIr), and 1701 to 1702 (Re3Ir). The file
     `tests/fixtures/phonon/ligair-smoke-coarse.a2Fsave` is a LiGaIr smoke
     electron-phonon output. It was added in `5e52e70` (2026-11-29), is on the
     pushed branch but not on `origin/main`, and the path rule skips
     `tests/fixtures/`. Pre-check frequencies also appear in prose outside
     `precheck.csv`, at about lines 384, 603, 1821 to 1848, 1936 to 1956 and
     2192 to 2225. Re3Ir and LiGaIr have packages under
     `data/benchmarks/candidates/`, but the 2026-11-19 decision named only
     NaMgPb2, CsIr2P2, SbTe2 and LiMgPb2, so whether they count is also the
     owner's call. None of this is deleted.
2. **The rule is widened from "Hazel results" to results for candidate
   compounds from any machine**, smoke or full: this container, a laptop, a
   cluster. The wording is in `AGENTS.md`.
   - **Kept private:** reports, `lambda` files, phonon files, and Tc, λ or ω_log
     values, or text quoting them, until the owner says the ORC has reviewed
     them. Hazel results go under `data/raw/hazel/`; results from any other
     machine go under `data/raw/local/`. Both are ignored by git.
   - **Still exempt:** the Zr6Ga2Ni benchmark and values calculated or
     published by others. What was already public stays as it is; the decision
     of 2026-11-19 says so of the single-point pre-checks in `precheck.csv`.
     An earlier draft of this section and of `AGENTS.md` called all pre-check
     frequencies "public by the 2026-11-19 decision". That overstated it, and a
     review of 2026-12-04 caught it: the decision covers what was public on
     that date, not rows added later (see "Pre-check rows, held" below).
   - **Changed in the repository:** `AGENTS.md` (the privacy bullet and one
     line of the tiers, plus a definition of "candidate compounds" and a note
     that the network's predicted Tc values are not ruled on),
     `results/README.md`, a comment in `.gitignore`, and the wording of
     `scripts/check_hazel_privacy.py`, `.githooks/pre-commit` and
     `tests/test_privacy_rules.py`. No check changed what it blocks: the path
     rule and the line rule never asked which machine produced a result.
   - **Not changed:** `.claude/agents/reviewer.md` still says "the Hazel
     privacy rule" and lists "Tc values" but not λ or ω_log. It is the
     reviewer's own instruction file, so the owner decides whether to widen it.

**What protects it, and what does not.**

| Layer | Stops | Misses |
| --- | --- | --- |
| `.gitignore` (`data/raw/`, `results/*`) | Files in those places | A file put anywhere else |
| Path rule (hook, pytest, CI) | Output files by name or location | A result in a file with an ordinary name |
| Line rule (hook only) | A line that names a candidate and gives a Tc, λ or ω_log number | A value on another line, or under a heading that names the candidate |
| `AGENTS.md` and review | What the others miss, if the session follows it | A session that does not read it |

- **Measured 2026-12-04:** a block-level version of the line rule flags 10
  existing blocks in the tracked text files, and still misses line 450,
  because CsIr2P2 is named in the heading above the paragraph. It was not
  adopted. The hook, `--no-verify` and a commit through the GitHub API can all
  be bypassed, and CI runs only the path rule.
- **Not ruled on:** the electron-phonon network's predicted Tc values for the
  candidates (section "Reordered by the electron-phonon network" and
  `docs/eph-surrogate.md`). They are already in the public history. They are
  predictions, not results of a calculation on the compound, but the words
  "Tc values" in `AGENTS.md` can be read to cover them, so `AGENTS.md` now
  says "ask the owner before adding new ones".
- **Pre-check rows, held:** the 2026-11-19 decision keeps what was already
  public as it is, the pre-checks included. Rows were added after it, in six
  commits (`git log --follow` shows them; plain `git log` stops at the file's
  rename in `cbb1892`): tetragonal NaMgPb2 (`e99b72f` of 2026-11-19 23:44 UTC,
  `ae12206` of 2026-11-20, `79cccb5` of 2026-11-21, all on `origin/main`),
  LiRuN (`045d179` of 2026-12-02 and `2bf7386` of 2026-12-03) and KInH3 and
  SrAuH3 (`8b358fa` of 2026-12-04). So the practice of adding public
  pre-check rows continued for weeks after the decision, which is real
  precedent. The repository does not show an owner statement that settles it.
  Line 2158 of this file says "by precedent" in the section that records the
  owner's decisions of 2026-12-04, but the owner's own words recorded there
  concern the λ line, so it is unclear whether the owner ruled on pre-checks.
  This section treats it as not ruled on. Rows for Mg2RhH6, SrB3C3 and the
  further KInH3 points are therefore not added to `precheck.csv` until the
  owner says whether the pre-check frequencies stay public for results
  computed after 2026-11-19. The runs continue; their output stays outside
  the repository. The cost of holding is small and the cost of an
  unwanted disclosure is not; the owner can lift the hold with one sentence.

## First Hazel day: environment, launcher, tools check, benchmark submitted, 2026-12-09 22:38 UTC

**Main result:** Quantum ESPRESSO runs on Hazel from the conda environment in
research storage when started with `mpirun`. Under plain `srun` it starts
separate one-process copies; `srun --mpi=pmix` was not tried. With `LAUNCHER="mpirun -np 16"`, the cubic
NaMgPb2 smoke chain completed all six steps. The Zr6Ga2Ni benchmark's full run
was then submitted. The owner typed every command on the login node; the
assistant ran nothing on Hazel.

**What was checked, in order [Certain].**

| Check | Outcome |
| --- | --- |
| `sa`, `sqos` | Account `libstudents_cpu`, default QOS `normal`. On `compute`, `normal` allows 4 days, 256 CPUs and 8 nodes per job, and 1024 CPUs per user; `long` allows 10 days, 128 CPUs and 4 nodes per job, and 256 per user. `short` (2 hours) is on `compute_partners`. `xfer` allows 2 days and 4 CPUs. |
| `scripts/hpc/setup_qe_env.sh <research_storage>` | Installed conda-forge `qe` 7.6 (the `mpi_openmpi` build, with Open MPI 5.0.11) in research storage. All seven programs and numpy report `ok`. After each login, put the environment's `bin` first on `PATH` (the script prints the line). |
| Can compute nodes see research storage? | Yes. `scripts/hpc/check_qe_mpi.sbatch` (job 2521195) found the four programs it looks for (`pw.x`, `ph.x`, `epw.x`, `wannier90.x`) under the research-storage path on a compute node. |
| Launcher | Plain `srun -n 2` gave `2 x Number of MPI processes: 1` (two separate copies). `mpirun -np 2` gave `1 x ... 2`. So every chain on Hazel needs `LAUNCHER="mpirun -np <n>"`, where `<n>` is the chain's task count. The script does not check that the two match. |
| Default memory | 2 GB per core when `MEM` is unset: `sacct` shows `ReqMem` 32G at 16 tasks and 2G at 1. |
| Tools check: cubic NaMgPb2 smoke chain (jobs 2521308 to 2521313) | All six jobs `COMPLETED`. `scf.out` shows 16 MPI processes and 1 thread per process. The report step completed, and its check that the coupling came from the fit mesh passed. |

**Timings of the tools check [Certain].** Hazel on 16 cores, against the
rehearsal on 4 cores in "Rehearsal of the new packages on this machine".

| Step | Hazel, 16 cores | Rehearsal, 4 cores |
| --- | --- | --- |
| Dense ground state | 20 s | 52 s |
| Ground state | 8 s | 12 s |
| Phonons with electron-phonon coupling | 9 min 40 s | 22 min |
| Force constants, a2F and λ, report | 11 s, 22 s, 8 s | 2 s, 10 s, 2 s |

- The largest `MaxRSS` was about 3.1 GiB (3231948K), in the phonon step.
- The first test job waited 23 s in the queue.
- The phonon step took 2.3 times less wall time on Hazel. That does not
  measure how the job scales with cores, because the two runs also differ in
  machine and inputs:
  - The rehearsal's `scf.in` still set `la2F` (removed in `a45627d`), so its
    phonon step took the coupling from the coarse mesh, while Hazel's took it
    from the fit mesh.
  - The rehearsal predates the chain's `OMP_NUM_THREADS=1` (`7103fbb`).

**The benchmark's full run, as submitted (jobs 2524441 to 2524446).**

```bash
CHAIN_MODE=full PH_TIME=96:00:00 LAUNCHER="mpirun -np 16" scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni <work>/rtsc/zr6ga2ni-full compute normal 16
```

- **Two changes from step 6 of "Running it on Hazel".**
  - The launcher, for the reason above.
  - The phonon job's limit is raised from the package's 24 hours to 96 hours,
    the `normal` maximum. `sbatch --test-only` accepted it.
- **Why the longer limit.** The "5 to 20 hours" above was scaled from a
  2-core rehearsal, before the smoke rehearsal of 2026-11-18. That smoke
  run's phonon step alone took about 9.2 hours on 4 cores, which that section
  says overstates the computing needed. The full run's k-point grids hold 3.4
  times as many points in both ground-state runs, and its q-mesh is 2×2×4
  against the smoke run's 1×1×2.
- **No forecast is made.** No point of this job has been timed on Hazel
  (F25, F26 in `AGENTS.md`).
- Before submitting, the dry run's copy was checked to read `mode=full` and
  the `12 12 24` fit mesh.
- For memory, `pw.x` estimated the fit run at 4.83 GB in total and 309 MB per
  process, against the 32 GB default. Its estimate is a lower bound.

**Housekeeping.**
- `scripts/hpc/stage_inputs.sh` put `-maxdepth` after `-name` in the `find`
  that lists pseudopotentials, so GNU find on Hazel printed a warning at every
  submission. It warns only when its input is a terminal, which is why runs
  here never showed it. Both versions list the same files, as was checked
  here side by side. The options are now in order.
  `tests/test_stage_inputs.py` runs the script with a pseudo-terminal as its
  input and checks the listing and that no warning is printed; it fails on the
  old line. It also checks the order in the source.
- The NaMgPb2 smoke run was copied to research storage, without its `tmp/`.

**Next.**
- When the phonon job's first q-point is done, its time per irreducible
  representation gives the first estimate of the whole run that is based on
  Hazel.
- `decider` advised on this plan on 2026-12-03 at 23:49 UTC. Its reply is in
  that day's session, not in this repository. Its advice, in order:
  - the setup checks, then the NaMgPb2 tools check;
  - the benchmark's full run on `normal`;
  - beside the full run, a copy with `NK=4 PH_TIME=01:00:00`, to compare the
    seconds per `ph.x` iteration with and without pools.
- Step 3 of "Proposed order" in "Hazel run readiness" above (`954fd40`) holds
  that copy, without naming `decider` and changed in three ways:
  - it is marked optional;
  - it runs on `compute_partners` with QOS `short`;
  - it comes before the full run, not beside it.
- Today's runs skipped that step. The copy has not been submitted yet. It
  decides the pool setting for LiRuN's long phonon job.
- If the benchmark passes rule 1, `decider` reviews the changed plan before
  any candidate's full run.

## Pool test and two benchmark runs, 2026-12-10

`$WORK` in this section is the owner's shell shortcut, set at each login with
`export WORK=/share/$GROUP/$USER`; nothing in the repository sets it.

**Pool test.** This is the copy `decider` advised on 2026-12-03 (see "Next"
above). The command given to the owner was

```bash
CHAIN_MODE=full NK=4 PH_TIME=01:00:00 LAUNCHER="mpirun -np 16" scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni $WORK/rtsc/zr6ga2ni-nk4 compute normal 16
```

on `compute`/`normal`, 16 ranks, one thread each, as jobs 2526205–2526210,
with `q2r`, `matdyn` and `report` (2526208–2526210) cancelled at once. Its
`pw.x` output reports `npool = 4`. Its `CHAIN_MODE.txt` reads `mode=full`
[Certain], so it ran the package unchanged, like the run it is compared with. It ran beside the full run on `normal`, as
`decider` advised, not as step 3 of "Proposed order" had it.

`sinfo` lists c020n04, c022n03 and c025n01 each with 32 CPUs, 188000 MB and
the features `intel,cascadelake,gold6226`. c021n04, where the pooled full run
started (below), was not checked.

| Step | No pools (2524441–2524443) | `NK=4` (2526205–2526207) |
| --- | --- | --- |
| `scf-fit`, wall time (`sacct`) | 13 min 46 s, c022n03 | 10 min 09 s, c025n01 |
| `scf-fit`, MaxRSS of the batch step | 7.56 GiB | 8.12 GiB |
| `scf`, wall time | 2 min 52 s, c022n03 | 2 min 12 s, c022n03 |
| `ph`, iteration 1 (`total cpu time`) | 45.2 s, c020n04 | 30.7 s, c022n03 |
| `ph`, mean gap over iterations 2–8 of the first representation at Γ | 51.7 s | 35.7 s |
| `ph`, MaxRSS of the batch step | not available while it runs | 4.29 GiB |

- Ratios: `ph` 1.45 on the mean gap (1.47 at iteration 1), `scf-fit` 1.36,
  `scf` 1.30. `av.it.` agrees to within
  0.4 at each of the eight iterations, so the work per iteration looks the
  same.
- Limits: one pair of runs on shared nodes; the `ph` figures come from
  `ph.x`'s `total cpu time` column, which in local outputs of the same
  conda-forge build tracks elapsed time since `ph.x` started (it carries
  over after a `recover` restart); that neither job here had restarted is
  [Likely], because `sacct` gives job 2524443 its first start time and job
  2526207 one run to its limit; they cover
  one representation at one q-point, and whether the ratio holds elsewhere is
  not known.
- Differences between the runs: `NK`, `PH_TIME`, the nodes and the time of
  day. Both used the same package and were submitted from the same Hazel
  clone; no update of the clone between them was recorded.
- The copy's `ph` stopped at its 1-hour limit (`TIMEOUT`), as planned.

**The benchmark's first q-point, without pools.** The 2×2×4 grid has 6
irreducible q-points. Γ has 18 irreducible representations. 17 had converged
at a `total cpu time` of 14460.5 s, about 851 s each, and the 18th was under
way at 14693.8 s. After the last representation `ph.x` also computes the
electron-phonon matrix elements at that q-point, so Γ takes longer than the
representations alone. Job 2524443 started on 2026-12-09 at 17:53:35, Hazel
time.

**Decision.**
- `decider` was asked on 2026-12-10 whether to restart the benchmark with
  pools. Its reply is in that day's session; in summary:
  - it advised, with probability 0.7, an option the brief had left out: run a
    full pooled chain beside the running one, have the owner name the run of
    record before either finishes, and compare the two runs' Γ dynamical
    matrices once both have finished Γ, then cancel the slower or keep both;
  - if only one run could go on, a restart rather than keeping the old one
    (0.6), after checking how far Γ had got;
  - its biggest risk was an hour budget for the account. `sacctmgr show
    assoc` shows no `GrpTRESMins`, `GrpTRESRunMins` or `MaxTRESMins` for
    `libstudents_cpu`; hour (TRES-minute) limits at the QOS level were not
    checked. A second run
    lowers the shared account's fair-share priority for a while [Likely].
- The owner's decision of 2026-12-10, in their words: "yes run both, pooled
  one is official I think". Read here as: the pooled run is the run of record.
  The owner was asked to say before either run reaches a result if that
  changes.
- The pooled full chain, submitted the same day as jobs 2537613–2537618, with
  `scf-fit` started on c021n04:

  ```bash
  CHAIN_MODE=full NK=4 PH_TIME=96:00:00 LAUNCHER="mpirun -np 16" scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni $WORK/rtsc/zr6ga2ni-full-nk4 compute normal 16
  ```

  Its dry run showed `-nk 4` on `pw.x` and `ph.x`, `--time=96:00:00` on `ph`,
  and `compute`/`normal` on every job. It also printed `find`'s warning about
  `-maxdepth`, which `4e1e17e` removed. The Hazel clone is at `582a491`
  (`git log -1` on Hazel, after both full runs were submitted), an ancestor of
  `4e1e17e`. From `582a491` to this commit, `scripts/hpc/` and
  `data/benchmarks/candidates/zr6ga2ni/` differ only in that `find` line
  (`git diff --stat`), and both versions list the same files, as checked here
  for `4e1e17e` [Certain for the diff; the listing was checked in this
  container, not on Hazel].
- The run without pools (2524441–2524446) goes on as the cross-check. The
  two runs' Γ dynamical matrices should agree to numerical noise [Likely; not
  yet checked].

**Next.**
- A Hazel-based estimate of the whole run once a q-point other than Γ has
  been timed.
- The pool result favours `NK=4` for LiRuN's long phonon job [Likely]. That
  goes to the `decider` review of the changed plan that comes before any
  candidate's full run, if the benchmark passes rule 1.

## Mixing test on the stalled benchmark piece, 2026-12-10

**Question.** Both benchmark runs (jobs 2524443 and 2537615) stopped with "No
convergence has been achieved" after iteration 150 of the first piece of
q-point 2 (the readings are in `docs/hazel-runbook.md`, "Live progress page").
Does a different mixing setting, or a looser threshold, get past that piece?

**What ran.** Two 3-hour copies of the `ph` step, resumed at q-point 2 only,
one node each, submitted together on 2026-12-10 (`$WORK` is defined in "Pool
test and two benchmark runs, 2026-12-10", above). Each used its own run
directory, `zr6ga2ni-q2-a` and `zr6ga2ni-q2-b` under `$WORK/rtsc/`, made by
hand from the stopped benchmark run, with `ph.in` edited by hand with `sed`
(the commands are in that day's session). The queue then showed only the two
`ph` jobs; the steps after them were not in the queue:

```bash
CHAIN_MODE=full START_AT=ph NK=4 PH_TIME=03:00:00 LAUNCHER="mpirun -np 16" scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni $WORK/rtsc/zr6ga2ni-q2-a compute normal 16
```

(and the same with `-q2-b`). `CHAIN_MODE.txt` reads `mode=full` in both
[Certain, read on Hazel]. The settings below were read from each run's
`ph.in` on Hazel with `grep`, not from what the commands were meant to set:

| `ph.in` line | A (job 2589414) | B (job 2589418) |
| --- | --- | --- |
| `tr2_ph` | `1.0d-14` | `1.0d-12` |
| `recover` | `.false.` | `.false.` |
| `start_q`, `last_q` | 2, 2 | 2, 2 |
| `alpha_mix(1)` | `0.3` | not set (ph.x's default) |
| `nmix_ph` | `8` | not set (ph.x's default) |

The two runs differ in more than one setting, and in the node they ran on
(A on c205n14, B on c201n12; whether the two nodes have the same processor
type was not checked). Both also differ from the earlier benchmark runs in
`start_q`, `last_q` and `recover`, so they start at q-point 2 with no restart
data.

**Result [Certain].** Read with `scripts/hpc/progress_page.py`, and the counts
checked against the raw `ph.out` with `grep -c`. The times are `ph.x`'s "total
cpu time" column, which runs with elapsed time since `ph.x` started.

| | A | B |
| --- | --- | --- |
| How it ended | `TIMEOUT` at 03:00:01 | cancelled by the owner at 02:07:28 (`sacct` gave the user number, which matched `id -u`; the reason was not recorded) |
| Pieces converged, of 18 | 5 | 1 |
| Pieces that ended "No convergence" | 0 | 0 |
| First iteration at | 470.5 s | 475.0 s |
| Pieces done at | 2506.5, 4387.0, 6394.9, 8573.5, 10675.7 s | 3979.0 s |
| Time per piece (from the first iteration, then differences) | 2036.0, 1880.5, 2007.9, 2178.6, 2102.2 s (mean 2041 s) | 3504.0 s |
| At the end | piece 6, iteration 1 | piece 2, iteration 27, 1.7e-12 against a target of 1e-12 |

B's first piece took 1.72 times as long as A's first piece (3504.0 against
2036.0 s), with a threshold 100 times looser. That is one piece, on another
node.

**Reading.**
- [Certain] With A's settings, the piece that stopped both earlier runs
  converged, and so did the four after it.
- [Likely] B's first piece converged because its threshold is looser, not
  because the climb is gone: in job 2524443's readings the error was already
  below 1e-12 by iteration 31, before it climbed. B is not shown to be a fix.
- [Likely] If the other 13 pieces take as long as these five, the rest of
  q-point 2 under A needs about 7.4 hours if it resumes from A's saved state
  (13 pieces of 2041 s), and all of it about 10.3 hours if it starts again
  (470.5 s plus 18 pieces of 2041 s). The five pieces ranged from 1880 to
  2179 s. Pieces with more modes may take longer; that was not checked.
- [Speculative] About a 65% chance that all 18 pieces of q-point 2 converge
  under A. It is a judgement with no calculation behind it: five pieces of
  five converged, against a stall in the first piece of the earlier runs. It
  is lower for q-points 3 to 6, which no test has touched. A piece whose error
  climbs back up would lower it.
- Not shown: pieces 6 to 18, and q-points 3 to 6. Which of A's two changes
  matters is not known, since B changed a different setting.

**Open question for the pull request:** does a full rerun converge with
test A's mixing settings? The next step, pieces 6 to 18 of q-point 2 under A
(about 7.4 hours if resumed [Likely]), answers it for q-point 2 only. Nothing
is timed beyond q-point 2. If q-points 3 to 6 take anything like q-point 2,
a rerun of q-points 2 to 6 is over a day, so `decider` is to see it before any
such run (AGENTS.md: a compute campaign of more than a day).

**Found when the progress script first read real Hazel output.** Its counts
matched the raw files, and it raised no warning that was not true. Two things
in it are wrong and not yet fixed: for a run that has stopped, its "time left"
adds the time since the last write to the piece in progress, so once hours have
passed that piece counts as finished and the figure is one piece short (12 pieces
at the page's median of 2102 s, 7.0 hours, where 13 are left), and it is shown
for a run that is not running; and a q-point's first piece includes the time up
to the end of its first iteration (470 s here, of the first 2506 s), so a
median taken over very few pieces runs a little high.

## Plan to run q-points 3 to 6 side by side, 2026-12-11 (written before any of those runs)

**Question.** The benchmark's phonon step has six q-points. Γ is done, and q-point 2 is being finished
under test A's settings (section above). Can q-points 3 to 6 run as separate jobs at the same time and be
joined into one answer, instead of one after another in one job?

**Not decided.** This section records a plan, the evidence for its bookkeeping, and `decider`'s advice. The
owner has not yet said whether to run it. No benchmark λ had been computed or read when it was written.

### The folder recipe

One folder per q-point, made from the stopped pooled run `$WORK/rtsc/zr6ga2ni-full-nk4` (`$WORK` is defined
in "Pool test and two benchmark runs, 2026-12-10"). It copies the ground state and leaves out the phonon
scratch (`tmp/_ph0`), then edits `ph.in`. This is the recipe test A used for q-point 2; the section above
left its commands out. For q-point `n`, with `n` set first (for example `n=3`):

```bash
s=$WORK/rtsc/zr6ga2ni-full-nk4; d=$WORK/rtsc/zr6ga2ni-q$n-a; mkdir -p $d/run/tmp $d/logs && cp -r $s/pp $d/ && cp $s/package.json $s/CHAIN_MODE.txt $d/ && cp $s/run/*.in $d/run/ && cp -r $(ls -d $s/run/tmp/* | grep -v '/_ph0$') $d/run/tmp/ || echo "COPY FAILED for $n"
```

```bash
sed -i "s/recover  = .true./recover  = .false.\n    start_q  = $n\n    last_q   = $n\n    alpha_mix(1) = 0.3\n    nmix_ph  = 8/" $WORK/rtsc/zr6ga2ni-q$n-a/run/ph.in
```

A `sed` that matches nothing changes nothing and says nothing, so the edit is checked:

```bash
grep -n -E 'recover|start_q|last_q|alpha_mix|nmix_ph' $WORK/rtsc/zr6ga2ni-q$n-a/run/ph.in
```

It must print five lines: `recover  = .false.`, `start_q` and `last_q` both equal to `n`,
`alpha_mix(1) = 0.3` and `nmix_ph  = 8`.

- **The job** is the chain's `ph` step alone. It is submitted with `START_AT=ph`, and the q2r, matdyn and
  report jobs that the chain queues behind it are then cancelled, because they would act on one q-point.
  (Of test A, the section above records only that those steps were not in the queue.)
- **A resume.** A job stopped by its time limit is resumed by copying `run/ph.out` aside first (the chain's
  `ph` step writes `> ph.out`, which would overwrite the record of the pieces already done), then setting
  `recover = .true.` in that folder's `ph.in`, then submitting again.
- **The join.** It has a folder of its own, `zr6ga2ni-joined`, made by the command below and not by the one
  above, which would write into a q-point's folder:

```bash
s=$WORK/rtsc/zr6ga2ni-full-nk4; j=$WORK/rtsc/zr6ga2ni-joined; mkdir -p $j/run/tmp $j/run/elph_dir $j/logs && cp -r $s/pp $j/ && cp $s/package.json $s/CHAIN_MODE.txt $j/ && cp $s/run/*.in $s/run/scf.out $s/run/scf_fit.out $j/run/ && cp -r $(ls -d $s/run/tmp/* | grep -v '/_ph0$') $j/run/tmp/ || echo "COPY FAILED for the join"
```

Into its `run/` goes `zr6ga2ni.dyn0` from `zr6ga2ni-full-nk4`, and for each q-point `N` from 1 to 6 its
`zr6ga2ni.dynN`; into its `run/elph_dir/` that q-point's eleven files whose names end in `.N`
(`a2Fq2r.51.N` to `a2Fq2r.60.N`, and `elph.inp_lambda.N`). Each is taken from the folder that ran that
q-point, and that folder's `ph.out` is kept as `ph.qN.out`. After a resume that file holds the last run
only, so the copies set aside before each resume (for q-point 2, `ph.out.test-a-3h`) go into the join too,
under names that begin `ph.qN.`. Then the chain with `START_AT=q2r`. The
commands for these copies are not written yet; the aluminium test's are in its driver, which is not in
the repository.

### Test of the recipe on aluminium (cloud container, 2026-12-11)

**What ran.** Aluminium, one atom, the repository's `Al_ONCV_PBE_sr.upf`, 20 Ry, coarse k mesh 16×16×16,
fit mesh 32×32×32, q grid 4×4×4 (8 q-points). `ph.in` was the benchmark's with the names and the q grid
changed. QE 7.6 (the container's conda-forge build), 4 MPI ranks, `-nk 4`, one thread per rank, the chain
script with `LOCAL=1`. Aluminium was chosen because it runs in seconds; it tests the bookkeeping only.

- **Reference:** the whole chain in one folder.
- **Base:** the same chain, killed with SIGKILL while inside q-point 2, as the stopped benchmark run is.
  q-point 1 was taken from it.
- **Split:** folders for q-points 2 to 8 by the recipe above. The test's driver started each `ph.x` itself
  (the same launcher, then `ph.x -nk 4 -in ph.in > ph.out`) and not through the chain, which under `LOCAL=1`
  goes on to the later steps.
- **Kills.** Three split runs were killed with SIGKILL and resumed with `recover = .true.`: q-point 2 inside
  its second piece; q-point 5 inside its second piece and, after the resume, again inside its third;
  q-point 6 inside its first piece, once three iterations had been printed. The final run of each listed the
  pieces finished before as "Done" (one for q-point 2, two for q-point 5, none for q-point 6, which had
  finished none), ended with JOB DONE, and printed no "No convergence". So did the four runs that were not
  killed (q-points 3, 4, 7 and 8).
- **Tolerances, fixed before the joined result was read:** λ and ωlog within 0.5% at each of the ten
  broadenings, frequencies within 0.1 cm⁻¹.

| Comparison with the reference | λ, worst | ωlog, worst | Frequencies, worst | Verdict |
| --- | --- | --- | --- | --- |
| Joined run (Γ from the base) | 0.054% | 0.013% | 0.0075 cm⁻¹ | inside |
| Joined run with Γ also from a split folder under A's mixing | 0.054% | 0.018% | 0.0075 cm⁻¹ | inside |
| Control: the first joined run with q-point 5's ten `a2Fq2r` files multiplied by 1.5 | 19% | 1.9% | 0.0075 cm⁻¹ | outside, as it should be |

- Headline λ at 0.020 Ry: 0.3812 in the reference, 0.3813 in both joined runs.
- **Second control:** with q-point 4's coupling files replaced by q-point 3's, `q2r.x` stops with "nc already
  filled: wrong q grid or wrong nr". A file from the wrong q-point cannot be joined unnoticed.
- **Changed after a result, and why.** The comparison at first counted every mode, and the second row then
  failed on 2.24 cm⁻¹. That difference is in aluminium's three zone-centre translations, which should be zero:
  +1.75 cm⁻¹ with the default mixing, −0.50 cm⁻¹ with A's. A split folder with the default mixing gives
  +1.748443, the reference's own value, so the split does not cause it; the mixing settings do. The comparison
  now leaves the zone-centre translations out and prints them. The chain's report does that for a cell of two
  or more atoms. For aluminium's one atom it does not (the joined run's report lists no translations and gives
  +1.748443 as the lowest frequency; see "Found, not fixed" below), so the comparison script has a rule of its
  own for that case: at Γ of a one-atom cell, all three modes are translations. The first version of the
  script and its failing output were not kept; the comparison files in the test folder are from the changed
  one.
- The fit mesh's `al.a2Fsave` has one SHA-256 in all fifteen folders of the test (the reference, the base,
  every q-point folder, both joined runs and both controls), and the joined run's report finds the coupling
  on the fit mesh (32×32×32 in both places it reads).
- The joined run's report shows `ph.out` as not present, because the phonon output is in one file per
  q-point (copied in as `ph.qN.out`).

**Limits.**
- [Certain] For aluminium the joined answer agrees with the unsplit one within the tolerances fixed
  beforehand (worst difference 0.054%), including after hard kills at the three moments tried. The table's
  second row is inside them only under the measure as changed above. Not tried: a kill during the coupling
  step at the end of a q-point, or during a file write.
- [Likely] The same holds for the benchmark, since the programs, the chain and the file layout are the same.
  Aluminium has one atom, and its pieces took 0.3 to 3.3 seconds in the reference run, after 12 to 17 seconds
  between one q-point's last iteration and the next one's first. The benchmark has nine atoms and pieces of
  about half an hour.
- This says nothing on whether q-points 3 to 6 converge.
- The test's scripts are in the container's scratch folder and are not in the repository.
- **Found, not fixed:** `is_translation` in `scripts/phonon_chain_report.py` returns false for a cell of one
  atom, so the report would count aluminium's three zone-centre modes as real modes. None of the fifteen
  `scf.in` files under `data/benchmarks/candidates/*/run/` has one atom (searched for `nat = 1`).

### Size of each q-point, read before submitting

`ph.x` writes one `patterns.N.xml` per q-point when it starts, with the number of pieces
(`NUMBER_IRR_REP`) and the number of symmetry operations that q-point keeps (`QPOINT_GROUP_RANK`). A folder
run for one q-point holds these files for every q-point. In the aluminium reference run, the number of
k-points of a q-point times its rank was between 8,704 and 11,168 for q-points 2 to 8 (within 14% of their
mean), so fewer symmetries meant more k-points, roughly in proportion. Γ, with all 48 operations, gave 6,960.

```bash
for f in $WORK/rtsc/zr6ga2ni-q2-a/run/tmp/_ph0/zr6ga2ni.phsave/patterns.*.xml; do echo "$(basename $f): $(grep -o -E '<(QPOINT_GROUP_RANK|NUMBER_IRR_REP)>[0-9]+' $f | tr '\n' ' ')"; done
```

A scaled estimate for q-point `n`, to be replaced by its own first converged piece: pieces × 34 minutes ×
(rank of q-point 2 ÷ rank of q-point `n`) [Speculative; 34 minutes is test A's mean over five pieces of
q-point 2 (2041 s, section above), and time per piece is assumed to follow the number of k-points and to
need as many iterations as those five did; nothing has timed a piece of q-points 3 to 6].

### `decider`'s advice (2026-12-11), and what was changed in it

**The options put to it.** A: wait until q-point 2 finishes, then decide. B: q-points 3 to 6 now, as four
jobs under A's settings, each with a 24-hour limit and resumed on time-out. C: read the sizes, submit one
q-point as a probe, and the rest once it has converged a few pieces. D: as B, once all 18 pieces of q-point 2
have converged. The brief said the main session would read the sizes and then take B, or C if a q-point looked
more than about three times the size of q-point 2. The brief held the aluminium figures of the first row of
the table above and both controls; the second row was run afterwards, on its advice.

**Its advice, at a stated confidence of 0.65.** Every point of its reply is here, reworded and reordered,
each with the label it gave. Notes in brackets that begin "Main session" are not its words.

1. **B, after the piece-count read, with two changes** (points 2 and 3). It named a hidden assumption in the
   brief: that q-point 2 predicts q-points 3 to 6, and that a wrong setting wastes "most of" the compute.
   Neither holds, it said:
   - Γ converged under the defaults and q-point 2 did not, so waiting for q-point 2 (A or D) says little
     about q-points 3 to 6 [Likely].
   - `ph.x` keeps each converged piece (its basis: the brief's kill-and-resume runs), so a stall costs one
     piece [Likely].
   - In the benchmark's space group, P-62m, the q-points at (½,0,z) keep 2 to 4 of 12 symmetries, against 6 at
     q-point 2
     [Likely], so one may be three times its size [Speculative].
2. **Set each job's time limit from its q-point's size**, up to the 96 hours of `normal` (which allows 1024
   CPUs per user [Certain]), so that no job depends on a resume that Hazel has not yet shown.
3. **Add a fifth job: Γ again, in a split folder under A's settings** (3 to 8 hours [Speculative]).
   - The aluminium test alone is not enough for rule 1. It shows the mechanics [Likely; `decider` could not
     check it, as the test is not in the repository].
   - Its bad-join control needed a reference, the benchmark has none, and that control's 19% shift is as
     wide as rule 1's band.
   - The fifth job gives a reference: its Γ files against the unsplit Γ, under the tolerances already fixed.
4. **Also for rule 1:**
   - one SHA-256 for `tmp/zr6ga2ni.a2Fsave` across all folders, and a copy of that file in the joined one,
     without which the report's verdict is "coupling unverified" and λ does not count for rule 1 [Certain]
     (`coupling_fit_mesh`, in "Reading `report.json`" above);
   - a six-row table of the q-point runs in place of the report's `ph.out` field;
   - the deviation below recorded before any λ is read;
   - the owner to be asked whether the joined run is the run of record. The pool section names the pooled
     chain, in the owner's words "pooled one is official I think". [Main session: the owner was asked in
     chat on 2026-12-11 and had not answered when this was written.]
5. **A pass is not weakened** if `tr2_ph` is the same in all six [Likely]: the mixing changes the route and
   not the answer, and was changed for convergence alone. Loosening `tr2_ph` would weaken it.
6. **Its strongest argument against:** A's settings rest on five pieces of one q-point (the section above
   gives q-point 2 about 65%, and less beyond), and five hand-made folders invite slips (it cited F24, F28 and F32). **For:** a stall is
   cheap, no hour limit was found on the association, and waiting buys little.
7. **Risks.** Biggest [Likely]: a joined λ that looks plausible and is wrong. Most likely failure
   [Speculative]: a stall at a low-symmetry q-point, noticed hours late. Opportunity cost: the owner's typing
   and watching, and fair-share priority [Speculative]. It noted that the brief did not say what a day's
   delay costs, with access running to 2027-05-07.
8. **What would change it:** q-point 2's resume not recognising pieces 1 to 5; a q-point estimated beyond 96
   hours; an hour limit at the QOS level; an error figure that dips and then climbs under A.
9. **Cheapest step first:** the piece-count read, with its search pattern checked on a local file first;
   and q-point 2's `ph.out` copied aside before its resume starts, because the chain's `ph` step writes
   `> ph.out` and overwrites the record of pieces 1 to 5 [Certain, if submitted through that script].
   [Main session: the pattern was checked on the aluminium files. The owner's `ls -l` on Hazel showed the
   copy, `ph.out.test-a-3h`, while the resume job was still waiting in the queue.]

**Changed here, by the main session:** the measure for point 3 is fixed now and leaves out the three
zone-centre translations, after the aluminium result above. The benchmark is joined twice, once with Γ from
`zr6ga2ni-full-nk4` (in `zr6ga2ni-joined`) and once with Γ from the split folder (in `zr6ga2ni-joined-g`,
made by the join's command with `j=$WORK/rtsc/zr6ga2ni-joined-g` in place of its `j=`, so that neither join
writes into the other). The join passes if λ and ωlog of the two agree
within 0.5% at every broadening and Γ's other 24 frequencies agree within 0.1 cm⁻¹. The three translations
are printed and no limit is set on them: they show how nearly the sum rule is met under each mixing, not
whether the join is right. Nothing else in the advice was changed.

**What stands behind that measure, and what does not.**
- No test stands behind the 0.1 cm⁻¹ at Γ: aluminium has no modes there but the three translations. The
  nearest evidence is that aluminium's modes at q-points 2 to 8 agreed within 0.0075 cm⁻¹ between the
  default mixing (unsplit) and A's (split).
- Whether the benchmark's 24 other modes at Γ move by more than 0.1 cm⁻¹ between the two mixings is not
  known [Speculative that they do not].
- **If the check fails,** it has failed as written. The limits are not changed after the result. The
  differences are reported, and no joined λ is compared with rule 1 until the owner has decided what follows.

### Deviation from the plan rule 1 was written for (recorded before any λ)

- The six q-points will not come from one `ph.x` job. Γ ran under the default mixing in
  `zr6ga2ni-full-nk4`; q-points 2 to 6 run in separate folders with `alpha_mix(1) = 0.3` and `nmix_ph = 8`.
- `tr2_ph = 1.0d-14`, the meshes, the pseudopotentials and the ground state are the same in all six.
- The dynamical matrices and coupling files are joined by copying, as tested above.
- Rule 1 itself is unchanged.

**Open, for the owner** (both put to the owner in chat on 2026-12-11, neither answered when this was
written): whether to run this; and, if so, whether the joined run is the benchmark's run of record.

## q-point 2 finished; q-points 1, 3, 4, 5 and 6 submitted side by side, 2026-12-12

**What happened.** q-point 2's resume under test A's settings (job 2636458) ended `COMPLETED` after
09:42:09 of wall time, at 2026-12-11T11:50:50 by Hazel's clock (`sacct`). After the checks below, the owner
submitted the plan of the section above on 2026-12-12 (in chat: "submitted, here's the squeue output"),
read here as the owner's answer to the first of its two open questions, whether to run it; the owner gave no
other answer to it. `$WORK` is defined in "Pool test and two benchmark runs,
2026-12-10". No benchmark λ has been computed or read.

### q-point 2: the check, and what it showed

Run on Hazel. Its patterns were first checked on a local `ph.x` 7.6 run of aluminium that was killed and
resumed: in a resumed run, each piece kept from before is listed as `Done`, and only the pieces computed in
that run print "Convergence has been achieved".

```bash
q=$WORK/rtsc/zr6ga2ni-q2-a; awk '/Representation +[0-9]+ +[0-9]+ modes? +- +(Done|To be done)/{print} /iter #/{it=$3; t=$(NF-3)} /ddv_scf/{d=$NF; if(m==""||d+0<m+0)m=d} /Convergence has been achieved/{p++; printf "piece %d: %d iterations, done at %s s, lowest error %s, last %s\n", p, it, t, m, d; m=""} /No convergence/{print "NO CONVERGENCE"} /JOB DONE/{print}' $q/run/ph.out; ls -l $q/run/zr6ga2ni.dyn2; ls $q/run/elph_dir | grep -c '\.2$'; tail -n 5 $q/logs/*ph.2636458.err
```

**Result [Certain, read from its output].**
- Representations 1 to 5, one mode each, are listed as `Done`, and 6 to 18 as `To be done`. The resume
  kept test A's five pieces.
- Representations 6 to 9 hold one mode each and 10 to 18 two modes each.
- All 13 pieces computed in the resume converged, in 9 to 15 iterations each, and in each the last error
  was its lowest. No "No convergence". The output ends `JOB DONE.`
- `zr6ga2ni.dyn2` (60,960 bytes) and 11 files ending in `.2` in `elph_dir`.
- The last five lines of the job's `.err` are each the Fortran runtime's note "The following
  floating-point exceptions are signalling: IEEE_UNDERFLOW_FLAG IEEE_DENORMAL" [Likely harmless: the
  runtime prints it at exit when those flags are set].

**Times** (`ph.x`'s "total cpu time" column, which runs with elapsed time since `ph.x` started):

| Pieces | Modes each | Time per piece |
| --- | --- | --- |
| 1 to 5, test A (job 2589414, node c205n14) | 1 | 1880 to 2179 s, mean 2041 s ("Mixing test" above) |
| 6, the resume's first | 1 | 1770.7 s from the resume's start, start-up included |
| 7 to 9 | 1 | 1203.0, 1179.9, 1207.3 s (mean 1196.7 s) |
| 10 to 18 | 2 | 3099.2 to 3678.8 s (mean 3259.0 s) |

q-point 2 in all: 10675.7 s (test A, to the end of its fifth piece) plus 34691.8 s (the resume, to the last
iteration of its last piece), 45367.5 s or 12.6 hours, two start-ups included. The resume's wall time was
09:42:09 (34,929 s), so all that followed that iteration, the electron-phonon step at q-point 2 included,
took about 237 s at most (`sacct` gives whole seconds).

**Reading.**
- [Certain] Under test A's settings all 18 pieces of q-point 2 converged. This answers the open question of
  the mixing test for q-point 2 only.
- The mixing test's estimate of about 7.4 hours for the resume [Likely] assumed that each piece takes as long
  as test A's five, which held one mode each. The resume took 9.6 hours of `ph.x` time; its two-mode pieces
  took 2.7 times as long as its one-mode pieces.
- One-mode pieces took 1.7 times as long in test A as in the resume (2041 against 1196.7 s). The resume's
  node was not read; a difference in processors is a guess [Speculative].

### `decider`'s four conditions (point 8 of its advice), each read before submitting

1. **q-point 2's resume not recognising pieces 1 to 5:** it recognised them (above).
2. **A q-point estimated beyond 96 hours:** none; the highest estimate below is 45.9 hours.
3. **An hour limit at the QOS level:** none found. `sacctmgr show qos -P`, filtered to its header and the
   `normal` row, printed `GrpTRESMins`, `GrpTRESRunMins`, `MaxTRESMins`, `MaxTRESRunMinsPA` and
   `MaxTRESRunMinsPU` empty, `MaxWall` 4-00:00:00, `MaxTRES` cpu=256,node=8, `MaxTRESPerNode`
   mem=188000M, `MaxTRESPU` cpu=1024, `MaxJobsPU` empty, `MaxSubmitPU` 1000, `GrpTRES`
   gres/cpu:sapphirerapids=0, and `Flags` DenyOnLimit,OverPartQOS. F33 had recorded the hour limits at the
   QOS level as unchecked. The association's limits were read on 2026-12-10, also empty; the partition's own
   limits were not read, but `sbatch --test-only` accepted 96 hours on `compute` on 2026-12-09 ("First Hazel
   day").
4. **An error figure that dips and then climbs under A:** no piece of the resume ended on a climb: in each
   of the 13 the last error was its lowest. The command above prints only each piece's lowest and last
   error, so a dip and a climb partway through a piece would not show in it. Test A's five pieces were not
   read this way.

### Sizes, estimates and time limits

Read on Hazel with the command in "Size of each q-point, read before submitting" [Certain]. Every q-point has
27 modes (nine atoms).

| q-point | Symmetries kept (`QPOINT_GROUP_RANK`) | Pieces (`NUMBER_IRR_REP`) | Estimate [Speculative] | Time limit |
| --- | --- | --- | --- | --- |
| 1 (Γ, split folder) | 12 | 18 | 4.5 to 7.7 h | 16 h |
| 2 | 6 | 18 | done, 12.6 h | |
| 3 | 12 | 18 | 4.5 to 7.7 h | 16 h |
| 4 | 4 | 27 | 13.5 to 23.0 h | 48 h |
| 5 | 2 | 27 | 26.9 to 45.9 h | 96 h |
| 6 | 4 | 27 | 13.5 to 23.0 h | 48 h |

- **The estimate replaces the rule of pieces × 34 minutes** in "Size of each q-point", because q-points 4 to
  6 have one mode per piece and q-point 2 had 1.5 on average. It is 27 modes × 1196.7 to 2041 s per mode
  (one-mode pieces of the resume and of test A; the two-mode pieces, at 1629.5 s per mode, lie between) ×
  (6 ÷ the q-point's rank). It counts the pieces only: start-up (470.5 s to the first iteration in test A)
  and what follows the last piece (about 237 s at most at q-point 2, above) are not included.
- It assumes that the time per mode goes as 1 ÷ the q-point's rank, and that pieces need as many iterations
  as at q-point 2. Neither has been tested on q-points 1 and 3 to 6. The first has two parts:
  - that the number of k-points goes as 1 ÷ rank. This is a count and not a timing: in the aluminium
    reference run, k-points × rank lay within 14% of its mean for q-points 2 to 8 ("Size of each q-point").
    Γ lay outside that band (6,960 against 8,704 to 11,168), so the count does not cover q-point 1;
  - that time goes as the number of k-points, which nothing has timed.
- For Γ there is one measured point, and it is a lower bound: under the default mixing and without pools,
  the last iteration of job 2524443 before it began q-point 2 was at 15057.6 s (4.2 hours). The
  electron-phonon step that `ph.x` runs at Γ after that iteration ("Pool test and two benchmark runs") is
  not in it. Read on Hazel on 2026-12-10 with the command below, which printed `starts at 15057.6 s:` before
  the second "Calculation of q" line:

  ```bash
  awk '/q-points\):/{print} /iter #/{t=$(NF-3)} /Calculation of q/{print "starts at", t, "s:", $0}' $WORK/rtsc/zr6ga2ni-full/run/ph.out
  ```

  A lower bound cannot show that the range is high. A figure that step does not touch can: in the same
  run 17 of Γ's 18 pieces had converged by 14460.5 s, about 851 s each ("Pool test and two benchmark
  runs"), which makes about 4.3 hours for 18 pieces without pools, and pools made `ph` iterations about 1.45
  times faster in the pool test. The estimate counts pieces only as well, so its range may be high for
  q-point 1 [Speculative: Γ ran under the default mixing there and runs under A's in the split folder].
  Nothing carries this over to q-point 3.
- Each limit is about twice the top of its range, a factor the main session chose, and within the 96 hours
  of `normal`. `decider`'s point 2 asked that each limit be set from its q-point's size, up to those 96
  hours.

### The commands as run

On the Hazel login node, from `$WORK/RT-SuperConductor`, on 2026-12-12. Each was first run in the cloud
container on a copy of the aluminium test laid out as on Hazel (`al` in place of `zr6ga2ni`), including a
folder that already existed, which step 2 left alone. The first draft of the dry-run filter in step 4 matched
`error`, which every `sbatch` line holds in `--error=`; that local run showed it, and the word was dropped
before the command was given.

**1. Limits:** `sacctmgr show qos -P | grep -E '^(Name|normal)\|'` (result under condition 3 above).

**2. The five folders,** made by the recipe of the section above, in one loop that leaves an existing folder
alone:

```bash
s=$WORK/rtsc/zr6ga2ni-full-nk4; for n in 1 3 4 5 6; do d=$WORK/rtsc/zr6ga2ni-q$n-a; if [ -e $d ]; then echo "q$n: $d already exists, left alone"; continue; fi; mkdir -p $d/run/tmp $d/logs && cp -r $s/pp $d/ && cp $s/package.json $s/CHAIN_MODE.txt $d/ && cp $s/run/*.in $d/run/ && cp -r $(ls -d $s/run/tmp/* | grep -v '/_ph0$') $d/run/tmp/ && sed -i "s/recover  = .true./recover  = .false.\n    start_q  = $n\n    last_q   = $n\n    alpha_mix(1) = 0.3\n    nmix_ph  = 8/" $d/run/ph.in && echo "q$n: made" || echo "q$n: FAILED"; done
```

It printed `q1: made`, `q3: made`, `q4: made`, `q5: made` and `q6: made`.

**3. The edits and the coupling file:**

```bash
for n in 1 3 4 5 6; do d=$WORK/rtsc/zr6ga2ni-q$n-a; echo "== q$n: $(grep -c -E "^ +(recover  = \.false\.|start_q  = $n|last_q   = $n|alpha_mix\(1\) = 0\.3|nmix_ph  = 8)\$" $d/run/ph.in) of 5"; diff $WORK/rtsc/zr6ga2ni-q2-a/run/ph.in $d/run/ph.in; done; sha256sum $WORK/rtsc/zr6ga2ni-full-nk4/run/tmp/zr6ga2ni.a2Fsave $WORK/rtsc/zr6ga2ni-q?-a/run/tmp/zr6ga2ni.a2Fsave
```

It printed `5 of 5` for each folder; each `diff` against q-point 2's `ph.in` showed only lines 16 to 18
(`recover`, `start_q`, `last_q`); and all seven files (`zr6ga2ni-full-nk4` and `zr6ga2ni-q1-a` to
`zr6ga2ni-q6-a`) had the SHA-256
`43854bfed6aeadc4a94a44019b12f9d13d7e77ca96d2287a8256a027cc07489e`, the single hash `decider`'s point 4 asked
for.

**4. Dry run:**

```bash
cd $WORK/RT-SuperConductor && for nt in 1=16:00:00 3=16:00:00 4=48:00:00 5=96:00:00 6=48:00:00; do n=${nt%%=*}; t=${nt#*=}; echo "== q$n, limit $t"; CHAIN_MODE=full START_AT=ph NK=4 PH_TIME=$t LAUNCHER="mpirun -np 16" DRY_RUN=1 scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni $WORK/rtsc/zr6ga2ni-q$n-a compute normal 16 2>&1 | grep -E -i 'resuming|refus|fail|missing|incomplete|traceback|job-name=rtsc-zr6ga2ni-ph '; echo "rc=${PIPESTATUS[0]}"; done
```

For each folder it printed "resuming at ph; inputs in … are left as they are", one `sbatch` line for `ph`
with that folder's `--time` and `--chdir` and `--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"`, and
`rc=0`.

**5. Submit, then cancel the jobs queued behind each `ph`:**

```bash
cd $WORK/RT-SuperConductor && for nt in 1=16:00:00 3=16:00:00 4=48:00:00 5=96:00:00 6=48:00:00; do n=${nt%%=*}; t=${nt#*=}; CHAIN_MODE=full START_AT=ph NK=4 PH_TIME=$t LAUNCHER="mpirun -np 16" scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni $WORK/rtsc/zr6ga2ni-q$n-a compute normal 16 > $WORK/rtsc/zr6ga2ni-q$n-a.ids; echo "q$n rc=$?"; done
```

```bash
for n in 1 3 4 5 6; do f=$WORK/rtsc/zr6ga2ni-q$n-a.ids; echo "== q$n"; cat $f; scancel $(awk '$1=="q2r"||$1=="matdyn"||$1=="report"{print $2}' $f); done; squeue -u $USER -o "%.10i %.24j %.8T %.10M %.10l %R"
```

It printed `q1 rc=0` to `q6 rc=0`, and these job numbers:

| q-point | Folder under `$WORK/rtsc/` | `ph` job | Limit | `q2r`, `matdyn`, `report` (given to `scancel`) |
| --- | --- | --- | --- | --- |
| 1 | `zr6ga2ni-q1-a` | 2702043 | 16:00:00 | 2702044 to 2702046 |
| 3 | `zr6ga2ni-q3-a` | 2702047 | 16:00:00 | 2702048 to 2702050 |
| 4 | `zr6ga2ni-q4-a` | 2702051 | 2-00:00:00 | 2702052 to 2702054 |
| 5 | `zr6ga2ni-q5-a` | 2702055 | 4-00:00:00 | 2702056 to 2702058 |
| 6 | `zr6ga2ni-q6-a` | 2702059 | 2-00:00:00 | 2702060 to 2702062 |

`squeue` then listed only the five `ph` jobs, all `PENDING` (reason `None` or `Priority`), with the limits
above.

### Found, not fixed

At `START_AT=ph` the chain refuses `tmp/<prefix>.a2Fsave` only when it can read the file's mesh and that
mesh differs from `scf_fit.in`'s. In the aluminium copy, an `a2Fsave` replaced by a file holding the word
"garbage" passed the dry run with `rc=0`. Here the seven identical hashes of step 3 are the check. Not fixed,
and no test.

### Next, and still open

- When each job ends: the check of q-point 2 above, with that folder and job number, and for q-point 1 the
  comparison with Γ from `zr6ga2ni-full-nk4` under the tolerances of "Changed here, by the main session".
  A job stopped at its limit is resumed as the recipe says, after copying its `ph.out` aside.
- The commands that copy each q-point's files into the two join folders are not written yet.
- **Open, for the owner:** whether the joined run is the benchmark's run of record (asked in chat on
  2026-12-11 and 2026-12-12; point 4 of `decider`'s advice above quotes the owner's words "pooled one is
  official I think").

## Join and comparison tools; the chain refuses an unreadable coupling file, 2026-12-12

**What this is.** The section above left the join's copy commands unwritten and a gap in the chain unfixed.
On 2026-12-12 the owner chose, from four options the main session put to them, "Join commands + guard
(Recommended)". The option read: "Write and test, on aluminium, the commands that join the six q-points into
one result when the Hazel jobs finish in about 2 days (the next step on the benchmark's path, still
unwritten). Also make the chain refuse an unreadable coupling file, which I found today, with a test."
Everything here ran in the cloud container. Nothing ran on Hazel, no output of the five jobs had been seen,
and no benchmark λ has been computed or read. `$WORK` is defined in "Pool test and two benchmark runs,
2026-12-10".

### What was added

| File | What it does |
| --- | --- |
| `scripts/join_phonon_q_points.py` | Checks the folders of a split run and, if every check passes, makes the joined folder. It stands in for the hand-typed join command of "The folder recipe". |
| `scripts/compare_phonon_runs.py` | Compares two runs under the limits fixed in "Changed here, by the main session". It prints differences only. |
| `scripts/hpc/submit_phonon_chain.sh` | Refuses a resume whose `a2Fsave` or fit mesh it cannot read, and refuses `pw.x` or `ph.x` in a joined folder. |
| `scripts/phonon_chain_report.py` | `is_translation` now treats the three zone-centre modes of a one-atom cell as translations. |

**The join tool** takes the join folder, the base folder and one folder per q-point, in the order of
`<prefix>.dyn0`. It refuses, and creates nothing, unless:

- every folder has the base's `scf.in`, `scf_fit.in`, `q2r.in`, `matdyn.in`, `<prefix>.dyn0`,
  pseudopotentials, `tmp/<prefix>.a2Fsave` and `tmp/<prefix>.save/data-file-schema.xml`, by SHA-256;
- every `ph.in` equals the base's except in `recover`, `start_q`, `last_q`, `alpha_mix(1)` and `nmix_ph`,
  so `tr2_ph` is the same in all (point 5 of `decider`'s advice);
- one version of `ph.x` wrote every `ph.out`;
- each q-point's folder holds that q-point's `.dyn` file and coupling files, each naming the q-vector that
  `<prefix>.dyn0` lists for it, and a `ph.out` in which the pieces kept from an earlier run ("Done") and those
  that converged in this one add up to all of its pieces, with no "No convergence", followed by the next
  q-point or by JOB DONE;
- the join folder does not exist yet, does not lie inside the base's or a q-point's folder, and is not under
  `$HOME` (links are followed in each).

With `--check` it stops there. Without it, it copies into a folder with a temporary name and compares each
copy with its source by SHA-256, except the files of `tmp/`. Those it compares by size, which catches a copy
cut short and not one changed in place; of them, `<prefix>.a2Fsave` and `data-file-schema.xml` are compared by
SHA-256 as well. On aluminium, `q2r`, `matdyn` and `report` gave the same `lambda` and `report.json` from a
join whose `tmp/` held the `a2Fsave` alone [Certain], so there their results do not depend on the other files
of `tmp/`. Whether a step opens one of those files was not looked at.
It then writes `JOIN.json` (which folder each q-point came from, and the SHA-256 of each file) and renames the
folder at the end. It prints one row per q-point and the SHA-256 of the `a2Fsave`: the six-row table and the
single hash of point 4 of `decider`'s advice. It prints no frequency and no λ.

In that table, a count of MPI processes or of pools that `ph.out` does not state is shown as "not stated",
never as 1. `ph.x` prints the pool line only above one pool, and the line "Number of MPI processes" only in
a build with OpenMP (`Modules/environment.f90` at tag `qe-7.6`, read on gitlab.com on 2026-12-12; the same
at `qe-7.5` and `qe-7.4.1`).

**The comparison tool** exits 0 inside the limits, 1 outside them, and 2 when the two runs cannot be put side
by side (a file missing or unreadable, a run folder without exactly one `<prefix>.dyn0`, other q-points or
broadenings, another number of q-points or of modes, the same folder or file twice, or a zone-centre file in
which it does not find exactly three translations), or when its command line cannot be read. A fault of the
tool itself that it can catch ends with 3. A verdict is the last line, which begins `RESULT:`, together with
the status. A run that prints no such line gives no verdict, whatever its status; that was seen with the
output closed, with a closed pipe and with `--help`. It prints the zone-centre translations and no
other frequency, and no λ or ωlog, so a join can be judged before anyone has read its λ. The limits are
constants in the script and it has no option that changes them.

**The chain.** "Found, not fixed" in the section above is fixed: a resume at `scf`, `ph`, `q2r`, `matdyn` or
`report` is refused (exit 7) when `tmp/<prefix>.a2Fsave` is missing or its mesh cannot be read, or when the
mesh in `scf_fit.in` cannot be read. `ALLOW_UNVERIFIED=1` lets `q2r`, `matdyn` and `report` run all the same,
and the report then says "coupling unverified". It has no effect at `scf` or `ph`, and it never excuses a mesh
that was read and is wrong. In a folder that holds `JOIN.json`, `START_AT=scf` or `ph` is refused (exit 9):
`pw.x` or `ph.x` there would write over the joined files [Likely that `ph.x`, finding no scratch of its own,
would begin every q-point again; not tried]. `q2r`, `matdyn` and `report` run there. A fresh start into it is
refused as into any folder that holds a run (exit 8). This widens the rule recorded in "The `la2F` fix:
independent review and hardening, 2026-11-29", which read "On a resume at `ph` or later".

### Where this goes beyond what the owner chose, or reads the plan in one way

Each of these is the main session's choice. The owner has not been asked about any of them.

- **The one-atom fix** closes the fault recorded under "Test of the recipe on aluminium". It was an item of
  another option, "Backlog fixes", which the owner did not choose. It is here because the comparison tool
  takes its translations from the report's reader, and the aluminium check of the tool needs them at Γ. None
  of the fifteen packages has one atom (same search as in that section), so no report of a package changes.
- **The chain's check now also runs at `START_AT=scf`.** Before, it ran from `ph` on, and a mesh that was read
  and wrong passed at `scf`. `ALLOW_UNVERIFIED` and the `JOIN.json` rule are new switches that nobody asked
  for.
- **The join compares `data-file-schema.xml`,** which `decider` did not ask for. On aluminium, two separate
  ground-state runs gave the same `a2Fsave` hash and different `data-file-schema.xml` files, so the hash of
  the `a2Fsave` alone does not show that two folders hold one ground state. If a Hazel folder fails this
  check, the tool has refused as written, and what follows is the owner's to decide.
- **"Within 0.5%" is read as:** the difference divided by the smaller of the two values, at most 0.005. A
  difference equal to a limit counts as within it (the script allows one part in 10⁹ for rounding in the
  arithmetic).
- **The 0.1 cm⁻¹ is applied at every q-point,** where the measure names Γ. In the two joins of the benchmark,
  q-points 2 to 6 come from the same files, so this adds nothing there; the output says so for each ("the two
  files are identical").
- **No verdict without three translations.** When the comparison does not find exactly three translations in
  a zone-centre file, it stops with exit 2 and judges nothing. The measure does not say what to do in that
  case.
- **Where the join folder may be.** The tool refuses one inside a folder it joins from (see "Found by review"
  below) and one under `$HOME`, as the chain refuses a run directory there.

### The evidence, on aluminium

The folders are those of "Test of the recipe on aluminium", and a copy of them laid out as on Hazel
(`al-full-nk4`, `al-q1-a` to `al-q8-a`).

| Check | Result |
| --- | --- |
| Comparison tool, reference against the first joined run | λ 0.054%, ωlog 0.013%, frequencies 0.0075 cm⁻¹; exit 0. The first row of that section's table. |
| Reference against the second joined run | λ 0.054%, ωlog 0.018%; exit 0. Its second row. |
| Reference against the control with `a2Fq2r` files times 1.5 | λ 19%, ωlog 1.9%; exit 1. Its third row. |
| Join tool, both joins, then the chain with `LOCAL=1 START_AT=q2r` | Both made. Each `lambda` file is byte-for-byte the one of the hand-made join of 2026-12-11. |
| The two tool-made joins against each other | λ 0.027%, ωlog 0.0058%; q-points 2 to 8 named as identical files; exit 0. |
| `--dyn` on the two Γ files | "no modes besides the three translations"; translations +1.7484 and −0.4960 cm⁻¹, which that section gives as +1.75 and −0.50. |
| Join tool on eight wrong inputs | Refused each, and created nothing: folders in the wrong order; the base given for the q-point it was killed in; too few folders; a killed run's output as `ph.out`; a base against another run's ground state; a join folder that exists; q-point 4's coupling files replaced by q-point 3's; one `a2Fq2r` file from another q-point. |
| Both tools under Python 3.8.20 | Same results. The join made there has the same files as the one made under 3.13. |
| A join folder inside the base, inside the base's `tmp/`, and inside q-point 3's folder | Each refused, with and without `--check`, and nothing created. Before the fix of "Found by review" below, the first was made and the second copied itself into itself. |
| `q2r`, `matdyn` and `report` on a join whose `tmp/` holds only the `a2Fsave` | `lambda` and `report.json` are byte-for-byte those of the whole join. |

The seventh wrong input is the second control of that section. There only `q2r.x` caught it; the join tool
now refuses it before anything is copied. The Python 3.8 row was run again after the fixes of "Found by
review" below, with the same result.

**Tests.** `tests/test_join_phonon_q_points.py` (117 tests) and `tests/test_compare_phonon_runs.py` (46) use
small made-up folders. Two real `ph.x` 7.6 outputs of the aluminium test are fixtures
(`tests/fixtures/phonon/al.split-q5.ph.out` and `al.base-killed-in-q2.ph.out`): the join tool's reader is
tested on both, and one test checks the made-up `ph.out` lines against the first. One test takes the
benchmark's own inputs through a chain dry run, the recipe, the join and a chain dry run at `q2r`, with
made-up `ph.x` results. `tests/test_phonon_candidate.py` has the chain's new cases and three for the one-atom
cell.

- On the chain script as it was, 51 of the 78 selected chain tests fail (every unreadable-file case, and a
  wrong mesh at `scf`); the other 27 are controls that pass on both. The selection is
  `python -m pytest tests/test_phonon_candidate.py -k "resume or allow_unverified or fresh_start or fit_mesh_of_every"`,
  run on a copy of the tree with the chain script of `db04984`; all 78 pass on the new script. One of the
  three one-atom tests fails on the old `is_translation`; the other two are controls. With the `JOIN.json`
  rule switched off, its test fails.
- Of the 117 join tests, 14 were written after the reviews below. Thirteen fail on the tool as it was before
  the fix they test; the other one is a control (a join folder beside the source folders, with a name that
  begins like one of theirs). One earlier test, which had asserted the 1 that "Found by review" describes,
  was replaced.
- **Mutation check.** 77 one-line changes were made to the two tools, one at a time, on a copy of the tree.
  73 made a test fail. Of the other four:
  - two showed a missing test (two `There are N irreducible representations` lines in one q-point; a `$HOME`
    whose path is only the first letters of the join's), and both tests were added;
  - one was not applied, because the text it was to replace was not in the script as the check had it;
  - one broke the tool, so that pytest stopped with an error before any test ran, which shows nothing about
    the tests. Another change in the same function (the reader of `ph.in`) took its place.

  After that, each of the four made a test fail. The 73 were not run again after those additions. Seven more
  changes, to the checks added after the first review below, each made a test fail, and so did three to the
  "not stated" change made after the second, and three to the comparison tool's handling of a fault, added
  after the fourth. Four of the 77 no longer apply (counted from the list against
  the tools as pushed): two because the first fix rewrote their lines, and two because the "not stated"
  change did. A first run of the whole check was thrown away: Python had reused a compiled file, so one
  change was reported as caught by a test that cannot see it.

### Found by review, before anything was pushed

`reviewer` passes ran before the push on the tools, on this section, and then on each round of fixes. Every
finding of the first nine passes is below, with what was done about it. The main session's own tests
and its 77 changes had found none of the first four items.

- **A join folder inside a folder it joins from.** The tool made one inside the base's folder (exit 0). One
  inside the base's `tmp/` was copied into itself until the path was too long (exit 3; about 3 GB in the
  reviewer's own copy, which it deleted). `--check` had said "ready" to both. Both are now refused, and tests
  cover seven such paths.
- **The tool's own description,** and this section after it, said that every copy is compared with its
  source. The files of `tmp/` are compared by size, as above, and both now say so.
- **The message after a failed copy** named a partial folder that need not exist. It now says "nothing was
  copied" in that case.
- **A count the output did not state** was shown as 1 in the table. It is now "not stated".
- **This section** said that `--check` refuses on any line it does not find, which is not so for those two
  counts, and that each line the tool reads had been matched on Hazel, which is not so for the required
  `Program PHONON` line; gave `df` for the room left, which need not show the project's allowance (F18);
  left the check of each job out of "Next"; gave the four leftovers of the mutation check wrongly; gave "51
  of the 78" without its selection; still said 104 join tests and did not name the new refusal, after the
  tool had moved on; and did not list, among its readings of the plan, that the comparison gives no verdict
  without three translations.
- **The third pass,** on the fixes: this section said that two of the 77 changes no longer apply, where it is
  four; this list said "each finding" and lacked two of the second pass's; the comparison tool's own
  description lacked the case of the three translations, which its code has; this section and the join
  tool's description said that the later steps read nothing else in `tmp/`, of a run that shows only that
  their results are the same without it; and F37's guard line counted the control among the tests seen to
  fail.
- **The fourth pass,** on those fixes: the comparison tool's description, and this section's list after it,
  still lacked one of the cases in which the tool gives no verdict, a run folder that does not hold exactly
  one `<prefix>.dyn0`. Both lists were then checked against all thirteen such cases in the code.
- **Found by the main session in that check:** a file that is there and cannot be opened ended the
  comparison tool with a Python traceback and exit status 1, the status of "outside the limits", where its
  description said 2. It now ends with 2, and any other fault that the tool can catch with 3. The read error
  in its test is made up, because the tests may run as a user who can open every file.
- **The fifth pass,** on that change: the words written with it, that a status of 1 always means outside the
  limits, were not true. With its output pipe closed, or with a report module that cannot be imported, the
  tool still ended with 1 and no `RESULT:` line. The text now ties a verdict to that line together with the
  status, and the tool was left as it was. The join tool still ends with a traceback and status 1 on a file
  that its checks read and cannot open; that is now under "Limits". The draft commit message still said two
  passes. Two smaller points were left as they are. A write error on output written before the `RESULT:`
  line is caught by the same handler as the read errors (read in the code, and tried in the ninth pass,
  below); a run that prints no `RESULT:` line is no verdict, by the rule above. And the two new tests fail
  on the tool as it was only because it had no `run`; that each sees its own fix is shown by the mutation
  check (changes 88 and 89 of its list).
- **The sixth pass,** on that rewording: the new limit on the join tool said that it reads every file before
  it makes anything, which holds only for the files its checks read; "the status can be 1 with no such line"
  left out that it can be 0, with the output closed; the join tool's description still said that the message
  after a failed copy names the partial folder; and this list lacked the fifth pass's two smaller points.
  All four are corrected above. It also asked which attribution line the commit should end with; that line
  follows the session's own instruction and was left as it was.
- **The seventh pass,** on those corrections: "0 or 1" still left statuses out, since with its output closed
  the tool also ended with 2 and no `RESULT:` line. The text now gives the rule and no list of statuses: no
  such line, no verdict. The fifth-pass bullet above still said that the join tool ends with status 1 on
  any file it cannot open, and is narrowed to the files its checks read. The list of those files under
  "Limits" lacked the base's `ph.in`. It raised the attribution line again, which was left for the same
  reason, and it noted that a write error caught inside the tool would print "could not compare"; the
  bullet above was then changed to say that this handler was read in the code and not tried.
- **The eighth pass,** on those: nothing that had to be fixed before the push. One sentence of the
  fifth-pass bullet said of every write error what the code does only for output written before the
  `RESULT:` line, and is narrowed. It called two more points matters of taste. "Also ended with 2" in the
  bullet above holds for the input tried there (the same file given twice); two copies of one file gave 0
  with the output closed. The rule covers both, and the words were left as they are. And F37 named two of
  the seventh pass's five findings without saying that it was a summary; it now says "among smaller
  points".
- **The ninth pass,** on those: the eighth-pass bullet lacked those two points, under a sentence that said
  every finding (F35 again); they are added above. It also tried the write error that the fifth-pass
  bullet had as not tried. With the output sent to `/dev/full`, a write inside the comparison raised the
  error, the handler was reached and its own print failed, as did the one after it, and the run ended with
  status 1 and no `RESULT:` line. The main session ran the same and saw the same.

### Limits

- [Certain] On aluminium the tools give the figures of the hand-made join and refuse the eight wrong inputs
  above and the three misplaced join folders. Aluminium has one atom, pieces of one to three modes, and no
  modes at Γ besides the translations.
- **Not run on Hazel.** The Python there has not been read. The tools use the standard library only, and a
  test checks their grammar against Python 3.8.
- **The tool's patterns for `ph.out` were checked on the container's `ph.x` 7.6 outputs, not on Hazel's.**
  Each line it reads has been matched on Hazel by a looser pattern of an earlier command: `Calculation of q`
  ("Sizes, estimates and time limits" above), `Representation … Done` or `To be done`, `Convergence has been
  achieved` and `JOB DONE` (the check of q-point 2 above), and `There are N irreducible` (F32). The text of
  those lines was not recorded. If Hazel's differ in one of them, `--check` refuses and names the file and
  what it did not find. The line `Program PHONON v.… starts` is required as well; no command recorded in this
  document has matched it on Hazel. The lines for MPI processes and pools are not required: a count the tool
  does not find is "not stated" in the table.
- **Whether the comparison finds exactly three translations at Γ of the benchmark** is not known. If it does
  not, it stops with exit 2 and gives no verdict.
- **A file that is there and cannot be opened.** If it is one that the join tool's checks read (the four
  inputs, `<prefix>.dyn0`, the pseudopotentials, `tmp/<prefix>.a2Fsave`, `data-file-schema.xml`, the base's
  `ph.in`, and each q-point's `ph.in`, `ph.out`, `.dyn` file and coupling files), the tool ends with a
  Python traceback and status 1, the status of a refusal, before anything is made [Certain for `ph.out`,
  which `reviewer` made unreadable with a patched read; read in the code for the others]. Any other file is
  opened only while copying: the tool then ends with status 3 and leaves the partial folder, and `--check`
  does not see it [read in the code; the tests make a copy error up].
- **A kept piece.** The tool reads each folder's `ph.in` as it is now. It cannot tell what settings an
  earlier run in that folder used for a piece it lists as "Done".
- **A smooth stop.** If `ph.x` is told to stop after a q-point's last piece and before its coupling files
  are complete, and still prints JOB DONE, the tool would not see it. That needs `max_seconds` or a stop
  file. The tool refuses a `ph.in` that sets `max_seconds` when the base's does not; a stop file it cannot
  see. [Speculative that `q2r.x` would then stop on the short file; not tried.]
- **`matdyn`'s limit** in the chain is 50 minutes, and `q2r`'s is 20. Neither step has been timed for the
  benchmark. The cubic NaMgPb2 smoke chain's took 22 s and 11 s on Hazel ("First Hazel day").
- **The copy.** The join copies the base's `tmp/` without `_ph0`, as the plan's command does, once for each
  join. Its size on Hazel has not been read.
- The tests of the chain's rules run it with `DRY_RUN=1`. They do not start Slurm or `ph.x`.

### The commands for Hazel (none has been run there)

For the Hazel login prompt, in `bash`, after the `PATH` line of "First Hazel day" and
`export WORK=/share/$GROUP/$USER`. Each was run in the container on the aluminium copy, with `al` in place of
`zr6ga2ni`, eight q-points and the aluminium package, except the update of the clone in step 1,
`quota_display` in step 4 (a command of Hazel's own) and the submission in step 5.

**1. The clone.** The record's last reading of it is `582a491` ("Pool test and two benchmark runs"). First
read its state; this changes nothing:

```bash
cd $WORK/RT-SuperConductor && git status --short --branch | head -n 20; git log -1 --oneline; python3 --version
```

Its first line names the branch. If that is not `claude/practical-tesla-ctf6oq`, or if files under
`scripts/` are listed as changed, stop there. Otherwise update it. This moves the clone forward or does
nothing; the jobs that are queued or running call `ph.x` and no script of the clone (their `sbatch` lines
are in step 4 of the section above):

```bash
cd $WORK/RT-SuperConductor && git fetch origin claude/practical-tesla-ctf6oq && git merge --ff-only FETCH_HEAD; echo "rc=$?"; git log -1 --oneline; ls scripts/join_phonon_q_points.py scripts/compare_phonon_runs.py
```

**2. When a job has ended: its own check, and for q-point 1 also Γ against Γ.** The join tool does not stand
in for the check under "q-point 2: the check, and what it showed" above: it reads neither a job's `.err` file
nor the error figures of a piece. So that check is run for each of the five jobs as it ends. As written it
reads q-point 1's folder; for another job, change the 1 after `n=` to its q-point (3, 4, 5 or 6):

```bash
n=1; q=$WORK/rtsc/zr6ga2ni-q$n-a; awk '/Representation +[0-9]+ +[0-9]+ modes? +- +(Done|To be done)/{print} /iter #/{it=$3; t=$(NF-3)} /ddv_scf/{d=$NF; if(m==""||d+0<m+0)m=d} /Convergence has been achieved/{p++; printf "piece %d: %d iterations, done at %s s, lowest error %s, last %s\n", p, it, t, m, d; m=""} /No convergence/{print "NO CONVERGENCE"} /JOB DONE/{print}' $q/run/ph.out; ls -l $q/run/zr6ga2ni.dyn$n; ls $q/run/elph_dir | grep -c "\.$n\$"; tail -n 5 $q/logs/*ph.*.err
```

It should print every representation with `To be done` (none was kept from an earlier run unless the job was
resumed), one `piece` line for each, no `NO CONVERGENCE`, `JOB DONE.`, the `.dyn` file, the count 11, and the
last lines of the job's `.err` file. As in the check of q-point 2, it shows each piece's lowest and last
error only, so a dip and a climb partway through a piece would not show.

Then, for q-point 1 (job 2702043) only, Γ against Γ. This is the early check of the measure's frequency
part. It prints the worst difference among the modes that are not translations, the translations of both
files, and a verdict:

```bash
r=$WORK/rtsc; python3 $WORK/RT-SuperConductor/scripts/compare_phonon_runs.py --dyn $r/zr6ga2ni-full-nk4/run/zr6ga2ni.dyn1 $r/zr6ga2ni-q1-a/run/zr6ga2ni.dyn1; echo "rc=$?"
```

**3. When all five jobs have ended: check both joins.** These create nothing. Each should print six rows, the
hash `43854bfe…7489e` of step 3 of the section above, a line that begins `ready:`, and `rc=0`:

```bash
r=$WORK/rtsc; cd $WORK/RT-SuperConductor && python3 scripts/join_phonon_q_points.py --check $r/zr6ga2ni-joined $r/zr6ga2ni-full-nk4 $r/zr6ga2ni-full-nk4 $r/zr6ga2ni-q2-a $r/zr6ga2ni-q3-a $r/zr6ga2ni-q4-a $r/zr6ga2ni-q5-a $r/zr6ga2ni-q6-a; echo "rc=$?"
```

```bash
r=$WORK/rtsc; cd $WORK/RT-SuperConductor && python3 scripts/join_phonon_q_points.py --check $r/zr6ga2ni-joined-g $r/zr6ga2ni-full-nk4 $r/zr6ga2ni-q1-a $r/zr6ga2ni-q2-a $r/zr6ga2ni-q3-a $r/zr6ga2ni-q4-a $r/zr6ga2ni-q5-a $r/zr6ga2ni-q6-a; echo "rc=$?"
```

A job stopped at its limit is resumed first, as the recipe says. A refusal names the q-point and the file.

**4. Make both joins.** First the size and the number of files of what each join copies, and the project's
allowance:

```bash
du -sh --exclude=_ph0 $WORK/rtsc/zr6ga2ni-full-nk4/run/tmp; du -s --inodes --exclude=_ph0 $WORK/rtsc/zr6ga2ni-full-nk4/run/tmp; quota_display
```

The two joins together copy twice the first figure and twice the second. `quota_display` is the command that
Hazel's storage page gives for the allowance of `/share/$GROUP`, in size and in number of files
(https://hpc.ncsu.edu/Storage/Storage.php, read on 2026-12-12; it gives a project 20 TB and 1M files there,
where `docs/hazel-runbook.md` has 10 TB from an earlier reading). The page describes it as showing quotas
[Likely that it changes nothing]. It has not been run in this project, so the layout of what it prints is
not known here. `df` is left out: on a shared file system it need not show the project's allowance (F18).
If twice either figure does not fit in what `quota_display` shows as left for `/share/$GROUP`, stop there.

Then the two commands of step 3 without `--check`. Each should end with a line that begins `made`.

**5. The chain on both joins.** The dry run should print, for each, "resuming at q2r", three `sbatch` lines
(`q2r`, `matdyn`, `report`) and `rc=0`:

```bash
cd $WORK/RT-SuperConductor && for j in zr6ga2ni-joined zr6ga2ni-joined-g; do echo "== $j"; CHAIN_MODE=full START_AT=q2r DRY_RUN=1 scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni $WORK/rtsc/$j compute normal 16 2>&1 | grep -E -i 'resuming|refus|fail|missing|incomplete|traceback|job-name=rtsc-zr6ga2ni-(q2r|matdyn|report) '; echo "rc=${PIPESTATUS[0]}"; done
```

```bash
cd $WORK/RT-SuperConductor && for j in zr6ga2ni-joined zr6ga2ni-joined-g; do CHAIN_MODE=full START_AT=q2r scripts/hpc/submit_phonon_chain.sh data/benchmarks/candidates/zr6ga2ni $WORK/rtsc/$j compute normal 16 > $WORK/rtsc/$j.ids; echo "$j rc=$?"; cat $WORK/rtsc/$j.ids; done; squeue -u $USER -o "%.10i %.24j %.8T %.10M %.10l %R"
```

**6. The comparison, before either `lambda` file or `report.json` is opened.** Once the six jobs of step 5
have ended:

```bash
r=$WORK/rtsc; python3 $WORK/RT-SuperConductor/scripts/compare_phonon_runs.py $r/zr6ga2ni-joined/run $r/zr6ga2ni-joined-g/run; echo "rc=$?"
```

`rc=0` with a last line `RESULT: within the limits` is a pass of the measure, and `rc=1` with `RESULT: OUTSIDE
the limits` a failure of it, as written. `rc=2` is neither: the two could not be compared, and the message
says why. `rc=3`, or any status without a line that begins `RESULT:`, is neither as well: the tool itself
failed. Only after a pass is a joined λ read and set against rule 1.

### Next, and still open

- The Hazel steps above, in that order, as the jobs end. Step 2's check of each job is the one that the
  section above left under its own "Next"; a job stopped at its limit is resumed as the recipe says, after
  copying its `ph.out` aside.
- **Open, for the owner:** whether the joined run is the benchmark's run of record (as in the section
  above); and whether any of the choices under "Where this goes beyond what the owner chose" should be
  undone.

## Privacy guard: a candidate folder accepts input files only, 2026-12-12

**Why.** A review while the project textbook was written found that the privacy guard let through files that hold a
candidate's results. Under `data/benchmarks/candidates/` the path rule skipped its result-file check, so in a
candidate's folder `report.json`, `scf.out`, a packed run archive and `data-file-schema.xml` were not refused, and git
did not ignore them. A run writes its outputs into the folder it ran in, so these are the files a plain `git add -A`
after a run would have staged. `data/training/hazel-epw-records.json`, which `scripts/promote_dft_results.py` writes by
default and which holds λ and ω_log values, was in the same position. None of these had been committed: no path of
those kinds appears in the history of any of the 34 refs in the cloud clone (`git log --all --name-only`, searched for
result-file names inside candidate folders and for `data/training/hazel-*`), and none is in the tree at `ad14219`. That
covers this clone's refs only. The gap is the eighth slip of F38 in `AGENTS.md`; the owner asked for it to be closed
on 2026-12-12 ("go ahead with the privacy-guard fix").

**What changed.**

| Layer | Before | Now |
| --- | --- | --- |
| `.gitignore` | `data/raw/`, `results/*` | and most of what a candidate folder holds that is not an input; `data/training/hazel-*` |
| Path rule (hook, pytest, CI) | output file names anywhere; result-file names only outside the candidate folders | and, under `data/benchmarks/candidates/`, an allowlist: refused unless it is an input; `data/training/hazel-*` refused |
| Line rule, `AGENTS.md`, review | unchanged | unchanged |

- **The allowlist** (`candidate_folder_reason` in `scripts/check_hazel_privacy.py`, lower case): in a candidate
  folder `<name>.cif`, `package.json`, `chain.conf`, `smoke-edits.tsv` and `run/*.in`; in `pp/`
  only `*.upf`; in `data/benchmarks/candidates/` itself only `precheck.csv` and `pp-available.txt`. Anything else is
  refused whatever its name, including in a folder for a candidate that has no pre-check row yet. The list is what
  the 166 tracked files there use (none is refused) and what `scripts/prepare_phonon_candidate.py` writes.
- **`PRECHECK_FAILED.txt` is not on the list.** The first version of this change listed it as an input. The three
  copies in the tree (`namgpb2tet/`, `re3ir/` and `srauh3/` under `data/benchmarks/candidates/`) each carry pre-check
  numbers, so a new one is a pre-check row for a candidate, and `AGENTS.md` lists those computed after 2026-11-19 as not
  ruled on: ask the owner before adding one. `reviewer` found this: a `PRECHECK_FAILED.txt` for a new candidate was
  staged by `git add -A` and committed by the real hook. Now a new one is ignored by git and refused by the hook, and
  the three that were already public stay, matched on their exact, case-sensitive paths
  (`PUBLIC_PRECHECK_NOTES`, and three lines in `.gitignore`); deleting them would not undo the disclosure. The two
  `origin/main` ones were added on 2026-11-16 and 2026-11-20 (`da3df70`, `ae12206`). The third, from `8b358fa`
  (2026-12-04, 10:20 UTC), is on `origin/claude/practical-tesla-ctf6oq` and not on `origin/main`; this clone's
  reflog of that branch shows a push at 10:36 UTC that day (`322e554`, whose history holds `8b358fa`), before the
  owner's decision of 14:51 UTC. **Their text may not change:** a note that was public stays as it is, and a
  re-run written into one would be a new disclosure. Both the staged check (the hook) and the tracked-tree check
  (pytest, CI) read each note's index entry, with `git ls-files -s` and `git cat-file blob`, and refuse one that is
  not a regular file (a link or a submodule entry, or an unresolved merge entry) or whose text, with line endings
  made LF, differs from a pinned SHA-256 (`PUBLIC_PRECHECK_NOTE_SHA256`). No entry passes, so a deletion does; the
  same text added again passes too, which is what lets a merge of this branch into a main that has moved on commit,
  since that merge stages the third note as an add. The path rule's own exemption matches the path as git writes it,
  so a `./`, backslash or upper-case spelling is not exempt. Git runs no pre-commit hook for `git cherry-pick`,
  `git revert`, the commits a rebase replays or a fast-forward merge (F17), and `--no-verify` and the GitHub API
  skip it; for those routes the tracked-tree check finds a change at the next pytest or CI run, not at the commit.
  Each of the three was last committed before 14:51 UTC on 2026-12-04, so the pins are the text that was public:
  `git log` lists `79cccb5` (2026-11-21) for `namgpb2tet/`, `da3df70` (2026-11-16) for `re3ir/` and `8b358fa` for
  `srauh3/`, and `git log --follow` also lists `cbb1892` (2026-11-23, a commit with no parent) for the first two.
  `reviewer` found, in a second pass, that the first version accepted any text at those paths; in a third, that the
  staged filter left out type changes (`T`: a file turned into a link, or a link into a file, was not looked at) and
  that the routes without a hook were not listed; and in a fourth, that refusing by path would also refuse that
  merge, and that the hash check read the file on disk, so a note missing from the disk but present in the index, a
  directory or a submodule entry passed; and in a fifth, that a local `git replace` ref made `git cat-file` return
  other text for a staged blob (the check now reads with `--no-replace-objects`) and that the unmerged-entry branch
  had no test (git refuses a commit with unmerged entries before any hook runs, so only `--tracked` can reach it).
  `submit_phonon_chain.sh` reads this file
  as the marker that a package failed its pre-check, so a failed new candidate will need its marker kept locally
  until the owner rules on it. **Open, for the owner:** may a pre-check note for a newly checked candidate be
  committed?
- **The benchmark folder** `zr6ga2ni/` is exempt from the allowlist, because the benchmark is published. It is not
  exempt from the output-file name patterns (`ph.out`, `lambda` and the rest), which is how it stood before.
- **A new kind of input** (an EPW input, say) is refused until its name is added to the list in
  `candidate_folder_reason` and to `.gitignore`, with a case in `tests/test_hazel_privacy_check.py`. This was chosen
  over a list of outputs, which a new output name would get past.
- **`.gitignore` and the hook are two lists.** `.gitignore` stops an accident (`git add -A`); it is silent, and
  `git add -f` skips it. The hook, and pytest and CI for the tracked tree, stop the rest. The two do not agree
  everywhere. `reviewer` found each of these by trying the path:
  - Not ignored by git, refused by the hook: a file directly in `data/benchmarks/candidates/` other than the two
    named (`summary.json`), `pp/pp.cif` (git re-includes any `*.cif`), `zr6ga2ni/run/ph.out` (the benchmark is
    exempt in git and not from the output-name patterns in the hook), and `data/training/Hazel-epw-records.json`
    (git is case-sensitive, the hook is not). `git add -A` stages these and the commit is then refused.
  - Ignored by git, allowed by the hook: `pp/x.UPF` and `ZR6GA2NI/report.json`, again for case. Neither path exists
    here.
  - `.gitignore` allows any `*.cif` in a candidate folder, where the hook allows only `<name>.cif`.

  The hook is the stricter in every case above that matters. `tests/test_privacy_rules.py` checks fixed lists of
  paths: that each file in its list of results is both ignored and refused, that each file in its list of inputs is
  neither, and that no tracked file is ignored. It does not check that the two agree everywhere.

**Tested.** Run in a checkout of `ad14219`, the two test files as they stood at `2210c54` gave 48 failures and 124
passes (172 cases). 81 of the 124 are tests that the old versions of the two files already held; the other 43 are
new cases that the old guard already handled, mostly inputs that must stay allowed and two refusals it already gave
(`run/ph.out` in a candidate folder and the benchmark's output-name test). The cases added since for
`PRECHECK_FAILED.txt` were checked directly against the guard of `2210c54`, which allowed a new one, and against its
`.gitignore`, which did not ignore one. One test runs `git commit` through the real hooks in a scratch repository,
because calling the check function would not show a broken hook.

**Still open, and the owner's.**

- `.github/workflows/epw-loop.yml` runs on a push to `main` that touches the records file or one of the candidate
  lists, and writes a table of formulas with the classifier's probability and the Tc of the project's models to its
  job summary, and uploads the rescored list as an artifact. The repository is public; whether a signed-out visitor
  sees a run's summary was not checked. Whether those are "the electron-phonon network's predicted Tc values" that
  `AGENTS.md` lists as not ruled on is the owner's to say; the workflow's columns come from
  `scripts/score_pool_physics.py`, not from that network. The hook and the tracked-tree check now refuse a commit of
  the records file, so that path will not start the workflow in the ordinary way, but the candidate lists, the two
  scripts and the workflow file still do. Switching it to a manual start was proposed as optional and has not been
  done.
- **Not covered by any of this:** an edit to one of the three public notes is found at the next pytest or CI
  run, and not at the commit, when it reaches the repository by a route the hook does not see (above); a clone in
  which no hook runs, such as one with `core.hooksPath` unset or a sparse checkout that leaves out `.githooks/` (git
  then finds no hook and says nothing: `reviewer` committed an edited note that way with `git update-index
  --cacheinfo`, and `--tracked` in a full checkout refused it); a result in
  a file with an input's name (a `package.json` that holds a result,
  or any `run/*.in` name, such as `run/out.in`); a result under a path the rule does not know
  (`data/training/hazel_epw.json`, `data/training/sub/hazel-epw-records.json`, a folder whose name uses a lookalike
  letter such as a Cyrillic `і`, in place of `candidates`); a candidate's folder placed inside the benchmark's
  (`reviewer` ran `git mv` of a candidate folder into `data/benchmarks/candidates/zr6ga2ni/` and it committed; the
  hook did the same before this change); a commit made through the GitHub API or with `--no-verify`; and prose that
  names a candidate and a value on different lines. The line rule and review stay the only guards for these. `git commit -a`,
  `git add -p`, `git apply --cached`, a clean merge and `git merge --squash` were tried against the note rule and
  refused. Not checked: a Windows or case-insensitive file system, `git am`, and `prepare_phonon_candidate.py` itself, which
  needs a relaxation output (a copy of an existing package stood in).
- **A false alarm that remains, not changed here:** a local `git merge` of this branch into a `main` that has moved on
  is refused by the hook's line rule for lines that were already public on this branch (`reviewer` saw it for lines in
  `docs/hazel-candidates.md` and `docs/eph-candidate-reading.json`, both older than 2026-12-04). A merge made on GitHub
  runs no hook. The note rule above no longer adds to it.

## Mixing reruns of q-points 3 and 6, and rule 1 on both joins, 2026-12-14

**What this is.** The Hazel steps of the section above were run on 2026-12-13 and 14, and the comparison of
the two joins failed as written. This section records those outputs, `decider`'s advice on what should
follow, the owner's decision, and the rules for the next runs. The rules were written and pushed before either
rerun was submitted. The script that applies them is `scripts/hpc/mixing_check.py`. Everything here concerns
the Zr6Ga2Ni benchmark, which is exempt from the privacy rule. No command run so far has printed a benchmark
λ, and the main session has seen none; `check` below prints λ only once both reruns agree. Whether the owner
has opened a `lambda` file or `report.json` is not known; no command given to them so far does. `$WORK` is defined in "Pool test and two benchmark runs, 2026-12-10".
Figures are from Hazel outputs the owner pasted in chat.

### What ran, 2026-12-13 and 14

**The five jobs** of "q-point 2 finished; q-points 1, 3, 4, 5 and 6 submitted side by side" each ended
`COMPLETED 0:0` (`sacct`). Each was read with the check of step 2 above:

| q-point | Job | Wall time | Limit | Pieces | Iterations per piece | Last piece done at (`ph.x` clock) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 (Γ) | 2702043 | 04:09:14 | 16:00:00 | 18 | 7 to 11 | 14730.7 s |
| 3 | 2702047 | 02:51:40 | 16:00:00 | 18 | 8 to 12 | 10160.5 s |
| 4 | 2702051 | 07:12:46 | 2-00:00:00 | 27 | 8 to 18 | 25799.3 s |
| 5 | 2702055 | 1-10:10:33 | 4-00:00:00 | 27 | 11 to 21 | 122803.2 s |
| 6 | 2702059 | 06:22:08 | 2-00:00:00 | 27 | 10 to 14 | 22786.5 s |

- Every representation was "To be done" and converged, each piece's last error was its lowest, there was no
  "No convergence", and each `ph.out` ends with JOB DONE. Each folder held its `.dyn` file and 11 coupling
  files.
- The five lines the check shows of each `.err` file are all gfortran's note "The following floating-point
  exceptions are signalling: IEEE_UNDERFLOW_FLAG IEEE_DENORMAL".
- **A quirk of the awk check:** for q-point 5's pieces 21 to 27 it printed the time with a colon in front
  (`:101229.0` to `:122803.2`). From 100,000 s on, the time fills its field in `ph.x`'s line and touches the
  colon before it, so the field the awk takes holds both. The number is right; read it without the colon.
  [Certain for this output; the cause read from the output, not from `ph.x`'s source.]

**Γ against Γ** (step 2's `--dyn` comparison of `zr6ga2ni-full-nk4` and `zr6ga2ni-q1-a`): 24 modes, worst
difference 3.0913 cm⁻¹ against the limit of 0.1, OUTSIDE, `rc=1`. The translations were −12.9240, −12.9240 and
13.7694 cm⁻¹ under the default mixing, and −8.8407, −8.8407 and 10.5531 cm⁻¹ under `alpha_mix(1) = 0.3`,
`nmix_ph = 8`.

**Both joins' checks** (step 3): each printed six rows, "6 q-points, 11 coupling files each; one ground state,
fit mesh and q grid in every folder", the `a2Fsave` SHA-256 `43854bfe…7489e` and `ready:`, with `rc=0`. The
table of `zr6ga2ni-joined-g`:

| q-point | Folder | `ph.x` | MPI processes | Pools | Pieces kept + converged | `alpha_mix(1)` | `nmix_ph` | `tr2_ph` | `ph` jobs | Set-aside outputs |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `zr6ga2ni-q1-a` | 7.6 | 16 | 4 | 0 + 18 = 18 | 0.3 | 8 | 1.0d-14 | 2702043 | none |
| 2 | `zr6ga2ni-q2-a` | 7.6 | 16 | 4 | 5 + 13 = 18 | 0.3 | 8 | 1.0d-14 | 2589414, 2636458 | ph.out.test-a-3h |
| 3 | `zr6ga2ni-q3-a` | 7.6 | 16 | 4 | 0 + 18 = 18 | 0.3 | 8 | 1.0d-14 | 2702047 | none |
| 4 | `zr6ga2ni-q4-a` | 7.6 | 16 | 4 | 0 + 27 = 27 | 0.3 | 8 | 1.0d-14 | 2702051 | none |
| 5 | `zr6ga2ni-q5-a` | 7.6 | 16 | 4 | 0 + 27 = 27 | 0.3 | 8 | 1.0d-14 | 2702055 | none |
| 6 | `zr6ga2ni-q6-a` | 7.6 | 16 | 4 | 0 + 27 = 27 | 0.3 | 8 | 1.0d-14 | 2702059 | none |

The table of `zr6ga2ni-joined` differs in its first row only: `zr6ga2ni-full-nk4`, the default mixing in
both columns, and job 2537615.

**Space** (step 4): `du` gave 5.5G and 272 files for `zr6ga2ni-full-nk4/run/tmp` without `_ph0`. This was the
project's first run of `quota_display`; it showed the group's `/share` allowance at 1.658 TB of 20.00 TB
(8.3%) and 471,210 of 1,000,000 files (47.1%). Each join then printed "7 zr6ga2ni.dyn files, 66 coupling
files, JOIN.json" and a line beginning `made`, with `rc=0`.

**The chain on both joins** (step 5): both dry runs printed "resuming at q2r" and three `sbatch` lines, with
`rc=0`. Jobs 2776640 to 2776642 (`zr6ga2ni-joined`) and 2776644 to 2776646 (`zr6ga2ni-joined-g`) all ended
`COMPLETED 0:0`. `q2r` took 16 s in both, `matdyn` 5:30 and 5:36, and `report` 3 s and 26 s. These are the
first timings of these steps for the benchmark (the section above had none).

**The comparison** (step 6), run once before the jobs had ended (`rc=2`, "lambda is not a file", as it should)
and then after:

```
lambda: 10 broadenings; worst relative difference 1.03e-02, at 0.005 Ry (limit 0.005): OUTSIDE
omega_log: 10 broadenings; worst relative difference 5.99e-03, at 0.005 Ry (limit 0.005): OUTSIDE
q-point 1: 24 modes; worst difference 3.0913 cm-1 (limit 0.1): OUTSIDE
q-point 2: 27 modes; worst difference 0.0000 cm-1 (limit 0.1): within; the two files are identical
q-point 3: 27 modes; worst difference 0.0000 cm-1 (limit 0.1): within; the two files are identical
q-point 4: 27 modes; worst difference 0.0000 cm-1 (limit 0.1): within; the two files are identical
q-point 5: 27 modes; worst difference 0.0000 cm-1 (limit 0.1): within; the two files are identical
q-point 6: 27 modes; worst difference 0.0000 cm-1 (limit 0.1): within; the two files are identical
zone-centre translations in cm-1, printed with no limit on them: first -12.9240, -12.9240, 13.7694; second -8.8407, -8.8407, 10.5531
RESULT: OUTSIDE the limits
rc=1
```

**The measure has failed as written.** Under the plan's rule, the limits are not changed, the differences are
reported, and no joined λ is compared with rule 1 until the owner decides what follows.

**The lines for q-points 2 to 6 test nothing.** The owner pointed out that the five 0.0000 lines "seem too
perfect". They compare a file with a copy of itself: both joins took q-points 2 to 6 from the same folders.
So the only evidence on whether `alpha_mix(1) = 0.3`, `nmix_ph = 8` changes the benchmark's answer is Γ, and
there it failed. q-points 2 to 6 have never been computed under the default mixing (q-point 2's attempt
stalled; "Mixing test on the stalled benchmark piece"). The comparison tool now prints such a line as
"27 modes; the same file in both runs, so this line tests nothing", with no verdict on it, and the same for
`lambda` and `omega_log` when both files are the same. Its `RESULT:` line is unchanged, so a run in which
every line compares a file with its copy still ends "within the limits" with status 0 (`reviewer` showed
it on two copies of one folder); a pass of the tool says nothing unless at least one line was compared.
`scripts/hpc/mixing_check.py` does not rely on that line: once a rerun has passed the checks of item 2 of
"The rules, written before either rerun was submitted" below, a `.dyn` file that is byte for byte the `-a` folder's gives "cannot judge", status 2. The old wording is still quoted above under "Where
this goes beyond what the owner chose", as it was when that section was written.

### Reads after the failure, before any decision (no λ)

**The difference at each broadening.** A one-off command printed for each broadening only which band each
relative difference fell in, and no λ or ωlog. It reuses the
comparison tool's own functions. As run, after the `PATH` line of "First Hazel day":

```bash
r=$WORK/rtsc; python3 -c "
import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; import compare_phonon_runs as c
a, _ = c.lambda_rows(Path(sys.argv[2])); b, _ = c.lambda_rows(Path(sys.argv[3]))
if [x['broadening_ry'] for x in a] != [y['broadening_ry'] for y in b]: sys.exit('the broadenings differ; nothing compared')
def band(r, limit): q = r / limit; return 'within' if c.verdict(r, limit) == 'within' else 'OUTSIDE, under 2x the limit' if q < 2 else 'OUTSIDE, 2 to 4x the limit' if q < 4 else 'OUTSIDE, over 4x the limit'
for x, y in zip(a, b): print(f\"{x['broadening_ry']:.3f} Ry: lambda {band(c.relative_difference(x['lambda'], y['lambda']), c.LAMBDA_REL_LIMIT)}; omega_log {band(c.relative_difference(x['omega_log_k'], y['omega_log_k']), c.OMEGA_LOG_REL_LIMIT)}\")
" $WORK/RT-SuperConductor/scripts $r/zr6ga2ni-joined/run $r/zr6ga2ni-joined-g/run; echo "rc=$?"
```

| Broadening | λ | ωlog |
| --- | --- | --- |
| 0.005 Ry | OUTSIDE, 2 to 4× the limit | OUTSIDE, under 2× |
| 0.010 to 0.025 Ry | OUTSIDE, under 2× | within |
| 0.030 to 0.050 Ry | within | within |

So at rule 1's 0.020 Ry, λ differs between the two joins by between 0.5% and 1% (`rc=0`). `reviewer` read
the first draft of the command and found, among other points, that λ could have been worked out to about three
figures from the differences it printed (where the two joins' λ differ by one unit of the last printed digit,
that unit divided by the printed difference gives λ); it was changed to the bands before it was given. The changed command was tested here and was not read by `reviewer` again.

**The symmetry of the modes that moved at Γ.** `ph.x`'s own table in each `ph.out` (rounded to 0.1 cm⁻¹,
so it shows which modes moved and not whether one moved by less than 0.1):

| Modes | Symmetry | Default mixing | 0.3 / 8 |
| --- | --- | --- | --- |
| 1-2 | E' | −12.9 | −8.8 |
| 3 | A''2 | 13.8 | 10.6 |
| 4-5 | E' | 103.8 | 103.2 |
| 6 | A''2 | 107.2 | 107.1 |
| 7-8 | E'' | 112.4 | 112.2 |
| 9-10 | E' | 114.5 | 114.9 |
| 11 | A'_2 | 117.6 | 117.2 |
| 12 | A''1 | 122.1 | 125.1 |
| 13 | A'_1 | 128.7 | 129.2 |
| 14-15 | E'' | 134.3 | 134.5 |
| 16 | A'_2 | 160.6 | 160.0 |
| 17 | A''2 | 161.0 | 162.8 |
| 18-19 | E' | 170.7 | 170.5 |
| 20-21 | E' | 180.4 | 180.5 |
| 22 | A'_1 | 184.3 | 184.6 |
| 23-24 | E' | 193.7 | 194.3 |
| 25 | A''2 | 204.3 | 204.0 |
| 26-27 | E' | 214.3 | 214.8 |

Of the modes that are not translations, the two that moved most, 12 and 17, are A''1 and A''2. The fully
symmetric modes (A'_1, 13 and 22) moved 0.3 to 0.5 cm⁻¹ [Certain, from the labels].

**Convergence at Γ in both runs.** All 18 pieces converged in each, each ended at its lowest error, and every
last error is below 1e-14: under the default mixing 6 to 14 iterations, the last done at 10398.6 s, the
largest last error 9.414E-15; under 0.3 / 8, 7 to 11 iterations, the last done at 14730.7 s, the largest
7.757E-15. Both met `ph.x`'s test and still differ by up to 3.09 cm⁻¹. Why is not known. [Likely] the
threshold `tr2_ph = 1.0d-14` does not fix this material's Γ frequencies to 0.1 cm⁻¹, or something other
than the two mixing lines differs between the runs; the join tool's table shows no other difference, and it
does not list every key of `ph.in`.

### `decider`'s advice (2026-12-14)

The brief put three options: A, rerun the whole benchmark as one job; B, two diagnostic runs (B1, Γ again
under the default mixing in a split folder; B2, q-point 3 under the default mixing against `zr6ga2ni-q3-a`);
C, record a deviation now, take `zr6ga2ni-joined-g` as the run of record with the spread of the two joins as
its uncertainty, and apply rule 1 after the fact. The main session's lean was B1 and B2, then C. Every point of
the reply is here, reworded, with its labels. It said it took the Hazel figures on the brief's word, because
they were not yet in this document.

1. **Hidden assumption.** The brief treats Γ as evidence about q-points 2 to 6, which probably does not hold,
   and in the favourable direction [Speculative]. At Γ in a metal, `ph.x` adds a Fermi-level shift that enters the mixing loop and acts only
   on fully symmetric modes; two shifted modes that are single, with pairs staying paired, fit that
   [Speculative, from knowledge of QE, not read in its source]. Aluminium agrees:
   only Γ moved with the mixing [Certain, per this document]. The 0.1 cm⁻¹ limit sat below Γ's own
   precision, since the translations miss zero by 9 to 14 cm⁻¹ under either mixing [Likely]; this document
   already says no test stood behind it [Certain].
2. **Recommendation, at 0.6.** Record the failure as written and change no limit [Certain that the plan
   requires this]. Run B2, with its criterion and what follows from each outcome written first (F35). Drop
   B1 as posed: on aluminium a split folder under the default mixing reproduced the reference to six decimals, so its answer
   is predictable [Likely]. Spend that slot on finding which Γ is right, for example Γ under a third mixing;
   the brief left that alternative out. Then the owner fixes the after-the-fact criterion before any λ is read; it suggested rule 1 on both joins,
   passing only if both pass, labelled as a deviation. Print the per-broadening differences now: they are
   "the differences are reported", show no λ and compare nothing with rule 1 [Likely], and `reviewer` should
   read the command first, since it is not in the repository.
3. **Strongest argument against.** For skipping B2 and going straight to C: Γ is one of six points, the worst
   spread is at the narrowest, noisiest broadening, and rule 1's band is far wider than the spread, so B2 may spend
   hours to confirm what aluminium showed. For B2: q-points 2 to 6 have never
   run under the other mixing, aluminium has one atom, and its own earlier "the mixing changes the route and
   not the answer" (point 5 of 2026-12-11) was wrong at Γ [Certain].
4. **Risks.** Biggest: a rule-1 verdict that later reads as chosen after the result, which would undermine
   every candidate judged on it [Likely]. Most likely
   failure: B2 stalls under the default mixing, as q-point 2 did; give it a short limit and say beforehand
   that a stall counts as no evidence [Likely]. Opportunity cost: a day or two of queue and of the owner's
   typing; the brief did not say what a day's delay costs or what waits behind the benchmark.
5. **What would change its advice.** The shifted modes not fully symmetric: then the Γ-only explanation fails
   and B2 becomes essential. The difference at 0.020 Ry above 0.5%: then also run q-point 4 or 6. B2 outside
   the limit: then C is off, and all six must be rerun under one setting shown to converge. A λ within about 3% of
   a band edge: then the choice of join decides the verdict.
6. **Cheapest next step, with no compute.** Read the symmetry labels of modes 12 and 17, each Γ piece's iterations and last
   error, and the per-broadening differences.

**The reads above meet two of its conditions** [Certain]: the shifted modes are not fully symmetric, and the
difference at 0.020 Ry is above 0.5%. So by its own terms B2 is essential and q-point 4 or 6 runs as well.
Its suggested Γ under a third mixing was put to the owner in neither of the two decisions below.

### The owner's decision

The main session put two decisions to the owner: (1) rerun q-points 3 and 6 under the default mixing, side by
side, with the rules written first ("agreement means within 0.1 cm⁻¹, as before, and a stall counts as no
evidence"); and (2) the after-the-fact rule, fixed before anyone reads λ, as `decider` suggested. The owner
answered, in chat on 2026-12-14, as typed: "yes rerun q3 and q6, both joins must pass make a sciprt that covers
a lot of gorund to get us closer to testing out hypothesis". Read here as: yes to both; rule 1 applied to
`zr6ga2ni-joined` and to `zr6ga2ni-joined-g`, passing only if both pass; and one script for the steps. The
choice of q-point 6 rather than 4, the other of `decider`'s two, was the main session's, and the owner's
"q3 and q6" accepted it. The two have the same number of pieces (27), and q-point 6 took less time under 0.3 /
8 (6:22:08 against 7:12:46).

### The rules, written before either rerun was submitted

These are a deviation from the plan that rule 1 was written for, recorded as such. Rule 1 itself is unchanged.

1. **The runs.** `zr6ga2ni-q3-d` and `zr6ga2ni-q6-d` are made from `zr6ga2ni-full-nk4` by the folder recipe
   of 2026-12-11, without its two mixing lines, so `ph.x` runs under its default mixing, as Γ did in
   `zr6ga2ni-full-nk4`. Each `ph.in` is the base's with `recover = .false.` and `start_q = last_q = N` only.
   Each runs as the chain's `ph` step with 16 MPI processes and 4 pools, as the `-a` runs did, with a time
   limit of **06:00:00** for q-point 3 and **13:00:00** for q-point 6. A job stopped at its limit is not
   resumed; it is no evidence (rule 2).
2. **Evidence.** A rerun is evidence only when its job ended `COMPLETED` and its folder passes these checks:
   the base's inputs, pseudopotentials, `package.json`, `CHAIN_MODE.txt`, `zr6ga2ni.dyn0`,
   `tmp/zr6ga2ni.a2Fsave` and `tmp/zr6ga2ni.save/data-file-schema.xml`, byte for byte (the other files
   of the ground state are not compared); a `ph.in` that is the base's with only `recover`, `start_q` and
   `last_q` changed, as in point 1; a `ph.out` that names the program that wrote it, starts that q-point once,
   gives its number of pieces once and lists that many, has every piece kept or converged, has no
   "No convergence", and has JOB DONE when that q-point is the last one in it; the `.dyn` file for the
   right q-vector; that q-point's coupling files, each naming its q-vector. Where this list and `rerun()` in
   the script committed together with this section differ, that script applies. Most of these the join tool also
   makes of a finished q-point. Two of its checks are not made here: that one version of `ph.x` wrote both `ph.out`
   files, and that the rerun holds the same set of coupling files as the `-a` folder. Any other end,
   a stall at the limit included, is **no evidence**.
3. **Agreement.** The rerun's `zr6ga2ni.dynN` against `zr6ga2ni-qN-a`'s: every mode within **0.1 cm⁻¹**,
   by the comparison tool's own reader and limit (q-points 3 and 6 have no translations). Two files with
   different numbers of modes cannot be judged; each `-a` file holds 27. A difference equal
   to the limit counts as within it, as in the comparison tool.
4. **What follows.**
   - **Both reruns agree:** rule 1 is applied to both joins, as they stand. Each passes only with `mode=full`,
     no imaginary mode (nothing below −5 cm⁻¹ besides the zone-centre translations), its coupling shown to be
     on the fit mesh, and λ at the 0.020 Ry broadening from **0.56 to 0.84** inclusive. **The benchmark
     passes only if both joins pass; both must pass.** If one or both fail, the benchmark fails rule 1, under
     this deviation. The relative difference of the two λ is reported as the stated uncertainty of the joined
     result. Whether either join is the run of record stays open (below).
   - **Either rerun is outside 0.1 cm⁻¹:** no λ is read. Option C is off (`decider`'s point 5). What follows,
     for example all six q-points under one setting shown to converge, is the owner's to decide.
   - **No evidence from either rerun, and neither outside:** no λ is read. What follows is the owner's to
     decide.
   - Outside takes precedence over a rerun still running, and that over no evidence: one rerun outside is
     enough to stop. A rerun that `check` cannot judge (for example when `sacct` gives no single state,
     or when its `.dyn` file is byte for byte the `-a` folder's) stops `check` with "cannot judge", status
     2, and nothing printed for either rerun, so it can hide an outside result on the other; `check` is run
     again once the cause is fixed. A fault of the tool while it reads the reruns (status 6) hides both in the same way.
5. **No change after a result.** The limits, the q-points and the 0.56 to 0.84 band are constants in the
   script, which has no option that changes them, and a test checks them against this section.

**What this test can and cannot show.**
- It tests 2 of the 5 q-points away from Γ. Agreement at both makes a mixing effect at q-points 2, 4 and 5
  less likely, and does not rule it out.
- It does not say which Γ is right. That is why both joins must pass.
- No run has been repeated under one setting, so the spread from run to run is not known.
- No test stands behind the 0.1 cm⁻¹ for these q-points either. Aluminium's q-points 2 to 8 agreed within
  0.0075 cm⁻¹ between the two mixings; that is the nearest evidence.

**Predictions [Speculative].**

| Outcome | Chance |
| --- | --- |
| Either rerun outside 0.1 cm⁻¹ | 30% |
| Neither outside, at least one no evidence (a stall, most likely) | 35% |
| Both agree | 35% |
| Both agree and both joins pass rule 1 | 18% |

The last row is 35% times 55%, the chance of a pass recorded in "Rules, written before any full-settings
result", less a little for a λ near a band edge, where the two joins could fall on different sides. The only
q-point other than Γ yet run under the default mixing, q-point 2, stalled, which is why a stall is put that
high.

**Time [Speculative].** Under the default mixing Γ took 0.71 times as long as under 0.3 / 8 (10398.6 s
against 14730.7 s to its last piece). Taking 0.7 to 1.3 times the `-a` times: q-point 3 about 2.0 to 3.7
hours and q-point 6 about 4.5 to 8.3 hours, plus the queue. The basis is one q-point; the mixing can change
the number of iterations a piece needs, which is why the range is wide. A stall runs to the limit.

**Space.** Each new folder starts as a copy of the base's `tmp/` without `_ph0` (5.5G and 272 files, from
step 4's read), and `ph.x` then writes its own `_ph0`, whose size for a finished q-point has not been read.
Two copies, about 11 GB, against the 18 TB left in the `quota_display` read above.

### Where this goes beyond what the owner chose

Each of these is the main session's choice. The owner has not been asked about them.

- **The time limits,** about twice what each q-point took under 0.3 / 8 (2:51:40 and 6:22:08). `decider`
  asked for a short limit and named no figure.
- **What counts as evidence and as agreement** (items 2 and 3 of the rules above), carried over from the 0.1 cm⁻¹ of the plan,
  which that plan set at Γ and which the section above applied at every q-point.
- **"Rule 1" read as** `mode=full`, no imaginary mode, the coupling on the fit mesh and λ in the band: the
  first, rule 3 ("smoke runs give no verdict"); the third, point 4 of `decider`'s advice of 2026-12-11. "No
  imaginary mode" is read as the chain's report reads it (`imaginary_mode` in `report.json`): no mode below
  −5 cm⁻¹ (`IMAGINARY_BELOW_CM1`, the threshold of the candidate rule, rule 2 of "Rules, written before any
  full-settings result") at the six computed q-points, leaving out the
  zone-centre translations. Rule 1 itself names no threshold.
- **The script's own checks:** it refuses unless the `-a` folder's `ph.in` is exactly the base's with the
  recipe's edit, so the rerun differs from it in the two mixing lines only; it refuses to judge when a join
  does not hold the `-a` folder's `.dyn` and coupling files for q-points 3 and 6 (by SHA-256), when a rerun's
  `.dyn` file is byte for byte the `-a` folder's, or when a join's `report.json` differs from a fresh report
  of its folder; and it cancels the `q2r`, `matdyn` and `report` jobs that the chain queues behind each `ph`
  job, as the plan of 2026-12-11 did by hand.
- **The comparison tool's wording** for a file compared with itself (above).

### `scripts/hpc/mixing_check.py`

It has three steps: `prepare` makes the two folders, `submit` sends the two `ph` jobs (`--dry-run` shows them
and sends nothing), and `check` reads the jobs and applies the rules above. It runs on the login node and does
no calculation. Its docstring lists what each step checks and each exit status. The verdict of `check` is its
last line, which begins `RESULT:`, together with the status: 0 both joins pass rule 1, 1 a join fails it, 2
cannot judge (the message says why), 3 a rerun is still queued or running, 4 a rerun is outside 0.1 cm⁻¹, 5 a
rerun gave no evidence, 6 the tool itself failed. A run with no `RESULT:` line gives no verdict, whatever its
status.

**Tests.** `tests/test_mixing_check.py` (52 tests) builds the benchmark's folders as they stand on Hazel, with
made-up `ph.x` results and stand-ins for `sbatch`, `scancel` and `sacct`, and runs the real chain script in
them. Among other cases, it covers each outcome above and its precedence, the edges of the band (0.56 and
0.84 pass, 0.5599 and 0.8401 fail), a second `submit` that sends nothing, a chain that stops after the `ph`
job, a failed `scancel`, a copy cut short, and a `-a` folder changed since. A mutation check (31 one-line
changes to the script, one at a time, on a copy of the tree, with `__pycache__` deleted and `python3 -B`)
found four changes that no test caught: the settings not compared, the sizes of `tmp/` not checked, a smoke
run accepted, and the fit mesh not required. A test was added for each, and all 31 now make a test fail.
That shows the tests see the code that exists, and not that no check is missing.

### The commands for Hazel

For the Hazel login prompt, in `bash`, after the `PATH` line of "First Hazel day" and
`export WORK=/share/$GROUP/$USER`. None has been run on Hazel. Steps 2 to 4 were run here on the made-up
folders of the tests, whose output they match except for the paths.

**1. The clone** (it was at `707ebee`). This moves it forward or does nothing:

```bash
cd $WORK/RT-SuperConductor && git status --short --branch | head -n 5; git fetch origin claude/practical-tesla-ctf6oq && git merge --ff-only FETCH_HEAD; echo "rc=$?"; git log -1 --oneline; ls scripts/hpc/mixing_check.py
```

If the first line does not name `claude/practical-tesla-ctf6oq`, or files under `scripts/` are listed as
changed, stop there.

**2. Make the two folders.** It should print `q3: made …/zr6ga2ni-q3-d`, `q6: made …/zr6ga2ni-q6-d` and
`rc=0`. A line that begins `refusing:` says why, and nothing was created:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/mixing_check.py prepare $WORK/rtsc; echo "rc=$?"
```

**3. The dry run.** For each q-point it should print a line `== q3: …, time limit 06:00:00` (`13:00:00` for
q6), "resuming at ph", one `sbatch` line with `--job-name=rtsc-zr6ga2ni-ph`, `--ntasks=16`, that time limit and
`--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"`, then `staged OK`, two `skipped` lines and four `dry-`
lines; and at the end `rc=0`. The filter hides only the `sbatch` lines of the three steps that follow `ph`:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/mixing_check.py submit --dry-run $WORK/rtsc 2>&1 | grep -v -E 'job-name=rtsc-zr6ga2ni-(q2r|matdyn|report) '; echo "rc=${PIPESTATUS[0]}"
```

**4. Submit.** For each q-point it should print the `== q3` line, "resuming at ph", `staged OK`, the two
`skipped` lines, four lines of a step and its job number (`ph`, `q2r`, `matdyn`, `report`), `q3: cancelled the
jobs queued behind ph: …` with the last three numbers, and `q3: ph job … submitted, its job numbers kept in
…/zr6ga2ni-q3-d.ids`; then `rc=0`. `squeue` should show two `rtsc-zr6ga2ni-ph` jobs and none of the three
steps behind them:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/mixing_check.py submit $WORK/rtsc; echo "rc=$?"; squeue -u $USER -o "%.10i %.24j %.8T %.10M %.10l %R"
```

A line that begins `FAILED:` names the jobs that were submitted; look at `squeue` before anything else.

**5. When both jobs have ended: each job's own check, then the verdict.** The first is step 2's check of the
section above, for both new folders. It shows each piece's lowest and last error, which `check` does not
read:

```bash
for n in 3 6; do echo "== q$n"; q=$WORK/rtsc/zr6ga2ni-q$n-d; awk '/Representation +[0-9]+ +[0-9]+ modes? +- +(Done|To be done)/{print} /iter #/{it=$3; t=$(NF-3)} /ddv_scf/{d=$NF; if(m==""||d+0<m+0)m=d} /Convergence has been achieved/{p++; printf "piece %d: %d iterations, done at %s s, lowest error %s, last %s\n", p, it, t, m, d; m=""} /No convergence/{print "NO CONVERGENCE"} /JOB DONE/{print}' $q/run/ph.out; ls -l $q/run/zr6ga2ni.dyn$n; ls $q/run/elph_dir | grep -c "\.$n\$"; tail -n 5 $q/logs/*ph.*.err; done
```

Then the verdict. Before both reruns agree it prints no λ; after, it prints each join's λ, ωlog and lowest
mode:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/mixing_check.py check $WORK/rtsc; echo "rc=$?"
```

It can be run at any time after step 4: while a job is queued or running it ends `RESULT: not yet` with
`rc=3`.

### Next, and still open

- The Hazel steps above. Nothing else waits on Hazel for the benchmark.
- **Open, for the owner:** whether either join is the benchmark's run of record (as in the two sections
  above); whether any of the choices under "Where this goes beyond what the owner chose", here or in the
  section above, should be undone; and, if the reruns agree, whether to run Γ under a third mixing, which
  `decider` suggested to find which Γ is right.

## Stopping-test runs of q-point 3, 2026-12-15

**What this is.** Both mixing reruns of the section above came back outside the limit. This section records
their outputs, the reads made afterwards, what `ph.x`'s stopping test is in its source, the owner's decision,
and the rules for three more runs of q-point 3. The rules are in the commit that adds this section, which is
pushed before any of the three is submitted. The script that applies them is
`scripts/hpc/threshold_check.py`. Everything here concerns the Zr6Ga2Ni benchmark, which is exempt from the
privacy rule. None of the commands recorded in this section prints a λ, and none of the outputs it quotes
holds one: `scripts/hpc/mixing_check.py check` prints λ only once both reruns agree, and they did not.
`$WORK` is defined in "Pool test and two benchmark runs, 2026-12-10". Figures are from Hazel outputs the
owner pasted in chat on 2026-12-14 and 15.

### What ran, 2026-12-14 and 15

Steps 1 to 5 of "The commands for Hazel" in the section above were run as written, with one exception named
under step 5 below.

- **Step 1** moved the Hazel clone from `707ebee` to `ae2624b` by fast-forward, `rc=0`.
- **Step 2** printed `q3: made …/zr6ga2ni-q3-d`, `q6: made …/zr6ga2ni-q6-d` and `rc=0`. The owner ran it a
  second time; it printed `already exists, left alone` for both folders and `rc=0`.
- **Step 3**, the dry run, printed for each q-point the lines that step lists, with `--time=06:00:00` and
  `--time=13:00:00`, "staged OK: 34 lines written to logs/staging-manifest.txt", and `rc=0`.
- **Step 4** submitted, `rc=0`, and `squeue` showed the two `ph` jobs `PENDING` and none of the steps behind
  them:

| q-point | Folder | `ph` job | Cancelled behind it | Node | Start (`sacct`) | Wall time | Limit | State |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | `zr6ga2ni-q3-d` | 2789995 | 2789996 to 2789998 | c026n02 | 2026-12-14T17:38:44 | 03:09:53 | 06:00:00 | COMPLETED |
| 6 | `zr6ga2ni-q6-d` | 2789999 | 2790000 to 2790002 | c025n04 | 2026-12-14T22:09:10 | 09:21:10 | 13:00:00 | COMPLETED |

- **Step 5, each job's own check,** was run for q-point 3 only (`for n in 3`), while q-point 6 was still
  `PENDING`. All 18 pieces were "To be done", 9 of one mode and 9 of two. They took 7 to 15 iterations, 185
  in all. Each piece's last error was its lowest, from 1.689E-16 to 6.814E-15. The last piece was done at
  11243.5 s. There was no "NO CONVERGENCE" line and one JOB DONE; `zr6ga2ni.dyn3` and 11 coupling files were
  there; the five lines shown of the `.err` file were gfortran's note on floating-point exceptions, as in
  the runs of the two sections above. **The same check was not run for q-point 6,** so each of its pieces' iterations and last
  error have not been read; what is known of it is what `check` printed.
- **Step 5, the verdict,** was run twice. With q-point 6 still `PENDING` it printed the first line below, a
  "waiting" line for q-point 6, `RESULT: OUTSIDE: q-point 3 moved by more than 0.1 cm-1 under the default
  mixing; no lambda read. The owner decides what follows` and `rc=4` (outside takes precedence over a rerun
  still running, item 4 of the rules above). After both jobs had ended:

```
q-point 3: job 2789995 COMPLETED after 03:09:53; pieces 0 + 18 = 18; 27 modes; worst difference from zr6ga2ni-q3-a 3.5823 cm-1 (limit 0.1): OUTSIDE
q-point 6: job 2789999 COMPLETED after 09:21:10; pieces 0 + 27 = 27; 27 modes; worst difference from zr6ga2ni-q6-a 2.7318 cm-1 (limit 0.1): OUTSIDE
RESULT: OUTSIDE: q-point 3 and q-point 6 moved by more than 0.1 cm-1 under the default mixing; no lambda read. The owner decides what follows
rc=4
```

**Under the rules of the section above:** no λ is read; option C is off; what follows is the owner's to
decide. `decider`'s point 5 there said that with a rerun outside the limit "all six must be rerun under one
setting shown to converge". No setting has been shown to do that yet. The runs below are a test of one
candidate for it at one q-point, not that campaign.

**Against what was predicted.** "Either rerun outside 0.1 cm⁻¹" was put at 30% [Speculative]; both were.
q-point 3 took 03:09:53, inside the 2.0 to 3.7 hours estimated; q-point 6 took 09:21:10, above the 4.5 to 8.3
hours estimated. Chat gave these two ranges first and, later, 2 to 4 and 4.5 to 8.5 hours; q-point 3 is
inside both of its ranges and q-point 6 above both of its own. Against the `-a` runs the default mixing took 1.11 times as long at q-point 3 and 1.47 times
at q-point 6, where the estimate had allowed 0.7 to 1.3 on the basis of Γ alone (AGENTS.md, F43).

### Reads after the result (no λ)

Each was a one-off, read-only command given in chat. Three tools in the repository now make these reads
(below), all but one: the listing of the environment's `conda-meta` has no replacement.

**Mode by mode at q-point 3** (`zr6ga2ni-q3-a` first, `zr6ga2ni-q3-d` second, cm⁻¹, rounded to 0.01; each
file's frequencies in the order it lists them):

| Modes | 0.3 / 8 | Default mixing | Moved |
| --- | --- | --- | --- |
| 1 | 25.21 | 24.81 | −0.40 |
| 2-3 | 40.95 | 40.06 | −0.89 |
| 4 | 89.66 | 89.15 | −0.51 |
| 5 | 89.74 | 89.54 | −0.20 |
| 6-7 | 94.82 | 96.47 | +1.66 |
| 8 | 121.00 | 120.89 | −0.10 |
| 9 | 121.24 | 120.89 | −0.35 |
| 10 | 121.24 | 121.34 | +0.10 |
| 11-12 | 134.30 | 135.94 | +1.64 |
| 13-14 | 136.04 | 136.00 | −0.04 |
| 15 | 153.66 | 153.83 | +0.17 |
| 16 | 159.54 | 159.76 | +0.22 |
| 17-18 | 161.19 | 161.61 | +0.42 |
| 19 | 168.54 | 169.04 | +0.51 |
| 20-21 | 175.19 | 171.60 | −3.58 |
| 22-23 | 178.26 | 176.57 | −1.69 |
| 24-25 | 182.89 | 180.75 | −2.14 |
| 26 | 187.95 | 187.78 | −0.18 |
| 27 | 223.37 | 223.92 | +0.55 |

- The command marked 25 of the 27 modes as moved by more than 0.1 cm⁻¹; only the pair 13-14 was not marked.
  The marks were made on the differences before rounding, which is why modes 8 and 10 are marked beside
  a printed 0.10.
- The largest, 3.58 at the pair 20-21, is the 3.5823 that `check` printed, from a command that shares no
  code with the comparison tool. So the comparison tool's reading of the largest difference is not at fault
  [Certain].
- The movement is spread over nearly every mode and goes both ways: the three pairs from 175 to 183 cm⁻¹
  fell by 1.7 to 3.6, and the pairs at 95 and 134 rose by about 1.65.
- Each pair that the table lists as one (2-3, 6-7 and so on) is a pair in both runs. Modes 8 to 10 are not:
  they are a single mode below a pair in one run and a pair below a single mode in the other, so paired line
  by line their three differences are not mode for mode.
- The symmetry labels of these modes have not been read.

**The setup of the two q-point 3 runs.** `diff` of the two `ph.in` files printed only the two mixing lines
(`alpha_mix(1) = 0.3` and `nmix_ph  = 8`, in `zr6ga2ni-q3-a` alone). Each `ph.out` printed, once each:

| | `zr6ga2ni-q3-a` | `zr6ga2ni-q3-d` |
| --- | --- | --- |
| Program line | PHONON v.7.6 starts on 11Dec2026 at 22:45:40 | PHONON v.7.6 starts on 14Dec2026 at 17:38:55 |
| Number of MPI processes | 16 | 16 |
| Threads/MPI process | 1 | 1 |
| K-points division: npool | 4 | 4 |
| R & G space division: proc/nbgrp/npool/nimage | 4 | 4 |
| `alpha_mix` on every iteration | 0.300, on 174 iterations | 0.700, on 185 iterations |
| Pieces listed | 18 "To be done", none "Done" | 18 "To be done", none "Done" |

`cmp` of the two folders' `tmp/zr6ga2ni.save/charge-density.*` printed nothing, so the charge density is the
same file in both. Before it submitted, `mixing_check.py` had compared each `-d` folder's inputs,
pseudopotentials, `package.json`, `CHAIN_MODE.txt`, `tmp/zr6ga2ni.a2Fsave` and
`tmp/zr6ga2ni.save/data-file-schema.xml` with the base's byte for byte, and `check` compared them again with
`zr6ga2ni.dyn0`. **Compared by size only, and not by content:** the wavefunction files of
`tmp/zr6ga2ni.save` and the other files of `tmp/` outside `_ph0`. `mixing_check.py`'s `build` checked the
size of each against the base's when it made each `-d` folder; for the `-a` folders, made by hand on
2026-12-11, no such check is recorded. [Likely, from knowledge of QE, not read in its source] `ph.x` computes the
wavefunctions it needs at these q-points itself, in `_ph0`, which each run made afresh.

**Where and when the four jobs ran** (`sacct`, then `sinfo -N -h -n <node> -o "%N %c %f"` for each node, then
the newest files of the environment's `conda-meta`):

| Job | Run | Node | Start | Elapsed |
| --- | --- | --- | --- | --- |
| 2702047 | `zr6ga2ni-q3-a` | c025n02 | 2026-12-11T22:45:35 | 02:51:40 |
| 2702059 | `zr6ga2ni-q6-a` | c025n04 | 2026-12-11T22:50:48 | 06:22:08 |
| 2789995 | `zr6ga2ni-q3-d` | c026n02 | 2026-12-14T17:38:44 | 03:09:53 |
| 2789999 | `zr6ga2ni-q6-d` | c025n04 | 2026-12-14T22:09:10 | 09:21:10 |

- `sinfo` printed the same for all three nodes: `32 intel,cascadelake,gold6226,avx,avx2,avx512,sse4_1,sse4_2,ib`.
  That they hold the same processor is a reading of that tag [Likely], as in "Pool test and two benchmark
  runs".
- The five newest files of `conda-meta` (`history`, `created_at`, and the records of `qe-7.6`, `elpa` and
  `scalapack`) are all dated 2026-12-09 16:24, before the first of the four jobs started. So conda's records
  show no change of the environment between the runs [Certain, as printed]. Software outside conda, and the
  state of a node, would not show there.
- **Both q-point 6 runs ran on the same node, c025n04.** One node, one set of conda records, and inputs that
  differ in the two mixing lines alone gave 2.7318 cm⁻¹.

### What `ph.x` tests before it calls a piece converged

Read in the source of Quantum ESPRESSO at the tag `qe-7.6` (the files fetched from the project's GitHub mirror
on 2026-12-15), not run.

- `LR_Modules/mix_pot.f90`, lines 73 to 85: `mix_potential` takes the difference D between the potential
  response that came out of the iteration and the one that went in, sets `dr2` to the square of its norm and
  `ndimtot` to the number of numbers in it (both summed over the processes), then sets
  `dr2 = (sqrt (dr2) / ndimtot) **2` and `conv = dr2 < tr2`.
- `LR_Modules/dfpt_kernels.f90`: `ndim_pot = npert * dfftp%nnr * nspin_mag` (line 216); for a run without PAW
  the call is `mix_potential(2 * ndim_pot, …, alpha_mix(kter), dr2, npert * tr2_ph / npol, iter, nmix_ph, …)`
  (lines 404 and 405); `dr2 = dr2 / npert` before the line that prints `|ddv_scf|^2` (lines 466 to 470); the
  loop is `do kter = 1, niter_ph` (line 243). The accuracy asked of the linear solver starts at `1.0d-2` and
  is then `min(1.d-1 * sqrt(dr2), thresh)` (lines 264 and 266).
- `PHonon/PH/phq_readin.f90`, lines 251 to 258: the defaults are `tr2_ph = 1.D-12`, `alpha_mix(1) = 0.7D0`,
  `niter_ph = maxter` and `nmix_ph = 4`; `maxter` is 150 (`LR_Modules/lrcom.f90`, line 48).
- `PHonon/PH/phqscf.f90`, lines 143 and 144: a piece that does not converge prints "No convergence has been
  achieved" and stops `ph.x`.

**What follows from it** [Certain for the arithmetic, given those lines]. With M the number of numbers that
are mixed (2 × modes of the piece × grid points, for a run that is neither PAW nor magnetic and has no
spinors, so that `npol` is 1), a piece
passes when (|D| / M)² is below modes × `tr2_ph`, which is when the printed `|ddv_scf|^2` is below `tr2_ph`.
|D| is divided by M and not by the square root of M. So the root-mean-square mismatch that a given `tr2_ph`
lets through is modes × √(2 × grid points × the printed value): it grows with the square root of the
number of grid points, and the same `tr2_ph` is a looser test in a larger cell or at a higher cutoff.

**Checked against an output, in part.** In the aluminium fixture `tests/fixtures/phonon/al.split-q5.ph.out`
the one piece that `ph.x` worked on went on past a printed 1.064E-14, which is above the "convergence
threshold" that the file prints as `1.0E-14`, and stopped at its next value, 7.277E-18
(`tests/test_phonon_convergence_table.py`). That is one piece of one output, and the piece has one mode, so
it does not show the factor of modes either. The division by M and that factor are read in the source only. **The benchmark's FFT grid has not been read,** so the size of the mismatch that
`tr2_ph = 1.0d-14` lets through there is not known; step 2 of the commands below prints the grid.

**Every package uses the same setting.** `tr2_ph = 1.0d-14` stands in the `ph.in` of the benchmark and of
all 14 other packages under `data/benchmarks/candidates/` (`grep`, 2026-12-15). So if the stopping test is
the cause, the candidate rule's −5 cm⁻¹ threshold is read from frequencies of the same looseness
[Speculative that it is the cause; Certain that the setting is shared].

### Reading of the result

**The assumption that failed.** The plan assumed that two runs which `ph.x` calls converged agree far better
than 0.1 cm⁻¹, so that the mixing changes the route and not the answer (`decider`, 2026-12-11, [Likely]; it
had already failed at Γ, F42). At q-points 3 and 6 it failed too: 3.5823 and 2.7318 cm⁻¹.

**Odds, as put to the owner on 2026-12-15 after the reads above** [Speculative]:

| Cause | Odds |
| --- | --- |
| The stopping test (`tr2_ph = 1.0d-14`) is too loose for this material, so each route stops at a different place | 65% |
| The mixing changes the answer even when fully converged (another solution, or a fault of `ph.x` with this mixing) | 15% |
| Runs vary from one run to the next on identical input | 5% |
| A difference in a file not yet compared (the wavefunction files) | 5% |
| Something else | 10% |

These replaced three earlier tables given in chat between the result at q-point 3 and the reads above, each
of which the next read changed (AGENTS.md, F43).

**The strongest argument against the leading cause.** `1.0d-14` is a hundred times tighter than `ph.x`'s
default, and published phonon work uses such settings without reports of spreads of 2% [Likely, from general
knowledge, not from a search]. The equations of a metal's response usually damp a leftover mismatch in the
potential and do not amplify it [Likely, from knowledge of the method]. For a mismatch that passes the test
to move a frequency by 3 cm⁻¹, the response at these q-points would have to amplify it. q-point 2's piece
that stalled under the default mixing ("Mixing test on the stalled benchmark piece") would fit such a
response; it does not show one.

### `decider`

Not consulted before these rules were written. No pass/fail rule and no ranking is changed, and no owner
decision is reversed. AGENTS.md also asks for it before "a compute campaign that would take more than a day
of wall time", and that can be read two ways here. The three runs below have time limits of 6, 14 and 14
hours and are submitted together. From the first start to the last end they take at most 14 hours if they
start together, and longer by however long one of them waits in the queue: q-point 6's rerun started four
and a half hours after q-point 3's, though one command submitted both. The sum of the three limits is 34
hours. The main session read the trigger as the time from the first start to the last end with all three
started together, which is under a day; by the sum of the limits, or with a long wait in the queue, it is
over one. The owner has not ruled on which is meant. So
that this need not be settled first, **`decider` is consulted after the reads of step 2 below and before
step 3 is run.** Those reads give what it would ask for: how low each piece's error went at `1.0d-14` and how
fast it fell. Its advice is recorded in this document before anything is submitted. Besides that, **it is
required before** any change to the 0.1 cm⁻¹ limit or to rule 1, before a setting (`tr2_ph`, the mixing) is
chosen for the benchmark's run of record, before a time limit here is raised, and before all six q-points
are run again.

### The owner's decision (2026-12-15)

The main session's question, as put in chat: "Do you want me to write and push the rules and script for three
q-point 3 runs: R (an unchanged repeat of the default-mixing run), T-d (default mixing with the
10,000-times tighter stopping test) and T-a (0.3 mixing with the same tighter test), for you to submit on
Hazel after the push?" The same message said that this record would be written together with the rules. The
owner answered, as typed: "yes write it all write as many new scripts". Read here as: yes to the three runs,
their rules and their script, and to the record; and helper scripts are wanted. The owner was told "48 cores
for about 4 to 6 hours [Speculative]"; the estimate below is wider.

### The rules, written before any of the three was submitted

1. **The runs.** Three folders are made from `zr6ga2ni-full-nk4` as the `-d` folders were, each with its own
   `ph.in`:

   | Folder | `ph.in` | Mixing | `tr2_ph` | Question |
   | --- | --- | --- | --- | --- |
   | `zr6ga2ni-q3-r` | `zr6ga2ni-q3-d`'s, byte for byte | default | `1.0d-14` | Does an unchanged run repeat itself? |
   | `zr6ga2ni-q3-td` | `zr6ga2ni-q3-d`'s with its `tr2_ph` line changed | default | `1.0d-18` | Do the two mixings meet under the tighter test? |
   | `zr6ga2ni-q3-ta` | `zr6ga2ni-q3-a`'s with its `tr2_ph` line changed | `alpha_mix(1) = 0.3`, `nmix_ph = 8` | `1.0d-18` | The same question, from the other mixing |

   The tight runs set `tr2_ph = 1.0d-18`, ten thousand times tighter than `1.0d-14`; nothing else in their
   `ph.in` differs from the run they are set against. Each runs as the chain's `ph` step with 16 MPI processes,
   4 pools and one thread for each process, as the `-a` and `-d` runs did, with a time limit of **06:00:00**
   for the repeat and **14:00:00** for each tight run. A job stopped at its limit is not resumed; it is no evidence (item 2).
2. **Evidence.** A run is evidence only when its job ended `COMPLETED` and its folder passes these checks:
   the base's inputs, pseudopotentials, `package.json`, `CHAIN_MODE.txt`, `zr6ga2ni.dyn0`,
   `tmp/zr6ga2ni.a2Fsave` and `tmp/zr6ga2ni.save/data-file-schema.xml`, byte for byte (the other files of
   the ground state are not compared); the `ph.in` of item 1, byte for byte; a log of the job's `ph` step under `logs/`;
   the `.dyn3` file for the right q-vector; q-point 3's coupling files, each naming its q-vector; a `ph.out`
   that names the program that wrote it, starts `ph.x` once and the q-point once, gives its number of pieces
   once and lists that many, has every piece converged in this run and none kept from an earlier one, has no
   "No convergence" and has JOB DONE; the program, version, MPI processes, pools and threads for each process
   that `zr6ga2ni-q3-a` and `zr6ga2ni-q3-d` name; a `ph.out` that is not byte for byte that of
   `zr6ga2ni-q3-a`, of `zr6ga2ni-q3-d` or of another of the three runs; the "convergence threshold" this run
   was to ask for; as many pieces with iterations as the q-point lists; every piece's last `|ddv_scf|^2`
   printed and not above that threshold (`ph.x` prints three decimals, so a value just below the threshold
   can print as equal to it); and on every iteration the `alpha_mix` this run was to use. Where this list and `run_state()` in the script committed
   together with this section differ, that script applies. Any other end, a stall at the limit or a
   "No convergence" included, is **no evidence**.
3. **The comparisons.** Each is of two `zr6ga2ni.dyn3` files by the comparison tool's own reader: all 27
   modes (q-point 3 has no translations), the worst difference, and for the first two the limit: within
   **0.1 cm⁻¹** is within, and a difference equal to the limit counts as within it.
   - **The repeat:** `zr6ga2ni-q3-r` against `zr6ga2ni-q3-d`.
   - **The tight pair:** `zr6ga2ni-q3-td` against `zr6ga2ni-q3-ta`.
   - **With no limit on them:** `zr6ga2ni-q3-td` against `zr6ga2ni-q3-d`, and `zr6ga2ni-q3-ta` against
     `zr6ga2ni-q3-a`: how far each mixing moved when the test was tightened.
   - Before any of these, `zr6ga2ni-q3-a` and `zr6ga2ni-q3-d` are read again. Unless their worst difference
     still prints as **3.5823 cm⁻¹**, and their `ph.out` files name one program version, one number of MPI
     processes, one number of pools and one number of threads for each process, nothing is judged.
   - Two `.dyn3` files that are byte for byte the same count as within the limit here, and the line says
     so: a run that repeats exactly writes the same file. What ties a folder's outputs to its job is in
     item 2, and it is only this: `sacct` gives the job as `COMPLETED`, a log of that job is under `logs/`,
     and the `ph.out` is no copy of another folder's. That guards against a mistake, not against a folder
     edited on purpose. Each run's line gives the start time its `ph.out` prints, to set beside `sacct`'s.
4. **The four results.** A result is given only when all three runs are evidence. Each name says what was
   observed and no more. The reading beside it is an inference, with its label, and the lines `check` prints
   give the observation only.
   - **CLOSES AND REPEATS:** the tight pair is within the limit and so is the repeat. Reading [Likely then]:
     the stopping test at `1.0d-14` was the cause at this q-point.
   - **CLOSES, DOES NOT REPEAT:** the tight pair is within the limit and the repeat is not. Observed then: the
     two mixings agree at `1.0d-18`, and the one unchanged run at `1.0d-14` differs from the run it repeats
     by more than the limit. Reading [Speculative then]: either a run at `1.0d-14` does not reproduce itself
     to 0.1 cm⁻¹ here, or the shell, the node or the state of the machine differed between the two runs; one
     repeat cannot tell these apart (below). No run at `1.0d-18` is repeated, so this result does not show
     that the tighter test removes such a variation. It shows that two runs at `1.0d-18` under two mixings
     agree.
   - **DOES NOT CLOSE, REPEATS:** the tight pair is outside the limit and the repeat is within it. Observed
     then: the one unchanged run agrees with the run it repeats, and the two mixings still differ at
     `1.0d-18`. Reading [Speculative then]: the mixing changes the answer, or `1.0d-18` is itself still too
     loose here, or the tight runs vary from one run to the next, which nothing here repeats. This result
     does not tell these apart; the first things to read are the tight pair's difference beside the
     3.5823 cm⁻¹ of the earlier pair, and how far each tight run moved from its `1.0d-14` run.
   - **DOES NOT CLOSE, DOES NOT REPEAT:** both are outside. Observed then: the one unchanged run differs from
     the run it repeats by more than the limit, and the two mixings still differ at `1.0d-18`. Reading
     [Speculative then]: a frequency from a run made this way on Hazel cannot be read to 0.1 cm⁻¹ until the
     cause is found. It does not say which cause.
   - While any of the three is queued or running the result is "not yet". Once none is, a run that is not
     evidence makes the result "no evidence". A read that cannot be made (for example when `sacct` gives no
     single state, or the two earlier runs are not what they were) gives "cannot judge".
   - **No limit or rule is changed by any of the four.** The 0.1 cm⁻¹, rule 1, the candidate rule and the
     recipe for the benchmark stay as they are, and no λ is read. What follows each is the owner's to decide,
     with `decider` first where the section above requires it.
5. **No change after a result.** The runs, their settings, the limits and the names of the results are
   constants in the script, which has no option that changes them. A test
   (`test_the_rules_are_the_ones_written_down_before_the_runs`) checks them against the sentences of this
   subsection that state them, and holds two SHA-256 values: of this subsection, from its heading to the next
   heading of its level, with every run of spaces and line breaks counted as one space; and of the text of
   the file `scripts/hpc/threshold_check.py`, with each line ending read as a line feed. So no sentence here and no line of that script changes without
   a change to that test, which a commit shows. That is a guard against a change that goes unnoticed, not
   against one made on purpose: a commit that changes the text or the script together with its hash passes.
   It also does
   not cover the modules the script imports (`mixing_check.py`, `join_phonon_q_points.py`,
   `compare_phonon_runs.py`, `phonon_convergence_table.py` and `phonon_mode_table.py`) or the two that those
   import in turn (`phonon_chain_report.py` and `progress_page.py`). They make several of
   the checks of item 2 and hold the 0.1 cm⁻¹; the test checks that value, and nothing pins the rest of them.
   Nor does it cover the chain script, which `submit` runs and whose `ph` job `submit` compares with the one
   each run is to have before it sends anything ("The scripts", below).
   A limit, a run or what counts as evidence can be changed only by a new commit made before any of the three
   is submitted. If a fault of the script or of one of those modules is found after that, it is corrected by
   a commit that names the fault, and the record keeps what `check` printed before the correction beside
   what it prints after it.

**What this test can and cannot show.**
- It is one q-point of six. It says nothing direct about Γ or q-points 2, 4, 5 and 6.
- If it closes, two routes that end in the same place are strong evidence, not proof, that `1.0d-18` is
  tight enough at q-point 3 [Likely then]. It does not show which setting between `1.0d-14` and `1.0d-18`
  would be enough, what all six q-points would cost at it, or anything about λ.
- The two lines with no limit show how far each `1.0d-14` run stood from its own tighter run. If the tight
  pair closes, that is how far each was from the answer the two share.
- One repeat cannot measure a spread; it can only show whether one unchanged run came back within the limit.
  The repeat may run on another node than `zr6ga2ni-q3-d` did; `check` prints the node.
- Each job inherits the environment of the shell that `submit` is run from, less what `submit` withholds
  ("The scripts", below): the chain gives `sbatch` `--export=ALL`. The `-a` and `-d` jobs inherited theirs in
  the same way, and those shells were not recorded. So a repeat outside the limit cannot tell a run that
  does not reproduce itself from a shell that differed, and nothing here records the shell of the three
  runs either. The three jobs run without nine start-up variables of bash and without the functions that the
  shell exports, where the `-a` and `-d` jobs had whatever their shells held of these; `submit` prints the
  names of the ones it kept back.
- Whether `ph.x` can reach `1.0d-18` here is not known. The accuracy it asks of its linear solver tightens
  with the error (above), to about 1e-10 at the end. On aluminium one piece printed 7.277E-18 (the fixture
  above), so a value that low is within reach of its arithmetic there; that says nothing of this cell. A run
  that stalls gives no evidence; the convergence table of its `ph.out` (below) then shows how low each piece
  got.
- No test stands behind the 0.1 cm⁻¹ at this q-point; it is carried over, as before.

**Predictions [Speculative].**

| Outcome | Chance |
| --- | --- |
| No evidence from at least one run (a tight run stalling, most likely) | 30% |
| CLOSES AND REPEATS | 43% |
| CLOSES, DOES NOT REPEAT | 3% |
| DOES NOT CLOSE, REPEATS | 20% |
| DOES NOT CLOSE, DOES NOT REPEAT | 4% |

**Time [Speculative].** The repeat has the input of `zr6ga2ni-q3-d`, which took 03:09:53: about 3 to 3.5
hours, on the basis of that one run. For the tight runs there is no timed basis. `zr6ga2ni-q3-d` took 185
iterations and 11243.5 s to its last piece and `zr6ga2ni-q3-a` 174 iterations and 10160.5 s, about a minute
an iteration. How fast the error falls from one iteration to the next has not been read, and later
iterations cost more because the linear solver is asked for more. Taking 1.3 to 2.5 times the `1.0d-14`
times gives about 4 to 8 hours each. Step 2 below prints each piece's first and last error and its
iterations, from which the fall per iteration can be read before anything is submitted; if that shows the
tight runs cannot end inside 14:00:00, the limit is changed by a new commit first (item 5), after
`decider`.

**Space.** Each new folder starts as a copy of the base's `tmp/` without `_ph0` (5.5G and 272 files, from the
read recorded in the section above), and `ph.x` then writes its own `_ph0`, whose size and file count for a
finished q-point have not been read; step 2 below reads them. Three copies are about 16.5 GB and 816 files
before `_ph0`. That section's `quota_display` read showed 1.658 TB of 20.00 TB and 471,210 of 1,000,000 files
in use, before the two `-d` folders were made; step 2 reads it again.

### Where this goes beyond what the owner chose

Each of these is the main session's choice. The owner's "as many new scripts" is read as covering the helper
tools; the owner has not been asked about the rest.

- **The time limits,** 06:00:00 and 14:00:00.
- **The value `1.0d-18`,** put to the owner as "10,000-times tighter".
- **What counts as evidence, the comparisons and the 0.1 cm⁻¹** (items 2 and 3), the names of the four
  results and what the section says each means.
- **A repeat that is byte for byte the same counts as within the limit,** where `mixing_check.py` gave
  "cannot judge" for a rerun that was byte for byte the `-a` folder's.
- **The script refuses** unless the `ph.in` of `zr6ga2ni-q3-a` and of `zr6ga2ni-q3-d` are exactly the base's
  with the edits recorded for them, and it cancels the `q2r`, `matdyn` and `report` jobs that the chain
  queues behind each `ph` job, as `mixing_check.py` does.
- **What `submit` withholds, refuses, compares and leaves behind:** it keeps from the chain the fourteen
  settings that the chain reads from its environment, nine variables that bash takes in when it starts a
  script and the functions the shell exports, and passes on the rest of the shell it is run from; it refuses
  while the shell sets a variable that `sbatch` reads as an option of a job, and names the other `SLURM_`
  variables it passes on;
  before anything is sent it compares the `ph` job that the chain's own dry run would send with the one each
  run is to have, and refuses on any difference; and a `.submitting` file, which it creates beside a folder
  before it sends that folder's jobs, is left when a `submit` does not end cleanly and stops the next one ("The scripts", "If submit
  names variables that sbatch reads" and "If a submit is cut off", below).
- **The pin of the script, and how a fault found after submission is corrected** (item 5).
- **`decider` after step 2,** and not before the rules were written.
- **The three helper tools** below.
- **A setting for every test of the repository:** `pyproject.toml` now tells pytest to remove the folder of a
  test that passes when that test ends ("Tests", below).
- **The wider time estimate** than the one the owner was told.
- `scripts/hpc/mixing_check.py`, the script of the rules above, is not changed.

### The scripts

**`scripts/hpc/threshold_check.py`** has three steps: `prepare` makes the three folders, `submit` sends the
three `ph` jobs (`--dry-run` shows them and sends nothing), and `check` reads the jobs and applies the rules
above (`--modes` adds the mode-by-mode tables of the repeat and of the tight pair). It runs on the login node
and does no calculation. Its docstring lists what each step checks and each exit status. The verdict of
`check` is its last line, which begins `RESULT:`, together with the status: 0 CLOSES AND REPEATS, 1 CLOSES,
DOES NOT REPEAT, 4 DOES NOT CLOSE (the line says whether the repeat held), 2 cannot judge, 3 not yet, 5 no
evidence, 6 the tool itself failed. A run with no `RESULT:` line gives no verdict, whatever its status.

`submit` gives the chain `CHAIN_MODE=full`, `START_AT=ph`, `NK=4`, `LAUNCHER="mpirun -np 16"`, `OMP_THREADS=1`
and the run's time limit as `PH_TIME`. It keeps from the chain every one of the fourteen settings that the
chain reads from its environment, whatever the shell it is run from holds for them (a test compares the
script's list of them with the chain script). It also keeps back nine variables that bash takes in from its
environment when it starts a script, and the functions that the shell exports (`BASH_FUNC_…`). `BASH_ENV`
names a file that bash runs before the script, which could set any of the fourteen again; `SHELLOPTS` and
`BASHOPTS` switch shell options on; `POSIXLY_CORRECT` and `POSIX_PEDANTIC` switch POSIX mode on;
`BASH_COMPAT` sets the version of bash whose behaviour the script gets; `CDPATH` changes where a `cd` to a
relative path goes, and makes it print the folder; `FUNCNEST` limits how deep one function may call another;
`TMOUT` is a time limit on `read`; and an exported function stands in for any command of its name. `submit`
prints the names, not the values, of those of the nine and of the functions that the shell sets; the
fourteen settings it keeps back without a line. The rest of the shell's environment is passed on as it
stands, `PATH` and `LD_PRELOAD` with it, and each job inherits it, because the chain gives `sbatch`
`--export=ALL,OMP_NUM_THREADS=1`; the shell that submitted the earlier reruns was not recorded, so there is
nothing to set it against.

The fourth version of this commit kept back six of the nine, a list written partly from memory. A review of
that version found two more by running them: with `FUNCNEST=1` the chain's own check of `la2F`, which calls
one function from another, no longer stopped a copy whose `scf.in` sets it, and the dry run's `sbatch` lines
were the same (the reviewer's run, not repeated here; for these three runs `submit` compares the input files
with the base's byte for byte before it runs the chain), and `POSIX_PEDANTIC` switched POSIX mode on as
`POSIXLY_CORRECT` does. The list was then made again from bash itself: the 40 names of the table
`special_vars` in `variables.c` of bash 5.2.21 (the source in Ubuntu's archive; the version this container
runs), the 53 names under "The following variables are used by the shell" in its manual page, and
`SHELLOPTS`, `BASHOPTS`, `POSIX_PEDANTIC`, `BASH_ARGV0` and `BASH_LOADABLES_PATH`: 67 names in all, and an
exported function. Each was set in turn for two small scripts, and what they printed was set against a run
with none of them; two such plain runs printed the same. The scripts expand globs, `cd` to a relative path,
write over a file, call one function from another, read a here-document, use `getopts`, compare two
strings, split a string into words, look a command up on `PATH` and run it, and `read` and `select` from a
pipe that takes two seconds. Twelve names and the function changed what was printed: the nine above; `PATH`
and `HOME`, which are passed on because the chain and the jobs need them; and `LC_ALL`, where bash only
warned that the locale is not installed, so what a locale changes could not be tried here (this container
has the C locales only) and the locale variables are passed on. The other 55 changed nothing there, `ENV`,
`GLOBIGNORE`, `IFS`, `EXECIGNORE`, `OPTIND` and `TMPDIR` among them, and are passed on. `TMOUT` cut short a
`read` from the slow pipe; the chain's one `read` reads a file. The two scripts are not kept in the
repository. So the nine and the function are what one version of bash did to two small scripts, not a list
of everything that can change what a shell script does.

**If submit names variables that sbatch reads.** While the shell sets any variable that begins `SBATCH_`, or
`SLURM_CLUSTERS` or `SLURM_HINT`, `submit` refuses with status 1 before it runs the chain or its dry run, with
`--dry-run` as well, and names them without their values. `sbatch` reads each of these as an option of every job it is given:
`SBATCH_ARRAY_INX` as `--array`, `SBATCH_MEM_PER_NODE` as `--mem`, `SBATCH_PARTITION` as `--partition`, and
the last two as `--clusters` and `--hint`. An option on its command line comes before them, and the chain
gives the `ph` job no `--array` and no `--mem`, so those two would take effect. (This is from "INPUT
ENVIRONMENT VARIABLES" in the manual page of `sbatch` in Slurm 23.11, read in Slurm's repository on GitHub
on 2026-12-15; Hazel's Slurm version has not been read.) The chain's dry run prints its own command line and
none of these, so the comparison below could not see what they change. A review of the third version of this
commit found this; that version printed their names and passed them on. If `submit` refuses in this way, do
not `unset` them at once: whether the `-a` and `-d` jobs were submitted from a shell that set the same
variables is not recorded, and a repeat that leaves out an option the earlier run had is not an unchanged
repeat. Paste the line in chat; what the two earlier jobs were given can then be read with `sacct` and set
beside the variables. The other `SLURM_` variables that the same part of the page lists (`SLURM_CONF`,
`SLURM_DEBUG_FLAGS`, `SLURM_EXIT_ERROR`, `SLURM_STEP_KILLED_MSG_NODE_ID` and `SLURM_UMASK`) are not given
there as options of a job and are passed on, as are the variables that Slurm sets inside a job. So `submit`
is run from the login prompt and not from inside a job. It names every `SLURM_` variable that the shell sets
in a `note:` line of its own, without the values. `SLURM_CONF` is the one to look for there: the page gives
it as "The location of the Slurm configuration file", so a shell that points it at another file could
change what `sbatch` gives a job, and neither the dry run nor this tool would show that. A review of the
fourth version of this commit raised it, with the label [Likely]; that version passed it on without a line.
It is named and not refused, because whether Hazel sets it in every login shell has not been read, and if
it does, a refusal would stop every submit. What `sbatch` does when it names another file was not tried.

**Before anything is sent,** `submit` runs the chain's own dry run (`DRY_RUN=1`) on each of the three
folders, with the command and the environment that the real run will have, and reads the `sbatch` lines it
prints. It refuses, and sends nothing, unless the jobs are `ph`, `q2r`, `matdyn` and `report` in that order
and the `ph` job has exactly these twelve options: `--parsable`, the job name `rtsc-zr6ga2ni-ph`,
`--partition=compute`, `--qos=normal`, `--nodes=1`, `--ntasks=16`, the run's time limit, the run folder as
`--chdir`, `--export=ALL,OMP_NUM_THREADS=1`, the two log files, and `--wrap="mpirun -np 16 ph.x -nk 4 -in
ph.in > ph.out"`. Another option (`--mem`, a dependency) or one given twice is a difference too. A dry run
that fails also stops the submit. This compares what the dry run prints, and no more than that: another
`sbatch`, `mpirun` or `ph.x` earlier on `PATH` would not show there; what `sbatch` adds from its
configuration (the site's, or the file that `SLURM_CONF` names) is not printed; and nothing compares the options of the three jobs behind
`ph`, which are cancelled. The dry run is the chain script run by bash with the shell's `PATH`, so a program
that stands on `PATH` under the name of a command the chain calls could send a job in a dry run as well. (A
review of the third version of this commit did that with an exported function, which that version passed
on: the dry run called `sbatch`. Functions are now kept back.) The dry runs of all three come first and the
real runs follow; a chain script or a `chain.conf` changed between the two would not be seen, and by the
time of the real run each dry run has written its folder's `run/logs/staging-manifest.txt`.

**If a submit is cut off.** This covers a `submit` that fails as well, and two that are started at about the
same time. Before `submit` runs the chain for real on a folder it creates `<folder>.submitting` beside it,
with one line that names the machine, the process number and a random mark of that `submit`. It
creates the file and does not write over one that is there: if the file is there by then, or if `<folder>.ids` has appeared
since `submit` looked for it, it stops with status 3, having sent nothing for that folder, and says which `ph`
jobs it had submitted before that. Two `submit` commands started together both find no such file at first.
A review of the third version of this commit started two at once against the stand-ins, and the repeat's
`ph` job was sent twice: that version wrote the file where this one creates it. That only one of the two
goes on rests on the file system refusing to create a file that exists, which has not been tried on Hazel's.
It creates `<folder>.ids` in the same way, as soon as the chain has printed a `ph` job number,
and writes it again with each later line. Once it has started the chain, it removes the `.submitting` file only when five things hold: the chain
ended with status 0; it printed its `ph` job number; `scancel` did not fail; `<folder>.ids` is the file this
`submit` created; and the `.submitting` file still holds the line this `submit` wrote into it and no more
(it is read as text, so a copy of that line with other line endings counts as the same). When the
chain is killed, ends with another status whether or not it had printed a `ph` job number, or ends with
status 0 and printed none, and when `scancel` fails, the file is left. If someone had removed it meanwhile,
`submit` creates it again; if it holds anything but what this `submit` wrote into it, `submit` adds a line to
it, so that no other `submit` takes the file for its own and removes it. After Ctrl-C or a dropped login it
stays as it was, with nothing added, since `submit` itself has ended.
The reason is that `sbatch` can have taken a job whose number the chain never printed. The chain reads each
number as `$(sbatch …)` under `set -e`, so an `sbatch` that takes a job and then ends with a status other
than 0 ends the chain with no line for that job. A review of the second version of this commit made the
stand-in for `sbatch` do that, and the script of that version then removed the file and a second `submit`
sent `ph` again (F43 in `AGENTS.md`). Whether Hazel's `sbatch` ever does that has not been tried. Before the
chain is started, `submit` removes the file it has just created in two cases, in each of which it has sent
nothing for that folder: `<folder>.ids` has appeared since it looked, or the chain cannot be started at all.

A review of the fourth version of this commit removed the `.submitting` file by hand while the `submit` that
had created it was still inside `sbatch`, and then started a second `submit`, which found neither file and
sent the repeat's `ph` job as well. In that version the second wrote its `<folder>.ids` over the first's, so
the first's job number ended in no file, and a `submit` removed whichever `.submitting` file was there when it
finished, another's included, so none was left. Nothing here prevents the second send: a `submit` that finds no `.submitting`
and no `.ids` file cannot know that another is at work. What the script does now is keep both numbers and
leave a file. Whichever of the two comes second to `<folder>.ids` does not write over it: it writes its own
`ph` job's number into the `.submitting` file (the one place where `submit` writes over that file), says
that the job is in no `.ids` file, gives the `scancel` command for it, and ends with status 3. If `scancel`
or the chain has failed as well, the `FAILED:` line is that failure's: it lists the `ph` job among those
submitted and gives no `scancel` command for it, and the `.submitting` file is what says that the job is in
no `.ids` file. A `submit`
that finds anything but its own line in the `.submitting` file when it comes to remove it leaves the file,
says that the run may have been sent twice and that its own `ph` job is the one in `<folder>.ids`, and ends
with status 3. A file that is simply gone by then, with `<folder>.ids` this `submit`'s own, is noted in a line
and is no fault: by the order in which each `submit` creates and reads the two files, a second one that had
sent the run would have come first to the `.ids` file or would still have a `.submitting` file of its own
there. That was reasoned from the code and tried on the cases the tests list, not on every order of events.

A review of the fifth version, made on the working tree before it was committed, found no order that
defeats the sentence above, and found another, on the path of a failure. It
held two such submits inside `sbatch`, the first with its file removed by hand and the second with its own
file in that place, and made the first one's `sbatch` take a job and end with status 1. The first found a
file there, left it as it was and failed; the second then ended well and removed the file as its own. So a
`ph` job that no file named was queued, no `.submitting` file was left, and a third `submit` went on. Now a
`submit` that fails adds a line to a file that is not its own, and a `submit` removes the file only if it
holds that submit's line and no more, so the second fails as well and the file stays, with both lines. Two
gaps are not closed. Between the moment a `submit` reads the file and the moment it removes it, a line that
another adds is lost with the file, and so is what another writes over it at a second send, with the number
of a `ph` job that is then in no file but in that submit's own `FAILED:` line (a review of this version, made
on the working tree, found the second case by reading the code; it was not reproduced, since the two steps
are a few lines of Python apart). And nothing adds a line after Ctrl-C or a dropped login: if another
submit's file stood in the place of the interrupted one's by then, that other removes it when it ends well.
Each of these, like the cases above, needs a `.submitting` file removed by hand while its `submit` is at
work.

So before a `.submitting` file is removed by hand, the `submit` that created it must have ended. The
refusal that names the file quotes its first line and says how many more lines it has (each line is from one
`submit`; `cat` shows them). On the machine that the first line names, `ps -p` with the process number it
names prints a process under its header only while that `submit` is running (seen here with `ps` of procps;
not tried on Hazel).
(`sbatch --parsable` prints the job number, a semicolon and a cluster's name where Slurm names a cluster, by
the same manual page; on 2026-12-14 the chain printed plain numbers on Hazel, since `mixing_check.py` records
and cancels only job numbers that are all digits, and it did both.)
A `.submitting` file means that another `submit` is at work at that moment, or, if none is, that jobs of
that folder may be queued which the tool did not record
or did not cancel. While one is there `submit` refuses for all three folders and sends nothing. By hand, then: first see that no `submit` is still at work (the line above); `squeue -u $USER -o "%.10i %.24j %.8T %Z"` lists the jobs with the folder
each runs in; cancel every `q2r`, `matdyn` and `report` job of that folder; if `<folder>.ids` names a `ph`
job, that job is recorded and stays, and every other `ph` job of that folder is cancelled (a `.submitting`
file whose line begins "the submit of" names one that a second `submit` sent, and a line that begins "left
by the submit of" is from one that failed beside another's file and names no job); if it names none, cancel any
`ph` job of that folder; then remove the `.submitting` file. A folder whose `ph` job was cancelled after it had started holds `run/tmp/_ph0` or
`run/ph.out`, which `submit` refuses: remove the folder and its `.ids` file and run `prepare` again. None of
this has been tried on Hazel. That `%Z` prints the job's working directory is from the manual page of
`squeue` in Slurm 23.11, read in Slurm's repository on GitHub on 2026-12-15, and not from a run on Hazel,
whose Slurm version has not been read.

**Three tools that read and give no verdict.** They replace the one-off commands of "Reads after the result":

- `scripts/hpc/phonon_convergence_table.py <ph.out> …` prints, for each piece of a `ph.x` run, its modes,
  iterations, seconds, and first, last and lowest `|ddv_scf|^2`, with the threshold asked for, the FFT grid
  and each `alpha_mix` with its count of iterations. It prints no frequency.
- `scripts/phonon_mode_table.py <first>.dynN <second>.dynN` lists two runs' frequencies of one q-point side
  by side with how far each moved. It prints frequencies, so for a candidate its output is a result and stays
  where AGENTS.md keeps such results.
- `scripts/hpc/compare_run_setup.py <first folder> <second folder>` lists what differs between two run
  folders besides their results: the settings of `ph.in`, the other inputs and pseudopotentials, the
  ground-state files (the wavefunctions by size, or by SHA-256 with `--hash-all`), how `ph.x` ran, and, where
  `sacct` and `sinfo` are on `PATH`, the jobs and nodes. It reads no frequency and no coupling value.

**Tests.** `tests/test_threshold_check.py` (173 tests as pytest counts them, each case of a test that runs
on several cases counted once) builds the benchmark's folders as they stand on Hazel after the reruns of
2026-12-14, with made-up frequencies and stand-ins for `sbatch`, `scancel` and `sacct`, and runs the real
chain script in them. The made-up files have 6 modes, not 27. Among other cases it covers: each of the four
results with its exit status; a difference equal to the limit; a repeat that writes the same file; "not yet"
for a job that is pending, running or completing; 29 ways in which a run gives no evidence, among them a
`ph.out` copied from another folder, four threads for each process, two pools, a last error just above the
threshold in every piece or in one, a tighter threshold than the run was to ask for, and a second mixing
beside the run's own; a last error that prints as the threshold itself, which is evidence; the two earlier
runs changed since; a `sacct` that fails, prints nothing or prints two lines; a second `submit` that sends
nothing; a chain that stops after the `ph` job; a failed `scancel`; an `sbatch` that takes a job and then
ends with a status other than 0, for the `ph` job and for the job behind it; a chain that fails and names no
`ph` job; a `submit` cut off by a kill signal as `sbatch` returns the `ph` job, and by the interrupt of
Ctrl-C once the `ph` job is recorded; a chain killed under `submit`; a chain that cannot be started; a chain
that ends with status 0 and names no `ph` job; a `.submitting` file beside any of the three folders; another
submit's `.submitting` file or `.ids` file that appears while this one makes its dry runs, at the first folder
and at the second (four cases; the stand-in for the other submit is a line added to the chain script, so
they do not depend on timing); two submits started at the same moment as two processes, which send three
`ph` jobs between them whichever is first; a `.submitting` file removed by hand while the chain runs, which
is noted; the same with another submit's file put in its place, and with another submit's `.ids` file there
first (with `scancel` working and failing), where nothing of the other's is written over or removed and the
`ph` job's number is kept; a failure after the file was removed (an `sbatch` that fails, a `scancel` that
fails), where the file is there again; the same two failures with another submit's file in its place, where a
line is added to that file, and one with a folder in its place; the case of the review of the fourth version
as two processes, the first held inside `sbatch` until the second has finished; the case of the review of the
fifth as two processes, both held inside `sbatch`; a refusal that quotes the first line of a file of two and
says that there is one more; a copy
cut short; a `ph.in` that does not read back as written; what the chain is given when the shell already holds
each of its fourteen settings, and that the script's list of them is what the chain script reads; a
`BASH_ENV` file that would set three of them (the pools, the time limit and `DRY_RUN`), which is not run, in
a dry run and in a real submit; a chain changed in seven ways (two pools, another time limit, a memory limit, four threads, another
launcher, a start at the ground state, a local run), each refused before anything is sent, in a dry run and
in a real submit; the comparison of the `ph` job's options one by one; a real submit whose dry run fails; a
shell that sets a variable which `sbatch` reads as an option (four cases, each in a dry run and in a real
submit), and three other `SLURM_` variables, which are named in a line and not refused, in a dry run and in
a real submit; a shell that sets none of these, which gets no `note:` line; each of the nine start-up variables and an
exported function (ten cases, each in a dry run and in a real submit), where the chain script and the
stand-ins for `sbatch` and `scancel` record the environment they are given and none holds the name; an
exported function under the name of a command the chain calls, which would call `sbatch` in the dry run and
does not; that the two paragraphs which the script's messages cite are in this section; and that `check`
changes nothing on disk and reads no coupling value. One test holds the rules' own sentences and the two SHA-256 values of item 5. The three
helper tools have `tests/test_phonon_convergence_table.py` (13 tests, several of them on two real aluminium
outputs of `ph.x` 7.6), `tests/test_phonon_mode_table.py` (11) and `tests/test_compare_run_setup.py` (25).

These tests build their folders by running the real staging, which copies the repository's 26 pseudopotential
files into every run folder, so one test's folders came to 57 MB here (`du -sm`). A run of
`tests/test_threshold_check.py`, `tests/test_mixing_check.py` and `tests/test_compare_run_setup.py` that kept
every test's folder (246 tests) left 11,832 MB in pytest's temporary folder, and pytest by default keeps the
folders of its last three runs; in this container they had reached 28 GB before anyone looked (F43).
`pyproject.toml` now sets `tmp_path_retention_policy = "failed"`, so that pytest removes the folder of a test
that passes when that test ends. `tests/test_collection_scope.py` has a test of that, and one that shows the
folder kept when the setting is taken out. The folder of a test whose own body fails is still kept. That of a
test which fails in a fixture, before its body or after it, is removed as well (pytest 9.1.1; a review of
the fifth version read the first case in pytest's source and a review of this version named the second, and
a trial of three tests here showed both), so what a failing fixture built is not there
to look at afterwards unless the run is given `-o tmp_path_retention_policy=all`. No test here holds pytest
to that. The setting applies to
every test of the repository, and this is the first `[tool.pytest.ini_options]` table in `pyproject.toml`.

A mutation check of `threshold_check.py` (92 small changes to the script, one at a time, on a copy of the
tree, with `__pycache__` deleted and `python3 -B`, and without the test that reads this section) found 15
changes that no test caught: the base's `pp/` and `tmp/` not required; the `ph.in` not read back; a folder
holding `_ph0` and no `ph.out` not refused; `CHAIN_MODE=smoke` given to the chain; a `DRY_RUN` and a `LOCAL`
of the shell passed on; a failed dry run ignored; two `sacct` lines accepted; `sacct`'s exit status ignored;
an `.ids` file with no `ph` job; `zr6ga2ni.dyn0` not compared; a log of any job accepted; a log of any step
accepted; the count of pieces not compared; and a missing folder not treated as a usage error. Of the 15,
`CHAIN_MODE=smoke` changes nothing the chain does as it stands when it resumes at `ph` with `PH_TIME` set and
no `PRECHECK_FAILED.txt`; the other 14 were checks or safeguards that could have been taken out unseen. A
test was added for each of the 15. Run again after that, each of the 92 changes makes a test fail. That shows
the tests see the code that exists, and not that no check is missing.

A review of the first version of this commit, which was not pushed, then found checks that were missing (F43
in `AGENTS.md` lists them): what "If a submit is cut off" and the lines on the shell's settings above
describe, and in `check` the threads, the copied `ph.out` and the comparison of a last error that prints as
the threshold. After those changes the list was brought up to the changed script and extended to 123 changes.
Its first run on that script was void: the control, which runs the tests on the unchanged script, failed,
because the harness runs detached, where the interrupt signal is ignored, and the test that sends the script
an interrupt inherited that. The test now sets the signal as a terminal has it. Run again, the control passed
and 4 of the 123 changes were caught by no test: a chain that ends with status 0 and names no `ph` job not
treated as a failure; only the lowest of the pieces' last errors compared with the threshold; the chain's own
lines not shown; and a `ph.out` copied from `zr6ga2ni-q3-a` accepted. The first of these showed a case that
the script handled wrongly: it removed the `.submitting` file although it had read no job number ("If a
submit is cut off" above has the change). A test was added for each of the four, and three changes for the
new lines were added to the list. Run a third time, on the script and the tests of the second version of
this commit, the control passed and each of the 126 changes made a test fail.

Two reviews of the second version, two of the third and two of the fourth then found more that was missing or wrong (F43 lists
it), and none of it was a change to code that existed, so no run of this check could have shown it. For the
third version the list was rebuilt, with 157 changes. On that version's script the control passed, 156 of
the changes made a test fail and one did not: a value given to `--parsable` and accepted in the comparison of
the `ph` job's options, which a case of the option-by-option test now covers. For the fourth version the list
was brought up to 181 changes; its run was cut off after 70 of them, each of which had made a test fail, when
this container restarted, and it was not started again, because a review of that version had by then led to
the changes of the fifth. For the fifth version the list was brought up to 214 changes. Its first start was
stopped after 12 results, when the folders that its test runs left had taken 12 GB of this container's disk;
its second, with those folders removed after each run, was stopped after 47, each of which had made a test
fail, when the review of that version led to the change that "If a submit is cut off" describes. For the
script and the tests as committed here, the sixth version, the list was brought up to the changed lines and
extended to 224 changes. A run in the same way as before was stopped at 64 results, each of which had made a
test fail, because at the rate of its last results it had more than an hour to go; 17 of the 64 it had taken
over from a run of the new and rewritten changes alone, made just before on the same script. The harness was
then changed. Each change is first run against the test function that caught it in an earlier run, and then
against functions that caught the changes listed beside it, up to six functions in all, each function run
alone; every such function is first run alone on the unchanged script, as its control; and a change that none
of them catches is run against the whole test file, whose control is a run of the whole file on the unchanged
script. The first start of the changed harness tried only the first of those functions before the whole file;
it was stopped at 124 results, each of which had made a test fail, to add the others, and the run went on from
those 124. On the script as committed, with the controls passed, 221 of the 224 changes then made a test fail
and 3 did not. Each of the three removed the `.submitting` file just before the script deals with a chain that
was killed, with one that failed after its `ph` job was taken, or with one that ended well and named no `ph`
job. Since the fifth version the script makes a file again after such a failure, with another line in it, and
the three tests concerned asked only whether a file was there. Each of them now requires the line that the
submit first wrote. Run again from the start on the script and the tests as committed, the controls passed
(the whole file, and 54 functions each run alone) and each of the 224 changes made a test fail, 223 of them in
a function run alone and 1 in the whole file. A function run alone that fails counts as catching its change
whatever made it fail, and its control is one run on the unchanged script, so a test that fails now and then
would count as well; the tests that start two processes were not run repeatedly to rule that out. Of the 224
changes, 199 alter one line of the script, 3 alter several and 22 add or remove lines. Every run of this check
left out the test that reads this section. As before, the check shows that the tests see the code that exists,
and not that no check is missing: each review of the first five versions found a check or a case that was
missing. No mutation check was made of the three helper tools.

**Not tested:** anything on Hazel, the comparison before a submit included: it has run on the real chain
script with stand-ins for Slurm's commands only. Whether Hazel's `sbatch` can take a job and end with a
status other than 0 is not known; the stand-in does it. Which bash Hazel has, and so whether its exported
functions carry names that begin `BASH_FUNC_` as they do in bash 5.2 here, and whether the nine start-up
variables do there what they did here, has not been read. What a `SLURM_CONF` that names another file does
to `sbatch` was not tried anywhere. Whether Hazel's file system refuses to create a
file that exists, on which the stop for two submits at once rests, has not been tried; here it was tried on
this container's disk only. Which variables Hazel's `sbatch` reads has not been read from its own manual
page. A dropped login
sends `submit` a hang-up signal, which was not tried. The
tests cut `submit` off with a kill signal and with an interrupt sent to the tool alone, where Ctrl-C at a
terminal also reaches the chain and `sbatch`; and they kill the chain under it. Each of these shows that the
`.submitting` file stays and that a second `submit` sends nothing. None shows what the real `sbatch` does
when it is interrupted. The stand-in for `sacct` prints what `sacct -X -n -P` is taken to print for
`--format=State,Elapsed,NodeList` (three fields with `|` between them); `mixing_check.py` read the first two
that way on Hazel on 2026-12-14 and 15, and the third field has not been read there. `compare_run_setup.py`
asks `sinfo` what the owner's command of 2026-12-15 asked, and has not been run on Hazel.

**Not compared or recorded by the tool:** two more things that a job takes from the shell it is submitted
from, both raised by the review of the fifth version. The first is the shell's resource limits (`ulimit`).
The manual page of `slurm.conf` in Slurm 23.11 says, under `PropagateResourceLimits`: "If neither
PropagateResourceLimits or PropagateResourceLimitsExcept are configured and the "--propagate" option is not
specified, then the default action is to propagate all limits" (read in Slurm's repository on GitHub on
2026-12-16; Hazel's configuration has not been read, and the chain gives `sbatch` no `--propagate`). The
second is the variables from which maths and MPI libraries take their settings (`MKL_NUM_THREADS`,
`OPENBLAS_NUM_THREADS` and those that begin `OMPI_` or `I_MPI_`, for example), which are passed on with the
rest of the shell; `check` compares only the one line of threads that `ph.x` prints. The chain's dry run
shows neither. Step 4 below has a command that prints both, to paste before step 5, so that what the three
jobs were given is on record; what the `-a` and `-d` jobs were given was not recorded. The review suggested
that `submit` write both into each run's folder. That was not done: one `submit` sends all three jobs from
one shell, so the three are given the same limits and variables, and a paste records them as well as a file
would, provided step 5 is run from the shell that printed them.

### The commands for Hazel

For the Hazel login prompt (not a shell inside a job), in `bash`, after the `PATH` line of "First Hazel day" and, with `GROUP` set to
the project's group on Hazel (its name is not written in this repository), `export WORK=/share/$GROUP/$USER`.
None has been run on Hazel. The commands of steps 2 to 6 were run here as written on a made-up stand-in: the
folders of the tests, with the two earlier runs' `ph.out` written with an `alpha_mix` on each iteration as
the real ones have, with stand-ins for `sbatch`, `scancel` and `sacct`, and without `sinfo`, `squeue` and
`quota_display`, which this container does not have. Step 1 was not run there. What each step below says to
expect is what was printed there, with these exceptions, which come from the Hazel reads above and from the
code: the paths and the numbers (iterations, job numbers, 27 modes where the stand-in has 6); the `where:`
line of step 2, which read `not looked up (sinfo not on PATH)` there; the job listing of step 6, where the
stand-in for `sacct` printed nothing; and whatever the real `sacct`, `sinfo`, `squeue` and `quota_display`
print.

**1. The clone** (it was at `ae2624b`). First what it holds now, which changes nothing:

```bash
cd $WORK/RT-SuperConductor && git status --short --branch -- scripts | head -n 20
```

It prints the branch and then only what has changed under `scripts/`. If the first line does not name
`claude/practical-tesla-ctf6oq`, or any line follows it, stop there. Otherwise this moves the clone forward
or does nothing:

```bash
cd $WORK/RT-SuperConductor && git fetch origin claude/practical-tesla-ctf6oq && git merge --ff-only FETCH_HEAD; echo "rc=$?"; git log -1 --oneline; ls scripts/hpc/threshold_check.py
```

**2. Three reads, before anything is made.** They change nothing and print no frequency. The first prints, for
each of the two earlier runs, the threshold asked for, the FFT grid, a line for each of its 18 pieces and a
line of totals. From the reads above, the line of totals should end `alpha_mix 0.300 on 174 iterations; JOB
DONE` for `zr6ga2ni-q3-a` and `alpha_mix 0.700 on 185 iterations; JOB DONE` for `zr6ga2ni-q3-d`; then `rc=0`:

```bash
cd $WORK/RT-SuperConductor && r=$WORK/rtsc && python3 scripts/hpc/phonon_convergence_table.py $r/zr6ga2ni-q3-a/run/ph.out $r/zr6ga2ni-q3-d/run/ph.out; echo "rc=$?"
```

The second compares the two folders' setup, the wavefunction files by SHA-256 this time (`--hash-all` reads
every byte of them, about 11 GB in all, on the login node). Its last line should read `DIFFERENCES: ph.in, how
ph.x ran`: the two mixing lines, and the `alpha_mix` that followed from them. The line that begins `where:`
should say `different nodes; sinfo prints the same for them`, as the read of 2026-12-15 found. If the last
line also names `other inputs`, `ground state` or `where`, stop there: that would be a difference between the
two runs that nothing above has seen:

```bash
cd $WORK/RT-SuperConductor && r=$WORK/rtsc && python3 scripts/hpc/compare_run_setup.py --hash-all $r/zr6ga2ni-q3-a $r/zr6ga2ni-q3-d; echo "rc=$?"
```

The third reads how much a finished q-point 3 leaves in `_ph0`, and what is left of the allowance:

```bash
du -sh $WORK/rtsc/zr6ga2ni-q3-d/run/tmp/_ph0; find $WORK/rtsc/zr6ga2ni-q3-d/run/tmp/_ph0 -type f | wc -l; quota_display
```

Steps 3 to 6 wait for `decider` (above), which is given what these three reads print.

**3. Make the three folders.** It copies about 16.5 GB on the login node; how long that takes there has not
been timed. It should print the three lines below, with the full path in place of `…`, and `rc=0`. A line
that begins `refusing:` says why, and nothing was created:

```
r: made …/zr6ga2ni-q3-r (tr2_ph = 1.0d-14, default mixing)
td: made …/zr6ga2ni-q3-td (tr2_ph = 1.0d-18, default mixing)
ta: made …/zr6ga2ni-q3-ta (tr2_ph = 1.0d-18, alpha_mix(1) = 0.3, nmix_ph = 8)
```

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/threshold_check.py prepare $WORK/rtsc; echo "rc=$?"
```

Then each new `ph.in` against the run it is set against. Under `== r against d` nothing should be shown;
under `== td against d` and under `== ta against a`, one changed line each, `tr2_ph   = 1.0d-14` to
`tr2_ph   = 1.0d-18`, and nothing else. (`diff` ends with status 1 when two files differ, so no status is
printed here.)

```bash
cd $WORK/rtsc && for k in r td; do echo "== $k against d"; diff zr6ga2ni-q3-d/run/ph.in zr6ga2ni-q3-$k/run/ph.in; done; echo "== ta against a"; diff zr6ga2ni-q3-a/run/ph.in zr6ga2ni-q3-ta/run/ph.in
```

**4. The dry run.** For each of `r`, `td` and `ta` it should print, in this order: a line `== r: …, time
limit 06:00:00` (`14:00:00` for `td` and `ta`); "resuming at ph"; `staged OK`; two `skipped` lines; one
`sbatch` line with `--job-name=rtsc-zr6ga2ni-ph`, `--ntasks=16`, that time limit, `OMP_NUM_THREADS=1`, no
`--mem`, and `--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"`; and four `dry-` lines. At the end,
`rc=0`. By then the tool has compared each `ph` job's options itself ("The scripts", above). A line that
begins `refusing:` or `FAILED:`, with `rc=1` or `rc=3`, says what differed or what failed: stop there, and
do not run step 5.

Before the first `==` line there can be one or two lines that begin `note: the shell sets`. The first gives the names of
what `submit` keeps back from the chain and its jobs: those of bash's nine start-up variables that the shell
sets (a module system often sets `BASH_ENV`) and the functions it exports (a module system usually exports
some). The second gives the names of the `SLURM_` variables that the shell sets, which are passed on ("If
submit names variables that sbatch reads", above). Whether Hazel's login shell sets any of these has not been read. **Paste those lines in chat before
step 5.** With the first, the three jobs run without something that the `-a` and `-d` jobs may have had. The chain
script names none of the nine variables, and a function matters only where it has the name of a command that
the chain or a job calls; whether anything in a job reads one of them is not known.

If the command prints only a line that begins `refusing: the shell sets`, with `rc=1`, the shell sets a
variable that `sbatch` reads as an option. Paste it, and do not unset anything yet ("If submit names
variables that sbatch reads", above).

The filter hides only the `sbatch` lines of the three steps that follow `ph`:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/threshold_check.py submit --dry-run $WORK/rtsc 2>&1 | grep -v -E 'job-name=rtsc-zr6ga2ni-(q2r|matdyn|report) '; echo "rc=${PIPESTATUS[0]}"
```

Then, in the same shell, what the three jobs will take from it that the tool does not compare ("Not compared
or recorded by the tool", above): the shell's resource limits, and the variables of the threading, maths and
MPI libraries, of which there may be none. It changes nothing. **Paste what it prints before step 5,** and
run step 5 from this same shell:

```bash
ulimit -a; env | grep -E '^(OMP|KMP|GOMP|MKL|OPENBLAS|OMPI|I_MPI|UCX)_' | sort
```

**5. Submit.** It first makes the three dry runs of step 4 again and compares them, and prints nothing of
them but the `note:` lines unless one fails or differs. Then for each run it should print the `== r` line,
"resuming at ph", `staged OK`, the two `skipped` lines, four lines of a step and its job number (`ph`,
`q2r`, `matdyn`, `report`), `r: cancelled the jobs queued behind ph: …` with the last three numbers, and `r:
ph job … submitted, its job numbers kept in …/zr6ga2ni-q3-r.ids`; then `rc=0`. `squeue` should show three
`rtsc-zr6ga2ni-ph` jobs and none of the three steps behind them, and `find` should print nothing:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/threshold_check.py submit $WORK/rtsc; echo "rc=$?"; squeue -u $USER -o "%.10i %.24j %.8T %.10M %.10l %R"; find $WORK/rtsc -maxdepth 1 -name '*.submitting'
```

A line that begins `refusing:`, with `rc=1`, means that this `submit` sent nothing, and so does a line
that begins `FAILED:` and ends "nothing was sent", which comes from the dry runs. Any other line that begins
`FAILED:` names the `ph` jobs that this `submit` had submitted by then, a line that says another `submit` is
at work among them; look at `squeue` before anything else. A `FAILED:` line that gives a `scancel` command
names a `ph` job that is in no `.ids` file ("If a submit is cut off", above); when `scancel` or the chain
failed at the same time, no line gives that command and the `.submitting` file that `find` prints is what
names such a job, so read it with `cat`. Output that ends in a Python traceback, with
`rc=6`, means that the tool itself failed, for one a chain script that could not be started or an `.ids` or
`.submitting` file that could not be written; it names no jobs and may have cancelled none of those queued
behind `ph`, so look at `squeue` then too. If `find` prints a file, or
the command was cut off, see "If a submit is cut off" above before running it again.

**6. The three jobs, and the result.** This lists the three jobs by the numbers that step 5 kept. Before
step 5 has run, `ls` says that the three `.ids` files are not there and `sacct` is not run:

```bash
cd $WORK/rtsc && ls zr6ga2ni-q3-r.ids zr6ga2ni-q3-td.ids zr6ga2ni-q3-ta.ids && sacct -X -j $(for k in r td ta; do awk '$1=="ph"{print $2}' zr6ga2ni-q3-$k.ids; done | paste -sd,) -o JobID,JobName%24,State,Start,Elapsed,Timelimit,NodeList%20
```

The result, with the mode-by-mode tables of the repeat and of the tight pair. It can be run at any time after
step 5. While a job is queued or running it prints what can be compared so far and ends `RESULT: not yet`
with `rc=3`. The line of each run that has ended gives the start time its `ph.out` prints, which should lie
between that job's `Start` in the listing above and `Start` plus `Elapsed`. It prints 27 frequencies for each
file it tabulates, and no λ:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/threshold_check.py check --modes $WORK/rtsc; echo "rc=$?"
```

How each run reached its stopping test: each piece's iterations and its first, last and lowest error. This
is also the read to make of a run that gave no evidence. For a run still going it shows the pieces so far.
While any of the three has not started, it prints only which `ph.out` it could not read, and `rc=2`:

```bash
cd $WORK/RT-SuperConductor && r=$WORK/rtsc && python3 scripts/hpc/phonon_convergence_table.py $r/zr6ga2ni-q3-r/run/ph.out $r/zr6ga2ni-q3-td/run/ph.out $r/zr6ga2ni-q3-ta/run/ph.out; echo "rc=$?"
```

### Next, and still open

- Steps 1 and 2 above, then `decider`, then steps 3 to 6. Nothing else waits on Hazel for the benchmark.
- **Open, for the owner:** what follows the result, whichever it is; whether either join is the benchmark's
  run of record, which the rules of the section above left open and which no λ has been read for; whether
  any of the choices under "Where this goes beyond what the owner chose", here or in the two sections above,
  should be undone; and Γ or q-point 3 under a third mixing, which `decider` suggested for Γ on 2026-12-14
  and which the main session put to the owner on 2026-12-15 as one option of several ("The only option that
  says which of the two answers is right"). The owner chose the three runs above and has not ruled on it.

### Steps 1 and 2 as run, 2026-12-16

The owner ran steps 1 and 2 of "The commands for Hazel" on the login node and pasted what they printed. Every
line matched what those steps said to expect. This is the benchmark only; no frequency and no λ was read.

- **Step 1.** Nothing under `scripts/` had changed in the clone, and it fast-forwarded from `ae2624b` to
  `e984fe1` (`rc=0`).
- **The convergence table** of the two earlier runs (`rc=0`). Both asked for `1.000E-14` on an FFT grid of
  90 x 90 x 40, the grid that "What `ph.x` tests before it calls a piece converged" says had not been read.
  Each has 18 pieces and 27 modes and ended `JOB DONE` with every piece converged:

  | Folder | `ph.x` started | Iterations | Seconds | Highest last error | `alpha_mix` |
  | --- | --- | --- | --- | --- | --- |
  | `zr6ga2ni-q3-a` | 11Dec2026 at 22:45:40 | 174 | 10160.5 | 5.703E-15 | 0.300 on 174 iterations |
  | `zr6ga2ni-q3-d` | 14Dec2026 at 17:38:55 | 185 | 11243.5 | 6.814E-15 | 0.700 on 185 iterations |

  In each of the 36 pieces the lowest error is the last error: no piece ended on a climb after a dip. That
  says nothing of the middle of a piece, so it does not show that none stalled there. The last errors lie
  between 1.689E-16 and 6.814E-15, which is between about 1.5 and 59 times below the threshold asked for.
  The first error of each piece is the same in the two runs (3.611E-07 to 1.402E-04).
  Averaged from each piece's first printed error to its last (the table does not print the errors between),
  the error falls by 0.73 to 1.49 decades an iteration over the 36 pieces, with a mean of 1.10 for `-a` and
  1.05 for `-d` [Certain, arithmetic on the table]. Piece 1 of `-a`, from 8.167E-05 to 1.797E-15 in 11
  iterations, is 1.07; the slowest are pieces 3 and 2 of `-d`, at 0.73 and 0.76.
- **What that says of the tight runs** [Speculative, an extrapolation]. If each piece keeps falling at its own
  average rate, it needs 3 to 5 more iterations to get below `1.0E-18` (3 or 4 for every piece of `-a`, 3 to
  5 for `-d`): 59 more on 174 for `-a` and 66 more on 185 for `-d`, about 35% more, on 9.7 and 10.3 iterations
  a piece now. At each piece's own average time an iteration that is about 3.8 hours of `ph.x` time for the
  input of `-a` (2.82 now) and about 4.2 hours for that of `-d` (3.12 now) [arithmetic on the table; the
  elapsed time of the two jobs was 2 to 3 minutes more than their `ph.x` time]. Later iterations may cost more
  (the Time paragraph above), and a fall that slows near a floor would make it longer; `decider` puts it at 4
  to 5.5 hours, a figure that may rest in part on the brief's two-piece rate and its 4 to 4.5 hours, both
  corrected here. Nothing in the table shows that a tight run cannot end inside 14:00:00, so the limit is not
  changed (item 5).
- **The setup comparison** (`compare_run_setup.py --hash-all`, `rc=0`), as printed: the last line is
  `DIFFERENCES: ph.in, how ph.x ran`. In `ph.in`, 2 settings differ: `alpha_mix(1)` (first 0.3, second not
  set) and `nmix_ph` (first 8, second not set). `other inputs: 30 files by SHA-256: the same`. `ground
  state: 253 files, 253 by SHA-256 and 0 by size: the same`. Of how `ph.x` ran, the program (PHONON v.7.6),
  16 MPI processes, 1 thread for each, 4 pools, the FFT grid and the threshold are the same in both, and the
  `alpha_mix` differs as the two `ph.in` files say. The `where:` line reads `different nodes; sinfo prints the
  same for them`: job 2702047 on `c025n02` (`COMPLETED`, start 2026-12-11T22:45:35, elapsed 02:51:40) and job
  2789995 on `c026n02` (`COMPLETED`, start 2026-12-14T17:38:44, elapsed 03:09:53); for each node `sinfo`
  printed `32 intel,cascadelake,gold6226,avx,avx2,avx512,sse4_1,sse4_2,ib`. That compares what `sinfo` prints,
  not the state of the nodes. So the two folders differ in the two mixing lines, in the `alpha_mix` that
  followed from them, and in when and on which node they ran, and in nothing else that this tool compares.
  The row "a difference in a file not yet compared (the wavefunction files)" of the odds table above is
  closed by the 253 ground-state files [Certain, for the files compared].
- **Space.** `_ph0` of the finished q-point 3 in `zr6ga2ni-q3-d` is 2.3G in 64 files. `quota_display` printed
  1.686 TB of 20.00 TB and 473,780 of 1,000,000 files (47.4%) in use on the group's share, against 1.658 TB
  and 471,210 files in the read recorded above. Three copies of the base's `tmp/` without `_ph0` and three
  `_ph0` come to about 16.5 GB + 3 × 2.3 GB, about 23 GB, and about 816 + 3 × 64 = 1,008 files [arithmetic on
  those numbers].
- **Hazel's login notice of 2026-12-16** contains, as printed: "Files not accessed for 30 days on /share are
  automatically deleted" and "December 14 - LSF has been shutdown and all remaining compute nodes are being
  moved to Slurm. Remaining queued LSF jobs will not be run and should be resubmitted to Slurm". What the
  move changes for these jobs is not known, and access times were not read.

### `decider`, consulted 2026-12-16

Asked, as the section above says, after the reads of step 2 and before step 3. The main session gave it the
section above, the reads of this subsection, five options (A: the three runs as written; B: without the
repeat; C: the tight runs first and the repeat only if they do not close; D: another design for the tight
runs, such as a different `tr2_ph`, a third mixing or a second q-point; E: something else first), its own
odds for the cause and for the four results, and four questions: which option, what rule change, what in the
new evidence changes its advice, and what would change it. The brief said of the 36 pieces "no stall, no dip
and climb", which is more than the table shows (above): it shows that no piece ended on a climb. `decider`
states that it read lines 3941 to 4493 of this file (the copy here, at `e984fe1`; so not what follows line
4493: the later part of "The scripts", "The commands for Hazel" and "Next, and still open") and the
benchmark's `ph.in`, that the brief matched the record, and that it took the five items of evidence of the
brief as given. Below are all six numbered points of its report and its closing line, in the main session's
wording with its labels; the numbers are `decider`'s own and none of them was checked, except where the
subsection after this one says so. Its second point gives a reason of its own for a stall being less likely
(its knowledge of the precision), but its closing line, and its third point (the cut from 65% to about 50%,
from a "fast, monotone contraction"), lean in part, by an amount not known, on the brief's "no stall" and "no
dip and climb". The table supports a fast fall on average, but not "monotone", which needs the error at every
iteration.

1. **Hidden assumption.** The plan assumes that the verdict at `1.0d-18` against 0.1 cm⁻¹ separates the
   causes; it does so only in part. [Certain, arithmetic from the document's formula] The leftover mismatch
   goes with the square root of the printed error, so a test 10,000 times tighter leaves about 100 times
   less. [Speculative] If the stopping test is the cause, the tight pair should land near 3.58 / 100, about
   0.04 cm⁻¹; the last errors of the earlier runs scatter from 1.5 to 60 times below the threshold, so
   anything from 0.01 to 0.3 is plausible. So a narrow DOES NOT CLOSE can occur with the leading cause true;
   rule 4 already sends the reader to the size of the difference.
2. **Recommendation.** Option A as written, all three submitted together, no rule change. It puts 75% on that
   being the right call [Speculative]. Keep the repeat: it is cheap, and with the nodes moving to Slurm (item
   5 of the brief) a control is worth more now. Keep `1.0d-18`: by the same arithmetic `1.0d-16` would likely
   leave about 0.36 cm⁻¹. Keep the limits of 6, 14 and 14 hours: the second item of the evidence (the
   convergence table) supports about 4 to 5.5 hours for a tight run [Likely]. Its odds for the four results
   [Speculative]: no evidence 15%, CLOSES AND REPEATS 37%,
   CLOSES, DOES NOT REPEAT 3%, DOES NOT CLOSE, REPEATS 40%, DOES NOT CLOSE, DOES NOT REPEAT 5%. A stall looks
   less likely than the 30% given, because `1.0d-18` asks for about 1e-7 relative precision, far above the
   noise of double precision [Likely, knowledge of Quantum ESPRESSO that is not in the repository].
3. **The strongest argument against** its own advice is option D. For: nearly half of its odds are on a
   result that needs another round, and a `1.0d-16` point would show the trend. Against: it needs the owner's
   agreement, a new hash-pinned commit and a review (F43 shows what that costs), and the two comparisons with
   no limit already give each mixing's movement. On the leading cause: the second item of the evidence weakens
   it modestly, from 65% to about 50% [Speculative]. A fast, monotone contraction means that the error of the
   potential is about the size of its residual, roughly 1e-5 relative, so there is no hidden slow mode. It
   does not exclude cancellation: with semicore pseudopotentials large ionic and electronic terms nearly
   cancel, which could amplify 1e-5 by 100 to 1000 times [Speculative, not in the repository]. The equations
   are linear, so "another converged answer" would mean a fault in `ph.x` [Likely]. Its odds for the cause:
   the stopping test about 50%, a fault tied to the mixing 20%, run-to-run variation 10%, other 20%.
4. **Risk, failure mode, opportunity cost.** Biggest risk: reading a near-miss (it names 0.15 cm⁻¹) as "the
   mixing changes the answer". Most likely failure: the move to Slurm disrupts a job or puts the repeat on
   other hardware. Opportunity cost: about 48 cores for about 5 hours plus the wait in the queue, and a day
   if a second round follows. The brief left out the core-hour or QOS budget, and what a commit that changes
   a rule costs in review time.
5. **What would change its advice.** Before submission: `sinfo` showing that the `compute` partition or its
   node features had changed; it would then hold the repeat. After: a tight piece whose error stops falling
   above `1.0d-18`; it would then propose a looser target, by a new commit.
6. **Cheapest next step (free, before step 3).** Record, with this advice, the expected size of the tight
   pair's difference and of each tight run's movement from its `1.0d-14` parent. Stopping test the cause: the
   pair is small and at least one run moves by about a cm⁻¹. Mixing the cause: the pair stays near 3.58 and
   both runs barely move. Read the three raw acoustic frequencies in the two Γ `.dyn1` files, which the
   comparison leaves out; which run breaks the sum rule less hints at which is nearer right [Speculative].
   Run `sinfo` for `compute` and set it beside the record.

Its closing line: item 3 of the evidence (the setup comparison) closes the uncompared-file cause; item 2 (the
convergence table) lowers the stall risk, confirms the limits and trims the leading cause; the owner decides.

### What the main session did with it

- **No rule, limit, run or time is changed.** The runs, their settings, the limits and the names of the results
  stay as the rules above have them; the SHA-256 values of item 5 are not touched. This follows `decider`'s
  option A and was not put to the owner as a change, since the owner already chose the three runs. The owner
  has not been asked about option D or any other change.
- **Its sixth point, the raw acoustic frequencies, is already in the record, so it is not new.** The comparison
  prints them, with no limit set on them: at Γ, −12.9240, −12.9240 and 13.7694 cm⁻¹ under the default
  mixing and −8.8407, −8.8407 and 10.5531 cm⁻¹ under `alpha_mix(1) = 0.3`, `nmix_ph = 8` ("Γ against Γ" and
  the line of the two joins' check above). They are nearer zero under 0.3 than under the default, and they
  miss zero by about 9 to 14 cm⁻¹ under both [Certain, from those numbers]. `decider`'s reading of
  2026-12-14, recorded above, is that this is the precision of Γ [Likely]; whether it says which run is nearer
  right is not shown [Speculative]. q-point 3 has
  no translations, so this says nothing direct about it.
- **The partition.** The script checks that each `ph` job has `--partition=compute` and `--qos=normal`
  ("The scripts", above), so `compute` is the partition of the three runs.
- **The two sets of odds**, both [Speculative]:

  | Outcome | Main session (rules, 2026-12-15) | `decider` (2026-12-16) |
  | --- | --- | --- |
  | No evidence from at least one run | 30% | 15% |
  | CLOSES AND REPEATS | 43% | 37% |
  | CLOSES, DOES NOT REPEAT | 3% | 3% |
  | DOES NOT CLOSE, REPEATS | 20% | 40% |
  | DOES NOT CLOSE, DOES NOT REPEAT | 4% | 5% |

  The table of the rules is not changed. The two sets differ most in "DOES NOT CLOSE, REPEATS", which
  `decider` puts at twice the main session's, and in "no evidence", which the main session puts at twice
  `decider`'s. Its reason for the second, that `1.0d-18` is far above the noise of double precision, comes
  from knowledge that is not in the repository; the main session keeps its 30% for now, since "no evidence"
  also covers a run that is killed, a job that is not `COMPLETED` and a folder that fails a check of item 2,
  as well as a stall. The main session notes that `decider` puts nearly half on a result that needs another
  round.
- **The leading cause.** The main session agrees with the direction. Closing the 5% row alone would raise the
  leading cause (65%) to about 68%; the fast average fall of the error lowers it (its "monotone", which
  `decider` also uses, is not shown by the
  table); the main session puts the net at
  about 55 to 60%, `decider` at about 50% [Speculative, two guesses that agree in direction]. The argument
  against it that the section above gives, that a leftover mismatch of this size would have to be amplified
  to move a frequency by 3 cm⁻¹, now has `decider`'s roughly 1e-5 relative behind its first half and its 100 to
  1000 times behind the second, both [Speculative] and neither checked here.
- **What each reading would show, written before any of the three is submitted** (`decider`'s sixth point;
  this subsection is committed and pushed before step 3 is run, and the commit is the record) [Speculative].
  - The stopping test is the cause: the tight pair's worst difference is small, and `decider` puts it near
    0.04 cm⁻¹ with 0.01 to 0.3 plausible. If the pair closes, at least one of the two lines with no limit
    prints a worst difference of at least (3.5823 − the pair's worst difference) / 2, which is about 1.8 cm⁻¹
    for a pair difference of 0.04 [Certain, arithmetic: the triangle inequality, mode by mode, in
    the mode where the earlier pair differs by 3.5823]. That is a consequence of
    the pair closing, not further evidence for the cause.
  - The mixing changes the answer although converged: the pair stays near 3.5823 cm⁻¹ and each tight run moves
    little from its parent.
  - Runs vary from one run to the next: the repeat differs from `zr6ga2ni-q3-d` by more than 0.1 cm⁻¹, which
    `check` names DOES NOT REPEAT.
  - A pair difference just above the limit, say 0.15 cm⁻¹, is the case `decider` names as the biggest risk. It
    is named DOES NOT CLOSE, and nothing above reads it as "the mixing changes the answer" on that alone: the
    third result of rule 4 already sends the reader to the pair's difference beside 3.5823 and to how far
    each tight run moved.
- **Time and cores** [Speculative]. About 48 cores for about 3.8 to 5.5 hours, taking the main session's 3.8 to
  4.2 (above) and `decider`'s 4 to 5.5 for a tight run, 3 to 3.5 hours for the repeat, and the wait in the
  queue on top (the 4 to 8 hours of the Time paragraph above was written before the table was read). No core-hour or
  QOS budget has been read; `sqos` and `sa` above hold the limits per job and per user.
- **What was not done:** option D, any change to a rule, a limit or the value `1.0d-18`, and a re-read of the
  Γ `.dyn1` files.

### Next, after the reads and `decider`

- **One free read before step 3** (`decider`'s fifth point), at the login prompt, in `bash`. It lists the
  nodes of `compute` and prints how many there are of each CPU count and feature list:

  ```bash
  sinfo -N -h -p compute -o "%c %f" | sort | uniq -c
  ```

  It was tried here only on made-up lines (this container has no `sinfo`). `-p`, `-N`, `-h`, `-o`, `%c` and
  `%f` are in the manual page of `sinfo` at slurm.schedmd.com, fetched on 2026-12-16 (the current release;
  Hazel's version of Slurm was not read), which says that with `-N` and a partition "only one line per node
  in this partition is shown". If it prints exactly one line, a count in front of `32
  intel,cascadelake,gold6226,avx,avx2,avx512,sse4_1,sse4_2,ib` (what `sinfo` printed for each of the two
  earlier nodes), nothing changes. If it prints anything else (a second line, one line with other CPUs or
  features, no output, or an error), paste it. `decider` would hold the repeat if the partition or its
  features had changed; one read cannot show that, since several lines may also be what `compute` always
  had and no earlier read of the whole partition is recorded to set it against, so this read is the first
  of its kind. Either way the main session asks the owner before anything is made.
- **Then steps 3 to 6 of "The commands for Hazel", as written there.** Nothing in them changes.
- **What would stop it:** the read above printing anything but the one line, a line of step 3, 4 or 5 that begins
  `refusing:` or `FAILED:`, or the owner wanting a change.
- **Open, for the owner:** the list of "Next, and still open" above stands, with the first item done. Added:
  whether a second round should be designed now (option D: a `1.0d-16` point to show the trend, a third
  mixing, or a second q-point). `decider` advised option A, which does not include it; it needs the owner's
  agreement and a new commit made before any of the three is submitted. This consult does not settle which
  reading of the `decider` trigger of the section "`decider`" above is meant.

### Node types of `compute`, and the three `ph` jobs held to one, 2026-12-17

Nothing has been made or submitted on Hazel, and the Hazel clone is still at `e984fe1`. This subsection records
five reads that the owner made at the login prompt on 2026-12-16 and 2026-12-17 (this session's clock, UTC), what
they show, what `decider` advised between the fourth and the fifth, and a change to two scripts that the main
session made after the fifth. It is about the Zr6Ga2Ni benchmark only and holds no frequency and no λ. The
rules subsection above is unchanged, and so is `RULES_SHA256`.

**The reads [Certain, as pasted in chat].** Each was run at the Hazel login prompt and changes nothing.

1. The read of "Next, after the reads and `decider`" above, `sinfo -N -h -p compute -o "%c %f" | sort | uniq -c`,
   printed three lines and not one, so the stop rule written there applied:

   ```
        45 20 intel,haswell,e52650v3,avx,avx2,sse4_1,sse4_2
        39 24 intel,broadwell,e52650v4,avx,avx2,sse4_1,sse4_2
       104 32 intel,cascadelake,gold6226,avx,avx2,avx512,sse4_1,sse4_2,ib
   ```

2. `sinfo -N -h -p compute -o "%c %w %t" | sort | uniq -c` (CPUs, scheduling weight, state) printed a weight of
   1 on every line and no idle node: for 20 CPUs `6 alloc` and `39 mix-`; for 24 CPUs `13 alloc`, `1 inval` and
   `25 mix-`; for 32 CPUs `58 alloc`, `1 down*` and `45 mix-`.
3. The nodes of every job of this account since 2026-11-15 whose name ends in `-ph`, and what `sinfo` prints
   for each node:

   ```bash
   nodes=$(sacct -X -u $USER -S 2026-11-15 -n -P -o JobName,NodeList | grep -E -- '-ph\|' | cut -d'|' -f2 | grep -v -E '^(None assigned)?$' | sort -u | paste -sd,); echo "$nodes"; sinfo -N -h -n "$nodes" -o "%N %c %f" | sort -u
   ```

   It printed twelve nodes. For c020n04, c021n04, c022n03, c024n01, c025n02, c025n04 and c026n02 it printed `32`
   and the cascadelake line of read 1; for c200n08, `20` and the haswell line; for c201n12, c201n13, c202n13 and
   c205n14, `24` and the broadwell line.
4. `scontrol show node` for the first node that `sinfo` lists with 20, 24 and 32 CPUs (c200n01, c201n01,
   c001n01) printed `Weight=1` for each, `BootTime` of 2026-06-19, 2026-09-14 and 2026-12-09, and the same
   `SlurmdStartTime=2026-12-15T20:49:55` for all three.
5. `sacct -X -u $USER -S 2026-11-15 -n -P -o JobID,JobName,Start,Elapsed,NodeList,State | grep -E -- '-ph\|'`
   printed fourteen jobs. One job of another package is left out below, and so is the number that `sacct`
   printed after `CANCELLED by`. The columns Run and Type are not from this read: the run is from the job
   numbers in the sections above, and the type is the feature that read 3 printed for the node.

   | `ph` job | Run (sections above) | Start | Elapsed | Node | Type (read 3) | State |
   | --- | --- | --- | --- | --- | --- | --- |
   | 2524443 | full run without pools | 2026-12-09T17:53:35 | 12:41:27 | c020n04 | cascadelake | FAILED |
   | 2526207 | `NK=4` timing copy | 2026-12-09T18:29:37 | 01:00:22 | c022n03 | cascadelake | TIMEOUT |
   | 2537615 | `zr6ga2ni-full-nk4` (Γ of `zr6ga2ni-joined`, default mixing) | 2026-12-09T22:18:57 | 08:27:24 | c021n04 | cascadelake | FAILED |
   | 2589414 | q-point 2, mixing test A | 2026-12-10T13:56:49 | 03:00:01 | c205n14 | broadwell | TIMEOUT |
   | 2589418 | q-point 2, mixing test B | 2026-12-10T13:56:49 | 02:07:28 | c201n12 | broadwell | CANCELLED |
   | 2636458 | q-point 2, resume | 2026-12-11T02:08:41 | 09:42:09 | c201n13 | broadwell | COMPLETED |
   | 2702043 | `zr6ga2ni-q1-a` (Γ of `zr6ga2ni-joined-g`) | 2026-12-11T22:35:08 | 04:09:14 | c200n08 | haswell | COMPLETED |
   | 2702047 | `zr6ga2ni-q3-a` | 2026-12-11T22:45:35 | 02:51:40 | c025n02 | cascadelake | COMPLETED |
   | 2702051 | `zr6ga2ni-q4-a` | 2026-12-11T22:50:48 | 07:12:46 | c024n01 | cascadelake | COMPLETED |
   | 2702055 | `zr6ga2ni-q5-a` | 2026-12-11T23:01:14 | 1-10:10:33 | c202n13 | broadwell | COMPLETED |
   | 2702059 | `zr6ga2ni-q6-a` | 2026-12-11T22:50:48 | 06:22:08 | c025n04 | cascadelake | COMPLETED |
   | 2789995 | `zr6ga2ni-q3-d` | 2026-12-14T17:38:44 | 03:09:53 | c026n02 | cascadelake | COMPLETED |
   | 2789999 | `zr6ga2ni-q6-d` | 2026-12-14T22:09:10 | 09:21:10 | c025n04 | cascadelake | COMPLETED |

`-N`, `-h`, `-p`, `-n`, `-o`, `%c`, `%f`, `%w` and `%t` are in the manual page of `sinfo` at slurm.schedmd.com,
fetched on 2026-12-16 (the current release; Hazel's version of Slurm was not read). `%N` was not looked up; it
printed the node names. The field names of read 4 were given from memory and not from a manual; all three were
printed. The filters were tried here on made-up lines only, before they were given.

**What the reads show.**

- **`compute` holds three node types** [Certain]: 188 nodes, of which 104 carry the feature `cascadelake`, 39
  `broadwell` and 45 `haswell`, with 32, 24 and 20 CPUs. The names are written here as `sinfo` prints them. Of
  the thirteen benchmark `ph` jobs, eight ran on a cascadelake node, four on broadwell and one on haswell.
- **Nothing in these reads prefers a type** [Certain for what was printed]: every weight printed is 1, and no
  node of any type was idle at the read. How Slurm chooses among nodes of equal weight was not read.
- **The Γ pair ran on different node types** [Certain]. Γ of `zr6ga2ni-joined` is from `zr6ga2ni-full-nk4` (job
  2537615, default mixing, c021n04, cascadelake) and Γ of `zr6ga2ni-joined-g` from `zr6ga2ni-q1-a` (job 2702043,
  `alpha_mix(1) = 0.3`, `nmix_ph = 8`, c200n08, haswell). So the difference at Γ recorded in "Mixing reruns of
  q-points 3 and 6" above lies between two runs that differ in the mixing and in the node type at once, which no
  section above says, and these reads cannot tell the two apart there.
- **The pairs of q-points 3 and 6 do not differ in node type** [Certain]: `zr6ga2ni-q3-a` and `zr6ga2ni-q3-d`
  ran on two cascadelake nodes, and `zr6ga2ni-q6-a` and `zr6ga2ni-q6-d` on the same node, c025n04. Both pairs
  are outside the limit ("Reading of the result", above in this section). So a difference of that size has
  arisen with the node type the same, and once on one node [Certain]; that does not show that the node type has
  no effect at Γ.
- **Mixing tests A and B both ran on broadwell nodes.** This corrects the sentence of the mixing-test section
  above that says of c205n14 and c201n12 "whether the two nodes have the same processor type was not checked":
  read 3 printed the same CPU count and features for both.
- **The time limits were set from cascadelake timings, and older nodes may be slower** [Speculative]. No
  q-point has been run on two types, so no ratio is given. What there is: `zr6ga2ni-q5-a` took 1-10:10:33 on a
  broadwell node, against 07:12:46 and 06:22:08 for `zr6ga2ni-q4-a` and `zr6ga2ni-q6-a` on cascadelake, each of
  the three with 27 pieces; and Γ took 04:09:14 on haswell against 02:51:40 for `zr6ga2ni-q3-a` on cascadelake,
  each with 18 pieces. The q-points differ in more than the node, so these times are a reason for care and
  not a measure. The repeat R has a limit of 06:00:00, against the 03:09:53 that `zr6ga2ni-q3-d` took on
  cascadelake.
- **Job 2636458, q-point 2's resume, ran on broadwell** [Certain]. The brief to `decider` (below) gave no node
  for it, and `decider` set its time per piece against test A's, which also ran on broadwell. That ratio is
  therefore between two broadwell runs and says nothing of one type against another.
- `SlurmdStartTime` is the same on the three nodes of read 4, so it shows a restart of all three and not when a
  node joined the partition. `BootTime` differs; nothing here is read from it.

**`decider`, consulted after read 4 and before read 5** (a summary in the main session's words except where
quoted; the brief and the report are in the session record and not in this repository). The brief gave options
A (go on as written, and write beforehand how a run on another node type is read), B (first hold the three
`ph` jobs to cascadelake), C (add the constraint after submission with `scontrol update`), D (raise R's limit)
and E (something else). Its report:

- Hidden assumption: "That a mixed allocation only costs." A repeat on an older type that still repeats would
  be a free control for hardware. Its condition of 2026-12-16 (the partition "had changed") was not shown met,
  because older nodes ran `compute` jobs on 2026-12-10.
- Recommendation: option A after read 5, "70% that this is right [Speculative]", with the reading rule in a new
  dated subsection outside the pinned rules, with the owner's agreement, pushed before step 3; R's 06:00:00
  kept unless read 5 says otherwise; option C rejected, because it goes around the comparison that the tool
  makes before it sends.
- Strongest argument against its own advice: option B. For it, about 45% of its odds were on DOES NOT CLOSE,
  where a difference of type inside the tight pair muddies the reading that matters. Against it, B "costs more
  session and review time than the whole compute". Another processor moving a converged result by the limit: no,
  about 85% [Likely]. An ambiguous outcome under A: 8 to 15% [Speculative].
- Risks: the biggest, a verdict of outside across types read as a cause; the most likely failure, R running
  out of time, about 10% [Speculative], from the ratio that the bullet above shows to be within broadwell. The
  brief had left out the wait in the queue under a constraint and the cost of a commit that changes a limit.
- What the reading rule under A must and must not say (seven points and three; not repeated here, since no
  such rule is written, below), and the correction of the mixing-test sentence, made above.
- A correction of the brief: the rules are not silent on the node. The sentence that the repeat "may run on
  another node than `zr6ga2ni-q3-d` did" and result 2 name the node and leave out its type.
- What would change its advice: "Resume job 2636458 on cascadelake: raise R's limit to about 10:00:00 by a new
  commit, with the owner's agreement." "The Γ pair on different types: hardware becomes a live cause, and I
  would move to B." "The owner valuing a clean first round over a day's delay: B."
- On how Slurm breaks ties between nodes of equal weight: "I am guessing [Speculative]."

**What read 5 did to that advice.** The first of the three conditions is not met (job 2636458 ran on
broadwell), so R's limit stays at 06:00:00. The second is met: the Γ pair ran on different types. `decider`
was not consulted again after read 5; the main session applied the condition as its report states it.

**The owner's words, and what the main session did** (2026-12-17). With read 5 the owner wrote: "by the end of
this process we should have a working script to run, you have 1 hour". The owner did not choose option A or B
by name, and had not answered the main session's question of the message before, whether to go on with
option A. Read here as: a script that can be run on Hazel, within the hour. The main session took option B,
on `decider`'s second condition and on the timings above. It did not put that choice to the owner first: the
first message to the owner that names it is a progress note written after the two scripts had been edited
("Still on the node-type pin: the script edits are in"). **This goes beyond what the owner chose in words.**
Option A is still there: the Hazel clone at `e984fe1` holds the script without the node type, and stays so
until step 1 below is run.

**What changed, before any of the three runs was made or submitted** (item 5 of the rules allows a change to
the script then, "in a commit that says so"):

- `scripts/hpc/submit_phonon_chain.sh`: a new setting. `CONSTRAINT=<feature>` adds `--constraint=<feature>` to
  every job of a chain. Unset or empty, no option is added and the chain's jobs are what they were. In the
  three runs here the jobs behind `ph` (`q2r`, `matdyn`, `report`) get the option as well; `submit` cancels
  them once `ph` is taken, as before, so their wait in the queue does not matter.
- `scripts/hpc/threshold_check.py`: `NODE_TYPE = "cascadelake"`. `submit` gives the chain
  `CONSTRAINT=cascadelake` whatever the shell holds, and its comparison of the chain's dry run now requires
  `--constraint=cascadelake` on each `ph` line: without it, or with any other value, it refuses before anything
  is sent. `CONSTRAINT` joins the settings that the tool withholds from the shell, so "fourteen" in "The
  scripts" above now reads fifteen, and the `ph` line that step 4 of "The commands for Hazel" describes now
  also holds `--constraint=cascadelake`. `prepare` and `check` are unchanged; `check` does not read the type of
  the node a job ran on.
- `SCRIPT_SHA256` in `tests/test_threshold_check.py` is now `66f6704b…76e5f`, the hash of the changed script.
- **No rule is changed.** The brief's option B included a sentence in the rules that would make a run on
  another type no evidence. None was written: with the option on the job, `sbatch`'s manual page says that
  "Only nodes having features matching the job constraints will be used to satisfy the request" and, of a
  single name, "Only nodes which have the specified feature will be used" (slurm.schedmd.com/sbatch.html,
  fetched on 2026-12-17; the current release, and Hazel's version was not read). The reading rule for mixed
  types that option A needed was not written either.
- The time limits are unchanged: 06:00:00 for R and 14:00:00 for each tight run.

**Tests.** `tests/test_threshold_check.py`: the dry run's `ph` lines hold the option; a chain that sets another
feature or none is refused before anything is sent (four new cases); the option-by-option comparison refuses a
missing option, another feature and `cascadelake|broadwell`; `CONSTRAINT` is among the settings withheld and
the chain is given `cascadelake` when the shell says `haswell`. `tests/test_phonon_candidate.py`: unset or
empty adds nothing, and `CONSTRAINT=cascadelake` puts the option once on each of the six jobs. Five changes
that each take one part out (the option not required, not given to the chain, ignored by the chain script,
not withheld, another type) each made at least one of these tests fail, with a control that passed and the
files the same afterwards. Before those five, `tests/test_threshold_check.py` had passed whole on the changed
script (177 tests).

**Not done, and not known.**

- The list of 224 changes of the mutation check ("The scripts" above) was not run again on the changed script.
- Nothing was tried on Hazel, and this container has no `sbatch`: that Hazel's `sbatch` takes
  `--constraint=cascadelake` rests on the manual page quoted above and on read 1. Step 4's dry run prints the
  line and sends nothing; the first real test is step 5.
- The three jobs can now use 104 of the 188 nodes. How much longer they wait in the queue is not known.
- A chain started by hand or by `scripts/hpc/mixing_check.py` takes `CONSTRAINT` from the shell it is started
  from, as it takes `MEM`. A shell that sets a variable of that name for something else would change those
  chains' jobs, and nothing warns of it (a point of `reviewer`'s pass on the code, noted and not changed).
- The option holds the type and not the node or its state: the repeat can still run on another cascadelake
  node than `zr6ga2ni-q3-d` did, which the rules already say of the node.
- The Γ pair is left as it is. Whether Γ should be run again with both mixings on one node type is open, for
  the owner.

**Commands for Hazel.** Steps 1 to 6 of "The commands for Hazel" above stand, with `WORK` set as that
subsection says, and with these two differences. In step 1, after the merge, this should print `1`:

```bash
cd $WORK/RT-SuperConductor && grep -c 'NODE_TYPE = "cascadelake"' scripts/hpc/threshold_check.py
```

In step 4, each of the three `sbatch` lines shown should also hold `--constraint=cascadelake`, between
`--error=…` and `--wrap=`. After step 5, once the three jobs have started, the listing of step 6 gives the node
of each job, and the command of read 3 above prints the CPUs and features of every node that a `-ph` job of
this account has run on since 2026-11-15, those nodes among them: the node of each of the three jobs should be
on a cascadelake line.

### Steps 1 to 6 as run, and the result: CLOSES AND REPEATS, 2026-12-16 and 2026-12-17

The three runs of "The rules, written before any of the three was submitted" have ended, and `check` printed
CLOSES AND REPEATS. This subsection records the owner's answer, what the steps printed, the result, what it
does and does not show, and `decider`'s advice on what follows. It is about the Zr6Ga2Ni benchmark only, which
the privacy rule exempts, and holds frequencies and no λ. The rules subsection, `RULES_SHA256`, the script and
`SCRIPT_SHA256` are as they were in `240315f`; nothing was changed after any of the three was submitted.

**The owner's answer (2026-12-17).** After `240315f` was pushed, the main session asked "Run the three jobs with
the cascadelake pin, or as written before?", and the owner answered with the button "Use the pin". The choice
of option B, which the subsection above records as the main session's, therefore now has the owner's agreement,
given after the scripts had been edited and pushed and before anything was made on Hazel.

**Steps 1 to 4 [Certain, as pasted in chat].** Run on 2026-12-16 at the Hazel login prompt, with `WORK` set as
"The commands for Hazel" says; paths are written with `$WORK` here.

- Step 1: `git status --short --branch -- scripts` printed only the branch line. The merge fast-forwarded
  `e984fe1..240315f` with `rc=0`, and the `grep -c` of the subsection above printed `1`.
- Step 3: `prepare` printed three lines, beginning `r: made`, `td: made` and `ta: made`, for `zr6ga2ni-q3-r` (`tr2_ph = 1.0d-14`, default
  mixing), `zr6ga2ni-q3-td` (`1.0d-18`, default mixing) and `zr6ga2ni-q3-ta` (`1.0d-18`, `alpha_mix(1) = 0.3`,
  `nmix_ph = 8`), with `rc=0`. `diff` printed nothing for R's `ph.in` against `zr6ga2ni-q3-d`'s, and for each
  tight run against the run it is set against one change, line 11, `tr2_ph   = 1.0d-14` to `tr2_ph   = 1.0d-18`.
- Step 4, the dry run, with the `sbatch` lines of `q2r`, `matdyn` and `report` left out by the `grep -v` of
  that step, printed two notes and, for each run, a line naming the run, its folder and its time limit,
  "resuming at ph", "staged OK: 34 lines written to
  logs/staging-manifest.txt", two lines saying that `scf-fit` and `scf` were skipped, one `ph` line, and the
  four lines `ph dry-ph` to `report dry-report`, then `rc=0`. Each `ph` line held `--ntasks=16`, the run's time
  limit (06:00:00, 14:00:00, 14:00:00), `--export=ALL,OMP_NUM_THREADS=1`, `--constraint=cascadelake` between
  `--error=…` and `--wrap=`, and no `--mem`. The notes: "the shell sets BASH_FUNC__module_raw%%, BASH_FUNC_ml%%,
  BASH_FUNC_module%%, BASH_FUNC_scl%%, BASH_FUNC_which%%, TMOUT, which bash would take in when it starts the
  chain script; not passed on to the chain or to its jobs", and "the shell sets SLURM_CONF_SERVER; passed on to
  the chain and to its jobs". The configless page of Slurm's documentation (slurm.schedmd.com/configless_slurm.html,
  fetched on 2026-12-17) lists `SLURM_CONF_SERVER` among the ways a command finds the server that serves its
  configuration, after `SLURM_CONF` and a local file; what it does on Hazel was not read. The functions that
  were withheld are those of the site's module system; the chain script calls none of `module`, `ml`, `scl` or
  `which` [Certain, a search of the script].
- The command of step 4 that reads the shell printed, for `ulimit -a`: core file size, data seg size, file size,
  max memory size, cpu time, virtual memory and file locks unlimited; max locked memory 8192 kB; stack size
  8192 kB; open files 1024; pending signals and max user processes 769581; and, of the maths and MPI variables
  it looks for, only `OMP_NUM_THREADS=1`. Nothing records these for the `-a` and `-d` jobs.

**Step 5** was run on 2026-12-16; its output was not pasted. The three `.ids` files are dated 22:44 that day,
and `sacct` gives the submissions at 22:44:39 and 22:44:40 (Hazel's clock).

**The reads after the jobs ended [Certain, as pasted in chat, 2026-12-17].** `squeue -u $USER` printed an empty
table. Then:

- Read A, the listing of the record's step 6: the three `.ids` files and no `.submitting` file, and

  | Run | Job | Submit | Start | State | Elapsed | Limit | Node |
  | --- | --- | --- | --- | --- | --- | --- | --- |
  | R, `zr6ga2ni-q3-r` | 2857240 | 2026-12-16T22:44:39 | 2026-12-16T22:45:04 | COMPLETED | 03:39:15 | 06:00:00 | c002n03 |
  | TD, `zr6ga2ni-q3-td` | 2857244 | 2026-12-16T22:44:40 | 2026-12-16T22:45:04 | COMPLETED | 05:10:56 | 14:00:00 | c002n03 |
  | TA, `zr6ga2ni-q3-ta` | 2857248 | 2026-12-16T22:44:40 | 2026-12-16T22:45:04 | COMPLETED | 04:16:11 | 14:00:00 | c004n01 |

- Read C, the node read of the subsection above: c002n03 and c004n01 each printed `32
  intel,cascadelake,gold6226,avx,avx2,avx512,sse4_1,sse4_2,ib`. The constraint held for all three jobs.
- Read B, `python3 scripts/hpc/threshold_check.py check --modes $WORK/rtsc`, printed the lines below and
  `rc=0`. Left out here: the two mode tables, given after the block; the line before each, which names its
  q-vector and the two files with their full paths; and the two lines after each, which give the count of
  modes moved by more than 0.1 cm⁻¹ with the largest and the mean move, and a note on how modes are paired
  that ends "This table is no verdict".

  ```
  repeat (zr6ga2ni-q3-r): job 2857240 COMPLETED after 03:39:15 on c002n03; ph.out says ph.x started 16Dec2026 22:45:17; 18 pieces converged in 185 iterations; alpha_mix 0.700; highest last |ddv_scf|^2 6.814E-15, asked for 1.000E-14
  tight, default mixing (zr6ga2ni-q3-td): job 2857244 COMPLETED after 05:10:56 on c002n03; ph.out says ph.x started 16Dec2026 22:45:17; 18 pieces converged in 267 iterations; alpha_mix 0.700; highest last |ddv_scf|^2 9.875E-19, asked for 1.000E-18
  tight, 0.3 mixing (zr6ga2ni-q3-ta): job 2857248 COMPLETED after 04:16:11 on c004n01; ph.out says ph.x started 16Dec2026 22:45:16; 18 pieces converged in 234 iterations; alpha_mix 0.300; highest last |ddv_scf|^2 9.977E-19, asked for 1.000E-18
  earlier pair, zr6ga2ni-q3-a against zr6ga2ni-q3-d: 27 modes; worst difference 3.5823 cm-1 (limit 0.1): OUTSIDE
  repeat, zr6ga2ni-q3-r against zr6ga2ni-q3-d: 27 modes; worst difference 0.0001 cm-1 (limit 0.1): within
  tight pair, zr6ga2ni-q3-td against zr6ga2ni-q3-ta: 27 modes; worst difference 0.0903 cm-1 (limit 0.1): within
  moved when the test was tightened, zr6ga2ni-q3-td against zr6ga2ni-q3-d: worst difference 3.8532 cm-1 (no limit applies)
  moved when the test was tightened, zr6ga2ni-q3-ta against zr6ga2ni-q3-a: worst difference 4.3432 cm-1 (no limit applies)
  RESULT: CLOSES AND REPEATS: at tr2_ph = 1.0d-18 the two mixings agree within 0.1 cm-1, and the unchanged run repeated zr6ga2ni-q3-d within 0.1 cm-1. No limit or rule is changed by this. The owner decides what follows
  ```

  Its two mode tables are below (the "first" and "second" columns, as printed; `--modes` prints a table for
  the repeat and for the tight pair, and none for `zr6ga2ni-q3-a`). The q-vector printed is
  `0.0000000 0.0000000 -1.1581104`, in units of 2π/a. With the cell of
  `data/benchmarks/candidates/zr6ga2ni/zr6ga2ni.cif`, a/(2c) = 1.1581104, so this is (0, 0, −½) in units of
  the reciprocal lattice, the same point as (0, 0, ½): it stands for 1 of the 16 points of the 2×2×4 mesh, as
  Γ does, and the other four q-points stand for the other 14 [Certain, arithmetic here].

  | Mode | `-d` | R | TD | TA | TD − `-d` | TA − TD |
  | --- | --- | --- | --- | --- | --- | --- |
  | 1 | 24.8054 | 24.8054 | 20.9522 | 20.8618 | −3.8532 | −0.0903 |
  | 2, 3 | 40.0575 | 40.0575 | 40.3167 | 40.2780 | +0.2592 | −0.0387 |
  | 4 | 89.1514 | 89.1514 | 89.0592 | 89.0563 | −0.0922 | −0.0028 |
  | 5 | 89.5427 | 89.5426 | 90.2339 | 90.2444 | +0.6912 | +0.0106 |
  | 6, 7 | 96.4747 | 96.4747 | 94.9462 | 94.9486 | −1.5285 | +0.0024 |
  | 8, 9 | 120.8911 | 120.8910 | 120.6048 | 120.5999 | −0.2863 | −0.0048 |
  | 10 | 121.3404 | 121.3404 | 121.0535 | 121.0585 | −0.2869 | +0.0050 |
  | 11, 12 | 135.9380 | 135.9380 | 134.7852 | 134.7911 | −1.1528 | +0.0059 |
  | 13, 14 | 136.0002 | 136.0002 | 135.8223 | 135.8227 | −0.1779 | +0.0004 |
  | 15 | 153.8263 | 153.8263 | 153.6064 | 153.6141 | −0.2199 | +0.0076 |
  | 16 | 159.7587 | 159.7587 | 159.3828 | 159.3849 | −0.3759 | +0.0021 |
  | 17, 18 | 161.6132 | 161.6132 | 161.5220 | 161.5288 | −0.0912 | +0.0068 |
  | 19 | 169.0435 | 169.0435 | 168.6862 | 168.6856 | −0.3573 | −0.0006 |
  | 20, 21 | 171.6039 | 171.6039 | 174.7077 | 174.7012 | +3.1038 | −0.0065 |
  | 22, 23 | 176.5670 | 176.5670 | 179.3138 | 179.3877 | +2.7468 | +0.0739 |
  | 24, 25 | 180.7509 | 180.7509 | 182.1879 | 182.2107 | +1.4370 | +0.0228 |
  | 26 | 187.7763 | 187.7763 | 187.9393 | 187.9413 | +0.1630 | +0.0020 |
  | 27 | 223.9162 | 223.9162 | 223.6593 | 223.6846 | −0.2569 | +0.0253 |

  Frequencies in cm⁻¹. The columns `-d` and R are the repeat table's, TD and TA the tight pair's, and TA − TD
  its "moved" column. TD − `-d` was computed here from the printed four-decimal values: its largest value,
  3.8532 at mode 1, matches `check`'s line, and TA − `-a` cannot be computed, since no table of `-a` was
  printed. Modes are paired by rising frequency, as `check` notes, so a line need not follow one mode where
  two cross. R's table prints a move of at most 0.0001 (modes 20 and 21).

**What is observed [Certain, from the lines above].**

- The pre-written result is CLOSES AND REPEATS. Its pre-written reading: "[Likely then]: the stopping test at
  `1.0d-14` was the cause at this q-point." That label stands.
- The repeat agrees with `zr6ga2ni-q3-d` to 0.0001 cm⁻¹ and took the same 185 iterations, on another
  cascadelake node.
- At `1.0d-18` the two mixings agree to 0.0903 cm⁻¹, 90% of the limit, against 3.5823 at `1.0d-14`: about 40
  times closer, for a test 10,000 times tighter. The difference is largest in the lowest mode (0.0903) and in
  modes 22 and 23 (0.0739); 24 of the 27 modes differ by less than 0.04.
- Tightening moved `zr6ga2ni-q3-d` by up to 3.8532 cm⁻¹ and `zr6ga2ni-q3-a` by up to 4.3432: each run at
  `1.0d-14` stood further from the tight answer than the two stood from each other. 24 of the 27 modes of
  `-d` moved by more than 0.1 cm⁻¹ and 11 by more than 1. The lowest mode moved from 24.8054 to 20.9522, down
  15.5%; modes 20 to 23 moved up by 2.7 to 3.1.
- Cost on cascadelake: TD took 1.64 times the time of `zr6ga2ni-q3-d` (03:09:53) and 1.44 times its
  iterations; TA 1.49 times the time of `zr6ga2ni-q3-a` (02:51:40) and 1.34 times its iterations. At `1.0d-18`
  the 0.3 mixing took 04:16:11 against the default's 05:10:56 (234 iterations against 267). R took 1.15 times
  `zr6ga2ni-q3-d`'s time in the same number of iterations.
- **R and TD shared a node.** Both ran on c002n03 from 22:45:04, 16 processes each on a node of 32 CPUs, and the
  chain asks for no `--exclusive`; TA ran on c004n01, and whether it had the node to itself was not read. So
  R's 1.15, TD's 1.64 and the TD against TA times each set a run that shared its node against one whose
  neighbours on the node were not recorded (nothing records them for `-a` or `-d`), and none of them is a
  clean measure of what the tighter test or the mixing costs [Likely]. The iteration counts do not depend on
  this.
- The time paragraph of the rules gave "about 3 to 3.5 hours" for R, which took 3.65, and "about 4 to 8 hours"
  for each tight run, which took 5.18 and 4.27. R started 25 s after it was submitted, and TD and TA 24 s.

**What it does not show.**

- It is one q-point of six, with one repeat at `1.0d-14` and none at `1.0d-18`. One repeat cannot measure a
  spread, and nothing shows that a second run at `1.0d-18` would come back within 0.0903.
- That `1.0d-18` is converged to 0.1 cm⁻¹. The two mixings came to within 90% of a limit that was set with no
  test behind it at this q-point (rules, "What this test can and cannot show"). Two routes ending in nearly
  the same place is strong evidence, not proof [Likely]. The threshold was made 10,000 times tighter; the
  highest last error fell about 6,900 times from `-d` to TD (6.814E-15 to 9.875E-19) and about 5,700 times
  from `-a` to TA (5.703E-15 to 9.977E-19), the earlier values from the convergence table of 2026-12-16 and
  the later from `check`, whose
  square roots are about 83 and 76; the pair's difference fell about 40 times. So the fall is slower than the
  square-root rule of `decider`'s of 2026-12-16 would give, and how far each tight run still is from its limit
  is not known [Speculative].
- Which threshold between `1.0d-14` and `1.0d-18` would be enough. On the two points there are, a test at
  `1.0d-16` would leave the pair near 0.5 cm⁻¹ [Speculative, two points only].
- Anything about λ. The other five q-points were run at `1.0d-14` only, and both joins hold them so. The two
  joins differ only at Γ, by 3.0913 cm⁻¹ in the worst mode, and in λ by at most 1.03% over the ten
  broadenings compared ("Mixing reruns", above). That is the effect of a difference at Γ, one point of the 16,
  and not the effect of the threshold at all six q-points, which nothing here measures [Certain].
- Anything about other materials. Every package's `ph.in` under `data/benchmarks/candidates/` (15: 14
  candidates and this benchmark) sets
  `tr2_ph = 1.0d-14`, and so do `scripts/prepare_phonon_candidate.py` and `scripts/generate_qe_inputs.py` when
  they write a new one [Certain, a search]. Whether errors of this size occur at the q-points and in the
  materials that the candidate rule (a mode below −5 cm⁻¹ counts as imaginary) has judged is not known
  [Speculative]. No candidate result was read for this subsection.

**`decider`, consulted 2026-12-17** (in the main session's words, with all six of its points; the brief and the
report are in the session record and not in this repository). The brief gave the result, the facts above,
earlier times with their node types, and five options: A, run Γ and q-points 2, 4, 5 and 6 at `1.0d-18` with
one mixing on cascadelake, join them with TA and compare the joined result with the published one; B, first a
`1.0d-16` pair or a `1.0d-20` point at q-point 3; C, change the default `tr2_ph` of the candidate inputs and
decide whether earlier candidate verdicts need rechecking; D, repeat a tight run; E, stop here. `decider`
states that it read the rules (lines 4181 to 4253 of this file), the node table and the `tr2_ph` of the 15
package inputs under `data/benchmarks/candidates/` (its words: "15 candidate-folder ph.in files"; 14
of them candidates and one this benchmark) and of both generators, and took the result's figures from the brief.

1. Hidden assumption: that the `1.0d-18` runs are converged, so that A gives "the answer"; this holds only in
   part [Likely]. The arithmetic of the fall (about 40 times for 10,000) is [Certain]; a `1.0d-16` pair near
   0.5 cm⁻¹, and each tight run perhaps 0.05 to 0.1 from its limit, are [Speculative, two points].
2. Recommendation: A, staged and without B's `1.0d-16` arm: Γ first at `1.0d-18` with the 0.3 mixing on
   cascadelake, and the other q-points only after Γ is read; 60% that this is right [Speculative]. And now,
   not after A: "hold new candidate `ph.x` runs at 1.0d-14 and treat verdicts already made as provisional",
   which it calls the owner's call, under the trigger for a change to a pass/fail rule. Read here as: start
   no new candidate `ph.x` run at `1.0d-14`, which fits its "Now, not after A". The words can also be read as
   "keep new candidate runs at `1.0d-14`"; `decider` was not asked which it meant.
3. Strongest argument against its own advice: the benchmark's target is λ, and the two joins already differ in
   λ by at most about 1% (the comparison above) [Certain], which the brief left out; so A may spend about
   1,000 core-hours to move the comparison with the published value by a percent [Likely]. For A: frequencies
   moved by up to 15%, the Γ pair is confounded by node type, and A is the only test of a whole chain at the
   tighter test [Certain]. On 0.0903: the line stands as an observation, and the record should say "within
   the limit at 90% of it, a limit set with no test; no `1.0d-18` run was repeated" [Certain]; it shows that
   the mixings move toward each other, not that `1.0d-18` is converged to 0.1, so the reading stays [Likely]
   and the limit is not changed [Likely].
4. Risks: the biggest, candidate verdicts under the −5 cm⁻¹ rule; a shift of 3.85 cm⁻¹ near 23 cm⁻¹ is about
   180 cm⁻² in ω², and the same error in ω² on a mode near zero is about ±13 cm⁻¹, enough to cross the rule
   [Speculative: whether other materials show it is not known]. The most likely failure: q-point 2 or 5
   overrunning, or landing on another type, since both were timed only on broadwell, where q-point 5 took 34
   hours, so "about a day" is unsupported [Likely]. The opportunity cost: generalising the script and its
   reviews, which have in the past cost more than the compute [Likely]. Missing from the brief: the core-hour
   and QOS budget, and a test on the candidate side.
5. What would change its advice: Γ's translations not near zero at `1.0d-18`, or Γ moving by less than 0.5
   cm⁻¹, which would leave the rest of A less worth doing; a budget of under about 1,500 core-hours, which
   would stop A at Γ; a `1.0d-20` point at q-point 3 moving more than 0.1 from `1.0d-18`, which would make the
   threshold the wrong setting to turn and point to the normalisation of `dr2` that
   `scripts/hpc/phonon_convergence_table.py` describes.
6. Cheapest next step: at no compute, read the budget and write in the record what 0.0903 does and does not
   show; then Γ alone, about 4 to 7 hours on 16 cores (about 100 core-hours) with a limit of about 14 hours
   [Speculative]. For C, A answers little; the test that would settle it is one q-point of one candidate that
   has already been computed, run again at `1.0d-18`, with its results kept under `data/raw/hazel/`, which needs
   the owner's go-ahead. Nothing here approves releasing any candidate result.

**What the main session did with it.**

- The budget read is already in this file, which both the brief and "What the main session did with it" of
  2026-12-16 missed: `sacctmgr show assoc` showed no hour (TRES-minute) limit for the account on 2026-12-10,
  and `sacctmgr show qos`, read for the section of 2026-12-12, showed none on the `normal` row ("`decider`'s
  four conditions", above). So no
  core-hour cap is known to stop A; its cost is the account's fair share [Likely], which has not been read.
- 0.0903 is written above as `decider` asks.
- On `decider`'s strongest argument: the 1.03% is the effect of the Γ difference alone, and Γ stands for one
  point of the 16. q-point 3 also stands for one, and there the tightening moved the lowest mode by 3.85 cm⁻¹
  and 24 of 27 modes by more than 0.1; the q-points that stand for the other 14 points were not tightened. λ is
  read after interpolation, so no point counts by a simple weight. So the 1% is not shown to bound the effect
  of the threshold on λ [Certain], and whether that effect is larger is not known [Speculative].
- Nothing has been made, changed or submitted after the result. No script has been written for A, and the
  rules of a next run would be written, and pushed, before it is submitted, as for the three runs here.

**Corrections to earlier text.**

- "The scripts", paragraph "Before anything is sent", says that the `ph` job has "exactly these twelve
  options". Since `240315f` there are thirteen: the twelve listed and `--constraint=cascadelake`. The script's
  docstring and the dry run of step 4 above have the thirteen; the subsection above did not name this sentence.
- "What the main session did with it" of 2026-12-16 says "No core-hour or QOS budget has been read". The
  reads cited above, of 2026-12-10 (the association) and of the section of 2026-12-12 (the QOS), had been
  made.

**Open, for the owner.**

- What follows the result: `decider`'s staged A (Γ first, about 100 core-hours), a check of `1.0d-18` itself
  (a repeat of a tight run, or a `1.0d-20` point), or stopping here.
- Whether new candidate `ph.x` runs should wait, or use another `tr2_ph`, until there is evidence for
  candidates. Changing the default, or how a candidate's −5 cm⁻¹ verdict is treated, is a change to a pass/fail
  rule: `decider` first, then the owner. A rerun of one candidate q-point would keep its results under
  `data/raw/hazel/`.
- Still open from before: the run of record, the 0.1 cm⁻¹ limit, Γ under one node type or a third mixing, and
  the choices listed under "Where this goes beyond what the owner chose".

## Stopping-test runs of Γ, 2026-12-17

The two runs of the Zr6Ga2Ni benchmark's Γ (q-point 1) at `tr2_ph = 1.0d-18`, one under each mixing, held to
cascadelake nodes. This section is about the benchmark only, which the privacy rule exempts; it holds no λ, and
no candidate result was read for it. Nothing in it changes the rules or the script of "Stopping-test runs of
q-point 3, 2026-12-15" above, whose rules subsection, `RULES_SHA256`, `scripts/hpc/threshold_check.py` and
`SCRIPT_SHA256` are as they were in `240315f`. The new script, `scripts/hpc/gamma_threshold_check.py`, loads
that script unchanged and sets four of its names ("The script", below).

### The owner's choice (2026-12-17)

The main session's report of the q-point 3 result recommended "run Γ at the tight setting under **both**
mixings, pinned to cascadelake", where `decider` had advised one run, under the 0.3 mixing ("`decider`,
consulted 2026-12-17", above), and ended "Should I prepare the tight Γ run under both mixings, or under one?".
The app's box put the question "Which Γ run should I prepare at the tight setting?" with two buttons, "Gamma
both mixings" and "Gamma one mixing", and the owner answered with the first. Read here as: two runs of Γ at
`tr2_ph = 1.0d-18`, one under the default mixing and one under `alpha_mix(1) = 0.3`, `nmix_ph = 8`, held to
cascadelake as the recommendation said, with their rules and script written and pushed before anything is
made on Hazel. The same report gave "about 4 to 7 hours [Speculative]" and "about 100 more core-hours than
`decider`'s option"; the time below has the same range, with its basis.

### The rules, written before either run was submitted

1. **The runs.** Two folders are made from `zr6ga2ni-full-nk4` as the `-d` folders of q-point 3 were, each
   with its own `ph.in`:

   | Folder | `ph.in` | Mixing | `tr2_ph` |
   | --- | --- | --- | --- |
   | `zr6ga2ni-q1-td` | `zr6ga2ni-full-nk4`'s with the recipe's edit for q-point 1 (`recover  = .false.`, `start_q  = 1`, `last_q   = 1`) and its `tr2_ph` line changed | default | `1.0d-18` |
   | `zr6ga2ni-q1-ta` | `zr6ga2ni-q1-a`'s with its `tr2_ph` line changed | `alpha_mix(1) = 0.3`, `nmix_ph = 8` | `1.0d-18` |

   So the two `ph.in` files differ from each other only in the two mixing lines, and `zr6ga2ni-q1-ta`'s differs
   from `zr6ga2ni-q1-a`'s only in its `tr2_ph` line. Each runs as the chain's `ph` step with 16 MPI processes,
   4 pools and one thread for each process, held to nodes with the feature `cascadelake`, with a time limit of
   **14:00:00**. A job stopped at its limit is not resumed; it is no evidence (item 2).
2. **Evidence.** A run is evidence only when its job ended `COMPLETED` and its folder passes the checks of item
   2 of the q-point 3 rules, read for Γ: the `.dyn1` file for the q-vector of Γ, Γ's coupling files, the
   "convergence threshold" of `1.0d-18`, the run's own `alpha_mix` on every iteration, every piece's last
   `|ddv_scf|^2` printed and not above the threshold, and the program, version, MPI processes, pools and
   threads for each process that `zr6ga2ni-q1-a`'s `ph.out` names for Γ. Its `ph.out` must not be byte for byte
   that of `zr6ga2ni-q1-a`, of the other run or of `zr6ga2ni-full-nk4`. Where this list and `run_state()` of
   `scripts/hpc/threshold_check.py` as `scripts/hpc/gamma_threshold_check.py` runs it, with that script's own
   `check()`, differ, the scripts committed together with this section apply. Any other end, a stall at the
   limit or a "No convergence" included, is **no evidence**.
3. **The comparisons.** Each is of two `zr6ga2ni.dyn1` files by the comparison tool's own reader: the 24 modes
   besides the three translations, the worst difference, and for the tight pair the limit: within
   **0.1 cm⁻¹** is within, and a difference equal to the limit counts as within it.
   - **The tight pair:** `zr6ga2ni-q1-td` against `zr6ga2ni-q1-ta`.
   - **With no limit on them:** `zr6ga2ni-q1-td` against `zr6ga2ni-full-nk4`, and `zr6ga2ni-q1-ta` against `zr6ga2ni-q1-a`: how far each mixing moved when the test was tightened.
   - Each comparison is followed by the six translations of its two files, printed with no limit on them.
   - Before any of these, the two earlier runs are read again: `zr6ga2ni-full-nk4`'s `zr6ga2ni.dyn0` must give
     Γ as its first q-vector, and its `zr6ga2ni.dyn1` and `zr6ga2ni-q1-a`'s are compared. Unless their worst difference still prints as **3.0913 cm⁻¹**, nothing is judged.
     `zr6ga2ni-full-nk4`'s program, version, MPI processes, pools and threads for each process are printed
     beside `zr6ga2ni-q1-a`'s and are not required to match them, because that run was an all-q run set going
     in another way; a difference is printed with no verdict on it.
4. **The two results.** A result is given only when both runs are evidence. Each name says what was observed
   and no more; the reading beside it is an inference, with its label.
   - **CLOSES:** the tight pair is within the limit. Reading [Likely then]: at `1.0d-18`, on cascadelake, the
     choice of mixing does not move Γ's frequencies by more than the limit. What it says of the cause of the
     earlier pair's 3.0913 cm⁻¹ is read from the two lines with no limit, and neither isolates the stopping
     test [Certain then, of what the lines can show]: how far `zr6ga2ni-q1-td` moved from `zr6ga2ni-full-nk4`
     holds the stopping test together with the change from an all-q run to a run of Γ alone, on a node of the
     same type, possibly another; how far `zr6ga2ni-q1-ta` moved from `zr6ga2ni-q1-a` holds the stopping test
     together with the change from haswell; this result cannot split either. Any part of the node in the first is small
     by the one repeat there is (0.0001 cm⁻¹ at q-point 3, on another cascadelake node) [Likely then]; the
     change in the form of the run has no such test.
   - **DOES NOT CLOSE:** the tight pair is outside the limit. Reading [Speculative then]: the mixing changes
     the answer at Γ, or `1.0d-18` is itself still too loose here, or the tight runs vary from one run to the
     next, which nothing here repeats. Both tight runs are on cascadelake, so the node type is not among the
     causes of their difference. Above about 1 cm⁻¹, reading [Likely then]: something other than the stopping
     test keeps the two mixings apart, since at q-point 3 the same tightening brought the pair to 0.0903 cm⁻¹.
     Below about 1 cm⁻¹, this result does not tell the three readings apart. What the fall from 3.0913 cm⁻¹
     says of the stopping test is read as under CLOSES.
   - While either run is queued or running the result is "not yet". Once neither is, a run that is not
     evidence makes the result "no evidence". A read that cannot be made (for example when `sacct` gives no
     single state, or the two earlier runs are not what they were) gives "cannot judge".
   - **No limit or rule is changed by either.** The 0.1 cm⁻¹, rule 1, the candidate rule and the recipe for
     the benchmark stay as they are, and no λ is read. What follows each is the owner's to decide, with
     `decider` first where the trigger in `AGENTS.md` requires it.
5. **No change after a result.** The runs, their settings, the limits and the names of the results are
   constants in `scripts/hpc/gamma_threshold_check.py` and in `scripts/hpc/threshold_check.py`, which it loads
   unchanged, and neither has an option that changes them. A test
   (`test_the_gamma_rules_are_the_ones_written_down_before_the_runs` in
   `tests/test_gamma_threshold_check.py`) checks them against the sentences of this subsection that state
   them, and holds two SHA-256 values: of this subsection, from its heading to the next heading of its level,
   with every run of spaces and line breaks counted as one space; and of the text of
   `scripts/hpc/gamma_threshold_check.py`, with each line ending read as a line feed. Another test checks that
   `scripts/hpc/threshold_check.py`, read as bytes, still has the SHA-256 that `tests/test_threshold_check.py`
   holds for it. That is a guard against a change that goes unnoticed, not against one made on purpose. It
   does not cover the modules that `threshold_check.py` imports (item 5 of the q-point 3 rules names them) or
   the chain script. A limit, a run or what counts as evidence can be changed only by a new commit made before
   either run is submitted. If a fault of either script or of one of those modules is found after that, it is
   corrected by a commit that names the fault, and the record keeps what `check` printed before the correction
   beside what it prints after it.

**What this test can and cannot show.**
- It is one q-point of six. With q-point 3 it makes two; it says nothing direct about q-points 2, 4, 5 and 6,
  about the candidates, or about λ.
- The tight pair is the only comparison of runs made the same way: both are runs of Γ alone, both on
  cascadelake, and their `ph.in` files differ in the two mixing lines only. They may run on two different
  cascadelake nodes; `check` prints the node of each.
- The two lines with no limit are not pure measures of the tightening. `zr6ga2ni-full-nk4`'s Γ came from an
  all-q run on c021n04, so the line for `zr6ga2ni-q1-td` also holds any difference between that run and a run
  of Γ alone on a cascadelake node, possibly another; `zr6ga2ni-q1-a` ran on c200n08, a haswell node, so the line for
  `zr6ga2ni-q1-ta` also holds any difference of node type ("Node types of `compute`", above).
- No run of Γ is repeated. At q-point 3 an unchanged run at `1.0d-14` repeated to 0.0001 cm⁻¹ on cascadelake,
  and no run at `1.0d-18` has been repeated anywhere.
- The translations are printed with no limit on them. Their size [Speculative] comes mostly from the
  exchange-correlation grid, which breaks the acoustic sum rule whatever the stopping test, so a tighter test
  need not bring them near zero. `decider`'s condition on them (point 5 of its report on the q-point 3 result, "`decider`, consulted
  2026-12-17", above)
  can be read from what `check` prints, and is not a rule here.
- Whether `ph.x` reaches `1.0d-18` at Γ is not known. At q-point 3 both tight runs did (highest last errors
  9.875E-19 and 9.977E-19). A piece that has not converged after 150 iterations stops `ph.x` with "No
  convergence has been achieved" (`maxter`, in "What `ph.x` tests before it calls a piece converged", above),
  so a stall [Likely] ends the job before its limit; how long before has not been timed. Such a run gives no
  evidence, and the convergence table of its `ph.out` then shows how low each piece got.
- A verdict near the limit, between about 0.05 and 0.2 cm⁻¹, is the likeliest outcome on the basis below and
  says least: the 0.1 cm⁻¹ has no test behind it, and no tight run is repeated.
- Each job inherits the environment of the shell that `submit` is run from, less what `submit` withholds, as
  for q-point 3 ("Not compared or recorded by the tool", above). The shells of `zr6ga2ni-full-nk4` and
  `zr6ga2ni-q1-a` were not recorded.
- No test stands behind the 0.1 cm⁻¹ at Γ; it is carried over, as before. At q-point 3 the tight pair came
  within it at 90% of it.

**Predictions [Speculative].**

| Outcome | Chance |
| --- | --- |
| No evidence from at least one run (a stall, most likely) | 12% |
| CLOSES | 55% |
| DOES NOT CLOSE | 33% |

The basis is q-point 3, where the pair's difference fell about 40 times when the test was tightened 10,000
times; the same fall from 3.0913 cm⁻¹ would leave about 0.08 cm⁻¹, inside the limit by little, and closing
needs a fall of at least about 31 times. At Γ the earlier pair also differed in node type, which the tight pair
does not. `decider` put the three at 12%, 48% and 40% ("`decider`, consulted on these rules", below).

**Time [Speculative].** About 4 to 7 hours each, on 16 of a cascadelake node's 32 CPUs. The bases: under the
default mixing `ph.x` had done Γ's last piece at 10398.6 s in the all-q run on cascadelake, and under 0.3 / 8
at 14730.7 s in `zr6ga2ni-q1-a` on haswell ("Convergence at Γ in both runs", above). Neither figure holds what
follows the last piece, Γ's electron-phonon step among it; `zr6ga2ni-q1-a`'s job took 04:09:14 in all (the node
table above), so that and the job's start-up came to about 223 s there. At q-point 3 the tight runs took 1.49
(TA, 04:16:11 against 02:51:40) and 1.64 (TD, 05:10:56 against 03:09:53, on a node it shared with R) times as
long as the runs at `1.0d-14` under the same mixing, in whole elapsed times. Those factors give about 4.4 to 4.8
hours for `zr6ga2ni-q1-td` (10398.6 s and 223 s); for `zr6ga2ni-q1-ta` they give about 6.2 to 6.8 hours (04:09:14)
if a cascadelake node were no faster than the haswell node that `zr6ga2ni-q1-a` ran on, which has not been
measured. The bases cannot show whether Γ's factor is q-point 3's, or how much faster cascadelake is. The limit of 14:00:00 is twice the top of the range; a stall [Likely] ends the job
earlier (above). Both jobs can run at once, possibly on one node, as R and TD did at q-point 3; the wait in the
queue is not known. In core-hours, about 130 to 225 for the two, and at most 448
if both run to their limit. No hour (TRES-minute) limit is known on the account or on QOS `normal` (the reads
of 2026-12-10 and of the section of 2026-12-12).

**Space.** Each new folder starts as a copy of the base's `tmp/` without `_ph0` (5.5G and 272 files), and
`ph.x` then writes its own `_ph0`. Two copies are about 11 GB and 544 files before `_ph0`. A finished q-point 3
left 2.3G in 64 files in `_ph0`; Γ's has not been read, and step 2 below reads `zr6ga2ni-q1-a`'s. The last
`quota_display` read, of 2026-12-16, showed 1.686 TB of 20.00 TB and 473,780 of 1,000,000 files in use, before
the three q-point 3 folders were made; step 2 reads it again.

### Where this goes beyond what the owner chose

Each of these is the main session's choice; the owner has not been asked about them.

- **The time limits,** 14:00:00 for each run.
- **What counts as evidence, the comparisons, the 0.1 cm⁻¹ and the check of the earlier pair** (items 2 and
  3), the names of the two results, and the readings beside them (item 4), which start from `decider`'s
  advice (below); where they depart from it is named there.
- **The reference for how `ph.x` ran:** `zr6ga2ni-q1-a`'s `ph.out`, not `zr6ga2ni-full-nk4`'s, whose figures
  are printed with no verdict on them.
- **No repeat at Γ.**
- **The script,** which loads `threshold_check.py` unchanged under a name of its own and sets four of its names
  (`N`, `RUNS`, `EARLIER_WORST` and `wanted_ph_in`), so that the submit and the reading of a run are the code
  that ran the q-point 3 runs. The q-point 3 rules allow no change to that script after its runs except to
  correct a named fault, and this one makes none.

### The script

`scripts/hpc/gamma_threshold_check.py` has the three steps of `threshold_check.py`, with the same exit
statuses: `prepare` makes the two folders (it refuses unless the base's `ph.in` holds `recover  = .true.` and
`tr2_ph   = 1.0d-14` once each, `zr6ga2ni-q1-a`'s `ph.in` is the base's with the recipe's edit and the two
mixing lines, and `CHAIN_MODE.txt` says `mode=full`; each run's `ph.in` is written and read back); `submit` is
`threshold_check.py`'s, with the `.submitting` file, the dry runs compared before anything is sent, and
`--constraint=cascadelake` on each `ph` job; `check` prints a line for each run, then the setup line, the
earlier pair, the tight pair and the two lines with no limit, each followed by its translations, and last a
line that begins `RESULT:`. Read the verdict from that line together with the exit status: 0 CLOSES; 4 DOES
NOT CLOSE; 3 not yet; 5 no evidence; 2 cannot judge, or usage; 6 the tool failed. `--modes` adds the
mode-by-mode tables of the tight pair and of the two moves. It reads no λ and no coupling value. Its tests,
`tests/test_gamma_threshold_check.py`, run it on the folders of the other tests of these tools (the benchmark's
own inputs, with made-up frequencies) with stand-ins for `sbatch`, `scancel` and `sacct`. A mutation check
here of 29 changes to the parts that differ from `threshold_check.py` found six that no test caught (the
check of `zr6ga2ni-q1-a`'s `ph.in` at `check`, the reading back of a written `ph.in`, `CHAIN_MODE.txt`, a
`.partial` folder left from an earlier attempt, the base's `pp/`, and a base `ph.out` that cannot be read at
Γ); a test was added for each, and when all 29 were run again, each made a test fail. That last run was on the
tests before the usage test was changed to run with the stand-ins on `PATH`; with both usage guards taken out,
each step that test covers then ends with status 0, so it still fails on those two changes. All three runs (29,
then the six, then 29) left out the test that holds the two SHA-256 values, which every change to the script
fails. That tests the tests for the code that
exists, not that no check is missing.

Two things `check` leaves to the reader. When a run's program, version, MPI processes, pools or threads differ,
the message comes from `threshold_check.py` and ends "and the two earlier runs as …"; at Γ the figures it gives
there are `zr6ga2ni-q1-a`'s alone. And the earlier pair's translations are printed, not compared with the six
recorded above; they should read −12.9240, −12.9240, 13.7694 and −8.8407, −8.8407, 10.5531. `check` does not
read the type of the node a job ran on; step 6 below reads it.

### `decider`, consulted on these rules (2026-12-17)

In the main session's words, with all six of its numbered points and the part it left unnumbered, in its own
order; the brief and the report are in the session record and not in this repository. "The earlier report"
below is its report of 2026-12-17 on the q-point 3 result ("`decider`, consulted 2026-12-17", above). The brief
put four questions: the time limit (14:00:00, or lower, such as 10:00:00); whether to keep the two lines with no
limit as they are, or drop them, or add a third run of Γ alone at `1.0d-14` under the default mixing on
cascadelake; whether the predictions' basis is sound; and what is missing. It told `decider` that the owner had
chosen two runs and asked it not to reopen that. `decider` states that it read the rules of q-point 3, this file
from the node-type subsection to the end, the lines on `maxter`, the new script and `run_state()` in
`threshold_check.py`, and ran no tests.

1. Hidden assumption: that a yes or no at 0.1 cm⁻¹ tells the readings apart; this holds only in part [Likely].
   With a central estimate near 0.08, the verdict is close to a coin flip about a limit that has no test behind
   it. What tells "the stopping test was the cause" from "the mixing changes the answer" is the size of the
   fall (about 40 times, against about once) and the line of how far `zr6ga2ni-q1-td` moved.
2. Recommendations: the limit of 14:00:00, 85% [Speculative]: a limit of 10 hours would save at most 64
   core-hours for each run that stalls, with no hour limit known, and risks cutting off a `zr6ga2ni-q1-ta` that
   is converging, which would need a rerun and a new commit to a pinned limit. The two lines with no limit kept
   as they are, and no third run now, 70% [Speculative]: the line of `zr6ga2ni-q1-td` compares two cascadelake
   runs, and at q-point 3 a repeat on another cascadelake node agreed to 0.0001; it is the line to read for
   "my point 5", read here as point 5 of the earlier report, with that of `zr6ga2ni-q1-ta` as corroboration.
   The predictions' arithmetic is right [Certain]: 3.0913 / 39.7 is about 0.078, and closing needs a fall of
   at least 31 times; it rests on one point, and it would put the chances at 12%, 48% and 40% [Speculative], a
   difference it called not worth a commit. Before the rules are pinned, without changing the names or the
   limit: split the reading of DOES NOT CLOSE by the size of the fall (at or below about 0.3, [Likely]
   `1.0d-18` is still too loose at Γ; above about 1, [Likely] something other than the stopping test; between,
   not told apart); make the reading of CLOSES depend on how far `zr6ga2ni-q1-td` moved; and write point 5 of
   the earlier report as a reading stated beforehand, not a rule.
3. Strongest argument against its advice: against no third run, a run at `1.0d-14` on cascadelake costs about
   50 to 65 core-hours and is cheaper now than as a later round; and the more useful version, which the brief
   left out, is `zr6ga2ni-q1-a`'s `ph.in` unchanged (0.3 mixing, `1.0d-14`) run on cascadelake, which would
   test haswell against cascadelake directly. Against that, reviews of a changed script have cost more than
   the compute before. Against 14 hours: none of weight.

Unnumbered, under the heading "Sentences I think are wrong": "A stall runs to the 14:00:00 limit" and "(a stall
at the limit, most likely)", because a piece stops at `maxter`, 150 iterations, with "No convergence", so a
stall in an early piece [Likely] ends hours before the limit, which has not been timed; the reading of CLOSES as
first written ("at Γ as at q-point 3, the stopping test at `1.0d-14` was what kept the two mixings apart",
[Likely then]), because the earlier pair also differed in node type, so CLOSES alone cannot rule that out, and
[Likely] holds only if `zr6ga2ni-q1-td` moved by much more than 0.1; and, as minor, that step 6 had no read of
the nodes' type, as q-point 3 had in Read C, that `check` does not read the node type, and that
`run_state()`'s message names "the two earlier runs" where the reference at Γ is `zr6ga2ni-q1-a` alone. Then:
no check is missing from item 2 that would change a verdict [Likely]; the earlier pair's translations are
printed and not compared with the six recorded, so the reader should compare them by hand.

4. Risks: the biggest, a result between about 0.05 and 0.2 read as decisive either way; the most likely
   failure, both jobs on one node, as R and TD were, with `zr6ga2ni-q1-ta` near 7 hours; the opportunity cost,
   review passes on reworded rules.
5. What would change its advice: a known hour limit, or queue waits that depend on the limit, toward a lower
   limit; the owner wanting the question of node type settled now, toward adding the run at `1.0d-14` with the
   0.3 mixing on cascadelake.
6. Cheapest next step: fix the two sentences and add the readings in the same commit, then one `reviewer`
   pass before the push.

**What the main session did with it.** The two sentences were corrected before this section was first
committed (the stall in "What this test can and cannot show", the predictions and the time; the reading of
CLOSES in item 4). The reading of DOES NOT CLOSE keeps the band above about 1 cm⁻¹ as advised and has no band
at or below about 0.3: that band's reading, that `1.0d-18` is still too loose at Γ, rested on the fall from
3.0913 cm⁻¹, which also holds the change of node type, so below about 1 cm⁻¹ the result is said not to tell the
readings apart. The reading of CLOSES departs from the advice: `decider` said that a [Likely] reading that the
stopping test was the cause holds only if `zr6ga2ni-q1-td` moved by much more than 0.1, and asked that the
reading of CLOSES depend on that move; the rules give no such reading, and say instead what each line with no
limit can and cannot show, because neither isolates the stopping test. Two
drafts went further. The first put a figure on it, 0.5 cm⁻¹, from point 5 of the earlier report, which answered another
question (whether the rest of option A is worth doing), so that a move which came with the change from
haswell would have been read as the stopping test; the second called the move of `zr6ga2ni-q1-td` the part
that the stopping test explains, though that line also holds a change in the form of the run and of the node.
`reviewer` found both, and a band at or below 0.3 that the second draft had kept in other words.
Point 5 of the earlier report is written below as a reading. The predictions are left as they were, with
`decider`'s beside them. Step 6 has a read of the nodes, and "The script" names what `check` leaves to the
reader. The third run is put to the owner ("Next, and still open", below) and not added.

**A reading written before the runs, not a rule [Speculative then].** Point 5 of the earlier report: Γ moving
by less than 0.5 cm⁻¹ at `1.0d-18`, or its translations not near zero, would make the rest of its option A,
the other q-points at `1.0d-18`, less worth doing. The move to read for it is that of `zr6ga2ni-q1-td` from
`zr6ga2ni-full-nk4`, with that of `zr6ga2ni-q1-ta` from `zr6ga2ni-q1-a` as corroboration. On the
translations, this section's reading (above) is that they need not come near zero at any stopping test, so
translations far from zero would not by themselves say that the tight runs are unconverged; how much each
run's translations shrank against its loose run's is the read that bears on it.

### The commands for Hazel

For the Hazel login prompt (not a shell inside a job), in `bash`, after the `PATH` line of "First Hazel day"
and, with `GROUP` set to the project's group on Hazel (its name is not written in this repository),
`export WORK=/share/$GROUP/$USER`. None has been run on Hazel. Steps 3 to 6 were run here as written on a
stand-in: the folders of the tests, with stand-ins for `sbatch`, `scancel` and `sacct`, and without `squeue`
and `quota_display`. What each step says to expect is what was printed there, except the paths, the job
numbers and what the real `sacct`, `squeue` and `quota_display` print; the stand-in's `sacct` printed nothing,
so its `check` after step 5 said `cannot judge`.

**1. The clone** (it was at `240315f`). First what it holds now, which changes nothing:

```bash
cd $WORK/RT-SuperConductor && git status --short --branch -- scripts | head -n 20
```

If the first line does not name `claude/practical-tesla-ctf6oq`, or any line follows it, stop there.
Otherwise this moves the clone forward; the last line should be `1`:

```bash
cd $WORK/RT-SuperConductor && git fetch origin claude/practical-tesla-ctf6oq && git merge --ff-only FETCH_HEAD; echo "rc=$?"; git log -1 --oneline; grep -c 'EARLIER_WORST = "3.0913"' scripts/hpc/gamma_threshold_check.py
```

**2. Space, before anything is made.** How much a finished Γ left in `_ph0`, and what is left of the
allowance. It changes nothing. Stop if the allowance has less than about 30 GB or 5,000 files to spare:

```bash
du -sh $WORK/rtsc/zr6ga2ni-q1-a/run/tmp/_ph0; find $WORK/rtsc/zr6ga2ni-q1-a/run/tmp/_ph0 -type f | wc -l; quota_display
```

**3. Make the two folders.** It copies about 11 GB on the login node. It should print the two lines below, with
the full path in place of `…`, and `rc=0`. A line that begins `refusing:` says why, and nothing was created:

```
td: made …/zr6ga2ni-q1-td (tr2_ph = 1.0d-18, default mixing)
ta: made …/zr6ga2ni-q1-ta (tr2_ph = 1.0d-18, alpha_mix(1) = 0.3, nmix_ph = 8)
```

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_threshold_check.py prepare $WORK/rtsc; echo "rc=$?"
```

Then each new `ph.in` against `zr6ga2ni-q1-a`'s. Under `== td against q1-a`, the `tr2_ph` line changed from
`1.0d-14` to `1.0d-18` and the two lines `alpha_mix(1) = 0.3` and `nmix_ph  = 8` removed; under `== ta against
q1-a`, the `tr2_ph` line only; nothing else. (`diff` ends with status 1 when two files differ, so no status is
printed here.)

```bash
cd $WORK/rtsc && for k in td ta; do echo "== $k against q1-a"; diff zr6ga2ni-q1-a/run/ph.in zr6ga2ni-q1-$k/run/ph.in; done
```

**4. The dry run.** For each of `td` and `ta` it should print, in this order: a line `== td: …, time limit
14:00:00`; "resuming at ph"; `staged OK`; two `skipped` lines; one `sbatch` line with
`--job-name=rtsc-zr6ga2ni-ph`, `--ntasks=16`, `--time=14:00:00`, `--export=ALL,OMP_NUM_THREADS=1`,
`--constraint=cascadelake`, no `--mem`, and `--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"`; and four
`dry-` lines. At the end, `rc=0`. A line that begins `refusing:` or `FAILED:`, with `rc=1` or `rc=3`, says what
differed or what failed: stop there, and do not run step 5. Before the first `==` line there can be lines that
begin `note: the shell sets`; on 2026-12-16 the shell gave the two recorded in "Steps 1 to 6 as run", above.
If they name anything else, paste them before step 5. The filter hides only the `sbatch` lines of the three
steps that follow `ph`:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_threshold_check.py submit --dry-run $WORK/rtsc 2>&1 | grep -v -E 'job-name=rtsc-zr6ga2ni-(q2r|matdyn|report) '; echo "rc=${PIPESTATUS[0]}"
```

**5. Submit.** It makes the two dry runs again and compares them, then for each run prints the `==` line,
"resuming at ph", `staged OK`, the two `skipped` lines, four lines of a step and its job number (`ph`, `q2r`,
`matdyn`, `report`), `td: cancelled the jobs queued behind ph: …` with the last three numbers, and `td: ph
job … submitted, its job numbers kept in …/zr6ga2ni-q1-td.ids`; then `rc=0`. `squeue` should show two
`rtsc-zr6ga2ni-ph` jobs and none of the three steps behind them, and `find` should print nothing. Any other
end is read as for q-point 3 (step 5 of "The commands for Hazel" of that section):

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_threshold_check.py submit $WORK/rtsc; echo "rc=$?"; squeue -u $USER -o "%.10i %.24j %.8T %.10M %.10l %R"; find $WORK/rtsc -maxdepth 1 -name '*.submitting'
```

**6. The two jobs, and the result.** Not before step 5 has printed `rc=0`. This lists the two jobs by the
numbers that step 5 kept; before step 5 has run, `ls` says that the two `.ids` files are not there and `sacct`
is not run:

```bash
cd $WORK/rtsc && ls zr6ga2ni-q1-td.ids zr6ga2ni-q1-ta.ids && sacct -X -j $(for k in td ta; do awk '$1=="ph"{print $2}' zr6ga2ni-q1-$k.ids; done | paste -sd,) -o JobID,JobName%24,State,Start,Elapsed,Timelimit,NodeList%20
```

Once both jobs have started, the type of each job's node; while neither has, it prints nothing after the `ls`
lines:

```bash
cd $WORK/rtsc && ls zr6ga2ni-q1-td.ids zr6ga2ni-q1-ta.ids && nodes=$(sacct -X -n -P -j $(for k in td ta; do awk '$1=="ph"{print $2}' zr6ga2ni-q1-$k.ids; done | paste -sd,) -o NodeList | grep -v -E '^(None assigned)?$' | sort -u | paste -sd,) && [ -n "$nodes" ] && echo "$nodes" && sinfo -N -h -n "$nodes" -o "%N %c %f" | sort -u
```

Each node's line should hold `cascadelake`.

The result, with the mode-by-mode tables. While a job is queued or running it prints what can be compared so
far and ends `RESULT: not yet` with `rc=3`. It prints 24 frequencies and three translations for each file it
tabulates, and no λ. The earlier pair's translations should read as recorded ("The script", above):

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_threshold_check.py check --modes $WORK/rtsc; echo "rc=$?"
```

How each run reached its stopping test: each piece's iterations and its first, last and lowest error, also
the read to make of a run that gave no evidence. While either run has not started, it prints only which
`ph.out` it could not read, and `rc=2`:

```bash
cd $WORK/RT-SuperConductor && r=$WORK/rtsc && python3 scripts/hpc/phonon_convergence_table.py $r/zr6ga2ni-q1-td/run/ph.out $r/zr6ga2ni-q1-ta/run/ph.out; echo "rc=$?"
```

### Next, and still open

- A `reviewer` pass, the push, then steps 1 to 5 on Hazel, and step 6 once both jobs have ended.
- For the owner: whether to add `decider`'s third run, `zr6ga2ni-q1-a`'s `ph.in` unchanged (0.3 mixing,
  `1.0d-14`) on cascadelake, about 50 to 65 core-hours [Speculative, `decider`'s figure], which would test
  haswell against cascadelake at Γ directly. It is not in these rules; adding it means a new commit before
  either run is submitted (item 5), or a later round with rules of its own.
- Still open from before: what follows q-point 3's result for the other q-points, whether new candidate
  `ph.x` runs wait for evidence on candidates, the run of record and the 0.1 cm⁻¹ limit.

### Steps 1 to 6 as run, and the result: CLOSES, 2026-12-17 to 2026-12-19

The two runs of "The rules, written before either run was submitted" have ended, and `check` printed CLOSES.
This subsection records what the steps printed, the result, what it does and does not show, and what is open.
It is about the Zr6Ga2Ni benchmark only, which the privacy rule exempts, and holds frequencies and no λ. The
rules subsection, `RULES_SHA256`, the script and `SCRIPT_SHA256` are as they were in `337acf8`; nothing was
changed after either run was submitted.

**The owner's answers.** After `337acf8` was pushed, the main session asked in chat whether to run steps 1 to
4 now, or first add `decider`'s third run. The owner did not answer in words; they ran steps 1 to 4 and pasted
them, then the diff of step 3 and step 5 when the main session asked for each. So the two runs went ahead
without the third run, which stays open (below).

**Steps 1 to 5 [Certain, as pasted in chat, 2026-12-17].** Run at the Hazel login prompt, with `WORK` set as
"The commands for Hazel" says; paths are written with `$WORK` here.

- Step 1: `git status --short --branch -- scripts` printed only the branch line. The merge fast-forwarded
  `240315f..337acf8` (four files, 1348 insertions) with `rc=0`, and the `grep -c` printed `1`.
- Step 2: `zr6ga2ni-q1-a`'s `_ph0` held 441M in 46 files. `quota_display` gave the group share as 1.709 TB of
  20.00 TB and 474,818 of 1,000,000 files.
- Step 3: `prepare` printed `td: made …/zr6ga2ni-q1-td (tr2_ph = 1.0d-18, default mixing)` and `ta: made
  …/zr6ga2ni-q1-ta (tr2_ph = 1.0d-18, alpha_mix(1) = 0.3, nmix_ph = 8)`, then `rc=0`. The diff of step 3 was
  left out at first and run, at the main session's request, after step 4 and before step 5. Under `== td
  against q1-a` it printed `11c11`, `tr2_ph   = 1.0d-14` to `tr2_ph   = 1.0d-18`, and `19,20d18`, the lines
  `alpha_mix(1) = 0.3` and `nmix_ph  = 8` removed; under `== ta against q1-a`, only the `11c11` change.
- Step 4, the dry run, printed the two notes of 2026-12-16, word for word ("Steps 1 to 6 as run" of q-point 3,
  above), and for each run the `==` line with the time limit 14:00:00, "resuming at ph", "staged OK: 34 lines
  written to logs/staging-manifest.txt", the two `skipped` lines, one `ph` line and the four `dry-` lines, then
  `rc=0`. Each `ph` line held `--partition=compute --qos=normal --nodes=1 --ntasks=16 --time=14:00:00`,
  `--export=ALL,OMP_NUM_THREADS=1`, `--constraint=cascadelake` and `--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in
  > ph.out"`, and no `--mem`.
- Step 5 printed the same two notes, then for TD the steps and their jobs, `ph 2882178`, `q2r 2882180`,
  `matdyn 2882182` and `report 2882183`, "td: cancelled the jobs queued behind ph: 2882180 2882182 2882183"
  and "td: ph job 2882178 submitted, its job numbers kept in …/zr6ga2ni-q1-td.ids"; for TA `ph 2882184`, `q2r
  2882185`, `matdyn 2882186` and `report 2882187`, the same two lines with those numbers; then `rc=0`.
  `squeue` listed 2882184 and 2882178, both `rtsc-zr6ga2ni-ph`, `PENDING`, `0:00`, `14:00:00`, `(None)`, and
  `find` printed nothing.

**The reads after the jobs ended [Certain, as pasted in chat, 2026-12-19].** The owner ran the convergence
table and `check --modes` first, and the listing and the node read of step 6 after the main session asked for
them.

- The listing of step 6 printed the two `.ids` files and

  | Run | Job | Start | State | Elapsed | Limit | Node |
  | --- | --- | --- | --- | --- | --- | --- |
  | TD, `zr6ga2ni-q1-td` | 2882178 | 2026-12-17T15:40:31 | COMPLETED | 05:09:53 | 14:00:00 | c007n01 |
  | TA, `zr6ga2ni-q1-ta` | 2882184 | 2026-12-17T15:40:31 | COMPLETED | 03:44:10 | 14:00:00 | c009n01 |

  The listing's columns do not hold the time of submission.
- The node read printed `c007n01,c009n01`, and for each of the two `32
  intel,cascadelake,gold6226,avx,avx2,avx512,sse4_1,sse4_2,ib`. The constraint held for both jobs.
- `python3 scripts/hpc/gamma_threshold_check.py check --modes $WORK/rtsc` printed the lines below and `rc=0`.
  Left out here: the three mode tables, given after the block; the line before each, which names its q-vector
  (0, 0, 0) and the two files with their full paths; and the two lines after each, which give the count of
  modes moved by more than 0.1 cm⁻¹ with the largest and the mean move, and a note on how modes are paired
  that ends "This table is no verdict", and the line after that, which repeats the two files' translations.

  ```
  tight, default mixing (zr6ga2ni-q1-td): job 2882178 COMPLETED after 05:09:53 on c007n01; ph.out says ph.x started 17Dec2026 15:40:36; 18 pieces converged in 264 iterations; alpha_mix 0.700; highest last |ddv_scf|^2 9.127E-19, asked for 1.000E-18
  tight, 0.3 mixing (zr6ga2ni-q1-ta): job 2882184 COMPLETED after 03:44:10 on c009n01; ph.out says ph.x started 17Dec2026 15:40:36; 18 pieces converged in 235 iterations; alpha_mix 0.300; highest last |ddv_scf|^2 9.627E-19, asked for 1.000E-18
  program, version, MPI processes, pools and threads per process: zr6ga2ni-q1-a ('PHONON', '7.6', 16, 4, 1); zr6ga2ni-full-nk4 ('PHONON', '7.6', 16, 4, 1)
  earlier pair, zr6ga2ni-full-nk4 against zr6ga2ni-q1-a: 24 modes; worst difference 3.0913 cm-1 (limit 0.1): OUTSIDE
    zone-centre translations in cm-1, printed with no limit on them: first -12.9240, -12.9240, 13.7694; second -8.8407, -8.8407, 10.5531
  tight pair, zr6ga2ni-q1-td against zr6ga2ni-q1-ta: 24 modes; worst difference 0.0466 cm-1 (limit 0.1): within
    zone-centre translations in cm-1, printed with no limit on them: first -0.7473, -0.7473, -0.5309; second -1.8098, -1.8098, 0.8587
  moved when the test was tightened, zr6ga2ni-q1-td against zr6ga2ni-full-nk4: worst difference 1.7065 cm-1 (no limit applies)
    zone-centre translations in cm-1, printed with no limit on them: first -12.9240, -12.9240, 13.7694; second -0.7473, -0.7473, -0.5309
  moved when the test was tightened, zr6ga2ni-q1-ta against zr6ga2ni-q1-a: worst difference 3.4696 cm-1 (no limit applies)
    zone-centre translations in cm-1, printed with no limit on them: first -8.8407, -8.8407, 10.5531; second -1.8098, -1.8098, 0.8587
  RESULT: CLOSES: at tr2_ph = 1.0d-18 the two mixings agree at Γ within 0.1 cm-1. No limit or rule is changed by this. The owner decides what follows
  ```

  Its three mode tables, in one table here. The four frequency columns are as printed; the three columns of
  moves are the "moved" columns as printed, which `check` takes from more figures than it prints, so a move
  can differ by 0.0001 from the difference of the printed frequencies (it does for 22 of the 72; checked
  here). Rows join modes that read the same in all four runs. Modes are paired by rising frequency, as
  `check` notes, so a line need not follow one mode where two cross. The three tables gave 0, 22 and 18 modes
  moved by more than 0.1 cm⁻¹, with mean moves +0.0088 (TA − TD), +0.0993 (TD − `full-nk4`) and −0.1157 (TA −
  `-a`).

| Mode | `full-nk4` | `-a` | TD | TA | TD − `full-nk4` | TA − `-a` | TA − TD |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1, 2 | 103.8068 | 103.1918 | 103.5339 | 103.5372 | −0.2729 | +0.3454 | +0.0033 |
| 3 | 107.2045 | 107.0785 | 105.4980 | 105.5261 | −1.7065 | −1.5523 | +0.0281 |
| 4, 5 | 112.4213 | 112.1854 | 112.2397 | 112.2515 | −0.1816 | +0.0661 | +0.0118 |
| 6, 7 | 114.5093 | 114.8525 | 115.2037 | 115.2041 | +0.6944 | +0.3515 | +0.0003 |
| 8 | 117.6450 | 117.1863 | 116.9071 | 116.9045 | −0.7379 | −0.2817 | −0.0026 |
| 9 | 122.0502 | 125.1415 | 121.6905 | 121.6718 | −0.3597 | −3.4696 | −0.0186 |
| 10 | 128.6974 | 129.2376 | 129.2375 | 129.2404 | +0.5401 | +0.0028 | +0.0029 |
| 11, 12 | 134.3440 | 134.5238 | 134.4268 | 134.4381 | +0.0828 | −0.0857 | +0.0113 |
| 13 | 160.5669 | 160.0056 | 160.4531 | 160.4483 | −0.1139 | +0.4427 | −0.0047 |
| 14 | 161.0241 | 162.7888 | 161.3420 | 161.3465 | +0.3179 | −1.4423 | +0.0045 |
| 15, 16 | 170.6671 | 170.4872 | 171.3081 | 171.3114 | +0.6410 | +0.8242 | +0.0032 |
| 17, 18 | 180.4498 | 180.4503 | 181.0096 | 181.0561 | +0.5597 | +0.6058 | +0.0466 |
| 19 | 184.2714 | 184.6046 | 184.4267 | 184.4280 | +0.1553 | −0.1765 | +0.0013 |
| 20, 21 | 193.6620 | 194.2533 | 194.6845 | 194.6832 | +1.0225 | +0.4300 | −0.0013 |
| 22 | 204.3315 | 203.9528 | 203.9667 | 203.9895 | −0.3647 | +0.0367 | +0.0228 |
| 23, 24 | 214.3066 | 214.8074 | 214.0877 | 214.1014 | −0.2190 | −0.7060 | +0.0137 |

  Frequencies in cm⁻¹; `full-nk4` is `zr6ga2ni-full-nk4` and `-a` is `zr6ga2ni-q1-a`.

- `python3 scripts/hpc/phonon_convergence_table.py` on the two `ph.out` files printed, for each, the header
  (ph.x 7.6, started 17Dec2026 at 15:40:36, asked for |ddv_scf|^2 below 1.000E-18, FFT grid 90 x 90 x 40;
  q-point 1 of the file, q = 0 0 0, 18 pieces), a line per piece and a total, then `rc=0`. The totals: TD, "18
  pieces worked on, 18 converged, 27 modes, 264 iterations, 18439.6 s; highest last error 9.127E-19; alpha_mix
  0.700 on 264 iterations; JOB DONE"; TA, the same with 235 iterations, 13308.0 s, 9.627E-19 and alpha_mix
  0.300 on 235 iterations. Per piece, with the first error, which both printed alike, and the seconds per
  iteration of TA divided by those of TD (computed here):

| Piece | Modes | First error (both) | TD iterations | TD seconds | TA iterations | TA seconds | TA s per iteration ÷ TD's |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 1 | 6.928E-05 | 22 | 898.9 | 16 | 556.2 | 0.851 |
| 2 | 1 | 1.849E-05 | 21 | 864.6 | 15 | 499.3 | 0.808 |
| 3 | 1 | 3.010E-05 | 12 | 500.6 | 13 | 476.9 | 0.879 |
| 4 | 1 | 1.036E-05 | 11 | 454.6 | 12 | 430.3 | 0.868 |
| 5 | 2 | 1.192E-05 | 17 | 1580.8 | 14 | 1044.6 | 0.802 |
| 6 | 2 | 1.025E-05 | 17 | 1564.1 | 14 | 1075.4 | 0.835 |
| 7 | 2 | 1.393E-05 | 21 | 1944.4 | 15 | 1079.9 | 0.778 |
| 8 | 2 | 3.463E-05 | 17 | 1606.2 | 16 | 1175.4 | 0.778 |
| 9 | 2 | 1.842E-05 | 20 | 1850.7 | 15 | 1047.6 | 0.755 |
| 10 | 2 | 6.359E-06 | 20 | 1832.3 | 14 | 983.8 | 0.767 |
| 11 | 2 | 8.633E-06 | 17 | 1569.0 | 14 | 1150.3 | 0.890 |
| 12 | 1 | 1.799E-06 | 9 | 363.9 | 10 | 366.9 | 0.907 |
| 13 | 1 | 5.102E-06 | 11 | 463.6 | 12 | 456.2 | 0.902 |
| 14 | 1 | 4.927E-07 | 10 | 418.4 | 12 | 454.2 | 0.905 |
| 15 | 1 | 5.377E-07 | 10 | 419.4 | 11 | 415.8 | 0.901 |
| 16 | 1 | 1.878E-06 | 11 | 465.9 | 12 | 448.1 | 0.882 |
| 17 | 2 | 1.018E-07 | 9 | 816.7 | 10 | 816.5 | 0.900 |
| 18 | 2 | 1.013E-07 | 9 | 825.5 | 10 | 830.6 | 0.906 |
| All | 27 | | 264 | 18439.6 | 235 | 13308.0 | 0.811 |

  In every piece of both runs the lowest error printed is the last, so no piece ended on a climb after a dip;
  the table does not print the error at each iteration, so it does not show that the fall was steady.

**What is observed [Certain, from the lines above, with the arithmetic done here].**

- The pre-written result is CLOSES. Its pre-written reading: "[Likely then]: at `1.0d-18`, on cascadelake, the
  choice of mixing does not move Γ's frequencies by more than the limit." That label stands.
- At `1.0d-18` the two mixings agree to 0.0466 cm⁻¹, 47% of the limit, against 3.0913 at `1.0d-14`: about 66
  times closer, for a test 10,000 times tighter. "Predictions" above expected about 0.08 from q-point 3's fall
  of about 40 times. No mode of the pair differs by more than 0.1; the largest difference is in modes 17 and
  18.
- The earlier pair's worst difference is at mode 9 as paired, where `-a` reads 125.1415 against 122.0502,
  121.6905 and 121.6718 in the other three (from the table; `check` prints no table for the earlier pair).
- From each earlier run to its tight counterpart (the lines that `check` labels "moved when the test was
  tightened"): `zr6ga2ni-full-nk4` to TD by up to 1.7065 cm⁻¹ (mode 3), 22 of 24 modes by more than 0.1 and
  three (3, 20, 21) by more than 1; `zr6ga2ni-q1-a` to TA by up to 3.4696 (mode 9), 18 modes by more than 0.1
  and three (3, 9, 14) by more than 1. Each move holds more than the threshold: the first also the change from
  an all-q run to a run of Γ alone, and another cascadelake node (c021n04 to c007n01); the second also the
  change from a haswell node to a cascadelake one ("What it does not show", below). `-a` stood further from
  TA than from `full-nk4`; `full-nk4` did not stand further from TD than from `-a`.
- The translations, which would be zero in an exact calculation and are printed with no limit: at `1.0d-14`
  −12.9240 (twice) and 13.7694 (`full-nk4`), −8.8407 (twice) and 10.5531 (`-a`); at `1.0d-18` −0.7473 (twice)
  and −0.5309 (TD), −1.8098 (twice) and 0.8587 (TA). As squares with the sign kept, which is what the
  dynamical matrix gives, that is −167.0 and +189.6, −78.2 and +111.4, −0.558 and −0.282, and −3.275 and
  +0.737 cm⁻²: smaller at `1.0d-18` by 24 to 673 times in size. TD's and TA's translations differ by 1.0625
  cm⁻¹ (twice) and 1.3896 cm⁻¹, which are 2.717 and 1.019 cm⁻² as squares, against 16.84 cm⁻² for the
  0.0466 cm⁻¹ of modes 17 and 18 (181.0561² − 181.0096²): near zero, a small change in the square is a large
  change in the frequency.
- Cost, all on cascadelake nodes. TD took 05:09:53 and TA 03:44:10, 0.723 of TD's time, in 235 iterations to
  TD's 264. Piece by piece, TA's seconds per iteration were 0.755 to 0.907 of TD's. Over all pieces the figure is
  0.811, below 12 of the 18 piece ratios, because TA saved most of its iterations in the two-mode pieces,
  which cost more per iteration. TA needed fewer iterations than TD in pieces 1, 2 and 5 to 11 and more in
  pieces 3, 4 and 12 to 18. TD took 1.750 times the figure that "Time" above used for Γ alone at `1.0d-14`
  under the default mixing (10398.6 s, the time at which the all-q run on c021n04 had done Γ's last piece,
  plus 223 s), against q-point 3's 1.64 (where TD shared its node with R); TA took 0.899 of
  `zr6ga2ni-q1-a`'s 04:09:14 at `1.0d-14` on the haswell node c200n08. TD and TA ran on different nodes of one
  type, and whether either shared its node was not read (the chain asks for no `--exclusive`), so how much of
  TA's lower time per iteration comes from its node and how much from its mixing is not known. 142.4
  core-hours in all, inside the "about 130 to 225" of "Time".
- Against "Time [Speculative]": TD's 5.16 hours is above its "about 4.4 to 4.8"; TA's 3.74 hours is below its
  "about 6.2 to 6.8 hours … if a cascadelake node were no faster than the haswell node", and below the "about
  4 to 7 hours each" of both. That paragraph said its bases could not show Γ's factor or how much faster
  cascadelake is; both came out beyond what its range allowed for.
- Both jobs started at 15:40:31 on 2026-12-17 (Hazel's clock), and `ph.x` five seconds later in each. The time of
  submission is not in the listing; `squeue` just after step 5 showed both pending, with no reason given.

**What it does not show.**

- That another run at `1.0d-18` would come back within 0.0466. No tight run has been repeated, at Γ or at
  q-point 3, and 0.0466 is 47% of a limit set with no test behind it.
- What caused the earlier pair's 3.0913 cm⁻¹. As the rules wrote before the runs: how far TD moved from
  `full-nk4` "holds the stopping test together with the change from an all-q run to a run of Γ alone, on a
  node of the same type, possibly another; how far `zr6ga2ni-q1-ta` moved from `zr6ga2ni-q1-a` holds the
  stopping test together with the change from haswell; this result cannot split either." The node in the
  first was another one of the same type: c021n04 and c007n01.
- Anything about λ. q-points 2, 4, 5 and 6 were run at `1.0d-14` only, and no join at `1.0d-18` exists. As
  q-point 3's result subsection records, the 1.03% between the two joins does not bound the effect of the
  threshold on λ.
- Anything about other materials. Every package's `ph.in` under `data/benchmarks/candidates/` and both
  generators still set `tr2_ph = 1.0d-14`, as q-point 3's result subsection records [Certain, a search of
  2026-12-19]. No candidate result was read for this subsection.

**Against `decider`'s advice of 2026-12-17.** Point 5 of `decider`'s report, as q-point 3's result subsection
gives it in the main session's words, names what would change its advice: "Γ's translations not near zero at
`1.0d-18`, or Γ moving by less than 0.5 cm⁻¹, which would leave the rest of A less worth doing". The reading
written before the runs ("A reading written before the runs, not a rule", above) names the move to read for it,
`zr6ga2ni-q1-td`'s from `zr6ga2ni-full-nk4`, with `zr6ga2ni-q1-ta`'s from `zr6ga2ni-q1-a` as corroboration.
Those moves are up to 1.7065 and 3.4696 cm⁻¹, more than 0.5, so as written the second condition is not met.
Each also holds a change of run or of node ("What it does not show", above), so whether the threshold's own
share is under 0.5 cm⁻¹, which would meet the condition's sense, is not known. For TD's line, the one the
reading names, that share would be read by a run of Γ alone at `1.0d-14` under the default mixing on
cascadelake, the run the brief to `decider` named ("`decider`, consulted on these rules", above); for TA's line,
by `decider`'s third run ("Readings", below). The translations at `1.0d-18` are within 1.81 cm⁻¹ of zero,
against 8.84 to 13.77 at `1.0d-14`; `decider` gave no figure for "near zero", and they are read here as near
zero [Likely]. So, by that point: as written, this result does not change its advice on the rest of A; in its
sense, that is not known until TD's line has been split. The rest of A, q-points 2, 4, 5 and 6 at `1.0d-18`
with one mixing on cascadelake, then a join compared with the published value, has no rules or script yet, and
would take more than a day, so `decider` is consulted before it.

**Readings (the main session's; no rule changes with them).**

- At q-point 3, where the earlier runs and the tight ones were all on cascadelake nodes and each was a run of
  that q-point alone (the node table and the result subsection above), tightening moved the runs by up to
  3.8532 and 4.3432 cm⁻¹, and the record reads the stopping test as the cause there [Likely]. At Γ the two
  mixings also meet within 0.1 cm⁻¹ at `1.0d-18`, but the moves from the earlier runs hold other changes as
  well, and this result cannot say how much of 1.7065 or of 3.4696 is the threshold's. Γ's result is
  consistent with q-point 3's reading; it is not a second case of it [Likely].
- Two runs at `1.0d-14` on cascadelake would each split one line. The run of Γ alone under the default mixing,
  which the brief to `decider` named, does not exist yet; made as TD was, it would have a `ph.in` that differs
  from TD's only in the stopping threshold, and would read the threshold's own share of TD's move, the line on which the sense of point 5
  turns (above). `decider`'s third run, `zr6ga2ni-q1-a`'s `ph.in` unchanged, has a `ph.in` that differs from
  TA's only in the stopping threshold; against TA it would read the threshold's share of TA's move, the
  corroborating line, and against `zr6ga2ni-q1-a` how far the change from haswell to cascadelake moves Γ at
  `1.0d-14`, which bears on reading any earlier run made at `1.0d-14` on another kind of node [Likely]. In
  each, other things would also differ or are not known: another cascadelake node, the shell the job is sent
  from (not recorded for the earlier runs), whether its node is shared (not read), and the spread between
  repeated tight runs, which no repeat has measured. Neither has been timed; TA took 03:44:10, and
  `zr6ga2ni-q1-a` 04:09:14 on haswell, and `decider` put a run at `1.0d-14` on cascadelake at about 50 to 65
  core-hours [Speculative, `decider`'s figure]. Neither has rules or a script. The size of the threshold's own
  effect is shown at q-point 3 without a node confound, on the record's reading there [Likely]. The main
  session recommends splitting TD's line before rules for the rest of A are written, with `decider`'s third
  run beside it if both can go in one round [Likely]; this reverses the advice against a third run that it gave
  the owner in chat on 2026-12-19. The owner decides.
- On the candidate side, `decider`'s advice of 2026-12-17 to "hold new candidate `ph.x` runs at 1.0d-14 and
  treat verdicts already made as provisional", which it calls the owner's call, still waits for the owner (q-point
  3's result subsection notes that its words can be read two ways). The evidence on the size of the
  threshold's effect is still q-point 3's; this result is consistent with it and does not add to it.

**Open, for the owner.**

- Whether to split TD's line with a run of Γ alone at `1.0d-14` under the default mixing on cascadelake, and
  whether to add `decider`'s third run beside it; both bear on point 5 of its report ("Against `decider`'s
  advice of 2026-12-17", above), and the main session recommends the first, with the second beside it
  ("Readings", above).
- The rest of A: its rules, a script and `decider`'s advice before any of it is submitted.
- The `tr2_ph` of candidate runs, and how verdicts already made are treated: a change to a pass/fail rule, so
  `decider` first, then the owner. A rerun of one candidate q-point would keep its results under
  `data/raw/hazel/`.
- Still open from before: the run of record and the 0.1 cm⁻¹ limit.

## Γ alone at the looser stopping test, 2026-12-19

One run of the Zr6Ga2Ni benchmark's Γ (q-point 1) alone, at `tr2_ph = 1.0d-14` under the default mixing, held
to cascadelake nodes, and read against `zr6ga2ni-q1-td`. This section is about the benchmark only, which the
privacy rule exempts; it holds no λ, and no candidate result was read for it. Nothing in it changes the rules or
the scripts of the two stopping-test sections above: `scripts/hpc/threshold_check.py`,
`scripts/hpc/gamma_threshold_check.py`, their rules subsections and the four SHA-256 values that
`tests/test_threshold_check.py` and `tests/test_gamma_threshold_check.py` hold for them are as they were in
`4745299`. The new script, `scripts/hpc/gamma_loose_check.py`, loads `threshold_check.py` unchanged and sets
four of its names, as `gamma_threshold_check.py` does ("The script", below).

### The owner's choice (2026-12-19)

The main session's report of the Γ result, sent after `4745299` was pushed, recommended [Likely] "before
writing rules for plan A, run Γ alone at 1.0d-14 with the default mixing on cascadelake", and "Add `decider`'s
third run beside it if both fit in one round", and ended "Should I write the rules and script for the Γ-alone
run at the loose setting?". The app's box asked "Write the rules and script for the Γ-alone run at the loose
setting?" with two buttons, "Write the Γ run plan" and "Not now", and the owner answered with the first. Read
here as: rules and a script for that one run, written and pushed before anything is made on Hazel. `decider`'s
third run is not in them; the main session said in chat before it began that "`decider`'s third run stays out
unless you add it". The same report put "about 70% that the Γ-alone run shows the stopping rule moved Γ by more
than 0.5 cm⁻¹" [Speculative]. That says more than the run can show: the run reads a move between two runs whose
`ph.in` files differ in the threshold alone, and other things may differ between them ("What this run can and
cannot show", below).

### The rules, written before the run was submitted

1. **The run.** One folder is made from `zr6ga2ni-full-nk4` as `zr6ga2ni-q1-td` was:

   | Folder | `ph.in` | Mixing | `tr2_ph` |
   | --- | --- | --- | --- |
   | `zr6ga2ni-q1-ld` | `zr6ga2ni-full-nk4`'s with the recipe's edit for q-point 1 (`recover  = .false.`, `start_q  = 1`, `last_q   = 1`) | default | `1.0d-14` |

   So its `ph.in` differs from `zr6ga2ni-q1-td`'s in the `tr2_ph` line alone, and from `zr6ga2ni-full-nk4`'s
   in the recipe's edit alone. It runs as the chain's `ph` step with 16 MPI processes, 4 pools and one thread
   for each process, held to nodes with the feature `cascadelake`, with a time limit of **08:00:00**. A job
   stopped at its limit is not resumed; it is no evidence (item 2).
2. **Evidence.** The run is evidence only when its job ended `COMPLETED` and its folder passes the checks of
   item 2 of the q-point 3 rules, read for Γ: the `.dyn1` file for the q-vector of Γ, Γ's coupling files, the
   "convergence threshold" of `1.0d-14`, `alpha_mix` 0.7 on every iteration, every piece's last `|ddv_scf|^2`
   printed and not above the threshold, and the program, version, MPI processes, pools and threads for each
   process that `zr6ga2ni-q1-td`'s `ph.out` names for Γ. Its `ph.out` must not be byte for byte that of
   `zr6ga2ni-q1-a`, `zr6ga2ni-full-nk4`, `zr6ga2ni-full`, `zr6ga2ni-smoke`, `zr6ga2ni-q1-td` or
   `zr6ga2ni-q1-ta`, and its `zr6ga2ni.dyn1` not byte for byte that of any of these six. Five of them are the
   benchmark's run folders in `rtsc/` that this file shows as having begun Γ, by the jobs it records. The
   sixth, `zr6ga2ni-smoke`, is the folder that this file's first planned commands name for a smoke run of the
   benchmark; it does not show that run made, and the folder is looked for in case it was. Left out are
   `zr6ga2ni-nk4`, the timing copy stopped at its one-hour limit before Γ ended, and the two joined folders,
   whose Γ files are copies of `zr6ga2ni-full-nk4`'s or `zr6ga2ni-q1-a`'s and so are refused by the same
   comparison of contents. A copy of `zr6ga2ni-full-nk4`'s `zr6ga2ni.dyn1`, which had the same
   settings, would give ABOVE 0.5 at X = 1.7065; it is refused too,
   because even the unchanged repeat at q-point 3 wrote figures of its own, 0.0001 cm⁻¹ from its run's
   ("Steps 1 to 6 as run, and the result: CLOSES AND REPEATS, 2026-12-16 and 2026-12-17", above), and the new run is not made as
   `zr6ga2ni-full-nk4` was. Item 3 of the q-point 3 rules counted two files that are the same byte for byte as
   an exact repeat; this run does not. Where this list and `run_state()` of
   `scripts/hpc/threshold_check.py` as `scripts/hpc/gamma_loose_check.py` runs it, with that script's own
   `check()`, differ, the scripts committed together with this section apply. Any other end, a "No
   convergence" included, is **no evidence**.
3. **The comparisons.** Each is of two `zr6ga2ni.dyn1` files by the comparison tool's own reader: the 24 modes
   besides the three translations, and the worst difference.
   - **The one that is read:** `zr6ga2ni-q1-ld` against `zr6ga2ni-q1-td`, two runs of Γ alone whose `ph.in` files differ in the `tr2_ph` line alone. Its worst difference, as printed with four decimals, is called X below.
   - **With no limit on it:** `zr6ga2ni-q1-ld` against `zr6ga2ni-full-nk4`, two runs at `1.0d-14` under the default mixing whose `ph.in` files differ in the recipe's edit alone: Γ alone against Γ computed first in a run of all six q-points.
   - Each is followed by the six translations of its two files, printed with no limit on them.
   - Before either, the files compared on 2026-12-19 are read again: `zr6ga2ni-full-nk4`'s `zr6ga2ni.dyn0`
     must give Γ as its first q-vector, and the worst differences must still print as **3.0913 cm⁻¹**
     (`zr6ga2ni-full-nk4` against `zr6ga2ni-q1-a`), **1.7065 cm⁻¹** (`zr6ga2ni-full-nk4` against
     `zr6ga2ni-q1-td`) and **0.0466 cm⁻¹** (`zr6ga2ni-q1-td` against `zr6ga2ni-q1-ta`). Unless all three do, and `zr6ga2ni-q1-td`'s `ph.in` is the new run's with its `tr2_ph` line changed to `1.0d-18`, nothing is judged.
     `zr6ga2ni-full-nk4`'s program, version, MPI processes, pools and threads for each process are printed
     beside `zr6ga2ni-q1-td`'s and are not required to match them; a difference is printed with no verdict on
     it.
4. **The three results.** A result is given only when the run is evidence. Each name says what was observed
   and no more; the reading beside it is an inference, with its label. The figure 0.5 cm⁻¹ is `decider`'s,
   from point 5 of its report on the q-point 3 result ("`decider`, consulted 2026-12-17", above), which named
   Γ moving by less than 0.5 cm⁻¹ at `1.0d-18` as something that would leave the rest of its option A less
   worth doing; no test stands behind it. The band of 0.05 cm⁻¹ on each side of it is the main session's,
   about the 0.0466 cm⁻¹ by which the two tight runs differ, since no tight run has been repeated.
   - **ABOVE 0.5:** X above 0.55. Reading [Likely then]: Γ computed alone moved by more than 0.55 cm⁻¹ at its
     worst mode between two runs whose `ph.in` files differ in the stopping threshold alone, and the threshold
     is the likeliest cause of that move; the node, the shell, a shared node and the spread between repeats
     are not ruled out ("What this run can and cannot show", below). On the line of `zr6ga2ni-q1-td`, read in
     its sense, the second condition of point 5 is then not met, and by that point its advice on the rest of A
     stands.
   - **BELOW 0.5:** X below 0.45. Reading [Likely then]: Γ computed alone moved by less than 0.45 cm⁻¹ at
     every mode between those two runs, so on the line of `zr6ga2ni-q1-td`, read in its sense, the second
     condition of point 5 is met, and by that point the rest of A would be less worth doing. Then, by
     arithmetic [Certain then], `zr6ga2ni-q1-ld` and
     `zr6ga2ni-full-nk4` differ at their worst mode by at least 1.7065 − X, less at most 0.0001 for rounding,
     so by more than 1.25 cm⁻¹, because the comparison tool pairs the modes of each file by rising frequency
     and so the mode at which `zr6ga2ni-q1-td` moved 1.7065 cm⁻¹ is paired the same way in all three files.
     What causes that difference [Speculative then] is not read by this run.
   - **NEAR 0.5:** X from 0.45 to 0.55, both included. The readings are not told apart.
   - While the job is queued or running the result is "not yet". Once it is not, a run that is not evidence
     makes the result "no evidence". A read that cannot be made (for example when `sacct` gives no single
     state, or the files read again are not what they were) gives "cannot judge".
   - The line with no limit is printed with every result and gives none. Reading of it [Speculative then]: if
     small, the recipe's edit does not move Γ at `1.0d-14`, as an unchanged run at q-point 3 repeated to 0.0001
     cm⁻¹; if large, the edit does, or one of the other differences that "What this run can and cannot show",
     below, lists for this line, and this run cannot tell which.
   - **No limit or rule is changed by any of them.** The 0.1 cm⁻¹, rule 1, the candidate rule and the recipe
     for the benchmark stay as they are, and no λ is read. Point 5 is advice, not a rule. The rest of A has no
     rules or script, and `decider` is consulted before it whatever the result. What follows each result is the
     owner's to decide.
5. **No change after a result.** The run, its settings, the band and the names of the results are constants
   in `scripts/hpc/gamma_loose_check.py` and in `scripts/hpc/threshold_check.py`, which it loads unchanged, and
   neither has an option that changes them. A test
   (`test_the_loose_gamma_rules_are_the_ones_written_down_before_the_run` in `tests/test_gamma_loose_check.py`)
   checks them against the sentences of this subsection that state them, and holds two SHA-256 values: of this
   subsection, from its heading to the next heading of its level, with every run of spaces and line breaks
   counted as one space; and of the text of `scripts/hpc/gamma_loose_check.py`, with each line ending read as a
   line feed. Another test checks that `scripts/hpc/threshold_check.py`, read as bytes, still has the SHA-256
   that `tests/test_threshold_check.py` holds for it. That is a guard against a change that goes unnoticed, not
   against one made on purpose. It does not cover the modules that `threshold_check.py` imports (item 5 of the
   q-point 3 rules names them) or the chain script. A limit, the run or what counts as evidence can be changed
   only by a new commit made before the run is submitted. If a fault of either script or of one of those
   modules is found after that, it is corrected by a commit that names the fault, and the record keeps what
   `check` printed before the correction beside what it prints after it.

**What this run can and cannot show.**
- It splits one line: how far `zr6ga2ni-q1-td` moved from `zr6ga2ni-full-nk4`, the line that the reading
  written before the Γ runs named for point 5. It reads nothing on how far `zr6ga2ni-q1-ta` moved from
  `zr6ga2ni-q1-a` (`decider`'s third run would), on the node types, on q-points 2, 4, 5 and 6, on the
  candidates, or on λ.
- X is not a pure measure of the threshold. The two runs may also differ in the node (`zr6ga2ni-q1-td` ran on
  c007n01; `check` prints the new run's node), in the shell each job was sent from (the notes that step 4 of
  the Γ runs printed are recorded above; the new run's are pasted at its step 4), and in whether the node was
  shared (not read for either). The spread between repeated tight runs has not been measured, at Γ or
  anywhere; a loose run at q-point 3 repeated to 0.0001 cm⁻¹ on another cascadelake node.
- The line with no limit holds the recipe's edit together with a change of node from c021n04, the shell
  (`zr6ga2ni-full-nk4`'s was not recorded), whether either node was shared, the spread between repeats, and the
  way the run was set going (an all-q run of the chain).
- Point 5 also names Γ's translations "not near zero at `1.0d-18`". This run does not read that condition:
  `zr6ga2ni-q1-td`'s translations at `1.0d-18` are recorded above and read there as near zero [Likely]. How far
  they shrank between the two runs is printed beside X, as the reading written before the Γ runs asked ("how
  much each run's translations shrank against its loose run's is the read that bears on it").
- No test stands behind the 0.5 cm⁻¹, as none stands behind the 0.1.

**Predictions [Speculative].**

| Outcome | Chance |
| --- | --- |
| ABOVE 0.5 | 78% |
| NEAR 0.5 | 3% |
| BELOW 0.5 | 12% |
| No evidence | 7% |

The bases: (a) if the recipe's edit does not move Γ at `1.0d-14`, X is about 1.7. An unchanged run at q-point 3
repeated to 0.0001 cm⁻¹, but the new run is not made as `zr6ga2ni-full-nk4` was, and no run of the benchmark
has compared one q-point alone with the same q-point in an all-q run. On aluminium, the q-points computed in
split folders agreed with an unsplit run within the tolerances fixed beforehand (frequencies within 0.0075
cm⁻¹ at worst; "Test of the recipe on aluminium", above), but that test checked the bookkeeping, in a cell of
one atom whose Γ holds only the three translations, so it says nothing of Γ's 24 other modes here. (b) Mode 3 moved by −1.7065 cm⁻¹ on the line of `zr6ga2ni-q1-td` and by −1.5523 on that
of `zr6ga2ni-q1-ta`, whose other changes differ (the recipe's edit on one, the node type on the other); a cause
common to both lines, such as the threshold, would give that, and it is not the only reading. (c) At q-point 3,
with no change of node type, tightening moved the runs by up to 3.8532 and 4.3432 cm⁻¹. A claim of the same kind
as (a), `decider`'s working claim of 2026-12-11 that the mixing changes the route and not the answer, failed at
Γ and at q-point 3. The main session's report put 70% on a move of more than 0.5 cm⁻¹; the 78% here weighs (b),
which that report did not. No evidence: of the four jobs that began Γ at `1.0d-14`, the three that were given the
time to finish it (2524443, 2537615 and 2702043) computed it to its end, though the first two ended FAILED
later, at q-point 2; the fourth, 2526207, was the one-hour timing copy, stopped at its limit as planned.

**Time [Speculative].** About 2.2 to 3.7 hours, on 16 of a cascadelake node's 32 CPUs. The basis: under the
same mixing and threshold `zr6ga2ni-full-nk4` had done Γ's last piece at 10398.6 s on c021n04, about 2.95 hours
with the 223 s that "Time" of the Γ rules added for the job's start-up and what follows the last piece; the
range is 0.75 to 1.25 times that. 1.25 allows for the repeat at q-point 3, which took 1.155 times as long as the
run it repeated (03:39:15 against 03:09:53) on a node it shared with a tight run; 0.75 for a faster node, from
TA's seconds per iteration, 0.755 to 0.907 of TD's on another cascadelake node, which mixes the node with the
mixing. The basis cannot show the speed of the node the job gets, whether it is shared, or whether Γ alone
starts up as Γ in the all-q run did. `zr6ga2ni-q1-td`, the same `ph.in` at `1.0d-18`, took 05:09:53. The limit
of 08:00:00 is about twice the top of the range. In core-hours, about 35 to 60, and at most 128 if the job runs
to its limit; `decider` put a run at `1.0d-14` on cascadelake at about 50 to 65 [Speculative, `decider`'s
figure]. No hour (TRES-minute) limit is known on the account or on QOS `normal` (the reads of 2026-12-10 and of
the section of 2026-12-12). The wait in the queue is not known.

**Space.** The new folder starts as a copy of the base's `tmp/` without `_ph0` (5.5G and 272 files), and `ph.x`
then writes its own `_ph0`; `zr6ga2ni-q1-a`'s held 441M in 46 files. So about 6 GB and 320 files. The last
`quota_display`, of 2026-12-17, showed 1.709 TB of 20.00 TB and 474,818 of 1,000,000 files in use, before the
folders of `zr6ga2ni-q1-td` and `zr6ga2ni-q1-ta` were made; step 2 below reads it again.

### Where this goes beyond what the owner chose

Each of these is the main session's choice; the owner has not been asked about them.

- **The time limit,** 08:00:00.
- **What counts as evidence, the comparisons, the three printed values read again, the band from 0.45 to 0.55,
  the names of the three results and the readings beside them** (items 2 to 4).
- **The reference for how `ph.x` ran:** `zr6ga2ni-q1-td`'s `ph.out`, the run that X compares with.
- **The line with no limit** against `zr6ga2ni-full-nk4`.
- **No repeat,** and no `decider` pass on these rules. Of the four triggers for `decider` in `AGENTS.md`, two
  do not fire: no pass/fail rule or ranking is changed, and no decision of the owner is reversed. The fourth,
  two rounds in which the main session and `reviewer` still disagree, fired while these rules were written:
  the first and the second review passes each found that a `zr6ga2ni.dyn1` copied from `zr6ga2ni-full-nk4`
  was not refused, the main session declined both times, and it did not see the trigger until the third pass.
  It then gave up the decline on the record's evidence (item 2), so that no disagreement is left. Whether
  giving way settles a trigger that has fired, or a `decider` pass is still owed, is the owner's to rule on.
  The first trigger, a compute campaign of more than a day of wall time, turns on the wait: the job's limit is
  8 hours, and on the wider reading that F43 asks for, the wait in the queue counts too, and it would have to
  pass 16 hours to take this job past a day. It is not known for this job. The longest wait found on record is
  at least about 4.5 hours: q-point 6's mixing rerun, which was not held to a node type, started about 4.5
  hours after q-point 3's, though one command submitted both and `squeue` showed both `PENDING` after it, so
  q-point 3's own wait, which was not recorded, comes on top (above). The three q-point
  3 jobs held to cascadelake started 24 and 25 s after they were submitted, and the two Γ jobs of 2026-12-17
  about five minutes after the owner pasted the output of their submission, if Hazel's clock is UTC−5
  [Likely]. So the main session judged that the first trigger does not fire [Likely]. Both this and the
  fourth trigger are put to the owner in the reply that reports this section, and a `decider` pass is made
  before step 5 if the owner asks for one.
- **The script,** which loads `threshold_check.py` unchanged under a name of its own and sets four of its names
  (`N`, `RUNS`, `EARLIER_WORST` and `wanted_ph_in`), so that the submit and the reading of a run are the code
  that ran the q-point 3 and Γ runs.

### The script

`scripts/hpc/gamma_loose_check.py` has the three steps of `threshold_check.py`, with its exit statuses for
`prepare` and `submit`: `prepare` makes the folder (it refuses unless the base holds `pp/`, `run/tmp/`,
`package.json`, `CHAIN_MODE.txt` and the two ground-state files that the copy is checked against, the base's
`ph.in` holds `recover  = .true.` and `tr2_ph   = 1.0d-14` once each, `zr6ga2ni-q1-a`'s `ph.in` is the base's with the recipe's edit and
the two mixing lines, `zr6ga2ni-q1-td`'s is the new run's with its `tr2_ph` line changed to `1.0d-18`, and
`CHAIN_MODE.txt` says `mode=full`; the `ph.in` is written and read back); `submit` is `threshold_check.py`'s,
with the `.submitting` file, the dry run compared before anything is sent, and `--constraint=cascadelake` on
the `ph` job; `check` prints a line for the run, then the setup line, the line of the files read again, the two
comparisons, each followed by its translations, and last a line that begins `RESULT:`. Read the verdict from
that line together with the exit status: 0 ABOVE 0.5; 4 BELOW 0.5; 7 NEAR 0.5; 3 not yet; 5 no evidence; 2
cannot judge, or usage; 6 the tool failed. `--modes` adds the mode-by-mode tables of the two comparisons. It
reads no λ and no coupling value. Its tests, `tests/test_gamma_loose_check.py`, run it on the folders of the
other tests of these tools (the benchmark's own inputs, with made-up frequencies, the three files read again
made to differ by the three printed values) with stand-ins for `sbatch`, `scancel` and `sacct`.

A mutation check, run by a harness in the session scratchpad on a copy of the tree, made small changes to the
parts of the script that are its own and not `threshold_check.py`'s, one at a time, and ran this test file
without its hash test, which every change to the script fails. From the second run on, a change counted as
caught only when a named test failed, not when pytest stopped with an error (in the first, every change counted
as caught had made a test fail). The first run, of 42 changes to the first draft, found two that no test
caught: the check that the base's files are there before anything is copied, and the usage error for a folder
that is not there. After a test was added for each, and the first review's changes were made, a second run, of
45 changes (three new, for the copy checks), found each caught by a test. Neither run changed how `main()` ends
a step that failed, was interrupted or met a fault of the tool; a second review found that no test caught a
change there, a test was added, and a third run, of five changes to that part alone, found each caught (one of
the five, first written so that the script no longer parsed, was run again as a change that keeps it valid). A
third review led to a change of the script: a `zr6ga2ni.dyn1` copied from `zr6ga2ni-full-nk4` is refused as
well, and the note that the line with no limit gave for two files that are the same, which that change made
unreachable, was taken out. A fourth run, of 50 changes to the script of that time, found each caught by a
named test. A fourth review found that the copy checks left out `zr6ga2ni-full`, whose job computed Γ to its
end. It was added to them (item 2), and so was `zr6ga2ni-smoke`, which the main session then took from a search
of this file for folder names and described as having begun Γ; a fifth review found that this file shows no
such run, and the descriptions now say so (item 2). A test case was added for each file of each, and a fifth
run, of 57 changes (seven new, for the two folders, and seven changed to fit the new lists) to the script whose
SHA-256 is `c9c03fb3d4e8de79d63593434c8e362e064ee35501adeb0fce2072167c78494a`, with the test file whose
SHA-256 is `bf920b50f7f405540d6bab0bb104a41841795713c953638c2550c313419a6062` (it differs from the one committed with this section in the two
hashes of the test that every run leaves out), found each caught by a named test. The script committed with
this section differs from that one in its description and one comment alone. One change was left out of all five lists as making no difference: leaving out `prepare`'s
own writing of the run's `ph.in`, which `mixing.build` has already written with the same text, because the
run's `tr2_ph` is the base's. The branch for a write that fails was changed in none of them. The harness does
not outlive the container.

Two things `check` leaves to the reader. When the run's program, version, MPI processes, pools or threads
differ, the message comes from `threshold_check.py` and ends "and the two earlier runs as …"; here the figures
it gives there are `zr6ga2ni-q1-td`'s alone. And `check` does not read the type of the node the job ran on;
step 6 below reads it.

### The commands for Hazel

For the Hazel login prompt (not a shell inside a job), in `bash`, after the `PATH` line of "First Hazel day"
and, with `GROUP` set to the project's group on Hazel (its name is not written in this repository),
`export WORK=/share/$GROUP/$USER`. None has been run on Hazel. Steps 3 to 6 were run here as written on a
stand-in: the folders of the tests, with stand-ins for `sbatch`, `scancel` and `sacct`, and without `squeue`,
`sinfo` and `quota_display`. What each step says to expect is what was printed there, except the paths, the job
numbers and what the real `sacct`, `squeue`, `sinfo` and `quota_display` print; the stand-in's `sacct` printed
nothing before the job was made to end, so its `check` said `cannot judge` then.

**1. The clone** (it was at `337acf8` after step 1 of the Γ runs). First what it holds now, which changes
nothing:

```bash
cd $WORK/RT-SuperConductor && git status --short --branch -- scripts | head -n 20
```

If the first line does not name `claude/practical-tesla-ctf6oq`, or any line follows it, stop there.
Otherwise this moves the clone forward; the last line should be `1`:

```bash
cd $WORK/RT-SuperConductor && git fetch origin claude/practical-tesla-ctf6oq && git merge --ff-only FETCH_HEAD; echo "rc=$?"; git log -1 --oneline; grep -c 'READ_AT, BAND = 0.5, (0.45, 0.55)' scripts/hpc/gamma_loose_check.py
```

**2. Space, before anything is made.** It changes nothing. Stop if the allowance has less than about 15 GB or
2,000 files to spare:

```bash
quota_display
```

**3. Make the folder.** It copies about 5.5 GB on the login node. It should print the line below, with the
full path in place of `…`, and `rc=0`. A line that begins `refusing:` says why, and nothing was created:

```
ld: made …/zr6ga2ni-q1-ld (tr2_ph = 1.0d-14, default mixing)
```

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_loose_check.py prepare $WORK/rtsc; echo "rc=$?"
```

Then the new `ph.in` against `zr6ga2ni-q1-td`'s: the `tr2_ph` line changed from `1.0d-18` to `1.0d-14`, and
nothing else. (`diff` ends with status 1 when two files differ, so no status is printed here.)

```bash
cd $WORK/rtsc && diff zr6ga2ni-q1-td/run/ph.in zr6ga2ni-q1-ld/run/ph.in
```

**4. The dry run.** It should print, in this order: a line `== ld: …, time limit 08:00:00`; "resuming at ph";
`staged OK`; two `skipped` lines; one `sbatch` line with `--job-name=rtsc-zr6ga2ni-ph`, `--ntasks=16`,
`--time=08:00:00`, `--export=ALL,OMP_NUM_THREADS=1`, `--constraint=cascadelake`, no `--mem`, and
`--wrap="mpirun -np 16 ph.x -nk 4 -in ph.in > ph.out"`; and four `dry-` lines. At the end, `rc=0`. A line that
begins `refusing:` or `FAILED:`, with `rc=1` or `rc=3`, says what differed or what failed: stop there, and do
not run step 5. Before the `==` line there can be lines that begin `note: the shell sets`; on 2026-12-16 and
2026-12-17 the shell gave the two recorded in "Steps 1 to 6 as run" of q-point 3, above. If they name anything
else, paste them before step 5. The filter hides only the `sbatch` lines of the three steps that follow `ph`:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_loose_check.py submit --dry-run $WORK/rtsc 2>&1 | grep -v -E 'job-name=rtsc-zr6ga2ni-(q2r|matdyn|report) '; echo "rc=${PIPESTATUS[0]}"
```

**5. Submit.** It makes the dry run again and compares it, then prints the `==` line, "resuming at ph",
`staged OK`, the two `skipped` lines, four lines of a step and its job number (`ph`, `q2r`, `matdyn`,
`report`), `ld: cancelled the jobs queued behind ph: …` with the last three numbers, and `ld: ph job …
submitted, its job numbers kept in …/zr6ga2ni-q1-ld.ids`; then `rc=0`. `squeue` should show one
`rtsc-zr6ga2ni-ph` job and none of the three steps behind it (jobs of other runs may be listed too), and `find`
should print nothing. Any other end is read as for q-point 3 (step 5 of "The commands for Hazel" of that
section):

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_loose_check.py submit $WORK/rtsc; echo "rc=$?"; squeue -u $USER -o "%.10i %.24j %.8T %.10M %.10l %R"; find $WORK/rtsc -maxdepth 1 -name '*.submitting'
```

**6. The job, and the result.** Not before step 5 has printed `rc=0`. This lists the job by the number that
step 5 kept; before step 5 has run, `ls` says that the `.ids` file is not there and `sacct` is not run:

```bash
cd $WORK/rtsc && ls zr6ga2ni-q1-ld.ids && sacct -X -j $(awk '$1=="ph"{print $2}' zr6ga2ni-q1-ld.ids) -o JobID,JobName%24,State,Start,Elapsed,Timelimit,NodeList%20
```

Once the job has started, the type of its node; while it has not, it prints nothing after the `ls` line:

```bash
cd $WORK/rtsc && ls zr6ga2ni-q1-ld.ids && node=$(sacct -X -n -P -j $(awk '$1=="ph"{print $2}' zr6ga2ni-q1-ld.ids) -o NodeList | grep -v -E '^(None assigned)?$' | sort -u | paste -sd,) && [ -n "$node" ] && echo "$node" && sinfo -N -h -n "$node" -o "%N %c %f" | sort -u
```

The node's line should hold `cascadelake`.

The result, with the two mode tables. While the job is queued or running it ends `RESULT: not yet` with
`rc=3`. It prints 24 frequencies and three translations for each file it tabulates, and no λ:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/gamma_loose_check.py check --modes $WORK/rtsc; echo "rc=$?"
```

How the run reached its stopping test: each piece's iterations and its first, last and lowest error. While the
job has not started, it prints only that it could not read the `ph.out`, and `rc=2`:

```bash
cd $WORK/RT-SuperConductor && python3 scripts/hpc/phonon_convergence_table.py $WORK/rtsc/zr6ga2ni-q1-ld/run/ph.out; echo "rc=$?"
```

### Next, and still open

- A `reviewer` pass, the push, then steps 1 to 5 on Hazel, and step 6 once the job has ended.
- For the owner: whether to add `decider`'s third run, `zr6ga2ni-q1-a`'s `ph.in` unchanged (0.3 mixing,
  `1.0d-14`) on cascadelake, which would split the line of `zr6ga2ni-q1-ta`: how far Γ at `1.0d-14` moves
  between `zr6ga2ni-q1-a`'s run on haswell and the same `ph.in` on cascadelake, where the node, the shell and
  whether the node was shared may also differ. It is not in these rules; adding it means a new commit before
  this run is submitted (item 5), or a later round with rules of its own.
- For the owner, raised by the review of this section and not in these rules: a read that costs no compute,
  `zr6ga2ni-full`'s `zr6ga2ni.dyn1` (job 2524443, Γ at `1.0d-14` under the default mixing, without pools, on
  c020n04) against `zr6ga2ni-full-nk4`'s, by `scripts/compare_phonon_runs.py`. The two are loose runs of Γ
  computed first in an all-q run; they differ in their pools and their node at least. It would show how far
  two such loose runs of Γ can differ, which bears on how X and the line with no limit are read [Likely].
  Whether that file is still on Hazel was not checked.
- Still open from before: the rest of A (its rules, a script and `decider`'s advice before any of it is
  submitted); the `tr2_ph` of candidate runs and how verdicts already made are treated (`decider` first, then
  the owner); the run of record and the 0.1 cm⁻¹ limit.

### Steps 2 to 4 as run, `decider`'s report and the free read: the run is parked, 2026-12-23

`zr6ga2ni-q1-ld` was made on Hazel and **not submitted**, as far as the owner's pastes show. The owner parked it
after a read of two older runs. This subsection holds benchmark figures only and no λ, and no candidate result
was read for it. The rules, `scripts/hpc/gamma_loose_check.py` and the SHA-256 values the tests hold are
unchanged.

**What was run on Hazel (from the owner's pastes of 2026-12-23).**

- `squeue -u $USER` listed no job. The outputs of step 1 and of the `diff` in step 3 were not pasted, so the
  clone's commit is not known from them.
- Step 2: `quota_display` gave the group's share as 1.042 TB of 20.00 TB and 392,347 of 1,000,000 files. The last
  read, of 2026-12-17, was 1.709 TB and 474,818 files. What was removed, and by whom or what, is not known.
- Step 3: `ld: made …/zr6ga2ni-q1-ld (tr2_ph = 1.0d-14, default mixing)` and `rc=0`.
- Step 4: the two notes named the same variables as on 2026-12-17; then the `==` line with 08:00:00, "resuming at
  ph", `staged OK`, two `skipped` lines, one `sbatch` line with the options step 4 lists and no `--mem`, four
  `dry-` lines and `rc=0`.
- Step 5 was not given to the owner on 2026-12-23, and the owner did not run it in what was pasted.

**`decider`, consulted 2026-12-23** (a summary in the main session's words, by its own numbering; the brief and the
report are in the session record and not in this repository). It was asked because the fourth trigger had fired
("Where this goes beyond what the owner chose", above). The owner had been asked several times since 2026-12-19
whether to skip the pass and had not answered, so the main session ran it. The brief gave four options: A, submit
as the rules stand; B, add `decider`'s third run; C, change the rules or the script first; D, do not run it.

1. Hidden assumption: that X can change a decision; it holds "only weakly [Likely]". The rules put ABOVE at 78%,
   `decider` is consulted before the rest of A whatever the result, and BELOW would leave two loose runs more than
   1.25 cm⁻¹ apart, unexplained. The run's better product is the line with no limit, the first read of Γ alone
   against Γ in an all-q run, which bears on the split-and-join recipe.
2. Recommendation: A, "70% [Speculative]", after the free read, and without holding up the rest of A or the
   question of the candidates' threshold. On the guard: refusing the copied `.dyn1` is right [Likely], and the
   disagreement is settled in substance [Likely]; whether the pass was owed is the owner's ruling. It found no
   blocking flaw [Likely]. Not worth a new hash: the reading of BELOW, that no spread between loose runs of Γ had
   been measured, and that the software is compared only by program, version, processes, pools and threads.
3. Strongest argument against: option D. Point 5 of its report of 2026-12-17 is, as written, already not met;
   q-point 3 shows the threshold's effect without a node confound ([Likely] there); and the real cost is the
   record of the result, not the core-hours. For A: the rules, script and tests are sunk, and D leaves TD's line
   unsplit. B: not in this round, because a new commit and its reviews have cost more than the compute they guard,
   and because the third run bears mostly on the node type, so on the candidate side; it should have a round of its
   own.
4. Risks. Biggest: ABOVE retold as "the threshold caused it". Most likely failure: something the script needs has
   gone from Hazel. Opportunity cost: attention kept from the candidates' `tr2_ph`, "which matters more".
   Missing from the brief: the time to record and review the result, and the queue wait (the brief does say that
   the wait is not known).
5. What would change it: the free read above about 0.55 cm⁻¹, on which "ABOVE would be nearly uninformative, and I
   would lean to D"; agreement to about 0.001 would make the run most informative; the base's or
   `zr6ga2ni-q1-td`'s files being gone.
6. Cheapest next step: the free read before submitting, with the 0.55 line written into chat before it is read. It
   names as confounds the pools, the node (c020n04 against c021n04, both cascadelake) and [Likely] ground states
   computed separately, where the new run shares `zr6ga2ni-full-nk4`'s. "If the file is gone, submit anyway."

It did not check anything on Hazel, `run_state()` and the comparison reader, the test file beyond its hashes, the
`ph.in` and SCF jobs of `zr6ga2ni-full`, or the session record, and it did not run the tests.

**The reading written before the read.** The main session put this to the owner in chat with the command, before
the output was seen: at 0.55 cm⁻¹ or less, submit; above it, "Don't submit yet, and we talk first." It added that
the two runs also differ in how the work was split across processors and in their node, "So a large difference
would mean stop and think, not automatically cancel." It is not one of the rules above. No test stands behind the
0.55, which is the top of their band.

**The free read [Certain, as printed].** `zr6ga2ni-full` (job 2524443) against `zr6ga2ni-full-nk4` (job 2537615),
both Γ at `1.0d-14` under the default mixing, computed first in an all-q run. It was not a new idea. "Pool test and
two benchmark runs, 2026-12-10", above, records that `decider` advised comparing "the two runs' Γ dynamical
matrices once both have finished Γ", and says that they "should agree to numerical noise [Likely; not yet
checked]". It was made 13 days later.

- `ph.in: same` and `scf.in: same`; the total energy in both `scf.out` files is −1249.19465766 Ry.
- 24 modes; worst difference **0.6509 cm⁻¹**. The tool ends `OUTSIDE the limits` with `rc=1`: its limit is the 0.1
  cm⁻¹ set for the benchmark's joins, and this pair, whose `ph.in` and `scf.in` are the same, is 6.5 times that
  limit. The tool does not name the mode, and the mode table was not run.
- The translations: −10.3737 (twice) and 13.7217 (`zr6ga2ni-full`), −12.9240 (twice) and 13.7694
  (`zr6ga2ni-full-nk4`).

**What it shows, and what it does not.**

- [Certain] Two loose runs of Γ with the same `ph.in` and the same `scf.in` differ by up to 0.6509 cm⁻¹, more than
  the line written beforehand. So the expectation of 2026-12-10 that they would agree to numerical noise did not
  hold.
- [Likely] At `1.0d-14`, Γ's frequencies depend at this level on something that should not matter.
- Which difference caused it is not known. The two runs differ in their pools (none against 4), their node, and
  the ground state each computed for itself, which the energies do not show to be the same beyond the digits
  printed. The shell each was sent from, and whether its node was shared, are not known. `scf_fit.in`, the
  pseudopotentials and the ground-state files were not compared.
- It is one pair, so it is not a measured spread.
- It does not measure the scatter that X would carry. `zr6ga2ni-q1-ld` and `zr6ga2ni-q1-td` both use 4 pools and
  start from copies of one ground state, and a repeat at q-point 3 that kept both came back within 0.0001 cm⁻¹ of
  its run. This is the strongest argument for submitting after all. The owner was given it in chat with the pools
  and the 0.0001, without the shared ground state.
- Nothing here says that `1.0d-18` removes this kind of difference. The two tight runs of Γ agree within 0.0466
  cm⁻¹ under two mixings, with the same pools and copies of one ground state; no tight run with other pools or a
  ground state of its own exists.
- It says nothing about λ, about other q-points or about other materials.

**The owner's decision (2026-12-23).** The main session recommended parking the run, "about 75% confident"
[Speculative], and asked: "Should I park the Γ run, write this result into the project record and push it to
`claude/practical-tesla-ctf6oq`?" The app's box had two buttons, "Park it and record it" and "Submit Γ run
anyway", and the owner answered with the first. Read here as: `zr6ga2ni-q1-ld` is not submitted for now, its
folder stays as it is, and its rules stand if it is taken up again. If it is, this read was made before the
submission, and the rules do not mention it.

**What stays unknown because of it.** How much of the 1.7065 cm⁻¹ by which `zr6ga2ni-q1-td` moved comes from the
threshold, so also whether the sense of the second condition of `decider`'s point 5 of 2026-12-17 is met ("Against
`decider`'s advice of 2026-12-17", above).

**Storage.** Hazel's login notice of 2026-12-16 says that files on `/share` not accessed for 30 days are deleted,
and `docs/hazel-runbook.md` that `/share` is not backed up. The benchmark's oldest runs started on 2026-12-09, so
a file not opened since then could go from about 2027-01-08 on [Likely]. Access times were not read. The main
session gave the owner a command that measures the run folders without `tmp`; no copy to backed-up storage has
been made for this subsection, and whether an earlier one exists was not checked.

**Open, for the owner.**

- The `tr2_ph` of candidate runs, and how verdicts already made are treated: `decider` first, then the owner. The
  main session recommends this next. It matters because every candidate package's `ph.in` in this repository sets
  `1.0d-14`; whether any candidate's verdict is affected is not known.
- A read that costs no compute and was not made: `scripts/hpc/compare_run_setup.py` on the same two folders, which
  compares their other inputs, their ground-state files and how `ph.x` ran. It would narrow what can have caused
  the 0.6509, and would not settle it.
- The backup of the run folders.
- The rest of A, the run of record, the 0.1 cm⁻¹ limit and `decider`'s third run, as before.

## The benchmark's fresh full run fails rule 1, and a calibration panel, 2027-01-01

- On 2026-12-27 the owner chose to send the benchmark and nine candidates at once, before the benchmark had passed. That
  set aside three earlier orders: benchmark first, small test runs first, and stability pre-checks first for `mg2rhh6`
  and `srb3c3`.
- **Zr6Ga2Ni: λ = 0.8562 at 0.020 Ry, outside 0.56 to 0.84. It fails rule 1.** [Certain] No mode is below −5 cm⁻¹.
- No candidate report of that batch has been read. By rule 1 their numbers are not used.
- What follows, with its rule written before any run: `docs/calibration-panel.md`.

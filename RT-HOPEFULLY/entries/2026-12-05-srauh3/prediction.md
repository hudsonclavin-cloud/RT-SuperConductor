# Prediction: SrAuH3

Template version: v1. Opened: 2026-12-05. Status: **retrospective.** This entry was opened after the result (the
pre-check of 2026-12-04). It is not evidence that we predicted anything in advance. It records what the repository
already said, with the files that say it, so the post-mortem has something fixed to read. Entries from here on should
be opened before their test.

## The claim, in a form that can fail
- **Compound and structure:** SrAuH3, a cubic perovskite hydride with 5 atoms. The published arrangement has Au at 1a,
  Sr at 1b and the hydrogen octahedron around Au (`docs/hazel-candidates.md`, section "Room-temperature pre-checks,
  first results"). The project's package took a different arrangement from Alexandria's entry `agm002494931`.
- **Pressure and temperature:** the claim being carried was a high predicted Tc at ambient pressure. The source,
  HTSC-2025 (Renmin, arXiv:2506.03837), lists 140 predicted high-Tc superconductors at ambient pressure, none confirmed
  by experiment (`docs/training-data-sources.md`). The project's own table of 2026-11-27 recorded that SrAuH3 is
  "stable above about 7 GPa only" [from the papers, not rechecked here].
- **What was claimed:** that SrAuH3 is a usable ambient-pressure candidate, in the sense that a Hazel run on it would
  be worth the allocation. The number claimed by others is in `docs/training-data-sources.md`; it is not repeated in this file.
- **The test:** the single-point stability pre-check (`ph.x` at one q-point, no electron-phonon step). A mode below
  −5 cm⁻¹ fails; the three zone-centre translations are left out.
- **What counts as a miss:** any counted mode below −5 cm⁻¹ at 0 GPa.
- **Our stated probability before the test:** 50% that SrAuH3 ("R1") has an imaginary mode at 0 GPa in a harmonic run.
  It is the table of outcome chances in `docs/hazel-candidates.md`, section "Room-temperature track, approved by the
  owner 2026-11-27" (row R1); the later section "Reordered by the electron-phonon network", item 3, repeats it. It is the
  only stated prior for this compound that I found.

## Numbers
None are held here. The pre-check frequencies are public in `data/benchmarks/candidates/precheck.csv` (commit `8b358fa`).
The number others published is in `docs/training-data-sources.md` and in
`RT-HOPEFULLY/data/calculated-claims-and-outcomes-2026-12-05.csv`.

## What would have changed our mind
A clean pre-check at the points that matter. It did not happen.

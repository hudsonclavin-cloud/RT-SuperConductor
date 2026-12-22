# Duplicate and novelty check of the datasets and the candidates, 2026-12-05

**Main idea:**
- **The strong checks cannot run in this container.** The ranking of record's table and the NIMS table live under
  `data/processed/`, which is built from raw archives that git does not hold. `scripts/novelty_check.py` and
  `scripts/label_audit.py` both stop on a missing file.
- **The project's own weekly audit did run, in CI.** Its last run on `main` (2026-11-30) found no near-twin pair split
  across groups, and 102 probable duplicates that carry opposite labels. Those 102 are leads for the owner's
  correction rule, not a leak.
- **"New" is only partly answered.** Of the candidates, one is a known, made compound (Li2Ta3N5). The rest are not
  found in anything we hold, but "not in our files" is not "new to the world", and no literature search was run.

Written at the owner's request of 2026-12-05. A read-only agent (the smallest model) did the first pass; I re-ran its
three most consequential claims and read the CI log. Nothing here quotes a candidate's Tc, λ, ω_log or phonon
frequency.

## What was checked, and by whom

| Check | By | Status |
| --- | --- | --- |
| Duplicates inside and across the small local files | The agent | Counts below are the agent's; [Likely], not re-run |
| Does `negative_evidence.csv` hold any negatives | The agent, then me | I re-ran it: all 23 rows say superconductivity observed |
| Are the candidates in the local Materials Project snapshot | The agent, then me | I re-ran it for the 9 formulas of `precheck.csv`, and for Li2Ta3N5, Mg2RhH6, SrB3C3 and LiB2C2 |
| The weekly label audit | CI (`.github/workflows/label-audit.yml`), read by me | Run 46455064422, 2026-11-30, `main`, success |
| Split overlap and novelty classes of the ranking of record | Nobody | **Not run**: needs `data/processed/` |
| Literature novelty | Nobody | **Not run**: needs a literature search |

## Duplicates

- **CI, 2026-11-30 [Certain, from the run's log]:** 13,644 rows scanned, 9,765 out of fold, `near_twin_pairs_split_across_groups = 0`,
  **102 probable duplicates**. The scanner defines these as two rows with the same elements within 0.005 on every
  element and opposite labels (`scripts/label_audit.py`). Whether the 102 have been triaged is not recorded here; the
  workflow opens an issue, "Label audit: leads to check". The run succeeded, and the workflow stops if the rebuilt
  table's checksum differs from `docs/scratchnet-data.json`.
- **Local files, the agent's counts [Likely]:**
  - `data/training/external/supercon-mtg/SuperCon_MTG.csv`: 13,731 rows, 13,246 distinct compositions, 349 duplicate
    groups. The largest are cuprate doping variants and a repeated elemental entry.
  - `data/training/physics-target-characteristics.csv`: 1,057 rows, 955 distinct, 80 duplicate groups.
  - `harmonized_supercon.csv` is a 26-row demonstration subset, mostly synthetic, with 5 duplicate groups.
  - 104 compositions are positive in one local file and negative in another; 16 are both within SuperCon-MTG alone.
    Compare the audit's own rule for cuprates, where a doping series really crosses from insulator to superconductor.
  - `sc-benchmark-oof.csv.gz`: 211 compositions have more than one Materials Project id, and in every model and repeat
    none of them spans folds.
- **A misreading to set aside.** The agent called `negative_evidence.csv` a file with no negatives. It is the record of
  null labels that were checked against the literature (`scripts/label_audit.py`, docstring). Every row saying
  "superconductivity observed" means the null label was contradicted [Likely: I read the docstring, not the rows'
  review history].

## Are the candidates new

Candidates here are the formulas in `data/benchmarks/candidates/precheck.csv` (9) and the other candidate folders.

- **In the local Materials Project snapshot** (`data/candidates/mp-stable-summary.csv.gz`) [Certain]:
  - Li2Ta3N5: **a made compound** (`theoretical` is false, ICSD id present). It is not a new material.
  - LiGaIr, LiMgPb2, LiRuN, NaMgPb2, SbTe2: theoretical entries. Re3Ir: two theoretical entries, one on the hull.
  - CsIr2P2: one theoretical entry, 5 sites, on the hull, written `Cs(PIr)2` in the snapshot.
- **Not in the snapshot** [Certain for the snapshot]: KInH3, SrAuH3, Mg2RhH6, SrB3C3 (no entry with their elements at all)
  and LiB2C2 (the entries with its elements are LiBC and LiB6C, which are other compounds).
  - **The snapshot holds only stable materials**: energy above hull at most 0.025 eV/atom, at most 20 sites
    (`docs/materials-project-snapshot.md`). "Not found" therefore means "not in that set", not "not in Materials
    Project". The agent wrote "not in MP"; that overstates it.
- **Correction, 2026-12-05, found by review.** An earlier version of this file listed CsIr2P2 as not in the snapshot
  [Certain]. That was wrong: I matched formulas as text, and the snapshot spells it differently. All of the above was
  rechecked by element set and stoichiometry. Matching by formula text is not a valid check, and the same trap applies
  to the training-file line below.
- **In any local training file** [Speculative: the agent's check, and I do not know that it matched by element set; a
  formula spelled another way would have been missed]: none of them.
- **The project's literature verdicts** [Likely, the agent's reading of `data/benchmarks/rung4/literature-check*.csv`]:
  `not_found_as_made` for Re3Ir, SbTe2, NaMgPb2, LiMgPb2, LiRuN and CsIr2P2, with no DOIs recorded.

**What this does not show.** [Certain] Newness to the world needs a literature search for each candidate, and none was
run. Three of the candidates (KInH3, SrAuH3, Mg2RhH6) are published predictions or made materials in the literature
the project already cites (`docs/training-data-sources.md`), so they are not new in that sense whatever our files say.

## To close the gap

1. Run the novelty classes where `data/processed/` exists (the laptop, or CI):

   ```bash
   python scripts/novelty_check.py data/benchmarks/candidates/precheck.csv --column formula
   ```

   It classes each unique composition as held, near twin, known parent, new parent or new system.
2. Read the latest label-audit artifact for the 102 leads, and say how many are triaged.
3. Run a literature search per candidate. It can be done from this session with the paper-search tools; it is not
   done yet.

Every prediction entered in `RT-HOPEFULLY/` should carry the result of step 1 in its `process.md`.

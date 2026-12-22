# Process: SrAuH3

Template version: v1. Retrospective: written from the repository's records on 2026-12-05.

- **Repository commit when the nomination was made:** the room-temperature track was proposed in the survey of
  2026-11-27 (`docs/training-data-sources.md`) and ordered on 2026-11-28 (`docs/hazel-candidates.md`, "Reordered by the
  electron-phonon network"). Packaged later; checked on 2026-12-04 at commit `8b358fa`.
- **Nomination route:** someone else's published list. SrAuH3 came from HTSC-2025, a list of 140 predicted
  ambient-pressure high-Tc compounds, found by the research swarm of 2026-11-27. Our own ranking and our own electron-phonon network did not
  nominate it.
- **Ranking or network used:** none that I found. SrAuH3 does not appear in `docs/eph-surrogate-candidates.csv` or in
  `docs/eph-candidate-reading.md`. I searched those two files only, and not the ranking of record's outputs.
- **Training data and split:** not applicable if, as it appears, no model of ours scored it.
- **`scripts/novelty_check.py` class:** not run for this entry.
- **Checks run before the test:** two signals were in the repository before the pre-check, and they are not equally
  good.
  1. The literature note that SrAuH3 is stable only above about 7 GPa was in the table of 2026-11-27
     (`docs/training-data-sources.md`; from the papers, not rechecked here). It is about the compound.
  2. Alexandria's phonon result for the entry the package copied has an imaginary mode at 0 GPa, and the track recorded
     it (`docs/hazel-candidates.md`, ordering item 3). That entry is a different arrangement from the published
     compound (`docs/hazel-candidates.md`, "Room-temperature pre-checks, first results": the mode "belongs to the
     package's arrangement"). So it is a statement about the wrong arrangement, and it is not evidence about the
     published compound, even though the published compound then proved unstable as well.
  The track gave the outcome 50% (row R1 of the table of outcome chances).
- **What this process did not look at:** whether the arrangement in our package was the published one. It was not
  the published one (`docs/hazel-candidates.md`, "Room-temperature pre-checks, first results"). Nothing compared
  the two before the run.

# Reading the electron-phonon network's top compounds, 2026-11-28

**Main idea:** of the 13 compounds the network (`docs/eph-surrogate.md`) put
at 10 K or more, **2 survive as conditional candidates**: La3Cr2N6 and
Li2Ta3N5. Each needs one cheap check before any Hazel time. The other 11 are:
- magnetic or insulating, which the network cannot see;
- or hypothetical orderings of families already measured;
- or already calculated, and measured, at about zero.

The owner asked for this reading on 2026-11-28.

**Records:** `docs/eph-candidate-reading.json`. It holds every claim with its
reference, and whether the source was opened.

**Method:**
- Four readers, three or four compounds each.
- Then one adversarial checker per reader. The checker re-opened every cited
  source, marked each load-bearing claim confirmed, refuted or unverifiable,
  and searched independently.
- 13 compounds: the 12 new made metals at 10 K or more, plus ScTaN2 from the
  queue's list.

## Verdicts after the check

| Compound | Network Tc | Verdict | Why (references in the JSON) |
| --- | --- | --- | --- |
| **La3Cr2N6** | 19.0 K | **Conditional candidate** | Made: Cheviré, Ranjan and DiSalvo 2009, I4/mmm, matching Materials Project. DFT gives a metal. It has never been measured at low temperature. Open question: whether the Cr d^1.5 layers order magnetically |
| **Li2Ta3N5** | 12.0 K | **Conditional candidate** (the checker upgraded it from "unclear") | Made: Brokamp and Jacobs 1991, ICSD 40568, structure within 0.1% of Materials Project. Measured diamagnetic, no 3d or 4f moments, never tested at low temperature. Open question: is it a metal? There is no transport data |
| LiRuN | 10.5 K | Unclear | Never made: hypothetical, with only Materials Project's DFT. A Hazel result could not be checked by experiment |
| Ce2CrN3 | 12.4 K | Unclear, leaning no | Made. Published DFT finds robust Cr ferromagnetism (about 2 μB). The Ce valence is uncertain |
| ScTaN2 | 12.8 K | Not a candidate | Measured as a diamagnetic semimetal or small-gap semiconductor (bulk 2004). Films show no superconductivity down to 2 K (Julien et al. 2025). Two DFPT calculations give almost no coupling: Alexandria λ = 0.05–0.07, and Li et al., PRB 2026, Tc 0.0 K |
| NaVO2 | 16.2 K | Not a candidate | Mott antiferromagnetic insulator, ordered below 93 K (McQueen 2008; Onoda 2008) |
| SrRhF6 | 13.8 K | Not a candidate | Ionic Rh(IV) fluoride: yellow, so gapped, with local moments |
| CeB4 | 13.0 K | Not a candidate | Intermediate-valence Ce. No transition seen down to 4.2 K (resistivity) or 1.8 K (susceptibility) |
| LaCeOs4 | 10.7 K | Not a candidate | A hypothetical ordering of a disordered (La,Ce)Os2 alloy with intermediate-valence Ce |
| Cr2GeC | 11.2 K | Not a candidate | **Measured null:** no transition in heat capacity from 3 K or in resistivity from about 4 K. Also an exchange-enhanced paramagnet |
| Cr3IrN | 10.3 K | Not a candidate | DFT puts a non-collinear antiferromagnet lowest. The isoelectronic Cr3RhN was predicted at about 17 K, then made and measured not superconducting (Hosono et al. 2015) |
| AlV6Sn | 12.1 K | Not a candidate | A hypothetical B-site ordering of the V3(Al,Sn) A15 series, measured in 1969–71 |
| V6GaGe | 11.2 K | Not a candidate | A hypothetical ordering of the measured V3(Ga,Ge) A15 series, Tc 6–15 K. The same method overestimates λ for V3Ge (1.05 against 0.61 measured) |

**What the misses have in common:** [Likely] the network saw only
non-magnetic metal calculations. Its errors concentrate on:
- magnetism (Cr, V, Ce);
- insulators that Materials Project calls metals (NaVO2, SrRhF6);
- weak-coupling semimetals (ScTaN2);
- hypothetical orderings of known alloys.

Every candidate it proposes needs this reading before a calculation.

## Gates before Hazel, for the two that survive

1. **La3Cr2N6:** a spin-polarised SCF, ferromagnetic and checkerboard
   antiferromagnetic.
   - Drop it if either is clearly below the non-magnetic state.
   - Caution for any synthesis: the only route gives a few plates mixed with
     La3Cr10-xN11, which superconducts at 4.6 K by itself.
2. **Li2Ta3N5:** a density-of-states check, PBEsol and if possible a hybrid
   functional.
   - Drop it if a gap opens.
   - [Likely] Expect the 12 K to be optimistic. Its Ta–Ta bonding can lower
     the density of states at the Fermi level.

Both checks are small runs that this machine can do. Neither has been run.

## Two corrections this reading forced

1. **ScTaN2 was mislabelled in the first reading.**
   - It was called "Alexandria entry flagged unreliable". In fact it has two
     dynamically stable Alexandria entries with λ = 0.05 and 0.07, too small
     for the Allen–Dynes formula to give a Tc.
   - `scripts/eph_read.py` now reads such entries as a calculated Tc of 0 K.
     The rerun changes no count in the funnel.
   - The reported-only transfer check becomes 587 compositions: Spearman
     0.835, error 0.86 K against 1.70 K, AUC 0.954.
2. **A gap in the training data.**
   - 447 dynamically stable Alexandria entries (λ ≤ 0.11) have no Allen–Dynes
     Tc. The export dropped them, so the network never saw the weakest
     coupling, which is exactly where ScTaN2 sits.
   - It is 1.7% of the stable entries. The test rows dropped them too, so the
     test AUC was measured without these easy-looking negatives, which the
     network may get wrong.
   - [Speculative] The effect on the AUC is small, but it is not measured.
   - A next run should include them at Tc = 0. Alternatively, the saved
     networks on the laptop can be scored on them as a reported-only check.

## Label leads (none applied; they go through the owner's correction rule)

| Lead | Kind | Source |
| --- | --- | --- |
| Cr2GeC | Measured non-superconductor, floor about 4 K (3 K by heat capacity) | Drulis et al. 2008, 10.1063/1.2956511; Scabarozi et al. 2011 |
| Cr3RhN | Measured non-superconductor | Hosono et al. 2015, 10.1088/1468-6996/16/3/033503 |
| CeB4 | Weak null, about 4.2 K (resistivity), not stated as a null | Babizhetskyy et al. 2007, 10.1515/znb-2007-0704 |
| ScTaN2 films | Weak null, 2 K, read from ρ(T) | Julien et al. 2025, 10.1103/1clz-gwtx |
| La3Cr10-xN11, Pr3Cr10-xN11 | Superconductors, 4.6 K and 5.25 K; check the table has them | 10.1209/0295-5075/128/67002; 10.1093/nsr/nwz129 |
| RuN films | Superconductor, 0.77–1.29 K | 10.1103/physrevmaterials.8.074801 |
| V3(Ga,Ge) and V3(Al,Sn) series | Measured Tc(x) series, partly in the table | Otto 1969; Asada et al. 1969; Uchida and Horiuchi 1971 |
| CeOs2 | Polymorph issue: the C14 form superconducts at 1.1 K, but the table's Tc = 0 sits on a C14 structure | 10.1063/1.335182; 10.1143/JPSJ.66.174 |
| A La–Cr–N ternary nitride | Reported superconducting in 1981; composition and Tc not yet read | Marchand and Lemarchand 1981, 10.1016/0022-5088(81)90088-6 |

## Gate checks: plan fixed before running, 2026-11-28

Script: `scripts/gate_checks.py`. Work: `data/raw/gate-checks/` (git-ignored).
Result: `docs/gate-checks.json`. The owner asked for both checks the same
day.

**Common settings:**
- Materials Project structures, unrelaxed.
- Plain PBE: the Hazel chain's ONCV potentials at 90 Ry, and
  Marzari–Vanderbilt smearing of 0.01 Ry.
- La has no ONCV potential in that set. It uses a PAW potential generated
  here with `ld1.x` from the pslibrary 1.0.0 recipe
  (`La.pbe-spfn-kjpaw_psl.1.0.0`). If La3Cr2N6 goes forward, its Hazel
  package needs the same potential.

**La3Cr2N6: is it non-magnetic?** Four orders, each a self-consistent run:
1. non-magnetic;
2. ferromagnetic;
3. the two Cr layers of a bilayer opposite (11-atom cell);
4. an in-plane checkerboard with the layers opposite (22-atom cell).

Cr starts at a moment of 0.6 of its valence charge.

| Result | Verdict |
| --- | --- |
| No order ends with a Cr moment of 0.2 μB or more at an energy more than 2 meV per Cr below the non-magnetic state | **Passes**: package it |
| Any order does | **Fails**: not a candidate |

**Li2Ta3N5: is it a metal?** A self-consistent run on 8×8×3 points, a
non-self-consistent run on 12×12×5 with the optimised tetrahedron method,
then `dos.x`.

| Density of states at the Fermi level, per formula unit | Verdict |
| --- | --- |
| At least 0.5 states/eV, with no gap within 50 meV | **Passes**: package it |
| Below 0.2 states/eV, or a gap | **Fails** |
| In between | Marginal: the owner decides |

**Limits:**
- [Certain] PBE underestimates gaps and can over- or understate magnetism.
  Passing is necessary, not sufficient.
- A hybrid-functional check of Li2Ta3N5 is too costly for this machine.

**Predictions [Speculative]:**

| Outcome | Chance |
| --- | --- |
| La3Cr2N6 passes | 45% |
| Li2Ta3N5 passes | 60% |

**Amendment before any result (2026-11-29).**
- The first queue was stopped when this machine restarted while idle, 40
  minutes into the first step. No step had finished.
- The queue now runs in windows of at most 110 minutes. Each `pw.x` run
  stops cleanly before the window ends and resumes from its own restart
  files.
- Also changed:
  - Li2Ta3N5's non-self-consistent run uses 90 bands instead of 160. That
    is still 20 above the 70 occupied.
  - Four k-point pools instead of two.
- None of this changes a result. The rules and predictions above stand.

**Second amendment before any result (2026-11-29).**
- The first two windows ran 4 MPI ranks with 4 OpenMP threads each, so 16
  threads shared 4 cores. Each self-consistent cycle took about 13 minutes.
- The queue now sets one thread per rank. Settings, rules and predictions are
  unchanged.

## Gate result: Li2Ta3N5 passes, 2026-11-29

**Main idea:** in plain PBE, Li2Ta3N5 is clearly a metal. It passes the
rule fixed above, so it goes on to packaging. Whether the real material is a
metal has not been tested by experiment. That is the main risk to record
beside the pass.

| Measure (per formula unit, both spins) | Result | Rule |
| --- | --- | --- |
| Density of states at the Fermi level | 1.64 states/eV | Pass at 0.5 or more |
| Lowest value within ±50 meV | 1.55 states/eV | A gap fails |
| Lowest value within ±0.5 eV | 1.40 states/eV | (not in the rule) |

- **Run:** self-consistent run on 8×8×3 points, converged to 2×10⁻¹⁰ Ry
  across three windows. Then a 12×12×5 tetrahedron run (199 points), then
  `dos.x`. The numbers are in `docs/gate-checks.json`.
- **Reading per spin:** the rule does not say whether the density of states
  counts both spins. Per spin the value is 0.82, which still passes.
- **Prediction:** 60% that it passes. It passed.

**Three independent checks before recording:** numerics, setup fidelity, and
physics with literature. Each was asked to refute the pass. None could.
- [Certain] Every number reproduces:
  - the cell holds 2 formula units and 140 electrons;
  - the integrated density of states reaches 140 at the Fermi level, so the
    `dos.x` curve already counts both spins;
  - the Fermi energies agree (15.198 eV, and 15.214 eV in the smeared
    self-consistent run).
- [Certain] From the eigenvalues, five bands cross the Fermi level and
  there is no gap within ±0.5 eV. The nearest gap is the N 2p to Ta 5d gap,
  1.6–1.8 eV below the Fermi level. 90 bands reach 4.6 eV above it.
- [Certain] What ran matches the plan and both amendments:
  - the structure is mp-aaaabqfb to every digit;
  - the restarts joined up correctly.
- [Likely] A rough estimate from the raw eigenvalues gives 1.8–2.0, about
  15% above the tetrahedron value. Only one mesh was run, but the margin over
  0.5 is more than three times.
- [Likely] An independent DFT catalogue agrees that Li2Ta3N5 has more than
  0.5 states/eV per cell at the Fermi level: Zhang et al., Nature 566, 475
  (2019), arXiv:1807.08756, Table III, space group 12, opened.

**Caveats for the real material:** these do not overturn the PBE rule, but
they go with the pass.
1. [Likely] Ta–Ta pairing could open a small gap that PBE misses.
   - Brokamp and Jacobs 1991 (10.1016/0925-8388(91)90009-K; abstract read,
     full text paywalled) report Ta–Ta distances of 2.90 and 2.96 Å and
     diamagnetism. They say the Ta–N framework resembles room-temperature
     Ti3O5.
   - β-Ti3O5 has the same d-electron count and is a semiconductor.
   - The electron count exactly fills one Ta–Ta bonding orbital per formula
     unit.
   - [Speculative] The reader put a true metal or semimetal at about 50–60%.
2. [Likely] The reported diamagnetism does not tell metal from
   semiconductor here. The core diamagnetism is larger than the PBE Pauli
   term. [Certain] No transport, optical or colour data were found.
3. [Likely] Disorder is possible. A cation-disordered rock-salt phase,
   Li2−xTa2+xN4, exists as its high-temperature form (Brokamp and Jacobs
   1992, 10.1016/0925-8388(92)90756-Y). The calculated cell is fully
   ordered.
4. The input Ta–Ta pairs are 0.02–0.03 Å longer than the measured ones.
   There is no spin–orbit coupling. Neither can close a band overlap of
   about 2 eV.

**Next, by the rule:**
- A package entry `li2ta3n5` in `scripts/prepare_phonon_candidate.py`.
  It is the largest so far at 20 atoms, so it has a coarse q mesh of 2×2×1.
- Its relaxation is queued here after the La3Cr2N6 orders and the two
  high-pressure relaxations.
- Whether the Hazel time is worth the dimer-gap risk is the owner's call.
  - A measured resistivity or optical gap would settle the risk more
    cheaply than any calculation.
  - [Speculative] A relaxation that shortens the Ta–Ta pairs could also
    show it.

**Queue note, 2026-11-29, after the first La3Cr2N6 result.**
- The session disk filled at 08:13 UTC, as the La3Cr2N6 ferromagnetic run
  was saving its files. Its self-consistent result had already converged and
  printed. It is kept as `fm.out.diskfull`, and a clean rerun is queued.
- The cause was the wavefunction files of the Li2Ta3N5 run on 199 k-points.
  The queue now:
  - deletes wavefunctions after each finished step;
  - stops on a failed step, instead of carrying on and logging that all
    steps finished.
- The three relaxations (Mg2RhH6, SrB3C3, Li2Ta3N5) now run before the
  remaining La3Cr2N6 orders. Under the "any order" rule those orders cannot
  change the verdict on their own. The rules are unchanged; the La3Cr2N6
  verdict will be written up after an independent check.

## Gate result: La3Cr2N6 fails, 2026-11-29

**Main idea:** in plain PBE, La3Cr2N6 is a ferromagnet, far below the
non-magnetic state. It fails the rule fixed above and is not a candidate.
The prediction was 45% that it passes; it failed.

| Order | Energy below non-magnetic | Cr moment | Rule |
| --- | --- | --- | --- |
| Ferromagnetic | 56.3 meV per Cr (58.9 using the internal energy) | 0.89 μB in QE's small sphere; 1.11 μB per Cr from the cell total | Fails at more than 2 meV and 0.2 μB |
| Two antiferromagnetic orders | not yet run (queued last) | | They cannot turn a fail into a pass |

**Update, 2026-11-29 21:22 UTC:** both antiferromagnetic orders have run.
The layer-alternating antiferromagnet is 17.7 meV per Cr below the
ferromagnet, in the same cell and on the same mesh. So "La3Cr2N6 is a
ferromagnet" in the main idea above no longer holds: the lowest of the
orders tried is antiferromagnetic. The fail stands. See
[La3Cr2N6: all four orders, 2026-11-29](#la3cr2n6-all-four-orders-2026-11-29)
below.

- **The run.**
  - Same cell, cutoffs, 9×9×4 mesh (163 points), smearing and potentials as
    the non-magnetic run, which was non-spin-polarised.
  - It converged in 29 cycles to 3.5×10⁻¹⁰ Ry. The magnetisation was steady
    at 2.22 μB per cell for the last 11 cycles.
  - It was stopped by the full disk only after printing its result. Its XML
    record is complete. A clean rerun is queued. The numbers are in
    `docs/gate-checks.json`.
- **Three independent checks before recording** (numerics, setup fidelity,
  physics with literature). None could refute the fail.
  - [Certain] The numbers reproduce, including from the XML files.
  - [Likely] A Stoner estimate from the non-magnetic eigenvalues predicts
    about 54 meV per Cr.
  - [Likely] The margin is 28 times the threshold, so neither the smearing
    term (2.6 meV per Cr) nor the untested k-mesh can close it.
- **Setup doubt, unlikely to matter:** the La PAW potential suggests a
  charge-density cutoff of 537 Ry; 360 Ry ran.
  - Both runs share this, and La is almost non-magnetic (0.03 μB).
  - To flip the verdict, the error would have to differ by 8 mRy per cell
    between the two runs.
- **The Materials Project already had it magnetic.** Its own spin-polarised
  calculation gives 2.69 μB per cell, with ordering "Unknown".
  - `scripts/eph_read.py` flags only `is_magnetic == True`, which is False
    for every "Unknown" row, so the flag missed La3Cr2N6.
  - It also missed about 4,000 other rows with 0.5 μB per cell or more,
    including 8 of the 13 compounds read above. The "magnetic in Materials
    Project" count in `docs/eph-surrogate.md` is therefore too low.
  - Li2Ta3N5 and LiRuN are non-magnetic in that record (ordering NM, zero
    moment).
  - The flag fix is a separate change.

**Caveats:**
1. [Speculative, 30–45%] The real compound could still be a Pauli or
   exchange-enhanced paramagnet.
   - PBE overstates magnetism in some itinerant Cr compounds and
     near-critical metals. Cr2GeC is magnetic in PBE but spin-unpolarised in
     experiment (Liu et al., PRB 89, 054435, 2014). Ni3Ga is the classic case
     (Aguayo, Mazin and Singh, PRL 92, 147201, 2004).
   - La3Cr10-xN11, from the same synthesis, is a measured Pauli paramagnet.
   - [Certain] La3Cr2N6 itself has no magnetic, transport or neutron data.
     The 11 works citing Cheviré et al. 2009 were checked, and none measures
     it.
2. [Likely] The practical answer is the same either way.
   - A Stoner instability this strong means strong spin fluctuations, which
     suppress phonon pairing (Berk and Schrieffer 1966).
   - A non-magnetic phonon calculation would sit on a state that is not
     PBE's own ground state.
3. [Likely] The unrelaxed cell is 2.4% smaller than the measured one. A
   larger volume usually strengthens the magnetism, so relaxing would not
   rescue it.

**What it says about the network [Likely].** The network was trained only
on non-magnetic calculations.
- A high Cr d density of states at the Fermi level drives both a large
  non-magnetic coupling and the magnetic instability. So the top of its list
  is enriched in compounds that PBE makes magnetic.
- 8 of the 13 compounds read above carry Materials Project moments of 1 μB
  per cell or more.
- Its 19 K for La3Cr2N6 is a prediction for a state that PBE does not
  choose.

**Next:**
- La3Cr2N6 comes off the queue.
- Its lab caution stays: the only synthesis also gives La3Cr10-xN11, which
  superconducts at 4.6 K.
- The La PAW potential is no longer needed for a package.

## Li2Ta3N5 relaxation: the Ta–Ta pairs, 2026-11-29

**Main idea:** the relaxation does not shorten the Ta–Ta pairs. The test
was weak, though, and it does not answer the dimer-gap question above.

| Ta–Ta distance (Å) | Materials Project input | Relaxed here (PBE) | Measured (Brokamp and Jacobs 1991) |
| --- | --- | --- | --- |
| Shortest | 2.922 | 2.956 | 2.90 |
| Second | 2.993 | 3.004 | 2.96 |

- [Certain] The cell grew 0.95%, as PBE usually does, and the shortest
  pair grew with it. The relaxed structure stays C2/m at tolerances from
  0.001 to 0.1 Å.
- [Certain] This test could only ever come out negative here.
  - The relaxation keeps the crystal's symmetry, so it cannot form pairs
    that break that symmetry.
  - A pairing that keeps the symmetry would have shown up as shorter
    pairs. None did.
- [Likely] The dimer-gap risk therefore stands as written above. A
  symmetry-breaking instability would show up in a phonon calculation, as
  an imaginary mode, at a q-point that the run samples.
- Independent checks of the package, and a new search for measured data
  on Li2Ta3N5, are running. Their results will be added below.

## Correction to the Ta–Ta section above, and the literature search, 2026-11-29

An independent check of the relaxation refuted two sentences in the section
above. They are corrected here and left in place.

**Corrections [Certain, from the relaxation outputs].**
- "The shortest pair grew with it" is wrong.
  - The shortest pair grew 1.16%. The lattice grew 0.32% in length, the
    cube root of the 0.95% volume growth.
  - Only the second pair (2.993 to 3.004 Å) and the Ta–N bonds simply
    followed the cell.
  - Two longer Ta–Ta contacts got slightly shorter.
  - So PBE evened out the Ta network.
- "This test could only ever come out negative here" was overstated. It
  also contradicts the next bullet.
  - A pairing that keeps the C2/m symmetry could have shown up as shorter
    pairs. It did not.
  - Only a pairing that breaks the symmetry was out of reach.
  - BFGS also cannot reach a more strongly paired C2/m state that sits
    behind an energy barrier.
- "No sign of pairing" was the wrong reading.
  - The C2/m structure keeps a distinct pair: 2.956 Å against 3.004 Å for
    the next contact.
  - PBE lengthens it to 1.5–1.9% above the measured 2.90 and 2.96 Å.
  - [Likely] That fits the risk being tested, that PBE under-describes the
    pairing, rather than evidence against it. It is a PBE test of a
    suspected PBE failure.

**Literature search [Certain about what was searched; three search modes and
an adjudicator, 22 unique works resolved by DOI].**
- **No measurement exists** in anything reachable on whether Li2Ta3N5 is
  a metal or a semiconductor. There is no resistivity, optical gap,
  Seebeck, specific heat or Knight shift, and no superconductivity test.
- **One new fact:** the Niewa and Jacobs review (Chem. Rev. 96, 2053,
  1996, 10.1021/cr9405157) calls it "reduced, black" with Ta–Ta metal–metal
  bonds.
  - [Certain] The quote came through a full-text extraction tool, twice. It
    was not read on the publisher's page.
  - [Likely] Black fits a small-gap paired semiconductor as well as a metal.
- **Computed only:**
  - Alexandria PBE and PBEsol (agm003224064): zero gap, non-magnetic,
    4.5–12 meV per atom above the hull.
  - The same topological catalogue as Zhang et al. 2019 lists it as a
    semimetal.
  - None of these is independent of the PBE concern.
- The 1991 abstract already says the structure came from X-ray and
  neutron powder diffraction.
- **Best unread source:** Brokamp's dissertation, "Darstellung und
  Charakterisierung einiger ternärer Tantalnitride mit Lithium, Magnesium
  oder Calcium" (Universität Dortmund, 1991, 168 pages).
  - Only its contents page is online.
  - It is the likeliest place for the raw susceptibility curve and any
    remark on conductivity or colour.
  - A paper copy could come by interlibrary loan from the DNB or TU
    Dortmund.
- **Reviews not read:**
  - Niewa and DiSalvo 1998 (10.1021/cm980137c);
  - Gregory 1999 (10.1039/a807732k);
  - Tapia-Ruiz, Segales and Gregory 2013 (10.1016/j.ccr.2012.11.008).
  - Several open-access hosts were blocked from this session.
- [Speculative] The 50–60% for a true metal or semimetal stands. Nothing
  found moves it.

**Corrections to the correction above, 2026-11-29 (from a review of it).**
- It corrects three sentences, not two.
- The third quote, "No sign of pairing", was never written in the section
  above. It was the wording of the claim given to the checker. The nearest
  text above is "the relaxation does not shorten the Ta–Ta pairs".
- The label [Certain] fits only the measured distances. These two sentences
  are interpretation, so they are [Likely]:
  - "So PBE evened out the Ta network";
  - the remark that BFGS cannot reach a barrier-separated paired state.
- "Only the second pair and the Ta–N bonds simply followed the cell" is too
  narrow.
  - The 3.012 Å contact (+0.27%) and the 3.114 Å contact (+0.32%) also
    followed the cell.
  - The 3.096 Å contact grew 0.48%.
- "1.5–1.9% above the measured" means: the shortest pair, 2.956 Å, is 1.9%
  above 2.90 Å. The second pair, 3.004 Å, is 1.5% above 2.96 Å.

## La3Cr2N6: all four orders, 2026-11-29

**Main idea:** all three magnetic orders sit far below the non-magnetic
state. The lowest is a layer-alternating antiferromagnet: each Cr layer
points opposite to the layers above and below it. The fail verdict stands;
under the "any order" rule it could not change. This corrects the earlier
main idea above, which called La3Cr2N6 a ferromagnet.

| Order | Cell | k-points | Below non-magnetic, per Cr | Cr moment | Cell moment, total / absolute |
| --- | --- | --- | --- | --- | --- |
| Ferromagnetic | 11 atoms | 9×9×4 (163) | 56.3 meV (58.9 internal energy) | 0.89 μB | 2.22 / 2.94 μB |
| Layer-alternating ("bilayer") antiferromagnet | 11 atoms | 9×9×4 (163) | **74.0 meV** (77.0) | ±0.83 μB | 0.00 / 2.75 μB |
| Checkerboard, layers opposite | 22 atoms | 6×6×4 (52) | 39.3 meV (43.1) | ±0.71 μB | 0.00 / 4.21 μB |

- Cr moments are QE's, in its small atomic sphere (1.43 bohr in every
  cell). The checkerboard cell holds two formula units.
- **What the "bilayer" order is.** The plan above calls it "the two Cr
  layers of a bilayer opposite". The 11-atom cell is the primitive
  body-centred cell and holds one bilayer, and every other bilayer is a
  copy of it. So this order also puts the facing layers of neighbouring
  bilayers opposite.
  - Inside a bilayer the two Cr are 4.10 Å apart, stacked along c, with no
    N between them.
  - Between bilayers, each Cr has four Cr of the next bilayer at 6.52 Å,
    across the La–N slab.
- **Layer-alternating against ferromagnet:** 17.7 meV per Cr lower, in the
  same cell, on the same mesh, with the same settings. [Likely] Some
  coupling between Cr layers is antiferromagnetic in PBE.
  - These runs cannot tell whether it acts inside a bilayer or between
    bilayers. A simple exchange model fits all three energies either way.
  - Separating the two needs the 22-atom conventional cell with the
    orders (↑↓)(↓↑) and (↑↑)(↓↓). Their result cannot affect the fail.
- **Checkerboard:** 17.0 meV per Cr above the ferromagnet and 34.7 above
  the layer-alternating order. [Likely] Neighbours in the same Cr layer
  prefer to be parallel.
  - Neither comparison isolates the in-plane neighbours. Against the
    ferromagnet, the checkerboard also flips the 4.10 Å pair inside a
    bilayer and half the contacts between bilayers. Against the
    layer-alternating order, it also flips the diagonal pairs inside a
    bilayer and the same half of the contacts.
  - The ferromagnet comparison is the stronger support. Its extra flips go
    to antiparallel, which the layer-alternating result favours, yet the
    checkerboard still lies higher.
  - The Cr moment also drops, from 0.83 to 0.71 μB, so these differences
    give the sign of the coupling, not its size.
- **Mesh:** the checkerboard cell is √2×√2 larger in-plane, and its
  6×6×4 mesh does not exactly match the 9×9×4 one. Its k-point density is
  0.89 times the primitive mesh's, about 8.5×8.5×4 in primitive terms.
  - Two reviewers re-summed the stored eigenvalues on coarser sub-meshes.
    At 3×3 in-plane points the band energy moves by 11–22 meV per Cr.
    Extrapolated, the checkerboard mesh's error is roughly 2–12 meV per Cr,
    probably in the direction that raises its energy.
  - So the 35 meV gap to the layer-alternating order is safe. The 17 meV
    gap to the ferromagnet keeps its sign, but its size is uncertain by up
    to about half [Likely].
- **Clean ferromagnetic rerun:** the same total energy to every digit
  (−1856.03195928 Ry), the same cell moments (2.22 and 2.94 μB), the same
  Cr moment (0.8872 μB) and the same Fermi energy as the run stopped by the
  full disk. The internal energy differs by 2×10⁻⁸ Ry. The numbers
  recorded above stand.
- **Convergence:** every run met `conv_thr` = 10⁻⁹ Ry. The
  layer-alternating run and the clean ferromagnetic rerun each needed one
  restart across the queue's 110-minute windows, and the checkerboard two.
  Each restart read the saved density.
- **Untried orders.** Three collinear orders were tried. Others could lie
  lower: the two named above, an in-plane checkerboard with the two layers
  of a bilayer parallel, stripes, or a non-collinear order. That would only
  deepen the fail.
- **Checks before recording.** Three independent reviews (numbers and
  geometry, physics and literature, repository rules) tried to refute an
  earlier draft of this section, and a fourth re-checked the rewrite.
  - None could refute the energies, the moments or the fail.
  - They found that the draft read the "bilayer" result as coupling inside
    a bilayer only, and that it left the earlier "is a ferromagnet"
    uncorrected. Both are fixed above.
  - The literature search found no magnetic, transport or neutron
    measurement and no spin-polarised calculation of La3Cr2N6. Its only
    records are Cheviré, Ranjan and DiSalvo 2009 (synthesis, crystal and
    electronic structure) and the Materials Project calculation. The works
    citing the isostructural La3V2N6 paper (Gál, Cario and DiSalvo 2003)
    add none. The reviewers could not open the 2009 paper's full text.
- **What it changes:** nothing for the queue, since La3Cr2N6 is already off
  it. The caveats above about PBE overstating magnetism apply unchanged.
  - [Speculative] A layer-alternating order below the ferromagnet fits a
    Stoner picture in which the staggered channel is more unstable than
    the uniform one. In that channel the two Cr of the cell are opposite;
    the wavevector is still zero. The earlier estimate of about 54 meV per
    Cr covered the ferromagnet only, and still matches its 56.3 meV.
- **Numbers:** `docs/gate-checks-2026-11-29-all-orders.json`.
  - `docs/gate-checks.json` is kept as it was, with the ferromagnetic run
    marked not done and the two antiferromagnetic orders not yet run.
  - `scripts/gate_checks.py summarize` had written to that path. It now
    refuses to replace an earlier summary and takes a new path instead
    (`tests/test_gate_checks.py`).

## Li2Ta3N5 set aside; the LiRuN gate planned, 2026-12-01, before any result

**The owner's decision (2026-12-01):** Li2Ta3N5 is set aside. Its package
stays built and is not queued, and its local pre-check (about 41 hours on
this machine) is not run. LiRuN's magnetism check runs next.
- The reasons are in the Li2Ta3N5 sections above and in
  `docs/hazel-candidates.md`:
  - no measurement says whether it is a metal (estimate 50–60%,
    [Speculative]);
  - its 2×2×1 q mesh could not clear the Ta–Ta pairing risk;
  - it is the costliest package by far (phonons 56–230 hours on 16 cores).
- What would bring it back: a measurement showing that it conducts (for
  example in Brokamp's 1991 Dortmund dissertation), or Hazel time to spare
  after the other packages.

**LiRuN: is it non-magnetic?**
- **Why ask.** The Materials Project's spin-polarised run started
  ferromagnetic and ended with no moment. No antiferromagnetic order was
  tried. The network's 10.5 K assumes a non-magnetic state.
- **Structure.** mp-aaacgoop, Pnma, 12 atoms, unrelaxed, as for La3Cr2N6.
  The four Ru sit in two slabs (z near ¼ and ¾).
  - Each slab holds two rows of Ru, at x = ¼ and ¾. Each Ru has four Ru of
    the other row at 2.80 Å, and two of its own row along a at 2.95 Å.
  - Ru has three N at 1.93 and 2.00 Å.
- **Six orders, each a self-consistent run:**
  1. `nm`: non-magnetic, not spin-polarised;
  2. `fm`: ferromagnetic;
  3. `afm_a`: the two rows of a slab opposite, so the four 2.80 Å
     neighbours are opposite; both slabs alike;
  4. `afm_b`: each slab parallel; the two slabs opposite;
  5. `afm_c`: the two rows of a slab opposite, with the slabs in the other
     phase from `afm_a`;
  6. `afm_chain`: neighbours along a opposite, otherwise parallel, in the
     cell doubled along a (24 atoms).
- **Settings, as for La3Cr2N6:** ONCV PBE potentials for Li, N and Ru;
  90 Ry; Marzari-Vanderbilt smearing of 0.01 Ry; `conv_thr` 10⁻⁹ Ry; Ru
  starting at 0.6 of its valence charge.
  - The meshes are 12×7×4 in the 12-atom cell and 6×7×4 in the doubled
    cell. These are the same k-points, so all six energies compare on one
    footing. The La3Cr2N6 checkerboard lacked this.
- **Script:** `scripts/gate_checks.py build-lirun`, then
  `data/raw/gate-checks/lirun-queue.sh`, then `summarize-lirun`, which
  writes `docs/gate-checks-lirun.json`. `tests/test_gate_checks.py` checks
  each order's spin pattern against the Ru–Ru distances.

**Rule, the same as for La3Cr2N6:**

| Result | Verdict |
| --- | --- |
| No order ends with a Ru moment of 0.2 μB or more at an energy more than 2 meV per Ru below the non-magnetic state | **Passes**: relax it and build its package, as for Li2Ta3N5 |
| Any order does | **Fails**: not a candidate |

**Prediction [Speculative]: LiRuN passes, 75%.**
- For: the Materials Project's ferromagnetic start lost its moment. Ru's 4d
  bands are broad, and formally Ru²⁺ (d⁶) favours low spin.
- Against: the related lithium nitridometalates of Ni and Cu carry local
  moments. The planar three-fold coordination is unusual. No
  antiferromagnetic order has been tried.

**Limits [Certain]:**
- PBE can over- or understate magnetism, so a pass is necessary, not
  sufficient.
- The structure is unrelaxed, and only collinear orders are tried.
- LiRuN has never been made. A pass does not make a Hazel result testable
  by experiment (the owner's queue note, `docs/hazel-candidates.md`).

**Amendment before any result, 2026-12-01 19:25 UTC.** Two independent
reviews of the plan and code above found the problems below. They are fixed
here, before any result was read.
- **Timing.** The queue started at 19:19 UTC. When this was written, the
  non-magnetic run had finished and the ferromagnetic one was running.
  Neither output had been read. The non-magnetic energy decides nothing by
  itself.

**What was wrong, and the fixes:**
- **False pass (fixed in the code).** pw.x prints "JOB DONE" even when a
  run pauses at the 110-minute window or stops with "convergence NOT
  achieved". The summary counted such a run as done, with no energy, and
  could then report a pass.
  - Now an order counts only if it converged: an energy, and neither of
    those messages.
  - The queue stops on an unconverged run instead of moving on.
  - The verdict is "incomplete" until every order has converged.
  - `summarize-lirun` will not write its `docs/` file while incomplete.
- **`afm_chain` was described wrongly above.** "Otherwise parallel" is
  impossible on this net. As built, neighbours along a are opposite. Of the
  four 2.80 Å neighbours, the two on one side along a are parallel and the
  two on the other side opposite, so the spins run ↑↑↓↓ in steps of a/2.
  The two slabs are alike. The input was right; the words were not.
- **"Two rows" is cell bookkeeping.** Each slab is a slightly buckled,
  nearly triangular Ru net, with triangles of 2.80, 2.80 and 2.95 Å. So
  antiparallel spins are frustrated in-plane.
  - The six orders cover three in-plane patterns: parallel (`fm`,
    `afm_b`), stripes of parallel rows along a (`afm_a`, `afm_c`), and
    alternation along a (`afm_chain`). Each comes with one or two choices
    between the slabs, which are 5 Å or more apart.
- **One starting moment only.** 0.6 of the pseudo-valence charge is about
  9.6 μB per Ru, since it includes the 4s and 4p semicore. A run started
  that high could settle on a high-moment branch above the non-magnetic
  state and miss a lower one below it.
  - Added: `fm_low`, `afm_a_low` and `afm_chain_low`, the same orders from
    0.15 (about 2.4 μB per Ru). They are queued after the six. Every
    order, from either start, counts under the "any order" rule.
- **The moment measure.** QE's sphere is small (about 0.8 Å here) and
  reads a spread-out 4d moment low.
  - Amended: the moment in the rule is the larger of the sphere moment and
    the absolute magnetization per Ru.
- **No plan for a result near the line.** Added: if an order with a moment
  of 0.2 μB or more lands between 0.5 and 5 meV per Ru below the
  non-magnetic state, the verdict is "marginal".
  - Then the non-magnetic run and that order are rerun on 18×11×6
    (9×11×6 in the doubled cell), still identical k-point sets. The 2 meV
    rule applies to the rerun.
  - An order 5 meV per Ru or more below, with a moment, fails at once, as
    the "any order" rule allows.

**Corrections to the reasons for the prediction.** The 75% stays.
- [Likely] The Materials Project probably started its run at its default of
  about 0.6 μB per Ru. Its record shows only "non-magnetic" and about 0 μB.
  Losing so weak a start is only weak evidence against a moment.
- The Ni and Cu analogy above was misread. In Li2[(Li1−xMx)N] the moment
  falls to zero as x reaches 1. Those compounds also have a different,
  linear coordination.
- Missing from "For": the dense Ru net, at 2.80 and 2.95 Å against 2.65 and
  2.71 Å in Ru metal. That direct overlap makes the 4d bands broad.
- The coordination is nearly planar, not planar: Ru sits 0.20 Å out of its
  N3 plane, with N–Ru–N angles of 95°, 131° and 131°.

**Further limits:**
- The cell is the Materials Project's non-magnetic relaxation. A magnetic
  state usually prefers a larger volume, so a pass near the line is less
  secure.
- **Untried orders:**
  - the stripe that is parallel along one 2.80 Å diagonal (a 24-atom
    cell);
  - ↑↑↓ and 120° arrangements on the triangular net (36 atoms; the 120°
    one is non-collinear);
  - the other phase between slabs of `afm_chain`;
  - a fixed-moment ferromagnetic scan.
  - Under the "any order" rule, these could only turn a pass into a fail.
    On a frustrated net, a non-collinear order can sit below every
    collinear one.

## LiRuN gate result, 2026-12-01: passes, no moment in any order tried

**Main result [Certain]: LiRuN passes its magnetism gate.** All eight
spin-polarised runs lost their starting moment and ended non-magnetic. With
the non-magnetic reference, that makes nine runs. The rule and prediction
are the ones above, written and amended before any output was read.

**What ran.** The queue started at 19:19 UTC and finished at 22:38 UTC.
- `afm_chain` reached the 110-minute window, paused, and resumed from where
  it stopped. Every other order ran in one go.
- All nine final outputs (`<order>.out`) have an energy. None says
  "convergence NOT achieved" or "Maximum CPU time exceeded". Only the
  paused first part of `afm_chain` (`afm_chain.out.0`) says the latter.
- `summarize-lirun` gave the verdict "pass", first into a scratch file
  (22:38 UTC). It then wrote `docs/gate-checks-lirun.json` (22:42 UTC),
  just after the relaxation below had started.

**The results:**

| Order | `starting_magnetization` (fraction of valence charge) | Moment at the start (μB per cell) | Moment at the end | Energy minus non-magnetic (meV per Ru) |
| --- | --- | --- | --- | --- |
| `fm` | 0.6 | 14.1 total, 14.8 absolute | 0.00 | +0.03 |
| `afm_a` | 0.6 | 0.0 total, 14.6 absolute | 0.00 | +0.03 |
| `afm_b` | 0.6 | 0.0 total, 14.4 absolute | 0.00 | +0.03 |
| `afm_c` | 0.6 | 0.0 total, 14.6 absolute | 0.00 | +0.03 |
| `afm_chain` (24 atoms) | 0.6 | 0.0 total, 28.7 absolute | 0.00 | +0.03 |
| `fm_low` | 0.15 | 2.9 total, 3.4 absolute | 0.00 | +0.03 |
| `afm_a_low` | 0.15 | 0.0 total, 3.7 absolute | 0.00 | +0.03 |
| `afm_chain_low` (24 atoms) | 0.15 | 0.0 total, 7.8 absolute | 0.00 | +0.03 |

- The "moment at the start" column is the first self-consistent step of each run, as
  printed by pw.x (for `afm_chain`, the first of its two outputs; it had
  fallen to 0.24 absolute when it paused). The end column is both the total
  and the absolute magnetization; every site moment is also 0.0000.
- **Every spin-polarised run reached the same state.** Each 12-atom energy is
  −949.50346746 Ry, and each 24-atom energy is exactly twice that. The
  non-magnetic run (spin not polarised) is 1.0 × 10⁻⁵ Ry per 12-atom cell
  lower. That is 0.03 meV per Ru: a numerical offset, probably between the
  spin-polarised and unpolarised code paths. It is not a magnetic state.
  Every moment is zero, and the spin-polarised energy is the higher one.
- No order has a moment, so neither the 2 meV line nor the "marginal" rerun
  on the denser mesh applies.

**The prediction** was a pass at 75% [Speculative]. It came true. One
outcome says little about whether 75% was well calibrated.

**What the pass does and does not show:**
- [Certain] In PBE, at the Materials Project's non-magnetic cell, none of the
  five collinear orders tried holds a Ru moment. Those five orders cover
  three in-plane patterns and took eight runs. `fm`, `afm_a` and
  `afm_chain` were started both high and low; `afm_b` and `afm_c` were
  started high only.
- [Likely] The untried orders listed above are unlikely to change this.
  - The antiferromagnetic stripe and chain runs collapsed from both starts,
    as did the ferromagnetic one. That argues against a robust local Ru
    moment, which most of the untried orders would need.
  - The ferromagnetic collapse alone would not show this. In a metal, a
    moment can form at one wave vector while the ferromagnet stays
    non-magnetic (chromium is the textbook case).
  - What remains is a spin-density wave at a wave vector not tried, such as
    the corner of the triangular net's zone or a period of three.
  - I put a magnetic order missed in PBE at this cell at 10% or less
    [Speculative].
- [Certain] The limits above still hold. PBE can misjudge magnetism. The cell
  is unrelaxed. LiRuN has never been made, so a Hazel result could not be
  tested by experiment.

**Next, by the pre-registered rule:** relax LiRuN at
the package settings and build its package, as for Li2Ta3N5. The
variable-cell relaxation started here at 22:42 UTC, non-magnetic, with the
package's potentials, 90 Ry cutoff and k mesh 12×8×4
(`scripts/prepare_phonon_candidate.py`, entry `lirun`).

**Update, 2026-12-02: LiRuN relaxed, packaged, and checked again at the
relaxed cell.**
- The relaxation converged at 00:44 UTC: 135.24 Å³, 0.82% below the
  Materials Project's cell, final pressure 0.00 kbar.
- The ferromagnetic start was run again at the relaxed cell with the gate's
  own settings. It lost its moment again (0.00 μB per cell). So the
  "unrelaxed cell" limit above no longer applies to that order. The other
  orders were not repeated.
- The package and its zone-centre pre-check: `docs/hazel-candidates.md`,
  "LiRuN package built; zone-centre pre-check started".

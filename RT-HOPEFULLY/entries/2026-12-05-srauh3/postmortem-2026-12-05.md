# Post-mortem: SrAuH3, 2026-12-05

Template version: v1. Written the day after the outcome, from the repository's records.

The claim was a usable ambient-pressure candidate. It missed. Ranked by how well I can support each reading:

1. **Missing physics: a stability warning was in the repository and did not gate the nomination** [Certain that it was
   there; Likely that it was the right warning]. Our own table of 2026-11-27 said SrAuH3 is stable only above about
   7 GPa (from the papers, not rechecked here). The track queued it anyway and gave the failing outcome 50%. So the
   result was not a surprise to the project, and "we were wrong" is the wrong reading of the physics. What was wrong
   was the process: a published prediction was allowed to put a compound in the queue with a stability warning
   attached, and the warning had no weight in the ordering.
   - **The second signal was weaker than it looked.** Alexandria's imaginary mode at 0 GPa was recorded as a reason to
     expect failure, but it belongs to the entry the package copied, which is a different arrangement from the
     published compound (`docs/hazel-candidates.md`, pre-check section). It happened to point the right way. It was
     not evidence about the published compound, and the project's 50% prior leaned on it [Likely].
2. **Target: "ambient" described the pressure of the calculation, not the pressure the compound survives** [Likely].
   HTSC-2025 lists SrAuH3 as an ambient-pressure prediction, while our own table, citing the papers, says it is stable
   only above about 7 GPa. A calculation at a structure that is not stable at 1 atm is a calculation about something
   that does not exist at 1 atm. I have not rechecked which of the two sources is right about the pressure.
3. **Method: our own package was not the published compound** [Certain]. The first failure was therefore uninformative,
   because the package held an arrangement other than the published one. Nothing in the packaging step compared
   the arrangement with the published one. The failure that mattered came from rebuilding it and rerunning. This is a
   process fault of ours, and it is also why signal 2 above is weak.
4. **Selection** [Speculative]. A list of predicted highest-Tc compounds is selected on the prediction. Optimism
   concentrates at the top of such a list, and the survey itself recorded a calculated high Tc that failed in the lab
   (`docs/training-data-sources.md`, table of 2026-11-27).

What we were not wrong about: the 50% prior was honest, one case cannot show it was miscalibrated, and the method found
the problem with a few single-point runs on local cores and not with a Hazel allocation.

Not established: whether SrAuH3 is stable at some pressure above 7 GPa and what Tc it has there. We did not test it.

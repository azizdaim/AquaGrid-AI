# Development Log

Each entry records what was done, who did it, and what was verified.
**Authorship:** `Student` = written by me. `AI` = written by an AI assistant (Claude) and reviewed by me.

---

## Phase 1: Audit (2026-12-14)

| Work | Author |
|---|---|
| Read all source files, ran tests, ran Streamlit headless, checked HTML demo matches engine | AI |
| Probe: greedy allocation vs. max-flow (Edmonds–Karp) on all 5 scenarios | AI |

**Findings:** 7/7 tests passed. Greedy delivered the max-flow optimum on all 5 scenarios, but
only because the city is small. Bugs found: B1 greedy not optimal in general, B2 A* routes
through districts, B3 priority barely affects non-critical districts, B4 critical metric reads
only the first hospital, B5 runtime checks use `assert`.

## Milestone 1: Ruler and safety net (2026-12-14)

| Work | Author |
|---|---|
| B2 fix: A* only passes through junctions (`agents.py`) | AI |
| B4 fix: `metrics.critical_satisfaction_pct` (all critical districts, demand-weighted) | AI |
| New `unused_supply` metric | AI |
| Regression tests (routing, greedy trap as `expectedFailure`, critical metric) | AI |
| Demo export excludes expected failures from the "passing" count | AI |
| `jain_index` + tests, `fairness_jain` metric (student asked AI to write it as a worked lesson) | AI |
| `unmet_critical_units` exercise | Student *(in progress)* |

**Verified:** 19 tests run, 18 pass, 1 expected failure (the documented greedy limitation).
The routing test failed before the fix and passes after it.
All 5 scenario results are unchanged apart from the new `unused_supply` and `fairness_jain` keys.

**Fairness results (Jain's index on satisfaction ratios, measured):** normal 1.0, pipe_failure 0.977,
drought 0.971, demand_spike 0.984, combined 0.969. Lesson: combined scores 0.969 while the hospital
is the *worst*-served district (43.7%). Jain ignores priority, so always report it with critical satisfaction.

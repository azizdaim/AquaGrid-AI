# Development Log

Each entry records what was done and what was verified.

---

## Phase 1: Audit (2026-12-14)

- Read all source files, ran tests, ran the Streamlit app headless, checked the HTML demo matches the engine.
- Probe: greedy allocation vs. max-flow (Edmonds–Karp) on all 5 scenarios.

**Findings:** 7/7 tests passed. Greedy delivered the max-flow optimum on all 5 scenarios, but
only because the city is small. Bugs found: B1 greedy not optimal in general, B2 A* routes
through districts, B3 priority barely affects non-critical districts, B4 critical metric reads
only the first hospital, B5 runtime checks use `assert`.

## Milestone 1: Ruler and safety net (2026-12-14)

- B2 fix: A* only passes through junctions (`agents.py`).
- B4 fix: `metrics.critical_satisfaction_pct` (all critical districts, demand-weighted).
- New metrics: `unused_supply`, `fairness_jain` (Jain's index), `unmet_critical_units`.
- Regression tests (routing, greedy trap as `expectedFailure`, critical metrics, Jain's index).
- Demo export excludes expected failures from the "passing" count.

**Verified:** 20 tests run, 19 pass, 1 expected failure (the documented greedy limitation).
The routing test failed before the fix and passes after it.
All 5 scenario results are unchanged apart from the new metric keys.

**Measured results:**

| Scenario | Served | Jain | Unmet critical units |
|---|---|---|---|
| normal | 100.0% | 1.0 | 0 |
| pipe_failure | 93.6% | 0.977 | 70 |
| drought | 78.0% | 0.971 | 0 |
| demand_spike | 85.7% | 0.984 | 0 |
| combined | 55.7% | 0.969 | 142 |

Lesson: combined scores 0.969 on fairness while the hospital is the *worst*-served district
(43.7%). Jain ignores priority, so always report it with the critical-demand metrics.

## Milestone 2: Static city vs. simulation state (2026-12-14)

Design settled in a grilling session (11 decisions), then built test-first.

- `model.py` keeps only the static layout; `Pipe` is frozen (hashable, used as a dict key).
- New `state.py`: `CityState` is the environment (flow, failures, reservoir levels, demand, deliveries).
- Agents perceive and act through `CityState`; algorithms unchanged.
- Network input validation raises `ValueError`; engine invariants remain `assert`s.

**Bug fixed:** running the policy twice on one network delivered 1100, then 650, because run 1's
pipe flow leaked into run 2. Now both runs deliver 1100 (new regression test).

**Verified:** 24 tests run, 23 pass, 1 expected failure. All 5 scenario outputs are identical to the
pre-refactor committed outputs. Validation still runs under `python -O`. Streamlit app runs with
0 exceptions and unchanged numbers.

## Cleanup (2026-12-14)

Removed generated `outputs/`, the stale Milestone 1 notes and brief PDF, and an unused `style.css`.
**Verified:** tests pass; regenerated `AquaGrid_Demo.html` is byte-identical to the committed one.

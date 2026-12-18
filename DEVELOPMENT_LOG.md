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

## Milestone 3: Hour-by-hour simulation (2026-12-14)

Design settled in a grilling session (13 decisions), then built test-first.

- Reservoirs have `storage` and `inflow` (North 7700 / 640, South 5500 / 460): inflow equals
  average demand, so normal operation balances over a day.
- `DEMAND_PATTERN` (24 values, mean exactly 1.0); the hospital's demand is flat.
- Scenarios carry failure timelines; `pipe_failure` breaks J_C-D_H at 06:00 and repairs it at 14:00.
- Each hour: events, demand, reset flows, allocate, record, refill. Stocks carry over; flows reset.
- One `random.Random(seed)` per run; random failures loop over a list, never a set.

**Verified:** 33 tests run, 32 pass, 1 expected failure. A deliberately reintroduced set-order bug
was caught only by the cross-process test (different `PYTHONHASHSEED`s), not by the same-process
one. Snapshot scenario data in the HTML demo is identical (only the embedded test count changed).

**Observed (24 h, seed 0):** pipe_failure: hospital 61.1% for hours 6-13, back to 100% at hour 14.
Night hours spill up to 368 units/h. Drought: reservoirs are effectively empty by about hour 20, after which
the city receives only its inflow (715/h, 60-78% served) while the hospital stays at 100%.
The 99.9% at the evening peak is West's single pipe (220) meeting demand 221.

## Milestone 4: Swappable allocation policies (2026-12-14)

Design settled in a grilling session (8 decisions), then built test-first.

- Policies are plain functions `policy(state) -> (transfers, decision_log)` in `POLICIES`.
- `static`: fixed cheapest route per district on the intact network, city order, one dispatch.
- `greedy`: the coordinator's own `allocate()`, filling districts fully by priority, so ordering
  is the only difference from `coordinated`.
- Tests assert correctness and each policy's defining behaviour, never which policy is better.

**Verified:** 40 tests run, 39 pass, 1 expected failure. Default (`coordinated`) scenario data in the
HTML demo is identical. Hand-checked city: greedy A=30/B=10, coordinated A=20/B=20.

**Observed (`--compare`, 24 h, seed 0, no noise; one run, not an experiment):**
- Greedy and coordinated have identical totals in every scenario; they differ only in *who*
  gets water. Drought worst district: greedy 0.0%, coordinated 45.5%. The first version of the
  table had no per-district column and could not show this, so a "worst district" column was added.
- Static loses hospital supply when its fixed route breaks (pipe_failure 66.7% vs 87.0%; combined
  23.8% vs 57.7%) and strands water: in drought, South still holds 1520 units at hour 23 while North
  is empty. Predicted from arithmetic before running: R_N-J_C (650) saturates at the morning peak.
- Static's drought worst hour (65.2%) is *better* than greedy/coordinated (60.0%): adaptive policies
  deliver more early and drain both reservoirs, so they hit a deeper trough. No policy plans ahead.

## Milestone 5: Decentralized coordination with Contract Net (2026-12-16)

Design settled in a grilling session (10 decisions), then built test-first.

- One variable changes from `coordinated`: who decides and what they know. Agent goals
  (min/max supply, utility, rationing) wait for M6.
- Districts are managers and reservoirs are contractors. Each agent decides from its own
  data plus messages; the policy function only passes messages and executes awards.
- Rules: critical districts announce full need, others at most 20; reservoirs rank
  critical first, then priority, then id, and promise no more than their level; districts
  award cheapest first. Awards execute in city order, and one that no longer fits in the
  pipe delivers what fits and is logged as a failed contract. Rounds stop when one delivers 0.

**Verified:** 50 tests run, 49 pass, 1 expected failure. All 10 new tests failed before the
code existed. A hand-built city shows a contract failing: the reservoir bids the same 20
units of pipe to two districts, and the second gets 0. Coordinated scenario data in the HTML
demo is identical.

**Observed (`--compare`, 24 h, seed 0, no noise; one run, not an experiment):**
- Served, hospital and worst-hour figures match `coordinated` in every scenario. Failed
  contracts are re-announced and filled in a later round, so they cost rounds, not water.
- Failed contracts per day: normal 10, pipe_failure 38, drought 14, demand_spike 127,
  combined 84. An hour takes up to 21 rounds.
- Combined: worst district 32.4% vs coordinated 28.6%. From hour 14 the two policies
  split the same water differently between districts. Whether that difference holds up
  is a question for M7's repeated seeds.

## Milestone 6: Reservoir rationing (2026-12-16)

Design settled in a grilling session (11 decisions), then built test-first.

- One variable: *when* reservoirs release. District goals move to M7, experiments to M8,
  the dashboard to M9.
- A run setting for every policy, off by default. The single-hour snapshot never rations.
- Each reservoir sets allowance = min(level, ceil((level + (H-1) x inflow) x F_now / sum of F over H)),
  from its own level and inflow plus a noise-free demand forecast. `release()` enforces it.

**Prototypes before the design (`coordinated`, 24 h, seed 0):**
- Without a forecast (allowance = inflow + level / H), rationing hurt days with no shortage:
  demand_spike worst hour 83.0% -> 72.6% at H=24 with 4877 units left; normal worst hour
  98.8% -> 92.9% at H=48. That is why the reservoir gets a forecast.
- With the forecast, a city-wide "is there a shortage?" check before rationing changed
  almost nothing (served differs by at most 0.3 points), so each reservoir rations on its own.

**Design change during the build:** `withheld` (level minus allowance) would have been large
in every hour even on normal days, where the allowance never limits anything (North: level
7700, allowance about 1230, releases about 700). It became `rationed_reservoirs`: reservoirs
that released exactly an allowance below their level.

**Verified:** 58 tests run, 57 pass, 1 expected failure. All 8 new tests failed before the
code existed. With rationing off, all 20 scenario x policy runs (with noise and random failures)
are identical to the previous commit, and the HTML snapshot data is identical.

**Observed (`--compare --ration 12` vs off, 24 h, seed 0; one run, not an experiment):**
- normal, pipe_failure: no change.
- drought: worst hour 60.0% -> 73.5% (static 65.2% -> 74.6%), served -1.9 points, 538 units left.
- combined: worst hour 37.1% -> 51.9%; coordinated worst district 28.6% -> 43.7%; served -1.2 points.
- demand_spike: a cost with no gain: served 94.6% -> 94.3%, greedy worst district 66.1% -> 62.1%.
- Drought hours 3-5: North is rationed while South spills and every district gets 100%, so
  rationing moved load onto a full reservoir. `rationed_reservoirs` > 0 does not mean a shortfall.
- The worst hour is still the last one: a 12-hour window cannot flatten a 24-hour decline.

## Milestone 7: District minimums, the lifeline policy (2026-12-16)

Design settled in a grilling session (9 decisions), then built test-first.

- A district's goal is an essential minimum (half its demand, rounded up; critical: all of
  it) plus a two-tier utility: water below the minimum is worth more. No separate maximum,
  because demand already caps deliveries.
- `lifeline` is a new centralized policy beside `coordinated`, so earlier results stay valid.
- A feasibility check before the design showed the 50% minimums exceed all water delivered in
  combined hours 14-23. That changed one earlier answer: tier 1 is filled in turns, not by
  priority, or Industrial (priority 1) would get nothing in those hours.

**Verified:** 65 tests run, 64 pass, 1 expected failure. All 7 new tests failed before the code
existed. The four existing policies give identical output in all 20 scenario x policy runs
(noise and random failures on), apart from the new metric, and the HTML snapshot data is identical.

**Observed (`--compare`, 24 h, seed 0; one run, not an experiment), below min district-hours:**
- drought: lifeline 0, coordinated 2; worst district 50.0% vs 45.5%.
- combined: lifeline 28, coordinated 32; worst district unchanged at 28.6%.
- combined with `--ration 12`: lifeline 0, coordinated 4, greedy 39. Rationing and lifeline
  together keep every district at its minimum all day; neither does that alone.
- demand_spike with `--ration 12`: lifeline worst district 62.1% vs coordinated 66.1%, the
  predicted cost of giving extras by priority.

**Limitation found:** tier-1 turns are equal in units, not percentage. Combined hour 18: 605
units for five districts after the hospital's single pipe (110) gives about 120 each, so Central
(demand 419) gets 28.6% while University (273) gets 49.8%. Equal percentages would give each
about 36%. A candidate for M8, not changed here.

## Milestone 8: Pre-registered main experiment (2026-12-16)

Design settled in a grilling session (12 decisions). `EXPERIMENT.md` was committed alone
(2668e4e) before any experiment code, then the framework was built test-first.

- 5 policies x 5 scenarios x rationing {off, 12} x seeds 0-99, 24 h each, demand noise 0.1,
  failure rate 0.02, repairs 8 h. A seed gives every policy the same events (checked), so
  comparisons are paired by seed. 95% percentile bootstrap, 10,000 resamples, seed 12345.
- H1 uses an equivalence margin (±1 point): an interval that merely includes 0 is not
  evidence of no difference.

**Verified:** 74 tests run, 73 pass, 1 expected failure. All new tests failed before the code
existed. HTML snapshot data identical. Full run: 5,000 runs in about 1 minute 42 seconds.

**Disclosure:** a 10-seed `--quick` check of the report format showed its verdicts in the
headings (H1 and H4 supported, H2 and H3 not). Nothing was changed in response; the plan was
already committed.

**Results (100 seeds):** all four primary hypotheses supported.
- H1: decentralized within ±1 point of coordinated on served, hospital and worst hour in
  every scenario (largest mean gap 0.22). Normal served is detectably lower (-0.07 [-0.11, -0.03])
  but far inside the margin: statistically detectable is not the same as meaningful.
- H2: lifeline below-min hours drought -0.96, combined -3.25 per day.
- H3: rationing worst hour drought +1.89 [+0.51, +3.33], combined +6.62; served -2.10, -2.97.
- H4: coordinated hospital +26.15 (pipe_failure), +31.10 (combined) over static.
- H2 and H3 were not supported at 10 seeds and are at 100: wider intervals with fewer seeds.

**Exploratory, and corrections to earlier single-seed illustrations:**
- Drought worst-hour gain from rationing is +1.9 points, not +13.5 (M6, seed 0, no noise).
  Random failures now cause many of the worst hours, which rationing cannot fix.
- Rationing + lifeline in combined averages 23.4 below-min hours (coordinated 30.0), not 0 (M7).
- Lifeline's worst-district cost in demand_spike is not detectable (+0.07 [-0.13, +0.30]).
- Rationing lengthens combined's longest shortfall by 3.8 hours [+3.4, +4.2].
- Decentralized: 162-223 messages and 0.6-2.9 failed contracts per hour.

## Milestone 9: The offline viewer on the hourly simulation (2026-12-16)

Design settled in a grilling session, then a visual direction chosen from sketches: a
cyanotype works drawing (blueprint of the city beside a paper report), not the generic dark
navy and cyan dashboard. Three commits:

1. The hourly simulation is the only engine: the single-step snapshot, `Node.supply`, the
   Streamlit app and `requirements.txt` were removed. The experiment report was rerun and
   came out byte-identical.
2. `experiment.py` also writes `results/main_experiment.json`, the summary the page shows.
3. The page: `export_demo.py` runs all 50 scenario/policy/rationing combinations for 24
   hours (seed 0, no noise) and embeds them, the experiment summary and the fonts.

**Finding while rewriting snapshot tests on hourly runs:** in normal operation West is short
at the morning and evening peaks (17 units at 07:00). Its single pipe carries 220 against a
peak demand of 238. The test now states that cap instead of assuming every district is met.

**Verified:** 80 tests run, 79 pass, 1 expected failure. New dashboard tests: embedded runs
equal fresh engine output, no external requests, evidence equals the experiment JSON, and
text colours meet 4.5:1 contrast. Screenshots with headless Chrome at 1440 px and at a true
390 px (through an iframe, since headless Chrome will not open a window that narrow).
Design detector: one warning (cream background), kept on purpose as the drawing's paper.

**Design review** (a fresh reviewer against the chosen direction) asked for fixes, all made:
network labels too small on phones (now larger; the small figures hide there, the table
has them), the strip's "100%" label clipped, section headings not printed blue like the
drawing, a rust "below" note with no mark beside it, hypothesis rows saying "Held" without a
number (they now show the largest effect and its interval), and the question starting too
far down on phones.

**Size:** the page is about 1.2 MB, against an estimate of about 550 KB: the three embedded
fonts are about 190 KB and the hourly decision logs, trimmed to 8 lines per hour, most of
the rest.

## Milestone 10: Faulty meters and the sensor experiment (2026-12-16)

Design settled in a grilling session (13 decisions). The plan (a new section of
`EXPERIMENT.md`) was committed alone (40a2576) before any sensor code.

- Each district's meter reads true demand x (1 + u), u uniform in ±`sensor_error`, from its
  own random stream (`random.Random('sensor:<seed>')`), so true demand and pipe failures are
  identical at every meter setting and runs stay paired. A test checks this.
- Every policy reads `CityState.observed`, `static` included (it used to read the truth
  directly). Metrics use the truth: served = min(delivered, true demand); the rest is
  `oversupplied` (wasted). Below-min is judged against the true half.
- Experiment conditions became `(policy, ration, sensor)`; the main report reran byte-identical
  twice (after the engine change and after the runner change).

**Verified:** 91 tests run, 90 pass, 1 expected failure. New tests failed before the code
existed. No 10-seed trial run of the sensor experiment was made, to avoid seeing verdicts
early; the full 4,000 runs took 70 seconds.

**Results (100 seeds, meter error 0.2):**
- S1 supported: coordinated loses 1.26 (combined) to 3.77 (normal) points of water served.
- S2 supported: decentralized within ±1 of coordinated everywhere (largest gap 0.15). Meter
  errors did not compound across negotiation rounds.
- S3 **not supported, and reversed**: lifeline has more below-min hours than coordinated,
  drought +1.85 [+1.38, +2.35], combined +4.71 [+4.09, +5.34].
- S4 supported: hospital +25.90 (pipe_failure), +30.64 (combined) over static.

**Exploratory, checked after seeing S3 (not a claim):** in combined, 956 of lifeline's 3,445
below-min district-hours (28%) were hours where it delivered half of the *reading* but not
half of the *truth*; for coordinated, 224 of 2,974 (8%). The difference (732) is larger than
lifeline's whole excess (471), which fits the idea that a policy aiming exactly at a line is
fragile to measurement error, while coordinated's turns past the line act as a margin.
Other exploratory results: static wastes the least water (it delivers least) and loses the
fewest points; lifeline wastes and loses the most.

**Follow-ups:** a lifeline with a safety margin (target above half of the reading) needs its
own pre-registered test; meter bias, dropouts and a dose sweep remain.

## Milestone 11: A lifeline with a safety margin (2026-12-17)

Design settled in a grilling session (6 decisions). The plan was committed alone (7b5c535)
before `safe_lifeline` existed.

- `safe_lifeline` = lifeline with tier-1 targets of ceil(0.5 x reading / (1 - rated error)),
  capped at the reading. The margin is worked out from the meters' rated accuracy (worst-case
  design), not tuned. Agents know the rated error from `CityState.meter_error`.
- A new policy, not a changed lifeline, so the M10 results keep describing what they tested.
  The main experiment and the viewer's playback now name their five policies; otherwise
  registering a sixth policy would have changed the pre-registered main report.
- The hand-built test reproduces the M10 failure: every meter reads 20% low and water is
  scarce (5% of storage). lifeline leaves three districts below their true half; safe_lifeline
  leaves none. The scarce level was found by scanning supply levels.

**Verified:** 99 tests run, 98 pass, 1 expected failure. Main and sensor reports reran
byte-identical (twice: once during the change, once on the final code). Margin experiment:
1,500 runs in 45 seconds. No trial run before the full one.

**Results (100 seeds, meter error 0.2):** all three supported.
- M1: safe_lifeline vs coordinated below-min hours drought -0.33 [-0.47, -0.21], combined
  -1.39 [-1.69, -1.11]. The S3 reversal is gone, though the advantage is smaller than lifeline's
  with exact meters (H2: -0.96 and -3.25).
- M2: vs lifeline drought -2.18, combined -6.10.
- M3: served within ±1 of lifeline everywhere; in fact slightly higher (+0.04 to +0.10).

**Exploratory:** none of safe_lifeline's remaining below-min hours met its safe target (the
rounding case never happened). Almost all are districts cut off by a broken or full pipe while
water was left; only combined ran out of water (686 of 2,835). In normal, 1,019 of 1,501 were
districts receiving nothing, the 2%-per-hour random failures, and every policy has about 15
such hours a day. Worst district %: small, mixed differences.

**Follow-ups:** mis-rated meters (agents believe ±10% when it is ±20%), a decentralized safe
lifeline, meter bias and dropouts.

## Milestone 12: A viewer a non-specialist can follow (2026-12-18)

Design settled in a grilling session (13 decisions). No change to the simulation, the
experiments or the results.

- Plain names on screen (Fixed shares, First come first served, Central control room,
  Neighbourhoods bargain, Everyone gets a minimum first), the code name in small type.
  "Below-minimum hours" is "hours of shortage", defined once under the headline cards.
- The tour's sentences are written by `export_demo.story` from hour-to-hour changes (pipe
  breaks and repairs, the hospital, reservoirs running dry, neighbourhoods dropping below half,
  rationing). Generated, not hand-written, so they cannot describe something the run did not
  do; tests tie them to the data. A typical day has about three key moments, not the 5-8
  first estimated.
- Side-by-side opens on the drought, not the combined crisis as planned: in the one scripted
  day the combined crisis ends nearly level (30 vs 28 hours of shortage), the drought 8 vs 0.
  It is labelled as one example day; the evidence is the 100-day experiment.
- The first headline card draft ("working together beats each neighbourhood for itself") was
  not a tested claim and was replaced by H1's. Headline numbers round halves up, like the
  page's JavaScript, after the two disagreed on 3.25.

**Verified:** 105 tests run, 104 pass, 1 expected failure. Headless Chrome at 1440 px and 390 px;
"Next moment", the comparison controls and "Show the maths" exercised by a scripted click
probe. Keyboard use relies on native buttons, selects and details; not tested with a screen
reader.

## Milestone 13: Meters worse than rated (2026-12-18)

The "be the controller" game was proposed for M13 and dropped: the side-by-side view already
gives most of its value, one scripted day gives few distinct outcomes, and rewarding a single
day pulls attention from the 100-day evidence. Design settled in a grilling session (4
decisions); the plan was committed alone (61c5456) before any code.

- `rated_error` is what the agents believe; left out, it is the truth. Only `safe_lifeline` reads
  it. A condition's optional fourth item carries it, so every three-item condition, and every
  earlier report, means what it did. `runs.csv` leaves the always-empty column out.

**Verified:** 111 tests run, 110 pass, 1 expected failure. Main, sensor and margin reports
reran byte-identical. Mis-rated experiment: 2,000 runs; all four experiments took 4.4 minutes.

**Results (100 seeds, meters ±0.2, rated ±0.1):**
- R1 supported: mis-rated vs lifeline drought -1.25 [-1.63, -0.90], combined -2.88 [-3.30, -2.46].
- R2 not supported, reversed: mis-rated vs coordinated drought +0.60 [+0.36, +0.85], combined
  +1.83 [+1.41, +2.26].
- R3 supported: mis-rated vs correctly rated drought +0.93, combined +3.22.

The M11 fix holds only when the meters' rating is right. Exploratory: served % differed by at
most 0.2 points between arms.

**Follow-ups:** a margin that learns the meter error from data instead of trusting the rating;
meters better than rated; a sweep over ratings.

## Milestone 14: The rating sweep (2026-12-18)

Design settled in a grilling session (5 decisions); the plan was committed alone (1f9f5bd)
before any code. No engine change: M13's `rated_error` was enough.

**Verified:** 114 tests run, 113 pass, 1 expected failure. Main, sensor, margin and mis-rated
reports reran byte-identical. Sweep: 4,000 runs. The curve's points at 0, 0.1 and 0.2 equal the
S3, R2 and M1 results, a check that the arms are wired as intended. Chart checked at 1440 px
and 390 px.

**Results (100 seeds, meters ±0.2):**
- W1 not supported: believing 0.15 ties or loses (drought +0.06 [-0.12, +0.23], combined +0.36
  [+0.03, +0.68]).
- W2 supported: believing 0.3 serves +0.03 to +0.06 points vs 0.2.
- W3 not supported, reversed: believing 0.3 has more below-min hours than 0.2 (drought +0.20
  [+0.12, +0.30], combined +0.90 [+0.71, +1.10]). My prediction (a bigger margin only helps)
  was wrong.

Exploratory: break-even at the true error, 0.2, which is also the best rating. One untested
explanation for W3: with scarce water, inflated minimums for the first districts in the
round-robin leave too little for the rest.

**Follow-ups:** test that explanation (log which districts miss their minimum, by turn order);
a sweep at other true errors.

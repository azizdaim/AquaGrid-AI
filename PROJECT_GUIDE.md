# AquaGrid AI: the complete project guide

Everything about the project as of Milestone 14 (2026-12-18): what it is, how it works, what it
found, why it was built this way, and how to defend it. Numbers are copied from the code and the
`results/` files, not from memory.

**Contents**

1. [The project in one minute](#1-the-project-in-one-minute)
2. [The research question and the answer so far](#2-the-research-question-and-the-answer-so-far)
3. [How to run everything](#3-how-to-run-everything)
4. [Repository map](#4-repository-map)
5. [The simulated city](#5-the-simulated-city)
6. [One simulated hour, step by step](#6-one-simulated-hour-step-by-step)
7. [The agents](#7-the-agents)
8. [The six allocation policies](#8-the-six-allocation-policies)
9. [Rationing](#9-rationing)
10. [Faulty meters and safety margins](#10-faulty-meters-and-safety-margins)
11. [Metrics](#11-metrics)
12. [How the experiments work](#12-how-the-experiments-work)
13. [The five experiments and their results](#13-the-five-experiments-and-their-results)
14. [The story the results tell](#14-the-story-the-results-tell)
15. [The offline viewer](#15-the-offline-viewer)
16. [Tests](#16-tests)
17. [Engineering decisions worth defending](#17-engineering-decisions-worth-defending)
18. [Limitations](#18-limitations)
19. [Questions you may be asked](#19-questions-you-may-be-asked)
20. [Glossary](#20-glossary)
21. [Milestone timeline](#21-milestone-timeline)
22. [Open follow-ups and known loose ends](#22-open-follow-ups-and-known-loose-ends)

---

## 1. The project in one minute

AquaGrid AI simulates a small, made-up city's water network over a 24-hour day: two reservoirs,
three junctions, six districts (one is a hospital), and 16 pipes. Each hour, software agents
decide how much water each district gets and which pipes carry it. Crises are scripted or
random: pipes break, reservoirs run low, demand surges.

The project compares six ways of making those decisions (the "policies"), from a fixed
timetable to agents that negotiate with each other. It tests claims about them in five
**pre-registered experiments** (16,500 simulated days in total): each claim was written down
and committed to git *before* the code that tests it existed, and every claim is reported,
including the four that failed.

It is plain Python (standard library only, nothing to install), with 114 automated tests and a
single offline HTML page that explains it all to non-specialists.

- Repository: https://github.com/azizdaim/AquaGrid-AI
- Live viewer: https://azizdaim.github.io/AquaGrid-AI/AquaGrid_Demo.html

---

## 2. The research question and the answer so far

> How can cooperative multi-agent decision-making improve water distribution and crisis
> response under resource constraints and infrastructure failures?

The answer so far, in five findings:

1. **Cooperation without a boss works.** Districts and reservoirs negotiating among themselves
   (Contract Net) deliver as much water as one central coordinator that sees the whole city:
   within 0.22 percentage points on every measure (H1). The price is about 168-223 messages per
   simulated hour.
2. **Coordination beats fixed plans in a crisis.** When the hospital's main pipe breaks, an
   agent that reroutes gets the hospital 26-31 more percentage points of its water than a fixed
   timetable (H4).
3. **The sharing rule matters more than the total.** Guaranteeing every district half its
   demand before anyone gets extras ("lifeline") cuts hours of shortage by about 1 a day in a
   drought and 3.25 in the combined crisis (H2), at the same total water.
4. **Agents are only as good as their information.** With water meters off by up to ±20%,
   lifeline's advantage reverses (S3 failed): it stops at half of what a *meter* says, and a
   meter reading low leaves the district below its *true* half.
5. **A safety margin fixes that, but only if you know how bad the meters are.** Aiming each
   minimum at half the reading divided by (1 - meter error) restores the advantage at no cost
   in water (M1-M3). If the agents believe the meters are better than they are, the fix fails
   (R2), and a sweep shows it works only at the true error or above, best exactly at the true
   error (W1-W3).

Rationing (holding water back for later hours) raises the worst hour of the day but costs total
water served (H3).

---

## 3. How to run everything

Requires Python 3.10 or newer. Nothing to install.

```bash
# One simulated day, printed hour by hour
python3 demo.py --scenario pipe_failure
python3 demo.py --scenario drought --hours 48 --seed 7
python3 demo.py --all                          # every scenario
python3 demo.py --compare --sensor-error 0.2   # all policies side by side, meters off by ±20%

# The test suite (114 tests: 113 pass, 1 expected failure)
python3 -m unittest discover -s tests

# The experiments (each rewrites its results/*.md and .json)
python3 experiment.py              # main experiment: 5,000 runs, ~1.7 min
python3 experiment.py --sensor     # faulty meters: 4,000 runs
python3 experiment.py --margin     # safety margin: 1,500 runs
python3 experiment.py --misrated   # meters worse than rated: 2,000 runs
python3 experiment.py --sweep      # rating sweep: 4,000 runs
python3 experiment.py --quick      # 10 seeds, a wiring check, not a result (writes results/quick_*)

# Rebuild the offline page (runs the tests first, embeds the result)
python3 export_demo.py
```

All five experiments together take about 6-7 minutes. Rerunning any of them gives
byte-identical files: that is how the project checks a code change did not alter old results.

---

## 4. Repository map

| Path | What it is |
|---|---|
| `aquagrid/model.py` | The static city: `Node`, `Pipe`, `WaterNetwork`, `make_city()`. Never changes during a run. |
| `aquagrid/state.py` | `CityState`: everything that changes (flows, failures, reservoir levels, demand, meter readings, deliveries). |
| `aquagrid/agents.py` | The four agent roles and the messages between them; A* routing lives in `NetworkAgent`. |
| `aquagrid/policies.py` | The six allocation policies and the `POLICIES` registry. |
| `aquagrid/scenarios.py` | The five scenarios and the 24-hour demand pattern. |
| `aquagrid/simulator.py` | `run_simulation()`: the hour-by-hour engine, and `summarize()` for each hour's record. |
| `aquagrid/metrics.py` | Pure metric functions: Jain's index, critical satisfaction, longest shortfall, negotiation stats, bootstrap interval. |
| `aquagrid/experiment.py` | Experiment machinery: `run_one`, `run_all`, `paired`, `evaluate`, `summary`, `break_even`, and every hypothesis list. |
| `demo.py` | Command-line demo. |
| `experiment.py` | Runs an experiment and writes its report. |
| `export_demo.py` | Builds `AquaGrid_Demo.html` from `demo_template.html`; also writes the tour sentences and headline cards. |
| `demo_template.html` | The page's source (HTML, CSS, JavaScript); the data is injected at `__DATA__`. |
| `AquaGrid_Demo.html` | The generated page (~1.36 MB, fonts and data embedded). Committed so GitHub Pages can serve it. |
| `EXPERIMENT.md` | The pre-registered plans for all five experiments. |
| `results/` | Each experiment's report (`.md`) and summary (`.json`). `runs.csv` and `quick_*` are git-ignored. |
| `tests/` | 13 test files, 114 tests. |
| `README.md` | Public overview with results tables. |
| `CHANGELOG.md` | What changed, in "Keep a Changelog" form. |
| `DEVELOPMENT_LOG.md` | Milestone-by-milestone record: decisions, verification, observations. |
| `DESIGN.md`, `PRODUCT.md`, `.impeccable/` | The viewer's design system and design-tool settings. |
| `assets/fonts/` | Archivo Narrow and Source Serif 4 (embedded into the page at export). |

---

## 5. The simulated city

All numbers are invented for teaching. Water is in abstract **units per hour**; there is no
pressure or travel time.

### Nodes

| Id | Name | Kind | Average demand / storage | Priority |
|---|---|---|---|---|
| R_N | North Reservoir | reservoir | storage 7,700, inflow 640/h | |
| R_S | South Reservoir | reservoir | storage 5,500, inflow 460/h | |
| J_W, J_C, J_E | West, Central, East Junction | junction | | |
| D_H | Hospital | district, **critical** | 180 (flat all day) | 10 |
| D_U | University | district | 150 | 5 |
| D_C | Central | district | 230 | 4 |
| D_E | East | district | 200 | 3 |
| D_W | West | district | 170 | 2 |
| D_I | Industrial | district | 170 | 1 |

Total inflow (1,100/h) equals total average demand (1,100/h), so a normal day balances.

### Pipes

16 pipes, each with a **capacity** (units per hour, either direction) and a **cost** (a routing
weight A* minimizes). Two facts drive many results:

- The hospital has two pipes: J_C-D_H (capacity 240, its main) and J_E-D_H (110, the backup).
  When the main breaks, at most 110 units an hour can reach it, against a demand of 180 (252 in
  the 40%-surge scenarios).
- West has one pipe (J_W-D_W, 220). At the morning and evening peaks its demand (about 238)
  exceeds that, so West is short for a few hours even on a normal day.

**Routing rule:** water may only pass *through* junctions. Reservoirs and districts can be the
start or end of a route, never a stop in the middle (this was bug B2 in the audit).

### The demand pattern

Non-critical districts follow a 24-value daily shape (low at night, peaks at 07:00-08:00 and
18:00-19:00), averaging exactly 1.0. The hospital is flat. Random runs add demand noise of up to
±10% per district per hour.

### The five scenarios

| Key | Plain name | What happens |
|---|---|---|
| `normal` | Normal day | Everything works; reservoirs full. |
| `pipe_failure` | Hospital pipe breaks | J_C-D_H breaks at 06:00, repaired at 14:00. |
| `drought` | Drought | Storage and inflow at 65%. |
| `demand_spike` | Demand surge | Every district needs 40% more. |
| `combined` | Everything at once | 65% supply, 40% more demand, and J_C-D_H breaks at 06:00 for the rest of the day. |

In the experiments, every working pipe also has a 2% chance an hour of breaking at random, and
is repaired 8 hours later.

---

## 6. One simulated hour, step by step

`run_simulation()` in `simulator.py` repeats this for each hour:

1. **Events.** Repairs that are due happen, scripted failures start, then random failures roll.
2. **Demand.** Each district's true demand = average x pattern x scenario multiplier x (1 + noise).
   Then each meter reads it: `observed = round(true x (1 + u))`, u uniform in ±`sensor_error`.
3. **Reset flows.** Pipe flows and this hour's deliveries go to zero; stocks (reservoir levels,
   broken pipes) carry over.
4. **Rationing** (if switched on): each reservoir sets its release allowance for the hour.
5. **Allocate and record.** The chosen policy runs, then `summarize()` checks invariants and
   records the hour.
6. **Refill.** Each reservoir gains its inflow; anything above storage spills.

**Randomness.** Each run uses its own `random.Random(seed)`, never the global one. The meters use
a second, separate stream, `random.Random(f'sensor:{seed}')`, so turning meter error on does not
change the demand noise or the pipe failures. Same seed, same day, for every policy: that is what
makes the experiments fair comparisons.

**Invariants** checked every hour (engine bugs, not bad input, so they are `assert`s): water
released equals water delivered, no pipe over capacity, no flow in a broken pipe, no district
sent more than its meter reading.

---

## 7. The agents

Four roles, in `agents.py`. They act only on what they can see in `CityState`.

| Agent | Knows | Does |
|---|---|---|
| `DistrictAgent` | Its own meter reading, priority, whether it is critical | Requests water; computes its minimum (`minimum`, `safe_minimum`); in Contract Net, announces needs and awards contracts. |
| `ReservoirAgent` | Its own level and inflow, the public demand forecast | Offers water, releases it, rations it, bids in Contract Net. |
| `NetworkAgent` | The pipes and their remaining capacity | Finds routes with A*; proposes the cheapest route from any reservoir with water. |
| `CrisisCoordinatorAgent` | Everything (the central planner) | Hands out water in 20-unit chunks according to the policy's order. |

Messages are small data classes: `WaterRequest`, `WaterOffer`, `RouteProposal`.

**A\* search** finds the cheapest route by pipe cost, skipping broken or full pipes, using the
straight-line distance as its heuristic. The heuristic never overestimates, so A* returns the
cheapest route.

---

## 8. The six allocation policies

Each policy is a plain function `policy(state) -> (transfers, decision_log)`, registered in
`POLICIES`. Swapping a policy changes nothing else. The first three form an **ablation ladder**:
each adds exactly one capability, so a difference in results can be traced to that capability.

| Policy | Plain name on the page | Rule |
|---|---|---|
| `static` | Fixed shares | Each district gets one fixed route (cheapest on the intact network), served once, in city order. No rerouting, no priority, does not know who is critical. |
| `greedy` | First come, first served | Highest priority first, fill each district completely, rerouting with A*. |
| `coordinated` | Central control room | Critical districts first in full, then 20-unit turns round the others (in priority order) until no progress. |
| `decentralized` | Neighbourhoods bargain | Contract Net negotiation; no one sees the whole city (below). |
| `lifeline` | Everyone gets a minimum first | Critical in full; then every district up to its minimum (half its reading, rounded up) in 20-unit turns; then extras by priority. |
| `safe_lifeline` | Minimum first, allowing for bad meters | Lifeline with a bigger minimum: `min(reading, ceil(0.5 x reading / (1 - rated error)))`. |

`greedy` and `coordinated` use the same 20-unit dispatch, so *order* is the only difference.
They deliver the same total; they differ in *who* gets it (in one drought day: worst district
0% vs 45.5%).

Why lifeline's minimums are filled **in turns**, not by priority: in the combined crisis the
minimums exceed all water delivered in hours 14-23, so priority order would give Industrial
(priority 1) nothing.

### Contract Net (the decentralized policy)

Repeated rounds, each with three messages:

1. **Announce.** Each district with unmet need asks for water: the full need if critical, at most
   20 units otherwise.
2. **Bid.** Each reservoir bids on announcements (critical first, then priority), with a route and
   an amount, never promising more than it holds.
3. **Award.** Each district accepts the cheapest bids first, up to what it asked for.

Awards then execute in city order. Each reservoir bid against the pipes *as they were*, not
knowing other reservoirs' bids, so a later award may find its pipe already full: that contract
**fails** (delivers what fits, logged) and the district re-announces next round. Rounds stop
when one delivers nothing. Failed contracts cost rounds and messages, not water.

---

## 9. Rationing

Off by default; `ration_horizon=12` switches it on. Each reservoir, on its own, limits this
hour's release to

```
allowance = min(level, ceil((level + (H - 1) x inflow) x F_now / sum of F over the next H hours))
```

where F is a noise-free forecast of city demand. In words: spread the water you will have over
the next H hours in proportion to forecast demand. Prototypes without a forecast hurt days with
no shortage, which is why the forecast is there.

---

## 10. Faulty meters and safety margins

- **`sensor_error`** (Milestone 10): the true bound on meter error. Agents see `observed`, never
  the true demand. Deliveries are capped at the reading. Results are scored against the truth:
  `served = min(delivered, true demand)`; water above true demand counts as **wasted**
  (`oversupplied`).
- **`safe_minimum`** (Milestone 11): a reading can be as low as (1 - error) x truth, so aiming at
  half the reading divided by (1 - error) still reaches half the truth. Capped at the reading.
  With error 0 it equals lifeline's minimum.
- **`rated_error`** (Milestone 13): the error the agents *believe*. Left out, it equals
  `sensor_error`. Only `safe_lifeline` reads it (through `CityState.meter_error`).

Worked example, reading 80, true error 0.2: lifeline aims at 40; safe_lifeline rated 0.2 aims at
ceil(40 / 0.8) = 50; rated 0.1 aims at ceil(40 / 0.9) = 45. If the true demand is 100 (meter 20%
low), only the correctly rated margin reaches the true half (50).

---

## 11. Metrics

Per hour (`summarize`) and per day (`experiment.run_one`):

| Metric | Meaning |
|---|---|
| `served_pct` | Water delivered (up to true demand) / total true demand, over the day. |
| `hospital_pct` | Same, for critical districts only (demand-weighted). |
| `worst_hour_pct` | The day's lowest hourly served %. |
| `worst_district_pct` | The lowest single district's served % in any hour. |
| `below_min_hours` | **"Hours of shortage"**: each hour, count the non-critical districts getting less than half their *true* demand; add up over the day. Two districts short for one hour = 2. |
| `longest_shortfall` | Longest run of consecutive hours under 95% served. |
| `mean_jain` | Jain's fairness index (1 = perfectly equal shares, 1/n = one district gets everything), averaged over hours. |
| `wasted` | Units sent above true demand (meter over-reads). |
| `messages_per_hour`, `failed_per_hour` | Contract Net only: announcements + bids + awards, and failed contracts. |

Jain's index alone can mislead: in an early combined run it scored 0.969 ("very fair") while the
hospital was the *worst*-served district. It ignores priority, so it is always reported with the
critical-demand metrics.

---

## 12. How the experiments work

- **Pre-registration.** Each plan (conditions, metrics, hypotheses, pass rules) is written in
  `EXPERIMENT.md` and committed alone, before the code to test it. This rules out changing a
  claim after seeing the data. Git history proves the order.
- **Paired by seed (common random numbers).** Seed 7 gives every policy the identical day: same
  demand noise, same pipe failures, same meter errors. Each comparison is the per-seed difference
  A - B, so day-to-day luck cancels.
- **100 seeds** per condition (seeds 0-99), 24 hours each, demand noise ±10%, 2% failure rate,
  8-hour repairs.
- **Percentile bootstrap.** To get a 95% interval for the mean difference: resample the 100
  differences with replacement 10,000 times (seed 12345), take each resample's mean, and keep the
  middle 95%. It assumes no bell curve, which suits data that is mostly zeros with a few large
  values.
- **Pass rules**, fixed in advance:
  - `below_0`: the whole interval is below 0 (A is lower than B).
  - `above_0`: the whole interval is above 0.
  - `within_1`: the whole interval lies within -1 to +1 (an **equivalence** test: "no meaningful
    difference"). An interval that merely contains 0 is *not* evidence of no difference.
  - A hypothesis with several checks (e.g. drought and combined) holds only if every check passes.
- **Exploratory vs. claims.** Anything not pre-registered is labelled exploratory. With many
  comparisons, about 1 in 20 intervals excludes 0 by chance.
- **Statistically detectable is not the same as meaningful.** In H1, normal served differs by
  -0.07 points with an interval excluding 0, yet sits far inside the ±1 margin.

---

## 13. The five experiments and their results

Differences are A - B, as mean [95% interval]. "Hours" means hours of shortage per day.

### Main experiment (Milestone 8): 5,000 runs

5 policies (`static`, `greedy`, `coordinated`, `decentralized`, `lifeline`) x 5 scenarios x
rationing {off, 12 h} x 100 seeds. Exact meters.

| | Claim | Result |
|---|---|---|
| H1 | Decentralized matches coordinated within ±1 point on served, hospital and worst hour, all 5 scenarios | **Held.** Largest gap 0.22 points. |
| H2 | Lifeline has fewer hours of shortage than coordinated (drought, combined) | **Held.** -0.96 [-1.33, -0.65]; -3.25 [-3.79, -2.73]. |
| H3 | Rationing raises the worst hour and costs served (drought, combined) | **Held.** Worst hour +1.89 [+0.51, +3.33], +6.62 [+5.33, +7.90]; served -2.10 [-2.49, -1.70], -2.97 [-3.34, -2.60]. |
| H4 | Coordinated gives the hospital more than static (pipe failure, combined) | **Held.** +26.15 [+23.94, +28.49]; +31.10 [+29.67, +32.49]. |

Exploratory: decentralization costs about 168-223 messages and 0.9-2.9 failed contracts per
hour. Earlier single-day "wins" shrank a lot over 100 random days (e.g. rationing's drought
worst-hour gain is +1.9, not the +13.5 seen on one scripted day).

### Sensor experiment (Milestone 10): 4,000 runs

`static`, `coordinated`, `decentralized`, `lifeline` x 5 scenarios x meters {exact, ±20%} x 100.

| | Claim | Result |
|---|---|---|
| S1 | Faulty meters cost coordinated water served, all 5 scenarios | **Held.** -1.26 to -3.77 points. |
| S2 | With faulty meters, decentralized still matches coordinated within ±1 | **Held.** Largest gap 0.15. |
| S3 | With faulty meters, lifeline still has fewer hours than coordinated | **Failed, reversed.** +1.85 [+1.38, +2.35]; +4.71 [+4.09, +5.34]. |
| S4 | With faulty meters, coordinated still beats static for the hospital | **Held.** +25.90; +30.64. |

Why S3 reversed (exploratory): lifeline stops at half of the *reading*. A meter reading low
leaves the district just under its *true* half, while coordinated keeps sharing past the line.
In combined, 28% of lifeline's shortage hours met the reading's half, vs 8% for coordinated.

### Margin experiment (Milestone 11): 1,500 runs

`coordinated`, `lifeline`, `safe_lifeline` x 5 x 100, meters ±20%.

| | Claim | Result |
|---|---|---|
| M1 | safe_lifeline has fewer hours than coordinated | **Held.** -0.33 [-0.47, -0.21]; -1.39 [-1.69, -1.11]. |
| M2 | safe_lifeline has fewer hours than lifeline | **Held.** -2.18 [-2.74, -1.66]; -6.10 [-6.86, -5.35]. |
| M3 | The margin is nearly free: served within ±1 of lifeline | **Held.** +0.04 to +0.10. |

Exploratory: none of safe_lifeline's remaining shortage hours met its safe target; nearly all are
districts cut off by a broken or full pipe while water was left.

### Mis-rated meter experiment (Milestone 13): 2,000 runs

Meters truly ±20%; arms: coordinated, lifeline, safe_lifeline rated 0.2, safe_lifeline rated 0.1
("mis-rated").

| | Claim | Result |
|---|---|---|
| R1 | Mis-rated beats plain lifeline | **Held.** -1.25 [-1.63, -0.90]; -2.88 [-3.30, -2.46]. |
| R2 | Mis-rated beats coordinated | **Failed, reversed.** +0.60 [+0.36, +0.85]; +1.83 [+1.41, +2.26]. |
| R3 | Mis-rated has more hours than correctly rated | **Held.** +0.93 [+0.66, +1.21]; +3.22 [+2.73, +3.73]. |

### Rating sweep (Milestone 14): 4,000 runs

Meters truly ±20%; coordinated plus safe_lifeline believing 0, 0.05, ..., 0.30.

| | Claim | Result |
|---|---|---|
| W1 | Believing 0.15 still beats coordinated | **Failed.** +0.06 [-0.12, +0.23]; +0.36 [+0.03, +0.68]. |
| W2 | Believing 0.30 serves within ±1 of believing 0.20 | **Held.** +0.03 to +0.06. |
| W3 | Believing 0.30 has fewer hours than believing 0.20 | **Failed, reversed.** +0.20 [+0.12, +0.30]; +0.90 [+0.71, +1.10]. |

The curve (believing R minus coordinated, hours of shortage, exploratory):

| Believed | Drought | Combined |
|---|---|---|
| 0.00 | +1.85 | +4.71 |
| 0.05 | +1.31 | +3.45 |
| 0.10 | +0.60 | +1.83 |
| 0.15 | +0.06 | +0.36 |
| **0.20** | **-0.33** | **-1.39** |
| 0.25 | -0.18 | -0.95 |
| 0.30 | -0.13 | -0.49 |

Break-even (smallest rating clear of 0 in both crises): **0.20, the true error**, which is also
the best. The rows at 0, 0.10 and 0.20 reproduce S3, R2 and M1 exactly: a consistency check that
the experiments are wired correctly. One *untested* explanation for W3: with scarce water, the
first districts in the turn order take larger minimums and leave too little for the rest.

**Scorecard:** 17 pre-registered hypotheses, 13 held, 4 failed (S3, R2, W1, W3), all reported.

---

## 14. The story the results tell

H2: "minimum first" is the fairest rule in a crisis → S3: it breaks when meters are wrong →
M1-M3: a margin worked out from the meters' rated accuracy fixes it for free → R2: but not if the
rating is wrong → W1-W3: it works only at the true rating or above, and best exactly at it.

The lesson: **a worst-case design is only as safe as its worst-case numbers.** The central
coordinator needs no rating at all, which is why it wins whenever the rating is too optimistic.

---

## 15. The offline viewer

`AquaGrid_Demo.html` is one self-contained file: open it in any browser, offline. No network
requests (a test enforces this). It is generated by `python3 export_demo.py`, which runs the
tests, runs all 50 playback days (5 main policies x 5 scenarios x rationing off/12, seed 0, no
randomness), and injects them, the five results JSON files and the fonts into
`demo_template.html`.

**Look:** a "cyanotype works drawing": a blueprint of the city on the left (sticky on desktop),
a paper report on the right. Fonts: Archivo Narrow and Source Serif 4. Text colours meet WCAG AA
contrast (a test checks them).

**Six sheets:**

1. **In plain words:** a four-sentence opening for non-specialists, then the research question
   and a summary of every hypothesis.
2. **The city:** a legend for every mark on the map.
3. **Watch a crisis:** pick crisis, strategy and rationing; play or step through the day. The
   **"Next moment"** button jumps between key hours, with one or two sentences each (e.g. "The
   Central Junction-Hospital pipe breaks. The hospital gets only 61% of what it needs."). Those
   sentences are generated in Python from the run's own data (`export_demo.story`) and tested
   against it, so they cannot describe something that did not happen. Also a 24-hour strip, a
   district table and the agents' own log lines.
4. **Compare two strategies:** two maps on the same day, one hour slider, a running count of
   hours of shortage. Opens on the drought (First come, first served 8 vs Everyone gets a minimum
   first 0), labelled as one example day.
5. **Evidence:** three headline cards in plain words (built by `export_demo.headlines`, which
   refuses to export if the verdicts it states ever change), then every finding as a plain
   sentence with bars and a "Show the maths" panel holding the intervals, and the rating-sweep
   chart.
6. **Limits.**

Water flows on the maps all the time (paused for users who ask for reduced motion).

---

## 16. Tests

114 tests in 13 files; 113 pass and 1 is an **expected failure**.

| File | Tests | Covers |
|---|---|---|
| `test_engine.py` | 17 | Routing, conservation of water, validation, state separation |
| `test_experiment.py` | 15 | Bootstrap, pairing by seed, pass rules, summaries, hypothesis wiring |
| `test_dashboard.py` | 10 | Page data equals engine output, no network requests, contrast, tour sentences, headline numbers |
| `test_decentralized.py` | 10 | Contract Net rules, failed contracts |
| `test_simulation.py` | 9 | Hourly loop, reproducibility across processes |
| `test_rationing.py` | 8 | Allowance formula and effects |
| `test_sensors.py` | 8 | Meter model, separate random stream, scoring against truth |
| `test_lifeline.py`, `test_margin.py`, `test_policies.py`, `test_metrics.py` | 7 each | Policies' defining behaviour, safe minimum, metrics |
| `test_misrated.py` | 6 | `rated_error` default, validation, experiment wiring |
| `test_sweep.py` | 3 | Believing 0 = lifeline, sweep wiring, break-even |

**The expected failure** (`tests/test_engine.py`) documents a known limit: greedy allocation is not optimal in general.
A hand-built network where greedy delivers less than the true maximum (max-flow) is kept as a
test marked `expectedFailure`, so the limitation is visible, not hidden. The page's "tests
passing" count excludes it.

Policy tests check correctness and each policy's defining behaviour, never "which policy is
better": that question belongs to the experiments.

---

## 17. Engineering decisions worth defending

- **Standard library only.** Nothing to install, nothing to break; anyone can rerun every result.
- **Static model vs. changing state** (`model.py` vs `state.py`). An early bug delivered 1,100
  units on the first run and 650 on the second because flow leaked between runs; separating the
  two fixed it, and a regression test keeps it fixed.
- **Policies as plain functions in a registry** (strategy pattern). Adding one touches nothing
  else, and the experiments loop over names.
- **One variable per milestone.** Each milestone changed one thing (who decides, when water is
  released, what a district needs, what meters say), so effects can be attributed.
- **New policy instead of changing an old one** (`safe_lifeline` beside `lifeline`), so earlier
  results keep describing what they tested.
- **Defaults that preserve the past.** `sensor_error=0`, `rated_error=None`, optional fourth
  condition item: every earlier run stays identical, checked by rerunning old reports
  byte-for-byte after each change.
- **Two random streams.** Meters never shift demand or failures, so meter effects are isolated.
- **`assert` for engine invariants, `ValueError` for bad input.** Different failures, different
  tools.
- **Generated explanations.** The tour's sentences and the headline cards come from the data, with
  tests, so the page cannot drift from the results.

---

## 18. Limitations

- The city is synthetic and small; the numbers are invented, not from a real utility.
- No hydraulics: no pressure, no travel time. A pipe carries up to its capacity or is broken.
- Each run is 24 hours, so water saved for tomorrow is worth nothing. That undervalues rationing.
- Meter error is unbiased random noise only: no bias, drift, lag or dropouts.
- Only one true meter error (±20%) was tested in M11-M14.
- The policies are heuristics, not optimal; greedy is provably not optimal in general.
- The playback shows one scripted day; single days can mislead (the combined day shows the
  control room slightly *worse* than first come, first served, while 100 days say otherwise on
  the measures tested).
- The rating-sweep curve is seven comparisons: its break-even is an estimate, not a tested claim.

---

## 19. Questions you may be asked

**Why simulate instead of using real data?** Real network and demand data are not public, and a
simulation lets you replay the *same* day under every policy, which real life never allows.

**What makes this multi-agent and not one program?** Districts and reservoirs decide from their
own data. In the decentralized policy no agent sees the whole city; the outcome comes from
messages (announce, bid, award). H1 shows that works as well as a central planner.

**Why pre-register?** So the hypotheses cannot be bent to fit the data. The plan commit comes
before the code commit in git; four hypotheses failed and are reported as such.

**Why pair by seed?** Each seed fixes the day's random events, so a difference between policies
on the same seed is due to the policy, not luck. It needs far fewer runs for the same precision.

**Why bootstrap and not a t-test?** Hours of shortage are mostly zeros with a few large values;
the bootstrap assumes no particular shape.

**Why ±1 point for "the same"?** An interval containing 0 only means "could not detect a
difference". Equivalence needs a margin chosen in advance; ±1 percentage point is small for water
service.

**Is the negotiation worth its cost?** It costs about 168-223 messages an hour and a few failed
contracts, delivers the same water, and removes the single point of failure (the coordinator).

**Why did S3 fail, and how do you know?** The exploratory check: lifeline's shortage hours often
met the *reading's* half (28% vs 8%). The fix built from that explanation then worked (M1-M3),
which supports it.

**What would you do next?** A margin that learns the meter error from data, testing the W3
explanation, and other true error levels (section 22).

**Did you use AI tools?** Answer this in your own words and consistently with the README's scope
section.

---

## 20. Glossary

| Term | Meaning |
|---|---|
| Agent | A program that perceives part of the world and acts on it. |
| A* | Shortest-path search guided by a heuristic that never overestimates. |
| Ablation | Removing or adding one capability at a time to see what each contributes. |
| Bootstrap interval | Range from resampling the data many times; 95% of resample means fall inside. |
| Contract Net Protocol | Announce, bid, award: a classic way for agents to divide work. |
| Critical district | One that needs all its demand (the hospital). |
| Equivalence test | Showing a difference is within a small margin, not just "not detected". |
| Hours of shortage | Below-min hours: district-hours under half of true demand. |
| Jain's index | Fairness from 1/n (one gets everything) to 1 (equal shares). |
| Paired comparison | Comparing two conditions on the same seeds, difference by difference. |
| Pre-registration | Writing the hypotheses and tests down before running them. |
| Rated error | The meter error the agents believe. |
| Seed | The number that fixes a run's randomness. |
| Sensor error | The true bound on meter error. |
| Worst-case design | Building to cope with the worst the inputs can do (the safety margin). |

---

## 21. Milestone timeline

| # | Date | What |
|---|---|---|
| Audit | 12-14 | Read everything; found bugs B1-B5 (greedy not optimal, A* through districts, ...). |
| M1 | 12-14 | Fixed routing and the critical metric; added fairness metrics and regression tests. |
| M2 | 12-14 | Split the static city from the changing state; fixed the flow-leak bug. |
| M3 | 12-14 | Hour-by-hour simulation: storage, inflow, demand pattern, failure timelines. |
| M4 | 12-14 | Swappable policies: static, greedy, coordinated. |
| M5 | 12-16 | Decentralized policy (Contract Net). |
| M6 | 12-16 | Reservoir rationing with a demand forecast. |
| M7 | 12-16 | District minimums: the lifeline policy. |
| M8 | 12-16 | Pre-registered main experiment (H1-H4). |
| M9 | 12-16 | The offline viewer (works-drawing design); Streamlit app removed. |
| M10 | 12-16 | Faulty meters; sensor experiment (S1-S4, S3 failed). |
| M11 | 12-17 | safe_lifeline; margin experiment (M1-M3). |
| M12 | 12-18 | Viewer for non-specialists: plain words, tour, side-by-side, cards. |
| M13 | 12-18 | `rated_error`; mis-rated experiment (R1-R3, R2 failed). A proposed game was dropped. |
| M14 | 12-18 | Rating sweep (W1-W3, W1 and W3 failed); sweep chart. |

Each milestone followed the same loop: objective, a design session of numbered decisions, a full
design summary, approval, test-first build, explanation, commit, push on approval.

---

## 22. Open follow-ups and known loose ends

**Research follow-ups (logged, not started):**

- A margin that estimates meter error from data instead of trusting a rating.
- Test the W3 explanation: log which districts miss their minimum, by turn order.
- Sweeps at other true meter errors; meters better than rated beyond 0.30.
- A safety margin for the decentralized policy.
- Meter bias, drift and dropouts.
- A rationing-horizon sweep; lifeline minimums by percentage instead of equal units.

# Main experiment: pre-registered plan

This plan was committed before the experiment code existed and before any results were
seen. The git history shows the order. Results go in `results/main_experiment.md`, and
every hypothesis below is reported, including any that fail.

## Research question

How can cooperative multi-agent decision-making improve water distribution and crisis
response under resource constraints and infrastructure failures?

## Conditions

- Policies: `static`, `greedy`, `coordinated`, `decentralized`, `lifeline`
- Scenarios: `normal`, `pipe_failure`, `drought`, `demand_spike`, `combined`
- Rationing: off, and `ration_horizon=12`
- Seeds: 0-99
- Each run: `run_simulation(scenario, hours=24, seed, demand_noise=0.1, failure_rate=0.02,
  repair_hours=8, policy, ration_horizon)`

5 x 5 x 2 x 100 = 5,000 runs. At a given seed every policy faces the same demand noise and
the same pipe failures, so comparisons are paired by seed.

## Metrics (one value per run)

| Metric | Definition |
|---|---|
| served % | 100 x total delivered / total demand over the 24 hours |
| hospital % | 100 x critical-district delivered / critical-district demand over the 24 hours |
| worst hour % | lowest hourly served % |
| worst district % | lowest % any single district gets in any hour |
| below-min hours | district-hours where a non-critical district got less than half its demand |
| longest shortfall | longest run of consecutive hours with served below 95% |
| mean Jain | mean of the hourly Jain fairness index over district satisfaction ratios |
| messages / hour | `decentralized` only: (announcements + bids + awards) / 24 |
| failed contracts / hour | `decentralized` only: failed contracts / 24 |

## Statistics

For each comparison, the paired difference is computed seed by seed (A minus B on the same
seed, scenario and rationing setting). The report gives the mean difference and a 95%
percentile bootstrap interval: 10,000 resamples of the 100 differences, with bootstrap seed
12345.

## Primary hypotheses

All are tested with rationing off unless stated. Differences are in percentage points,
except below-min hours.

| | Comparison | Prediction | Supported if the 95% interval of the paired difference... |
|---|---|---|---|
| H1 | `decentralized` - `coordinated`, all 5 scenarios | No meaningful difference | lies within -1 to +1 for served %, hospital % and worst hour % in every scenario |
| H2 | `lifeline` - `coordinated`, drought and combined | Fewer below-min hours | for below-min hours is entirely below 0 in both scenarios |
| H3 | `coordinated` rationing 12 - `coordinated` off, drought and combined | Better worst hour, less served | for worst hour % is entirely above 0, and for served % is entirely below 0, in both scenarios |
| H4 | `coordinated` - `static`, pipe_failure and combined | Better hospital coverage | for hospital % is entirely above 0 in both scenarios |

A hypothesis that does not meet its rule is reported as not supported, with its numbers.

## Exploratory

Every other metric, scenario, policy pair and rationing combination, including the
rationing x lifeline combination and the cost of decentralization, is exploratory. About 1
in 20 exploratory intervals will exclude 0 by chance alone, so exploratory findings need a
new pre-registered test before they are claimed.

---

# Sensor experiment: pre-registered plan (Milestone 10)

Added and committed before any sensor code existed. Results go in
`results/sensor_experiment.md`; every hypothesis below is reported, including any that fail.

## Question

Do the main experiment's findings hold when agents see demand only through faulty meters?

## Sensor model

Each hour, each district's meter reads its true demand x (1 + u), u uniform in
[-`sensor_error`, +`sensor_error`], independent per district and hour, rounded to whole
units. Readings come from a separate random generator seeded from the run's seed, so true
demand and pipe failures are identical at every sensor setting and comparisons stay paired
by seed. Every policy, `static` included, sees only the readings. A district's minimum is
half of its reading. Rationing (not used here) would still forecast from the noise-free model.

## Conditions

- Policies: `static`, `coordinated`, `decentralized`, `lifeline`
- Scenarios: `normal`, `pipe_failure`, `drought`, `demand_spike`, `combined`
- Sensor error: 0 and 0.2
- Seeds: 0-99
- Each run: as in the main experiment, with rationing off and `sensor_error` added

4 x 5 x 2 x 100 = 4,000 runs.

## Metrics

As in the main experiment, with one change: a district's served amount is
min(delivered, true demand), so water sent beyond true demand never counts as served. That
excess is recorded as `oversupplied` (wasted water). With sensor error 0 nothing can exceed
true demand, so all metrics equal the main experiment's definitions.

## Statistics

As in the main experiment: paired differences by seed, mean and 95% percentile bootstrap
interval, 10,000 resamples, bootstrap seed 12345.

## Primary hypotheses

| | Comparison | Prediction | Supported if the 95% interval of the paired difference... |
|---|---|---|---|
| S1 | `coordinated` at 0.2 - `coordinated` at 0, all 5 scenarios | Faulty meters cost water served | for served % is entirely below 0 in every scenario |
| S2 | `decentralized` - `coordinated`, both at 0.2, all 5 scenarios | Still no meaningful difference | lies within -1 to +1 for served %, hospital % and worst hour % in every scenario |
| S3 | `lifeline` - `coordinated`, both at 0.2, drought and combined | Still fewer below-min hours | for below-min hours is entirely below 0 in both scenarios |
| S4 | `coordinated` - `static`, both at 0.2, pipe_failure and combined | Still better hospital coverage | for hospital % is entirely above 0 in both scenarios |

## Exploratory (named in advance, not claims)

- Wasted water (`oversupplied` units per day) for each policy at 0.2.
- Which policy loses most from faulty meters: each policy's served % at 0.2 minus at 0.

Everything else is exploratory too, under the same caution as the main experiment.

---

# Margin experiment: pre-registered plan (Milestone 11)

Added and committed before the `safe_lifeline` policy existed. Results go in
`results/margin_experiment.md`; every hypothesis below is reported, including any that fail.

## Question

The sensor experiment found S3 reversed: with faulty meters, `lifeline` had more below-min
hours than `coordinated`. Does a safety margin worked out from the meters' rated accuracy
restore lifeline's advantage, and at what cost in water served?

## Policy

`safe_lifeline` is `lifeline` with one change: each non-critical district's tier-1 target is
ceil(0.5 x reading / (1 - rated error)) instead of ceil(0.5 x reading). The rated error is the
meters' true bound (`sensor_error`). With a reading as low as (1 - error) x true demand, the
target still reaches half the true demand. With error 0 it equals `lifeline`.

## Conditions

- Policies: `coordinated`, `lifeline`, `safe_lifeline`
- Scenarios: `normal`, `pipe_failure`, `drought`, `demand_spike`, `combined`
- Sensor error: 0.2
- Seeds: 0-99
- Each run: as in the sensor experiment (rationing off)

3 x 5 x 100 = 1,500 runs. Metrics and statistics as in the sensor experiment.

## Primary hypotheses

| | Comparison | Prediction | Supported if the 95% interval of the paired difference... |
|---|---|---|---|
| M1 | `safe_lifeline` - `coordinated`, drought and combined | Fewer below-min hours | for below-min hours is entirely below 0 in both scenarios |
| M2 | `safe_lifeline` - `lifeline`, drought and combined | Fewer below-min hours | for below-min hours is entirely below 0 in both scenarios |
| M3 | `safe_lifeline` - `lifeline`, all 5 scenarios | The margin is nearly free | for served % lies within -1 to +1 in every scenario |

## Exploratory (named in advance, not claims)

- Worst district % for each policy.
- The below-min hours `safe_lifeline` still has, and whether water or pipe capacity ran out.

Everything else is exploratory, under the same caution as before.

---

# Mis-rated meter experiment: pre-registered plan (Milestone 13)

Added and committed before any code for it existed. Results go in
`results/misrated_experiment.md`; every hypothesis below is reported, including any that fail.

## Question

`safe_lifeline`'s margin is worked out from the meters' rated accuracy. What if the rating is
wrong? The meters really read up to ±20% off, but the agents believe ±10%. Does the margin still
help?

## Model

`run_simulation` gains `rated_error`: the meter error the agents believe. Left out, it equals
`sensor_error` (the true bound), so every earlier run is unchanged. Only `safe_lifeline` reads
it: its target becomes ceil(0.5 x reading / (1 - rated error)).

## Conditions

All with true meter error 0.2, rationing off, seeds 0-99, all five scenarios:

- `coordinated`
- `lifeline`
- `safe_lifeline` believing 0.2 (correctly rated, as in Milestone 11)
- `safe_lifeline` believing 0.1 (mis-rated)

4 x 5 x 100 = 2,000 runs. Metrics and statistics as in the sensor experiment.

## Primary hypotheses

"Mis-rated" is `safe_lifeline` believing 0.1.

| | Comparison | Prediction | Supported if the 95% interval of the paired difference... |
|---|---|---|---|
| R1 | mis-rated - `lifeline`, drought and combined | Half a margin still helps | for below-min hours is entirely below 0 in both scenarios |
| R2 | mis-rated - `coordinated`, drought and combined | The fix survives a wrong rating | for below-min hours is entirely below 0 in both scenarios |
| R3 | mis-rated - correctly rated, drought and combined | A wrong rating costs something | for below-min hours is entirely above 0 in both scenarios |

R2 is the claim that matters and the one we are least sure of: a 10% margin covers readings up
to 10% low, not the ones 10-20% low.

## Exploratory (named in advance, not claims)

- Served % and worst district % for each arm.

Everything else is exploratory, under the same caution as before.

---

# Rating sweep: pre-registered plan (Milestone 14)

Added and committed before any code for it existed. Results go in `results/sweep_experiment.md`;
every hypothesis below is reported, including any that fail.

## Question

With meters truly off by up to ±20%, how wrong can the agents' belief about that error be
before `safe_lifeline` loses to `coordinated`? The margin experiment answered at a correct
rating (0.2: it wins) and the mis-rated experiment at 0.1 (it loses).

## Conditions

All with true meter error 0.2, rationing off, seeds 0-99, all five scenarios:

- `coordinated`
- `safe_lifeline` believing 0, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30 (believing 0 is plain `lifeline`)

8 x 5 x 100 = 4,000 runs. Metrics and statistics as in the sensor experiment.

## Primary hypotheses

| | Comparison | Prediction | Supported if the 95% interval of the paired difference... |
|---|---|---|---|
| W1 | believing 0.15 - `coordinated`, drought and combined | Still beats the coordinator | for below-min hours is entirely below 0 in both scenarios |
| W2 | believing 0.30 - believing 0.20, all 5 scenarios | Too big a margin is nearly free | for served % lies within -1 to +1 in every scenario |
| W3 | believing 0.30 - believing 0.20, drought and combined | Too big a margin adds no shortage | for below-min hours is entirely below 0 in both scenarios |

## Exploratory (defined in advance, not claims)

- The curve: for every rating, believing R - `coordinated` below-min hours (mean and interval),
  drought and combined.
- Break-even: the smallest rating whose interval in that curve is entirely below 0 in both
  scenarios. Seven comparisons, so about one interval in three could clear 0 by chance across
  the curve; the break-even is an estimate, not a tested claim.

---

# Final experiment: CSP allocation vs fixed-share baseline (course deliverable)

Added before the experiment was run. A **descriptive** comparison, as promised in the course
reports: no hypotheses are pre-registered, so it makes no claims beyond the measured
differences and their intervals.

## Conditions

- Policies: `csp` (the report's method) and `fixed_share` (the report's baseline), with
  `coordinated` and `static` as context rows
- Cases: all five scenarios with exact meters, plus the difficult case: `combined` with meter
  error 0.2
- Seeds 0-99, rationing off, other settings as in the main experiment

4 x 6 x 100 = 2,400 runs.

## Measures

Served %, hospital %, worst hour %, mean Jain, runtime (ms per hour), A* nodes expanded per
hour, CSP nodes per hour, constraint violations (target 0). For each case, `csp - fixed_share`
is paired by seed with a 95% percentile bootstrap interval (10,000 resamples, seed 12345).

Separately, A* vs Dijkstra (heuristic 0): every reservoir-district route in every hour of every
seed, with that hour's real pipe failures. Path costs must be equal.

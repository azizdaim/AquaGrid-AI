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

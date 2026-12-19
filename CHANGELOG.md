# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- `csp` policy (now the `demo.py` default): per-hour constraint satisfaction over route plans
  (single A* route or even split), backtracking with critical-first + MRV and forward checking,
  highest feasible level L from 1.0 to 0.0, hospital relaxation when nothing is feasible, then the
  20-unit round-robin for leftovers.
- `fixed_share` baseline: share of supply proportional to base demand, capped by the reading,
  one A* route per district.
- Hourly metrics `astar_nodes`, `csp_nodes`, `csp_backtracks`, `constraint_violations`
  (`metrics.constraint_violations`); `run_simulation(timed=True)` adds `runtime_ms`.
  `demo.py` prints them in its summary.
- `NetworkAgent(use_heuristic=False)` runs Dijkstra; `python3 experiment.py --astar` compares it
  with A*.
- `python3 experiment.py --final` writes `results/final_experiment.md` and `.json`
  (2,400 runs, paired-by-seed bootstrap intervals).
- `requirements.txt` (standard library only; pytest optional).
- The viewer plays back `csp` ("Puzzle solver", now its default) and `fixed_share` ("Shares by size").
- The rating sweep: `python3 experiment.py --sweep` writes `results/sweep_experiment.md` and
  `.json` (4,000 paired runs, plan in `EXPERIMENT.md`), with the curve and its break-even
  (`aquagrid.experiment.break_even`). The viewer shows it as a two-panel chart with a table of
  the numbers, and headline card 3 reports the break-even.
- `run_simulation(..., rated_error=E)`: the meter error the agents believe (default: the true
  `sensor_error`, so earlier runs are unchanged). Experiment conditions may carry a fourth item,
  the rating; rows gain `rated`.
- The mis-rated meter experiment: `python3 experiment.py --misrated` writes
  `results/misrated_experiment.md` and `.json` (2,000 paired runs, plan in `EXPERIMENT.md`).
  The viewer shows it as a fourth evidence block, and headline card 3 reports R2.
- The offline viewer explains itself to non-specialists: a plain-words opening, everyday names
  for every strategy (code name shown beside it), a "Next moment" tour whose sentences are
  generated from each run's data at export (`export_demo.story`), a side-by-side comparison of
  two strategies on the same day, three headline result cards built from the results JSON
  (`export_demo.headlines`, which refuses to export if the verdicts it states change), and
  every finding in plain words with the statistics behind "Show the maths".
- The offline viewer shows the margin experiment (M1-M3) in its Evidence section.
- `safe_lifeline` policy: lifeline whose minimums leave a margin for meter error,
  `DistrictAgent.safe_minimum()` = ceil(half the reading / (1 - rated error)), never above the
  reading. Agents know the rated error from `CityState.meter_error` (set to `sensor_error`).
  Equal to `lifeline` with exact meters.
- The margin experiment: `python3 experiment.py --margin` writes `results/margin_experiment.md`
  and `.json` (1,500 paired runs, plan in `EXPERIMENT.md`).
- The offline viewer shows the sensor experiment (S1-S4) in its Evidence section.
- The sensor experiment: `python3 experiment.py --sensor` writes `results/sensor_experiment.md`
  and `.json` (4,000 paired runs, plan in `EXPERIMENT.md`). Experiment conditions are now
  `(policy, ration, sensor)`; rows gain `sensor` and `wasted`.
- Faulty meters: `run_simulation(..., sensor_error=E)` and `demo.py --sensor-error E`. Each
  district's meter reads its true demand off by up to ±E, from its own random stream, so true
  demand and pipe failures do not change with E. Every policy acts on `CityState.observed`;
  metrics use the true demand. Hourly records gain `observed` and `oversupplied` per district
  and `oversupplied` (water sent on over-reading meters, wasted); `--compare` shows it as `wasted`.
- New offline viewer `AquaGrid_Demo.html`, a blueprint-style report: research question,
  city drawing, 24-hour playback of all 50 scenario/policy/rationing runs with decision logs,
  experiment evidence as intervals, and limits. WCAG 2.2 AA contrast, keyboard controls,
  motion only when playing and not with reduced motion. Fonts embedded from `assets/fonts`.
- `tests/test_dashboard.py`: embedded runs match the engine, no external requests, evidence
  matches the experiment summary, text colours meet 4.5:1 contrast.
- `PRODUCT.md` and `DESIGN.md`: audience and visual system of the viewer.
- `results/main_experiment.json`: the experiment summary (verdicts, intervals, decentralization cost) for the dashboard.
- `EXPERIMENT.md` (pre-registered plan), `aquagrid/experiment.py` and `experiment.py`: the
  main experiment, 5,000 paired runs with bootstrap intervals, written to `results/main_experiment.md`.
- `bootstrap_ci`, `longest_shortfall_hours` and `negotiation_stats` in `aquagrid/metrics.py`.
- `lifeline` policy: critical districts in full, then every district to its minimum
  (`DistrictAgent.minimum()`, half of demand rounded up) in turns, then extras by priority.
- `districts_below_minimum` in hourly records and a `below min` column in `demo.py --compare`.
- `CrisisCoordinatorAgent.allocate(request, up_to=...)` serves towards a lower target.
- Reservoir rationing: `run_simulation(..., ration_horizon=H)` and `demo.py --ration H`. Each
  reservoir sets an hourly allowance with `ReservoirAgent.ration()`, and `CityState.release()`
  enforces it. Hourly records gain `allowance` per reservoir and `rationed_reservoirs`.
- `demo.py --compare` shows water left in the reservoirs at the end of the run.
- `decentralized` policy: districts and reservoirs negotiate with the Contract Net Protocol
  (`DistrictAgent.announce()` / `award()`, `ReservoirAgent.bid()`), with failed contracts logged.
- `aquagrid/policies.py`: swappable allocation policies `static`, `greedy` and `coordinated`
  (an ablation ladder), selected with `policy=` on `run_scenario` and `run_simulation`.
- `demo.py --policy NAME` and `demo.py --compare` (single-seed policy comparison table).
- Hour-by-hour simulation: `run_simulation(key, hours, seed, demand_noise, failure_rate, repair_hours)`
  with a daily demand pattern, reservoir storage and inflow (spill when full), scripted failures
  with repair times, and optional seeded random failures and demand noise.
- `demo.py --hours N --seed S` prints one row per simulated hour.
- `aquagrid/state.py`: `CityState` holds everything that changes during a run (pipe flow,
  failures, reservoir levels, demand, deliveries), with `copy()` for independent runs.
- `aquagrid/metrics.py` with `critical_satisfaction_pct` and `jain_index`.
- `fairness_jain` and `unmet_critical_units` in scenario metrics.
- `unused_supply` in scenario metrics.
- Regression tests for routing, the critical metric, and the known greedy-allocation limitation.

### Changed
- Water on the viewer's maps flows all the time, not only while the day plays (still off for
  reduced motion).
- The main experiment and the viewer's playback name their five policies (`MAIN_POLICIES`)
  instead of every registered policy, so adding a policy cannot change a pre-registered report.
- A district's `delivered` counts at most its true demand; anything beyond is `oversupplied`.
  `districts_below_minimum` is judged against true demand. Both are unchanged without meter error.
- Policies read `CityState.available(r)` (level capped by any allowance) instead of the raw level.
- `summarize()` takes `transfers` and `decision_log` instead of the coordinator.
- Scenarios list `failures` as `(a, b, fails_at, repaired_at)` instead of `broken_pipes`.
- `run_scenario` shares `allocate_hour()` and `summarize()` with the hourly simulation; its output is unchanged.
- `Pipe` is now a frozen dataclass; `WaterNetwork` is read-only static layout.
- Agents take a `CityState` instead of storing water amounts themselves.
- Network input errors raise `ValueError` (previously `assert`, which `python -O` removes).

### Fixed
- Two runs on the same network no longer share pipe flow (the second run used to deliver 650/1100).
- Duplicate pipes between the same two nodes are rejected.
- A* no longer routes water through districts or reservoirs; only junctions are pass-through nodes.
- `hospital_satisfaction_pct` now covers all critical districts (weighted by demand) and returns
  `None` when there are none, instead of reading only the first one or crashing.

### Removed
- The single-step snapshot (`run_scenario`) and `Node.supply`: the hourly simulation is the only
  engine, and `CityState.initial` starts reservoirs full from `storage`.
- The Streamlit app (`app.py`) and `requirements.txt`: the project now uses only the standard library.
- Committed `outputs/*.json` (generated; the HTML demo embeds the same data). `export_demo.py`
  no longer writes them; `demo.py --json PATH` still exports a scenario on demand.
- `MILESTONE_NOTES.md` and `AquaGrid_Milestone_1_Brief.pdf` (stale Milestone 1 notes, superseded
  by `DEVELOPMENT_LOG.md`; both remain in git history).

## [0.1.0] - Milestone 1 prototype
- Initial single-step multi-agent simulation, Streamlit dashboard and offline HTML demo.

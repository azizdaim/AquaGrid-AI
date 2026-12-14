# Changelog

Format based on [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Added
- `aquagrid/metrics.py` with `critical_satisfaction_pct` and `jain_index`.
- `fairness_jain` and `unmet_critical_units` in scenario metrics.
- `unused_supply` in scenario metrics.
- Regression tests for routing, the critical metric, and the known greedy-allocation limitation.

### Fixed
- A* no longer routes water through districts or reservoirs; only junctions are pass-through nodes.
- `hospital_satisfaction_pct` now covers all critical districts (weighted by demand) and returns
  `None` when there are none, instead of reading only the first one or crashing.

## [0.1.0] - Milestone 1 prototype
- Initial single-step multi-agent simulation, Streamlit dashboard and offline HTML demo.

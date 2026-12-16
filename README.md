<div align="center">

# 🌊 AquaGrid AI
### Intelligent Water Distribution & Crisis Management

**A multi-agent simulation exploring how intelligent decision-making can improve resource allocation when urban infrastructure is under pressure.**

![AquaGrid network simulation](preview.png)

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-Dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://streamlit.io/)
![Status](https://img.shields.io/badge/Status-Active%20Development-16A6A1)
![Version](https://img.shields.io/badge/Version-0.1.0-23395B)

**[Explore the simulation](#-getting-started) · [Architecture](#-system-architecture) · [Results](#-simulation-results) · [Roadmap](#-roadmap)**

</div>

---

## 💡 Overview

Water distribution becomes challenging when supply is limited, demand changes unexpectedly, or critical pipelines fail. **AquaGrid AI** investigates these challenges using a simulated city and multiple cooperating software agents.

The system models **2 reservoirs, 6 districts, 3 junctions, and 16 pipelines**. Agents represent district needs, available reservoir supply, network routing, and crisis coordination. They work together to allocate water while respecting resource and pipeline constraints.

> **Research question:** How can cooperative intelligent agents adapt water allocation when infrastructure fails or resources become scarce?

### Key capabilities

- 🧠 **Agent-based decisions** — four specialized roles coordinate allocation.
- 🗺️ **A* route search** — identifies feasible paths through a weighted pipeline network.
- 🚨 **Crisis scenarios** — evaluates failures, shortages, and demand spikes.
- 📊 **Interactive visualization** — inspect simulated water flows and district coverage.
- 🧪 **Reproducible experiments** — deterministic scenarios and automated tests.

## 🏗️ System architecture

```mermaid
flowchart TD
    D["District Agents<br/>Demand & priorities"] --> C["Crisis Coordinator<br/>Allocation policy"]
    R["Reservoir Agents<br/>Available supply"] --> C
    C --> N["Network Agent<br/>A* route search"]
    N --> W["Water Network<br/>Capacities & failures"]
    W --> O["Simulation Results<br/>Coverage, routes & decisions"]
```

| Component | Responsibility |
|---|---|
| **District Agent** | Creates water requests based on local demand and priority. |
| **Reservoir Agent** | Reports available supply and releases allocated water. |
| **Network Agent** | Searches for feasible routes using A* and checks pipeline availability. |
| **Crisis Coordinator** | Prioritizes critical demand and coordinates round-robin allocation for other districts. |

### Allocation policies

The allocation algorithm is swappable (`aquagrid/policies.py`). The three policies form an
*ablation ladder*: each adds exactly one capability, so differences between neighbours can be
attributed to that capability.

| Policy | Rerouting | Priority | Fairness |
|---|---|---|---|
| `static` | ✗ fixed cheapest route per district | ✗ fixed city order | ✗ |
| `greedy` | ✓ A* each dispatch | ✓ fill highest priority fully first | ✗ |
| `coordinated` (default) | ✓ A* each dispatch | ✓ critical first | ✓ 20-unit round-robin |

`lifeline` is a different fairness rule beside `coordinated`, not another rung. Critical
districts are served in full, then every other district gets 20-unit turns up to its minimum
(half its demand, rounded up, `MINIMUM_SHARE`), then what is left goes by priority. Everyone's
essentials come before anyone's extras. Turns are equal in units, not in percentage, so a
district with large demand reaches a lower share when minimums cannot all be met. Outside a
crisis it can be *less* equal than `coordinated`, because extras go by priority instead of turns.
`--compare` reports `below min`: district-hours where a non-critical district got under half.

```bash
python3 demo.py --scenario drought --hours 24 --policy greedy
python3 demo.py --compare     # every scenario × policy, 24 h, one seed
```

`--compare` is a single-seed illustration, not an experiment; repeated-seed evaluation is planned.

### Centralized vs. decentralized

`decentralized` is not a fourth rung: it has the same capabilities as `coordinated`
(rerouting, critical first, 20-unit turns). What changes is who decides and what they know.

| Policy | Who decides | What each decider knows |
|---|---|---|
| `coordinated` | One coordinator | Everything |
| `decentralized` | Each district and reservoir | Its own data and its messages |

`decentralized` uses the Contract Net Protocol in rounds. Districts announce their need (critical
districts announce all of it, the rest at most 20 units). Each reservoir bids from its own level,
promising no more than it holds. Districts award the cheapest bids, and awards run in city order.
A reservoir bids as if it were alone in the pipes, so two awards can count on the same free
capacity. The second contract then fails, is logged as `contract failed: pipe full`, and the
district re-announces next round. Rounds end when one delivers nothing.

### Rationing

Without rationing every policy is myopic in time: it releases all it can each hour, so in a
drought the reservoirs run dry by about hour 20. With `ration_horizon=H` (`--ration H`), each
reservoir caps this hour's release before the policy runs:

```text
allowance = min(level, ⌈(level + (H−1) × inflow) × F_now / ΣF_next_H⌉)
```

Read it as "release this hour's share of the forecast, applied to my own supply". F is the
expected city demand (daily pattern × scenario level, without noise). Each reservoir uses only
its own level and inflow plus that public forecast, so rationing works the same under every
policy. When supply is ample the allowance is above what the reservoir would release anyway.

A first prototype without the forecast (allowance = inflow + level / H) rationed on normal days
too, because a reservoir that knows nothing about demand cannot tell a drought from a quiet hour.

```bash
python3 demo.py --scenario drought --hours 24 --ration 12
python3 demo.py --compare --ration 12
```

Rationing trades total water delivered for a better worst hour. Water still in storage when
the run ends is shown as "left at end" but is not valued, so short runs undersell rationing.

## 🚀 Getting started

### Requirements

- Python **3.10+** recommended for the optional dashboard
- A modern browser for the offline viewer

Clone the repository:

```bash
git clone https://github.com/azizdaim/AquaGrid-AI.git
cd AquaGrid-AI
```

### Option A: Interactive dashboard

Install dependencies and launch the live Python-backed Streamlit app:

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run app.py
```

### Option B: Command-line simulation

The core simulation uses the Python standard library:

```bash
python3 demo.py --scenario normal
python3 demo.py --scenario pipe_failure
python3 demo.py --scenario drought
python3 demo.py --scenario combined
python3 demo.py --all
```

Run the **hour-by-hour simulation** (1–72 hours) with a seed for reproducible randomness:

```bash
python3 demo.py --scenario pipe_failure --hours 24
python3 demo.py --scenario drought --hours 48 --seed 7
```

Each hour: scripted/random pipe failures and repairs apply, demand follows a daily pattern
(night low, morning and evening peaks; the hospital stays flat), the agents allocate water,
and reservoirs refill by their hourly inflow (excess spills). Reservoir storage, inflow and
the demand pattern are synthetic numbers chosen to be internally consistent: in normal
operation, inflow equals average demand.

### Option C: Offline scenario explorer

Open **`AquaGrid_Demo.html`** in a browser (no install or internet connection needed). It replays **precomputed** engine output step by step:

- animated playback of every coordinator dispatch on the network map (play / pause / scrub / speed)
- click a district to inspect the A* routes used to supply it; hover pipes and nodes for loads and capacities
- auto-generated findings, a live decision log, and a cross-scenario comparison chart
- keyboard shortcuts: `1`–`5` scenario, `Space` play/pause, `←`/`→` step, `R` replay
- deep links, e.g. `AquaGrid_Demo.html#pipe_failure`

It is not a live Python execution environment. The page layout lives in `demo_template.html`; to regenerate the scenario data, re-run the tests and rebuild the HTML:

```bash
python3 export_demo.py
```

## 🧪 Simulation results

### Main experiment (pre-registered)

The plan in [EXPERIMENT.md](EXPERIMENT.md) was committed before the experiment code existed.
5 policies x 5 scenarios x rationing on/off x 100 seeds = 5,000 runs of 24 hours, with ±10%
demand noise and random pipe failures (2% per pipe per hour, 8-hour repairs). Each comparison
is paired by seed and given as the mean difference with a 95% bootstrap interval.

| | Hypothesis | Result |
|---|---|---|
| H1 | `decentralized` matches `coordinated` within 1 point (served, hospital, worst hour) | **Supported** in all 5 scenarios; largest gap 0.22 points. The cost is about 160-220 messages and up to 3 failed contracts per hour. |
| H2 | `lifeline` has fewer below-min hours than `coordinated` | **Supported**: drought -0.96 [-1.33, -0.65], combined -3.25 [-3.79, -2.73] district-hours per day |
| H3 | Rationing (H=12) improves the worst hour and costs served | **Supported**: worst hour drought +1.9, combined +6.6 points; served -2.1 and -3.0 points |
| H4 | `coordinated` gives the hospital more than `static` | **Supported**: pipe_failure +26.2, combined +31.1 points |

Exploratory findings (not claims): rationing makes combined's longest shortfall 3.8 hours
longer, because the shortage is spread out. Several single-seed illustrations from earlier
milestones were much larger than the 100-seed effects; see the
[full report](results/main_experiment.md). Rerun with `python3 experiment.py` (about 2 minutes).

### Single-step snapshot

Five deterministic scenarios illustrate how resource constraints and disruptions affect service levels.

| Scenario | Total demand satisfied | Hospital demand satisfied |
|---|---:|---:|
| Normal operation | **100%** | 100% |
| Hospital pipeline failure | **93.6%** | 61.1% |
| Supply reduced to 65% | **78.0%** | 100% |
| Demand increased by 40% | **85.7%** | 100% |
| Combined crisis | **55.7%** | 43.7% |

**Example:** When the hospital's primary pipeline fails, the routing agent finds an alternate path, but its limited throughput prevents full hospital coverage. The system models the constraint instead of assuming rerouting can restore unlimited supply.

These are results from a **synthetic, single-step simulation**. They do not establish superiority over other allocation algorithms; comparative baselines are planned.

## 🛠️ Technology

| Area | Tools / methods |
|---|---|
| Simulation engine | Python |
| Pathfinding | A* search |
| Allocation | Priority-based and round-robin heuristics |
| Interactive dashboard | Streamlit, Plotly |
| Offline visualization | HTML |
| Testing | Python `unittest` |

## 📁 Repository structure

```text
AquaGrid-AI/
├── aquagrid/
│   ├── agents.py          # Agent roles, routing, coordination
│   ├── metrics.py         # Fairness and critical-demand metrics
│   ├── policies.py        # Allocation policies: static, greedy, coordinated, decentralized
│   ├── model.py           # Static city: nodes, pipes, network (never changes in a run)
│   ├── scenarios.py       # Crisis configurations
│   ├── simulator.py       # Simulation execution
│   └── state.py           # CityState: flows, failures, reservoir levels, deliveries
├── tests/                 # Automated tests
├── app.py                 # Streamlit dashboard
├── demo.py                # Command-line interface
├── export_demo.py         # Offline scenario exporter (runs engine + tests)
├── experiment.py          # Main experiment: writes results/main_experiment.md
├── EXPERIMENT.md          # Pre-registered experiment plan
├── results/               # Experiment report (the per-run CSV is not committed)
├── demo_template.html     # Layout for the offline viewer
├── AquaGrid_Demo.html     # Offline interactive viewer
├── preview.png            # Network visualization
├── requirements.txt
├── CHANGELOG.md           # Notable changes per version
├── DEVELOPMENT_LOG.md     # Milestone-by-milestone progress
└── README.md
```

## ✅ Testing

Run the automated test suite:

```bash
python3 -m unittest discover -s tests -v
```

The suite covers routing, allocation, conservation of water, state separation and metrics. One test is marked as an *expected failure*: it records a known limitation of the greedy allocator (see `CHANGELOG.md`).

## 🧭 Roadmap

- [x] Model a synthetic water distribution network
- [x] Implement agent roles and A* routing
- [x] Support multiple crisis scenarios
- [x] Build an interactive dashboard and offline explorer
- [x] Add initial automated tests
- [x] Add dynamic, multi-timestep simulation
- [x] Swappable static, greedy and coordinated allocation policies
- [x] Decentralized allocation by Contract Net negotiation
- [x] Reservoir rationing over a demand forecast
- [x] District minimums: the `lifeline` policy
- [x] Pre-registered repeated-seed experiment (100 seeds, paired, bootstrap intervals)
- [ ] Dashboard redesign on the hourly simulation
- [ ] Model uncertain sensor observations
- [ ] Expand evaluation, testing, and deployment

## 🔬 Scope and limitations

AquaGrid AI is an **experimental software simulation**, not a real-world utility control system. Water quantities are abstract units per allocation cycle. The simulation steps hourly with reservoir depletion and refill, but does not model hydraulic pressure, travel time through pipes, or sensor uncertainty. Its allocation policy is not claimed to be globally optimal.

This project is being developed as part of computer science study, with a focus on AI reasoning, simulation, and software engineering. The initial prototype was developed with AI assistance; subsequent contributions and evaluations should be documented transparently.

---

<div align="center">

**AquaGrid AI** · Exploring resilient infrastructure through intelligent agents

*Built with Python · Developed and maintained by project contributors*

</div>

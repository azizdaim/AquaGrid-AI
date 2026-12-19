<div align="center">

# 🌊 AquaGrid AI
### Intelligent Water Distribution & Crisis Management

**A multi-agent simulation exploring how intelligent decision-making can improve resource allocation when urban infrastructure is under pressure.**

![AquaGrid offline viewer: the city drawn as a blueprint beside the report, hour 06:00 of the pipe-failure day](preview.png)

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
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
| `coordinated` | ✓ A* each dispatch | ✓ critical first | ✓ 20-unit round-robin |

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

### CSP allocation and the fixed-share baseline

`csp` (the `demo.py` default) treats each hour as a constraint satisfaction problem. Each
district is a variable; its value is a route plan: one reservoir's A* route, or an even split
across all reservoirs. Constraints: a reservoir releases no more than it holds, a pipe carries no
more than its remaining capacity (pipes shared by several routes are counted together), failed
pipes carry nothing, and no district gets more than its reading. Critical districts must get
their full reading; every other district gets ceil(L × reading). Search is backtracking with
critical districts first, then MRV, with forward checking. L is tried from 1.0 down to 0.0 in
steps of 0.1 and the highest feasible level wins. If no level works, the hospital rule lowers the
critical target to the most that can be delivered. Water left over goes out by the 20-unit
round-robin. Each hour logs `CSP: level 0.7, 143 nodes, 12 backtracks`.

`fixed_share` is the baseline under the same constraints: each district's share is
base demand / total base demand × total available supply, capped by its reading, sent along an
A* route (the cheapest that can carry the whole share, else the one that carries most). No
priority, no search, no round-robin.

Every hourly record also carries `astar_nodes`, `csp_nodes`, `csp_backtracks` and
`constraint_violations` (`aquagrid/metrics.py`; zero is the target), and
`run_simulation(..., timed=True)` adds allocation runtime in ms.

```bash
python3 demo.py --scenario combined --policy csp --sensor-error 0.2
python3 experiment.py --final   # csp vs fixed_share (+ coordinated, static), 100 seeds × 6 cases
python3 experiment.py --astar   # A* vs Dijkstra: nodes expanded and path cost
```

`--final` writes `results/final_experiment.md` and `.json`. It is descriptive: no hypotheses were
pre-registered for it.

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

- Python **3.10+**, standard library only: nothing to install
- A modern browser for the offline viewer

Clone the repository:

```bash
git clone https://github.com/azizdaim/AquaGrid-AI.git
cd AquaGrid-AI
```

### Command-line simulation

Run 24 simulated hours (1-72 with `--hours`), with a seed for reproducible randomness:

```bash
python3 demo.py --scenario pipe_failure
python3 demo.py --scenario drought --hours 48 --seed 7
python3 demo.py --all
python3 demo.py --compare --sensor-error 0.2   # meters off by up to ±20%
```

Each hour: scripted/random pipe failures and repairs apply, demand follows a daily pattern
(night low, morning and evening peaks; the hospital stays flat), the agents allocate water,
and reservoirs refill by their hourly inflow (excess spills). Reservoir storage, inflow and
the demand pattern are synthetic numbers chosen to be internally consistent: in normal
operation, inflow equals average demand.

### Offline viewer

Open **`AquaGrid_Demo.html`** in a browser: one file, no install, no internet connection
(fonts and data are embedded). It reads as a short report next to a blueprint of the city,
written so someone who does not know the code can follow it:

- **In plain words**: a short opening, then the research question and every hypothesis's verdict.
- **The city**: reservoirs, junctions, districts and pipes, with a legend for every mark.
- **Watch a crisis**: pick a crisis, strategy and rationing setting, then play the day or press
  **Next moment** to jump between the hours where something changed, each with one or two
  sentences generated from the run's data. A 24-hour strip, a district table and the agents'
  own log follow each hour. All 50 combinations are precomputed engine runs (seed 0, no noise).
- **Compare two strategies**: two maps on the same day, one hour slider, and a running count
  of hours of shortage.
- **Evidence**: three headline findings in plain words, then all five experiments' hypotheses,
  each with a plain sentence, effect bars and the 95% intervals behind "Show the maths", and a
  chart of the rating sweep.
- **Limits** of the model.

Strategies have everyday names on the page (e.g. *Central control room* for `coordinated`),
with the code name beside them.

Regenerate it (runs the tests first) with:

```bash
python3 export_demo.py
```

To publish it with GitHub Pages: repository Settings → Pages → deploy from the `main`
branch, root folder; the page is then at `.../AquaGrid-AI/AquaGrid_Demo.html`.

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

### Sensor experiment: faulty meters (pre-registered)

Every district's meter reads its demand off by up to ±20%; agents act on the reading and
results are scored against the true demand (water sent beyond it is wasted). 4 policies x 5
scenarios x meter error {0, 0.2} x 100 seeds = 4,000 paired runs, rationing off.

| | Hypothesis | Result |
|---|---|---|
| S1 | Faulty meters cost `coordinated` water served | **Supported** in all 5 scenarios: -1.3 to -3.8 points |
| S2 | `decentralized` still matches `coordinated` within 1 point | **Supported**; largest gap 0.15 points |
| S3 | `lifeline` still has fewer below-min hours than `coordinated` | **Not supported, reversed**: drought +1.85 [+1.38, +2.35], combined +4.71 [+4.09, +5.34] |
| S4 | `coordinated` still gives the hospital more than `static` | **Supported**: pipe_failure +25.9, combined +30.6 points |

Exploratory check (not a claim): lifeline stops at half of what the meter *reads*, so an
under-reading meter leaves a district just below its true half. In combined, 28% of
lifeline's below-min hours were hours where it met the reading's half; for coordinated, 8%.
See the [sensor report](results/sensor_experiment.md); rerun with `python3 experiment.py --sensor`.

### Margin experiment: fixing S3 (pre-registered)

`safe_lifeline` aims each minimum at half the reading / (1 - rated meter error), so a reading
as low as the rated error allows still covers half the true demand. coordinated, lifeline and
safe_lifeline x 5 scenarios x 100 seeds at meter error 0.2 = 1,500 paired runs.

| | Hypothesis | Result |
|---|---|---|
| M1 | `safe_lifeline` has fewer below-min hours than `coordinated` | **Supported**: drought -0.33 [-0.47, -0.21], combined -1.39 [-1.69, -1.11] |
| M2 | `safe_lifeline` has fewer below-min hours than `lifeline` | **Supported**: drought -2.18, combined -6.10 |
| M3 | The margin is nearly free: served within ±1 of `lifeline` | **Supported** in all 5 scenarios (+0.04 to +0.10) |

Exploratory (not claims): of the below-min hours `safe_lifeline` still has, none met its
safe target; nearly all are districts that a broken or full pipe cut off while water was left
(in combined, 686 of 2,835 had no water left at all). See the
[margin report](results/margin_experiment.md); rerun with `python3 experiment.py --margin`.

### Mis-rated meter experiment: does the fix survive a wrong rating? (pre-registered)

The meters really read up to ±20% off, but `safe_lifeline` believes ±10%
(`run_simulation(..., rated_error=0.1)`). coordinated, lifeline, safe_lifeline rated correctly
and safe_lifeline mis-rated x 5 scenarios x 100 seeds = 2,000 paired runs.

| | Hypothesis | Result |
|---|---|---|
| R1 | Mis-rated has fewer below-min hours than `lifeline` | **Supported**: drought -1.25 [-1.63, -0.90], combined -2.88 [-3.30, -2.46] |
| R2 | Mis-rated has fewer below-min hours than `coordinated` | **Not supported, reversed**: drought +0.60 [+0.36, +0.85], combined +1.83 [+1.41, +2.26] |
| R3 | Mis-rated has more below-min hours than correctly rated | **Supported**: drought +0.93, combined +3.22 |

Half a margin still beats none, but not the coordinator: the M11 fix depends on knowing how bad
the meters are. See the [mis-rated report](results/misrated_experiment.md); rerun with
`python3 experiment.py --misrated`.

### Rating sweep: how accurate must the rating be? (pre-registered)

Meters truly off by up to ±20%; `safe_lifeline` believing 0 to 0.3 in steps of 0.05, against
`coordinated`. 8 arms x 5 scenarios x 100 seeds = 4,000 paired runs.

| | Hypothesis | Result |
|---|---|---|
| W1 | Believing 0.15 still beats `coordinated` on below-min hours | **Not supported**: drought +0.06 [-0.12, +0.23], combined +0.36 [+0.03, +0.68] |
| W2 | Believing 0.30 serves within ±1 of believing 0.20 | **Supported** in all 5 scenarios (+0.03 to +0.06) |
| W3 | Believing 0.30 has fewer below-min hours than believing 0.20 | **Not supported, reversed**: drought +0.20, combined +0.90 |

Exploratory: the break-even rating is the true error, 0.2, and it is also the best; ratings
above it still beat `coordinated` but by less. The curve's points at 0, 0.1 and 0.2 reproduce
S3, R2 and M1. See the [sweep report](results/sweep_experiment.md); rerun with
`python3 experiment.py --sweep`.

## 🛠️ Technology

| Area | Tools / methods |
|---|---|
| Simulation engine | Python |
| Pathfinding | A* search |
| Allocation | Priority-based and round-robin heuristics |
| Offline visualization | HTML, CSS and SVG, no libraries; Archivo Narrow and Source Serif 4 fonts (SIL OFL) |
| Testing | Python `unittest` |

## 📁 Repository structure

```text
AquaGrid-AI/
├── aquagrid/
│   ├── agents.py          # Agent roles, routing, coordination
│   ├── experiment.py      # Main experiment: runs, paired comparisons, verdicts
│   ├── metrics.py         # Fairness, critical-demand and bootstrap metrics
│   ├── policies.py        # Allocation policies: static, greedy, coordinated, decentralized, lifeline, safe_lifeline
│   ├── model.py           # Static city: nodes, pipes, network (never changes in a run)
│   ├── scenarios.py       # Crisis configurations
│   ├── simulator.py       # Simulation execution
│   └── state.py           # CityState: flows, failures, reservoir levels, deliveries
├── tests/                 # Automated tests
├── demo.py                # Command-line interface
├── export_demo.py         # Offline scenario exporter (runs engine + tests)
├── experiment.py          # Main experiment: writes results/main_experiment.md
├── EXPERIMENT.md          # Pre-registered experiment plan
├── results/               # Experiment report (the per-run CSV is not committed)
├── demo_template.html     # Layout for the offline viewer
├── AquaGrid_Demo.html     # Offline viewer (generated by export_demo.py)
├── assets/fonts/          # Embedded fonts and their licences
├── preview.png            # Screenshot of the offline viewer
├── PRODUCT.md             # Who the viewer is for and what it must do
├── DESIGN.md              # The viewer's visual system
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
- [x] Offline viewer redesigned on the hourly simulation, with the experiment evidence
- [x] Faulty meter readings and a pre-registered sensor experiment
- [x] A lifeline with a margin for meter error (fixes the one failed hypothesis)
- [x] Meters worse than rated: the margin's fix does not survive (pre-registered, reported)
- [x] Rating sweep: the margin works only at the true rating or above, and best at the truth
- [x] A viewer non-specialists can follow: plain words, a guided tour, side-by-side strategies
- [ ] Expand evaluation, testing, and deployment

## 🔬 Scope and limitations

AquaGrid AI is an **experimental software simulation**, not a real-world utility control system. Water quantities are abstract units per allocation cycle. The simulation steps hourly with reservoir depletion and refill, but does not model hydraulic pressure or travel time through pipes. Meter error is unbiased random noise only (no drift, lag or dropouts). Its allocation policy is not claimed to be globally optimal.

This project is being developed as part of computer science study, with a focus on AI reasoning, simulation, and software engineering. The initial prototype was developed with AI assistance; subsequent contributions and evaluations should be documented transparently.

---

<div align="center">

**AquaGrid AI** · Exploring resilient infrastructure through intelligent agents

*Built with Python · Developed and maintained by project contributors*

</div>

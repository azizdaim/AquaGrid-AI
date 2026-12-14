"""Run: python demo.py --scenario pipe_failure [--policy greedy] [--hours 24 --seed 0] [--compare]"""
import argparse
import json
from pathlib import Path
from aquagrid import SCENARIOS, run_scenario, run_simulation
from aquagrid.policies import POLICIES


def print_summary(result):
    m = result['metrics']
    print('\n' + '=' * 65)
    print(f"AQUAGRID AI  |  {result['scenario'].upper()}")
    print('=' * 65)
    print(result['description'])
    print(f"Water supplied: {m['delivered']}/{m['total_demand']} units "
          f"({m['satisfaction_pct']}%)")
    print(f"Hospital coverage: {m['hospital_satisfaction_pct']}%  |  "
          f"Failed pipes: {m['failed_pipes']}")
    print(f"{'District':<18} {'Demand':>9} {'Received':>10} {'Coverage':>10}")
    print('-' * 52)
    for d in result['districts']:
        print(f"{d['label']:<18} {d['demand']:>9} {d['delivered']:>10} "
              f"{d['satisfaction_pct']:>9}%")
    print('\nAgent decisions (first 5 transfers):')
    for line in result['decision_log'][1:6]:
        print(' -', line)
    print('\nPrototype: synthetic, single-step simulation; not real-world water control.')


def print_hourly(result):
    print(f"\nAQUAGRID AI  |  {result['scenario'].upper()}  |  "
          f"{result['hours']} h, seed {result['seed']}")
    levels = [r['label'].split()[0] for r in result['history'][0]['reservoirs']]
    print(f"{'hour':>4} {'demand':>7} {'deliv.':>7} {'served':>7} {'hospital':>9} "
          + ''.join(f'{name:>7}' for name in levels) + f" {'spill':>6}  failed pipes")
    for h in result['history']:
        m = h['metrics']
        failed = ', '.join(f"{p['a']}-{p['b']}" for p in h['pipes'] if not p['active']) or '-'
        print(f"{h['hour']:>4} {m['total_demand']:>7} {m['delivered']:>7} "
              f"{m['satisfaction_pct']:>6}% {m['hospital_satisfaction_pct']:>8}% "
              + ''.join(f"{r['initial']:>7}" for r in h['reservoirs'])
              + f" {h['spilled']:>6}  {failed}")
    print('Reservoir columns are levels at the start of each hour.')


def print_comparison():
    print('\nPOLICY COMPARISON  |  24 h, seed 0, no noise: an illustration, not an experiment')
    print(f"{'scenario':<14} {'policy':<12} {'served':>7} {'hospital':>9} {'worst hour':>11} "
          f"{'worst district':>15}")
    for key in SCENARIOS:
        for policy in POLICIES:
            history = run_simulation(key, 24, 0, policy=policy)['history']
            served = (sum(h['metrics']['delivered'] for h in history)
                      / sum(h['metrics']['total_demand'] for h in history))
            critical = [d for h in history for d in h['districts'] if d['critical']]
            hospital = sum(d['delivered'] for d in critical) / sum(d['demand'] for d in critical)
            worst = min(h['metrics']['satisfaction_pct'] for h in history)
            district = min(h['metrics']['min_district_satisfaction_pct'] for h in history)
            print(f"{key:<14} {policy:<12} {100 * served:>6.1f}% {100 * hospital:>8.1f}% "
                  f"{worst:>10.1f}% {district:>14.1f}%")
        print()
    print('served/hospital = whole-day delivered / whole-day demand; worst hour = lowest hourly '
          'served %;\nworst district = lowest % any single district gets in any hour.')


def main():
    parser = argparse.ArgumentParser(description='AquaGrid AI milestone prototype')
    parser.add_argument('--scenario', choices=list(SCENARIOS), default='normal')
    parser.add_argument('--all', action='store_true', help='Run all 5 scenarios')
    parser.add_argument('--json', type=Path, help='Export JSON (single scenario only)')
    parser.add_argument('--hours', type=int, help='Run the hourly simulation (1-72 hours)')
    parser.add_argument('--seed', type=int, default=0, help='Random seed (hourly mode)')
    parser.add_argument('--policy', choices=list(POLICIES), default='coordinated')
    parser.add_argument('--compare', action='store_true',
                        help='Compare all policies on every scenario (24 h, seed 0)')
    args = parser.parse_args()
    if args.compare:
        return print_comparison()
    keys = SCENARIOS if args.all else [args.scenario]
    if args.hours:
        results = {k: run_simulation(k, args.hours, args.seed, policy=args.policy) for k in keys}
    else:
        results = {k: run_scenario(k, args.policy) for k in keys}
    for result in results.values():
        (print_hourly if args.hours else print_summary)(result)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(next(iter(results.values())), indent=2), encoding='utf-8')
        print('Saved:', args.json)


if __name__ == '__main__':
    main()

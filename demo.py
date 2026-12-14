"""Run: python demo.py --scenario pipe_failure [--hours 24 --seed 0] [--json out.json]"""
import argparse
import json
from pathlib import Path
from aquagrid import SCENARIOS, run_scenario, run_simulation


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


def main():
    parser = argparse.ArgumentParser(description='AquaGrid AI milestone prototype')
    parser.add_argument('--scenario', choices=list(SCENARIOS), default='normal')
    parser.add_argument('--all', action='store_true', help='Run all 5 scenarios')
    parser.add_argument('--json', type=Path, help='Export JSON (single scenario only)')
    parser.add_argument('--hours', type=int, help='Run the hourly simulation (1-72 hours)')
    parser.add_argument('--seed', type=int, default=0, help='Random seed (hourly mode)')
    args = parser.parse_args()
    keys = SCENARIOS if args.all else [args.scenario]
    if args.hours:
        results = {k: run_simulation(k, args.hours, args.seed) for k in keys}
    else:
        results = {k: run_scenario(k) for k in keys}
    for result in results.values():
        (print_hourly if args.hours else print_summary)(result)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(next(iter(results.values())), indent=2), encoding='utf-8')
        print('Saved:', args.json)


if __name__ == '__main__':
    main()

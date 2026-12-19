"""Run: python demo.py --scenario pipe_failure [--policy csp] [--hours 24 --seed 0] [--ration 12] [--sensor-error 0.2] [--compare]"""
import argparse
import json
from pathlib import Path
from aquagrid import SCENARIOS, run_simulation
from aquagrid.policies import POLICIES


def print_hourly(result):
    print(f"\nAQUAGRID AI  |  {result['scenario'].upper()}  |  "
          f"{result['hours']} h, seed {result['seed']}, "
          f"rationing {result['settings']['ration_horizon'] or 'off'}, "
          f"meter error ±{result['settings']['sensor_error']:.0%}")
    levels = [r['label'].split()[0] for r in result['history'][0]['reservoirs']]
    print(f"{'hour':>4} {'demand':>7} {'deliv.':>7} {'served':>7} {'hospital':>9} "
          + ''.join(f'{name:>7}' for name in levels) + f" {'spill':>6} {'rationed':>8}  failed pipes")
    for h in result['history']:
        m = h['metrics']
        failed = ', '.join(f"{p['a']}-{p['b']}" for p in h['pipes'] if not p['active']) or '-'
        print(f"{h['hour']:>4} {m['total_demand']:>7} {m['delivered']:>7} "
              f"{m['satisfaction_pct']:>6}% {m['hospital_satisfaction_pct']:>8}% "
              + ''.join(f"{r['initial']:>7}" for r in h['reservoirs'])
              + f" {h['spilled']:>6} {m['rationed_reservoirs']:>8}  {failed}")
    print('Reservoir columns are levels at the start of each hour; rationed = reservoirs '
          'whose release rationing limited.')
    total = lambda k: sum(h['metrics'][k] for h in result['history'])
    crit = [d for h in result['history'] for d in h['districts'] if d['critical']]
    jain = sum(h['metrics']['fairness_jain'] for h in result['history']) / len(result['history'])
    print(f"\nSUMMARY ({result['policy']}): served "
          f"{100 * total('delivered') / total('total_demand'):.1f}%, hospital "
          f"{100 * sum(d['delivered'] for d in crit) / sum(d['demand'] for d in crit):.1f}%, "
          f"mean Jain {jain:.3f}\n  A* nodes expanded {total('astar_nodes')}, CSP nodes "
          f"{total('csp_nodes')} ({total('csp_backtracks')} backtracks), constraint violations "
          f"{total('constraint_violations')}, allocation runtime {sum(result['runtime_ms']):.1f} ms")


def print_comparison(ration=None, sensor_error=0.0):
    print('\nPOLICY COMPARISON  |  24 h, seed 0, no noise, rationing '
          f"{ration or 'off'}, meter error ±{sensor_error:.0%}: an illustration, not an experiment")
    print(f"{'scenario':<14} {'policy':<13} {'served':>7} {'hospital':>9} {'worst hour':>11} "
          f"{'worst district':>15} {'below min':>10} {'wasted':>7} {'left at end':>12}")
    for key in SCENARIOS:
        for policy in POLICIES:
            history = run_simulation(key, 24, 0, policy=policy, ration_horizon=ration,
                                     sensor_error=sensor_error)['history']
            served = (sum(h['metrics']['delivered'] for h in history)
                      / sum(h['metrics']['total_demand'] for h in history))
            critical = [d for h in history for d in h['districts'] if d['critical']]
            hospital = sum(d['delivered'] for d in critical) / sum(d['demand'] for d in critical)
            worst = min(h['metrics']['satisfaction_pct'] for h in history)
            district = min(h['metrics']['min_district_satisfaction_pct'] for h in history)
            below = sum(h['metrics']['districts_below_minimum'] for h in history)
            wasted = sum(h['metrics']['oversupplied'] for h in history)
            left = sum(r['remaining'] for r in history[-1]['reservoirs'])
            print(f"{key:<14} {policy:<13} {100 * served:>6.1f}% {100 * hospital:>8.1f}% "
                  f"{worst:>10.1f}% {district:>14.1f}% {below:>10} {wasted:>7} {left:>12}")
        print()
    print('served/hospital = whole-day delivered / whole-day demand; worst hour = lowest hourly '
          'served %;\nworst district = lowest % any single district gets in any hour; '
          'below min = district-hours under\nhalf their demand (non-critical); '
          'wasted = water sent on over-reading meters;\nleft at end = water in the reservoirs after the last hour.')


def main():
    parser = argparse.ArgumentParser(description='AquaGrid AI hour-by-hour simulation')
    parser.add_argument('--scenario', choices=list(SCENARIOS), default='normal')
    parser.add_argument('--all', action='store_true', help='Run all 5 scenarios')
    parser.add_argument('--json', type=Path, help='Export JSON (single scenario only)')
    parser.add_argument('--hours', type=int, default=24, help='Hours to simulate (1-72)')
    parser.add_argument('--seed', type=int, default=0, help='Random seed')
    parser.add_argument('--policy', choices=list(POLICIES), default='csp')
    parser.add_argument('--ration', type=int, metavar='H',
                        help='Reservoirs ration over an H-hour forecast')
    parser.add_argument('--sensor-error', type=float, default=0.0, metavar='E',
                        help='Meters read demand off by up to ±E (0-0.5)')
    parser.add_argument('--compare', action='store_true',
                        help='Compare all policies on every scenario (24 h, seed 0)')
    args = parser.parse_args()
    if args.compare:
        return print_comparison(args.ration, args.sensor_error)
    keys = SCENARIOS if args.all else [args.scenario]
    results = {k: run_simulation(k, args.hours, args.seed, policy=args.policy,
                                 ration_horizon=args.ration, sensor_error=args.sensor_error,
                                 timed=True)
               for k in keys}
    for result in results.values():
        print_hourly(result)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(next(iter(results.values())), indent=2), encoding='utf-8')
        print('Saved:', args.json)


if __name__ == '__main__':
    main()

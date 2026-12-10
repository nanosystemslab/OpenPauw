#!/usr/bin/env python3
"""OpenPauw resistor-ring test.

Replaces the sample with four equal resistors joined in a ring
(A-B, B-C, C-D, D-A) on J6 pins 1-4, with the sample cable unplugged
from J5 and all self-test jumpers removed.

For a ring of four resistors R, every configuration should read
    V = -I * R / 4
and all four readings should be equal, whatever the resistor tolerance.

Usage (from the OpenPauw folder, in the openpauw environment):
    python ring_test.py --smu-ip 169.254.x.x
    python ring_test.py --smu-ip 169.254.x.x --resistor 10000 --current 1e-6
"""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from datetime import datetime

MATCH_LIMIT = 1.0       # % spread allowed among the four readings in a run
SIZE_LIMIT = 10.0       # % the mean may differ from -I*R/4 (5% resistors)
REPEAT_LIMIT = 1.0      # % spread allowed between runs
CURRENT_LIMIT = 1.0     # % the delivered current may differ from programmed


def spread_pct(values: list[float]) -> float:
    """(max - min) as a percentage of the mean magnitude."""
    mean = statistics.fmean(values)
    if mean == 0:
        return float("inf")
    return (max(values) - min(values)) / abs(mean) * 100


def evaluate(runs: list[dict], expected_v: float, current: float) -> list[tuple[str, bool, str]]:
    """Return (name, passed, detail) for each check."""
    checks = []

    worst_i = max(abs(r["actual_current"] - current) / current * 100 for r in runs)
    checks.append((
        "current delivered", worst_i <= CURRENT_LIMIT,
        f"worst error {worst_i:.2f}% (limit {CURRENT_LIMIT}%)"
        + ("" if worst_i <= CURRENT_LIMIT else " -- SMU hit its voltage limit: open path?"),
    ))

    all_v = [v for r in runs for v in r["v"]]
    same_sign = all(v < 0 for v in all_v) or all(v > 0 for v in all_v)
    checks.append((
        "same sign", same_sign,
        "all readings share one sign" if same_sign else "readings have mixed signs",
    ))

    worst_match = max(spread_pct(r["v"]) for r in runs)
    checks.append((
        "four readings match", worst_match <= MATCH_LIMIT,
        f"worst spread within a run {worst_match:.2f}% (limit {MATCH_LIMIT}%)",
    ))

    means = [statistics.fmean(r["v"]) for r in runs]
    grand = statistics.fmean(means)
    size_err = abs(abs(grand) - abs(expected_v)) / abs(expected_v) * 100
    checks.append((
        "size", size_err <= SIZE_LIMIT,
        f"mean {grand:.4e} V vs expected {expected_v:.4e} V, "
        f"{size_err:.1f}% off (limit {SIZE_LIMIT}%)",
    ))

    if len(runs) > 1:
        rep = spread_pct(means)
        checks.append((
            "repeatability", rep <= REPEAT_LIMIT,
            f"run-to-run spread {rep:.2f}% over {len(runs)} runs (limit {REPEAT_LIMIT}%)",
        ))
    return checks


def main() -> int:
    p = argparse.ArgumentParser(description="OpenPauw resistor-ring test")
    p.add_argument("--smu-ip", required=True, help="Keithley 2450 IP address")
    p.add_argument("--resistor", type=float, default=100.0, help="Value of each ring resistor in ohms (default 100)")
    p.add_argument("--current", type=float, default=100e-6, help="Source current in amps (default 100e-6)")
    p.add_argument("--runs", type=int, default=3, help="Number of runs (default 3)")
    p.add_argument("--limit", type=float, default=2.0, help="SMU voltage limit in volts (default 2.0)")
    p.add_argument("--settle", type=float, default=0.3, help="Settle time between configurations in s")
    p.add_argument("--port", default=None, help="Board serial port (auto-detect if omitted)")
    p.add_argument("--output", default=None, help="CSV file (default ring-test-<timestamp>.csv)")
    args = p.parse_args()

    from pykeithley_smu2450 import SMU2450
    from openpauw.board import OpenPauwBoard
    from openpauw.measurement import VdpMeasurement

    expected_v = -args.current * args.resistor / 4
    if abs(expected_v) > 0.8 * args.limit:
        print(f"Expected reading {expected_v:.3f} V is too close to the {args.limit} V limit; "
              "use a lower --current.")
        return 2

    print(f"Ring of four {args.resistor:g} ohm resistors at {args.current:.2e} A")
    print(f"Expected on every configuration: {expected_v:.4e} V "
          f"(R = {args.resistor / 4:g} ohm)\n")

    runs: list[dict] = []
    with OpenPauwBoard(port=args.port) as board:
        if not board.ping():
            print("Board did not answer PING.")
            return 2
        with SMU2450(args.smu_ip) as smu:
            m = VdpMeasurement(board, smu, current=args.current, settle_time=args.settle)
            m.configure_smu(voltage_limit=args.limit)
            for n in range(1, args.runs + 1):
                voltages, _ = m.run()
                v = [voltages[c] for c in range(1, 5)]
                actual = m.actual_current if m.actual_current is not None else float("nan")
                runs.append({"v": v, "actual_current": actual})
                print(f"Run {n}:  " + "  ".join(f"CFG{c} {x: .4e}" for c, x in enumerate(v, 1))
                      + f"   I = {actual:.4e} A   spread {spread_pct(v):.2f}%")

    out = args.output or f"ring-test-{datetime.now():%Y%m%dT%H%M%S}.csv"
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "resistor_ohm", "current_A", "actual_current_A",
                    "v1_V", "v2_V", "v3_V", "v4_V", "expected_V"])
        for n, r in enumerate(runs, 1):
            w.writerow([n, args.resistor, args.current, r["actual_current"], *r["v"], expected_v])

    checks = evaluate(runs, expected_v, args.current)
    print()
    for name, ok, detail in checks:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}: {detail}")
    passed = all(ok for _, ok, _ in checks)
    print(f"\n  RESULT: {'PASSED' if passed else 'FAILED'}")
    print(f"  Saved: {out}")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())

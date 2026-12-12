#!/usr/bin/env python3
"""Measure one square slide at four rotations (0, 90, 180, 270 degrees).

Walks the operator through the four placements, runs N measurements at each,
and writes data/slide<ID>_pos<N>.csv (same columns as `openpauw measure
--output`). See README.md in this folder for the full procedure.

Usage (from the OpenPauw folder, openpauw environment active):
    python ito-batch/measure_slide.py --smu-ip 169.254.x.x --slide 01
    python ito-batch/measure_slide.py --smu-ip 169.254.x.x --slide 01 --positions 3
"""

from __future__ import annotations

import argparse
import statistics as st
import sys
from pathlib import Path

ANGLES = {1: 0, 2: 90, 3: 180, 4: 270}
DATA_DIR = Path(__file__).resolve().parent / "data"
SPREAD_LIMIT = 2.0  # % spread among the four configs before warning


def check(voltages: list[float]) -> str | None:
    """Return a warning string if the four readings look wrong, else None."""
    if not (all(v < 0 for v in voltages) or all(v > 0 for v in voltages)):
        return "mixed signs -- B/C on diagonal corners, or a pin is off the film"
    spread = (max(voltages) - min(voltages)) / abs(st.fmean(voltages)) * 100
    if spread > SPREAD_LIMIT:
        return f"{spread:.1f}% spread among configs -- check pin contact"
    return None


def ask(prompt: str) -> str:
    try:
        return input(prompt).strip().lower()
    except EOFError:
        return "q"


def main() -> int:
    p = argparse.ArgumentParser(description="Measure one square slide at four rotations")
    p.add_argument("--smu-ip", required=True, help="Keithley 2450 IP address (read it off the 2450 screen)")
    p.add_argument("--slide", required=True, help="Slide ID as written on the slide, e.g. 01")
    p.add_argument("--positions", default="1,2,3,4", help="Positions to measure (default 1,2,3,4)")
    p.add_argument("--runs", type=int, default=5, help="Measurements per position (default 5)")
    p.add_argument("--current", type=float, default=1e-3, help="Source current in A (default 1e-3)")
    p.add_argument("--limit", type=float, default=2.0, help="SMU voltage limit in V (default 2.0)")
    p.add_argument("--nplc", type=float, default=10, help="NPLC (default 10)")
    p.add_argument("--settle", type=float, default=0.3, help="Settle time between configs in s")
    p.add_argument("--port", default=None, help="Board serial port (auto-detect if omitted)")
    p.add_argument("--data-dir", default=str(DATA_DIR), help="Output folder (default ito-batch/data)")
    args = p.parse_args()

    positions = [int(x) for x in args.positions.split(",") if x.strip()]
    if any(x not in ANGLES for x in positions):
        print("--positions must be drawn from 1,2,3,4")
        return 2
    slide = args.slide.strip()
    if not slide.isalnum():
        print("--slide must be letters/digits only, e.g. 01")
        return 2
    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    from pykeithley_smu2450 import SMU2450
    from openpauw.board import OpenPauwBoard
    from openpauw.measurement import VdpMeasurement

    with OpenPauwBoard(port=args.port) as board:
        if not board.ping():
            print("Board did not answer PING.")
            return 2
        with SMU2450(args.smu_ip) as smu:
            m = VdpMeasurement(board, smu, current=args.current, settle_time=args.settle)
            m.configure_smu(nplc=args.nplc, voltage_limit=args.limit)

            for pos in positions:
                out = data_dir / f"slide{slide}_pos{pos}.csv"
                print(f"\n== Slide {slide}, position {pos} ({ANGLES[pos]} deg) ==")
                print("   Marked corner under pin " + "ABCD"[pos - 1]
                      + ". ITO side to the pins. Probes stay where they are.")
                if out.exists():
                    if ask(f"   {out.name} already exists. Overwrite? [y/N] ") != "y":
                        print("   Skipped.")
                        continue
                    out.unlink()
                reply = ask("   Place the slide, then press Enter (s = skip, q = quit): ")
                if reply == "q":
                    print("Stopped.")
                    return 1
                if reply == "s":
                    print("   Skipped.")
                    continue

                rs_vals = []
                for n in range(1, args.runs + 1):
                    voltages, result = m.run()
                    v = [voltages[c] for c in range(1, 5)]
                    m.save_csv(str(out), voltages, result)
                    rs_vals.append(result.sheet_resistance)
                    warn = check(v)
                    i_act = m.actual_current if m.actual_current is not None else float("nan")
                    print(f"   run {n}: Rs {result.sheet_resistance:9.4f} ohm/sq   "
                          f"V {st.fmean(v): .4e}   I {i_act:.4e} A"
                          + (f"   WARNING: {warn}" if warn else ""))
                    if m.actual_current is not None and abs(m.actual_current - args.current) > 0.01 * abs(args.current):
                        print("   WARNING: current not delivered -- no contact, or pins on the glass side")
                sd = st.stdev(rs_vals) if len(rs_vals) > 1 else 0.0
                print(f"   position {pos}: mean {st.fmean(rs_vals):.4f} ohm/sq, sd {sd:.4f}  -> {out}")

    print(f"\nDone. Summary: python ito-batch/batch_summary.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())

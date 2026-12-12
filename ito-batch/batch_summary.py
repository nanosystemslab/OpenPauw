"""Summarise a batch of OpenPauw slide measurements.

Expects files named <folder>/slide<ID>_pos<N>.csv written by
`openpauw measure --output` or measure_slide.py.
Usage: python ito-batch/batch_summary.py [folder]   (default ito-batch/data)

For square samples measured at four rotations, pos1..pos4 = 0, 90, 180, 270
degrees. 0/180 and 90/270 measure the same van der Pauw direction, so their
difference shows placement repeatability. 0/180 against 90/270 compares the
two directions, and the two together give the full van der Pauw result.
"""
import csv
import glob
import math
import re
import statistics as st
import sys
from pathlib import Path
from collections import defaultdict

LN2_PI = math.log(2) / math.pi


def vdp_rs(ra: float, rb: float) -> float:
    """Solve exp(-pi*Ra/Rs) + exp(-pi*Rb/Rs) = 1 for Rs by bisection."""
    lo, hi = 1e-12, 1e12
    for _ in range(200):
        mid = math.sqrt(lo * hi)
        f = math.exp(-math.pi * ra / mid) + math.exp(-math.pi * rb / mid) - 1
        lo, hi = (mid, hi) if f < 0 else (lo, mid)
    return math.sqrt(lo * hi)


folder = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent / "data")
slides: dict[str, dict[str, float]] = defaultdict(dict)
for f in sorted(glob.glob(f"{folder}/slide*_pos*.csv")):
    s, p = re.search(r"slide(\w+?)_pos(\w+)\.csv", f).groups()
    rows = list(csv.DictReader(open(f)))
    for r in rows:
        v = [float(r[f"v{i}_V"]) for i in range(1, 5)]
        spread = (max(v) - min(v)) / abs(st.fmean(v)) * 100
        if not (all(x < 0 for x in v) or all(x > 0 for x in v)) or spread > 2:
            print(f"WARNING {f}: mixed signs or {spread:.1f}% spread -- check pins")
    slides[s][p] = st.fmean(float(r["sheet_resistance_ohm_sq"]) for r in rows)

finals = []
print(f"{'slide':>6} {'0deg':>8} {'90deg':>8} {'180deg':>8} {'270deg':>8} "
      f"{'repeat%':>8} {'dir diff%':>9} {'Rs vdP':>8}")
for s, pos in slides.items():
    if all(k in pos for k in "1234"):
        r0, r90, r180, r270 = (pos[k] for k in "1234")
        a, b = (r0 + r180) / 2, (r90 + r270) / 2
        repeat = max(abs(r0 - r180) / a, abs(r90 - r270) / b) * 100
        dirdiff = (a - b) / ((a + b) / 2) * 100
        rs = vdp_rs(a * LN2_PI, b * LN2_PI)
        finals.append(rs)
        print(f"{s:>6} {r0:8.3f} {r90:8.3f} {r180:8.3f} {r270:8.3f} "
              f"{repeat:8.2f} {dirdiff:9.2f} {rs:8.3f}")
    else:
        m = st.fmean(pos.values())
        finals.append(m)
        print(f"{s:>6}  positions {','.join(sorted(pos))} only -- plain mean {m:.3f}")

if len(finals) > 1:
    print(f"\nbatch: {len(finals)} slides, mean {st.fmean(finals):.3f} ohm/sq, "
          f"sd {st.stdev(finals):.3f}, range {min(finals):.3f}-{max(finals):.3f}")
print("\nrepeat% = same direction re-placed (0 vs 180, 90 vs 270): pin placement")
print("dir diff% = 0/180 vs 90/270: film anisotropy or non-uniformity")

# ITO slide batch: sampling plan

Sheet-resistance survey of 10 ITO slides from one batch, measured on the
OpenPauw board.

| | |
|---|---|
| Slides | Ossila ITO glass, 25.4 × 25.4 mm (1" × 1"), 1.1 mm soda-lime, 100 ± 20 nm ITO |
| Supplier values | 20 Ω/sq quoted; 14–20 Ω/sq measured by Ossila four-point probe (datasheet in `ref/`) |
| First reading | 16.6 Ω/sq on 2026-12-11 at 100 µA, all four configurations negative, 0.9% spread |
| Board check | Passed calibration on a 100 Ω resistor ring, 2026-12-10 (`calibration-logs/calibration-20261210T215920`) |

## Why four rotations

The board measures only one van der Pauw direction. On a square sample a 90°
turn puts the other direction under the same pins, so each slide is measured
at 0°, 90°, 180° and 270°:

- **0° vs 180°, 90° vs 270°**: same direction, re-placed. The difference is
  placement repeatability ("repeat%").
- **0°/180° vs 90°/270°**: the two directions. The difference is film
  anisotropy or non-uniformity ("dir diff%").
- **Both together** give the full van der Pauw result ("Rs vdP"), solved from
  the two directions rather than assuming they are equal.

Repeat runs without moving the slide only average electrical noise, which is
already about 0.003%, so 5 runs per position is plenty.

## Before the session

1. **Jumpers:** all eight J11 self-test jumpers are **off**. Never connect the
   jumpers and the SMU/sample at the same time.
2. **Fixture wiring:** going around the fixture, the pins must read **A, B, C, D**
   in order, with B and C on neighbouring corners. As set up on 2026-12-11,
   clockwise from bottom-left: A (bottom-left), B (top-left), C (top-right),
   D (bottom-right). If B and C are on opposite corners, every reading is a few
   µV with mixed signs.
3. **SMU address:** read the IP off the Keithley 2450's screen. It is
   link-local and changes between sessions.
4. **Software:** from the `OpenPauw` folder with the `openpauw` environment
   active, run `git pull`. If `openpauw calibrate --help` does not list
   `--skip-cfgtest`, run `pip install -e software`.
5. **Optional quick check:** `python ring_test.py --smu-ip <IP> --current 1e-3`
   on the resistor ring (wired to J6), or one `openpauw measure` on a known slide.

## Preparing the slides

- Wear gloves. Handle slides by the edges.
- Number the slides 01–10 and mark one corner of each with a dot, both **on the
  glass (uncoated) side**. Never write on the ITO.
- Find the ITO side with a multimeter on resistance: two points about 1 cm
  apart read tens of ohms on ITO, open on glass. The ITO side faces the pins.

## Procedure, per slide

```bash
python ito-batch/measure_slide.py --smu-ip <IP> --slide 01
```

The script walks through four positions and runs 5 measurements at 1 mA at
each one:

| Position | Rotation | Marked corner under pin |
|---|---|---|
| 1 | 0° | A |
| 2 | 90° | B |
| 3 | 180° | C |
| 4 | 270° | D |

At each prompt:

1. Lift the slide out from under the probes. **Do not move the probes**: their
   positions define A–D. If the probes are taped, try not to re-tape them
   between positions.
2. Turn the slide so the marked corner sits under the pin the script names.
3. Set it down with the corners as close to the pin tips as you can, then
   press Enter.

Watch each line. A warning means stop and fix the contact, then redo that
position:

```bash
python ito-batch/measure_slide.py --smu-ip <IP> --slide 01 --positions 3
```

(It asks before overwriting an existing file.)

Results are saved as `ito-batch/data/slide<ID>_pos<N>.csv`, one row per run,
in the same format as `openpauw measure --output`.

## Session log

Record one line per slide here, or in a copy committed with the data.

| Slide | Date | Operator | Room temp (°C) | Notes |
|---|---|---|---|---|
| 01 | | | | |
| 02 | | | | |
| 03 | | | | |
| 04 | | | | |
| 05 | | | | |
| 06 | | | | |
| 07 | | | | |
| 08 | | | | |
| 09 | | | | |
| 10 | | | | |

## Summary

```bash
python ito-batch/batch_summary.py
```

For each slide it prints the four orientations, repeat%, dir diff% and the van
der Pauw Rs, then the batch mean, standard deviation and range. It warns about
any run with mixed signs or more than 2% spread among the four configurations.

What to expect:

- **repeat% under about 1%**: placement is fine. Higher means a pin is not
  landing consistently; redo the position.
- **dir diff% above 2–3%**: that slide is anisotropic or non-uniform. This is
  a property of the film, not a board fault; record it.
- **Rs vdP** within Ossila's 14–20 Ω/sq. The supplier's range is about ±20%,
  so it is a plausibility check, not an accuracy test.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Readings of a few µV, mixed signs | B and C on opposite corners: fix the fixture wiring |
| "current not delivered" | Pins on the glass side, or a pin not touching |
| One configuration differs from the others by more than 2% | One pin on a poor spot or off the film; reseat |
| Readings near 1.8 V that barely change with current | Barrier contact: not expected on ITO; check for residue on the film |
| `unrecognized arguments: --skip-cfgtest` | Old install: `pip install -e software` |

## After the session

```bash
python ito-batch/batch_summary.py > ito-batch/summary.txt
git add ito-batch
git commit -m "ITO batch: slides 01-10"
git push
```

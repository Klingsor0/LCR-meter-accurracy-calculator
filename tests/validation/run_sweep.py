"""
run_sweep.py — frequency sweep for human spot-checking of substituted expressions.

Sweeps frequency in 10 logarithmically-spaced steps across the specified
accuracy region and prints ExpressionPrinter.print_all() for each step,
so the human can visually inspect the formula and its numeric values.

Usage:
    uv run python tests/validation/run_sweep.py --parameter z_ph --region A1
    uv run python tests/validation/run_sweep.py --parameter cs_d  --region A3
"""

import sys
import math
import argparse
import numpy as np

sys.path.insert(0, __import__("pathlib").Path(__file__).parents[2].as_posix())

from accuracy.calculator import AccuracyCalculator
from accuracy.expression_printer import ExpressionPrinter
from accuracy.enums import Model, Parameter, CableLength, IntegrationTime, Region
from ui.panels.measurement_value_panel import _FIELD_MAP

# ---------------------------------------------------------------------------
# Region frequency bounds (Hz).
# These match the _REGION_RULES boundaries in calculator.py.
# ---------------------------------------------------------------------------
_REGION_FREQ_BOUNDS: dict[str, tuple[float, float]] = {
    "A1": (75e3,  30e6),
    "A2": (75e3,  30e6),
    "A3": (75e3,   5e6),
    "A4": ( 5e6,  30e6),
    "A5": (75e3,   1e6),
    "A6": ( 1e6,  10e6),
    "A7": (10e6,  30e6),
    "A8": (75e3,   1e6),
}

# Representative impedance values that land inside each region (Ω).
_REGION_IMPEDANCE: dict[str, float] = {
    "A1": 10.0,
    "A2": 100.0,
    "A3": 1000.0,
    "A4": 1000.0,
    "A5": 10000.0,
    "A6": 10000.0,
    "A7": 10000.0,
    "A8": 100000.0,
}

SWEEP_STEPS   = 10
DEFAULT_TEMP  = 23.0     # °C
DEFAULT_OSC   = 0.5      # Vrms  (lt_one range)
DEFAULT_CABLE = CableLength.ZERO
DEFAULT_INTEG = IntegrationTime.SHORT


def sweep(parameter: Parameter, region_name: str) -> None:
    if region_name not in _REGION_FREQ_BOUNDS:
        print(f"ERROR: unknown region '{region_name}'. "
              f"Valid: {list(_REGION_FREQ_BOUNDS)}")
        sys.exit(1)

    f_lo, f_hi = _REGION_FREQ_BOUNDS[region_name]
    freqs = np.logspace(math.log10(f_lo * 1.01), math.log10(f_hi * 0.99),
                        SWEEP_STEPS).tolist()

    # Derive representative measured values from _FIELD_MAP if available.
    if parameter in _FIELD_MAP:
        fd1, fd2 = _FIELD_MAP[parameter]
        # Derive impedance from the region's characteristic impedance value.
        # The sweep uses a fixed impedance; only frequency changes.
        z_target = _REGION_IMPEDANCE.get(region_name, 100.0)
        # Use field_1 midpoint as a starting point; the impedance is derived
        # from the calculator itself.
        v1 = math.sqrt(fd1.minimum * fd1.maximum) if fd1.minimum > 0 else fd1.minimum + (fd1.maximum - fd1.minimum) / 2
        v2 = math.sqrt(fd2.minimum * fd2.maximum) if fd2.minimum > 0 else fd2.minimum + (fd2.maximum - fd2.minimum) / 2
    else:
        v1, v2 = 1e-9, 0.01

    print(f"Sweep: parameter={parameter.name}  region={region_name}  "
          f"steps={SWEEP_STEPS}  f=[{f_lo:.3g}, {f_hi:.3g}] Hz")
    print(f"       v1={v1:.4g}  v2={v2:.4g}  T={DEFAULT_TEMP}°C  "
          f"osc={DEFAULT_OSC}Vrms  cable={DEFAULT_CABLE.name}")
    print("=" * 80)

    for i, freq in enumerate(freqs, 1):
        try:
            calc = AccuracyCalculator(
                model            = Model.original,
                parameter        = parameter,
                cable_length     = DEFAULT_CABLE,
                integration_time = DEFAULT_INTEG,
                temperature      = DEFAULT_TEMP,
                frequency        = freq,
                oscillator_level = DEFAULT_OSC,
                measured_1       = v1,
                measured_2       = v2,
            )
            printer = ExpressionPrinter(calc)
            row1 = printer.format_row1()
            row2 = printer.format_row2()
            region_str = calc.region.value
        except Exception as exc:
            row1 = f"CRASH: {type(exc).__name__}: {exc}"
            row2 = None
            region_str = "?"

        print(f"Step {i:2d}  f={freq:.5g} Hz  region={region_str}")
        print(f"  {row1}")
        if row2:
            print(f"  {row2}")
        print()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Frequency sweep for manual formula verification."
    )
    parser.add_argument(
        "--parameter", required=True,
        help="Parameter name (e.g. z_ph, cs_d, ls_q). Must match Parameter enum."
    )
    parser.add_argument(
        "--region", required=True,
        help="Region name (A1 … A8)."
    )
    args = parser.parse_args()

    try:
        param = Parameter[args.parameter]
    except KeyError:
        print(f"ERROR: unknown parameter '{args.parameter}'. "
              f"Valid: {[p.name for p in Parameter]}")
        sys.exit(1)

    sweep(param, args.region)


if __name__ == "__main__":
    main()

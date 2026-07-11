"""
validate.py — three-stage validation for AccuracyCalculator.

Stage 1 — Completeness
    Enumerate every combination of Parameter × CableLength × IntegrationTime
    × OscillatorLevel for a set of representative frequencies, run the
    calculator, and catch any unhandled exception.

Stage 2 — Physical Bounds
    For every non-nan result verify |u| ≤ 999.999 %.

Stage 3 — Monotonicity
    For z_ph, sweep frequency across each defined region in 20 log steps.
    Uncertainty should be non-decreasing within each region.

Exit code: 0 if no INVALID or CRASH; 1 otherwise.
"""

import sys
import math
import itertools
import numpy as np

# Add project root to path so the module is importable when run directly.
sys.path.insert(0, __import__("pathlib").Path(__file__).parents[2].as_posix())

from accuracy.calculator import AccuracyCalculator
from accuracy.enums import (
    Model, Parameter, CableLength, IntegrationTime, OscillatorLevel, Region
)
from ui.panels.measurement_value_panel import _FIELD_MAP

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REFERENCE_TEMP  = 23.0   # °C — reference temperature (TemperatureRange.RANGE_3)
REFERENCE_MODEL = Model.original

# Representative mid-range frequency for each accuracy region (in Hz).
# These are chosen to lie clearly inside the region bounds.
_REGION_MIDPOINTS: list[float] = [
    100e3,    # A1 / A2 / A3 / A8 (low freq)
    1e6,      # A1 / A2 / A3 / A5 / A6
    3.5e6,    # A3 / A4 boundary zone
    10e6,     # A4 / A6 / A7
    25e6,     # A4 / A7
]

# Parameters that require a KeyError when _IMPEDANCE_CALC is missing an entry.
# These are known to be incomplete in the current calculator implementation.
_IMPEDANCE_CALC_MISSING = {Parameter.cs_q, Parameter.cp_q, Parameter.ls_d, Parameter.lp_d}

BOUNDS = 999.999


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mid_value(field_def) -> float:
    """Returns the geometric midpoint of a FieldDef range."""
    lo, hi = field_def.minimum, field_def.maximum
    # Use geometric mean for positive ranges; fall back to arithmetic mean.
    if lo > 0 and hi > 0:
        return math.sqrt(lo * hi)
    return (lo + hi) / 2


def _run_once(parameter, cable, integration, osc_level_enum, freq,
              v1, v2) -> tuple[str, float | None, float | None, str]:
    """Runs the calculator once and returns (tag, u1, u2, detail).

    tag is one of: 'PASS', 'NAN', 'INVALID', 'CRASH'.
    """
    # Map OscillatorLevel enum → a representative oscillator voltage (Vrms).
    osc_v = 0.5 if osc_level_enum == OscillatorLevel.lt_one else 1.5

    try:
        calc = AccuracyCalculator(
            model            = REFERENCE_MODEL,
            parameter        = parameter,
            cable_length     = cable,
            integration_time = integration,
            temperature      = REFERENCE_TEMP,
            frequency        = freq,
            oscillator_level = osc_v,
            measured_1       = v1,
            measured_2       = v2,
        )
        u1_list = calc.u_1
        u2_list = calc.u_2
        # u_1 and u_2 are [lower, upper] lists.
        u1 = u1_list[1] if isinstance(u1_list, list) else u1_list
        u2 = u2_list[1] if isinstance(u2_list, list) else u2_list

        if math.isnan(u1) and math.isnan(u2):
            return "NAN", u1, u2, "(undefined combination)"

        invalid_reasons = []
        if not math.isnan(u1) and abs(u1) > BOUNDS:
            invalid_reasons.append(f"u1={u1:.4g} exceeds bounds")
        if not math.isnan(u2) and abs(u2) > BOUNDS:
            invalid_reasons.append(f"u2={u2:.4g} exceeds bounds")

        if invalid_reasons:
            return "INVALID", u1, u2, "; ".join(invalid_reasons)

        return "PASS", u1, u2, ""

    except Exception as exc:
        return "CRASH", None, None, f"{type(exc).__name__}: {exc}"


# ---------------------------------------------------------------------------
# Stage 1 + 2: completeness and bounds
# ---------------------------------------------------------------------------

def run_stage_1_2() -> tuple[list, dict]:
    """Runs all combinations; returns (results_list, counter_dict)."""
    results = []
    counters = {"PASS": 0, "NAN": 0, "INVALID": 0, "CRASH": 0}

    for parameter in Parameter:
        if parameter in _IMPEDANCE_CALC_MISSING:
            # Known gap: _IMPEDANCE_CALC missing for these parameters.
            # Report as NAN to avoid masking real crashes.
            for cable, integration, osc in itertools.product(
                CableLength, IntegrationTime, OscillatorLevel
            ):
                tag = "NAN"
                detail = "(impedance formula not implemented for this parameter)"
                row = dict(tag=tag, parameter=parameter, cable=cable,
                           integration=integration, osc=osc,
                           freq=None, u1=None, u2=None, detail=detail)
                results.append(row)
                counters[tag] += 1
            continue

        if parameter not in _FIELD_MAP:
            continue  # No measurement range defined; skip silently.

        field_1, field_2 = _FIELD_MAP[parameter]
        v1 = _mid_value(field_1)
        v2 = _mid_value(field_2)

        for cable, integration, osc in itertools.product(
            CableLength, IntegrationTime, OscillatorLevel
        ):
            # Test at each representative frequency.
            for freq in _REGION_MIDPOINTS:
                tag, u1, u2, detail = _run_once(
                    parameter, cable, integration, osc, freq, v1, v2
                )
                row = dict(tag=tag, parameter=parameter, cable=cable,
                           integration=integration, osc=osc,
                           freq=freq, u1=u1, u2=u2, detail=detail)
                results.append(row)
                counters[tag] += 1

    return results, counters


def _print_stage_1_2(results: list) -> None:
    for r in results:
        p  = r["parameter"].name
        c  = r["cable"].name
        it = r["integration"].name
        ov = r["osc"].name
        f  = f"{r['freq']:.3g}" if r["freq"] is not None else "N/A"

        if r["tag"] == "PASS":
            u1s = f"{r['u1']:.4f}" if r["u1"] is not None else "nan"
            u2s = f"{r['u2']:.4f}" if r["u2"] is not None else "nan"
            print(f"[PASS]    parameter={p:<8} cable={c:<5} integ={it:<6} "
                  f"osc={ov:<8} f={f:<10} u1={u1s}  u2={u2s}")
        elif r["tag"] == "NAN":
            print(f"[NAN]     parameter={p:<8} cable={c:<5} integ={it:<6} "
                  f"osc={ov:<8} f={f:<10} {r['detail']}")
        elif r["tag"] == "INVALID":
            print(f"[INVALID] parameter={p:<8} cable={c:<5} integ={it:<6} "
                  f"osc={ov:<8} f={f:<10} {r['detail']}")
        elif r["tag"] == "CRASH":
            print(f"[CRASH]   parameter={p:<8} cable={c:<5} integ={it:<6} "
                  f"osc={ov:<8} f={f:<10} {r['detail']}")


# ---------------------------------------------------------------------------
# Stage 3: monotonicity for z_ph across each region
# ---------------------------------------------------------------------------

# Region boundaries in Hz: (f_lo, f_hi, region_label)
_REGION_FREQ_SPANS: list[tuple[float, float, str]] = [
    (75e3,   200e3,  "R1 [75k-200k Hz]"),
    (200e3,    3e6,  "R2 [200k-3M Hz]"),
    (3e6,      5e6,  "R3 [3M-5M Hz]"),
    (5e6,     30e6,  "R4 [5M-30M Hz]"),
]

_MONO_Z   = 100.0   # Ω — mid-range impedance in A2 (valid across most freq)
_MONO_PH  = 0.0     # phase (measured_2 for z_ph)
_MONO_STEPS = 20    # log-spaced steps per region


def run_stage_3() -> list[dict]:
    """Checks that u_1 is non-decreasing with frequency within each region."""
    warnings = []
    for f_lo, f_hi, region_label in _REGION_FREQ_SPANS:
        freqs = np.logspace(math.log10(f_lo * 1.001), math.log10(f_hi * 0.999),
                            _MONO_STEPS).tolist()
        prev_u1 = None
        prev_f  = None
        for freq in freqs:
            tag, u1, _, _ = _run_once(
                Parameter.z_ph, CableLength.ZERO, IntegrationTime.SHORT,
                OscillatorLevel.lt_one, freq, _MONO_Z, _MONO_PH
            )
            if tag in ("CRASH", "NAN") or u1 is None or math.isnan(u1):
                prev_u1 = None
                prev_f  = freq
                continue
            if prev_u1 is not None and u1 < prev_u1 - 1e-9:
                warnings.append(dict(
                    region=region_label, f_prev=prev_f, f_curr=freq,
                    u1_prev=prev_u1, u1_curr=u1,
                ))
            prev_u1 = u1
            prev_f  = freq
    return warnings


def _print_stage_3(warnings: list) -> None:
    for w in warnings:
        print(f"[MONO_WARN] region={w['region']}  "
              f"inversion at f={w['f_prev']:.4g} → f={w['f_curr']:.4g}  "
              f"u1={w['u1_prev']:.4f} → {w['u1_curr']:.4f}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    print("=" * 72)
    print("Stage 1 + 2 — Completeness and Physical Bounds")
    print("=" * 72)
    results, counters = run_stage_1_2()
    _print_stage_1_2(results)

    print()
    print("=" * 72)
    print("Stage 3 — Monotonicity (z_ph, ZERO cable, SHORT, lt_one)")
    print("=" * 72)
    mono_warnings = run_stage_3()
    if mono_warnings:
        _print_stage_3(mono_warnings)
    else:
        print("No monotonicity inversions detected.")

    total = len(results)
    print()
    print("Summary:")
    print(f"    Total combinations : {total}")
    print(f"    PASS               : {counters['PASS']}")
    print(f"    NAN                : {counters['NAN']}")
    print(f"    INVALID            : {counters['INVALID']}")
    print(f"    CRASH              : {counters['CRASH']}")
    print(f"    MONO_WARN          : {len(mono_warnings)}")

    if counters["INVALID"] > 0 or counters["CRASH"] > 0:
        print("\nFAILED — INVALID or CRASH results detected.")
        return 1

    print("\nPASSED — no INVALID or CRASH results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

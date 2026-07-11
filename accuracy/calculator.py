from __future__ import annotations
from dataclasses import dataclass, field
from typing import Callable
from accuracy.enums import (
    Model, Parameter, CableLength, IntegrationTime,
    TemperatureRange, Region, FrequencyRange,
    OscillatorLevel
)
from accuracy.range_resolver import RangeRule
from math import pi, ceil, sqrt, floor

# ---------------------------------------------------------------------------
# Region boundary rule
# ---------------------------------------------------------------------------
def factor_accuracy(z : float, ph : float, f : float, ae : float):
    return [ -ae, ae ]

def phase_accuracy(z : float, ph : float, f : float, ae : float):
    return [ - 180 * ae / ( pi * 100 ), 180 * ae / ( pi * 100 )]

def d_accuracy(cs : float, d : float, f : float, ae : float):
    return [ -ae / 100,  ae / 100 ] if d <= 0.1 else [ -ae * (1 + d) / 100, ae * (1 + d) / 100 ]

# In the manual says that q accuracy applies when q*de is less than 1, but doesnot gives an alternative formula for the rest of cases
# so i will just use the same criteria of d_accurray for the correction
def q_accuracy( cs : float, q : float, f : float, ae : float): 
    de1, de2 = d_accuracy(0, 1/q, 0, ae)
    return [ - de2 * q ** 2  / ( 1 +  q * de2 ),  de2 * q ** 2  / ( 1 - q * de2)] 

def capacitance_d_accuracy(cs : float, d : float, f : float, ae : float):
    return [ -ae, ae ] if d <= 0.1 else [ -ae * sqrt(1 + d**2), ae * sqrt(1 + d**2) ]

def capacitance_q_accuracy(cs : float, q : float, f : float, ae : float):
    return [ -ae, ae ] if q >= 10 else [ -ae * sqrt( 1 + ( 1 / q ) ** 2 ), ae * sqrt( 1 + ( 1 / q ) ** 2 )] 

def inductance_d_accuracy( ls : float, d : float, f : float, ae : float): 
    return [ -ae, ae ] if d <= 0.1 else [ -ae * sqrt(1 + d**2), ae * sqrt(1 + d**2)] 

def inductance_q_accuracy( ls : float, q : float, f : float, ae : float): 
    return [ -ae, ae ] if q >= 10 else [ -ae * sqrt( 1 + ( 1 / q ) ** 2 ), ae * sqrt( 1 + ( 1 / q ) ** 2 ) ] 

# ----- series accuracy ----
def capacitance_rs_accuracy(cs : float, rs : float, f : float, ae : float):
    return  [ -ae, ae ] if 2 * pi * f * cs *rs  <= 0.1 else [ -ae * sqrt(1 + (2 * pi * f * cs * rs)**2), ae * sqrt(1 + (2 * pi * f * cs * rs)**2) ]

def rs_from_cs_accuracy(cs : float, rs : float, f : float, ae : float):
    x_s = 1 / ( 2 * pi * f * cs )
    d   =  rs / x_s  # dissipation facor is D = R_s/X_s
    _, de = d_accuracy(0, d, 0, ae)
    return [ -x_s * de, x_s * de ] # as declared in the operator manual

def inductance_rs_accuracy(ls: float, rs: float, f: float, ae: float):
    d = rs / (2 * pi * f * ls)
    return [-ae, ae] if d <= 0.1 else [-ae * sqrt(1 + d**2), ae * sqrt(1 + d**2)]

def rs_from_ls_accuracy(ls: float, rs: float, f: float, ae: float):
    x_s =  2 * pi * f * ls 
    d = rs / x_s
    _, de = d_accuracy(0, d, 0, ae)
    return [ -x_s * de, x_s * de ]

# ------ parallel accuracy -----
def rp_from_cp_accuracy(cp : float, rp : float, f : float, ae : float):
    d   =  1 / (2 * pi * f * cp * rp) # as in the keysight book
    _, de = d_accuracy(0, d, 0, ae)
    return [ -rp * de / ( d + de ), rp * de / ( d - de )] # as in the operator manual

def rp_from_lp_accuracy(lp: float, rp: float, f: float, ae: float):
    d   =  2 * pi * lp / rp
    _, de = d_accuracy(0, d, 0, ae)
    return [ -rp * de / ( d + de ), rp * de / ( d - de )]

def parallel_cap_rp_accuracy(cp: float, rp: float, f: float, ae: float):
    d = 1 / (2 * pi * f * cp * rp)
    return [-ae, ae] if d <= 0.1 else [-ae * sqrt(1 + d**2), ae * sqrt(1 + d**2)]

def parallel_ind_rp_accuracy(lp: float, rp: float, f: float, ae: float):
    d = 2 * pi * f * lp / rp
    return [-ae, ae] if d <= 0.1 else [-ae * sqrt(1 + d**2), ae * sqrt(1 + d**2)]



@dataclass
class RegionRule:
    region:    Region
    condition: Callable[[float, float], bool]   # condition(impedance, frequency)

    # --- What this dataclass does ---
    # Encapsulates one region as a named boundary check.
    # _accuracy_chart() iterates a list of these and returns
    # the first region whose condition is satisfied.
    # Adding a new region = adding one entry to the list, no if/else changes.


# ---------------------------------------------------------------------------
# Main calculator
# ---------------------------------------------------------------------------

class AccuracyCalculator:

    # --- Class-level lookup tables ---
    # Defined once, shared across all instances.
    # Fill each dict with values from the datasheet.


    # --- Ki factor table ---
    _IMPEDANCE_CALC: dict[Parameter, Callable[float, float]] = {
        Parameter.z_ph     : lambda x, f, ph: x,
        # Series models: |Z| = sqrt(Xs² + Rs²) = Xs·sqrt(1 + D²)
        Parameter.cs_d     : lambda x, f, d:  sqrt( 1 + d**2 )           / ( 2 * pi * f * x ),
        Parameter.cs_q     : lambda x, f, q:  sqrt( 1 + ( 1 / q )**2 )   / ( 2 * pi * f * x ),
        Parameter.cs_rs    : lambda x, f, rs: sqrt( ( 1 / ( 2 * pi * f * x ) )**2 + rs**2 ),
        Parameter.ls_d     : lambda x, f, d:  2 * pi * f * x * sqrt( 1 + d**2 ),
        Parameter.ls_q     : lambda x, f, q:  2 * pi * f * x * sqrt( 1 + ( 1 / q )**2 ),
        Parameter.ls_rs    : lambda x, f, rs: sqrt( ( 2 * pi * f * x )**2 + rs**2 ),
        # Parallel models: |Z| = Xp / sqrt(1 + D²)  (already exact)
        Parameter.cp_d     : lambda x, f, d:  1 / ( ( 2 * pi * f * x ) * sqrt( 1 + d**2 ) ),
        Parameter.cp_q     : lambda x, f, q:  1 / ( ( 2 * pi * f * x ) * sqrt( 1 + ( 1 / q )**2 ) ),
        Parameter.lp_d     : lambda x, f, d:  2 * pi * f * x / sqrt( 1 + d**2 ),
        Parameter.lp_q     : lambda x, f, q:  2 * pi * f * x * q / sqrt( 1 + q**2 ),
        # Parallel R models: |Z| = 1 / sqrt((1/Rp)² + B²)
        Parameter.cp_rp    : lambda x, f, rp: 1 / sqrt( ( 1 / rp )**2 + ( 2 * pi * f * x )**2 ),
        Parameter.lp_rp    : lambda x, f, rp: 1 / sqrt( ( 1 / rp )**2 + ( 1 / ( 2 * pi * f * x ) )**2 ),
    }


    _UNCERTAINITY_CALC: dict[Parameter, list[Callable[list[float], list[float]]]] = {
        Parameter.z_ph     : [ factor_accuracy, phase_accuracy ],
        Parameter.cs_d     : [ capacitance_d_accuracy, d_accuracy ],
        Parameter.cp_d     : [ capacitance_d_accuracy, d_accuracy ],
        Parameter.cp_q     : [ capacitance_q_accuracy, q_accuracy ],
        Parameter.cs_q     : [ capacitance_q_accuracy, q_accuracy ],
        Parameter.ls_d     : [ inductance_d_accuracy, d_accuracy ],
        Parameter.lp_d     : [ inductance_d_accuracy, d_accuracy ],
        Parameter.ls_q     : [ inductance_q_accuracy, q_accuracy ],
        Parameter.lp_q     : [ inductance_q_accuracy, q_accuracy ],
        Parameter.cs_rs    : [ capacitance_rs_accuracy, rs_from_cs_accuracy ],
        Parameter.ls_rs    : [ inductance_rs_accuracy, rs_from_ls_accuracy ],
        Parameter.cp_rp    : [ parallel_cap_rp_accuracy, rp_from_cp_accuracy ],
        Parameter.lp_rp    : [ parallel_ind_rp_accuracy, rp_from_lp_accuracy ],
    }

# the boundary belongs to the smallest multiplier
    _TEMPERATURE_RANGE_RULES: list[RegionRule] = [
        RegionRule(TemperatureRange.RANGE_1, 
                  lambda t: 0 <= t <= 8),
        RegionRule(TemperatureRange.RANGE_2,
                  lambda t: 8 < t <= 18),
        RegionRule(TemperatureRange.RANGE_3,
                  lambda t: 18 < t <= 28),
        RegionRule(TemperatureRange.RANGE_4,
                  lambda t: 28 < t <= 38),
        RegionRule(TemperatureRange.RANGE_5,
                  lambda t: 38 < t <= 48),
        RegionRule(TemperatureRange.RANGE_6,
                  lambda t: 48 < t <= 55),
        ]

    _OSCILLATOR_LEVEL_RULES: list[RegionRule] = [
        RegionRule(OscillatorLevel.lt_one, 
                  lambda v: v <= 1 ),
        RegionRule(OscillatorLevel.gt_one,
                  lambda v: v > 1 ),
       ]


    # --- temperature table ---
    _KT_TABLE: dict[TemperatureRange, float] = {
        TemperatureRange.RANGE_1: 3,  # fill from datasheet
        TemperatureRange.RANGE_2: 2,
        TemperatureRange.RANGE_3: 1,
        TemperatureRange.RANGE_4: 2,
        TemperatureRange.RANGE_5: 3,
        TemperatureRange.RANGE_6: 4,
    }

    # --- frequency rules table ---
    _FREQUENCY_RANGE_RULES: list[RegionRule] = [
        RegionRule(
            region      = FrequencyRange.R1,
            condition   = lambda f: 75e3 <= f <= 200e3),
        RegionRule(
            region      = FrequencyRange.R2, 
            condition   = lambda f: 200e3 < f <= 3e6),
        RegionRule(
            region      = FrequencyRange.R3, 
            condition   = lambda f: 3e6 < f <= 5e6),
        RegionRule(
            region      = FrequencyRange.R4, 
            condition   = lambda f: 5e6 < f <= 30e6),
    ]

    # --- NI factor table ---
    _NI_TABLE: dict[FrequencyRange, list[float]] = {
        FrequencyRange.R1: [0.15, 0.15],    # fill from datasheet
        FrequencyRange.R2: [0.08, 0.15],
        FrequencyRange.R3: [0.15, 0.38],
        FrequencyRange.R4: [0.30, 0.38],
    }


    # --- Region rules ---
    # Axis-aligned boundaries expressed as lambda conditions.
    # Order matters — first match wins, so order from most to least specific.
    _REGION_RULES: list[RegionRule] = [
        RegionRule(
            region      = Region.A1,
            condition   = lambda z, f: 75e3 <= f <= 30e6 and 10e-3 <= z < 50
            ),
        RegionRule(
            region      = Region.A2,
            condition   = lambda z, f: 75e3 <= f <= 30e6 and 50 <= z < 500
            ),
        # for this region i made a little calculation for estimating the non labeled frequency bar by intersecting equi-capacitance and equi-inductance lines 
        # f = (1 /2pi) (1 / sqrt(L C) = 5.0329 MHz with C=10e-12 and L = 100e-6
        RegionRule(
            region      = Region.A3,
            condition   = lambda z, f: 75e3 <= f < 5e6 and 500 <= z < 5e3
            ),
        RegionRule(
            region      = Region.A4,
            condition   = lambda z, f: 5e6 <= f <=30e6  and 500 <= z < 5e3
            ),
        RegionRule(
            region      = Region.A5,
            condition   = lambda z, f: 75e3 <= f < 1e6 and 5e3 <= z < 50e3
            ),
        RegionRule(
            region      = Region.A6,
            condition   = lambda z, f: 1e6 <= f < 10e6 and 5e3 <= z <= 1e6
            ),
        RegionRule(
            region      = Region.A7,
            condition   = lambda z, f: 10e6 <= f < 30e6 and 5e3 <= z <= 1e6
            ), 
        RegionRule(
            region      = Region.A8,
            condition   = lambda z, f: 75e3 <= f <= 1e6 and 50e3 <= z <= 10e6
            ),
        # Not specified area
        RegionRule(
            region      = Region.UNDEFINED,
            condition   = lambda z, f: True #1e6 < f <= 30e6 and 1e6 < z <= 10e6
            ),

    ]

    # --- Equation table ---
    # Maps Region → formula as a lambda.
    # Each lambda receives (impedance, frequency) and returns float.
    _EQUATION_TABLE: dict[tuple[Region, OscillatorLevel], Callable[[float, float, list[float], float, float], float]] = {
        (Region.A1, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: ni[0] + 3 * ( f / 30 ) ** 2 + ( 50 / z ) * ( 0.02 + ( f / 30 ) * 0.1 ) * ki * kosc, 
        (Region.A2, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: ni[0] + 3 * ( f / 30 ) ** 2 + ( z / 50 ) * ( 0.02 + ( f / 30 ) * 0.05 ) * ki * kosc,
        (Region.A3, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: ni[0] + 0.1 * ( f / 5 ) ** 2 + ( z / 500 ) * ( 0.02 + ( f / 30 ) * 0.05 ) * ki * kosc,
        (Region.A4, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: 0.3 + 0.3 * ( f / 30 ) ** 2 + ( z / 500 ) * ( 0.05 + ( f / 30 ) * 0.1 ) * ki * kosc,
        (Region.A5, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: 0.18 + 0.02 * ( z / 5e3 ) * ki * kosc,
        (Region.A6, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: 0.18 + 0.3 * ( f / 30 ) ** 2 + ( z / 5e3 ) * ( 0.02 + ( f / 10 ) * 0.03 ) * ki * kosc,
        (Region.A7, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: 0.5 + 0.3 * ( f / 30 ) ** 2 + ( z / 5e3 ) * ( f / 30 ) * 0.2 * ki * kosc,
        (Region.A8, OscillatorLevel.lt_one): lambda z, f, ni, ki, kosc: 0.18 + ( z / 50e3 ) * 0.03 * ki * kosc,
        (Region.A1, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: ni[1] + 0.3 * ( f / 30 ) ** 2 + ( 100 / z ) * ( 0.02 + ( f / 30 ) * 0.1 ) * ki, 
        (Region.A2, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: ni[1] + 0.3 * ( f / 30 ) ** 2 + ( z / 100 ) * ( 0.02 + ( f / 30 ) * 0.05 ) * ki,
        (Region.A3, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: 0.18 +  0.1 * ( f / 5 ) ** 2 + ( z / 1e3 ) * ( 0.02 + ( f / 30 ) * 0.05 ) * ki,
        (Region.A4, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: 0.3 +  0.3 * ( f / 30 ) ** 2 + ( z / 1e3 ) * ( 0.05 + ( f / 30 ) * 0.1 ) * ki,
        (Region.A5, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: 0.18 + ( z / 10e3 ) * 0.02 * ki,
        (Region.A6, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: 0.18 +  0.3 * ( f / 30 ) ** 2 + ( z / 10e3 ) * ( 0.02 + ( f / 10 ) * 0.03 ) * ki,
        (Region.A7, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: 0.5 +  0.3 * ( f / 30 ) ** 2 + ( z / 10e3 ) * ( f / 10 ) * 0.2 * ki,
        (Region.A8, OscillatorLevel.gt_one): lambda z, f, ni, ki, kosc: 0.18 + ( z / 10e3 ) * 0.03 * ki,
    }

    # --- Equation string table ---
    # Parallel to _EQUATION_TABLE. Each entry is a string template with
    # named placeholders matching the substitution context produced by
    # ExpressionPrinter._substitution_context(). Used only for display;
    # the numeric pipeline never reads these.
    # Placeholder units: {f} is in MHz (same as the lambda receives),
    # {z} is in Ohms, {ni0}/{ni1} are the ni list elements.
    _EQUATION_STR_TABLE: dict[tuple, str] = {
        (Region.A1, OscillatorLevel.lt_one):
            "{ni0} + 3 * ({f}/30)**2 + (50/{z}) * (0.02 + ({f}/30) * 0.1) * {ki} * {kosc}",
        (Region.A2, OscillatorLevel.lt_one):
            "{ni0} + 3 * ({f}/30)**2 + ({z}/50) * (0.02 + ({f}/30) * 0.05) * {ki} * {kosc}",
        (Region.A3, OscillatorLevel.lt_one):
            "{ni0} + 0.1 * ({f}/5)**2 + ({z}/500) * (0.02 + ({f}/30) * 0.05) * {ki} * {kosc}",
        (Region.A4, OscillatorLevel.lt_one):
            "0.3 + 0.3 * ({f}/30)**2 + ({z}/500) * (0.05 + ({f}/30) * 0.1) * {ki} * {kosc}",
        (Region.A5, OscillatorLevel.lt_one):
            "0.18 + 0.02 * ({z}/5000) * {ki} * {kosc}",
        (Region.A6, OscillatorLevel.lt_one):
            "0.18 + 0.3 * ({f}/30)**2 + ({z}/5000) * (0.02 + ({f}/10) * 0.03) * {ki} * {kosc}",
        (Region.A7, OscillatorLevel.lt_one):
            "0.5 + 0.3 * ({f}/30)**2 + ({z}/5000) * ({f}/30) * 0.2 * {ki} * {kosc}",
        (Region.A8, OscillatorLevel.lt_one):
            "0.18 + ({z}/50000) * 0.03 * {ki} * {kosc}",
        (Region.A1, OscillatorLevel.gt_one):
            "{ni1} + 0.3 * ({f}/30)**2 + (100/{z}) * (0.02 + ({f}/30) * 0.1) * {ki}",
        (Region.A2, OscillatorLevel.gt_one):
            "{ni1} + 0.3 * ({f}/30)**2 + ({z}/100) * (0.02 + ({f}/30) * 0.05) * {ki}",
        (Region.A3, OscillatorLevel.gt_one):
            "0.18 + 0.1 * ({f}/5)**2 + ({z}/1000) * (0.02 + ({f}/30) * 0.05) * {ki}",
        (Region.A4, OscillatorLevel.gt_one):
            "0.3 + 0.3 * ({f}/30)**2 + ({z}/1000) * (0.05 + ({f}/30) * 0.1) * {ki}",
        (Region.A5, OscillatorLevel.gt_one):
            "0.18 + ({z}/10000) * 0.02 * {ki}",
        (Region.A6, OscillatorLevel.gt_one):
            "0.18 + 0.3 * ({f}/30)**2 + ({z}/10000) * (0.02 + ({f}/10) * 0.03) * {ki}",
        (Region.A7, OscillatorLevel.gt_one):
            "0.5 + 0.3 * ({f}/30)**2 + ({z}/10000) * ({f}/10) * 0.2 * {ki}",
        (Region.A8, OscillatorLevel.gt_one):
            "0.18 + ({z}/10000) * 0.03 * {ki}",
    }

    # --- Special parameter string table ---
    # String templates for the secondary uncertainty (u_2): D, Q, phase, Rs.
    # These are the formulas for the UPPER bound (positive value).
    # Keys match the parameter dispatch in _UNCERTAINITY_CALC (fn2 column).
    # {ae}   → self.ae (Ae result)
    # {dx}   → self.measured_2 (secondary measurement: D, Q, Rs, or phase value)
    # {f_hz} → self.frequency in Hz (used in Rs formula)
    # {c1}   → self.measured_1 (primary value, e.g. capacitance for cs_rs)
    # pi/sqrt are available as Python identifiers in the eval context.
    _SPECIAL_STR_TABLE: dict[Parameter, str] = {
        Parameter.z_ph:  "180 * {ae} / (pi * 100)",
        Parameter.cs_d:  "{ae} / 100",
        Parameter.cp_d:  "{ae} / 100",
        Parameter.ls_d:  "{ae} / 100",
        Parameter.lp_d:  "{ae} / 100",
        Parameter.cs_q:  "({ae} / 100) * {dx}**2 / (1 - {dx} * ({ae} / 100))",
        Parameter.cp_q:  "({ae} / 100) * {dx}**2 / (1 - {dx} * ({ae} / 100))",
        Parameter.ls_q:  "({ae} / 100) * {dx}**2 / (1 - {dx} * ({ae} / 100))",
        Parameter.lp_q:  "({ae} / 100) * {dx}**2 / (1 - {dx} * ({ae} / 100))",
    }

    # Lower-bound templates for parameters whose u_2 bounds are NOT symmetric.
    # All other parameters have lower = -upper and use ± in the expression printer.
    _SPECIAL_STR_TABLE_LOWER: dict[Parameter, str] = {
        Parameter.cs_q: "-({ae} / 100) * {dx}**2 / (1 + {dx} * ({ae} / 100))",
        Parameter.cp_q: "-({ae} / 100) * {dx}**2 / (1 + {dx} * ({ae} / 100))",
        Parameter.ls_q: "-({ae} / 100) * {dx}**2 / (1 + {dx} * ({ae} / 100))",
        Parameter.lp_q: "-({ae} / 100) * {dx}**2 / (1 + {dx} * ({ae} / 100))",
    }

    # --- Special parameter labels ---
    # Maps each parameter to the label used in the expression printer output.
    _SPECIAL_LABELS: dict[Parameter, str] = {
        Parameter.z_ph:  "A_PH",
        Parameter.cs_d:  "A_D",  Parameter.cp_d: "A_D",
        Parameter.ls_d:  "A_D",  Parameter.lp_d: "A_D",
        Parameter.cs_q:  "A_Q",  Parameter.cp_q: "A_Q",
        Parameter.ls_q:  "A_Q",  Parameter.lp_q: "A_Q",
        Parameter.cs_rs: "A_RS",
        Parameter.ls_rs: "A_RS",
        Parameter.cp_rp: "A_RP",
        Parameter.lp_rp: "A_RP",
    }

    # --- Kosc factor table ---
    _KOSC_TABLE: dict[Region, Callable[float, float]] = {
    # Vosc is the oscilattor level in mV
    # Rounded to the closest upper integer 
        Region.A1: lambda Vosc: ceil( 20 / ( Vosc * 1e3 )),
        Region.A2: lambda Vosc: ceil( 20 / ( Vosc * 1e3 )),
        Region.A3: lambda Vosc: ceil( 40 / ( Vosc * 1e3)),
        Region.A4: lambda Vosc: ceil( 200 / ( Vosc * 1e3)),
        Region.A5: lambda Vosc: ceil( 500 / ( Vosc * 1e3)),
        Region.A6: lambda Vosc: ceil( 200 / ( Vosc * 1e3)),
        Region.A7: lambda Vosc: ceil( 500 / ( Vosc * 1e3)),
        Region.A8: lambda Vosc: ceil( 200 / ( Vosc * 1e3)),
    }

    # --- Ki factor table ---
    _KI_TABLE: dict[IntegrationTime, float] = {
         IntegrationTime.SHORT : 1,
         IntegrationTime.MED   : 1,
         IntegrationTime.LONG  : 2,
    }
                          
    # --- Ki factor table ---
    _AC_TABLE: dict[CableLength, float] = {
        CableLength.ZERO   :   0,
        CableLength.ONE    :   1,
        CableLength.TWO    :   2
    }


    # --- Special parameter dispatch ---
    # Populated in __init__ after self is available.
    # Maps Parameter → bound method.

    # -----------------------------------------------------------------------
    # Construction
    # -----------------------------------------------------------------------

    def __init__(
        self,
        model:             Model,
        parameter:         Parameter,
        cable_length:      CableLength,
        integration_time:  IntegrationTime,
        temperature:       TemperatureRange,
        frequency:         float,
        oscillator_level:  float,
        measured_1:        float,
        measured_2:        float,
    ):
        # --- Store inputs ---
        self.model             = model
        self.parameter         = parameter
        self.cable_length      = cable_length
        self.integration_time  = integration_time
        self.temperature       = temperature
        self.frequency         = frequency
        self.oscillator_level  = oscillator_level
        self.measured_1        = measured_1
        self.measured_2        = measured_2

        # --- Pipeline outputs (populated by _run_pipeline) ---
        self.impedance:     float        = self._estimate_impedance()
        self.region:        Region       = None
        self.freq_range:    Region       = None
        self.equation:      Callable     = None
        self.ki:            float        = 0.0
        self.osc_lvl_range: float        = 0.0
        self.kosc:          float        = 0.0
        self.ni:            float        = 0.0
        self.ac:            float        = 0.0
        self.kt:            float        = 0.0
        self.ae:            float        = 0.0
        self.u_1:           list[float]  = [0.0, 0.0]
        self.u_2:           list[float]  = [0.0, 0.0]



        # --- Run full pipeline ---
        self._run_pipeline()

    @classmethod
    def from_panel(cls, values: dict) -> AccuracyCalculator:
        required = {
            "model", "parameter", "cable_length", "integration_time",
            "frequency", "oscillator_level", "temperature", "value_1", "value_2",
        }
        missing = required - values.keys()
        if missing:
            raise ValueError(
                f"[AccuracyCalculator.from_panel] "
                f"missing required keys: {sorted(missing)!r}"
            )
        return cls(
            model             = values["model"],
            parameter         = values["parameter"],
            cable_length      = values["cable_length"],
            integration_time  = values["integration_time"],
            temperature       = values["temperature"],
            frequency         = values["frequency"],
            oscillator_level  = values["oscillator_level"],
            measured_1        = values["value_1"],
            measured_2        = values["value_2"],
        )

    # -----------------------------------------------------------------------
    # Pipeline coordinator
    # -----------------------------------------------------------------------

    def _run_pipeline(self) -> None:
        # --- Runs each step in dependency order ---
        # Each method reads self attributes set by previous steps.
        # Nothing is returned — results are stored as self attributes.
        self.impedance     = self._estimate_impedance()
        self.osc_lvl_range  = self._assign_osc_lvl_range()
        self.region         = self._accuracy_chart()
        self.ki             = self._assign_ki()
        self.kosc           = self._assign_kosc()
        self.freq_range     = self._assign_freq_range()
        self.temp_range     = self._assign_temp_range()
        self.ni             = self._assign_ni()
        self.ac             = self._assign_ac()
        self.kt             = self._assign_kt()
        self.equation       = self._assign_equation()
        self.ae             = self._accuracy_factor()
        self.u_1, self.u_2  = self._uncertainity_estimation()

    # -----------------------------------------------------------------------
    # Pipeline steps
    # -----------------------------------------------------------------------

    def _estimate_impedance(self) -> float:
        fn = self._IMPEDANCE_CALC[self.parameter]
        return fn(self.measured_1, self.frequency, self.measured_2)

    def _accuracy_chart(self) -> Region:
        # --- Iterates region rules, returns first match ---
        # No nested if/else — the rule list IS the chart logic.
        for rule in self._REGION_RULES:
            if rule.condition(self.impedance, self.frequency):
                return rule.region
        raise ValueError(
            f"No region found for Z={self.impedance}, f={self.frequency}"
        )

    def _assign_equation(self) -> Callable[[float, float], float]:
        # --- Looks up the formula for the current region ---
        key = (self.region, self.osc_lvl_range)
        fn  = self._EQUATION_TABLE.get(key)      # .get() returns None if missing instead of crashing
        if fn is None:
            return None                           # signals undefined combination
        return fn
        #return fn(self.z, self.f, self.ni, self.ki, self.kosc)

    def _assign_ki(self) -> float:
        result = self._KI_TABLE.get(self.integration_time)
        if result is None:
            raise KeyError(
                f"[AccuracyCalculator._assign_ki] "
                f"key {self.integration_time!r} not found in _KI_TABLE"
            )
        return result

    def _assign_osc_lvl_range(self) -> float:
        # --- Looks up Kosc from table in function level ---
        for rule in self._OSCILLATOR_LEVEL_RULES:
            if rule.condition(self.oscillator_level):
                return rule.region
        raise ValueError(
            f"No frequency range found for f={self.frequency}"
        )
        
    def _assign_kosc(self) -> float:
        fn = self._KOSC_TABLE.get(self.region)
        if fn is None:
            return 1
        return fn(self.oscillator_level) if self.osc_lvl_range == OscillatorLevel.lt_one else 1

    def _assign_freq_range(self) -> Region:
        # --- Iterates region rules, returns first match ---
        # No nested if/else — the rule list IS the chart logic.
        for rule in self._FREQUENCY_RANGE_RULES:
            if rule.condition(self.frequency):
                return rule.region
        raise ValueError(
            f"No frequency range found for f={self.frequency}"
        )

    def _assign_temp_range(self) -> Region:
        # --- Iterates region rules, returns first match ---
        # No nested if/else — the rule list IS the chart logic.
        for rule in self._TEMPERATURE_RANGE_RULES:
            if rule.condition(self.temperature):
                return rule.region
        raise ValueError(
            f"No temperature range found for t={self.temperature}"
        )

    def _assign_ni(self) -> float:
        result = self._NI_TABLE.get(self.freq_range)
        if result is None:
            raise KeyError(
                f"[AccuracyCalculator._assign_ni] "
                f"key {self.freq_range!r} not found in _NI_TABLE"
            )
        return result

    def _assign_ac(self) -> float:
        ac_val = self._AC_TABLE.get(self.cable_length)
        if ac_val is None:
            raise KeyError(
                f"[AccuracyCalculator._assign_ac] "
                f"key {self.cable_length!r} not found in _AC_TABLE"
            )
        if self.impedance > 5e-3:
            aco = ac_val * self.impedance * self.frequency * 1e-6 / 1e3
        else:
            aco = 0
        return 0 if ac_val == 0 else self.frequency * 1e-6 / 15 + aco

    def _assign_kt(self) -> float:
        result = self._KT_TABLE.get(self.temp_range)
        if result is None:
            raise KeyError(
                f"[AccuracyCalculator._assign_kt] "
                f"key {self.temp_range!r} not found in _KT_TABLE"
            )
        return result

    def _accuracy_factor(self) -> float:
        if self.impedance == 0:
            raise ZeroDivisionError(
                f"[AccuracyCalculator._accuracy_factor] impedance is zero"
            )
        if self.equation is None or self.region == Region.UNDEFINED:
            return float('nan')
        an = self.equation(self.impedance, self.frequency * 1e-6, self.ni, self.ki, self.kosc)
        an = ceil(an * 10) / 10
        result = (an + self.ac) * self.kt
        if not (-999.999 <= result <= 999.999):
            raise ValueError(
                f"[AccuracyCalculator._accuracy_factor] "
                f"result {result!r} is outside valid bounds [-999.999, 999.999]"
            )
        return result

    def _uncertainity_estimation(self) ->float:
        fn1, fn2 = self._UNCERTAINITY_CALC[self.parameter]
        return fn1(self.measured_1, self.measured_2, self.frequency, self.ae), fn2(self.measured_1, self.measured_2, self.frequency, self.ae)


    # -----------------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------------

    def summary(self) -> dict:
        return {
            "model":            self.model.value,
            "parameter":        self.parameter.value,
            "frequency":        self.frequency,
            "impedance":        self.impedance,
            "region":           self.region,
            "osc_lvl":          self.osc_lvl_range,
            "ki":               self.ki,
            "kosc":             self.kosc,
            "ni":               self.ni,
            "ac":               self.ac,
            "kt":               self.kt,
            "ae":               self.ae,
            "u1":               self.u_1,
            "u2":               self.u_2,
        }

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="LCR Accuracy Calculator")
    parser.add_argument("--model",            default="original")
    parser.add_argument("--parameter",        default="z_ph")
    parser.add_argument("--cable_length",     default="ZERO")
    parser.add_argument("--integration_time", default="SHORT")
    parser.add_argument("--frequency",        type=float, default=1e6)
    parser.add_argument("--oscillator_level", type=float, default=0.5)
    parser.add_argument("--temperature",      type=float, default=23.0)
    parser.add_argument("--value_1",          type=float, default=100.0)
    parser.add_argument("--value_2",          type=float, default=0.0)
    # --verbose prints the substituted expression via ExpressionPrinter
    # in addition to the numeric summary, useful for manual verification.
    parser.add_argument("--verbose",          action="store_true")
    args = parser.parse_args()

    # --- Resolve enum arguments from string names ---
    calc = AccuracyCalculator(
        model             = Model[args.model],
        parameter         = Parameter[args.parameter],
        cable_length      = CableLength[args.cable_length],
        integration_time  = IntegrationTime[args.integration_time],
        frequency         = args.frequency,
        oscillator_level  = args.oscillator_level,
        temperature       = args.temperature,
        measured_1        = args.value_1,
        measured_2        = args.value_2,
    )

    import json
    print(json.dumps(calc.summary(), indent=2, default=str))

    if args.verbose:
        from accuracy.expression_printer import ExpressionPrinter
        printer = ExpressionPrinter(calc)
        print(printer.print_all())

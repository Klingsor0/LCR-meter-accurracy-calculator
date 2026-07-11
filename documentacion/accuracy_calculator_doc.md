---
title: "Agilent 4285A Accuracy Calculator — Technical Documentation"
author: "Edgar Ivan Hinojosa Saldaña"
date: "2026"
geometry: margin=2.5cm
fontsize: 11pt
header-includes:
  - \usepackage{float}
fig-pos: 'H'
---

# 1. Program Logic

## 1.1 Overview

The calculator takes a set of instrument settings and a measured DUT value, then
produces the accuracy bounds $[\,-u,\,+u\,]$ (in %) for each displayed quantity.
The computation is a fixed linear pipeline of six steps:

1. **Impedance estimation** — convert the raw measurement (e.g. $C_s$, $L_p$) into
   an equivalent impedance $|Z|$ used to locate the accuracy region.
2. **Region assignment** — look up which accuracy region (A1–A8) the operating
   point $(|Z|, f)$ falls into.
3. **Correction factor resolution** — resolve $K_i$, $K_{osc}$, $N_i$, $A_c$, $K_t$
   from their respective tables.
4. **Base accuracy ($A_n$)** — evaluate the formula for the active region.
5. **Effective accuracy ($A_e$)** — combine $A_n$ with the additive and temperature
   correction: $A_e = (A_n + A_c) \cdot K_t$.
6. **Uncertainty bounds** — apply the parameter-specific formula to convert $A_e$
   into bounds on each displayed quantity.

The Python class `AccuracyCalculator` implements these steps in `_run_pipeline()`,
calling one private method per step and storing the result as an instance attribute.
No step reads the output of a later step, so the call order is the only coupling.

```python
def _run_pipeline(self) -> None:
    self.impedance     = self._estimate_impedance()
    self.osc_lvl_range = self._assign_osc_lvl_range()
    self.region        = self._accuracy_chart()
    self.ki            = self._assign_ki()
    self.kosc          = self._assign_kosc()
    self.freq_range    = self._assign_freq_range()
    self.temp_range    = self._assign_temp_range()
    self.ni            = self._assign_ni()
    self.ac            = self._assign_ac()
    self.kt            = self._assign_kt()
    self.equation      = self._assign_equation()
    self.ae            = self._accuracy_factor()
    self.u_1, self.u_2 = self._uncertainity_estimation()
```

---

## 1.2 The `RegionRule` dataclass

Every lookup that maps a continuous input value to a discrete category follows
the same pattern: a list of `RegionRule` objects is scanned in order and the
first one whose `condition` is satisfied is returned.

```python
@dataclass
class RegionRule:
    region:    Region
    condition: Callable[[float, float], bool]
```

`region` is any enum member (it is reused for `Region`, `TemperatureRange`,
`FrequencyRange`, and `OscillatorLevel`).
`condition` is a lambda that receives the relevant input values and returns
`True` when the rule matches.

The scanning loop is always the same one-liner:

```python
for rule in self._REGION_RULES:
    if rule.condition(self.impedance, self.frequency):
        return rule.region
```

**Why this matters:** adding or modifying a region never requires touching the
loop or any `if/elif` chain — only the list of rules changes.  The same
`RegionRule` type is reused verbatim for temperature, frequency sub-range, and
oscillator level, so the pattern is learned once and applied everywhere.

---

## 1.3 Dictionaries of lambdas instead of `if/elif` chains

A recurring design choice in the calculator is to replace branching logic with
a dictionary whose keys are enum members and whose values are callable objects
(usually lambdas).  This keeps each formula physically close to its label,
makes the set of cases immediately visible, and means that calling code never
needs updating when a new case is added.

### Example — `_IMPEDANCE_CALC`

Rather than:

```python
if parameter == Parameter.cs_d:
    impedance = 1 / (2 * pi * f * cs)
elif parameter == Parameter.cp_d:
    impedance = 1 / (2 * pi * f * cp * sqrt(1 + d**2))
elif ...
```

the calculator holds:

```python
_IMPEDANCE_CALC: dict[Parameter, Callable] = {
    Parameter.cs_d  : lambda x, f, d:  sqrt(1 + d**2) / (2 * pi * f * x),
    Parameter.cp_d  : lambda x, f, d:  1 / ((2 * pi * f * x) * sqrt(1 + d**2)),
    Parameter.ls_q  : lambda x, f, q:  2 * pi * f * x * sqrt(1 + (1/q)**2),
    Parameter.lp_q  : lambda x, f, q:  2 * pi * f * x * q / sqrt(1 + q**2),
    # ... one entry per parameter
}
```

and the dispatch is a single lookup:

```python
def _estimate_impedance(self) -> float:
    fn = self._IMPEDANCE_CALC[self.parameter]
    return fn(self.measured_1, self.frequency, self.measured_2)
```

The same pattern appears in `_UNCERTAINITY_CALC` (maps each parameter to its
pair of accuracy bound functions), `_KI_TABLE`, `_KT_TABLE`, `_KOSC_TABLE`,
and `_SPECIAL_STR_TABLE`.

---

## 1.4 The accuracy region table — `_REGION_RULES`

The accuracy chart in the Agilent 4285A datasheet partitions the
$(|Z|,\,f)$ plane into eight named regions A1–A8 plus an undefined area.
The calculator encodes this as an ordered list of `RegionRule` objects.
Order matters: the first matching rule wins, so more specific conditions
are placed before more general ones.

```python
_REGION_RULES: list[RegionRule] = [
    RegionRule(
        region    = Region.A1,
        condition = lambda z, f: 75e3 <= f <= 30e6 and 10e-3 <= z < 50
    ),
    RegionRule(
        region    = Region.A2,
        condition = lambda z, f: 75e3 <= f <= 30e6 and 50 <= z < 500
    ),
    RegionRule(
        region    = Region.A3,
        condition = lambda z, f: 75e3 <= f < 5e6   and 500 <= z < 5e3
    ),
    RegionRule(
        region    = Region.A4,
        condition = lambda z, f: 5e6 <= f <= 30e6  and 500 <= z < 5e3
    ),
    RegionRule(
        region    = Region.A5,
        condition = lambda z, f: 75e3 <= f < 1e6   and 5e3 <= z < 50e3
    ),
    RegionRule(
        region    = Region.A6,
        condition = lambda z, f: 1e6 <= f < 10e6   and 5e3 <= z <= 1e6
    ),
    RegionRule(
        region    = Region.A7,
        condition = lambda z, f: 10e6 <= f < 30e6  and 5e3 <= z <= 1e6
    ),
    RegionRule(
        region    = Region.A8,
        condition = lambda z, f: 75e3 <= f <= 1e6  and 50e3 <= z <= 10e6
    ),
    RegionRule(
        region    = Region.UNDEFINED,
        condition = lambda z, f: True               # catch-all
    ),
]
```

The boundary between A3 and A4 at $f = 5\,\text{MHz}$ was estimated by
intersecting the equi-capacitance line ($C = 10\,\text{pF}$) and the
equi-inductance line ($L = 100\,\mu\text{H}$), which gives
$f = 1/(2\pi\sqrt{LC}) \approx 5.03\,\text{MHz}$.

---

## 1.5 The base accuracy formula table — `_EQUATION_TABLE`

Once the region and oscillator level range are known, the base accuracy $A_n$
(in %) is computed by a region-specific formula.  The table key is the pair
`(Region, OscillatorLevel)`; the value is a lambda receiving
$(|Z|,\, f_{\text{MHz}},\, N_i,\, K_i,\, K_{osc})$.

```python
_EQUATION_TABLE: dict[tuple[Region, OscillatorLevel], Callable] = {

    # --- Oscillator level <= 1 Vrms ---
    (Region.A1, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            ni[0] + 3*(f/30)**2 + (50/z)*(0.02 + (f/30)*0.1)*ki*kosc,

    (Region.A2, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            ni[0] + 3*(f/30)**2 + (z/50)*(0.02 + (f/30)*0.05)*ki*kosc,

    (Region.A3, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            ni[0] + 0.1*(f/5)**2 + (z/500)*(0.02 + (f/30)*0.05)*ki*kosc,

    (Region.A4, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            0.3 + 0.3*(f/30)**2 + (z/500)*(0.05 + (f/30)*0.1)*ki*kosc,

    (Region.A5, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            0.18 + 0.02*(z/5e3)*ki*kosc,

    (Region.A6, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            0.18 + 0.3*(f/30)**2 + (z/5e3)*(0.02 + (f/10)*0.03)*ki*kosc,

    (Region.A7, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            0.5 + 0.3*(f/30)**2 + (z/5e3)*(f/30)*0.2*ki*kosc,

    (Region.A8, OscillatorLevel.lt_one):
        lambda z, f, ni, ki, kosc:
            0.18 + (z/50e3)*0.03*ki*kosc,

    # --- Oscillator level > 1 Vrms ---
    (Region.A1, OscillatorLevel.gt_one):
        lambda z, f, ni, ki, kosc:
            ni[1] + 0.3*(f/30)**2 + (100/z)*(0.02 + (f/30)*0.1)*ki,

    # ... (one entry per region × oscillator level combination)
}
```

The lookup and evaluation are separated so that `_assign_equation()` can
return `None` for a missing key (undefined combination → `nan` propagation)
without raising an exception:

```python
def _assign_equation(self):
    key = (self.region, self.osc_lvl_range)
    fn  = self._EQUATION_TABLE.get(key)   # None if not found
    return fn                              # caller checks for None

def _accuracy_factor(self) -> float:
    if self.equation is None:
        return float('nan')               # undefined combination
    an = ceil(self.equation(
            self.impedance, self.frequency * 1e-6,
            self.ni, self.ki, self.kosc) * 10) / 10
    return (an + self.ac) * self.kt
```

`nan` is a valid defined output — it means the operating point is outside the
area covered by the datasheet accuracy chart, not a program error.

---

# 2. Impedance Formulas and Accuracy Bounds

The formulas in this section are derived from the equivalent circuit models for
series and parallel components.  The theoretical background is covered in depth
in:

> Keysight Technologies, *Impedance Measurement Handbook — A Guide to
> Measurement Technology and Techniques*, 6th Edition.
<!-- > Available at `documentacion/Keysight-Technologies-impedance-measurement-handbook.pdf`. -->

The instrument measures a complex impedance $\hat{Z} = R + jX$ and resolves it
into one of several component representations depending on the selected
**Parameter** mode.  The equivalent impedance magnitude $|Z|$ derived from each
mode is what the accuracy chart uses to assign a region.

---

## 2.1 Impedance estimation per parameter

Each measurement mode converts the displayed component value into an equivalent
impedance magnitude $|Z|$ (Ω).  This is the value that the accuracy chart uses
to assign a region — it is not the displayed measurement itself.

The table below shows the mathematical formula alongside the exact line of code
in `_IMPEDANCE_CALC` so the reader can verify that the implementation matches
the theory.  Arguments: `x` = primary value ($C$, $L$, or $Z$); `f` = frequency
in Hz; third argument = secondary value ($D$, $Q$, $R_s$, or $\varphi$).

| Parameter | Mathematical formula | Code (`lambda x, f, ...`) |
|-----------|----------------------|---------------------------|
| Z–Ph      | $\|Z\| = Z$ | `lambda x, f, ph: x` |
| Cs–D      | $\dfrac{\sqrt{1+D^2}}{2\pi f C_s}$ | `lambda x, f, d: sqrt(1+d**2) / (2*pi*f*x)` |
| Cp–D      | $\dfrac{1}{2\pi f C_p\sqrt{1+D^2}}$ | `lambda x, f, d: 1 / ((2*pi*f*x) * sqrt(1+d**2))` |
| Cs–Q      | $\dfrac{\sqrt{1+(1/Q)^2}}{2\pi f C_s}$ | `lambda x, f, q: sqrt(1+(1/q)**2) / (2*pi*f*x)` |
| Cp–Q      | $\dfrac{1}{2\pi f C_p\sqrt{1+(1/Q)^2}}$ | `lambda x, f, q: 1 / ((2*pi*f*x) * sqrt(1+(1/q)**2))` |
| Ls–D      | $2\pi f L_s\sqrt{1+D^2}$ | `lambda x, f, d: 2*pi*f*x * sqrt(1+d**2)` |
| Lp–D      | $\dfrac{2\pi f L_p}{\sqrt{1+D^2}}$ | `lambda x, f, d: 2*pi*f*x / sqrt(1+d**2)` |
| Ls–Q      | $2\pi f L_s\sqrt{1+(1/Q)^2}$ | `lambda x, f, q: 2*pi*f*x * sqrt(1+(1/q)**2)` |
| Lp–Q      | $\dfrac{2\pi f L_p\cdot Q}{\sqrt{1+Q^2}}$ | `lambda x, f, q: 2*pi*f*x*q / sqrt(1+q**2)` |
| Cs–Rs     | $\sqrt{X_s^2+R_s^2}$ | `lambda x, f, rs: sqrt((1/(2*pi*f*x))**2 + rs**2)` |
| Ls–Rs     | $\sqrt{X_s^2+R_s^2}$ | `lambda x, f, rs: sqrt((2*pi*f*x)**2 + rs**2)` |
| Cp–Rp     | $\dfrac{1}{\sqrt{(1/R_p)^2+(\omega C_p)^2}}$ | `lambda x, f, rp: 1 / sqrt((1/rp)**2 + (2*pi*f*x)**2)` |
| Lp–Rp     | $\dfrac{1}{\sqrt{(1/R_p)^2+(1/(\omega L_p))^2}}$ | `lambda x, f, rp: 1 / sqrt((1/rp)**2 + (1/(2*pi*f*x))**2)` |

**Series D/Q models** ($C_s$–$D$, $C_s$–$Q$, $L_s$–$D$, $L_s$–$Q$) use the exact formula
$|Z| = |X_s|\sqrt{1+D^2}$, derived from $Z = R_s + jX_s$ where $D = R_s/|X_s|$.

**Series R models** ($C_s$–$R_s$, $L_s$–$R_s$) compute $|Z| = \sqrt{X_s^2 + R_s^2}$
directly from both components without approximation.

**Parallel D/Q models** ($C_p$, $L_p$) use $|Z| = |X_p|/\sqrt{1+D^2}$, derived from
the parallel admittance.  For $C_p$–$D$: $Y = \omega C_p(D+j)$, giving
$|Z| = 1/(\omega C_p\sqrt{1+D^2})$.  For $L_p$–$Q$: $|Z| = \omega L_p Q/\sqrt{1+Q^2}$.

**Parallel R models** ($C_p$–$R_p$, $L_p$–$R_p$) compute $|Z| = 1/|Y|$ where the
admittance has a real part $1/R_p$ and a susceptance $B$:
for $C_p$–$R_p$, $B = \omega C_p$; for $L_p$–$R_p$, $B = 1/(\omega L_p)$.

---

## 2.2 Accuracy regions

The $(|Z|,\,f)$ plane is divided into eight accuracy regions by the datasheet
chart.  Each region has its own $A_n$ formula.

| Region | Frequency range | Impedance range |
|--------|----------------|-----------------|
| A1 | 75 kHz – 30 MHz | 10 mΩ – 50 Ω |
| A2 | 75 kHz – 30 MHz | 50 Ω – 500 Ω |
| A3 | 75 kHz – 5 MHz  | 500 Ω – 5 kΩ |
| A4 | 5 MHz – 30 MHz  | 500 Ω – 5 kΩ |
| A5 | 75 kHz – 1 MHz  | 5 kΩ – 50 kΩ |
| A6 | 1 MHz – 10 MHz  | 5 kΩ – 1 MΩ |
| A7 | 10 MHz – 30 MHz | 5 kΩ – 1 MΩ |
| A8 | 75 kHz – 1 MHz  | 50 kΩ – 10 MΩ |

---

## 2.3 Correction factors

Before computing $A_n$ the calculator resolves five correction factors.

### Integration time factor $K_i$

Accounts for increased noise at shorter integration times.

| Integration time | $K_i$ |
|-----------------|--------|
| SHORT           | 1      |
| MED             | 1      |
| LONG            | 2      |

### Oscillator level factor $K_{osc}$

Accounts for signal-to-noise degradation when the test signal is smaller than
the reference level for the region.  Applied only when oscillator level
$\leq 1\,\text{Vrms}$; set to 1 otherwise.

$$K_{osc} = \left\lceil \frac{V_{ref}}{V_{osc}\,[\text{mV}]} \right\rceil$$

where $V_{ref}$ is region-dependent:

| Region | $V_{ref}$ (mV) |
|--------|----------------|
| A1, A2 | 20 |
| A3     | 40 |
| A4, A6, A8 | 200 |
| A5, A7 | 500 |

### Noise index $N_i$

A frequency-range-dependent noise floor term that appears as an additive
constant in the $A_n$ formula.  The table returns a two-element list
$[N_{i,0},\, N_{i,1}]$ for the two oscillator-level sub-cases.

| Frequency range | $N_{i,0}$ ($\leq$ 1 Vrms) | $N_{i,1}$ (> 1 Vrms) |
|----------------|----------------------|----------------------|
| R1: 75 kHz – 200 kHz | 0.15 | 0.15 |
| R2: 200 kHz – 3 MHz  | 0.08 | 0.15 |
| R3: 3 MHz – 5 MHz    | 0.15 | 0.38 |
| R4: 5 MHz – 30 MHz   | 0.30 | 0.38 |

### Cable length additive correction $A_c$

Accounts for residual errors from test cable.  For cable length $l > 0$:

$$A_c = \frac{f\,[\text{MHz}]}{15} + l \cdot \frac{|Z| \cdot f\,[\text{MHz}]}{10^3}
\qquad (|Z| > 5\,\text{m}\Omega)$$

| Cable length | $l$ |
|-------------|-----|
| 0 m | 0 |
| 1 m | 1 |
| 2 m | 2 |

For zero cable length $A_c = 0$.

### Temperature factor $K_t$

Scales all accuracy terms outside the reference temperature range 18–28 °C.

| Temperature range (°C) | $K_t$ |
|------------------------|--------|
| 0 – 8   | 3 |
| 8 – 18  | 2 |
| 18 – 28 | 1 |
| 28 – 38 | 2 |
| 38 – 48 | 3 |
| 48 – 55 | 4 |

---

## 2.4 Effective accuracy $A_e$

The base accuracy $A_n$ (%) is first rounded up to one decimal place, then
combined with the cable correction and temperature factor:

$$A_e = \bigl(\lceil A_n \cdot 10 \rceil / 10 + A_c\bigr) \cdot K_t$$

---

## 2.5 Base accuracy formulas $A_n$ per region

All formulas below are in percent (%).  $f$ is in **MHz**, $|Z|$ is in **Ω**.
Two sub-tables are given — one per oscillator level range.

### Oscillator level $\leq 1\,\text{Vrms}$

$$A_{n,\text{A1}} = N_{i,0} + 3\!\left(\frac{f}{30}\right)^{\!2} + \frac{50}{|Z|}\left(0.02 + \frac{f}{30}\cdot 0.1\right)K_i K_{osc}$$

$$A_{n,\text{A2}} = N_{i,0} + 3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{50}\left(0.02 + \frac{f}{30}\cdot 0.05\right)K_i K_{osc}$$

$$A_{n,\text{A3}} = N_{i,0} + 0.1\!\left(\frac{f}{5}\right)^{\!2} + \frac{|Z|}{500}\left(0.02 + \frac{f}{30}\cdot 0.05\right)K_i K_{osc}$$

$$A_{n,\text{A4}} = 0.3 + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{500}\left(0.05 + \frac{f}{30}\cdot 0.1\right)K_i K_{osc}$$

$$A_{n,\text{A5}} = 0.18 + 0.02\,\frac{|Z|}{5000}\,K_i K_{osc}$$

$$A_{n,\text{A6}} = 0.18 + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{5000}\left(0.02 + \frac{f}{10}\cdot 0.03\right)K_i K_{osc}$$

$$A_{n,\text{A7}} = 0.5 + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{5000}\cdot\frac{f}{30}\cdot 0.2\,K_i K_{osc}$$

$$A_{n,\text{A8}} = 0.18 + \frac{|Z|}{50000}\cdot 0.03\,K_i K_{osc}$$

### Oscillator level $> 1\,\text{Vrms}$

($K_{osc} = 1$ in this range; the reference impedance doubles in A1/A2.)

$$A_{n,\text{A1}} = N_{i,1} + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{100}{|Z|}\left(0.02 + \frac{f}{30}\cdot 0.1\right)K_i$$

$$A_{n,\text{A2}} = N_{i,1} + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{100}\left(0.02 + \frac{f}{30}\cdot 0.05\right)K_i$$

$$A_{n,\text{A3}} = 0.18 + 0.1\!\left(\frac{f}{5}\right)^{\!2} + \frac{|Z|}{1000}\left(0.02 + \frac{f}{30}\cdot 0.05\right)K_i$$

$$A_{n,\text{A4}} = 0.3 + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{1000}\left(0.05 + \frac{f}{30}\cdot 0.1\right)K_i$$

$$A_{n,\text{A5}} = 0.18 + \frac{|Z|}{10000}\cdot 0.02\,K_i$$

$$A_{n,\text{A6}} = 0.18 + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{10000}\left(0.02 + \frac{f}{10}\cdot 0.03\right)K_i$$

$$A_{n,\text{A7}} = 0.5 + 0.3\!\left(\frac{f}{30}\right)^{\!2} + \frac{|Z|}{10000}\cdot\frac{f}{10}\cdot 0.2\,K_i$$

$$A_{n,\text{A8}} = 0.18 + \frac{|Z|}{10000}\cdot 0.03\,K_i$$

---

## 2.6 Uncertainty bounds per parameter

$A_e$ is the impedance accuracy (%).  Each parameter mode converts it into
bounds on its two displayed quantities.

### Impedance — Z–Ph

$$u_Z = \pm A_e \%$$

$$u_\varphi = \pm \frac{180 \cdot A_e}{\pi \cdot 100} \quad \text{(degrees)}$$

### Series/parallel capacitance with D — Cs–D, Cp–D

$$u_C = \begin{cases} \pm A_e\% & D \leq 0.1 \\ \pm A_e\sqrt{1+D^2}\% & D > 0.1 \end{cases}$$

$$u_D = \begin{cases} \pm \dfrac{A_e}{100} & D \leq 0.1 \\[6pt] \pm \dfrac{A_e(1+D)}{100} & D > 0.1 \end{cases}$$

### Series/parallel capacitance with Q — Cs–Q, Cp–Q

$$u_C = \begin{cases} \pm A_e\% & Q \geq 10 \\ \pm A_e\sqrt{1+(1/Q)^2}\% & Q < 10 \end{cases}$$

The Q bounds are **asymmetric** because the propagation of a relative error
through $Q = 1/D$ introduces a bias.  Let $d_e$ be the D-error for $D = 1/Q$:

$$d_e = \begin{cases} A_e/100 & Q \geq 10 \\[4pt] A_e(1+1/Q)/100 & Q < 10 \end{cases}$$

$$u_{Q,\text{lower}} = -\frac{d_e \cdot Q^2}{1 + Q\,d_e}, \qquad
u_{Q,\text{upper}} = +\frac{d_e \cdot Q^2}{1 - Q\,d_e}$$

### Series/parallel inductance with D — Ls–D, Lp–D

$$u_L = \begin{cases} \pm A_e\% & D \leq 0.1 \\ \pm A_e\sqrt{1+D^2}\% & D > 0.1 \end{cases}$$

$$u_D = \begin{cases} \pm \dfrac{A_e}{100} & D \leq 0.1 \\[6pt] \pm \dfrac{A_e(1+D)}{100} & D > 0.1 \end{cases}$$

### Series/parallel inductance with Q — Ls–Q, Lp–Q

$$u_L = \begin{cases} \pm A_e\% & Q \geq 10 \\ \pm A_e\sqrt{1+(1/Q)^2}\% & Q < 10 \end{cases}$$

$$d_e = \begin{cases} A_e/100 & Q \geq 10 \\[4pt] A_e(1+1/Q)/100 & Q < 10 \end{cases}$$

$$u_{Q,\text{lower}} = -\frac{d_e \cdot Q^2}{1 + Q\,d_e}, \qquad
u_{Q,\text{upper}} = +\frac{d_e \cdot Q^2}{1 - Q\,d_e}$$

### Series capacitance with series resistance — Cs–Rs

Let $D = \xi = 2\pi f C_s R_s = R_s/X_s$ where $X_s = 1/(2\pi f C_s)$.

$$u_{C_s} = \begin{cases} \pm A_e\% & D \leq 0.1 \\ \pm A_e\sqrt{1+D^2}\% & D > 0.1 \end{cases}$$

$$d_e = \begin{cases} A_e/100 & D \leq 0.1 \\[4pt] A_e(1+D)/100 & D > 0.1 \end{cases}$$

$$u_{R_s} = \pm X_s \cdot d_e \quad (\Omega)$$

### Series inductance with series resistance — Ls–Rs

Let $D_L = R_s/(2\pi f L_s)$ and $X_s = 2\pi f L_s$.

$$u_{L_s} = \begin{cases} \pm A_e\% & D_L \leq 0.1 \\ \pm A_e\sqrt{1+D_L^2}\% & D_L > 0.1 \end{cases}$$

$$d_e = \begin{cases} A_e/100 & D_L \leq 0.1 \\[4pt] A_e(1+D_L)/100 & D_L > 0.1 \end{cases}$$

$$u_{R_s} = \pm X_s \cdot d_e \quad (\Omega)$$

### Parallel capacitance with parallel resistance — Cp–Rp

Let $D = 1/(2\pi f C_p R_p) = X_p/R_p$ where $X_p = 1/(\omega C_p)$.

$$u_{C_p} = \begin{cases} \pm A_e\% & D \leq 0.1 \\ \pm A_e\sqrt{1+D^2}\% & D > 0.1 \end{cases}$$

$$d_e = \begin{cases} A_e/100 & D \leq 0.1 \\[4pt] A_e(1+D)/100 & D > 0.1 \end{cases}$$

The $R_p$ bounds are **asymmetric** because $D \propto 1/R_p$: a positive $\Delta D$
corresponds to a decrease in $R_p$ and vice versa.

$$u_{R_p}^{-} = -\frac{R_p \cdot d_e}{D + d_e} \quad (\Omega), \qquad
u_{R_p}^{+} = +\frac{R_p \cdot d_e}{D - d_e} \quad (\Omega)$$

### Parallel inductance with parallel resistance — Lp–Rp

Let $D = 2\pi f L_p / R_p = X_p/R_p$ where $X_p = \omega L_p$.

$$u_{L_p} = \begin{cases} \pm A_e\% & D \leq 0.1 \\ \pm A_e\sqrt{1+D^2}\% & D > 0.1 \end{cases}$$

$$d_e = \begin{cases} A_e/100 & D \leq 0.1 \\[4pt] A_e(1+D)/100 & D > 0.1 \end{cases}$$

$$u_{R_p}^{-} = -\frac{R_p \cdot d_e}{D + d_e} \quad (\Omega), \qquad
u_{R_p}^{+} = +\frac{R_p \cdot d_e}{D - d_e} \quad (\Omega)$$

---

# 3. Calculation Examples

Each example lists every intermediate pipeline value and gives the final accuracy
bounds, verified against the CLI calculator output.

---

## 3.1 Series Inductance with Q — Ls–Q

*Source: Agilent 4285A PRECISION LCR METER OPERATION MANUAL, 1-15 General Information, Specifications, Measurement Accurracy Calculation Example*

### Measurement conditions

| Parameter | Value |
|-----------|-------|
| Measured inductance $L_s$ | 220 nH |
| Measured Q | 30 |
| Test frequency $f$ | 25.2 MHz |
| Test signal level $V_{osc}$ | 1 Vrms |
| Integration time | LONG |
| Cable length | 0 m |
| Operating temperature | 28 °C |

### Step 1 — Impedance from inductance

For Ls–Q mode with $Q = 30$ ($D = 1/Q = 0.0\overline{3}$):

$$|Z| = 2\pi f L_s \sqrt{1+(1/Q)^2}
      = 2\pi \times 25.2 \times 10^6 \times 220 \times 10^{-9} \times \sqrt{1+(1/30)^2}
      \approx 34.85\,\Omega$$

### Step 2 — Accuracy region

$f = 25.2\,\text{MHz} \in [75\,\text{kHz},\,30\,\text{MHz}]$ and
$|Z| = 34.85\,\Omega \in [10\,\text{m}\Omega,\,50\,\Omega)$ → **Region A1**

### Step 3 — Correction factors

| Factor | Derivation | Value |
|--------|-----------|-------|
| $K_i$ | LONG integration time | 2 |
| $K_{osc}$ | Region A1: $V_{ref} = 20\,\text{mV}$; $\lceil 20\,\text{mV} / 1000\,\text{mV} \rceil$ | 1 |
| $N_{i,0}$ | $f = 25.2\,\text{MHz} \in (5\,\text{MHz},\,30\,\text{MHz}]$ → R4 | 0.30 |
| $A_c$ | Cable length 0 m | 0 |
| $K_t$ | $T = 28\,°\text{C}$: range $18 < T \leq 28\,°\text{C}$ | 1 |

### Step 4 — Base accuracy $A_n$

Region A1, $V_{osc} \leq 1\,\text{Vrms}$:

$$A_n = N_{i,0} + 3\!\left(\frac{f}{30}\right)^{\!2}
      + \frac{50}{|Z|}\!\left(0.02 + \frac{f}{30}\cdot 0.1\right)K_i K_{osc}$$

$$= 0.30 + 3\!\left(\frac{25.2}{30}\right)^{\!2}
   + \frac{50}{34.85}\!\left(0.02 + \frac{25.2}{30}\cdot 0.1\right)\times 2 \times 1$$

$$= 0.30 + 3 \times 0.7056 + 1.434 \times 0.104 \times 2
  = 0.30 + 2.117 + 0.298 = 2.715\,\%$$

Rounded up to one decimal place: $\lceil 2.716 \times 10 \rceil / 10 = 2.8\,\%$

### Step 5 — Effective accuracy $A_e$

$$A_e = (A_n + A_c) \times K_t = (2.8 + 0) \times 1 = \mathbf{2.8\,\%}$$

### Step 6 — Uncertainty bounds

**Inductance $L_s$:** $Q = 30 \geq 10$, so the simplified branch applies:

$$u_{L_s} = \pm A_e = \pm 2.8\,\%$$

**Q factor:** the bounds are asymmetric because Q = X/R amplifies small
impedance errors by $Q^2$.  $D = 1/Q = 0.0\overline{3} \leq 0.1$, so
$d_e = A_e/100 = 0.028$:

$$u_Q^{-} = -\frac{d_e \cdot Q^2}{1 + Q\,d_e}
           = -\frac{0.028 \times 900}{1 + 0.84}
           = -\frac{25.2}{1.84} \approx -13.7$$

$$u_Q^{+} = +\frac{d_e \cdot Q^2}{1 - Q\,d_e}
           = +\frac{0.028 \times 900}{1 - 0.84}
           = +\frac{25.2}{0.16} \approx +157.5$$

The large positive bound ($+157.5$) reflects that when $Q\,\delta_e \to 1$ the
denominator approaches zero — at $A_e = 2.8\,\%$ and $Q = 30$ the operating
point is close to this singularity, meaning a 2.8 % impedance error can
produce an unbounded Q reading error.

### CLI verification

```
$ uv run python -m accuracy.calculator \
    --parameter ls_q --frequency 25.2e6 \
    --value_1 220e-9 --value_2 30 \
    --integration_time LONG --cable_length ZERO \
    --temperature 28.0 --oscillator_level 1.0

{
  "impedance": 34.853,
  "region":    "Region.A1",
  "ki": 2,  "kosc": 1,  "ni": [0.3, 0.38],  "ac": 0,  "kt": 1,
  "ae": 2.8,
  "u1": [-2.8,   2.8  ],
  "u2": [-13.70, 157.50]
}
```

All intermediate values and final bounds match the hand calculation.

### Calculator screenshot

![Ls–Q example result in the GUI calculator](images/first-example.png)

---
 
## 3.2 Series Capacitance with D — Cs–D

**DUT:** SMD ceramic capacitor, typical RF bypass component.


### Measurement conditions

| Parameter | Value |
|-----------|-------|
| Measured capacitance $C_s$ | 100 pF |
| Measured D | 0.001 |
| Test frequency $f$ | 1 MHz |
| Test signal level $V_{osc}$ | 1 Vrms |
| Integration time | MED |
| Cable length | 0 m |
| Operating temperature | 23 °C |

### Step 1 — Impedance from capacitance

For Cs–D mode with $D = 0.001$:

$$|Z| = \frac{\sqrt{1+D^2}}{2\pi f C_s}
      = \frac{\sqrt{1+0.001^2}}{2\pi \times 10^6 \times 100 \times 10^{-12}}
      \approx \frac{1}{2\pi \times 10^{-4}} = 1591.55\,\Omega$$

(The $\sqrt{1+D^2}$ correction is negligible for $D = 0.001$.)

### Step 2 — Accuracy region

$f = 1\,\text{MHz} \in [75\,\text{kHz},\,5\,\text{MHz})$ and
$|Z| = 1591.55\,\Omega \in [500\,\Omega,\,5\,\text{k}\Omega)$ → **Region A3**

### Step 3 — Correction factors

| Factor | Derivation | Value |
|--------|-----------|-------|
| $K_i$ | MED integration time | 1 |
| $K_{osc}$ | Region A3: $V_{ref} = 40\,\text{mV}$; $\lceil 40\,\text{mV} / 1000\,\text{mV} \rceil$ | 1 |
| $N_{i,0}$ | $f = 1\,\text{MHz} \in (200\,\text{kHz},\,3\,\text{MHz}]$ → R2 | 0.08 |
| $A_c$ | Cable length 0 m | 0 |
| $K_t$ | $T = 23\,°\text{C}$: range $18 < T \leq 28\,°\text{C}$ | 1 |

### Step 4 — Base accuracy $A_n$

Region A3, $V_{osc} \leq 1\,\text{Vrms}$:

$$A_n = N_{i,0} + 0.1\!\left(\frac{f}{5}\right)^{\!2}
      + \frac{|Z|}{500}\!\left(0.02 + \frac{f}{30}\cdot 0.05\right)K_i K_{osc}$$

$$= 0.08 + 0.1\!\left(\frac{1}{5}\right)^{\!2}
   + \frac{1591.55}{500}\!\left(0.02 + \frac{1}{30}\cdot 0.05\right)\times 1 \times 1$$

$$= 0.08 + 0.1 \times 0.04 + 3.183 \times 0.02167
  = 0.08 + 0.004 + 0.069 = 0.153\,\%$$

Rounded up to one decimal place: $\lceil 0.153 \times 10 \rceil / 10 = 0.2\,\%$

### Step 5 — Effective accuracy $A_e$

$$A_e = (A_n + A_c) \times K_t = (0.2 + 0) \times 1 = \mathbf{0.2\,\%}$$

### Step 6 — Uncertainty bounds

**Capacitance $C_s$:** $D = 0.001 \leq 0.1$, simplified branch:

$$u_{C_s} = \pm A_e = \pm 0.2\,\%$$

**Dissipation factor D:** $D = 0.001 \leq 0.1$, so the simplified branch applies:

$$u_D = \pm \frac{A_e}{100} = \pm \frac{0.2}{100} = \pm 0.002$$

### CLI verification

```
$ uv run python -m accuracy.calculator \
    --parameter cs_d --frequency 1e6 \
    --value_1 100e-12 --value_2 0.001 \
    --integration_time MED --cable_length ZERO \
    --temperature 23.0 --oscillator_level 1.0

{
  "impedance": 1591.550,
  "region":    "Region.A3",
  "ki": 1,  "kosc": 1,  "ni": [0.08, 0.15],  "ac": 0,  "kt": 1,
  "ae": 0.2,
  "u1": [-0.2,   0.2  ],
  "u2": [-0.002, 0.002]
}
```

All intermediate values and final bounds match the hand calculation.

### Calculator screenshot

![Cs–D example result in the GUI calculator](images/second-example.png)

---

## 3.3 Series Capacitance with Series Resistance — Cs–Rs

**DUT:** Film capacitor with measurable ESR, typical power supply decoupling component.
This example illustrates the asymmetry between $C_s$ and $R_s$ accuracy when the
dissipation factor is small.

### Measurement conditions

| Parameter | Value |
|-----------|-------|
| Measured capacitance $C_s$ | 10 nF |
| Measured $R_s$ (ESR) | 2 Ω |
| Test frequency $f$ | 500 kHz |
| Test signal level $V_{osc}$ | 1 Vrms |
| Integration time | MED |
| Cable length | 0 m |
| Operating temperature | 23 °C |

### Step 1 — Impedance from capacitance and resistance

For Cs–Rs mode, both components contribute to $|Z|$:

$$X_s = \frac{1}{2\pi f C_s}
      = \frac{1}{2\pi \times 500 \times 10^3 \times 10 \times 10^{-9}}
      = 31.831\,\Omega$$

$$|Z| = \sqrt{X_s^2 + R_s^2} = \sqrt{31.831^2 + 2^2} = \sqrt{1013.2 + 4} = 31.894\,\Omega$$

### Step 2 — Accuracy region

$f = 500\,\text{kHz} \in [75\,\text{kHz},\,30\,\text{MHz}]$ and
$|Z| = 31.894\,\Omega \in [10\,\text{m}\Omega,\,50\,\Omega)$ → **Region A1**

### Step 3 — Correction factors

| Factor | Derivation | Value |
|--------|-----------|-------|
| $K_i$ | MED integration time | 1 |
| $K_{osc}$ | Region A1: $V_{ref} = 20\,\text{mV}$; $\lceil 20 / 1000 \rceil$ | 1 |
| $N_{i,0}$ | $f = 500\,\text{kHz} \in (200\,\text{kHz},\,3\,\text{MHz}]$ → R2 | 0.08 |
| $A_c$ | Cable length 0 m | 0 |
| $K_t$ | $T = 23\,°\text{C}$ → range $18 < T \leq 28\,°\text{C}$ | 1 |

### Step 4 — Base accuracy $A_n$

Region A1, $V_{osc} \leq 1\,\text{Vrms}$, $f = 0.5\,\text{MHz}$:

$$A_n = N_{i,0} + 3\!\left(\frac{f}{30}\right)^{\!2}
      + \frac{50}{|Z|}\!\left(0.02 + \frac{f}{30}\cdot 0.1\right)K_i K_{osc}$$

$$= 0.08 + 3\!\left(\frac{0.5}{30}\right)^{\!2}
   + \frac{50}{31.894}\!\left(0.02 + \frac{0.5}{30}\cdot 0.1\right)$$

$$= 0.08 + 3 \times 0.000278 + 1.568 \times 0.02167
  = 0.08 + 0.001 + 0.034 = 0.115\,\%$$

Rounded up: $\lceil 0.115 \times 10 \rceil / 10 = 0.2\,\%$

### Step 5 — Effective accuracy $A_e$

$$A_e = (0.2 + 0) \times 1 = \mathbf{0.2\,\%}$$

### Step 6 — Uncertainty bounds

Dissipation factor: $D = \xi = 2\pi f C_s R_s = R_s / X_s$:

$$D = \frac{2}{31.831} = 0.0628 \leq 0.1$$

**Capacitance $C_s$:** simplified branch:

$$u_{C_s} = \pm A_e = \pm 0.2\,\%$$

**Series resistance $R_s$:** $D \leq 0.1$, so $d_e = A_e/100 = 0.002$.
The operator manual gives $R_s$ accuracy in absolute ohms:

$$u_{R_s} = \pm X_s \cdot d_e = \pm 31.831 \times 0.002 = \pm 0.0637\,\Omega$$

The $R_s$ uncertainty is small in absolute terms because $X_s \cdot d_e$ is
proportional to the reactance, not to $R_s$ itself.  By contrast, in
percentage of $R_s$ it would be $0.0637/2 \approx 3.2\,\%$, reflecting the
difficulty of resolving a 2 Ω resistance from a 31.8 Ω reactive impedance.

### CLI verification

```
$ uv run python -m accuracy.calculator \
    --parameter cs_rs --frequency 500e3 \
    --value_1 10e-9 --value_2 2.0 \
    --integration_time MED --cable_length ZERO \
    --temperature 23.0 --oscillator_level 1.0

{
  "impedance": 31.894,
  "region":    "Region.A1",
  "ki": 1,  "kosc": 1,  "ni": [0.08, 0.15],  "ac": 0,  "kt": 1,
  "ae": 0.2,
  "u1": [-0.2,    0.2   ],
  "u2": [-0.0637, 0.0637]
}
```

All intermediate values and final bounds match the hand calculation.

### Calculator screenshot

![Cs-Rs example result in the GUI calculator](images/third-example.png)

---

## 3.4 Series Inductance with Q — Ls–Q (Region A2)

**DUT:** Ferrite chip inductor, typical switching power supply component.
This example contrasts with 3.1: the lower frequency and higher Q keep the
operating point in Region A2 and the Q bounds well away from the singularity.

### Measurement conditions

| Parameter | Value |
|-----------|-------|
| Measured inductance $L_s$ | 10 µH |
| Measured Q | 50 |
| Test frequency $f$ | 1 MHz |
| Test signal level $V_{osc}$ | 1 Vrms |
| Integration time | MED |
| Cable length | 0 m |
| Operating temperature | 23 °C |

### Step 1 — Impedance

For Ls–Q mode with $Q = 50$ ($D = 1/Q = 0.02$):

$$|Z| = 2\pi f L_s \sqrt{1+(1/Q)^2}
      = 2\pi \times 10^6 \times 10 \times 10^{-6} \times \sqrt{1+0.02^2}
      \approx 62.83\,\Omega$$

### Step 2 — Accuracy region

$|Z| = 62.84\,\Omega \in [50\,\Omega,\,500\,\Omega)$ → **Region A2**

### Step 3 — Correction factors

| Factor | Derivation | Value |
|--------|-----------|-------|
| $K_i$ | MED integration time | 1 |
| $K_{osc}$ | Region A2: $V_{ref} = 20\,\text{mV}$; $\lceil 20/1000 \rceil$ | 1 |
| $N_{i,0}$ | $f = 1\,\text{MHz} \in (200\,\text{kHz},\,3\,\text{MHz}]$ → R2 | 0.08 |
| $A_c$ | Cable length 0 m | 0 |
| $K_t$ | $T = 23\,°\text{C}$ | 1 |

### Step 4 — Base accuracy $A_n$

Region A2, $V_{osc} \leq 1\,\text{Vrms}$, $f = 1\,\text{MHz}$:

$$A_n = N_{i,0} + 3\!\left(\frac{f}{30}\right)^{\!2}
      + \frac{|Z|}{50}\!\left(0.02 + \frac{f}{30}\cdot 0.05\right)K_i K_{osc}$$

$$= 0.08 + 3\!\left(\frac{1}{30}\right)^{\!2}
   + \frac{62.84}{50}\!\left(0.02 + \frac{1}{30}\cdot 0.05\right)$$

$$= 0.08 + 0.003 + 1.257 \times 0.02167 = 0.08 + 0.003 + 0.027 = 0.110\,\%$$

Rounded up: $\lceil 0.110 \times 10 \rceil / 10 = 0.2\,\%$

### Step 5 — Effective accuracy $A_e$

$$A_e = (0.2 + 0) \times 1 = \mathbf{0.2\,\%}$$

### Step 6 — Uncertainty bounds

**Inductance $L_s$:** $Q = 50 \geq 10$:

$$u_{L_s} = \pm 0.2\,\%$$

**Q factor:** $D = 1/Q = 0.02 \leq 0.1$, so $d_e = A_e/100 = 0.002$:

$$u_Q^{-} = -\frac{0.002 \times 50^2}{1 + 50 \times 0.002}
           = -\frac{5}{1.1} = -4.55$$

$$u_Q^{+} = +\frac{0.002 \times 50^2}{1 - 50 \times 0.002}
           = +\frac{5}{0.9} = +5.56$$

Compared to example 3.1 (Q=30, $A_e=2.8\%$, $u_Q^+=+157$), the denominator
$1 - Q\delta_e = 0.9$ is here far from zero, giving well-bounded Q accuracy.
The combination of lower $A_e$ and moderate Q is the safe operating regime.

### CLI verification

```
$ uv run python -m accuracy.calculator \
    --parameter ls_q --frequency 1e6 \
    --value_1 10e-6 --value_2 50 \
    --integration_time MED --cable_length ZERO \
    --temperature 23.0 --oscillator_level 1.0

{
  "impedance": 62.844,
  "region":    "Region.A2",
  "ki": 1,  "kosc": 1,  "ni": [0.08, 0.15],  "ac": 0,  "kt": 1,
  "ae": 0.2,
  "u1": [-0.2,  0.2 ],
  "u2": [-4.55, 5.56]
}
```

### Calculator screenshot

![Ls–Q (Region A2) example result in the GUI calculator](images/fourth-example.png)

---

## 3.5 Series Inductance with Series Resistance — Ls–Rs

**DUT:** Power supply choke, 100 µH with DC winding resistance.
This example exercises the Ls–Rs accuracy formulas added in the recent
bug-fix and shows that when both $D_L$ and $1/Q_L$ are small, both bounds
collapse to $\pm A_e$.

### Measurement conditions

| Parameter | Value |
|-----------|-------|
| Measured inductance $L_s$ | 100 µH |
| Measured $R_s$ (DCR) | 5 Ω |
| Test frequency $f$ | 500 kHz |
| Test signal level $V_{osc}$ | 1 Vrms |
| Integration time | MED |
| Cable length | 0 m |
| Operating temperature | 23 °C |

### Step 1 — Impedance

For Ls–Rs mode both components contribute:

$$X_s = 2\pi f L_s = 2\pi \times 500 \times 10^3 \times 100 \times 10^{-6} = 100\pi = 314.159\,\Omega$$

$$|Z| = \sqrt{X_s^2 + R_s^2} = \sqrt{314.159^2 + 5^2} = \sqrt{98697 + 25} = 314.199\,\Omega$$

### Step 2 — Accuracy region

$|Z| = 314.199\,\Omega \in [50\,\Omega,\,500\,\Omega)$ → **Region A2**

### Step 3 — Correction factors

| Factor | Derivation | Value |
|--------|-----------|-------|
| $K_i$ | MED integration time | 1 |
| $K_{osc}$ | Region A2: $\lceil 20\,\text{mV}/1000\,\text{mV} \rceil$ | 1 |
| $N_{i,0}$ | $f = 500\,\text{kHz} \in (200\,\text{kHz},\,3\,\text{MHz}]$ → R2 | 0.08 |
| $A_c$ | Cable length 0 m | 0 |
| $K_t$ | $T = 23\,°\text{C}$ | 1 |

### Step 4 — Base accuracy $A_n$

Region A2, $f = 0.5\,\text{MHz}$:

$$A_n = 0.08 + 3\!\left(\frac{0.5}{30}\right)^{\!2}
      + \frac{314.199}{50}\!\left(0.02 + \frac{0.5}{30}\cdot 0.05\right)$$

$$= 0.08 + 0.001 + 6.284 \times 0.02083 = 0.08 + 0.001 + 0.131 = 0.212\,\%$$

Rounded up: $\lceil 0.212 \times 10 \rceil / 10 = 0.3\,\%$

### Step 5 — Effective accuracy $A_e$

$$A_e = (0.3 + 0) \times 1 = \mathbf{0.3\,\%}$$

### Step 6 — Uncertainty bounds

Dissipation factor and reactance of the inductor:

$$D_L = \frac{R_s}{X_s} = \frac{5}{314.159} = 0.0159 \leq 0.1, \qquad
X_s = 314.159\,\Omega$$

**Inductance $L_s$:** $D_L \leq 0.1$, simplified branch:

$$u_{L_s} = \pm A_e = \pm 0.3\,\%$$

**Series resistance $R_s$:** $D_L \leq 0.1$, so $d_e = A_e/100 = 0.003$.
The operator manual gives $R_s$ accuracy in absolute ohms:

$$u_{R_s} = \pm X_s \cdot d_e = \pm 314.159 \times 0.003 = \pm 0.942\,\Omega$$

The $L_s$ percentage accuracy and the $R_s$ absolute accuracy are both driven
by $A_e$.  In percentage of $R_s$ the $R_s$ bound would be $0.942/5 = 18.8\,\%$,
reflecting the 63× reactance-to-resistance ratio: a small percentage error in
$|Z|$ becomes a large percentage error in the small series resistance.

### CLI verification

```
$ uv run python -m accuracy.calculator \
    --parameter ls_rs --frequency 500e3 \
    --value_1 100e-6 --value_2 5.0 \
    --integration_time MED --cable_length ZERO \
    --temperature 23.0 --oscillator_level 1.0

{
  "impedance": 314.199,
  "region":    "Region.A2",
  "ki": 1,  "kosc": 1,  "ni": [0.08, 0.15],  "ac": 0,  "kt": 1,
  "ae": 0.3,
  "u1": [-0.3,   0.3  ],
  "u2": [-0.942, 0.942]
}
```

### Calculator screenshot

![Ls–Rs example result in the GUI calculator](images/fifth-example.png)

---



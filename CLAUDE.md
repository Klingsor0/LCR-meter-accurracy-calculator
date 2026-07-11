# CLAUDE.md — LCR Meter Accuracy Calculator
# Agent Instructions for Hardening, Validation, Documentation, and Expression Printing

---

## Project Structure

```
accuracy/
    calculator.py          ← main calculator class, equation functions,
                             _EQUATION_TABLE (lambdas), _EQUATION_STR_TABLE (strings),
                             _SPECIAL_STR_TABLE (strings for D/Q/PH/G)
    enums.py               ← all Enum definitions
    expression_printer.py  ← string substitution expression printer (Agent 5)
ui/
    main_window.py
    panels/
        expression_panel.py ← read-only QTextEdit panel (Agent 5)
tests/
    validation/
        run_combinations.sh  ← Agent 2 output
        run_combinations.py  ← Agent 2 output
        validate.py          ← Agent 2 output
    manual_cases.py          ← Agent 4 output
docs/
    accuracy_report.tex      ← Agent 3 output
CLAUDE.md                    ← this file
```

---

## General Rules for All Agents

- Never modify `accuracy/enums.py` unless explicitly instructed.
- Never modify any file under `ui/` unless explicitly instructed.
- Preserve all existing logic exactly — only add, never rewrite working code.
- Do not add comments that restate what the code obviously does.
- All float comparisons use a tolerance of `1e-6` unless stated otherwise.
- Physical validity bound for all uncertainty outputs: `-999.999 <= u <= 999.999` (percent).
  Any result outside this range is physically invalid and must be flagged.
- `nan` is a valid output — it means the combination is undefined per the datasheet.
  Do not treat `nan` as an error in validation scripts.

---

## Agent 1 — Error Hardening

### Scope
`accuracy/calculator.py` only.

### Task
Insert `raise` statements with meaningful messages and `try/except` blocks
where exceptions can realistically occur. Do not add defensive code where
the existing logic is already safe.

### Rules

**Where to raise — be specific:**

```
_accuracy_chart()
    → raise ValueError if no rule matches and no UNDEFINED fallback exists
    → message must include the Z and f values that failed

_resolve(value, rules)
    → raise ValueError if no rule matches
    → message must include the value and the list of rule members

_assign_* methods (ki, kosc, ni, ac, kt)
    → use .get(key) instead of direct dict access
    → if result is None, raise KeyError with the key and table name
    → exception: _assign_equation() returns None silently (nan propagation)

_accuracy_factor()
    → raise ZeroDivisionError if self.impedance == 0
    → return float('nan') if self.equation is None
    → raise ValueError if result is not nan and outside [-999.999, 999.999]

from_panel()
    → raise ValueError listing all missing keys if any required key is absent
    → required keys: model, parameter, cable_length, integration_time,
                     frequency, oscillator_level, temperature, value_1, value_2
```

**Where NOT to raise:**
```
    → do not wrap _run_pipeline() in try/except — let exceptions propagate
    → do not catch exceptions inside the calculator — that is MainWindow's job
    → do not raise on nan — nan is a valid defined output
```

**Format for all error messages:**
```python
raise ValueError(
    f"[ClassName._method_name] "
    f"Descriptive message with the offending values: {value!r}"
)
```

**After making changes:**
- Run `python -m accuracy.calculator` with default arguments and confirm no crash.
- Run `python -m pytest tests/` and confirm no regressions.

---

## Agent 2 — Validation Scripts

### Scope
Generate files in `tests/validation/`. Do not modify `accuracy/calculator.py`.

### Context
There is no external reference implementation to compare against.
The source of truth is the calculator itself and the physical validity
bounds defined in the datasheet. Validation has three goals:
    1. Every valid enum combination runs without crashing
    2. Every non-nan result is within [-999.999, 999.999] %
    3. Monotonicity checks verify formula behavior is physically sensible

### Task
Generate three files:

**1. `tests/validation/validate.py`**

Three sequential check stages:

```
Stage 1 — Completeness
    Enumerate every combination of:
        Parameter × CableLength × IntegrationTime × OscillatorLevel
    For each combination run AccuracyCalculator with:
        frequency = representative mid-range value per region
        temperature = 23.0 (reference temperature)
        value_1, value_2 = mid-range of FieldDef limits
    Accept: valid float, nan
    Fail:   any unhandled exception

Stage 2 — Physical Bounds
    For every non-nan result from Stage 1:
        if u_1 < -999.999 or u_1 > 999.999: mark INVALID
        if u_2 < -999.999 or u_2 > 999.999: mark INVALID
        if u_1 < 0 and not physically expected: mark SUSPICIOUS
        if u_2 < 0 and not physically expected: mark SUSPICIOUS

Stage 3 — Monotonicity
    For parameter z_ph, sweep frequency across all defined regions
    in 20 logarithmically spaced steps per region.
    Within each region, uncertainty should be monotonically
    non-decreasing with frequency.
    Flag any inversion as a MONOTONICITY WARNING.
```

Output format:
```
[PASS]     parameter=z_ph     cable=ZERO   osc=lt_one   u1=0.1234  u2=0.0567
[NAN]      parameter=cs_d     cable=TWO    osc=gte_one  (undefined combination)
[INVALID]  parameter=cp_d     cable=ZERO   osc=lt_one   u1=1500.0  exceeds bounds
[CRASH]    parameter=ls_d     cable=ONE    osc=lt_one   KeyError: (Region.A3, ...)
[MONO_WARN] parameter=z_ph   region=A2    inversion at f=50000.0 → f=60000.0

Summary:
    Total combinations : 72
    PASS               : 60
    NAN                : 8
    INVALID            : 0
    CRASH              : 0
    MONO_WARN          : 0
```

Exits with code 1 if any INVALID or CRASH, 0 otherwise.
NAN and MONO_WARN are informational — human decides if expected.

**2. `tests/validation/run_combinations.sh`**

```bash
#!/usr/bin/env bash
# Runs validate.py and saves full output to
# tests/validation/validation_report.txt with timestamp.
# Usage: bash tests/validation/run_combinations.sh

set -e
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT="tests/validation/validation_report_${TIMESTAMP}.txt"
uv run python tests/validation/validate.py | tee "$OUTPUT"
echo "Report saved to $OUTPUT"
```

**3. `tests/validation/run_sweep.py`**

```
Runs the expression printer for a sweep of parameter combinations
so the human can visually inspect substituted expressions:
    - Takes --parameter and --region as CLI arguments
    - Sweeps frequency in 10 steps across the specified region
    - For each step prints the full ExpressionPrinter.print_all() output
    - Output is human-readable, suitable for manual spot-checking
Usage:
    uv run python tests/validation/run_sweep.py --parameter z_ph --region A1
```

---

## Agent 3 — LaTeX Documentation

### Scope
Generate `docs/accuracy_report.tex`. Read `accuracy/calculator.py` and
`accuracy/enums.py` as source of truth. Do not modify any Python file.

### Document Structure

```
\documentclass{article}

Sections:
1. Introduction
   - Instrument: Agilent 4285A LCR Meter
   - Purpose of the accuracy calculator
   - Reference: cite the datasheet by model number

2. Measurement Parameters
   - Table of all Parameter enum members with physical quantity,
     symbol, unit, and measurement range (from FieldDef in
     ui/panels/measurement_value_panel.py)

3. Accuracy Chart Regions
   - Table of all Region enum members
   - For each region: frequency range, impedance range, conditions
   - Extracted from _REGION_RULES in calculator.py

4. Correction Factors
   For each factor (Ki, Kosc, Ni, Ac, Kt):
   - Physical meaning
   - Formula or table of values
   - Which input parameter drives the lookup
   - Extracted from the corresponding _*_TABLE in calculator.py

5. Accuracy Equations
   - One subsection per region
   - The An formula in LaTeX math notation
   - Extracted from module-level equation functions in calculator.py

6. Impedance Accuracy
   - The Ae formula combining all factors
   - Extracted from _accuracy_factor() in calculator.py

7. Special Parameter Accuracies
   - One subsection per special parameter (D, Q, PH, G)
   - Formula in LaTeX math notation
   - Extracted from _accuracy_d(), _accuracy_q(), etc.

8. References
   - Agilent 4285A Operation Manual / Datasheet
   - Leave placeholder: \bibitem{datasheet} Agilent, ...
```

### Rules
- Use `\SI{}{}` from siunitx package for all units.
- Use `align` environment for all multi-line equations.
- Every formula must have a label `\label{eq:name}`.
- Extract variable names from Python code and convert to proper LaTeX symbols:
  `ki → K_i`, `kosc → K_{osc}`, `ae → A_e`, `kt → K_t`, `ni → N_i`.
- Add a `\source{}` custom command comment above each formula indicating
  which Python function or table it was extracted from.

---

## Agent 4 — Manual Verification Set

### Scope
Generate `tests/manual_cases.py`. Read `accuracy/calculator.py` and
`accuracy/enums.py`. Do not modify any other file.
Depends on Agent 5 — ExpressionPrinter must exist before running this.

### Task
Select a maximally diverse set of test combinations, run each through
the calculator, and print the full substituted expression via
ExpressionPrinter so the human can verify the arithmetic step by step.

### Diversity Criteria for Case Selection
```
- All 9 Parameter values represented
- At least 2 distinct regions per parameter where applicable
- Both OscillatorLevel values
- Temperature values: one per TemperatureRange band
  (e.g. 10.0, 23.0, 40.0, 70.0)
- CableLength: at least ZERO and ONE covered
- One boundary case per region edge (frequency exactly at boundary)
- One case expected to produce nan (undefined combination)
- Minimum 20 cases, maximum 40 cases
```

### Output Format per Case

Each case prints the full ExpressionPrinter.print_all() output
followed by a manual verification block:

```
════════════════════════════════════════════════════════════════
Case 12 — Parameter: Cs-D | Region: A2 | OscLevel: lt_one
════════════════════════════════════════════════════════════════
Inputs:
  frequency        = 10000.0 Hz
  oscillator_level = 500.0 mV
  temperature      = 23.0 °C
  cable_length     = 0 m
  value_1 (Cs)     = 1.0e-9 F
  value_2 (D)      = 0.01

Expression:
  An = {substituted An formula string}
     = {numeric An value}

  Ae = ({An}) + {ac} * {kt}
     = {substituted Ae string}
     = {ae value} %

  A_D = {substituted special string}      ← only if D/Q/PH/G
      = {u_2 value} %

Pipeline values (verify each against datasheet):
  region     = A2          ✓ / ✗ ←  human marks
  ki         = {value}     ✓ / ✗
  kosc       = {value}     ✓ / ✗
  ni         = {value}     ✓ / ✗
  ac         = {value}     ✓ / ✗
  kt         = {value}     ✓ / ✗
  u_1        = {value} %   ✓ / ✗
  u_2        = {value} %   ✓ / ✗
════════════════════════════════════════════════════════════════
```

The human verifies by checking each pipeline value against the
datasheet table, and the arithmetic in the Expression block by hand.
No reference output file needed — the expression is self-documenting.

---

## Agent 5 — Expression Printer

### Scope
Three files:
- Add `_EQUATION_STR_TABLE` and `_SPECIAL_STR_TABLE` to `accuracy/calculator.py`
- Create `accuracy/expression_printer.py`
- Create `ui/panels/expression_panel.py`
- Add `expression_panel` to `ui/main_window.py`

### Design Principle
The numeric pipeline (`_EQUATION_TABLE` with lambdas) stays completely
untouched. The string tables are purely additive — only the expression
printer reads them. The calculator never calls eval() itself.

---

### Step 1 — Add String Tables to `accuracy/calculator.py`

**`_EQUATION_STR_TABLE`** — parallel to `_EQUATION_TABLE`, same keys:

```python
# Each value is a string template with named placeholders.
# Placeholder names must match the parameter names of the
# corresponding equation function exactly.
# Example for eq_base:
_EQUATION_STR_TABLE: dict[tuple, str] = {
    (Region.A1, OscillatorLevel.lt_one):
        "{ni0} + 3 * ({f}/30)**2 + (50/{z}) * {ki} * {kosc}",
    # ... one entry per entry in _EQUATION_TABLE
}
```

Placeholder naming convention:
```
{z}     → self.impedance
{f}     → self.frequency  (in MHz, match units used in formula)
{ki}    → self.ki
{kosc}  → self.kosc
{ni0}   → self.ni[0]  (first element of ni list)
{ni1}   → self.ni[1]  (second element if used)
{ac}    → self.ac
{kt}    → self.kt
{ae}    → self.ae
{dx}    → self.dx
```

**`_SPECIAL_STR_TABLE`** — one entry per special parameter:

```python
_SPECIAL_STR_TABLE: dict[Parameter, str] = {
    Parameter.cs_d:  "{ae} + {dx} * 0.01",
    Parameter.z_ph:  "180 * {ae} / (pi * 100)",
    # ... fill from _accuracy_d/q/ph/g methods
}
```

---

### Step 2 — `accuracy/expression_printer.py`

```python
import math
from accuracy.calculator import AccuracyCalculator

class ExpressionPrinter:

    def __init__(self, calc: AccuracyCalculator):
        self.calc = calc

    def _substitution_context(self) -> dict:
        # builds the dict of values to substitute into templates
        c = self.calc
        return {
            "z":    c.impedance,
            "f":    c.frequency,
            "ki":   c.ki,
            "kosc": c.kosc,
            "ni0":  c.ni[0] if isinstance(c.ni, list) else c.ni,
            "ni1":  c.ni[1] if isinstance(c.ni, list) and len(c.ni) > 1 else 0,
            "ac":   c.ac,
            "kt":   c.kt,
            "ae":   c.ae,
            "dx":   c.dx if c.dx is not None else 0.0,
        }

    def print_ae(self) -> str:
        # retrieves the An string template for current region + osc_lvl_range
        # substitutes values
        # builds the full Ae string by wrapping An with remaining terms
        # evaluates with eval() to confirm numeric result matches calc.ae
        # returns multi-line formatted string
        ...

    def print_special(self) -> str | None:
        # retrieves _SPECIAL_STR_TABLE entry for current parameter
        # substitutes values including {ae}
        # evaluates with eval(substituted, {"pi": math.pi})
        # returns None if parameter not in _SPECIAL_STR_TABLE
        ...

    def print_all(self) -> str:
        parts = [self.print_ae()]
        special = self.print_special()
        if special:
            parts.append(special)
        return "\n".join(parts)
```

**eval() safety rule:**
```
eval() is safe here because:
- templates are defined in source code by the developer
- user input is never fed into eval()
- eval context is always the explicit substitution_context dict
  with no builtins: eval(expr, {"__builtins__": {}}, context)
```

**Expected output format for print_ae():**
```
An = {ni0} + 3 * ({f}/30)**2 + (50/{z}) * {ki} * {kosc}
   = 0.1 + 3 * (1000.0/30)**2 + (50/100.0) * 1.0 * 0.95

Ae = (An) + {ac} * {kt}
   = (0.1 + 3 * (1000.0/30)**2 + (50/100.0) * 1.0 * 0.95) + 0.02 * 1.5
   = 0.1634 %
```

**Expected output format for print_special():**
```
A_D = {ae} + {dx} * 0.01
    = 0.1634 + 0.05 * 0.01
    = 0.1639 %
```

---

### Step 3 — `ui/panels/expression_panel.py`

```python
# A read-only QTextEdit that displays ExpressionPrinter.print_all()
# Uses monospace font for formula alignment
# Updated by MainWindow after Calculate is pressed
# Has a fixed minimum height of 120px

class ExpressionPanel(QWidget):
    def add_to_grid(self, grid, start_row) -> int:
        # spans all 8 columns, 3 rows
        ...
    def display(self, text: str) -> None:
        # sets text in QTextEdit
        ...
    def clear(self) -> None:
        # resets to empty
        ...
```

---

### Step 4 — Wire in `ui/main_window.py`

In `_build_ui`, after accuracy panel:
```python
row = self._add_separator(row, "Expression")
row = self.expression_panel.add_to_grid(self.grid, row)
```

In `_on_calculate`, after `self.accuracy.display(...)`:
```python
from accuracy.expression_printer import ExpressionPrinter
printer = ExpressionPrinter(calc)
self.expression_panel.display(printer.print_all())
```

In `__init__`, initialize:
```python
self.expression_panel = ExpressionPanel()
```

---

### Integration with CLI

In `calculator.py __main__` section, after printing `summary()`:
```python
from accuracy.expression_printer import ExpressionPrinter
printer = ExpressionPrinter(calc)
print(printer.print_all())
```

---

## Running Order

```
Step 1   Agent 1   harden calculator.py with raises and error messages
Step 2   Agent 5   add string tables to calculator.py
                   create expression_printer.py
                   create expression_panel.py
                   wire into main_window.py
Step 3   Human     run app, press Calculate, inspect expression output
                   verify each pipeline value (ki, kosc, ni, ac, kt)
                   against the datasheet table manually
Step 4   Agent 2   generate validation scripts (validate.py, run_combinations.sh, run_sweep.py)
Step 5   Human     run: bash tests/validation/run_combinations.sh
                   review INVALID and CRASH lines — these must be zero
                   review NAN lines — confirm they match undefined regions in datasheet
                   review MONO_WARN lines — investigate any inversions
Step 6   Agent 4   generate manual_cases.py
                   depends on Agent 5 (ExpressionPrinter must exist)
Step 7   Human     run: uv run python tests/manual_cases.py
                   for each case verify pipeline values and arithmetic
                   mark ✓ or ✗ on printed output
Step 8   Agent 3   generate accuracy_report.tex
                   run: pdflatex docs/accuracy_report.tex
```

---

## Commands Reference

```bash
# Run calculator CLI (basic)
uv run python -m accuracy.calculator --parameter z_ph --frequency 1e6

# Run calculator CLI with expression output (full formula with values substituted)
uv run python -m accuracy.calculator --parameter z_ph --frequency 1e6 --verbose

# Run all combination validation
bash tests/validation/run_combinations.sh

# Run frequency sweep for one parameter/region
uv run python tests/validation/run_sweep.py --parameter z_ph --region A1

# Run manual verification cases
uv run python tests/manual_cases.py

# Run pytest
uv run pytest tests/

# Compile LaTeX report
pdflatex docs/accuracy_report.tex
```

---

## Project Status (as of 2026-06-24)

### What has been done

**Agent 1 — Error Hardening** (`accuracy/calculator.py`) — complete
- `_assign_ki`, `_assign_kosc`, `_assign_ni`, `_assign_ac`, `_assign_kt`: converted
  to `.get()` with meaningful `KeyError` / `ZeroDivisionError` / `ValueError` messages.
- `_assign_kosc`: returns 1 silently for `Region.UNDEFINED` (allows nan propagation
  instead of crashing before the equation lookup).
- `_accuracy_factor`: checks `equation is None` before calling the lambda (was
  crashing with `TypeError`); added physical-bounds check on the result.
- `from_panel`: validates all 9 required keys before unpacking.
- `__main__`: fixed wrong keyword argument names (`value_1`/`value_2` →
  `measured_1`/`measured_2`), default frequency changed to 1 MHz (in valid range),
  `--verbose` flag added.

**Agent 5 — Expression Printer** — complete
- Added `_EQUATION_STR_TABLE`, `_SPECIAL_STR_TABLE`, `_SPECIAL_LABELS` to
  `accuracy/calculator.py`.
- `accuracy/expression_printer.py`: produces two single-line strings, one per
  uncertainty row, showing the full formula with numeric values substituted in
  (not simplified — Ae is expanded inline wherever it appears). Numbers are
  truncated to 5 significant figures for readability.
- `ui/panels/expression_panel.py`: two full-width read-only `QLineEdit` fields,
  monospace font, no section title.
- Wired into `ui/main_window.py` (placed below accuracy panel, updated on Calculate).

**Bug fixes**
- `ui/main_window.py`: added missing `QMessageBox` import.
- `ui/panels/measurement_accuracy_panel.py`: added missing `import math`; fixed
  `display()` which was negating a list instead of indexing `[0]`/`[1]`.

**Agent 2 — Validation Scripts** — files created, not yet run
- `tests/validation/validate.py`, `run_combinations.sh`, `run_sweep.py`.
- Known gap: `cs_q`, `cp_q`, `ls_d`, `lp_d` are missing from `_IMPEDANCE_CALC`
  in the calculator and will appear as NAN in validation output.

---

### Remaining Tasks

#### 1 — Numeric precision in expression strings
Substituted values are currently rounded to 5 significant figures via `:.5g`
in `ExpressionPrinter._fmt_val()`. Adjust the number of significant figures
there if the human verifier needs more or less precision.

#### 2 — Inline error display instead of floating dialog
All calculator errors currently pop up as `QMessageBox` dialogs. Replace with
a read-only inline label or status bar inside the window.

#### 3 — Manual GUI testing
Test these cases in the running app:
- All parameters in sequence (labels and units update correctly).
- A combination that produces `nan` (impedance outside all region bounds).
- Cable length 1 m and 2 m (verify the `ac` term appears in the expression).
- Temperature outside 18–28 °C (verify `kt ≠ 1` in expression rows).
- Oscillator level below 20 mV (verify `kosc > 1`).

#### 4 — Run validation script
```bash
bash tests/validation/run_combinations.sh
```
Check that INVALID = 0 and CRASH = 0. Review NAN and MONO_WARN lines.

#### 5 — Documentation (Agent 3 — LaTeX)
Generate `docs/accuracy_report.tex` following the Agent 3 spec above.
Do this after validation is clean.

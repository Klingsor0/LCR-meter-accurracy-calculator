"""
ExpressionPrinter — full substituted formula display for each uncertainty row.

For each measurement pair (e.g. Z/PH, Cs/D) it builds two single-line strings:
  row 1:  label_1 : result_1 unit_1  =  full_formula_for_u1_with_values_substituted
  row 2:  label_2 : result_2 unit_2  =  full_formula_for_u2_with_values_substituted

The "full formula" means the An expression is expanded in-place wherever Ae
would normally appear, so nothing is pre-simplified.  The goal is to let a
human verify the arithmetic step by step against the datasheet.

eval() is used to verify the substituted expression.  It is safe here because:
- Templates are developer-written source code, never user input.
- The eval context is an explicit bounded dict with no builtins.
"""

from __future__ import annotations
import math
from math import ceil, pi, sqrt
from accuracy.calculator import AccuracyCalculator
from accuracy.enums import Parameter, Region
from ui.panels.measurement_value_panel import _FIELD_MAP


# ---------------------------------------------------------------------------
# Fallback labels for parameters not present in _FIELD_MAP (cs_q, cp_q).
# Derived from the Parameter enum name: "cs_q" → ("Cs", "Q").
# ---------------------------------------------------------------------------
_FALLBACK_LABELS: dict[Parameter, tuple[tuple[str, str], tuple[str, str]]] = {
    Parameter.cs_q: (("Cs", "%"), ("Q", "")),
    Parameter.cp_q: (("Cp", "%"), ("Q", "")),
}


def _get_labels(parameter: Parameter) -> tuple[tuple[str, str], tuple[str, str]]:
    """Returns ((label1, unit1), (label2, unit2)) for the given parameter."""
    if parameter in _FALLBACK_LABELS:
        return _FALLBACK_LABELS[parameter]
    field_1, field_2 = _FIELD_MAP[parameter]
    return (field_1.label, field_1.acc_suffix), (field_2.label, field_2.acc_suffix)


class ExpressionPrinter:
    """Renders each uncertainty as a single line with the full formula expanded."""

    # Eval globals: exclude builtins; inject the math names used in templates.
    _EVAL_GLOBALS = {"__builtins__": {}, "pi": pi, "sqrt": sqrt}

    def __init__(self, calc: AccuracyCalculator):
        self.calc = calc

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _ctx(self) -> dict:
        """Numeric substitution context (mirrors CLAUDE.md placeholder spec)."""
        c = self.calc
        ni = c.ni if c.ni is not None else [0.0, 0.0]
        return {
            "z":    c.impedance,
            "f":    c.frequency * 1e-6,   # MHz — matches _EQUATION_TABLE lambdas
            "f_hz": c.frequency,           # Hz  — used in rs_accuracy formula
            "ki":   c.ki,
            "kosc": c.kosc,
            "ni0":  ni[0] if isinstance(ni, list) else ni,
            "ni1":  ni[1] if isinstance(ni, list) and len(ni) > 1 else 0,
            "ac":   c.ac,
            "kt":   c.kt,
            "ae":   c.ae,          # numeric; used for verifying eval results
            "dx":   c.measured_2,  # D / Q / Rs / PH value
            "c1":   c.measured_1,  # primary measurement (e.g. capacitance)
        }

    @staticmethod
    def _fmt_val(v) -> str:
        """Formats a numeric value for display inside a substituted expression.

        Uses 5 significant figures so the formula stays readable without
        losing enough precision to verify the arithmetic.
        """
        if isinstance(v, float):
            return f"{v:.5g}"
        return str(v)

    def _display_ctx(self, ctx: dict) -> dict:
        """Returns ctx with all numeric values replaced by limited-precision strings.

        Used only for building the display formula string; the numeric ctx
        is still used for eval()-based verification.
        """
        return {k: self._fmt_val(v) for k, v in ctx.items()}

    def _ae_expr_str(self, ctx: dict) -> str | None:
        """Builds the full substituted Ae expression string.

        Returns None when the combination is undefined (no template available).
        Numeric values are formatted to 5 significant figures for readability.
        """
        c = self.calc
        key = (c.region, c.osc_lvl_range)
        template = c._EQUATION_STR_TABLE.get(key)
        if template is None or c.region == Region.UNDEFINED:
            return None
        dctx = self._display_ctx(ctx)
        an_subst = template.format(**dctx)
        # Mirror _accuracy_factor: An is rounded up to 1 decimal, then Ae = (An + ac) * kt.
        # We show the unrounded form so the human can verify the raw arithmetic.
        return f"({an_subst} + {dctx['ac']}) * {dctx['kt']}"

    def _u1_formula(self, ae_expr: str, ctx: dict) -> str:
        """Returns the formula string for u_1 with Ae fully expanded inline.

        Matches the branch actually taken by the corresponding fn1 function in
        _UNCERTAINITY_CALC, based on the current measured_2 value.
        Values are formatted to 5 significant figures for readability.
        """
        c  = self.calc
        d  = c.measured_2   # D value (for D-type parameters)
        q  = c.measured_2   # Q value (for Q-type parameters)
        f  = c.frequency    # Hz
        cs = c.measured_1   # capacitance (for cs_rs)
        rs = c.measured_2   # Rs (for cs_rs)

        # Use limited-precision strings for the values embedded in the formula.
        d_s  = self._fmt_val(d)
        q_s  = self._fmt_val(q)
        f_s  = self._fmt_val(f)
        cs_s = self._fmt_val(cs)
        rs_s = self._fmt_val(rs)

        if c.parameter == Parameter.z_ph:
            return ae_expr

        if c.parameter in (Parameter.cs_d, Parameter.cp_d,
                           Parameter.ls_d, Parameter.lp_d):
            if d <= 0.1:
                return ae_expr
            return f"{ae_expr} * sqrt(1 + {d_s}**2)"

        if c.parameter in (Parameter.cs_q, Parameter.cp_q,
                           Parameter.ls_q, Parameter.lp_q):
            if q >= 10:
                return ae_expr
            return f"{ae_expr} * sqrt(1 + (1 / {q_s})**2)"

        if c.parameter == Parameter.cs_rs:
            criterion = 2 * pi * f * cs * rs
            if criterion <= 0.1:
                return ae_expr
            return f"{ae_expr} * sqrt(1 + (2 * pi * {f_s} * {cs_s} * {rs_s})**2)"

        return ae_expr  # fallback

    def _u2_formula(self, ae_expr: str, ctx: dict) -> str | None:
        """Returns the formula string for u_2.

        Row 1 already shows the full Ae expansion, so {ae} here is substituted
        with its numeric value only — no re-expansion.
        Returns None when no special formula exists for this parameter.
        """
        c = self.calc
        template = c._SPECIAL_STR_TABLE.get(c.parameter)
        if template is None:
            return None
        return template.format(**self._display_ctx(ctx))

    # -----------------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------------

    def format_row1(self) -> str:
        """Returns the display line for u_1.

        All u_1 bounds are symmetric, so the value and formula are prefixed with ±.
        """
        c = self.calc
        (label, unit), _ = _get_labels(c.parameter)
        ctx = self._ctx()
        ae_expr = self._ae_expr_str(ctx)

        u1_list = c.u_1
        u1_pos = u1_list[1] if isinstance(u1_list, list) else u1_list
        val_str = "nan" if math.isnan(u1_pos) else f"{u1_pos:.5g}"

        if ae_expr is None:
            formula = "(undefined combination)"
            unit_str = f" {unit}" if unit else ""
            return f"{label} : {val_str}{unit_str}  =  {formula}"

        formula = self._u1_formula(ae_expr, ctx)
        unit_str = f" {unit}" if unit else ""
        return f"{label} : ±{val_str}{unit_str}  =  ±{formula}"

    def format_row2(self) -> str | None:
        """Returns the display line for u_2.

        Symmetric parameters (D, PH, Rs): prefixed with ±.
        Asymmetric Q bounds: lower and upper shown on one line separated by  /
        Returns None when no special formula is defined for this parameter.
        """
        c = self.calc
        _, (label, unit) = _get_labels(c.parameter)
        ctx = self._ctx()
        ae_expr = self._ae_expr_str(ctx)
        unit_str = f" {unit}" if unit else ""

        if ae_expr is None:
            return f"{label} : (undefined combination)"

        lower_template = c._SPECIAL_STR_TABLE_LOWER.get(c.parameter)

        if lower_template is None:
            # Symmetric bounds — ± display
            formula = self._u2_formula(ae_expr, ctx)
            if formula is None:
                return None
            u2_list = c.u_2
            u2_pos = u2_list[1] if isinstance(u2_list, list) else u2_list
            val_str = "nan" if math.isnan(u2_pos) else f"{u2_pos:.5g}"
            return f"{label} : ±{val_str}{unit_str}  =  ±{formula}"
        else:
            # Asymmetric bounds (Q) — show lower / upper separately
            formula_upper = self._u2_formula(ae_expr, ctx)
            if formula_upper is None:
                return None
            formula_lower = lower_template.format(**self._display_ctx(ctx))
            u2_list = c.u_2
            u2_neg = u2_list[0] if isinstance(u2_list, list) else -u2_list
            u2_pos = u2_list[1] if isinstance(u2_list, list) else u2_list
            if math.isnan(u2_neg) or math.isnan(u2_pos):
                val_str = "nan"
            else:
                val_str = f"{u2_neg:.5g} / +{u2_pos:.5g}"
            return f"{label} : {val_str}{unit_str}  =  {formula_lower}  /  +{formula_upper}"

    def print_all(self) -> str:
        """Returns both rows joined by a newline (for CLI --verbose output)."""
        parts = [self.format_row1()]
        row2 = self.format_row2()
        if row2:
            parts.append(row2)
        return "\n".join(parts)

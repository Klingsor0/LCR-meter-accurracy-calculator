from dataclasses import dataclass
from typing import Callable, TypeVar
from enum import Enum

E = TypeVar("E", bound=Enum)

@dataclass
class RangeRule:
    category:  Enum
    condition: Callable[[float], bool]   # single float input, returns bool

def resolve_range(value: float, rules: list[RangeRule]) -> Enum:
    # --- What this function does ---
    # Iterates rules in order, returns the category of the first match.
    # Identical logic to _accuracy_chart() but for a single float.
    # Raises if no rule matches — always add a fallback rule.
    for rule in rules:
        if rule.condition(value):
            return rule.category
    raise ValueError(f"No range category found for value={value}")

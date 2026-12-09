"""Distribution monitoring only; an alarm is not a concept-drift diagnosis."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass


def jensen_shannon(reference: Counter, current: Counter) -> float:
    """Categorical Jensen-Shannon divergence in bits, bounded to [0, 1]."""
    if not reference or not current or sum(reference.values()) <= 0 or sum(current.values()) <= 0:
        raise ValueError("Both windows require observations")
    keys = set(reference) | set(current)
    nr, nc = sum(reference.values()), sum(current.values())
    total = 0.0
    for key in keys:
        p, q = reference[key] / nr, current[key] / nc
        m = (p + q) / 2
        if p:
            total += 0.5 * p * math.log2(p / m)
        if q:
            total += 0.5 * q * math.log2(q / m)
    return min(max(total, 0.0), 1.0)


@dataclass
class DistributionMonitor:
    reference: Counter
    threshold: float
    min_current: int
    persistence: int = 2
    consecutive: int = 0

    def __post_init__(self):
        if not 0 < self.threshold <= 1 or self.min_current < 1 or self.persistence < 1:
            raise ValueError("Threshold, support, and persistence must be explicitly valid")

    def observe(self, current: Counter) -> dict:
        support = sum(current.values())
        if support < self.min_current:
            self.consecutive = 0
            return {"status": "INSUFFICIENT_SUPPORT", "support": support, "statistic": None,
                    "interpretation": "No distribution alarm or performance claim"}
        stat = jensen_shannon(self.reference, current)
        self.consecutive = self.consecutive + 1 if stat > self.threshold else 0
        status = "DISTRIBUTION_ALARM" if self.consecutive >= self.persistence else ("WATCH" if stat > self.threshold else "NORMAL")
        return {"status": status, "support": support, "statistic": stat,
                "threshold": self.threshold, "consecutive": self.consecutive,
                "interpretation": "An input distribution change does not establish a change in accuracy or concept drift"}

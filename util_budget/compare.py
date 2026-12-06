"""Compare baseline vs candidate FPGA utilization reports."""

from __future__ import annotations

from dataclasses import dataclass

from .devices import RESOURCE_ORDER
from .parser import UtilizationReport


@dataclass(frozen=True)
class ResourceDelta:
    name: str
    baseline_used: float
    candidate_used: float
    delta_used: float
    delta_pct: float | None


@dataclass(frozen=True)
class UtilizationDiff:
    baseline: UtilizationReport
    candidate: UtilizationReport
    deltas: tuple[ResourceDelta, ...]
    bloated_resources: tuple[str, ...]


def compare_utilization(
    baseline: UtilizationReport,
    candidate: UtilizationReport,
    max_increase_pct: float = 10.0,
) -> UtilizationDiff:
    """Compare resource usage between baseline and candidate reports."""
    deltas: list[ResourceDelta] = []
    bloated: list[str] = []

    for res_key in RESOURCE_ORDER:
        b = baseline.resources.get(res_key)
        c = candidate.resources.get(res_key)
        if b is None and c is None:
            continue
        b_used = b.used if b else 0.0
        c_used = c.used if c else 0.0
        d_used = c_used - b_used
        d_pct = ((d_used / b_used) * 100.0) if b_used > 0 else None

        if d_pct is not None and d_pct > max_increase_pct:
            bloated.append(res_key)
        elif b_used == 0 and c_used > 0 and max_increase_pct == 0.0:
            bloated.append(res_key)

        deltas.append(
            ResourceDelta(
                name=res_key,
                baseline_used=b_used,
                candidate_used=c_used,
                delta_used=d_used,
                delta_pct=d_pct,
            )
        )

    return UtilizationDiff(
        baseline=baseline,
        candidate=candidate,
        deltas=tuple(deltas),
        bloated_resources=tuple(bloated),
    )

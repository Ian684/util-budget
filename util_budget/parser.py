"""Vivado report_utilization and Yosys stat parser."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from .devices import DEVICE_PRESETS, RESOURCE_ORDER

VALID_ENGINES = ("auto", "vivado", "yosys")

_VIVADO_ROW_RE = re.compile(r"^\|\s*([^|]+?)\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s*\|(?:\s*[0-9.]+\s*\|)?\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*([0-9]+(?:\.[0-9]+)?)\s*\|")
_VIVADO_DEV_RE = re.compile(r"\|\s*Device\s*:\s*([A-Za-z0-9_-]+)")
_YOSYS_CELL_RE = re.compile(r"^\s{2,}([A-Za-z0-9_$\[\]]+)\s+(\d+)\s*$")

_VIVADO_MAP = {
    "slice luts": "LUT",
    "clb luts": "LUT",
    "slice registers": "FF",
    "clb registers": "FF",
    "block ram tile": "BRAM",
    "dsps": "DSP",
    "bonded iob": "IO",
}


class ParseError(ValueError):
    """Raised when a utilization report cannot be parsed."""


@dataclass(frozen=True)
class ResourceUsage:
    name: str
    used: float
    available: int | None

    @property
    def util_pct(self) -> float | None:
        if self.available is None or self.available <= 0:
            return None
        return (self.used / self.available) * 100.0


@dataclass(frozen=True)
class AuditFinding:
    severity: str  # "ERROR" | "WARNING"
    resource: str
    util_pct: float
    message: str


@dataclass(frozen=True)
class UtilizationReport:
    tool: str
    device: str
    resources: dict[str, ResourceUsage]


def detect_engine(text: str) -> str:
    if re.search(r"\|\s*(?:Slice|CLB)\s+LUTs", text, re.IGNORECASE):
        return "vivado"
    if re.search(r"Number of cells:", text, re.IGNORECASE):
        return "yosys"
    raise ParseError("Could not detect utilization report format (expected Vivado .rpt or Yosys stat)")


def _classify_yosys_cell(cell: str) -> tuple[str | None, float]:
    up = cell.upper()
    if "LUT" in up or up in ("$_AND_", "$_OR_", "$_XOR_", "$_NAND_", "$_NOR_", "$_MUX_", "$_NOT_"):
        return "LUT", 1.0
    if "FD" in up or "DFF" in up or up.startswith("SB_DFF") or up == "TRELLIS_FF":
        return "FF", 1.0
    if "RAMB18" in up:
        return "BRAM", 0.5
    if "RAMB" in up or "BRAM" in up or "SB_RAM" in up or "DP16KD" in up:
        return "BRAM", 1.0
    if "DSP" in up or "MULT" in up or "SB_MAC" in up:
        return "DSP", 1.0
    if up in ("IBUF", "OBUF", "IOBUF", "SB_IO", "BB", "OB", "IB"):
        return "IO", 1.0
    return None, 0.0


def _parse_vivado(text: str, budget_override: dict[str, int] | None) -> UtilizationReport:
    device = ""
    resources: dict[str, ResourceUsage] = {}

    for line in text.splitlines():
        m_dev = _VIVADO_DEV_RE.search(line)
        if m_dev and not device:
            device = m_dev.group(1)
            continue

        m_row = _VIVADO_ROW_RE.match(line.strip())
        if not m_row:
            continue
        raw_name = m_row.group(1).rstrip("*").strip().lower()
        res_key = _VIVADO_MAP.get(raw_name)
        if not res_key or res_key in resources:
            continue

        used = float(m_row.group(2))
        avail = int(float(m_row.group(3)))
        if budget_override and res_key in budget_override:
            avail = budget_override[res_key]
        resources[res_key] = ResourceUsage(name=res_key, used=used, available=avail)

    if not resources:
        raise ParseError("No Vivado utilization rows found in report")
    return UtilizationReport(tool="vivado", device=device or "custom", resources=resources)


def _parse_yosys(
    text: str,
    device: str | None,
    budget_override: dict[str, int] | None,
) -> UtilizationReport:
    totals: dict[str, float] = {k: 0.0 for k in RESOURCE_ORDER}
    in_cells = False
    found_any = False

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("Number of cells:"):
            in_cells = True
            continue
        if in_cells:
            if not stripped or stripped.startswith("==="):
                in_cells = False
                continue
            m_cell = _YOSYS_CELL_RE.match(line)
            if not m_cell:
                continue
            cell_name, count = m_cell.group(1), int(m_cell.group(2))
            res_key, weight = _classify_yosys_cell(cell_name)
            if res_key:
                totals[res_key] += count * weight
                found_any = True

    if not found_any:
        raise ParseError("No Yosys cell counts found under 'Number of cells:'")

    preset: dict[str, int] = {}
    dev_name = device or "unspecified"
    if device:
        key = device.lower()
        if key not in DEVICE_PRESETS:
            raise ParseError(f"Unknown device preset {device!r}; available: {sorted(DEVICE_PRESETS)}")
        preset = DEVICE_PRESETS[key]

    resources: dict[str, ResourceUsage] = {}
    for res_key in RESOURCE_ORDER:
        avail = (budget_override or {}).get(res_key, preset.get(res_key))
        resources[res_key] = ResourceUsage(name=res_key, used=totals[res_key], available=avail)

    return UtilizationReport(tool="yosys", device=dev_name, resources=resources)


def parse_utilization(
    text: str,
    engine: str = "auto",
    device: str | None = None,
    budget_override: dict[str, int] | None = None,
) -> UtilizationReport:
    """Parse Vivado or Yosys utilization text."""
    if engine not in VALID_ENGINES:
        raise ParseError(f"Unsupported engine {engine!r}; expected one of {VALID_ENGINES}")

    resolved = detect_engine(text) if engine == "auto" else engine
    if resolved == "vivado":
        rep = _parse_vivado(text, budget_override)
        if device:
            key = device.lower()
            if key not in DEVICE_PRESETS:
                raise ParseError(f"Unknown device preset {device!r}; available: {sorted(DEVICE_PRESETS)}")
            preset = DEVICE_PRESETS[key]
            updated = {
                k: ResourceUsage(k, v.used, (budget_override or {}).get(k, preset.get(k, v.available)))
                for k, v in rep.resources.items()
            }
            return UtilizationReport(tool=rep.tool, device=device, resources=updated)
        return rep

    return _parse_yosys(text, device=device, budget_override=budget_override)


def load_utilization(
    path: Path,
    engine: str = "auto",
    device: str | None = None,
    budget_override: dict[str, int] | None = None,
) -> UtilizationReport:
    if not path.exists():
        raise ParseError(f"Utilization report not found: {path}")
    if path.is_dir():
        raise ParseError(f"Expected a file but got directory: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ParseError(f"Failed to read {path}: {exc}") from exc
    return parse_utilization(text, engine=engine, device=device, budget_override=budget_override)


def evaluate_budget(
    report: UtilizationReport,
    warn_pct: float = 80.0,
    max_pct: float = 100.0,
) -> list[AuditFinding]:
    """Check utilization percentages against warn and max thresholds."""
    findings: list[AuditFinding] = []
    for res_key in RESOURCE_ORDER:
        usage = report.resources.get(res_key)
        if usage is None or usage.util_pct is None:
            continue
        pct = usage.util_pct
        if pct > max_pct:
            findings.append(
                AuditFinding(
                    severity="ERROR",
                    resource=res_key,
                    util_pct=pct,
                    message=f"{res_key} utilization {pct:.1f}% exceeds budget limit ({max_pct:.1f}%)",
                )
            )
        elif pct >= warn_pct:
            findings.append(
                AuditFinding(
                    severity="WARNING",
                    resource=res_key,
                    util_pct=pct,
                    message=f"{res_key} utilization {pct:.1f}% reached warning threshold ({warn_pct:.1f}%)",
                )
            )
    return findings

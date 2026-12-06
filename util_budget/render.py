"""Output formatters (ASCII bars, JSON, Markdown) for util-budget."""

from __future__ import annotations

import json

from .compare import UtilizationDiff
from .devices import RESOURCE_ORDER
from .parser import AuditFinding, UtilizationReport

VALID_FORMATS = ("text", "json", "md")


def _fmt_count(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return f"{int(round(val)):,}"
    return f"{val:,.1f}"


def _ascii_bar(pct: float | None, width: int = 16) -> str:
    if pct is None:
        return "[" + "-" * width + "]"
    clamped = max(0.0, min(100.0, pct))
    filled = int(round((clamped / 100.0) * width))
    return "[" + "#" * filled + "." * (width - filled) + "]"


def render_audit(
    report: UtilizationReport,
    findings: list[AuditFinding],
    fmt: str = "text",
) -> str:
    if fmt not in VALID_FORMATS:
        raise ValueError(f"Unsupported format {fmt!r}; expected one of {VALID_FORMATS}")

    if fmt == "json":
        payload = {
            "tool": report.tool,
            "device": report.device,
            "resources": {
                k: {
                    "used": v.used,
                    "available": v.available,
                    "util_pct": round(v.util_pct, 2) if v.util_pct is not None else None,
                }
                for k, v in report.resources.items()
            },
            "findings": [
                {
                    "severity": f.severity,
                    "resource": f.resource,
                    "util_pct": round(f.util_pct, 2),
                    "message": f.message,
                }
                for f in findings
            ],
        }
        return json.dumps(payload, indent=2)

    if fmt == "md":
        lines = [
            f"# FPGA Utilization Audit (`{report.tool}` · `{report.device}`)",
            "",
            "| Resource | Used | Available | Utilization | Bar |",
            "| --- | ---: | ---: | ---: | --- |",
        ]
        for res_key in RESOURCE_ORDER:
            u = report.resources.get(res_key)
            if u is None:
                continue
            avail_s = f"{u.available:,}" if u.available is not None else "-"
            pct_s = f"{u.util_pct:.1f}%" if u.util_pct is not None else "-"
            lines.append(
                f"| `{u.name}` | {_fmt_count(u.used)} | {avail_s} | `{pct_s}` | `{_ascii_bar(u.util_pct, 12)}` |"
            )
        if findings:
            lines.extend(["", "## Findings", ""])
            for f in findings:
                lines.append(f"- **[{f.severity}]** {f.message}")
        return "\n".join(lines)

    err_cnt = sum(1 for f in findings if f.severity == "ERROR")
    warn_cnt = sum(1 for f in findings if f.severity == "WARNING")
    status = "CLEAN" if not findings else f"{err_cnt} ERROR(S), {warn_cnt} WARNING(S)"

    lines = [
        f"Utilization Budget [{report.tool.upper()} | {report.device}] — Status: {status}",
        "",
    ]
    for res_key in RESOURCE_ORDER:
        u = report.resources.get(res_key)
        if u is None:
            continue
        pct_s = f"{u.util_pct:5.1f}%" if u.util_pct is not None else "    - "
        avail_s = f" / {u.available:,}" if u.available is not None else ""
        lines.append(
            f"  {u.name:<4} {_ascii_bar(u.util_pct)} {pct_s}  ({_fmt_count(u.used)}{avail_s})"
        )

    if findings:
        lines.append("")
        for f in findings:
            lines.append(f"  [{f.severity:<7}] {f.message}")
    return "\n".join(lines)


def render_diff(diff: UtilizationDiff, fmt: str = "text") -> str:
    if fmt not in VALID_FORMATS:
        raise ValueError(f"Unsupported format {fmt!r}; expected one of {VALID_FORMATS}")

    if fmt == "json":
        payload = {
            "bloated_resources": list(diff.bloated_resources),
            "deltas": [
                {
                    "resource": d.name,
                    "baseline_used": d.baseline_used,
                    "candidate_used": d.candidate_used,
                    "delta_used": d.delta_used,
                    "delta_pct": round(d.delta_pct, 2) if d.delta_pct is not None else None,
                }
                for d in diff.deltas
            ],
        }
        return json.dumps(payload, indent=2)

    if fmt == "md":
        verdict = "BLOAT DETECTED" if diff.bloated_resources else "OK"
        lines = [
            f"# Utilization Comparison (`{verdict}`)",
            "",
            "| Resource | Baseline | Candidate | Delta | Delta % |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
        for d in diff.deltas:
            pct_s = f"{d.delta_pct:+.1f}%" if d.delta_pct is not None else "-"
            sign = "+" if d.delta_used > 0 else ""
            lines.append(
                f"| `{d.name}` | {_fmt_count(d.baseline_used)} | {_fmt_count(d.candidate_used)} | "
                f"`{sign}{_fmt_count(d.delta_used)}` | `{pct_s}` |"
            )
        return "\n".join(lines)

    verdict = (
        f"OVER BUDGET (+{', '.join(diff.bloated_resources)})"
        if diff.bloated_resources
        else "OK"
    )
    lines = [
        f"Utilization Compare — Verdict: {verdict}",
        "",
        f"  {'RES':<5} {'BASELINE':>10}  {'CANDIDATE':>10}  {'DELTA':>10}  {'DELTA%':>8}",
        "  " + "-" * 49,
    ]
    for d in diff.deltas:
        sign = "+" if d.delta_used > 0 else ""
        pct_s = f"{d.delta_pct:+.1f}%" if d.delta_pct is not None else "-"
        lines.append(
            f"  {d.name:<5} {_fmt_count(d.baseline_used):>10}  {_fmt_count(d.candidate_used):>10}  "
            f"{sign + _fmt_count(d.delta_used):>10}  {pct_s:>8}"
        )
    return "\n".join(lines)

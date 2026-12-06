"""Command-line interface for util-budget."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from .compare import compare_utilization
from .devices import DEVICE_PRESETS, load_budget_file
from .parser import VALID_ENGINES, ParseError, evaluate_budget, load_utilization
from .render import VALID_FORMATS, render_audit, render_diff


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="util-budget",
        description="Audit Vivado & Yosys FPGA resource utilization against device budgets.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_audit = subparsers.add_parser("audit", help="Analyze utilization and check thresholds")
    p_audit.add_argument("report", type=Path, help="Path to Vivado .rpt or Yosys stat output")
    p_audit.add_argument("--engine", choices=VALID_ENGINES, default="auto")
    p_audit.add_argument(
        "--device",
        choices=sorted(DEVICE_PRESETS),
        default=None,
        help="Optional FPGA device preset for capacity limits",
    )
    p_audit.add_argument("--budget", type=Path, default=None, help="Custom JSON budget file")
    p_audit.add_argument("--warn-pct", type=float, default=80.0, help="Warning threshold %% (default: 80)")
    p_audit.add_argument("--max-pct", type=float, default=100.0, help="Error threshold %% (default: 100)")
    p_audit.add_argument("--format", dest="fmt", choices=VALID_FORMATS, default="text")
    p_audit.add_argument("--strict", action="store_true", help="Exit 1 on ERROR findings")
    p_audit.add_argument("--fail-on-warn", action="store_true", help="With --strict, also fail on WARNING")

    p_cmp = subparsers.add_parser("compare", help="Compare baseline vs candidate utilization")
    p_cmp.add_argument("baseline", type=Path, help="Baseline utilization report")
    p_cmp.add_argument("candidate", type=Path, help="Candidate utilization report")
    p_cmp.add_argument("--engine", choices=VALID_ENGINES, default="auto")
    p_cmp.add_argument(
        "--max-increase-pct",
        type=float,
        default=10.0,
        help="Max allowed relative increase %% per resource before flagging (default: 10)",
    )
    p_cmp.add_argument("--format", dest="fmt", choices=VALID_FORMATS, default="text")
    p_cmp.add_argument("--strict", action="store_true", help="Exit 2 if any resource exceeds --max-increase-pct")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "audit":
            budget = load_budget_file(args.budget) if args.budget else None
            rep = load_utilization(
                args.report,
                engine=args.engine,
                device=args.device,
                budget_override=budget,
            )
            findings = evaluate_budget(rep, warn_pct=args.warn_pct, max_pct=args.max_pct)
            print(render_audit(rep, findings, fmt=args.fmt))
            if args.strict:
                has_err = any(f.severity == "ERROR" for f in findings)
                has_warn = any(f.severity == "WARNING" for f in findings)
                if has_err or (args.fail_on_warn and has_warn):
                    return 1
            return 0

        if args.command == "compare":
            base = load_utilization(args.baseline, engine=args.engine)
            cand = load_utilization(args.candidate, engine=args.engine)
            diff = compare_utilization(base, cand, max_increase_pct=args.max_increase_pct)
            print(render_diff(diff, fmt=args.fmt))
            if args.strict and diff.bloated_resources:
                return 2
            return 0
    except (ParseError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0

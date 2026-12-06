"""Unit tests for util-budget."""

from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from util_budget.cli import main
from util_budget.compare import compare_utilization
from util_budget.devices import load_budget_file
from util_budget.parser import ParseError, evaluate_budget, load_utilization, parse_utilization
from util_budget.render import render_audit, render_diff

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
VIVADO_RPT = EXAMPLES / "vivado_util.rpt"
VIVADO_AFTER = EXAMPLES / "vivado_util_after.rpt"
YOSYS_STAT = EXAMPLES / "yosys_stat.txt"


class ParserAndBudgetTests(unittest.TestCase):
    def test_parse_vivado_report_and_thresholds(self) -> None:
        rep = load_utilization(VIVADO_RPT)
        self.assertEqual(rep.tool, "vivado")
        self.assertEqual(rep.device, "xc7a35ticsg324-1L")
        self.assertEqual(rep.resources["LUT"].used, 16307.0)
        self.assertAlmostEqual(rep.resources["BRAM"].util_pct or 0.0, 84.0, places=2)

        findings = evaluate_budget(rep, warn_pct=80.0, max_pct=100.0)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0].severity, "WARNING")
        self.assertEqual(findings[0].resource, "BRAM")

    def test_parse_yosys_with_device_preset_and_custom_budget(self) -> None:
        rep = load_utilization(YOSYS_STAT, device="ice40up5k")
        self.assertEqual(rep.tool, "yosys")
        self.assertEqual(rep.resources["LUT"].used, 2360.0)
        self.assertEqual(rep.resources["FF"].used, 2400.0)
        self.assertEqual(rep.resources["BRAM"].used, 18.0)
        self.assertEqual(rep.resources["DSP"].used, 6.0)
        self.assertEqual(rep.resources["IO"].used, 18.0)

        with tempfile.TemporaryDirectory() as tmp:
            bpath = Path(tmp) / "budget.json"
            bpath.write_text(json.dumps({"LUT": 2000, "DSP": 4}), encoding="utf-8")
            custom = load_budget_file(bpath)

        rep2 = load_utilization(YOSYS_STAT, device="ice40up5k", budget_override=custom)
        findings = evaluate_budget(rep2, warn_pct=80.0, max_pct=100.0)
        errs = {f.resource for f in findings if f.severity == "ERROR"}
        self.assertEqual(errs, {"LUT", "DSP"})

    def test_rejects_invalid_inputs(self) -> None:
        with self.assertRaises(ParseError):
            parse_utilization("random non-utilization text")
        with self.assertRaises(ParseError):
            load_utilization(EXAMPLES / "missing.rpt")


class CompareAndCliTests(unittest.TestCase):
    def test_compare_detects_bloat(self) -> None:
        base = load_utilization(VIVADO_RPT)
        after = load_utilization(VIVADO_AFTER)
        diff = compare_utilization(base, after, max_increase_pct=10.0)
        self.assertEqual(diff.bloated_resources, ("LUT", "DSP"))

        diff_json = json.loads(render_diff(diff, fmt="json"))
        self.assertEqual(diff_json["bloated_resources"], ["LUT", "DSP"])

    def test_render_and_cli_exit_codes(self) -> None:
        rep = load_utilization(VIVADO_RPT)
        md = render_audit(rep, evaluate_budget(rep), fmt="md")
        self.assertIn("# FPGA Utilization Audit", md)
        self.assertIn("[##########..]", md)

        buf = io.StringIO()
        with redirect_stdout(buf):
            rc_strict_ok = main(["audit", str(VIVADO_RPT), "--strict"])
            rc_strict_warn = main(["audit", str(VIVADO_RPT), "--strict", "--fail-on-warn"])
            rc_cmp_bloat = main(
                ["compare", str(VIVADO_RPT), str(VIVADO_AFTER), "--max-increase-pct", "10", "--strict"]
            )
            rc_cmp_ok = main(
                ["compare", str(VIVADO_RPT), str(VIVADO_AFTER), "--max-increase-pct", "25", "--strict"]
            )
        self.assertEqual(rc_strict_ok, 0)
        self.assertEqual(rc_strict_warn, 1)
        self.assertEqual(rc_cmp_bloat, 2)
        self.assertEqual(rc_cmp_ok, 0)


if __name__ == "__main__":
    unittest.main()

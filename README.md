<!-- banner:start -->
<p align="center"><img src="docs/images/banner.png" alt="util-budget" width="100%"></p>
<!-- banner:end -->

# util-budget

`util-budget` is a zero-dependency Python CLI for auditing FPGA resource utilization (`LUT`, `FF`, `BRAM`, `DSP`, `IO`) from **Vivado `report_utilization`** and **Yosys `stat`** outputs against built-in device presets or custom JSON budgets, and comparing builds for resource bloat.

## At a glance

![util-budget terminal demo](docs/images/demo.gif)

### Quick start

```sh
git clone https://github.com/Ian684/util-budget.git
cd util-budget

# 1. Audit Vivado utilization report (warns >= 80%, errors > 100%)
python -m util_budget audit examples/vivado_util.rpt
python -m util_budget audit examples/vivado_util.rpt --strict --fail-on-warn

# 2. Audit Yosys stat output against a built-in FPGA device preset
python -m util_budget audit examples/yosys_stat.txt --device ice40up5k --format md

# 3. Compare baseline vs candidate builds for resource bloat (exit 2 on regression)
python -m util_budget compare examples/vivado_util.rpt examples/vivado_util_after.rpt --max-increase-pct 10 --strict
```

## Features

- **Vivado & Yosys Support (`--engine auto|vivado|yosys`)**
  - Parses Vivado `Slice/CLB LUTs`, `Slice/CLB Registers`, `Block RAM Tile`, `DSPs`, and `Bonded IOB`.
  - Aggregates Yosys cell counts (`LUT*`, `SB_LUT4`, `FD*`, `SB_DFF*`, `RAMB36`/`RAMB18`, `SB_RAM40_4K`, `DP16KD`, `DSP48*`, `SB_MAC16`, `IBUF`/`OBUF`/`SB_IO`).
- **Built-in Device Presets & Custom Budgets**
  - Presets: `xc7a35t`, `xc7a100t`, `xc7z020`, `ice40up5k`, `ecp5-85f`.
  - Override any limit with `--budget custom.json` (`{"LUT": 15000, "BRAM": 40}`).
- **Regression Comparator (`compare`)**
  - Tracks absolute and relative resource deltas across builds and flags resources exceeding `--max-increase-pct`.
- **CI-Ready Outputs (`--format text|json|md`)**
  - ASCII progress bars in terminal and Markdown, plus structured JSON for automation.

## Development

Requires Python 3.10 or later; the implementation uses only the Python standard library.

```sh
python -m unittest discover -s tests -v
python -m compileall -q util_budget tests
```

## License

Copyright © 2026 Ian684. Licensed under the MIT License; see [LICENSE](LICENSE).

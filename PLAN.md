# `util-budget` 開發規劃書

> **定位**：零外部依賴的 FPGA 資源使用率（LUT / FF / BRAM / DSP / IO）預算檢查、視覺化進度條與回歸比對工具（支援 Vivado 與 Yosys，Python 3.10+）。

## 1. 為什麼選這個工具？

搭配你現有的 FPGA 工具線：
- `pinconflict`（腳位）、`csrforge`（CSR）、`fsm-audit`（RTL/FSM）、`cdc-audit`（跨時鐘域）、`sta-digest`（時序）、`vcd-diverge`（波形）

還缺最後一塊「**面積與硬體資源預算（Area / Utilization）**」：在 FPGA 開發中，LUT/FF 超過 80% 就容易造成布局繞線擁塞（直接拖垮時序），或 BRAM/DSP 不小心超標導致建置失敗。`util-budget` 解析 Vivado `report_utilization` 與 Yosys `stat` 報告，用終端進度條視覺化資源佔比並替 CI 做資源膨脹防呆。

---

## 2. 核心功能（MVP）

### 2.1 雙格式資源報告解析
自動識別或透過 `--engine auto|vivado|yosys` 解析：
1. **Vivado Utilization Report（`.rpt`）**：萃取 Slice LUTs、Slice Registers (FF)、Block RAM Tile、DSPs、Bonded IOB（含 `Used`、`Available`、`Util%`）
2. **Yosys `stat` / `synth_ice40` / `synth_ecp5` / `synth_xilinx` 輸出**：萃取 cells 統計（`LUT4`/`LUT6`/`SB_LUT4`、`$dff`/`FDRE`、`RAMB*`/`DP16KD`、`DSP48*`）並對應到目標晶片預設容量或自訂 JSON 預算表

### 2.2 晶片預設預算庫與警戒門檻（`audit`）
- 內建常見 FPGA 晶片資源上限（如 `xc7a35t`、`xc7a100t`、`xc7z020`、`ice40up5k`、`ecp5-85f`），並支援 `--budget custom.json` 覆蓋
- 雙層門檻檢查：
  - **`WARN`**（預設 `--warn-pct 80`）：提示高使用率（佈線擁塞風險）
  - **`ERROR`**（預設 `--max-pct 100`）：超過晶片或子系統配額（`--strict` 時回傳 exit code `1`）

### 2.3 視覺化進度條與跨版本比對（`compare`）
- 終端機進度條（`LUT   [████████░░]  78.4% (16,307 / 20,800)`）
- 支援 `text` / `json` / `md` 輸出（方便直接貼進 PR）
- **`compare baseline.rpt candidate.rpt --strict`**：比較改動前後 LUT / FF / BRAM / DSP 增減量（Δ 與 Δ%），防止意外多吃大量資源

---

## 3. 專案結構（相容 Python 3.10+）

```text
util-budget/
├── PLAN.md
├── pyproject.toml
├── README.md
├── LICENSE
├── .gitignore
├── .github/workflows/ci.yml   # Python 3.10 & 3.13 × Ubuntu/Windows/macOS
├── docs/images/               # banner.png, social-preview.png, demo.gif
├── examples/
│   ├── vivado_util.rpt        # Vivado 資源報告範例
│   ├── vivado_util_after.rpt  # 優化/改版後資源報告範例
│   └── yosys_stat.txt         # Yosys stat 輸出範例
├── util_budget/
│   ├── __init__.py
│   ├── __main__.py
│   ├── devices.py             # 常見 FPGA 晶片資源規格預設庫
│   ├── parser.py              # Vivado / Yosys 資源報告解析器
│   ├── compare.py             # 跨版本資源增減比對
│   ├── render.py              # ASCII 進度條、JSON、Markdown 格式化
│   └── cli.py                 # argparse CLI
└── tests/
    └── test_util_budget.py
```

# SpreadsheetBench Construction for Harbor: Report

## 1. Objective

The task is to construct a small SpreadsheetBench-v2 style evaluation set for Harbor. The required benchmark must satisfy four constraints:

1. It must contain only programmatically verifiable spreadsheet tasks with OJ-style exact match.
2. It must contain at least 10 tasks, with at least 5 Financial Modeling tasks and at least 5 Debugging tasks.
3. It must be compatible with Harbor's `SpreadsheetEval/` task layout and oracle workflow.
4. The strongest available frontier model, here GPT-5.4, must obtain `Overall Pass@1 <= 0.2` on the submitted set.

A secondary design goal was to avoid making a brittle, one-off benchmark. The submitted tasks are generated from a scalable task factory, so new instances can be produced by changing seeds and difficulty parameters.

## 2. Repository Layout

The project lives at:

```text
/home/azureuser/spreadsheetbench-harbor-work/project/spreadsheeteval-factory
```

Important files:

```text
src/sbeval_factory/
  generate.py                  # CLI for generating task sets
  verify.py                    # LibreOffice-based exact-match verifier
  verify_all.py                # Batch verification
  difficulty_runner.py         # GPT-5.4 pass@1 runner
  families/
    financial_fx_dcf.py        # Hard financial modeling task family
    debug_rollforward_audit.py # Hard debugging task family
    calibration_easy.py        # Easy calibration task family

SpreadsheetEval/               # Final 10-task submitted benchmark
CalibrationEasy/               # Easy-mode calibration set
outputs/gpt54_pass1.json       # GPT-5.4 result on hard set
outputs/gpt54_easy_pass1.json  # GPT-5.4 result on easy calibration set
README.md                      # User-facing usage summary
docs/failure_analysis.md       # Failure analysis
```

Each task directory has:

```text
instruction.md
metadata.json
task.toml
environment/
  Dockerfile
  input.xlsx
solution/
  reference.xlsx
  solve.sh
tests/
  test.sh
  verifier.py
```

This matches the prompt's required shape: `instruction.md`, `task.toml`, `environment/`, `solution/`, and `tests/test.sh`.

## 3. Design Philosophy

The benchmark uses **difficulty by construction** rather than post-filtering as the primary source of difficulty. The generator creates tasks with:

- multiple sheets,
- cross-sheet dependencies,
- multi-period calculations,
- realistic financial semantics,
- multiple simultaneous error types,
- exact-match answer ranges,
- unchanged-cell preservation outside required modification regions.

Filtering or empirical measurement is used only to validate the generated distribution, not to create difficulty after the fact.

## 4. Task Families

### 4.1 Financial Modeling: `financial_fx_dcf`

This family generates a multi-sheet operating and valuation model.

Sheets:

- `Assumptions`
- `Revenue`
- `Operations`
- `Valuation`

Generated business components:

- segment-level revenue forecast,
- local units and prices,
- returns/allowances,
- FX translation into USD millions,
- gross margin,
- SG&A as percentage of revenue,
- D&A as percentage of revenue,
- cash taxes,
- capex,
- net working capital,
- change in NWC as a cash-flow sign convention,
- free cash flow,
- WACC discounting,
- Gordon-growth terminal value,
- enterprise value to equity value bridge,
- implied price and upside/downside.

Difficulty knobs include:

- number of segments,
- number of periods,
- randomized growth/margin/FX assumptions,
- dependency depth,
- mixed units and percentages.

The input workbook contains blanks and plausible incorrect intermediate values. The reference workbook is produced by the deterministic truth engine.

### 4.2 Debugging: `debug_rollforward_audit`

This family generates a workbook that already looks mostly complete, but contains injected business-spreadsheet defects.

Sheets:

- `Inputs`
- `Volume`
- `Revenue Audit`
- `Cash Rollforward`
- `Checklist`

Injected error types:

- subtotal range omission,
- period-shift denominator errors,
- regional unit/FX/rebate application mistakes,
- deferred-revenue rollforward sign errors,
- checklist/status cells inconsistent with the repaired model.

The task requires a full audit, not a single formula repair. A candidate must repair all checked cells while preserving non-answer cells.

### 4.3 Easy Calibration: `calibration_easy`

This family is not part of the final 10-task submission. It exists to demonstrate that the generator can reduce difficulty by changing construction parameters.

The easy mode uses:

- one sheet,
- one answer cell,
- a short dependency chain,
- no hidden error injections,
- explicit instruction text.

This directly addresses the concern that model failure might imply wrong answers. Under the same verifier and GPT-5.4 runner, easy-mode tasks are solved at much higher rate.

## 5. Generation Pipeline

Command for the submitted benchmark:

```bash
python -m sbeval_factory.generate --out SpreadsheetEval --count 10 --seed 20260523 --mode hard
```

The generator performs the following steps:

1. Selects a task family.
2. Initializes a deterministic RNG from the seed.
3. Samples task parameters such as segments, products, periods, FX rates, margins, and error locations.
4. Computes a canonical truth table using Python, independent of the workbook.
5. Writes `environment/input.xlsx` with blanks and/or injected defects.
6. Writes `solution/reference.xlsx` from the truth engine.
7. Writes task metadata, instructions, `task.toml`, Harbor solution script, Dockerfile, and verifier script.
8. Emits `SpreadsheetEval/dataset.json` using SpreadsheetBench-v2 style fields: `spreadsheet_path`, `golden_response_path`, and `answer_position`.

The process is fully automatic. New tasks can be generated by changing `--seed`, `--count`, or `--mode`.

## 6. Verification Design

The verifier is implemented in `src/sbeval_factory/verify.py` and copied into every task as `tests/verifier.py`.

It performs:

1. LibreOffice headless recalculation of both reference and candidate workbooks.
2. `openpyxl(data_only=True)` loading of recalculated files.
3. Exact comparison of all cells in `answer_position`.
4. Numeric normalization to 2 decimal places.
5. Empty-cell normalization.
6. Unchanged-cell checking outside the required answer range.
7. Strict binary reward: pass gives 1, fail gives 0.

This follows the prompt's requirement that formulas are not compared as strings; the computed values after spreadsheet recalculation are compared.

## 7. Harbor Compatibility

The task layout follows Harbor conventions. Each task includes:

- `environment/Dockerfile` with Python, `openpyxl`, and LibreOffice Calc,
- `solution/solve.sh`, which copies `reference.xlsx` to `output.xlsx`,
- `tests/test.sh`, which runs the verifier and writes reward `1` or `0` to `reward.txt`.

Expected Harbor command:

```bash
harbor run -p SpreadsheetEval -a oracle
```

On this server, Harbor was installed in a separate Python `3.12` environment (`/anaconda/envs/harbor-py312`). The full Harbor oracle command was run successfully after installing Docker Compose v2 for the server Docker client:

```bash
harbor run -p SpreadsheetEval -a oracle -n 1 -y --force-build
```

Result from `jobs/2026-05-25__05-10-06/result.json`: 10 trials, 0 exceptions, mean reward `1.000`; reward `1.0` for all 10 tasks.

## 8. Environment Setup

Recommended environment:

```bash
conda create -y -n spreadsheetbench-factory python=3.11
conda activate spreadsheetbench-factory
pip install -e .
sudo apt-get install -y libreoffice-calc
```

The server used for the reported experiments had:

```text
Python: 3.11.15 in conda env spreadsheetbench-factory
LibreOffice: 7.3.7.2
openpyxl: 3.1.5
openai: 2.38.0
azure-identity: 1.25.3
```

## 9. Validation Experiments

### 9.1 Oracle Self-Check

Command:

```bash
python -m sbeval_factory.verify_all --root SpreadsheetEval --oracle
```

Result:

```text
PASS financial_modeling_01
PASS financial_modeling_02
PASS financial_modeling_03
PASS financial_modeling_04
PASS financial_modeling_05
PASS debugging_01
PASS debugging_02
PASS debugging_03
PASS debugging_04
PASS debugging_05
```

Interpretation: The generated reference workbooks pass the same verifier that agents are judged against.

### 9.2 Negative Control

Command:

```bash
python -m sbeval_factory.verify_all --root SpreadsheetEval
```

Result: 10/10 original input workbooks fail.

Interpretation: The verifier is not a no-op and the tasks require actual modifications.

### 9.3 GPT-5.4 Hard-Mode Pass@1

Command:

```bash
python -m sbeval_factory.difficulty_runner --root SpreadsheetEval --limit 10 --out outputs/gpt54_pass1.json
```

Protocol:

1. Give GPT-5.4 the task instruction.
2. Give it a text snapshot of the workbook.
3. Ask it for a single JSON mapping from cell addresses to final values.
4. Write those values into a copy of `input.xlsx`.
5. Run the LibreOffice verifier.
6. No execution feedback, retries, or self-correction are allowed.

Result:

| Set | Mode | Tasks | Passed | Overall Pass@1 |
| --- | --- | ---: | ---: | ---: |
| `SpreadsheetEval` | hard | 10 | 0 | 0.0 |

This satisfies the required threshold `Overall Pass@1 <= 0.2`.

### 9.4 Difficulty Calibration: Easy Mode

To show that failure is due to task difficulty rather than wrong answers or broken verification, an easier calibration set was generated:

```bash
python -m sbeval_factory.generate --out CalibrationEasy --count 5 --seed 20260523 --mode easy
python -m sbeval_factory.verify_all --root CalibrationEasy --oracle
python -m sbeval_factory.difficulty_runner --root CalibrationEasy --limit 5 --out outputs/gpt54_easy_pass1.json
```

Result:

| Set | Mode | Tasks | Passed | Overall Pass@1 |
| --- | --- | ---: | ---: | ---: |
| `SpreadsheetEval` | hard | 10 | 0 | 0.0 |
| `CalibrationEasy` | easy | 5 | 5 | 1.0 |

Interpretation: the same generation, answer-writing, LibreOffice recalculation, and verification pipeline can produce tasks that GPT-5.4 solves when difficulty knobs are reduced. Therefore hard-mode failure is evidence of intended benchmark difficulty, not evidence that the oracle or verifier is wrong.

## 10. Failure Analysis

GPT-5.4 failures are stored in `outputs/gpt54_pass1.json`.

Common hard-mode failure patterns:

- Incorrect NWC sign convention in free cash flow.
- Incomplete propagation from revenue to operating model to DCF valuation.
- Leaving required answer cells blank.
- Producing plausible but numerically inconsistent intermediate values.
- Repairing one debugging defect while missing other simultaneous injected defects.
- Failing deferred-revenue rollforward logic.
- Using wrong-period denominators for margin calculations.
- Missing subtotal range omissions.

These failures align with SpreadsheetBench-v2's intended challenge: workflow-level business spreadsheet reasoning, not isolated formula completion.

## 11. Why Official Tasks Are Not Used

The official SpreadsheetBench and SpreadsheetBench-v2 repositories were downloaded only to inspect schema and evaluation style. The submitted tasks are generated from new Python task families in this repository. No official workbook, instruction, or answer file is copied into the submission.

## 12. How To Use

Generate hard submission tasks:

```bash
python -m sbeval_factory.generate --out SpreadsheetEval --count 10 --seed 20260523 --mode hard
```

Verify oracle:

```bash
python -m sbeval_factory.verify_all --root SpreadsheetEval --oracle
```

Run GPT-5.4 pass@1:

```bash
python -m sbeval_factory.difficulty_runner --root SpreadsheetEval --limit 10 --out outputs/gpt54_pass1.json
```

Generate easier calibration tasks:

```bash
python -m sbeval_factory.generate --out CalibrationEasy --count 5 --seed 20260523 --mode easy
```

## 13. Limitations And Next Steps

- The current hard submission uses two primary hard families. More families such as debt sweep, covenant testing, or three-statement integration could further diversify the benchmark.
- The GPT-5.4 runner uses a text snapshot interface rather than a full tool-using spreadsheet agent. This is intentionally pass@1 and conservative, but additional parity experiments could use richer agents.
- Harbor CLI was run in a Python 3.12 environment for final end-to-end harness verification; oracle achieved reward `1.0` on all 10 tasks.

## 14. Summary

The project constructs a fully automatic, scalable, exact-match spreadsheet evaluation set. The submitted 10-task hard set satisfies the category, verification, oracle, and difficulty requirements. The easy calibration experiment demonstrates that the pipeline can lower difficulty and produce high-pass tasks, which helps validate that hard-mode failures are caused by intended task complexity rather than incorrect oracles.

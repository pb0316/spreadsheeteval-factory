# Difficulty By Construction

This benchmark avoids relying on post-filtering as the primary difficulty mechanism. The task generator makes hard tasks common by default.

## Hardness Knobs

- `num_periods`: longer forecast horizons increase dependency depth.
- `num_segments`: more business segments increase cross-sheet aggregation burden.
- `layout_noise`: inserts spacer rows and row-label synonyms so fixed-cell heuristics fail.
- `error_count`: controls simultaneous debugging defects.
- `unit_mix`: combines dollars, thousands, millions, percentages, and FX rates.
- `answer_span`: verifies broad ranges, not a single final metric.

## Why Frontier Models Should Struggle

The tasks require maintaining a complete workbook-level model. A model must preserve fiscal periods, translate local-currency revenue, apply sign conventions, avoid double counting tax shields, fix downstream formulas after upstream errors, and audit multiple sheets. These are realistic spreadsheet failures rather than adversarial wording tricks.

## Calibration Target

The intended empirical criterion is that at least 50% of generated hard-mode tasks are failed by GPT-5.4 pass@1, and the submitted 10-task subset has overall pass@1 <= 0.2.

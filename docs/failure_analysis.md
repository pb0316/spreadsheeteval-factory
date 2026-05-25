# Failure Analysis

GPT-5.4 pass@1 was 0/10 on the generated set. The common failure pattern was partial local repair without preserving the full workbook dependency graph.

## Financial Modeling

The model often filled many answer cells but failed exact match because it used plausible spreadsheet finance rules inconsistently. Typical misses included treating increases in net working capital as inflows, leaving required blank cells unfilled, and producing DCF outputs that were not tied to upstream revenue and operating assumptions.

## Debugging

The model failed to repair all injected defects simultaneously. It often addressed a visible subtotal or cash rollforward issue while missing period-shift denominators, rebate/FX application, or checklist status cells.

## Verification

Failures are determined by the same verifier used for oracle validation: LibreOffice recalculation, rounded numeric comparison, and unchanged-cell preservation outside the required modification ranges.

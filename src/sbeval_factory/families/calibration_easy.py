from __future__ import annotations
import random
from pathlib import Path
from openpyxl import Workbook
from sbeval_factory.schemas import TaskSpec
from sbeval_factory.workbook import title, header_row, label, save_wb


def build(seed: int, task_id: str, task_dir: Path) -> TaskSpec:
    rng = random.Random(seed)
    revenue = rng.randint(800, 1800)
    gross_margin = round(rng.uniform(0.35, 0.58), 2)
    opex = rng.randint(120, 360)
    tax_rate = round(rng.uniform(0.18, 0.28), 2)
    gross_profit = round(revenue * gross_margin, 2)
    ebit = round(gross_profit - opex, 2)
    tax = round(max(0, ebit * tax_rate), 2)
    net_income = round(ebit - tax, 2)
    answer = "'Summary'!B10:B10"

    def fill(wb, oracle: bool):
        wb.remove(wb.active)
        ws = wb.create_sheet('Summary')
        title(ws, 'A1', 'Simple Income Statement Calibration Task')
        header_row(ws, 3, ['Metric', 'Value'])
        rows = [
            ('Revenue', revenue),
            ('Gross margin', gross_margin),
            ('Gross profit', gross_profit),
            ('Operating expenses', opex),
            ('EBIT', ebit),
            ('Tax rate', tax_rate),
            ('Net income', net_income if oracle else None),
        ]
        for r, (name, val) in enumerate(rows, 4):
            ws.cell(r, 1, name)
            ws.cell(r, 2, val)

    for name, oracle in [('environment/input.xlsx', False), ('solution/reference.xlsx', True)]:
        wb = Workbook()
        fill(wb, oracle)
        save_wb(wb, task_dir / name)

    instr = (
        'Complete the single missing value in the Summary sheet. Net income equals '
        'Revenue times Gross margin, minus Operating expenses, minus taxes. Taxes equal '
        'max(0, EBIT times Tax rate). Return the final numeric value in Summary!B10.'
    )
    return TaskSpec(
        task_id,
        'calibration_easy',
        'Financial Modeling',
        instr,
        answer,
        {'mode': 'easy', 'num_sheets': 1, 'answer_cells': 1, 'dependency_depth': 3, 'error_types': []},
        seed,
    )

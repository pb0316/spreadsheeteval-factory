from __future__ import annotations
from pathlib import Path
from typing import Iterable, Any
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Border, Side, Alignment
from openpyxl.utils import get_column_letter

HEADER = PatternFill("solid", fgColor="1F4E78")
SUBHEADER = PatternFill("solid", fgColor="D9EAF7")
THIN = Side(style="thin", color="D9E2F3")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

def style_sheet(ws, freeze="B2"):
    ws.freeze_panes = freeze
    for row in ws.iter_rows():
        for c in row:
            c.border = BORDER
            c.alignment = Alignment(vertical="center")
    for col in range(1, ws.max_column + 1):
        ws.column_dimensions[get_column_letter(col)].width = 14

def title(ws, cell: str, text: str):
    ws[cell] = text
    ws[cell].font = Font(bold=True, size=14, color="FFFFFF")
    ws[cell].fill = HEADER

def header_row(ws, row: int, labels: Iterable[Any], start_col: int = 1):
    for i, label in enumerate(labels, start_col):
        c = ws.cell(row=row, column=i, value=label)
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = HEADER
        c.alignment = Alignment(horizontal="center")

def label(ws, row: int, col: int, value: Any):
    c = ws.cell(row=row, column=col, value=value)
    c.font = Font(bold=True)
    c.fill = SUBHEADER

def money_fmt(ws):
    for row in ws.iter_rows():
        for c in row:
            if isinstance(c.value, (int, float)):
                c.number_format = '#,##0.00'

def save_wb(wb: Workbook, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    for ws in wb.worksheets:
        style_sheet(ws)
        money_fmt(ws)
    wb.save(path)

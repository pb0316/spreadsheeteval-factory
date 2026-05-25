from __future__ import annotations
import argparse, json, re, shutil, subprocess, tempfile
from pathlib import Path
from openpyxl import load_workbook

CELL_RE = re.compile(r"^'?([^'!]+)'?!([A-Z]+\d+(?::[A-Z]+\d+)?)$")

def first_existing(*paths: Path) -> Path:
    for path in paths:
        if path.exists():
            return path
    joined = ", ".join(str(path) for path in paths)
    raise FileNotFoundError(f"None of the expected paths exists: {joined}")

def col_to_num(s: str) -> int:
    n = 0
    for ch in s:
        n = n * 26 + ord(ch) - 64
    return n

def split_cell(cell: str):
    m = re.match(r"([A-Z]+)(\d+)", cell)
    return col_to_num(m.group(1)), int(m.group(2))

def num_to_col(c: int) -> str:
    name = ""
    while c:
        c, rem = divmod(c - 1, 26)
        name = chr(65 + rem) + name
    return name

def iter_cells(range_expr: str):
    if ':' not in range_expr:
        yield range_expr
        return
    a, b = range_expr.split(':')
    ca, ra = split_cell(a)
    cb, rb = split_cell(b)
    for r in range(ra, rb + 1):
        for c in range(ca, cb + 1):
            yield f"{num_to_col(c)}{r}"

def answer_cell_set(answer_position: str) -> set[tuple[str, str]]:
    cells = set()
    for part in answer_position.split(','):
        part = part.strip()
        if not part:
            continue
        m = CELL_RE.match(part)
        if not m:
            raise ValueError(f"Cannot parse answer range: {part}")
        sheet, rng = m.group(1), m.group(2)
        for cell in iter_cells(rng):
            cells.add((sheet, cell))
    return cells

def normalize(v):
    if v is None or v == "":
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 2)
    if isinstance(v, str):
        s = v.strip()
        try:
            return round(float(s), 2)
        except ValueError:
            return s
    return v

def soffice_path() -> str:
    path = shutil.which('soffice') or shutil.which('libreoffice')
    if not path:
        raise RuntimeError('LibreOffice/soffice is required for verification but was not found on PATH.')
    return path

def recalc_with_libreoffice(path: Path) -> Path:
    path = path.resolve()
    soffice = soffice_path()
    tmp = Path(tempfile.mkdtemp(prefix='sbeval_recalc_'))
    work = tmp / path.name
    shutil.copy2(path, work)
    outdir = tmp / 'out'
    outdir.mkdir()
    cmd = [soffice, '--headless', '--nologo', '--nodefault', '--nofirststartwizard', '--nolockcheck', '-env:UserInstallation=file://' + str(tmp / 'profile'), '--convert-to', 'xlsx:Calc MS Excel 2007 XML', '--outdir', str(outdir), str(work)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f'LibreOffice recalculation failed: {result.stderr or result.stdout}')
    converted = outdir / path.name
    if not converted.exists():
        alt = list(outdir.glob('*.xlsx'))
        if not alt:
            raise RuntimeError(f'LibreOffice did not produce a recalculated xlsx for {path}')
        converted = alt[0]
    return converted

def compare(reference: Path, candidate: Path, answer_position: str, input_file: Path | None = None, check_unchanged: bool = True):
    recalc_ref = recalc_with_libreoffice(reference)
    recalc_cand = recalc_with_libreoffice(candidate)
    ref = load_workbook(recalc_ref, data_only=True)
    cand = load_workbook(recalc_cand, data_only=True)
    failures = []
    answer_cells = answer_cell_set(answer_position)
    for sheet, cell in sorted(answer_cells):
        if sheet not in cand.sheetnames:
            failures.append(f"Missing sheet {sheet}")
            continue
        rv = normalize(ref[sheet][cell].value)
        cv = normalize(cand[sheet][cell].value)
        if rv != cv:
            failures.append(f"{sheet}!{cell}: expected {rv!r}, got {cv!r}")
            if len(failures) >= 25:
                return False, failures
    if check_unchanged and input_file is not None:
        base = load_workbook(recalc_with_libreoffice(input_file), data_only=True)
        for sheet in base.sheetnames:
            if sheet not in cand.sheetnames:
                failures.append(f"Missing original sheet {sheet}")
                continue
            ws_base, ws_cand = base[sheet], cand[sheet]
            max_row = max(ws_base.max_row, ws_cand.max_row)
            max_col = max(ws_base.max_column, ws_cand.max_column)
            for row in range(1, max_row + 1):
                for col in range(1, max_col + 1):
                    cell = f"{num_to_col(col)}{row}"
                    if (sheet, cell) in answer_cells:
                        continue
                    bv = normalize(ws_base[cell].value)
                    cv = normalize(ws_cand[cell].value)
                    if bv != cv:
                        failures.append(f"Unchanged-cell violation {sheet}!{cell}: input {bv!r}, candidate {cv!r}")
                        if len(failures) >= 25:
                            return False, failures
    return not failures, failures

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument('--task-dir', type=Path, required=True)
    p.add_argument('--candidate', type=Path, default=None)
    p.add_argument('--no-unchanged-check', action='store_true')
    args = p.parse_args(argv)
    tests_dir = Path(__file__).resolve().parent
    metadata_path = first_existing(
        args.task_dir / 'metadata.json',
        tests_dir / 'metadata.json',
    )
    reference_path = first_existing(
        args.task_dir / 'solution/reference.xlsx',
        Path('/solution/reference.xlsx'),
        tests_dir / 'reference.xlsx',
    )
    input_path = first_existing(
        args.task_dir / 'environment/input.xlsx',
        args.task_dir / 'input.xlsx',
        Path('/app/input.xlsx'),
    )
    meta = json.loads(metadata_path.read_text())
    candidate = args.candidate or args.task_dir / 'output.xlsx'
    if not candidate.exists():
        print(f'FAILED\nCandidate workbook not found: {candidate}')
        return 1
    ok, failures = compare(
        reference_path,
        candidate,
        meta['answer_position'],
        input_file=input_path,
        check_unchanged=not args.no_unchanged_check,
    )
    if not ok:
        print('FAILED')
        print('\n'.join(failures))
        return 1
    print('PASSED')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())

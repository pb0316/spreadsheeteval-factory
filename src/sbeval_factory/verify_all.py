from __future__ import annotations
import argparse, json, shutil, tempfile
from pathlib import Path
from sbeval_factory.verify import compare

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=Path('SpreadsheetEval'))
    p.add_argument('--oracle', action='store_true', help='copy reference.xlsx to a temp output.xlsx and verify it')
    args=p.parse_args(argv)
    data=json.loads((args.root/'dataset.json').read_text())
    failures=[]
    for item in data:
        task=args.root/item['id']
        if args.oracle:
            tmp = Path(tempfile.mkdtemp(prefix='sbeval_oracle_'))/'output.xlsx'
            shutil.copy2(task/'solution/reference.xlsx', tmp)
            candidate = tmp
        else:
            candidate = task/'environment/input.xlsx'
        ok, msgs=compare(task/'solution/reference.xlsx', candidate, item['answer_position'], input_file=task/'environment/input.xlsx')
        print(('PASS' if ok else 'FAIL'), item['id'])
        if not ok:
            failures.append((item['id'], msgs[:5]))
    if failures:
        for tid,msgs in failures:
            print('---', tid)
            print('\n'.join(msgs))
        return 1
    return 0

if __name__ == '__main__':
    raise SystemExit(main())

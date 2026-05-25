from __future__ import annotations
import argparse, json, re, shutil, tempfile
from pathlib import Path
from openpyxl import load_workbook
from openai import AzureOpenAI
from azure.identity import ManagedIdentityCredential, get_bearer_token_provider
from sbeval_factory.verify import compare, answer_cell_set

ENDPOINT = "https://aiops-poland-resource.cognitiveservices.azure.com/"
DEPLOYMENT = "gpt-5.4"
API_VERSION = "2024-12-01-preview"
MANAGED_IDENTITY = "258f6dab-3e80-4254-83e3-bfb24a9ae8d9"

def client():
    credential = ManagedIdentityCredential(client_id=MANAGED_IDENTITY)
    token_provider = get_bearer_token_provider(credential, "https://cognitiveservices.azure.com/.default")
    return AzureOpenAI(api_version=API_VERSION, azure_endpoint=ENDPOINT, azure_ad_token_provider=token_provider)

def workbook_text(path: Path, max_rows=80, max_cols=14) -> str:
    wb = load_workbook(path, data_only=True)
    chunks=[]
    for ws in wb.worksheets:
        chunks.append(f"Sheet: {ws.title}")
        rows=[]
        for r in range(1, min(ws.max_row, max_rows)+1):
            vals=[]
            for c in range(1, min(ws.max_column, max_cols)+1):
                v=ws.cell(r,c).value
                vals.append('' if v is None else str(v))
            if any(vals):
                rows.append('\t'.join(vals))
        chunks.append('\n'.join(rows))
    return '\n\n'.join(chunks)

def extract_json(text: str):
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    if not m:
        m = re.search(r"(\{.*\})", text, re.S)
    if not m:
        return {}
    try:
        return json.loads(m.group(1))
    except Exception:
        return {}

def write_candidate(input_file: Path, out_file: Path, answers: dict[str, object]):
    wb = load_workbook(input_file)
    for key, value in answers.items():
        if '!' not in key:
            continue
        sheet, cell = key.split('!', 1)
        sheet = sheet.strip("'")
        if sheet in wb.sheetnames:
            wb[sheet][cell] = value
    wb.save(out_file)

def run_task(c, root: Path, item: dict, out_dir: Path):
    task = root / item['id']
    prompt = f"""You are solving an Excel spreadsheet benchmark task. Return ONLY a JSON object mapping cell addresses to final values, like {{"'Sheet'!B4": 123.45}}. Do not explain.

Instruction:
{item['instruction']}

Answer cells/ranges to fill:
{item['answer_position']}

Workbook snapshot with current values:
{workbook_text(task/'environment/input.xlsx')}
"""
    resp = c.chat.completions.create(
        model=DEPLOYMENT,
        messages=[{"role":"system","content":"You are a spreadsheet modeling agent. Output only JSON cell-value mappings."},{"role":"user","content":prompt}],
        max_completion_tokens=8192,
        temperature=0,
        seed=42,
    )
    text = resp.choices[0].message.content or ''
    answers = extract_json(text)
    out_file = out_dir / f"{item['id']}_output.xlsx"
    write_candidate(task/'environment/input.xlsx', out_file, answers)
    ok, msgs = compare(task/'solution/reference.xlsx', out_file, item['answer_position'], input_file=task/'environment/input.xlsx')
    return {"id": item['id'], "passed": bool(ok), "num_answers": len(answers), "raw_response": text[:4000], "failures": msgs[:10]}

def main(argv=None):
    p=argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=Path('SpreadsheetEval'))
    p.add_argument('--limit', type=int, default=10)
    p.add_argument('--out', type=Path, default=Path('outputs/gpt54_pass1.json'))
    args=p.parse_args(argv)
    data=json.loads((args.root/'dataset.json').read_text())[:args.limit]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    out_dir=args.out.parent/'gpt54_workbooks'
    out_dir.mkdir(parents=True, exist_ok=True)
    c=client()
    results=[]
    for item in data:
        print('RUN', item['id'], flush=True)
        try:
            res=run_task(c,args.root,item,out_dir)
        except Exception as e:
            res={"id": item['id'], "passed": False, "error": repr(e)}
        print(('PASS' if res.get('passed') else 'FAIL'), item['id'], flush=True)
        results.append(res)
        args.out.write_text(json.dumps({"model": DEPLOYMENT, "results": results}, indent=2))
    score=sum(1 for r in results if r.get('passed'))/len(results) if results else 0
    args.out.write_text(json.dumps({"model": DEPLOYMENT, "overall_pass_at_1": score, "results": results}, indent=2))
    print('overall_pass_at_1', score)

if __name__ == '__main__':
    main()

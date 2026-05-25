from __future__ import annotations
import random
from pathlib import Path
from openpyxl import Workbook
from sbeval_factory.schemas import TaskSpec
from sbeval_factory.workbook import title, header_row, label, save_wb

PRODUCTS = ["Alpha", "Bravo", "Coda", "Delta", "Echo", "Flux", "Gala", "Helio"]
REGIONS = ["US", "EU", "LATAM", "APAC"]

def build(seed: int, task_id: str, task_dir: Path) -> TaskSpec:
    rng = random.Random(seed)
    periods = [f"Q{i} FY27" for i in range(1,5)] + [f"Q{i} FY28" for i in range(1,5)]
    products = rng.sample(PRODUCTS, rng.randint(5,7))
    regions = rng.sample(REGIONS, rng.randint(3,4))
    price = {(p,r): round(rng.uniform(18,140),2) for p in products for r in regions}
    rebate = {r: round(rng.uniform(0.015,0.095),4) for r in regions}
    cogs_pct = {p: round(rng.uniform(0.38,0.68),4) for p in products}
    fx = {r: round(rng.uniform(0.78,1.22),4) for r in regions}
    units = {(p,r): [rng.randint(800,4500) for _ in periods] for p in products for r in regions}

    def calc():
        rev = {p:[0.0]*len(periods) for p in products}
        gross = {p:[0.0]*len(periods) for p in products}
        for p in products:
            for i in range(len(periods)):
                for r in regions:
                    usd = units[(p,r)][i] * price[(p,r)] * (1-rebate[r]) * fx[r] / 1000
                    rev[p][i] += usd
                rev[p][i]=round(rev[p][i],3)
                gross[p][i]=round(rev[p][i]*(1-cogs_pct[p]),3)
        total_rev=[round(sum(rev[p][i] for p in products),3) for i in range(len(periods))]
        total_gross=[round(sum(gross[p][i] for p in products),3) for i in range(len(periods))]
        deferred=[round(total_rev[i]*rng.uniform(0.025,0.065),3) for i in range(len(periods))]
        cash_collected=[round(total_rev[i]-deferred[i]+(deferred[i-1] if i else 0),3) for i in range(len(periods))]
        margin=[round(total_gross[i]/total_rev[i],6) for i in range(len(periods))]
        return locals()
    truth=calc()

    def fill(wb, oracle: bool):
        wb.remove(wb.active)
        ws=wb.create_sheet('Inputs')
        title(ws,'A1','Commercial Inputs')
        header_row(ws,3,['Product','Region','Price local','Rebate','FX to USD','COGS %'])
        r=4
        for p in products:
            for reg in regions:
                ws.cell(r,1,p); ws.cell(r,2,reg); ws.cell(r,3,price[(p,reg)]); ws.cell(r,4,rebate[reg]); ws.cell(r,5,fx[reg]); ws.cell(r,6,cogs_pct[p]); r+=1
        ws=wb.create_sheet('Volume')
        title(ws,'A1','Units by Product and Region')
        header_row(ws,3,['Product','Region']+periods)
        r=4
        for p in products:
            for reg in regions:
                ws.cell(r,1,p); ws.cell(r,2,reg)
                for i,v in enumerate(units[(p,reg)],3): ws.cell(r,i,v)
                r+=1
        ws=wb.create_sheet('Revenue Audit')
        title(ws,'A1','Revenue and Gross Profit Audit')
        header_row(ws,3,['Product']+periods)
        start=4
        for idx,p in enumerate(products):
            row=start+idx; ws.cell(row,1,p)
            vals=truth['rev'][p]
            if not oracle:
                vals=[round(v*(1+rng.choice([-0.04,0,0.06])),3) if (idx+i)%3==0 else v for i,v in enumerate(vals)]
            for i,v in enumerate(vals,2): ws.cell(row,i,v)
        total_row=start+len(products)
        label(ws,total_row,1,'Total revenue')
        vals=truth['total_rev'] if oracle else [round(sum(ws.cell(start+j,i+2).value or 0 for j in range(max(1,len(products)-1))),3) for i in range(len(periods))]
        for i,v in enumerate(vals,2): ws.cell(total_row,i,v)
        gp_row=total_row+2
        label(ws,gp_row,1,'Total gross profit')
        vals=truth['total_gross'] if oracle else [round(x*(1+rng.uniform(-0.08,0.08)),3) for x in truth['total_gross']]
        for i,v in enumerate(vals,2): ws.cell(gp_row,i,v)
        margin_row=gp_row+1
        label(ws,margin_row,1,'Gross margin')
        vals=truth['margin'] if oracle else [round(truth['total_gross'][i]/(truth['total_rev'][i-1] if i else truth['total_rev'][i]),6) for i in range(len(periods))]
        for i,v in enumerate(vals,2): ws.cell(margin_row,i,v)
        ws=wb.create_sheet('Cash Rollforward')
        title(ws,'A1','Deferred Revenue Cash Rollforward')
        header_row(ws,3,['Metric']+periods)
        rows=[('Revenue',truth['total_rev']),('Deferred revenue ending',truth['deferred']),('Cash collected',truth['cash_collected'])]
        for ridx,(name,vals) in enumerate(rows,4):
            ws.cell(ridx,1,name)
            if not oracle and name=='Cash collected':
                vals=[round(truth['total_rev'][i]+truth['deferred'][i],3) for i in range(len(periods))]
            for i,v in enumerate(vals,2): ws.cell(ridx,i,v)
        ws=wb.create_sheet('Checklist')
        title(ws,'A1','Audit Checklist')
        checks=[('No product omitted from revenue total', 'PASS'),('Gross margin denominator uses same period revenue','PASS'),('Cash collected subtracts current deferred revenue and adds prior deferred revenue','PASS'),('Regional rebates and FX are both applied','PASS')]
        header_row(ws,3,['Check','Status'])
        for r,(c,s) in enumerate(checks,4):
            ws.cell(r,1,c); ws.cell(r,2,s if oracle else ('REVIEW' if r%2 else 'PASS'))
    for name, oracle in [('environment/input.xlsx', False),('solution/reference.xlsx', True)]:
        wb=Workbook(); fill(wb, oracle); save_wb(wb, task_dir/name)
    total_row=4+len(products)
    answer=f"'Revenue Audit'!B4:I{total_row+3},'Cash Rollforward'!B4:I6,'Checklist'!B4:B7"
    instr="""Audit and repair the workbook. The file contains several realistic spreadsheet defects: omitted subtotal rows, wrong period denominators, regional unit/FX/rebate mistakes, sign errors in a deferred-revenue rollforward, and status cells that should reflect the repaired model. Fix the workbook so all audited output cells are correct. Do not create a new workbook or remove existing sheets."""
    return TaskSpec(task_id,'debug_rollforward_audit','Debugging',instr,answer,{'num_products':len(products),'num_regions':len(regions),'error_types':['range_omission','period_shift','unit_fx_rebate','rollforward_sign','checklist_status']},seed)

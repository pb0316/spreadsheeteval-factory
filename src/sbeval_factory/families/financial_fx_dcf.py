from __future__ import annotations
import random
from pathlib import Path
from openpyxl import Workbook
from sbeval_factory.schemas import TaskSpec
from sbeval_factory.workbook import title, header_row, label, save_wb

SEGMENTS = ["North America Snacks", "EMEA Beverages", "LatAm Convenience", "APAC Nutrition", "Global Foodservice", "Emerging Markets"]

def build(seed: int, task_id: str, task_dir: Path) -> TaskSpec:
    rng = random.Random(seed)
    years = [f"FY{y}" for y in range(2026, 2032)]
    nseg = rng.randint(4, 6)
    segments = rng.sample(SEGMENTS, nseg)
    tax = round(rng.uniform(0.19, 0.27), 4)
    wacc = round(rng.uniform(0.082, 0.113), 4)
    terminal_g = round(rng.uniform(0.018, 0.031), 4)
    net_debt = rng.randint(850, 1650)
    shares = rng.randint(115, 180)
    current_price = round(rng.uniform(42, 86), 2)
    rows = {}
    for s in segments:
        rows[s] = {
            'base_units': rng.randint(420, 1250),
            'price': round(rng.uniform(2.2, 8.5), 2),
            'vol_growth': [round(rng.uniform(-0.01, 0.065), 4) for _ in years],
            'price_growth': [round(rng.uniform(0.012, 0.055), 4) for _ in years],
            'returns': [round(rng.uniform(0.008, 0.038), 4) for _ in years],
            'fx': [round(rng.uniform(0.82, 1.18), 4) for _ in years],
            'gross_margin': [round(rng.uniform(0.34, 0.59), 4) for _ in years],
        }
    sgna_pct = [round(rng.uniform(0.145, 0.225), 4) for _ in years]
    capex_pct = [round(rng.uniform(0.032, 0.067), 4) for _ in years]
    nwc_pct = [round(rng.uniform(0.055, 0.115), 4) for _ in years]
    da_pct = [round(rng.uniform(0.025, 0.047), 4) for _ in years]

    def calc():
        rev = {s: [] for s in segments}
        gp = {s: [] for s in segments}
        for s in segments:
            units = rows[s]['base_units']
            price = rows[s]['price']
            for i in range(len(years)):
                units *= 1 + rows[s]['vol_growth'][i]
                price *= 1 + rows[s]['price_growth'][i]
                local = units * price * (1 - rows[s]['returns'][i]) / 1000
                usd = local * rows[s]['fx'][i]
                rev[s].append(round(usd, 3))
                gp[s].append(round(usd * rows[s]['gross_margin'][i], 3))
        total_rev = [round(sum(rev[s][i] for s in segments), 3) for i in range(len(years))]
        total_gp = [round(sum(gp[s][i] for s in segments), 3) for i in range(len(years))]
        sgna = [round(total_rev[i] * sgna_pct[i], 3) for i in range(len(years))]
        ebitda = [round(total_gp[i] - sgna[i], 3) for i in range(len(years))]
        da = [round(total_rev[i] * da_pct[i], 3) for i in range(len(years))]
        ebit = [round(ebitda[i] - da[i], 3) for i in range(len(years))]
        tax_paid = [round(max(0, ebit[i] * tax), 3) for i in range(len(years))]
        capex = [round(total_rev[i] * capex_pct[i], 3) for i in range(len(years))]
        nwc = [round(total_rev[i] * nwc_pct[i], 3) for i in range(len(years))]
        delta_nwc = [round(nwc[i] - (nwc[i-1] if i else total_rev[i]*0.07), 3) for i in range(len(years))]
        fcf = [round(ebit[i] - tax_paid[i] + da[i] - capex[i] - delta_nwc[i], 3) for i in range(len(years))]
        pv = [round(fcf[i] / ((1+wacc)**(i+1)), 3) for i in range(len(years))]
        tv = round(fcf[-1] * (1 + terminal_g) / (wacc - terminal_g), 3)
        pv_tv = round(tv / ((1+wacc)**len(years)), 3)
        ev = round(sum(pv) + pv_tv, 3)
        equity = round(ev - net_debt, 3)
        price = round(equity / shares, 3)
        upside = round(price / current_price - 1, 6)
        return locals()
    truth = calc()

    def fill(wb, oracle: bool):
        wb.remove(wb.active)
        ws = wb.create_sheet('Assumptions')
        title(ws, 'A1', 'Operating Assumptions')
        header_row(ws, 3, ['Metric'] + years)
        for r, (name, vals) in enumerate([('SG&A % revenue', sgna_pct), ('Capex % revenue', capex_pct), ('NWC % revenue', nwc_pct), ('D&A % revenue', da_pct)], 4):
            ws.cell(r,1,name)
            for i,v in enumerate(vals,2): ws.cell(r,i,v)
        r=10
        header_row(ws, r, ['Segment','Base units','Base price'] + years); r+=1
        for s in segments:
            ws.cell(r,1,s); ws.cell(r,2,rows[s]['base_units']); ws.cell(r,3,rows[s]['price'])
            for i,v in enumerate(rows[s]['fx'],4): ws.cell(r,i,v)
            r+=1
        ws = wb.create_sheet('Revenue')
        title(ws,'A1','Segment Revenue Forecast, USD mm')
        header_row(ws,3,['Segment']+years)
        for r,s in enumerate(segments,4):
            ws.cell(r,1,s)
            vals = truth['rev'][s] if oracle else [None if i%2 else round(truth['rev'][s][i]*(1+rng.uniform(-0.08,0.05)),3) for i in range(len(years))]
            for i,v in enumerate(vals,2): ws.cell(r,i,v)
        label(ws,4+nseg,1,'Total revenue')
        for i,v in enumerate(truth['total_rev'] if oracle else [None]*len(years),2): ws.cell(4+nseg,i,v)
        ws = wb.create_sheet('Operations')
        title(ws,'A1','Operating Model')
        header_row(ws,3,['Metric']+years)
        metrics=['Gross profit','SG&A','EBITDA','D&A','EBIT','Cash taxes','Capex','Change in NWC','Free cash flow']
        keys=['total_gp','sgna','ebitda','da','ebit','tax_paid','capex','delta_nwc','fcf']
        for r,(m,k) in enumerate(zip(metrics,keys),4):
            ws.cell(r,1,m)
            vals = truth[k] if oracle else [None if r%2 else round(x*(1+rng.uniform(-0.12,0.12)),3) for x in truth[k]]
            for i,v in enumerate(vals,2): ws.cell(r,i,v)
        ws = wb.create_sheet('Valuation')
        title(ws,'A1','DCF and Trading Comps')
        header_row(ws,3,['Metric']+years+['Output'])
        for r,(m,k) in enumerate([('FCF', 'fcf'),('PV of FCF','pv')],4):
            ws.cell(r,1,m)
            vals = truth[k] if oracle else [None]*len(years)
            for i,v in enumerate(vals,2): ws.cell(r,i,v)
        outputs=[('Terminal value',truth['tv']),('PV terminal value',truth['pv_tv']),('Enterprise value',truth['ev']),('Net debt',net_debt),('Equity value',truth['equity']),('Diluted shares',shares),('Implied price',truth['price']),('Current price',current_price),('Upside/(downside)',truth['upside'])]
        for r,(m,v) in enumerate(outputs,8):
            ws.cell(r,1,m); ws.cell(r,8,v if oracle else (None if r not in (11,13) else round(v*(1+rng.uniform(-0.1,0.1)),3)))
    for name, oracle in [('environment/input.xlsx', False), ('solution/reference.xlsx', True)]:
        wb=Workbook(); fill(wb, oracle); save_wb(wb, task_dir/name)
    answer = "'Revenue'!B4:G{0},'Operations'!B4:G12,'Valuation'!B4:H16".format(4+nseg)
    instr = f"""Complete the financial model using the provided assumptions. Preserve the workbook structure. The model intentionally mixes local operating drivers, FX translation, percentage assumptions, working-capital sign conventions, and DCF valuation. Fill all blank or incorrect cells in Revenue, Operations, and Valuation so that the workbook is internally consistent. Do not add new sheets.

Business rules: revenue is units times price net of returns, translated by FX into USD millions; SG&A, capex, NWC, and D&A are percentages of revenue; increases in NWC are cash outflows; terminal value uses Gordon growth; equity value equals enterprise value less net debt."""
    return TaskSpec(task_id,'financial_fx_dcf','Financial Modeling',instr,answer,{'num_segments':nseg,'num_periods':len(years),'dependency_depth':8,'unit_mix':True},seed)

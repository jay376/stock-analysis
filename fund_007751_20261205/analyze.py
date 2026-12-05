"""Reproduce from the saved Eastmoney NAV and distribution snapshots.
Run: PYTHONPATH=/work/analysis/.deps python3 fund_007751_20261205/analyze.py
"""
import csv
import datetime as dt
import html
import json
from pathlib import Path
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

P = Path(__file__).resolve().parent
js = (P / 'history_js.js').read_text(encoding='utf-8-sig')
def variable(name):
    return json.loads(re.search(r'var ' + name + r'\s*=\s*(.*?);', js)[1])
def date(ms):
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone(dt.timedelta(hours=8))).date()
nav = variable('Data_netWorthTrend')
acc = dict(variable('Data_ACWorthTrend'))
divs = []
s = (P / 'dividends.html').read_text(encoding='utf-8-sig')
for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>', s, re.S):
    cells = [html.unescape(re.sub('<[^>]+>', '', c)).strip() for c in re.findall(r'<td\b[^>]*>(.*?)</td>', row, re.S)]
    if len(cells) == 5 and re.fullmatch(r'\d{4}年', cells[0]):
        amount = float(re.search(r'现金([\d.]+)元', cells[3])[1])
        divs.append(dict(record_date=cells[1], ex_date=cells[2], per_10_shares=amount, per_share=amount/10, payment_date=cells[4]))
divs.sort(key=lambda d:d['ex_date'])
assert len(divs) == 23
assert '暂无拆分信息' in s
bydate = {d['ex_date']: d['per_share'] for d in divs}
rows = []
cum = 0.
total = 1.
previous = nav[0]['y']
for n in nav:
    day = date(n['x']).isoformat()
    div = bydate.get(day, 0.)
    cum += div
    assert abs((acc[n['x']] - n['y']) - cum) < 1e-7, (day, cum)
    total *= (n['y'] + div) / previous
    rows.append(dict(date=day, nav=n['y'], accumulated_nav=acc[n['x']], dividend=div,
                     cumulative_dividend=round(cum, 4), cash_wealth=n['y']+cum, reinvested_wealth=total))
    previous = n['y']
def write_csv(name, data):
    with (P/name).open('w', newline='', encoding='utf-8-sig') as f:
        w=csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n");w.writeheader();w.writerows(data)
write_csv('daily.csv', rows)
write_csv('dividends.csv', divs)
annual = []
base = rows[0]
for year in sorted({r['date'][:4] for r in rows}):
    rr = [r for r in rows if r['date'].startswith(year)]
    end = rr[-1]
    ds = [d for d in divs if d['ex_date'].startswith(year)]
    annual.append(dict(year=year, end_date=end['date'], end_nav=end['nav'],
                       dividend_count=len(ds), dividend_per_share=sum(d['per_share'] for d in ds),
                       payout_on_start_nav=sum(d['per_share'] for d in ds)/base['nav'],
                       nav_return=end['nav']/base['nav']-1,
                       total_return=end['reinvested_wealth']/base['reinvested_wealth']-1))
    base = end
write_csv('annual.csv', annual)
def drawdown(key):
    values = np.array([r[key] for r in rows]); peak = np.maximum.accumulate(values)
    dd = values/peak - 1; trough = int(np.argmin(dd)); top=int(np.argmax(values[:trough+1]))
    recovery=next((r['date'] for r in rows[trough+1:] if r[key]>=values[top]),None)
    return dict(drawdown=float(dd[trough]), peak_date=rows[top]['date'], trough_date=rows[trough]['date'], recovery_date=recovery)
years = (dt.date.fromisoformat(rows[-1]['date'])-dt.date.fromisoformat(rows[0]['date'])).days/365
peak = max(rows,key=lambda r:r['nav']);latest=rows[-1]
summary=dict(name='景顺长城沪港深红利成长低波指数A', code='007751', start=rows[0]['date'], latest=latest,
             observations=len(rows), elapsed_years=years, dividend_count=len(divs),
             cash_return=latest['cash_wealth']-1, cash_cagr=latest['cash_wealth']**(1/years)-1,
             reinvested_return=latest['reinvested_wealth']-1,
             reinvested_cagr=latest['reinvested_wealth']**(1/years)-1,
             nav_peak=peak, nav_from_peak=latest['nav']/peak['nav']-1,
             reinvested_drawdown=drawdown('reinvested_wealth'), nav_drawdown=drawdown('nav'), annual=annual)
(P/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
dates = [dt.date.fromisoformat(r['date']) for r in rows]
fig, axes = plt.subplots(3,1,figsize=(11,10),gridspec_kw={'height_ratios':[2,1,1]},layout='constrained')
for key,label in [('nav','Unit NAV'),('cash_wealth','NAV + cash dividends (no interest)'),('reinvested_wealth','Dividends reinvested')]:
    axes[0].plot(dates,[r[key] for r in rows],label=label,lw=1.4)
axes[0].set(title='007751 | NAV and distribution-adjusted wealth',ylabel='CNY per initial share');axes[0].legend(fontsize=8)
values=np.array([r['reinvested_wealth'] for r in rows]);dd=100*(values/np.maximum.accumulate(values)-1)
axes[1].fill_between(dates,dd,0,color='firebrick',alpha=.5);axes[1].set_ylabel('Total return drawdown (%)')
axes[2].bar([a['year'] for a in annual],[a['dividend_per_share'] for a in annual],color='steelblue');axes[2].set_ylabel('Annual dividend (CNY/share)')
axes[2].set_title('2019 and 2026 are partial years',fontsize=9)
for ax in axes:ax.grid(alpha=.2)
fig.savefig(P/'nav_and_dividends.png',dpi=160)
print(json.dumps(summary,ensure_ascii=False,indent=2))

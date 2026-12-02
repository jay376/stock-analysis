"""Actual TQQQ monthly $500 from inception; no extra initial contribution.
Run: PYTHONPATH=/work/analysis/.deps python3 study.py
Historical account values use adjusted-close ratios, proxying reinvested distributions.
"""
from pathlib import Path
import csv,datetime as dt,json,math,statistics,hashlib,re,zipfile
ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
END='2026-12-01'
raw=json.loads((ROOT/'TQQQ_raw.json').read_text())['chart']['result'][0]
closes=raw['indicators']['quote'][0]['close'];adjusted=raw['indicators']['adjclose'][0]['adjclose']
prices=[]
for stamp,c,a in zip(raw['timestamp'],closes,adjusted):
 day=dt.datetime.fromtimestamp(stamp,dt.timezone.utc).date().isoformat()
 if day>END:continue
 assert c and a and c>0 and a>0
 prices.append(dict(date=day,close=c,adjusted_close=a))
assert prices[0]['date']=='2010-02-11' and prices[-1]['date']==END
assert all(a['date']<b['date'] for a,b in zip(prices,prices[1:]))

def save(name,rows):
 with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def xirr(flows,end,value):
 terminal=dt.date.fromisoformat(end)
 terms=[(v,(terminal-dt.date.fromisoformat(day)).days/365) for day,v in flows if day<=end]
 lo,hi=-40.,10.
 for _ in range(160):
  mid=(lo+hi)/2
  if sum(v*math.exp(mid*y) for v,y in terms)>value:hi=mid
  else:lo=mid
 rate=math.expm1((lo+hi)/2)
 assert abs(sum(v*(1+rate)**y for v,y in terms)-value)<max(1e-6,value*1e-10)
 # Independent discounted cash-flow residual at the solved rate.
 start=dt.date.fromisoformat(flows[0][0]);elapsed=(terminal-start).days/365
 residual=value/(1+rate)**elapsed-sum(v/(1+rate)**((dt.date.fromisoformat(d)-start).days/365) for d,v in flows if d<=end)
 assert abs(residual)<1e-6
 return rate
shares=invested=0.;month=None;purchases=[];daily=[];peak=0.;worst=0.;funding=[]
for row in prices:
 day=row['date'];contribution=0.
 if day[:7]!=month:
  month=day[:7];contribution=500.;shares+=500./row['adjusted_close'];invested+=500.
  purchases.append(dict(date=day,contribution=500.,close=row['close'],adjusted_close=row['adjusted_close'],adjusted_units_bought=500./row['adjusted_close'],cumulative_invested=invested))
  funding.append((day,500.))
 value=shares*row['adjusted_close'];peak=max(peak,value);worst=min(worst,value/peak-1)
 daily.append(dict(**row,contribution=contribution,invested=invested,adjusted_units=shares,value=value,profit=value-invested,return_on_invested=value/invested-1,account_drawdown=value/peak-1))
 # Independent lot-based valuation on every date, including all candidate peaks.
 independent=sum(r['contribution']*row['adjusted_close']/r['adjusted_close'] for r in purchases)
 assert math.isclose(value,independent,rel_tol=1e-11)
assert invested==101500 and len(purchases)==203
assert purchases[0]['contribution']==500
assert len({r['date'][:7] for r in purchases})==len(purchases)
for r in purchases:
 assert r['date']==next(x['date'] for x in prices if x['date'][:7]==r['date'][:7])
latest=daily[-1];maximum=max(daily,key=lambda r:r['value'])
def metrics(row):
 years=(dt.date.fromisoformat(row['date'])-dt.date.fromisoformat(daily[0]['date'])).days/365
 return dict(date=row['date'],value=row['value'],invested=row['invested'],profit=row['profit'],simple_return=row['return_on_invested'],monthly_deposits=int(row['invested']/500),total_principal_annualized=math.expm1(math.log(row['value']/row['invested'])/years),xirr=xirr(funding,row['date'],row['value']),elapsed_years=years)
annual=[]
for year in sorted({r['date'][:4] for r in daily}):
 r=next(r for r in reversed(daily) if r['date'][:4]==year);annual.append(metrics(r))
result=dict(as_of=END,start=prices[0]['date'],monthly_contribution=500,first_month_rule='One USD 500 deposit on inception date; no extra initial investment',execution='First available session close in each calendar month; distributions reinvested via adjusted-close ratios',latest=metrics(latest),peak=metrics(maximum),max_account_drawdown=worst,verification=dict(monthly_deposits=203,principal=101500,daily_lot_valuations_checked=len(daily),first_session_each_month=True,xirr_terminal_and_discounted_equations_checked=True,only_actual_TQQQ_prices=True),sources=dict(url=(ROOT/'source_url.txt').read_text().strip(),raw_sha256=hashlib.sha256((ROOT/'TQQQ_raw.json').read_bytes()).hexdigest()))
for name,rows in [('daily.csv',daily),('monthly_purchases.csv',purchases),('annual_summary.csv',annual)]:save(name,rows)
(ROOT/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))

def dollars(v):return f'${v:,.2f}'
def percent(v):return f'{v*100:.2f}%'
def table(head,rows):return '\n'.join(['| '+' | '.join(head)+' |','| '+' | '.join(['---']*len(head))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])
a,b=result['latest'],result['peak']
lines=['# 成立以来 2010至2026年 TQQQ 每月定投500美元','',f"从TQQQ首个交易日**{result['start']}**开始，每月首个可交易日收盘投入500美元，无额外初始本金，至**{END}**。2026年12月1日的500美元已计入。全程为实际TQQQ行情，无成立前模拟。",'',
table(['指标','最新资产','历史最高账户资产'],[['估值日期',a['date'],b['date']],['累计投入次数',a['monthly_deposits'],b['monthly_deposits']],['累计本金',dollars(a['invested']),dollars(b['invested'])],['账户资产',dollars(a['value']),dollars(b['value'])],['利润',dollars(a['profit']),dollars(b['profit'])],['累计收益率',percent(a['simple_return']),percent(b['simple_return'])],['按总本金折算年化',percent(a['total_principal_annualized']),percent(b['total_principal_annualized'])],['现金流年化XIRR',percent(a['xirr']),percent(b['xirr'])]]),'',
'## 计算口径','',
'- 2010年2月的首笔为2月11日500美元；之后每个月首个有行情交易日收盘买入500美元。允许碎股，不增加月供，不择时卖出。','- 使用Yahoo Finance调整收盘价比值，计入拆股和现金分配再投资。基金内部费用已反映在行情中，不另扣；未扣个人税费、佣金、点差及滑点。','- “历史最高账户资产”是每日收盘、当日入金后的账户余额峰值，不是盘中最高值，也不是最高累计收益率；计算峰值收益时只扣峰值当时已投入的本金，不使用之后追加的钱。','- 按总本金折算年化＝（估值日资产÷估值日累计本金）^(365÷首笔入金至估值日自然天数)−1，沿用前文指定口径。该算法把累计本金视作首日资金，不按每笔月供实际投入时点加权。现金流年化XIRR另按实际每笔月供日期计算。','- 上述峰值是历史记录，不假设当时能准确卖出。','',
'## 历年末资产','',table(['年度截止日','累计本金','账户资产','利润','总本金年化','XIRR'],[[r['date'],dollars(r['invested']),dollars(r['value']),dollars(r['profit']),percent(r['total_principal_annualized']),percent(r['xirr'])] for r in annual]),'',
'![TQQQ成立以来每月500美元的资产与本金](comparison.png)','',
'## 来源与核验','',
'数据来自[Yahoo Finance TQQQ历史行情](https://finance.yahoo.com/quote/TQQQ/history/)。203笔月供本金全部核对，每个交易日账户价值均用独立逐笔买入法复算；XIRR同时检查终值复利方程与折现现金流残差。输入URL与SHA256保存在results.json。','',
'[每月买入记录](monthly_purchases.csv) · [每日资产明细](daily.csv) · [年度汇总](annual_summary.csv) · [JSON结果](results.json) · [可复现脚本](study.py)','']
report='\n'.join(lines);(ROOT/'report.md').write_text(report)
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
fig,ax=plt.subplots(figsize=(12,6),constrained_layout=True)
dates=[dt.date.fromisoformat(r['date']) for r in daily]
ax.plot(dates,[r['value'] for r in daily],color='#2474aa',label='Account value')
ax.plot(dates,[r['invested'] for r in daily],color='#e98b39',label='Cumulative contributions')
ax.scatter([dt.date.fromisoformat(b['date'])],[b['value']],color='#bd4141',s=45,zorder=3,label=f"Peak {b['date']}: ${b['value']:,.0f}")
ax.set_title(f'TQQQ: $500 per month from inception, {result["start"]} to {END}\nFirst trading session close; reinvested distributions; actual ETF history')
ax.set_ylabel('USD');ax.legend();ax.grid(alpha=.2);fig.savefig(ROOT/'comparison.png',dpi=170);plt.close(fig)
name='成立以来_2010至2026年_TQQQ_每月定投500美元.md'
doc=re.sub(r'(!?\[[^\]]*\])\(([^)]+)\)',lambda m:m[0] if m[2].startswith(('https:','http:','#')) else f'{m[1]}(../{ROOT.name}/{m[2]})',report)
(WORK/'docs'/name).write_text(doc)
index=WORK/'docs/README.md';text=index.read_text()
entry=f'| [成立以来 2010至2026年 TQQQ 每月定投500美元]({name}) | 203笔月供；最新资产、历史峰值、总本金年化与XIRR，含月度明细 | {END} |'
if name not in text:text=text.replace('\n原始CSV、JSON','\n'+entry+'\n\n原始CSV、JSON')
index.write_text(text)
with zipfile.ZipFile(ROOT/'backtest_report.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in ROOT.iterdir():
  if p.is_file() and p.suffix in {'.md','.py','.csv','.json','.png','.txt'}:z.write(p,p.name)
print(json.dumps(result,ensure_ascii=False,indent=2))

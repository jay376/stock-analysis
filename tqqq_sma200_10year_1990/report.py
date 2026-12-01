from pathlib import Path
import json,csv,statistics as st,zipfile,html
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
out=json.loads((ROOT/'results.json').read_text());results=out['results']
base={r['start_year']:r for r in results if r['strategy']=='baseline'}
timed={r['start_year']:r for r in results if r['strategy']=='sma200'}
full=list(range(1990,2017));colors={'baseline':'#e98b39','sma200':'#2474aa'}
fig,axs=plt.subplots(3,1,figsize=(12,11),sharex=True,constrained_layout=True)
for key,lookup,label in [('baseline',base,'Annual DCA'),('sma200',timed,'NDX SMA200 switch')]:
 axs[0].plot(full,[lookup[y]['final_value']/10000 for y in full],marker='o',ms=3,label=label,color=colors[key])
 axs[1].plot(full,[lookup[y]['max_nav_drawdown']*100 for y in full],marker='o',ms=3,label=label,color=colors[key])
 axs[2].plot(full,[lookup[y]['xirr']*100 for y in full],marker='o',ms=3,label=label,color=colors[key])
axs[0].set_yscale('log');axs[0].axhline(10,ls=':',color='gray',label='Total contributions: $100,000')
axs[0].set_ylabel('Final assets (USD 10,000; log)');axs[0].legend()
axs[0].set_title('TQQQ: 27 completed rolling 10-year windows, annual contribution $10,000\nNDX close signal, execution at next session close; cash interest 0; pre-2010 TQQQ simulated')
axs[1].set_ylabel('Max unit-NAV drawdown (%)');axs[2].set_ylabel('XIRR (%)');axs[2].set_xlabel('Window start year (last year = start + 9)')
for ax in axs:ax.grid(alpha=.2)
fig.savefig(ROOT/'comparison.png',dpi=170);plt.close(fig)
fig,axs=plt.subplots(2,1,figsize=(12,7),sharex=True,constrained_layout=True)
for key,label in [('baseline','Annual DCA'),('sma200','NDX SMA200 switch')]:
 with (ROOT/f'1996_{key}_daily.csv').open(encoding='utf-8-sig') as f:a=list(csv.DictReader(f))
 import datetime as dt
 dates=[dt.date.fromisoformat(r['date']) for r in a]
 axs[0].plot(dates,[float(r['value'])/10000 for r in a],label=label,color=colors[key])
 axs[1].plot(dates,[float(r['nav_drawdown'])*100 for r in a],label=label,color=colors[key])
axs[0].set_title('1996-2005 window: SMA200 still suffers an 87.34% drawdown\nAll TQQQ returns in this example are simulated')
axs[0].set_ylabel('Account assets (USD 10,000)');axs[0].legend();axs[1].set_ylabel('Unit-NAV drawdown (%)')
for ax in axs:ax.grid(alpha=.2)
fig.savefig(ROOT/'worst_case.png',dpi=170);plt.close(fig)

def table(head,rows):return '\n'.join(['| '+' | '.join(head)+' |','| '+' | '.join(['---']*len(head))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def money(v):return f'{v/10000:,.2f}'
def pct(v):return f'{v*100:.2f}%'
summary=out['summary'];rows=[]
for label,field,fmt in [('期末资产中位数','median_final',money),('最差期末资产','worst_final',money),('最好期末资产','best_final',money),('XIRR中位数','median_xirr',pct),('最差XIRR','worst_xirr',pct),('最大净值回撤中位数','median_mdd',pct),('最差最大净值回撤','worst_mdd',pct),('账户余额回撤中位数','median_account_mdd',pct),('最终亏损窗口数','loss_windows',lambda x:f'{x}/27')]:
 rows.append([label,fmt(summary['baseline'][field]),fmt(summary['sma200'][field])])
lines=['# 10年 1990起 纳指100信号与TQQQ 200日均线择时对比普通定投','',
'数据截至 **2026-11-30**。每年投入10,000美元，比较普通持有TQQQ与“纳指100在200日均线上方持有TQQQ、下方持有现金”。从1990年逐年滚动，**1990—2016起点共27个完整10年窗口**；2017—2026起点共10个未满10年窗口另列。金额除特别注明外均为万美元。','',
'## 结论','',
'均线择时在27/27个完整窗口降低最大净值回撤，在16/27个窗口提高期末资产。期末资产中位数由39.48万美元增至46.13万美元，XIRR中位数由24.11%升至26.84%。但均线择时仍出现87.34%的最差回撤，并非低回撤策略。普通定投在11个窗口获得更高期末资产，包括部分持续上涨时期。','',
'## 执行与计算口径','',
'- 信号标的是纳斯达克100指数（NDX），交易标的是TQQQ。SMA200为当日与此前199个交易日的NDX收盘价均值，使用1990年前的数据预热。严格高于均线为持有，严格低于为现金，恰好相等时保持原状态。','- 每个交易日收盘确认信号，**下一交易日收盘**全仓买入或卖出。信号日至执行日收盘之间仍承担原有仓位涨跌；这与次日开盘执行不同。窗口开始时依据前一交易日信号投入，不继承窗口开始前的持仓和利润。','- 两种方法均在每年1月首个交易日收盘投入10,000美元，没有额外首笔本金，允许碎股。完整窗口投入10次，共100,000美元；如1990组覆盖1990年初至1999年最后交易日。择时空仓期间新入金留在现金，重新转多时一次买入全部现金。','- 现金收益率设为0。主结果不计佣金、点差、滑点及个人税费；另列每次买入和卖出各10个基点（0.10%）成本的敏感性结果。','- 最大净值回撤按剔除外部入金影响的时间加权净值计算，含持有现金阶段；账户余额回撤直接用每日收盘账户余额与此前峰值计算。两者都不是相对累计本金的亏损比例，也未估计盘中回撤。XIRR采用各笔入金日期与期末资产。','',
'## 27个完整窗口汇总','',table(['指标','普通定投','200日均线择时'],rows),'',
'![完整10年窗口收益与回撤对比](comparison.png)','',
'## 每个完整10年窗口','',
'本金均为10.00万美元。“择时差额”为择时期末资产减普通定投期末资产。回撤为最大净值回撤。','',
table(['投入年份','普通期末资产','择时期末资产','择时差额','普通XIRR','择时XIRR','普通回撤','择时回撤'],[[f'{y}—{y+9}',money(base[y]['final_value']),money(timed[y]['final_value']),money(timed[y]['final_value']-base[y]['final_value']),pct(base[y]['xirr']),pct(timed[y]['xirr']),pct(base[y]['max_nav_drawdown']),pct(timed[y]['max_nav_drawdown'])] for y in full]),'',
'## 最差回撤与成立后实际行情','',
'择时策略最差净值回撤为**2000-03-27至2003-03-31的−87.34%**，多个覆盖该段的窗口共同出现。均线存在滞后，且价格在均线附近反复穿越会导致反复买卖；卖出后持现金不能抹去此前损失。1996—2005窗口中，普通期末资产5.60万美元，择时24.48万美元，但择时仍经历上述回撤。该区间全部为成立前模拟。','',
'![1996至2005窗口的资产和回撤](worst_case.png)','',
'2011—2016起点的6个完整窗口全程使用实际TQQQ行情，单独列出以便与成立前模拟区分：','',
table(['投入年份','普通期末资产','择时期末资产','普通回撤','择时回撤'],[[f'{y}—{y+9}',money(base[y]['final_value']),money(timed[y]['final_value']),pct(base[y]['max_nav_drawdown']),pct(timed[y]['max_nav_drawdown'])] for y in range(2011,2017)]),'',
'## 交易成本敏感性','',
f"每次买入和卖出各收取0.10%成本后，择时期末资产中位数为{money(out['sensitivity']['median_final'])}万美元，XIRR中位数为{pct(out['sensitivity']['median_xirr'])}，最差最大净值回撤为{pct(out['sensitivity']['worst_mdd'])}。成本按成交金额扣除，年度定投买入也收取。此项只用于观察择时结果对成本的敏感程度，普通定投汇总仍采用零成本。",'',
'## 尚未完成10年的窗口','',
'下表只报告截至2026-11-30的实际研究长度，不参与上面的10年汇总。短期XIRR不代表完整周期的收益。','',
table(['计划投入年份','已投入本金','普通当前资产','择时当前资产','普通回撤','择时回撤'],[[f'{y}—{y+9}',money(base[y]['invested']),money(base[y]['final_value']),money(timed[y]['final_value']),pct(base[y]['max_nav_drawdown']),pct(timed[y]['max_nav_drawdown'])] for y in range(2017,2027)]),'',
'## 数据、模拟与核验','',
'TQQQ实际行情自2010-02-11起，使用调整收盘价计入基金分配和内部费用。此前沿用已核验的每日3倍模型：每日收益为3倍标的当日收益，扣除前一已知IRX国债利率的2倍融资成本与假设1%年费，按日历天数摊销；QQQ成立前用NDX价格收益，QQQ可用后用其调整收盘价收益。NDX价格指数用于全部均线信号，不用TQQQ本身或QQQ替换。成立前模型缺少早期指数股息，实际融资、费用和跟踪误差也可能不同，不能视为真实可交易的基金历史。','',
'底层长期序列沿用tqqq_20year_1985已核验数据至2026-10-30，其后用Yahoo Finance实际调整收盘价延长至2026-11-30。NDX来源为Nasdaq官方历史存档及Yahoo Finance。新下载接口：[NDX](https://query1.finance.yahoo.com/v8/finance/chart/%5ENDX?range=3mo&interval=1d)、[TQQQ](https://query1.finance.yahoo.com/v8/finance/chart/TQQQ?range=3mo&interval=1d)。完整输入路径及SHA256见sources.json。','',
'所有111次运行（两种主策略与择时成本敏感性，各37个窗口）均通过独立现金与成交股数账本复算；普通定投另按逐笔买入独立估值并校验回撤，22个已完成重叠窗口与既有研究一致；所有执行日期严格晚于信号日期。滚动窗口高度重叠，27个窗口不代表27次独立试验；历史结果不代表未来收益或回撤上限。','',
'[逐窗口结果CSV](window_results.csv) · [成本敏感性CSV](sensitivity_10bp.csv) · [每日行情与信号](daily_inputs.csv) · [完整JSON](results.json) · [核验记录](verification.json) · [输入来源](sources.json) · [回测脚本](study.py)','']
report='\n'.join(lines)
(ROOT/'report.md').write_text(report)
# The docs copy references all artifacts in the study folder.
import re
doc=re.sub(r'(!?\[[^\]]*\])\(([^)]+)\)',lambda m:m[0] if m[2].startswith(('http:','https:','#')) else f'{m[1]}(../{ROOT.name}/{m[2]})',report)
name='10年_1990起_纳指100与TQQQ_200日均线择时对比普通定投.md'
(WORK/'docs'/name).write_text(doc)
index=WORK/'docs/README.md';text=index.read_text();entry=f'| [10年 1990起 纳指100与TQQQ 200日均线择时对比普通定投]({name}) | 27个完整窗口；期末资产、XIRR、净值及账户回撤、次日收盘执行和交易成本敏感性 | 2026-11-30 |\n'
if name not in text:text=text.replace('\n原始CSV、JSON', '\n'+entry+'\n原始CSV、JSON').replace('\n\n'+entry,'\n'+entry)
index.write_text(text)
with zipfile.ZipFile(ROOT/'backtest_report.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in ROOT.iterdir():
  if p.is_file() and p.suffix in ['.csv','.json','.png','.md','.py']:z.write(p,p.name)
print('Saved report, docs entry, two charts and downloadable archive.')

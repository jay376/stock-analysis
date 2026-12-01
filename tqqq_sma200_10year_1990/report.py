from pathlib import Path
import json,csv,statistics as st,zipfile,html
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
from trades import quotes
out=json.loads((ROOT/'results.json').read_text());results=out['results']
base={r['start_year']:r for r in results if r['strategy']=='baseline'}
timed={r['start_year']:r for r in results if r['strategy']=='sma200'}
full=list(range(1990,2017));colors={'baseline':'#e98b39','sma200':'#2474aa'}
fig,axs=plt.subplots(3,1,figsize=(12,11),sharex=True,constrained_layout=True)
for key,lookup,label in [('baseline',base,'Annual DCA'),('sma200',timed,'SMA200: initial $100,000')]:
 axs[0].plot(full,[lookup[y]['final_value']/10000 for y in full],marker='o',ms=3,label=label,color=colors[key])
 axs[1].plot(full,[lookup[y]['max_nav_drawdown']*100 for y in full],marker='o',ms=3,label=label,color=colors[key])
 axs[2].plot(full,[lookup[y]['xirr']*100 for y in full],marker='o',ms=3,label=label,color=colors[key])
axs[0].set_yscale('log');axs[0].axhline(10,ls=':',color='gray',label='Total contributions: $100,000')
axs[0].set_ylabel('Final assets (USD 10,000; log)');axs[0].legend()
axs[0].set_title('TQQQ: 27 completed 10-year windows; SMA200 initial $100,000 vs DCA $10,000/year\nNDX close signal, execution at next session close; cash interest 0; pre-2010 TQQQ simulated')
axs[1].set_ylabel('Max unit-NAV drawdown (%)');axs[2].set_ylabel('XIRR (%)');axs[2].set_xlabel('Window start year (last year = start + 9)')
for ax in axs:ax.grid(alpha=.2)
fig.savefig(ROOT/'comparison.png',dpi=170);plt.close(fig)
fig,axs=plt.subplots(2,1,figsize=(12,7),sharex=True,constrained_layout=True)
for key,label in [('baseline','Annual DCA'),('sma200','SMA200: initial $100,000')]:
 with (ROOT/f'1996_{key}_daily.csv').open(encoding='utf-8-sig') as f:a=list(csv.DictReader(f))
 import datetime as dt
 dates=[dt.date.fromisoformat(r['date']) for r in a]
 axs[0].plot(dates,[float(r['value'])/10000 for r in a],label=label,color=colors[key])
 axs[1].plot(dates,[float(r['nav_drawdown'])*100 for r in a],label=label,color=colors[key])
axs[0].set_title('1996-2005 window: SMA200 still suffers an 87.34% drawdown\nAll TQQQ returns in this example are simulated')
axs[0].set_ylabel('Account assets (USD 10,000)');axs[0].legend();axs[1].set_ylabel('Unit-NAV drawdown (%)')
for ax in axs:ax.grid(alpha=.2)
fig.savefig(ROOT/'worst_case.png',dpi=170);plt.close(fig)

# Market-price view of all executions in one complete actual-data window.
import datetime as dt
with (ROOT/'2016_sma200_daily.csv').open(encoding='utf-8-sig') as f: points=list(csv.DictReader(f))
fig,ax=plt.subplots(figsize=(12,5),constrained_layout=True)
ax.plot([dt.date.fromisoformat(r['date']) for r in points],[quotes[r['date']] for r in points],color='#667085',lw=.9,label='TQQQ split-adjusted close')
for action,color,marker in [('BUY','#159455','^'),('SELL','#d44949','v')]:
 a=[r for r in points if r['action']==action]
 ax.scatter([dt.date.fromisoformat(r['date']) for r in a],[quotes[r['date']] for r in a],c=color,marker=marker,s=30,label=action,zorder=3)
ax.set_yscale('log');ax.set_ylabel('TQQQ split-adjusted close (USD, log)')
ax.set_title('2016-2025: all-in / all-cash SMA200 execution points, initial $100,000')
ax.legend();ax.grid(alpha=.2);fig.savefig(ROOT/'trade_points_2016.png',dpi=170);plt.close(fig)

def table(head,rows):return '\n'.join(['| '+' | '.join(head)+' |','| '+' | '.join(['---']*len(head))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def money(v):return f'{v/10000:,.2f}'
def pct(v):return f'{v*100:.2f}%'
summary=out['summary'];rows=[]
for label,field,fmt in [('期末资产中位数','median_final',money),('最差期末资产','worst_final',money),('最好期末资产','best_final',money),('XIRR中位数','median_xirr',pct),('最差XIRR','worst_xirr',pct),('最大净值回撤中位数','median_mdd',pct),('最差最大净值回撤','worst_mdd',pct),('账户余额回撤中位数','median_account_mdd',pct),('含待投资金总资金回撤中位数','median_total_capital_mdd',pct),('含待投资金总资金最差回撤','worst_total_capital_mdd',pct),('最终亏损窗口数','loss_windows',lambda x:f'{x}/27')]:
 rows.append([label,fmt(summary['baseline'][field]),fmt(summary['sma200'][field])])
lines=['# 10年 1990起 纳指100信号与TQQQ 200日均线择时对比普通定投','',
'数据截至 **2026-11-30**。择时策略在期初一次投入100,000美元，后续不追加，按信号全仓进出；对照策略每年投入10,000美元并持有TQQQ。比较“纳指100在200日均线上方持有TQQQ、下方持有现金”。从1990年逐年滚动，**1990—2016起点共27个完整10年窗口**；2017—2026起点共10个未满10年窗口另列。金额除特别注明外均为万美元。','',
'## 结论','',
'更正：此前择时也逐年入金的结果已替换为期初一次投入10万美元、后续全仓买卖。均线择时在27/27个完整窗口降低最大净值回撤，在18/27个窗口提高期末资产。普通定投与择时期末资产中位数分别为39.48万美元和73.52万美元，XIRR中位数分别为24.11%和22.08%。择时最终亏损1/27个窗口，最差回撤仍为87.34%。两种方法投入时点不同，择时资金使用时间更长，期末资产更高并不等于资金年化收益更高。','',
'## 执行与计算口径','',
'- 信号标的是纳斯达克100指数（NDX），交易标的是TQQQ。SMA200为当日与此前199个交易日的NDX收盘价均值，使用1990年前的数据预热。严格高于均线为持有，严格低于为现金，恰好相等时保持原状态。','- 每个交易日收盘确认信号，**下一交易日收盘**全仓买入或卖出。信号日至执行日收盘之间仍承担原有仓位涨跌；这与次日开盘执行不同。窗口开始时依据前一交易日信号投入，不继承窗口开始前的持仓和利润。','- 择时策略在窗口首个交易日一次入金100,000美元，之后不再追加；若前日信号为多头则当日收盘全部买入，否则全部持有现金等待信号。每次重新买入使用全部现金，每次卖出全部持仓。普通定投在每年1月首个交易日收盘投入10,000美元，共10次，总计100,000美元，不择时卖出。允许碎股；1990组覆盖1990年初至1999年最后交易日。','- 现金收益率设为0。主结果不计佣金、点差、滑点及个人税费；另列每次买入和卖出各10个基点（0.10%）成本的敏感性结果。','- 最大净值回撤按剔除外部入金影响的时间加权净值计算，含持有现金阶段；账户余额回撤直接用每日收盘账户余额与此前峰值计算。两者都不是相对累计本金的亏损比例，也未估计盘中回撤。XIRR采用各笔入金日期与期末资产；择时只有期初一笔入金，XIRR即实际持有年数对应的复合年化。另将普通定投尚未投入的10万美元预算视为零息储备现金，报告“含待投资金总资金回撤”，两种策略均从10万美元总资金起算；此储备不参与普通定投XIRR计算。','',
'## 27个完整窗口汇总','',table(['指标','每年定投1万美元','期初10万美元均线择时'],rows),'',
'![完整10年窗口收益与回撤对比](comparison.png)','',
'## 每个完整10年窗口','',
'本金均为10.00万美元。“择时差额”为择时期末资产减普通定投期末资产。回撤为最大净值回撤。','',
table(['投入年份','普通期末资产','择时期末资产','择时差额','普通XIRR','择时XIRR','普通回撤','择时回撤'],[[f'{y}—{y+9}',money(base[y]['final_value']),money(timed[y]['final_value']),money(timed[y]['final_value']-base[y]['final_value']),pct(base[y]['xirr']),pct(timed[y]['xirr']),pct(base[y]['max_nav_drawdown']),pct(timed[y]['max_nav_drawdown'])] for y in full]),'',
'## 最差回撤与成立后实际行情','',
'择时策略最差净值回撤为**2000-03-27至2003-03-31的−87.34%**，多个覆盖该段的窗口共同出现。均线存在滞后，且价格在均线附近反复穿越会导致反复买卖；卖出后持现金不能抹去此前损失。1996—2005窗口中，普通期末资产5.60万美元，择时期末资产73.52万美元，但择时仍经历上述回撤。该区间全部为成立前模拟。','',
'![1996至2005窗口的资产和回撤](worst_case.png)','',
'2011—2016起点的6个完整窗口全程使用实际TQQQ行情，单独列出以便与成立前模拟区分：','',
table(['投入年份','普通期末资产','择时期末资产','普通回撤','择时回撤'],[[f'{y}—{y+9}',money(base[y]['final_value']),money(timed[y]['final_value']),pct(base[y]['max_nav_drawdown']),pct(timed[y]['max_nav_drawdown'])] for y in range(2011,2017)]),'',
'## 交易成本敏感性','',
f"每次买入和卖出各收取0.10%成本后，择时期末资产中位数为{money(out['sensitivity']['median_final'])}万美元，XIRR中位数为{pct(out['sensitivity']['median_xirr'])}，最差最大净值回撤为{pct(out['sensitivity']['worst_mdd'])}。成本按成交金额扣除，择时首笔建仓也收取。此项只用于观察择时结果对成本的敏感程度，普通定投汇总仍采用零成本。",'',
'## 尚未完成10年的窗口','',
'下表只报告截至2026-11-30的实际研究长度，不参与上面的10年汇总。择时已一次投入10万美元，普通定投尚未投入完10万美元，不能直接用当前资产高低判断优劣。短期XIRR不代表完整周期的收益。','',
table(['计划投入年份','普通已投入本金','择时已投入本金','普通当前资产','择时当前资产','普通回撤','择时回撤'],[[f'{y}—{y+9}',money(base[y]['invested']),money(timed[y]['invested']),money(base[y]['final_value']),money(timed[y]['final_value']),pct(base[y]['max_nav_drawdown']),pct(timed[y]['max_nav_drawdown'])] for y in range(2017,2027)]),'',
'## 择时买卖点记录','',
'已导出37个窗口共2264条成交记录，含买入/卖出信号日、下一交易日成交日、信号日NDX和SMA200、TQQQ拆股调整收盘价、成交金额、等值股数、交易后现金与资产。2010年成立前的TQQQ市场报价留空，另列模拟净值和份额。按每次买入与下一次卖出配对，记录1142条持仓盈亏；期末未卖出只计市值，不虚构卖出。每个窗口期初10万美元加逐笔盈亏均与期末资产核对一致。','',
'[全部买卖点CSV](择时全部买卖点.csv) · [逐笔盈亏CSV](择时全部逐笔盈亏.csv) · [37个窗口的明细索引及字段说明](买卖点说明.md)','',
'![2016至2025窗口的买卖点](trade_points_2016.png)','',
'## 数据、模拟与核验','',
'TQQQ实际行情自2010-02-11起，使用调整收盘价计入基金分配和内部费用。此前沿用已核验的每日3倍模型：每日收益为3倍标的当日收益，扣除前一已知IRX国债利率的2倍融资成本与假设1%年费，按日历天数摊销；QQQ成立前用NDX价格收益，QQQ可用后用其调整收盘价收益。NDX价格指数用于全部均线信号，不用TQQQ本身或QQQ替换。成立前模型缺少早期指数股息，实际融资、费用和跟踪误差也可能不同，不能视为真实可交易的基金历史。','',
'底层长期序列沿用tqqq_20year_1985已核验数据至2026-10-30，其后用Yahoo Finance实际调整收盘价延长至2026-11-30。NDX来源为Nasdaq官方历史存档及Yahoo Finance。新下载接口：[NDX](https://query1.finance.yahoo.com/v8/finance/chart/%5ENDX?range=3mo&interval=1d)、[TQQQ](https://query1.finance.yahoo.com/v8/finance/chart/TQQQ?range=3mo&interval=1d)。完整输入路径及SHA256见sources.json。','',
'所有111次运行（两种主策略与择时成本敏感性，各37个窗口）均通过独立现金与成交股数账本复算；普通定投另按逐笔买入独立估值并校验回撤，22个已完成重叠窗口与既有研究一致；所有执行日期严格晚于信号日期。择时每窗口只有期初10万美元一笔入金，后续均为全仓买入或全部卖出；零成本策略另用前日持仓逐日收益独立复算期末资产。滚动窗口高度重叠，27个窗口不代表27次独立试验；历史结果不代表未来收益或回撤上限。','',
'[逐窗口结果CSV](window_results.csv) · [成本敏感性CSV](sensitivity_10bp.csv) · [每日行情与信号](daily_inputs.csv) · [完整JSON](results.json) · [核验记录](verification.json) · [输入来源](sources.json) · [回测脚本](study.py)','']
report='\n'.join(lines)
(ROOT/'report.md').write_text(report)
# The docs copy references all artifacts in the study folder.
import re
doc=re.sub(r'(!?\[[^\]]*\])\(([^)]+)\)',lambda m:m[0] if m[2].startswith(('http:','https:','#')) else f'{m[1]}(../{ROOT.name}/{m[2]})',report)
name='10年_1990起_纳指100与TQQQ_200日均线择时对比普通定投.md'
(WORK/'docs'/name).write_text(doc)
index=WORK/'docs/README.md';text=index.read_text();entry=f'| [10年 1990起 纳指100与TQQQ 200日均线择时对比普通定投]({name}) | 27个完整窗口；期末资产、XIRR、净值及账户回撤、次日收盘执行和交易成本敏感性 | 2026-11-30 |\n'
text=text.replace('27个完整窗口；期末资产、XIRR、净值及账户回撤、次日收盘执行和交易成本敏感性','27个完整窗口；期初10万美元全仓择时对比年度定投，含逐笔买卖点、收益及回撤')
if name not in text:text=text.replace('\n原始CSV、JSON', '\n'+entry+'\n原始CSV、JSON').replace('\n\n'+entry,'\n'+entry)
index.write_text(text)
with zipfile.ZipFile(ROOT/'backtest_report.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in ROOT.rglob('*'):
  if p.is_file() and p.suffix in ['.csv','.json','.png','.md','.py']:z.write(p,str(p.relative_to(ROOT)))
print('Saved report, docs entry, three charts and downloadable archive.')

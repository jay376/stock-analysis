"""Render three-strategy comparisons, trade records, charts and report archive."""
from pathlib import Path
import csv,datetime as dt,json,re,zipfile
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from trades import quotes
ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent
out=json.loads((ROOT/'results.json').read_text())
KEYS=['baseline','buy_hold','sma200']
LABELS=['年度定投','一次买入持有','均线择时']
COLORS=['#e98b39','#8b5fbf','#2474aa']
ENGLISH=['DCA: $5,000/year','Buy & hold: initial $100,000','SMA200: initial $100,000']
lookup={key:{r['start_year']:r for r in out['results'] if r['strategy']==key} for key in KEYS}
base,held,timed=[lookup[k] for k in KEYS]
full=list(range(1990,2007))
def table(head,rows):return '\n'.join(['| '+' | '.join(head)+' |','| '+' | '.join(['---']*len(head))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def money(v):return f'{v/10000:,.2f}'
def pct(v):return f'{v*100:.2f}%'
def read(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))

# All three start-year series use the same end dates and underlying price path.
fig,axs=plt.subplots(3,1,figsize=(12,11),sharex=True,constrained_layout=True)
for key,color,label in zip(KEYS,COLORS,ENGLISH):
 for ax,field,multiplier in zip(axs,['final_value','max_total_capital_drawdown','annualized_on_total_invested'],[1/10000,100,100]):
  ax.plot(full,[lookup[key][y][field]*multiplier for y in full],marker='o',ms=3,label=label,color=color)
axs[0].set_yscale('log');axs[0].axhline(10,ls=':',color='gray',label='Total contributions: $100,000');axs[0].legend()
axs[0].set_ylabel('Final assets (USD 10,000; log)')
axs[0].set_title('TQQQ: 17 completed rolling 20-year windows, three strategies\nSMA200: NDX close signal, next-session close execution; pre-2010 TQQQ simulated')
axs[1].set_ylabel('Max total-capital drawdown (%)');axs[1].legend(fontsize=8)
axs[2].set_ylabel('CAGR on total invested (%)');axs[2].set_xlabel('Window start year (last year = start + 19)')
for ax in axs:ax.grid(alpha=.2)
fig.savefig(ROOT/'comparison.png',dpi=170);plt.close(fig)
fig,axs=plt.subplots(2,1,figsize=(12,7),sharex=True,constrained_layout=True)
for key,color,label in zip(KEYS,COLORS,ENGLISH):
 a=read(ROOT/f'1996_{key}_daily.csv');dates=[dt.date.fromisoformat(r['date']) for r in a]
 axs[0].plot(dates,[float(r['total_value'])/10000 for r in a],label=label,color=color)
 axs[1].plot(dates,[float(r['total_drawdown'])*100 for r in a],label=label,color=color)
axs[0].set_title('1996-2015: total capital including uninvested DCA reserve\nIncludes simulated TQQQ returns before February 2010')
axs[0].set_ylabel('Total capital (USD 10,000)');axs[0].legend();axs[1].set_ylabel('Total-capital drawdown (%)')
for ax in axs:ax.grid(alpha=.2)
fig.savefig(ROOT/'worst_case.png',dpi=170);plt.close(fig)
points=read(ROOT/'2006_sma200_daily.csv')
fig,ax=plt.subplots(figsize=(12,5),constrained_layout=True)
ax.plot([dt.date.fromisoformat(r['date']) for r in points],[float(r['price'])/float(points[0]['price'])*100 for r in points],color='#667085',lw=.9,label='TQQQ total-return NAV (start=100)')
for action,color,marker in [('BUY','#159455','^'),('SELL','#d44949','v')]:
 a=[r for r in points if r['action']==action]
 ax.scatter([dt.date.fromisoformat(r['date']) for r in a],[float(r['price'])/float(points[0]['price'])*100 for r in a],c=color,marker=marker,s=30,label=action,zorder=3)
ax.set_yscale('log');ax.set_ylabel('TQQQ normalized NAV (log)');ax.set_title('2006-2025: all-in / all-cash; pre-2010 simulated SMA200 execution points, initial $100,000')
ax.legend();ax.grid(alpha=.2);fig.savefig(ROOT/'trade_points_2006.png',dpi=170);plt.close(fig)

wide=[]
for y in range(1990,2027):
 row={'起始年':y,'计划结束年':y+19,'截止日期':base[y]['end'],'完整20年':base[y]['complete']}
 for key,label in zip(KEYS,LABELS):
  r=lookup[key][y]
  for title,field in [('已投入本金美元','invested'),('期末资产美元','final_value'),('期末含储备资金美元','ending_with_reserve'),('利润美元','profit'),('总投入本金年化收益率','annualized_on_total_invested'),('含储备预算整体年化','annualized_on_total_budget'),('原现金流年化XIRR_仅参考','xirr'),('最大净值回撤','max_nav_drawdown'),('最大账户余额回撤','max_account_drawdown'),('最大总资金回撤含储备','max_total_capital_drawdown')]:row[label+'_'+title]=r[field]
 wide.append(row)
with (ROOT/'三策略逐窗口对比.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(wide[0]),lineterminator='\n');w.writeheader();w.writerows(wide)
summary_rows=[]
for label,field,fmt in [('期末资产中位数','median_final',money),('最差期末资产','worst_final',money),('最好期末资产','best_final',money),('总本金年化中位数','median_total_cagr',pct),('最差总本金年化','worst_total_cagr',pct),('最大净值回撤中位数','median_mdd',pct),('最差最大净值回撤','worst_mdd',pct),('账户余额回撤中位数','median_account_mdd',pct),('含待投资金总资金回撤中位数','median_total_capital_mdd',pct),('含待投资金总资金最差回撤','worst_total_capital_mdd',pct),('最终亏损窗口数','loss_windows',lambda x:f'{x}/17')]:
 summary_rows.append([label,*[fmt(out['summary'][key][field]) for key in KEYS]])
def asset_table(years):
 return table(['周期','定投期末资产','持有期末资产','择时期末资产','定投年化','持有年化','择时年化'],[[f'{y}—{y+19}',*[money(lookup[key][y]['final_value']) for key in KEYS],*[pct(lookup[key][y]['annualized_on_total_invested']) for key in KEYS]] for y in years])
def dd_table(years):
 return table(['周期','定投净值回撤','持有净值回撤','择时净值回撤','定投含储备资金回撤'],[[f'{y}—{y+19}',*[pct(lookup[key][y]['max_nav_drawdown']) for key in KEYS],pct(base[y]['max_total_capital_drawdown'])] for y in years])
sumdata=out['summary'];comparison=out['comparison'];sens=out['sensitivity']
tradecheck=json.loads((ROOT/'trade_verification.json').read_text())
lines=['# 20年 1990起 纳指100与TQQQ 年度定投、一次买入持有与均线择时对比','',
'数据截至 **2026-11-30**。从1990年逐年滚动，**1990—2006起点共17个完整20年窗口**，2007—2026起点共20个未满20年窗口另列。三种方式均以10万美元为完整周期本金预算，比较期末资产、按累计投入本金计算的年化收益率和回撤。金额除特别注明外均为万美元。','',
'## 三种方式','',
'- **年度定投**：每年1月首个交易日收盘投入5,000美元，连续20年，买入后持有，不择时卖出。','- **一次买入持有**：窗口首个交易日收盘一次买入100,000美元TQQQ，后续不追加、不交易，持有到窗口结束。','- **均线择时**：窗口首个交易日一次入金100,000美元，之后不追加；NDX高于200日均线时全仓TQQQ，低于时全部持有现金。窗口开始时若信号为现金，则等待转多后才首次买入。','',
'## 17个完整窗口汇总','',
f"择时期末资产在{comparison['higher_final']}/17个窗口高于年度定投，在{comparison['sma200_higher_final_vs_buy_hold']}/17个窗口高于一次买入持有。择时相对一次买入持有的最大净值回撤在{comparison['sma200_smaller_drawdown_vs_buy_hold']}/17个窗口更小。择时最差回撤为{pct(out['summary']['sma200']['worst_mdd'])}，最终亏损{out['summary']['sma200']['loss_windows']}/17个窗口。",'',
'本文主表年化统一按“（期末资产 ÷ 累计投入本金）^(1 ÷ 实际年数) − 1”计算，实际年数＝窗口首个交易日至期末的自然天数 ÷ 365。完整窗口三种方式本金均为10万美元，相当于期初准备好全部资金，定投尚未投入的部分持有零息现金。原现金流年化XIRR仅在文末另列参考。','',
table(['指标','每年定投0.5万美元','一次买入10万美元持有','10万美元均线择时'],summary_rows),'',
'![三种策略的完整20年收益与回撤](comparison.png)','',
'## 每个完整20年窗口：期末资产与年化收益','',asset_table(full),'',
'## 每个完整20年窗口：最大回撤','',
'净值回撤剔除年度定投入金影响，故年度定投与一次买入持有的净值回撤相同。为比较完整10万美元预算受到的损失，另列年度定投“含储备资金回撤”：把尚未投入的资金作为零息现金纳入账户。对两种一次投入策略，该指标等于账户余额回撤。','',dd_table(full),'',
 '## 1990—2009窗口示例','',
f"同样10万美元总预算，1990—2009窗口：每年定投5,000美元的期末资产为{money(base[1990]['final_value'])}万美元；期初一次买入持有为{money(held[1990]['final_value'])}万美元；期初10万美元均线择时为{money(timed[1990]['final_value'])}万美元。该窗口全部为TQQQ成立前模拟。",'',
'## 最差回撤与成立后实际行情','',
'择时最差净值回撤发生在2000-03-27至2003-03-31，为−87.34%。均线滞后及反复穿越都会造成损失。下图采用1996—2015窗口，展示三种方式的总资金（含未投入现金）及回撤；该段含TQQQ成立前模拟。','',
'![1996至2015窗口的总资金与回撤](worst_case.png)','',
'**截至2026-11-30，没有全程实际TQQQ行情的完整20年窗口。** TQQQ自2010年成立，本次17个完整窗口全部含成立前模拟；2011年及之后起点虽然全程使用实际行情，但尚未满20年，列在未完成窗口中。','',
'## 执行与计算口径','',
'- 均线信号使用纳斯达克100指数NDX，交易标的是TQQQ。SMA200是当日及此前199个交易日收盘均值，使用1990年前的行情预热。严格高于均线转多，严格低于转空，相等时保持状态。','- 每日收盘确认信号，**下一交易日收盘**全仓买入或卖出；执行前承担旧仓位涨跌。窗口首日按前一交易日信号决定是否买入，不继承窗口开始前的资产或利润。一次买入持有不看均线，窗口首日即买入。','- 1990组覆盖1990年初至2009年最后交易日；每组20个投入年度。允许碎股，股息分配按调整收盘价计入再投资，期末按收盘价估值，不虚构强制卖出订单。','- 现金和年度定投尚未投入的储备资金均按零利息处理；主结果不计交易成本及个人税费。另以择时每次买卖各0.10%成本做敏感性分析。','- 最大净值回撤为剔除外部入金影响的时间加权净值回撤；账户余额回撤直接按已入金账户计算；总资金回撤另计入年度定投尚未投入的10万美元预算。均按每日收盘估值，不是盘中回撤，也不等于相对本金亏损。','- 主表年化以累计投入本金为分母，使用整个窗口实际年数，不按各笔定投的不同投资年限加权。对于完整20年窗口，等同于10万美元初始预算及待投资金持零息现金的整体年化。XIRR另行保留，仅用于查看实际现金流年化；一次投入策略的两种年化相等。未完成窗口CSV另列“含储备预算整体年化”，用期末含储备总资金除以10万美元预算，避免与实际已投入本金口径混用。','',
'## 交易成本敏感性','',
f"择时每次买入和卖出各收取0.10%成交成本后，完整窗口期末资产中位数为{money(sens['median_final'])}万美元，总本金年化中位数为{pct(sens['median_total_cagr'])}，最差最大净值回撤为{pct(sens['worst_mdd'])}。此项只观察择时成本敏感性，三种主策略比较均采用零成本。",'',
'## 尚未完成20年的窗口','',
'以下只展示截至2026-11-30的结果，不参与完整20年汇总。一次买入持有和择时均已投入10万美元；年度定投尚未完成全部投入，不宜直接按当前资产高低评价。','',
table(['计划周期','定投已投入','定投当前资产','定投含储备总资金','持有当前资产','择时当前资产'],[[f'{y}—{y+19}',money(base[y]['invested']),money(base[y]['final_value']),money(base[y]['ending_with_reserve']),money(held[y]['final_value']),money(timed[y]['final_value'])] for y in range(2007,2027)]),'',
'## 择时买卖点记录','',
f"完整20年窗口平均成交{sum(timed[y]['trade_count'] for y in full)/len(full):.2f}次（买入和卖出各算一次），约每年{sum(timed[y]['trade_count'] for y in full)/len(full)/20:.2f}次。首次建仓计入，期末不强制卖出。",'',
f"37个窗口共{tradecheck['executions']}条成交记录和{tradecheck['positions']}条已平仓或未平仓持仓盈亏记录，含信号日、执行日、NDX与SMA200、TQQQ拆股调整收盘价、金额、等值股数、交易后现金和资产。2010年成立前无真实TQQQ价格，对应字段留空，另列模拟净值和份额。期末仍持仓只计市值，不虚构卖出。每个窗口期初10万美元加逐笔盈亏均与期末资产核对一致。",'',
'[全部买卖点CSV](择时全部买卖点.csv) · [全部逐笔盈亏CSV](择时全部逐笔盈亏.csv) · [各窗口明细与字段说明](买卖点说明.md)','',
'![2006至2025窗口的买卖点](trade_points_2006.png)','',
'## 原现金流年化XIRR（仅供参考）','',
'本表保留原算法，按每笔定投入金日期加权，不是本文主表采用的总本金年化。两种一次投入策略的XIRR与总本金年化相等。','',
table(['周期','定投XIRR','持有XIRR','择时XIRR'],[[f'{y}—{y+19}',*[pct(lookup[key][y]['xirr']) for key in KEYS]] for y in full]),'',
'## 数据、模拟与核验','',
'TQQQ实际行情从2010-02-11起，使用调整收盘价计入分配和内部费用。此前沿用已核验每日3倍模型：3倍标的日收益，扣前一已知IRX利率的2倍融资成本和假设1%年费，按日历天数摊销。QQQ成立前用NDX价格收益，之后用QQQ调整收盘价收益；早期缺少指数股息。模拟费用、融资和跟踪误差可能不同于真实基金，成立前模型不能视为实际可交易历史。所有均线信号均用NDX，不以QQQ或TQQQ替代。','',
'长期底层序列沿用tqqq_20year_1985已核验数据至2026-10-30，其后用Yahoo Finance实际调整收盘价延长至2026-11-30。NDX来源为Nasdaq官方历史及Yahoo Finance。[NDX下载接口](https://query1.finance.yahoo.com/v8/finance/chart/%5ENDX?range=3mo&interval=1d) · [TQQQ下载接口](https://query1.finance.yahoo.com/v8/finance/chart/TQQQ?range=3mo&interval=1d)。输入路径及SHA256见sources.json。','',
'全部148次运行（三种主策略与择时成本敏感性，各37个窗口）均通过独立现金及成交份额账本复算。37个一次买入持有窗口均核对首末调整净值比、仅一笔买入且不再交易；普通定投按逐笔入金独立估值，17个完整重叠窗口与既有研究一致；择时另用滞后仓位逐日复算。全部148次运行的新年化率均用“累计本金×(1＋年化率)^实际年数”还原到期末资产进行检查。所有择时执行严格晚于信号日。滚动窗口高度重叠，不能视为独立试验；历史结果不代表未来收益或回撤上限。','',
'[三策略逐窗口对比CSV](三策略逐窗口对比.csv) · [全部结果CSV](window_results.csv) · [成本敏感性CSV](sensitivity_10bp.csv) · [每日行情与信号](daily_inputs.csv) · [JSON结果](results.json) · [核验记录](verification.json) · [输入来源](sources.json) · [回测脚本](study.py)','']
report='\n'.join(lines)
(ROOT/'report.md').write_text(report)
doc=re.sub(r'(!?\[[^\]]*\])\(([^)]+)\)',lambda m:m[0] if m[2].startswith(('http:','https:','#')) else f'{m[1]}(../{ROOT.name}/{m[2]})',report)
name='20年_1990起_纳指100与TQQQ_200日均线择时对比普通定投.md'
(WORK/'docs'/name).write_text(doc)
index=WORK/'docs/README.md';text=index.read_text()
entry=f'| [20年 1990起 纳指100与TQQQ 定投、一次持有与均线择时]({name}) | 17个完整窗口；每年定投5,000美元与期初10万美元持有、全仓择时对比，含买卖点和回撤 | 2026-11-30 |'
if name not in text:
 text=text.replace('\n原始CSV、JSON','\n'+entry+'\n\n原始CSV、JSON')
text=text.replace('17个完整窗口；每年定投5,000美元与期初10万美元持有、全仓择时对比，含买卖点和回撤','17个完整窗口；三策略按总投入本金计算年化，含年度定投、一次持有、全仓择时及买卖点与回撤')
index.write_text(text)
with zipfile.ZipFile(ROOT/'backtest_report.zip','w',zipfile.ZIP_DEFLATED) as z:
 for p in ROOT.rglob('*'):
  if p.is_file() and p.suffix in ['.csv','.json','.png','.md','.py']:z.write(p,str(p.relative_to(ROOT)))
print('Updated three-strategy report, CSV, three charts, docs index and archive.')

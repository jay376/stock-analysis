"""Build the Chinese report and figures from compare.py outputs."""
import csv
import datetime as dt
import json
from pathlib import Path
import re
import html
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

P=Path(__file__).resolve().parent
meta=json.loads((P/'metadata.json').read_text())
allmetrics=list(csv.DictReader((P/'metrics.csv').open(encoding='utf-8-sig')))
numeric=['max_drawdown','volatility','total_return','cagr','ulcer_index','worst_day']
for m in allmetrics:
    for k in numeric:m[k]=float(m[k])
two={m['code']:m for m in allmetrics if m['window']=='2y' and '-HKD' not in m['code']}
five={m['code']:m for m in allmetrics if m['window']=='5y' and '-HKD' not in m['code']}
selected=['515450','159307','515300']
assert [m['code'] for m in sorted(two.values(),key=lambda m:abs(m['max_drawdown']))[:3]]==selected
shortnames={c:meta[c]['name'] for c in two}
shortnames.update({'3070.HK':'平安香港高息股ETF','3110.HK':'Global X恒生高股息率ETF'})
liquidity={r['symbol']:float(r['mean_close_times_volume'])/1e8 for r in csv.DictReader((P/'liquidity.csv').open(encoding='utf-8-sig'))}
tr={}
for r in csv.DictReader((P/'nav_total_return.csv').open(encoding='utf-8-sig')):
    tr.setdefault(r['code'],{})[r['date']]=float(r['total_wealth'])
days=[(dt.date(2024,12,4)+dt.timedelta(days=i)).isoformat() for i in range(731) if (dt.date(2024,12,4)+dt.timedelta(days=i)).weekday()<5]
def aligned(c):
    s=tr[c];keys=sorted(s);v=np.array([s[max(k for k in keys if k<=d)] for d in days]);return v/v[0]
vectors={c:aligned(c) for c in selected+['513630','512890']}
ret=np.array([vectors[c][1:]/vectors[c][:-1]-1 for c in selected])
corr=np.corrcoef(ret)
(P/'selected_correlation.json').write_text(json.dumps(dict(codes=selected,correlation=corr.tolist()),indent=2)+'\n')
fig,axes=plt.subplots(2,1,figsize=(11,8),layout='constrained')
dateobjects=[dt.date.fromisoformat(d) for d in days]
for c,v in vectors.items():
    axes[0].plot(dateobjects,v,label=c,lw=1.3)
    axes[1].plot(dateobjects,(v/np.maximum.accumulate(v)-1)*100,label=c,lw=1)
axes[0].set(title='Dividend ETF comparison | CNY, dividends reinvested',ylabel='Initial wealth = 1')
axes[1].set(ylabel='Drawdown (%)',title='Selected three plus mainland low-vol and HK low-vol comparators')
for ax in axes:ax.grid(alpha=.2);ax.legend(ncol=5,fontsize=8)
fig.savefig(P/'total_return_and_drawdown.png',dpi=160)
fig,ax=plt.subplots(figsize=(10,7),layout='constrained')
for c,m in two.items():
    color='seagreen' if c in selected else 'darkorange' if c.startswith(('513','159545','3070','3110')) else 'steelblue'
    ax.scatter(m['volatility']*100,-m['max_drawdown']*100,color=color,s=55 if c in selected else 28)
    ax.annotate(c,(m['volatility']*100,-m['max_drawdown']*100),xytext=(5,6),textcoords='offset points',fontsize=8)
ax.set(xlabel='Annualized volatility (%)',ylabel='Maximum drawdown magnitude (%)',title='2024-12-04 to 2026-12-04 | Lower left is calmer');ax.grid(alpha=.2)
ax.margins(x=.12,y=.12)
fig.savefig(P/'risk_comparison.png',dpi=160)

text='''# 多周期 2021至2026年 A股与港股红利指数及ETF 稳定性比较

数据截至**2026-12-04**，采集日期2026-12-05。按“最大回撤优先，再核对波动、修复表现、较长历史、费用和流动性”的口径，本次样本优先选择 **515450南方红利低波50、159307博时红利低波100、515300嘉实300红利低波**。三只均投资A股；并非要求A股、港股各占名额。本结果是本次筛选样本和指定区间内的候选，不是对全市场所有ETF或未来风险的绝对排名。

“稳”定义为持有期间净值波动和回撤较小，不以股息率高或分红次数多来替代风险指标。已计入现金分红再投资和份额拆分，避免除息造成虚假回撤。

## 最终三个候选

统一比较区间为**2024-12-04至2026-12-04**，人民币口径、含红利再投资。最大回撤是期间从某个高点到随后低点的最大跌幅，与从起点买入的盈亏不同。

| 优先序 | ETF | 跟踪指数 | 两年最大回撤 | 年化波动率 | 两年累计收益 | 规模（亿元） | 管理费＋托管费/年 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
'''
for i,c in enumerate(selected,1):
    m=two[c];d=meta[c]
    text+=f"| {i} | {c} {d['name']} | {d['index']} | {m['max_drawdown']:.2%} | {m['volatility']:.2%} | {m['total_return']:+.2%} | {d['size_cny_100m']:.2f} | {d['annual_fee_pct']:.2f}% |\n"
text+='''
规模为2026-09-30披露值；费用为采集时基金基本资料所列管理费与托管费之和，不含交易佣金及其他运作费用，基金历史净值已扣除当时实际运作费用。

### 515450：本次优先考虑的一只

跟踪标普中国A股大盘红利低波50指数。最近两年最大回撤、平均处于回撤状态的程度以及最大回撤修复速度，在本次候选中表现突出。五年窗口最大回撤约14.25%、年化波动约13.63%，并非只靠一个最近区间取得较低风险。

最新前五为格力电器、雅戈尔、五粮液、双汇发展、伊利股份；全组合制造业37.34%、金融业31.16%、交通运输12.82%。其中“制造业”是宽口径分类，包含多种消费制造企业，不能等同于纯工业周期。它仍有明显的消费、金融和传统行业风险。管理费与托管费合计0.60%/年，费用并不低。

### 159307：较低费用、100只股票的红利低波方案

跟踪中证红利低波动100指数，管理费与托管费合计0.20%/年，规模70.16亿元。2026年三季度全组合制造业42.36%、金融业20.90%、交通运输11.88%。

它2024年成立，自身没有完整五年实盘历史。因此，五年验证参考同指数的515100：该ETF五年最大回撤13.94%、年化波动14.12%。这只能说明同指数老产品的历史风险，不能写成159307自身的五年回测；同指数不同ETF的实际回报、跟踪和现金管理仍可能不同。选择159307主要结合本身两年数据、较低费用和足够规模，而不是把新基金较短历史冒充长期稳定。

### 515300：两年和五年波动率都较低的备选

跟踪沪深300红利低波动指数。两年年化波动约11.21%，低于另两只；但两年最大回撤13.87%，比515450深，最大回撤修复也更慢。五年窗口最大回撤14.56%、年化波动13.19%。所以日常波动小与跌得最浅并不是一回事。

最新前五为格力电器、双汇发展、美的集团、浙能电力、中国建筑；全组合金融30.91%、制造业27.34%、公用事业15.48%，有大盘股和传统行业倾向。

![含分红总回报与回撤对照](total_return_and_drawdown.png)

## A股、港股ETF统一比较

下表共16只：9只A股标的ETF、5只在内地上市的港股标的ETF、2只香港上市ETF。香港上市的3070和3110使用复权收盘价并折算人民币，其余使用人民币基金净值构造总回报；后者更能反映资产本身风险，前者还包含市场价格相对净值的波动，二者不是完全相同的观测口径。

| ETF | 投资方向 | 两年最大回撤 | 年化波动率 | 两年累计收益 |
| --- | --- | ---: | ---: | ---: |
'''
for c,m in sorted(two.items(),key=lambda z:abs(z[1]['max_drawdown'])):
    direction='港股（香港上市）' if '.HK' in c else '港股（内地上市）' if c.startswith('513') or c=='159545' else 'A股'
    text+=f"| {c} {shortnames[c]} | {direction} | {m['max_drawdown']:.2%} | {m['volatility']:.2%} | {m['total_return']:+.2%} |\n"
text+='''
![两年风险对照](risk_comparison.png)

### 为什么没有把港股硬塞进前三

同一区间里，纳入的港股红利产品最大回撤和波动整体高于所选三只。港股里，**513630摩根标普港股通低波红利ETF**可以作为单独的港股候选：两年最大回撤16.09%、年化波动13.10%、累计收益28.29%；规模108.42亿元。它的波动率在本次港股样本中较低，但不能称为全市场“最稳”。

513630最新全组合公用事业24.53%、金融16.43%、房地产13.08%、工业11.42%、能源10.49%，与大量持有银行的A股低波指数也有区别；地产、公用事业的利率敏感性，以及汇率，都需要关注。

如果限定最终三个里面必须有一个港股方向，可将515300替换成513630；这是增加市场分散的选择，会放宽纯粹追求较小历史回撤的筛选标准。本文默认不强制市场配额。

**香港上市ETF**也纳入了：3070平安香港高息股ETF，跟踪中证香港红利相关指数；3110 Global X恒生高股息率ETF，跟踪恒生高股息率指数。3070两年回撤略小于513630，但年化波动17.23%，明显更高；3110五年最大回撤23.78%，2020年窗口最大回撤约25.05%。较高的派息率不能替代稳定性。

3466恒生高股息30ETF也核对过，但成立时间较短，无法覆盖完整两年共同窗口，未参与本次排名。新产品缺少历史不等于风险小。

## 五年与2020年压力窗口核对

五年区间为2021-12-03至2026-12-04，只列当时已存在且覆盖完整区间的基金，不把指数成立前回溯或其他ETF的记录冒充自身实盘。

| ETF | 五年最大回撤 | 五年年化波动率 | 五年累计收益 |
| --- | ---: | ---: | ---: |
'''
for c,m in sorted(five.items(),key=lambda z:abs(z[1]['max_drawdown'])):
    text+=f"| {c} {shortnames[c]} | {m['max_drawdown']:.2%} | {m['volatility']:.2%} | {m['total_return']:+.2%} |\n"
text+='''
在2019-12-31至2020-12-31的压力窗口，515300最大回撤约14.44%，512890约15.88%，510880约17.13%；港股3110约25.05%，3070约25.90%。515450在2020年初成立、515100在2020年5月成立，未覆盖完整压力区间；159307更晚成立，均不列入该窗口比较。任何“两年最大回撤”都不是未来亏损上限。

## 修复速度、费用与成交活跃度

修复是含红利再投资序列首次重新达到该次回撤前高，不是单位净值重新达到原值。

| ETF | 两年最大回撤前高 | 低点 | 修复日 | 近20个交易日成交活跃度估算 |
| --- | --- | --- | --- | ---: |
'''
for c in selected+['513630']:
    m=two[c];symbol=c+('.SZ' if c=='159307' else '.SS')
    text+=f"| {c} | {m['peak_date']} | {m['trough_date']} | {m['recovery_date'] or '尚未修复'} | 约{liquidity[symbol]:.2f}亿元/日 |\n"
text+='''
成交活跃度使用最近20个有成交交易日的“收盘价×成交份额”均值估算，不是交易所精确成交金额；只能辅助判断活跃程度，未获取实时买卖价差、盘口深度或申赎溢价。因此不把成交量大直接等同于任意大额下单都容易成交。

同为中证红利低波动指数的512890与563020也比较过。512890规模大、成交活跃，但最新金融业占比56.33%，两年回撤13.98%、年化波动12.09%；563020管理加托管费合计0.20%，但两年回撤14.30%、波动12.20%。它们可作为流动性或费率偏好的替代，本次未进入回撤优先的前三。指数成份少或多、股票单只权重较小，都不能替代行业集中度检查。

## 三个候选不等于三个独立风险来源

'''
text+=f"所选三只在同一两年区间的日收益两两相关系数约为{min(corr[0,1],corr[0,2],corr[1,2]):.2f}—{max(corr[0,1],corr[0,2],corr[1,2]):.2f}。三只都偏A股红利低波，持仓和因子可能重叠；名单用于挑选产品，不意味着三只各买三分之一就能显著分散风险。\n"
text+='''
## 数据与计算口径

- 首先从基金代码目录筛出红利、高股息、低波类ETF，再选覆盖主要指数、已有历史和一定规模的代表产品；相同指数保留若干不同费率产品核对。没有对全市场每只ETF做穷举，亦未纳入债券、现金及红利主动基金。
- 内地上市ETF每日总回报因子为`(当日净值＋每份现金分红)×当日拆分比例/前次净值`，现金分红和拆分从分红送配表读取。特别处理512890在2021-10-22的1:2拆分、510880早期份额折算；不直接用累计净值比值代替红利再投资。
- 每只基金的计算日收益与数据源`equityReturn`核对；差异超过0.08个百分点的记录均发生在成立初期、原数据按周披露且回报字段为零的阶段，均早于本次两年和五年窗口。明细见审计JSON。
- 香港上市ETF采用Yahoo复权收盘价，3110与3070先以港元计算，再以HKD/CNY日汇率折算人民币，以便与人民币净值比较；港股实际报价日之外沿用最近价格，汇率可继续变化。并在CSV保留港元原币风险指标。香港上市ETF现金分红税务、个人汇兑成本和交易费用未按个人身份另行扣除。
- 全部采用中国内地、香港及汇率数据的工作日并集，非交易日沿用最近可得值；年化波动为该共同日历上的日简单收益样本标准差乘以√252。共同两年样本521个观测点；并集含更多假期零收益，波动数字会与只用本市场交易日的终端指标略有差异。
- 最大回撤按归一化总资产除以此前历史最高值减一计算；平均回撤深度使用回撤平方均值的平方根辅助观察。回撤修复与区间终点有关。仅使用日终披露值，不代表盘中最大跌幅。
- 基金净值已经扣除基金自身运作费用并反映基金层面实际税费；不额外再次扣除管理费。不计个人申赎或交易成本。港股ETF场内市价可能出现溢价，净值收益并不等于每位交易者的成交收益。
- 主要来源为天天基金/东方财富与Yahoo；香港ETF基金身份另核对3110管理人页面。没有对每只基金的每期官方报告逐一审计。排名对区间选择、风险偏好和观测口径敏感，不应将小数点后的细微差别当成未来确定优势。

来源：[基金目录](https://fund.eastmoney.com/js/fundcode_search.js)、[515450基本资料](https://fundf10.eastmoney.com/jbgk_515450.html)、[159307基本资料](https://fundf10.eastmoney.com/jbgk_159307.html)、[515300基本资料](https://fundf10.eastmoney.com/jbgk_515300.html)、[513630基本资料](https://fundf10.eastmoney.com/jbgk_513630.html)、[3110管理人页面](https://www.globalxetfs.com.hk/funds/hang-seng-high-dividend-yield-etf/)、[3070行情](https://finance.yahoo.com/quote/3070.HK/)、[3110行情](https://finance.yahoo.com/quote/3110.HK/)。各只原始净值、分红、行业和成交快照保存在同目录，链接模式为`https://fund.eastmoney.com/pingzhongdata/代码.js`、`https://fundf10.eastmoney.com/fhsp_代码.html`及`https://api.fund.eastmoney.com/f10/HYPZ/?fundCode=代码&year=2026`。

下载：[全样本风险指标](metrics.csv)、[基金元数据](metadata.json)、[含分红净值序列](nav_total_return.csv)、[分红拆分事件](fund_events.csv)、[成交活跃度](liquidity.csv)、[日收益审计](return_audit.json)、[计算脚本](compare.py)。
'''
(P/'report.md').write_text(text)
docname='多周期_2021至2026年_A股与港股红利指数及ETF_稳定性比较.md'
for name in ['total_return_and_drawdown.png','risk_comparison.png','metrics.csv','metadata.json','nav_total_return.csv','fund_events.csv','liquidity.csv','return_audit.json','compare.py']:
    text=text.replace(']('+name+')','](../'+P.name+'/'+name+')')
(P.parent/'docs'/docname).write_text(text)
idx=P.parent/'docs/README.md';s=idx.read_text();entry=f'| [多周期 2021至2026年 A股与港股红利指数及ETF 稳定性比较]({docname}) | 16只ETF统一两年风险对照、五年与2020压力核对，选出三个稳健候选 | 2026-12-04 |\n\n'
if entry not in s:idx.write_text(s.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
print('Selected',selected,'correlation',corr.tolist())

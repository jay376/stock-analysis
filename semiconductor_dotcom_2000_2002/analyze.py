"""Dot-com bust: actual SOX/SOXX observations versus ideal daily 3x SOX.
Run: PYTHONPATH=.deps python3 semiconductor_dotcom_2000_2002/analyze.py
Uses archived original Yahoo responses, not a splice of actual and proxy returns.
"""
import csv
import datetime as dt
import json
import math
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

P=Path(__file__).resolve().parent
SOURCE=P
def load(symbol):
    j=json.loads((SOURCE/f'{symbol}_raw.json').read_text())['chart']['result'][0]
    return [(dt.datetime.fromtimestamp(t,dt.timezone.utc).date().isoformat(),float(v))
            for t,v in zip(j['timestamp'],j['indicators']['quote'][0]['close']) if v and v>0]
sox=load('SOX');soxx=load('SOXX')
peak=max((r for r in sox if '2000-01-01'<=r[0]<'2001-01-01'),key=lambda r:r[1])
trough=min((r for r in sox if peak[0]<=r[0]<'2003-01-01'),key=lambda r:r[1])
period=[r for r in sox if peak[0]<=r[0]<=trough[0]]
nav=1.;rows=[];log_nav=0.
for i,(date,close) in enumerate(period):
    daily=close/period[i-1][1]-1 if i else 0.
    assert 1+3*daily>0
    nav*=1+3*daily;log_nav+=math.log1p(3*daily)
    rows.append(dict(date=date,sox_close=close,sox_normalized=close/peak[1],ideal_3x_nav=nav,sox_daily_return=daily))
assert math.isclose(nav,math.exp(log_nav),rel_tol=1e-12)
assert math.isclose(math.prod(1+r['sox_daily_return'] for r in rows),trough[1]/peak[1],rel_tol=1e-12)
assert min(rows,key=lambda r:r['ideal_3x_nav'])['date']==trough[0]
actual=[r for r in soxx if '2001-01-01'<=r[0]<'2003-01-01']
pk=actual[0];mdd=(0.,pk,pk)
for r in actual:
    if r[1]>pk[1]:pk=r
    dd=r[1]/pk[1]-1
    if dd<mdd[0]:mdd=(dd,pk,r)
with (P/'daily.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
results=dict(sox_peak=peak,sox_trough=trough,sox_return=trough[1]/peak[1]-1,
             ideal_daily_3x_return=nav-1,ideal_daily_3x_remaining_fraction=nav,
             actual_soxx_max_drawdown=mdd,actual_soxx_first=actual[0],
             actual_soxx_first_to_trough=mdd[2][1]/actual[0][1]-1)
(P/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
fig,ax=plt.subplots(figsize=(10,5),layout='constrained')
dates=[dt.date.fromisoformat(r['date']) for r in rows]
ax.plot(dates,[r['sox_normalized']*100 for r in rows],label='SOX price index (actual)',lw=1.5)
ax.plot(dates,[r['ideal_3x_nav']*100 for r in rows],label='Ideal daily 3x SOX (simulation)',lw=1.5)
ax.set_yscale('log');ax.set(title='Dot-com bust: semiconductor index vs ideal daily 3x',ylabel='Starting value = 100 (log scale)')
ax.grid(alpha=.25,which='both');ax.legend();fig.savefig(P/'drawdown.png',dpi=160);plt.close(fig)
name='3年_2000至2002年_SOXX与SOXL_互联网泡沫回撤.md'
report=f'''# 3年 2000至2002年 SOXX与SOXL 互联网泡沫回撤

研究日期：2026-12-07。SOXX于2001-07-10成立，SOXL于2010-03-11成立，两者都没有2000年泡沫顶部的实际ETF行情。这里把半导体行业指数、每日三倍模拟和SOXX成立后的实际表现分别列出。

## 同一时间范围的行业压力对比

取SOX在2000年的最高收盘点，到其随后截至2002年底的最低收盘点，区间为{peak[0]}—{trough[0]}，共{len(period)-1}个日收益率。使用收盘价，不是盘中高低点。

| 对象 | 计算口径 | 跌幅 | 起初投入10万美元后剩余 |
| --- | --- | ---: | ---: |
| SOX半导体指数 | 实际价格指数；用于观察SOXX成立前行业跌幅 | {results['sox_return']:.2%} | {100000*trough[1]/peak[1]:,.2f}美元 |
| 假设每日3倍半导体多头 | SOX逐日收益三倍复利；仅为SOXL式压力模拟 | {nav-1:.5%} | {100000*nav:,.2f}美元 |

SOX由{peak[1]:.2f}点降到{trough[1]:.2f}点。三倍模拟损失约99.99%，几乎损失全部本金；这不是实际SOXL历史。SOX与SOXX/SOXL各时期真实基准并不完全相同，不能把指数及模拟直接写成两只ETF的同期回报。

三倍模拟每日计算 `净值[t] = 净值[t-1] × (1 + 3 × SOX当日收益率)`，没有把整个区间跌幅直接乘三。未计股息、管理费、融资成本、跟踪误差、税费及实际产品可能发生的调整或清算。模拟最低值也发生在{trough[0]}。这是明确假设下的历史压力情景，不是精确重建一只当时不存在的基金。

![泡沫破裂期间行业指数与每日3倍模拟](drawdown.png)

## SOXX成立后实际跌了多少

已保存交易数据从{actual[0][0]}开始。在2001年至2002年可用实盘窗口内，SOXX最大收盘价回撤为**{mdd[0]:.2%}**，从{mdd[1][0]}到{mdd[2][0]}；若高点投入10万美元，低点约剩{100000*(1+mdd[0]):,.2f}美元。

如果从首个可用交易日{actual[0][0]}开始持有，到2002年低点，跌幅为{results['actual_soxx_first_to_trough']:.2%}。这两个起点不同。实际ETF这一段没有涵盖2000年顶部，因此不能拿67.26%当作行业整轮泡沫跌幅。

SOXX使用拆股调整后的收盘价，以上主要是价格跌幅；该区间复权含息序列算出的最大回撤也约67.26%。未把2008年金融危机低点混入2000—2002年互联网泡沫窗口。

## 对持有的含义

普通半导体行业指数在这轮熊市下跌约84%，每日三倍多头则可能接近归零。连续下跌和途中大幅震荡共同作用，反弹期间也会重新增加风险敞口，不能用“跌了84%所以三倍跌252%”计算。上述模拟低点后，回到本金需要约{(1/nav-1)*100:,.0f}%涨幅；拆股或反向拆股不会恢复已损失本金。

## 来源与复现

- [iShares SOXX官方产品资料](https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf)：成立日2001-07-10；成立日期依据此前保存的官方页面核对。
- [Direxion SOXL官方产品页](https://www.direxion.com/product/daily-semiconductor-bull-bear-3x-etfs)：产品及每日三倍目标；此前保存的SOXL交易序列始于2010-03-11。本次访问产品页未获得可用响应。
- [Yahoo SOX历史行情](https://finance.yahoo.com/quote/%5ESOX/history/)与[SOXX历史行情](https://finance.yahoo.com/quote/SOXX/history/)；使用工作区先前保存的原始响应，不需要用今天成分股倒推历史。
- 原始输入的1999—2002时间段切片：[SOX](SOX_raw.json)、[SOXX](SOXX_raw.json)，保留原响应时间戳及价格数值。
- 下载：[逐日计算](daily.csv)、[结果](results.json)、[复现脚本](analyze.py)。
'''
(P/'report.md').write_text(report)
for fn in ['drawdown.png','daily.csv','results.json','analyze.py','SOX_raw.json','SOXX_raw.json']:
    report=report.replace(f']({fn})',f'](../{P.name}/{fn})')
(P.parent/'docs'/name).write_text(report)
index=P.parent/'docs/README.md';text=index.read_text()
entry=f'| [3年 2000至2002年 SOXX与SOXL 互联网泡沫回撤]({name}) | SOX实际跌幅、每日三倍压力模拟与SOXX成立后实际回撤 | 2002-10-09 |\n\n'
if entry not in text:index.write_text(text.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
print(json.dumps(results,ensure_ascii=False,indent=2))

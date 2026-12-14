"""GOOG conditional lower barriers, ten sessions to 2026-12-28.
Run: PYTHONPATH=.deps python3 goog250_twoweeks_20261214/estimate.py
"""
import csv,datetime as dt,json,math,re,statistics
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
j=json.loads((P/'daily_raw.json').read_text())['data']['usGOOG.OQ']
a=j['qfqday']
rows=[dict(date=x[0],open=float(x[1]),close=float(x[2]),high=float(x[3]),low=float(x[4])) for x in a]
assert [r['date'] for r in rows]==sorted({r['date'] for r in rows})
quote=re.search(r'="(.*?)"',(P/'quote.raw').read_bytes().decode('gb18030')).group(1).split('~')
assert quote[30].startswith('2026-12-11')
S=float(quote[3]);assert abs(rows[-1]['close']-S)<.005
assert rows[-1]['date']=='2026-12-11' and abs(rows[-1]['low']-259.08)<.005
start=dt.date(2026,12,11);end=dt.date(2026,12,28)
sessions=[start+dt.timedelta(days=i) for i in range(1,(end-start).days+1)
          if (start+dt.timedelta(days=i)).weekday()<5 and start+dt.timedelta(days=i)!=dt.date(2026,12,25)]
assert len(sessions)==10
T=len(sessions)/252
returns=[math.log(y['close']/x['close']) for x,y in zip(rows,rows[1:])]
Phi=lambda x:.5*math.erfc(-x/math.sqrt(2))
def prob(target,vol,mu=0.):
    gap=math.log(S/target);drift=mu-.5*vol**2;den=vol*math.sqrt(T)
    terminal=Phi((-gap-drift*T)/den)
    touch=terminal+math.exp(-2*drift*gap/vol**2)*Phi((-gap+drift*T)/den)
    assert 0<=terminal<=touch<=1
    return touch,terminal
scenarios=[];vols={}
rng=np.random.default_rng(20261214);paths=200000
for lookback in [20,60,120,252]:
    vol=statistics.stdev(returns[-lookback:])*math.sqrt(252);vols[lookback]=vol
    drift=-.5*vol**2
    terminal_range=Phi((math.log(260/S)-drift*T)/(vol*math.sqrt(T)))-Phi((math.log(250/S)-drift*T)/(vol*math.sqrt(T)))
    for target in [260.,255.,250.]:
        touch,terminal=prob(target,vol)
        scenarios.append(dict(lookback_returns=lookback,annualized_volatility=vol,target=target,
                              required_decline=1-target/S,touch_probability=touch,
                              terminal_below_probability=terminal,terminal_250_to_260_probability=terminal_range))
# Verify the 60-day case for all barriers with Brownian bridges.
vol=vols[60];v=vol**2/252;x=np.full(paths,math.log(S))
hits={b:np.zeros(paths,dtype=bool) for b in [260.,255.,250.]}
for _ in sessions:
    y=x-.5*v+math.sqrt(v)*rng.standard_normal(paths)
    for barrier,hit in hits.items():
        u=x-math.log(barrier);w=y-math.log(barrier)
        crossing=np.exp(-2*np.maximum(u,0)*np.maximum(w,0)/v)
        hit|=(u<=0)|(w<=0)|(rng.random(paths)<crossing)
    x=y
verification=[]
for b,hit in hits.items():
    mc=float(np.mean(hit));expected=prob(b,vol)[0]
    assert abs(mc-expected)<.005
    verification.append(dict(barrier=b,analytic=expected,mc=mc,paths=paths))
range_mc=float(np.mean((x>=math.log(250))&(x<math.log(260))))
expected_range=next(r['terminal_250_to_260_probability'] for r in scenarios if r['lookback_returns']==60)
assert abs(range_mc-expected_range)<.005
historical=[]
for target in [260.,255.,250.]:
    ratios=[]
    for i in range(len(rows)-len(sessions)):
        future=rows[i+1:i+1+len(sessions)]
        ratios.append(min(r['low']/rows[i]['close'] for r in future)<target/S)
    for sample in [252,len(ratios)]:
        subset=ratios[-sample:]
        historical.append(dict(target=target,window_count=len(subset),touch_count=sum(subset),frequency=sum(subset)/len(subset)))
result=dict(as_of=str(start),spot=S,last_intraday_low=rows[-1]['low'],target_end=str(end),sessions=len(sessions),
            session_dates=[str(d) for d in sessions],scenarios=scenarios,historical_comparable_moves=historical,
            verification=dict(barriers=verification,terminal_range_mc=range_mc,terminal_range_analytic=expected_range),
            assumptions='Constant volatility, arithmetic expected return mu=0; continuous GBM barriers; 260 approximates entering USD250-259.99 from above; not option-implied or calibrated forecast',
            source=dict(quote='https://qt.gtimg.cn/q=usGOOG',daily='https://web.ifzq.gtimg.cn/appstock/app/usfqkline/get?param=usGOOG.OQ,day,,,320,qfq'))
(P/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
with (P/'scenarios.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(scenarios[0]),lineterminator='\n');w.writeheader();w.writerows(scenarios)
pct=lambda x:f'{x*100:.1f}%'
report='''# 2周 2026年12月 GOOG 再次进入250多美元概率估计

研究日期2026-12-14。最新完整交易日为**2026-12-11**，GOOG收盘**264.80美元**，当日最低**259.08美元**。如果“250多”指250—259.99美元，上一交易日盘中已经到过；本报告估计从最新收盘以后再次进入的概率。

未来两周按到**2026-12-28**收盘计算，约**10个交易日**。排除圣诞节12月25日休市，12月24日提前收市仍按一个交易日处理。

## 主要条件情景

采用近60—120个日收益的波动率，期间再次触及260美元附近、进入250多的连续模型概率约**82%—83%**；触及255约**63%—66%**；触及250整约**46%—50%**。两周末恰好收在250—259.99美元区间约**17%—18%**。

“曾经到过”和“期末仍在区间”是不同事件。跌到250以下仍算曾经触及250，但不算期末处于250多。

| 波动样本 | 年化波动率 | 期间触及260附近 | 期间触及255 | 期间触及250 | 期末在250—259.99 |
| --- | ---: | ---: | ---: | ---: | ---: |
'''
for n in [20,60,120,252]:
    sub=[r for r in scenarios if r['lookback_returns']==n]
    report+=f"| 近{n}个日收益 | {pct(vols[n])} | {pct(sub[0]['touch_probability'])} | {pct(sub[1]['touch_probability'])} | {pct(sub[2]['touch_probability'])} | {pct(sub[0]['terminal_250_to_260_probability'])} |\n"
report+='''
以264.80为起点，进入260附近只需跌1.81%，到255需跌3.70%，到250需跌5.59%。所以“250多”的再次触及概率明显高于“250整”。近20日到近一年不同波动估计，对260的结果约79%—84%，对250约41%—53%；这些是情景差异，不是统计置信区间。

## 历史同等幅度下跌频率

将每个历史收盘价作为起点，检查随后10个交易日的最低价是否达到与当前目标相同的相对跌幅。以下窗口重叠且未按当前市场状态筛选，不能直接当作今天的预测概率。

| 相当于当前目标 | 最近252个完整窗口 | 全部310个完整窗口 |
| --- | ---: | ---: |
'''
for target in [260.,255.,250.]:
    subset=[r for r in historical if r['target']==target]
    report+=f"| {target:.0f}美元 | {pct(subset[0]['frequency'])}（{subset[0]['touch_count']}/{subset[0]['window_count']}） | {pct(subset[1]['frequency'])}（{subset[1]['touch_count']}/{subset[1]['window_count']}） |\n"
report+='''
## 方法与限制

当前价格及日内低点来自腾讯美股报价；日线为腾讯GOOG.OQ前复权日线，320条，日期从2025-09-05到2026-12-11。不得使用不带.OQ的异常日线响应：该响应只含2011和2026两条数据，已弃用。Yahoo本次接口限流或超时，没有将旧行情冒充最新数据。

使用前复权收盘价对数日收益的样本标准差乘√252估计波动。前复权不是精确的现金分红再投资账户。模型为 `dS/S=μdt+σdW`，取μ=0，即预期算术价格收益为零，对数漂移为−σ²/2。未来波动保持各情景样本水平是明确假设，不代表真实方向预期。

令a=ln(S/目标)、m=−σ²/2、T=10/252，期末低于目标的概率为Φ[(-a−mT)/(σ√T)]；期间触及在此基础上加exp(−2ma/σ²)×Φ[(-a+mT)/(σ√T)]。期末处于250—260之间由两个正态分布累计概率相减计算。

近60日情景以20万条路径和布朗桥复核，三个触及门槛及期末区间概率与解析值误差均小于0.5个百分点。此核验只检查数值计算，不能验证市场预测能力。

连续模型用穿过260近似进入250—259.99区间；现实可能跳空越过整个区间，也可能因重大消息改变波动和趋势。未使用当前期权隐含波动率、跳跃过程或新闻事件校准，所有概率都是条件模型结果，不能当作精确真实概率。

## 来源与下载

- [腾讯GOOG报价](https://qt.gtimg.cn/q=usGOOG)、[腾讯GOOG日线](https://web.ifzq.gtimg.cn/appstock/app/usfqkline/get?param=usGOOG.OQ,day,,,320,qfq)。
- [报价快照](quote.raw)、[日线原始响应](daily_raw.json)。
- [概率情景CSV](scenarios.csv)、[JSON结果](results.json)、[复现脚本](estimate.py)。
'''
(P/'report.md').write_text(report)
for file in ['quote.raw','daily_raw.json','scenarios.csv','results.json','estimate.py']:
    report=report.replace(f']({file})',f'](../{P.name}/{file})')
name='2周_2026年12月_GOOG_再次进入250多美元概率估计.md'
(P.parent/'docs'/name).write_text(report)
index=P.parent/'docs/README.md';s=index.read_text()
entry=f'| [2周 2026年12月 GOOG 再次进入250多美元概率估计]({name}) | 区分250—259区间与250整，期间触及及期末区间条件概率 | {start} |\n\n'
if entry not in s:index.write_text(s.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
print(json.dumps(dict(spot=S,vols=vols,scenarios=scenarios,historical=historical,verification=result['verification']),ensure_ascii=False,indent=2))

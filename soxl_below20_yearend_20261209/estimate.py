"""Conditional SOXL USD20 barrier estimates through 2026-12-31.
Run: PYTHONPATH=.deps python3 soxl_below20_yearend_20261209/estimate.py
"""
import csv,datetime as dt,hashlib,json,math,re,statistics
from pathlib import Path
import numpy as np
P=Path(__file__).resolve().parent
raw=json.loads((P/'daily_raw.json').read_text())['chart']['result'][0]
q=raw['indicators']['quote'][0];adjusted=raw['indicators']['adjclose'][0]['adjclose']
rows=[dict(date=dt.datetime.fromtimestamp(t,dt.timezone.utc).date().isoformat(),close=float(c),adjusted=float(a),low=float(lo))
      for t,c,a,lo in zip(raw['timestamp'],q['close'],adjusted,q['low']) if c and a and lo]
start=dt.date.fromisoformat(rows[-1]['date']);end=dt.date(2026,12,31)
assert start==dt.date(2026,12,8)
calendar=[start+dt.timedelta(days=i) for i in range(1,(end-start).days+1)]
sessions=[d for d in calendar if d.weekday()<5 and d!=dt.date(2026,12,25)]
assert len(sessions)==16
quote=(P/'tencent_quote.raw').read_bytes().decode('gb18030');fields=re.search(r'="(.*?)"',quote).group(1).split('~')
assert fields[30].startswith('2026-12-08') and abs(float(fields[3])-rows[-1]['close'])<.005
S=rows[-1]['close'];B=20.;gap=math.log(S/B);T=len(sessions)/252
returns=[math.log(y['adjusted']/x['adjusted']) for x,y in zip(rows,rows[1:])]
Phi=lambda x:.5*math.erfc(-x/math.sqrt(2))
def analytic(vol,mu):
    drift=mu-.5*vol**2;den=vol*math.sqrt(T)
    terminal=Phi((-gap-drift*T)/den)
    touch=terminal+math.exp(-2*drift*gap/vol**2)*Phi((-gap+drift*T)/den)
    assert 0<=terminal<=touch<=1
    return touch,terminal
rng=np.random.default_rng(20261209);paths=200000
scenarios=[]
for n in [20,60,120,252,len(returns)]:
    vol=statistics.stdev(returns[-n:])*math.sqrt(252)
    hit,terminal=analytic(vol,0.)
    x=np.full(paths,gap);close_hit=np.zeros(paths,dtype=bool);bridge_hit=np.zeros(paths,dtype=bool)
    variance=vol**2/252
    for _ in sessions:
        y=x-.5*variance+math.sqrt(variance)*rng.standard_normal(paths)
        close_hit|=y<0
        bridge_prob=np.exp(-2*np.maximum(x,0)*np.maximum(y,0)/variance)
        bridge_hit|=(x<=0)|(y<=0)|(rng.random(paths)<bridge_prob)
        x=y
    mc_hit=float(np.mean(bridge_hit));mc_terminal=float(np.mean(x<0));any_close=float(np.mean(close_hit))
    assert abs(mc_hit-hit)<.005 and abs(mc_terminal-terminal)<.005
    assert mc_terminal<=any_close<=mc_hit
    log_neutral_hit,log_neutral_terminal=analytic(vol,.5*vol**2)
    scenarios.append(dict(lookback_returns=n,annualized_volatility=vol,daily_volatility=vol/math.sqrt(252),
                          assumed_expected_arithmetic_annual_return=0.,touch_probability=hit,
                          any_daily_close_below_probability_mc=any_close,yearend_below_probability=terminal,
                          log_drift_zero_touch_sensitivity=log_neutral_hit,log_drift_zero_yearend_sensitivity=log_neutral_terminal,
                          mc_touch=mc_hit,mc_terminal=mc_terminal,mc_paths=paths))
threshold=B/S;windows=[]
for i in range(len(rows)-len(sessions)):
    forward=rows[i+1:i+1+len(sessions)];base=rows[i]['adjusted']
    min_low_ratio=min(z['low']*z['adjusted']/z['close']/base for z in forward)
    min_close_ratio=min(z['adjusted']/base for z in forward)
    windows.append(dict(start=rows[i]['date'],end=forward[-1]['date'],
                        touched=min_low_ratio<threshold,any_close=min_close_ratio<threshold,
                        terminal=forward[-1]['adjusted']/base<threshold))
history=[]
for n in [252,len(windows)]:
    subset=windows[-n:]
    history.append(dict(start_dates_sample=len(subset),first_start=subset[0]['start'],last_start=subset[-1]['start'],
                        touch_count=sum(z['touched'] for z in subset),touch_frequency=sum(z['touched'] for z in subset)/len(subset),
                        any_close_frequency=sum(z['any_close'] for z in subset)/len(subset),
                        terminal_frequency=sum(z['terminal'] for z in subset)/len(subset)))
result=dict(as_of=str(start),end=str(end),horizon_sessions=len(sessions),session_dates=[str(d) for d in sessions],
            spot=S,barrier=B,required_decline=1-B/S,scenarios=scenarios,historical_comparable_moves=history,
            method='GBM with constant volatility; main case expected arithmetic return mu=0; continuous barrier approximation; daily close via Monte Carlo',
            limitations='Conditional model scenarios, not option-implied or calibrated real-world probabilities; historical windows overlap and are not conditioned on current market state',
            sources=dict(yahoo='https://query1.finance.yahoo.com/v8/finance/chart/SOXL?range=5y&interval=1d&events=div%2Csplits',
                         tencent='https://qt.gtimg.cn/q=usSOXL',raw_sha256=hashlib.sha256((P/'daily_raw.json').read_bytes()).hexdigest()))
(P/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
with (P/'scenarios.csv').open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(scenarios[0]),lineterminator='\n');w.writeheader();w.writerows(scenarios)
pct=lambda x:f'{100*x:.1f}%'
report=f'''# 1个月 2026年12月 SOXL 年底前跌破20美元概率估计

研究时间2026-12-09，最新完整交易日为**2026-12-08**。Yahoo收盘{S:.2f}美元，与腾讯行情一致；当日最高34.89、最低31.70美元。到20美元还需下跌**{pct(1-B/S)}**。

问题限定为从最新收盘之后到**2026-12-31**，不是未来两个月。美股约剩**{len(sessions)}个交易日**，排除12月25日休市；12月24日半日仍按一个交易日处理。

## 条件情景估计

若未来波动延续近60—120个交易日的水平，期间触及20美元的模型概率约**40%—47%**；至少一个交易日收盘低于20约**30%—36%**；12月31日收盘低于20约**22%—27%**。上述范围是不同波动假设的结果，不是置信区间，也不是已经校准的真实概率。

| 波动样本 | 年化波动率 | 期间触及20 | 至少一天收盘低于20 | 年底收盘低于20 |
| --- | ---: | ---: | ---: | ---: |
'''
for r in scenarios:
    label=f"近{r['lookback_returns']}个日收益" if r['lookback_returns']<1000 else f"约5年（{r['lookback_returns']}个日收益）"
    report+=f"| {label} | {pct(r['annualized_volatility'])} | {pct(r['touch_probability'])} | {pct(r['any_daily_close_below_probability_mc'])} | {pct(r['yearend_below_probability'])} |\n"
report+='''
近20日波动很高，若这种状态持续，触及概率约58%；近一年波动下约31%。不能只取最高的一个数字当作预测。近期12月3日收盘47.62美元，到12月8日收盘32.65美元，风险状态变化很快。

## 历史同等跌幅出现频率

用每个历史起点的价格作基准，观察随后16个交易日最低价是否相对起点跌超过38.74%。使用调整比例消除拆股及分配因素，不直接数过去价格低于20美元的次数。

'''
for h in history:
    report+=f"- 最近{h['start_dates_sample']}个可观察完整窗口起点：触及同等跌幅{h['touch_count']}次，频率{pct(h['touch_frequency'])}；至少一个收盘达到同等跌幅为{pct(h['any_close_frequency'])}，末日达到为{pct(h['terminal_frequency'])}。\n"
report+='''
历史窗口重叠，既不独立，也未按当前高波动状态筛选；它们是历史背景，不等于今天起的事件概率。历史频率与条件模型明显不同，也说明不能把40%—47%当作经过预测验证的精确概率。

## 模型、方向与限制

使用SOXL本身调整收盘价的对数日收益标准差估计波动，并乘√252年化。主情景为几何布朗运动 `dS/S=μdt+σdW`，取预期算术价格收益μ=0，因此对数漂移为−σ²/2；这个假设不是市场真实预期，也不是期权风险中性概率。JSON另列对数漂移为零的敏感性结果。

令a=ln(S/20)、m=μ−σ²/2、T=16/252，期末概率为Φ[(-a−mT)/(σ√T)]；连续触及概率在此基础上加exp(−2ma/σ²)×Φ[(-a+mT)/(σ√T)]。

每个波动情景另用20万条路径及布朗桥复核，触及和末日概率与解析解误差均在0.5个百分点内；至少一天收盘跌破用这些路径的日终值统计。计算一致不代表模型已经通过市场预测检验。

连续触及仅近似盘中跌破，模型不含跳空、波动聚集及重大事件，未用当日期权链校准。未来波动、趋势或拆并股变化都需要重新估计；20美元门槛假设没有拆并股或特别分配改变其经济含义。

## 来源与下载

[Yahoo SOXL历史行情](https://finance.yahoo.com/quote/SOXL/history/)、[腾讯SOXL报价](https://qt.gtimg.cn/q=usSOXL)。行情截至12月8日收盘，12月9日尚未开盘。

下载：[情景表](scenarios.csv)、[结果](results.json)、[复现脚本](estimate.py)、[Yahoo原始响应](daily_raw.json)、[腾讯原始响应](tencent_quote.raw)。
'''
# Use actual simulated daily-close numbers in the introductory range.
mid=[r for r in scenarios if r['lookback_returns'] in [60,120]]
low=min(r['any_daily_close_below_probability_mc'] for r in mid);high=max(r['any_daily_close_below_probability_mc'] for r in mid)
report=report.replace('**30%—36%**',f'**{pct(low)}—{pct(high)}**')
(P/'report.md').write_text(report)
name='1个月_2026年12月_SOXL_年底前跌破20美元概率估计.md'
doc=re.sub(r'(!?\[[^\]]*\])\(([^)]+)\)',lambda m:m[0] if m[2].startswith(('https:','http:','#')) else f'{m[1]}(../{P.name}/{m[2]})',report)
(P.parent/'docs'/name).write_text(doc)
index=P.parent/'docs/README.md';text=index.read_text()
entry=f'| [1个月 2026年12月 SOXL 年底前跌破20美元概率估计]({name}) | 16个交易日触及、任一天收盘及年底收盘低于20的条件情景与历史参考 | {start} |\n\n'
if entry not in text:index.write_text(text.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
print(json.dumps(dict(spot=S,sessions=len(sessions),scenarios=scenarios,history=history),ensure_ascii=False,indent=2))

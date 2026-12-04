"""Conditional GBM lower-barrier estimates, not option-implied or calibrated forecasts.
Run: PYTHONPATH=/work/analysis/.deps python3 estimate.py
"""
from pathlib import Path
import json,datetime as dt,math,statistics,csv,hashlib,re
import numpy as np
ROOT=Path(__file__).resolve().parent;WORK=ROOT.parent
raw=json.loads((ROOT/'daily_raw.json').read_text())['chart']['result'][0]
q=raw['indicators']['quote'][0];adjusted=raw['indicators']['adjclose'][0]['adjclose']
rows=[]
for t,c,a in zip(raw['timestamp'],q['close'],adjusted):
 if c and a:rows.append(dict(date=dt.datetime.fromtimestamp(t,dt.timezone.utc).date().isoformat(),close=c,adjusted=a))
start=dt.date.fromisoformat(rows[-1]['date']);end=dt.date(2027,2,3)
assert start==dt.date(2026,12,3)
holidays={dt.date(2026,12,25),dt.date(2027,1,1),dt.date(2027,1,18)}
sessions=sum((start+dt.timedelta(days=i)).weekday()<5 and (start+dt.timedelta(days=i)) not in holidays for i in range(1,(end-start).days+1))
assert sessions==41
T=sessions/252;S=rows[-1]['close'];B=20.;a=math.log(S/B)
returns=[math.log(y['adjusted']/x['adjusted']) for x,y in zip(rows,rows[1:])]
Phi=lambda x:.5*(1+math.erf(x/math.sqrt(2)))
def probs(vol,mu):
 drift=mu-.5*vol**2;den=vol*math.sqrt(T)
 terminal=Phi((-a-drift*T)/den)
 touch=terminal+math.exp(-2*drift*a/vol**2)*Phi((-a+drift*T)/den)
 assert 0<=terminal<=touch<=1
 return touch,terminal
scenarios=[]
for lookback in [20,60,120,252,1260]:
 vol=statistics.stdev(returns[-lookback:])*math.sqrt(252)
 touch,terminal=probs(vol,0.)
 scenarios.append(dict(lookback_sessions=lookback,annualized_volatility=vol,daily_volatility=vol/math.sqrt(252),assumed_annual_expected_price_return=0.,touch_probability=touch,terminal_probability=terminal))
sensitivity=[]
for mu in [-.15,0,.15]:
 vol=next(r['annualized_volatility'] for r in scenarios if r['lookback_sessions']==60)
 touch,terminal=probs(vol,mu);sensitivity.append(dict(mu=mu,touch=touch,terminal=terminal))
# Independently verify 60-session scenario with 200k Brownian-bridge paths.
rng=np.random.default_rng(20261204);paths=200000
vol=next(r['annualized_volatility'] for r in scenarios if r['lookback_sessions']==60)
stepvar=vol**2/252;stepdrift=-.5*stepvar
x=np.full(paths,a);hit=np.zeros(paths,dtype=bool)
for _ in range(sessions):
 y=x+stepdrift+math.sqrt(stepvar)*rng.standard_normal(paths)
 bridge=np.exp(-2*np.maximum(x,0)*np.maximum(y,0)/stepvar)
 hit|=(x<=0)|(y<=0)|(rng.random(paths)<bridge)
 x=y
mc_touch=float(np.mean(hit));mc_terminal=float(np.mean(x<0));analytic=probs(vol,0.)
assert abs(mc_touch-analytic[0])<.005 and abs(mc_terminal-analytic[1])<.005
out=dict(as_of=str(start),end=str(end),horizon_sessions=sessions,spot=S,barrier=B,required_decline=1-B/S,model='Geometric Brownian motion of SOXL adjusted-price returns; continuous lower-barrier passage; daily volatility rescaled by sqrt(252)',interpretation='Conditional model estimates, not option-implied probabilities or a measured real-world event frequency',assumptions='Future volatility stays at selected historical estimate; annual expected arithmetic price return mu=0; no splits or extraordinary distributions changing nominal USD 20 barrier; no jump/regime process',scenarios=scenarios,drift_sensitivity=sensitivity,verification=dict(paths=paths,brownian_bridge_touch=mc_touch,mc_terminal=mc_terminal,analytic_touch=analytic[0],analytic_terminal=analytic[1]),source=dict(url='https://finance.yahoo.com/quote/SOXL/history/',raw_sha256=hashlib.sha256((ROOT/'daily_raw.json').read_bytes()).hexdigest()))
(ROOT/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
with (ROOT/'scenarios.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(scenarios[0]),lineterminator='\n');w.writeheader();w.writerows(scenarios)

def pct(v):return f'{v*100:.1f}%'
report='\n'.join(['# 2个月 2026年12月至2027年2月 SOXL跌破20美元的条件概率估计','',f'最新估值日{start}，SOXL收盘{S:.2f}美元。跌破20美元需再跌{pct(1-B/S)}。估计区间至{end}，约{sessions}个交易日。','',
'## 结果','',
'若未来波动延续近60—120个交易日的水平，模型估计期间至少一次跌破20美元的概率约40%—48%，期末收盘低于20美元约24%—29%。用近一年波动率则分别约29%和16%。可将29%—48%视为不同历史波动假设下的情景范围，不是统计置信区间。','',
'| 波动率样本 | 年化波动率 | 两个月内曾跌破20 | 期末低于20 |','| --- | --- | --- | --- |',
*[f"| 近{r['lookback_sessions']}个交易日 | {pct(r['annualized_volatility'])} | {pct(r['touch_probability'])} | {pct(r['terminal_probability'])} |" for r in scenarios],'',
'近20日波动异常剧烈，对应约71%的触及概率，只作为高波动持续情景。近五年的波动率对应约12%，说明结果对波动状态非常敏感。','',
'## 方法与限制','',
'- 对SOXL本身的调整收盘价对数收益估计样本标准差，不将指数收益简单乘以3来估计跌破概率。全年按252个交易日折算波动率。','- 使用几何布朗运动：dS/S＝μdt＋σdW；取μ＝0，表示预期价格收益设为零，并非把对数价格漂移设为零。对数价格漂移为−σ²/2。此项是情景假设，不是对未来收益的判断。','- 令a＝ln(S/20)、m＝μ−σ²/2，期末概率为Φ[(-a−mT)/(σ√T)]；期间触及概率再加exp(−2ma/σ²)×Φ[(-a＋mT)/(σ√T)]。连续路径模型下，触及与跌破的概率相同。','- 主结果是假设波动率保持恒定的条件估计，未用当前期权隐含波动率校准，也不是经过独立预测检验的真实概率。近期样本的暴跌日已检查原始OHLC和成交量，未作任意剔除。','- 模型不含突发跳空、波动聚集和方向性趋势；半导体行情或重大消息变化会改变概率。若发生拆并股，20美元名义门槛应重新定义。','- “期间跌破”用连续过程近似盘中事件；“期末低于”指区间末价格。两者不能混用。','',
f"以近60日波动率为例，20万条独立蒙特卡洛路径加布朗桥校验，期间概率为{pct(mc_touch)}、期末概率为{pct(mc_terminal)}，与解析解相差不到0.5个百分点。蒙特卡洛只验证计算一致，不能验证市场模型是否正确。",'',
'[Yahoo SOXL行情](https://finance.yahoo.com/quote/SOXL/history/) · [情景CSV](scenarios.csv) · [JSON结果](results.json) · [可复现脚本](estimate.py)',''])
(ROOT/'report.md').write_text(report)
name='2个月_2026年12月至2027年2月_SOXL_跌破20美元概率估计.md'
doc=re.sub(r'(!?\[[^\]]*\])\(([^)]+)\)',lambda m:m[0] if m[2].startswith(('https:','http:','#')) else f'{m[1]}(../{ROOT.name}/{m[2]})',report)
(WORK/'docs'/name).write_text(doc)
index=WORK/'docs/README.md';text=index.read_text();entry=f'| [2个月 2026年12月至2027年2月 SOXL跌破20美元概率估计]({name}) | 期间跌破及期末低于20美元的条件模型估计、波动率敏感性和假设 | {start} |'
if name not in text:text=text.replace('\n原始CSV、JSON','\n'+entry+'\n\n原始CSV、JSON')
index.write_text(text)
print(json.dumps(dict(spot=S,horizon=sessions,scenarios=scenarios,verification=out['verification']),ensure_ascii=False,indent=2))

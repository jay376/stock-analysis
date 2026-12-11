"""Conditional daily-reset 3x scenarios: QQQ ending at USD510 in four months.
Run: python3 qqq510_tqqq_4months_20261211/estimate.py
"""
import csv,datetime as dt,json,math,re
from pathlib import Path
P=Path(__file__).resolve().parent
quote=(P/'tencent_quote.raw').read_bytes().decode('gb18030')
fields={s:b.split('~') for s,b in re.findall(r'v_us(\w+)="(.*?)"',quote)}
assert all(fields[s][30].startswith('2026-12-10') for s in ['QQQ','TQQQ'])
S=float(fields['QQQ'][3]);L=float(fields['TQQQ'][3]);target=510.
start=dt.date(2026,12,10);end=dt.date(2027,4,9)
holidays={dt.date(2026,12,25),dt.date(2027,1,1),dt.date(2027,1,18),dt.date(2027,2,15),dt.date(2027,3,26)}
sessions=[start+dt.timedelta(days=i) for i in range(1,(end-start).days+1)
          if (start+dt.timedelta(days=i)).weekday()<5 and start+dt.timedelta(days=i) not in holidays]
N=len(sessions);assert N==81
g=math.log(target/S)/N
paths=[];ledger=[]
for amp in [0.,.01,.02,.03,.04]:
    logs=[g+(amp if i%2==0 else -amp) for i in range(N)]
    correction=sum(logs)/N-g;logs=[x-correction for x in logs]
    qqq=S;tqqq=L
    for date,x in zip(sessions,logs):
        r=math.expm1(x);assert 1+3*r>0
        qqq*=1+r;tqqq*=1+3*r
        ledger.append(dict(path_amplitude=amp,date=str(date),qqq_return=r,qqq=qqq,tqqq=tqqq))
    assert math.isclose(qqq,target,rel_tol=1e-12)
    assert math.isclose(tqqq,L*math.exp(sum(math.log1p(3*math.expm1(x)) for x in logs)),rel_tol=1e-12)
    paths.append(dict(log_shock_amplitude=amp,qqq_daily_return_min=min(math.expm1(x) for x in logs),
                      qqq_daily_return_max=max(math.expm1(x) for x in logs),end_qqq=qqq,end_tqqq=tqqq,
                      tqqq_return=tqqq/L-1))
volatility=[]
for vol in [.2,.3,.4,.5]:
    value=L*(target/S)**3*math.exp(-3*vol**2*N/252)
    volatility.append(dict(assumed_qqq_annual_volatility=vol,approximate_tqqq=value))
result=dict(as_of=str(start),qqq_spot=S,tqqq_spot=L,target_qqq=target,qqq_return=target/S-1,
            requested_horizon='从2026-12-11起约四个月，2027-04-11为周日，取此前2027-04-09收盘',
            end=str(end),sessions=N,paths=paths,volatility_approximation=volatility,
            assumptions='Hypothetical QQQ daily price returns used as Nasdaq-100 return proxy; TQQQ resets daily at exactly 3x; no additional financing, management cost, tracking difference, cash distributions, or splits',
            interpretation='Conditional endpoint scenarios, not prediction ranges or confidence intervals',
            source='https://qt.gtimg.cn/q=usQQQ,usTQQQ')
(P/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
for name,rows in [('scenarios.csv',paths),('daily_paths.csv',ledger)]:
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
report=f'''# 4个月 2026年12月至2027年4月 QQQ跌至510时TQQQ价格情景

研究日期2026-12-11，最近完整交易日为**2026-12-10**。腾讯收盘报价：**QQQ {S:.2f}美元，TQQQ {L:.2f}美元**。Yahoo接口本次返回限流，未将其写成独立报价核验来源。

未来约4个月，以2027-04-09（4月11日周日之前的交易日）为终点，距报价日约**{N}个交易日**，已扣除圣诞、元旦、马丁路德金日、总统日及耶稣受难日。提前收市日仍按一个交易日处理。

## 估计结果

QQQ从{S:.2f}降至510，相当于下跌**{(1-target/S)*100:.2f}%**。在以下示例路径中，平缓下跌时TQQQ约23.21美元；交替日波动在约2%—3%附近时，约21.03—18.58美元。可以把约19—23美元视为这些具体假设的量级参考，约21美元为其中一个示例，不是唯一终值，也不是统计预测区间。

| QQQ路径 | 每日涨跌范围 | 四个月后QQQ | 理想每日三倍TQQQ |
| --- | ---: | ---: | ---: |
'''
labels=['平缓匀速下跌','约1%幅度交替震荡','约2%幅度交替震荡','约3%幅度交替震荡','约4%幅度交替震荡']
for label,r in zip(labels,paths):
    report+=f"| {label} | {r['qqq_daily_return_min']:+.2%} 至 {r['qqq_daily_return_max']:+.2%} | 510.00美元 | **{r['end_tqqq']:.2f}美元** |\n"
report+='''
交替震荡路径是在每日对数价格趋势上交替加减固定扰动，并作很小的平均修正，保证81天后QQQ恰好为510。它们是可复核的确定性路径，不是随机模拟出的置信上下界；更剧烈的路径可以低于表中水平。

## 波动率近似交叉参考

连续时间的理想每日三倍关系近似为 `TQQQ终值 ≈ 起始TQQQ × (510/起始QQQ)^3 × exp(−3×σ²×T)`，σ为假设QQQ年化实现波动率，T=81/252年。这里没有对未来波动率作预测。

| 假设QQQ年化波动率 | 近似TQQQ终值 |
| --- | ---: |
'''
for r in volatility:report+=f"| {r['assumed_qqq_annual_volatility']:.0%} | {r['approximate_tqqq']:.2f}美元 |\n"
report+='''
## 计算口径

每一天使用 `TQQQ[t]=TQQQ[t−1]×(1+3×QQQ当日收益率)`。TQQQ实际目标是纳斯达克100指数每日收益的三倍，此处用QQQ价格收益近似；ETF费用、分红及跟踪差异使二者并不完全相同。

结果未另扣融资和管理成本，也未加入分配、拆并股及其他跟踪差异。实际TQQQ价格会因此与理想路径不同，若发生拆并股，应按新份额口径解释名义美元价格。

四个月累计跌幅不能直接乘三。平缓下跌情景的每日复利结果为23.21美元，而把QQQ四个月跌幅直接乘三会算出约18.58美元；两者不是同一种路径假设。大幅震荡会进一步消耗每日杠杆组合的价值。

## 来源与下载

- [腾讯QQQ与TQQQ报价](https://qt.gtimg.cn/q=usQQQ,usTQQQ)、[原始报价快照](tencent_quote.raw)。
- [情景CSV](scenarios.csv)、[逐日路径](daily_paths.csv)、[JSON结果](results.json)、[复现脚本](estimate.py)。
'''
(P/'report.md').write_text(report)
for file in ['tencent_quote.raw','scenarios.csv','daily_paths.csv','results.json','estimate.py']:
    report=report.replace(f']({file})',f'](../{P.name}/{file})')
name='4个月_2026年12月至2027年4月_QQQ与TQQQ_跌至510价格情景.md'
(P.parent/'docs'/name).write_text(report)
index=P.parent/'docs/README.md';s=index.read_text()
entry=f'| [4个月 2026年12月至2027年4月 QQQ与TQQQ 跌至510价格情景]({name}) | QQQ终点510的每日三倍路径、震荡幅度及波动率参考 | 2026-12-10 |\n\n'
if entry not in s:index.write_text(s.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
print(json.dumps(result,ensure_ascii=False,indent=2))

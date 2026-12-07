"""Historical high-water-mark drawdowns; 20% reversal bull-stage gains.
Run: python3 semiconductor_top3_history_20261207/analyze.py
Input CSV retains archived Yahoo split-adjusted closes; excludes cash dividends.
"""
import csv
import datetime as dt
import json
from pathlib import Path
P=Path(__file__).resolve().parent
THRESHOLD=.20

def save(name,rows):
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def load(symbol):
    with (P/f'{symbol}_prices.csv').open(encoding='utf-8-sig') as f:
        return [(r['date'],float(r['close'])) for r in csv.DictReader(f)]
def drawdowns(a):
    peak=trough=a[0];out=[]
    def record(recovery):
        return dict(peak_date=peak[0],trough_date=trough[0],return_pct=(trough[1]/peak[1]-1)*100,
                    start_price=peak[1],end_price=trough[1],recovery_date=recovery,
                    peak_to_trough_days=(dt.date.fromisoformat(trough[0])-dt.date.fromisoformat(peak[0])).days)
    for row in a[1:]:
        if row[1]>=peak[1]:
            if trough[1]<peak[1]:out.append(record(row[0]))
            peak=trough=row
        elif row[1]<trough[1]:trough=row
    if trough[1]<peak[1]:out.append(record('未收复前高'))
    out.sort(key=lambda r:r['return_pct'])
    for i,row in enumerate(out,1):row['rank']=i
    # Independent full-series peak-to-current maximum must match first episode.
    maximum=a[0][1];worst=0
    for _,price in a:
        maximum=max(maximum,price);worst=min(worst,price/maximum-1)
    assert abs(worst*100-out[0]['return_pct'])<1e-10
    return out

def rallies(a,threshold=THRESHOLD):
    low=high=a[0];trend=0;pivots=[]
    for z in a[1:]:
        if trend==0:
            if z[1]<low[1]:low=z
            if z[1]>high[1]:high=z
            if z[1]/low[1]>=1+threshold:pivots.append(('low',low,True));trend=1;high=z
            elif z[1]/high[1]<=1-threshold:pivots.append(('high',high,True));trend=-1;low=z
        elif trend==1:
            if z[1]>high[1]:high=z
            elif z[1]/high[1]<=1-threshold:pivots.append(('high',high,True));trend=-1;low=z
        else:
            if z[1]<low[1]:low=z
            elif z[1]/low[1]>=1+threshold:pivots.append(('low',low,True));trend=1;high=z
    if trend:pivots.append(('high' if trend==1 else 'low',high if trend==1 else low,False))
    out=[]
    for x,y in zip(pivots,pivots[1:]):
        if x[0]!='low':continue
        assert y[0]=='high' and x[1][0]<y[1][0]
        out.append(dict(trough_date=x[1][0],peak_date=y[1][0],return_pct=(y[1][1]/x[1][1]-1)*100,
                        start_price=x[1][1],end_price=y[1][1],status=f'已由{threshold:.0%}回撤确认结束' if y[2] else '进行中',
                        trough_to_peak_days=(dt.date.fromisoformat(y[1][0])-dt.date.fromisoformat(x[1][0])).days))
    chronological=sorted(out,key=lambda r:r['trough_date'])
    assert all(x['peak_date']<y['trough_date'] for x,y in zip(chronological,chronological[1:]))
    out.sort(key=lambda r:r['return_pct'],reverse=True)
    for i,row in enumerate(out,1):row['rank']=i
    return out

results={}
for symbol in ['SOXX','SOX']:
    a=load(symbol);dd=drawdowns(a);up=rallies(a)
    results[symbol]=dict(first=a[0][0],last=a[-1][0],observations=len(a),drawdowns_top3=dd[:3],rallies_top3=up[:3],rallies_30pct_sensitivity=rallies(a,.3)[:3])
    save(f'{symbol}_drawdowns_ranked.csv',dd);save(f'{symbol}_rallies_ranked.csv',up)
(P/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
report='''# 多周期 1994至2026年 SOXX与SOX 最大回撤和阶段上涨Top3

研究日期2026-12-07。近40年指约1986—2026，但SOXX于2001-07-10成立，可用交易日线从2001-07-13开始；可信SOX指数日线从1994-05-04开始。**没有完整40年ETF或指数日线，以下不称为40年完整排名。**

本次行情接口返回限流，使用之前保存、已校验的完整历史日线，截至2026-11-06；2026-11-09之后的变动不包含在此次排名中。未拼接SOX和SOXX，二者单独计算。

## 统计规则

- 使用每日收盘价。SOXX价格已作拆股调整，不含现金分红再投资；SOX是价格指数，也不含股息。盘中极值可能导致不同跌幅。
- 回撤：从运行历史最高收盘价，到收复该高点前的最低收盘价，按最低/最高−1计算。收复前高才结束一次回撤，未结束的阶段也纳入。一次长期回撤可能包含多次经济事件，不把其中的每一段下跌重复排入前三。
- 阶段上涨：用20%反向变动确认高低点。低点后上涨20%确认转涨，此后更新高点；从高点跌20%确认这一上涨阶段结束。下跌阶段中反弹20%确认下一个低点。按高点/低点−1排名。末尾进行中阶段也纳入，但需注明。边界由事后行情确认，并不是可以买到最低、卖在最高的策略。
- 上涨和回撤采用不同且明确的常用统计定义，不能将上涨表和回撤表交替拼成同一套牛熊周期。若改用30%回落结束上涨，阶段会合并，前三名会变化；JSON另附30%阈值敏感性结果。

'''
for symbol in ['SOXX','SOX']:
    r=results[symbol]
    report+=f"## {symbol}：{r['first']}—{r['last']}\n\n"
    report+='SOXX实际ETF行情。\n\n' if symbol=='SOXX' else 'SOX半导体行业指数参考，不是成立前的真实SOXX回报；ETF的基准、成分与费用均可能不同。\n\n'
    report+='最大回撤前三：\n\n| 排名 | 高点日期 | 低点日期 | 跌幅 | 收复前高 |\n| --- | --- | --- | ---: | --- |\n'
    for x in r['drawdowns_top3']:report+=f"| {x['rank']} | {x['peak_date']} | {x['trough_date']} | {x['return_pct']:.2f}% | {x['recovery_date']} |\n"
    report+='\n阶段上涨前三（按20%反向变动划分）：\n\n| 排名 | 低点日期 | 高点日期 | 涨幅 | 资产倍数 | 状态 |\n| --- | --- | --- | ---: | ---: | --- |\n'
    for x in r['rallies_top3']:report+=f"| {x['rank']} | {x['trough_date']} | {x['peak_date']} | +{x['return_pct']:.2f}% | {1+x['return_pct']/100:.2f}倍 | {x['status']} |\n"
    report+='\n'
report+='''## 与互联网泡沫单独窗口的区别

上次的SOX −83.94%指2000-03-10到2002-10-09。若一直未收复2000年高点，继续统计到2008-11-20，SOX最低降至171.32点，整段最大回撤为−87.15%，2017-11-21才收复旧高。因此这次的最大回撤跨越互联网泡沫和金融危机，不表示2000—2002单独跌了87.15%。

SOXX同理：2001-08-02到2002-10-09跌67.26%；若继续持有至2008年更低点，累计回撤约70.50%。这里没有将2007—2008下跌重复列作第二个历史高点回撤事件。

SOX回撤第二和第三大出现在1990年代，都是SOXX成立前的行业历史。SOXX实盘排名与更长的行业指数排名不同。

## 来源与下载

- [SOXX官方成立日期](https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf)。
- [Yahoo SOXX历史行情](https://finance.yahoo.com/quote/SOXX/history/)、[Yahoo SOX历史行情](https://finance.yahoo.com/quote/%5ESOX/history/)。本次使用先前保存原响应的日期及收盘价，提取为可独立复现的CSV，未修改价格数值。
- 输入：[SOXX日线](SOXX_prices.csv)、[SOX日线](SOX_prices.csv)。
- 全部排名：[SOXX回撤](SOXX_drawdowns_ranked.csv)、[SOXX上涨](SOXX_rallies_ranked.csv)、[SOX回撤](SOX_drawdowns_ranked.csv)、[SOX上涨](SOX_rallies_ranked.csv)。
- [结果与阈值敏感性](results.json)、[计算脚本](analyze.py)。
'''
(P/'report.md').write_text(report)
name='多周期_1994至2026年_SOXX与SOX_最大回撤和阶段上涨Top3.md'
for filename in [p.name for p in P.iterdir() if p.suffix in {'.csv','.json','.py'}]:report=report.replace(f']({filename})',f'](../{P.name}/{filename})')
(P.parent/'docs'/name).write_text(report)
index=P.parent/'docs/README.md';s=index.read_text();entry=f'| [多周期 1994至2026年 SOXX与SOX 最大回撤和阶段上涨Top3]({name}) | 实际ETF与成立前行业指数分列，历史高点回撤与20%转折上涨排名 | 2026-11-06 |\n\n'
if entry not in s:index.write_text(s.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
print(json.dumps(results,ensure_ascii=False,indent=2))

"""Independent event-window drawdowns; 20% reversal bull-stage gains.
Run: python3 semiconductor_top3_history_20261207/analyze.py
Input CSV retains archived Yahoo split-adjusted closes; excludes cash dividends.
"""
import csv
import datetime as dt
import json
from pathlib import Path
P=Path(__file__).resolve().parent
THRESHOLD=.20
WINDOWS=[
    ('1994—1996行业调整','1994-01-01','1996-12-31'),
    ('1997—1999行业调整','1997-01-01','1999-12-31'),
    ('互联网泡沫破裂','2000-01-01','2002-12-31'),
    ('2003—2006行业周期','2003-01-01','2006-12-31'),
    ('全球金融危机','2007-01-01','2009-12-31'),
    ('2010—2012行业调整','2010-01-01','2012-12-31'),
    ('2013—2016行业调整','2013-01-01','2016-12-31'),
    ('2017—2019行业调整','2017-01-01','2019-12-31'),
    ('新冠冲击','2020-01-01','2020-12-31'),
    ('2021—2022紧缩熊市','2021-01-01','2022-12-31'),
    ('2023—2025行业调整','2023-01-01','2025-12-31'),
    ('2026年内调整（截至数据日）','2026-01-01','2026-12-31'),
]

def save(name,rows):
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def load(symbol):
    with (P/f'{symbol}_prices.csv').open(encoding='utf-8-sig') as f:
        return [(r['date'],float(r['close'])) for r in csv.DictReader(f)]
def drawdowns(a):
    assert all(x[2]<y[1] for x,y in zip(WINDOWS,WINDOWS[1:]))
    assert all(sum(start<=date<=end for _,start,end in WINDOWS)==1 for date,_ in a)
    out=[]
    for event,start,end in WINDOWS:
        segment=[row for row in a if start<=row[0]<=end]
        if len(segment)<2:continue
        peak=segment[0];worst=0.;pair=None
        for row in segment[1:]:
            if row[1]>peak[1]:peak=row
            dd=row[1]/peak[1]-1
            if dd<worst:worst=dd;pair=(peak,row)
        if pair is None:continue
        high,low=pair
        status='完整窗口'
        if start<a[0][0] and segment[0][0]==a[0][0]:status='仅覆盖可用行情部分'
        if end>a[-1][0]:status='窗口尚未完成'
        out.append(dict(event=event,window_start=start,window_end=end,
                        peak_date=high[0],trough_date=low[0],return_pct=worst*100,
                        start_price=high[1],end_price=low[1],status=status,
                        peak_to_trough_days=(dt.date.fromisoformat(low[0])-dt.date.fromisoformat(high[0])).days))
    out.sort(key=lambda row:row['return_pct'])
    for i,row in enumerate(out,1):row['rank']=i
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
(P/'event_windows.json').write_text(json.dumps([dict(event=n,start=s,end=e) for n,s,e in WINDOWS],ensure_ascii=False,indent=2)+'\n')
for symbol in ['SOXX','SOX']:
    a=load(symbol);dd=drawdowns(a);up=rallies(a)
    results[symbol]=dict(first=a[0][0],last=a[-1][0],observations=len(a),drawdowns_top3=dd[:3],rallies_top3=up[:3],rallies_30pct_sensitivity=rallies(a,.3)[:3])
    save(f'{symbol}_drawdowns_ranked.csv',dd);save(f'{symbol}_rallies_ranked.csv',up)
(P/'results.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
report='''# 多周期 1994至2026年 SOXX与SOX 最大回撤和阶段上涨Top3

研究日期2026-12-08。近40年指约1986—2026，但SOXX于2001-07-10成立，可用交易日线从2001-07-13开始；可信SOX指数日线从1994-05-04开始。**没有完整40年ETF或指数日线，以下不称为40年完整排名。**

本次行情接口返回限流，使用之前保存、已校验的完整历史日线，截至2026-11-06；2026-11-09之后的变动不包含在此次排名中。未拼接SOX和SOXX，二者单独计算。

## 统计规则

- 使用每日收盘价。SOXX价格已作拆股调整，不含现金分红再投资；SOX是价格指数，也不含股息。盘中极值可能导致不同跌幅。
- 回撤：按下表明确列明、互不重叠的主要市场事件窗口分别计算。每个窗口内取一次最大的先高后低收盘价跌幅，再比较排名。**2000—2002互联网泡沫与2007—2009金融危机分别统计，不要求先收复2000年的旧高。**窗口是本研究的阶段划分，不是唯一自动化牛熊识别规则；排名限于这些明确列出的窗口，不声称穷举所有可能起止区间。
- 阶段上涨：用20%反向变动确认高低点。低点后上涨20%确认转涨，此后更新高点；从高点跌20%确认这一上涨阶段结束。下跌阶段中反弹20%确认下一个低点。按高点/低点−1排名。末尾进行中阶段也纳入，但需注明。边界由事后行情确认，并不是可以买到最低、卖在最高的策略。
- 上涨和回撤采用不同且明确的分段规则，不能将上涨表和回撤表交替拼成同一套牛熊周期。若改用30%回落结束上涨，阶段会合并，前三名会变化；JSON另附30%阈值敏感性结果。

'''
for symbol in ['SOXX','SOX']:
    r=results[symbol]
    report+=f"## {symbol}：{r['first']}—{r['last']}\n\n"
    report+='SOXX实际ETF行情。\n\n' if symbol=='SOXX' else 'SOX半导体行业指数参考，不是成立前的真实SOXX回报；ETF的基准、成分与费用均可能不同。\n\n'
    report+='独立事件窗口最大回撤前三：\n\n| 排名 | 阶段 | 高点日期 | 低点日期 | 跌幅 | 覆盖情况 |\n| --- | --- | --- | --- | ---: | --- |\n'
    for x in r['drawdowns_top3']:report+=f"| {x['rank']} | {x['event']} | {x['peak_date']} | {x['trough_date']} | {x['return_pct']:.2f}% | {x['status']} |\n"
    report+='\n阶段上涨前三（按20%反向变动划分）：\n\n| 排名 | 低点日期 | 高点日期 | 涨幅 | 资产倍数 | 状态 |\n| --- | --- | --- | ---: | ---: | --- |\n'
    for x in r['rallies_top3']:report+=f"| {x['rank']} | {x['trough_date']} | {x['peak_date']} | +{x['return_pct']:.2f}% | {1+x['return_pct']/100:.2f}倍 | {x['status']} |\n"
    report+='\n'
report+='''## 互联网泡沫与金融危机分别统计

SOX在2000-03-10至2002-10-09跌83.94%；全球金融危机窗口内，从2007-07-17至2008-11-20跌68.66%。这是两段独立熊市。2000年高点到2008年低点的87.15%不用于本次独立阶段排名。

SOXX可用交易日线始于2001-07-13，因此互联网泡沫阶段的67.26%只覆盖成立后的部分行情；2007—2008金融危机阶段跌67.01%，二者分别列入排名。上涨仍按20%反向变动划分，与此前结果相同。

## 全部事件窗口

每个可用交易日恰好落入一个窗口，窗口互不重叠。窗口起止限定搜索范围，真正高低点由日线计算，不是窗口首末日收益。

| 阶段 | 窗口开始 | 窗口结束 |
| --- | --- | --- |
'''
for event,start,end in WINDOWS:report+=f'| {event} | {start} | {end} |\n'
report+='''
## 来源与下载

- [SOXX官方成立日期](https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf)。
- [Yahoo SOXX历史行情](https://finance.yahoo.com/quote/SOXX/history/)、[Yahoo SOX历史行情](https://finance.yahoo.com/quote/%5ESOX/history/)。本次使用先前保存原响应的日期及收盘价，提取为可独立复现的CSV，未修改价格数值。
- 输入：[SOXX日线](SOXX_prices.csv)、[SOX日线](SOX_prices.csv)。
- 全部排名：[SOXX回撤](SOXX_drawdowns_ranked.csv)、[SOXX上涨](SOXX_rallies_ranked.csv)、[SOX回撤](SOX_drawdowns_ranked.csv)、[SOX上涨](SOX_rallies_ranked.csv)。
- [事件窗口定义](event_windows.json)、[结果与阈值敏感性](results.json)、[计算脚本](analyze.py)。
'''
(P/'report.md').write_text(report)
name='多周期_1994至2026年_SOXX与SOX_最大回撤和阶段上涨Top3.md'
for filename in [p.name for p in P.iterdir() if p.suffix in {'.csv','.json','.py'}]:report=report.replace(f']({filename})',f'](../{P.name}/{filename})')
(P.parent/'docs'/name).write_text(report)
index=P.parent/'docs/README.md';s=index.read_text().replace('历史高点回撤与20%转折上涨排名','独立事件窗口回撤与20%转折上涨排名');entry=f'| [多周期 1994至2026年 SOXX与SOX 最大回撤和阶段上涨Top3]({name}) | 实际ETF与成立前行业指数分列，独立事件窗口回撤与20%转折上涨排名 | 2026-11-06 |\n\n'
if entry not in s:index.write_text(s.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
else:index.write_text(s)
print(json.dumps(results,ensure_ascii=False,indent=2))

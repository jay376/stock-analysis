"""Chronological major cycles: one trough -> peak -> next trough.
Run: python3 semiconductor_top3_history_20261207/cycles.py
Bottom search windows are explicit research segmentation, not a trading signal.
"""
import csv
import datetime as dt
import json
import math
from pathlib import Path
P=Path(__file__).resolve().parent
WINDOWS=[
    ('1994起点','1994-01-01','1994-12-31'),
    ('1996低点','1996-01-01','1996-12-31'),
    ('1998低点','1998-01-01','1998-12-31'),
    ('互联网泡沫低点','2002-01-01','2002-12-31'),
    ('2004行业调整低点','2004-01-01','2004-12-31'),
    ('2006行业调整低点','2006-01-01','2006-12-31'),
    ('金融危机低点','2008-01-01','2009-12-31'),
    ('2010调整低点','2010-01-01','2010-12-31'),
    ('2011调整低点','2011-01-01','2011-12-31'),
    ('2012调整低点','2012-01-01','2012-12-31'),
    ('2015—2016调整低点','2015-06-01','2016-06-30'),
    ('2018调整低点','2018-01-01','2019-03-31'),
    ('新冠冲击低点','2020-02-01','2020-04-30'),
    ('2022紧缩低点','2022-01-01','2022-12-31'),
    ('2024—2025调整低点','2024-07-01','2025-07-31'),
    ('当前调整暂定低点','2026-06-01','2026-12-31'),
]
assert all(a[2]<b[1] for a,b in zip(WINDOWS,WINDOWS[1:]))

def save(name,rows):
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def cycles(symbol):
    with (P/f'{symbol}_prices.csv').open(encoding='utf-8-sig') as f:
        prices=[(r['date'],float(r['close'])) for r in csv.DictReader(f)]
    dates=[x[0] for x in prices];assert dates==sorted(set(dates))
    lows=[]
    for event,start,end in WINDOWS:
        segment=[z for z in prices if start<=z[0]<=end]
        if not segment:continue
        # An endpoint needs the full beginning of its search window in the series.
        if start<dates[0] and symbol=='SOXX':continue
        lows.append((min(segment,key=lambda z:z[1]),end>dates[-1]))
    out=[]
    for (low,_),(next_low,unfinished) in zip(lows,lows[1:]):
        segment=[z for z in prices if low[0]<=z[0]<=next_low[0]]
        peak=max(segment,key=lambda z:z[1])
        assert low[0]<peak[0]<next_low[0]
        up=peak[1]/low[1]-1;down=next_low[1]/peak[1]-1;net=next_low[1]/low[1]-1
        assert math.isclose((1+up)*(1+down),1+net,rel_tol=1e-12)
        out.append(dict(symbol=symbol,start_low_date=low[0],peak_date=peak[0],end_low_date=next_low[0],
                        start_price=low[1],peak_price=peak[1],end_price=next_low[1],
                        rise_pct=up*100,fall_pct=down*100,cycle_net_pct=net*100,
                        status='进行中：末端仅为截至数据日最低点' if unfinished else '历史阶段',data_cutoff=dates[-1]))
    assert all(a['end_low_date']==b['start_low_date'] for a,b in zip(out,out[1:]))
    save(f'{symbol}_cycles_chronological.csv',out)
    return out

sox=cycles('SOX');soxx=cycles('SOXX')
combined=[dict(x) for x in sox if x['end_low_date']<='2002-10-09']+[dict(x) for x in soxx]
assert all(a['end_low_date']==b['start_low_date'] for a,b in zip(combined,combined[1:]))
for i,row in enumerate(combined,1):row['cycle']=i
save('combined_cycles_chronological.csv',combined)
(P/'cycle_bottom_windows.json').write_text(json.dumps([dict(label=n,start=s,end=e) for n,s,e in WINDOWS],ensure_ascii=False,indent=2)+'\n')
(P/'cycles_results.json').write_text(json.dumps(dict(combined=combined,SOX=sox,SOXX=soxx),ensure_ascii=False,indent=2)+'\n')
report='''# 多周期 1994至2026年 SOXX与SOX 涨跌周期时间表

研究日期2026-12-08；行情沿用此前已核验日线，截至**2026-11-06**，不含之后行情。可信SOX日线始于1994年；SOXX成立于2001年，无法提供完整40年实际ETF周期。

## 统一的周期口径

**每一行是一轮“低点→高点→下一低点”，下一行从上一行的结束低点继续。**主要低点的搜索窗口明确列在JSON中，在每个窗口取最低收盘价，再在相邻低点之间取最高收盘价。主要阶段由研究窗口划分，不采用20%反弹即拆出新周期的规则；同一轮熊市中途反弹可留在同一周期，因此2000—2002年互联网泡沫保持完整，2007—2008年金融危机另成一轮。这是主要行情阶段的事后展示，不是唯一的自动化牛熊划分，也不是能提前识别低点的交易方法。

1994—2002年的三轮用SOX价格指数作行业参考；从2002年低点开始使用SOXX实际ETF价格。**每一行从头到尾只用同一个标的**，没有在一行中把指数价格与ETF价格相除；两种标的不表示相同的基准或投资组合。另提供SOX全程表和SOXX全程表下载。

使用拆股调整后的每日收盘价，不含现金分红。SOX数值单位为指数点，保留两位小数；SOXX数值单位为美元/份，保留四位小数。SOXX历史价格已按后续拆股调整，与当年屏幕显示的未调整报价可能不同。涨跌幅以未四舍五入数据计算。

先涨=高点/起始低点−1；后跌=结束低点/高点−1；整轮净变化=结束低点/起始低点−1。先涨和后跌不能直接相加。

## 按时间依次列出的主要涨跌周期

| 周期 | 标的 | 起始低点：日期（数值） | 上涨顶部：日期（数值） | 下一低点：日期（数值） | 先涨 | 随后从顶部跌 | 整轮净变化 |
| --- | --- | --- | --- | --- | ---: | ---: | ---: |
'''
for r in combined:
    marker='*' if r['status'].startswith('进行中') else ''
    precision=2 if r['symbol']=='SOX' else 4
    report+=f"| {r['cycle']} | {r['symbol']} | {r['start_low_date']}（{r['start_price']:,.{precision}f}） | {r['peak_date']}（{r['peak_price']:,.{precision}f}） | {r['end_low_date']}{marker}（{r['end_price']:,.{precision}f}） | +{r['rise_pct']:.2f}% | {r['fall_pct']:.2f}% | {r['cycle_net_pct']:+.2f}% |\n"
report+='''
**最后一轮尚未结束。**星号日期是截至2026-11-06已观察到的最低收盘日，不代表最终底部；之后可能创新低，也可能发生新的阶段上涨。本表没有将未来行情补入。

SOXX上市时已经处于互联网泡沫下跌阶段，缺少成立前真实ETF上涨行情，因此不单独把2001年上市起点当作完整牛熊周期起点；其2001-08-02至2002-10-09实际跌幅67.26%仍可参考，但无法和2000年以前的ETF上涨配成完整周期。

例如SOX从1998低点到2000顶部上涨601.81%，再跌83.94%，从起始低点到2002低点实际仍上涨约12.72%。这是因为先涨后跌的分母不同。

与之前排名表不同，当前表的上涨和下跌使用同一组主要周期边界，始末相接；不再将按20%反向变动拆出的上涨段与按事件窗口统计的回撤段混合展示。

## 下载与复现

- [统一时间表CSV](combined_cycles_chronological.csv)、[所有周期结果](cycles_results.json)。
- 同一标的全程：[SOX周期](SOX_cycles_chronological.csv)、[SOXX周期](SOXX_cycles_chronological.csv)。
- [主要低点搜索窗口](cycle_bottom_windows.json)、[复现脚本](cycles.py)。
- 原始收盘日线：[SOX](SOX_prices.csv)、[SOXX](SOXX_prices.csv)，从此前保存的Yahoo原始响应提取，未更改价格数值。
- [Yahoo SOX历史行情](https://finance.yahoo.com/quote/%5ESOX/history/)、[SOXX历史行情](https://finance.yahoo.com/quote/SOXX/history/)；[iShares SOXX成立资料](https://www.ishares.com/us/products/239705/ishares-phlx-semiconductor-etf)。
'''
(P/'cycles_report.md').write_text(report)
for file in ['combined_cycles_chronological.csv','cycles_results.json','SOX_cycles_chronological.csv','SOXX_cycles_chronological.csv','cycle_bottom_windows.json','cycles.py','SOX_prices.csv','SOXX_prices.csv']:
    report=report.replace(f']({file})',f'](../{P.name}/{file})')
name='多周期_1994至2026年_SOXX与SOX_涨跌周期时间表.md'
(P.parent/'docs'/name).write_text(report)
index=P.parent/'docs/README.md';s=index.read_text()
entry=f'| [多周期 1994至2026年 SOXX与SOX 涨跌周期时间表]({name}) | 按低点→高点→下一低点衔接主要周期，列出先涨后跌及整轮净变化 | 2026-11-06 |\n\n'
if entry not in s:index.write_text(s.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
for r in combined:print(r['cycle'],r['symbol'],r['start_low_date'],r['peak_date'],r['end_low_date'],f"{r['rise_pct']:.2f}%",f"{r['fall_pct']:.2f}%",r['status'])

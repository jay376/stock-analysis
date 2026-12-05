"""Reproduce ETF total-return and risk comparisons from the saved snapshots."""
import csv
import datetime as dt
import html
import json
from pathlib import Path
import re
import numpy as np

P=Path(__file__).resolve().parent
def clean(s):
    return html.unescape(re.sub(r'\s+',' ',re.sub('<[^>]+>',' ',s))).strip()
def day(ms):
    return dt.datetime.fromtimestamp(ms/1000,dt.timezone(dt.timedelta(hours=8))).date().isoformat()
def csvsave(name, rows):
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
series={};metadata={};allrows=[];events=[];audit=[]
for f in sorted(P.glob('*_nav.js')):
    code=f.name.split('_')[0];s=f.read_text(encoding='utf-8-sig')
    nav=json.loads(re.search(r'var Data_netWorthTrend\s*=\s*(.*?);',s)[1])
    profile=clean(re.sub(r'<(script|style)\b.*?</\1>','',(P/f'{code}_profile.html').read_text(encoding='utf-8-sig'),flags=re.S))
    name=json.loads(re.search(r'var fS_name\s*=\s*(.*?);',s)[1])
    index=re.search(r'跟踪标的 (.*?) ◆',profile)[1]
    size=float(re.search(r'净资产规模[： ]+([\d.]+)亿元',profile)[1])
    mf=float(re.search(r'管理费率 ([\d.]+)%',profile)[1]);tf=float(re.search(r'托管费率 ([\d.]+)%',profile)[1])
    metadata[code]=dict(code=code,name=name,index=index,currency='CNY',basis='NAV',size_cny_100m=size,annual_fee_pct=mf+tf,inception=day(nav[0]['x']))
    div={};split={}
    ds=(P/f'{code}_dividends.html').read_text(encoding='utf-8-sig')
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',ds,re.S):
        cells=[clean(c) for c in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)]
        if len(cells)==5 and re.fullmatch(r'\d{4}年',cells[0]) and '现金' in cells[3]:
            d=float(re.search(r'现金([\d.]+)元',cells[3])[1])/10;div[cells[2]]=d
            events.append(dict(code=code,date=cells[2],type='dividend',value=d))
        if len(cells)==4 and re.fullmatch(r'\d{4}年',cells[0]) and ':' in cells[3]:
            v=cells[3].split(':');split[cells[1]]=float(v[1])/float(v[0]);events.append(dict(code=code,date=cells[1],type='split',value=split[cells[1]]))
    previous=None;wealth=1.;out={};bad=[]
    for n in nav:
        date=day(n['x']);value=n['y']
        if previous is not None:
            factor=(value+div.get(date,0))*split.get(date,1)/previous
            wealth*=factor
            if date>='2020-01-01' and abs((factor-1)*100-n['equityReturn'])>.08:
                bad.append(dict(date=date,computed_pct=(factor-1)*100,published_pct=n['equityReturn']))
        out[date]=wealth;previous=value
        allrows.append(dict(code=code,date=date,raw_nav=value,total_wealth=wealth))
    series[code]=out
    audit.append(dict(code=code,observations=len(nav),last_date=max(out),daily_return_discrepancies_over_008pp=bad))

def yahoo(symbol):
    return json.loads((P/f'{symbol}_yahoo.json').read_text())['chart']['result'][0]
fx=yahoo('HKDCNY=X');fxmap={day(t*1000):v for t,v in zip(fx['timestamp'],fx['indicators']['quote'][0]['close']) if v is not None}
for code in ['3110.HK','3070.HK','3466.HK']:
    r=yahoo(code);d={day(t*1000):v for t,v in zip(r['timestamp'],r['indicators']['adjclose'][0]['adjclose']) if v is not None}
    series[code+'-HKD']=d
    metadata[code+'-HKD']=dict(code=code,name=r['meta']['longName'],index='',currency='HKD',basis='adjusted close',size_cny_100m=None,annual_fee_pct=None,inception=min(d))
    converted={date:d[max(k for k in d if k<=date)]*fxmap[date]
               for date in fxmap if min(d)<=date<=max(d)}
    series[code]=converted
    metadata[code]=dict(code=code,name=r['meta']['longName'],index='',currency='CNY',basis='adjusted close + FX',size_cny_100m=None,annual_fee_pct=None,inception=min(d))

calendar=sorted({d for ss in series.values() for d in ss
                 if '2019-12-31'<=d<='2026-12-04' and dt.date.fromisoformat(d).weekday()<5})
def align(s,dates):
    keys=sorted(s);return np.array([s[max(k for k in keys if k<=d)] for d in dates])
def metric(code,start,end='2026-12-04'):
    s=series[code]
    if min(s)>start or max(s)<end:return None
    dates=[d for d in calendar if start<=d<=end]
    v=align(s,dates);v=v/v[0];ret=v[1:]/v[:-1]-1
    dd=v/np.maximum.accumulate(v)-1;bottom=int(np.argmin(dd));top=int(np.argmax(v[:bottom+1]));recovery=next((dates[i] for i in range(bottom+1,len(v)) if v[i]>=v[top]),None)
    # Union weekday calendar, carrying the last quote across market holidays.
    years=(dt.date.fromisoformat(dates[-1])-dt.date.fromisoformat(dates[0])).days/365
    underwater=0;longest=0
    for d in dd:
        underwater=underwater+1 if d< -1e-10 else 0;longest=max(longest,underwater)
    return dict(code=code,start=dates[0],end=dates[-1],observations=len(v),total_return=float(v[-1]-1),
                cagr=float(v[-1]**(1/years)-1),volatility=float(np.std(ret,ddof=1)*np.sqrt(252)),
                max_drawdown=float(dd.min()),ulcer_index=float(np.sqrt(np.mean(dd**2))),
                worst_day=float(ret.min()),peak_date=dates[top],trough_date=dates[bottom],recovery_date=recovery,
                longest_underwater_observations=longest,current_drawdown=float(dd[-1]))
results=[]
for label,start in [('2y','2024-12-04'),('5y','2021-12-03'),('2020_crisis','2019-12-31')]:
    for code in series:
        m=metric(code,start,'2020-12-31' if label=='2020_crisis' else '2026-12-04')
        if m:results.append(dict(window=label,**m))
csvsave('metrics.csv',results);csvsave('nav_total_return.csv',allrows);csvsave('fund_events.csv',events)
(P/'metadata.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')
(P/'return_audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n')
for window in ['2y','5y','2020_crisis']:
    print('\n',window)
    for x in sorted([x for x in results if x['window']==window and '-HKD' not in x['code']],key=lambda x:abs(x['max_drawdown'])):
        print(x['code'],metadata[x['code']]['name'],'MDD',round(x['max_drawdown']*100,2),'VOL',round(x['volatility']*100,2),'RET',round(x['total_return']*100,2),'ulcer',round(x['ulcer_index']*100,2))
print('audit disagreements',[(a['code'],len(a['daily_return_discrepancies_over_008pp'])) for a in audit])

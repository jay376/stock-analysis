"""TQQQ initial $100,000 buy-and-hold and SMA200 versus $5,000 annual DCA, rolling twenty-calendar-year windows.
Run: PYTHONPATH=/work/analysis/.deps python3 study.py
All execution is at the NEXT session's close; cash earns zero interest.
"""
from pathlib import Path
import csv, json, math, statistics as st, datetime as dt, hashlib
ROOT=Path(__file__).resolve().parent
WORK=ROOT.parent

def csvread(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(name, rows):
 with (ROOT/name).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
def raw(path):
 r=json.loads(path.read_text())['chart']['result'][0]
 c=r['indicators']['quote'][0]['close'];a=r['indicators'].get('adjclose',[{}])[0].get('adjclose',c)
 return {dt.datetime.fromtimestamp(t,dt.timezone.utc).date().isoformat():{'close':v,'adj':adj or v} for t,v,adj in zip(r['timestamp'],c,a) if v and v>0}

sources=[WORK/'qld_20year_1985/NDX_official_history_data.json',WORK/'qld_20year_1985/NDX_early_raw.json',WORK/'qld_20year_1985/NDX_later_raw.json',WORK/'ndx_drawdown40_20261130/raw.json',ROOT/'NDX_recent_raw.json',WORK/'tqqq_20year_1985/hybrid_3x_daily.csv',WORK/'tqqq_30_45_strategy_20261130/TQQQ_raw.json',ROOT/'TQQQ_recent_raw.json']
ndx={r['TradeDate'][:10]:float(r['Value']) for r in json.loads(sources[0].read_text())['aaData'] if r['Value']}
for p in sources[1:5]:ndx.update({d:r['close'] for d,r in raw(p).items()})
fund={r['date']:{'price':float(r['fund_close']),'source':r['source']} for r in csvread(sources[5])}
actual=raw(sources[6]);actual.update(raw(sources[7]))
anchor=max(fund);scale=fund[anchor]['price']/actual[anchor]['adj']
for day,r in actual.items():
 if day>anchor:fund[day]={'price':r['adj']*scale,'source':'TQQQ实盘'}
END=min(max(fund),max(ndx));assert END=='2026-11-30'
all_dates=sorted(d for d in ndx if d<=END)
assert all(d in ndx for d in fund if '1990-01-01'<=d<=END)
assert all(d in fund for d in all_dates if d>='1990-01-01')
rows=[];state=0;prior_signal=None
for i,day in enumerate(all_dates):
 ma=sum(ndx[d] for d in all_dates[i-199:i+1])/200 if i>=199 else None
 previous=state
 if ma is not None:
  if ndx[day]>ma:state=1
  elif ndx[day]<ma:state=0
 if day in fund:
  rows.append(dict(date=day,ndx_close=ndx[day],sma200=ma or '',signal_at_close=state,target_at_close=previous,signal_date=prior_signal or '',fund_close=fund[day]['price'],fund_source=fund[day]['source']))
 prior_signal=day
save('daily_inputs.csv',rows)

def xirr(flows,end,value):
 terminal=dt.date.fromisoformat(end)
 terms=[(v,(terminal-dt.date.fromisoformat(d)).days/365) for d,v in flows]
 if not any(t for v,t in terms):return None
 lo,hi=-40.,10.
 for _ in range(160):
  mid=(lo+hi)/2
  if sum(v*math.exp(mid*t) for v,t in terms)>value:hi=mid
  else:lo=mid
 rate=math.expm1((lo+hi)/2)
 assert abs(sum(v*(1+rate)**t for v,t in terms)-value)<max(1e-5,value*1e-10)
 return rate

def annualize_total(value,principal,start,end):
 years=(dt.date.fromisoformat(end)-dt.date.fromisoformat(start)).days/365
 rate=math.expm1(math.log(value/principal)/years) if years>0 else None
 if rate is not None:assert math.isclose(principal*(1+rate)**years,value,rel_tol=1e-10)
 return rate

def simulate(year,key,fee=0.):
 subset=[r for r in rows if f'{year}-01-01'<=r['date']<f'{year+20}-01-01']
 shares=cash=invested=costs=0.;last_year=None;prev_value=None;nav=1.;nav_peak=1.;asset_peak=0.;mdd=account_mdd=0.;nav_peak_date=subset[0]['date'];dd_peak=dd_trough=None;trades=0;funding=[];daily=[];exposure_days=0;total_peak=100000.;total_mdd=0.
 for r in subset:
  day=r['date'];p=r['fund_close'];value_before=shares*p+cash
  growth=value_before/prev_value if prev_value is not None else 1.
  contribution=(5000. if day[:4]!=last_year else 0.) if key=='baseline' else (100000. if not funding else 0.)
  if contribution:
   last_year=day[:4];cash+=contribution;invested+=contribution;funding.append((day,contribution))
  target=1 if key in ('baseline','buy_hold') else r['target_at_close']
  action='';fee_today=0.;qty=0.
  if target==0 and shares>0:
   qty=-shares;gross=shares*p;fee_today=gross*fee;cash+=gross-fee_today;shares=0.;action='SELL';trades+=1
  elif target==1 and cash>1e-7:
   gross=cash/(1+fee);fee_today=gross*fee;qty=gross/p;shares+=qty;cash=0.;action='BUY';trades+=1
  costs+=fee_today;value=shares*p+cash
  # Close-to-close pre-contribution return, then execution cost as a unit-NAV reduction.
  nav*=growth*(value/(value_before+contribution))
  if nav>nav_peak:nav_peak=nav;nav_peak_date=day
  dd=nav/nav_peak-1
  if dd<mdd:mdd=dd;dd_peak=nav_peak_date;dd_trough=day
  asset_peak=max(asset_peak,value);account_mdd=min(account_mdd,value/asset_peak-1)
  reserve=100000.-invested
  total_value=value+reserve;total_peak=max(total_peak,total_value);total_mdd=min(total_mdd,total_value/total_peak-1)
  daily.append(dict(date=day,contribution=contribution,invested=invested,target=target,signal_date=r['signal_date'] if key=='sma200' else '',price=p,shares=shares,cash=cash,value=value,nav=nav,nav_drawdown=dd,action=action,quantity=qty,cost=fee_today,reserve=reserve,total_value=total_value,total_drawdown=total_value/total_peak-1))
  exposure_days+=target;prev_value=value
 # Independent cash/share ledger replays actual orders at stored execution prices.
 audit_shares=audit_cash=0.
 for r in daily:
  audit_cash+=r['contribution']-r['quantity']*r['price']-r['cost'];audit_shares+=r['quantity']
  assert math.isclose(audit_shares,r['shares'],abs_tol=1e-5,rel_tol=1e-10)
  assert abs(audit_cash-r['cash'])<max(1e-5,r['value']*1e-10)
  assert math.isclose(audit_cash+audit_shares*r['price'],r['value'],abs_tol=1e-5,rel_tol=1e-10)
  if key=='sma200':assert r['signal_date']<r['date']
 complete=f'{year+20}-01-01'<=END
 assert len(funding)==((20 if complete else int(END[:4])-year+1) if key=='baseline' else 1)
 if key!='baseline':
  assert funding==[(subset[0]['date'],100000.)]
  assert all((r['shares']==0. if r['target']==0 else r['cash']==0.) for r in daily)
  if fee==0:
   independent_value=100000.
   for prior,current in zip(subset,subset[1:]):
    if key=='buy_hold' or prior['target_at_close']:independent_value*=current['fund_close']/prior['fund_close']
   assert math.isclose(value,independent_value,rel_tol=1e-10)
   assert math.isclose(account_mdd,mdd,abs_tol=1e-10)
 if key=='buy_hold':
  assert trades==1 and daily[0]['action']=='BUY'
  assert all(r['action']=='' for r in daily[1:])
  assert math.isclose(value,100000.*subset[-1]['fund_close']/subset[0]['fund_close'],rel_tol=1e-10)
 if key=='baseline':
  independent=sum(v*subset[-1]['fund_close']/next(r['fund_close'] for r in subset if r['date']==d) for d,v in funding)
  assert math.isclose(value,independent,rel_tol=1e-10)
  independent_peak=0.;independent_dd=0.
  for r in subset:
   independent_peak=max(independent_peak,r['fund_close']);independent_dd=min(independent_dd,r['fund_close']/independent_peak-1)
  assert math.isclose(mdd,independent_dd,abs_tol=1e-10)
 return dict(start_year=year,planned_end_year=year+19,end=subset[-1]['date'],complete=complete,strategy=key,fee_rate=fee,invested=invested,final_value=value,profit=value-invested,start=subset[0]['date'],elapsed_years=(dt.date.fromisoformat(subset[-1]['date'])-dt.date.fromisoformat(subset[0]['date'])).days/365,annualized_on_total_invested=annualize_total(value,invested,subset[0]['date'],subset[-1]['date']),annualized_on_total_budget=annualize_total(total_value,100000.,subset[0]['date'],subset[-1]['date']),xirr=xirr(funding,subset[-1]['date'],value),max_nav_drawdown=mdd,dd_peak=dd_peak,dd_trough=dd_trough,max_account_drawdown=account_mdd,max_total_capital_drawdown=total_mdd,ending_with_reserve=total_value,funding_method='annual_5000' if key=='baseline' else 'initial_100000',trade_count=trades,total_cost=costs,exposure_fraction=exposure_days/len(subset),actual_only=subset[0]['date']>='2010-02-11'),daily

results=[];sensitive=[]
for year in range(1990,2027):
 for key in ['baseline','buy_hold','sma200']:
  r,daily=simulate(year,key);results.append(r);save(f'{year}_{key}_daily.csv',daily)
 r,_=simulate(year,'sma200',.001);sensitive.append(r)
save('window_results.csv',results);save('sensitivity_10bp.csv',sensitive)
full=[r for r in results if r['complete']]
assert len(full)==51
summary={}
for key in ['baseline','buy_hold','sma200']:
 a=[r for r in full if r['strategy']==key]
 summary[key]=dict(windows=len(a),median_final=st.median(r['final_value'] for r in a),worst_final=min(r['final_value'] for r in a),best_final=max(r['final_value'] for r in a),median_total_cagr=st.median(r['annualized_on_total_invested'] for r in a),worst_total_cagr=min(r['annualized_on_total_invested'] for r in a),median_xirr=st.median(r['xirr'] for r in a),worst_xirr=min(r['xirr'] for r in a),median_mdd=st.median(r['max_nav_drawdown'] for r in a),worst_mdd=min(r['max_nav_drawdown'] for r in a),median_account_mdd=st.median(r['max_account_drawdown'] for r in a),median_total_capital_mdd=st.median(r['max_total_capital_drawdown'] for r in a),worst_total_capital_mdd=min(r['max_total_capital_drawdown'] for r in a),loss_windows=sum(r['profit']<0 for r in a))
base={r['start_year']:r for r in results if r['strategy']=='baseline'}
held={r['start_year']:r for r in results if r['strategy']=='buy_hold'}
timed={r['start_year']:r for r in results if r['strategy']=='sma200'}
comparison=dict(higher_final=sum(timed[y]['final_value']>base[y]['final_value'] for y in range(1990,2007)),smaller_drawdown=sum(timed[y]['max_nav_drawdown']>base[y]['max_nav_drawdown'] for y in range(1990,2007)))
comparison.update(sma200_higher_final_vs_buy_hold=sum(timed[y]['final_value']>held[y]['final_value'] for y in range(1990,2007)),sma200_smaller_drawdown_vs_buy_hold=sum(timed[y]['max_nav_drawdown']>held[y]['max_nav_drawdown'] for y in range(1990,2007)))
for y in range(1990,2027):
 assert math.isclose(held[y]['max_nav_drawdown'],base[y]['max_nav_drawdown'],abs_tol=1e-10)
# Complete-window annual funding is half the existing audited $10,000/year model.
reference=json.loads((WORK/'tqqq_20year_1985/results.json').read_text())['results']
checks=0
for r in reference:
 if 1990<=r['start_year']<=2006:
  assert math.isclose(base[r['start_year']]['final_value'],r['final_value']/2,rel_tol=1e-10)
  assert math.isclose(base[r['start_year']]['xirr'],r['xirr'],abs_tol=1e-10)
  checks+=1
assert checks==17
verification=dict(daily_ledger='All 148 runs independently replayed using cash and executed share quantities',signal='All SMA200 executions strictly follow the prior available NDX close; 200 sessions include signal day',baseline='Every baseline terminal value independently valued by contribution lots; NAV drawdown independently checked against price drawdown',lump_sum='All 74 SMA200 runs have one initial USD 100,000 deposit, no subsequent flows and binary all-in / all-cash holdings; zero-cost terminal values independently compounded from lagged holdings',buy_hold='37 windows: one initial USD 100,000 buy, no subsequent trades; final values match ending/start adjusted NAV ratio and NAV drawdowns match underlying prices',total_capital_annualization='All 148 run terminal values reconstructed from contributed principal and new annualized return; elapsed years use actual days / 365',reference_completed_windows_matched=checks,xirr='Terminal compounded-contribution equation residual checked for every run',completed_windows=17,incomplete_windows=20)
sens=[r for r in sensitive if r['complete']]
out=dict(as_of=END,primary_annualization='(final_value / cumulative_contributions) ** (365 / elapsed_calendar_days) - 1; complete windows all USD 100,000; XIRR retained separately',baseline_annual_contribution=5000,sma200_initial_contribution=100000,buy_hold_initial_contribution=100000,window_years=20,summary=summary,comparison=comparison,sensitivity=dict(median_final=st.median(r['final_value'] for r in sens),median_total_cagr=st.median(r['annualized_on_total_invested'] for r in sens),median_xirr=st.median(r['xirr'] for r in sens),worst_mdd=min(r['max_nav_drawdown'] for r in sens)),results=results,verification=verification)
(ROOT/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
(ROOT/'verification.json').write_text(json.dumps(verification,ensure_ascii=False,indent=2))
(ROOT/'sources.json').write_text(json.dumps([dict(path=str(p.relative_to(WORK)),sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sources],ensure_ascii=False,indent=2))
print(json.dumps({k:v for k,v in out.items() if k!='results'},ensure_ascii=False,indent=2))

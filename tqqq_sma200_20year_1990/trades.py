"""Export main (zero-cost) lump-sum SMA200 execution records and paired trades."""
from pathlib import Path
import csv,json,datetime as dt,math
ROOT=Path(__file__).resolve().parent

def read(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(p,rows):
 with p.open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
inputs={r['date']:r for r in read(ROOT/'daily_inputs.csv')}
quotes={}
for p in [ROOT.parent/'tqqq_30_45_strategy_20261130/TQQQ_raw.json',ROOT/'TQQQ_recent_raw.json']:
 a=json.loads(p.read_text())['chart']['result'][0]
 for t,c in zip(a['timestamp'],a['indicators']['quote'][0]['close']):
  if c:quotes[dt.datetime.fromtimestamp(t,dt.timezone.utc).date().isoformat()]=c
results=json.loads((ROOT/'results.json').read_text())['results']
logs=ROOT/'trade_logs';logs.mkdir(exist_ok=True)
all_trades=[];all_pairs=[];index=[]
for result in [r for r in results if r['strategy']=='sma200']:
 y=result['start_year'];daily=read(ROOT/f'{y}_sma200_daily.csv');trades=[];pairs=[];entry=None
 for i,r in enumerate(daily):
  if not r['action']:continue
  source=inputs[r['date']];signal=inputs[r['signal_date']]
  quantity=float(r['quantity']);price=float(r['price']);amount=abs(quantity)*price
  quote=quotes.get(r['date']) if source['fund_source']=='TQQQ实盘' else None
  row={'窗口起始年':y,'计划结束年':y+19,'序号':len(trades)+1,'操作':'买入' if r['action']=='BUY' else '卖出','信号日':r['signal_date'],'成交日':r['date'],'信号日纳指100收盘':float(signal['ndx_close']),'信号日SMA200':float(signal['sma200']),'信号偏离均线百分比':(float(signal['ndx_close'])/float(signal['sma200'])-1)*100,'成交日纳指100收盘':float(source['ndx_close']),'TQQQ拆股调整收盘价':quote if quote is not None else '', 'TQQQ按该价格等值成交股数':amount/quote if quote else '', '模拟拼接净值':price,'净值单位成交份额':abs(quantity),'成交金额美元':amount,'交易费用美元':float(r['cost']),'交易后持有净值份额':float(r['shares']),'交易后现金美元':float(r['cash']),'交易后总资产美元':float(r['value']),'数据类型':source['fund_source'],'触发原因':'窗口首日按前日信号建仓' if i==0 else '均线信号转多全仓买入' if r['action']=='BUY' else '均线信号转空全仓卖出'}
  assert (row['信号日纳指100收盘']>row['信号日SMA200'])==(r['action']=='BUY')
  if r['action']=='BUY':
   assert entry is None and float(r['cash'])==0.;entry=row
  else:
   assert entry and float(r['shares'])==0.
   pnl=amount-entry['成交金额美元']
   pairs.append({'窗口起始年':y,'笔次':len(pairs)+1,'买入信号日':entry['信号日'],'买入日':entry['成交日'],'卖出信号日':r['signal_date'],'卖出日':r['date'],'估值截止日':r['date'],'状态':'已卖出','买入金额美元':entry['成交金额美元'],'卖出金额或期末市值美元':amount,'盈亏美元':pnl,'收益率百分比':pnl/entry['成交金额美元']*100,'持有自然天':(dt.date.fromisoformat(r['date'])-dt.date.fromisoformat(entry['成交日'])).days})
   entry=None
  trades.append(row)
 if entry:
  value=float(daily[-1]['value']);pnl=value-entry['成交金额美元']
  pairs.append({'窗口起始年':y,'笔次':len(pairs)+1,'买入信号日':entry['信号日'],'买入日':entry['成交日'],'卖出信号日':'','卖出日':'','估值截止日':daily[-1]['date'],'状态':'期末仍持有，未卖出','买入金额美元':entry['成交金额美元'],'卖出金额或期末市值美元':value,'盈亏美元':pnl,'收益率百分比':pnl/entry['成交金额美元']*100,'持有自然天':(dt.date.fromisoformat(daily[-1]['date'])-dt.date.fromisoformat(entry['成交日'])).days})
 assert len(trades)==result['trade_count']
 assert math.isclose(100000.+sum(r['盈亏美元'] for r in pairs),result['final_value'],abs_tol=1e-5,rel_tol=1e-10)
 save(logs/f'{y}_买卖点.csv',trades);save(logs/f'{y}_逐笔盈亏.csv',pairs)
 all_trades.extend(trades);all_pairs.extend(pairs)
 index.append(f"| {y}—{y+19} | {'完整20年' if result['complete'] else '未满20年'} | {len(trades)} | [买卖点](trade_logs/{y}_买卖点.csv) | [逐笔盈亏](trade_logs/{y}_逐笔盈亏.csv) |")
save(ROOT/'择时全部买卖点.csv',all_trades);save(ROOT/'择时全部逐笔盈亏.csv',all_pairs)
(ROOT/'买卖点说明.md').write_text('\n'.join(['# TQQQ一次投入10万美元：均线择时买卖点','',f'共37个滚动窗口，{len(all_trades)}条成交记录、{len(all_pairs)}条持仓记录。窗口之间重叠，不能将不同窗口交易相加当作一个账户的交易。','',
'每个窗口首日只入金100,000美元，之后不再追加；每次买入使用全部现金，每次卖出卖出全部持仓。收盘信号于下一交易日收盘执行。以下为主回测零交易成本记录。','',
'“TQQQ拆股调整收盘价”来自Yahoo历史Close，按拆股调整，便于比较，可能不同于当年未经拆股调整的屏幕报价；“等值成交股数”为成交金额除以该价格。资产账本使用计入分配的拼接净值及其份额；该净值绝对数是模型归一化单位，不是TQQQ市场价格。2010-02-11前无真实TQQQ报价，对应价格和等值股数字段留空，保留模拟净值及成交金额。','',
'“逐笔盈亏”把买入与之后的卖出配对，期末未卖出的只记录期末市值，不虚构卖出点。各窗口100,000美元加全部已实现与未实现盈亏，均核对到期末资产。均线相等时保持仓位。窗口首日可能依据前日已有多头信号建仓，不要求该日刚好发生金叉。','',
'[全部买卖点CSV](择时全部买卖点.csv) · [全部逐笔盈亏CSV](择时全部逐笔盈亏.csv)','',
'| 窗口 | 状态 | 买卖次数 | 成交记录 | 持仓盈亏 |','| --- | --- | --- | --- | --- |',*index,'']))
(ROOT/'trade_verification.json').write_text(json.dumps(dict(windows=37,executions=len(all_trades),positions=len(all_pairs),all_accounts_reconciled=True,initial_capital=100000,additional_contributions=0,execution='Next-session close; full cash or full TQQQ; no terminal forced sale',price_definition='Yahoo split-adjusted Close for actual history; modeled NAV only before inception'),ensure_ascii=False,indent=2))
print(f'Exported {len(all_trades)} executions and {len(all_pairs)} paired/open positions; all 37 accounts reconcile.')

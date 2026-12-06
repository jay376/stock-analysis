"""Screen paid cash dividends against dated A-share quotes and Q3 earnings.
Run with PYTHONPATH=/work/analysis/.deps python3 a_share_dividend_top10_20261206/analyze.py
"""
import collections
import csv
import datetime as dt
import html
import json
from pathlib import Path
import re
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

P=Path(__file__).resolve().parent
START='2025-12-04';END='2026-12-04'
def save_csv(name,rows):
    with (P/name).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
events=[]
for f in sorted(P.glob('ttm_dividends_p*.raw')):
    j=json.loads(f.read_text());assert j['success'];events+=j['result']['data']
assert len(events)==4909
assert len({(r['SECURITY_CODE'],r['EX_DIVIDEND_DATE'],r['REPORT_DATE']) for r in events})==4909
cash=collections.defaultdict(float)
for r in events:
    assert START<r['EX_DIVIDEND_DATE'][:10]<=END
    cash[r['SECURITY_CODE']]+=r['PRETAX_BONUS_RMB']/10
history=json.loads((P/'candidate_dividend_history.json').read_text())['result']['data']
income={r['SECURITY_CODE']:r for r in json.loads((P/'candidate_income_q3.json').read_text())['result']['data']}
quotes={}
for f in sorted(P.glob('quotes_*.raw')):
    for symbol,body in re.findall(r'v_(\w+)="(.*?)"',f.read_bytes().decode('gb18030')):
        x=body.split('~')
        if len(x)<54:continue
        c=x[2];price=float(x[3]);pe=float(x[39]) if x[39] else None;pb=float(x[46]) if x[46] else None
        assert x[30].startswith('20261204'),(c,x[30])
        quotes[c]=dict(code=c,name=x[1],price=price,quote_time=x[30],pe_ttm=pe,pb=pb,
                       market_cap_100m=float(x[45]),cash_ttm=cash[c],yield_ttm=cash[c]/price,
                       payout_proxy=cash[c]/price*pe if pe and pe>0 else None)
assert len(quotes)==174
review=[];selected=[]
for c,q in quotes.items():
    if not (re.fullmatch(r'(60|68|00|30)\d{4}',c) and 'ST' not in q['name']):continue
    if not (q['yield_ttm']>=.06 and q['market_cap_100m']>=100 and q['pe_ttm'] and 0<q['pe_ttm']<=15
            and q['pb'] and 0<q['pb']<=2 and q['payout_proxy'] and q['payout_proxy']<=1):continue
    assert c in income,(c,'missing income review')
    yearly=collections.defaultdict(float);fiscal=collections.defaultdict(float)
    for r in history:
        if r['SECURITY_CODE']==c:
            yearly[r['EX_DIVIDEND_DATE'][:4]]+=r['PRETAX_BONUS_RMB']/10
            fiscal[r['REPORT_DATE'][:4]]+=r['PRETAX_BONUS_RMB']/10
    fiscal_changes={y:fiscal[y]/fiscal[str(int(y)-1)]-1 if fiscal[str(int(y)-1)]>0 else None for y in ['2024','2025']}
    i=income[c];profit=float(i['PARENT_NETPROFIT_RATIO']);deduct=float(i['DPN_RATIO'])
    jump=yearly['2026']/yearly['2025'] if yearly['2025'] else float('inf')
    reasons=[]
    if profit< -30:reasons.append('2026年前三季归母净利润同比下降超过30%')
    if deduct< -30:reasons.append('2026年前三季扣非净利润同比下降超过30%')
    if not all(yearly[y]>0 for y in ['2024','2025','2026']):reasons.append('不足三个观察年度的现金分红')
    if jump>3:reasons.append('2026已支付现金分红超过2025全年三倍')
    if not all(fiscal[y]>0 for y in ['2023','2024','2025']):reasons.append('2023至2025财务年度未连续现金分红')
    if any(v is not None and v < -.2-1e-8 for v in fiscal_changes.values()):reasons.append('财务年度每股现金分红同比降幅超过20%')
    row=dict(**q,profit_q3_yoy=profit,deduct_profit_q3_yoy=deduct,
             cash_2023=yearly['2023'],cash_2024=yearly['2024'],cash_2025=yearly['2025'],cash_2026_to_date=yearly['2026'],
             fiscal_cash_2023=fiscal['2023'],fiscal_cash_2024=fiscal['2024'],fiscal_cash_2025=fiscal['2025'],
             fiscal_yoy_2024=fiscal_changes['2024'],fiscal_yoy_2025=fiscal_changes['2025'],
             cash_jump_2026_vs_2025=jump,excluded_reason='；'.join(reasons))
    review.append(row)
    if not reasons:selected.append(row.copy())
selected.sort(key=lambda r:r['yield_ttm'],reverse=True)
assert [r['code'] for r in selected]==['002532','000651','002091','600741','601838','601229','002736','600015','601083','601339']
for rank,r in enumerate(selected,1):
    c=r['code'];j=json.loads((P/(c+'_yahoo.json')).read_text())['chart']['result'][0]
    assert abs(j['meta']['regularMarketPrice']-r['price'])<.005
    assert dt.datetime.fromtimestamp(j['meta']['regularMarketTime'],dt.timezone(dt.timedelta(hours=8))).date().isoformat()==END
    prices=[x for x in j['indicators']['quote'][0]['close'] if x is not None]
    r['rank']=rank;r['one_year_highest_close']=max(prices);r['from_one_year_highest_close']=r['price']/max(prices)-1
    r['one_year_intraday_high']=j['meta'].get('fiftyTwoWeekHigh');r['cash_per_100k']=r['yield_ttm']*100000
    check=sum(x['PRETAX_BONUS_RMB']/10 for x in history if x['SECURITY_CODE']==c and START<x['EX_DIVIDEND_DATE'][:10]<=END)
    assert abs(check-r['cash_ttm'])<1e-8,(c,check,r['cash_ttm'])
    assert not any(x.get('BONUS_IT_RATIO') for x in events if x['SECURITY_CODE']==c)
save_csv('top10.csv',selected);save_csv('valuation_pass_review.csv',sorted(review,key=lambda r:r['yield_ttm'],reverse=True))
save_csv('all_quoted_candidates.csv',sorted(quotes.values(),key=lambda r:r['yield_ttm'],reverse=True))
paid=[dict(code=x['SECURITY_CODE'],name=x['SECURITY_NAME_ABBR'],record_date=x['EQUITY_RECORD_DATE'],
           ex_date=x['EX_DIVIDEND_DATE'],profit_period=x['REPORT_DATE'],cash_per_share=x['PRETAX_BONUS_RMB']/10)
      for x in history if x['SECURITY_CODE'] in {r['code'] for r in selected}]
save_csv('selected_dividend_history.csv',paid)
fiscal_rows=[{k:r[k] for k in ['code','name','fiscal_cash_2023','fiscal_cash_2024','fiscal_cash_2025','fiscal_yoy_2024','fiscal_yoy_2025']} for r in selected]
assert all(r['fiscal_cash_2023']>0 and r['fiscal_cash_2024']>0 and r['fiscal_cash_2025']>0 and min(r['fiscal_yoy_2024'],r['fiscal_yoy_2025'])>=-.2-1e-8 for r in fiscal_rows)
save_csv('fiscal_dividend_review.csv',fiscal_rows)
(P/'selection.json').write_text(json.dumps(selected,ensure_ascii=False,indent=2)+'\n')
fig,axes=plt.subplots(1,2,figsize=(12,6),layout='constrained')
labels=[r['code'] for r in selected];pos=np.arange(len(selected))
axes[0].barh(pos,[r['yield_ttm']*100 for r in selected],color='steelblue');axes[0].set_yticks(pos,labels);axes[0].invert_yaxis();axes[0].set(title='Paid cash dividends / current price',xlabel='Trailing cash dividend yield, pre-tax (%)')
for i,r in enumerate(selected):axes[0].text(r['yield_ttm']*100+.08,i,f"{r['yield_ttm']:.2%}",va='center',fontsize=8)
axes[0].set_xlim(0,11)
for key,label in [('2024','2024'),('2025','2025'),('2026_to_date','2026 to Dec 4')]:
    k=['2024','2025','2026_to_date'].index(key);axes[1].bar(pos+(k-1)*.25,[r['cash_'+key] for r in selected],width=.25,label=label)
axes[1].set_xticks(pos,labels,rotation=55);axes[1].set(title='Cash paid per share in each calendar year',ylabel='CNY per share');axes[1].legend(fontsize=8)
for ax in axes:ax.grid(alpha=.2)
fig.savefig(P/'dividend_comparison.png',dpi=160)
risks={
'002532':'铝价、电力与原材料成本影响盈利；2026已支付分红0.95元，明显高于2025年的0.40元，不能机械外推。',
'000651':'2026年前三季归母净利润同比下降19.51%，关注空调需求、价格竞争及分红政策。',
'002091':'2026年前三季归母净利润同比下降17.99%，关注外贸景气、汇率与客户需求。',
'600741':'汽车零部件受整车价格竞争、客户结构及行业周期影响，2026年前三季归母净利润同比下降7.81%。',
'601838':'银行估值不高，但最新股价接近近一年高位；关注区域信贷集中度、资产质量及分红时点变化。',
'601229':'低PB需要结合资产质量和盈利判断；2026年前三季归母净利润同比下降24.49%。',
'002736':'券商业绩与市场成交、投资收益相关；2026年前三季归母净利润同比下降28.88%，不应当作固定利息资产。',
'600015':'低PB可能反映较低盈利能力及信用风险预期；2026年前三季归母净利润同比下降18.02%。',
'601083':'航运运价和运力供给具有周期性；上市后公开分红历史较短，2026年派息也明显高于2025年。',
'601339':'棉价、纺织需求、出口订单与汇率均影响盈利；2026年盈利改善不代表长期增长确定。'}
text='''# 1年 2025年12月至2026年12月 A股 高股息低估值Top10候选

研究日期2026-12-06；价格截至最近交易日**2026-12-04**。本次将“股价相对不高”主要解释为**估值不高**：市盈率TTM不超过15倍、市净率不超过2倍，同时列出历史价格位置，不能把低估值等同于股价处在低位。

本名单是按既定条件筛出的十只观察候选，按历史税前现金股息率排序。并非全A股无条件股息率最高的十只，也不表示分红最稳定或适合每位投资者。

## 推荐候选表

股息率以2025-12-04之后、2026-12-04及以前实际除息的现金分红总额，除以2026-12-04收盘价计算。分红金额为每股金额，均为税前；未实施方案不算入。

| 排序 | 股票 | 收盘价 | 过去一年每股现金分红 | 税前股息率 | PE（TTM） | PB | 2026年前三季净利润同比 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
'''
for r in selected:
    text+=f"| {r['rank']} | {r['code']} {r['name']} | {r['price']:.2f}元 | {r['cash_ttm']:.3f}元 | {r['yield_ttm']:.2%} | {r['pe_ttm']:.2f} | {r['pb']:.2f} | {r['profit_q3_yoy']:+.2f}% |\n"
text+='''
**天山铝业历史股息率最高，但对未来分红的把握不能只看这一个数字。**2026年盈利和分红均明显增长，铝价和成本变化可能令后续分红回落。格力、华域等可以结合多年现金分红观察；银行要看资产质量和盈利趋势，不能仅凭低PB判断便宜。

![股息率与历年每股现金分红](dividend_comparison.png)

## 最近三个完整财务年度的分红稳定性

新增条件：2023、2024、2025财务年度均有已实施现金分红，2024相较2023、2025相较2024的每股现金分红降幅均不得超过20%；持平及增长均通过。以每股税前现金金额判断，不以受股价影响的股息率判断；不是三年累计降幅限制。2026财务年度尚未结束，不纳入完整年度比较。

**原名单10只全部通过，排序不变。**其中7只逐年严格增长，格力电器最近一年持平；成都银行、百隆东方曾下降，但最大年度降幅分别为0.65%、13.33%，均在20%以内。

| 股票 | 2023财年（元/股） | 2024财年 | 2025财年 | 2024同比 | 2025同比 |
| --- | ---: | ---: | ---: | ---: | ---: |
'''
for r in selected:
    text+=f"| {r['code']} {r['name']} | {r['fiscal_cash_2023']:.3f} | {r['fiscal_cash_2024']:.3f} | {r['fiscal_cash_2025']:.3f} | {r['fiscal_yoy_2024']:+.2%} | {r['fiscal_yoy_2025']:+.2%} |\n"
text+='''
按分红归属的报告期合并中期及年度分红，年度分红可能次年才派发。例如锦江航运2023财年0.287元在2024年实施；2025财年合计0.812元，与过去一年实际派息0.845元口径不同。最近三财年入选记录没有送转股；本表展示历史稳定性，不代表未来不会降息。

## 历年现金分红与股价位置

下表按现金分红的**实际除息日所在自然年**统计，不是财务年度利润分配总额。2026年尚未结束。中期及年度分红时点改变，会让某个自然年的合计升高或降低。

| 股票 | 2024年每股现金分红 | 2025年 | 2026年至12月4日 | 距近一年最高收盘价 | 市值（亿元） |
| --- | ---: | ---: | ---: | ---: | ---: |
'''
for r in selected:
    text+=f"| {r['code']} {r['name']} | {r['cash_2024']:.3f}元 | {r['cash_2025']:.3f}元 | {r['cash_2026_to_date']:.3f}元 | {r['from_one_year_highest_close']:.2%} | {r['market_cap_100m']:.2f} |\n"
text+='''
成都银行虽PE、PB较低，但股价接近近一年高位，不应称为“低位股”。格力也不处在明显的一年低位。若用户进一步要求“股价较一年高点回落20%以上”或“每股低于10元”，需要重新加条件筛选，不能把这两个要求与低估值混在一起。

## 每只股票主要需要核对什么

'''
for r in selected:text+=f"- **{r['code']} {r['name']}**：{risks[r['code']]}\n"
text+='''
## 为什么没有把所有10%以上股息率股票直接列入

例如，按本次实际分红与最新价格计算，健康元约14.95%、丽珠集团约12.51%、海澜之家约10.07%。但过去一年分配金额相对于近期盈利较高，可能包含积累利润分配、特别安排或盈利下降后的高历史股息率，不能据此承诺未来同等回报。本次不将它们放入低估值且近期盈利可覆盖历史分红的候选组。仅凭数据不能断言每一家都进行了“特别分红”，因此未未经公告核实就作此认定。

恒逸石化历史股息率约9.08%，但每股现金分红从2025年的0.05元升至2026年已支付0.95元，增至19倍，缺少重复性证据，未列入。中创智领约8.05%、中材国际约6.69%，因最新前三季净利润同比下降超过30%被排除；中联重科约6.83%，因扣非净利润同比下降超过30%被排除。这些是本次筛选规则，不代表对股票投资价值作全面否定。

## 筛选过程与边界

1. 从东方财富已实施分配记录中，提取过去一年4,909条除息记录，合并每家公司每股现金分红。先按数据源提供的分红比例形成高股息候选，再补入主要银行、能源、公用事业等红利代表，获取174只股票的最新报价。因此不是对所有A股最新价格做逐只穷举，也不是全市场绝对股息率排名。
2. 限沪深A股、非ST，市值不低于100亿元；历史现金股息率至少6%，0<PE(TTM)≤15，0<PB≤2。避免单凭每股价格低来筛选。
3. 使用“现金股息率×PE(TTM)”估算过去一年已派现金相对最近TTM每股盈利的比例，要求不超过100%。这是粗略覆盖检查，现金支付期与盈利归属期不完全一致，不是严格的财务年度派息率，更没有替代自由现金流、债务和母公司现金储备分析。
4. 对通过估值及覆盖条件的14只公司，逐一核对2026年前三季归母及扣非净利润；要求两项同比降幅均不超过30%，2024、2025、2026三个观察自然年均有分红，且2026已支付每股现金分红不超过2025全年三倍。另要求2023、2024、2025完整财务年度连续现金分红，且每次年度每股分红降幅不超过20%，原10只均通过新条件。阈值用于形成可复核观察名单，调整阈值会改变排名。
5. 对最终10只，用Yahoo收盘价交叉核对腾讯报价，均为2026-12-04且价格一致；分红另与各公司完整历史查询结果核对。最终十只过去一年记录未出现送转股，未将股票股利计为现金收益。较早年度每股分红按当时份额口径，跨期送转等可能影响直接可比性。
6. PE(TTM)采用腾讯报价第39项，与东方财富单股接口f164对应；PB采用第46项。动态PE与静态PE没有混入该列。盈利同比使用2026-09-30报告期，不把2025年报增长率冒充最新业绩。
7. 历史价格位置采用近一年**未复权最高收盘价**与当前收盘价比较；实际股价受除息和市场涨跌共同影响，价格离高点远本身也不能证明便宜。年内高低点不等于历史估值分位。

## 持有时如何理解收益

历史税前现金股息率=过去一年每股已除息现金/当前股价，不能当作未来一年固定收益。已经除息的分红由此前登记在册的股东享有，现在买入无法补领。分红除息时参考价会相应下调，不能把现金分红理解成总资产凭空增加。

举例：按天山铝业9.68%的历史现金股息率，10万元对应约9,684元历史年派现金的比例；这不等于现在投入10万元后必然能收到9,684元。未来分红、股价变动、实际持仓股数和个人税费都影响结果。本表为税前数据，实际股息税依投资者身份、交易通道和持股情况而异。

名单中有三家银行，以及铝业、汽车、航运、证券等周期敏感行业。十只都买入并不自动构成充分分散的组合。若优先考虑分红稳定性，应进一步关注多年正常分红、经营现金流和资产负债情况，而不是只追求表中最高股息率。

## 来源与下载

现金分红：[东方财富分红数据接口](https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_SHAREBONUS_DET&columns=ALL&pageNumber=1&pageSize=10&sortColumns=EX_DIVIDEND_DATE&sortTypes=-1)；盈利：[财务利润表接口](https://datacenter-web.eastmoney.com/api/data/v1/get?reportName=RPT_DMSK_FN_INCOME&columns=ALL&pageNumber=1&pageSize=10&sortColumns=REPORT_DATE&sortTypes=-1)；收盘报价：[腾讯行情](https://qt.gtimg.cn/q=sz002532,sz000651,sz002091,sh600741,sh601838,sh601229,sz002736,sh600015,sh601083,sh601339)；价格交叉核对示例：[天山铝业](https://finance.yahoo.com/quote/002532.SZ/)、[格力电器](https://finance.yahoo.com/quote/000651.SZ/)。原始响应与抓取脚本保存在同目录。未逐一审阅每家公司所有分红公告及审计报告，因此对可持续性仅作筛选判断。

下载：[Top10指标](top10.csv)、[14只估值达标公司的逐项复核](valuation_pass_review.csv)、[174只报价候选](all_quoted_candidates.csv)、[入选公司历次现金分红](selected_dividend_history.csv)、[财务年度分红稳定性复核](fiscal_dividend_review.csv)、[计算结果](selection.json)、[复现脚本](analyze.py)。
'''
(P/'report.md').write_text(text)
name='1年_2025年12月至2026年12月_A股_高股息低估值Top10.md'
for file in ['dividend_comparison.png','top10.csv','valuation_pass_review.csv','all_quoted_candidates.csv','selected_dividend_history.csv','fiscal_dividend_review.csv','selection.json','analyze.py']:
    text=text.replace(']('+file+')','](../'+P.name+'/'+file+')')
(P.parent/'docs'/name).write_text(text)
idx=P.parent/'docs/README.md';s=idx.read_text();entry=f'| [1年 2025年12月至2026年12月 A股 高股息低估值Top10]({name}) | 实际现金分红、PE/PB、2026前三季盈利和历年派息复核 | 2026-12-04 |\n\n'
if entry not in s:idx.write_text(s.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本'))
print(json.dumps([{k:r[k] for k in ['rank','code','name','price','cash_ttm','yield_ttm','pe_ttm','pb','from_one_year_highest_close']} for r in selected],ensure_ascii=False,indent=2))

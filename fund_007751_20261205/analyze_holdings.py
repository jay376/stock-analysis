"""Parse saved quarterly top-ten holdings and whole-portfolio industry snapshots."""
import csv
import html
import json
from pathlib import Path
import re
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

P=Path(__file__).resolve().parent
def clean(s):
    return html.unescape(re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', s))).strip()
holdings=[]
industries=[]
quarters=[]
for year in range(2019,2027):
    s=(P/f'holdings_{year}.html').read_text(encoding='utf-8-sig')
    for title,body in re.findall(r'<h4\b[^>]*>(.*?)</h4>(.*?)(?=<h4|$)',s,re.S):
        date=re.search(r'\d{4}-\d{2}-\d{2}',clean(title))[0]
        for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,re.S):
            cells=[clean(c) for c in re.findall(r'<td\b[^>]*>(.*?)</td>',tr,re.S)]
            if len(cells)<7 or not cells[0].isdigit():continue
            weight=[c for c in cells[3:] if re.fullmatch(r'\d+(?:\.\d+)?%',c)]
            assert len(weight)==1,(date,cells)
            code=cells[1]
            holdings.append(dict(date=date,rank=int(cells[0]),code=code,name=cells[2],
                                 market='HK' if len(code)==5 else 'A',weight_pct=float(weight[0][:-1])))
    data=json.loads((P/f'industry_{year}.json').read_text(encoding='utf-8-sig'))
    assert data['ErrCode']==0
    for q in data['Data']['QuarterInfos']:
        day=q['JZRQ'];items=q['HYPZInfo']
        for x in items:
            industries.append(dict(date=day,market='HK' if x['HYDM'].isdigit() else 'A',
                                   industry_code=x['HYDM'],industry=x['HYMC'],weight_pct=float(x['ZJZBL'])))
        def weight(codes):return sum(float(x['ZJZBL']) for x in items if x['HYDM'] in codes)
        h=[x for x in holdings if x['date']==day]
        assert len(h)==10,(day,len(h))
        quarters.append(dict(date=day,financial_pct=weight(['J','40']),
                             a_stock_pct=sum(float(x['ZJZBL']) for x in items if x['HYDM'].isalpha()),
                             hk_stock_pct=sum(float(x['ZJZBL']) for x in items if x['HYDM'].isdigit()),
                             a_manufacturing_pct=weight(['C']),a_real_estate_pct=weight(['K']),
                             top10_pct=sum(x['weight_pct'] for x in h),
                             bank_in_top10_pct=sum(x['weight_pct'] for x in h if ('银行' in x['name'] or x['name'] in {'中银香港','渝农商行','沪农商行'})),
                             hk_in_top10_pct=sum(x['weight_pct'] for x in h if x['market']=='HK')))
holdings.sort(key=lambda x:(x['date'],x['rank']));industries.sort(key=lambda x:(x['date'],x['market'],x['industry_code']));quarters.sort(key=lambda x:x['date'])
def save_csv(name,rows):
    with (P/name).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
save_csv('holdings_quarterly.csv',holdings);save_csv('industries_quarterly.csv',industries);save_csv('holdings_summary.csv',quarters)
latest=quarters[-1];assert latest['date']=='2026-09-30'
assert abs(latest['financial_pct']-42.52)<1e-8
assert abs(latest['bank_in_top10_pct']-14.97)<1e-8
annual=[q for q in quarters if q['date'].endswith('12-31') or q==latest]
fig,axes=plt.subplots(2,1,figsize=(11,7),layout='constrained')
labels=[q['date'] for q in quarters];positions=list(range(len(labels)))
axes[0].plot(positions,[q['financial_pct'] for q in quarters],marker='.',label='Financials: A + HK');axes[0].plot(positions,[q['bank_in_top10_pct'] for q in quarters],label='Banks in top ten only',ls='--');axes[0].set(ylabel='% of fund NAV',title='007751 | Financial exposure and A/H allocation');axes[0].legend(fontsize=8)
axes[1].stackplot(positions,[q['a_stock_pct'] for q in quarters],[q['hk_stock_pct'] for q in quarters],labels=['A shares','HK shares'],alpha=.75);axes[1].set_ylabel('% of fund NAV');axes[1].legend(fontsize=8)
for ax in axes:
    ax.set_xticks(positions[::3],labels[::3],rotation=35);ax.grid(alpha=.2)
fig.savefig(P/'holdings_direction.png',dpi=160)
text='''# 成立以来 2019至2026年 007751 重仓股与投资方向变化

截至2026-12-05能获取的最新持仓报告期为**2026-09-30**，并非今日实时持仓。本次覆盖2019年四季度至2026年三季度，共28个季度的前十大持仓和全组合行业配置。

**结论：个股与A/H配置变化明显；行业上，2020年偏地产、建材、工业和周期股，2021年末起多个报告期明显偏银行金融。2022年以来各年末及最新报告期的全组合金融敞口约四至五成，近几年整体方向仍以红利价值为主。**2019年末金融合计也有36.41%，因此不是从成立起单向从地产转向银行，而是阶段性变化。2025年末至2026年一季度医药等股票出现在前列，但全组合金融占比仍较高。

## 最新前十大持仓

| 股票 | 代码 | 市场 | 占基金净值 |
| --- | --- | --- | ---: |
'''
for h in [h for h in holdings if h['date']==latest['date']]:
    text+=f"| {h['name']} | {h['code']} | {'港股' if h['market']=='HK' else 'A股'} | {h['weight_pct']:.2f}% |\n"
text+=f'''
前十大合计**{latest['top10_pct']:.2f}%**，其中8家银行合计**{latest['bank_in_top10_pct']:.2f}%**，且这8家均为港股上市股票。第一大持仓安琪酵母仅2.09%，个股权重分散，但不能因此认为行业分散：全组合金融占比约**42.52%**，其中A股“金融业”26.55%，港股“金融”15.97%。金融包含银行、证券、保险等，42.52%不能称为纯银行占比。

## 历年方向对照

下表选各年年末，2026年选最新三季度。金融合计、A股和港股占比来自**全组合行业配置**；银行前十占比仅计算前十大中银行股，代表不同范围，不能互相替代。

| 报告期 | 金融合计 | 前十大中银行合计 | A股合计 | 港股合计 | 前三大股票 |
| --- | ---: | ---: | ---: | ---: | --- |
'''
for q in annual:
    names='、'.join(h['name'] for h in holdings if h['date']==q['date'] and h['rank']<=3)
    text+=f"| {q['date']} | {q['financial_pct']:.2f}% | {q['bank_in_top10_pct']:.2f}% | {q['a_stock_pct']:.2f}% | {q['hk_stock_pct']:.2f}% | {names} |\n"
text+='''
![金融敞口及A股港股比例变化](holdings_direction.png)

## 哪些变化最明显

1. **2019—2020：地产、基建、建材和周期股较显眼。**2019年末前十包含万科企业、华润置地、中国中车、浙江沪杭甬等，也有银行和中国神华。2020年中前十多次出现华发股份、荣盛发展、绿地控股、华夏幸福、华侨城A；年底有深圳国际、塔牌集团、兖矿能源、盘江股份。2020年末A股房地产业占净值9.70%，制造业28.92%；金融合计仅7.70%。这是样本中与近年银行金融方向差异很明显的阶段。
2. **2021年末—2022年：银行金融占比明显提高。**2021年末前十有光大银行、交行、中行、农行、工行、中信、建行等，同时有中国铁建、中国中铁。2022年末前七大全部为银行，前十大银行权重合计22.74%，全组合金融合计49.57%。但2022年中梅花生物、中国神华等也曾进入前列，全年并非一套持仓不变。
3. **2023—2024：金融主线延续，也会出现制造业、消费和公用事业股票。**2023年中宁波华翔、淮北矿业进入前列；2024年中前三大为大洋电机、宁波华翔、格力电器。2024年末前十有9家银行，但全组合金融占比45.73%，不能把前十家数当作90%的仓位。年度截面会遗漏这些年内变化。
4. **2025年末—2026年一季度：医药等股票进入前列，金融仍是最大方向。**2025年末前三为华润江中、东阿阿胶、上海银行，2026年一季度还有潍柴动力、中国石油股份。2025年末全组合金融占比仍有43.34%，所以看到前两大是医药，不能据此判定它已经转成医药基金。
5. **2026年三季度：前十大再次明显偏港股银行。**全组合金融占比42.52%，较2025年末43.34%只下降0.82个百分点；港股总权重则由20.48%升至28.25%，增加7.77个百分点。近期变化更突出地体现在A/H市场和个股分配，而不是金融主方向突然逆转。

股票简称可能显示现在的名称，历史持仓按股票代码识别。例如华润江中与此前江中药业对应同一股票代码600750，简称改变不代表换成另一家公司。

## 如何理解“方向改变”

基金基本资料说明采用被动式指数化投资、原则上完全复制，并根据指数成份及权重变化调整；资料称指数原则上每半年审核成份股。因此，这些变化应放在跟踪指数的框架下理解，不能直接解读为基金经理主动择时看多某行业。指数调样、权重变动、市场相对涨跌和申赎均可能影响期末持仓，本次未把每一季变动逐项归因。

它的股票和行业分布会变化，但当前仍有很强的金融、银行红利暴露。从风险角度，单只股票只有约2%并不消除行业共同风险；银行盈利、资产质量、分红政策及A/H估值变化会影响组合。它名称里的“成长”也不能简单等同于科技成长风格，从观察到的持仓看，近年更偏红利价值方向。

## 数据口径与限制

- 行业数据中，A股按字母行业代码披露，港股按数字行业代码披露；二者分类标准不同，分别汇总。金融合计将A股“金融业”和港股“金融”相加，用于宽口径观察，非完全统一行业分类后的精确分解。港股历史分类名称亦有变化，因此不把“工业”与A股“制造业”直接当作同一行业。
- A股/港股比例通过对应市场各行业占净值比例加总得到，存在四舍五入差异；未投资股票的现金、债券等不包含在这两个合计内。
- 前十大只占股票持仓的一部分，无法据此计算全组合纯银行占比、精确换手率或季内买卖。名称进出前十也不必然意味着全仓买入或清仓。
- 2019年仅有四季度；所有数字均为披露时点快照。A类为份额类别，基金可以持有港股，不能把“A类”理解为仅买A股。
- 本次数据来自天天基金/东方财富同一提供商，未逐一对照基金公司历年报告原文。

来源：[股票持仓](https://fundf10.eastmoney.com/ccmx_007751.html)、[行业配置](https://fundf10.eastmoney.com/hytz_007751.html)、[基金基本资料与投资策略](https://fundf10.eastmoney.com/jbgk_007751.html)。

下载：[28季前十大明细](holdings_quarterly.csv)、[全组合行业明细](industries_quarterly.csv)、[季度汇总](holdings_summary.csv)、[复现脚本](analyze_holdings.py)。
'''
(P/'holdings_report.md').write_text(text)
name='成立以来_2019至2026年_007751_重仓股与投资方向变化.md'
for file in ['holdings_direction.png','holdings_quarterly.csv','industries_quarterly.csv','holdings_summary.csv','analyze_holdings.py']:
    text=text.replace(']('+file+')','](../'+P.name+'/'+file+')')
(P.parent/'docs'/name).write_text(text)
idx=P.parent/'docs/README.md';st=idx.read_text();entry=f'| [成立以来 2019至2026年 007751 重仓股与投资方向变化]({name}) | 28个季度前十大与全组合行业配置、金融及A/H方向变化 | 2026-09-30 |\n\n'
if entry not in st:
    st=st.replace('原始CSV、JSON、图表和计算脚本',entry+'原始CSV、JSON、图表和计算脚本');idx.write_text(st)
print(json.dumps(dict(quarters=len(quarters),latest=latest,annual=annual),ensure_ascii=False,indent=2))

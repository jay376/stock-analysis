import urllib.request,urllib.parse,concurrent.futures,json
from pathlib import Path
P=Path(__file__).resolve().parent
BASE='https://datacenter-web.eastmoney.com/api/data/v1/get?'
def fetch(page):
 params={'reportName':'RPT_SHAREBONUS_DET','columns':'ALL','pageNumber':str(page),'pageSize':'500','sortColumns':'DIVIDENT_RATIO','sortTypes':'-1','filter':"(EX_DIVIDEND_DATE>'2025-12-04')(EX_DIVIDEND_DATE<='2026-12-04')(PRETAX_BONUS_RMB>0)"}
 u=BASE+urllib.parse.urlencode(params)
 try:
  b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Referer':'https://data.eastmoney.com/'}),timeout=25).read();j=json.loads(b);assert j['success'],j;(P/f'ttm_dividends_p{page}.raw').write_bytes(b);return page,len(j['result']['data'])
 except Exception as e:return page,str(e)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
  for r in ex.map(fetch,range(1,11)):print(r,flush=True)

import json,urllib.request,concurrent.futures
from pathlib import Path
P=Path(__file__).resolve().parent
codes=json.loads((P/'screen_codes.json').read_text())
extras='601088 600188 601225 600546 000937 601699 601666 600028 601857 601328 601288 601398 601988 601939 601998 601818 600016 601169 601229 600015 600023 601006 601000 600377 000429 600012 600350 000651 000895 000333 600887 600177 601098 601928 601919 600985 600373 600019 600507'.split()
codes=list(dict.fromkeys(codes+extras))
(P/'quoted_codes.json').write_text(json.dumps(codes))
def get(i):
 group=codes[i:i+30];syms=[('sh' if c[0]=='6' else 'sz')+c for c in group];u='https://qt.gtimg.cn/q='+','.join(syms)
 try:
  b=urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0','Referer':'https://gu.qq.com/'}),timeout=20).read();(P/f'quotes_{i//30}.raw').write_bytes(b);return i//30,len(group),len(b)
 except Exception as e:return i//30,str(e)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  for r in ex.map(get,range(0,len(codes),30)):print(r,flush=True)

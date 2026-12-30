"""SMART MATCH: immutable read-only summaries of verified APT detail shards."""
import json, hashlib, statistics
from pathlib import Path
from collections import defaultdict

MATCH='apt-index/match.json'
PERIODS=(3,6,12)
def shift(ym,n):
    i=ym//100*12+ym%100-1+n
    return i//12*100+i%12+1
def digest(raw):return hashlib.sha256(raw).hexdigest()
def windows(c):
    end=c['months'][-1][0]
    flags={m[0]:m for m in c['months']}
    return [[n,shift(end,1-n),end,*[all(flags.get(shift(end,-i),[0,'',False,False])[j] for i in range(n)) for j in (2,3)]] for n in PERIODS]
def summarize(unit,areas,ws):
    sales=defaultdict(list);rents=defaultdict(list)
    for m,day,a,p,f,status,*_ in unit['sales']:
        if status==0:sales[a].append((m,p))
    for m,a,p,n in unit['rents']:rents[a].append((m,p,n))
    out=[]
    for a in areas:
        row=[a]
        for _,start,end,sv,rv in ws:
            s=[p for m,p in sales[a] if start<=m<=end] if sv else []
            r=[(p,n) for m,p,n in rents[a] if start<=m<=end] if rv else []
            rn=sum(n for p,n in r)
            row.extend([len(s),statistics.median(s) if s else None,rn,round(sum(p*n for p,n in r)/rn,2) if rn else None])
        out.append(row)
    return out
def build(root,c,cat_sha,manifest_sha):
    ws=windows(c); units={}
    for f in c['buckets'].values():
        raw=(root/'apt-index'/f).read_bytes()
        if digest(raw)[:16]!=f.rsplit('-',1)[1][:-5]:raise ValueError('SMART MATCH 상세 해시 오류')
        units.update(json.loads(raw)['units'])
    entries=[[e[0],summarize(units[e[0]],e[8],ws)] for e in c['entries']]
    data={'schema':1,'catalogSha':cat_sha,'manifestSha':manifest_sha,'windows':ws,'entries':entries}
    validate(data,c,cat_sha,manifest_sha)
    path=root/MATCH;temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8');temp.replace(path)
    print(f'SMART MATCH: {len(entries):,} 단지 / {path.stat().st_size:,} bytes')
    return data
def validate(data,c,cat_sha,manifest_sha):
    def require(ok):
        if not ok:raise ValueError('SMART MATCH 계약월/해시/가격 인덱스 오류')
    require(data.get('schema')==1 and data.get('catalogSha')==cat_sha and data.get('manifestSha')==manifest_sha and data.get('windows')==windows(c))
    rows=data.get('entries');require(isinstance(rows,list) and len(rows)==len(c['entries']))
    for e,item in zip(c['entries'],rows):
        require(isinstance(item,list) and len(item)==2 and item[0]==e[0] and isinstance(item[1],list) and len(item[1])==len(e[8]))
        for a,r in zip(e[8],item[1]):
            require(isinstance(r,list) and len(r)==13 and r[0]==a)
            for i,w in enumerate(data['windows']):
                for j,flag in enumerate(w[3:]):
                    n,p=r[1+4*i+2*j:3+4*i+2*j]
                    require(type(n)==int and 0<=n<=e[6+j] and (n==0 and p is None or n>0 and flag and type(p) in (int,float) and 0<p<1e10))
    return data

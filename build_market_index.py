"""Read-only regional analytics from the sanitized APT INSIGHT artifact.
Never reads credentials or writes original transactions, manifest, or recovery state.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
from statistics import median
from district_rules import districts_for

MARKET='apt-index/market.json'
CATALOG='apt-index/catalog.json'
BANDS=('all','small','mid','large')

def digest(raw):return hashlib.sha256(raw).hexdigest()
def decode(path):return json.loads(path.read_bytes())
def require(ok,msg):
    if not ok:raise ValueError(msg)
def band(area):return 1 if area<60 else 2 if area<=85 else 3
def number(x):return type(x) in (int,float) and math.isfinite(x) and x>0
def groups_for(s,g):return [('', ''),(s,''),(s,g)]
def signature(codes):return digest('|'.join(sorted(codes)).encode())[:12]
def build(site,source):
    catalog_raw=(site/CATALOG).read_bytes();c=json.loads(catalog_raw)
    manifest_raw=(site/'manifest.json').read_bytes()
    months=c['months'];ys=[m[0] for m in months]
    ids={e[0]:(e[1],e[2]) for e in c['entries']}
    # Define zero-transaction regions too, but never assume that a missing
    # district or changed administrative boundary is comparable.
    signatures={}
    for ym in ys:
        by=defaultdict(list)
        for code,(s,g) in districts_for(ym,source).items():
            by[(s,g)].append(code)
            by[(s,'')].append(code)
        signatures[ym]={('', ''):'national',**{region:signature(codes) if region[1] else 'province' for region,codes in by.items()}}
    cells=defaultdict(lambda:[[],0,0.0])
    regions={r for a in signatures.values() for r in a}|{r for s,g in ids.values() for r in groups_for(s,g)}
    seen=set()
    for filename in c['buckets'].values():
        raw=(site/'apt-index'/filename).read_bytes()
        require(digest(raw)[:16]==filename.rsplit('-',1)[-1].split('.')[0],'시장 상세 파일 해시 오류')
        for id_,d in json.loads(raw)['units'].items():
            require(id_ in ids and id_ not in seen,'시장 단지 ID 오류');seen.add(id_)
            rs=groups_for(*ids[id_])
            for ym,day,area,price,floor,status,kind in d['sales']:
                if status!=0:continue # cancelled and unknown excluded, not inferred
                require(number(area) and number(price) and ym in signatures,'시장 매매 수치 오류')
                value=price/area
                for r in rs:
                    for b in (0,band(area)):cells[(r,ym,b)][0].append(value)
            for ym,area,deposit,count in d['rents']:
                require(number(area) and number(deposit) and type(count) is int and count>0 and ym in signatures,'시장 전세 수치 오류')
                for r in rs:
                    for b in (0,band(area)):
                        t=cells[(r,ym,b)];t[1]+=count;t[2]+=deposit/area*count
    require(seen==set(ids),'시장 단지 누락')
    def row(r,ym):
        values=[]
        for b in range(4):
            p,n,v=cells.get((r,ym,b),([],0,0))
            values.append([len(p),round(median(p),4) if p else None,n,round(v/n,4) if n else None])
        return [ym,signatures[ym].get(r),*values]
    payload={'schema':1,'manifestSha':digest(manifest_raw),'catalogSha':digest(catalog_raw),'months':months,
             'bands':list(BANDS),'regions':[[*r,[row(r,ym) for ym in ys]] for r in sorted(regions)]}
    validate(payload,c,payload['manifestSha'],payload['catalogSha'])
    raw=json.dumps(payload,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    path=site/MARKET;temp=path.with_suffix('.tmp');temp.write_bytes(raw);temp.replace(path)
    print(f'MARKET INTELLIGENCE: {len(regions)} 지역 범위 / {len(ys)}개월 / {len(raw):,} bytes')
    return payload

def validate(p,c,manifest_sha,catalog_sha):
    require(isinstance(p,dict) and p.get('schema')==1 and p.get('manifestSha')==manifest_sha and p.get('catalogSha')==catalog_sha and p.get('months')==c['months'] and p.get('bands')==list(BANDS),'시장 인덱스 원본 버전 불일치')
    ys=[m[0] for m in c['months']]
    regions=p.get('regions');require(isinstance(regions,list) and regions,'시장 지역 없음')
    mapping={}
    for item in regions:
        require(isinstance(item,list) and len(item)==3 and all(isinstance(x,str) for x in item[:2]),'시장 지역 형식 오류')
        r=tuple(item[:2]);rows=item[2]
        require(r not in mapping and (r[0] or not r[1]) and isinstance(rows,list) and len(rows)==len(ys),'시장 지역 중복 또는 기간 오류')
        mapping[r]=rows
        for ym,v in zip(ys,rows):
            require(isinstance(v,list) and len(v)==6 and v[0]==ym and (v[1] is None or isinstance(v[1],str)),'시장 월별 형식 오류')
            for m in v[2:]:
                require(isinstance(m,list) and len(m)==4 and all(type(m[i]) is int and m[i]>=0 for i in (0,2)) and all((m[i] is None if m[i-1]==0 else number(m[i])) for i in (1,3)),'시장 가격·표본 형식 오류')
            require(all(v[2][i]==sum(x[i] for x in v[3:]) for i in (0,2)),'시장 면적별 합계 오류')
    require(('', '') in mapping,'전국 시장 자료 없음')
    # National and every province must reconcile with regional counts.
    for j,ym in enumerate(ys):
        root=mapping[('', '')][j]
        ledger=c['sanitization']['months'][j]
        require(root[2][0]<=ledger['salesIndexed'] and root[2][2]==ledger['rentIndexed'],'시장 원본 집계 건수 불일치')
        for r,rows in mapping.items():
            if r[1]:continue
            children=[a[j] for k,a in mapping.items() if k[0] and not k[1]] if not r[0] else [a[j] for k,a in mapping.items() if k[0]==r[0] and k[1]]
            for b in range(2,6):
                for i in (0,2):
                    require(rows[j][b][i]==sum(x[b][i] for x in children),'시장 지역 합계 오류')
    return p

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--site',type=Path,required=True);parser.add_argument('--source',type=Path,default=Path('.'));a=parser.parse_args();build(a.site,a.source)

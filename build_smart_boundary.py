"""Optional geographic layer. Never modifies collection data or manifest."""
from pathlib import Path
import argparse, json, urllib.request, hashlib, math, time, os, re
from collections import defaultdict

PATH='smart-map/boundaries.json'
VERSION='20260401'
SEED=Path(__file__).resolve().parent/'smart-map-seed/boundaries.json'
SEED_SHA='dd5aeaaeac3702e4830942f3e181d83593122260cfefe959946e23eaf92a19af'
SOURCE='https://raw.githubusercontent.com/vuski/admdongkor/master/ver20260401/HangJeongDong_ver20260401.geojson'
PROVINCES=set('서울특별시 인천광역시 경기도 강원특별자치도 충청북도 충청남도 세종특별자치시 대전광역시 전북특별자치도 전라남도 광주광역시 경상북도 대구광역시 경상남도 울산광역시 부산광역시 제주특별자치도'.split())
ALIASES={'강원도':'강원특별자치도','전라북도':'전북특별자치도','제주도':'제주특별자치도','세종시':'세종특별자치시'}
NOTICE='통계청 SGIS (공공누리 제1유형) / vuski/admdongkor (CC BY 4.0), 2026-04-01 경계; 시·군·구 합치기 및 단순화'
def norm(s):return ''.join(str(s or '').split())
def province(s):return ALIASES.get(s,s)
def region(s,gu,targets):
    s=province(s)
    if s not in PROVINCES:return None
    gu=norm(gu)
    if s=='세종특별자치시' and gu in ('','세종특별자치시','세종시'):gu='세종시'
    choices=targets.get(s,[])
    # Match exact district first, then merged municipal city prefix e.g. 수원시 장안구.
    matches=[g for g in choices if gu==norm(g) or (g.endswith('시') and gu.startswith(norm(g)))]
    if matches:return (s,max(matches,key=len))
    if s=='세종특별자치시' and len(choices)==1:return (s,choices[0])
    # keep boundary-only records grey, never assign unknown shapes to another market
    return (s,gu or ('세종시' if s=='세종특별자치시' else '경계 미분류'))
def validate(payload):
    if not isinstance(payload,dict) or payload.get('schema')!=1 or payload.get('asOf')!=VERSION or payload.get('state') not in ('ready','unavailable'):raise ValueError('경계 형식 오류')
    features=payload.get('features')
    if not isinstance(features,list):raise ValueError('경계 목록 오류')
    if payload['state']=='unavailable':
        if features:raise ValueError('미확인 경계 포함')
        return payload
    seen=set()
    for f in features:
        s,g=f['sido'],f['gu'];key=(s,g)
        if s not in PROVINCES or not isinstance(g,str) or key in seen:raise ValueError('경계 지역 오류')
        seen.add(key)
        polygons=f['polygons']
        if not isinstance(polygons,list) or not polygons:raise ValueError('경계 폴리곤 없음')
        for poly in polygons:
            if not isinstance(poly,list) or not poly:raise ValueError('경계 링 없음')
            for ring in poly:
                if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError('경계 링 오류')
                for x,y in ring:
                    if not (type(x) in (int,float) and type(y) in (int,float) and math.isfinite(x) and math.isfinite(y) and 123<x<133 and 32<y<40):raise ValueError('경계 좌표 오류')
    if {s for s,g in seen if not g}!=PROVINCES or sum(bool(g) for s,g in seen)<200:raise ValueError('전국 경계 누락')
    return payload
def no_data():return {'schema':1,'state':'unavailable','asOf':VERSION,'source':SOURCE,'notice':NOTICE,'features':[]}
def write(path,p):
    validate(p);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp');raw=json.dumps(p,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf8')
    if len(raw)>25*1024*1024:raise ValueError('경계 파일 크기 초과')
    tmp.write_bytes(raw);tmp.replace(path)
def build(raw,targets):
    from shapely.geometry import shape, mapping
    from shapely.ops import unary_union
    from shapely.validation import make_valid
    features=json.loads(raw)['features'];groups=defaultdict(list)
    for f in features:
        p=f['properties'];s=p.get('sidonm');g=p.get('sggnm')
        r=region(s,g,targets)
        if r is None:raise ValueError('원본 시도 속성 오류')
        geo=make_valid(shape(f['geometry']))
        def polygonal(o):
            if o.geom_type=='Polygon':return [o]
            if hasattr(o,'geoms'):return [p for x in o.geoms for p in polygonal(x)]
            return []
        parts=polygonal(geo)
        if parts:groups[r].extend(parts);groups[(r[0],'')].extend(parts)
    out=[]
    for (s,g),parts in sorted(groups.items()):
        geom=unary_union(parts).simplify(0.0015 if g else 0.003,preserve_topology=True)
        polygons=[]
        for obj in polygonal(geom):
            rings=mapping(obj)['coordinates']
            polygons.append([[[round(x,5),round(y,5)] for x,y in ring] for ring in rings])
        if polygons:out.append({'sido':s,'gu':g,'polygons':polygons})
    return validate({'schema':1,'state':'ready','asOf':VERSION,'source':SOURCE,'sourceSha':hashlib.sha256(raw).hexdigest(),'notice':NOTICE,'features':out})
def download(url,limit,attempts=3):
    for i in range(attempts):
        try:
            req=urllib.request.Request(url,headers={'User-Agent':'RealDash-SmartMap/3.5.1'})
            with urllib.request.urlopen(req,timeout=60) as r:raw=r.read(limit+1)
            if len(raw)>limit:raise ValueError('boundary source too large')
            return raw
        except (OSError,ValueError):
            if i+1==attempts:raise
            time.sleep(2*(i+1))
def restore_boundary(targethash):
    # Boundary geometry is independent of transaction month; reuse only identical geography and labels.
    repo=os.environ.get('GITHUB_REPOSITORY','')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):return None
    try:
        base='https://raw.githubusercontent.com/'+repo+'/'
        release=json.loads(download(base+'realdash-index/release.json',256*1024,1))
        commit=release.get('commit','');sha=release.get('assets',{}).get(PATH,'')
        if not re.fullmatch(r'[a-f0-9]{40}',commit) or not re.fullmatch(r'[a-f0-9]{64}',sha):return None
        raw=download(base+commit+'/'+PATH,25*1024*1024,2)
        if hashlib.sha256(raw).hexdigest()!=sha:return None
        result=validate(json.loads(raw))
        if result['state']=='ready' and result.get('targetHash')==targethash:return result
    except Exception:pass
    return None
def main():
    p=argparse.ArgumentParser();p.add_argument('--site',type=Path,required=True);p.add_argument('--source',type=Path);p.add_argument('--cache',type=Path,default=Path('.smartmap-cache'));a=p.parse_args()
    dest=a.site/PATH
    targets=defaultdict(list)
    m=json.loads((a.site/'apt-index/market.json').read_text())
    for s,g,_ in m['regions']:
        if s and g:targets[s].append(g)
    # Cache is keyed by the source snapshot and exact market region labels, not trade rows.
    targethash=hashlib.sha256(json.dumps(sorted((s,sorted(gs)) for s,gs in targets.items()),ensure_ascii=False).encode()).hexdigest()[:20]
    cache=a.cache/f'boundary-{VERSION}-{targethash}.json'
    try:
        if cache.exists() and not a.source:
            try:
                candidate=validate(json.loads(cache.read_text()))
                if candidate['state']=='ready':
                    candidate['targetHash']=targethash;write(dest,candidate);print('SMART MAP: cached boundary',len(candidate['features']));return
            except (ValueError,OSError,KeyError,TypeError):pass
        if a.source:raw=a.source.read_bytes()
        else:
            candidate=None
            try:
                seed=SEED.read_bytes()
                if hashlib.sha256(seed).hexdigest()==SEED_SHA:
                    candidate=validate(json.loads(seed))
                    if candidate['state']!='ready' or candidate.get('targetHash')!=targethash:candidate=None
            except (OSError,ValueError,TypeError,KeyError):pass
            if candidate is not None:
                write(cache,candidate);write(dest,candidate);print('SMART MAP: verified bundled boundary',len(candidate['features']));return
            candidate=restore_boundary(targethash)
            if candidate is not None:
                write(cache,candidate);write(dest,candidate);print('SMART MAP: verified immutable backup',len(candidate['features']));return
            raw=download(SOURCE,60*1024*1024)
        if len(raw)>60*1024*1024:raise ValueError('boundary source too large')
        result=build(raw,targets);result['targetHash']=targethash;write(cache,result);write(dest,result)
        print('SMART MAP: ready',len(result['features']),'regions')
    except Exception as e:
        # Drawing layer failure must not erase transactions or stop publication.
        write(dest,no_data());print('::warning::SMART MAP 경계 준비 실패 ('+type(e).__name__+') — 기존 대표 위치 지도 유지')
if __name__=='__main__':main()

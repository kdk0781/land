"""Independent location snapshots. No modification of transaction data."""
import location_hira as H
import argparse, csv, datetime, hashlib, io, json, math, os, re, shutil, tempfile, time
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.parse import urlencode, urlparse, quote

KINDS=('apartments','rail','bus','school','zones','life','medical','park')
ID=re.compile(r'^[0-9a-f]{24}$')
MAX=24*1024*1024
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def require(x, msg):
    if not x: raise ValueError(msg)
def dump(p,x):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False),encoding='utf-8')
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def coords(lat,lon):
    a,b=float(lat),float(lon)
    require(32.8<=a<=39 and 124<=b<=132,'좌표 범위 오류')
    return a,b
def tile(a,b): return f'{math.floor(a*10)}_{math.floor(b*10)}'
def pick(r,*keys): return next((str(r[k]).strip() for k in keys if k in r and r[k] is not None and str(r[k]).strip()),'')
def norm(s): return re.sub(r'\s+','',str(s)).casefold()
def download(url):
    require(urlparse(url).scheme=='https' and urlparse(url).hostname,'HTTPS URL 필요')
    for i in range(3):
        try:
            with urlopen(Request(url,headers={'User-Agent':'RealDash-Location/3.7'}),timeout=45) as f:
                require(urlparse(f.url).scheme=='https','HTTPS 리디렉션 필요')
                b=f.read(280*1024*1024+1)
                require(len(b)<=280*1024*1024,'원본 크기 한도')
                return b
        except Exception:
            if i==2: raise ValueError('원본 다운로드 실패')
            time.sleep(2**i)
def csvrows(raw):
    for enc in ('utf-8-sig','cp949'):
        try: return list(csv.DictReader(io.StringIO(raw.decode(enc))))
        except UnicodeDecodeError: pass
    raise ValueError('CSV 인코딩 오류')
def catalogs(p):
    entries=read(p)['entries']
    return {e[0]:e for e in entries}
def file_records(folder,kind):
    return [r for p in sorted((folder/kind).glob('*.json')) for r in read(p)]
def manifest(folder):
    if not (folder/'manifest.json').exists(): return {'schema':1,'sources':{}}
    m=read(folder/'manifest.json')
    require(m.get('schema')==1 and isinstance(m.get('sources'),dict),'manifest 오류')
    return m
def validate_kind(folder,k,s):
    require(k in KINDS and isinstance(s.get('files'),dict),'source 오류')
    require(type(s.get('count')) is int and s['count']>0 and s['files'],'빈 소스')
    seen=set()
    for name,meta in s['files'].items():
        require(re.fullmatch(r'(?:[0-9a-f]{2}|[0-9]{3}_[0-9]{4})\.json',name),'경로 오류')
        raw=(folder/k/name).read_bytes()
        require(0<len(raw)<=MAX and len(raw)==meta['bytes'] and hashlib.sha256(raw).hexdigest()==meta['sha256'],'파일 검증 실패')
        rows=json.loads(raw);require(isinstance(rows,list) and len(rows)==meta['rows'],'행 검증 실패')
        for r in rows:
            require(isinstance(r['id'],str) and isinstance(r['name'],str) and bool(r['name']),'행 형식 오류')
            if k=='zones': zone_tiles(r['geometry'])
            else:
                a,b=coords(r['lat'],r['lon'])
                require(name==(r['id'][:2] if k=='apartments' else tile(a,b))+'.json','분할 오류')
                if k=='apartments': require(ID.fullmatch(r['id']) and r.get('address'),'단지 매칭 오류')
            if k=='medical':require(ID.fullmatch(r['id']) and r['id'] not in seen,'의료기관 ID 중복 또는 형식 오류')
            seen.add(r['id'])
    require(len(seen)==s['count'],'고유 건수 오류')
    if k=='medical' and 'unlocatedInstitutions' in s:
        unlocated=s['unlocatedInstitutions'];ids=set()
        require(isinstance(unlocated,list) and 0<len(unlocated)<=100,'미확인 좌표 목록 오류')
        for r in unlocated:
            require(set(r)=={'id','name','extra','reason'} and ID.fullmatch(r['id']) and isinstance(r['name'],str) and isinstance(r['extra'],str) and r['reason']=='coordinates-unavailable','미확인 기관 형식 오류')
            require(r['id'] not in seen and r['id'] not in ids,'미확인 기관 중복');ids.add(r['id'])
        require(s.get('identityVerifiedRecords')==len(seen)+len(ids) and s.get('rejected')==len(ids),'전국 기관 건수 불일치')
def zone_tiles(g):
    require(g['type'] in ('Polygon','MultiPolygon'),'폴리곤 필요')
    polygons=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
    out=set()
    for poly in polygons:
        require(bool(poly),'빈 경계')
        for ring in poly:
            require(len(ring)>=4 and ring[0]==ring[-1],'닫힌 경계 필요')
            for p in ring: coords(p[1],p[0])
        x=[p[0] for p in poly[0]]; y=[p[1] for p in poly[0]]
        for a in range(math.floor(min(y)*10),math.floor(max(y)*10)+1):
            for b in range(math.floor(min(x)*10),math.floor(max(x)*10)+1): out.add(f'{a}_{b}')
    return out
def normalize(k,raw,cat):
    if k=='zones':
        d=json.loads(raw); require(d.get('type')=='FeatureCollection' and not d.get('crs'),'EPSG:4326 GeoJSON 필요')
        out=[]
        for f in d['features']:
            p=f['properties'];name=pick(p,'name','학교명','학구명','통학구역명')
            require(name,'학구명 필요'); g=f['geometry'];zone_tiles(g)
            key=hashlib.sha256(json.dumps([name,g],sort_keys=True).encode()).hexdigest()[:24]
            out.append({'id':key,'name':name,'geometry':g,'extra':pick(p,'extra','학교급','기준일')})
        return out,0
    rows=csvrows(raw);out=[];rejected=0
    addr={}
    if k=='apartments':
        for e in cat.values(): addr.setdefault(tuple(norm(v) for v in e[1:6]),[]).append(e)
    for r in rows:
        try:
            a,b=coords(pick(r,'lat','위도','Y','y','wgs84위도'),pick(r,'lon','경도','X','x','wgs84경도'))
            if k=='apartments':
                key=tuple(norm(pick(r,*ks)) for ks in [('sido','시도'),('gu','시군구'),('dong','읍면동','법정동'),('name','단지명'),('address','지번')])
                e=cat.get(pick(r,'id')) if pick(r,'id') else (addr[key][0] if len(addr.get(key,[]))==1 else None)
                require(e and e[5] and all(key) and key==tuple(norm(v) for v in e[1:6]),'단지 주소 불일치')
                out.append(dict(id=e[0],name=e[4],address=' '.join(e[1:4]+[e[5]]),lat=a,lon=b,extra='제공 좌표·주소 일치'))
            else:
                name=pick(r,'name','역사명','역명','정류소명','정류장명','학교명','상호명','요양기관명','공원명')
                require(name,'시설명 없음')
                extra=pick(r,'extra','노선명','학교급구분','상권업종소분류명','종별코드명','공원구분')
                key=hashlib.sha256(json.dumps([name,a,b,extra],ensure_ascii=False).encode()).hexdigest()[:24]
                out.append(dict(id=key,name=name,lat=a,lon=b,extra=extra))
        except (ValueError,KeyError,TypeError): rejected+=1
    return out,rejected
def geocode(cat,existing,budget):
    key=os.environ.get('VWORLD_API_KEY','')
    if not key or os.environ.get('LOCATION_GEOCODE_ALLOWED')!='true': return existing,0,0
    rows={r['id']:r for r in existing if r['id'] in cat and r['address']==' '.join(cat[r['id']][1:4]+[cat[r['id']][5]])}
    attempted=failed=0
    # Rotate by day so persistently unmatched addresses do not block later ones.
    pending=sorted(e for e in cat.values() if e[5] and e[0] not in rows)
    if pending:
        offset=(datetime.date.today().toordinal()*budget)%len(pending)
        pending=pending[offset:]+pending[:offset]
    for e in pending[:budget]:
        attempted+=1;address=' '.join(e[1:4]+[e[5]])
        try:
            params={'service':'address','request':'getCoord','version':'2.0','crs':'EPSG:4326','address':address,'type':'PARCEL','format':'json','key':key}
            data=json.loads(download('https://api.vworld.kr/req/address?'+urlencode(params)))['response']
            require(data['status']=='OK','주소 조회 실패')
            p=data['result']['point']; a,b=coords(p['y'],p['x'])
            rows[e[0]]=dict(id=e[0],name=e[4],lat=a,lon=b,address=address,extra='VWorld 지번 대표점 (출입구 아님)')
        except Exception: failed+=1
        time.sleep(.15)
        if attempted>=5 and failed==attempted: break
    return list(rows.values()),attempted,failed
def save_kind(root,k,rows,source,rejected,extra):
    unique={}
    for r in rows:
        if r['id'] in unique: require(r==unique[r['id']],'동일 ID 좌표 충돌')
        unique[r['id']]=r
    require(unique,'유효 행 없음')
    parts={}
    for r in unique.values():
        keys=zone_tiles(r['geometry']) if k=='zones' else [r['id'][:2] if k=='apartments' else tile(r['lat'],r['lon'])]
        for t in keys: parts.setdefault(t,[]).append(r)
    d=root/k;d.mkdir(parents=True,exist_ok=True);files={}
    for t,rs in parts.items():
        p=d/(t+'.json');dump(p,rs);raw=p.read_bytes()
        files[p.name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'rows':len(rs)}
    s={'count':len(unique),'source':source,'updatedAt':now(),'rejected':rejected,'files':files,**extra}
    validate_kind(root,k,s); return s
def stage(source,out):
    out.mkdir(parents=True,exist_ok=True)
    try: m=manifest(source)
    except Exception: m={'schema':1,'sources':{},'state':'invalid'}
    clean={'schema':1,'sources':{},'attemptedAt':m.get('attemptedAt'),'status':m.get('status',{}),'catalogCount':m.get('catalogCount'),'diagnostics':m.get('diagnostics',{})}
    for k in KINDS:
        s=m['sources'].get(k)
        if not s: continue
        try:
            validate_kind(source,k,s)
            shutil.copytree(source/k,out/k,dirs_exist_ok=True)
            clean['sources'][k]=s
        except Exception: clean['status'][k]='invalid'
    dump(out/'manifest.json',clean)
    return clean
def build(root,inputs,config,cat,budget,checkpoint=None,medical_pages=200,medical_seconds=1500):
    conf=read(config) if config.exists() else {}; root.mkdir(parents=True,exist_ok=True)
    checkpoint=Path(checkpoint) if checkpoint is not None else root.parent/'location-checkpoint'
    with tempfile.TemporaryDirectory(dir=root.parent) as td:
        t=Path(td); prior=stage(root,t/'prior'); work=t/'new';work.mkdir()
        result={'schema':1,'sources':{},'status':{},'attemptedAt':now(),'catalogCount':len(cat),'diagnostics':{}};consume_medical=False
        for k in KINDS:
            old=prior['sources'].get(k); entry=conf.get(k,{}); api=False
            try:
                p=inputs/(k+('.geojson' if k=='zones' else '.csv'))
                url=entry.get('url','');api=k=='medical' and entry.get('api')=='hira';rows=[];rejected=0;source='';extra={};diag={};verified_partial=False
                if p.exists() or url or api:
                    if entry.get('allowPublish') is not True:
                        if api:raise H.HiraError('publish-disabled')
                        raise ValueError('공개 허용 설정 필요')
                    if api and not p.exists():
                        rows,rejected,diag=H.collect(checkpoint,entry,max_pages=medical_pages,max_seconds=medical_seconds)
                        result['diagnostics'][k]=diag
                    else:
                        raw=p.read_bytes() if p.exists() else download(url.replace('{serviceKey}',quote(os.environ.get('LOCATION_DATA_KEY',''),safe='')))
                        rows,rejected=normalize(k,raw,cat)
                    source=str(entry.get('source',k))[:120]
                    # An independently verified complete institution roster
                    # can keep missing coordinates separately. This never
                    # relaxes normal CSV, region or nationwide ID validation.
                    unlocated=diag.get('unlocatedInstitutions',[])
                    verified_partial=bool(api and not p.exists() and diag.get('coordinatePartialAllowed') is True and diag.get('nationalIdentityMatch') is True and diag.get('nationalCoverageComplete') is True and diag.get('checkpointOnly') is False and all(diag.get(k)==0 for k in ('missingRecords','unexpectedRecords','duplicateRecords')) and 0<rejected<=100 and len(unlocated)==rejected and len(rows)+rejected==diag.get('expectedRecords') and rejected/(len(rows)+rejected)<=.005)
                    require(rows and (verified_partial or rejected/(len(rows)+rejected)<=min(.05,max(0,float(entry.get('maxRejectedFraction',0))))),'누락 또는 잘못된 행: 정규화 원본 확인')
                    if verified_partial:
                        extra.update(unlocatedInstitutions=unlocated,identityVerifiedRecords=diag['expectedRecords'])
                    if k=='apartments' and old:
                        merged={r['id']:r for r in file_records(t/'prior',k) if r['id'] in cat and r['address']==' '.join(cat[r['id']][1:4]+[cat[r['id']][5]])}
                        merged.update({r['id']:r for r in rows});rows=list(merged.values())
                elif k=='apartments' and old:
                    rows=file_records(t/'prior',k);source=old['source']
                if k=='apartments':
                    rows,attempted,failed=geocode(cat,rows,budget)
                    extra={'attempted':attempted,'failed':failed,'pending':len(cat)-len({r['id'] for r in rows})}
                    if attempted: source=source+' / VWorld' if source and 'VWorld' not in source else source or 'VWorld'
                if not (p.exists() or url or api or (k=='apartments' and extra.get('attempted'))):
                    raise LookupError('not-configured')
                extra['nationwideDeclared']=entry.get('nationwide') is True and rejected==0 if k!='apartments' else False
                s=save_kind(work,k,rows,source,rejected,extra)
                if old and s['count']<old['count']*.95 and not entry.get('allowShrink'):
                    if api:raise H.HiraError('shrink',progress=result['diagnostics'].get(k,{}))
                    raise ValueError('급감 감지')
                result['sources'][k]=s;result['status'][k]='partial' if extra.get('failed') or extra.get('pending') or rejected else 'ok'
                if api and not p.exists() and not rejected and not diag.get('indirectCoverageRegions'): consume_medical=True
            except Exception as e:
                if (work/k).exists(): shutil.rmtree(work/k)
                result['sources'].pop(k,None)
                if old:
                    shutil.copytree(t/'prior'/k,work/k);result['sources'][k]=old
                result['status'][k]='cached' if old else ('not-configured' if isinstance(e,LookupError) else 'in-progress' if isinstance(e,H.HiraError) and e.code in ('budget','regional-incomplete','targeted-wait') else 'failed')
                if api:
                    diag=e.diagnostic() if isinstance(e,H.HiraError) else H.HiraError('internal').diagnostic()
                    previous=prior.get('diagnostics',{}).get(k,{})
                    if not any(x in diag for x in ('collectedRecords','regionalRecords')) and previous.get('collectedRecords'):
                        diag['lastReportedRecords']=previous['collectedRecords']
                        diag['lastReportedExpectedRecords']=previous.get('expectedRecords')
                        diag['lastReportedPages']=previous.get('completedPages')
                    result['diagnostics'][k]=diag
                    print('HIRA diagnostic '+json.dumps(diag,ensure_ascii=False),flush=True)
            print(k,result['status'][k],result['sources'].get(k,{}).get('count',0))
        dump(work/'manifest.json',result)
        # Commit only validated snapshots; previous Git state and workflow artifact are recovery checkpoints.
        for k in KINDS:
            if (root/k).exists(): shutil.rmtree(root/k)
            if (work/k).exists(): shutil.move(work/k,root/k)
        os.replace(work/'manifest.json',root/'manifest.json')
        if consume_medical:
            try:H.consumed(checkpoint)
            except OSError:print('HIRA checkpoint completion marker unavailable; snapshot preserved',flush=True)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['build','stage','verify','restore','check-api','report']);p.add_argument('--root',default='location-data');p.add_argument('--output',default='_site/location-data');p.add_argument('--inputs',default='location-input');p.add_argument('--config',default='location-sources.json');p.add_argument('--catalog',default='_site/apt-index/catalog.json');p.add_argument('--budget',type=int,default=100);p.add_argument('--checkpoint',default='location-checkpoint');p.add_argument('--medical-pages',type=int,default=200);p.add_argument('--medical-seconds',type=int,default=1500);a=p.parse_args()
    root=Path(a.root)
    if a.mode=='build': build(root,Path(a.inputs),Path(a.config),catalogs(Path(a.catalog)),max(0,min(500,a.budget)),Path(a.checkpoint),max(1,min(1500,a.medical_pages)),max(30,min(2400,a.medical_seconds)))
    elif a.mode=='check-api':
        d=H.check();print('HIRA preflight '+json.dumps(d,ensure_ascii=False),flush=True)
        raise SystemExit(0 if d['code']=='ok' else 2)
    elif a.mode=='report':
        m=manifest(root);d=m.get('diagnostics',{}).get('medical',{});conf=read(Path(a.config)) if Path(a.config).exists() else {}
        print('LOCATION GUARD: '+json.dumps({'status':m.get('status',{}),'medical':d},ensure_ascii=False),flush=True)
        if d.get('nationalCoverageComplete') and d.get('indirectCoverageRegions'):
            print('::warning::전국 기관 ID 검증 완료. 일부 지역 API 직접 응답은 확인되지 않았습니다.',flush=True)
        if d.get('nationalCoverageComplete') and d.get('coordinateUnresolved'):
            print('::warning::전국 기관 ID 검증 완료. 좌표 미확인 기관은 지도 분석에서 분리했습니다.',flush=True)
        if conf.get('medical',{}).get('api')=='hira' and (m.get('status',{}).get('medical') not in ('ok','partial') or d.get('code') not in (None,'ok')):
            raise SystemExit(2)
    elif a.mode=='stage': stage(root,Path(a.output))
    elif a.mode=='restore':
        backup=Path(a.inputs);m=manifest(backup);old=manifest(root)
        if (m.get('attemptedAt') or '')>(old.get('attemptedAt') or '') and m['sources']:
            for k,v in m['sources'].items(): validate_kind(backup,k,v)
            # A newer artifact can restore missing or older categories only.
            with tempfile.TemporaryDirectory(dir=root.parent) as td:
                t=Path(td);current=stage(root,t);current['catalogCount']=m.get('catalogCount')
                for k,v in m['sources'].items():
                    if v.get('updatedAt','')>current['sources'].get(k,{}).get('updatedAt',''):
                        if (t/k).exists(): shutil.rmtree(t/k)
                        shutil.copytree(backup/k,t/k);current['sources'][k]=v;current['status'][k]='cached'
                current['attemptedAt']=m['attemptedAt'];dump(t/'manifest.json',current)
                root.mkdir(exist_ok=True)
                for k in KINDS:
                    if (t/k).exists():
                        if (root/k).exists(): shutil.rmtree(root/k)
                        shutil.copytree(t/k,root/k)
                os.replace(t/'manifest.json',root/'manifest.json')
            print('Validated previous artifact restored')
    else:
        m=manifest(root)
        for k,s in m['sources'].items(): validate_kind(root,k,s)
        print('LOCATION snapshot verified:',len(m['sources']),'/ 8 types; missing types are not verified')
        if not m['sources']: print('LOCATION GUARD: no configured snapshots yet')

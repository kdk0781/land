"""RealDash DEPLOY GUARD: seal a verified Pages artifact, probe its public bytes.
No writes to repository snapshots, no API collection, no Pages settings mutations.
"""
import argparse
import concurrent.futures
from collections import Counter
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = '3.1'
MARKER = 'deploy_status.json'
CATALOG = 'apt-index/catalog.json'
from build_market_index import MARKET, validate as validate_market
from build_match_index import MATCH, build as build_match, validate as validate_match
from build_region_index import DIRECTORY, REGION, build as build_regions, validate as validate_regions
from build_smart_boundary import PATH as BOUNDARY, validate as validate_boundary, no_data, write as write_boundary
REQUIRED = (
    'index.html', '404.html', 'manifest.json', 'js/apt.html', 'js/my.html',
    'js/signal.html', 'js/lab.html', 'js/apt-core.js', 'js/apt-ui.js',
    'js/my-core.js', 'js/my-ui.js', 'js/suite.js', 'js/signal-core.js',
    'js/signal-ui.js', 'js/lab-core.js', 'js/lab-ui.js', 'js/script.js',
    'js/lab-bridge.js', 'js/deploy-guard-ui.js', 'js/index-recovery.js', 'css/suite.css',
    'css/apt.css', 'css/my.css', 'css/signal.css', 'css/lab.css',
    'css/style.css', 'css/lab-bridge.css', 'js/market-intel-core.js',
    'js/market-intel-ui.js', 'css/market-intel.css',
    'js/map.html', 'js/map-core.js', 'js/map-ui.js', 'css/map-intel.css',
    'js/smart-map-core.js', 'js/smart-map-ui.js', 'js/smart-map-config.js', 'css/smart-map.css',
    'js/deal-core.js', 'js/deal-ui.js', 'css/deal.css',
    'js/alert-core.js', 'js/alert-ui.js', 'css/alert.css', 'js/region-index.js',
    'js/match.html', 'js/match-core.js', 'js/match-ui.js', 'css/match.css',
    'js/new-month-guard.js', 'css/new-month-guard.css', 'js/location.html', 'js/location-core.js', 'js/location-ui.js', 'css/location.css', 'location-data/manifest.json',
    'js/consult.html', 'js/consult-core.js', 'js/consult-ui.js', 'css/consult.css',
)
ICONS = ('ico/favicon.ico', 'ico/favicon-32.png', 'ico/apple-touch-icon.png')
HEX = re.compile(r'[0-9a-f]{64}')
ID = re.compile(r'[0-9a-f]{24}')
BUCKET = re.compile(r'[0-9a-f]{3}')
SHARD = re.compile(r'apt-index/detail-([0-9a-f]{3})-([0-9a-f]{16})\.json')
MAX_BYTES = 32 * 1024 * 1024

def require(condition, message):
    if not condition:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def decode(raw):
    return json.loads(raw.decode('utf-8'))

def record(raw):
    return {'sha256': digest(raw), 'bytes': len(raw)}

def bucket(id_):
    return f'{int(id_[:3],16)//4:03x}'

def local(root, path):
    p = root / path
    require(p.is_file(), f'파일 누락: {path}')
    data = p.read_bytes()
    require(0 < len(data) <= MAX_BYTES, f'파일 크기 오류: {path}')
    return data

AUDIT_FIELDS=('salesInput','salesIndexed','salesExcluded','rentInput','rentIndexed','rentExcluded','rentExcludedGroups')
REASONS={'not_numeric','not_finite','non_positive','out_of_range','rounding_out_of_range'}

def sanitizer_audit(c):
    a=c.get('sanitization')
    require(isinstance(a,dict) and a.get('schema')==1 and isinstance(a.get('months'),list),'면적 검증 보고서 없음')
    rows=a['months']; total=a.get('totals')
    require(all(isinstance(m,dict) for m in rows) and [m.get('month') for m in rows]==[m[0] for m in c['months']],'면적 보고서 계약월 불일치')
    for m in rows:
        require(all(type(m.get(k)) is int and m[k]>=0 for k in AUDIT_FIELDS),'면적 검증 건수 오류')
        require(m['salesInput']==m['salesIndexed']+m['salesExcluded'] and m['rentInput']==m['rentIndexed']+m['rentExcluded'] and m['rentExcludedGroups']<=m['rentExcluded'],'면적 검증 건수 합계 오류')
        for name,count in (('saleReasons','salesExcluded'),('rentReasons','rentExcluded')):
            v=m.get(name)
            require(isinstance(v,dict) and set(v)<=REASONS and all(type(n) is int and n>0 for n in v.values()) and sum(v.values())==m[count],'면적 제외 사유 합계 오류')
    require(isinstance(total,dict) and all(type(total.get(k)) is int and total[k]==sum(m[k] for m in rows) for k in AUDIT_FIELDS),'면적 검증 전체 건수 오류')
    require(total['salesIndexed']==sum(e[6] for e in c['entries']) and total['rentIndexed']==sum(e[7] for e in c['entries']),'면적 검증 인덱스 건수 불일치')
    return rows

def catalog_structure(c):
    require(isinstance(c,dict) and c.get('schema') == 1, 'catalog schema 오류')
    entries, paths, months = c.get('entries'), c.get('buckets'), c.get('months')
    require(isinstance(entries,list) and 0 < len(entries) == c.get('total'), 'catalog 단지 수 오류')
    require(isinstance(paths,dict) and 0 < len(paths) <= 1024, 'catalog 상세 경로 오류')
    require(isinstance(months,list) and months, 'catalog 계약월 없음')
    for m in months:
        require(isinstance(m,list) and len(m)==5 and type(m[0]) is int and 1<=m[0]%100<=12 and isinstance(m[1],str) and type(m[2]) is bool and type(m[3]) is bool and isinstance(m[4],str) and re.fullmatch(r'[0-9a-f]{16}',m[4]), 'catalog 계약월 형식 오류')
    require([m[0] for m in months]==sorted({m[0] for m in months}),'catalog 계약월 중복/정렬 오류')
    groups={}
    seen=set()
    for e in entries:
        require(isinstance(e,list) and len(e)==9 and isinstance(e[0],str) and ID.fullmatch(e[0]) and e[0] not in seen, 'catalog 단지 식별자 오류')
        require(all(isinstance(e[j],str) for j in range(1,6)) and all(type(e[j]) is int and e[j]>=0 for j in (6,7)), 'catalog 단지 항목 오류')
        require(isinstance(e[8],list) and e[8] and all(type(x) in (float,int) and 0<x<10000 for x in e[8]),'catalog 면적 오류')
        seen.add(e[0]); groups.setdefault(bucket(e[0]),{})[e[0]]=e
    require(set(paths)==set(groups),'catalog 상세 묶음 범위 불일치')
    for b,f in paths.items():
        require(isinstance(b,str) and BUCKET.fullmatch(b) and isinstance(f,str), '상세 경로 오류')
        match=SHARD.fullmatch('apt-index/'+f)
        require(match and match[1]==b,'상세 경로 오류')
    sanitizer_audit(c)
    return groups

def verify_shard(raw, path, group):
    match=SHARD.fullmatch(path)
    require(match and digest(raw)[:16]==match[2],f'상세 해시 불일치: {path}')
    v=decode(raw); u=v.get('units') if isinstance(v,dict) else None
    require(isinstance(u,dict) and v.get('schema')==1 and set(u)==set(group),f'상세 단지 ID 불일치: {path}')
    counts=Counter()
    for id_,e in group.items():
        d=u[id_]
        require(isinstance(d,dict) and isinstance(d.get('sales'),list) and isinstance(d.get('rents'),list),f'상세 형식 오류: {path}')
        sales,rents=d['sales'],d['rents']
        require(all(isinstance(r,list) and len(r)==7 and type(r[5]) is int and r[5] in (0,1,2) for r in sales) and all(isinstance(r,list) and len(r)==4 and type(r[3]) is int and r[3]>0 for r in rents),f'상세 거래 형식 오류: {path}')
        require(len(sales)==e[6] and sum(r[3] for r in rents)==e[7] and {r[2] for r in sales}|{r[1] for r in rents}==set(e[8]),f'상세 건수/면적 불일치: {path}')
        require(all(type(r[0]) is int and type(r[2]) in (float,int) and 0<r[2]<10000 for r in sales) and all(type(r[0]) is int and type(r[1]) in (float,int) and 0<r[1]<10000 for r in rents),f'상세 면적/계약월 오류: {path}')
        for r in sales:
            counts[(r[0],'sales')]+=1
            if r[5]==0:counts[(r[0],'normal')]+=1
        for r in rents:counts[(r[0],'rent')]+=r[3]
    return counts

def manifest_months(c,m):
    expected=[[x['month'],x['source'],x['hash']] for x in sorted(m['months'],key=lambda x:x['month'])]
    require([[x[0],x[1],x[4]] for x in c['months']]==expected,'manifest와 catalog 계약월/해시 불일치')
    counts={x['month']:x.get('count') for x in m['months']}
    require(all(counts[x['month']]==x['salesInput'] for x in c['sanitization']['months']),'원본 매매 건수와 면적 보고서 불일치')
    for cm,mm in zip(c['months'],sorted(m['months'],key=lambda x:x['month'])):
        cov=mm.get('coverage') or {};integ=mm.get('integrity') or {};n=cov.get('expected')
        trade=bool(n and cov.get('fresh')==n and not cov.get('failed') and integ.get('expected')==n and integ.get('tradeVerified')==n)
        rent=bool(n and cov.get('rentFresh')==n and not cov.get('rentFailed') and integ.get('expected')==n and integ.get('rentVerified')==n)
        require(cm[2:4]==[trade,rent],'manifest와 catalog 검증 상태 불일치')

def sample_shards(paths, seed, n=8):
    return sorted(paths,key=lambda p:digest((seed+'|'+p).encode()))[:n]

def seal(root, commit, run_id, attempt):
    require(re.fullmatch(r'[0-9a-f]{40}',commit) and re.fullmatch(r'[0-9]+',run_id) and re.fullmatch(r'[0-9]+',attempt),'배포 식별자 오류')
    files={p:record(local(root,p)) for p in REQUIRED}
    if not (root/BOUNDARY).exists(): write_boundary(root/BOUNDARY,no_data())
    br=local(root,BOUNDARY); validate_boundary(decode(br)); files[BOUNDARY]=record(br)
    for p in ICONS:
        if (root/p).is_file(): files[p]=record(local(root,p))
    raw=local(root,CATALOG); c=decode(raw); groups=catalog_structure(c)
    manifest_months(c,decode(local(root,'manifest.json')))
    files[CATALOG]=record(raw)
    mr=local(root,MARKET);market=validate_market(decode(mr),c,files['manifest.json']['sha256'],files[CATALOG]['sha256']);files[MARKET]=record(mr)
    shards={}; counts=Counter()
    for b,f in c['buckets'].items():
        p='apt-index/'+f; raw=local(root,p); counts.update(verify_shard(raw,p,groups[b])); shards[p]=record(raw)
    expected=Counter()
    for m in c['sanitization']['months']:
        if m['salesIndexed']:expected[(m['month'],'sales')]=m['salesIndexed']
        if m['rentIndexed']:expected[(m['month'],'rent')]=m['rentIndexed']
    for item in next(r[2] for r in market['regions'] if r[:2]==['','']):
        if item[2][0]:expected[(item[0],'normal')]=item[2][0]
    require(counts==expected,'월별 분석 건수와 상세 파일 불일치')
    require(set(shards)=={'apt-index/'+p.name for p in (root/'apt-index').glob('detail-*.json')},'사용되지 않는 상세 파일 존재')
    match_data=build_match(root,c,files[CATALOG]['sha256'],files['manifest.json']['sha256'])
    files[MATCH]=record(local(root,MATCH))
    for path in build_regions(root,c,match_data):files[path]=record(local(root,path))
    marker={'schema':1,'version':VERSION,'state':'artifact-verified',
        'sourceCommit':commit,'runId':run_id,'attempt':attempt,
        'builtAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'total':c['total'],'months':[c['months'][0][0],c['months'][-1][0]],
        'shardCount':len(shards),'sanitization':c['sanitization']['totals'],'files':files,'shards':shards}
    out=json.dumps(marker,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()
    temp=root/(MARKER+'.tmp');temp.write_bytes(out);temp.replace(root/MARKER)
    print(f'배포 전 전체 검사 PASS: {c["total"]:,} 단지 / {len(shards):,} 상세 파일 / {len(files)} 필수 파일')
    return digest(out)

def marker_structure(m):
    require(isinstance(m,dict) and m.get('schema')==1 and m.get('version')==VERSION and m.get('state')=='artifact-verified','DEPLOY GUARD 배포 식별 파일 오류 또는 이전 배포')
    require(isinstance(m.get('sourceCommit'),str) and re.fullmatch(r'[0-9a-f]{40}',m['sourceCommit']),'배포 커밋 오류')
    require(isinstance(m.get('runId'),str) and m['runId'].isdigit() and isinstance(m.get('attempt'),str) and m['attempt'].isdigit(),'배포 실행번호 오류')
    files, shards=m.get('files'),m.get('shards')
    require(isinstance(files,dict) and set(REQUIRED+(CATALOG,MARKET,MATCH,BOUNDARY,DIRECTORY))<=set(files) and all(p in REQUIRED+(CATALOG,MARKET,MATCH,BOUNDARY,DIRECTORY)+ICONS or REGION.fullmatch(p) for p in files),'필수 공개 파일 목록 오류')
    require(isinstance(shards,dict) and 0<len(shards)==m.get('shardCount')<=1024 and all(SHARD.fullmatch(p) for p in shards),'상세 공개 파일 목록 오류')
    for p,r in {**files,**shards}.items():
        require(isinstance(r,dict) and isinstance(r.get('sha256'),str) and HEX.fullmatch(r['sha256']) and type(r.get('bytes')) is int and 0<r['bytes']<=MAX_BYTES,f'배포 파일 해시 형식 오류: {p}')
        if p in shards: require(r['sha256'][:16]==SHARD.fullmatch(p)[2],f'상세 해시 참조 오류: {p}')
    require(type(m.get('total')) is int and m['total']>0,'배포 단지 수 오류')
    a=m.get('sanitization')
    require(isinstance(a,dict) and all(type(a.get(k)) is int and a[k]>=0 for k in AUDIT_FIELDS),'배포 면적 보고서 오류')
    return m

def validate_base(base):
    parts=urllib.parse.urlsplit(base)
    require(parts.scheme=='https' and parts.hostname and not parts.username and not parts.password and not parts.query and not parts.fragment,'공개 Pages URL은 HTTPS여야 합니다.')
    return base.rstrip('/')+'/'

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def downloader(base):
    base=validate_base(base)
    opener=urllib.request.build_opener(NoRedirect())
    def get(path):
        url=base+path+'?rdguard='+str(time.time_ns())
        req=urllib.request.Request(url,headers={'Cache-Control':'no-cache','Pragma':'no-cache','Accept-Encoding':'identity','User-Agent':'RealDash-Deploy-Guard/3.1'})
        try:
            with opener.open(req,timeout=20) as r:
                require(r.status==200,f'HTTP {r.status}: {path}')
                raw=r.read(MAX_BYTES+1)
                require(0<len(raw)<=MAX_BYTES,f'공개 파일 크기 오류: {path}')
                return raw
        except urllib.error.HTTPError as e:
            raise ValueError(f'HTTP {e.code}: {path}') from None
        except (urllib.error.URLError,TimeoutError,OSError) as e:
            raise ValueError(f'공개 파일 연결 오류: {path} ({type(e).__name__})') from None
    return get

def check(get, expected=None, repo=None, sample=8, seed=''):
    marker= get(MARKER)
    if expected is not None: require(HEX.fullmatch(expected) and digest(marker)==expected,'현재 실행과 공개 배포 식별 파일 불일치 (다른 배포 또는 전파 지연)')
    m=marker_structure(decode(marker)); files=m['files']; shards=m['shards']
    if repo:
        for p in files:
            if p in (CATALOG,MARKET,MATCH,BOUNDARY,DIRECTORY) or REGION.fullmatch(p): continue
            require(record(local(repo,p))==files[p],f'최신 저장소 파일과 공개 배포 불일치: {p}')
        for p in ICONS:
            require((repo/p).is_file()==(p in files),f'최신 저장소 ico 상태 불일치: {p}')
    def verified(p,r):
        raw=get(p); require(record(raw)==r,f'공개 파일 해시/크기 불일치: {p}'); return raw
    catalog=decode(verified(CATALOG,files[CATALOG])); groups=catalog_structure(catalog)
    require(catalog['sanitization']['totals']==m['sanitization'],'공개 면적 보고서 불일치')
    require(catalog['total']==m['total'] and [catalog['months'][0][0],catalog['months'][-1][0]]==m.get('months'),'공개 catalog 단지/계약월 불일치')
    require({'apt-index/'+v for v in catalog['buckets'].values()}==set(shards),'공개 상세 파일 목록 불일치')
    manifest_months(catalog,decode(verified('manifest.json',files['manifest.json'])))
    validate_market(decode(verified(MARKET,files[MARKET])),catalog,files['manifest.json']['sha256'],files[CATALOG]['sha256'])
    match_data=validate_match(decode(verified(MATCH,files[MATCH])),catalog,files[CATALOG]['sha256'],files['manifest.json']['sha256'])
    directory=decode(verified(DIRECTORY,files[DIRECTORY]))
    region_paths=[p for p in files if REGION.fullmatch(p)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        regional=dict(zip(region_paths,pool.map(lambda p:verified(p,files[p]),region_paths)))
    validate_regions(directory,regional.__getitem__,catalog,match_data)
    require({r['path'] for r in directory['regions']}=={p for p in files if REGION.fullmatch(p)},'지역 파일 목록 불일치')
    validate_boundary(decode(verified(BOUNDARY,files[BOUNDARY])))
    chosen=sample_shards(shards,seed or m['sourceCommit'],sample)
    def check_one(p):
        raw=verified(p,files[p] if p in files else shards[p])
        if p in shards: verify_shard(raw,p,groups[SHARD.fullmatch(p)[1]])
    paths=[p for p in files if p not in (CATALOG,MARKET,MATCH,BOUNDARY,DIRECTORY,'manifest.json') and not REGION.fullmatch(p)]+chosen
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(check_one,paths))
    # Marker must still be identical after the multi-request probe; catches concurrent overwrite.
    require(get(MARKER)==marker,'검사 도중 다른 배포가 공개되었습니다.')
    print(f'공개 검사 PASS: 실행 #{m["runId"]} / {m["total"]:,} 단지 / 상세 {len(chosen)}/{len(shards)} 표본 / 필수 파일 {len(files)}개')
    return m

def probe(base,expected=None,repo=None,attempts=1,delay=15,stable=0):
    for i in range(attempts):
        try:
            seed=str(int(time.time())//1800)
            m=check(downloader(base),expected,repo,seed=seed)
            if stable:
                print(f'후속 배포 충돌 확인을 위해 {stable}초 뒤 재검사',flush=True);time.sleep(stable)
                check(downloader(base),expected,repo,seed=seed+'-stable')
            return m
        except (ValueError,TypeError,KeyError,OSError) as e:
            print(f'공개 검사 {i+1}/{attempts} FAIL: {e}',flush=True)
            if i+1<attempts:time.sleep(delay)
    raise ValueError('공개 배포 검증 실패 — 404/파일 해시/배포 식별자 확인 필요')

def repo_urls(repo):
    require(isinstance(repo,str) and re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo),'저장소 이름 오류')
    owner,name=repo.split('/')
    require(owner not in ('.','..') and name not in ('.','..'),'저장소 이름 오류')
    pages=f'https://{owner}.github.io/' + ('' if name.lower()==owner.lower()+'.github.io' else name+'/')
    return pages,f'https://raw.githubusercontent.com/{repo}/'

def source(path,repo=None,strict=False):
    try:
        m=decode(path.read_bytes())
        require(isinstance(m,dict),'Pages 설정 확인 실패')
    except (ValueError,OSError,TypeError):
        m={}
    t=m.get('build_type')
    output('source_mode',t if t in ('legacy','workflow') else 'unknown')
    if strict and t=='legacy':raise ValueError('Pages Source가 Deploy from a branch(legacy)입니다. Settings > Pages > Source를 GitHub Actions로 변경해야 합니다. 검증 백업은 보존됩니다.')
    if t=='legacy':
        print('::warning::Pages API가 브랜치 배포(legacy)를 보고함. 인덱스 백업은 계속하며 공식 배포 결과로 최종 판단합니다.')
    elif t!='workflow':
        print('::warning::Pages API build_type 미제공. 배포 실행 및 공개 파일 응답으로 확인합니다.')
    else: print('Pages Source: GitHub Actions (workflow)')
    if m.get('html_url'):
        try:return validate_base(m['html_url'])
        except ValueError:pass
    require(repo,'Pages URL을 확인할 수 없습니다.')
    return validate_base(repo_urls(repo)[0])

def check_backup(get_release,get_commit,repo=None,sample=8):
    release=decode(get_release('release.json'))
    require(isinstance(release,dict) and release.get('schema')==1 and release.get('kind')=='realdash-index','백업 포인터 형식 오류')
    commit=release.get('commit','')
    require(isinstance(commit,str) and re.fullmatch(r'[0-9a-f]{40}',commit),'백업 커밋 오류')
    get=get_commit(commit)
    mr=get('manifest.json');cr=get(CATALOG)
    require(digest(mr)==release.get('manifestSha') and digest(cr)==release.get('catalogSha'),'백업 manifest 또는 catalog 해시 오류')
    if repo:require(mr==local(repo,'manifest.json'),'현재 저장소와 백업 manifest 불일치')
    c=decode(cr);groups=catalog_structure(c);manifest_months(c,decode(mr))
    require(c['total']==release.get('total') and len(c['buckets'])==release.get('shardCount'),'백업 단지 수 오류')
    market=get(MARKET);require(digest(market)==release.get('marketSha'),'백업 시장 인덱스 해시 오류')
    validate_market(decode(market),c,digest(mr),digest(cr))
    match=get(MATCH);require(digest(match)==release.get('matchSha'),'백업 SMART MATCH 해시 오류')
    match_data=validate_match(decode(match),c,digest(cr),digest(mr))
    assets=release.get('assets');require(isinstance(assets,dict) and DIRECTORY in assets and BOUNDARY in assets and all(p in (DIRECTORY,BOUNDARY) or REGION.fullmatch(p) for p in assets),'백업 신규 파일 목록 오류')
    def asset(p):
        raw=get(p);require(digest(raw)==assets.get(p),'백업 파일 해시 오류: '+p);return raw
    validate_boundary(decode(asset(BOUNDARY)))
    directory=decode(asset(DIRECTORY))
    regional_paths=[p for p in assets if REGION.fullmatch(p)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        regional=dict(zip(regional_paths,pool.map(asset,regional_paths)))
    validate_regions(directory,regional.__getitem__,c,match_data)
    require({r['path'] for r in directory['regions']}=={p for p in assets if REGION.fullmatch(p)},'백업 지역 파일 목록 오류')
    paths=['apt-index/'+p for p in c['buckets'].values()]
    chosen=sample_shards(paths,commit+str(int(time.time())//1800),sample)
    def test(p):verify_shard(get(p),p,groups[SHARD.fullmatch(p)[1]])
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:list(pool.map(test,chosen))
    print(f'백업 공개 검사 PASS: {c["total"]:,}개 단지 / 상세 {len(chosen)}/{len(paths)} 표본')
    return release

def probe_backup(repository,repo=None,attempts=3,delay=15):
    _,raw=repo_urls(repository)
    for i in range(attempts):
        try:return check_backup(downloader(raw+'realdash-index/'),lambda sha:downloader(raw+sha+'/'),repo)
        except (ValueError,TypeError,KeyError,OSError) as e:
            print(f'백업 공개 검사 {i+1}/{attempts} FAIL: {e}',flush=True)
            if i+1<attempts:time.sleep(delay)
    raise ValueError('백업 공개 검증 실패')

def output(key,value):
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:f.write(f'{key}={value}\n')

def summary(message):
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:f.write(f'\n### DEPLOY GUARD\n{message}\n')

def cli():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('seal');s.add_argument('--root',type=Path,required=True);s.add_argument('--commit',required=True);s.add_argument('--run-id',required=True);s.add_argument('--attempt',required=True)
    s=sub.add_parser('source');s.add_argument('--metadata',type=Path,required=True);s.add_argument('--repository');s.add_argument('--strict',action='store_true')
    s=sub.add_parser('probe');s.add_argument('--base-url',required=True);s.add_argument('--expected');s.add_argument('--repo',type=Path);s.add_argument('--attempts',type=int,default=1);s.add_argument('--delay',type=int,default=15);s.add_argument('--stable',type=int,default=0)
    s=sub.add_parser('probe-backup');s.add_argument('--repository',required=True);s.add_argument('--repo',type=Path);s.add_argument('--attempts',type=int,default=3);s.add_argument('--delay',type=int,default=15)
    a=p.parse_args()
    try:
        if a.cmd=='seal':
            h=seal(a.root,a.commit,a.run_id,a.attempt);output('marker_sha',h);output('source_sha',a.commit);summary('배포 전 필수 파일 및 전체 단지 상세 파일 검증 완료.')
        elif a.cmd=='source':output('base_url',source(a.metadata,a.repository,a.strict))
        elif a.cmd=='probe-backup':
            r=probe_backup(a.repository,a.repo,a.attempts,a.delay);summary(f'독립 백업 공개 검사 성공 · {r["total"]:,}개 단지. Pages 본 경로의 성공과는 별개.')
        else:
            m=probe(a.base_url,a.expected,a.repo,a.attempts,a.delay,a.stable)
            summary(f'공개 검사 성공 · {m["total"]:,}개 단지 · 상세 파일 {m["shardCount"]}개 중 표본 검사 · 원본 수집률과 별개.')
    except (ValueError,TypeError,KeyError,OSError) as e:
        print(f'::error::{e}');summary(f'공개/빌드 검증 실패: {e}');return 1
    return 0
if __name__=='__main__':sys.exit(cli())

"""MOLIT sale/rent collector with district-level recovery and independent monthly snapshots."""
import argparse, concurrent.futures as cf, hashlib, json, os, sys, time
from collections import defaultdict, deque
import threading
from datetime import datetime, date, timedelta, timezone
from urllib.parse import urlencode, unquote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from xml.etree import ElementTree as ET
from update_all import ROOT, DATA, write_json, validate_month, migrate_legacy, build_manifest

KST=timezone(timedelta(hours=9))
ENDPOINTS={'trade':'https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev',
           'rent':'https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent'}
WORKERS=5; PAGE_SIZE=1000
BUDGET={'trade':350,'rent':0}
CALLS={'trade':0,'rent':0}
BLOCKED={}
LOCK=threading.Lock()
def reserve(kind):
    with LOCK:
        if kind in BLOCKED: raise ApiError(BLOCKED[kind])
        if CALLS[kind]>=BUDGET[kind]:raise ApiError('이번 실행 호출량 한도 도달')
        CALLS[kind]+=1
def block(kind,msg):
    with LOCK: BLOCKED[kind]=msg
class ApiError(Exception): pass
def months_between(start,end):
    y,m=divmod(start,100)
    while y*100+m<=end:
        yield y*100+m
        m+=1
        if m==13: m=1;y+=1
def previous(ym):
    y,m=divmod(ym,100); return (y-1)*100+12 if m==1 else y*100+m-1
def districts_for(ym):
    d=json.loads((ROOT/'districts.json').read_text(encoding='utf-8'))
    if ym>=202602:
        d.pop('41590',None)
        for code in ('41591','41593','41595','41597'): d[code]=['경기도','화성시']
    if ym>=202607:
        for code in ('28110','28140','28260'): d.pop(code,None)
        for code,name in {'28125':'제물포구','28155':'영종구','28275':'서해구','28290':'검단구'}.items(): d[code]=['인천광역시',name]
    return d
def parse_page(raw):
    try:
        root=ET.fromstring(raw)
        for el in root.iter(): el.tag=el.tag.split('}')[-1]
    except ET.ParseError: raise ApiError('XML 파싱 실패') from None
    code=(root.findtext('.//resultCode') or root.findtext('.//returnReasonCode') or '').strip()
    if code not in ('00','000','0000','0'):
        if code in ('03','003'): return [],0
        raise ApiError('API resultCode='+ (code if code.isdigit() else 'unknown'))
    total=root.findtext('.//totalCount')
    if total is None or not total.strip().isdigit(): raise ApiError('totalCount 누락')
    items=[{c.tag:(c.text or '').strip() for c in item} for item in root.findall('.//item')]
    return items,int(total)
def request_page(kind,code,ym,page,key):
    url=ENDPOINTS[kind]+'?'+urlencode({'serviceKey':unquote(key),'LAWD_CD':code,'DEAL_YMD':ym,'pageNo':page,'numOfRows':PAGE_SIZE})
    for n in range(3):
        try:
            reserve(kind)
            with urlopen(Request(url,headers={'Accept':'application/xml','User-Agent':'RealDash/2.0'}),timeout=35) as res:
                return parse_page(res.read(25*1024*1024))
        except HTTPError as e:
            msg=f'HTTP {e.code}'
            if e.code in (401,403,429):
                block(kind,msg);raise ApiError(msg) from None
            if e.code==400:raise ApiError(msg) from None
        except ApiError as e:
            msg=str(e)
            if msg in ('이번 실행 호출량 한도 도달',) or kind in BLOCKED:raise ApiError(msg) from None
            if any(msg.endswith('='+c) for c in ('20','22','30','31','32','12')):
                block(kind,msg);raise ApiError(msg) from None
        except (URLError,TimeoutError,OSError): msg='네트워크 또는 타임아웃'
        if n<2: time.sleep(2**n)
    raise ApiError(msg)
def get_all(kind,code,ym,key,request=request_page):
    out=[];seen=set();page=1;expected=None
    while page<=100:
        rows,total=request(kind,code,ym,page,key)
        if expected is None: expected=total
        if total!=expected: raise ApiError('페이지 간 totalCount 변경')
        sig=hashlib.sha256(json.dumps(rows,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if rows and sig in seen: raise ApiError('반복 페이지 감지')
        seen.add(sig);out.extend(rows)
        if len(out)==total:return out
        if not rows or len(out)>total:raise ApiError('페이지 누락 또는 초과')
        page+=1
    raise ApiError('페이지 상한 초과')
def value(r,*keys,default=''):
    return next((str(r[k]).strip() for k in keys if r.get(k) is not None and str(r[k]).strip()),default)
def num(v): return float(str(v).replace(',','').strip())
def identity(r):
    return (value(r,'umdNm','법정동'),value(r,'aptNm','아파트'),value(r,'jibun','지번'),round(num(value(r,'excluUseAr','전용면적')),2))
def now_kst():return datetime.now(KST)
def stamp():return now_kst().isoformat(timespec='seconds')
def safe_error(exc):return str(exc) if isinstance(exc,ApiError) else type(exc).__name__
def rent_key(row):return (row[2],row[3],row[13],round(row[4],2))
def trade_key(row):return tuple(row[i] for i in (0,1,2,3,4,5,6,7,8,11,12,13))
def old_parts(obj):
    result={}
    if not obj:return result
    rows=obj.get('rows',[]); first=obj.get('firstSeen') or [None]*len(rows)
    for code,meta in obj.get('districtSlices',{}).items():
        a=meta['start'];b=a+meta['count']
        result[code]={'rows':rows[a:b],'firstSeen':first[a:b],'tradeAt':meta.get('tradeAt'),'rentAt':meta.get('rentAt')}
    return result
def collect_district(code,area,ym,key,prior,with_rent):
    # 매매와 전세 독립 처리: 전세 오류는 매매를 막지 않음.
    t=get_all('trade',code,ym,key); rent_map=defaultdict(list);rent_error=None
    oldrows=prior['rows'] if prior else []
    if not with_rent or prior:
        for r in oldrows:
            if r[9]>0 and r[13]:rent_map[rent_key(r)]=[r[9],r[14]]
    rent_at=prior.get('rentAt') if prior else None
    if with_rent:
        try:
            rent=get_all('rent',code,ym,key);temp=defaultdict(list)
            for r in rent:
                if num(value(r,'monthlyRent','월세금액',default='0'))==0:
                    dep=num(value(r,'deposit','보증금액'))
                    if dep>0 and identity(r)[2]:temp[identity(r)].append(dep)
            rent_map={k:[round(sum(v)/len(v)),len(v)] for k,v in temp.items()}
            rent_at=stamp()
        except Exception as e:rent_error=safe_error(e)
    oldseen=defaultdict(deque)
    if prior:
        for r,f in zip(oldrows,prior['firstSeen']):
            oldseen[trade_key(r)].append(f)
    rows=[];first=[]
    for r in t:
        dong,apt,jibun,sq=identity(r)
        if not dong or not apt:raise ApiError('단지/법정동 누락')
        y=int(value(r,'dealYear','년'));m=int(value(r,'dealMonth','월'));day=int(value(r,'dealDay','일'))
        if y*100+m!=ym:raise ApiError('계약월 불일치')
        cancel_day=value(r,'cdealDay','해제사유발생일')
        cancelled=any(c.isdigit() for c in cancel_day) or value(r,'cdealType') in ('O','Y','1','해제')
        dep,count=rent_map.get((dong,apt,jibun,sq),[0,0]) if jibun else [0,0]
        row=[*area,dong,apt,sq,int(num(value(r,'floor','층',default='0'))),ym,day,
             round(num(value(r,'dealAmount','거래금액'))),dep,cancelled,value(r,'dealingGbn','거래유형'),value(r,'aptSeq'),jibun,count]
        k=trade_key(row)
        # 첫 로드는 기준선; 이후 새 레코드만 RealDash 최초 확인일 표시
        first.append(oldseen[k].popleft() if oldseen[k] else int(now_kst().strftime('%Y%m%d')) if prior is not None else None)
        rows.append(row)
    if prior and len(oldrows)>=10 and len(rows)<len(oldrows)*.8:raise ApiError('기존 지역 거래 건수 20% 초과 감소 — 기존 유지')
    return {'rows':rows,'firstSeen':first,'tradeAt':stamp(),'rentAt':rent_at,'rentError':rent_error}
def collect_month(ym,key,with_rent):
    district=districts_for(ym);path=DATA/f'{ym}.json'
    old=json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    prior=old_parts(old);parts={};failures={};rent_fails={}
    # 한 지역의 실패가 다른 지역의 성공 결과를 폐기하지 않도록 분리.
    try: request_page('trade','11110',ym,1,key)
    except Exception as e:return {'month':ym,'saved':False,'success':0,'expected':len(district),'errors':{'probe':safe_error(e)}}
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        pending={ex.submit(collect_district,c,a,ym,key,prior.get(c),with_rent):c for c,a in district.items()}
        for i,f in enumerate(cf.as_completed(pending),1):
            c=pending[f]
            try:
                parts[c]=f.result()
                if parts[c].get('rentError'):rent_fails[c]=parts[c]['rentError']
            except Exception as e:
                failures[c]=safe_error(e)
                if c in prior:parts[c]=prior[c]
                print(f'{ym} {c} 매매 실패: {failures[c]}',flush=True)
            if i%50==0:print(f'{ym}: {i}/{len(district)} 지역',flush=True)
    result={'month':ym,'saved':False,'success':len(district)-len(failures),'expected':len(district),'errors':failures,'rentErrors':rent_fails}
    # 기존 v2/CSV에는 지역별 경계가 없어 부분 스냅샷과 안전하게 합칠 수 없음.
    if not result['success'] or (old and not prior and (failures or (old.get('source')=='molit' and (not with_rent or rent_fails)))):
        result['note']='이전 월 스냅샷 유지 (기존 자료 지역 경계 없음 또는 신규 성공 없음)'
        return result
    rows=[];first=[];slices={}
    for c,a in sorted(parts.items()):
        slices[c]={'start':len(rows),'count':len(a['rows']),'tradeAt':a['tradeAt'],'rentAt':a['rentAt']}
        rows.extend(a['rows']);first.extend(a['firstSeen'])
    if not rows:
        result['note']='전국 거래 0건 — 기존 월 유지';return result
    if old and old.get('source')=='molit' and len(rows)<len(old['rows'])*.8:
        result['note']='월 전체 20% 초과 급감 — 기존 월 유지';return result
    coverage={'expected':len(district),'available':len(parts),'fresh':result['success'],'failed':len(failures),
              'rentAvailable':sum(bool(a['rentAt']) for a in parts.values()),'rentFailed':len(rent_fails),'tradeOnly':not with_rent}
    obj={'schema':2,'month':ym,'source':'molit','fetchedAt':stamp(),'districtCount':len(district),'coverage':coverage,
         'districtSlices':slices,'firstSeen':first,'rows':rows}
    validate_month(obj,ym);write_json(path,obj)
    print(f"{ym}: {len(rows):,}건 저장 · 지역 {coverage['fresh']}/{coverage['expected']} · 전세 실패 {len(rent_fails)}",flush=True)
    result.update(saved=True,count=len(rows),coverage=coverage)
    return result
def needs_recovery(ym):
    p=DATA/f'{ym}.json'
    if not p.exists():return True
    d=json.loads(p.read_text(encoding='utf-8'))
    if d.get('source')!='molit':return True
    c=d.get('coverage')
    return bool(c and (c['available']<c['expected'] or c['failed'] or c.get('rentAvailable',0)<c['expected']))
def choose_months(current,start,end,mode,cursor=None):
    if end and not start:raise ValueError('시작월 입력 필요')
    if start:
        if mode=='fast' and (start!=current or (end and end!=current)):raise ValueError('fast는 이번 달 전용입니다. 과거 월은 backfill을 사용하세요.')
        end=end or start
        if start>end or end>current or start<200601 or start%100 not in range(1,13) or end%100 not in range(1,13):raise ValueError('YYYYMM 범위를 확인')
        out=list(months_between(start,end))
        if len(out)>3:raise ValueError('한 번에 최대 3개월')
        return sorted(out,reverse=True)
    if mode=='fast':return [current]
    recent=[current,previous(current)]
    if mode=='daily':
        candidates=sorted((ym for ym in months_between(202604,previous(current)) if ym not in recent and needs_recovery(ym)),reverse=True)
        remaining=[ym for ym in candidates if cursor and ym<cursor]
        missing=(remaining or candidates or [None])[0]
        if missing:recent.append(missing)
        else:recent.append(previous(previous(current)))
    return recent
def main():
    p=argparse.ArgumentParser();p.add_argument('--from-month',type=int);p.add_argument('--to-month',type=int);p.add_argument('--mode',choices=('fast','daily','manual'),default='manual')
    a=p.parse_args();key=os.getenv('MOLIT_SERVICE_KEY','').strip();status={'attemptedAt':stamp(),'mode':a.mode,'results':[]}
    try: status['recoveryCursor']=json.loads((ROOT/'collection_status.json').read_text(encoding='utf-8')).get('recoveryCursor')
    except (OSError,ValueError):status['recoveryCursor']=None
    # 1시간 fast 최대 350호출, 일일 정밀수집 최대 1000호출/서비스. 수동 실행 추가 호출은 별도.
    BUDGET.update(trade=350 if a.mode=='fast' else 1000,rent=0 if a.mode=='fast' else 1300)
    if not key:
        status.update(state='failed',message='MOLIT_SERVICE_KEY 미설정',calls=CALLS)
        write_json(ROOT/'collection_status.json',status);return 1
    migrate_legacy();current=int(now_kst().strftime('%Y%m'))
    selected=choose_months(current,a.from_month,a.to_month,a.mode,status['recoveryCursor'])
    if a.mode=='daily' and not a.from_month and len(selected)>2:status['recoveryCursor']=selected[2]
    print('수집 대상:',selected,flush=True)
    for ym in selected:
        try:res=collect_month(ym,key,a.mode!='fast')
        except Exception as e:res={'month':ym,'saved':False,'errors':{'month':safe_error(e)}}
        status['results'].append(res)
        print(f"{ym}: {'저장' if res['saved'] else '기존 보존'}",flush=True)
    saved=sum(r['saved'] for r in status['results'])
    warning=any(not r['saved'] or r.get('errors') or r.get('rentErrors') for r in status['results'])
    status.update(state='failed' if not saved else 'partial' if warning else 'ok',calls=CALLS,savedMonths=saved)
    write_json(ROOT/'collection_status.json',status)
    build_manifest()
    # 실패/부분 성공을 로그에 명시하되 성공한 월은 workflow에서 커밋/배포합니다.
    return 1 if not saved else 2 if warning else 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ApiError,ValueError) as e:sys.exit(str(e))
    except Exception as e:sys.exit('수집/검증 실패: '+type(e).__name__)

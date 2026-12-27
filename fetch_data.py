"""MOLIT sale/rent collector with district-level recovery and independent monthly snapshots."""
import argparse, concurrent.futures as cf, hashlib, json, math, os, sys, time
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
    """Read v2.1 slices; infer old unresolved attempts conservatively once."""
    if not obj:return {}
    rows=obj.get('rows',[]); first=obj.get('firstSeen') or [None]*len(rows)
    parts={}
    for code,meta in obj.get('districtSlices',{}).items():
        a=meta['start'];b=a+meta['count']
        parts[code]={**meta,'rows':rows[a:b],'firstSeen':first[a:b]}
    if not parts or obj.get('repairVersion')==1:return parts
    cov=obj.get('coverage') or {}
    def mark_oldest(kind,n):
        # Previously only aggregate failure counts were saved. Oldest timestamps
        # identify stale candidates; ties are intentionally all retried.
        field=kind+'At'; flag=kind+'Pending'
        candidates=sorted((a for a in parts.values() if a.get(field)),key=lambda a:a[field])
        if n>0 and candidates:
            cutoff=candidates[min(n,len(candidates))-1][field]
            for a in candidates:
                if a[field]<=cutoff:a[flag]=True
    # The last v2.1 run may still have precise error codes in its status.
    exact=None
    try:
        st=json.loads((ROOT/'collection_status.json').read_text(encoding='utf-8'))
        for r in st.get('results',[]):
            if r.get('month')==obj.get('month') and r.get('saved') and r.get('coverage')==cov and st.get('attemptedAt','')<=obj.get('fetchedAt',''):
                exact=r
    except (OSError,ValueError,TypeError):pass
    if exact:
        for kind,errors in [('trade',exact.get('errors',{})),('rent',exact.get('rentErrors',{}))]:
            for code in errors:
                if code in parts:parts[code][kind+'Pending']=True
        return parts
    mark_oldest('trade',max(0,sum(bool(a.get('tradeAt')) for a in parts.values())-cov.get('fresh',len(parts))))
    # rentFailed counts only attempts that failed; missing timestamps already
    # create a repair target. Retry oldest dated candidates if failure identity
    # cannot be known from v2.1 (may include an extra already-good region).
    if not cov.get('tradeOnly'):
        mark_oldest('rent',max(0,cov.get('rentFailed',0)-sum(bool(a.get('tradeAt')) and not a.get('rentAt') for a in parts.values())))
        for a in parts.values():
            try:
                if cov.get('rentFailed',0) and a.get('tradeAt') and a.get('rentAt') and (datetime.fromisoformat(a['tradeAt'])-datetime.fromisoformat(a['rentAt'])).total_seconds()>300:
                    a['rentPending']=True
            except ValueError:pass
    return parts

def blank():
    return {'rows':[],'firstSeen':[],'tradeAt':None,'rentAt':None}
def valid_trade_rows(rows,ym):
    if rows:
        validate_month({'schema':2,'month':ym,'source':'legacy','rows':rows},ym)
def rent_stats(raw,ym):
    groups=defaultdict(list)
    for r in raw:
        y=value(r,'dealYear','년');m=value(r,'dealMonth','월')
        if y and m and int(y)*100+int(m)!=ym:raise ApiError('전세 계약월 불일치')
        if num(value(r,'monthlyRent','월세금액',default='0'))!=0:continue
        dep=num(value(r,'deposit','보증금액'))
        dong,apt,jibun,sq=identity(r)
        if not dong or not apt or not math.isfinite(sq) or not math.isfinite(dep) or sq<=0 or dep<=0:raise ApiError('전세 필수값 오류')
        # Unmatched addresses cannot be safely joined to a sale.
        if jibun:groups[(dong,apt,jibun,sq)].append(dep)
    return [[*k,round(sum(v)/len(v)),len(v)] for k,v in sorted(groups.items())]
def rent_lookup(part):
    if 'rentStats' in part:
        return {tuple(r[:4]):r[4:] for r in part['rentStats']}
    # Migration: retain v2.1 rent values for already matched sale rows.
    return {rent_key(r):[r[9],r[14]] for r in part['rows'] if r[9]>0 and r[13]}
def collect_district(code,area,ym,key,prior,with_rent,with_trade=True):
    """Each service is independent. Never replace the other on request failure."""
    a={**(prior or blank())}
    a['rows']=[list(r) for r in a['rows']]
    a['firstSeen']=list(a['firstSeen'])
    a.pop('tradeError',None);a.pop('rentError',None)
    if with_trade:
        try:
            t=get_all('trade',code,ym,key)
            oldseen=defaultdict(deque)
            for r,f in zip(a['rows'],a['firstSeen']):oldseen[trade_key(r)].append(f)
            rent_map=rent_lookup(a)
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
                first.append(oldseen[k].popleft() if oldseen[k] else int(now_kst().strftime('%Y%m%d')) if prior and prior.get('tradeAt') else None)
                rows.append(row)
            valid_trade_rows(rows,ym)
            if len(a['rows'])>=10 and len(rows)<len(a['rows'])*.8:raise ApiError('기존 지역 거래 건수 20% 초과 감소 — 기존 유지')
            if a['rows'] and not rows:raise ApiError('기존 거래 존재, 신규 0건 — 기존 유지')
            a.update(rows=rows,firstSeen=first,tradeAt=stamp(),tradePending=False)
        except Exception as e:
            a.update(tradePending=True,tradeError=safe_error(e))
    if with_rent:
        try:
            stats=rent_stats(get_all('rent',code,ym,key),ym)
            lookup={tuple(r[:4]):r[4:] for r in stats}
            # An empty, valid API response means zero transactions, not failure.
            # But protect a previously non-empty rent snapshot from a suspicious drop.
            prev=rent_lookup(a)
            if prev and not stats:raise ApiError('기존 전세 존재, 신규 0건 — 기존 유지')
            if 'rentStats' in a:
                prev_count=sum(r[5] for r in a['rentStats'])
                if prev_count>=10 and sum(r[5] for r in stats)<prev_count*.8:
                    raise ApiError('기존 전세 건수 20% 초과 감소 — 기존 유지')
            for row in a['rows']:
                row[9],row[14]=lookup.get(rent_key(row),[0,0]) if row[13] else [0,0]
            a.update(rentStats=stats,rentAt=stamp(),rentPending=False)
        except Exception as e:
            a.update(rentPending=True,rentError=safe_error(e))
    return a

def pending_targets(district,parts):
    return {c:(not parts.get(c,{}).get('tradeAt') or bool(parts.get(c,{}).get('tradePending')),
               not parts.get(c,{}).get('rentAt') or bool(parts.get(c,{}).get('rentPending')))
            for c in district}

def collect_month(ym,key,with_rent,repair=False):
    district=districts_for(ym);path=DATA/f'{ym}.json'
    old=json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    if old:validate_month(old,ym)
    prior=old_parts(old);parts=dict(prior);failures={};rent_fails={}
    # A legacy snapshot has no safe district boundaries. Only replace it after
    # all districts and both APIs succeed; otherwise keep it exactly as is.
    if old and not prior and repair:
        return {'month':ym,'saved':False,'skipped':True,'note':'지역 경계 없는 기존 자료 — 명시적 collect 필요'}
    targets=pending_targets(district,prior) if repair else {c:(True,with_rent) for c in district}
    targets={c:(t,r and with_rent) for c,(t,r) in targets.items() if t or (r and with_rent)}
    result={'month':ym,'saved':False,'success':0,'expected':len(district),'errors':failures,'rentErrors':rent_fails,'targetTrade':sum(t for t,r in targets.values()),'targetRent':sum(r for t,r in targets.values())}
    if not targets:
        result.update(skipped=True,note='재수집 대상 없음');return result
    print(f"{ym}: {'누락 복구' if repair else '정기 갱신'} 매매 {result['targetTrade']} / 전세 {result['targetRent']} 지역",flush=True)
    successes=0
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        pending={ex.submit(collect_district,c,district[c],ym,key,prior.get(c),r,t):(c,t,r) for c,(t,r) in targets.items()}
        for i,f in enumerate(cf.as_completed(pending),1):
            c,t,r=pending[f]
            try:
                a=f.result()
            except Exception as e:
                a={**prior.get(c,blank())}
                if t:a.update(tradePending=True,tradeError=safe_error(e))
                if r:a.update(rentPending=True,rentError=safe_error(e))
            if t:
                if a.get('tradeError'):failures[c]=a['tradeError']
                else:successes+=1
            if r:
                if a.get('rentError'):rent_fails[c]=a['rentError']
                else:successes+=1
            parts[c]=a
            if i%50==0:print(f'{ym}: {i}/{len(targets)} 지역',flush=True)
    result['success']=result['targetTrade']-len(failures)
    result['successfulRequests']=successes
    # No safe way to overlay a partial snapshot onto rows without district codes.
    if old and not prior and (failures or rent_fails or not with_rent):
        result['note']='기존 지역 경계 없음 — 기존 월 보존';return result
    if not old and not successes:
        result['note']='신규 성공 없음';return result
    rows=[];first=[];slices={}
    # Keep old slices even if boundaries were changed; don't silently delete data.
    for c,a in sorted(parts.items()):
        meta={k:a[k] for k in ('tradeAt','rentAt','tradePending','rentPending','rentStats') if k in a}
        slices[c]={'start':len(rows),'count':len(a['rows']),**meta}
        rows.extend(a['rows']);first.extend(a['firstSeen'])
    if not rows:
        result['note']='전국 매매 0건 — 기존 월 유지';return result
    if old and old.get('source')=='molit' and len(rows)<len(old['rows'])*.8:
        result['note']='월 전체 20% 초과 급감 — 기존 월 유지';return result
    unresolved=pending_targets(district,parts)
    mt=[c for c,(t,r) in unresolved.items() if t];mr=[c for c,(t,r) in unresolved.items() if r]
    coverage={'expected':len(district),'available':sum(bool(parts.get(c,{}).get('tradeAt')) for c in district),
              'fresh':len(district)-len(mt),'failed':len(mt),
              'rentAvailable':sum(bool(parts.get(c,{}).get('rentAt')) for c in district),
              'rentFresh':len(district)-len(mr),'rentFailed':len(mr),'tradeOnly':not with_rent,
              'pendingTrade':mt,'pendingRent':mr}
    # fetchedAt is the sale collection freshness indicator, not rent repair time.
    trade_success=result['success']>0
    fetched=stamp() if trade_success else (old or {}).get('fetchedAt') or stamp()
    obj={'schema':2,'month':ym,'source':'molit','fetchedAt':fetched,'repairVersion':1,'districtCount':len(district),'coverage':coverage,
         'districtSlices':slices,'firstSeen':first,'rows':rows}
    validate_month(obj,ym);write_json(path,obj)
    result.update(saved=True,count=len(rows),coverage=coverage)
    print(f"{ym}: {len(rows):,}건 · 매매 {coverage['fresh']}/{len(district)} · 전세 {coverage['rentFresh']}/{len(district)} · 남은 매매 {len(mt)} / 전세 {len(mr)}",flush=True)
    return result

def needs_recovery(ym):
    p=DATA/f'{ym}.json'
    if not p.exists():return True
    d=json.loads(p.read_text(encoding='utf-8'))
    if d.get('source')!='molit' or not d.get('districtSlices'):return False
    return any(t or r for t,r in pending_targets(districts_for(ym),old_parts(d)).values())

def choose_months(current,start,end,mode,cursor=None):
    if end and not start:raise ValueError('시작월 입력 필요')
    if start:
        if mode=='fast' and (start!=current or (end and end!=current)):raise ValueError('fast는 이번 달 전용입니다.')
        end=end or start
        if start>end or end>current or start<200601 or start%100 not in range(1,13) or end%100 not in range(1,13):raise ValueError('YYYYMM 범위를 확인')
        out=list(months_between(start,end))
        if len(out)>3 and mode not in ('repair','backfill'):raise ValueError('한 번에 최대 3개월')
        return sorted(out,reverse=True)
    if mode=='fast':return [current]
    if mode in ('repair','backfill'):
        candidates=[ym for ym in months_between(202605,current) if needs_recovery(ym)]
        # Rotate oldest unfinished month across runs, including after quota limits.
        return [ym for ym in candidates if cursor and ym>cursor]+[ym for ym in candidates if not cursor or ym<=cursor]
    return [current,previous(current)]

def main():
    p=argparse.ArgumentParser();p.add_argument('--from-month',type=int);p.add_argument('--to-month',type=int);p.add_argument('--mode',choices=('fast','daily','manual','repair','backfill'),default='manual')
    a=p.parse_args();key=os.getenv('MOLIT_SERVICE_KEY','').strip();status={'attemptedAt':stamp(),'mode':a.mode,'results':[]}
    try: status['recoveryCursor']=json.loads((ROOT/'collection_status.json').read_text(encoding='utf-8')).get('recoveryCursor')
    except (OSError,ValueError):status['recoveryCursor']=None
    BUDGET.update(trade=350 if a.mode=='fast' else 1000,rent=0 if a.mode=='fast' else 1300)
    if not key:
        status.update(state='failed',message='MOLIT_SERVICE_KEY 미설정',calls=CALLS)
        write_json(ROOT/'collection_status.json',status);return 1
    migrate_legacy();current=int(now_kst().strftime('%Y%m'))
    selected=choose_months(current,a.from_month,a.to_month,a.mode,status['recoveryCursor'])
    plan=[(ym,a.mode in ('repair','backfill')) for ym in selected]
    if a.mode=='daily' and not a.from_month:
        plan += [(ym,True) for ym in choose_months(current,None,None,'repair',status['recoveryCursor']) if ym not in selected]
    print('수집 대상:',plan,flush=True)
    for ym,repair in plan:
        if repair:
            # Explicit backfill of a legacy snapshot may replace it only after full success.
            path=DATA/f'{ym}.json'
            if a.mode=='backfill' and a.from_month and path.exists():
                obj=json.loads(path.read_text(encoding='utf-8'))
                if not obj.get('districtSlices'):repair=False
        if all(k in BLOCKED or CALLS[k]>=BUDGET[k] for k in ('trade','rent')):
            status['message']='호출 한도/인증 제한 — 다음 정기 실행에서 이어서 복구';break
        try:res=collect_month(ym,key,a.mode!='fast',repair=repair)
        except Exception as e:res={'month':ym,'saved':False,'errors':{'month':safe_error(e)}}
        status['results'].append(res)
        if repair and not (a.mode=='daily' and ym in selected):status['recoveryCursor']=ym
        # Daily refresh deliberately checks recent months for new reports and
        # cancellations; a second pass targets only remaining failures.
        if a.mode=='daily' and not a.from_month and not repair and res.get('saved'):
            cov=res.get('coverage',{})
            if (cov.get('failed',0) and 'trade' not in BLOCKED and CALLS['trade']<BUDGET['trade']) or (cov.get('rentFailed',0) and 'rent' not in BLOCKED and CALLS['rent']<BUDGET['rent']):
                plan.append((ym,True))
    saved=len({r['month'] for r in status['results'] if r['saved']})
    final_by_month={r['month']:r for r in status['results']}
    warning=bool(status.get('message')) or any(
        (not r['saved'] and not r.get('skipped')) or r.get('errors') or r.get('rentErrors')
        or (a.mode!='fast' and r.get('coverage',{}).get('rentFailed',0)) or r.get('coverage',{}).get('failed',0)
        for r in final_by_month.values())
    successful=sum(r.get('successfulRequests',0) for r in status['results'])
    status.update(state='partial' if warning and successful else 'failed' if warning else 'ok',calls=CALLS,savedMonths=saved)
    write_json(ROOT/'collection_status.json',status);build_manifest()
    return 2 if warning and successful else 1 if warning else 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ApiError,ValueError) as e:sys.exit(str(e))
    except Exception as e:sys.exit('수집/검증 실패: '+type(e).__name__)

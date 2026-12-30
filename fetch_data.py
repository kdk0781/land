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
from recovery_journal import Journal, atomic
from smart_validation import validate_legacy, compare_provinces
from data_integrity import report as integrity_report, trade_hash, rent_hash, raw_hash, VERSION, ALIASES

KST=timezone(timedelta(hours=9))
ENDPOINTS={'trade':'https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev',
           'rent':'https://apis.data.go.kr/1613000/RTMSDataSvcAptRent/getRTMSDataSvcAptRent'}
WORKERS=5; PAGE_SIZE=1000
RECOVERY_ROUNDS=3
FAST_INITIAL_BUDGET=350
FAST_REPAIR_RESERVE=100
def fast_reserve_limit():
    raw=os.environ.get("REALDASH_FAST_REPAIR_RESERVE","").strip()
    if not raw:return FAST_REPAIR_RESERVE
    try:return max(0,min(FAST_REPAIR_RESERVE,int(raw)))
    except ValueError:return FAST_REPAIR_RESERVE
RECOVERY_START=202504
BUDGET={'trade':1000,'rent':1300}
DEADLINE=float('inf')
CALLS={'trade':0,'rent':0}
BLOCKED={}
LOCK=threading.Lock()
def reserve(kind):
    with LOCK:
        if time.monotonic()>=DEADLINE:raise ApiError('실행 시간 한도 도달')
        if kind in BLOCKED: raise ApiError(BLOCKED[kind])
        if CALLS[kind]>=BUDGET[kind]:raise ApiError('이번 실행 호출량 한도 도달')
        CALLS[kind]+=1
def can_call(kind):
    with LOCK:
        return time.monotonic()<DEADLINE and kind not in BLOCKED and CALLS[kind]<BUDGET[kind]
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
    from district_rules import districts_for as district_rules
    return district_rules(ym,ROOT)
def parse_page(raw):
    try:
        root=ET.fromstring(raw)
        for el in root.iter(): el.tag=el.tag.split('}')[-1]
    except ET.ParseError: raise ApiError('XML 파싱 실패') from None
    code=(root.findtext('.//resultCode') or root.findtext('.//returnReasonCode') or '').strip()
    if code not in ('00','000','0000','0'):
        if code in ('03','003'):
            # No-data response must not contain contradictory payload.
            if root.findall('.//item') or (root.findtext('.//totalCount') or '0').strip()!='0':
                raise ApiError('0건 응답과 실제 데이터 불일치')
            return [],0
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
            with urlopen(Request(url,headers={'Accept':'application/xml','User-Agent':'RealDash/2.6.3','Cache-Control':'no-cache'}),timeout=35) as res:
                return parse_page(res.read(25*1024*1024))
        except HTTPError as e:
            msg=f'HTTP {e.code}'
            if e.code in (401,403,429):
                block(kind,msg);raise ApiError(msg) from None
            if e.code==400:raise ApiError(msg) from None
        except ApiError as e:
            msg=str(e)
            if msg in ('이번 실행 호출량 한도 도달','실행 시간 한도 도달') or kind in BLOCKED:raise ApiError(msg) from None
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
    if not parts or obj.get('repairVersion') in (1,2):return parts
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
        # Fast runs have no rent error map. Keep inferring old rent gaps.
        if not cov.get('tradeOnly'):
            # v2.1 requested rent only AFTER a successful trade call.
            # Failed trade therefore also left that region's rent unrefreshed.
            for a in parts.values():
                if a.get('tradePending'):a['rentPending']=True
            return parts
    if not exact:mark_oldest('trade',max(0,sum(bool(a.get('tradeAt')) for a in parts.values())-cov.get('fresh',len(parts))))
    # rentFailed counts only attempts that failed; missing timestamps already
    # create a repair target. Retry oldest dated candidates if failure identity
    # cannot be known from v2.1 (may include an extra already-good region).
    if not cov.get('tradeOnly'):
        for a in parts.values():
            if a.get('tradePending'):a['rentPending']=True
        mark_oldest('rent',max(0,cov.get('rentFailed',0)-sum(bool(a.get('tradeAt')) and not a.get('rentAt') for a in parts.values())))
        for a in parts.values():
            try:
                if cov.get('rentFailed',0) and a.get('tradeAt') and a.get('rentAt') and (datetime.fromisoformat(a['tradeAt'])-datetime.fromisoformat(a['rentAt'])).total_seconds()>300:
                    a['rentPending']=True
            except ValueError:pass
    if cov.get('tradeOnly'):
        # v2.1 fast overwrote aggregate rentFailed=0. An older rent
        # timestamp relative to the latest rent batch may still be stale.
        dated=[]
        for a in parts.values():
            try:
                if a.get('rentAt'):dated.append((datetime.fromisoformat(a['rentAt']),a))
            except (TypeError,ValueError):pass
        if dated:
            newest=max(t for t,a in dated)
            for t,a in dated:
                if (newest-t).total_seconds()>30*60:a['rentPending']=True
    return parts

def blank():
    return {'rows':[],'firstSeen':[],'tradeAt':None,'rentAt':None}
def valid_trade_rows(rows,ym):
    if rows:
        validate_month({'schema':2,'month':ym,'source':'legacy','rows':rows},ym)
def rent_stats(raw,ym,code=None,with_counts=False):
    groups=defaultdict(list); jeonse=monthly=unmatched=0
    for r in raw:
        validate_address(r,code,ym)
        monthly_amount=num(value(r,'monthlyRent','월세금액'))
        if not math.isfinite(monthly_amount) or monthly_amount<0:raise ApiError('월세 금액 오류')
        if monthly_amount!=0:monthly+=1;continue
        jeonse+=1
        dep=num(value(r,'deposit','보증금액'))
        dong,apt,jibun,sq=identity(r)
        if not dong or not apt or not math.isfinite(sq) or not math.isfinite(dep) or sq<=0 or dep<=0:raise ApiError('전세 필수값 오류')
        if jibun:groups[(dong,apt,jibun,sq)].append(dep)
        else:unmatched+=1
    stats=[[*k,round(sum(v)/len(v)),len(v)] for k,v in sorted(groups.items())]
    return (stats,{'jeonse':jeonse,'monthlyRent':monthly,'unmatchedAddress':unmatched,'stored':jeonse-unmatched}) if with_counts else stats

def validate_address(r,code,ym):
    reported=value(r,'sggCd','지역코드')
    if reported and (not reported.isdigit() or len(reported)!=5 or (code and reported not in (code,ALIASES.get(code)))):
        raise ApiError('API 지역 코드 불일치')
    y=value(r,'dealYear','년');m=value(r,'dealMonth','월')
    if not y or not m or int(y)*100+int(m)!=ym:raise ApiError('API 계약월 불일치')

def confirmed_raw(kind,code,ym,key,prior_count):
    query=ALIASES.get(code,code)
    raw=get_all(kind,query,ym,key)
    # The upstream index may retain pre-merger months under old codes.
    # Do not union old/new records: they can be the same transaction.
    if not raw and query!=code and ym<202607:
        old=get_all(kind,code,ym,key)
        if old:raw=old;query=code
    # Re-read empty / unexplained large reductions before modifying saved rows.
    repeat=not raw or (prior_count>=10 and len(raw)<prior_count*.8)
    if repeat:
        again=get_all(kind,query,ym,key)
        if raw_hash(raw)!=raw_hash(again):raise ApiError('독립 재조회 응답 불일치 — 기존 자료 유지')
    return raw,repeat,query

def audit(kind,code,ym,raw,stored,when,repeat,extra=None,query=None):
    return {'version':VERSION,'code':code,'month':ym,'checkedAt':when,'queryCode':query or code,'apiTotal':len(raw),
            'rawHash':raw_hash(raw),'storedHash':trade_hash(stored) if kind=='trade' else rent_hash(stored),
            'repeatConfirmed':repeat,**(extra or {})}

def rent_lookup(part):
    if 'rentStats' in part:
        return {tuple(r[:4]):r[4:] for r in part['rentStats']}
    # Migration: retain v2.1 rent values for already matched sale rows.
    return {rent_key(r):[r[9],r[14]] for r in part['rows'] if r[9]>0 and r[13]}
def collect_district(code,area,ym,key,prior,with_rent,with_trade=True,allow_drop=False):
    """Each service is independent. Never replace the other on request failure."""
    a={**(prior or blank())}
    a['rows']=[list(r) for r in a['rows']]
    a['firstSeen']=list(a['firstSeen'])
    if with_trade:
        a.pop('tradeError',None)
        a['tradeAttemptAt']=stamp()
        try:
            t,repeated,query=confirmed_raw('trade',code,ym,key,len(a['rows']))
            oldseen=defaultdict(deque)
            for r,f in zip(a['rows'],a['firstSeen']):oldseen[trade_key(r)].append(f)
            rent_map=rent_lookup(a)
            rows=[];first=[]
            for r in t:
                validate_address(r,code,ym)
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
            if not allow_drop and len(a['rows'])>=10 and len(rows)<len(a['rows'])*.5:raise ApiError('기존 지역 거래 건수 50% 초과 감소 — 기존 유지')
            if a['rows'] and not rows:raise ApiError('기존 거래 존재, 신규 0건 — 기존 유지')
            when=stamp()
            a.update(rows=rows,firstSeen=first,tradeAt=when,tradePending=False,tradeAudit=audit('trade',code,ym,t,rows,when,repeated,query=query))
        except Exception as e:
            a.update(tradePending=True,tradeError=safe_error(e))
    if with_rent:
        a.pop('rentError',None)
        a['rentAttemptAt']=stamp()
        try:
            raw,repeated,query=confirmed_raw('rent',code,ym,key,a.get('rentAudit',{}).get('apiTotal',0))
            stats,counts=rent_stats(raw,ym,code,True)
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
            when=stamp()
            a.update(rentStats=stats,rentAt=when,rentPending=False,rentAudit=audit('rent',code,ym,raw,stats,when,repeated,counts,query=query))
        except Exception as e:
            a.update(rentPending=True,rentError=safe_error(e))
    return a

def pending_targets(district,parts):
    return {c:(not parts.get(c,{}).get('tradeAt') or bool(parts.get(c,{}).get('tradePending')),
               not parts.get(c,{}).get('rentAt') or bool(parts.get(c,{}).get('rentPending')))
            for c in district}

def repair_targets(district,parts,ym):
    targets=pending_targets(district,parts)
    audit=integrity_report(district,parts,ym,details=False)
    t=set(audit['pendingTrade']);r=set(audit['pendingRent'])
    # Prioritize province-wide anomalies, then historical missing/evidence gaps.
    priority=set(audit['zeroTradeProvinces']+audit['zeroRentProvinces'])
    codes=sorted(district,key=lambda c:(district[c][0] not in priority,not c.startswith(('29','46')),c))
    return {c:(targets[c][0] or c in t,targets[c][1] or c in r) for c in codes}

def coverage_for(district,parts,with_rent):
    unresolved=pending_targets(district,parts)
    mt=[c for c,(t,r) in unresolved.items() if t]
    mr=[c for c,(t,r) in unresolved.items() if r]
    return {'expected':len(district),'available':sum(bool(parts.get(c,{}).get('tradeAt')) for c in district),
              'fresh':len(district)-len(mt),'failed':len(mt),
              'rentAvailable':sum(bool(parts.get(c,{}).get('rentAt')) for c in district),
              'rentFresh':len(district)-len(mr),'rentFailed':len(mr),'tradeOnly':not with_rent,
              'pendingTrade':mt,'pendingRent':mr}

def stage_path(ym):
    return ROOT/'recovery_stage'/f'{ym}.json'

def journal_path(ym):
    return (ROOT/'recovery_journal' if DATA==ROOT/'data' else DATA/'recovery_journal')/str(ym)

def collect_month(ym,key,with_rent,repair=False):
    district=districts_for(ym);path=DATA/f'{ym}.json'
    published=json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    if published:validate_month(published,ym)
    # Old CSV-derived months have no reliable district boundaries. Collect
    # into a separate durable checkpoint; never replace public data midway.
    staging=bool(published and not published.get('districtSlices'))
    checkpoint=stage_path(ym)
    old=published
    if staging:
        if not with_rent:
            return {'month':ym,'saved':False,'skipped':True,'unverified':True,'note':'과거 자료는 매매·전세 함께 복구해야 합니다'}
        old=json.loads(checkpoint.read_text(encoding='utf-8')) if checkpoint.exists() else None
        if old:validate_month(old,ym)
        repair=True
    prior=old_parts(old);parts=dict(prior);failures={};rent_fails={}
    targets=repair_targets(district,prior,ym) if repair else {c:(True,with_rent) for c in district}
    targets={c:(t,r and with_rent) for c,(t,r) in targets.items() if t or (r and with_rent)}
    journal=Journal(journal_path(ym),checkpoint if staging else path,targets,parts)
    if journal.resumed:
        print(f'{ym}: 중단된 체크포인트 복원 — 완료된 서비스 건너뜀',flush=True)
        # Only resume services originally pending, except repair can also
        # cover other gaps in the existing snapshot.
        repair=True
        targets=repair_targets(district,parts,ym)
        targets={c:(t,r and with_rent) for c,(t,r) in targets.items() if t or (r and with_rent)}
    prior=dict(parts)
    # In a repair pass, never submit a service whose budget/auth is blocked.
    # A full refresh must still record deferred regions as pending.
    if repair:
        targets={c:(t and can_call('trade'),r and can_call('rent')) for c,(t,r) in targets.items()}
        targets={c:(t,r) for c,(t,r) in targets.items() if t or r}
    journal.extend(targets)
    result={'month':ym,'saved':False,'success':0,'expected':len(district),'errors':failures,'rentErrors':rent_fails,'targetTrade':sum(t for t,r in targets.values()),'targetRent':sum(r for t,r in targets.values())}
    if not targets and not journal.meta.exists() and not (staging and old and not any(t or r for t,r in pending_targets(district,prior).values())):
        cov=coverage_for(district,parts,with_rent)
        integrity=integrity_report(district,parts,ym,details=False)
        deferred=bool(cov['failed'] or integrity['pendingTrade'] or (with_rent and (cov['rentFailed'] or integrity['pendingRent'])))
        result.update(skipped=True,coverage=cov,integrity=integrity,deferred=deferred,
                      note='호출 제한 — 다음 실행에서 이어서 복구' if deferred else '재수집 대상 없음')
        return result
    print(f"{ym}: {'누락 복구' if repair else '정기 갱신'} 매매 {result['targetTrade']} / 전세 {result['targetRent']} 지역",flush=True)
    successes=0
    def worker(c,t,r):
        a=prior.get(c,blank())
        # Persist each completed API service BEFORE attempting the next.
        for kind,enabled in (('trade',t),('rent',r)):
            if not enabled:continue
            try:
                a=collect_district(c,district[c],ym,key,a,kind=='rent',kind=='trade')
            except Exception as e:
                a=dict(a)
                a.update({kind+'Pending':True,kind+'Error':safe_error(e),kind+'AttemptAt':stamp()})
            journal.record(c,a)
        return a
    with cf.ThreadPoolExecutor(max_workers=WORKERS) as ex:
        pending={ex.submit(worker,c,t,r):(c,t,r) for c,(t,r) in targets.items()}
        for i,f in enumerate(cf.as_completed(pending),1):
            c,t,r=pending[f]
            a=f.result() # disk/validation errors stop publication; journal remains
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
    # Even when a new month has no sale rows yet, save independent
    # rent successes and exact pending flags for the next run.
    def assemble():
        rows=[];first=[];slices={}
        for c,a in sorted(parts.items()):
            meta={k:a[k] for k in ('tradeAt','rentAt','tradePending','rentPending','rentStats','tradeAttemptAt','rentAttemptAt','tradeError','rentError','tradeAudit','rentAudit') if k in a}
            slices[c]={'start':len(rows),'count':len(a['rows']),**meta}
            rows.extend(a['rows']);first.extend(a['firstSeen'])
        coverage=coverage_for(district,parts,with_rent)
        fetched=max((a['tradeAt'] for a in parts.values() if a.get('tradeAt')),default=(old or {}).get('fetchedAt'))
        obj={'schema':2,'month':ym,'source':'molit','fetchedAt':fetched,'repairVersion':2,'districtCount':len(district),
             'districtCodes':sorted(district),'coverage':coverage,'districtSlices':slices,'firstSeen':first,'rows':rows}
        if old and old.get('smartValidation'):obj['smartValidation']=old['smartValidation']
        validate_month(obj,ym)
        return obj
    obj=assemble();rows=obj['rows'];coverage=obj['coverage']
    mt=coverage['pendingTrade'];mr=coverage['pendingRent']
    if old and old.get('rows') and not rows:
        result['note']='전국 매매 0건 — 기존 월 유지';return result
    if old and old.get('source')=='molit' and len(rows)<len(old['rows'])*.8:
        result['note']='월 전체 20% 초과 급감 — 기존 월 유지';return result
    if staging:
        # Store successful services independently even if quota expires.
        # Stage is committed to Git, but not included in the public Pages artifact.
        journal.finalize(obj)
        atomic(checkpoint,obj)
        journal.clear()
        integrity=integrity_report(district,parts,ym,details=False)
        if mt or mr or integrity['state']!='verified':
            result.update(staged=True,count=len(rows),coverage=coverage,integrity=integrity,
                          note='과거 자료 복구 중 — 기존 공개 데이터 유지')
            return result
        # Full district coverage is not the same as validation or publication.
        comparison=compare_provinces(published['rows'],parts,district)
        report_path=ROOT/'recovery_validation'/f'{ym}.json'
        if not rows or any(x['suspicious'] for x in comparison) or report_path.exists():
            def verify(c,part):
                # Only this isolated historical verification may bypass the
                # district drop threshold. Never modify the public snapshot.
                return collect_district(c,district[c],ym,key,part,False,True,allow_drop=True)
            check=validate_legacy(published['rows'],parts,district,report_path,verify,lambda:can_call('trade'),stamp)
            result['validation']=check
            result['successfulRequests']+=check['verifiedNow']
            obj=assemble();rows=obj['rows'];coverage=obj['coverage']
            # Persist independently confirmed replacements even if still held.
            obj['smartValidation']={**check,'comparison':[x for x in check['comparison'] if x['legacy'] or x['noCandidateRows']]}
            atomic(checkpoint,obj)
            if check['state']!='verified':
                result.update(staged=True,unverified=True,count=len(rows),coverage=coverage,
                              note='SMART VALIDATION: '+('50% 초과 감소 또는 0건 — 원본 보존, 수동 확인 필요' if check['reason']=='extreme-drop' else '의심 지역 독립 재검증 진행 — 기존 공개 자료 보존'))
                return result
            # Retain exact old public legacy data in the private Pages-excluded
            # archive before publishing a verified candidate.
            archive=ROOT/'recovery_archive'/f'{ym}.json'
            if not archive.exists():atomic(archive,published)
            print(f"{ym}: SMART VALIDATION 독립 검증 완료 / {check['verifiedDistricts']}개 지역",flush=True)
    journal.finalize(obj)
    atomic(path,obj)
    journal.clear()
    if staging:checkpoint.unlink(missing_ok=True)
    result.update(saved=True,count=len(rows),coverage=coverage,integrity=integrity_report(district,parts,ym,details=False))
    print(f"{ym}: {len(rows):,}건 · 매매 {coverage['fresh']}/{len(district)} · 전세 {coverage['rentFresh']}/{len(district)} · 남은 매매 {len(mt)} / 전세 {len(mr)}",flush=True)
    return result

def needs_recovery(ym):
    if (journal_path(ym)/'meta.json').exists():return True
    p=DATA/f'{ym}.json'
    if not p.exists():return True
    d=json.loads(p.read_text(encoding='utf-8'))
    validate_month(d,ym)
    if d.get('source')!='molit' or not d.get('districtSlices'):return True
    return any(t or r for t,r in repair_targets(districts_for(ym),old_parts(d),ym).values())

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
        candidates=[ym for ym in months_between(RECOVERY_START,current) if needs_recovery(ym)]
        # Rotate oldest unfinished month across runs, including after quota limits.
        return [ym for ym in candidates if cursor and ym>cursor]+[ym for ym in candidates if not cursor or ym<=cursor]
    return [current,previous(current)]

def fast_repair_reserve(result,mode,round_no):
    """One bounded reserve in the same run, only for explicitly pending sales.
    Never bypass provider auth/quota blocks, a timeout, or a missing snapshot.
    """
    if mode!='fast' or round_no!=1 or not result.get('saved'):
        return False
    coverage=result.get('coverage',{})
    if not coverage.get('pendingTrade') and not result.get('integrity',{}).get('pendingTrade'):
        return False
    reserve_limit=fast_reserve_limit()
    if not reserve_limit:return False
    with LOCK:
        if 'trade' in BLOCKED or time.monotonic()>=DEADLINE:
            return False
        BUDGET['trade']=max(BUDGET['trade'],FAST_INITIAL_BUDGET+reserve_limit)
    return True

def main():
    global DEADLINE
    DEADLINE=time.monotonic()+45*60
    CALLS.update(trade=0,rent=0);BLOCKED.clear()
    p=argparse.ArgumentParser();p.add_argument('--from-month',type=int);p.add_argument('--to-month',type=int);p.add_argument('--mode',choices=('fast','daily','manual','repair','backfill'),default='manual')
    a=p.parse_args();key=os.getenv('MOLIT_SERVICE_KEY','').strip();status={'attemptedAt':stamp(),'mode':a.mode,'results':[]}
    try: status['recoveryCursor']=json.loads((ROOT/'collection_status.json').read_text(encoding='utf-8')).get('recoveryCursor')
    except (OSError,ValueError):status['recoveryCursor']=None
    BUDGET.update(trade=FAST_INITIAL_BUDGET if a.mode=='fast' else 1000,rent=0 if a.mode=='fast' else 1300)
    if not key:
        status.update(state='failed',message='MOLIT_SERVICE_KEY 미설정',calls=CALLS)
        write_json(ROOT/'collection_status.json',status);return 1
    migrate_legacy();current=int(now_kst().strftime('%Y%m'))
    selected=choose_months(current,a.from_month,a.to_month,a.mode,status['recoveryCursor'])
    plan=[(ym,a.mode in ('repair','backfill')) for ym in selected]
    if a.mode=='daily' and not a.from_month:
        plan += [(ym,True) for ym in choose_months(current,None,None,'repair',status['recoveryCursor']) if ym not in selected]
    # Resume interrupted months first, including those outside today's refresh window.
    if a.mode!='fast' and not a.from_month:
        interrupted=[ym for ym in months_between(RECOVERY_START,current) if (journal_path(ym)/'meta.json').exists()]
        plan=[(ym,True) for ym in interrupted]+[(ym,r) for ym,r in plan if ym not in interrupted]
    print('수집 대상:',plan,flush=True)
    # First pass updates all requested months once. Subsequent passes
    # are repair-only, so an already successful service never repeats.
    # Rotate through months before retrying, rather than starving older gaps.
    for round_no in range(1,RECOVERY_ROUNDS+1):
        if not plan:break
        next_plan=[]
        for ym,repair in plan:
            if not (can_call('trade') or (a.mode!='fast' and can_call('rent'))):
                status['message']='호출 한도/인증 제한 — 다음 실행에서 이어서 복구'
                break
            try:res=collect_month(ym,key,a.mode!='fast',repair=repair)
            except Exception as e:res={'month':ym,'saved':False,'errors':{'month':safe_error(e)}}
            res['round']=round_no
            status['results'].append(res)
            if repair and round_no==1:status['recoveryCursor']=ym
            cov=res.get('coverage',{})
            if fast_repair_reserve(res,a.mode,round_no):
                status['fastRepairReserve']=fast_reserve_limit()
                print(f'FAST 자동 복구: 잔여 매매만 추가 요청 (실행 최대 {BUDGET["trade"]}회, 공급자 제한 준수)',flush=True)
            audit=res.get('integrity',{})
            if ((cov.get('failed',0) or audit.get('pendingTrade')) and can_call('trade')) or (a.mode!='fast' and (cov.get('rentFailed',0) or audit.get('pendingRent')) and can_call('rent')):
                next_plan.append((ym,True))
        if status.get('message'):break
        plan=next_plan
        if plan and round_no<RECOVERY_ROUNDS:
            delay=2**round_no
            print(f'복구 {round_no+1}/{RECOVERY_ROUNDS}차: {len(plan)}개월, 실패한 서비스만 재요청 ({delay}초 대기)',flush=True)
            time.sleep(delay)
    saved=len({r['month'] for r in status['results'] if r['saved']})
    final_by_month={r['month']:r for r in status['results']}
    warning=bool(status.get('message')) or any(
        (not r['saved'] and not r.get('skipped')) or r.get('staged') or r.get('deferred') or r.get('unverified') or r.get('errors') or r.get('rentErrors') or bool(r.get('integrity',{}).get('pendingTrade')) or (a.mode!='fast' and bool(r.get('integrity',{}).get('pendingRent')))
        or (a.mode!='fast' and r.get('coverage',{}).get('rentFailed',0)) or r.get('coverage',{}).get('failed',0)
        for r in final_by_month.values())
    successful=sum(r.get('successfulRequests',0) for r in status['results'])
    # Record outstanding work across the automatic scope, not just
    # attempted months. Fast mode intentionally ignores rent in its own state.
    backlog=[]
    for ym in months_between(RECOVERY_START,current):
        path=DATA/f'{ym}.json'
        if not path.exists():
            n=len(districts_for(ym))
            backlog.append({'month':ym,'trade':n,'rent':n,'missingMonth':True})
            continue
        try:
            obj=json.loads(path.read_text(encoding='utf-8'))
            if obj.get('source')!='molit' or not obj.get('districtSlices'):
                n=len(districts_for(ym))
                staged=stage_path(ym)
                if staged.exists():
                    st=json.loads(staged.read_text(encoding='utf-8'));validate_month(st,ym)
                    cov=coverage_for(districts_for(ym),old_parts(st),True)
                    audit=integrity_report(districts_for(ym),old_parts(st),ym,details=False)
                    backlog.append({'month':ym,'trade':cov['failed'],'rent':cov['rentFailed'],'integrityTrade':len(audit['pendingTrade']),'integrityRent':len(audit['pendingRent']),'staged':True,'awaitingPublication':not (cov['failed'] or cov['rentFailed']),'validation':st.get('smartValidation')})
                else:backlog.append({'month':ym,'trade':n,'rent':n,'legacy':True})
                continue
            cov=coverage_for(districts_for(ym),old_parts(obj),True)
            audit=integrity_report(districts_for(ym),old_parts(obj),ym,details=False)
            if cov['failed'] or cov['rentFailed'] or audit['state']!='verified':
                backlog.append({'month':ym,'trade':cov['failed'],'rent':cov['rentFailed'],'integrityTrade':len(audit['pendingTrade']),'integrityRent':len(audit['pendingRent']),'zeroTradeProvinces':audit['zeroTradeProvinces'],'zeroRentProvinces':audit['zeroRentProvinces']})
        except (ValueError,OSError,TypeError,KeyError):
            backlog.append({'month':ym,'unverified':True})
    status['recovery']={'roundLimit':RECOVERY_ROUNDS,'scopeStart':RECOVERY_START,
                        'pendingTrade':sum(x.get('trade',0) for x in backlog),
                        'pendingRent':sum(x.get('rent',0) for x in backlog),'months':backlog,
                        'blocked':dict(BLOCKED),'pendingIntegrityTrade':sum(x.get('integrityTrade',x.get('trade',0)) for x in backlog),'pendingIntegrityRent':sum(x.get('integrityRent',x.get('rent',0)) for x in backlog)}
    print(f"SMART RECOVERY 잔여: 매매 {status['recovery']['pendingTrade']} / 전세 {status['recovery']['pendingRent']} 지역·월",flush=True)
    status['checkpointMonths']=[ym for ym in months_between(RECOVERY_START,current) if (journal_path(ym)/'meta.json').exists()]
    warning=warning or bool(status['checkpointMonths'])
    status['stagedMonths']=len({r['month'] for r in status['results'] if r.get('staged') and not final_by_month[r['month']].get('saved')})
    status.update(state='partial' if warning and successful else 'failed' if warning else 'ok',calls=CALLS,savedMonths=saved)
    write_json(ROOT/'collection_status.json',status);build_manifest()
    return 2 if warning and successful else 1 if warning else 0
if __name__=='__main__':
    try:sys.exit(main())
    except (ApiError,ValueError) as e:sys.exit(str(e))
    except Exception as e:sys.exit('수집/검증 실패: '+type(e).__name__)

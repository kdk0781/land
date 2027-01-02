"""Independent HIRA regional checkpoints. Never merge unverified nationwide pages."""
import datetime, math, shutil, time
from pathlib import Path
import location_hira as H
import location_medical_repair as M

# HIRA's own six-digit regional codes, not MOLIT administrative codes.
REGIONS=('110000','210000','220000','230000','240000','250000','260000',
         '310000','320000','330000','340000','350000','360000','370000','380000','390000','410000')
TRANSIENT={'timeout','network','server','region-mismatch','dataset-changed','duplicate','page-mismatch','empty'}
def region_page(fetch,key,page,size,code,sleep,allow_empty=False):
    for i in range(3):
        try:return H.parse(fetch(key,page,size,code),page,size,code,allow_empty=allow_empty)
        except H.HiraError as e:
            if e.code not in {'timeout','network','server'} or i==2:raise
            sleep(2**(i+1))

def recent(root):
    try:return datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(H.load(root/'meta.json')['startedAt'])<datetime.timedelta(days=3)
    except (OSError,ValueError,TypeError,KeyError):return False

def read_run(base):
    try:return H.load(base/'run.json')
    except (OSError,ValueError,TypeError):return {}

def recover(root,entry,fetch,sleep,max_pages,max_seconds):
    start=time.monotonic();base=root/'regional'
    old=read_run(base)
    # Once regional recovery begins, don't repeatedly spend the budget on
    # nationwide preflight. Keep the legacy checkpoint as a distinct backup.
    if old.get('state')!='collecting':
        before=H.checkpoint_progress(root).get('collectedRecords',0)
        try:
            return H._collect_legacy(root,entry,fetch,sleep,max_pages,max_seconds)
        except H.HiraError as e:
            if e.code not in TRANSIENT:raise
            # If the nationwide crawl advanced, carry on from its new checkpoint
            # on the next run rather than restarting by region prematurely.
            if e.code in {'timeout','network','server'} and e.page!=1 and e.progress.get('collectedRecords',0)>before:raise
            print('HIRA regional fallback: '+e.code,flush=True)
            old={'state':'collecting','startedAt':H.iso(),'totals':{},'errors':{}}
            H.atomic(base/'run.json',old)
    remaining=max_seconds-(time.monotonic()-start)
    return collect_regions(root,entry,fetch,sleep,max_pages,max(0,remaining))

def collect_regions(root,entry,fetch,sleep,max_pages,max_seconds,regions=REGIONS):
    base=root/'regional';run=read_run(base);key=H.key_value();start=time.monotonic();calls=0
    if run.get('state')!='collecting':run={'state':'collecting','startedAt':H.iso(),'totals':{},'errors':{}}
    H.atomic(base/'run.json',run)
    totals=run.setdefault('totals',{});errors=run.setdefault('errors',{})
    empty=set()
    resolved=set();deferred=set();indirect=set()
    def request(page,size,code,allow_empty=False,once=False,address_sink=None):
        nonlocal calls
        if calls>=max_pages or time.monotonic()-start>=max_seconds:raise H.HiraError('budget',page=page)
        calls+=1
        if once or address_sink is not None:
            return H.parse(fetch(key,page,size,code),page,size,code,allow_empty=allow_empty,address_sink=address_sink)
        if code is None:return H.request_page(key,page,size,lambda k,p,s:fetch(k,p,s,None),sleep)
        return region_page(fetch,key,page,size,code,sleep,allow_empty)
    def progress():
        items=[]
        for code in regions:
            p=H.checkpoint_progress(base/code)
            items.append((code,p))
        valid=[p for _,p in items if p]
        legacy=H.checkpoint_progress(root) or H.checkpoint_progress(root/'previous')
        complete=[c for c,p in items if p and p['completedPages']==p['expectedPages'] and c not in errors]
        # Expected nationwide denominator is independently probed, never estimated from partial sums.
        expected=run.get('nationalTotal')
        data={'strategy':'regional','regionalRecords':sum(p['collectedRecords'] for p in valid),
              'completedRegions':len(complete)+len(resolved),'expectedRegions':len(regions),
              'regionalPages':sum(p['completedPages'] for p in valid),
              'regionalErrors':dict(errors),'checkpointOnly':True,
              'legacyRecords':legacy.get('collectedRecords',0),'legacyPages':legacy.get('completedPages',0)}
        audit=H.checkpoint_progress(base/'national-audit')
        if audit:
            data.update(nationalAuditRecords=audit['collectedRecords'],nationalAuditPages=audit['completedPages'],nationalAuditExpectedPages=audit['expectedPages'])
            am=H.load(base/'national-audit'/'meta.json')
            data['nationalAuditNextPage']=next((page for page in range(1,audit['expectedPages']+1) if str(page) not in am['pages']),None)
        data['emptyCandidates']=sorted(empty)
        data['deferredRegions']=sorted(deferred)
        data['indirectCoverageRegions']=sorted(indirect)
        audit_stall=read_run(base/'national-audit')
        if audit_stall.get('state')=='collecting':data['nationalAuditRetry']=audit_stall
        data['resolvedEmptyRegions']=sorted(resolved)
        if expected:data['expectedRecords']=expected
        if legacy.get('expectedRecords'):data['legacyExpectedRecords']=legacy['expectedRecords']
        return data
    def fail(e):
        H.atomic(base/'run.json',run);e.progress={**progress(),**e.progress};raise e
    # Run a lightweight national count, but allow independent regional progress
    # even when the nationwide endpoint is temporarily unavailable.
    try:run['nationalTotal']=request(1,1,None)[0]
    except H.HiraError as e:
        if e.code not in TRANSIENT:fail(e)
    H.atomic(base/'run.json',run)
    for code in regions:
        rroot=base/code
        saved=H.checkpoint_progress(rroot)
        # Prior unresolved filter with NO checkpoint never gets to stall
        # a nearly-complete independent national audit again.
        last=errors.get(code,{})
        if not saved and not (rroot/'meta.json').exists() and last.get('code') in {'timeout','network','server'} and (base/'national-audit'/'meta.json').exists() and sum(totals.values())==run.get('nationalTotal'):
            deferred.add(code);continue
        if saved and saved['completedPages']==saved['expectedPages'] and code not in errors and recent(rroot):
            continue  # Recheck every completed region before publication.
        try:
            try:size=int(H.load(rroot/'meta.json')['size'])
            except (OSError,ValueError,KeyError,TypeError):size=200
            last=errors.get(code,{})
            if last.get('stalls',0)>=2 and last.get('code') in {'timeout','network','server'} and size>100:size=100
            try:t,first=request(1,size,code,True)
            except H.HiraError as e:
                if e.code not in {'timeout','network','server','parameter'} or size<=100:raise
                size=100;t,first=request(1,size,code,True)
            if t==0:
                # A previously populated partition disappearing is drift, not a
                # harmless empty. Preserve it, but don't count it as resolved.
                if not saved or saved['collectedRecords']==0:empty.add(code)
                raise H.HiraError('empty',page=1)
            if t<=0 or math.ceil(t/size)>H.MAX_PAGES or len(first)!=min(size,t):raise H.HiraError('page-mismatch',page=1)
            totals[code]=t;m,pages,seen=H.restore(rroot,t,size,first)
            n=math.ceil(t/size)
            for page in range(1,n+1):
                if page in pages:continue
                pt,rs=(t,first) if page==1 else request(page,size,code)
                if pt!=t:raise H.HiraError('dataset-changed',page=page)
                if len(rs)!=min(size,t-(page-1)*size):raise H.HiraError('page-mismatch',page=page)
                ids={r['id'] for r in rs}
                if len(ids)!=len(rs) or ids&seen:raise H.HiraError('duplicate',page=page)
                H.store_page(rroot,m,page,rs);pages[page]=rs;seen.update(ids)
            errors.pop(code,None)
            print(f'HIRA region={code} pages={n} records={len(seen)}',flush=True)
        except H.HiraError as e:
            last=errors.get(code,{})
            errors[code]={'code':e.code,'page':e.page,'stalls':last.get('stalls',1)+1 if last.get('code')==e.code and last.get('page')==e.page else 1}
            if e.code in {'duplicate','page-mismatch','dataset-changed','region-mismatch'}:
                try:m=H.load(rroot/'meta.json');m['state']='restart';H.atomic(rroot/'meta.json',m)
                except (OSError,ValueError,KeyError):pass
            if not saved and not (rroot/'meta.json').exists() and e.code in {'timeout','network','server'}:deferred.add(code)
            if e.code not in TRANSIENT:fail(e)
        finally:H.atomic(base/'run.json',run)
    # Local integrity is checked before any fresh first-page requests. The
    # national audit can advance even if a missing regional filter times out.
    seen=set();rows=[];partition_ids={};locators={}
    try:
        for code in regions:
            if code in empty or code in deferred:continue
            rroot=base/code;p=H.checkpoint_progress(rroot)
            if not p or p['completedPages']!=p['expectedPages'] or code in errors:
                raise H.HiraError('regional-incomplete')
            m=H.load(rroot/'meta.json');partition_ids[code]=set()
            for page in sorted(map(int,m['pages'])):
                rs=H.load(rroot/f'page-{page:04d}.json')
                ids={r['id'] for r in rs}
                if len(ids)!=len(rs) or ids&seen:raise H.HiraError('duplicate',page=page)
                seen.update(ids);partition_ids[code].update(ids);rows.extend(rs)
                for r in rs:
                    if not H.coordinate_ok(r):locators[r['id']]=(code,page,m['size'],m['total'],ids)
        national=request(1,1,None)[0];run['nationalTotal']=national
        if len(seen)!=national:
            # Preserve original behavior for actual incomplete partitions.
            # Never treat count differences as evidence of zero institutions.
            if deferred:raise H.HiraError('regional-incomplete',progress={'regionalUniqueRecords':len(seen)})
            raise H.HiraError('dataset-changed',progress={'regionalUniqueRecords':len(seen),'expectedRecords':national})
        verification={};audit_rows={};audit_index={}
        if empty or deferred or (base/'national-audit'/'meta.json').exists():
            audit_root=base/'national-audit'
            if not (audit_root/'meta.json').exists():
                legacy=H.checkpoint_progress(root)
                if legacy.get('expectedRecords')==national and recent(root):
                    audit_root.mkdir(parents=True,exist_ok=True)
                    m=H.load(root/'meta.json')
                    for page in m['pages']:
                        shutil.copy2(root/f'page-{int(page):04d}.json',audit_root/f'page-{int(page):04d}.json')
                    H.atomic(audit_root/'meta.json',m)
            audit_ids,audit_meta=audit_national(audit_root,entry,request,national)
            missing=len(audit_ids-seen);unexpected=len(seen-audit_ids)
            verification={'nationalIdentityMatch':missing==unexpected==0,'missingRecords':missing,'unexpectedRecords':unexpected,'duplicateRecords':0}
            if missing or unexpected:
                affected=sorted(c for c,ids in partition_ids.items() if ids-audit_ids)
                for c in affected:
                    m=H.load(base/c/'meta.json');m['state']='restart';H.atomic(base/c/'meta.json',m)
                    errors[c]={'code':'identity-mismatch','page':1}
                verification['repairRegions']=affected
                raise H.HiraError('identity-mismatch',progress=verification)
            # Save per-ID alternative rows and page locators for only bad rows.
            if locators:
                for page in sorted(map(int,audit_meta['pages'])):
                    rs=H.load(audit_root/f'page-{page:04d}.json')
                    targets=set(locators)&{r['id'] for r in rs}
                    if targets:
                        pids={r['id'] for r in rs}
                        for r in rs:
                            if r['id'] in targets:
                                audit_rows[r['id']]=r
                                audit_index[r['id']]=(None,page,audit_meta['size'],national,pids)
        # Recheck fresh region first pages after the independent audit.
        # Timeout on the unresolved filter is only allowed as a separate
        # warning when complete, independent NATIONAL ID sets exactly match.
        for code in regions:
            if code in empty or code in deferred:
                try:t,first=request(1,1,code,True,once=True)
                except H.HiraError as e:
                    if code in deferred and e.code in {'timeout','network','server'} and verification.get('nationalIdentityMatch'):
                        errors[code]={'code':e.code,'page':1,'stalls':errors.get(code,{}).get('stalls',0)+1}
                        indirect.add(code);continue
                    raise
                if t!=0 or first:
                    errors[code]={'code':'dataset-changed','page':1}
                    raise H.HiraError('dataset-changed',page=1)
                empty.add(code);deferred.discard(code)
            else:
                m=H.load(base/code/'meta.json');t,first=request(1,m['size'],code)
                if t!=m['total'] or H.membership(first)!=m['firstHash']:
                    m['state']='restart';H.atomic(base/code/'meta.json',m)
                    errors[code]={'code':'dataset-changed','page':1}
                    raise H.HiraError('dataset-changed',page=1)
        if verification:
            # Re-probe both ends of the nationwide list before publication.
            for page in sorted({1,math.ceil(national/audit_meta['size'])}):
                t,rs=request(page,audit_meta['size'],None)
                cached=H.load(audit_root/f'page-{page:04d}.json')
                if t!=national or H.membership(rs)!=H.membership(cached):
                    audit_meta['state']='restart';H.atomic(audit_root/'meta.json',audit_meta)
                    raise H.HiraError('dataset-changed',page=page)
        valid,bad,coord=M.repair(rows,locators,audit_rows,audit_index,request)
        verification.update(coord)
        # An exact nationwide identity audit may publish the located subset
        # plus the explicit unlocated roster, NOT a false 100% map result.
        safe_partial=bool(verification.get('nationalIdentityMatch') and bad and bad<=100 and bad/national<=.005)
        if not valid or (bad/national>min(.05,max(0,float(entry.get('maxRejectedFraction',0)))) and not safe_partial):
            raise H.HiraError('coordinates',progress={**verification,'validRecords':len(valid),'rejectedRecords':bad})
        for code in empty:errors.pop(code,None)
        resolved.update(empty)
        run['resolvedEmptyRegions']=sorted(resolved);run['indirectCoverageRegions']=sorted(indirect)
        verification.update(nationalCoverageComplete=bool(verification.get('nationalIdentityMatch')),coordinatePartialAllowed=safe_partial)
        run['verification']=verification
        H.atomic(base/'run.json',run)
        message='전국 원본 기관 ID 전수 일치' if verification.get('nationalIdentityMatch') else '전국 및 시·도별 원본 건수·중복 검증 완료'
        if indirect:message+=' · 지역 응답 오류 별도 기록'
        if bad:message+=' · 좌표 미확인 별도 보존'
        return valid,bad,{**progress(),**verification,'checkpointOnly':False,'code':'ok','message':message,'collectedRecords':national,'expectedRecords':national,'validRecords':len(valid),'rejectedRecords':bad}
    except H.HiraError as e:fail(e)


def audit_national(root,entry,request,national):
    """Independent, content-hashed national audit. A budget stop preserves every page."""
    try:size=int(H.load(root/'meta.json')['size'])
    except (OSError,ValueError,TypeError,KeyError):size=max(100,min(1000,int(entry.get('pageSize',500))))
    stall=read_run(root)
    # Keep the existing page geometry. A timeout is not a reason to
    # discard 104 already verified pages. Smaller subpage reads are optional.
    t,first=request(1,size,None)
    if t!=national:raise H.HiraError('dataset-changed',page=1)
    if t>len(first) and len(first)<size:size=len(first)
    if size<=0 or len(first)!=min(t,size) or math.ceil(t/size)>H.MAX_PAGES:raise H.HiraError('page-mismatch',page=1)
    m,pages,seen=H.restore(root,t,size,first)
    n=math.ceil(t/size)
    try:
        for page in range(1,n+1):
            if page in pages:continue
            if page==1:pt,rs=t,first
            else:
                try:pt,rs=request(page,size,None)
                except H.HiraError as e:
                    if e.code not in {'timeout','network','server'} or size<=100 or size%100:raise
                    # Reconstruct just this original page from 100-row slices.
                    pt=t;rs=[]
                    for sub in range((page-1)*(size//100)+1,min(page*(size//100),math.ceil(t/100))+1):
                        st,sr=request(sub,100,None)
                        if st!=t or len(sr)!=min(100,t-(sub-1)*100):raise H.HiraError('dataset-changed',page=page)
                        rs.extend(sr)
            if pt!=t:raise H.HiraError('dataset-changed',page=page)
            if len(rs)!=min(size,t-(page-1)*size):raise H.HiraError('page-mismatch',page=page)
            ids={r['id'] for r in rs}
            if len(ids)!=len(rs) or ids&seen:raise H.HiraError('duplicate',page=page)
            H.store_page(root,m,page,rs);seen.update(ids)
            if page==1 or page%10==0 or page==n:print(f'HIRA national audit {page}/{n} records={len(seen)}/{t}',flush=True)
        if len(seen)!=national:raise H.HiraError('dataset-changed')
        H.atomic(root/'run.json',{'state':'validated','size':size})
        return seen,m
    except H.HiraError as e:
        if e.code in {'timeout','network','server'}:
            stalls=stall.get('stalls',0)+1 if (stall.get('size'),stall.get('page'),stall.get('code'))==(size,e.page,e.code) else 1
            H.atomic(root/'run.json',{'state':'collecting','size':size,'page':e.page,'code':e.code,'stalls':stalls})
        if e.code in {'dataset-changed','duplicate','page-mismatch'}:
            m['state']='restart';H.atomic(root/'meta.json',m)
        raise

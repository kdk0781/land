"""Independent HIRA regional checkpoints. Never merge unverified nationwide pages."""
import datetime, math, shutil, time, os
from pathlib import Path
import location_hira as H
import location_medical_repair as M
import location_adaptive as A
import location_targeted as T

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
    phase='regional';coord_diag={};verification={}
    # When all expected institutions are already checkpointed, the existing
    # nationwide generation can resume before ANY new page-1 request.
    audit_saved=H.checkpoint_progress(base/'national-audit')
    regional_saved={c:H.checkpoint_progress(base/c) for c in regions}
    resume_ready=bool(audit_saved and audit_saved['expectedRecords']==run.get('nationalTotal')
        and sum(p.get('collectedRecords',0) for p in regional_saved.values())==run.get('nationalTotal')
        and not run.get('refreshRegions')
        and all((p and p['completedPages']==p['expectedPages'] and c not in errors)
                or (not p and not (base/c/'meta.json').exists() and errors.get(c,{}).get('code') in {'timeout','network','server','empty'})
                for c,p in regional_saved.items()))

    target_mode=os.environ.get('LOCATION_MEDICAL_TARGET','auto')
    targeted=resume_ready and (T.enabled(base/'national-audit') or target_mode!='auto')
    target_diag={}
    def lane(limit,seconds,trip=3):
        # Fixed sub-budgets; one lane cannot use the coordinate/region allowance.
        return T.Budget(fetch,key,sleep,limit,max(0,min(seconds,max_seconds+240-(time.monotonic()-start))),trip=trip)

    def request(page,size,code,allow_empty=False,once=False,address_sink=None):
        nonlocal calls
        if calls>=max_pages or time.monotonic()-start>=max_seconds:raise H.HiraError('budget',page=page)
        calls+=1
        if once or address_sink is not None:
            return H.parse(fetch(key,page,size,code),page,size,code,allow_empty=allow_empty,address_sink=address_sink)
        if code is None:return H.request_page(key,page,size,lambda k,p,s:fetch(k,p,s,None),sleep)
        return region_page(fetch,key,page,size,code,sleep,allow_empty)
    def audit_request(page,size,code):
        return request(page,size,code,once=True)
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
        data['nationalAuditPhase']=phase
        data['checkpointResumeFirst']=resume_ready
        data['refreshRegions']=run.get('refreshRegions',[])
        data.update(coord_diag)
        data.update(target_diag)
        data['emptyCandidates']=sorted(empty)
        data['deferredRegions']=sorted(deferred)
        data['indirectCoverageRegions']=sorted(indirect)
        audit_stall=read_run(base/'national-audit')
        if audit_stall.get('state')=='collecting':data['nationalAuditRetry']=audit_stall
        if audit:
            data.update(A.Adaptive(base/'national-audit',am).summary(set(map(int,am['pages']))))
        data['resolvedEmptyRegions']=sorted(resolved)
        if expected:data['expectedRecords']=expected
        if legacy.get('expectedRecords'):data['legacyExpectedRecords']=legacy['expectedRecords']
        return data
    def fail(e):
        H.atomic(base/'run.json',run);e.progress={**progress(),**verification,**e.progress};raise e
    # Run a lightweight national count, but allow independent regional progress
    # even when the nationwide endpoint is temporarily unavailable.
    if not resume_ready:
        try:run['nationalTotal']=request(1,1,None)[0]
        except H.HiraError as e:
            if e.code not in TRANSIENT:fail(e)
    else:
        print(f"HIRA RESUME GUARD local checkpoint {audit_saved['completedPages']}/{audit_saved['expectedPages']} records={audit_saved['collectedRecords']}; no first-page preflight",flush=True)
    H.atomic(base/'run.json',run)
    for code in regions:
        rroot=base/code
        saved=regional_saved[code]
        if resume_ready:
            if saved:continue
            if errors[code]['code']=='empty':empty.add(code)
            else:deferred.add(code)
            continue
        # Prior unresolved filter with NO checkpoint never gets to stall
        # a nearly-complete independent national audit again.
        last=errors.get(code,{})
        if code not in run.get('refreshRegions',[]) and not saved and not (rroot/'meta.json').exists() and last.get('code') in {'timeout','network','server'} and (base/'national-audit'/'meta.json').exists() and sum(totals.values())==run.get('nationalTotal'):
            deferred.add(code);continue
        if saved and saved['completedPages']==saved['expectedPages'] and code not in errors and recent(rroot) and code not in run.get('refreshRegions',[]):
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
                if code in run.get('refreshRegions',[]):run['refreshRegions'].remove(code)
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
            if code in run.get('refreshRegions',[]):run['refreshRegions'].remove(code)
            print(f'HIRA region={code} pages={n} records={len(seen)}',flush=True)
        except H.HiraError as e:
            last=errors.get(code,{})
            errors[code]={'code':e.code,'page':e.page,'stalls':last.get('stalls',1)+1 if last.get('code')==e.code and last.get('page')==e.page else 1}
            if e.code in {'duplicate','page-mismatch','dataset-changed','region-mismatch'}:
                try:m=H.load(rroot/'meta.json');m['state']='restart';H.atomic(rroot/'meta.json',m)
                except (OSError,ValueError,KeyError):pass
            if not saved and not (rroot/'meta.json').exists() and e.code in {'timeout','network','server'}:
                deferred.add(code)
                if code in run.get('refreshRegions',[]):run['refreshRegions'].remove(code)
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
        national=run['nationalTotal'] if resume_ready else request(1,1,None)[0]
        run['nationalTotal']=national
        if len(seen)!=national:
            run['refreshRegions']=list(regions)
            # Preserve original behavior for actual incomplete partitions.
            # Never treat count differences as evidence of zero institutions.
            if deferred:raise H.HiraError('regional-incomplete',progress={'regionalUniqueRecords':len(seen)})
            raise H.HiraError('dataset-changed',progress={'regionalUniqueRecords':len(seen),'expectedRecords':national})
        audit_rows={};audit_index={};audit_meta=None
        # Coordinate recovery has its own small budget, so an audit timeout or
        # exhausted audit page allowance cannot permanently block these rows.
        regional_generation=H.digest({c:H.load(base/c/'meta.json') for c in partition_ids})
        def repair_independently(audit_root):
            nonlocal coord_diag
            if audit_root is not None and H.checkpoint_progress(audit_root):
                am=H.load(audit_root/'meta.json')
                for p in sorted(map(int,am['pages'])):
                    rs=H.load(audit_root/f'page-{p:04d}.json')
                    targets=set(locators)&{r['id'] for r in rs}
                    if targets:
                        pids={r['id'] for r in rs}
                        for r in rs:
                            if r['id'] in targets:
                                audit_rows[r['id']]=r
                                audit_index[r['id']]=(None,p,am['size'],am['total'],pids)
            # The raw regional generation and nationwide generation bind cached
            # coordinate evidence; growing the page set alone does not invalidate it.
            am=H.load(audit_root/'meta.json') if audit_root is not None and H.checkpoint_progress(audit_root) else {}
            generation=H.digest([regional_generation,am.get('startedAt'),am.get('firstHash'),am.get('total')])
            started=time.monotonic();coordinate_calls=0
            def coordinate_request(p,s,c,**kw):
                nonlocal coordinate_calls
                if coordinate_calls>=16 or time.monotonic()-started>=240 or time.monotonic()-start>=max_seconds+240:
                    raise H.HiraError('budget',page=p)
                coordinate_calls+=1
                return H.parse(fetch(key,p,s,c),p,s,c,address_sink=kw.get('address_sink'))
            if targeted:
                coord_lane=lane(12,300,trip=4)
                def lookup(r,locator):
                    region=locator[0] if locator else None
                    try:return T.lookup_coordinate(r,region,coord_lane)
                    except H.HiraError as e:
                        if e.code not in T.TRANSIENT|{'empty'}:raise
                        if region:return T.lookup_coordinate(r,None,coord_lane)
                        raise
                v,b,coord_diag=M.repair_checkpoint(base,rows,locators,audit_rows,audit_index,coordinate_request,generation,target_lookup=lookup)
                target_diag['targetedCoordinateLane']=coord_lane.stats()
            else:
                v,b,coord_diag=M.repair_checkpoint(base,rows,locators,audit_rows,audit_index,coordinate_request,generation)
            print(f'HIRA coordinate independent repaired={coord_diag["coordinateRepaired"]} unresolved={b}',flush=True)
            return v,b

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
            phase='resume-missing-pages'
            partition_used=False
            if targeted:
                # Try 240000 independently, even if nationwide is unavailable.
                target_diag['targetedMode']=target_mode
                if target_mode in ('auto','region') and deferred:
                    region_lane=lane(4,100)
                    for c in sorted(deferred):
                        try:
                            t,rs=region_lane(1,1,c,allow_empty=True)
                            if t or rs:
                                run['refreshRegions']=list(dict.fromkeys(run.get('refreshRegions',[])+[c]))
                                raise H.HiraError('dataset-changed',page=1)
                            empty.add(c);errors[c]={'code':'empty','page':1}
                        except H.HiraError as e:
                            if e.code not in T.TRANSIENT|{'budget'}:raise
                            errors[c]={'code':e.code,'page':1,'stalls':errors.get(c,{}).get('stalls',0)+1}
                    deferred.difference_update(empty)
                    target_diag['targetedRegionLane']=region_lane.stats()
                if target_mode in ('auto','coordinates') and locators:
                    repair_independently(audit_root)
                    for fatal in ('auth','quota','key-missing'):
                        if fatal in coord_diag.get('coordinateRecoveryErrors',{}).values():raise H.HiraError(fatal)
                if target_mode in ('region','coordinates'):
                    raise H.HiraError('targeted-wait')
            try:
                if targeted:
                    national_lane=lane(min(6,max_pages),180)
                    try:audit_ids,audit_meta=T.probe_national(audit_root,national_lane,target_diag)
                    finally:target_diag['targetedNationalLane']=national_lane.stats()
                    if len(audit_ids)!=national:
                        if target_mode=='national':raise H.HiraError('targeted-wait')
                        phase='targeted-type-audit'
                        part_lane=lane(max_pages,max(0,max_seconds-(time.monotonic()-start)-600))
                        gate_lane=None
                        def gate_request(*args,**kwargs):
                            nonlocal gate_lane
                            if gate_lane is None:gate_lane=lane(22,300)
                            return gate_lane(*args,**kwargs)
                        try:
                            audit_ids=T.partition_audit(audit_root,rows,audit_ids,part_lane,gate_request,target_diag)
                            partition_used=True
                        finally:target_diag['targetedPartitionLane']=part_lane.stats()
                else:
                    audit_ids,audit_meta=audit_national(audit_root,entry,audit_request,national)
            except H.HiraError as e:
                if e.code=='dataset-changed':
                    run['refreshRegions']=list(regions)
                    if targeted and phase=='resume-missing-pages':
                        am=H.load(audit_root/'meta.json');am['state']='restart';H.atomic(audit_root/'meta.json',am)
                if not targeted and locators and e.code in {'timeout','network','server','budget','regional-incomplete'}:
                    repair_independently(audit_root)
                raise
            missing=len(audit_ids-seen);unexpected=len(seen-audit_ids)
            verification={'nationalIdentityMatch':missing==unexpected==0,'missingRecords':missing,'unexpectedRecords':unexpected,'duplicateRecords':0}
            if missing or unexpected:
                # A discrepancy may be caused by nationwide drift, not just
                # stale regional rows. Recheck the conflicting nationwide
                # page(s) before invalidating regional checkpoints.
                extras=audit_ids-seen;changed_pages=[]
                suspect=[]
                for p in sorted(map(int,audit_meta['pages'])):
                    rs=H.load(audit_root/f'page-{p:04d}.json')
                    if {r['id'] for r in rs}&extras:suspect.append(p)
                for p in suspect[:3]:
                    try:t,fresh=request_full_page(audit_request,p,audit_meta['size'],national)
                    except H.HiraError as e:
                        if e.code in {'dataset-changed','duplicate','page-mismatch'}:
                            audit_meta['state']='restart';H.atomic(audit_root/'meta.json',audit_meta)
                            run['refreshRegions']=list(regions)
                        raise
                    cached=H.load(audit_root/f'page-{p:04d}.json')
                    if t!=national or H.membership(fresh)!=H.membership(cached):changed_pages.append(p)
                if changed_pages:
                    audit_meta['state']='restart';H.atomic(audit_root/'meta.json',audit_meta)
                    run['refreshRegions']=list(regions)
                    raise H.HiraError('dataset-changed',progress={'auditChangedPages':changed_pages})
                affected=sorted(c for c,ids in partition_ids.items() if ids-audit_ids)
                for c in affected:
                    m=H.load(base/c/'meta.json');m['state']='restart';H.atomic(base/c/'meta.json',m)
                    errors[c]={'code':'identity-mismatch','page':1}
                verification['repairRegions']=affected
                raise H.HiraError('identity-mismatch',progress=verification)
        phase='coordinate-recovery'
        if targeted and coord_diag:
            # Reuse saved positive evidence without another network budget.
            target_diag['targetedCoordinatePasses']=1
            def no_more(*args,**kwargs):raise H.HiraError('budget')
            previous_diag=coord_diag
            am=H.load(audit_root/'meta.json')
            gen=H.digest([regional_generation,am.get('startedAt'),am.get('firstHash'),am.get('total')])
            valid,bad,coord_diag=M.repair_checkpoint(base,rows,locators,audit_rows,audit_index,no_more,gen,target_lookup=no_more)
            coord_diag['coordinateRecoveryErrors']=previous_diag.get('coordinateRecoveryErrors',{})
        else:
            valid,bad=repair_independently(audit_root if audit_meta is not None else None)
        if any(c in {'dataset-changed','duplicate','page-mismatch'} for c in coord_diag.get('coordinateRecoveryErrors',{}).values()):
            raise H.HiraError('dataset-changed')
        # Do not convert authentication or quota failures into a successful
        # medical release; these require a later valid request.
        for fatal in ('auth','quota','key-missing'):
            if fatal in coord_diag.get('coordinateRecoveryErrors',{}).values():raise H.HiraError(fatal)
        verification.update(coord_diag)
        if audit_meta is not None:
            phase='final-national-probe'
            # Only here must the fresh first and last page succeed. An outage
            # retains all 160 locally checked pages for the next attempt.
            if targeted and partition_used:
                # Fresh nationwide count + first anchor plus the independently
                # checked type sets. Do NOT claim a fetched last national page.
                final_lane=lane(5,120)
                t,rs=final_lane(1,1,None)
                cached=H.load(audit_root/'page-0001.json')
                if t!=national or len(rs)!=1 or rs[0]['id']!=cached[0]['id']:
                    raise H.HiraError('dataset-changed',page=1)
                target_diag['targetedFreshNationalAnchor']=True
                target_diag['nationalAuditMethod']='national+type-filter'
            final_audit_request=lane(16,180) if targeted else audit_request
            for page in ([] if targeted and partition_used else sorted({1,math.ceil(national/audit_meta['size'])})):
                try:
                    t,rs=request_full_page(final_audit_request if targeted else audit_request,page,audit_meta['size'],national)
                except H.HiraError as e:
                    if e.code in {'dataset-changed','duplicate','page-mismatch'}:
                        run['refreshRegions']=list(regions)
                        audit_meta['state']='restart';H.atomic(audit_root/'meta.json',audit_meta)
                    raise
                cached=H.load(audit_root/f'page-{page:04d}.json')
                if t!=national or H.membership(rs)!=H.membership(cached):
                    run['refreshRegions']=list(regions)
                    audit_meta['state']='restart';H.atomic(audit_root/'meta.json',audit_meta)
                    raise H.HiraError('dataset-changed',page=page)
        phase='final-regional-probe'
        # Recheck fresh region first pages after the independent audit.
        # Timeout on the unresolved filter is only allowed as a separate
        # warning when complete, independent NATIONAL ID sets exactly match.
        final_region_lane=lane(len(regions)+1,360) if targeted else None
        for code in regions:
            if code in empty or code in deferred:
                try:t,first=(final_region_lane(1,1,code,allow_empty=True) if targeted else request(1,1,code,True,once=True))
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
                m=H.load(base/code/'meta.json');t,first=(final_region_lane(1,m['size'],code) if targeted else request(1,m['size'],code))
                if t!=m['total'] or H.membership(first)!=m['firstHash']:
                    m['state']='restart';H.atomic(base/code/'meta.json',m)
                    errors[code]={'code':'dataset-changed','page':1}
                    raise H.HiraError('dataset-changed',page=1)
        # An exact nationwide identity audit may publish the located subset
        # plus the explicit unlocated roster, NOT a false 100% map result.
        safe_partial=bool(verification.get('nationalIdentityMatch') and bad and bad<=100 and bad/national<=.005)
        if not valid or (bad/national>min(.05,max(0,float(entry.get('maxRejectedFraction',0)))) and not safe_partial):
            raise H.HiraError('coordinates',progress={**verification,'validRecords':len(valid),'rejectedRecords':bad})
        for code in empty:errors.pop(code,None)
        resolved.update(empty)
        run['resolvedEmptyRegions']=sorted(resolved);run['indirectCoverageRegions']=sorted(indirect)
        verification.update(nationalCoverageComplete=bool(verification.get('nationalIdentityMatch')),coordinatePartialAllowed=safe_partial)
        phase='publication-ready'
        run['verification']=verification
        H.atomic(base/'run.json',run)
        message='전국 원본 기관 ID 전수 일치' if verification.get('nationalIdentityMatch') else '전국 및 시·도별 원본 건수·중복 검증 완료'
        if targeted and partition_used:message+=' · 전국 페이지 및 종별 독립 대조 (원본 페이지 완성률 별도)'
        if indirect:message+=' · 지역 응답 오류 별도 기록'
        if bad:message+=' · 좌표 미확인 별도 보존'
        return valid,bad,{**progress(),**verification,'checkpointOnly':False,'code':'ok','message':message,'collectedRecords':national,'expectedRecords':national,'validRecords':len(valid),'rejectedRecords':bad}
    except H.HiraError as e:fail(e)


def request_full_page(request,page,size,total):
    return A.fresh_page(request,page,size,total)

def audit_national(root,entry,request,national):
    """Resume locally hashed pages; defer fresh first/last probes to final gate."""
    stall=read_run(root)
    try:size=int(H.load(root/'meta.json')['size'])
    except (OSError,ValueError,TypeError,KeyError):size=max(100,min(1000,int(entry.get('pageSize',500))))
    try:
        m,pages,seen=H.resume_local(root)
    except H.HiraError:
        # No usable local generation: require a genuine initial API response.
        try:t,first=request(1,size,None)
        except H.HiraError as e:
            if e.code not in A.RETRY:raise
            t,first=request_full_page(request,1,size,national)
        if t!=national:raise H.HiraError('dataset-changed',page=1)
        if t>len(first) and len(first)<size:size=len(first)
        if size<=0 or len(first)!=min(t,size) or math.ceil(t/size)>H.MAX_PAGES:raise H.HiraError('page-mismatch',page=1)
        A.validate(t,0,size,t,first,1)
        m,pages,seen=H.restore(root,t,size,first)
        if 1 not in pages:
            H.store_page(root,m,1,first);pages[1]=first;seen.update(r['id'] for r in first)
    if m['total']!=national:
        m['state']='restart';H.atomic(root/'meta.json',m)
        raise H.HiraError('dataset-changed',page=1)
    t=national;size=m['size'];n=math.ceil(t/size)
    print(f'HIRA national resume {len(pages)}/{n} next={next((p for p in range(1,n+1) if p not in pages),None)}',flush=True)
    adaptive=A.Adaptive(root,m)
    def commit(page,rs):
        # Cross-page ID uniqueness is mandatory even for reconstructed pages.
        ids={r['id'] for r in rs}
        if len(ids)!=len(rs) or ids&seen:raise H.HiraError('duplicate',page=page)
        H.store_page(root,m,page,rs);pages[page]=rs;seen.update(ids);adaptive.finish(page)
        print(f'HIRA national audit {page}/{n} records={len(seen)}/{t}',flush=True)
    try:
        # First sweep: one direct request per new page. Failed pages are isolated.
        # Known failed pages are not re-requested at the same size.
        for page in range(1,n+1):
            if page in pages or adaptive.known_failed(page):continue
            rs=adaptive.direct(page,request)
            if rs is not None:commit(page,rs)
        # Second sweep: recursively fill missing fragments, bounded per page.
        for page in range(1,n+1):
            if page in pages:continue
            rs=adaptive.assemble(page,request)
            if rs is not None:commit(page,rs)
        if len(pages)!=n or len(seen)!=national:
            raise adaptive.last or H.HiraError('regional-incomplete',page=next((p for p in range(1,n+1) if p not in pages),None))
        H.atomic(root/'run.json',{'state':'validated','size':size})
        return seen,m
    except H.HiraError as e:
        if e.code in A.RETRY or e.code in {'budget','regional-incomplete'}:
            stalls=stall.get('stalls',0)+1 if (stall.get('size'),stall.get('page'),stall.get('code'))==(size,e.page,e.code) else 1
            H.atomic(root/'run.json',{'state':'collecting','size':size,'page':e.page,'code':e.code,'stalls':stalls})
        if e.code in {'dataset-changed','duplicate','page-mismatch'}:
            m['state']='restart';H.atomic(root/'meta.json',m)
        raise

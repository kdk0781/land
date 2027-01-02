"""Independent HIRA type-filter audit and bounded recovery, no synthesized pages.
Type-filter proof is distinct from the unfiltered nationwide page proof.
"""
import collections, math, time
import location_hira as H
import location_adaptive as A

# HIRA healthcare organization types, HL7 Korea KR Core code system.
TYPES={'상급종합':'01','상급종합병원':'01','종합병원':'11','병원':'21','요양병원':'28','정신병원':'29',
       '의원':'31','치과병원':'41','치과의원':'51','조산원':'61','보건소':'71','보건지소':'72',
       '보건진료소':'73','모자보건센타':'74','보건의료원':'75','한방종합병원':'91','한방병원':'92','한의원':'93',
       '약국':'81','한약방':'94'}
TRANSIENT={'timeout','network','server'}
def enabled(root):
    try:
        m=H.load(root/'meta.json')
        a=A.Adaptive(root,m)
        return (root/'targeted-probe.json').exists() or sum(v.get('code') in TRANSIENT and v.get('size')==m['size'] for v in a.failures.values())>=3
    except (OSError,ValueError,TypeError,KeyError):return False

class Budget:
    """Each physical call is counted; sustained endpoint errors stop that lane."""
    def __init__(self,fetch,key,sleep,limit,seconds,timeout=25,clock=time.monotonic,trip=3):
        self.fetch=fetch;self.key=key;self.sleep=sleep;self.limit=limit;self.clock=clock
        self.deadline=clock()+seconds;self.timeout=timeout;self.trip=trip
        self.calls=0;self.consecutive=0;self.errors=collections.Counter();self.api_codes=collections.Counter();self.last=None
    def __call__(self,page,size,region=None,*,kind=None,name=None,allow_empty=False,address_sink=None):
        if self.calls>=self.limit or self.clock()>=self.deadline or self.consecutive>=self.trip:
            raise H.HiraError('budget',page=page)
        self.calls+=1
        try:
            kwargs={'timeout':max(1,min(self.timeout,self.deadline-self.clock()))}
            if kind is not None:kwargs['kind']=kind
            if name is not None:kwargs['name']=name
            raw=self.fetch(self.key,page,size,region,**kwargs)
            rows=H.parse(raw,page,size,region,allow_empty=allow_empty,address_sink=address_sink)
            self.consecutive=0
            return rows
        except H.HiraError as e:
            self.last=e;self.errors[e.code]+=1
            if e.api_code:self.api_codes[e.api_code]+=1
            if e.code in TRANSIENT:
                self.consecutive+=1
                if self.consecutive<self.trip:self.sleep(min(2**self.consecutive,max(0,self.deadline-self.clock())))
            raise
    def stats(self):
        return {'calls':self.calls,'errors':dict(self.errors),'apiCodes':dict(self.api_codes),'circuitOpen':self.consecutive>=self.trip}

def type_members(rows):
    result={}
    for r in rows:
        code=TYPES.get(r['extra'])
        if not code:raise H.HiraError('response-format')
        result.setdefault(code,set()).add(r['id'])
    return result

def partition_audit(root,regional_rows,national_ids,request,probe,diagnostic):
    """Compare every missing type's COMPLETE independently fetched ID set
    with the regional set. Raw national pages and type pages never mix.
    Revalidate partition first pages and live national count before release.
    """
    groups=type_members(regional_rows)
    all_ids={r['id'] for r in regional_rows}
    if not national_ids<=all_ids:raise H.HiraError('identity-mismatch')
    missing=all_ids-national_ids
    codes=sorted(c for c,ids in groups.items() if ids&missing)
    generation=H.digest(sorted((r['id'],r['extra']) for r in regional_rows))
    base=root/'targeted-types'/generation
    completed=set();covered=set(national_ids);errors={}
    def update():
        diagnostic.update(targetedMethod='national+type-filter',targetedRequiredTypes=codes,
            targetedCompletedTypes=sorted(completed),targetedVerifiedIds=len(covered),
            targetedExpectedIds=len(all_ids),targetedRemainingIds=len(all_ids-covered),
            targetedTypeErrors=dict(errors))
    def inspect(c):
        folder=base/c
        try:
            m,pages,ids=H.resume_local(folder)
            if m['total']!=len(groups[c]) or not ids<=groups[c] or any(TYPES.get(r['extra'])!=c for p in pages.values() for r in p):
                raise H.HiraError('identity-mismatch')
            if len(ids)==m['total']:
                completed.add(c);covered.update(ids)
            return m,pages,ids
        except H.HiraError as e:
            if e.code!='checkpoint-invalid':raise
            # Existing corrupt/incomplete metadata must not be counted.
            return None,{},set()
    for c in codes:inspect(c)
    update()
    # Shorter partitions first, so a large stalled category cannot monopolize.
    order=sorted((c for c in codes if c not in completed),key=lambda c:len(groups[c]))
    try:cursor=int(H.load(base/'cursor.json')['cursor'])
    except (OSError,ValueError,TypeError,KeyError):cursor=0
    if order:
        position=cursor%len(order);order=order[position:]+order[:position]
        H.atomic(base/'cursor.json',{'cursor':cursor+1})
    for c in order:
        folder=base/c
        try:
            m,pages,ids=inspect(c)
            if m is None:
                size=500;t,rs=request(1,size,None,kind=c)
                if t!=len(groups[c]):raise H.HiraError('dataset-changed')
                A.validate(t,0,size,t,rs,1)
                if any(TYPES.get(r['extra'])!=c for r in rs) or not {r['id'] for r in rs}<=groups[c]:raise H.HiraError('identity-mismatch')
                m=H.fresh(folder,t,size,rs);H.store_page(folder,m,1,rs);pages={1:rs};ids={r['id'] for r in rs}
            t=m['total'];size=m['size']
            for p in range(1,math.ceil(t/size)+1):
                if p in pages:continue
                pt,rs=request(p,size,None,kind=c)
                A.validate(t,(p-1)*size,size,pt,rs,p)
                new={r['id'] for r in rs}
                if any(TYPES.get(r['extra'])!=c for r in rs) or not new<=groups[c] or new&ids:raise H.HiraError('identity-mismatch')
                H.store_page(folder,m,p,rs);ids.update(new)
            if ids!=groups[c]:raise H.HiraError('identity-mismatch')
            completed.add(c);covered.update(ids);update()
        except H.HiraError as e:
            errors[c]=e.code;update()
            if e.code in {'dataset-changed','identity-mismatch','duplicate','page-mismatch'}:
                try:
                    stale=H.load(folder/'meta.json');stale['state']='restart';H.atomic(folder/'meta.json',stale)
                except (OSError,ValueError,KeyError):pass
            if e.code not in TRANSIENT:raise
    if covered!=all_ids:raise H.HiraError('targeted-wait')
    # Fresh independent evidence at the gate; no status 100 until this passes.
    for c in codes:
        m=H.load(base/c/'meta.json');t,rs=probe(1,m['size'],None,kind=c)
        A.validate(m['total'],0,m['size'],t,rs,1)
        if H.membership(rs)!=m['firstHash'] or any(TYPES.get(r['extra'])!=c for r in rs):
            m['state']='restart';H.atomic(base/c/'meta.json',m)
            raise H.HiraError('dataset-changed',page=1)
    diagnostic['targetedTypeProofComplete']=True
    return covered

def lookup_coordinate(row,region,request):
    """Exact hashed ID and name confirmation via documented yadmNm filter."""
    addresses={}
    t,rs=request(1,100,region,name=row['name'],address_sink=addresses)
    # Never accept incomplete ambiguous result sets.
    if t>100 or len(rs)!=t:raise H.HiraError('page-mismatch')
    for candidate in rs:
        if candidate['id']==row['id'] and candidate['name']==row['name'] and candidate['extra']==row['extra']:
            if H.coordinate_ok(candidate):
                return {**row,'lat':float(candidate['lat']),'lon':float(candidate['lon']),'coordinateSource':'HIRA 원본 재조회'}
            import location_medical_repair as M
            xy=M.geocode_address(addresses.get(row['id']))
            if xy:return {**row,'lat':xy[0],'lon':xy[1],'coordinateSource':'VWorld 주소 대표점'}
    return None

def probe_national(root,request,diagnostic):
    """Try alternate aligned sizes before a bounded direct page sweep.
    Commit only source rows aligned to original page geometry."""
    m,pages,seen=H.resume_local(root);size=m['size'];total=m['total'];n=math.ceil(total/size)
    missing=[p for p in range(1,n+1) if p not in pages]
    a=A.Adaptive(root,m);attempts=[]
    def commit(p,rs):
        ids={r['id'] for r in rs}
        if p in pages:
            if H.membership(rs)!=H.membership(pages[p]):raise H.HiraError('dataset-changed',page=p)
            return
        if len(ids)!=len(rs) or ids&seen:raise H.HiraError('duplicate',page=p)
        H.store_page(root,m,p,rs);pages[p]=rs;seen.update(ids);a.finish(p)
    def query(p,w):
        try:
            t,rs=request(p,w,None)
            A.validate(total,(p-1)*w,w,t,rs,p)
            attempts.append({'page':p,'size':w,'code':'ok'})
            return rs
        except H.HiraError as e:
            attempts.append({'page':p,'size':w,'code':e.code})
            if e.code not in TRANSIENT|{'parameter','budget'}:raise
            return None
    try:
        if missing:
            # Rotate the starting page across runs; prioritize the tail too.
            state=RSTATE(root);cursor=int(state.get('cursor',0))
            first=missing[cursor%len(missing)];state['cursor']=cursor+1;H.atomic(root/'targeted-probe.json',state)
            if size==500:
                p=(first-1)//2+1;rs=query(p,1000)
                if rs is not None:
                    start=(p-1)*2+1
                    # Validate both halves before committing either.
                    chunks=[(q,rs[(q-start)*size:(q-start+1)*size]) for q in range(start,min(start+2,n+1))]
                    for q,chunk in chunks:
                        A.validate(total,(q-1)*size,size,total,chunk,q)
                        ids={r['id'] for r in chunk}
                        if q in pages and H.membership(chunk)!=H.membership(pages[q]):raise H.HiraError('dataset-changed',page=q)
                        if q not in pages and ids&seen:raise H.HiraError('duplicate',page=q)
                    for q,chunk in chunks:commit(q,chunk)
                if first not in pages:
                    half=250;o=(first-1)*size
                    for pos in range(o,min(o+size,total),half):
                        if a.cache(pos,half) is None:
                            fragment=query(pos//half+1,half)
                            if fragment is not None:a.store(pos,half,fragment)
                    parts=[a.cache(pos,half) for pos in range(o,min(o+size,total),half)]
                    if all(v is not None for v in parts):commit(first,[r for v in parts for r in v])
            for p in dict.fromkeys([first,*missing[::-1]]):
                if p in pages:continue
                rs=query(p,size)
                if rs is not None:commit(p,rs)
                if len(attempts)>=6 or attempts[-1]['code']=='budget':break
        return seen,m
    finally:diagnostic.update(targetedNationalProbes=attempts,targetedNationalProbeCursor=RSTATE(root).get('cursor',0))

def RSTATE(root):
    try:return H.load(root/'targeted-probe.json')
    except (OSError,ValueError,TypeError):return {}

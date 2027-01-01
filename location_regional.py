"""Independent HIRA regional checkpoints. Never merge unverified nationwide pages."""
import datetime, math, time
from pathlib import Path
import location_hira as H

# HIRA's own six-digit regional codes, not MOLIT administrative codes.
REGIONS=('110000','210000','220000','230000','240000','250000','260000',
         '310000','320000','330000','340000','350000','360000','370000','380000','390000','410000')
TRANSIENT={'timeout','network','server','region-mismatch','dataset-changed','duplicate','page-mismatch','empty'}
def region_page(fetch,key,page,size,code,sleep):
    for i in range(3):
        try:return H.parse(fetch(key,page,size,code),page,size,code)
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
    def request(page,size,code):
        nonlocal calls
        if calls>=max_pages or time.monotonic()-start>=max_seconds:raise H.HiraError('budget',page=page)
        calls+=1
        if code is None:return H.request_page(key,page,size,lambda k,p,s:fetch(k,p,s,None),sleep)
        return region_page(fetch,key,page,size,code,sleep)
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
              'completedRegions':len(complete),'expectedRegions':len(regions),
              'regionalPages':sum(p['completedPages'] for p in valid),
              'regionalErrors':dict(errors),'checkpointOnly':True,
              'legacyRecords':legacy.get('collectedRecords',0),'legacyPages':legacy.get('completedPages',0)}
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
        if saved and saved['completedPages']==saved['expectedPages'] and code not in errors and recent(rroot):
            continue  # Recheck every completed region before publication.
        try:
            try:size=int(H.load(rroot/'meta.json')['size'])
            except (OSError,ValueError,KeyError,TypeError):size=200
            last=errors.get(code,{})
            if last.get('stalls',0)>=2 and last.get('code') in {'timeout','network','server'} and size>100:size=100
            try:t,first=request(1,size,code)
            except H.HiraError as e:
                if e.code not in {'timeout','network','server','parameter'} or size<=100:raise
                size=100;t,first=request(1,size,code)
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
            if e.code not in TRANSIENT:fail(e)
        finally:H.atomic(base/'run.json',run)
    if progress()['completedRegions']!=len(regions):fail(H.HiraError('regional-incomplete'))
    # Final check: current nationwide count, every region's first page and
    # total, exact sum, no duplicate institutions across partitions.
    seen=set();rows=[]
    try:
        national=request(1,1,None)[0];run['nationalTotal']=national
        for code in regions:
            rroot=base/code;m=H.load(rroot/'meta.json')
            t,first=request(1,m['size'],code)
            if t!=m['total'] or H.membership(first)!=m['firstHash']:
                m['state']='restart';H.atomic(rroot/'meta.json',m)
                errors[code]={'code':'dataset-changed','page':1}
                raise H.HiraError('dataset-changed',page=1)
            for page in range(1,math.ceil(t/m['size'])+1):
                rs=H.load(rroot/f'page-{page:04d}.json')
                ids={r['id'] for r in rs}
                if len(ids)!=len(rs) or ids&seen:raise H.HiraError('duplicate',page=page)
                seen.update(ids);rows.extend(rs)
        if len(seen)!=national:raise H.HiraError('dataset-changed',progress={'regionalUniqueRecords':len(seen),'expectedRecords':national})
        valid=[{**r,'lat':float(r['lat']),'lon':float(r['lon'])} for r in rows if H.coordinate_ok(r)]
        bad=len(rows)-len(valid)
        if not valid or bad/national>min(.05,max(0,float(entry.get('maxRejectedFraction',0)))):
            raise H.HiraError('coordinates',progress={'validRecords':len(valid),'rejectedRecords':bad})
        H.atomic(base/'run.json',run)
        return valid,bad,{**progress(),'checkpointOnly':False,'code':'ok','message':'전국 및 시·도별 원본 건수·중복 검증 완료','collectedRecords':national,'expectedRecords':national,'validRecords':len(valid),'rejectedRecords':bad}
    except H.HiraError as e:fail(e)

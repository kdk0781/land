"""Coordinate recovery from matching HIRA institution IDs, without guessing positions."""
import json, os, re, math
from urllib.parse import urlencode
from urllib.request import Request, build_opener
import location_hira as H

def normalized(s):
    return re.sub(r'\s+', '', str(s)).casefold()

def geocode_address(address):
    """Optional VWorld representative address point; exact returned address only."""
    key=os.environ.get('VWORLD_API_KEY','')
    if not key or os.environ.get('LOCATION_GEOCODE_ALLOWED')!='true' or not address:return None
    for kind in ('ROAD','PARCEL'):
        try:
            params={'service':'address','request':'getCoord','version':'2.0','crs':'EPSG:4326','address':address,'type':kind,'format':'json','key':key}
            url='https://api.vworld.kr/req/address?'+urlencode(params)
            with build_opener(H.NoRedirect()).open(Request(url,headers={'User-Agent':'RealDash-Location/3.7.7'}),timeout=15) as f:
                raw=f.read(1024*1024+1)
            if len(raw)>1024*1024:continue
            d=json.loads(raw)['response']
            if d.get('status')!='OK' or normalized(d.get('refined',{}).get('text',''))!=normalized(address):continue
            p=d['result']['point'];candidate={'lat':p['y'],'lon':p['x'],'name':'address'}
            if H.coordinate_ok(candidate):return float(p['y']),float(p['x'])
        except Exception:continue  # Never log credentials or returned freeform strings.
    return None

def repair(rows,locators,audit_rows,audit_index,request,relocate=False):
    repaired=0;from_hira=0;from_geocode=0;unlocated=[];valid=[];cache={};attempts=0;drift=set();relocated=0
    def refresh(locator):
        code,page,size,total,ids=locator;k=(code,page,size)
        if k not in cache:
            addresses={}
            try:
                t,rs=request(page,size,code,once=True,address_sink=addresses)
                if not relocate and (t!=total or {r['id'] for r in rs}!=ids or len(rs)!=len(ids)):
                    raise H.HiraError('dataset-changed',page=page)
                if t<=0 or len(rs)!=min(size,t-(page-1)*size) or len({r['id'] for r in rs})!=len(rs):
                    raise H.HiraError('page-mismatch',page=page)
                changed=t!=total or {r['id'] for r in rs}!=ids
                if changed:
                    if not relocate:raise H.HiraError('dataset-changed',page=page)
                    drift.add(k)
                cache[k]=({r['id']:r for r in rs},addresses)
            except H.HiraError as e:
                if e.code in ('auth','quota','budget','key-missing','dataset-changed','duplicate','page-mismatch'):raise
                cache[k]=({}, {})
        return cache[k]
    for r in rows:
        ident=r['id'];candidate=dict(r)
        if not H.coordinate_ok(candidate) and attempts<100:
            attempts+=1
            alt=audit_rows.get(ident)
            # Same stable HIRA ID and unchanged institution name; no name-only matches.
            if alt and alt['name']==r['name'] and H.coordinate_ok(alt):
                candidate={**r,'lat':alt['lat'],'lon':alt['lon'],'coordinateSource':'HIRA 전국 원본'};from_hira+=1
            else:
                addresses=[]
                for locator in ((locators.get(ident),audit_index.get(ident)) if relocate else (audit_index.get(ident),locators.get(ident))):
                    if locator is None:continue
                    code,page,size,total,ids=locator
                    targets=[locator]
                    if relocate:
                        # Prefer the saved regional position; inspect adjacent
                        # pages only when the current page no longer has the ID.
                        targets.extend((code,q,size,total,set()) for q in (page-1,page+1) if 1<=q<=math.ceil(total/size))
                    for target in targets:
                        fresh,addr=refresh(target);a=fresh.get(ident)
                        if not a or a['name']!=r['name']:
                            # Without evidence of page drift, adjacent requests
                            # would waste the independent coordinate budget.
                            if target==locator and (target[0],target[1],target[2]) not in drift:break
                            continue
                        if H.coordinate_ok(a):
                            candidate={**r,'lat':a['lat'],'lon':a['lon'],'coordinateSource':'HIRA 원본 재조회'};from_hira+=1
                            if (target[0],target[1],target[2]) in drift:relocated+=1
                        if addr.get(ident):addresses.append(addr[ident])
                        break
                    if H.coordinate_ok(candidate):break
                if not H.coordinate_ok(candidate) and addresses and len({normalized(a) for a in addresses})==1:
                    xy=geocode_address(addresses[0])
                    if xy:
                        candidate={**r,'lat':xy[0],'lon':xy[1],'coordinateSource':'VWorld 주소 대표점'};from_geocode+=1
            if H.coordinate_ok(candidate):repaired+=1
        if H.coordinate_ok(candidate):valid.append({**candidate,'lat':float(candidate['lat']),'lon':float(candidate['lon'])})
        else:unlocated.append({'id':ident,'name':r['name'],'extra':r['extra'],'reason':'coordinates-unavailable'})
    return valid,len(unlocated),{'coordinateRepaired':repaired,'coordinateRecoveredHira':from_hira,'coordinateRecoveredGeocode':from_geocode,'coordinateUnresolved':len(unlocated),'unlocatedInstitutions':unlocated[:100],'coordinatePageDrift':len(drift),'coordinateRelocated':relocated}

def repair_checkpoint(root,rows,locators,audit_rows,audit_index,request,generation,target_lookup=None):
    """Save positive coordinate evidence separately; never mutate raw HIRA pages.
    A failed lookup is not a negative cache. Retry missing rows on later runs.
    """
    p=root/'coordinate-recovery.json'
    try:
        doc=H.load(p)
        if doc.get('schema')!=1 or doc.get('generation')!=generation:raise ValueError()
        saved=doc['records']
        cursor=int(doc.get('cursor',0))
        if not isinstance(saved,dict):raise ValueError()
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        saved={};cursor=0
    allowed={'HIRA 전국 원본','HIRA 원본 재조회','VWorld 주소 대표점'}
    output=[];pending=[];errors={};from_hira=from_geocode=0;verified={};attempts=0;drift_count=0;relocated_count=0
    bad_rows=[r for r in rows if not H.coordinate_ok(r)]
    offset=cursor%max(1,len(bad_rows));next_cursor=cursor+1
    ordered=bad_rows[offset:]+bad_rows[:offset]+[r for r in rows if H.coordinate_ok(r)]
    for r in ordered:
        ident=r['id']
        if H.coordinate_ok(r):
            output.append({**r,'lat':float(r['lat']),'lon':float(r['lon'])});continue
        fingerprint=H.digest(r); item=saved.get(ident,{})
        if not isinstance(item,dict):item={}
        c=item.get('row',{})
        if not (isinstance(c,dict) and item.get('fingerprint')==fingerprint and H.coordinate_ok(c) and item.get('sha256')==H.digest(c)
                and c.get('id')==ident and c.get('name')==r['name'] and c.get('extra')==r['extra']
                and c.get('coordinateSource') in allowed and H.coordinate_ok(c)):
            c=None
            if attempts<100:
                attempts+=1
                try:
                    if target_lookup is not None:
                        alt=audit_rows.get(ident)
                        if alt and alt['name']==r['name'] and alt['extra']==r['extra'] and H.coordinate_ok(alt):
                            c={**r,'lat':float(alt['lat']),'lon':float(alt['lon']),'coordinateSource':'HIRA 전국 원본'}
                        else:c=target_lookup(r,locators.get(ident))
                    else:
                        v,_,details=repair([r],locators,audit_rows,audit_index,request,relocate=True)
                        drift_count+=details['coordinatePageDrift'];relocated_count+=details['coordinateRelocated']
                        if v:c=v[0]
                except H.HiraError as e:
                    errors[ident]=e.code
            if c:
                saved[ident]={'fingerprint':fingerprint,'row':c,'sha256':H.digest(c)}
                H.atomic(p,{'schema':1,'generation':generation,'records':saved,'cursor':next_cursor})
        if c:
            output.append(c);verified[ident]=saved[ident]
            if c['coordinateSource']=='VWorld 주소 대표점':from_geocode+=1
            else:from_hira+=1
        else:pending.append({'id':ident,'name':r['name'],'extra':r['extra'],'reason':'coordinates-unavailable'})
    H.atomic(p,{'schema':1,'generation':generation,'records':verified,'cursor':next_cursor})
    return output,len(pending),{'coordinateRepaired':from_hira+from_geocode,
        'coordinateRecoveredHira':from_hira,'coordinateRecoveredGeocode':from_geocode,
        'coordinateUnresolved':len(pending),'unlocatedInstitutions':pending[:100],
        'coordinateRecoveryErrors':errors,'coordinateCheckpoint':True,'coordinatePageDrift':drift_count,'coordinateRelocated':relocated_count}

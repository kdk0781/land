"""Coordinate recovery from matching HIRA institution IDs, without guessing positions."""
import json, os, re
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
            with build_opener(H.NoRedirect()).open(Request(url,headers={'User-Agent':'RealDash-Location/3.7.4'}),timeout=15) as f:
                raw=f.read(1024*1024+1)
            if len(raw)>1024*1024:continue
            d=json.loads(raw)['response']
            if d.get('status')!='OK' or normalized(d.get('refined',{}).get('text',''))!=normalized(address):continue
            p=d['result']['point'];candidate={'lat':p['y'],'lon':p['x'],'name':'address'}
            if H.coordinate_ok(candidate):return float(p['y']),float(p['x'])
        except Exception:continue  # Never log credentials or returned freeform strings.
    return None

def repair(rows,locators,audit_rows,audit_index,request):
    repaired=0;from_hira=0;from_geocode=0;unlocated=[];valid=[];cache={};attempts=0
    def refresh(locator):
        code,page,size,total,ids=locator;k=(code,page,size)
        if k not in cache:
            addresses={}
            try:
                t,rs=request(page,size,code,once=True,address_sink=addresses)
                if t!=total or {r['id'] for r in rs}!=ids or len(rs)!=len(ids):
                    raise H.HiraError('dataset-changed',page=page)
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
                for locator in (audit_index.get(ident),locators.get(ident)):
                    if locator is None:continue
                    fresh,addr=refresh(locator);a=fresh.get(ident)
                    if not a or a['name']!=r['name']:continue
                    if H.coordinate_ok(a):
                        candidate={**r,'lat':a['lat'],'lon':a['lon'],'coordinateSource':'HIRA 원본 재조회'};from_hira+=1;break
                    if addr.get(ident):addresses.append(addr[ident])
                if not H.coordinate_ok(candidate) and addresses and len({normalized(a) for a in addresses})==1:
                    xy=geocode_address(addresses[0])
                    if xy:
                        candidate={**r,'lat':xy[0],'lon':xy[1],'coordinateSource':'VWorld 주소 대표점'};from_geocode+=1
            if H.coordinate_ok(candidate):repaired+=1
        if H.coordinate_ok(candidate):valid.append({**candidate,'lat':float(candidate['lat']),'lon':float(candidate['lon'])})
        else:unlocated.append({'id':ident,'name':r['name'],'extra':r['extra'],'reason':'coordinates-unavailable'})
    return valid,len(unlocated),{'coordinateRepaired':repaired,'coordinateRecoveredHira':from_hira,'coordinateRecoveredGeocode':from_geocode,'coordinateUnresolved':len(unlocated),'unlocatedInstitutions':unlocated[:100]}

"""Adaptive nationwide audit. Each fragment is source-derived, aligned, hashed
and bound to its checkpoint generation. Incomplete fragments never count as
completed audit pages or qualify for publication."""
import math,re
import location_hira as H

RETRY={'timeout','network','server'}
SIZES=(100,50,25,10,5)
def next_size(size):
    return next((s for s in SIZES if s<size and size%s==0),None)

def validate(total,offset,size,t,rows,page):
    if t!=total:raise H.HiraError('dataset-changed',page=page)
    if not isinstance(rows,list) or len(rows)!=min(size,total-offset):
        raise H.HiraError('page-mismatch',page=page)
    if any(not isinstance(r,dict) or set(r)!={'id','name','lat','lon','extra'} or not re.fullmatch('[0-9a-f]{24}',r.get('id','')) for r in rows):
        raise H.HiraError('response-format',page=page)
    if len({r['id'] for r in rows})!=len(rows):raise H.HiraError('duplicate',page=page)
    return rows

def fresh_page(request,page,size,total):
    """Fresh verification never relies on cached fragments."""
    def walk(offset,width):
        p=offset//width+1
        try:
            t,rows=request(p,width,None)
            return validate(total,offset,width,t,rows,page)
        except H.HiraError as e:
            sub=next_size(width)
            if e.code not in RETRY or sub is None:
                e.progress.update(auditOriginalPage=page,auditFailedSubpage=p,auditFailedSize=width)
                raise
            rows=[]
            for pos in range(offset,min(offset+width,total),sub):rows.extend(walk(pos,sub))
            return validate(total,offset,width,total,rows,page)
    return total,walk((page-1)*size,size)

class Adaptive:
    # A separate directory per generation protects earlier partial results from
    # changes in total, page geometry, or first-page identity.
    def __init__(self,root,meta):
        self.total=meta['total'];self.size=meta['size'];self.n=math.ceil(self.total/self.size)
        self.generation=H.digest([meta['startedAt'],self.total,self.size,meta['firstHash']])
        self.root=root/'adaptive'/self.generation;self.state_path=self.root/'state.json'
        try:
            self.state=H.load(self.state_path)
            if self.state.get('schema')!=1 or not isinstance(self.state.get('failed'),dict):raise ValueError()
        except (OSError,ValueError,TypeError,AttributeError):self.state={'schema':1,'failed':{}}
        self.failures=self.state['failed']
        self.last=None;self.attempted=set()
    def key(self,o,w):return f'{o}-{w}'
    def path(self,o,w):return self.root/('part-'+self.key(o,w)+'.json')
    def cache(self,o,w):
        try:
            d=H.load(self.path(o,w));rs=d['rows']
            if d['generation']!=self.generation or d['offset']!=o or d['size']!=w or d['sha256']!=H.digest(rs):return None
            return validate(self.total,o,w,self.total,rs,o//self.size+1)
        except (OSError,ValueError,TypeError,KeyError,H.HiraError,AttributeError):return None
    def store(self,o,w,rows):
        H.atomic(self.path(o,w),{'generation':self.generation,'offset':o,'size':w,'rows':rows,'sha256':H.digest(rows)})
        self.failures.pop(self.key(o,w),None);self.save()
    def save(self):H.atomic(self.state_path,self.state)
    def note(self,o,w,e):
        key=self.key(o,w);old=self.failures.get(key,{})
        self.failures[key]={'code':e.code,'page':o//w+1,'size':w,'attempts':int(old.get('attempts',0))+1}
        self.last=H.HiraError(e.code,page=o//w+1,progress={'auditOriginalPage':o//self.size+1,'auditFailedSubpage':o//w+1,'auditFailedSize':w})
        self.save()
    def known_failed(self,p):
        start=(p-1)*self.size
        if self.key(start,self.size) not in self.failures:return False
        for f in self.root.glob('part-*.json'):
            try:o,w=map(int,f.stem.removeprefix('part-').split('-'))
            except ValueError:continue
            if start<=o<start+self.size and self.cache(o,w) is not None:return True
        return False
    def direct(self,p,request):
        o=(p-1)*self.size
        self.attempted.add(self.key(o,self.size))
        try:
            t,rs=request(p,self.size,None)
            return validate(self.total,o,self.size,t,rs,p)
        except H.HiraError as e:
            if e.code not in RETRY:raise
            self.note(o,self.size,e);return None
    def assemble(self,p,request,limit=16):
        """Bounded per-page work; sibling fragments and later pages proceed.
        Failed parent requests are not repeated until their smallest missing
        children have been retried. A cached fragment is never source proof by itself."""
        count=0;base=(p-1)*self.size
        def has_children(o,w):
            for f in self.root.glob('part-*.json'):
                try:po,pw=map(int,f.stem.removeprefix('part-').split('-'))
                except ValueError:continue
                if o<=po<o+w and pw<w and po+pw<=o+w:return True
            return False
        def walk(o,w):
            nonlocal count
            rs=self.cache(o,w)
            if rs is not None:return rs
            sub=next_size(w);key=self.key(o,w)
            can_retry=(w!=self.size and not has_children(o,w))
            if key not in self.attempted and (key not in self.failures or sub is None or can_retry):
                if count>=limit:return None
                count+=1;self.attempted.add(key)
                try:
                    t,rs=request(o//w+1,w,None);rs=validate(self.total,o,w,t,rs,p)
                    if w!=self.size:self.store(o,w,rs)
                    return rs
                except H.HiraError as e:
                    if e.code not in RETRY:raise
                    self.note(o,w,e)
                    if sub is None:return None
            if sub is None:return None
            parts={};complete=True
            positions=list(range(o,min(o+w,self.total),sub))
            # Prioritize less-attempted siblings so one persistently blocked
            # leaf cannot monopolize the bounded work on every run.
            def priority(pos):
                score=0
                for fk,v in self.failures.items():
                    try:fo,fw=map(int,fk.split('-'))
                    except (ValueError,TypeError):continue
                    if pos<=fo<pos+sub and fw<=sub:score+=v.get('attempts',0)
                return score
            for pos in sorted(positions,key=priority):
                part=walk(pos,sub)
                if part is None:complete=False
                else:parts[pos]=part
            if not complete:return None
            rows=[r for pos in positions for r in parts[pos]]
            rs=validate(self.total,o,w,self.total,rows,p)
            if w!=self.size:self.store(o,w,rs)
            return rs
        return walk(base,self.size)
    def finish(self,p):
        start=(p-1)*self.size;end=start+self.size
        for k in list(self.failures):
            try:o,w=map(int,k.split('-'))
            except (ValueError,TypeError):continue
            if start<=o<end:self.failures.pop(k,None)
        self.save()
        # Committed full page is now authoritative. Redundant fragment files
        # remain as backup evidence (never double-counted).
    def summary(self,pages):
        missing=[p for p in range(1,self.n+1) if p not in pages]
        covered=set();valid=0;min_size=None
        for path in self.root.glob('part-*.json'):
            try:o,w=map(int,path.stem.removeprefix('part-').split('-'))
            except ValueError:continue
            if o<0 or w<=0 or o%w or o//self.size+1 not in missing or (o+w-1)//self.size!=o//self.size:continue
            rs=self.cache(o,w)
            if rs is None:continue
            valid+=1;covered.update(range(o,o+len(rs)));min_size=w if min_size is None else min(min_size,w)
        return {'adaptivePendingPages':missing,'adaptivePartialRows':len(covered),'adaptiveSavedFragments':valid,
                'adaptiveSmallestSize':min_size,'adaptiveFailedSlices':len(self.failures)}

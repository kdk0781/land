import tempfile,unittest
from pathlib import Path
import location_hira as H
import location_regional as R
import location_adaptive as A
import location_medical_repair as M
from test_location_regional import response

class AdaptiveTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.total=1100;self.calls=[];self.block=True
        first=H.parse(response(1,500,self.total),1,500)[1]
        m=H.fresh(self.root,self.total,500,first);H.store_page(self.root,m,1,first)
    def tearDown(self):self.temp.cleanup()
    def request(self,p,s,c=None):
        self.calls.append((p,s))
        # One actual source interval unavailable at every query width.
        if self.block and (p-1)*s<=500<p*s:raise H.HiraError('timeout',page=p)
        return H.parse(response(p,s,self.total),p,s)
    def test_failed_page_isolated_partial_fragments_reused(self):
        old=(self.root/'page-0001.json').read_bytes()
        with self.assertRaises(H.HiraError):R.audit_national(self.root,{},self.request,self.total)
        m,pg,ids=H.resume_local(self.root);self.assertEqual(set(pg),{1,3})
        a=A.Adaptive(self.root,m);stats=a.summary(set(pg))
        self.assertEqual(stats['adaptivePendingPages'],[2]);self.assertGreater(stats['adaptivePartialRows'],0)
        self.assertLess(stats['adaptivePartialRows'],500)
        saved=[(int(f.stem.split('-')[1]),int(f.stem.split('-')[2])) for f in a.root.glob('part-*.json')]
        self.block=False;self.calls.clear()
        for _ in range(10):
            try:ids,m=R.audit_national(self.root,{},self.request,self.total);break
            except H.HiraError as e:self.assertIn(e.code,{'regional-incomplete','timeout'})
        else:self.fail('did not reconstruct')
        self.assertEqual(len(ids),1100)
        self.assertEqual((self.root/'page-0001.json').read_bytes(),old)
        self.assertNotIn((3,500),self.calls)
        self.assertTrue(all((o//w+1,w) not in self.calls for o,w in saved))
    def test_fragment_tamper_is_not_counted(self):
        m=H.load(self.root/'meta.json');a=A.Adaptive(self.root,m)
        rs=H.parse(response(6,100,self.total),6,100)[1];a.store(500,100,rs)
        p=a.path(500,100);d=H.load(p);d['rows'][0]['name']='corrupt';H.atomic(p,d)
        self.assertIsNone(a.cache(500,100));self.assertEqual(a.summary({1})['adaptivePartialRows'],0)
    def test_fresh_gate_never_uses_fragment_cache(self):
        m=H.load(self.root/'meta.json');a=A.Adaptive(self.root,m)
        a.store(500,100,H.parse(response(6,100,self.total),6,100)[1])
        with self.assertRaises(H.HiraError):R.request_full_page(self.request,2,500,self.total)
        self.assertIn((6,100),self.calls)
    def test_cross_page_duplicates_block(self):
        def dup(p,s,c=None):
            if p==2 and s==500:return H.parse(response(p,s,self.total,offset=-500),p,s)
            return self.request(p,s,c)
        with self.assertRaises(H.HiraError) as cm:R.audit_national(self.root,{},dup,self.total)
        self.assertEqual(cm.exception.code,'duplicate')
        self.assertEqual(H.load(self.root/'meta.json')['state'],'restart')
    def test_original_total_changed_blocks(self):
        with self.assertRaises(H.HiraError) as cm:R.audit_national(self.root,{},lambda p,s,c: (self.total+1,[]),self.total)
        self.assertEqual(cm.exception.code,'dataset-changed')
        self.assertEqual(H.load(self.root/'meta.json')['state'],'restart')
    def test_relocated_exact_id_and_name_only(self):
        r={'id':'a'*24,'name':'기관','lat':'','lon':'','extra':'의원'}
        other={'id':'b'*24,'name':'기관','lat':'37','lon':'127','extra':'의원'}
        good={**r,'lat':'37.5','lon':'127.1'}
        loc=('110000',1,1,2,{r['id']})
        calls=[]
        def fetch(p,s,c,**kw):calls.append(p);return 2,[other if p==1 else good]
        rows,bad,d=M.repair([r],{r['id']:loc},{},{},fetch,relocate=True)
        self.assertEqual((bad,d['coordinateRelocated']),(0,1));self.assertEqual(rows[0]['lon'],127.1)
        self.assertEqual(calls,[1,2])
        def wrong(p,s,c,**kw):return 2,[other if p==1 else {**good,'name':'다른 기관'}]
        _,bad,_=M.repair([r],{r['id']:loc},{},{},wrong,relocate=True)
        self.assertEqual(bad,1)
    def test_alignment_for_tail_and_sizes(self):
        self.assertEqual(A.next_size(25),5)
        self.assertEqual(A.next_size(50),25)
        self.assertEqual(A.next_size(20),10)

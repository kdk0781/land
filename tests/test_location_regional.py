import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import location_hira as H
import location_regional as R
import location_checkpoint as C
from test_location_hira import xml

REGIONS=('110000','210000')
def response(page,size,total,code=None,offset=0):
    rows=''.join(f'<item><sidoCd>{code or "110000"}</sidoCd><ykiho>ID{n+offset}</ykiho><yadmNm>병원{n}</yadmNm><XPos>127</XPos><YPos>37.5</YPos></item>' for n in range((page-1)*size,min(page*size,total)))
    return f'<response><header><resultCode>00</resultCode></header><body><items>{rows}</items><pageNo>{page}</pageNo><numOfRows>{size}</numOfRows><totalCount>{total}</totalCount></body></response>'.encode()
class RegionalTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'cp'
        self.patch=patch.dict(os.environ,{'LOCATION_DATA_KEY':'test'});self.patch.start()
        self.calls=[];self.national=405;self.block=None;self.wrong=False;self.duplicate=False
    def tearDown(self):self.patch.stop();self.temp.cleanup()
    def fetch(self,key,page,size,code=None):
        self.calls.append((code,page,size))
        if self.block==code and code is not None:raise H.HiraError('timeout',page=page)
        if code is None:return response(page,size,self.national)
        total=203 if code==REGIONS[0] else 202
        return response(page,size,total,REGIONS[0] if self.wrong else code,0 if self.duplicate or code==REGIONS[0] else 203)
    def region(self,limit=200):
        return R.collect_regions(self.root,{},self.fetch,lambda _:None,limit,100,REGIONS)
    def test_preflight_checkpoint_protected(self):
        def f(k,p,s):return xml(p,s)
        with self.assertRaises(H.HiraError):H._collect_legacy(self.root,{'pageSize':100},f,lambda _:None,1,100)
        before=(self.root/'meta.json').read_bytes();self.assertTrue(C.usable(self.root))
        def fail(k,p,s):raise H.HiraError('timeout',page=1)
        with self.assertRaises(H.HiraError) as e:H._collect_legacy(self.root,{'pageSize':100},fail,lambda _:None,10,100)
        self.assertEqual(e.exception.progress['collectedRecords'],100);self.assertEqual(before,(self.root/'meta.json').read_bytes())
    def test_resume_by_region_after_budget(self):
        with self.assertRaises(H.HiraError) as e:self.region(3)
        self.assertEqual(e.exception.code,'budget');self.assertEqual(e.exception.progress['regionalRecords'],203)
        self.calls.clear();rows,bad,d=self.region()
        self.assertEqual((len(rows),bad,d['completedRegions'],d['collectedRecords']),(405,0,2,405))
        self.assertNotIn((REGIONS[0],2,200),self.calls)
        H.consumed(self.root);self.assertEqual(H.load(self.root/'regional'/REGIONS[0]/'meta.json')['state'],'consumed')
    def test_region_failure_keeps_successful_partition(self):
        self.block=REGIONS[0]
        with self.assertRaises(H.HiraError) as e:self.region()
        self.assertEqual(e.exception.progress['regionalRecords'],202);self.assertEqual(e.exception.progress['completedRegions'],1)
        self.block=None;self.calls.clear();self.assertEqual(len(self.region()[0]),405)
        self.assertFalse(any(c==REGIONS[1] and p==2 for c,p,s in self.calls))
    def test_filter_mismatch_refuses_publish(self):
        self.wrong=True
        with self.assertRaises(H.HiraError) as e:self.region()
        self.assertEqual(e.exception.code,'regional-incomplete');self.assertEqual(e.exception.progress['regionalErrors'][REGIONS[1]]['code'],'region-mismatch')
    def test_global_total_mismatch_refuses_publish(self):
        self.national=406
        with self.assertRaises(H.HiraError) as e:self.region()
        self.assertEqual(e.exception.code,'dataset-changed')
    def test_cross_region_duplicate_refuses_publish(self):
        self.duplicate=True
        with self.assertRaises(H.HiraError) as e:self.region()
        self.assertEqual(e.exception.code,'duplicate')
    def test_preserves_prior_generation(self):
        with self.assertRaises(H.HiraError):H._collect_legacy(self.root,{'pageSize':100},lambda k,p,s:xml(p,s),lambda _:None,1,100)
        with self.assertRaises(H.HiraError):H._collect_legacy(self.root,{'pageSize':100},lambda k,p,s:xml(p,s,total=202),lambda _:None,1,100)
        self.assertEqual(H.checkpoint_progress(self.root/'previous')['expectedRecords'],201)
    def test_tampered_checkpoint_rejected(self):
        with self.assertRaises(H.HiraError):self.region(3)
        (self.root/'regional'/REGIONS[0]/'page-0001.json').write_text('[]')
        self.assertFalse(H.checkpoint_progress(self.root/'regional'/REGIONS[0]))
if __name__=='__main__':unittest.main()

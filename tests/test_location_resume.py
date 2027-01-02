"""Resume guard: local pages first, final fresh source gate, independent coordinate evidence."""
import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import location_hira as H
import location_regional as R
import location_medical_repair as M
from test_location_regional import response

CODES=('110000','210000','240000')
class ResumeTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)/'cp'
        self.env=patch.dict(os.environ,{'LOCATION_DATA_KEY':'test','LOCATION_GEOCODE_ALLOWED':'false'});self.env.start()
        self.calls=[];self.block=3;self.block_first=False;self.coordinate_good=False
    def tearDown(self):self.env.stop();self.tmp.cleanup()
    def fetch(self,k,p,s,c=None):
        self.calls.append((c,p,s))
        if c=='240000' or (c is None and ((self.block is not None and (p-1)*s<(self.block)*100 and p*s>(self.block-1)*100) or (self.block_first and p==1))):raise H.HiraError('timeout',page=p)
        raw=response(p,s,405) if c is None else response(p,s,203 if c=='110000' else 202,c,0 if c=='110000' else 203)
        if not self.coordinate_good:
            raw=raw.replace(b'<ykiho>ID0</ykiho><yadmNm>'+ '병원0'.encode()+b'</yadmNm><XPos>127</XPos><YPos>37.5</YPos>',b'<ykiho>ID0</ykiho><yadmNm>'+ '병원0'.encode()+b'</yadmNm><XPos></XPos><YPos></YPos>')
        return raw
    def run_regions(self):
        return R.collect_regions(self.root,{'pageSize':100},self.fetch,lambda _:None,100,100,CODES)
    def seed(self):
        with self.assertRaises(H.HiraError):self.run_regions()
        self.assertEqual(H.checkpoint_progress(self.root/'regional'/'national-audit')['completedPages'],4)
        self.calls.clear()
    def test_first_timeout_does_not_prevent_missing_page_collection(self):
        self.seed();self.block=None;self.block_first=True;self.coordinate_good=True
        first=(self.root/'regional'/'national-audit'/'page-0001.json').read_bytes()
        with self.assertRaises(H.HiraError) as cm:self.run_regions()
        d=cm.exception.progress
        self.assertIsNone(self.calls[0][0])
        self.assertTrue(200<=(self.calls[0][1]-1)*self.calls[0][2]<300)
        self.assertEqual(d['nationalAuditPages'],5)
        self.assertEqual(d['nationalAuditPhase'],'final-national-probe')
        self.assertTrue(d['checkpointOnly']);self.assertNotIn('nationalCoverageComplete',d)
        self.assertEqual(d['coordinateRepaired'],1)
        self.assertEqual(first,(self.root/'regional'/'national-audit'/'page-0001.json').read_bytes())
        self.block_first=False;self.coordinate_good=False;self.calls.clear()
        rows,bad,d=self.run_regions()
        self.assertEqual((len(rows),bad,d['coordinateRepaired']),(405,0,1))
        self.assertTrue(d['nationalCoverageComplete'])
        self.assertNotIn((None,3,100),self.calls)
    def test_coordinate_independent_even_if_audit_page_still_times_out(self):
        self.seed();self.coordinate_good=True
        with self.assertRaises(H.HiraError) as cm:self.run_regions()
        self.assertEqual(cm.exception.progress['nationalAuditPages'],4)
        self.assertEqual(cm.exception.progress['coordinateRepaired'],1)
        self.assertTrue((self.root/'regional'/'coordinate-recovery.json').exists())
        self.coordinate_good=False;self.calls.clear()
        with self.assertRaises(H.HiraError) as cm:self.run_regions()
        self.assertEqual(cm.exception.progress['coordinateRepaired'],1)
    def test_corrupt_local_page_is_never_accepted(self):
        self.seed();a=self.root/'regional'/'national-audit'
        (a/'page-0002.json').write_text('[]')
        with self.assertRaises(H.HiraError):H.resume_local(a)
    def test_final_source_drift_blocks_publication(self):
        self.coordinate_good=True;self.seed();self.block=None
        original=self.fetch
        def drift(k,p,s,c=None):
            if c is None and p==1:return response(p,s,405,offset=1)
            return original(k,p,s,c)
        self.fetch=drift
        with self.assertRaises(H.HiraError) as cm:self.run_regions()
        self.assertEqual(cm.exception.code,'dataset-changed')
        self.assertEqual(cm.exception.progress['nationalAuditPhase'],'final-national-probe')
        self.assertEqual(H.load(self.root/'regional'/'national-audit'/'meta.json')['state'],'restart')
    def test_coordinate_cache_tamper_rejected(self):
        r={'id':'a'*24,'name':'기관','lat':'','lon':'','extra':'의원'}
        alt={**r,'lat':'37.5','lon':'127'}
        M.repair_checkpoint(self.root,[r],{},{r['id']:alt},{},lambda *a,**k:None,'g')
        p=self.root/'coordinate-recovery.json';d=H.load(p);d['records'][r['id']]['row']['lat']=38;H.atomic(p,d)
        _,bad,_=M.repair_checkpoint(self.root,[r],{},{},{},lambda *a,**k:None,'g')
        self.assertEqual(bad,1)

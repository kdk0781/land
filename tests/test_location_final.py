import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import location_hira as H
import location_regional as R
import location_checkpoint as C
import location_guard as G
from test_location_regional import response

CODES=('110000','210000','240000')
class FinalValidationTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'cp'
        self.env=patch.dict(os.environ,{'LOCATION_DATA_KEY':'test'});self.env.start()
        self.calls=[];self.empty='explicit';self.shift=False;self.national=405;self.block_page=None
    def tearDown(self):self.env.stop();self.temp.cleanup()
    def fetch(self,k,p,s,c=None):
        self.calls.append((c,p,s))
        if c is None:
            if self.block_page is not None and (p-1)*s<self.block_page*100 and p*s>(self.block_page-1)*100:raise H.HiraError('timeout',page=p)
            # Same total, different institution IDs in a later page.
            return response(p,s,self.national,offset=1 if self.shift else 0)
        if c=='240000':
            if self.empty=='timeout':raise H.HiraError('timeout',page=p)
            if self.empty=='ambiguous':return b'<response><header><resultCode>00</resultCode></header><body><items/></body></response>'
            if self.empty=='03':return b'<response><header><resultCode>03</resultCode></header></response>'
            return response(p,s,0,c)
        return response(p,s,203 if c=='110000' else 202,c,0 if c=='110000' else 203)
    def run_regions(self,n=100):
        return R.collect_regions(self.root,{'pageSize':100},self.fetch,lambda _:None,n,100,CODES)
    def test_empty_confirmed_exact_ids_and_publication(self):
        self.empty='03'
        rows,bad,d=self.run_regions()
        self.assertEqual((len(rows),bad,d['completedRegions'],d['expectedRecords']),(405,0,3,405))
        self.assertTrue(d['nationalIdentityMatch']);self.assertEqual(d['resolvedEmptyRegions'],['240000'])
        self.assertEqual((d['missingRecords'],d['unexpectedRecords'],d['duplicateRecords']),(0,0,0))
        self.assertFalse(d['checkpointOnly']);self.assertEqual(d['regionalErrors'],{})
        H.consumed(self.root);self.assertEqual(H.load(self.root/'regional'/'national-audit'/'meta.json')['state'],'consumed')
    def test_resume_existing_regional_checkpoint_and_national_audit(self):
        self.empty='timeout';self.block_page=3
        with self.assertRaises(H.HiraError):self.run_regions()
        self.assertTrue(C.usable(self.root));saved=(self.root/'regional'/'110000'/'page-0002.json').read_bytes()
        self.empty='explicit';self.block_page=3;self.calls.clear()
        with self.assertRaises(H.HiraError) as e:self.run_regions()
        self.assertEqual(e.exception.progress['nationalAuditRecords'],305)
        self.assertEqual(e.exception.progress['regionalRecords'],405)
        self.assertTrue(e.exception.progress['checkpointOnly'])
        self.block_page=None;self.calls.clear()
        rows,_,d=self.run_regions();self.assertEqual(len(rows),405);self.assertTrue(d['nationalIdentityMatch'])
        self.assertNotIn((None,2,100),self.calls)
        self.assertNotIn(('110000',2,200),self.calls)
        self.assertEqual(saved,(self.root/'regional'/'110000'/'page-0002.json').read_bytes())
    def test_same_count_different_ids_blocked(self):
        self.shift=True
        with self.assertRaises(H.HiraError) as e:self.run_regions()
        self.assertEqual(e.exception.code,'identity-mismatch')
        self.assertEqual(e.exception.progress['missingRecords'],1)
        self.assertEqual(e.exception.progress['unexpectedRecords'],1)
        self.assertTrue(e.exception.progress['checkpointOnly'])
    def test_ambiguous_xml_is_not_confirmed_empty(self):
        self.empty='ambiguous'
        with self.assertRaises(H.HiraError) as e:self.run_regions()
        self.assertEqual(e.exception.code,'regional-incomplete')
        self.assertEqual(e.exception.progress['resolvedEmptyRegions'],[])
        self.assertEqual(e.exception.progress['emptyCandidates'],[])
    def test_total_mismatch_blocks(self):
        self.national=406
        with self.assertRaises(H.HiraError) as e:self.run_regions()
        self.assertEqual(e.exception.code,'dataset-changed')
    def test_79910_records_17_region_checkpoint(self):
        codes=R.REGIONS; active=[c for c in codes if c!='240000']
        counts=[4994]*15+[5000];self.assertEqual(sum(counts),79910)
        ranges={c:(counts[i],sum(counts[:i])) for i,c in enumerate(active)}
        def fetch(k,p,s,c=None):
            if c is None:return response(p,s,79910)
            if c=='240000':return response(p,s,0,c)
            total,offset=ranges[c];return response(p,s,total,c,offset)
        rows,bad,d=R.collect_regions(self.root,{'pageSize':1000},fetch,lambda _:None,650,100,codes)
        self.assertEqual((len(rows),bad,d['completedRegions']),(79910,0,17))
        self.assertEqual(d['nationalAuditRecords'],79910)
        self.assertTrue(d['nationalIdentityMatch'])
    def test_national_empty_not_valid(self):
        with self.assertRaises(H.HiraError):H.parse(response(1,1,0),1,1,None,True)
    def test_pipeline_publishes_verified_snapshot(self):
        import json
        p=Path(self.temp.name);conf=p/'sources.json';conf.write_text(json.dumps({'medical':{'api':'hira','allowPublish':True,'nationwide':True}}))
        out=p/'location-data'
        with patch.object(H,'collect',side_effect=lambda *a,**k:self.run_regions()):
            m=G.build(out,p/'input',conf,{},0,self.root)
        self.assertEqual(m['sources']['medical']['count'],405)
        self.assertEqual(m['status']['medical'],'ok')
        self.assertTrue(m['sources']['medical']['nationwideDeclared'])
        self.assertEqual(G.stage(out,p/'stage')['sources']['medical']['count'],405)
        self.assertTrue(m['diagnostics']['medical']['nationalIdentityMatch'])
        self.assertEqual(H.load(self.root/'regional'/'run.json')['state'],'consumed')
if __name__=='__main__':unittest.main()

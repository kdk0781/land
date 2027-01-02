"""Tests for independent audit and exact institution coordinate recovery."""
import json,os,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
from xml.sax.saxutils import escape
import location_hira as H
import location_regional as R
import location_medical_repair as M
import location_guard as G
from test_location_regional import response

CODES=('110000','210000','240000')
class SmartRecoveryTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'cp'
        self.env=patch.dict(os.environ,{'LOCATION_DATA_KEY':'test','LOCATION_GEOCODE_ALLOWED':'false'});self.env.start()
        self.calls=[];self.block_page=3;self.empty=False;self.bad=False
    def tearDown(self):self.env.stop();self.temp.cleanup()
    def fetch(self,k,p,s,c=None):
        self.calls.append((c,p,s))
        if c=='240000':
            if self.empty:return response(p,s,0,c)
            raise H.HiraError('timeout',page=p)
        if c is None:
            if self.block_page is not None and (p-1)*s<self.block_page*100 and p*s>(self.block_page-1)*100:raise H.HiraError('timeout',page=p)
            raw=response(p,s,405)
        else:raw=response(p,s,203 if c=='110000' else 202,c,0 if c=='110000' else 203)
        if self.bad:
            raw=raw.replace(b'<ykiho>ID0</ykiho><yadmNm>',b'<ykiho>ID0</ykiho><addr>test address</addr><yadmNm>')
            raw=raw.replace(b'<ykiho>ID0</ykiho><addr>test address</addr><yadmNm>'+ '병원0'.encode()+b'</yadmNm><XPos>127</XPos><YPos>37.5</YPos>',b'<ykiho>ID0</ykiho><addr>test address</addr><yadmNm>'+ '병원0'.encode()+b'</yadmNm><XPos></XPos><YPos></YPos>')
        return raw
    def run_regions(self):
        return R.collect_regions(self.root,{'pageSize':100},self.fetch,lambda _:None,100,100,CODES)
    def test_timeout_does_not_block_audit_or_publication(self):
        with self.assertRaises(H.HiraError) as e:self.run_regions()
        self.assertEqual(e.exception.progress['nationalAuditRecords'],305)
        self.block_page=None;self.calls.clear()
        rows,bad,d=self.run_regions()
        self.assertEqual((len(rows),bad),(405,0))
        self.assertEqual(d['completedRegions'],2)
        self.assertEqual(d['indirectCoverageRegions'],['240000'])
        self.assertEqual(d['regionalErrors']['240000']['code'],'timeout')
        self.assertTrue(d['nationalCoverageComplete'])
        self.assertTrue(d['nationalIdentityMatch'])
        self.assertNotIn((None,2,100),self.calls)
        self.assertTrue(any(c is None and 200<=(p-1)*s<300 for c,p,s in self.calls[:self.calls.index(('240000',1,1))]))
    def test_mismatch_cannot_be_published(self):
        original=self.fetch
        def shifted(k,p,s,c=None):
            if c is None:return response(p,s,405,offset=1)
            return original(k,p,s,c)
        self.fetch=shifted
        with self.assertRaises(H.HiraError) as e:self.run_regions()
        self.assertEqual(e.exception.code,'identity-mismatch')
    def test_recover_exact_id_with_source_provenance(self):
        a={'id':'a'*24,'name':'기관','lat':'','lon':'','extra':'의원'}
        b={**a,'lat':'37.5','lon':'127'}
        valid,bad,d=M.repair([a],{}, {a['id']:b},{},lambda *a,**k:None)
        self.assertEqual((len(valid),bad,d['coordinateRecoveredHira']),(1,0,1))
        self.assertEqual(valid[0]['coordinateSource'],'HIRA 전국 원본')
    def test_address_recovery_requires_matching_institution(self):
        a={'id':'a'*24,'name':'기관','lat':'','lon':'','extra':'의원'}
        loc=(None,1,100,1,{a['id']})
        def read(*a_,**k):
            k['address_sink'][a['id']]='공식 주소';return 1,[a]
        with patch.object(M,'geocode_address',return_value=(37.5,127)) as geocode:
            v,b,d=M.repair([a],{},{},{a['id']:loc},read)
        geocode.assert_called_once_with('공식 주소')
        self.assertEqual((len(v),b,d['coordinateRecoveredGeocode']),(1,0,1))
        self.assertEqual(v[0]['coordinateSource'],'VWorld 주소 대표점')
    def test_coordinate_page_drift_blocks(self):
        a={'id':'a'*24,'name':'기관','lat':'','lon':'','extra':'의원'}
        with self.assertRaises(H.HiraError) as e:
            M.repair([a],{},{},{a['id']:(None,1,100,1,{a['id']})},lambda *a,**k:(2,[]))
        self.assertEqual(e.exception.code,'dataset-changed')
    def test_partial_coordinate_roster_is_published_not_falsely_complete(self):
        self.block_page=None;self.bad=True
        p=Path(self.temp.name);conf=p/'sources.json';conf.write_text(json.dumps({'medical':{'api':'hira','allowPublish':True,'nationwide':True}}))
        out=p/'location-data'
        with patch.object(H,'collect',side_effect=lambda *a,**k:self.run_regions()):
            m=G.build(out,p/'input',conf,{},0,self.root)
        self.assertEqual(m['status']['medical'],'partial')
        s=m['sources']['medical'];self.assertEqual(s['count'],404)
        self.assertEqual(s['identityVerifiedRecords'],405)
        self.assertEqual(len(s['unlocatedInstitutions']),1)
        self.assertFalse(s['nationwideDeclared'])
        self.assertEqual(G.stage(out,p/'stage')['sources']['medical']['count'],404)
        self.assertEqual(H.load(self.root/'regional'/'run.json')['state'],'collecting')
        # Tampering with the roster must prevent staging.
        s['unlocatedInstitutions'][0]['id']=next(iter(G.file_records(out,'medical')))['id']
        G.dump(out/'manifest.json',m)
        self.assertNotIn('medical',G.stage(out,p/'stage2')['sources'])

    def test_stalled_page_split_preserves_prior_page(self):
        root=self.root/'regional'/'national-audit';total=1100;size=500
        first=H.parse(response(1,size,total),1,size)[1]
        m=H.fresh(root,total,size,first);H.store_page(root,m,1,first)
        before=(root/'page-0001.json').read_bytes()
        calls=[]
        def request(p,s,c=None):
            calls.append((p,s))
            if (p,s)==(2,500):raise H.HiraError('timeout',page=p)
            return H.parse(response(p,s,total),p,s)
        ids,meta=R.audit_national(root,{},request,total)
        self.assertEqual(len(ids),1100);self.assertEqual(meta['size'],500)
        self.assertEqual((root/'page-0001.json').read_bytes(),before)
        self.assertIn((6,100),calls);self.assertIn((10,100),calls)

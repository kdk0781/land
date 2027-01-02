import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import location_hira as H
import location_guard as G

def xml(page,size,total=201,bad=0):
    items=[]
    for n in range((page-1)*size,min(page*size,total)):
        lat='0' if n<bad else '37.5'
        items.append(f'<item><ykiho>unique{n}</ykiho><yadmNm>병원{n}</yadmNm><XPos>127</XPos><YPos>{lat}</YPos><clCdNm>의원</clCdNm></item>')
    return (f'<response><header><resultCode>00</resultCode></header><body><items>{"".join(items)}</items><pageNo>{page}</pageNo><numOfRows>{size}</numOfRows><totalCount>{total}</totalCount></body></response>').encode()
class HiraTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name)/'checkpoint';self.calls=[]
        self.env=patch.dict(os.environ,{'LOCATION_DATA_KEY':'test%2Bkey%3D'});self.env.start()
    def tearDown(self):self.env.stop();self.t.cleanup()
    def fetch(self,key,page,size):
        self.assertEqual(key,'test+key=');self.calls.append(page);return xml(page,size)
    def collect(self,**kw):
        return H.collect(self.root,{'pageSize':100,'maxRejectedFraction':.05},self.fetch,lambda _:None,**kw)
    def test_resume_and_complete(self):
        with self.assertRaises(H.HiraError) as a:self.collect(max_pages=1)
        self.assertEqual(a.exception.code,'budget');self.assertEqual(a.exception.progress['collectedRecords'],100)
        self.assertTrue((self.root/'page-0001.json').exists())
        self.calls.clear();rs,bad,d=self.collect()
        self.assertEqual((len(rs),bad,d['expectedPages']),(201,0,3));self.assertEqual(self.calls,[1,2,3,1])
        self.assertNotIn('unique0',(self.root/'page-0001.json').read_text())
        self.assertNotIn('test+key=',str(list(self.root.rglob('*'))))
        H.consumed(self.root);self.assertEqual(H.load(self.root/'meta.json')['state'],'consumed')
    def test_tamper_restores_fresh(self):
        with self.assertRaises(H.HiraError):self.collect(max_pages=1)
        (self.root/'page-0001.json').write_text('[]')
        with self.assertRaises(H.HiraError) as a:self.collect(max_pages=1)
        self.assertEqual(a.exception.code,'budget')
        self.assertEqual(len(H.load(self.root/'page-0001.json')),100)
    def test_errors_classified(self):
        for code,expected in [('30','auth'),('22','quota'),('10','parameter'),('05','timeout')]:
            with self.assertRaises(H.HiraError) as a:H.parse(f'<OpenAPI_ServiceResponse><cmmMsgHeader><returnReasonCode>{code}</returnReasonCode><returnAuthMsg>secret</returnAuthMsg></cmmMsgHeader></OpenAPI_ServiceResponse>'.encode(),1,100)
            self.assertEqual(a.exception.code,expected);self.assertNotIn('secret',str(a.exception.diagnostic()))
        with self.assertRaises(H.HiraError) as a:H.parse(b'<html>test</html>',1,100)
        self.assertEqual(a.exception.code,'response-format')
        with patch.dict(os.environ,{'LOCATION_DATA_KEY':''}):self.assertEqual(H.check()['code'],'key-missing')
    def test_retry_transient(self):
        calls=[]
        def f(k,p,s):
            calls.append(p)
            if len(calls)<3:raise H.HiraError('timeout',page=p)
            return xml(p,s)
        self.assertEqual(H.request_page('key',2,100,f,lambda _:None)[0],201)
        self.assertEqual(calls,[2,2,2])
    def test_duplicate_restart(self):
        def f(k,p,s):return xml(1 if p==2 else p,s).replace(b'<pageNo>1</pageNo>',f'<pageNo>{p}</pageNo>'.encode())
        with self.assertRaises(H.HiraError) as a:H.collect(self.root,{'pageSize':100},f,lambda _:None)
        self.assertEqual(a.exception.code,'duplicate');self.assertEqual(H.load(self.root/'meta.json')['state'],'restart')
    def test_coordinates_diagnostic(self):
        with self.assertRaises(H.HiraError) as a:H.collect(self.root,{'pageSize':100,'maxRejectedFraction':.05},lambda k,p,s:xml(p,s,bad=30),lambda _:None)
        self.assertEqual(a.exception.code,'coordinates');self.assertEqual(a.exception.progress['rejectedRecords'],30)
    def test_old_snapshot_preserved_on_api_failure(self):
        base=Path(self.t.name);out=base/'out';source=base/'input';source.mkdir();config=base/'sources.json'
        config.write_text(json.dumps({'medical':{'api':'hira','allowPublish':True,'maxRejectedFraction':.05}}))
        records=[{'id':'a'*24,'name':'병원','lat':37.5,'lon':127.0,'extra':'의원'}]
        with patch.object(H,'collect',return_value=(records,0,{'code':'ok'})):
            m=G.build(out,source,config,{},0,self.root);self.assertEqual(m['status']['medical'],'ok')
        with patch.object(H,'collect',side_effect=H.HiraError('timeout',page=2,progress={'completedPages':1,'expectedPages':3})):
            m=G.build(out,source,config,{},0,self.root);self.assertEqual(m['status']['medical'],'cached');self.assertEqual(m['sources']['medical']['count'],1)
            self.assertEqual(m['diagnostics']['medical']['code'],'timeout')
        stage=G.stage(out,base/'site');self.assertEqual(stage['diagnostics']['medical']['completedPages'],1);G.validate_kind(out,'medical',m['sources']['medical'])
    def test_budget_no_partial_publish(self):
        base=Path(self.t.name);out=base/'out';source=base/'input';source.mkdir();config=base/'sources.json'
        config.write_text(json.dumps({'medical':{'api':'hira','allowPublish':True}}))
        with patch.object(H,'collect',side_effect=H.HiraError('budget',page=2,progress={'completedPages':1,'expectedPages':3})):
            m=G.build(out,source,config,{},0,self.root)
        self.assertEqual(m['status']['medical'],'in-progress');self.assertNotIn('medical',m['sources'])
if __name__=='__main__':unittest.main()

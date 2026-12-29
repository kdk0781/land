import tempfile,json,hashlib,unittest
from pathlib import Path
from build_apt_index import build,normalized_area
import deploy_guard as D
import test_deploy_guard as fixtures
from test_deploy_guard import write
from recovery_target import plan
from build_market_index import build as market_build

class SanitizerTests(unittest.TestCase):
    def test_area_edges(self):
        for x in (None,True,'84.95',float('nan'),float('inf'),-1,0,0.001,9999.999,10000,123456):
            self.assertIsNotNone(normalized_area(x)[1],repr(x))
        for x in (0.01,84.956,9999.99):
            self.assertEqual(normalized_area(x),(round(x,2),None))
    def test_bad_area_preserves_source_and_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'data').mkdir()
            (root/'districts.json').write_text(json.dumps({'11260':['서울','중랑구']}),encoding='utf-8')
            ym=202612
            bad=[0.001,9999.999,10000,False,'84.95',float('nan'),-1]
            rows=[['서울','중랑구','상봉동','단지',a,3,ym,1,90000,60000,False,'중개','a','1',3] for a in [84.95]+bad]
            obj={'month':ym,'source':'molit','rows':rows,'districtSlices':{'11260':{'rentAt':'yes','rentStats':[['상봉동','단지','1',a,60000,3] for a in [84.95]+bad]}}}
            path=root/'data'/f'{ym}.json';raw=json.dumps(obj).encode();path.write_bytes(raw)
            m={'schema':2,'months':[{'month':ym,'source':'molit','hash':hashlib.sha256(raw).hexdigest()[:16],'count':len(rows),'coverage':{'expected':1,'fresh':1,'rentFresh':1},'integrity':{'expected':1,'tradeVerified':1,'rentVerified':1}}]}
            manifest=(root/'manifest.json');manifest.write_text(json.dumps(m))
            before=manifest.read_bytes()
            c=build(root,root/'apt-index')
            t=c['sanitization']['totals']
            self.assertEqual((t['salesInput'],t['salesIndexed'],t['salesExcluded']),(8,1,7))
            self.assertEqual((t['rentInput'],t['rentIndexed'],t['rentExcluded'],t['rentExcludedGroups']),(24,3,21,7))
            self.assertEqual(c['entries'][0][8],[84.95])
            self.assertEqual(path.read_bytes(),raw);self.assertEqual(manifest.read_bytes(),before)
            for p in D.REQUIRED:
                if p!='manifest.json':write(root,p,b'fixture')
            market_build(root,root)
            D.seal(root,'a'*40,'1','1')
            D.check(lambda p:(root/p).read_bytes())
            c['sanitization']['months'][0]['salesExcluded']-=1
            with self.assertRaisesRegex(ValueError,'합계'):D.catalog_structure(c)
    def test_missing_audit_and_wrong_month(self):
        g=fixtures.GuardTests();g.setUp();self.addCleanup(g.tearDown)
        c=D.decode(g.get(D.CATALOG));del c['sanitization']
        with self.assertRaisesRegex(ValueError,'보고서 없음'):D.catalog_structure(c)
        c=D.decode(g.get(D.CATALOG));m=D.decode(g.get('manifest.json'));m['months'][0]['count']=2
        with self.assertRaisesRegex(ValueError,'원본 매매 건수'):D.manifest_months(c,m)
    def test_december_recovery_plan(self):
        n=256
        m={'schema':2,'months':[{'month':202612,'source':'molit','targetDistricts':n,'coverage':{'expected':n,'fresh':0,'failed':n,'rentFresh':n,'rentFailed':0},'integrity':{'expected':n,'tradeVerified':0,'rentVerified':n}}]}
        self.assertEqual(plan(m),{'pending':True,'trade':256,'rent':0})
        a=m['months'][0];a['coverage'].update(fresh=n,failed=0);a['integrity']['tradeVerified']=n
        self.assertEqual(plan(m),{'pending':False,'trade':0,'rent':0})
        a['integrity']['tradeVerified']=255;a['integrity']['pendingTrade']=['11260']
        self.assertEqual(plan(m)['trade'],1)
        self.assertTrue(plan({'schema':2,'months':[]})['pending'])

import json,tempfile,unittest
from pathlib import Path
from build_market_index import build,validate, digest
from test_deploy_guard import write
import test_deploy_guard as f
import deploy_guard as D

class MarketIndexTests(unittest.TestCase):
    def test_aggregation_and_integrity(self):
        g=f.GuardTests();g.setUp();self.addCleanup(g.tearDown)
        p=build(g.root,g.root)
        c=D.decode(g.get(D.CATALOG))
        nationwide=next(r[2] for r in p['regions'] if r[:2]==['',''])
        self.assertEqual(nationwide[0][2], [1,round(90000/84.95,4),3,round(60000/84.95,4)])
        self.assertEqual(nationwide[0][4],nationwide[0][2])
        self.assertEqual(nationwide[0][3],[0,None,0,None])
        self.assertEqual(next(r[2] for r in p['regions'] if r[:2]==['서울','중랑구'])[0][2],nationwide[0][2])
        p['regions'][0][2][0][2][0]=3
        with self.assertRaises(ValueError):validate(p,c,digest(g.get('manifest.json')),digest(g.get(D.CATALOG)))
    def test_market_404_and_hash_failure(self):
        g=f.GuardTests();g.setUp();self.addCleanup(g.tearDown)
        def get(path):
            if path==D.MARKET:raise ValueError('HTTP 404 market')
            return g.get(path)
        with self.assertRaisesRegex(ValueError,'404'):D.check(get,g.sha)
        def bad(path):return b'{}' if path==D.MARKET else g.get(path)
        with self.assertRaisesRegex(ValueError,'해시/크기'):D.check(bad,g.sha)
    def test_market_source_rejects_stale(self):
        g=f.GuardTests();g.setUp();self.addCleanup(g.tearDown)
        c=D.decode(g.get(D.CATALOG));p=D.decode(g.get(D.MARKET));p['catalogSha']='0'*64
        with self.assertRaisesRegex(ValueError,'원본 버전'):validate(p,c,digest(g.get('manifest.json')),digest(g.get(D.CATALOG)))

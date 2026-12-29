import unittest,tempfile,json,hashlib
from pathlib import Path
from build_apt_index import build
class AptIndexTests(unittest.TestCase):
    def test_source_hash_identity_independent_rent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'data').mkdir()
            (root/'districts.json').write_text(json.dumps({'11260':['서울','중랑구']}),encoding='utf-8')
            ym=202611;r=['서울','중랑구','상봉동','단지',84.95,3,ym,1,90000,60000,False,'중개거래','a','1',3]
            obj={'month':ym,'source':'molit','rows':[r,r.copy(),[*r[:13],'2',3]],'districtSlices':{'11260':{'rentAt':'2026-12-01T01:00:00+09:00','rentStats':[['상봉동','단지','1',84.95,60000,3],['상봉동','전세만','3',84.95,50000,2]]}}}
            path=root/'data'/f'{ym}.json';path.write_text(json.dumps(obj),encoding='utf-8');h=hashlib.sha256(path.read_bytes()).hexdigest()[:16]
            m={'schema':2,'months':[{'month':ym,'source':'molit','hash':h,'count':3,'coverage':{'expected':1,'fresh':1,'rentFresh':1},'integrity':{'expected':1,'tradeVerified':1,'rentVerified':1}}]}
            (root/'manifest.json').write_text(json.dumps(m),encoding='utf-8')
            c=build(root,root/'out');self.assertEqual(c['total'],3)
            self.assertEqual(sum(x[6] for x in c['entries']),3);self.assertEqual(sum(x[7] for x in c['entries']),5)
            for e in c['entries']:
                b=f'{int(e[0][:3],16)//4:03x}';f=root/'out'/c['buckets'][b]
                self.assertTrue(f.stem.endswith(hashlib.sha256(f.read_bytes()).hexdigest()[:16]))
            path.write_text('{}');self.assertRaises(ValueError,build,root,root/'new')

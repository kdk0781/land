import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import deploy_guard as D
from build_market_index import build as market_build

def write(root,p,obj):
    f=root/p;f.parent.mkdir(parents=True,exist_ok=True)
    f.write_bytes(obj if isinstance(obj,bytes) else json.dumps(obj,separators=(',',':')).encode())

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        for p in D.REQUIRED:write(self.root,p,b'fixture content')
        id_='a'*24;b=D.bucket(id_)
        unit={'schema':1,'units':{id_:{'sales':[[202612,1,84.95,90000,5,0,'direct']],'rents':[[202612,84.95,60000,3]]}}}
        raw=json.dumps(unit,separators=(',',':')).encode()
        self.shard='apt-index/detail-'+b+'-'+D.digest(raw)[:16]+'.json'
        write(self.root,self.shard,raw)
        write(self.root,'manifest.json',{'months':[{'month':202612,'source':'molit','count':1,'hash':'a'*16}]})
        self.totals={'salesInput':1,'salesIndexed':1,'salesExcluded':0,'rentInput':3,'rentIndexed':3,'rentExcluded':0,'rentExcludedGroups':0}
        write(self.root,D.CATALOG,{'schema':1,'entries':[[id_,'서울','중랑구','상봉동','테스트','1',1,3,[84.95]]],'months':[[202612,'molit',False,False,'a'*16]],'total':1,'buckets':{b:self.shard.split('/')[-1]},'sanitization':{'schema':1,'months':[{'month':202612,**self.totals,'saleReasons':{},'rentReasons':{}}],'totals':self.totals}})
        write(self.root,'districts.json',{'11260':['서울','중랑구']})
        market_build(self.root,self.root)
        self.sha=D.seal(self.root,'a'*40,'100','1')
    def tearDown(self):self.tmp.cleanup()
    def get(self,path):return (self.root/path).read_bytes()
    def test_valid_artifact_live(self):
        m=D.check(self.get,self.sha,self.root)
        self.assertEqual(m['total'],1);self.assertEqual(m['shardCount'],1)
    def test_match_hash_mismatch(self):
        write(self.root,D.MATCH,b"changed")
        with self.assertRaisesRegex(ValueError,"해시/크기"):D.check(self.get,self.sha)
    def test_region_404(self):
        path=D.decode(self.get(D.DIRECTORY))['regions'][0]['path']
        def get(p):
            if p==path:raise ValueError('HTTP 404: '+p)
            return self.get(p)
        with self.assertRaisesRegex(ValueError,'HTTP 404'):D.check(get,self.sha)
    def test_boundary_404(self):
        def get(p):
            if p==D.BOUNDARY:raise ValueError('HTTP 404: '+p)
            return self.get(p)
        with self.assertRaisesRegex(ValueError,'HTTP 404'):D.check(get,self.sha)
    def test_catalog_404(self):
        def get(p):
            if p==D.CATALOG:raise ValueError('HTTP 404: '+p)
            return self.get(p)
        with self.assertRaisesRegex(ValueError,'HTTP 404'):D.check(get,self.sha)
    def test_missing_marker_branch_build(self):
        def get(p):
            if p==D.MARKER:raise ValueError('HTTP 404: '+p)
            return self.get(p)
        with self.assertRaisesRegex(ValueError,'HTTP 404'):D.check(get,self.sha)
    def test_wrong_deployment_id(self):
        with self.assertRaisesRegex(ValueError,'배포 식별'):D.check(self.get,'0'*64)
    def test_missing_shard(self):
        (self.root/self.shard).unlink()
        with self.assertRaisesRegex(ValueError,'파일 누락'):D.seal(self.root,'a'*40,'101','1')
    def test_corrupt_shard(self):
        write(self.root,self.shard,b'changed')
        with self.assertRaisesRegex(ValueError,'해시 불일치'):D.seal(self.root,'a'*40,'101','1')
        with self.assertRaisesRegex(ValueError,'해시/크기'):D.check(self.get,self.sha)
    def test_wrong_manifest(self):
        write(self.root,'manifest.json',{'months':[{'month':202611,'source':'molit','count':1,'hash':'a'*16}]})
        with self.assertRaisesRegex(ValueError,'계약월/해시'):D.seal(self.root,'a'*40,'101','1')
    def test_wrong_ui_file(self):
        write(self.root,'js/my-ui.js',b'changed')
        with self.assertRaisesRegex(ValueError,'최신 저장소'):D.check(self.get,self.sha,self.root)
    def test_switch_during_probe(self):
        n=0
        def get(p):
            nonlocal n
            if p==D.MARKER:
                n+=1
                if n>1:return b'changed'
            return self.get(p)
        with self.assertRaisesRegex(ValueError,'검사 도중'):D.check(get,self.sha)
    def test_retries_and_recovery(self):
        def broken(p):raise ValueError('HTTP 404: '+p)
        with patch.object(D,'downloader',side_effect=[broken,self.get]),patch.object(D.time,'sleep'):
            self.assertEqual(D.probe('https://example.test/',self.sha,attempts=2)['runId'],'100')
        with patch.object(D,'downloader',return_value=broken),patch.object(D.time,'sleep'):
            with self.assertRaisesRegex(ValueError,'검증 실패'):D.probe('https://example.test/',self.sha,attempts=2)
    def test_delayed_overwrite(self):
        def broken(p):raise ValueError('HTTP 404: '+p)
        with patch.object(D,'downloader',side_effect=[self.get,broken]),patch.object(D.time,'sleep'):
            with self.assertRaisesRegex(ValueError,'검증 실패'):D.probe('https://example.test/',self.sha,attempts=1,stable=1)
    def test_source_legacy_vs_workflow(self):
        p=self.root/'source.json'
        write(self.root,'source.json',{'html_url':'https://example.test/site/','build_type':'legacy'})
        self.assertEqual(D.source(p),'https://example.test/site/')
        with self.assertRaisesRegex(ValueError,'GitHub Actions'):D.source(p,strict=True)
        write(self.root,'source.json',{'html_url':'https://example.test/site/','build_type':'workflow'})
        self.assertEqual(D.source(p),'https://example.test/site/')
        write(self.root,'source.json',{'html_url':'https://example.test/site/'})
        self.assertEqual(D.source(p),'https://example.test/site/')
    def test_metadata_unavailable(self):
        self.assertEqual(D.source(self.root/'missing.json','kdk0781/land'),'https://kdk0781.github.io/land/')
    def test_unsafe_path(self):
        c=D.decode(self.get(D.CATALOG));c['buckets'][D.bucket('a'*24)]='../secret'
        with self.assertRaisesRegex(ValueError,'경로 오류'):D.catalog_structure(c)

if __name__=='__main__':unittest.main()

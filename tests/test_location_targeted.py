import tempfile, unittest
from pathlib import Path
import location_hira as H
import location_targeted as T

def row(i,kind='의원'):
    return {'id':f'{i:024x}','name':f'기관{i}','lat':'37','lon':'127','extra':kind}
class TargetedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
        self.rows=[row(i) for i in range(1,501)]+[row(i,'한의원') for i in range(501,1002)]
        self.national={r['id'] for r in self.rows[:500]}
    def tearDown(self):self.tmp.cleanup()
    def test_circuit_limits_repeated_timeout(self):
        calls=[];pauses=[]
        def fail(*a,**k):calls.append(a);raise H.HiraError('timeout')
        b=T.Budget(fail,'secret',pauses.append,100,100)
        for _ in range(10):
            with self.assertRaises(H.HiraError):b(105,500)
        self.assertEqual(len(calls),3);self.assertEqual(pauses,[2,4]);self.assertTrue(b.stats()['circuitOpen'])
    def test_partition_resume_and_complete_no_fabricated_national_pages(self):
        calls=[]
        def query(p,s,c,kind):
            calls.append((p,s,kind))
            a=self.rows[500:];return len(a),a[(p-1)*s:p*s]
        def interrupted(p,s,c,kind):
            if p==2:raise H.HiraError('budget')
            return query(p,s,c,kind)
        d={}
        with self.assertRaises(H.HiraError):T.partition_audit(self.root,self.rows,self.national,interrupted,query,d)
        self.assertNotIn('targetedTypeProofComplete',d);calls.clear()
        d={};ids=T.partition_audit(self.root,self.rows,self.national,query,query,d)
        self.assertEqual(len(ids),1001);self.assertEqual(calls,[(2,500,'93'),(1,500,'93')])
        self.assertTrue(d['targetedTypeProofComplete']);self.assertFalse(list(self.root.glob('page-*.json')))
    def test_wrong_type_or_id_blocks(self):
        def q(p,s,c,kind):return 501,[row(i) for i in range(1,501)]
        with self.assertRaises(H.HiraError):T.partition_audit(self.root,self.rows,self.national,q,q,{})
    def test_missing_national_ids_not_subset(self):
        with self.assertRaises(H.HiraError):T.partition_audit(self.root,self.rows,{'f'*24},None,None,{})
    def test_name_lookup_exact_identity(self):
        r={**self.rows[0],'lat':'','lon':''}
        def q(p,s,c,**kw):return 2,[{**self.rows[0],'id':'f'*24},self.rows[0]]
        self.assertEqual(T.lookup_coordinate(r,'110000',q)['id'],r['id'])
        self.assertIsNone(T.lookup_coordinate(r,'110000',lambda *a,**k:(1,[{**self.rows[0],'id':'f'*24}])))
    def test_large_probe_preserves_page_geometry(self):
        rows=[row(i) for i in range(1,1401)]
        m=H.fresh(self.root,1400,500,rows[:500]);H.store_page(self.root,m,1,rows[:500])
        def q(p,s,c):return len(rows),rows[(p-1)*s:p*s]
        ids,_=T.probe_national(self.root,q,{})
        self.assertEqual(len(ids),1400);self.assertEqual(H.checkpoint_progress(self.root)['completedPages'],3)
    def test_type_live_gate_blocks_drift(self):
        def q(p,s,c,kind):
            a=self.rows[500:];return len(a),a[(p-1)*s:p*s]
        def drift(p,s,c,kind):
            n,a=q(p,s,c,kind);return n,[row(9000,'한의원'),*a[1:]]
        with self.assertRaises(H.HiraError):T.partition_audit(self.root,self.rows,self.national,q,drift,{})

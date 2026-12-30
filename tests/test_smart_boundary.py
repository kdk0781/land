import unittest
import build_smart_boundary as B
class Boundary(unittest.TestCase):
    def test_region(self):
        self.assertEqual(B.region('경기도','수원시 영통구',{'경기도':['수원시']}),('경기도','수원시'))
        self.assertEqual(B.region('경기도','수원시 영통구',{'경기도':['수원시','수원시 영통구']}),('경기도','수원시 영통구'))
        self.assertIsNone(B.region('unknown','x',{}))
    def test_fallback(self):
        self.assertEqual(B.validate(B.no_data())['state'],'unavailable')
        with self.assertRaises(ValueError): B.validate({**B.no_data(),'state':'ready'})
    def test_geometry(self):
        ring=[[127,37],[128,37],[127,38],[127,37]]
        f=[{'sido':s,'gu':'','polygons':[[ring]]} for s in B.PROVINCES]
        f += [{'sido':'경기도','gu':str(i),'polygons':[[ring]]} for i in range(200)]
        p={**B.no_data(),'state':'ready','features':f}
        self.assertEqual(len(B.validate(p)['features']),217)
        f[-1]['polygons']=[[[[0,0],[1,0],[0,1],[0,0]]]]
        with self.assertRaises(ValueError):B.validate(p)

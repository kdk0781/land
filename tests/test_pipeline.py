import json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fetch_data as f
from update_all import validate_month
class ApiTests(unittest.TestCase):
    def test_xml(self):
        raw=b'<response><header><resultCode>000</resultCode></header><body><totalCount>1</totalCount><items><item><aptNm>Example</aptNm></item></items></body></response>'
        self.assertEqual(f.parse_page(raw),([{'aptNm':'Example'}],1))
    def test_error(self):
        with self.assertRaises(f.ApiError): f.parse_page(b'<response><resultCode>30</resultCode></response>')
        with self.assertRaises(f.ApiError): f.parse_page(b'<html>gateway</html>')
    def test_pagination(self):
        def page(k,c,m,p,key): return ([{'aptNm':str(p)}],2)
        self.assertEqual(len(f.get_all('trade','11110',202612,'test',page)),2)
    def test_duplicate_page(self):
        with self.assertRaises(f.ApiError):f.get_all('trade','11110',202612,'test',lambda *a:([{'x':'same'}],2))
    def test_incomplete_page(self):
        with self.assertRaises(f.ApiError):f.get_all('trade','11110',202612,'test',lambda *a:([],3))
    def test_period(self):
        self.assertEqual(list(f.months_between(202511,202602)),[202511,202512,202601,202602])
        self.assertEqual(f.previous(202601),202512)
    def test_district_changes(self):
        self.assertIn('41590',f.districts_for(202601));self.assertIn('41597',f.districts_for(202602))
        self.assertIn('28110',f.districts_for(202606));self.assertIn('28125',f.districts_for(202607))
    def test_validate(self):
        row=['서울특별시','종로구','동','단지',84.9,3,202612,1,50000,20000,False,'중개거래','abc','1',2]
        obj={'schema':2,'month':202612,'source':'molit','districtCount':250,'fetchedAt':'2026-12-26T03:17:00+09:00','rows':[row]}
        self.assertEqual(len(validate_month(obj,202612)),1)
        row[8]=0
        with self.assertRaises(ValueError):validate_month(obj,202612)
if __name__=='__main__':unittest.main()

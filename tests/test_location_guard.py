import csv,json,tempfile,unittest
from pathlib import Path
import location_guard as G
class LocationTest(unittest.TestCase):
    def test_snapshot_recovery_and_bad_coordinates(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); root=p/'out'; inputs=p/'input';inputs.mkdir();conf=p/'sources.json'
            conf.write_text(json.dumps({'rail':{'allowPublish':True,'source':'fixture'},'apartments':{'allowPublish':True},'zones':{'allowPublish':True}}))
            (inputs/'rail.csv').write_text('name,lat,lon\nstation,37.5,127\n')
            e=['a'*24,'서울특별시','중랑구','상봉동','test','12',1,1,[]]
            (inputs/'apartments.csv').write_text('id,sido,gu,dong,name,address,lat,lon\n'+','.join(e[:6])+',37.5,127\n')
            (inputs/'zones.geojson').write_text(json.dumps({'type':'FeatureCollection','features':[{'properties':{'name':'test zone'},'geometry':{'type':'Polygon','coordinates':[[[127,37.5],[127.01,37.5],[127.01,37.51],[127,37.5]]]}}]}))
            m=G.build(root,inputs,conf,{e[0]:e},0);self.assertEqual(m['sources']['rail']['count'],1);self.assertEqual(m['sources']['apartments']['count'],1);self.assertEqual(m['sources']['zones']['count'],1)
            (inputs/'rail.csv').write_text('name,lat,lon\nwrong,0,0\n'); m=G.build(root,inputs,conf,{e[0]:e},0);self.assertEqual(m['status']['rail'],'cached')
            stage=G.stage(root,p/'stage');self.assertIn('rail',stage['sources'])
            f=next((root/'rail').glob('*.json'));f.write_text('[]')
            stage=G.stage(root,p/'stage2');self.assertNotIn('rail',stage['sources']);self.assertEqual(stage['status']['rail'],'invalid')
if __name__=='__main__':unittest.main()

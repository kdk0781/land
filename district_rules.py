"""Shared district codes by contract month."""
import json
def districts_for(ym,root):
    d=json.loads((root/'districts.json').read_text(encoding='utf-8'))
    if ym>=202602:
        d.pop('41590',None)
        for code in ('41591','41593','41595','41597'): d[code]=['경기도','화성시']
    if ym>=202607:
        for code in ('28110','28140','28260'): d.pop(code,None)
        for code,name in {'28125':'제물포구','28155':'영종구','28275':'서해구','28290':'검단구'}.items(): d[code]=['인천광역시',name]
    return d

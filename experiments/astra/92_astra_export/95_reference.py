"""94の単独「あ」の保存座標・画像ゲートを読み戻し用プロセスへ渡す。"""
import base64, struct, json, sys
from importlib import import_module
B=import_module('95_build')
def packed(rows):
    return base64.b64encode(b''.join(struct.pack('<3f',*row) for row in rows)).decode('ascii')
def main():
    b=B.L['Blend']()
    obj=b.ids(b'OB')['口86_絵']
    phases=B.runpy.run_path(str(B.C.ROOT/'入力/92_mouth_build.py'))['phases']
    levels={}
    parts=list(B.get_geom(obj,'口86_絵'))
    for pct in (0,25,50,75,100):
        t=pct/100;join,op=phases(t)
        weights={'あ':t,'つながり_あ':join*(1-op),'配分_あ':op-t,
                 '線_上縁へ':min(1,op/.68)-op}
        geometry={}
        for slot,p,uv,ix,keys in parts[1:]:
            rows=[tuple(v[j]+sum(w*keys[k][i][j] for k,w in weights.items()) for j in range(3)) for i,v in enumerate(p)]
            geometry[str(slot)]=packed(rows)
        levels[pct]=dict(geometry=geometry,ink=t>0 and op<.68,inside=t>.22,pen=min(1,max(0,(join-.70)/.30)))
    print(json.dumps(dict(levels=levels,assets=str(B.A)),separators=(',',':')))
if __name__=='__main__':main()

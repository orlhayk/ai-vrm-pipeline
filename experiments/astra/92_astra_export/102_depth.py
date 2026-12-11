"""最終VRMの口とふたを同一の視線上で測り、元のωが残っていないかを見る。"""
from importlib import import_module
import numpy as np
from PIL import Image,ImageDraw
C=import_module('102_common');P=import_module('102_pixels')
def measure():
    r=P.R.Viewer(C.VRM);r.parts=[v for v in r.parts if not any(tag in r.names[v[0]] for tag in ('眼','まゆ'))]
    stats={};page=Image.new('RGB',(3*282,3*238),'#fffaf5');pen=ImageDraw.Draw(page)
    for i,a in enumerate((0,45,70)):
        distances=[]
        for k,p,raw in C.gallery():
            state=r.pose(raw)
            layers={q[0]:q for q in state}
            cap,front=[P.raster(r,[layers[n]],a,P.mouthbox(a))[1] for n in ('102_口のふた','102_口の絵')]
            valid=np.isfinite(cap)&np.isfinite(front);distances.extend((front[valid]-cap[valid])*1000)
        stats[a]=dict(pairs=len(distances),least_mm=float(min(distances)),crossings=int(np.sum(np.asarray(distances)<=0)))
        state=r.pose({'aa':1})
        for j,(label,parts) in enumerate([('口を開いた状態',state),('前の口だけ外す',[v for v in state if v[0]!='102_口の絵']),('下の肌',[v for v in state if v[0] not in ('102_口の絵','102_口のふた')])]):
            im,_=P.raster(r,parts,a,P.mouthbox(a))
            pen.text((j*282+3,i*238+2),f'{label}　{a}°',font=P.R.FONT,fill='#332823')
            page.paste(Image.fromarray(im).resize((282,210),Image.Resampling.NEAREST),(j*282,i*238+25))
            if j==1:stats[a]['uncovered_dark_px']=int((im.min(2)<130).sum())
    page.save(C.ROOT/'102_口の下の検査.png')
    return stats

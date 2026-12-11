"""新規GPU撮影とは別に、検査に必要な口の色だけを算出。各同一口入力は一度だけ。"""
from importlib import import_module
import json,math
import numpy as np
from PIL import Image
C=import_module('102_common');P=import_module('102_pixels');H=import_module('100_check');Q=H.Q
def references():
    folder=C.ROOT/'102_口基準';folder.mkdir(exist_ok=True)
    reader=P.R.Viewer(C.VRM)
    reader.parts=[p for p in reader.parts if '眼' not in reader.names[p[0]] and 'まゆ' not in reader.names[p[0]]]
    reader_steps=C.read(C.VRM)[0]['asset']['extras']['mouth102']['tiles']
    images=[];lookup={};rows={};gallery={(k,p) for k,p,_ in C.gallery()}
    for k,p,raw in C.cases():
        # Key by actual VRM bindings (UV and depth); blinking cannot affect the mouth.
        weights=C.effective(raw,reader.exp);mix=np.zeros(2)
        for n,t in weights.items():
            v=C.old['mouth_vectors']().get(n,(0,0));mix[:2]+=np.array(v)*t
        for a in ((0,45,70) if (k,p) in gallery else (0,45)):
            key=(a,*np.floor(mix*reader_steps/20+.503).astype(int))
            if key not in lookup:
                parts=reader.pose(raw);im,_=P.raster(reader,parts,a,P.mouthbox(a));lookup[key]=len(images);images.append(im)
            idx=lookup[key];rows[f'{k}_{a}_{C.label(p)}.png']=idx
    archive=folder/'102_口色.npz';np.savez_compressed(archive,images=np.array(images))
    (folder/'102_対応.json').write_text(json.dumps(dict(vrm=C.sha(C.VRM),rows=rows,unique=len(images))))
    # Saved 97/99/100 frontal and oblique GPU photographs are reused.
    readers={v:P.R.Viewer(C.ROOT/f'{v}_試験.vrm') for v in ('99','100')}
    for old in readers.values():old.parts=[q for q in old.parts if not any(t in old.names[q[0]] for t in ('眼','まゆ'))]
    B=P.M.B;B.L['Blend'].__init__.__globals__['SOURCE']=C.SOURCE
    obs=B.L['Blend']().ids(b'OB');skin=Image.new('RGBA',(1024,1024),B.SKIN);skin.alpha_composite(Image.open(C.old['ART']/'92_ocular/face92_clean.png').convert('RGBA'))
    # Work in a private 97 renderer instance. Calculate at the actual GPU sample centres.
    import runpy
    renderer=runpy.run_path(str(C.ROOT/'98_mouth.py'))['Mouth']
    g=renderer.render.__globals__;g['W'],g['H']=94,70
    def project(points,yaw):
        a=math.radians(yaw);cs,sn=math.cos(a),math.sin(a)
        x,y,z=points.T;x0,y0,_,_=P.mouthbox(70)
        return np.stack((220-x0+(x*cs-(z-.03)*sn)*440/.30,220-y0+(1.461-y)*440/.30,(z-P.M.CZ)*cs+x*sn),axis=1)
    g['projection']=project
    mouth=renderer(obs,skin)
    for opened in (False,True):
        color,depth=mouth.base(70,opened);color[depth==-10]=P.M.LINEAR[[223,218,213]]
    for k,p,raw in C.gallery():
        for v,old in readers.items():
            im,_=P.raster(old,old.pose(raw),70,P.mouthbox(70))
            Image.fromarray(im).save(folder/f'102_{v}_{k}_{p}_70.png')
        # Map true 97 mouth close-camera pixels onto exactly the same orthographic 440-camera sample centres.
        weights=C.effective(raw,reader.exp);q=np.array([weights.get(k,0) for k in C.VOWELS],dtype=float)
        for n,(_,v,w,_) in C.EMOTIONS.items():q[C.VOWELS.index(v)]+=weights.get(n,0)*w
        mouth.render(q,70).save(folder/f'102_97_{k}_{p}_70.png')
    print('102 口色',len(rows),'範囲 /',len(images),'個の異なる切片',flush=True)
if __name__=='__main__':references()

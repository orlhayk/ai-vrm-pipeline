"""VRM写真と94の保存形状／保存済みBlender写真の比較。司令役のGPU写真があれば追加。"""
from importlib import import_module
import json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import label,distance_transform_edt
C=import_module('98_common');root=C.ROOT;out=root/'98_shots';refs=root/'98_94口対照'
font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',15)
def read(p):return np.asarray(Image.open(p).convert('RGB'),dtype='i2')
def silhouette(im):return (im[:,:,0]-im[:,:,1]>36)|(im[:,:,1]<150)
def score(a,b):
    ma=silhouette(a);mb=silhouette(b);union=ma|mb
    ya,xa=np.where(ma);yb,xb=np.where(mb)
    ca=np.bincount(label(ma)[0].ravel())[1:];cb=np.bincount(label(mb)[0].ravel())[1:]
    return {'iou':round(float((ma&mb).sum()/union.sum()),4),'mae':round(float(np.abs(a-b)[union].mean()),2),
            'center_px':round(math.hypot(xb.mean()-xa.mean(),yb.mean()-ya.mean()),2),
            'width_delta_px':int(np.ptp(xb)-np.ptp(xa)),'height_delta_px':int(np.ptp(yb)-np.ptp(ya)),
            'pieces94':int(sum(ca>=12)),'pieces98':int(sum(cb>=12))}
def tile(page,x,y,w,h,im,labeltext):
    page.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y+23))
    ImageDraw.Draw(page).text((x+4,y+2),labeltext,fill='#302c29',font=font)
def main():
    result={'aa':{},'mixed':{},'blender94':{},'blink':{},'other':{},'gpu98':{}}
    def name(k,a,t):return f'{k}_{a}_{C.label(t)}.png'
    for a in (0,45):
        for i in range(41):
            t=i*2.5;n=name('aa',a,t)
            result['aa'][f'{a}/{t:g}']=score(read(refs/n),read(out/('口_'+n)))
        for k in C.MIX:
            if not (refs/f'{k}_{a}.png').exists():continue
            result['mixed'][f'{k}/{a}']=score(read(refs/f'{k}_{a}.png'),read(out/('口_'+name(k,a,100))))
        for k in C.VOWELS[1:]:
            for t in (25,50,75,100):
                n=name(k,a,t);result['other'][f'{k}/{a}/{t}']=score(read(refs/n),read(out/('口_'+n)))
        # 同一440カメラで実際に司令役が撮った94と比較。ROI内の暗線・口内色。
        for t in (0,25,50,75,100):
            orig=read(root/'95_shots_blender/94'/f'aa_{a}_{t:03}.png')
            img=read(out/name('aa',a,t));roi=(slice(295,365),slice(173,267) if not a else slice(116,210))
            result['blender94'][f'{a}/{t}']=score(orig[roi],img[roi])
        # 各切替の直前・中央・直後と、前後の段中心を比較。メッシュ自体は微動する。
        def eye(t):
            return read(out/name('blink',a,t))[198:274,50:350]
        for i in range(8):
            mid=6.25+12.5*i
            pre,at,post=(eye(mid+d) for d in (-.1,0,.1))
            result['blink'][f'{a}/{mid}']={'前後の変化画素':int(np.any(pre!=post,2).sum()),
                  '中央と直後の平均RGB差':round(float(abs(at-post).mean()),4)}
    # 境界の絵が前後どちらの画素に近いか。明確に色が変わる画素だけを数える。
    result['境界の前段と次段']={}
    for folder in (root/'98_95境界CPU',out):
        if not folder.is_dir():continue
        for a in (0,45):
            for i in range(8):
                t=6.25+12.5*i
                paths=[folder/name('blink',a,t+d) for d in (-.1,0,.1)]
                if not all(p.exists() for p in paths):continue
                pre,mid,post=(read(p)[190:280,30:370] for p in paths)
                mask=abs(pre-post).max(2)>=20
                pd=abs(pre-mid).sum(2);nd=abs(post-mid).sum(2)
                result['境界の前段と次段'][f'{folder.name}/{a}/{t}']=[
                    int(((pd<nd)&mask).sum()),int(((nd<pd)&mask).sum()),int(((nd==pd)&mask).sum())]
    page=Image.new('RGB',(4*182,6*150),'#faf8f4')
    for row,t in enumerate((0,12.5,25,40,65,100)):
        for j,(a,is98) in enumerate([(0,False),(0,True),(45,False),(45,True)]):
            n=name('aa',a,t);im=Image.open(out/('口_'+n) if is98 else refs/n)
            tile(page,182*j,150*row,182,126,im,f'{"98" if is98 else "94"}　{a}°　{t:g}%')
    page.save(root/'98_口確認.jpg',quality=94)
    page=Image.new('RGB',(4*210,6*162),'#faf8f4')
    for row,k in enumerate([n for n in C.MIX if n.startswith(('aa','ou'))]):
        for j,(a,is98) in enumerate([(0,False),(0,True),(45,False),(45,True)]):
            im=Image.open(out/('口_'+name(k,a,100)) if is98 else refs/f'{k}_{a}.png')
            tile(page,210*j,row*162,210,139,im,f'{"98" if is98 else "94"} {a}° {k}')
    page.save(root/'98_混合口.jpg',quality=94)
    page=Image.new('RGB',(4*200,2*224),'#faf8f4')
    for i,k in enumerate(C.EMOTIONS):
        for row,a in enumerate((0,45)):tile(page,200*i,row*224,200,200,Image.open(out/name(k,a,100)),f'{k}　{a}°')
    page.save(root/'98_喜怒哀驚.jpg',quality=93)
    # Blenderの写真を生成済みなら、同じ構図の94・98とCPUのVRMを横一覧にする。
    gpu=root/'98_shots_blender';index=gpu/'98_版.txt'
    if index.is_file():
        gpu=gpu/index.read_text().strip()
        for k in ('aa','blink','happy','angry','sad','surprised',*C.MIX):
            steps=[100] if k in C.MIX else [0,25,50,75,100]
            if not all((gpu/lane/name(k,a,t)).is_file() for lane in ('94','98') for a in (0,45) for t in steps):continue
            page=Image.new('RGB',(len(steps)*200,6*224),'#faf8f4')
            for ai,a in enumerate((0,45)):
                for j,(lab,folder) in enumerate([('94 GPU',gpu/'94'),('98 GPU',gpu/'98'),('VRM CPU',out)]):
                    for x,t in enumerate(steps):tile(page,200*x,(3*ai+j)*224,200,200,Image.open(folder/name(k,a,t)),f'{lab} {a}° {t}%')
            page.save(gpu/f'98_照合_{k}.jpg',quality=92);result['gpu98'][k]=True
    (root/'98_画素実測.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

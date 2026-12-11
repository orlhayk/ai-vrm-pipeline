"""口周囲の異色と、5ポイントの間で表情が急変した写真を抽出する。"""
from pathlib import Path
from importlib import import_module
import json,re,hashlib
import numpy as np
from scipy.ndimage import binary_dilation
from PIL import Image,ImageDraw,ImageFont
C=import_module('99_common');root=C.ROOT
font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',14)
def photo(folder,case,angle,p):
    return folder/f'{case}_{angle}_{C.label(p)}.png'
def pixels(p):
    with Image.open(p) as im:return np.asarray(im.convert('RGB'),dtype='i2')
def mouth(im,angle):
    return im[295:365,173:267] if angle==0 else im[295:365,116:210]
def eyes(im,angle):
    return im[195:276,45:393] if angle==0 else im[195:276,40:306]
def outliers(actual,base,expected,expected0):
    # 背景の色管理・輪郭・口の正当な移動を除く。基準画像で口・舌が占める場所は2px広げる。
    def ink(im):return (im[:,:,0]-im[:,:,1]>34)|(im[:,:,1]<170)
    protected=binary_dilation(ink(expected)|ink(expected0)|(abs(expected-expected0).max(2)>5),iterations=2)
    skin=(base[:,:,0]-base[:,:,1]>9)&(base[:,:,1]>170)
    delta=actual-base
    # 眼や眉の動きはこの箱に入らない。原色の違いは同じレンダラーの静止画との差で除く。
    bad=skin&~protected&(abs(delta).max(2)>=11)
    return int(bad.sum())
def temporal(folder):
    flags=[];edges=0
    for k in C.EXPRS:
        for a in (0,45):
            prev=None;jumps=[]
            for p in range(0,101,5):
                f=photo(folder,k,a,p)
                if not f.exists():prev=None;continue
                im=pixels(f);roi=[mouth(im,a),eyes(im,a)]
                if prev is not None:jumps.append((p,[float(abs(v-u).mean()) for v,u in zip(roi,prev)]));edges+=1
                prev=roi
            for i,(p,vals) in enumerate(jumps):
                # 近隣最大6区間の中央値。長い静止区間からの自然な絵変わりも候補になる。
                near=[z for j,(q,z) in enumerate(jumps) if j!=i and abs(q-p)<=15]
                if not near:continue
                ref=np.median(near,axis=0)
                for label,v,typ,floor in zip(('口','目'),vals,ref,(1.1,1.5)):
                    if v>max(floor,3.5*typ):flags.append(dict(file=f'{k}_{a}_{C.label(p)}.png',part=label,change=round(v,3)))
    return dict(intervals=edges,flags=flags)
def check(folder,ref):
    rows=[];count=0
    for a in (0,45):
        basep=photo(folder,'aa',a,0)
        if not basep.exists():continue
        base=mouth(pixels(basep),a);expected0=mouth(pixels(photo(ref,'aa',a,0)),a)
        for f in sorted(folder.glob('*.png')):
            if not re.fullmatch(r'.+_'+str(a)+r'_\d{3}p\d{2}\.png',f.name):continue
            if not (ref/f.name).exists():continue
            count+=1
            n=outliers(mouth(pixels(f),a),base,mouth(pixels(ref/f.name),a),expected0)
            if n:rows.append(dict(file=f.name,pixels=n))
    return dict(frames=count,flags=sorted(rows,key=lambda x:-x['pixels']))
def summary(result):
    return {k:{'n':v.get('frames',v.get('intervals')),'candidates':len(v['flags'])} for k,v in result.items() if isinstance(v,dict) and 'flags' in v}
def main():
    cpu=root/'99_shots';old=root/'98_shots_blender/95854876df2c_72ee8bcc'
    res={'98GPU口':check(old/'98',root/'98_shots'),'99CPU隣接':temporal(cpu)}
    gpu=root/'99_shots_blender';index=gpu/'99_版.txt'
    base=None
    if index.is_file():
        key=index.read_text().strip()
        if re.fullmatch('[a-f0-9]{12}_[a-f0-9]{8}',key) and key.startswith(hashlib.sha256(C.VRM.read_bytes()).hexdigest()[:12]+'_'):
            base=gpu/key
            res['99GPU口']=check(base/'99',cpu);res['99GPU隣接']=temporal(base/'99')
    dst=root/'99_画素実測.json';dst.write_text(json.dumps(res,ensure_ascii=False,indent=2))
    sections=[]
    for title,result in res.items():
        n=result.get('frames',result.get('intervals'))
        folder=old/'98' if title.startswith('98') else base/'99' if 'GPU' in title else cpu
        links=[]
        for flag in result['flags']:
            f=flag['file'];path=(folder/f).relative_to(root)
            info=(str(flag['pixels'])+'画素') if 'pixels' in flag else flag['part']+' RGB差 '+str(flag['change'])
            links.append(f'<li><a href="{path}">{f}</a>　{info}</li>')
        sections.append(f'<h2>{title}　{len(links)}候補 / {n}検査</h2><ul>'+''.join(links)+'</ul>')
    if base is None:sections.append('<p>99 GPU は未撮影。GPU検査の件数は未確定です。</p>')
    pager=root/'99_検査候補.html';pager.write_text('<!doctype html><meta charset="utf-8"><title>99 画素検査</title><body style="font:16px/1.65 system-ui;max-width:64em;margin:2em auto"><h1>99 画素検査</h1><p>口は基準写真で唇・舌・動いた場所を2画素広げて除外し、肌で静止時からRGBのいずれかが11以上変わった画素を数えました。1画素から候補とします。隣接検査は5ポイントごとの平均RGB差が近所の中央値の3.5倍を超え、口1.1・目1.5も超える箇所を抽出します。各検査の候補には正常な絵変わりも含まれます。</p>'+''.join(sections)+'</body>')
    # 症状の実物。GPUの99撮影後は同じ欄に比較を追加。
    columns=[('94 GPU',old/'94'),('98 GPU',old/'98'),('98 VRM CPU',root/'98_shots'),('99 VRM CPU',cpu)]
    if base:columns += [('97 GPU',base/'97'),('99 GPU',base/'99')]
    samples=[('happy',50,0),('happy',50,45),('angry',50,0),('angry',25,45)]
    w,h=158,109;pg=Image.new('RGB',(126+len(columns)*w,30+len(samples)*h),'white');pen=ImageDraw.Draw(pg)
    for j,(title,_) in enumerate(columns):pen.text((130+j*w,4),title,font=font,fill='black')
    for i,(k,p,a) in enumerate(samples):
        pen.text((3,50+i*h),f'{k} {p}% {a}°',font=font,fill='black')
        for j,(_,folder) in enumerate(columns):
            f=photo(folder,k,a,p)
            if f.exists():
                im=Image.fromarray(mouth(pixels(f),a).astype('B'));im=im.resize((w-2,h-2),Image.Resampling.NEAREST)
                pg.paste(im,(126+j*w,30+i*h))
    pg.save(root/'99_口診断.png')
    # 各系統を同時50%で比較。撮影後はGPU2列を自動で加える。
    poses=[('aa50_ih50','あ＋い'),('aa50_happy50','あ＋喜'),('blink50_happy50','閉＋喜'),('angry50_ih50','怒＋い')]
    lanes=[('VRM CPU',cpu)]+([('97 GPU',base/'97'),('99 GPU',base/'99')] if base else [])
    pg=Image.new('RGB',(192*len(poses),len(lanes)*2*220),'white');pen=ImageDraw.Draw(pg)
    for i,(title,folder) in enumerate(lanes):
        for z,a in enumerate((0,45)):
            y=(i*2+z)*220
            for j,(key,label) in enumerate(poses):
                f=photo(folder,key,a,100)
                if not f.exists():continue
                pen.text((j*192+2,y+2),f'{label}　{title}　{a}°',font=font,fill='black')
                with Image.open(f) as im:pg.paste(im.convert('RGB').resize((192,192),Image.Resampling.LANCZOS),(j*192,y+25))
    pg.save(root/'99_同時がけ.jpg',quality=93)

    print(json.dumps(summary(res),ensure_ascii=False))
if __name__=='__main__':main()

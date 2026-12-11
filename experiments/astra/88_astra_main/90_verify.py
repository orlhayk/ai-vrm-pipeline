"""正面投影と使用する実PNGでA/B・中間形・白縁を比較する。3Dの遮蔽は測らない。"""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageChops
import json,runpy

root=Path(__file__).resolve().parent
cfg=runpy.run_path(str(root/'90_mouth_settings.py'))
assets=cfg['ASSETS'];meta=cfg['metadata']()
neutral86=Image.open(root/'入力/86_mouth/mouth86.png').convert('RGBA')
neutral90=Image.open(assets/'mouth90_neutral.png').convert('RGBA')
clean=Image.open(assets/'mouth_clean_rgb.png').convert('RGB')
erase=Image.open(assets/'mouth_erase_mask.png').convert('L')
delta=ImageChops.difference(neutral86.convert('RGB'),neutral90.convert('RGB'))
rmask=delta.getchannel('G').point(lambda x:255 if x else 0)
LZ=Image.Resampling.LANCZOS
def art(name,t):
    stem=meta[name]['id']
    rgb=Image.open(assets/(stem+'_rgb.png')).convert('RGB')
    alpha=Image.open(assets/(stem+'_mask.png')).convert('L')
    if name=='あ' and t<.70:
        f=min(1,max(0,(t-.30)/.40))
        rgb=Image.blend(Image.open(assets/'a_early_rgb.png'),rgb,f)
        alpha=Image.blend(Image.open(assets/'a_early_mask.png'),alpha,f)
    return rgb,alpha
def sample(variant,name,t,close):
    prefix='口寄り' if close else '顔全体'
    im=Image.open(root/'89_shots'/f'{prefix}_正面_中立.png').convert('RGB')
    scale=.085 if close else .26
    z=lambda y:(1-y/1024+3.7467)/2.9124
    cz=z(736) if close else 1.43
    def xy(x,y):
        return (round(380+760/scale*(x/1024-.49996)/3.0788),round(280-760/scale*(z(y)-cz)))
    def overlay(rgb,mask,box,factor=1):
        l,u=xy(*box[:2]);r,d=xy(*box[2:])
        if r<=l or d<=u:return
        m=mask.resize((r-l,d-u),LZ)
        if factor!=1:m=m.point(lambda p:round(p*factor))
        im.paste(rgb.resize(m.size,LZ),(l,u),m)
    uvbox=(424,676,600,750)
    overlay(neutral90.convert('RGB'),rmask,uvbox)
    if name and t:
        legacy=name in cfg['LEGACY']
        gate=min(1,(3 if legacy else 8)*t)
        skin=clean
        if not legacy and t<.125:
            factor=1+32*t
            transform=(factor,0,(1-factor)*clean.width*.5,0,1,0)
            def shrink(frame):return frame.transform(frame.size,Image.Transform.AFFINE,transform,Image.Resampling.BILINEAR)
            line=shrink(neutral90.convert('RGB'));under=shrink(clean)
            with_line=ImageChops.add(ImageChops.subtract(clean,ImageChops.subtract(under,line)),ImageChops.subtract(line,under))
            skin=Image.blend(clean,with_line,max(0,1-8*t))
        overlay(skin,erase,uvbox,gate if legacy else min(1,40*t))
        rgb,m=art(name,t);overlay(rgb,m,cfg['pose_box'](variant,name,t,meta),gate)
    return im

font=lambda s:ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',s)
def outline(im):return im.point(lambda p:255 if p>=128 else 0).getbbox()

def main():
    names=['中立',*cfg['NAMES']]
    sheet=Image.new('RGB',(1770,965),'#fcfaf7');dr=ImageDraw.Draw(sheet)
    def label(x,y,t,s=22):dr.text((x,y),t,font=font(s),fill='#382b26')
    label(16,8,'候補6　口の大きさ比較',32)
    label(980,15,'89の同一カメラ正面に90の口を配置したPIL合成',20)
    for i,n in enumerate(names):label(115+i*235,64,n)
    for row,variant in enumerate(('A','B')):
        top=108+row*280;label(14,top+62,'案'+variant,29)
        for i,n in enumerate(names):
            x=94+i*237
            face=sample(variant,n if i else None,1,False)
            sheet.paste(face.resize((226,167),LZ),(x,top))
            close=sample(variant,n if i else None,1,True)
            sheet.paste(close.crop((212,181,548,403)).resize((140,92),LZ),(x+43,top+172))
    label(16,676,'「あ」の開き始め　口の寄り・同倍率',23)
    for i,t in enumerate((0,.125,.25,.4,.6,1)):label(171+i*251,722,f'{100*t:g}%')
    for j,variant in enumerate(('A','B')):
        y=760+98*j;label(20,y+22,'案'+variant)
        for i,t in enumerate((0,.125,.25,.4,.6,1)):
            im=sample(variant,'あ',t,True).crop((230,192,530,407))
            # 口の位置は89寄りで固定。元の顔の画素寸法も両案で共通。
            sheet.paste(im.resize((134,96),LZ),(141+i*251,y))
    sheet.save(root/'_viz90.png')
    proof=Image.new('RGB',(1080,580),'#fcfaf7');d=ImageDraw.Draw(proof)
    def panel(x,y,title,im,size):
        d.text((x,y),title,font=font(18),fill='#382b26')
        im=im.copy();im.thumbnail(size,LZ);proof.paste(im,(x,y+36))
    panel(10,8,'86・閉じ口（撮影）',Image.open(root/'入力/86_mouth/後_正面.png').crop((235,225,670,330)),(345,153))
    panel(365,8,'89・閉じ口（撮影）',Image.open(root/'89_shots/口寄り_正面_中立.png').crop((219,183,542,261)),(345,153))
    panel(720,8,'90・下の白縁を補正（PIL）',sample('A',None,0,True).crop((219,183,542,261)),(345,153))
    for i,view in enumerate(('正面','45度')):
        im=Image.open(root/'89_shots'/f'口寄り_{view}_あ.png').convert('RGB')
        d0=ImageDraw.Draw(im);y=round(280+760/.085*(750-736)/(1024*2.9124))
        d0.line((50,y,164,y),fill='#306f90',width=2);d0.line((550,y,675,y),fill='#306f90',width=2)
        panel(i*360+10,217,'89・'+view+'　青線は口86面の下端高',im.crop((100,163,675,485)),(348,292))
    panel(731,217,'90 A・正面（PIL）',sample('A','あ',1,True).crop((100,163,675,485)),(335,292))
    d.text((16,513),'下段の89は実際の撮影。90の45度の縁と遮蔽は、Blenderでの撮影待ち。',font=font(19),fill='#382b26')
    proof.save(root/'90_縁の照合.png')
    metrics={}
    for v in ('A','B'):
        metrics[v]={}
        for n in cfg['NAMES']:
            rows=[]
            for t in ((.125,.25,.4,.6,1) if n=='あ' else (1,)):
                box=cfg['pose_box'](v,n,t,meta)
                _,m=art(n,t)
                # 1元画素あたり8サンプルで実配置したα50%の範囲を測る。
                scaled=m.resize((round((box[2]-box[0])*8),round((box[3]-box[1])*8)),LZ)
                x,y,r,b=outline(scaled)
                rows.append({'value':t,'width_px':(r-x)/8,'height_px':(b-y)/8,'upper_y':round(box[1]+y/8,3)})
            metrics[v][n]=rows
    for v in metrics:
        for n,(w,h) in cfg['SIZES'][v].items():
            row=metrics[v][n][-1]
            assert abs(w-row['width_px'])<1 and abs(h-row['height_px'])<1
        steps=metrics[v]['あ']
        assert all(a['width_px']<b['width_px'] and a['height_px']<b['height_px'] for a,b in zip(steps,steps[1:]))
    for n in cfg['LEGACY']:
        assert metrics['A'][n]==metrics['B'][n]
        for suf in ('rgb','mask'):
            f=meta[n]['id']+'_'+suf+'.png'
            assert (root/'89_assets'/f).read_bytes()==(assets/f).read_bytes()
    for n in cfg['REVISED']:
        _,m=art(n,1);w,h=m.size
        assert not any(m.getpixel((x,y)) for x in (0,w-1) for y in range(h))
        assert not any(m.getpixel((x,y)) for y in (0,h-1) for x in range(w))
    assert neutral86.getchannel('A').tobytes()==neutral90.getchannel('A').tobytes()
    print(json.dumps({v:metrics[v]['あ'] for v in metrics},ensure_ascii=False))
    (assets/'PIL実測.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
    diag={'support_lower_edge_screen_y':round(280+760/.085*(750-736)/(1024*2.9124),2)}
    for angle in ('正面','45度'):
        old=Image.open(root/'89_shots'/f'口寄り_{angle}_あ.png').convert('RGB')
        rest=Image.open(root/'89_shots'/f'口寄り_{angle}_中立.png').convert('RGB')
        trace={}
        for y in (310,314,318,322,326):
            xs=[]
            for x in range(old.width):
                r,g,b=old.getpixel((x,y))
                bg=rest.getpixel((x,y))[1]
                if r-g>35 and bg-g>22 and bg>210:xs.append(x)
            row={'mouth_left':min(xs),'mouth_right':max(xs)}
            if angle=='45度':
                edge=next(x for x in range(350) if (lambda p:p[0]-p[1]>18 and p[1]<200)(rest.getpixel((x,y))))
                row.update(face_edge_x=edge,gap_to_mouth_px=min(xs)-edge)
            trace[y]=row
        diag[angle]=trace
    def bottom(m):
        return sum(m.getpixel((x,m.height-1))>=128 for x in range(m.width))
    diag['a_lower_border_pixels_alpha_ge_128']=[bottom(Image.open(root/'89_assets/a_mask.png')),bottom(Image.open(assets/'a_mask.png'))]
    (assets/'89写真との照合.json').write_text(json.dumps(diag,ensure_ascii=False,indent=2))
if __name__=='__main__':main()

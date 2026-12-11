"""PIL実測とドライバーの境界検査。既存の93写真は読み取りだけ。"""
from pathlib import Path
from statistics import median
import ast
import json
import runpy
from PIL import Image
ROOT=Path(__file__).resolve().parent
art=runpy.run_path(str(ROOT/'94_swap_art.py'))
old=art['old']
assets=art['OUT']
sky=old['skin']()
source=ROOT/'93_途中_C'
def image(stem):
    return Image.open(source/f'髪なし_正面_{stem}.png').convert('RGB')
def atlas(name):
    return Image.open(assets/f'94_{name}.png')
def tile(sheet,i):
    x=526*(i%8)+3
    y=294*(i//8)+3
    return sheet.crop((x,y,x+520,y+288)).convert('RGBA')
def darkest(pic,xs,ys):
    return median(min(pic.getpixel((x,y))[1] for y in ys) for x in xs)
def pct(values,x):
    return sorted(values)[round((len(values)-1)*x)]
def run():
    data={}
    # 左眼中央。G=0が最も暗い。写真と素材では解像度・照明が違うため系列別に記録する。
    data['93正面の列最小Gの中央値']={}
    for n,steps,ys in [('じと目',(0,.05,.1,.2,.3,.5,1),range(183,240)),
                       ('まばたき',(.7,.8,.9,1),range(200,256))]:
        data['93正面の列最小Gの中央値'][n]={f'{v:.2f}':darkest(image(f'{n}{v:.2f}'),range(185,286),ys) for v in steps}
    tree=ast.parse((ROOT/'94_swap_build.py').read_text())
    build=next(n for n in tree.body if isinstance(n,ast.FunctionDef))
    controls={'active','q','bank','smile','frame_j','frame_s','frame_w','frame_b','frames'}
    constants=[n for n in build.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id in controls]
    config={}
    exec(compile(ast.Module(constants,type_ignores=[]),'94_制御式','exec'),config)
    sheets={n:atlas(n) for n in ('じと目','笑い目','おどろき','まばたきL','まばたきR')}
    labels=('じと目','笑い目','おどろき','まばたき')
    samples={}
    for side in ('L','R'):
        for k,name in enumerate(labels):
            values=(0,.05,.1,.15,.2,.3,.4,.5,1) if k<3 else (.6,.7,.75,.8,.85,.9,.93,.96,1)
            seq={}
            for v in values:
                state=dict.fromkeys('jswb',0.)
                state['jswb'[k]]=v
                f=eval(config['active'],state)
                expect=0<v<1/3 if k<3 else .7<v<.96
                assert f==expect,(name,v)
                if not f:
                    seq[str(v)]={'表示':'93の元出力'}
                    continue
                index=eval(config['bank'],state)
                assert index==k,(side,k,v,index)
                i=round(eval(config['frames'][index],state)*63)
                sheet=sheets[name+side if k==3 else name]
                im=Image.alpha_composite(sky,tile(sheet,i))
                seq[str(v)]={'一枚の段':i,'列最小Gの中央値':darkest(im,range(238,355),range(36,241))}
            samples[side+name]=seq
    data['94の制御式とPIL']=samples
    # 両端で採用絵を再サンプルしたものとRGBA全画素一致。Blenderの出力経路は元材質。
    from PIL import ImageOps
    targets={'じと目':art['pair'](ROOT/'93_素材','93_じと目_C_L'),
             '笑い目':art['pair'](ROOT/'91_assets','smileeye_L'),
             'おどろき':art['pair'](ROOT/'89_assets','wide_L')}
    for side in 'LR':
        pic=Image.open(ROOT/'92_ocular'/f'{side}_closed_skin92.png').convert('RGBA').resize((520,288),art['LZ'])
        targets['まばたき'+side]=pic if side=='L' else ImageOps.mirror(pic)
    for n,p in targets.items(): assert tile(sheets[n],63).tobytes()==p.tobytes(),n
    data['終端']={'一致した素材':list(targets),'検査':'同じ520×288に換算後、段63のRGBA全画素一致'}
    _,top,bottom,close=art['ocular']['features']('L')
    def source_position(x,t):
        return top(x)+(min(max(close(x),top(x)),bottom(x))-top(x))*t
    joins={}
    for side in 'LR':
        for stem,n,i,t in [('じと目0.00','じと目',0,0),('じと目1.00','じと目',63,.52),
                           ('まばたき0.70','まばたき'+side,44,.70),('まばたき1.00','まばたき'+side,63,1)]:
            oldpic=image(stem)
            newpic=Image.alpha_composite(sky,tile(sheets[n],i))
            differences=[]
            for x in range(307,444):
                y0=round(source_position(x,t))
                points=range(y0-17,y0+2)
                def delta(pic,coords):
                    yy=[y for y in points if pic.getpixel(coords(y))[1]<90]
                    return median(yy) if yy else None
                a=delta(oldpic,lambda y:tuple(map(round,old['face_xy'](x if side=='L' else 1024-x,y))))
                b=delta(newpic,lambda y:(2*(x-224),2*(y-462)))
                if a is not None and b is not None:differences.append(abs(a-b))
            joins[side+stem]={'有効列':len(differences),'中央値':median(differences),'90百分位':pct(differences,.90)}
    data['93正面と94素材の線心絶対差_元絵px']=joins
    data['方法']='写真の最小Gは撮影x185〜285。素材側は2倍画像のx238〜354。線心は元絵x307〜443と鏡像、上まぶたの開口上端y−17〜y+1のG<90の中央値。'
    data['未確認']='94を適用したBlenderのレンダー、両眼45度の輪郭、再exec、VRM実機。'
    path=assets/'94_照合.json'
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2))
    print(json.dumps(joins,ensure_ascii=False))
if __name__=='__main__':run()

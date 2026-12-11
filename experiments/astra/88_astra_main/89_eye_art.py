"""88の左格子（右は折り返し）を使って、表情の目の部分だけを取り出す。"""
from pathlib import Path
from bisect import bisect_right
import runpy,json,math
from PIL import Image,ImageOps,ImageDraw,ImageFilter,ImageChops
root=Path(__file__).resolve().parent
a=root/'89_assets';d=root/'入力/87_eyeL'
lib=runpy.run_path(str(root/'88_face_common.py'))
c=json.loads((d/'curves.json').read_text())
line=json.loads((d/'closed.json').read_text())['line']
grid,_=lib['left_grids'](c,line)
rest=grid(0); x0,y0,x1,y1=c['box']
size=((x1-x0)*2,(y1-y0)*2)
def src(k):
    path=(root/'eye88_L_iris.png') if k=='iris' else d/('eye87L_'+k+'.png')
    return Image.open(path).convert('RGBA').resize(size,Image.Resampling.LANCZOS)
def ink_only(im):
    mask=im.getchannel('G').point(lambda v:255 if v<209 else 0)
    mask=mask.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.7))
    out=im.copy();out.putalpha(ImageChops.multiply(mask,im.getchannel('A')))
    return out
def warp(im,end,count):
    out=Image.new('RGBA',size)
    for i in range(size[0]):
        x=x0+(i+.5)/2;k=(rest[0][0][0]-x)/2
        j=math.floor(k);w=k-j
        if j<0 or j>=len(rest[0])-1:continue
        def trace(g):return [row[j][1]*(1-w)+row[j+1][1]*w for row in g[:count]]
        m,n=trace(rest),trace(end)
        for v in range(max(0,math.ceil((n[0]-y0)*2-.5)),min(size[1],math.ceil((n[-1]-y0)*2-.5))):
            y=y0+(v+.5)/2;q=bisect_right(n,y)-1
            if q<0 or q>=len(n)-1:continue
            sy=m[q]+(y-n[q])*(m[q+1]-m[q])/(n[q+1]-n[q])
            out.putpixel((i,v),im.getpixel((i,min(size[1]-1,max(0,int((sy-y0)*2))))))
    return out
def open_pose(t):
    end=grid(t)
    aperture=Image.new('L',size)
    cols=[i for i,(x,y) in enumerate(end[18]) if c['xa']<=x<=c['xb'] and end[26][i][1]-y>.2]
    contour=[((end[row][i][0]-x0)*2,(end[row][i][1]-y0)*2)
             for row,order in ((18,cols),(26,reversed(cols))) for i in order]
    ImageDraw.Draw(aperture).polygon(contour,fill=255)
    aperture=aperture.filter(ImageFilter.GaussianBlur(.8))
    lid=src('lid')
    aperture=ImageChops.multiply(aperture,ImageOps.invert(warp(lid,end,35).getchannel('A')))
    scl=Image.open(d/'eye87L_sclera.png').convert('RGB').resize(size,Image.Resampling.LANCZOS).convert('RGBA')
    under=Image.alpha_composite(scl,src('iris'))
    under.putalpha(aperture)
    lash=ink_only(lid)
    lash.paste((0,0,0,0),(0,0,size[0],(487-y0)*2))
    im=Image.alpha_composite(under,warp(lash,end,35))
    return Image.alpha_composite(im,warp(src('crease'),end,19))
def smile():
    # 採用済みの閉じ目の毛先・色を残し、両端を固定して中央を上へ運ぶ。
    im=ink_only(src('closed'))
    out=Image.new('RGBA',size)
    for i in range(size[0]):
        x=x0+(i+.5)/2
        t=(x-258)/(455-258)
        if not 0<=t<=1:continue
        dy=-round(2*32*math.sin(math.pi*t)**1.25)
        out.paste(im.crop((i,0,i+1,size[1])),(i,dy))
    return out
for kind,im in [('smileeye',smile()),('jito',open_pose(.52)),('wide',open_pose(-.24))]:
    for side,pic in [('L',im),('R',ImageOps.mirror(im))]:
        # 透明画素の黒が線形補間に入らないよう境界色を外へにじませて保存。
        mask=pic.getchannel('A');rgb=pic.convert('RGB')
        for _ in range(3):
            valid=mask.point(lambda v:255 if v>3 else 0)
            expand=valid.filter(ImageFilter.MaxFilter(3))
            rim=ImageChops.subtract(expand,valid)
            rgb.paste(rgb.filter(ImageFilter.MaxFilter(3)),mask=rim)
            mask=ImageChops.lighter(mask,rim)
        rgb.save(a/f'{kind}_{side}_rgb.png');pic.getchannel('A').save(a/f'{kind}_{side}_mask.png')

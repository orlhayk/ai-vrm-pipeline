"""同じ99の画素を、肌または97の眼の支持面に載せて、97の元絵と比較する。"""
from importlib import import_module
from pathlib import Path
import numpy as np,json
from PIL import Image,ImageDraw
C=import_module('102_common');B=import_module('102_build');P=import_module('102_pixels');G=B.B
def setup():
    src=B.Asset(99);old=B.Asset(100);reader=P.R.Viewer(C.ROOT/'99_試験.vrm');raw=P.R.Viewer(C.ROOT/'100_試験.vrm')
    head=[p for p in raw.pose({}) if p[0]=='100_頭']
    geom=G.B;geom.L['Blend'].__init__.__globals__['SOURCE']=C.SOURCE;obs=geom.L['Blend']().ids(b'OB')
    parts={};reference={};bg={}
    for side,x0,x1 in [('L',-.084,-.008),('R',.008,.084)]:
        name='目89_'+side+'_表情';_,pos,uv,ix,keys=next(geom.get_geom(obs[name],name))
        reference[side]=np.array(pos),np.array(uv),np.array(ix,dtype='uint32')
        lo=np.array([x0,1.426]);pitch=np.array([(x1-x0)/176,.05/112]);seen=set()
        pic=src.image(src.prim('99_頭')['material']).convert('RGB')
        ch=G.chart('eye',(x0,1.426),(x1,1.476),176,112,{})
        bg[side]=G.background(ch,pic)
        for name in src.nodes:
            if not name.startswith('99_眼'+side):continue
            xyz,u,idx=src.geo(name);fs=idx.reshape(-1,3);cells=np.floor((xyz[fs,:2].mean(1)-lo)/pitch).astype(int)
            pts=[];coords=[];faces=[];colors=[]
            for (i,j),tri in zip(cells,fs):
                if (i,j) in seen:continue
                seen.add((i,j));n=len(pts);pts.extend(lo+pitch*np.array([(i,j),(i+1,j),(i+1,j+1),(i,j+1)]))
                coords.extend([u[tri[0]]]*4);colors.append(bg[side][111-j,i])
                faces.extend(n+t for t in (0,1,2,0,2,3))
            xy=np.array(pts);z=B.sample_depth(np.array(pos),np.array(ix).reshape(-1,3),xy)
            parts[name]=(np.column_stack((xy,z)),np.array(coords),np.array(faces,dtype='uint32'),np.array(colors))
    return reader,head,parts,reference
def main():
    # Read the final VRM for this comparison, including its stored mask and optical sampling.
    reader,head,_,ref=setup();final=P.R.Viewer(C.VRM)
    eyes=json.loads((C.ROOT/'99_目の段表.json').read_text());rows=[];GEO=G.B
    poses=[('blink',0),('blink',50),('blink',100),('happy',50),('angry',50)]
    sheet=Image.new('RGB',(3*350,len(poses)*2*118),'#fffaf5');pen=ImageDraw.Draw(sheet)
    for i,(k,p) in enumerate(poses):
        w={k:p/100};skin=[v for v in reader.pose(w) if v[0]=='99_頭' or '眼' in v[0]]
        raised=[v for v in final.pose(w) if v[0]=='102_頭' or '眼' in v[0]];original=list(head)
        for side in ('L','R'):
            row=next(r for r in eyes[side] if r['control']==k and r['percent']==p)
            tile=GEO.tile(Image.open(C.ROOT/row['file']).convert('RGBA'),row['tile'],'R' if row['mirror'] else 'L')
            pos,uv,ix=ref[side];original.append((side,pos,uv,ix,np.array(tile),2,.5,1))
        for j,yaw in enumerate((45,85)):
            box=(0,187,350,287);imgs=[P.raster(reader,parts,yaw,box) for parts in (original,skin,raised)]
            refim,refdepth=imgs[0];base,headz=P.raster(reader,head,yaw,box)
            from scipy.ndimage import binary_dilation
            region=binary_dilation(np.max(abs(refim.astype('i2')-base),axis=2)>12,iterations=3)
            # Reference silhouette from actual colour. Transparent 97 eye edges do not necessarily write depth.
            outside=~np.isfinite(headz)
            visible_ref=outside&(np.max(abs(refim.astype('i2')-base),axis=2)>12)
            line=dict(pose=k,p=p,yaw=yaw,reference_outline_pixels=int(visible_ref.sum()))
            for l,(label,(im,z)) in enumerate(zip(('97原画','肌','浮き面'),imgs)):
                ink=np.max(abs(im.astype('i2')-base),axis=2)>12
                if l:line[label]=dict(mae=round(float(abs(im.astype('i2')-refim)[region].mean()),3),
                        outside=int((ink&~region).sum()),extra_outline=int((outside&ink&~visible_ref).sum()),missing_outline=int((visible_ref&~ink).sum()))
                y=(i*2+j)*118;x=l*350;sheet.paste(Image.fromarray(im),(x,y+18));pen.text((x+3,y),f'{label} {k} {p}% {yaw}°',font=P.R.FONT,fill='#342923')
            rows.append(line)
    (C.ROOT/'102_目比較.json').write_text(json.dumps(dict(vrm=C.sha(C.VRM),rows=rows),ensure_ascii=False,indent=2))
    sheet.save(C.ROOT/'102_目比較.jpg',quality=94)
if __name__=='__main__':main()

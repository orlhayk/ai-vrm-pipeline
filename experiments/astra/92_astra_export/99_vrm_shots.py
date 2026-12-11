"""VRMの内蔵画像を読み、正面・斜め・上下から同じカメラで比較する。"""
from importlib import import_module
from pathlib import Path
import json,math
import numpy as np
from PIL import Image,ImageDraw,ImageFont
C=import_module('99_common');R=import_module('98_vrm_shots');M=R.M
OUT=C.ROOT/'99_shots';SIDE=C.ROOT/'99_輪郭';FONT=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',13)
class Viewer(R.Reader):
    def __init__(self,path):
        super().__init__(path);d,_=C.read(path)
        self.names={i:n['name'] for i,n in enumerate(d['nodes'])}
        self.nearest=[d['samplers'][d['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]['sampler']].get('minFilter')==9728 for m in d['materials']]
    def pose(self,raw):
        weights=C.effective(raw,self.exp);offset=np.zeros((len(self.mat),2))
        opacity=np.array([m[2] for m in self.mat])
        for name,w in weights.items():
            for b in self.exp[name].get('textureTransformBinds',[]):offset[b['material']]+=np.array(b['offset'])*w
            for b in self.exp[name].get('materialColorBinds',[]):
                i=b['material'];opacity[i]+=w*(b['targetValue'][3]-self.mat[i][2])
        parts=super().pose(raw);result=[]
        visible=[(n,m) for n,m,*_ in self.parts if self.mat[m][1]!=1 or opacity[m]>=self.mat[m][3]]
        if len(visible)!=len(parts):raise ValueError('材質ゲート不一致')
        for (n,m),(xyz,uv,ix,pic,mode,cut,alpha) in zip(visible,parts):
            if self.nearest[m]:
                # 同じ画素の小面では全頂点が同一UV。NEARESTをテクセル中心で読む。
                dims=np.array([pic.shape[1],pic.shape[0]]);p=np.floor((uv+offset[m])*dims)
                if (p<0).any() or (p>=dims).any():raise ValueError('色表の範囲外')
                uv=(p+.5)/dims
            result.append((self.names[n],xyz,uv,ix,pic,mode,cut,alpha))
        return result
    def photo(self,parts,yaw,pitch=0,close=False,eye_crop=False):
        w,h,span,cy,cz=(M.W,M.H,M.SPAN,M.CY,M.CZ) if close else (440,440,.30,1.461,.03)
        if eye_crop:w,h,span,cy,cz=1040,400,.202,1.448,.075
        rgb=np.empty((h,w,3),'f');rgb[:]=M.LINEAR[[223,218,213]];depth=np.full((h,w),-np.inf)
        s,c=math.sin(math.radians(yaw)),math.cos(math.radians(yaw));v,u=math.sin(math.radians(pitch)),math.cos(math.radians(pitch))
        for name,xyz,uv,ix,tex,mode,cut,alpha in parts:
            x,y,z=xyz.T;dy=y-cy;forward=x*s+(z-cz)*c
            cam=np.column_stack((w/2+(x*c-(z-cz)*s)*w/span,h/2-(dy*u-forward*v)*w/span,dy*v+forward*u,uv))
            self.f(w,h,rgb.ctypes.data,depth.ctypes.data,cam.ctypes.data,ix.ctypes.data,len(ix),tex.ctypes.data,tex.shape[1],tex.shape[0],M.LINEAR.ctypes.data,mode,alpha,cut)
        return M.encode(rgb),np.isfinite(depth)
def main():
    OUT.mkdir(exist_ok=True);SIDE.mkdir(exist_ok=True)
    v=Viewer(C.VRM);cases=C.cases()
    for i,(k,p,w) in enumerate(cases):
        state=v.pose(w)
        for a in (0,45):v.photo(state,a)[0].save(OUT/f'{k}_{a}_{C.label(p)}.png')
        if i%50==0:print('99 CPU',i,len(cases),flush=True)
    (OUT/'99_撮影条件.json').write_text(json.dumps(cases))
    # 97の元頭、98の口のふた・絵の有無、99の眉を外した肌で、背景へ出た画素を数える。
    B=M.B;B.L['Blend'].__init__.__globals__['SOURCE']=C.SOURCE
    obs=B.L['Blend']().ids(b'OB');_,p,t,ix,_=next(B.get_geom(obs[B.L['BODY']],B.L['BODY']))
    old=Viewer(C.ROOT/'98_試験.vrm');oldpose=old.pose({'aa':1})
    head=next(piece for piece in oldpose if piece[0]=='98_頭')
    original=[('元頭',np.array(p),np.array(t),np.asarray(ix,dtype='uint32'),*head[4:])]
    new=[x for x in v.pose({'aa':1}) if 'まゆ' not in x[0]]
    cap=[x for x in oldpose if x[0] in ('98_頭','98_口の肌')]
    stats=[]
    for yaw in (-85,-75,-45,45,60,75,85,90):
        for pitch in (-15,0,15):
            reference,refmask=v.photo(original,yaw,pitch)
            newim,nmask=v.photo(new,yaw,pitch);_,cmask=v.photo(cap,yaw,pitch)
            for key,w in [('aa',{'aa':1}),('喜',{'happy':.5}),('怒',{'angry':.5})]:
                parts=[x for x in old.pose(w) if 'まゆ' not in x[0]]
                oldim,omask=v.photo(parts,yaw,pitch)
                _,mouthmask=v.photo([x for x in parts if not x[0].startswith('98_眼')],yaw,pitch)
                stats.append([yaw,pitch,key,int((omask&~refmask).sum()),int((mouthmask&~cmask).sum()),int((cmask&~refmask).sum()),int((nmask&~refmask).sum()),int((refmask&~nmask).sum())])
                if key=='aa':
                    page=Image.new('RGB',(3*220,245),'white')
                    for i,(im,label) in enumerate([(reference,'97 元の肌'),(oldim,'98 束つき'),(newim,'99 肌に描画')]):
                        page.paste(im.resize((220,220)),(i*220,24));ImageDraw.Draw(page).text((i*220+5,2),label,font=FONT,fill='black')
                    page.save(SIDE/f'角度_{yaw}_{pitch}.jpg',quality=92)
            if yaw==45 and pitch==0:
                ref,rm=v.photo(original,yaw,close=True);oldimg,om=v.photo([q for q in oldpose if 'まゆ' not in q[0]],yaw,close=True)
                ni,nm=v.photo(new,yaw,close=True);_,cm=v.photo(cap,yaw,close=True)
                close=dict(old=int((om&~rm).sum()),cap=int((cm&~rm).sum()),added=int((om&~cm).sum()),new=int((nm&~rm).sum()))
                imgs=[ref,oldimg,ni];pg=Image.new('RGB',(M.W*3,M.H+26),'white')
                for j,im in enumerate(imgs):pg.paste(im,(j*M.W,26));ImageDraw.Draw(pg).text((j*M.W+5,4),['97 元の肌','98 口つき','99 口つき'][j],font=FONT,fill='black')
                pg.save(SIDE/'99_口45度.png')
        print('輪郭',yaw,flush=True)
    (SIDE/'99_結果.json').write_text(json.dumps(dict(columns=['yaw','pitch','pose','98全体の追加','98ふた以外の口の追加','98ふたの追加','99追加','99欠け'],rows=stats,close45=close),ensure_ascii=False))
if __name__=='__main__':main()

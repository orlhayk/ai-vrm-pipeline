# 依頼116: パーカーの絵に、材質で掛けていた色合わせ(HSV 0.5/0.74/1.07)を焼きこんで 2048 の絵にする。
# 注意: 絵の写し(copy)へ pixels を書いて save しても元の絵が出る。必ず新しい絵(images.new)へ書く。
import bpy,numpy as np
def make_parka_tex(hv=(0.5,0.74,1.07,1.0),size=2048,path='./work/mcp_workspace/116_vrm/tex/パーカー.png'):
    src=bpy.data.images['pink_hoodie_3d_model_basecolor.jpg']
    tmp=src.copy(); tmp.scale(size,size)
    a=np.empty(size*size*4,dtype=np.float32); tmp.pixels.foreach_get(a); a=a.reshape(-1,4); bpy.data.images.remove(tmp)
    rgb=a[:,:3].astype(np.float64)
    lin=np.where(rgb<=0.04045,rgb/12.92,((rgb+0.055)/1.055)**2.4)
    mx=lin.max(1); mn=lin.min(1); d=mx-mn; H=np.zeros_like(mx); nz=d>1e-12
    r,g,b=lin[:,0],lin[:,1],lin[:,2]
    i=nz&(mx==r); H[i]=((g-b)[i]/d[i])%6
    i=nz&(mx==g)&(mx!=r); H[i]=(b-r)[i]/d[i]+2
    i=nz&(mx==b)&(mx!=r)&(mx!=g); H[i]=(r-g)[i]/d[i]+4
    H/=6; S=np.where(mx>1e-12,d/np.maximum(mx,1e-12),0); V=mx
    H=(H+hv[0]-0.5)%1.0; S=np.clip(S*hv[1],0,1); V=V*hv[2]
    k=H*6; ii=np.floor(k).astype(int)%6; f=k-np.floor(k); p_=V*(1-S); q=V*(1-S*f); t=V*(1-S*(1-f))
    out=np.zeros_like(lin)
    for n_,(R,G,B) in enumerate(((V,t,p_),(q,V,p_),(p_,V,t),(p_,q,V),(t,p_,V),(V,p_,q))):
        s_=ii==n_; out[s_,0]=R[s_]; out[s_,1]=G[s_]; out[s_,2]=B[s_]
    out=np.clip(lin*(1-hv[3])+out*hv[3],0,1)
    sr=np.where(out<=0.0031308,out*12.92,1.055*out**(1/2.4)-0.055)
    res=np.ones((size*size,4),dtype=np.float32); res[:,:3]=sr
    old=bpy.data.images.get('焼き_パーカー')
    im=bpy.data.images.new('焼き_パーカー_新',size,size,alpha=False); im.pixels.foreach_set(res.ravel()); im.update()
    im.filepath_raw=path; im.file_format='PNG'; im.save()
    if old:
        old.user_remap(im); bpy.data.images.remove(old)
    im.name='焼き_パーカー'; im.source='FILE'; im.filepath=path; im.reload()
    return a[:,:3].mean(0), sr.mean(0)

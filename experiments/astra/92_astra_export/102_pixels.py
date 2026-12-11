"""440画素の基準カメラから、指定された範囲だけを計算する。"""
from importlib import import_module
import math
import numpy as np
from PIL import Image
R=import_module('99_vrm_shots');M=R.M
def mouthbox(yaw):
    x={0:173,45:116,70:88}[yaw];return (x,295,x+94,365)
def raster(reader,parts,yaw,box):
    x0,y0,x1,y1=box;w,h=x1-x0,y1-y0
    rgb=np.empty((h,w,3),'f');rgb[:]=M.LINEAR[[223,218,213]];depth=np.full((h,w),-np.inf)
    s,c=math.sin(math.radians(yaw)),math.cos(math.radians(yaw));scale=440/.30
    for name,xyz,uv,ix,tex,mode,cut,alpha in parts:
        x,y,z=xyz.T
        px=220+(x*c-(z-.03)*s)*scale-x0;py=220-(y-1.461)*scale-y0
        if px.max()<0 or px.min()>w or py.max()<0 or py.min()>h:continue
        points=np.column_stack((px,py,x*s+(z-.03)*c,uv))
        reader.f(w,h,rgb.ctypes.data,depth.ctypes.data,points.ctypes.data,ix.ctypes.data,len(ix),tex.ctypes.data,tex.shape[1],tex.shape[0],M.LINEAR.ctypes.data,mode,alpha,cut)
    return np.asarray(M.encode(rgb)),depth

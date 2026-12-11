"""幅・高さは head_front の画素、絵の不透明輪郭（α50%）で指定。"""
from pathlib import Path
import json

ROOT = Path('./work/mcp_workspace/88_astra_main')
ASSETS = ROOT/'90_assets'
SIZES = {
    'A': {'あ': (52,46), 'い': (70,16), 'え': (62,34), 'お': (30,38)},
    'B': {'あ': (64,58), 'い': (82,20), 'え': (74,42), 'お': (36,46)},
}
ANCHOR = (512.,718.)  # 86の左右の口線の間。上縁をここに置き、下へ開く。
REVISED = ('あ','い','え','お')
LEGACY = ('う','にっこり')
NAMES = ('あ','い','う','え','お','にっこり')
STEPS = (.125,.25,.5,.75)
LEGACY_REST = (466.,714.,558.,722.)

def checked(value):
    if value not in SIZES: raise ValueError("VARIANT は 'A' または 'B' を指定してください")
    return value

def pose_box(variant,name,t,meta):
    """マスクの余白を除いて寸法指定。小開口は初めから幅と高さが一緒に増す。"""
    if name in LEGACY:
        return tuple(a+(b-a)*t for a,b in zip(LEGACY_REST,meta[name]['box89']))
    width,height=SIZES[checked(variant)][name]
    # 値0で不可視の新しい格子は小さい丸。旧92×8pxの待機面と分離。
    width=4+(width-4)*t
    height=3+(height-3)*t
    u0,v0,u1,v1=meta[name]['ink_fraction']
    w,h=width/(u1-u0),height/(v1-v0)
    x=ANCHOR[0]-width/2-u0*w
    y=ANCHOR[1]-v0*h
    return (x,y,x+w,y+h)

def metadata():
    return json.loads((ASSETS/'mouths.json').read_text())

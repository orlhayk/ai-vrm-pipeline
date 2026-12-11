"""89以来の既存ノードに新しい画像を割り当てる。スロット・キーの参照は保存。"""
from pathlib import Path

ROOT = Path('./work/mcp_workspace/88_astra_main')
ASSETS = ROOT/'91_assets'

def load(filename, mask=False):
    import bpy
    path=ASSETS/filename
    if not path.is_file():
        raise FileNotFoundError(path)
    image=bpy.data.images.load(str(path),check_existing=True)
    image.reload()
    if mask:
        image.colorspace_settings.name='Non-Color'
    return image

def match_pair(material, stem, replacement):
    """同名でも別パスの画像、または保存時にpackされた画像を識別。"""
    updates=[]
    for kind in ('rgb','mask'):
        before=f'{stem}_{kind}.png'
        after=f'{replacement}_{kind}.png'
        matches=[n for n in material.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and
                 Path(n.image.filepath).name in (before,after)]
        if len(matches)!=1:
            raise ValueError(f'{material.name}: {before} 対象数 {len(matches)}')
        updates.append((matches[0],load(after,kind=='mask')))
    return updates

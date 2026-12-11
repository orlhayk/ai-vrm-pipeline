"""84_eye_build.py の材質割当部を使う87.blend用の差し替え。格子・視線量・閉じ目は既存の84/85のもの。"""
def replace_right_iris():
    from pathlib import Path
    import bpy

    root = Path('./work/mcp_workspace/88_astra_main')
    iris = bpy.data.objects['目84_黒目']
    keys = iris.data.shape_keys.key_blocks
    for label in ('視線_外','視線_内','視線_上','視線_下'):
        if label not in keys:
            raise ValueError('依頼87の視線キーがありません: '+label)
    tex, = [n for n in iris.data.materials[0].node_tree.nodes if n.type == 'TEX_IMAGE']
    clean = bpy.data.materials['色_肌_顔'].node_tree.nodes['貼り_tex']
    def load(path):
        image = bpy.data.images.load(str(path),check_existing=True)
        image.reload()
        return image
    new = load(root/'eye88_R_iris.png')
    skin = load(root/'入力'/'face_paste_front_noeyeRL.png')
    tex.image = new
    clean.image = skin

replace_right_iris()

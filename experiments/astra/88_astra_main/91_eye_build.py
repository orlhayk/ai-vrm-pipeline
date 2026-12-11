"""89_eye_build の左右の表情面・キー・ドライバーを使い、笑い目のRGBと被覆率を更新。"""
def build():
    import bpy, runpy
    c=runpy.run_path('./work/mcp_workspace/88_astra_main/91_images.py')
    updates=[]
    for side in ('R','L'):
        eye=bpy.data.objects[f'目89_{side}_表情']
        for label in ('笑い目','じと目','おどろき'):
            if eye.data.shape_keys.key_blocks.get(label) is None:
                raise ValueError(f'{eye.name}: 依頼89の表情キー {label} が必要です')
        updates.extend(c['match_pair'](eye.data.materials[0],f'smileeye_{side}',f'smileeye_{side}'))
    for node,im in updates:
        node.image=im
    print('笑い目91　左右の∩を設定',len(updates),'画像')
build()

"""91の目を消した本体・左右のまぶた・閉じ目のテクスチャだけを交換。"""
def build():
    import bpy
    from pathlib import Path
    assets=Path('./work/mcp_workspace/88_astra_main/92_ocular')
    def image(name):
        tex=bpy.data.images.load(str(assets/name),check_existing=True)
        tex.reload()
        return tex
    face=bpy.data.materials['色_肌_顔'].node_tree.nodes['貼り_tex']
    changes=[(face,image('face92_clean.png'))]
    for name,file in [('目84_まぶた','R_lid'),('目85_閉じ目','R_closed'),
                      ('目87L_まぶた','L_lid'),('目87L_閉じ目','L_closed')]:
        nodes=bpy.data.objects[name].data.materials[0].node_tree.nodes
        # 92の開口テーブル・位置補正テーブルも同じ材質に入る。絵本体だけを選ぶ。
        tex,=[n for n in nodes if n.type=='TEX_IMAGE' and not n.name.startswith('92_')]
        changes.append((tex,image(file+'_skin92.png')))
    for node,im in changes:node.image=im
    print('92 肌と閉眼の画像',len(changes))
build()

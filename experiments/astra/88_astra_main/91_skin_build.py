"""本体の顔テクスチャと左右のまぶた・閉じ目のみを91へ。"""
def build():
    import bpy, runpy
    c=runpy.run_path('./work/mcp_workspace/88_astra_main/91_images.py')
    face=bpy.data.materials['色_肌_顔'].node_tree.nodes['貼り_tex']
    updates=[(face,c['load']('face91_clean.png'))]
    for name,stem in [('目84_まぶた','R_lid'),('目85_閉じ目','R_closed'),('目87L_まぶた','L_lid'),('目87L_閉じ目','L_closed')]:
        nodes=bpy.data.objects[name].data.materials[0].node_tree.nodes
        tex,=[n for n in nodes if n.type=='TEX_IMAGE']
        updates.append((tex,c['load'](stem+'_skin91.png')))
    for tex,image in updates:
        tex.image=image
    print('眉と目の間91',len(updates),'画像')
build()

def apply_skin():
    import runpy,bpy
    c=runpy.run_path('./work/mcp_workspace/88_astra_main/89_common.py')
    a=c['ASSETS']
    face=bpy.data.materials['色_肌_顔'].node_tree.nodes['貼り_tex']
    updates=[(face,c['old']['image'](a/'face89_clean.png'))]
    for name,stem in [('目84_まぶた','R_lid'),('目85_閉じ目','R_closed'),('目87L_まぶた','L_lid'),('目87L_閉じ目','L_closed')]:
        nodes=bpy.data.objects[name].data.materials[0].node_tree.nodes
        tex,=[n for n in nodes if n.type=='TEX_IMAGE']
        updates.append((tex,c['old']['image'](a/(stem+'_skin89.png'))))
    for tex,image in updates:tex.image=image
apply_skin()

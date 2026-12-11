"""MCP Blenderで exec(open(path).read())。眉の座標は元画像の半開区間。"""
def build_brows87():
    from math import ceil
    from pathlib import Path
    import runpy

    root = Path('./work/mcp_workspace/87_astra_main')
    lib = runpy.run_path(str(root/'87_face_common.py'))
    assets = root/'入力'/'85_brow_mouth'
    geometry = lib['data'](assets/'geometry85.json')
    face = lib['Face']()
    layers = []
    for side in ('R','L'):
        filename = 'brow85_'+side
        name = 'まゆ87_'+side
        box = geometry[filename]['box']
        x0,y0,x1,y1 = box
        nx,ny = ceil((x1-x0)/2),ceil((y1-y0)/2)
        grid = [[(x0+(x1-x0)*i/nx,y0+(y1-y0)*j/ny) for i in range(nx+1)] for j in range(ny+1)]
        ob,_ = lib['make_layer'](face,name,grid,box,0.00045)
        lib['material'](ob,assets/(filename+'.png'),'目84_まぶた','色_'+name)
        layers.append((name,ob))

    lib['install'](layers,'まゆの試作_87')
    lib['use_clean_face']()
    print([(name,len(ob.data.vertices)) for name,ob in layers])


build_brows87()

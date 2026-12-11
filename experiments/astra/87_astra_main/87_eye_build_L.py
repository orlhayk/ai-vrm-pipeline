"""kouho6_86.blend を開いた司令役が exec(open(path).read()) で実行する。"""
def build_left_eye87():
    from bisect import bisect_right
    from pathlib import Path
    import runpy

    root = Path('./work/mcp_workspace/87_astra_main')
    lib = runpy.run_path(str(root/'87_face_common.py'))
    work = root/'87_eyeL'
    curve = lib['data'](work/'curves.json')
    box = curve['box']
    top, bottom = [[(float(x), y) for x,y in sorted(curve[k].items(), key=lambda item: float(item[0]))]
                   for k in ('top','bot')]
    closed = [tuple(p) for p in lib['data'](work/'closed.json')['line']]

    def at(table, x):
        i = bisect_right(table, (x, float('inf')))
        if i == 0 or i == len(table):
            return table[0 if i == 0 else -1][1]
        (a,ya),(b,yb) = table[i-1:i+1]
        return ya+(yb-ya)*(x-a)/(b-a)

    def series(a,b,step):
        return [a+i*step for i in range(int((b-a)/step)+1)]

    def rect(a,b,t,d,step,dx=0,dy=0):
        # Input coordinates run from nose to temple in the right-eye frame.
        return [[(1024-x+dx,y+dy) for x in series(a,b,step)] for y in series(t,d,step)]

    yt,yb = box[1]+1,box[3]-1
    def lid_rows(x, blink):
        t = at(top,x)
        b = max(t,at(bottom,x))
        c = min(b,max(t,at(closed,x)))
        rows = []
        for j in range(19):
            y = yt+(t-yt)*j/18
            d = t-y
            w = max(0,min(1,1-(d-22)/max(1,t-yt-22)))
            w *= w*(3-2*w)
            shift = c-t+d*0.6 if d <= 22 else (c-t+22*0.6)*w
            rows.append((x,y+shift*blink))
        for j in range(1,9):
            y = t+(b-t)*j/8
            rows.append((x,y+(c-y)*blink))
        for j in range(1,9):
            y = b+(yb-b)*j/8
            w = max(0,1-(y-b)/28)
            rows.append((x,y-(b-c)*w*w*(3-2*w)*blink))
        return rows

    def lid_grid(blink):
        return list(zip(*(lid_rows(1024-x,blink) for x in series(546,785,2))))

    face = lib['Face']()
    layers = []
    def layer(part, filename, reference, grid, offset, extend=False):
        name = '目87L_'+part
        ob,idx = lib['make_layer'](face,name,grid,box,offset,extend=extend)
        lib['material'](ob,work/('eye87L_'+filename+'.png'),reference,'色_'+name)
        layers.append((name,ob))
        return ob,idx

    opened, shut = lid_grid(0), lid_grid(1)
    lid, idx = layer('まぶた','lid','目84_まぶた',opened,0.00045,True)
    lib['key'](face,lid,idx,'まばたき',shut,0.00045,miss=(0.004,0.006,0))
    crease,idx = layer('二重','crease','目84_二重',opened[:19],0.00055)
    lib['key'](face,crease,idx,'まばたき',shut[:19],0.00042)

    layer('白目','sclera','目84_白目',rect(572,752,500,590,3),0.00015)
    gc = rect(546,785,yt,yb,3)
    closed_ob,idx = layer('閉じ目','closed','目85_閉じ目',gc,-0.008)
    lib['key'](face,closed_ob,idx,'まばたき',gc,0.0007)

    i0,j0,i1,j1 = curve['iris']
    ir = (1023-i1-6,1023-i0+6,j0-curve['iris_ext']-4,j1+6,2.5)
    iris,idx = layer('黒目','iris','目84_黒目',rect(*ir),0.0003)
    for suffix,dx,dy in [('内',0.00192,0),('外',-0.0032,0),('上',0,-0.0015),('下',0,0.0015)]:
        grid = rect(*ir,dx=dx/lib['PXM'],dy=dy/lib['PZM'])
        lib['key'](face,iris,idx,'視線_'+suffix,grid,0.0003)

    lib['install'](layers,'目の試作_87L')
    lib['use_clean_face']()
    print([(name,len(ob.data.vertices)) for name,ob in layers])


build_left_eye87()

# 依頼75: パーカーに、三面図(out/31_…/候補1_三面図.png)の前と後ろの絵を貼る。先に scripts/74_paste_lib.py を exec。
# 絵の切り出し: 前は x 150〜810・y 240〜525、後ろは x 1386〜2046・y 240〜525 (元の絵のpx)。4倍に拡大。パーカーの色でない所は透明。
# 位置合わせ(測った値): 横 628px/m(そで口からそで口 635px = 1.008m、すその帯の幅 199px = 0.32m)。
#                      縦 562px/m(すその下 y518 = 高さ0.862m、肩の上 y255 = 1.33m)。前の中心 x479・後ろの中心 x1715。
import bpy, os
W = os.path.expanduser('./work/mcp_workspace/')
for n in ('front', 'back'):
    nm = 'parka_paste_%s.png' % n; im = bpy.data.images.get(nm) or bpy.data.images.load(W + nm); im.pack()
U = (0.9515, 0.4985); V = (1.9719, -1.6751)
m = build_paste_material('色_パーカー_貼り', '色_パーカー',
    [dict(image='parka_paste_front.png', view='front', u=U, v=V, min_dot=0.05),
     dict(image='parka_paste_back.png', view='back', u=U, v=V, min_dot=0.05)], power=1.5, shade=False)
bpy.data.objects['パーカー候補3'].data.materials[0] = m     # 0=本体。1=ひも・2=ファスナー はそのまま

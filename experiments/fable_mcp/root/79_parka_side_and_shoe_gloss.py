# 依頼79: (1) パーカーの胴の横へ、三面図の「真横の人」の絵を貼る (2) 靴へ、三面図の靴の明るい所(つや)を重ねる。0円。
# 先に paste_lib.py (= scripts/74_paste_lib.py) を exec。依頼78の .blend(A案)の上で、MCPのBlenderで流す。
# 絵は settei_3men.png (= out/31_…/候補1_三面図.png、2200x1081)。
#
# (1) 横の絵 parka_paste_side.png の作り方(PIL):
#   元の絵の x 985〜1175・y 325〜525 を切り出し、4倍。パーカーの色(R-B>22, R-G>12, 白でない)だけ残す。
#   y 325 より上は、手前へのびた うで が重なっているので使わない。上のはしは ぼかして消す。
#   フードのたれ(x>1130 かつ y<356)は消す。
#   ポケットの所(x<1076、すその帯より上)は消す ← 正面の絵のポケットと、斜めから見て二重になったため。
# 位置合わせ(測った値): 横 628px/m(すその帯の前後 150px = 0.237m)。中心は x1078 = y -0.0115m。
#                      縦 562px/m(すその下 y518 = 0.862m)。正面の絵と同じ倍率。
# 正面・後ろの絵は、面の向きが 0.25 より正面寄りの所だけに効かせる(前は 0.05。そでの上下・わきへの引きのばしを減らす)。
#
# (2) 靴のつや shoe_gloss_side.png / shoe_gloss_front.png の作り方(PIL):
#   横の靴 x 995〜1140・y 975〜1042、正面の靴 x 400〜560・y 975〜1042 を切り出し、6倍。
#   茶色の所で、明るさ(0.3R+0.59G+0.11B)が 118 より上の分だけを 濃さ(アルファ)にする。色は付けない(重ねる色は材質で決める)。
# 位置合わせ: 横 541px/m(つま先 x1003 = y -0.165m、かかと x1134 = 0.077m)・縦 540px/m(底 y1039 = 0m)。
#            正面 455px/m(2足の中心 x479.5)・縦 560px/m。
import bpy, os
W = os.path.expanduser('./work/mcp_workspace/')
for nm in ('parka_paste_side.png', 'shoe_gloss_side.png', 'shoe_gloss_front.png'):
    im = bpy.data.images.get(nm)
    if im: bpy.data.images.remove(im)
    im = bpy.data.images.load(W + nm); im.pack()

U = (0.9515, 0.4985); V = (1.9719, -1.6751)          # 依頼75と同じ
SU = 3.305; SB = 0.5274; SV = (2.810, -2.387)
m = build_paste_material('色_パーカー_貼り_79', '色_パーカー',
    [dict(image='parka_paste_front.png', view='front', u=U, v=V, min_dot=0.25),
     dict(image='parka_paste_back.png', view='back', u=U, v=V, min_dot=0.25),
     dict(image='parka_paste_side.png', view='left', u=(SU, SB), v=SV, min_dot=0.15),
     dict(image='parka_paste_side.png', view='right', u=(-SU, SB), v=SV, min_dot=0.15)],   # 右は同じ絵を鏡うつしに
    power=1.5, shade=False)
bpy.data.materials['色_パーカー_貼り'].use_fake_user = True       # 依頼75の材質は残す(戻す時はスロット0へ)
bpy.data.objects['パーカー候補3'].data.materials[0] = m

old = bpy.data.materials.get('色_靴_つや')
if old: bpy.data.materials.remove(old)
m = bpy.data.materials['色_靴'].copy(); m.name = '色_靴_つや'
GU = 3.731; GB = 0.6709; GV = (8.058, 0.045)
add_overlay('色_靴_つや',
    [dict(image='shoe_gloss_side.png', view='left', u=(GU, GB), v=GV),
     dict(image='shoe_gloss_side.png', view='right', u=(-GU, GB), v=GV),
     dict(image='shoe_gloss_front.png', view='front', u=(2.844, 0.4969), v=(8.358, 0.0448))],
    color=(196, 158, 144), strength=0.9, power=2.0)
for on in ('靴 1 右', '靴 1 左'): bpy.data.objects[on].data.materials[0] = m
bpy.data.materials['色_靴'].use_fake_user = True

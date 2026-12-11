"""依頼86の右目を再生成し、連続座標 x=512 で左へ映す。実行は python3 87_eye_layers_L.py。"""
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path('./work/mcp_workspace/87_astra_main')
INPUT = ROOT / '入力'
OLD = INPUT / '85_brow_mouth'
OUT = ROOT / '87_eyeL'
SKIN = (254, 232, 226)
PARTS = {'sclera': 'eye84_sclera', 'iris': 'eye84_iris', 'lid': 'eye84_lid',
         'crease': 'eye84_crease', 'closed': 'eye85_closed'}
LANCZOS = Image.Resampling.LANCZOS


def read_json(path):
    return json.loads(path.read_text())


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n')


def image(path):
    with Image.open(path) as im:
        return im.copy()


def extract_right(cwd, destination):
    for script, args in [('84_eye_layers.py', [destination]),
                         ('85_closed_layer.py', [INPUT / 'closed_1_fit.png', destination])]:
        subprocess.run([sys.executable, '-B', INPUT / script, *args], cwd=cwd, check=True)


def mirror_curves(c):
    # Box and curve coordinates are continuous. Iris bounds are inclusive pixel indices.
    x0, y0, x1, y1 = c['box']
    i0, j0, i1, j1 = c['iris']
    left = dict(c, box=[1024-x1, y0, 1024-x0, y1], xa=1024-c['xb'], xb=1024-c['xa'],
                iris=[1023-i1, j0, 1023-i0, j1])
    for key in ('top', 'bot'):
        left[key] = {f'{1024-float(x):.2f}': y for x, y in reversed(list(c[key].items()))}
    return left


def closed_lash(art, reference):
    # 右の旧測定は末端で下方の頬輪郭まで拾う。連続しているまつ毛だけを追う。
    px = art.load()
    previous = reference[0][1]
    trace = {}
    for x,_ in reference:
        ys = []
        for y in range(round(previous)-13,round(previous)+14):
            r,g,b = px[x,y]
            if 0.3*r + 0.59*g + 0.11*b < 120:
                ys.append(y)
        if not ys:
            break
        bottom = ys[-1]
        top = bottom
        while top-1 in ys:
            top -= 1
        previous = (top+bottom)/2+0.5
        trace[x] = previous
    smooth = {x:sum(trace.get(k,y) for k in range(x-4,x+5))/9 for x,y in trace.items()}
    return [[1024-x,y] for x,y in reversed(list(smooth.items()))]


def remove_lash_remnants(body, face, source):
    # 86の長方形の外にも元まつ毛の小さな先がある。消去箱を拡張せず、
    # 面の内側かつ顔テクスチャに実際に残ったインクの周囲だけを補う。
    for box in [(254,476,473,590),(551,476,767,590)]:
        region = body.crop(box)
        cutout = face.getchannel('A').crop(box)
        hole = Image.new('L', region.size)
        for y in range(region.height):
            for x in range(region.width):
                r,g,b = region.getpixel((x,y))
                if cutout.getpixel((x,y)) and (g < 211 or r < 243):
                    hole.putpixel((x,y),255)
        hole = hole.filter(ImageFilter.MaxFilter(7))
        mix = hole.filter(ImageFilter.GaussianBlur(0.8))
        pixels = source.load()
        for y in range(region.height):
            for x in range(region.width):
                a = mix.getpixel((x,y))/255
                if not (a and cutout.getpixel((x,y))):
                    continue
                gx,gy = box[0]+x,box[1]+y
                for radius in (8,16,32,48):
                    donors = []
                    for sy in range(gy-radius,gy+radius+1,2):
                        for sx in range(gx-radius,gx+radius+1,2):
                            r,g,b = pixels[sx,sy]
                            if r >= 245 and 213 <= g <= 241 and r-b >= 14 and r-g >= 8:
                                donors.append((r,g,b))
                    if len(donors) >= 10:
                        break
                if not donors:
                    raise ValueError(f'肌の参照画素が足りません: {gx}, {gy}')
                donor = [sum(ch)/len(ch) for ch in zip(*donors)]
                old = region.getpixel((x,y))
                region.putpixel((x,y),tuple(round(c*(1-a)+d*a) for c,d in zip(old,donor)))
        body.paste(region,box)


def trim_outline(layer, face, box, scale):
    # 目尻の下、顔の切り抜きの外にある頬輪郭・耳の線は、閉じ目にもまぶたにも移さない。
    bounds = (box[0],551,284,box[3])
    alpha = face.getchannel('A').crop(bounds)
    zone = tuple((v-box[i%2])*scale for i,v in enumerate(bounds))
    patch = layer.crop(zone)
    painted = Image.composite(patch.convert('RGB'), Image.new('RGB',patch.size,SKIN),
                              alpha.resize(patch.size,LANCZOS))
    # 外側でインクだけを残す例外を外す。肌の通常のフェードは86と同じ形で保つ。
    skin_edge = Image.new('L',alpha.size)
    fade = Image.new('L',alpha.size)
    for y in range(fade.height):
        for x in range(fade.width):
            rx = 1023-(bounds[0]+x)
            rim = 810-0.204*(bounds[1]+y-420)-8
            taper = min(1,max(0,(772-rx)/14)) if rx < rim else 0
            skin_edge.putpixel((x,y),round(255*taper))
            fade.putpixel((x,y),round(255*min(1,y/4,(fade.width-1-x)/4)))
    limit = skin_edge.filter(ImageFilter.GaussianBlur(0.8)).resize(patch.size,LANCZOS)
    painted.putalpha(ImageChops.darker(patch.getchannel('A'),limit))
    layer.paste(painted,zone,fade.resize(patch.size,LANCZOS))


def body_texture(right, source, face, brows):
    body = image(right / 'face_paste_front_noeyeR.png').convert('RGB')
    # 左の肌は左目の実画素を埋めた85素材。86の消去域を折り返し、外側4 pxでなじませる。
    # 右と同じく肌の面が薄くなる列（左 x=252..266）まで消去域を広げない。
    left_skin = image(OLD / 'head_front_noeyeL.png').convert('RGB')
    region = (268, 476, 472, 590)
    mask = Image.new('L', (1024, 1024))
    ImageDraw.Draw(mask).rectangle((272, 480, 467, 585), fill=255)
    soft = mask.filter(ImageFilter.GaussianBlur(1.5)).crop(region)
    body.paste(left_skin.crop(region), region, soft)
    remove_lash_remnants(body, face, source)
    for side in ('R', 'L'):
        name = 'brow85_' + side
        box = brows[name]['skin_box']
        patch = image(OLD / (name + '_skin.png'))
        assert patch.size == source.crop(box).size
        body.paste(patch, box)
    body.putalpha(face.getchannel('A'))
    return body


def over(back, layer, box):
    layer = layer.resize((box[2]-box[0], box[3]-box[1]), LANCZOS)
    back.paste(layer.convert('RGB'), box[:2], layer.getchannel('A'))


def proof(right, source, body, brows, curves, left):
    def on_skin(im):
        base = Image.new('RGB', im.size, SKIN)
        base.paste(im, mask=im.getchannel('A'))
        return base

    open_face = on_skin(body)
    for side in ('R', 'L'):
        name = 'brow85_' + side
        over(open_face, image(OLD / (name + '.png')), brows[name]['box'])
    closed_face = open_face.copy()
    for side, box in [('R', curves['box']), ('L', left['box'])]:
        def layer(part):
            path = right / (PARTS[part] + '.png') if side == 'R' else OUT / ('eye87L_'+part+'.png')
            return image(path)
        for part in ('sclera', 'iris', 'lid', 'crease'):
            over(open_face, layer(part), box)
        over(closed_face, layer('closed'), box)

    sheet = Image.new('RGB', (1080, 824), '#24282e')
    pen = ImageDraw.Draw(sheet)
    font = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc',16)
    frame = (218, 380, 806, 602)
    panels = [('元の絵', source), ('両目・両まゆを消した顔（元の透明度）', on_skin(body)),
              ('開いた目とまゆ　｜　素材を正面で重ねた絵', open_face),
              ('閉じた目とまゆ　｜　素材を正面で重ねた絵', closed_face)]
    for i, (title, im) in enumerate(panels):
        x, y = 12 + (i % 2)*538, 9 + (i//2)*230
        pen.text((x, y), title, fill='white',font=font)
        sheet.paste(im.crop(frame).resize((518, 196), LANCZOS), (x, y+21))
    for i, (key, label) in enumerate([('lid','左のまぶた'), ('crease','二重'), ('sclera','白目'),
                                      ('iris','黒目'), ('closed','閉じ目')]):
        x, y = 12+(i%3)*356, 467+(i//3)*176
        pen.text((x,y), label, fill='white',font=font)
        layer = image(OUT / ('eye87L_'+key+'.png'))
        tile = Image.new('RGB', layer.size, '#798696')
        tile.paste(layer, mask=layer.getchannel('A'))
        sheet.paste(tile.resize((273,151), LANCZOS), (x,y+18))
    pen.text((724,643),'元絵から切り出した両まゆ',fill='white',font=font)
    for i,side in enumerate(('L','R')):
        brow = image(OLD / ('brow85_'+side+'.png'))
        brow.thumbnail((152,65),LANCZOS)
        tile = Image.new('RGB',(160,100),'#798696')
        tile.paste(brow,((160-brow.width)//2,(100-brow.height)//2),brow.getchannel('A'))
        sheet.paste(tile,(724+160*i,674))
    sheet.save(ROOT / '_viz87.png')


def main():
    OUT.mkdir(exist_ok=True)
    source = image(INPUT / 'head_front.png').convert('RGB')
    face = image(INPUT / 'face_paste_front.png').convert('RGBA')
    assert source.size == face.size == (1024, 1024)
    brows = read_json(OLD / 'geometry85.json')
    with TemporaryDirectory(dir=ROOT) as scratch:
        work = Path(scratch)
        right = work / 'right'
        extract_right(INPUT, right)
        curves = read_json(right / 'eye84_curves.json')
        assert curves == read_json(INPUT / 'eye84_curves.json')
        closed = read_json(right / 'eye85_closed.json')['line']
        assert closed == read_json(INPUT / 'eye85_closed.json')['line']
        left = mirror_curves(curves)
        write_json(OUT / 'curves.json', left)
        saved = read_json(OUT / 'curves.json')
        for key in ('top','bot'):
            assert all(saved[key][f'{1024-float(x):.2f}'] == y for x,y in curves[key].items())
        assert curves['xb']-curves['xa'] == saved['xb']-saved['xa']
        line = closed_lash(image(INPUT/'closed_1_fit.png'), closed)
        write_json(OUT / 'closed.json', {'line': line})
        left_line = dict(line)
        assert all(left_line[1024-x] == y for x,y in closed if curves['xa'] <= x <= curves['xb'])

        # 再計算する肌の寄与だけは配置先 (左側) の切り抜き率を使う。
        # 元のRGB、閉じ目の線、目の開きは同じ右側から取り、最後に全層を折り返す。
        masked_face = source.copy()
        masked_face.putalpha(ImageOps.mirror(face.getchannel('A')))
        masked_face.save(work / 'face_paste_front.png')
        (work / 'head_front.png').symlink_to(INPUT / 'head_front.png')
        target = work / 'left'
        extract_right(work, target)
        for key, name in PARTS.items():
            layer = ImageOps.mirror(image(target / (name+'.png')))
            if key in ('lid','closed'):
                trim_outline(layer, face, left['box'], left['scale'])
            assert layer.size == (1040,576) and layer.getchannel('A').getbbox()
            layer.save(OUT / ('eye87L_'+key+'.png'))

        body = body_texture(right, source, face, brows)
        body.save(ROOT / 'face_paste_front_noeyeRL.png')
        assert ImageChops.difference(body.getchannel('A'), face.getchannel('A')).getbbox() is None
        proof(right, source, body, brows, curves, left)
        h = max(curves['bot'][x]-v for x,v in curves['top'].items())
        print(f"R/L opening {curves['xb']-curves['xa']:.2f} x {h:.3f} px; "
              f"R {curves['iris']}, L {left['iris']}; {len(line)} closed lash samples")


if __name__ == '__main__':
    main()

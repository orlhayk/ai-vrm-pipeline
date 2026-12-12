#!/usr/bin/env python3
# VRM の機械検品（Blender なし・追加の道具なし）。書き出した .vrm を読んで、足りない物を赤で出す。
# 使い方: python3 vrm_kenpin.py <ファイル.vrm> [--json]
# 見る所: 形式(VRM1.0) / 人型の骨(必須15) / 表情(基本の感情5・母音5・まばたき3・視線4) / ゆれ物 / 絵の大きさ / 利用条件 / ファイルの大きさ
# 出口: 赤が0なら 0、赤が1つでもあれば 1。見た目の良し悪しは見ない（それは 09_check.py の読みもどしの絵と、再生ページで人が見る）。
import json, struct, sys, os

REQ_BONES = ['hips', 'spine', 'head', 'leftUpperArm', 'leftLowerArm', 'leftHand', 'rightUpperArm', 'rightLowerArm',
             'rightHand', 'leftUpperLeg', 'leftLowerLeg', 'leftFoot', 'rightUpperLeg', 'rightLowerLeg', 'rightFoot']
EXPR = {'感情': ['happy', 'angry', 'sad', 'relaxed', 'surprised'], '母音': ['aa', 'ih', 'ou', 'ee', 'oh'],
        'まばたき': ['blink', 'blinkLeft', 'blinkRight'], '視線': ['lookUp', 'lookDown', 'lookLeft', 'lookRight']}


def read_glb(path):
    with open(path, 'rb') as f:
        magic, ver, total = struct.unpack('<4sII', f.read(12))
        if magic != b'glTF':
            raise SystemExit('赤: glb ではありません')
        n, kind = struct.unpack('<II', f.read(8))
        js = json.loads(f.read(n))
        bin_bytes = b''
        head = f.read(8)
        if len(head) == 8:
            binlen = struct.unpack('<II', head)[0]
            bin_bytes = f.read(binlen)
    return js, bin_bytes


def check_mouth_plate_alignment(js, bin_bytes):
    """5帯口プレート(V_口_ふつう vs V_口_あ〜お)の描画中心Yズレを検査する（PILがある場合のみ）。"""
    try:
        import io
        from PIL import Image
    except Exception:
        return None, []
    mats = js.get('materials', [])
    texs = js.get('textures', [])
    imgs = js.get('images', [])
    bvs = js.get('bufferViews', [])
    centers = {}
    for mat in mats:
        nm = mat.get('name', '')
        if not nm.startswith('V_口_'):
            continue
        ti = ((mat.get('pbrMetallicRoughness') or {}).get('baseColorTexture') or {}).get('index')
        if ti is None or ti >= len(texs):
            continue
        si = texs[ti].get('source')
        if si is None or si >= len(imgs):
            continue
        bvi = imgs[si].get('bufferView')
        if bvi is None or bvi >= len(bvs):
            continue
        bv = bvs[bvi]
        off = bv.get('byteOffset', 0)
        raw = bin_bytes[off: off + bv.get('byteLength', 0)]
        im = Image.open(io.BytesIO(raw)).convert('RGBA')
        w, h = im.size
        px = im.load()
        ys = [y for y in range(h) for x in range(w)
              if px[x, y][3] > 120 and (px[x, y][1] < 185 or (px[x, y][0] - px[x, y][2]) > 55)
              and not (px[x, y][0] > 235 and px[x, y][1] > 205 and px[x, y][2] > 195)]
        if ys:
            centers[nm] = (sum(ys) / len(ys)) / float(h)
    if 'V_口_ふつう' not in centers:
        return None, []
    base_y = centers['V_口_ふつう']
    drifts = {k: round((v - base_y) * 100.0, 1) for k, v in centers.items() if k != 'V_口_ふつう'}
    bad = [f'{k}({d:+.1f}%)' for k, d in drifts.items() if abs(d) > 10.0]
    return drifts, bad


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        raise SystemExit(__doc__ or 'usage: vrm_kenpin.py file.vrm')
    path = args[0]
    js, bin_bytes = read_glb(path)
    red, yellow, info = [], [], {}
    ext = js.get('extensions', {})
    vrm = ext.get('VRMC_vrm')
    info['大きさMB'] = round(os.path.getsize(path) / 1e6, 1)
    if not vrm:
        red.append('VRM 1.0 の情報(VRMC_vrm)が無い' + ('（VRM 0.x です）' if 'VRM' in ext else ''))
        vrm = {}
    info['形式'] = vrm.get('specVersion', '不明')
    hb = (vrm.get('humanoid') or {}).get('humanBones', {})
    info['人型の骨'] = len(hb)
    miss = [b for b in REQ_BONES if b not in hb]
    if miss:
        red.append('必須の骨が無い: ' + ', '.join(miss))
    ex = vrm.get('expressions') or {}
    have = set((ex.get('preset') or {}).keys())
    custom = sorted((ex.get('custom') or {}).keys())
    info['表情(標準)'] = len(have)
    info['表情(自作)'] = custom
    for group, names in EXPR.items():
        m = [n for n in names if n not in have]
        if m:
            (red if group in ('母音', 'まばたき') else yellow).append(f'{group}が足りない: ' + ', '.join(m))
    empty = [k for k, v in (ex.get('preset') or {}).items()
             if not (v.get('morphTargetBinds') or v.get('materialColorBinds') or v.get('textureTransformBinds'))]
    if empty:
        yellow.append('中身が空の表情（動かしても何も変わらない）: ' + ', '.join(sorted(empty)))
    sp = ext.get('VRMC_springBone') or {}
    info['ゆれの列'] = len(sp.get('springs', []))
    info['ゆれの節'] = sum(len(s.get('joints', [])) for s in sp.get('springs', []))
    info['当たり判定'] = len(sp.get('colliders', []))
    if not sp.get('springs'):
        yellow.append('ゆれ物(スプリングボーン)が1つも無い')
    meta = vrm.get('meta') or {}
    info['名前'] = meta.get('name')
    info['作者'] = meta.get('authors')
    info['利用条件'] = {k: meta.get(k) for k in ('avatarPermission', 'commercialUsage', 'allowRedistribution', 'modification',
                                                'allowExcessivelyViolentUsage', 'allowExcessivelySexualUsage', 'creditNotation') if k in meta}
    if not meta.get('name') or not meta.get('authors'):
        red.append('名前か作者が空')
    if not meta.get('licenseUrl'):
        red.append('利用条件のURL(licenseUrl)が空')
    info['網(メッシュ)'] = len(js.get('meshes', []))
    info['材質'] = len(js.get('materials', []))
    info['絵'] = len(js.get('images', []))
    info['骨と節の数'] = len(js.get('nodes', []))
    mt = sum(1 for m in js.get('materials', []) if 'VRMC_materials_mtoon' in (m.get('extensions') or {}))
    info['MToonの材質'] = mt
    tris = 0
    acc = js.get('accessors', [])
    for m in js.get('meshes', []):
        for p in m.get('primitives', []):
            if 'indices' in p:
                tris += acc[p['indices']]['count'] // 3
    info['三角の面'] = tris
    if info['大きさMB'] > 50:
        yellow.append(f"ファイルが大きい({info['大きさMB']}MB)。配信ソフトや配布先の上限を確かめる")
    if tris > 200000:
        yellow.append(f'面が多い({tris})。重い時は減らす')
    drifts, bad_mouths = check_mouth_plate_alignment(js, bin_bytes)
    if drifts is not None:
        info['口の縦ズレ(%)'] = drifts
        if bad_mouths:
            red.append('喋った時に口の位置がズレる口プレートがある(±10%超): ' + ', '.join(bad_mouths))
    if '--json' in sys.argv:
        print(json.dumps({'file': path, 'info': info, 'red': red, 'yellow': yellow}, ensure_ascii=False, indent=1))
    else:
        print('ファイル:', path)
        for k, v in info.items():
            print(f'  {k}: {v}')
        print('赤（直すまで次へ進まない）:', len(red))
        for r in red:
            print('  ✗', r)
        print('黄（人が見て決める）:', len(yellow))
        for y in yellow:
            print('  △', y)
    sys.exit(1 if red else 0)


if __name__ == '__main__':
    main()

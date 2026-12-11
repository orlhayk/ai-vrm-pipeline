#!/usr/bin/env python3
# 表情の絵（髪なしの頭を真正面から。位置をそろえた物）から、顔の部品の「絵の帯」を作る。Blender の外で動かす（PIL と numpy）。
# 使い方: uv run --with numpy --with pillow python face_atlas.py <表情の絵のフォルダ> <出すフォルダ>   （このMacの python3 には numpy が無い）
# 入力の決まり（ファイル名の先頭の番号で読む）:
#   01 ふつう / 02 目とじ / 03 笑い目(口はにっこり) / 04 おどろき / 05 じと目 / 06 怒り / 07 困り
#   08 口あ / 09 口い / 10 口う / 11 口え / 12 口お / 13 白目だけ(黒目なし) / 14 のっぺらぼう(目・まゆ・口なし)
# 出す物:
#   目_地.png   … 目の絵（左右2段 × 7コマ）。コマ0=ふつう(黒目なし) 1=とじ 2=笑い 3=おどろき 4=じと 5=怒り 6=困り
#   目_黒目.png … 黒目だけ（コマ0だけ絵が在る。視線で少しずらす）
#   目_まつ毛.png … 黒目の上にかぶせる線（コマ0だけ）
#   まゆ.png    … 5コマ。0=ふつう 1=上げ 2=怒り 3=困り 4=笑い
#   口.png      … 10コマ。0=ふつう 1=にっこり 2=おどろき 3=怒り 4=困り 5=あ 6=い 7=う 8=え 9=お
#   顔の配置.json … 各部品の、元の絵の中での四角（頭の幅・高さに対する比）と、コマの数。Blender 側が板の位置と大きさに使う
#   確かめ.jpg  … 全部の帯を肌色の上に並べた絵
# 考え方: のっぺらぼう(14)との差を「部品の絵」として切り出す。肌と輪郭は消えて、目・まゆ・口だけが残る。
import sys, os, json, glob
import numpy as np
from PIL import Image

SCALE = 3          # コマは元の絵の3倍に拡大して保存（切りぬきのふちをなめらかにする）
EYE = ['01', '02', '03', '04', '05', '06', '07']      # 目のコマの順（0 は 13 の黒目なしで置きかえる）
BROW = ['01', '04', '06', '07', '03']
MOUTH = ['01', '03', '04', '06', '07', '08', '09', '10', '11', '12']


def load(folder):
    out = {}
    for f in sorted(glob.glob(os.path.join(folder, '*.png'))):
        out[os.path.basename(f)[:2]] = np.asarray(Image.open(f).convert('RGB')).astype(np.int16)
    return out


def head_box(a):
    """頭の外形: 白でない所の、上のはしと、上から35%の高さでの左右のはし"""
    m = (a < 245).any(2); ys = np.where(m.any(1))[0]; top = ys[0]
    xs_all = np.where(m.any(0))[0]
    return top, xs_all[0], xs_all[-1], ys[-1]


def register(imgs):
    """01 に位置を合わせる（上のはしと、左右のまん中でずらすだけ）。ずれ(px)を返す"""
    t0, l0, r0, _ = head_box(imgs['01']); shifts = {}
    for k, a in imgs.items():
        t, l, r, _ = head_box(a); dy = t0 - t; dx = round((l0 + r0) / 2 - (l + r) / 2)
        shifts[k] = (int(dx), int(dy))
        if dx or dy:
            b = np.full_like(a, 255); H, W = a.shape[:2]
            ys = slice(max(dy, 0), H + min(dy, 0)); yd = slice(max(-dy, 0), H + min(-dy, 0))
            xs = slice(max(dx, 0), W + min(dx, 0)); xd = slice(max(-dx, 0), W + min(-dx, 0))
            b[ys, xs] = a[yd, xd]; imgs[k] = b
    return shifts


def alpha_from(a, base, lo=8, hi=22):     # 白目(255,255,255)と肌(255,241,228)の差は 27。これが不透明になる所まで下げる（14〜60 だと白目が透けて肌色になる）
    d = np.abs(a - base).max(2).astype(float)
    return np.clip((d - lo) / (hi - lo), 0, 1)


def runs(v, gap=6):
    """True の続き（すき間 gap 以下はつなぐ）を (始まり, 終わり) の一覧で"""
    idx = np.where(v)[0]; out = []
    if not len(idx): return out
    s = p = idx[0]
    for i in idx[1:]:
        if i - p > gap: out.append((s, p)); s = i
        p = i
    out.append((s, p)); return out


def strip(cells, w, h):
    S = Image.new('RGBA', (w * len(cells) * SCALE, h * SCALE), (0, 0, 0, 0))
    for i, c in enumerate(cells):
        if c is None: continue
        S.paste(Image.fromarray(c, 'RGBA').resize((w * SCALE, h * SCALE), Image.LANCZOS), (i * w * SCALE, 0))
    return S


def cut(a, al, box):
    x0, y0, x1, y1 = box
    rgba = np.dstack([a[y0:y1, x0:x1].astype(np.uint8), (al[y0:y1, x0:x1] * 255).astype(np.uint8)])
    return rgba


def main():
    src, dst = sys.argv[1], sys.argv[2]; os.makedirs(dst, exist_ok=True)
    imgs = load(src); shifts = register(imgs); base = imgs['14']; H, W = base.shape[:2]
    al = {k: alpha_from(a, base) for k, a in imgs.items() if k != '14'}
    # 輪郭の線（あご・耳・首）の近くは部品にしない。位置が1pxずれた絵で、あごの線が口のコマに写った（直し14）
    edge = base.mean(2) < 170; fat = edge.copy()
    for dy in range(-4, 5):
        for dx in range(-4, 5): fat |= np.roll(np.roll(edge, dy, 0), dx, 1)
    for k in al: al[k][fat] = 0
    # 01 の絵から、まゆ・目・口の帯（行のかたまり）を読む
    a01 = al['01'] > 0.4; rr = runs(a01.any(1), gap=5)
    rr = [r for r in rr if r[1] - r[0] >= 2]
    if len(rr) < 3: raise SystemExit(f'まゆ・目・口の3つの帯が読めない: {rr}')
    rr = sorted(rr, key=lambda r: -(r[1] - r[0]))  # いちばん高い帯が目
    eye_r = rr[0]; brow_r = max([r for r in rr if r[1] < eye_r[0]], key=lambda r: r[1] - r[0])
    top, hl, hr, _ = head_box(imgs['01']); cx = (hl + hr) // 2
    # あご先: のっぺらぼうの絵のまん中の列で、目より下にある濃い線のうち、いちばん下の物（あごの輪郭線）。
    # 「肌が終わる所」で読むと、ふつうの顔では口の線で止まって、口の帯が1つも見つからなかった（直し13）
    dark = base[:, cx - 2:cx + 3].mean((1, 2)) < 140; dark[:eye_r[1] + 10] = False
    chin_y = runs(dark, gap=2)[-1][0]
    # 口: 目より下・あご先より上の帯のうち、いちばん下の物（鼻の点より下。首や肩の線の差は、あごより下なので外れる）
    mouth_r = max([r for r in rr if r[0] > eye_r[1] and r[1] < chin_y - 4], key=lambda r: r[1])
    y_be = (brow_r[1] + eye_r[0]) // 2                      # まゆと目の境
    gap_em = mouth_r[0] - eye_r[1]
    y_em = eye_r[1] + gap_em * 35 // 100                    # 目の帯の下のはし（鼻の点を入れない）
    y_m0 = mouth_r[0] - gap_em * 45 // 100                  # 口の帯: 鼻の点より下〜あご先の少し上。左右は顔のまん中の近くだけ
    y_m1 = min(chin_y - 6, mouth_r[1] + gap_em)             # （位置あわせで1pxずれた絵は、あごや首の線まで差として出る。帯を口のまわりにしぼる）
    # 全部の表情で、部品が出る範囲（四角）を決める
    def span(keys, y0, y1, x0, x1, pad):
        m = np.zeros((H, W), bool)
        for k in keys: m |= al[k] > 0.3
        m[:y0] = False; m[y1:] = False; m[:, :x0] = False; m[:, x1:] = False
        ys = np.where(m.any(1))[0]; xs = np.where(m.any(0))[0]
        return [max(xs[0] - pad, x0), max(ys[0] - pad, 0), min(xs[-1] + pad + 1, x1), min(ys[-1] + pad + 1, H)]
    eye_keys = EYE + ['13']; pad = 10
    y_top_brow = max(top + 5, brow_r[0] - 60)
    boxR = span(eye_keys, y_be, y_em, hl, cx, pad)            # 絵の左がわ＝キャラの右目
    boxL = span(eye_keys, y_be, y_em, cx, hr, pad)
    # 左右の目のコマは同じ大きさに（まん中の線で鏡に）
    hw = max(cx - boxR[0], boxL[2] - cx); gapx = min(boxR[2], 2 * cx - boxL[0])
    y0 = min(boxR[1], boxL[1]); y1 = max(boxR[3], boxL[3])
    boxR = [cx - hw, y0, min(cx - (cx - gapx) + 0, cx - 1), y1]; boxR[2] = max(boxR[2], gapx)
    boxL = [2 * cx - boxR[2], y0, cx + hw, y1]
    ew = boxR[2] - boxR[0]; eh = y1 - y0
    boxB = span(BROW, y_top_brow, y_be, hl, hr, 6); mx = (hr - hl) * 22 // 100; boxM = span(MOUTH, y_m0, y_m1, cx - mx, cx + mx, 6)
    # 帯を作る
    def band_alpha(k, y0, y1):
        a = al[k].copy(); a[:y0] = 0; a[y1:] = 0; return a
    eyeR, eyeL, irisR, irisL, lashR, lashL = [], [], [], [], [], []
    for i, k in enumerate(EYE):
        srck = '13' if i == 0 else k
        a = band_alpha(srck, y_be, y_em)
        eyeR.append(cut(imgs[srck], a, boxR)); eyeL.append(cut(imgs[srck], a, boxL))
    d = np.clip((np.abs(imgs['01'] - imgs['13']).max(2).astype(float) - 10) / 40, 0, 1); d[:y_be] = 0; d[y_em:] = 0
    lum = imgs['13'].mean(2); la = band_alpha('13', y_be, y_em) * np.clip((150 - lum) / 60, 0, 1)   # 黒目なしの絵の、濃い線だけ
    n = len(EYE)
    irisR = [cut(imgs['01'], d, boxR)] + [None] * (n - 1); irisL = [cut(imgs['01'], d, boxL)] + [None] * (n - 1)
    lashR = [cut(imgs['13'], la, boxR)] + [None] * (n - 1); lashL = [cut(imgs['13'], la, boxL)] + [None] * (n - 1)
    def two_rows(top_cells, bottom_cells):
        a = strip(top_cells, ew, eh); b = strip(bottom_cells, ew, eh)
        S = Image.new('RGBA', (a.width, a.height * 2), (0, 0, 0, 0)); S.paste(a, (0, 0)); S.paste(b, (0, a.height)); return S
    out = {'目_地.png': two_rows(eyeL, eyeR), '目_黒目.png': two_rows(irisL, irisR), '目_まつ毛.png': two_rows(lashL, lashR)}
    bw, bh = boxB[2] - boxB[0], boxB[3] - boxB[1]; mw, mh = boxM[2] - boxM[0], boxM[3] - boxM[1]
    out['まゆ.png'] = strip([cut(imgs[k], band_alpha(k, y_top_brow, y_be), boxB) for k in BROW], bw, bh)
    out['口.png'] = strip([cut(imgs[k], band_alpha(k, y_m0, y_m1), boxM) for k in MOUTH], mw, mh)
    for name, im in out.items(): im.save(os.path.join(dst, name))
    # 頭の寸法（絵の中）: 幅は耳をのぞいた顔の幅を、目の高さの行で読む
    skin = np.abs(base - base[(top + 40), cx]).max(2) < 25
    row = skin[(eye_r[0] + eye_r[1]) // 2]; xs = np.where(row)[0]
    seg = runs(row, gap=3); face = max(seg, key=lambda s: s[1] - s[0])
    chin_run = (top, chin_y)                               # 頭のてっぺんからあご先まで
    skin_rgb = [int(v) for v in np.median(base[top + 30:top + 80, cx - 40:cx + 40].reshape(-1, 3), axis=0)]
    def rel(b): return {'x0': (b[0] - cx) / (face[1] - face[0]), 'x1': (b[2] - cx) / (face[1] - face[0]),
                        'y0': (b[1] - top) / (chin_run[1] - top), 'y1': (b[3] - top) / (chin_run[1] - top)}
    lay = {'注': 'x は顔のまん中から右(絵の右＝キャラの左)が正。顔の幅(目の高さ・耳をのぞく)に対する比。y は頭のてっぺんから下向きで、てっぺん〜あご先に対する比',
           '肌の色': skin_rgb, '絵の大きさ': [W, H], '顔の幅px': int(face[1] - face[0]), '頭の高さpx': int(chin_run[1] - top),
           '位置あわせのずれpx': shifts,
           '部品': {'目_左': {**rel(boxL), 'コマ': n, '段': 0, '段の数': 2}, '目_右': {**rel(boxR), 'コマ': n, '段': 1, '段の数': 2},
                  'まゆ': {**rel(boxB), 'コマ': len(BROW), '段': 0, '段の数': 1}, '口': {**rel(boxM), 'コマ': len(MOUTH), '段': 0, '段の数': 1}},
           'コマの順': {'目': ['ふつう', 'とじ', '笑い', 'おどろき', 'じと', '怒り', '困り'], 'まゆ': ['ふつう', '上げ', '怒り', '困り', '笑い'],
                    '口': ['ふつう', 'にっこり', 'おどろき', '怒り', '困り', 'あ', 'い', 'う', 'え', 'お']}}
    # 3D の頭に合わせるための目印（絵の px）: 左右の目のまん中（黒目なしの絵の、目の絵の四角のまん中）と、ふつうの口のまん中
    def center(a, box):
        m = a[box[1]:box[3], box[0]:box[2]] > 0.4; ys = np.where(m.any(1))[0]; xs = np.where(m.any(0))[0]
        return [float(box[0] + (xs[0] + xs[-1]) / 2), float(box[1] + (ys[0] + ys[-1]) / 2), float(xs[-1] - xs[0] + 1), float(ys[-1] - ys[0] + 1)]
    a13 = band_alpha('13', y_be, y_em); a01m = band_alpha('01', y_m0, y_m1)
    lay['目印px'] = {'目_左': center(a13, boxL), '目_右': center(a13, boxR), '口': center(a01m, boxM), '注': '[まん中x, まん中y, 幅, 高さ]。y は上が0'}
    lay['四角px'] = {'目_左': [int(v) for v in boxL], '目_右': [int(v) for v in boxR], 'まゆ': [int(v) for v in boxB], '口': [int(v) for v in boxM]}
    json.dump(lay, open(os.path.join(dst, '顔の配置.json'), 'w'), ensure_ascii=False, indent=1)
    # 確かめの絵
    rowsz = [out[k] for k in ('目_地.png', '目_黒目.png', '目_まつ毛.png', 'まゆ.png', '口.png')]
    Wd = max(r.width for r in rowsz); Hd = sum(r.height for r in rowsz) + 10 * len(rowsz)
    C = Image.new('RGB', (Wd, Hd), tuple(skin_rgb)); y = 0
    for r in rowsz: C.paste(r, (0, y), r); y += r.height + 10
    C.thumbnail((2400, 2400)); C.save(os.path.join(dst, '確かめ.jpg'), quality=88)
    print(json.dumps({'ずれ': shifts, '目のコマ': [int(ew), int(eh)], 'まゆ': [int(bw), int(bh)], '口': [int(mw), int(mh)], '肌': skin_rgb}, ensure_ascii=False))


if __name__ == '__main__':
    main()

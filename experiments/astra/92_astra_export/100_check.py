"""同じ画素検査を再実行し、GPUが揃った段だけで比較表を更新する。既存版は読むだけ。"""
from importlib import import_module
from pathlib import Path
from html import escape
import hashlib,io,json
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from scipy.ndimage import binary_dilation
C=import_module('100_common');Q=import_module('99_check');root=C.ROOT;cpu=root/'100_shots'
names=dict(aa='あ',ih='い',ou='う',ee='え',oh='お',smile='にっこり',happy='喜',angry='怒',sad='哀',surprised='驚',blink='まばたき')
font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',15)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def base(v):
    d=root/f'{v}_shots_blender';index=d/f'{v}_版.txt'
    if not index.is_file():return None
    version=index.read_text().strip()
    if v=='100':
        code=''.join(sha(root/n) for n in ('100_vrm_test.py','100_shots_blender.py','100_98診断_blender.py','98_試験.vrm'))
        expected=sha(C.VRM)[:12]+'_'+hashlib.sha256(code.encode()).hexdigest()[:8]
    else:expected='293a42bf1a35_82326276'
    if expected!=version or not version.startswith(sha(root/f'{v}_試験.vrm')[:12]):raise ValueError(v+' GPUの版が不一致')
    return d/version
def model(v):
    path=root/f'{v}_試験.vrm';d,b=C.read(path);pr=[p for m in d['meshes'] for p in m['primitives']]
    images=[Image.open(io.BytesIO(C.view(d,b,i['bufferView']))).size for i in d['images']]
    return dict(tri=sum(d['accessors'][p['indices']]['count']//3 for p in pr),meshes=len(d['meshes']),images=len(images),mats=len(d['materials']),morphs=sum(len(p.get('targets',[])) for p in pr),mib=sum(w*h for w,h in images)*4/2**20,mb=path.stat().st_size/1e6)
def mask(im):return (im[:,:,0]-im[:,:,1]>36)|(im[:,:,1]<150)
def compare(a,b):
    ma,mb=mask(a),mask(b)
    if not ma.any() or not mb.any():return None
    def props(m):
        ys,xs=np.where(m);low,high=np.quantile(ys,[.25,.75]);return np.array([xs.mean(),ys.mean()]),float(xs[ys>=high].mean()-xs[ys<=low].mean())
    ca,ta=props(ma);cb,tb=props(mb)
    return dict(center=round(float(np.linalg.norm(ca-cb)),2),iou=round(float((ma&mb).sum()/(ma|mb).sum()),3),lower_offset=round(tb,2),reference_lower_offset=round(ta,2))
def badmask(actual,base,ideal,neutral):
    def ink(im):return (im[:,:,0]-im[:,:,1]>34)|(im[:,:,1]<170)
    return (~binary_dilation(ink(ideal)|ink(neutral)|(abs(ideal-neutral).max(2)>5),iterations=2)&
            (base[:,:,0]-base[:,:,1]>9)&(base[:,:,1]>170)&(abs(actual-base).max(2)>=11))
def diagnostics(base100):
    if base100 is None:return [],'98のGPU切り分けは未実行。'
    folder=base100/'98診断';old=root/'98_shots_blender/95854876df2c_72ee8bcc/98';oldcpu=root/'98_shots';rows=[];lines=[]
    for k,p in [('happy',50),('angry',50),('angry',25)]:
        for a in (0,45):
            def im(folder,k,p):return Q.mouth(Q.pixels(Q.photo(folder,k,a,p)),a)
            orig=im(old,k,p);neutral=im(old,'aa',0);ideal=im(oldcpu,k,p);cpu0=im(oldcpu,'aa',0)
            reference=badmask(orig,neutral,ideal,cpu0);row={};examples={}
            for f in sorted(folder.glob(f'{k}_{p}_*_{a}.png')):
                mode=f.name[len(f'{k}_{p}_'):-len(f'_{a}.png')]
                if mode=='card_ids':continue
                v=Q.mouth(Q.pixels(f),a);bad=badmask(v,neutral,ideal,cpu0)
                row[mode]=(int(bad.sum()),int((bad&reference).sum()),int((reference|bad).sum()))
                examples[mode]=f.relative_to(root)
            if not row:continue
            rows.append(dict(pose=[k,p,a],ref=int(reference.sum()),variants=row))
            overlap=row.get('all',(0,0,0));replicated=overlap[2] and overlap[1]/overlap[2]>=.75
            status=('保存写真を再現（領域IoU≧0.75）' if replicated else '保存写真との再現性不足／基準に候補なし')
            labels={'all':'全て','no_cap':'ふたを外す','no_cards':'束を外す','no_future':'未到達段を外す','no_past':'通過段を外す','drop_stage':'対象段を外す','stage_only':'対象段だけ','winner_only':'対象コマだけ','drop_winner':'対象コマを外す','flat_color':'束のRGBを均一な肌色に','narrow_clip':'深度範囲だけ狭める','nearest':'口絵を最近傍で読む'}
            detail=' ／ '.join(f'<a href="{examples[m]}">{labels[m]} {v[0]}画素</a>' for m,v in row.items())
            lines.append(f'<p>{k} {p}%・{a}°　{status}。{detail}</p>')
            ids=folder/f'{k}_{p}_card_ids_{a}.png';table=folder/'100_ID対応.json'
            if ids.exists() and table.exists() and 'all' in row:
                from collections import Counter
                # トーン変換後の実測色を同じ画像内の色見本から採り、混色は不明にする。
                legend=json.loads(table.read_text());coded=Q.pixels(ids)
                swatches=np.array([np.median(coded[9+(j//32)*4:11+(j//32)*4,9+(j%32)*4:11+(j%32)*4],axis=(0,1)) for j in range(len(legend))])
                replay=Q.mouth(Q.pixels(folder/f'{k}_{p}_all_{a}.png'),a)
                affected=reference&badmask(replay,neutral,ideal,cpu0)
                hist=Counter()
                for color in Q.mouth(coded,a)[affected]:
                    dist=abs(swatches-color).max(1);first,second=np.argsort(dist)[:2]
                    lab=legend[first] if dist[first]<=8 and dist[second]-dist[first]>=8 else '混色・色不明'
                    hist[lab]+=1
                rows[-1]['GPU_ID']=dict(hist)
                lines.append(f'<p><a href="{ids.relative_to(root)}">GPU面番号画像</a>（元と再現に共通の異常画素）。'+
                             '、'.join(f'{lab} {n}画素' for lab,n in hist.most_common(12))+'。透過輪郭の混色は無理に1コマへ割り当てない。</p>')
            if replicated and reference.any():
                for name,label in [('no_cards','口の束全体'),('no_cap','ふた'),('drop_stage','対象段'),('drop_winner','対象コマ')]:
                    if name in row and row[name][1]<=overlap[1]*.05:
                        lines.append(f'<p>この条件では{label}を外すと、再現した異常画素の95%以上が消えた。単独で発生させる条件は「対象コマだけ」「対象段だけ」と照合する。</p>')
    return rows,''.join(lines) or '98のGPU切り分けは未収集。'
def sheets(target,lanes,folder):
    for k,jp in names.items():
        pg=Image.new('RGB',(5*206,6*232),'#fffaf5');draw=ImageDraw.Draw(pg)
        for i,(label,d) in enumerate(lanes):
            for h,a in enumerate((0,45)):
                y=(h*3+i)*232
                for j,p in enumerate((0,25,50,75,100)):
                    f=Q.photo(d,k,a,p)
                    if not f.exists():continue
                    draw.text((j*206+3,y+2),f'{label}　{a}°　{p}%',font=font,fill='#382b29')
                    with Image.open(f) as im:pg.paste(im.convert('RGB').resize((204,204),Image.Resampling.LANCZOS),(j*206,y+24))
        pg.save(folder/f'100_{target}_{k}.jpg',quality=93)
def main():
    if not (cpu/'100_版.txt').is_file() or (cpu/'100_版.txt').read_text()!=sha(C.VRM):raise RuntimeError('100_vrm_shots.pyで現在版のCPU基準を生成してください')
    old=base('99');new=base('100')
    if old is None:raise FileNotFoundError('99のGPU比較写真')
    known=[Q.photo(cpu,k,a,p).name for k,p,w in C.cases() for a in (0,45)]
    for folder in (old/'97',old/'99',cpu):
        if not all((folder/f).is_file() for f in known):raise ValueError(str(folder)+' 基準写真不足')
    full=new and all((new/lane/f).is_file() for f in known for lane in ('97','100'))
    target='GPU' if full else '暫定';photo100=new/'100' if full else cpu;original=new/'97' if full else old/'97'
    lane100='100 GPU' if full else '100 CPU'
    gallery=root/'100_横一覧';gallery.mkdir(exist_ok=True);sheets(target,[('97 GPU',original),('99 GPU',old/'99'),(lane100,photo100)],gallery)
    sheets('CPU',[('97 GPU 基準',old/'97'),('99 CPU',root/'99_shots'),('100 CPU',cpu)],gallery)
    # 顔のどちら側を選んだ結果か見分けられるよう、同じCPU画角で部位を組み合わせた見本。
    pg=Image.new('RGB',(3*260,4*212),'#fffaf5');pen=ImageDraw.Draw(pg)
    for r,(k,p,a) in enumerate([('happy',50,0),('angry',50,45),('aa',100,45),('blink',100,45)]):
        fa=Q.photo(root/'99_shots',k,a,p);fb=Q.photo(cpu,k,a,p)
        im99=Image.open(fa).convert('RGB');im100=Image.open(fb).convert('RGB');rect=(0,288,440,440)
        hybrid=im99.copy();hybrid.paste(im100.crop(rect),rect)
        inverse=im100.copy();inverse.paste(im99.crop(rect),rect)
        for j,(lab,img) in enumerate([('元97 GPU',Image.open(Q.photo(original,k,a,p)).convert('RGB')),('目99＋口100',hybrid),('目100＋口99',inverse)]):
            x=j*260;y=r*212;pen.text((x+2,y),f'{lab}　{names[k]}{p}% {a}°',font=font,fill='black')
            pg.paste(img.crop((35,125,405,375)).resize((256,178),Image.Resampling.LANCZOS),(x,y+26))
    pg.save(root/'100_部位の混合比較.jpg',quality=94)
    metrics={}
    for k in names:
        for a in (0,45):
            for p in (0,25,50,75,100):
                f=Q.photo(original,k,a,p);ref=Q.mouth(Q.pixels(f),a)
                metrics[f'{k}/{a}/{p}']={label:compare(ref,Q.mouth(Q.pixels(folder/f.name),a)) for label,folder in [('99 GPU',old/'99'),(lane100,photo100)]}
    # 所有者用の口拡大は拡大率と補間を揃える。
    pg=Image.new('RGB',(5*188,6*156),'#fffaf5');pen=ImageDraw.Draw(pg)
    for r,(k,a) in enumerate([('aa',45),('happy',45)]):
        for j,(label,folder) in enumerate([('97 GPU',original),('99 GPU',old/'99'),(lane100,photo100)]):
            y=(r*3+j)*156
            for i,p in enumerate((0,25,50,75,100)):
                pic=Q.mouth(Q.pixels(Q.photo(folder,k,a,p)),a)[5:68,:]
                pg.paste(Image.fromarray(pic.astype('B')).resize((184,124),Image.Resampling.NEAREST),(i*188,y+23));pen.text((i*188+2,y),f'{label}・{names[k]} {p}%',font=font,fill='black')
    pg.save(root/'100_45度の口.png')
    def count(result):return f"{len(result['flags'])}候補 / {result.get('frames',result.get('intervals'))}"
    q99=Q.check(old/'99',root/'99_shots');t99=Q.temporal(old/'99')
    q100=Q.check(new/'100',cpu) if new else None;t100=Q.temporal(new/'100') if new else None
    diag,diagtxt=diagnostics(new)
    delta97=None
    if full:
        delta97=max(float(abs(Q.pixels(original/n)-Q.pixels(old/'97'/n)).mean()) for n in known)
    m99,m100=model('99'),model('100');tr=json.loads((root/'100_98追跡.json').read_text())
    info={'写真':'GPU' if full else '暫定 100 CPU','99GPU口':q99,'99GPU隣接':t99,'100GPU口':q100,'100GPU隣接':t100,'再撮影97最大平均RGB差':delta97,'形の照合':metrics,'98GPU原因試験':diag,'99':m99,'100':m100}
    (root/'100_実測.json').write_text(json.dumps(info,ensure_ascii=False,indent=2))
    def candidate_links(result):
        if not result:return ''
        return ' '.join(f'<a href="{(new/"100"/row["file"]).relative_to(root)}">{row["file"]}（{row.get("pixels",row.get("part",""))}）</a>' for row in result['flags'])
    cases_links='　'.join(f'<a href="100_横一覧/100_{target}_{k}.jpg">{jp}</a>' for k,jp in names.items())
    cpu_links='　'.join(f'<a href="100_横一覧/100_CPU_{k}.jpg">{jp}</a>' for k,jp in names.items())
    def pair(k,a,p,field):return ' ／ '.join(str(v[field]) for v in metrics[f'{k}/{a}/{p}'].values())
    modelrows=''.join(f'<tr><td>{label}</td><td>{m99[k]:{fmt}}</td><td>{m100[k]:{fmt}}</td></tr>' for k,label,fmt in [('meshes','メッシュ',','),('tri','三角形',','),('images','内蔵画像・材質（各）',','),('morphs','形キー合計',','),('mb','VRM（MB）','.2f'),('mib','全画像をRGBA8で展開（MiB）','.1f')])
    gpu_label=(count(q100) if q100 and q100['frames'] else '未確認')+'、隣接 '+(count(t100) if t100 and t100['intervals'] else '未確認')
    state='100は全594枚をGPU撮影済み。' if full else '100はCPUの594枚を撮影済み。GPUでの解消は未確認。'
    reference_info=f'97の再撮影と保存済み97の最大の画面平均RGB差は{delta97:.3f}。' if full else '暫定一覧では100の行にCPUと表示した。'
    text=f'''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>候補6｜99と100の比較</title>
<style>body{{max-width:870px;margin:3em auto;padding:0 1.2em;color:#302b28;background:#fffdf9;font:16px/1.7 system-ui}}h1{{font-size:1.8em}}h2{{font-size:1.22em;margin-top:1.8em}}a{{color:#774329}}img{{max-width:100%;height:auto}}table{{border-collapse:collapse}}td,th{{padding:.22em 1.25em .22em 0;border-bottom:1px solid #ded2c6;text-align:left}}.lead{{border-left:4px solid #a4654c;padding:0 1em}}summary{{cursor:pointer}}</style><main>
<h1>候補6　肌に描く99と、絵の束を直した100</h1>
<p class="lead"><b>45度の口を基準にすると100が有力。</b> {state} 本番方式は未決。費用0円。 <a href="100_試験.vrm">100 VRM</a>　<a href="99_試験.vrm">99 VRM</a></p>
<h2>同じ口を、同じ角度から見る</h2>
<p>元の97 GPUに対する濃い口色の中心差（440×440、99 GPU ／ {lane100}）。「あ」100%は正面 {pair('aa',0,100,'center')}画素、45度 {pair('aa',45,100,'center')}画素。「あ」45度50%は {pair('aa',45,50,'center')}画素。45度100%の口の色領域の重なり率は {pair('aa',45,100,'iou')}。中立のωは下の0%を参照。</p>
<a href="100_45度の口.png"><img src="100_45度の口.png" alt="45度のあ・喜を97、99、100で比較"></a>
<p>100は元のふた、口線・歯・舌の前後位置を98から継承した。45度の「お」25%では中心差 {pair('oh',45,25,'center')}画素と、途中のすべてで100が近いわけではない。{reference_info}</p>
<p>各一覧の列は0・25・50・75・100%。上が正面、下が45度。{cases_links}</p><details><summary>99と100を同じCPU描画でも比べる</summary><p>{cpu_links}</p></details>
<h2>灰色の模様・白い点</h2>
<table><tr><th>GPU</th><th>口周りの色</th><th>5ポイントごとの隣接差</th></tr><tr><td>98</td><td>44候補 / 338</td><td>別の刻み</td></tr><tr><td>99</td><td>{count(q99)}</td><td>{count(t99)}</td></tr><tr><td>100</td><td>{count(q100) if q100 and q100['frames'] else '未確認'}</td><td>{count(t100) if t100 and t100['intervals'] else '未確認'}</td></tr></table>
<p>99と100は同じ検査関数・口の範囲・閾値・撮影条件。口は各版のCPU写真で正当な絵を除外し、GPUの静止画からRGBが11以上変わった肌を数える。隣接差は意図した絵替わりも拾う。描画元を混ぜた候補数は集計しない。</p>
<details><summary>100 GPUの候補写真</summary><p>{candidate_links(q100) or '口の候補写真なし、または撮影前。'}</p><p>{candidate_links(t100)}</p></details>
<p><b>98でどの面が前か。</b> 保存済みGPU写真の異常画素から全コマへ逆投影した。喜50%正面504画素の最前面は全て「口の束20、コマ5（にっこり）」。怒50%正面167画素は全て同段のコマ1（い）。喜45度は333画素のうち332画素が段20、1画素が段18。どちらもコマ5。正面の喜{tr['happy/50/0']['no_fragment_within_RGB8']}/504、怒{tr['angry/50/0']['no_fragment_within_RGB8']}/167では、表示対象のどのコマやふたも、線形光で補間して画素中心で読んだ色がGPU実測からRGB最大差8を超えた。単純に別コマの色が前に出たという説明は、このサンプリングでは成立しない。GPUの画素内サンプル、画像の縮小フィルタ、深度・透明処理の寄与は別に調べる。コマを個別の色に塗ったGPU撮影で、保存写真の異常画素に対応する面番号も集計する。<a href="100_98追跡.json">各方向の数値と画素座標</a></p>
<details><summary>98を一因子ずつ外したGPU診断</summary>{diagtxt}<p>全状態で元の写真の異常領域をどれだけ再現するかを最初に判定する。灰色の絵を使っていなくても異常が残るかを均一色で、深度精度の影響をカメラの前後範囲で確かめる。元写真で候補0の怒25%・45度は目視対象。</p></details>
<h2>100で変えた部分</h2>
<p>98は全ての開きに最大開口の共通マスクを使っていた。100では段ごとに口の色を包む輪郭で面を切り、絵の余白を詰め、にっこりには専用の範囲を使う。コマを別々の不透明RGB画像に分け、関係する母音だけで材質の表示閾値を動かす。口絵には隣コマも透明な黒い画素も入らない。喜50%正面では、98の異常504画素のうち、100で表示対象の口絵が幾何学的に覆うのは{tr['happy/50/0']['100_active_mouth_covers']}画素。喜45度は{tr['happy/50/45']['100_active_mouth_covers']}/333、怒正面は{tr['angry/50/0']['100_active_mouth_covers']}/167。GPUの破れ件数は上表で別に判定する。目は97の絵を使った束で、笑い目・じと目は0〜100%、怒はじと目1.0。</p>
<table><tr><th>顔・試験骨のみ</th><th>99</th><th>100</th></tr>{modelrows}</table>
<p><b>混ぜるなら目99＋口100。</b> 目99は正面・45度で97に近いというGPU観察があり、口100は斜めの丸みを保ちやすい。逆の組み合わせは99の口のつぶれが残る。混合案は部位別比較からの判断で、混合VRMの実機試験は未実施。<a href="100_部位の混合比較.jpg">同じCPU写真で目と口を組み合わせた見本</a>。目だけでも99のUV移動・最近傍・ミップなしへの依存は残る。</p>
<h2>配信と本番への負担</h2>
<p>99はUV移動、原寸・最近傍サンプリング、100は通常の画像、形キー、材質のアルファ値とMASK閾値の反映が必要。100は材質と描画部品が多い。体・服・髪・本番骨は双方に追加が必要。99は顔の細分割境界の輪郭・重み、100は多数の面の頭への追従・髪との透け順・描画負荷を重点確認する。実機fps・GPUメモリ・配信時の母音混合はいずれも未確認。既設のthree-vrmでは全297条件の材質・モーフ入力を照合済み。<a href="100_読戻し結果.txt">数値</a>。</p>
<p>VRM 1.0の読込は <a href="https://docs.warudo.app/docs/tutorials/data-folder">Warudo</a>、<a href="https://malaybaku.github.io/VMagicMirror/questions/">VMagicMirror</a>、<a href="https://suvidriel.itch.io/vnyan">VNyan</a> が公式に明記。両試作の表情が各アプリで同じになるかは未確認。<a href="https://www.vseeface.icu/">VSeeFace</a> は公式にVRM0のみ。</p>
<h2>司令役の実行順</h2>
<ol><li>97を開き、開く操作とは別のMCP execで <a href="100_vrm_test.py">100_vrm_test.py</a> を実行。</li><li>元の97シーンから <a href="100_shots_blender.py">100_shots_blender.py</a> をexec。98の診断78枚と、97・100の各594枚を予約して撮る。同じ台本を再実行すると残りを撮る。進捗は <code>100_shots_blender/100_撮影.log</code>。</li><li>完了時に<a href="100_check.py">検査台本</a>がこのページ・横一覧・<a href="100_実測.json">全数値</a>を更新する。素材から作り直した場合は、集計時に<a href="100_vrm_shots.py">CPU撮影</a>で基準を更新する。</li></ol>
<small>共通の引き継ぎ台帳はこの環境の書き込み範囲外。作業フォルダのこのページに記録。</small></main></html>'''
    dest=root/'100_方式の比べ.html';tmp=dest.with_suffix('.part');tmp.write_text(text);tmp.replace(dest)
    print('100 GPU口・隣接',gpu_label,flush=True)
if __name__=='__main__':main()

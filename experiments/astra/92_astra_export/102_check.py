"""実VRM・既存GPU基準・同じ検査関数で102の報告を更新する。Blender不要。"""
from importlib import import_module
from pathlib import Path
from html import escape
import json,hashlib,os
import numpy as np
from PIL import Image,ImageDraw
C=import_module('102_common');P=import_module('102_pixels');H=import_module('100_check');Q=H.Q;root=C.ROOT
def save(path,txt):
    tmp=path.with_name(path.name+'.part');tmp.write_text(txt);tmp.replace(path)
def table(rows):
    return ''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)
def count(r):return f"{len(r['flags'])} / {r.get('frames',r.get('intervals'))}"
def proof_gap(d,buf):
    def points(name):
        m=next(m for m in d['meshes'] if m['name']==name);p=m['primitives'][0]
        v=np.asarray(C.access(d,buf,p['attributes']['POSITION']));tri=np.asarray(C.access(d,buf,p['indices'])).reshape(-1,3)
        return v[tri]
    sheet=points('102_口の絵');cap=points('102_口のふた')
    def key(t):return t[:,:2].astype('<f4').tobytes()
    lookup={key(t):t[:,2] for t in sheet}
    if len(lookup)!=len(sheet):raise ValueError('口の三角形が同じ位置で重複')
    gaps=np.concatenate([lookup[key(t)]-t[:,2] for t in cap])*1000
    if min(gaps)<.64:raise ValueError('口とふたの間隔が不足')
    return dict(min=float(min(gaps)),max=float(max(gaps)),front_tri=len(sheet),cap_tri=len(cap))
def gpu_eyes(base,archive):
    poses=[('blink',0),('blink',50),('blink',100),('happy',50),('angry',50)]
    sheet=Image.new('RGB',(1050,118*10),'#fffaf5');pen=ImageDraw.Draw(sheet);mae={}
    for i,(k,p) in enumerate(poses):
        for j,a in enumerate((45,85)):
            photos=[]
            for n,v in enumerate(('97','99','102')):
                folder=(archive[v] if v!='102' else base/v/'標準') if a==45 else base/v/'目'
                f=Q.photo(folder,k,a,p)
                if not f.is_file():return None
                im=Q.pixels(f)[187:287,:350];photos.append(im)
                y=(i*2+j)*118;sheet.paste(Image.fromarray(im.astype('B')),(350*n,y+18))
                pen.text((350*n+3,y),f'{v} GPU  {k} {p}% {a}°',font=H.font,fill='#322820')
            # Fixed window, same pixels for all three GPU photos. No synthetic reference in this comparison.
            mae[f'{k}/{p}/{a}']=[round(float(abs(q-photos[0]).mean()),4) for q in photos[1:]]
    sheet.save(root/'102_目_GPU.jpg',quality=93)
    return mae
def main():
    d,b=C.read(C.VRM);sha=C.sha(C.VRM);extra=d['asset']['extras'];gap=proof_gap(d,b)
    if C.sha(C.SOURCE)!=extra['source97SHA256'] or C.inputs_digest()!=extra['buildInputsSHA256']:raise ValueError('保存版が不一致')
    qa=root/'102_口基準';index=json.loads((qa/'102_対応.json').read_text());ey=json.loads((root/'102_目比較.json').read_text())
    sdk=json.loads((root/'102_読戻し結果.json').read_text())
    if any(v!=sha for v in (index['vrm'],ey['vrm'],sdk['sha256'])):raise ValueError('現在版に合わせ102_reference.py、102_eyes.py、102_読戻し.mjsを再実行してください')
    ref=np.load(qa/'102_口色.npz')['images'];allnames=[Q.photo(root,k,a,p).name for k,p,w in C.cases() for a in (0,45)]
    archive99=H.base('99');archive100=H.base('100');archive={'97':archive100/'97','99':archive99/'99','100':archive100/'100'}
    base=root/'102_shots_blender'/C.version();stats={}
    for clip in ('標準','広範囲'):
        folder=base/'102'/clip
        if not all((folder/n).is_file() for n in allnames):continue
        flags=[]
        for a in (0,45):
            name=Q.photo(folder,'aa',a,0).name;neutral=Q.mouth(Q.pixels(folder/name),a);rneut=ref[index['rows'][name]].astype('i2')
            for k,p,w in C.cases():
                f=Q.photo(folder,k,a,p);roi=Q.mouth(Q.pixels(f),a);gold=ref[index['rows'][f.name]].astype('i2')
                n=Q.outliers(roi,neutral,gold,rneut)
                if n:flags.append(dict(file=f.name,pixels=n))
        adjacent=Q.temporal(folder)
        if adjacent['intervals']!=520:raise ValueError('時系列が欠けています')
        stats[clip]=[dict(frames=len(allnames),flags=sorted(flags,key=lambda r:-r['pixels'])),adjacent]
    plan=import_module('102_capture').plan()
    complete=all(Q.photo(base/ver/clip,k,a,p).is_file() for ver,rows in plan.items() for k,p,w,a,clip in rows)
    def get(ver,k,p,a):
        name=Q.photo(root,k,a,p).name
        if a in (0,45) and ver in archive:return Q.mouth(Q.pixels(archive[ver]/name),a),'GPU'
        x0,y0,x1,y1=P.mouthbox(a);f=base/ver/'標準'/name
        if complete:return Q.pixels(f)[y0:y1,x0:x1],'GPU'
        if ver=='102':return ref[index['rows'][name]].astype('i2'),'CPU'
        return Q.pixels(qa/f'102_{ver}_{k}_{p}_70.png'),'CPU再構成'
    # The separate omega row explicitly uses the same neutral shot as aa=0.
    poses=[(k,p,H.names[k]) for k,p,_ in C.gallery()]+[('aa',0,'ω（中立）')]
    gallery=Image.new('RGB',(282*12+32,len(poses)*238),'#fffaf5');pen=ImageDraw.Draw(gallery);geom={}
    for row,(k,p,jp) in enumerate(poses):
        for anglei,a in enumerate((0,45,70)):
            original,_=get('97',k,p,a);metrics={}
            for i,ver in enumerate(('97','99','100','102')):
                im,label=get(ver,k,p,a);x=(anglei*4+i)*282+anglei*16;y=row*238
                pen.text((x+3,y+2),f'{ver} {label}   {jp} {p}%   {a}°',font=H.font,fill='#332923')
                gallery.paste(Image.fromarray(im.astype('B')).resize((282,210),Image.Resampling.NEAREST),(x,y+26))
                if ver!='97':metrics[ver]=H.compare(original,im)
            geom[f'{k}/{p}/{a}']=metrics
    fname='102_口の寄り_'+('GPU' if complete else '暫定')+'.jpg';gallery.save(root/fname,quality=94,subsampling=0)
    old=json.loads((root/'100_実測.json').read_text());cost={v:H.model(v) for v in ('99','100','101','102')}
    anchors={}
    for ver in archive:
        for k,p,a in [('aa',100,45),('happy',50,0)]:
            f=Q.photo(base/ver/'照合',k,a,p)
            if f.is_file():anchors[f'{ver}/{k}/{p}/{a}']=float(abs(Q.mouth(Q.pixels(f),a)-Q.mouth(Q.pixels(archive[ver]/f.name),a)).mean())
    eyes={a:{k:round(float(np.mean([row[k]['mae'] for row in ey['rows'] if row['yaw']==a])),2) for k in ('肌','浮き面')} for a in (45,85)}
    eye_gpu=gpu_eyes(base,archive)
    gpu_eye_note='元97 GPUと同じカメラでの45度・85度の比較は撮影待ち。'
    if eye_gpu:
        gpu_eye_note='実際の97 GPUに対する同一矩形の平均RGB差（99／102）は '+ '、'.join(str(a)+'度 '+ ' / '.join(f'{np.mean([val[j] for key,val in eye_gpu.items() if key.endswith("/"+str(a))]):.3f}' for j in (0,1)) for a in (45,85))+'。<a href="102_目_GPU.jpg">GPU比較</a>'
    # Mixed expressions use the same samples that contribute to the 594-frame audit.
    mixed=['aa50_ih50','aa100_ih100','aa50_happy50','angry50_ih50']
    mixsheet=Image.new('RGB',(4*282,len(mixed)*235),'#fffaf5');mx=ImageDraw.Draw(mixsheet);mixstats={}
    for i,k in enumerate(mixed):
        ref97=get('97',k,100,45)[0]
        for j,v in enumerate(('97','99','100','102')):
            im,engine=get(v,k,100,45);mx.text((j*282+3,i*235),f'{v} {engine}  {k} 45°',font=H.font,fill='#443123')
            mixsheet.paste(Image.fromarray(im.astype('B')).resize((282,210),Image.Resampling.NEAREST),(j*282,i*235+22))
            if v=='102':mixstats[k]=H.compare(ref97,im)
    mixsheet.save(root/'102_同時がけ.jpg',quality=94)
    rays=import_module('102_depth').measure()
    arc={}
    for ver in ('97','99','100','102'):
        im=get(ver,'aa',0,45)[0];ink=(im[:,:,1]<175)&(im[:,:,0]-im[:,:,1]>10)
        arc[ver]=[int(ink[24:36,x:y].any(axis=0).sum()) for x,y in ((32,46),(46,70))]
    state=dict(mixed=mixstats,eyesGPU=eye_gpu,ray_depth_mm=rays,omega_arc_pixels=arc,vrm=sha,photos='GPU' if complete else '暫定',captureVersion=base.name,gpu=stats,controls=anchors,geometry=geom,cost=cost,gap=gap,eyes=eyes,sdk=sdk)
    save(root/'102_実測.json',json.dumps(state,ensure_ascii=False,indent=2))
    def val(k,p,a,v,metric):return geom[f'{k}/{p}/{a}'][v][metric]
    glabel='GPU' if complete else 'CPU';rates={v:f"{count(old[v+'GPU口'])}・{count(old[v+'GPU隣接'])}" for v in ('99','100')}
    row102='、'.join(k+' '+(count(stats[k][0])+'・'+count(stats[k][1]) if k in stats else '未確認') for k in ('標準','広範囲'))
    descriptions={'99':('肌に直接描画。斜めの丸口が細くなる。',rates['99'],'VRM 1.0 のUV束'),'100':('45度の丸口とωを保つ。喜・怒の途中に細い線。',rates['100'],'標準のモーフと材質束'),'101':('部位ごとに1枚を選択。試験を見送り。','GPU未実行','途中の段は専用変換が必要'),'102':('浮いた口・左右の目にUVで描く。中立のωはふた側。',row102,'標準のUV束。配信実機は未確認')}
    compare=table([[v,*descriptions[v],cost[v]['meshes'],f"{cost[v]['tri']:,}",cost[v]['images'],cost[v]['morphs'],f"{cost[v]['mb']:.2f}",f"{cost[v]['mib']:.1f}"] for v in descriptions])
    detailed=table([[H.names[k],p,a,*[f"{val(k,p,a,v,'iou'):.3f} / {val(k,p,a,v,'center'):.2f}" for v in ('99','100','102')]] for k,p,a in [('aa',0,45),('aa',50,45),('aa',100,45),('happy',50,45),('angry',50,45),('aa',100,70)]])
    metrics=extra['mouth102'];eyesmeta=extra['eyes102'];limit=int(max(v for eye in eyesmeta.values() for v in eye['size']))
    issue=[]
    for clip,rs in stats.items():
        for title,r in zip(('口','隣接'),rs):
            links=' '.join(f'<a href="{(base/"102"/clip/q["file"]).relative_to(root)}">{q["file"]}</a>' for q in r['flags'])
            issue.append(f'<p>{clip}・{title}　{count(r)}　{links}</p>')
    quality=('標準・広範囲とも写真を回収済み。' if complete else '102のGPU件数は司令役の実行前のため未確認。')
    ctrltext='、'.join(f'{k} {v:.3f}' for k,v in anchors.items())
    html=f'''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>候補6｜102 浮いた口でUVを動かす</title><style>body{{max-width:1080px;margin:2em auto;padding:0 1.25em;font:16px/1.7 system-ui;color:#322b27;background:#fffcf7}}h1{{font-size:1.7em}}h2{{font-size:1.22em;margin:1.7em 0 .4em}}p{{margin:.55em 0}}table{{border-collapse:collapse;display:block;overflow:auto}}th,td{{padding:.25em .7em;border-bottom:1px solid #ddcec1;text-align:left}}a{{color:#86442e}}img{{max-width:100%;height:auto}}small{{color:#695e55}}</style><main>
<h1>102　口を肌から浮かせたまま、標準VRMで表情を替える</h1>
<p><b>専用の表情選択処理は不要。</b> 口の正面位置は絵に、45度の奥行きは97由来の100の支持面に持たせた。97 GPUに対する45度の「あ」100%の色領域の重なり率は99 GPUが {val('aa',100,45,'99','iou'):.3f}、102 {glabel}が {val('aa',100,45,'102','iou'):.3f}。50%の102は {val('aa',50,45,'102','iou'):.3f}。{quality} 費用0円。 <a href="102_試験.vrm">102_試験.vrm</a></p>
<h2>四つの試作</h2><table><tr><th>版</th><th>見た目</th><th>口候補/枚数・隣接候補/区間</th><th>アプリに必要な機能</th><th>メッシュ</th><th>三角形</th><th>絵</th><th>モーフ</th><th>VRM MB</th><th>絵 RGBA8 MiB</th></tr>{compare}</table>
<p>101は実行・撮影していない。規模は既存ファイルの集計値。1本の表情を直線的に結ぶ形キーでは、同じ頂点を両端で奥、途中だけ手前にはできない。この制約は101で必要だった多段の収納動作に当てはまる。2枚を一度だけ切り替える方法など、重ねた面を使う全設計に対する不可能性の証明ではない。</p>
<h2>同じ画角で見た口</h2>
<p>基準は各列の97。数値は濃い口色の重なり率（1で一致）と中心差（440画素画面での距離）。現在の正面・45度は97/99/100がGPU、102が{glabel}。70度は{'4版ともGPU' if complete else '4版ともCPU。97は保存形状・台本から再構成'}。細いωでは1画素の差が重なり率に大きく効く。</p>
<table><tr><th>形</th><th>%</th><th>角度</th><th>99</th><th>100</th><th>102</th></tr>{detailed}</table>
<p><a href="{fname}">口の3倍比較を原寸で開く</a>。左から正面・45度・70度、それぞれ97/99/100/102。同じ94×70画素を縦横3倍にした。最下行のωは「あ」0%と同じ中立写真。45度のωの左右の線が占める列数は97 GPUが {arc["97"]}、99 GPUが {arc["99"]}、102 {glabel}が {arc["102"]}。各弧を別の小窓で測り、頬の輪郭は除いた。</p><a href="{fname}"><img src="{fname}" alt="四版・三方向の口を同条件で比較"></a>
<h2>口のふたと前の面</h2>
<p>奥のふたは中立セルでωを表示し、それ以外のセルで同じ位置を肌色に戻す。手前の口は中立セルで透明になり、ほかのセルでは口線・口内・歯・舌を一緒に表示する。どちらも固定形状。母音2つや感情を重ねても、面の位置と枚数は変わらない。99で口色が置かれていた肌の穴は元と同じ三角形で閉じた。顔の表面がその場所で二重にならない。</p>
<p>黒線の裏にあるふたの{gap['cap_tri']:,}三角形を、前の口の同一XYの三角形と書き出し後に突合。前後差は全域で{gap['min']:.3f}〜{gap['max']:.3f} mm。三角形内は線形補間なので頂点の最小値が下限になる。これは顔の正面軸上の距離。透視の通常24bit・近端0.1 m／遠端1000 mなら0.5〜3 mの1目盛りは約0.00015〜0.00536 mm。広範囲の正射影0.05〜1000 mでは24bitで0.05960 mm（最小差約{gap['min']/.059602:.1f}目盛り）、16bitなら15.26 mm。16bitや斜めでのGPU精度はこの計算だけでは保証できない。<a href="https://developer.nvidia.com/blog/visualizing-depth-precision/">投影と深度の関係</a></p>
<p>実VRMの2枚を同じ視線で個別に計算すると、15表情条件で両方が重なる画素サンプルの最小差は正面 {rays[0]["least_mm"]:.2f}、45度 {rays[45]["least_mm"]:.2f}、70度 {rays[70]["least_mm"]:.2f} mm。前後逆転は合計 {sum(v["crossings"] for v in rays.values())} / {sum(v["pairs"] for v in rays.values())} サンプル。CPUでの配置検査。<a href="102_口の下の検査.png">ふたと下の肌の切り分け</a></p>
<p>母音・にっこりは99と同じ六角形の2次元表。感情によるリップシンクの抑制とまばたきの抑制も99を継承。口は各軸12目盛り（1段約8.3ポイント）、目は16目盛り。25・50・75%は各軸の目盛り上にある。異なる入力が同じ座標に重なる場合は同じ絵を出す。反対向きの入力では同じセルに戻ることもある。45度で97 GPUとの重なり率は「あ50%＋い50%」が {mixstats["aa50_ih50"]["iou"]:.3f}、「あ50%＋喜50%」が {mixstats["aa50_happy50"]["iou"]:.3f}。後者は顔係の97で「あ0.5＋にっこり0.5」、標準VRMのoverrideMouth=blendでは「あ0.25＋にっこり0.5」と入力段階から異なる。102が97の混合形を再現したとは判定しない。 <a href="102_同時がけ.jpg">45度の同時がけ4例</a>。</p>
<h2>目は浮き面を採用</h2>
<p>97の元絵・元の眼メッシュを同じCPUカメラで再構成し、99の肌と、実ファイル102の浮き面を比較。中立、まばたき50・100%、喜50%、怒50%の5条件。目の周辺の平均RGB差（小さい方が近い）は45度で肌 {eyes[45]['肌']:.2f} ／ 浮き面 {eyes[45]['浮き面']:.2f}、85度で肌 {eyes[85]['肌']:.2f} ／ 浮き面 {eyes[85]['浮き面']:.2f}。このCPU基準は97の段の合成絵と支持面から作った近似。元の97には表情キーによる最大0.25 mmの補正や複数の目部品もある。{gpu_eye_note} 端の半透明色をMASKに丸めるため、輪郭が完全には一致しない。<a href="102_目比較.jpg">正面寄り・真横近くの目</a>　<a href="102_目比較.json">輪郭の余分な画素と欠け</a></p>
<h2>標準VRMで指定できる範囲</h2>
<p>102は <code>KHR_materials_unlit</code> と VRM 1.0の <code>textureTransformBinds</code> を使う。表情は拡大率を1に保ち、対象材質のUVオフセットを加算する。VRM仕様ではUVを使うテクスチャに同じ変換を適用し、MToonのmatcapは対象外。UniVRMにも表情でoffset/scaleを動かす設定がある。既設three-vrmで実ファイルの表情13個・{sdk['cases']}条件を読み戻し、UV・モーフの最大誤差 {sdk['maxError']}、4枚の表で最近傍を確認した。Unity/UniVRM実機試験は未実施。<a href="https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/expressions.md#texturetransformbind">VRM 1.0</a>　<a href="https://vrm.dev/univrm1/vrm1_tutorial/expression/">UniVRMの表情設定</a>　<a href="102_読戻し結果.json">SDK読戻し</a></p>
<p>内蔵画像は可逆PNG。色表のglTF samplerは拡大・縮小ともNEAREST（9728）、両端CLAMP_TO_EDGE（33071）。縮小時にミップ段を参照しない指定で、実行時にミップが生成されるかとは別。VRMからアプリの縮小上限、GPU上の非可逆圧縮、画質設定を固定することはできない。102の目で最大{limit}画素。2048へ自動縮小される場合、隣のコマの色を拾いうる。頭部の距離、配信の表示倍率、UVの向き、歯の白、閉眼、混合母音を実機で確認する。<a href="https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#textures">glTF画像・sampler</a></p>
<p>VRM 1.0の読込を公式に明記するのはWarudo、VMagicMirror v3.0.0以降、VNyan。各アプリで102のUV束・最近傍・元解像度が保たれるかは未確認。VSeeFaceは公式にVRM0のみ。<a href="https://docs.warudo.app/docs/tutorials/data-folder">Warudo</a>　<a href="https://malaybaku.github.io/VMagicMirror/questions/">VMagicMirror</a>　<a href="https://suvidriel.itch.io/vnyan">VNyan</a>　<a href="https://www.vseeface.icu/">VSeeFace</a></p>
<p>表が必要な場所を口と目の色が変わる画素に絞り、99の20目盛りを部位別に減らした。RGBA8展開量は99の{cost['99']['mib']:.1f}から{cost['102']['mib']:.1f} MiBへ。これは元解像度・ミップなしの計算で、実際のVRAM使用量ではない。さらに減らすなら、目の空き段や同じ色変化の画素を共有する方法を先に試す。口と目の解像度を下げる場合はωの細さ・閉じ際の線を再比較する。</p>
<h2>司令役のexec順と検査</h2><ol><li>97を開き、別execで <a href="102_vrm_test.py">102_vrm_test.py</a>。102_MCP進行.logの「確認シーンと表情登録完了」を待つ。</li><li>元の97シーンで <a href="102_shots_blender.py">102_shots_blender.py</a> をexec。標準0.01〜5 m・広範囲0.05〜1000 m各594枚、口70度15枚×4版、目85度5枚×3版、保存写真との再現照合6枚、合計1,269枚。97/99/100の正面・45度は保存済みGPU写真を再利用。途中で中断した場合は同じexecで不足枚数から再開。</li></ol>
<p>100と同じ440×440・正射影・角度・口枠・閾値。口は同じoutliers関数に実VRMから計算した口枠のCPU色を渡し、隣接は同じtemporal関数を実行する。広い深度でも同じCPU基準を使う。しきい値は細い線のすべてを拾う保証がないので3倍画像も確認する。CPUの基準は口枠{index['unique']}個の画素配列を共用。追加のGPU撮影には含まない。完了時にこのページと一覧を自動更新。ログは102_shots_blender/102_撮影.log。</p>
<details><summary>GPU検査と再現照合</summary>{''.join(issue) or '未確認'}<p>旧版の口枠の再撮影と保存版との平均RGB差　{ctrltext or '未確認'}。</p></details>
<p><a href="102_実測.json">全数値</a>　<a href="100_方式の比べ.html">100の記録</a></p><small>作業フォルダに手順・判断を保存。共通引き継ぎとグーナ受け渡しは書き込み範囲外のため未保存。</small></main></html>'''
    save(root/'102_方式の比べ.html',html)
    print('102',row102,sha[:12],flush=True)
def refresh():
    import sys,shutil,subprocess
    digest=C.sha(C.VRM)
    def current(path,key):
        return path.exists() and json.loads(path.read_text()).get(key)==digest
    for file,tag,script in [('102_口基準/102_対応.json','vrm','102_reference.py'),('102_目比較.json','vrm','102_eyes.py')]:
        if not current(root/file,tag):subprocess.run([sys.executable,'-B',str(root/script)],cwd=root,check=True,timeout=160)
    if not current(root/'102_読戻し結果.json','sha256'):
        node=shutil.which('node')
        if not node:
            installs=list((Path.home()/'.nvm/versions/node').glob('v*/bin/node'))
            if not installs:raise FileNotFoundError('既設のNodeがありません')
            node=str(max(installs,key=lambda p:tuple(map(int,p.parents[1].name[1:].split('.')))))
        subprocess.run([node,str(root/'102_読戻し.mjs')],cwd=root,check=True,timeout=90)
if __name__=='__main__':
    refresh();main()

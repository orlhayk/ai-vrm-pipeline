"""GPU完了後は同じファイルを更新。CPUだけの実行はGPU件数を未確認と記録する。"""
from importlib import import_module
from pathlib import Path
from html import escape
from collections import defaultdict
import json
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import binary_dilation
C=import_module('101_common');S=import_module('101_suite');Q=import_module('99_check');H=import_module('100_check')
root=C.ROOT
def save(path,data):
    tmp=path.with_name('101_pending_'+path.name);tmp.write_text(data);tmp.replace(path)
def sheet(refs,dest):
    w,h=282,210
    poses=[(k,p) for k in ('happy','angry','smile','ih') for p in (25,50,75)]+[('aa',0),('aa',100)]
    pic=Image.new('RGB',(w*8+24,(h+26)*len(poses)), '#fffaf5');pen=ImageDraw.Draw(pic)
    for i,(k,p) in enumerate(poses):
        for j,a in enumerate((0,45)):
            for n,(label,folder) in enumerate(refs):
                x=w*(j*4+n)+j*24;y=i*(h+26);pen.text((x+4,y+2),f'{label}　{H.names[k]} {p}%　{a}°',font=H.font,fill='#392c28')
                roi=Q.mouth(Q.pixels(Q.photo(folder,k,a,p)),a)
                pic.paste(Image.fromarray(roi.astype('B')).resize((w,h),Image.Resampling.NEAREST),(x,y+26))
    pic.save(dest,quality=95,subsampling=0)
def causality(folder,old):
    rows=[]
    for k in ('happy','angry'):
        for a in (0,45):
            def roi(f):return Q.mouth(Q.pixels(f),a)
            historical=roi(Q.photo(old,k,a,50))
            for clip in ('標準','広範囲'):
                fs={v:Q.photo(folder/'100原因'/clip,k+'_'+v,a,50) for v in ('all','no_future','no_past','no_peers','winner_only','stage_only','narrow')}
                if not all(f.exists() for v,f in fs.items() if v!='narrow' or clip=='標準'):continue
                one=roi(fs['winner_only']);band=binary_dilation(H.mask(one)|H.mask(historical),iterations=5)
                def hair(im):return band&((one[:,:,1]-im[:,:,1])>=11)
                full=roi(fs['all']);base=hair(full);prior=hair(historical)
                union=int((base|prior).sum());rep=round(float((base&prior).sum()/union),3) if union else None
                counts={v:int((hair(roi(f))&base).sum()) for v,f in fs.items() if f.is_file()}
                n=int(base.sum());frac=lambda v:counts[v]/n if n else 0
                verdict='判定保留'
                if clip=='標準' and rep is not None and rep>=.75 and n>=3:
                    if frac('no_future')<=.1 and frac('no_past')>=.75:verdict='先の段の関与を支持'
                    elif frac('no_past')<=.1 and frac('no_future')>=.75:verdict='過去の段の関与を支持'
                    elif frac('no_peers')<=.1 and frac('no_future')>=.75:verdict='同段の別コマの関与を支持'
                    elif frac('winner_only')==0:verdict='単独コマで消失・寄与は未分離'
                rows.append(dict(verdict=verdict,pose=k,angle=a,clip=clip,all=n,remaining=counts,replay_iou=rep if clip=='標準' else None,
                                 standard_replay_mean_rgb=round(float(abs(full-historical).mean()),4) if clip=='標準' else None,
                                 supports_future=bool(clip=='標準' and rep is not None and rep>=.75 and n>=3 and frac('no_future')<=.1 and frac('no_past')>=.75)))
    return rows
def compare_options(folder,ref):
    scores={}
    for method in ('折畳境界','切抜'):
        results={}
        for clip in ('標準','広範囲'):
            lane=folder/method/clip
            rows=[];boundary=[]
            for k,p,w in S.ab():
                for a in (0,45):
                    f=Q.photo(lane,k,a,p)
                    if not f.exists():return None
                    r=Q.photo(ref,k,a,p)
                    if r.exists():
                        crop=Q.eyes if k=='blink' else Q.mouth
                        delta=abs(crop(Q.pixels(f),a)-crop(Q.pixels(r),a))
                        rows.append(float(delta.mean()))
                    else:boundary.append((k,p,a,f))
            transitions=[]
            for k in ('aa','happy','angry','blink'):
                for a in (0,45):
                    fs=[f for k1,p,a1,f in sorted(boundary,key=lambda e:e[1]) if (k,a)==(k1,a1)]
                    crop=Q.eyes if k=='blink' else Q.mouth
                    transitions.extend(round(float(abs(crop(Q.pixels(x),a)-crop(Q.pixels(y),a)).mean()),3) for x,y in zip(fs,fs[1:]))
            results[clip]={'元97との平均RGB差':round(float(np.mean(rows)),4),'基準枚数':len(rows),'境界での最大隣接RGB差':max(transitions,default=None)}
        scores[method]=results
    return scores
def gpu_comparison_sheet(folder,dest):
    # 上から、通常の切替と、外部が二つの段を強制補間した故障注入。
    cases=[('happy',50,0),('angry',50,0),('aa',100,45),('blink',50,45),
           ('補間故障/aa',50,45),('補間故障/blink',50,45)]
    canvas=Image.new('RGB',(4*332,len(cases)*172),'#fffaf5');pen=ImageDraw.Draw(canvas)
    for i,(key,p,a) in enumerate(cases):
        for j,(method,clip) in enumerate((m,c) for c in ('標準','広範囲') for m in ('折畳境界','切抜')):
            if '/' in key:
                test,k=key.split('/');f=folder/method/test/clip/f'{k}_{a}_{p}.png'
            else:k=key;f=Q.photo(folder/method/clip,k,a,p)
            src=Q.pixels(f)
            crop=Q.eyes(src,a) if k=='blink' else Q.mouth(src,a)
            pic=Image.fromarray(crop.astype('B'));pic.thumbnail((326,142),Image.Resampling.NEAREST)
            if k!='blink':pic=pic.resize((188,140),Image.Resampling.NEAREST)
            x=j*332;y=i*172;pen.text((x+2,y),f'{method} {clip} {key} {p}% {a}°',font=H.font,fill='#332725')
            canvas.paste(pic,(x+(332-pic.width)//2,y+26))
    canvas.save(dest,quality=95,subsampling=0)
def method_summary(scores,metrics):
    if not scores:return 'GPUでの選定は未確認。撮影前の101_試験.vrmは、収納時に面積がゼロになる折り畳み候補。'
    wins=[]
    for clip in ('標準','広範囲'):
        a,b=[scores[k][clip] for k in ('折畳境界','切抜')]
        wins.append(len(metrics['切抜'+clip][0]['flags'])<=len(metrics[clip][0]['flags']) and b['元97との平均RGB差']+.10<a['元97との平均RGB差'] and b['境界での最大隣接RGB差']<=a['境界での最大隣接RGB差']+.10)
    return ('両方のカメラで切抜候補の平均RGB差が0.10を超えて改善し、境界の差も悪化していない。見た目の推奨は101_切抜候補.vrm。' if all(wins) else
            '見た目の比較で切抜案が両条件を上回る基準には届かず、収納時に面積がゼロになる折り畳み候補を推奨。')
def gates100():
    d,_=C.read(root/'100_試験.vrm');out={}
    for k in ('happy','angry'):
        e=d['extensions']['VRMC_vrm']['expressions']['preset'][k]
        factors={b['material']:b['targetValue'][3] for b in e['materialColorBinds']}
        rows=[]
        for n in d['nodes']:
            if not n['name'].startswith('100_口_'):continue
            _,_,s,j=n['name'].split('_')
            mi=d['meshes'][n['mesh']]['primitives'][0]['material'];m=d['materials'][mi]
            base=m['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[3]
            opacity=(base+factors.get(mi,base))/2;threshold=m.get('alphaCutoff',0)
            rows.append((int(s),int(j),m['alphaMode']=='OPAQUE' or opacity>threshold,opacity-threshold))
        out[k]=dict(future=sum(s>20 for s,j,v,d in rows),future_on=sum(s>20 and v for s,j,v,d in rows),
                    past_on=sum(s<20 and v for s,j,v,d in rows),stage_on=[j for s,j,v,d in rows if s==20 and v],
                    future_max_alpha_minus_threshold=max(d for s,j,v,d in rows if s>20))
    return out
def main():
    cpu=root/'101_shots'
    if (cpu/'101_版.txt').read_text()!=C.sha(C.VRM):raise ValueError('CPU基準を再生成してください')
    prior=H.base('100');p99=H.base('99');base=root/'101_shots_blender'/S.version()
    refs=[('97 GPU',prior/'97'),('99 GPU',p99/'99'),('100 GPU',prior/'100')]
    frames=[Q.photo(cpu,k,a,p).name for k,p,_ in C.cases() for a in (0,45)]
    if not all((cpu/n).is_file() for n in frames):raise ValueError('CPU基準が不足')
    metrics={}
    for prefix,lane,reference,model in [('',base,cpu,C.VRM),('切抜',base/'切抜全域',root/'101_切抜CPU',root/'101_切抜候補.vrm')]:
        for clip in ('標準','広範囲'):
            f=lane/clip
            if not all((f/n).is_file() for n in frames):continue
            if (reference/'101_版.txt').read_text()!=C.sha(model):raise ValueError('CPU基準の版不一致')
            qc=Q.check(f,reference);tc=Q.temporal(f)
            if qc['frames']!=594 or tc['intervals']!=520:raise ValueError('検査の分母が異なります')
            metrics[prefix+clip]=[qc,tc]
    diagnoses=causality(base,prior/'100');scores=compare_options(base,prior/'97')
    doc,_=C.read(C.VRM);extra=doc['asset']['extras'];storage=extra['storage101'];check=json.loads((root/'101_読戻し結果.txt').read_text())
    altcheck=json.loads((root/'101_切抜読戻し結果.txt').read_text())
    if check.get('sha256')!=C.sha(C.VRM) or altcheck.get('sha256')!=C.sha(root/'101_切抜候補.vrm'):
        raise ValueError('101_照合.pyで現在のVRMを読み戻してください')
    shapes={}
    for k,p in [('aa',0),('aa',100),('happy',50),('angry',50)]:
        for a in (0,45):
            get=lambda folder:Q.mouth(Q.pixels(Q.photo(folder,k,a,p)),a)
            shapes[f'{k}/{p}/{a}']=H.compare(get(root/'100_shots'),get(cpu))
    old=json.loads((root/'100_実測.json').read_text())
    # ハッシュ固定の撮影候補と納品名を分け、採用を変えても写真や再開位置を失わない。
    import os,shutil
    done=all((base/f).is_file() for phase,jobs in S.tasks() for _,_,shots in jobs for f,_,_ in shots)
    if not done:scores=None
    selection=method_summary(scores,metrics)
    pick=(root/'101_切抜候補.vrm') if scores and selection.startswith('両方') else C.VRM
    shots=base if pick==C.VRM else base/'切抜全域'
    target='GPU' if '標準' in metrics else 'CPU暫定'
    primary=shots/'標準' if '標準' in metrics else cpu
    gallery=f'101_口の寄り_{target}.jpg';sheet(refs+[('101 '+target,primary)],root/gallery)
    if '広範囲' in metrics:sheet(refs+[('101 GPU広範囲',shots/'広範囲')],root/'101_口の寄り_広範囲.jpg')
    output=C.OUTPUT
    if not output.is_file() or C.sha(pick)!=C.sha(output):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory(dir=root,prefix='101_納品_') as folder:
            tmp=Path(folder)/output.name
            try:os.link(pick,tmp)
            except OSError:shutil.copyfile(pick,tmp)
            tmp.replace(output)
    cost={k:H.model(k) for k in ('99','100','101')}
    depth=[[z,*[round(C.depth_mm(n,1000,z,b),6) for n in (.1,.05) for b in (24,16)]] for z in (.5,1,2,3)]
    gates=gates100()
    state={'納品元':pick.name,'GPU撮影完了':done,'100材質50%':gates,'GPU':metrics,'100原因':diagnoses,'同条件2候補':scores,'形の照合100CPU対101CPU':shapes,'SDK実測':check,'切抜SDK実測':altcheck,'収納':storage,'透視1目盛mm':depth,'モデル':cost,'撮影版':base.name}
    save(root/'101_実測.json',json.dumps(state,ensure_ascii=False,indent=2))
    def count(x):return f"{len(x['flags'])} / {x.get('frames',x.get('intervals'))}"
    rows=''.join('<tr><th>'+v+' GPU</th>'+''.join('<td>'+count(old[v+'GPU'+k])+'</td>' for k in ('口','隣接'))+'</tr>' for v in ('99','100'))
    for clip in ('標準','広範囲','切抜標準','切抜広範囲'):
        rows+='<tr><th>101 GPU '+clip+'</th>'+''.join('<td>'+x+'</td>' for x in ([count(t) for t in metrics[clip]] if clip in metrics else ['未確認','未確認']))+'</tr>'
    def table(rows):return ''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in row)+'</tr>' for row in rows)
    cause=table([[r['pose'],r['angle'],r['clip'],r['all'],r['remaining']['no_future'],r['remaining']['no_past'],r['remaining']['no_peers'],r['remaining']['stage_only'],r['remaining'].get('narrow','—'),r['replay_iou'],r['verdict']] for r in diagnoses])
    if scores:gpu_comparison_sheet(base,root/'101_収納比較_GPU.jpg')
    abtable=table([[k,clip,r['元97との平均RGB差'],r['境界での最大隣接RGB差']] for k,clips in (scores or {}).items() for clip,r in clips.items()])
    counts=extra['selection101'];nc=sum(len(s['cards']) for s in counts['mouth']);ne=[len(r) for r in counts['eyes'].values()]
    size=table([[v,c['meshes'],c['tri'],c['images'],c['morphs'],f"{c['mb']:.2f}",f"{c['mib']:.1f}"] for v,c in cost.items()])
    def link(path,label):return f'<a href="{path}">{label}</a>'
    folder=base.relative_to(root)
    proof='　'.join(link(folder/'100原因'/'標準'/f'happy_{v}_0_050p00.png',v) for v in ('all','no_future','no_past','no_peers','winner_only','narrow')) if diagnoses else ''
    ablinks='　'.join(link(folder/m/'補間故障'/'広範囲'/'aa_45_50.png',m+'・強制補間50%') for m in ('折畳境界','切抜')) if scores else ''
    if scores:ablinks+='　'+link('101_収納比較_GPU.jpg','切り抜きと折り畳みを同じGPU条件で比較')
    text=f'''<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>候補6｜101 口と目の収納試験</title>
<style>body{{max-width:960px;margin:2em auto;padding:0 1.2em;font:16px/1.7 system-ui;color:#302923;background:#fffcf7}}h1{{font-size:1.7em}}h2{{font-size:1.2em;margin:1.6em 0 .4em}}p{{margin:.5em 0}}table{{border-collapse:collapse;display:block;overflow:auto}}td,th{{text-align:left;padding:.25em .8em;border-bottom:1px solid #dccfc4;white-space:nowrap}}img{{width:100%;height:auto}}a{{color:#89472a}}code{{overflow-wrap:anywhere}}</style><main>
<h1>口と左右の目を、描く瞬間に各1枚へ</h1>
<p><b>100で通った斜めの口の位置を使い、ほかの絵はまとめて頭の中へ収納した。</b> {selection} 追加費用0円。</p>
<p>途中の表情を出すには配信側で入力を段に変換する。VRMだけを読むアプリで確かめられるのは単一プリセットの中立・完成の切替まで。複数の標準プリセットを直接重ねた場合、1枚保証は外れる。配信アプリ未定のため本番方式は未決。 <a href="101_試験.vrm">101 試験VRM</a>（現在の中身は {pick.name}）　<a href="101_折畳候補.vrm">折り畳み候補</a>　<a href="101_切抜候補.vrm">切り抜き候補</a></p>
<h2>GPUの破れと45度の口</h2><table><tr><th>方式</th><th>口の色候補 / 写真</th><th>隣接差候補 / 区間</th></tr>{rows}</table>
<p>100の検査関数・しきい値をそのまま使用。13表情の5ポイント刻みと同時入力24組を正面・45度で撮る。隣接には意図した絵替わりも含む。拡大は各口94×70画素を縦横とも3倍。一覧の101は {pick.name} の <b>{target}</b>。広範囲の同条件比較と境界の採点を終えたら、推奨候補を101_試験.vrmへ自動反映する。100 CPUに対する101折り畳み CPUの45度の口色は「あ」0・100%とも重なり率{shapes["aa/0/45"]["iou"]:.3f}・{shapes["aa/100/45"]["iou"]:.3f}、中心差{shapes["aa/100/45"]["center"]:.2f}画素。</p>
<a href="{gallery}"><img src="{gallery}" alt="正面・45度、4版、14条件の口を3倍で比較"></a>
<h2>100の細い線を、98の模様と切り分ける</h2>
<p>98の喜50%正面は全て504画素、単色515、先の段を外すと0、過去の段を外すと497、狭い深度で17。45度も333→0。先の段と深度範囲の関与を示す。100の喜・怒50%は段20で、コマ5がにっこり、コマ1が「い」。100の材質束を実ファイルから計算すると、先の212枚は喜・怒とも表示0枚。最も近い先の段も閾値0.5を0.0055125下回る。過去の段は喜{gates['happy']['past_on']}枚・怒{gates['angry']['past_on']}枚、現段は喜{gates['happy']['stage_on']}・怒{gates['angry']['stage_on']}が描画対象。98と同じ原因と決める根拠はまだない。下表で実際のGPU結果と照合する。{('下表参照。' if cause else '100の毛状の線も同じ原因かは未確認。')}</p>
<table><tr><th>表情</th><th>度</th><th>範囲</th><th>全て</th><th>先なし</th><th>過去なし</th><th>同段の別絵なし</th><th>同段のみ</th><th>深度を狭く</th><th>再現IoU</th><th>判断</th></tr>{cause}</table>
<p>単独の当該コマを基準に、口線の近傍5画素で緑成分が11以上暗くなる画素を検出。各試験で元の異常領域に残った画素数を示す。標準カメラの全コマで保存100の異常領域を再現（IoU≧0.75）し、先の段を外して9割以上消え、過去を外して75%以上残る場合に先の段の関与を支持する。{proof}</p>
<h2>収納方法と境界</h2>
<p>口は33段・{nc}枚、目は片側{ne[0]}枚。写す前に各部位の所有者を1枚に決め、前後の段を同じフレームで切り替える。全表情の端点と登録済みの母音混合を基に、口は総量に近い段、その段で6母音・にっこり方向（5母音＋にっこり）の距離が最小の絵を選ぶ。同点は表の先頭。目は優勢な表情を使う。眉は連続。新しい境界や、任意混合の絵が97と同じかは別の確認項目。</p>
<p>1本の標準VRM表情では形キーの位置は入力の一次式。0と1の両端で肌の奥にある頂点を、途中だけ手前へ出すことはできない。isBinaryの切替点も1つ。101はアプリが各フレームの入力を集め、描画前にカスタム表情を0か1で設定する。途中の0.3は段選びにだけ使う。切替の前後に肌を半分横切る姿勢を描くことはない。<a href="https://github.com/vrm-c/vrm-specification/blob/master/specification/VRMC_vrm-1.0/expressions.md">VRMの表情仕様</a></p>
<p>折り畳みは待機中の全頂点を頭内の同一点へ移す。収納点から頭の最寄り三角形まで{storage['nearest_skin_mm']:.2f} mm。座標軸6方向の表面交差は各1回。切抜候補は形を保ったまま同じ点の周囲に収納し、表面まで最低{storage['spread_clearance_mm']:.2f} mmの余裕。口線の周囲2画素と囲まれた歯・舌を残すアルファマスクを使用。目は両案とも既存の外形マスク。収納した折り畳み面は描画面積もゼロになる。</p>
<table><tr><th>方法</th><th>範囲</th><th>97との平均RGB差</th><th>境界の最大隣接差</th></tr>{abtable}</table>
<p>GPUで候補同士の同じ絵を撮り、97がある表情端点・中間の口（blinkは目）、境界の直前・境界・直後を比べる。基準との差の改善が両カメラで0.10超、境界の悪化が0.10以下で、口の破れ候補も増えない場合は切抜を推す。別撮りで、外部が2枚を強制補間してしまった場合の口・目も記録する。{ablinks}</p>
<h2>深度1目盛り（mm）</h2><table><tr><th>距離 m</th><th>近0.1 / 24bit</th><th>近0.1 / 16bit</th><th>近0.05 / 24bit</th><th>近0.05 / 16bit</th></tr>{table(depth)}</table>
<p>透視、遠方1000 m、通常の固定小数点深度を仮定。zから次の目盛りまでの距離を計算した。正射影は距離によらず一定。100と同じ0.01〜5 mの24bitでは0.000297 mm、追加の0.05〜1000 mでは24bitで0.059602 mm、16bitで15.2585 mm。収納点の65.79 mmは後者の約4.3目盛り。出番の面と肌の間隔とは別の値。浮動小数点・逆Z・実機の形式は未確認。<a href="https://developer.nvidia.com/blog/visualizing-depth-precision/">深度と投影の関係（NVIDIA）</a></p>
<h2>配信側の条件と手間</h2><table><tr><th>版</th><th>部品</th><th>三角形</th><th>絵</th><th>モーフ</th><th>VRM MB</th><th>絵 RGBA8 MiB</th></tr>{size}</table>
<p>99は肌のUVを動かすため45度の口が変わった。100は承認された位置を保つが、遠い段も残る。101は位置を維持し、専用の段選択が必要。既設three-vrmで境界・混合を含む{check['conditions']:,}条件を読み戻し、各部位1枚、モーフ値の最大誤差{check['maxError']}。これは形の検査。各配信アプリでの変換の組込み、カメラの深度、実機fps・メモリは未確認。体・服・髪の追加後は頭への追従、髪との前後関係、カメラ距離も要確認。</p>
<p>公式資料でVRM 1.0の読込を確認したのは Warudo、VMagicMirror（v3.0.0以降）、VNyan。VSeeFaceの公式対応はVRM0。101の段変換を各アプリで組めるかは未確認。 <a href="https://docs.warudo.app/docs/tutorials/data-folder">Warudo</a>　<a href="https://malaybaku.github.io/VMagicMirror/questions/">VMagicMirror</a>　<a href="https://suvidriel.itch.io/vnyan">VNyan</a>　<a href="https://www.vseeface.icu/">VSeeFace</a></p>
<p>独自three-vrm側は <a href="101_表情選択.mjs">create101Controller</a> に vrm と gltf.parser.json.asset.extras.selection101 を渡し、返された関数へ毎フレームの全入力を1回渡す。SDK実例は <a href="101_読戻し.mjs">読戻し台本</a>。後段の別のトラッカーが同じ標準表情を再設定する構成では保証外。普通のVRM読込だけで使いたい場合、99の単面UV方式または絵の切替を減らした連続モーフ設計が別候補。</p>
<h2>司令役の実行順</h2><ol><li>97を開いた後、別execで <a href="101_vrm_test.py">101_vrm_test.py</a>。101_MCP進行.log の「確認シーンと表情登録完了」を確認。新規骨への登録中だけプレビュー再計算をまとめる。100は266.4秒、101の実機所要時間はログで確認。</li><li>元97のシーンで <a href="101_shots_blender.py">101_shots_blender.py</a> をexec。全2,924枚。うち各案594枚×2深度、残りは原因・切替の比較。予約・再開に対応。撮影・集計の完了は101_shots_blender/101_撮影.log。完了時にこのページと3倍一覧を更新する。</li></ol>
<p><a href="101_実測.json">全数値</a>　<a href="101_読戻し結果.txt">SDKの結果</a>　<a href="100_方式の比べ.html">以前の比較</a></p><small>この作業フォルダに実行手順・判断・未収集範囲を保存。共通引き継ぎ台帳・グーナ受け渡しは書き込み範囲外のため未保存。</small></main></html>'''
    save(root/'101_方式の比べ.html',text.replace('6母音・にっこり方向（5母音＋にっこり）','6方向（5母音＋にっこり）'))
    print('101 GPU',Q.summary({k+x:y for k,v in metrics.items() for x,y in zip(('口','隣接'),v)}) if metrics else '未確認',flush=True)
if __name__=='__main__':main()

"""Write the local review page after all eight meshes have been rendered."""
import json
from html import escape
from pathlib import Path

out = Path(__file__).resolve().parents[1] / "out/33_粘土_体と頭"
metrics = json.loads((out / "計測.json").read_text())
assert len(metrics) == 8 and len(list((out / "tripo").glob("*.glb"))) == 8
figures = [
    ("体4候補　灰色6方向", "01_体4候補_灰色6方向.jpg"),
    ("頭4候補　灰色6方向", "02_頭4候補_灰色6方向.jpg"),
    ("入力との輪郭比較", "03_入力の絵との重ね.jpg"),
    ("体と頭の仮重ね", "04_仮の重ね_体と頭.jpg"),
    ("計測表", "05_数字の表.jpg"),
]
sections = "".join(
    f'<section><h2>{escape(title)}</h2><a href="{file}"><img src="{file}" alt="{escape(title)}"></a></section>'
    for title, file in figures
)
with (out / "結果.html").open("x") as f:
    f.write(f"""<!doctype html>
<html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>候補1の体と頭　Tripo形状比較</title>
<style>
body{{font:17px system-ui,sans-serif;color:#262626;background:#fafafa;max-width:1260px;margin:auto;padding:28px}}
img{{display:block;width:100%;border-radius:6px}} section{{margin:32px 0}} a{{color:#234c83}} li{{margin:.3em 0}}
</style>
<h1>候補1の体と頭　Tripo形状比較</h1>
<p>体4件・髪なしの頭4件。各コマ1,000×1,000 px、同じ照明と灰色で描画。</p>
<p>消費は200クレジット。体 22,175 → 22,075、頭 22,075 → 21,975。v2累計は1,350 → 1,550／3,000。</p>
{sections}
<h2>見えた形</h2>
<ul>
<li>体は全候補でTポーズ。側面では胸の輪郭にふくらみが残り、正面では足指の分かれ目が見える。左右の手の5本が完全に分離しているかは未確認。</li>
<li>頭1と頭2は眼球状の面が見え、頭3は横から隙間が見える。頭4は両目の位置が開口。頭2の後頭部に小さな四角い凹凸が見える。該当箇所を独立したごみ部品と確認できず、除去版は未作成。</li>
<li>見比べた6方向で大きな板・箱は見えない。添付のGLBの面数は三角面で集計。胸のmmは身長1,600 mmと仮定した換算。</li>
<li>仮重ねは正面と横の画像で首の中心と幅をそろえたもの。体1＋頭1、体2＋頭2、体4＋頭1を掲載した。</li>
</ul>
<h2>生成と保存の証拠</h2>
<p><a href="tripo/体_生成直前.png">体を押す直前</a> / <a href="tripo/頭_確定直前.png">頭を押す直前</a> / <a href="tripo/体_後_頭_前_残高.png">体の後・頭の前の残高</a> / <a href="tripo/全件完了_残高.png">全件完了後の残高</a></p>
<p>生成直前の非公開を各回で確認。生成後の各モデルのプライバシー状態は画面で確認できなかった。最初の22,175は画面文字で取得。</p>
<p><a href="計測.json">数値データ</a> / <a href="tripo/書き出し.tsv">TripoカードとGLBの対応表</a></p>
</html>""")

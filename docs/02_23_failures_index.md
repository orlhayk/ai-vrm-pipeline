# 全23件の不具合インデックスと解決スクリプト対応表（23 Failures & Code Map）

1体目（77時間・3,085クレジット）から2体目（82分・500クレジット・検品赤0黄0）へ至る過程で遭遇し、コードで解決した**全23件の不具合と対応ファイル**の早見表です。

| # | 領域 | 起きた現象（概要） | 解決アプローチ | 対応スクリプト（本リポジトリ内） |
|---:|---|---|---|---|
| 01 | 入力絵 | 背景のわずかな非白画素で板・箱ゴミが生成される | RGB純白しきい値監査と余白正規化 | `experiments/codex_trials/16_background_audit.py` |
| 02 | 造形 | 全身一括生成で顔・指・服の裏が同時に破綻 | 8部品分割（素体・髪・上着・下衣・靴下・左右靴・顔部品） | `pipeline_stages/01_tripo_parts/` |
| 03 | 首接合 | 頭と体の別生成で首径差15mm・首骨46.9度折れ | 下着素体で頭〜体幹を一体生成し首切断を廃止 | `core/ryousan_lib.py` |
| 04 | 眼窩 | 目のくぼみに深さ22mmの穴が開き影が落ちる | 境界ループ閉鎖＋biharmonic曲面補間＋`nodark()` | `pipeline_stages/02_projection_paint/76_eye_socket_fill.py` |
| 05 | 口穴 | 口中央に奥行き4cmの黒い縦スリットが開く | 口内スリット閉鎖＋5帯プレート方式への移行 | `pipeline_stages/05_vrm_and_expressions/10_slit.py` |
| 06 | 色塗り | AI自動テクスチャで目の位置ズレ・部品境界の黒滲み | 元イラストからの正投影貼り＋2段照明補正 | `pipeline_stages/02_projection_paint/72_face_paste_front.py` |
| 07 | 髪色 | 4方向投影の継ぎ目で彩度落ちと黒隙間が発生 | 4方向ブレンド重み制御＋艶ハイライト付加 | `pipeline_stages/02_projection_paint/73_hair_paste_4views.py` |
| 08 | 輪郭線 | アニメ調の立体感が出ずのっぺり見える | Solidify背面法アウトライン＋AO 2段影 | `pipeline_stages/02_projection_paint/77_outline_and_form_shadow.py` |
| 09 | フード | パーカーのフード先端が尖りすぎる（70.5mm） | Fable×Astra競作による丸み補正（35.3mm） | `experiments/astra/root/78_astra_hood.py` |
| 10 | 袖口 | 袖の内側が空洞で腕を上げると裏が透ける | 袖口内壁メッシュ生成と黒塗り遮蔽 | `experiments/fable_mcp/root/70_blouse_cuff_inside.py` |
| 11 | 手指 | 初期素体の指が癒着・太さ不均一 | 手単体再生成＋手首境界スムーズ接合 | `experiments/astra/root/82_astra_hand.py` |
| 12 | 表情 | 頂点モーフだけではアニメ特有の笑顔・閉じ目が崩れる | 5帯フェイスアトラス＋シェイプキー切替方式 | `core/face_atlas.py`, `core/step05_face.py` |
| 13 | 口開閉 | 「あ」で口を開けたとき横から見ると平面に見える | 口内奥行き1.5mmクランプ立体化 | `experiments/fable_mcp/110_mouth/` |
| 14 | 鼻筋 | 正面と斜めで鼻のハイライト・影が割れる | 法線と頂点色の局所スムーズ補正 | `experiments/fable_mcp/107_nose/` |
| 15 | 骨入れ | 固定テンプレ骨を入れると身長・肩幅・股高がズレる | メッシュ実測（股高・手首X・頭高）からの55本自動生成 | `core/auto_rig_vrm.py` |
| 16 | 貫通 | 走る・座ると服の下から素体の肌が突き抜ける | 隠れ素体面の自動判定削除 `remove_covered()` | `core/ryousan_lib.py`, `core/auto_rig_vrm.py` |
| 17 | 肩変形 | 腕を下ろすと脇と袖が潰れる | 肩関節回転中心の脇上配置（`x=0.138`）とウェイト平滑化 | `core/auto_rig_vrm.py` |
| 18 | 揺れ物 | 髪・スカート・リボンが硬直、または脚を貫通する | 16列SpringBone自動構築＋球/カプセル当たり判定 | `pipeline_stages/04_springbone/`, `core/auto_rig_vrm.py` |
| 19 | 前揺れ | パーカー前裾・紐が走ると腹部にめり込む | 前揺れ専用チェーンと胸部・腹部コライダー調整 | `pipeline_stages/05_vrm_and_expressions/13_mae_yure.py` |
| 20 | 材質 | Blender上で綺麗でもVRM書き出し後に白飛び・黒落ちする | 全材質の `VRMC_materials_mtoon` 1.0 フラット統一 | `pipeline_stages/05_vrm_and_expressions/01_flat_mtoon.py` |
| 21 | 表情不足 | 感情5種だけでは配信ソフトで母音リップシンクや片目ウインクが動かない | 標準18表情（感情5＋母音5＋まばたき3＋視線4＋neutral）一括実装 | `pipeline_stages/05_vrm_and_expressions/14_expr_more.py` |
| 22 | 怒り眉 | 「怒り」表情で眉の角度が足りず感情が伝わらない | 左右眉プレートの30度傾斜シェイプキー実装 | `pipeline_stages/05_vrm_and_expressions/14_expr_more.py` |
| 23 | 前髪透け眉 | 前髪で眉が隠れて表情が死ぬ／常時Zテスト無効だと後頭部から眉が透ける | カメラ視線と頭正面ベクトルの内積（`dot < -0.25`）による正面限定透過眉 | `viewer/game_motion_studio.html` |

---

> **全23件の「なぜ起きたか・何ミリ直したか・画像での見分け方」完全事典**
> コードだけでは分からない視覚的な判断基準と49枚の検証画像は、noteの完全解説バイブル（第8章：全23件の修正ログ完全解剖事典）に収録しています：
>**[note 完全解説バイブルを読む（無料パート約1万字公開中）](https://note.com/ai_arai_ally/n/n98fe2716677a)**

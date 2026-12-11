# AI VRM 1.0 Mass-Production Pipeline & Multi-AI R&D Archive
**77時間・2体破棄の泥沼から「2体目82分・VRM 1.0機械検品 赤ゼロ」へ至った全スクリプト＆357コミット実験録**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![VRM: 1.0](https://img.shields.io/badge/VRM-1.0%20Compliant-ff69b4.svg)](https://github.com/vrm-c/vrm-specification)
[![Blender: 4.x Python](https://img.shields.io/badge/Blender-Python%20Automation-orange.svg)](./core/)
[![Article: 47,000-Char Free Postmortem](https://img.shields.io/badge/note-4.7万字%20全文無料バイブル-41c9b4.svg)](https://note.com/ai_arai_ally/n/n98fe2716677a)

![Hero Banner](./assets/hero_3lines_run_face.png)

> **「AIだけで3Dキャラが作れる」のはもう当たり前。本当に難しいのは、首が折れず・肌が服を突き抜けず・18表情と髪揺れが破綻しない『本当に使えるVRM 1.0モデル』に仕上げることでした。**

このリポジトリは、3Dモデリング未経験からマルチAI（Astra / Fable / Codex × Blender × Tripo）だけで商用・配信・ゲーム投入レベルの **VRM 1.0 フルスペックモデル（55本ボーン・標準18表情・SpringBone揺れ物・MToon 1.0）** を完成させるまでの **全実験コード（`experiments/`）** と、そこから抽出した **2体目82分・検品赤ゼロの汎用コア（`core/`・`viewer/`）** を丸ごと公開するオープンソース・アーカイブです。

1回目の挑戦ならではの泥臭い試行錯誤も、[Charakuru（きゃらくる）](https://github.com/nanocle/Charakuru)をはじめとする素晴らしい先行ツールの研究から学んで独自に自動化へ昇華した部分も、未来への投資としてすべてオープンにしています。ぜひあなたの3Dキャラ制作に役立て、X（旧Twitter）や記事でシェアしていただけたら嬉しいです！

---

## 必読：コードの裏にある「23の失敗解剖」と「即戦力キット」

コード単体では伝わらない **「なぜ2体丸ごと捨てることになったのか」「どこを何ミリ直すと急にプロっぽい3Dになるのか」** の全判断基準（画像49枚・約4.7万字）は note で**全文無料公開**しています。さらに、AIエージェント（Claude Code / Codex / Cursor 等）にそのまま読ませて一発再現できる **マスターコンテキスト（`CLAUDE.md` / `AGENTS.md` / 専用 `SKILL.md`）＆全部入りキットZIP・検証済みパーツ素材** はメンバーシップ（裏部屋）で配布しています：

| コンテンツ | 内容 | リンク |
|---|---|---|
| **① 無料前編ストーリー** | AIだけで3Dキャラを作ろうとして2体捨てた話（全体像と失敗のリアル） | **[noteで無料前編を読む](https://note.com/ai_arai_ally/n/n131e8cbb51e7)** |
| **② 完全解説バイブル（約4.7万字・図版49枚）** | 初期メッシュ7大隠れ不良・全23件のミリ単位失敗解剖事典・5帯アニメ顔設計・2体目82分の全記録（**全文無料公開**） | **[noteで完全解説バイブルを読む](https://note.com/ai_arai_ally/n/n98fe2716677a)** |
| **③ 裏部屋｜副業キット置き場（Discord）** | **AIにそのまま渡すマスターコンテキスト（`CLAUDE.md` / `AGENTS.md` / `SKILL.md`）一式**・全部入り起動キットZIP・検証済み3Dパーツ素材配布・最新実験の生ログ＆質問部屋（月額980円） | **[noteメンバーシップ（裏部屋）を見る](https://note.com/ai_arai_ally/membership/join)** |

---

## 実測ベンチマーク（1体目 vs 2体目 量産実証）

![77h to 82min Time Breakdown](./assets/time_breakdown_77h_to_82m.png)

| 指標 | 1体目（試行錯誤3周・計357コミット） | 2体目（本リポジトリ `core/` で量産実証） |
|---|---|---|
| **総制作時間** | 約 **77時間**（うち2体破棄・手戻り） | **82分**（約56倍高速化） |
| **3D生成消費クレジット** | 累計 **3,085 cr**（完成体残存 700 cr） | **500 cr** |
| **VRM規格 / ボーン数** | VRM 1.0 / 人型 **55本**（指30本・目ボーン含） | VRM 1.0 / 人型 **55本**（メッシュ実測自動配置） |
| **表情数（VRMC_vrm）** | 標準 **18表情**（感情5・母音5・まばたき3・視線4・neutral） | 標準 **18表情**（5帯アトラス自動生成） |
| **揺れ物（SpringBone）** | 62列 174節 / 当たり判定 56個 | 16列 44節 / 当たり判定 4個（貫通ゼロ） |
| **`vrm_kenpin.py` 機械検品** | **赤（致命エラー） 0件** | **赤 0件 ・ 黄（警告） 0件** |

---

## すぐ試せる3つの目玉ツール（Quickstart）

### 1. Blender不要！1秒でVRM 1.0の欠陥を赤・黄で出す `core/vrm_kenpin.py`
Python標準ライブラリだけで `.vrm` バイナリを解析し、必須ボーン15本・標準表情18種（中身が空の表情も検知）・SpringBone・MToon材質・三角面数・ライセンスメタデータの抜け漏れを自動検品します（CI組み込み対応・赤0なら `exit 0`）。

```bash
python3 core/vrm_kenpin.py path/to/your_avatar.vrm
# JSON出力で自動化パイプラインに繋ぐ場合:
python3 core/vrm_kenpin.py path/to/your_avatar.vrm --json
```

### 2. ドロップするだけで10種のゲームモーション＆透過眉を試せる `viewer/game_motion_studio.html`
![WebGL Running Studio](./assets/webgl_running_studio.jpg)

サーバー構築やビルド不要（単一HTML＋CDN `@pixiv/three-vrm`）。手持ちの `.vrm` ファイルをブラウザ画面にドラッグ＆ドロップするだけで、**戦闘待機・歩行・ダッシュ・ジャンプ・3連コンボ攻撃・魔法詠唱・WASDプレイアブル操作モード** と **カメラ内積による正面限定・前髪ごし透過眉（修正23番）** をその場でテストできます。

```bash
# ローカルHTTPサーバーで開くだけ（そのまま .vrm を画面へドロップ！）
python3 -m http.server 8000
# ブラウザで http://localhost:8000/viewer/game_motion_studio.html を開く
```

### 3. メッシュ実測から55本ボーン・隠れ素体削除・揺れ物・MToonを自動化する `core/`
- [`core/ryousan_lib.py`](./core/ryousan_lib.py)：GLB/FBX部品取込、正投影6〜9方向自動撮影（`render_views`）、受領当日メッシュ数値検品（`mesh_stats`）、眼窩72辺穴埋め＆biharmonic曲面平滑化、服の下の隠れ素体自動削除（`remove_covered`）。
- [`core/face_atlas.py`](./core/face_atlas.py) & [`core/step05_face.py`](./core/step05_face.py)：頂点モーフで崩れないアニメ顔のための「5帯フェイスアトラス＋18表情シェイプキー」自動構築。
- [`core/auto_rig_vrm.py`](./core/auto_rig_vrm.py)：キャラクターのメッシュ寸法（股高・手首X・頭高・足先）を実測して55本の人型ボーンを自動生成し、ウェイト転送・SpringBone＋コライダー設定・MToon 1.0統一・VRM 1.0書き出しまでを一括実行。

---

## リポジトリ構成（Repository Structure）

```text
.
├── core/                         # 【汎用コア】2体目82分を達成したキャラ非依存の量産エンジン
│   ├── vrm_kenpin.py             # Blender不要のVRM 1.0機械検品CLI（赤/黄判定・--json対応）
│   ├── ryousan_lib.py            # Blender汎用部品組立・6方向撮影・穴埋め・隠れ素体削除ライブラリ
│   ├── face_atlas.py             # 5帯アニメ表情テクスチャアトラス生成
│   ├── auto_rig_vrm.py           # メッシュ実測55本ボーン・SpringBone・MToon・VRM 1.0一括出力
│   ├── step05_face.py            # 量産実証 Step 5: 顔部品分離・閉鎖・18表情構築
│   ├── step06_rig_and_vrm.py     # 量産実証 Step 6: 自動骨入れ・揺れ物・VRM書き出し
│   ├── step07_verify_vrm.py      # 量産実証 Step 7: VRM再読込による6方向＆全18表情レンダリング検証
│   └── schemas/                  # 55本ヒューマノイド基準座標＆VRM 1.0ボーン対応JSON
├── viewer/
│   └── game_motion_studio.html   # Three.js + @pixiv/three-vrm 10モーション＆WASD操作テストスタジオ
├── pipeline_stages/              # 【6工程別スクリプト】1体目完成時に整理した段階別モジュール
│   ├── 01_tripo_parts/           # 入力画像の純白正規化・部品別マルチビュー生成補助
│   ├── 02_projection_paint/      # 元絵からの正投影テクスチャ貼り・眼窩補間・背面法アウトライン
│   ├── 03_rigging/               # 人型アーマチュア構築と関節曲げ検品シート出力
│   ├── 04_springbone/            # 髪・スカート・リボンの揺れ骨と当たり判定検証
│   ├── 05_vrm_and_expressions/   # MToonフラット化・表情バインド・30度怒り眉・前揺れ調整
│   └── 06_inspection/            # Blender読み戻し視覚チェック＆vrm_kenpin
├── experiments/                  # 【実験アーカイブ】マルチAI 357コミットの生の試行錯誤コード
│   ├── astra/                    # Astra担当: 眼窩・目尻・手指接合・64段スワップ・エクスポート診断
│   ├── fable_mcp/                # Fable (Blender MCP)担当: フード丸み・袖口内壁・口奥行1.5mm・揺れ物
│   ├── codex_trials/             # Codex担当: 首継ぎ目計測・純白背景監査・服ランドマーク合わせ
│   └── COMMIT_TIMELINE_357.md    # 1体目Trial 1 → Trial 2 → Trial 3 全357コミットの実録タイムライン
└── docs/
    ├── 01_day1_6point_inspection.md    # 受領当日の6項目検査チェックリスト
    ├── 02_23_failures_index.md         # 全23件の不具合インデックスと解決スクリプト対応表
    ├── 03_ai_agent_prompt_templates.md # マルチAI分業プロンプト設計の基本型
    └── 04_prior_art_and_credits.md     # 先行研究（Charakuru / three-vrm / VRM 1.0等）への謝辞と除外方針
```

---

## English Summary

**AI VRM 1.0 Mass-Production Pipeline** is an open-source engineering archive and generalized Blender-Python toolkit for turning 2D anime character sheets + multi-view AI 3D part meshes into **production-ready VRM 1.0 avatars** (55 humanoid bones, 18 standard VRM expressions, SpringBone physics + colliders, MToon 1.0 materials, and zero-Blender CLI quality control).

- **Why we open-sourced everything (including our rough early experiments)**: Our first character took **77 hours, 3,085 credits, 2 completely discarded models, and 357 git commits** across multiple AI coding agents (`Astra`, `Fable`, `Codex`) while studying great community tools such as [nanocle/Charakuru](https://github.com/nanocle/Charakuru). By turning every failure into code, our second character went from raw parts to **0-error VRM 1.0 in 82 minutes (500 credits)**.
- **Standalone tools anyone can use today**:
  - `python3 core/vrm_kenpin.py avatar.vrm` — Instant VRM 1.0 spec, bone, expression, SpringBone, and polycount validator (zero Blender dependency).
  - `viewer/game_motion_studio.html` — Drag-and-drop any `.vrm` in your browser to test 10 RPG/action motions, WASD movement, lip-sync/emotions, and camera-angle-aware see-through anime eyebrows.
- **Deep-Dive Free Postmortem & AI Context Membership**:
  - Full 47,000-character Japanese postmortem with 49 visual comparisons (100% free): **[Read on note.com](https://note.com/ai_arai_ally/n/n98fe2716677a)** (Part 1 Story: **[Here](https://note.com/ai_arai_ally/n/n131e8cbb51e7)**)
  - Ready-to-run AI Agent Master Context (`CLAUDE.md` / `AGENTS.md` / `SKILL.md`), all-in-one starter ZIPs, verified 3D part assets & ongoing automation updates: **[Discord Lab Membership (¥980/mo)](https://note.com/ai_arai_ally/membership/join)**

---

## 宣伝・シェア歓迎（License & Sharing）

- ライセンス：**MIT License**（商用・非商用問わず自由にご利用・改変いただけます。キャラクター固有の3Dモデルや画像は同梱していません）。
- もし `vrm_kenpin.py` や `game_motion_studio.html`、実験ログが少しでも役に立ったら、**GitHub Star** や X・note・ブログでのシェアをいただけると次の実験公開の大きな励みになります！
  - noteクリエイターページ：**[アイリー（@ai_arai_ally）](https://note.com/ai_arai_ally)**

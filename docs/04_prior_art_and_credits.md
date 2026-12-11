# 先行研究・参考ツールへの謝辞（Prior Art, Ecosystem & Credits）

本リポジトリは、1回目の挑戦で右も左も分からない状態からスタートし、VRM / AI 3D コミュニティの素晴らしい先行ツール・仕様・知見を学び、実際に試したうえで構築されました。すべての先行開発者・コミュニティの皆様に深く感謝いたします。

## 先行OSS・エコシステムへの敬意と位置づけ

- **[Charakuru（きゃらくる）](https://github.com/nanocle/Charakuru)** by nanocle
  - AI生成3Dモデルからアバターを組み立てるアプローチにおいて、部品分割や頭・体の合わせ方の先行事例として大いに学びを得ました。
  - 本リポジトリでは、その知見を踏まえたうえでさらに一歩進め、**「下着素体による首切断ゼロ化」「アニメ顔5帯アトラスによる標準18表情（感情5・母音5・まばたき3・視線4）」「16列SpringBone＋コライダー自動生成」「`vrm_kenpin.py` によるVRM 1.0自動機械検品」** までをBlender Pythonで一気通貫・82分で回す実験と汎用コアを公開しています。
- **[VRM Specification (VRM 1.0 / VRMC_vrm-1.0)](https://github.com/vrm-c/vrm-specification)** by VRM Consortium
  - 人型ボーン・標準18表情プリセット・`VRMC_springBone`・`VRMC_materials_mtoon` の仕様基準。
- **[@pixiv/three-vrm](https://github.com/pixiv/three-vrm)** & **[Three.js](https://threejs.org/)**
  - `viewer/game_motion_studio.html` におけるブラウザ上でのVRM 1.0読み込み・MToon描画・SpringBone揺れ再生・表情テストに使用。
- **[VRM Add-on for Blender](https://vrm-addon-for-blender.info/)**
  - BlenderからのVRM 1.0エクスポータおよびMToon 1.0マテリアル・SpringBone拡張の構築に使用。
- **[VRoid Studio](https://vroid.com/studio)** / **VRM Sample Models**
  - VRM 1.0の標準ボーン構造・MToon設定・表情バインド仕様を学ぶリファレンスとして参照（サンプルモデル等の第三者バイナリは本リポジトリには一切含めていません）。
- **[Tripo 3D](https://www.tripo3d.ai/)**
  - マルチビュー入力からの部品別3Dメッシュ生成工程で使用。

## 権利と除外ポリシー（What Is Intentionally Excluded）
オープンソースとして誰もが安心して参照・利用できる資産にするため、以下は本リポジトリから厳格に除外しています：
1. キャラクター固有の3Dモデル・テクスチャ・中間バイナリ（`.vrm`, `.glb`, `.fbx`, `.blend`, `.npz`）
2. 第三者のサンプルモデル・動画キャプチャ・文字起こしメモ
3. ローカル環境の個人パスや認証情報

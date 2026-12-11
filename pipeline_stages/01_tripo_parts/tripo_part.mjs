// 部品を1つ、Tripo のスマートメッシュ（マルチビュー・4候補・非公開）で作って、GLB を4つ受け取る。
// 使い方: node tripo_part.mjs <部品の名前> <保存フォルダ> <台帳.tsv> 前=<絵> [左=<絵>] [右=<絵>] [背面=<絵>]
// 例:     node tripo_part.mjs 髪 /…/03_Tripo/髪 /…/記録/クレジット台帳.tsv 前=髪_正面.png 左=髪_真横.png 背面=髪_後ろ.png
// やる事: 生成の画面を開き直す → 広告を閉じる → スマートメッシュ → マルチビュー → 非公開を確かめる → 絵を名前つきの口へ
//         → 押す前の画面を撮る → 残高を読む → 生成 → 残高を読んで台帳へ1行 → 4つ完成を待つ → 1つずつ選んで書き出す。
// 止まる時: 非公開になっていない／生成の値段が100でない／絵が口に入らない／残高が減らない。
// 画面の座標は 2026-12-10 の Tripo（窓 1835×857）で確かめた物。画面が変わったら COORD を直す。
import { execFileSync } from 'node:child_process';
import { appendFileSync, mkdirSync, existsSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
const CDP = join(dirname(fileURLToPath(import.meta.url)), 'tripo_cdp.mjs');
const COORD = { smart: [238, 127], multi: [167, 188], single: [118, 188], generate: [190, 813],
  assets: [[1758, 328], [1640, 446], [1758, 446], [1640, 564]] };   // 新しく出来た4つが並ぶ場所（右の一覧の先頭4つ）
const [part, outDir, ledger, ...views] = process.argv.slice(2);
if (!part || !outDir || !ledger || !views.length) { console.error('使い方は台本の先頭を見る'); process.exit(2); }
const run = (...a) => execFileSync('node', [CDP, ...a], { encoding: 'utf8' }).trim();
const sleep = s => new Promise(r => setTimeout(r, s * 1000));
const ev = x => JSON.parse(run('eval', x));
const SINGLE = views.length === 1 && views[0].startsWith('単=');
mkdirSync(outDir, { recursive: true });
run('nav', '/ja/workspace/generate'); await sleep(6);
run('key', 'Escape'); await sleep(1);
const ad = JSON.parse(run('find', 'オファー終了まで'));
if (ad.length) { run('key', 'Escape'); await sleep(1); }
if (JSON.parse(run('find', 'オファー終了まで')).length) throw Error('広告が閉じない');
const LAB = `[...document.querySelectorAll('input[type=file]')].map(e=>(e.parentElement.innerText||'').trim().split('\\n')[0])`;
let labels = [];
for (let t = 0; t < 4 && !labels.includes('前'); t++) {   // 開いた直後は押しても効かない事があるので、効いたか確かめて押し直す
  await sleep(3);
  run('jsclick', ...COORD.smart.map(String)); await sleep(2.5);   // この2つはマウスの合図だと開いた直後に効かなかった（3回失敗）。画面の中から直接押す
  if (ev(`(document.body.innerText.match(/AI モデル\\s*\\n\\s*([^\\n]+)/)||[])[1]`) !== 'P2.0') continue;
  run('jsclick', ...(SINGLE ? COORD.single : COORD.multi).map(String)); await sleep(2.5);
  labels = ev(LAB);
  if (SINGLE && labels.includes('アップロード')) labels = ['前'];
}
if (!labels.includes('前')) throw Error('マルチビューの口が出ていない: ' + labels);
const PRIV = `(()=>{const m=document.body.innerText.match(/プライバシー\\s*\\n\\s*([^\\n]+)/);return m?m[1].trim():''})()`;
let priv = ev(PRIV);
if (priv !== '非公開') {   // 開き直すたびに「リンク限定公開」へ戻るので、毎回えらび直す
  for (let t = 0; t < 4 && priv !== '非公開'; t++) {
    const p = JSON.parse(run('find', priv))[0];
    run('click', String(p.x), String(p.y)); await sleep(2);
    if (!JSON.parse(run('find', '非公開')).some(h => h.t === '非公開')) continue;   // 箱が開いていない。押し直す
    run('clicktext', '非公開'); await sleep(2);
    priv = ev(PRIV);
  }
}
if (priv !== '非公開') throw Error('非公開になっていない: ' + priv);
if (SINGLE) { run('upload', '0', views[0].split('=')[1]); await sleep(6); if (!ev(`document.body.innerText.includes('マルチビューを生成')`)) throw Error('絵が入っていない'); }
else {
  for (const v of views) {
    const [label, file] = v.split('=');
    run('uploadlabel', label, file); await sleep(4);
  }
  const left = ev(LAB);
  for (const v of views) if (left.includes(v.split('=')[0])) throw Error('絵が入っていない口: ' + v);
}
const price = ev(`(()=>{const m=document.body.innerText.match(/生成\\s*\\n\\s*(\\d+)\\s*\\n/);return m?m[1]:''})()`);
if (price !== '100') throw Error('生成の値段が100でない: ' + price);
const shot = join(outDir, '押す前.png'); if (!existsSync(shot)) run('shot', shot);
const b0 = Number(run('balance'));
run('click', ...COORD.generate.map(String)); await sleep(10);
const b1 = Number(run('balance'));
const stamp = new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Tokyo' }).slice(0, 16);
appendFileSync(ledger, `${stamp}\t${part} スマートメッシュP2.0 マルチビュー(${views.map(v => v.split('=')[0]).join('・')}) 4候補 非公開\t${b0}\t${b1}\t${b0 - b1}\ttripo_part.mjs\n`);
if (b0 - b1 <= 0) throw Error('残高が減っていない。生成が始まっていないかもしれない（押し直さない）');
for (let i = 0; i < 40; i++) { if (!ev(`document.body.innerText.includes('生成中')`)) break; await sleep(10); }
await sleep(5);
for (let i = 0; i < 4; i++) {
  run('click', ...COORD.assets[i].map(String)); await sleep(7);
  console.log(run('export', outDir, '90', `候補${i + 1}.glb`));
}
console.log(JSON.stringify({ part, 消費: b0 - b1, 残高: b1 }));

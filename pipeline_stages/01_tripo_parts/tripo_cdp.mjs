// Tripo の画面を、開いてあるタブごしに動かす（どのキャラでも使える版）。
// 前提: LINE用Chrome が --remote-debugging-port=9222 で動いていて、studio.tripo3d.ai にログイン済みのタブが1つ在る。
// 使い方: node tripo_cdp.mjs <操作> [引数...]
//   tabs                       Tripo のタブ一覧
//   open [url]                 Tripo のタブを新しく開く
//   text [文字数]              画面の文字を読む
//   eval <式>                  画面の中で式を動かして値を読む
//   balance                    残高（右上の数字）を読む
//   shot <保存先.png>          画面を1枚撮る（同じ名前が在れば止まる）
//   click <x> <y>              座標を押す（マウスの合図。タブが前に出ている時だけ効く）
//   jsclick <x> <y>            座標の物を、画面の中から直接押す（タブが後ろでも効く）
//   jsclicktext <文字> [番目]  その文字ちょうどの物を、画面の中から直接押す
//   uploadlabel <名前> <絵>    マルチビューの「前/左/右/背面」の口へ絵を入れる
//   export <フォルダ> [秒] [名前] 今のモデルを書き出して届くまで待つ
//   clicktext <文字> [番目]    その文字ちょうどの物を押す（見えている物だけ）
//   find <文字>                その文字を含む物の位置を一覧で出す
//   files                      ファイルを入れる口の一覧
//   upload <番目> <ファイル...> ファイルを入れる口へ絵を入れる
//   nav <url>                  同じサイトの中だけ移動
//   key <キー名>               キーを1つ押す（Escape など）
//   type <文字>                文字を打つ
//   wait <文字> [秒]           その文字が画面に出るまで待つ
//   fetch <url> <保存先>       ログイン済みの画面の中から取って保存（GLBの受け取り用）
// 環境変数 TRIPO_TAB でタブのIDを指定できる。無ければ Tripo のタブの1つ目。
import { writeFileSync, existsSync, renameSync } from 'node:fs';
const PORT = process.env.CDP_PORT || '9222';
const HOST = 'https://studio.tripo3d.ai';
const [action, ...args] = process.argv.slice(2);
const list = async () => (await (await fetch(`http://127.0.0.1:${PORT}/json/list`)).json())
  .filter(t => t.type === 'page' && t.url.startsWith(HOST));
if (action === 'tabs') { for (const t of await list()) console.log(t.id, t.url); process.exit(0); }
if (action === 'open') {
  const r = await (await fetch(`http://127.0.0.1:${PORT}/json/new?${args[0] || HOST + '/'}`, { method: 'PUT' })).json();
  console.log(r.id, r.url); process.exit(0);
}
const tabs = await list();
const tab = process.env.TRIPO_TAB ? tabs.find(t => t.id === process.env.TRIPO_TAB) : tabs[0];
if (!tab) { console.error('Tripo のタブが無い。open で開く'); process.exit(2); }
const ws = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((ok, ng) => { ws.onopen = ok; ws.onerror = ng; });
let seq = 0;
const send = (method, params = {}) => new Promise((ok, ng) => {
  const id = ++seq;
  const on = ev => {
    const m = JSON.parse(ev.data);
    if (m.id !== id) return;
    ws.removeEventListener('message', on);
    m.error ? ng(Error(JSON.stringify(m.error))) : ok(m.result);
  };
  ws.addEventListener('message', on);
  ws.send(JSON.stringify({ id, method, params }));
});
const ev = async (expression, awaitPromise = false) => {
  const r = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise });
  if (r.exceptionDetails) throw Error(JSON.stringify(r.exceptionDetails).slice(0, 600));
  return r.result.value;
};
const click = async (x, y) => {
  await send('Page.bringToFront').catch(() => {});
  await new Promise(r => setTimeout(r, 500));   // タブが後ろだとマウスの合図が効かない（同じChromeの中でタブを前に出すだけ）
  await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x, y });
  for (const type of ['mousePressed', 'mouseReleased'])
    await send('Input.dispatchMouseEvent', { type, x, y, button: 'left', clickCount: 1 });
};
const FIND = `(q, exact) => [...document.querySelectorAll('body *')].filter(e => {
  const t = (e.innerText || '').trim();
  if (!(exact ? t === q : t.includes(q))) return false;
  if ([...e.children].some(c => { const u = (c.innerText || '').trim(); return exact ? u === q : u.includes(q); })) return false;
  const r = e.getBoundingClientRect();
  return r.width > 0 && r.height > 0 && r.bottom > 0 && r.top < innerHeight;
}).map(e => { const r = e.getBoundingClientRect(); return { x: Math.round(r.x + r.width / 2), y: Math.round(r.y + r.height / 2), w: Math.round(r.width), h: Math.round(r.height), tag: e.tagName, t: (e.innerText || '').trim().slice(0, 40) }; })`;
// タブが後ろ・窓が隠れている時でも、前に出ている物として動かす（つないでいる間だけ効く）
await send('Emulation.setFocusEmulationEnabled', { enabled: true }).catch(() => {});
try {
  if ((await ev('location.origin')) !== HOST) throw Error('Tripo の画面ではない');
  if (action === 'text') console.log((await ev(`document.body.innerText.slice(0,${Number(args[0]) || 3000})`)).replace(/\n+/g, ' | '));
  else if (action === 'eval') console.log(JSON.stringify(await ev(args[0], true)));
  else if (action === 'balance') console.log(await ev(`(()=>{const m=document.body.innerText.slice(0,600).match(/\\n(\\d{3,6})\\n\\s*アップグレード/);return m?m[1]:'読めない'})()`));
  else if (action === 'shot') {
    if (existsSync(args[0])) throw Error('同じ名前のファイルが在る: ' + args[0]);
    const { data } = await send('Page.captureScreenshot', { format: 'png' });
    writeFileSync(args[0], Buffer.from(data, 'base64'));
  } else if (action === 'hover') { await send('Page.bringToFront').catch(() => {}); await send('Input.dispatchMouseEvent', { type: 'mouseMoved', x: Number(args[0]), y: Number(args[1]) }); }
  else if (action === 'click') await click(Number(args[0]), Number(args[1]));
  else if (action === 'jsclick') {
    // 画面の中から直接押す。タブが前に出ていない時は、マウスの合図(click)が効かない事があるため。
    console.log(JSON.stringify(await ev(`(()=>{const e=document.elementFromPoint(${Number(args[0])},${Number(args[1])});if(!e)return null;(e.closest('button,[role=button],a,li,label')||e).click();return [e.tagName,(e.innerText||'').trim().slice(0,30)]})()`)));
  } else if (action === 'jsclicktext') {
    const hits = await ev(`(${FIND})(${JSON.stringify(args[0])}, true)`);
    const h = hits[Number(args[1]) || 0];
    if (!h) throw Error('見つからない: ' + args[0]);
    console.log(JSON.stringify(await ev(`(()=>{const e=document.elementFromPoint(${h.x},${h.y});(e.closest('button,[role=button],a,li,label')||e).click();return [e.tagName,(e.innerText||'').trim().slice(0,30)]})()`)));
  }
  else if (action === 'find') console.log(JSON.stringify(await ev(`(${FIND})(${JSON.stringify(args[0])}, false)`)));
  else if (action === 'clicktext') {
    const hits = await ev(`(${FIND})(${JSON.stringify(args[0])}, true)`);
    const h = hits[Number(args[1]) || 0];
    if (!h) throw Error('見つからない: ' + args[0] + ' / ' + JSON.stringify(hits));
    await click(h.x, h.y); console.log(JSON.stringify(h), '候補', hits.length);
  } else if (action === 'files') console.log(JSON.stringify(await ev(`[...document.querySelectorAll('input[type=file]')].map((e,i)=>({i,accept:e.accept,multiple:e.multiple,near:(e.parentElement.innerText||'').trim().slice(0,30)}))`)));
  else if (action === 'upload') {
    const r = await send('Runtime.evaluate', { expression: `document.querySelectorAll('input[type=file]')[${Number(args[0])}]` });
    if (!r.result.objectId) throw Error('ファイルを入れる口が無い');
    for (const f of args.slice(1)) if (!existsSync(f)) throw Error('ファイルが無い: ' + f);
    await send('DOM.setFileInputFiles', { objectId: r.result.objectId, files: args.slice(1) });
  } else if (action === 'uploadlabel') {
    // マルチビュー用: 「前」「左」「右」「背面」の名前で口を選ぶ（入れるたびに番目がずれるので、番目では選ばない）
    const r = await send('Runtime.evaluate', { expression: `(()=>{const f=[...document.querySelectorAll('input[type=file]')].filter(e=>(e.parentElement.innerText||'').trim().split('\\n')[0]===${JSON.stringify(args[0])});return f.length===1?f[0]:null})()` });
    if (!r.result.objectId) throw Error('その名前の空いた口が無い: ' + args[0]);
    if (!existsSync(args[1])) throw Error('ファイルが無い: ' + args[1]);
    await send('DOM.setFileInputFiles', { objectId: r.result.objectId, files: [args[1]] });
  } else if (action === 'export') {
    // 今えらんでいるモデルを書き出して、届くまで待つ。 export <保存フォルダ> [待つ秒]
    // 下の帯の「エクスポート」→ 出た箱の「エクスポート」を押す。つないだまま待つ（切ると保存先の指定が消えるため）。
    const dir = args[0];
    await send('Page.enable');
    await send('Browser.setDownloadBehavior', { behavior: 'allowAndName', downloadPath: dir, eventsEnabled: true }).catch(() =>
      send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: dir }));
    let guid = null, name = null, done = null;
    ws.addEventListener('message', e => {
      const m = JSON.parse(e.data);
      if (/downloadWillBegin$/.test(m.method || '')) { guid = m.params.guid; name = m.params.suggestedFilename; }
      if (/downloadProgress$/.test(m.method || '') && m.params.state !== 'inProgress') done = m.params.state;
    });
    let hits = await ev(`(${FIND})('エクスポート', true)`);
    if (hits.length < 2) { await click(hits[hits.length - 1].x, hits[hits.length - 1].y); await new Promise(r => setTimeout(r, 2500)); hits = await ev(`(${FIND})('エクスポート', true)`); }
    const btn = hits.filter(h => h.y < 800).sort((a, b) => b.y - a.y)[0];
    if (!btn) throw Error('書き出しの箱が出ない: ' + JSON.stringify(hits));
    await click(btn.x, btn.y);
    const until = Date.now() + (Number(args[1]) || 90) * 1000;
    while (!done && Date.now() < until) await new Promise(r => setTimeout(r, 500));
    if (done === 'completed' && guid && existsSync(`${dir}/${guid}`)) {
      const out = `${dir}/${args[2] || name}`;
      if (existsSync(out)) throw Error('同じ名前のファイルが在る: ' + out);
      renameSync(`${dir}/${guid}`, out); name = out;
    }
    console.log(JSON.stringify({ state: done || '時間切れ', guid, name }));
    if (done !== 'completed') process.exitCode = 3;
  } else if (action === 'dldir') {
    // ダウンロードの保存先を決める（エクスポートを押す前に1回）
    await send('Page.setDownloadBehavior', { behavior: 'allow', downloadPath: args[0] });
  } else if (action === 'nav') {
    const u = new URL(args[0], HOST);
    if (u.origin !== HOST) throw Error('別のサイトへは行かない');
    await send('Page.navigate', { url: u.href });
  } else if (action === 'key') {
    for (const type of ['keyDown', 'keyUp']) await send('Input.dispatchKeyEvent', { type, key: args[0], code: args[0] });
  } else if (action === 'type') await send('Input.insertText', { text: args[0] });
  else if (action === 'wait') {
    const until = Date.now() + (Number(args[1]) || 120) * 1000;
    let ok = false;
    while (Date.now() < until) {
      if (await ev(`document.body.innerText.includes(${JSON.stringify(args[0])})`)) { ok = true; break; }
      await new Promise(r => setTimeout(r, 2000));
    }
    console.log(ok ? '出た' : '時間切れ'); if (!ok) process.exitCode = 3;
  } else if (action === 'fetch') {
    if (existsSync(args[1])) throw Error('同じ名前のファイルが在る: ' + args[1]);
    const b64 = await ev(`fetch(${JSON.stringify(args[0])}).then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.arrayBuffer()}).then(b=>{let s='';const u=new Uint8Array(b);for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(s)})`, true);
    writeFileSync(args[1], Buffer.from(b64, 'base64')); console.log('保存', args[1], Buffer.from(b64, 'base64').length);
  } else throw Error('知らない操作: ' + action);
} finally { ws.close(); }

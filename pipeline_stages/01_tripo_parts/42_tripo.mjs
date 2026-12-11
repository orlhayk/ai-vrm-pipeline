import { writeFileSync } from 'node:fs';
const [id, action, ...args] = process.argv.slice(2);
const host = 'https://studio.tripo3d.ai';
const targets = await (await fetch('http://127.0.0.1:9222/json/list')).json();
const target = targets.find(tab => tab.id === id && tab.type === 'page');
if (!target || new URL(target.url).origin !== host) throw Error('Specified Tripo tab missing');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
let sequence = 0;
async function send(method, params = {}) {
  const id = ++sequence;
  return new Promise((resolve, reject) => {
    function receive(event) {
      const message = JSON.parse(event.data);
      if (message.id !== id) return;
      ws.removeEventListener('message', receive);
      if (message.error) reject(Error(JSON.stringify(message.error)));
      else resolve(message.result);
    }
    ws.addEventListener('message', receive);
    ws.send(JSON.stringify({id, method, params}));
  });
}
async function evaluate(expression) {
  const result = await send('Runtime.evaluate', {expression, returnByValue:true});
  if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails));
  return result.result.value;
}
async function check() {
  if (await evaluate('location.origin') !== host) throw Error('Wrong origin');
}
try {
  await check();
  if (action === 'read') {
    console.log(await evaluate(args[0] || 'document.body.innerText.slice(0,3000)'));
  } else if (action === 'navigate') {
    const url = new URL(args[0], host);
    if (url.origin !== host || !/^\/ja\/workspace\/(generate|segmentation)\/[a-f0-9-]+$/.test(url.pathname))
      throw Error('Unexpected workspace route');
    await send('Page.navigate', {url:url.href});
  } else if (action === 'fullshot') {
    const {data} = await send('Page.captureScreenshot', {format:'png'});
    writeFileSync(args[0], Buffer.from(data,'base64'), {flag:'wx'});
  } else if (action === 'press') {
    const [x, y] = args.map(Number);
    for (const type of ['mousePressed', 'mouseReleased'])
      await send('Input.dispatchMouseEvent', {type, x, y, button:'left', clickCount:1});
  } else if (action === 'shot') {
    const {data} = await send('Page.captureScreenshot', {format:'png',
      clip: args[1] === 'balance' ? {x:1385,y:16,width:75,height:40,scale:2} : {x:0,y:82,width:490,height:820,scale:1}});
    writeFileSync(args[0], Buffer.from(data,'base64'), {flag:'wx'});
  } else if (action === 'upload') {
    const [label, file] = args;
    if (!['前','左','右','背面'].includes(label) || args.length !== 2)
      throw Error('Expected one direction label and one file');
    await send('DOM.getDocument');
    const {result} = await send('Runtime.evaluate', {expression: `
      (() => {
        const fields = [...document.querySelectorAll('input[type=file]')].filter(
          e => e.parentElement.innerText.trim().split('\\n')[0] === ${JSON.stringify(label)}
        );
        return fields.length === 1 ? fields[0] : null;
      })()
    `});
    if (!result.objectId) throw Error('Unique empty field missing');
    await check();
    await send('DOM.setFileInputFiles', {objectId:result.objectId, files:[file]});
  } else {
    throw Error('Unknown action');
  }
} finally {
  ws.close();
}

import { readdir, copyFile, appendFile } from 'node:fs/promises';
import { constants } from 'node:fs';
import { join } from 'node:path';
import { homedir } from 'node:os';
import { execFileSync } from 'node:child_process';

const [tab, folder, prefix, firstIndex, ...ids] = process.argv.slice(2);
const helper = '../vtuber-kouho6/scripts/tripo_cdp/cdp_eval.mjs';
const downloads = join(homedir(), 'Downloads');
const evaluate = expression => JSON.parse(execFileSync('node', [helper, tab, expression], {encoding:'utf8'}));
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
for (const [index, id] of ids.entries()) {
  if (!/^[\da-f-]{36}$/.test(id)) throw Error('Invalid candidate ID');
  const path = '/ja/workspace/generate/' + id;
  const opened = evaluate(`(()=>{const link = [...document.querySelectorAll('a')].find(e => e.pathname === ${JSON.stringify(path)} && e.querySelector('img')); if (!link) return false; link.click(); return true})()`);
  if (!opened) throw Error('Candidate thumbnail is missing: ' + id);
  await pause(2400);
  const launcher = evaluate(`(()=>{if (location.pathname === ${JSON.stringify(path)} && document.querySelector('[role=dialog][data-state=open] [role=combobox]')) return true; const buttons = [...document.querySelectorAll('button')].filter(e => e.innerText.trim() === 'エクスポート'); if (location.pathname !== ${JSON.stringify(path)} || buttons.length !== 1) return false; buttons[0].click(); return true})()`);
  if (!launcher) throw Error('Export launcher is ambiguous: ' + id);
  await pause(250);
  const format = evaluate(`document.querySelector('[role=dialog][data-state=open] [role=combobox]')?.innerText`);
  if (format !== 'GLB') {
    if (format !== 'FBX') throw Error('Unexpected export format: ' + format);
    evaluate(`(document.querySelector('[role=dialog][data-state=open] [role=combobox]').dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,button:0,pointerType:'mouse'})),true)`);
    await pause(200);
    evaluate(`([...document.querySelectorAll('[role=option]')].find(e => e.innerText === 'GLB').click(),true)`);
    await pause(250);
  }
  const before = new Set(await readdir(downloads));
  const clicked = evaluate(`(()=>{const dialog = document.querySelector('[role=dialog][data-state=open]'); const buttons = [...dialog.querySelectorAll('button')]; if (location.pathname !== ${JSON.stringify(path)} || dialog.querySelector('[role=combobox]')?.innerText !== 'GLB') return false; buttons.find(e => e.innerText.trim() === 'エクスポート').click(); return true})()`);
  if (!clicked) throw Error('GLB could not be confirmed: ' + id);
  for (let attempt = 0; attempt <= 20; attempt++) {
    await pause(750);
    const changes = (await readdir(downloads)).filter(file => !before.has(file));
    const files = changes.filter(file => file.endsWith('.glb'));
    if (files.length > 1) throw Error('Multiple GLB downloads: ' + id);
    if (files.length === 1 && !changes.some(file => file.endsWith('.crdownload'))) {
      const name = prefix + '_' + (index + Number(firstIndex)) + '.glb';
      await copyFile(join(downloads, files[0]), join(folder, name), constants.COPYFILE_EXCL);
      await appendFile(join(folder, '書き出し.tsv'), [name, id, files[0]].join('\t') + '\n');
      break;
    }
    if (attempt === 20) throw Error('No confirmed download: ' + id);
  }
}

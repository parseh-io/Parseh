// SPDX-License-Identifier: GPL-3.0-or-later
// probe: open one address in a form, optionally run steps, shoot, print measure + text
import { device, settle, measure, shot, tap, tapText, sleep, SHOTS } from './common.mjs';
const [form, path, name, ...steps] = Deno.args;
const dev = await device(form);
try {
  const p = await dev.newPage(form);
  await p.goto(dev.base + path); await settle(p, 1500);
  for (const st of steps) {
    const [k, v] = [st.slice(0, st.indexOf(':')), st.slice(st.indexOf(':') + 1)];
    try {
      if (k === 'tap') await tap(p, v);
      else if (k === 'text') await tapText(p, v);
      else if (k === 'hold') { const l = p.locator(v).filter({visible: true}).first(); await l.scrollIntoViewIfNeeded(); const b = await l.boundingBox();
        const cdp = await p.context().newCDPSession(p); const pt = [{x: b.x + b.width / 2, y: b.y + Math.min(30, b.height / 2)}];
        await cdp.send('Input.dispatchTouchEvent', {type: 'touchStart', touchPoints: pt}); await sleep(900);
        await cdp.send('Input.dispatchTouchEvent', {type: 'touchEnd', touchPoints: []}); await cdp.detach(); await sleep(600); }
      else if (k === 'wait') await sleep(+v);
      else if (k === 'eval') console.log('eval:', JSON.stringify(await p.evaluate(v)));
      else if (k === 'shot') { await shot(p, v); await dev.touchOn(p); }
      else if (k === 'full') { await shot(p, v, {full: true}); await dev.touchOn(p); }
      else if (k === 'kb') await dev.keyboard(v === '1');
      else if (k === 'back') console.log('back ->', await p.evaluate(() => window.ParsehPage && ParsehPage.onBack ? ParsehPage.onBack() : 'no onBack'));
      else if (k === 'turn') await dev.turn(v);
      else if (k === 'type') await p.keyboard.insertText(v);
      else if (k === 'goto') { await p.goto(dev.base + v); await settle(p, 1500); }
      else if (k === 'away') dev.partnerAway();
      else if (k === 'theme') console.log('theme', (await dev.devicePost('/__prefs', {theme: v})).status);
      await settle(p, 600);
    } catch (e) { console.log('STEP FAILED', st, e.message.split('\n')[0]); }
  }
  if (name) { await shot(p, name); await dev.touchOn(p); }
  const m = await measure(p); console.log(JSON.stringify(m));
  console.log('TEXT:', (await p.evaluate(() => document.body.innerText)).replace(/\n+/g, ' | ').slice(0, 2500));
  if (p.errors.length) console.log('ERRORS', p.errors);
} finally { await dev.close(); }

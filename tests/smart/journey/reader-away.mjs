// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK KEPT ON THE DEVICE, READ WHILE THE COMPUTER IS SILENT: only a real server that stops answering, the browser's own store and
   its service worker together can show it.  (An iPad's own engine, WebKit, is tests/ipad_narration.mjs's.) */
import { journey } from '../journey.mjs';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', said = new TextDecoder();
const run = async (cmd, args) => { const o = await new Deno.Command(cmd, {args, stdout: 'piped', stderr: 'piped'}).output(); if (!o.success) throw Error(cmd + ': ' + said.decode(o.stderr)); return said.decode(o.stdout); };
let reader = '';
const build = async tree => {
  reader = JSON.parse((await run(PY, ['tests/mobile_harness.py', 'build', tree])).trim().split('\n').pop()).readers.en;
  await run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=frequency=330:duration=900:sample_rate=44100', '-ac', '1', '-b:a', '96k', `${tree}/root${reader.replace(/reader\/$/, '')}audio/part1.mp3`]);
};
journey('reader: a recording kept on the device plays while the computer is silent', {install: {harness: 'tests/mobile_harness.py', build, args: ['serve', '{tree}', '{port}'], ready: '/'}}, async t => {
  const ctx = await t.page.context().browser().newContext({viewport: {width: 820, height: 1180}, isMobile: true, hasTouch: true}), p = await ctx.newPage();
  t.page = p;
  p.on('dialog', d => d.accept());
  const recordings = () => (document.querySelector('#kp-ondevice') || {}).textContent || '', shown = s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
  const gear = async () => {
    await p.evaluate(() => scrollBy(0, -12));
    await t.until('the gear in the bar', () => p.evaluate(() => !document.body.classList.contains('barhidden')));
    await p.tap('[data-parseh-gear]');
    await t.until('its themes', () => p.evaluate(shown, '.pg-panel .pg-irow[data-pg-index="interface"]'));
    await p.tap('.pg-panel .pg-irow[data-pg-index="interface"]');
    await t.until('«On this device»', () => p.evaluate(shown, '#kp-ondevice'));
  };
  const shut = async () => { await p.keyboard.press('Escape'); await p.keyboard.press('Escape'); await t.until('the gear shut', () => p.evaluate(() => document.querySelector('.pg-panel').hidden)); };
  await t.open('/m/books/');                      // the page a phone's interface begins on
  await p.evaluate(() => localStorage.setItem('parseh_mode', 'mobile'));
  await t.open(reader);
  await t.until('the worker at the page\'s side', () => p.evaluate(async () => !!(await navigator.serviceWorker.ready)));
  await p.reload();
  await t.rest();
  await gear();
  await t.until('the recordings, none of them here', () => p.evaluate(recordings).then(x => /Recordings · \d+ · [\d.]+ MB · none here/.test(x)));
  const rows = await p.evaluate(() => [...document.querySelectorAll('#kp-ondevice .kp-odrec')].map(li => li.textContent.trim()));
  t.eq([rows.length > 0, rows.filter(r => !/[\d.]+ MB · on the computer$/.test(r))], [true, []], 'each recording has its name, its size and where it is');
  await p.tap('.pg-panel .kp-keep');
  await p.locator('.kp-row', {hasText: 'chapter 1'}).locator('input').check();
  await p.tap('.kp-go');
  await t.until('the book kept', () => p.evaluate(path => !!JSON.parse(localStorage.getItem('parseh_kept') || '{}')[path], reader));
  await t.until('the sheet gone', () => p.evaluate(() => !document.querySelector('.kp-sheet')));
  if (await p.evaluate(() => !document.querySelector('.pg-panel').hidden)) await shut();
  await gear();
  await t.until('one of the two here', () => p.evaluate(recordings).then(x => /Recordings · 1 of 2 here/.test(x)));
  await shut();
  t.srv.pause();
  try {
    await p.reload({timeout: 60000});
    await p.waitForSelector('main .sub[data-s]');
    const line = p.locator('main .sub[data-s]').nth(2), at = await p.evaluate(() => { const s = SUBS[+document.querySelectorAll('main .sub[data-s]')[2].dataset.s]; return [s[0], s[1]]; });
    await line.tap();
    await t.until('the third line played', () => p.evaluate(([a, b]) => { const s = document.getElementById('audio'); return s.currentTime >= a + .15 && s.currentTime <= b + .6; }, at));
    t.eq(await p.evaluate(shown, '#warn'), false, 'the computer silent, the page opened anew: the line tapped plays, with no warning');
  } finally { t.srv.resume(); }
  await p.evaluate(() => document.getElementById('audio').pause());
  await gear();
  await p.tap('.pg-panel .kp-drop');
  await t.until('it is freed', () => p.evaluate(path => !JSON.parse(localStorage.getItem('parseh_kept') || '{}')[path], reader));
  await t.until('the recordings are on the computer again', () => p.evaluate(recordings).then(x => /none here/.test(x)));
});

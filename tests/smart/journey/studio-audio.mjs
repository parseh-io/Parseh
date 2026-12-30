// SPDX-License-Identifier: GPL-3.0-or-later
/* A STRETCH OF A RECORDING, HEARD.  A page test cannot see it: there a player makes no sound and its place is the test's to
   set.  Here the browser plays a real recording, from a press on its own ▶, and Parseh has to stop it.  How near the end it
   stops is the page's rule (page/studio-audio.mjs); that it stops before the recording's own end, at any load, is what is
   asked here. */
import { journey } from '../journey.mjs';

// a WAV of four seconds, 8000 numbers a second
const wav = () => { const n = 64000, b = new DataView(new ArrayBuffer(44 + n)), w = (s, i) => [...s].forEach((c, k) => b.setUint8(i + k, c.charCodeAt(0)));
  w('RIFF', 0); b.setUint32(4, 36 + n, true); w('WAVEfmt ', 8); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true); b.setUint32(24, 8000, true); b.setUint32(28, 16000, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); w('data', 36); b.setUint32(40, n, true);
  for (let i = 0; i < n / 2; i++) b.setInt16(44 + 2 * i, 8000 * Math.sin(i / 4), true);
  return b.buffer; };
journey('studio: a stretch of a recording played, and stopped at its end', {install: {harness: 'tests/decks_harness.py', args: ['parseh'], ready: 'READY'}}, async t => {
  const line = (name, more) => `![${name}](audio/tone.wav){width=60 align=center offset=0 ${more}}\n\n`;
  const doc = (await t.post('/studio/api/docs', {markdown: '---\ntitle: Heard\ntarget: fa\n---\n\n' + line('a stretch', 'start=1.2 end=2.05') + line('past the end', 'start=10')})).meta.id;
  t.eq((await fetch(`${t.base}/studio/api/docs/${doc}/audio?name=tone.wav`, {method: 'POST', body: wav()})).status, 201, 'a recording is sent into the document');
  await t.open('/studio/doc/' + doc);
  await t.page.evaluate(() => { window.__heard = [[], []]; document.querySelectorAll('#sheet figure.audio audio').forEach((a, i) => ['play', 'playing', 'timeupdate', 'pause'].forEach(e => a.addEventListener(e, () => window.__heard[i].push([e, a.currentTime])))); });
  const heard = i => t.page.evaluate(i => { const a = document.querySelectorAll('#sheet figure.audio audio')[i], h = window.__heard[i]; return {stopped: a.paused && h.some(x => x[0] === 'pause'), at: a.currentTime, from: Math.min(...h.filter(x => x[0] === 'playing').map(x => x[1])), seeking: a.seeking}; }, i);
  // the browser's own ▶ is at the left end of the player
  const press = async i => { await t.page.evaluate(i => { window.__heard[i] = []; }, i); await t.until('the recording come', () => t.page.evaluate(i => document.querySelectorAll('#sheet figure.audio audio')[i].readyState >= 1, i)); const a = t.page.locator('#sheet figure.audio audio').nth(i), b = await a.boundingBox(); await a.click({position: {x: 20, y: b.height / 2}}); };
  for (const time of ['first', 'second']) {
    await press(0);
    await t.until('the stretch played and stopped', async () => (await heard(0)).stopped);
    const h = await heard(0);
    t.ok(h.from >= 1.1 && h.from < 2 && h.at >= 1.9 && h.at < 3.5, `played a ${time} time, it is heard from its start and stops by itself at its end, not at the recording's`, h);
  }
  await press(1);
  await t.until('the other stopped', async () => (await heard(1)).stopped);
  t.eq((await heard(1)).seeking, false, 'a stretch that begins after the recording has ended stops, and looks for nothing');
  await t.open(`/studio/doc/${doc}/edit`);
  await t.press('#btn-audios');
  await t.until('its row', () => t.page.evaluate(() => !!document.querySelector('.audio-modal .audplay')));
  await t.page.evaluate(() => { const b = document.querySelector('.audio-modal .audplay'); window.__marks = []; new MutationObserver(() => window.__marks.push(b.textContent)).observe(b, {childList: true, characterData: true, subtree: true}); });
  await t.press('.audio-modal .audplay');
  await t.until('the recording heard to its end', () => t.page.evaluate(() => window.__marks.at(-1) === '▶'));
  t.eq(await t.page.evaluate(() => [...new Set(window.__marks)]), ['❚❚', '▶'], 'in Recordings… ▶ plays it to its end, and is ▶ again');
});

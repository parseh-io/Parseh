// SPDX-License-Identifier: GPL-3.0-or-later
/* A CLIP HEARD, AND ONE THE BROWSER RECORDS ITSELF where there is no ffmpeg (lib/cardkit.js): the recording plays, silently, and what was
   heard is cut out of it.  The tree is tests/cardkit_harness.py's: a tone of 0.6 s at every whole second, silence between.  What each
   press of the editor does: page/cardkit.mjs. */
import { journey } from '../journey.mjs';

const td = new TextDecoder(), near = (a, b, by) => Math.abs(a - b) <= by;
const install = {harness: 'tests/cardkit_harness.py', build: ['build', '{tree}'], args: ['serve', '{tree}', '{port}', '--no-ffmpeg'], ready: '/books/'}, BOOK = '/books/english/mini-en/reader/';
const sees = (t, what, fn) => t.until(what, () => t.page.evaluate(fn));
/* a clip as it sounds: its length, and where each tone starts and stops (a tone ends before 50 ms of quiet) */
async function sounds(p) {
  const r = await new Deno.Command('ffmpeg', {args: ['-v', 'error', '-i', p, '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], stdout: 'piped', stderr: 'piped'}).output();
  if (!r.success) throw Error(td.decode(r.stderr));
  const x = new Int16Array(r.stdout.slice(0, r.stdout.length & ~1).buffer), runs = [];
  let from = -1, last = -1;
  const shut = () => { if (from >= 0) runs.push([from / 8000, (last + 1) / 8000]); };
  x.forEach((v, i) => { if (Math.abs(v) < 0.3 * 32767) return; if (from < 0 || i - last > 400) { shut(); from = i; } last = i; });
  shut();
  return {secs: x.length / 8000, tones: runs.map(a => a.map(v => +v.toFixed(3)))};
}
const right = (h, secs, tones) => near(h.secs, secs, 0.15) && h.tones.length === tones.length && h.tones.flat().every((v, i) => near(v, tones.flat()[i], 0.06));
/* How long a clip cut inside a steady tone fades in and out, in ms: over a straight fade of n samples 2n/3 samples' worth of the tone's
   energy are lost, so n is 1.5 times what the first (last) 25 ms lack against the middle's (its median).  `holes`: milliseconds of
   nothing at all, which a tone never has: the computer was too busy to record them, and the ends beside one tell nothing. */
async function fade(p) {
  const b = await Deno.readFile(p), v = new DataView(b.buffer);
  let at = 12, rate = 0, x = null;
  while (!x) { const id = td.decode(b.subarray(at, at + 4)), n = v.getUint32(at + 4, true); if (id === 'fmt ') rate = v.getUint32(at + 12, true); if (id === 'data') x = new Int16Array(b.slice(at + 8, at + 8 + n).buffer); at += 8 + n + (n & 1); }
  const n = Math.round(25 * rate / 1000), energy = a => { let e = 0; for (let i = a; i < a + n; i++) e += (x[i] / 32768) ** 2; return e / n; }, bins = [];
  for (let a = n; a + n <= x.length - n; a += n) bins.push(energy(a));
  const mid = bins.sort((p, q) => p - q)[bins.length >> 1], ms = e => +(1.5 * n * (mid - e) / mid / rate * 1000).toFixed(2);
  let holes = 0, run = 0;
  for (const s of x) { run = s ? 0 : run + 1; if (run === Math.round(rate / 1000)) holes++; }
  return {in: ms(energy(0)), out: ms(energy(x.length - n)), level: +Math.sqrt(2 * mid).toFixed(2), holes};
}
/* the editor over the book's page; `src`: another recording */
const cut = async (t, span, more = {}) => {
  await t.page.evaluate(([span, more]) => { window.__res = undefined; ParsehCards.cut({source: {kind: 'book', src: NARR[0].src, cutUrl: '__clip/cut', peaksUrl: '__clip/peaks', narration: NARR[0].id, ...more.source}, context: more.context || span, guess: span, lang: 'en', hint: more.hint || 'clip', label: '1.1', text: 'wound the clock'}).then(r => { window.__res = r; }); }, [span, more]);
  await sees(t, 'the recording is there', () => document.querySelector('.pc-root .pc-play').readyState >= 1);
};
const says = t => t.page.evaluate(() => document.querySelector('.pc-stat').textContent);
/* saved, what the editor named: the clip's file */
async function saved(t) {
  await t.press('.pc-cut .pc-save');
  await sees(t, 'the clip is kept', () => { const s = document.querySelector('.pc-saved'); return !s.hidden && !!document.querySelector('.pc-name').textContent; });
  return t.srv.tree + '/tray/' + (await t.page.evaluate(() => document.querySelector('.pc-name').textContent)).split(' ')[0];
}
const away = async t => { await t.page.keyboard.press('Escape'); await sees(t, 'the editor is gone', () => !document.querySelector('.pc-root')); };
const said = t => t.page.evaluate(() => { const s = document.querySelector('.pc-stat'); window.__said = []; new MutationObserver(() => __said.push(s.textContent)).observe(s, {childList: true, characterData: true, subtree: true}); });

journey('a word of a book is heard, and recorded for its card', {install}, async t => {
  await t.open(BOOK);
  await t.page.locator('.p1 [data-c="1"] .wd').first().click({modifiers: ['Alt']});
  await t.press('#asnd');
  await sees(t, 'the recording is there', () => document.querySelector('.pc-root .pc-play').readyState >= 1);
  for (const [s, v] of [['.e0', '1.8'], ['.e1', '3.3']]) { await t.page.fill('.pc-cut ' + s, v); await t.page.press('.pc-cut ' + s, 'Enter'); }
  await t.page.evaluate(() => { const a = document.querySelector('.pc-root .pc-play'); a.pause(); window.__heard = []; for (const e of ['playing', 'pause']) a.addEventListener(e, () => __heard.push([e, a.currentTime])); });
  await t.press('.pc-cut [data-e="p"]');
  await sees(t, 'it is heard, and stops', () => __heard.some(h => h[0] === 'playing') && __heard.at(-1)[0] === 'pause');
  const h = await t.page.evaluate(() => __heard);
  t.ok(near(h[0][1], 1.8, 0.12) && h.at(-1)[1] > 3.28 && h.at(-1)[1] < 3.55, '▶ plays from the clip\'s start and stops at its end, not at the next of the browser\'s quarters of a second', h);
  const clip = await saved(t), s = await sounds(clip);
  t.has(clip, /-[0-9a-f]{6}\.wav$/, 'with no ffmpeg the browser records it');
  t.ok(right(s, 1.5, [[0.2, 0.8], [1.2, 1.5]]), 'what was recorded is what is heard there, as long as was asked', s);
  await t.press('.pc-cut .pc-use');
  await sees(t, 'it is on the card', () => !document.querySelector('.pc-root') && !document.getElementById('asndprev').hidden);
  t.eq(await t.page.evaluate(() => document.getElementById('asndaudio').getAttribute('src')), '/clips/media/' + clip.split('/').pop(), 'and is the card\'s');
  await t.open('/youtube/v/street-market-a1b2c3/');
  await t.page.locator('.seg[data-i="1"] .w[data-j="0"] .wd').first().click({modifiers: ['Alt']});
  await t.press('#asnd');
  await sees(t, 'the film\'s sound is there', () => document.querySelector('.pc-root .pc-play').readyState >= 1);
  for (const [s, v] of [['.e0', '1.9'], ['.e1', '2.7']]) { await t.page.fill('.pc-cut ' + s, v); await t.page.press('.pc-cut ' + s, 'Enter'); }
  const film = await sounds(await saved(t));
  t.ok(right(film, 0.8, [[0.1, 0.7]]), 'the sound of a film, the same', film);
});

journey('a recording that stops, and one that comes slowly', {install}, async t => {
  await t.open(BOOK);
  await cut(t, [1.8, 3.3]);
  await said(t);
  // stopped for 0.6 s in the middle of the clip, as one that has run out of what was loaded
  await t.page.evaluate(() => new MutationObserver((_, o) => { const r = document.querySelector('.pc-root .pc-rec'); if (!r) return; o.disconnect(); r.addEventListener('playing', () => setTimeout(() => { r.pause(); setTimeout(() => r.play(), 600); }, 750), {once: true}); }).observe(document.querySelector('.pc-root'), {childList: true}));
  let s = await sounds(await saved(t));
  t.ok(right(s, 1.5, [[0.2, 0.8], [1.2, 1.5]]), 'stopped on its way, the clip kept is one played through', s);
  t.ok((await t.page.evaluate(() => __said)).some(x => /again, 2 of 3/.test(x)), 'and it says that it plays it again', await t.page.evaluate(() => __said));
  await away(t);
  await cut(t, [30.8, 32.3], {source: {src: '../audio/slow.wav'}, context: [30.5, 33]});
  await said(t);
  const net = await t.page.context().newCDPSession(t.page), speed = down => net.send('Network.emulateNetworkConditions', {offline: false, latency: 0, downloadThroughput: down, uploadThroughput: -1});
  await net.send('Network.enable');
  await net.send('Network.setCacheDisabled', {cacheDisabled: true});
  await speed(125000);                       // 1000 kbit/s, and the recording is 1536: slower than it plays
  s = await sounds(await saved(t));
  await speed(-1);
  t.ok(right(s, 1.5, [[0.2, 0.8], [1.2, 1.5]]), 'over a connection slower than it plays, the clip is whole', s);
  t.ok((await t.page.evaluate(() => __said)).some(x => /^loading the recording/.test(x)), 'and it says that it is loading', await t.page.evaluate(() => __said));
});

journey('a clip begins and ends without a click', {install}, async t => {
  await t.open(BOOK);
  await cut(t, [2.1, 2.5]);
  const got = {recorded: await fade(await saved(t))};
  await away(t);
  // a tab's recording: a player of the page's own in place of YouTube's, heard through the kit's own worklet
  await t.page.evaluate(async () => {
    const a = new Audio(NARR[0].src);
    await new Promise(r => a.readyState >= 1 ? r() : a.addEventListener('loadedmetadata', r, {once: true}));
    const player = {getCurrentTime: () => a.currentTime, getDuration: () => a.duration, getPlayerState: () => a.ended ? 0 : a.seeking ? 3 : a.paused ? 2 : 1, playVideo: () => { a.play().catch(() => {}); }, pauseVideo: () => a.pause(), seekTo: s => { a.currentTime = s; },
      isMuted: () => a.muted, mute: () => { a.muted = true; }, unMute: () => { a.muted = false; }, getVolume: () => a.volume * 100, setVolume: v => { a.volume = v / 100; }, getPlaybackRate: () => a.playbackRate, setPlaybackRate: r => { a.playbackRate = r; }};
    let heard = null;
    window.MediaStreamTrackProcessor = undefined;
    ParsehCards.cut({source: {kind: 'tab', player, video: 'fade', stream: () => Promise.resolve(heard || (heard = a.captureStream()))}, context: [2.1, 2.5], guess: [2.1, 2.5], lang: 'en', hint: 'tab', label: '0:02', text: 'fade'});
  });
  await t.press('.pc-cut .pc-take .pc-record');
  await sees(t, 'the tab is recorded', () => /^recorded /.test(document.querySelector('.pc-stat').textContent));
  got.tab = await fade(await saved(t));
  const read = Object.values(got).filter(f => !f.holes);
  t.ok(read.length && read.every(f => f.level > 0.7 && [f.in, f.out].every(ms => ms >= 7 && ms <= 9)), 'recorded here or from a tab, it comes in and goes out over 8 ms, as one cut by the computer', got);
  t.has(await says(t), 'saved to the clip tray', 'and it is kept');
});

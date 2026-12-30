// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PICTURE OF A YOUTUBE VIDEO'S SOUND («draw the sound» on the timings sheet: youtube/lib/player.js over youtube/lib/tabcapture.js), recorded from the tab while the
   video plays; and the captions of a pasted transcript moved by ear.  The share: tests/smart/tabsound.mjs.  Chrome's own: journey/videos-tab.mjs. */
import { page } from '../stage.mjs';
import { NO_WAVE } from '../scenes/books-hands.mjs';
import { misdrawn, tabsound } from '../tabsound.mjs';

const YT = 'kL9mN1oP3qR', WAVE = '[data-x="wave"]';
const shape = (name, conf, fn, o = {}) => page('the picture of a YouTube video\'s sound: ' + name, {scene: 'videos-tab', refusals: [NO_WAVE], youtube: {[YT]: {length: 42}}, ...o}, async t => {
  await t.page.addInitScript(tabsound, conf);
  if (o.before) await t.page.addInitScript(o.before);
  await t.open(`/youtube/v/${YT}/`);
  await fn(t);
});
const stat = t => t.see(() => { const s = document.querySelector('.tl-stat'); return s && [s.textContent, s.classList.contains('tl-bad')]; });
const player = t => t.see(() => { const v = __yt.players[0]._; return [v.track.on, v.rate]; }), speed = async (t, r) => { await t.see(r => __yt.players[0].setPlaybackRate(r), r); await t.move(100); };
const posts = t => t.wrote(/api\/waveform$/).map(a => a.body), shares = t => t.see(() => __tab.streams.map(s => s.getTracks().map(t => t.readyState).join()));
const sum = async s => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)))].map(b => b.toString(16).padStart(2, '0')).join('');

shape('the whole video', {}, async t => {
  t.eq((await t.fetched(`/youtube/v/${YT}/`)).headers.filter(([k]) => /content-security-policy/i.test(k)), [], 'the page sets no policy against a worklet made in it');
  await speed(t, 1.25);
  await t.press('#captimes');
  t.eq(await t.see(s => { const b = document.querySelector(s); return [b.hidden, b.disabled]; }, WAVE), [false, false], 'the sheet offers to draw it');
  await t.press(WAVE, {settle: false}); await t.move(500);
  t.has((await stat(t))[0], /sharing this tab|listening/, 'it says that it is at work');
  await t.move(43000);
  t.eq(await stat(t), ['the sound is drawn', false], 'at the video\'s end it is drawn');
  const [w, ...more] = posts(t);
  t.eq([more.length, w.video, w.rate, w.peaks.length], [0, YT, 20, 841], 'one picture is sent: twenty numbers a second of its 42 s, and one');
  t.eq([w.peaks.every(v => v >= 0 && v <= 1 && Math.abs(v * 1000 - Math.round(v * 1000)) < 1e-6), Math.max(...w.peaks)], [true, 1], 'each from 0 to 1 with three decimals, the loudest 1');
  t.eq(misdrawn(w.peaks, [2, 9, 17, 26, 34, 40]), [], 'tall where the video sounds, flat where it is silent');
  t.eq(await t.see(() => [__tab.asked, __tab.speakers, __tab.mic]), [[{audio: true, preferCurrentTab: true, video: true}], 0, 0], 'Chrome was asked once, for this tab with its sound; nothing went to the speakers, and the microphone was never asked');
  const kept = await t.later('the picture of its sound');
  t.eq([kept.startsWith('{"rate": 20.0, "peaks": ['), JSON.parse(kept).peaks], [true, w.peaks], 'beside the video is what was sent, in the one form such a file has');
  t.eq([await player(t), await shares(t)], [[false, 1.25], ['live,live']], 'the video is paused, at its own speed again, and the share stays for a frame or a clip');
  t.eq(await t.shown('.tl-strip.tl-drawn'), true, 'the strip shows it');
  await t.key('Escape'); await t.press('#captimes');
  t.eq(await t.count(WAVE), 0, 'opened again, the sheet does not offer to draw what is drawn');
});

/* THE NUMBERS, ONE BY ONE.  At each reading of the recorder (every 25 ms) the loudness and the hour of the video are the test's; what it must send is worked out here from
   the rule: each loudness under round(hour * 20), the loudest of every hearing, the whole divided by its loudest, three decimals; over 0.3 s before the end, or after 400
   readings of an hour that stands; a reading that is no hour is passed over. */
const READINGS = 2100, loud = k => Math.fround(k % 97 === 0 ? 0 : 0.02 + 0.95 * Math.abs(Math.sin(k * 0.137)) * (0.4 + 0.6 * Math.abs(Math.cos(k * 0.011))));
function made(kind) {
  const levels = [], clocks = []; let at = 0;
  for (let k = 0; k < READINGS; k++) {
    levels.push(kind === 'silent' ? 0 : loud(k));
    clocks.push(kind === 'full' && k === 900 ? 'nan' : kind === 'full' && k === 901 ? 'inf' : at);
    if (kind === 'frozen') { if (k < 200) at += .025; } else { if (!(k >= 400 && k < 480)) at += .025; if (k === 1200) at -= .5; }
  }
  return {levels, clocks};
}
function rule({levels, clocks}, dur) {
  const n = Math.ceil(dur * 20) + 1, peaks = new Array(n).fill(0), said = []; let still = 0, last = -1, ticks = 0;
  for (let k = 0; k < levels.length; k++) {
    ticks = k + 1;
    const at = clocks[k]; if (typeof at === 'string') continue;
    const slot = Math.round(at * 20);
    if (slot >= 0 && slot < n && levels[k] > peaks[slot]) peaks[slot] = levels[k];
    still = Math.abs(at - last) < .01 ? still + 1 : 0; last = at;
    if (slot % 20 === 0) { const s = 'listening… ' + Math.round(Math.max(0, Math.min(1, at / dur)) * 100) + '%'; if (said.at(-1) !== s) said.push(s); }
    if (at >= dur - .3 || still > 400) break;
  }
  const top = Math.max(...peaks);
  return {ticks, said, peaks: top ? peaks.map(p => Math.round(p / top * 1000) / 1000) : null};
}
const numbers = (name, kind, fn) => shape(name, {}, async t => {
  const g = made(kind);
  await speed(t, 1.5);
  await t.press('#captimes');
  await t.see(({levels, clocks}) => {
    __tab.levels = levels;
    __yt.players[0].getPlayerState = () => 1;                  // (its own clock is not the one that is read)
    __yt.players[0].getCurrentTime = () => { const c = clocks[Math.max(0, __tab.k)]; return c === 'nan' ? NaN : c === 'inf' ? Infinity : c; };
    window.__lines = []; const s = document.querySelector('.tl-stat'); new MutationObserver(() => { if (__lines.at(-1) !== s.textContent) __lines.push(s.textContent); }).observe(s, {childList: true, characterData: true, subtree: true});
  }, g);
  await t.press(WAVE, {settle: false}); await t.move(100);
  await fn(t, rule(g, 42));
});
numbers('every number of it', 'full', async (t, want) => {
  await t.move(53000);
  t.eq(await stat(t), ['the sound is drawn', false], 'it is drawn');
  t.eq(await t.see(() => __tab.k + 1), want.ticks, 'it ended at the reading the rule ends at');
  t.eq((await t.see(() => __lines)).filter(l => /^listening… \d/.test(l)), want.said, 'its percentages are the video\'s, whole ones, each said once');
  const [p] = posts(t);
  t.eq(JSON.stringify(p) === JSON.stringify({video: YT, rate: 20, peaks: want.peaks}), true, 'every number sent is the rule\'s, through a stop, a jump back and hours that are none');
  t.eq(await sum(JSON.stringify(p)), '9a0057ddfe4d49d0c0b5b0f5e87dbd57e75fd0b463faabd9b669b48ae7c7beb8', 'the same as the first recorder sent of them, byte for byte');
  t.eq([JSON.parse(await t.later('the picture of its sound')).peaks.length, await player(t)], [841, [false, 1.5]], 'it is kept, and the video is paused at its own speed');
  const calls = await t.see(() => { __yt.calls.splice(0); __tab.stop(); return __yt.calls; });
  await t.move(200);
  t.eq([calls, await t.see(() => __yt.calls)], [[], []], 'the share stopped afterwards touches the video no more');
});
numbers('a video that stands still for good', 'frozen', async (t, want) => {
  await t.move(17000);
  t.eq([await t.see(() => __tab.k + 1), want.ticks > 590 && want.ticks < 620], [want.ticks, true], 'ten seconds of standing end it');
  t.eq([await stat(t), posts(t)[0].peaks], [['the sound is drawn', false], want.peaks], 'and what was heard is kept');
});
numbers('nothing heard', 'silent', async t => {
  await t.move(53000);
  t.eq(await stat(t), ['nothing was heard — the tab was shared without its sound, or the video is muted', true], 'said');
  t.eq([posts(t), await t.later('the picture of its sound')], [[], null], 'and nothing is sent or kept');
});
numbers('the share stopped on the way', 'full', async t => {
  await t.move(7500);
  await t.see(() => __tab.stop()); await t.move(200);
  t.eq(await stat(t), ['the tab stopped being shared while the sound was being drawn', true], 'said');
  t.eq([posts(t), await t.see(() => [...__tab.timers.values()].includes(25)), await player(t)], [[], false, [false, 1.5]], 'nothing is sent, nothing listens, and the video is paused at its own speed');
});

const MOBILE = () => { const ua = navigator.userAgentData; Object.defineProperty(Navigator.prototype, 'userAgentData', {get: () => ({brands: ua.brands, mobile: true})}); };
const ONLY = 'only Chrome and Edge, on a computer, can record the sound of a tab';
for (const [name, before, why] of [['Chrome', () => {}, ''], ['Firefox and Safari', () => { Object.defineProperty(Navigator.prototype, 'userAgentData', {get: () => undefined}); }, ONLY],
  ['a page that is not https', () => { Object.defineProperty(window, 'isSecureContext', {get: () => false}); }, 'recording this tab needs the page opened at this computer’s address, or at the https address from another device, in Chrome or Edge'],
  ['a phone', MOBILE, ONLY], ['no way to share a tab', () => { navigator.mediaDevices.getDisplayMedia = undefined; }, ONLY],
  ['nothing to read a sound with', () => { delete window.AudioContext; delete window.webkitAudioContext; delete window.MediaStreamTrackProcessor; }, 'this browser cannot read the sound of a shared tab']])
  shape('whether it can be recorded: ' + name, {}, async t => {
    t.eq(await t.see(() => [ParsehCards.tabProblem(), ParsehTabCapture.problem(), ParsehTabCapture.capability()]), [why, why, {ok: !why, why}], 'the card\'s editor and the recorder say the same: ' + (why || 'it can'));
  }, {before});

/* ---------------------------------------------------------------- the transcript before it is a video */
page('the captions of a pasted transcript, moved by ear', {scene: 'speech-adding/not installed', youtube: true, open: '/youtube/add/?src=yt&by=llm'}, async t => {
  const rows = () => t.see(() => [...document.querySelectorAll('.se-row')].map(r => [r.querySelector('.se-at').value, r.querySelector('.se-text').value])), step = d => t.press(`.se-row:first-of-type button[data-d="${d}"]`);
  await t.fill('#url', 'https://www.youtube.com/watch?v=' + YT);
  await t.choose('#lang', 'it');
  await t.fill('#transcript', '0:10\nPrima frase\n0:14\nSeconda frase\n0:20\nTerza frase\n');
  await t.press('#subedit');
  // (the editor adds YouTube's script itself, and the browser may say later than the page that it is asked for: it has come, then its frame is made)
  await t.see(() => window.YT ? null : new Promise(go => document.querySelector('script[data-se-yt]').addEventListener('load', () => go()))); await t.settle();
  t.eq(await rows(), [['0:10', 'Prima frase'], ['0:14', 'Seconda frase'], ['0:20', 'Terza frase']], 'the box opens as its captions');
  t.eq([await t.count('.se-yt iframe'), await t.see(() => document.querySelector('.se-row').querySelectorAll('.se-when button').length), await t.count('button[data-a="ear"]')], [1, 6, 0], 'with the video, six steps for each caption, and nothing that records');
  const can = (await t.post('/youtube/api/transcript', {transcript: '0:01\nCiao a tutti\n', lang: 'it'})).can_tidy, offered = await t.see(() => [...document.querySelectorAll('.se-btn')].filter(b => b.getClientRects().length).map(b => b.textContent));
  t.eq([offered.some(b => /tidy up/.test(b)), offered.some(b => /or with an LLM/.test(b))], [!!can, true], '«tidy up» is there where the language\'s dictionary is, the prompt always');
  await step('-0.1'); await step('-0.1');
  t.eq([(await rows())[0][0], await t.text('.se-box .se-head .se-stat')], ['0:09.8', 'caption 1 at 0:09.8'], 'two tenths earlier, which it says');
  await step('0.5'); await step('1');
  t.eq((await rows())[0][0], '0:11.3', 'a half and a second later');
  const second = '.se-row:nth-of-type(2) .se-at';
  await t.press(second); await t.see(s => document.querySelector(s).select(), second); await t.page.keyboard.type('0:14.25'); await t.key('Enter');
  t.eq((await rows()).map(r => r[0]), ['0:11.3', '0:14.25', '0:20'], 'an hour typed with a fraction is taken; a whole one stays whole');
  await t.press('.se-foot .se-use');
  t.eq([await t.count('.se-box'), await t.see(() => document.querySelector('#transcript').value), await t.text('#sestat')], [0, '0:11.3\nPrima frase\n0:14.25\nSeconda frase\n0:20\nTerza frase\n', 'the transcript was edited'], 'it goes back into the box as it is now, and the page says so');
  await t.press('#prepare'); await t.move(2000);
  t.has(await t.text('#pinfo'), /3 captions/, 'and the prompt is made of it');
});

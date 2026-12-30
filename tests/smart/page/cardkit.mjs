// SPDX-License-Identifier: GPL-3.0-or-later
/* THE CARD KIT (lib/cardkit.js): the editor that cuts a recording by ear, over a book and over a film; what a card is written as; its
   decks, its preview.  Here nothing really plays: `quiet` keeps what was asked to play, from where, and where it was stopped, and the
   time goes on when the test says.  That it is heard, and a clip the browser records itself: journey/cardkit.mjs.  Scenes: scenes/cardkit.py. */
import { page } from '../stage.mjs';

const PLAY = '.pc-root .pc-play', r2 = x => x.toFixed(2), about = (a, b, by) => Math.abs(a - b) <= by;
/* Playing as a fact and not as a passing of time: __plays = [who, from where]; `goes(t, at)`: it has come as far as `at` */
const quiet = t => t.see(() => {
  const P = HTMLMediaElement.prototype, on = new WeakSet();
  window.__plays = [];
  Object.defineProperty(P, 'paused', {configurable: true, get() { return !on.has(this); }});
  P.play = function () { __plays.push([this.id || this.className, +this.currentTime.toFixed(3)]); if (!on.has(this)) { on.add(this); this.dispatchEvent(new Event('play')); } return Promise.resolve(); };
  P.pause = function () { if (on.delete(this)) this.dispatchEvent(new Event('pause')); };
});
const goes = async (t, at) => { await t.see(([s, at]) => { document.querySelector(s).currentTime = at; }, [PLAY, at]); await t.settle(); };
const state = t => t.see(s => { const a = document.querySelector(s), b = document.querySelector('.pc-cut [data-e="p"]'); return {on: !a.paused, at: +a.currentTime.toFixed(2), says: b.textContent, title: b.title, named: b.getAttribute('aria-label')}; }, PLAY);
/* the last thing asked to play, which is then forgotten */
const asked = t => t.see(() => { const p = __plays.pop() || null; __plays.length = 0; return p && p[1]; });
/* From where to where a press makes it play: it is on just before the end, and stopped at it */
async function stretch(t, end) {
  const from = await asked(t);
  await goes(t, end - 0.1);
  const before = (await state(t)).on;
  await goes(t, end);
  return [from, before, (await state(t)).on];
}
const vals = t => t.see(() => ['.e0', '.e1', '.dur'].map((s, i) => { const e = document.querySelector('.pc-cut ' + s); return i < 2 ? e.value : e.textContent; }));
const kit = async t => { await quiet(t); await t.see(() => new Promise((ok, bad) => { const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = '/lib/cardkit.css'; const s = document.createElement('script'); s.src = '/lib/cardkit.js'; s.onload = ok; s.onerror = bad; document.head.append(l, s); })); await t.settle(); };
/* the editor opened on "wound the clock", or on a word of the film; with other times where they are given */
async function cut(t, which = 'book', span) {
  const g = await t.see(([which, span]) => {
    const ctx = which === 'book' ? [SUBS[0][0], SUBS[0][1]] : [2, 4.6];
    const o = which === 'book' ? {source: {kind: 'book', src: NARR[0].src, cutUrl: '__clip/cut', peaksUrl: '__clip/peaks', narration: NARR[0].id}, guess: ParsehCards.guess(ctx, 35, 9, 22), hint: 'wound', label: '1.1', text: 'wound the clock'}
      : {source: {kind: 'film', src: YTFRANK.media, cutUrl: '/youtube/api/clip', peaksUrl: '/youtube/api/peaks', video: YTFRANK.id}, guess: [1.9, 2.7], hint: 'market', label: '0:02', text: 'The market opens early.'};
    window.__res = undefined;
    ParsehCards.cut({...o, context: ctx, lang: 'en', guess: span || o.guess}).then(r => { window.__res = r; });
    return span || o.guess;
  }, [which, span]);
  await t.settle();
  await t.see(() => { __plays.length = 0; });
  return g;
}
const answered = t => t.see(() => ({open: !!document.querySelector('.pc-root'), res: window.__res}));
const type = async (t, s, e) => { for (const [sel, v] of [['.e0', s], ['.e1', e]]) { await t.fill('.pc-cut ' + sel, v); await t.see(s => document.querySelector(s).focus(), '.pc-cut ' + sel); await t.key('Enter'); } };
/* where the strip and the two edges' lines are, and what seconds it shows */
const strip = t => t.see(() => { const s = document.querySelector('.pc-strip'), r = s.getBoundingClientRect(), sp = [...document.querySelectorAll('.pc-scale span')].map(e => parseFloat(e.textContent)), mid = q => { const b = document.querySelector(q).getBoundingClientRect(); return b.left + b.width / 2; }, a = document.querySelector('.pc-edge0').getBoundingClientRect();
  const left = r.left + s.clientLeft, v0 = sp[0], v1 = sp[sp.length - 1]; return {left, w: s.clientWidth, v0, v1, pps: s.clientWidth / (v1 - v0), x0: mid('.pc-edge0'), x1: mid('.pc-edge1'), top: a.top, bottom: a.bottom, mid: a.top + a.height / 2}; });
/* what is drawn of the sound at each of these seconds */
const drawn = (t, ...secs) => t.see(secs => { const c = document.querySelector('.pc-wave'), sp = document.querySelectorAll('.pc-scale span'), v0 = parseFloat(sp[0].textContent), v1 = parseFloat(sp[sp.length - 1].textContent), y = Math.round(c.height / 2 - 20 * devicePixelRatio);
  return secs.map(s => c.getContext('2d').getImageData(Math.round((s - v0) / (v1 - v0) * c.width), y, 1, 1).data[3] > 0); }, secs);
const whole = t => t.see(() => ['17.62', '1234.56'].map(x => { const i = document.querySelector('.pc-cut .e0'), was = i.value; i.value = x; const r = i.scrollWidth <= i.clientWidth; i.value = was; return r; }));
const at = (more = {}) => ({scene: 'cardkit/book', open: true, ...more});

page('a recording is cut by ear', at(), async t => {
  await kit(t);
  await t.press('#play');
  t.eq(await t.see(() => document.getElementById('audio').paused), false, 'the book is being read out');
  const g = await cut(t), [s, e] = g.map(r2), b = await t.box('.pc-cut');
  t.eq([await t.see(() => document.getElementById('audio').paused), b.left >= 0 && b.top >= 0 && b.right <= b.W && b.bottom <= b.H, await t.see(() => getComputedStyle(document.querySelector('.pc-root')).position)], [true, true, 'fixed'], 'the editor opens over the page, whole on the screen, and the book is silent');
  t.eq([await vals(t), (await t.text('.pc-what')).trim(), await t.text('.pc-cut .who')], [[s, e, r2(e - s) + 's'], 'wound the clock', '1.1'], 'on where the words should be, with the words and their place');
  t.eq([await t.shown('.pc-take'), await t.shown('.pc-again')], [false, false], 'a recording that is a file has nothing to record');
  t.eq(await whole(t), [true, true], 'an edge\'s box has room for the times of a long video');
  t.eq([await drawn(t, 2.3, 1.8), (await t.wrote(/__clip\/peaks/)).length > 0], [[true, false], true], 'the sound is drawn: something where it sounds, nothing where it is silent');

  await t.press('.pc-cut [data-e="s-"]');
  const s1 = +r2(s - 0.1), end1 = Math.min(+e, s1 + 1.5);
  t.eq(await vals(t).then(v => v.slice(0, 2)), [r2(s1), e], '−.1: the start is a tenth of a second earlier');
  t.eq(await stretch(t, end1), [s1, true, false], 'and its first second and a half is played, no further');
  let p = await strip(t);
  await t.drag([p.x1, p.mid], [p.x1 + 60, p.mid]);
  const e2 = +(await vals(t))[1];
  t.near(e2, +e + 60 / p.pps, 0.02, 'the end dragged goes where it is let go');
  t.eq(await stretch(t, e2), [+r2(Math.max(s1, e2 - 1.5)), true, false], 'and its last second and a half is played');
  p = await strip(t);
  await t.page.mouse.click(p.left + (2.2 - p.v0) * p.pps, p.mid); await t.settle();
  t.near((await state(t)).at, 2.2, 0.02, 'a press on the strip goes there');
  await asked(t);
  await t.press('.pc-cut [data-e="sh"]');
  t.near(+(await vals(t))[0], 2.2, 0.02, '◉ puts the start there');
  t.near(await asked(t), 2.2, 0.02, 'and plays from it');
  await t.press('.pc-cut [data-e="rv"]');
  t.eq(await vals(t), [s, e, r2(e - s) + 's'], 'undo goes back to where it opened');

  p = await strip(t);
  await t.page.mouse.move(p.x1, p.mid); await t.page.mouse.down();
  await t.page.mouse.move(p.left + p.w + 20, p.mid, {steps: 10});
  for (let i = 0; i < 6; i++) await t.page.mouse.move(p.left + p.w + 20 + i % 2, p.mid);
  let h = await strip(t);
  t.eq([+(await vals(t))[1], h.v0, h.v1], [p.v1, p.v0, p.v1], 'an end taken past the strip stops at its end, and the strip holds still under the hand');
  await t.page.mouse.up(); await t.settle();
  h = await strip(t);
  t.eq([h.v0, h.v1], [p.v0, +r2(p.v1 + 1)], 'let go, the strip shows a second past it');
  await t.press('.pc-cut [data-e="rv"]');
  h = await strip(t);
  t.eq([h.v0, h.v1], [p.v0, p.v1], 'and undone, the sentence again');
});

page('the editor from the keyboard', at(), async t => {
  await kit(t);
  const [s, e] = (await cut(t)).map(r2);
  await t.see(() => { document.querySelector('.pc-edge1').focus(); });
  await t.key('ArrowRight');
  t.eq((await vals(t))[1], r2(+e + 0.1), 'an arrow moves the edge that has the focus a tenth of a second');
  await t.key('Shift+ArrowLeft');
  t.eq((await vals(t))[1], r2(+e - 0.4), 'with Shift, half a second');
  await t.see(() => { document.querySelector('.pc-cut .e0').focus(); });
  await t.key('ArrowUp');
  t.eq((await vals(t))[0], r2(+s + 0.1), 'in a box, up and down');
  await goes(t, 7.9);
  await goes(t, 2);
  await t.see(() => { document.querySelector('.pc-edge1').focus(); __plays.length = 0; });
  await t.key(' ');
  t.eq([await t.see(() => __plays.map(p => p[0])), await asked(t), await t.see(() => document.getElementById('audio').paused)], [['pc-play'], 2, true], 'Space plays the recording from where it is, and the book hears nothing of it');
  await t.key(' ');
  t.eq((await state(t)).on, false, 'and stops it');
  const left = [];
  for (let i = 0; i < 40; i++) { await t.page.keyboard.press(i % 5 === 4 ? 'Shift+Tab' : 'Tab'); left.push(await t.see(() => !!document.activeElement.closest('.pc-cut'))); }
  t.all(left, x => x, 'Tab never leaves it');
  await t.key('Escape');
  t.eq(await answered(t), {open: false, res: null}, 'Escape puts it away, and there is no clip');
  t.eq(await t.later('the tray'), {}, 'nor in the tray');
});

page('the clip played whole', at(), async t => {
  await kit(t);
  await cut(t, 'book', [1, 3.4]);
  const w = await t.box('.pc-cut [data-e="p"]'), d = await t.box('.pc-cut .dur'), rest = {on: false, says: '▶', title: 'play the clip', named: 'Play the clip'}, on = {on: true, says: '‖', title: 'stop the clip', named: 'Stop the clip'};
  const is = async () => { const { at, ...r } = await state(t); return r; };
  t.eq(await is(), rest, '▶ at rest');
  await t.press('.pc-cut [data-e="p"]');
  t.eq(await is(), on, 'pressed, it is ‖ while it plays');
  t.ok(about((await t.box('.pc-cut [data-e="p"]')).w, w.w, 0.5) && about((await t.box('.pc-cut .dur')).left, d.left, 0.5), 'as wide as it was: what is beside it holds still');
  t.eq([await stretch(t, 3.4), await is()], [[1, true, false], rest], 'from the start of the clip to its end, and then it is ▶ again');
  await t.press('.pc-cut [data-e="e-"]');
  t.eq([await asked(t), await is()], [1.8, {...rest, on: true}], '−.1 on the end plays its last second and a half, and ▶ stays ▶');
  await t.press('.pc-cut [data-e="p"]');
  t.eq([await asked(t), await is()], [1, on], 'pressed during that, the clip is played from its start');
  await goes(t, 3.25);
  t.eq(await is(), on, 'on to its own end');
  await t.press('.pc-cut [data-e="p"]');
  t.eq([await is(), (await state(t)).at], [rest, 3.25], '‖ stops it where it is');
});

page('two edges close together', at(), async t => {
  await kit(t);
  await cut(t);
  const go = async (x, y, dx) => { await t.drag([x, y], [x + dx, y]); return vals(t); };
  await type(t, '2.00', '2.08');
  let p = await strip(t);
  t.ok(p.x1 - p.x0 < 24, 'closer than a finger', p.x1 - p.x0);
  let v = await go(p.x0 + 4, p.top + 7, -40);
  t.ok(v[1] === '2.08' && about(+v[0], 2 - 40 / p.pps, 0.015), 'the knob above takes the start, and it does not jump to the hand', v);
  await type(t, '2.00', '2.08'); p = await strip(t);
  v = await go(p.x1, p.bottom - 7, 40);
  t.ok(v[0] === '2.00' && about(+v[1], 2.08 + 40 / p.pps, 0.015), 'the knob below takes the end', v);
  await type(t, '2.00', '2.08'); p = await strip(t);
  v = await go(p.x0 - 1, p.mid, -30);
  t.ok(v[1] === '2.08' && +v[0] < 1.85, 'between them, the nearer line', v);
  for (const [dx, says] of [[30, 'one on the other, to the right it is the end'], [-30, 'to the left the start']]) {
    await type(t, '2.00', '2.02'); p = await strip(t);
    v = await go((p.x0 + p.x1) / 2, p.mid, dx);
    t.ok(p.x1 - p.x0 < 4 && (dx > 0 ? v[0] === '2.00' && +v[1] > 2.2 : v[1] === '2.02' && +v[0] < 1.8), says, v);
  }
});

page('a clip saved', at(), async t => {
  await kit(t);
  await cut(t);
  await type(t, '1.8', '3.3');
  await t.press('.pc-cut .pc-save');
  const tray = () => t.later('the tray'), [name] = Object.keys(await tray());
  t.has(name, /^wound-[0-9a-f]{6}\.mp3$/, 'it is in the tray, under its words');
  t.eq((await tray())[name], {there: true, lang: 'en', label: '1.1', text: 'wound the clock', duration: 1.5, source: {kind: 'book', book: '/books/english/mini-en', narration: 'n1', url: '/books/english/mini-en/reader/', start: 1.8, end: 3.3}}, 'with where it was cut from');
  t.eq([(await t.text('.pc-name')).trim(), await t.see(() => document.querySelector('.pc-saved-audio').src.split('/').slice(-3).join('/')), await t.see(() => document.activeElement.className)], [name + ' · 1.50 s', 'clips/media/' + name, 'pc-btn pc-save'], 'the editor names it, plays it, and the focus is where it was');
  await t.page.keyboard.press('Tab');
  t.eq(await t.see(() => document.activeElement.className), 'pc-btn pc-use', 'Tab goes on to using it');
  await t.see(() => { window.__keys = 0; window.addEventListener('keydown', () => window.__keys++, true); });
  const deaf = [], stops = new Set();
  for (let i = 0; i < 30; i++) {
    await t.page.keyboard.press('Tab');
    const [where, k] = await t.see(() => { const a = document.activeElement; return [a.tagName + '.' + a.className + (a.dataset.e || ''), __keys]; });
    stops.add(where);
    await t.page.keyboard.press('Shift');
    if (await t.see(() => __keys) === k) deaf.push(where);
  }
  t.eq([deaf, stops.has('BUTTON.pc-hear'), [...stops].some(x => /^(AUDIO|VIDEO)/.test(x))], [[], true, false], 'every place it stops at hears a key, the saved clip\'s ▶ among them');
  await t.see(() => { document.querySelector('.pc-saved-audio').pause(); });
  const ear = () => t.see(() => [document.querySelector('.pc-hear').textContent, document.querySelector('.pc-saved-audio').paused]);
  await t.press('.pc-cut .pc-hear');
  t.eq(await ear(), ['‖', false], 'its ▶ plays the clip that was saved');
  await t.press('.pc-cut .pc-hear');
  t.eq(await ear(), ['▶', true], 'and ‖ pauses it');
  await t.see(() => document.querySelector('.pc-cut').focus());
  await t.key('Enter');
  const got = await answered(t);
  t.eq([got.open, got.res.name, got.res.path, got.res.url, got.res.lang], [false, name, 'audio/' + name, '/clips/media/' + name, 'en'], 'Enter uses it: the editor goes, and the card is given it');

  await cut(t, 'book', [1.8, 3.3]);
  await t.press('.pc-cut .pc-save');
  const first = Object.keys(await tray()).find(n => n !== name);
  await t.press('.pc-cut [data-e="e+"]');
  t.eq([await t.see(() => document.querySelector('.pc-saved').classList.contains('pc-stale')), await t.text('.pc-stat')], [true, 'the edges moved after saving: “use this clip” cuts the clip again'], 'an edge moved after saving: said, the saved clip is not this one');
  await t.press('.pc-cut .pc-use');
  const again = (await answered(t)).res, now = await tray();
  t.eq([again.name !== first, Object.keys(now).sort(), now[again.name].source.end], [true, [name, again.name].sort(), 3.4], 'used, it is cut again, and the first goes from the tray');
  await cut(t);
  await t.press('.pc-cut .pc-save');
  t.eq(Object.keys(await tray()).length, 3, 'one more saved');
  await t.press('.pc-cut .pc-cancel');
  t.eq([await answered(t), Object.keys(await tray()).length], [{open: false, res: null}, 2], 'cancelled, what nobody wanted is not kept');
});

page('a film is cut', at(), async t => {
  await t.open(t.notes.film);
  await kit(t);
  await t.see(() => document.getElementById('film').play());
  await cut(t, 'film');
  t.eq([await t.see(() => document.getElementById('film').paused), (await vals(t)).slice(0, 2), await drawn(t, 2.3, 1.8)], [true, ['1.90', '2.70'], [true, false]], 'the film stands still, and its sound is drawn');
  await t.press('.pc-cut .pc-save');
  await t.press('.pc-cut .pc-use');
  const { res } = await answered(t);
  t.has(res.name, /^market-[0-9a-f]{6}\.mp3$/, 'its clip is used');
  t.eq((await t.later('the tray'))[res.name].source, {kind: 'film', video: 'street-market-a1b2c3', title: 'Street market', url: '/youtube/v/street-market-a1b2c3/#t=1', start: 1.9, end: 2.7}, 'and is known as the film\'s');
});

page('the editor on another device', at({form: 'mobile'}), async t => {
  await kit(t);
  await cut(t);
  t.eq(await drawn(t, 2.3, 1.8), [true, false], 'the sound is drawn');
  for (const s of ['.pc-cut', '.pc-strip', '.pc-cut [data-e="s-1"]', '.pc-cut [data-e="sh"]', '.pc-cut [data-e="e+1"]', '.pc-cut [data-e="rv"]', '.pc-cut .pc-save', '.pc-cut .pc-use']) { const b = await t.box(s); t.ok(b.w > 10 && b.h > 10 && b.left >= 0 && b.top >= 0 && b.right <= b.W && b.bottom <= b.H, s + ' is whole on the screen', b); }
  t.eq([await t.see(() => { const b = document.querySelector('.pc-cut'); return b.scrollWidth <= b.clientWidth; }), await t.sideways() <= 0], [true, true], 'nothing is wider than the screen');
  const rows = await t.see(() => [...document.querySelectorAll('.pc-cut .erow')].filter(r => r.getClientRects().length).map(r => { const m = [...r.children].map(c => { const b = c.getBoundingClientRect(); return (b.top + b.bottom) / 2; }).sort((x, y) => x - y); return m.filter((y, i) => !i || y - m[i - 1] > 10).length; }));
  t.ok(rows[0] === 1 && rows[1] === 1 && rows[2] <= 2, 'each row keeps to its line', rows);
  t.eq(await whole(t), [true, true], 'an edge\'s box has room for a long video\'s times');
  const finger = async (x, y, dx) => { const at = (type, x) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints: x === null ? [] : [{x, y}]}); await at('touchStart', x); for (let k = 1; k <= 5; k++) await at('touchMove', x + dx * k / 5); await at('touchEnd', null); await t.settle(); return vals(t); };
  const was = await vals(t);
  let p = await strip(t), v = await finger(p.x0, p.mid, -40);
  t.near(+was[0] - v[0], 40 / p.pps, 0.03, 'a finger drags the start');
  for (const dx of [40, -40]) {
    await type(t, '2.00', '2.03'); p = await strip(t);
    v = await finger((p.x0 + p.x1) / 2, p.mid, dx);
    t.ok(dx > 0 ? v[0] === '2.00' && +v[1] > 2.3 : v[1] === '2.03' && +v[0] < 1.7, dx > 0 ? 'of two lines one on the other, to the right it takes the end' : 'to the left the start', v);
  }
});

page('the editor where ffmpeg is not', at({scene: 'cardkit/no ffmpeg', refusals: [/__clip\/peaks$/]}), async t => {
  await kit(t);
  await cut(t);
  t.eq(await t.see(() => ['pc-plain', 'pc-drawn'].map(c => document.querySelector('.pc-strip').classList.contains(c))), [true, false], 'the strip is plain: no sound is drawn');
  await t.press('.pc-cut [data-e="s-"]');
  t.ok(await asked(t) > 0, 'its edges are moved and heard all the same');
});

const CARDS = clip => ({
  vocab: [{fa: 'wound', kana: '', tr: 'waʊnd', en: 'turned (a key)', context: 'The old man\nwound the clock', notes: 'wind · wound · wound\nnot the noun wound', source: {label: 'The Clock — 1.1', url: 'http://127.0.0.1/books/#p1'}, dir: 'both', image: null, audio: {side: 'front', path: 'audio/' + clip}}, 'vocab'],
  opposites: [{fa: 'old', tr: 'oʊld', opp: 'young', opp_tr: 'jʌŋ', notes: '|', source: {label: 'no link here', url: '/books/'}, dir: 'reverse', audio: {side: 'back', path: 'audio/' + clip}}, 'opposites'],
  jolly: [{jolly: {'front-primary': `[wound]{tl}\n\n![the word](audio/${clip})`, 'front-secondary': 'waʊnd', 'back-primary': '| form | sound |\n|---|---|\n| wind | waɪnd |\n| wound | waʊnd |', 'back-secondary': '- the past of *wind*\n- not the noun\n\n> a box on the card'}}, 'jolly'],
  forward: [{fa: 'clock', en: 'a thing that tells the time', dir: 'forward'}, 'vocab'],
  random: [{fa: 'clock', en: 'a thing that tells the time', dir: 'both-random'}, 'vocab'],
  repeat: [{fa: 'clock', en: 'a thing that tells the time', dir: 'both-repeat'}, 'vocab'],
  persian: [{fa: 'حرف بزنم.', en: 'to talk', context: 'امروز میخوام حرف بزنم.\nدر باره همه چیزهایی که دارم.'}, 'vocab'],
});
const written = (body, kind = 'vocab') => `:::exercise flashcard\ncard-type: ${kind}\n${body}\n:::\n`;
const WRITES = clip => ({
  vocab: written(`target: [wound]{tl}\ntransliteration: waʊnd\nmeaning: turned (a key)\ncontext: |\n  [The old man]{tl}\n  [wound the clock]{tl}\nnotes: |\n  wind · wound · wound\n  not the noun wound\nsource: [The Clock — 1.1](http://127.0.0.1/books/#p1)\nfront-audio: audio/${clip}\ndirection: both-repeat`),
  opposites: written(`target: [old]{tl}\ntransliteration: oʊld\nopposite: [young]{tl}\nopposite-transliteration: jʌŋ\nnotes: |\n  |\nsource: no link here\nback-audio: audio/${clip}\ndirection: reverse`, 'opposites'),
  jolly: written(`front-primary: |\n  [wound]{tl}\n\n  ![the word](audio/${clip})\nfront-secondary: waʊnd\nback-primary: |\n  | form | sound |\n  |---|---|\n  | wind | waɪnd |\n  | wound | waʊnd |\nback-secondary: |\n  - the past of *wind*\n  - not the noun\n\n  > a box on the card`, 'jolly'),
  forward: written('target: [clock]{tl}\nmeaning: a thing that tells the time'),
  random: written('target: [clock]{tl}\nmeaning: a thing that tells the time\ndirection: both-random'),
  repeat: written('target: [clock]{tl}\nmeaning: a thing that tells the time\ndirection: both-repeat'),
  persian: written('target: [حرف بزنم.]{tl}\nmeaning: to talk\ncontext: |\n  [امروز میخوام حرف بزنم.]{tl}\n  [در باره همه چیزهایی که دارم.]{tl}'),
});

page('what a card is written as', at(), async t => {
  await kit(t);
  t.eq(await t.see(() => [[[10, 20], 100, 25, 50], [[0.1, 1], 10, 0, 1], [[5, 5.1], 10, 5, 5, 0], [[5, 6], 10, 9, 10, 1], [[4, 6], 0, 0, 0]].map(a => ParsehCards.guess(...a).map(x => +x.toFixed(4)))),
    [[12.38, 15.12], [0, 0.31], [5.05, 5.25], [4.9, 6.3], [3.88, 6.12]], 'where words are heard: their share of the sentence and a little more; never before 0, never too short, never far from it, and with nothing to count the whole of it');
  await cut(t);
  await t.press('.pc-cut .pc-use');
  const clip = (await answered(t)).res.name, wants = WRITES(clip), wrote = await t.see(cards => Object.fromEntries(Object.entries(cards).map(([k, a]) => [k, ParsehCards.markdown(...a)])), CARDS(clip));
  for (const k of Object.keys(wants)) t.eq(wrote[k], wants[k], `${k}: every field in its place`);
  const html = {};
  for (const [k, md] of Object.entries(wrote)) { const r = (await t.post('/clips/api/preview', {markdown: md, lang: k === 'persian' ? 'fa' : 'en'})); html[k] = r.html || ''; t.eq([r.ok, /class="ex-flashcard/.test(html[k]), /ex-invalid/.test(html[k])], [true, true, false], `${k}: the studio reads it as a card`); }
  t.eq([html.vocab.includes(`src="/clips/media/audio/${clip}"`), /ex-card-play/.test(html.vocab), html.jolly.includes(`/clips/media/audio/${clip}`)], [true, true, true], 'with its recording from the tray');
  t.eq([/ex-card-blocks[^>]*>\s*<div class="tablewrap"><table/, /ex-card-blocks[^>]*>\s*<ul>/, /<div class="box"><p>a box on the card<\/p><\/div>/].map(r => r.test(html.jolly)), [true, true, true], 'a free card keeps its table, its list and its box');
  const inDeck = (await t.post('/clips/api/preview', {markdown: wrote.repeat, lang: 'en', in_deck: true})).html;
  t.eq([html.vocab, html.repeat, inDeck].map(h => /ex-card-note/.test(h)), [true, true, false], 'one asked both ways says so in a document, and in a deck it does not');
});

page('a card put in a deck', at({refusals: [/\/items$/, /api\/decks$/]}), async t => {
  await kit(t);
  const got = await t.see(async ([one, both]) => {
    const deck = await ParsehCards.newDeck('Cardkit test', 'en'), pair = await ParsehCards.newDeck('Cardkit pair', 'en'), origin = {book: '/books/english/mini-en', label: '1.1', url: '/books/english/mini-en/reader/#p1', title: 'The Clock and the Wind'};
    const add = async (d, md, o, force) => { const r = await ParsehCards.add(d.path, md, o, force); return {ok: r.ok, n: r.items && r.items.length, why: r.conflict || '', says: r.error || ''}; };
    return {path: deck.path, list: (await ParsehCards.decks('en')).map(d => d.path), one: await add(deck, one, origin), again: await add(deck, one, origin), forced: await add(deck, one, origin, true), bad: await add(deck, ':::exercise flashcard\ncard-type: jolly\n:::\n', null), pair: await add(pair, both, origin), unnamed: await ParsehCards.newDeck('', 'en').then(() => '', e => e.message)};
  }, [WRITES().forward, WRITES().repeat]);
  t.eq([got.path, got.list.includes(got.path)], ['english/cardkit-test', true], 'a deck is made, and is among the decks');
  t.eq([got.one, got.pair], [{ok: true, n: 1, why: '', says: ''}, {ok: true, n: 2, why: '', says: ''}], 'a card goes in; one asked both ways is two');
  t.eq([got.again.ok, got.again.why, /already/.test(got.again.says), got.forced.ok], [false, 'duplicate', true, true], 'the same again is said to be there already, and goes in when it is wanted twice');
  t.eq([got.bad.ok, got.bad.why, got.bad.says !== '', got.unnamed !== ''], [false, '', true, true], 'a card that is none, and a deck with no name: refused, and why');
  t.eq(await t.later('the decks'), {'cardkit-pair': 2, 'cardkit-test': 2}, 'and so they are on the disk');
});

const framed = async (t, id, md) => { await t.see(async ([id, md]) => { const f = document.createElement('iframe'); f.id = id; f.style.cssText = 'position:fixed;left:10px;top:150px;width:560px;height:430px;z-index:500'; document.body.append(f); await ParsehCards.preview(md, 'en', f); }, [id, md]); await t.settle(); };
const card = (t, id) => t.see(id => { const f = document.getElementById(id), d = f.contentDocument, c = d.querySelector('.ex-flashcard'), s = f.contentWindow.getComputedStyle(c); return {turned: c.classList.contains('flipped'), back: !c.querySelector('.ex-card-back').hidden, studio: typeof f.contentWindow.bindExercises, hand: s.cursor, round: s.borderTopLeftRadius, table: !!c.querySelector('.ex-card-back table'), sandbox: f.getAttribute('sandbox')}; }, id);
const inFrame = async (t, id, sel, corner) => { const [x, y] = await t.see(([id, sel, corner]) => { const f = document.getElementById(id), a = f.getBoundingClientRect(), b = f.contentDocument.querySelector(sel).getBoundingClientRect(); return corner ? [a.left + b.left + 5, a.top + b.top + 5] : [a.left + b.left + b.width / 2, a.top + b.top + b.height / 2]; }, [id, sel, corner]); await t.page.mouse.click(x, y); await t.settle(); };

page('a card shown before it is kept', at(), async t => {
  await kit(t);
  await framed(t, 'one', WRITES('none.mp3').jolly.replace(/\n\n {2}!\[the word\]\(audio\/none\.mp3\)/, ''));
  t.eq(await card(t, 'one'), {turned: false, back: false, studio: 'function', hand: 'pointer', round: '14px', table: true, sandbox: 'allow-same-origin allow-scripts'}, 'drawn as the studio draws it, in a frame of its own');
  await inFrame(t, 'one', '.ex-card-front', true);
  t.eq(await card(t, 'one').then(c => [c.turned, c.back]), [true, true], 'pressed, it is turned');
});

page('a card shown without the studio\'s script', at(), async t => {
  await kit(t);
  const h = t.holdAnswer(/studio\/static\/app\.js/, {lose: 'before'});
  await framed(t, 'two', ':::exercise flashcard\ncard-type: jolly\nfront-primary: wound[^1]\nback-primary: a hurt\n:::\n\n[^1]: an injury\n');
  await inFrame(t, 'two', '.fnref');
  t.eq(await card(t, 'two').then(c => [c.studio, c.turned]), ['undefined', false], 'the number of a note pressed: the card is not turned');
  await inFrame(t, 'two', '.ex-card-front', true);
  t.eq(await card(t, 'two').then(c => c.turned), true, 'the card pressed: it is');
  await h.go();
});

page('the small ones of the kit', at(), async t => {
  await kit(t);
  const r = await t.see(async () => {
    const was = Parseh.copy, got = []; Parseh.copy = (...a) => { got.push(...a); return Promise.resolve(true); };
    const ok = await ParsehCards.copy(':::exercise flashcard\n:::\n'); Parseh.copy = was;
    const c = document.createElement('canvas'); c.width = 8; c.height = 6; c.getContext('2d').fillRect(0, 0, 8, 6);
    const f = await ParsehCards.uploadFrame(c.toDataURL('image/png'), 'a frame', 'en');
    return {ok, got, kind: f.kind, path: f.path, first: [...new Uint8Array(await (await fetch(f.url)).arrayBuffer())].slice(0, 4), can: [ParsehCards.canRecord(), ParsehCards.canRecord(NARR[0].src), ParsehCards.canRecord('https://example.com/a.mp3')]};
  });
  t.eq([r.ok, r.got], [true, [':::exercise flashcard\n:::\n', true]], 'a card is copied as it is written');
  t.eq([r.kind, /^images\/a-frame-[0-9a-f]{6}\.png$/.test(r.path), r.first], ['image', true, [0x89, 0x50, 0x4e, 0x47]], 'a picture is kept in the tray');
  t.eq(r.can, [true, true, false], 'the browser can record what is this computer\'s, and nothing else');
});

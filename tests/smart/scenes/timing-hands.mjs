// SPDX-License-Identifier: GPL-3.0-or-later
/* The sheet of the timings (lib/timeline.js), read and worked as a person does: the lines of the strip, the times in its boxes, the box of seconds beside «estimate the rest». */
export const X = n => `[data-x="${n}"]`, band = i => `.tl-band[data-i="${i}"]`, step = (edge, by) => `.tl-row[data-edge="${edge}"] [data-e="${edge}${by}"]`, box = edge => `.tl-row[data-edge="${edge}"] .tl-at`;
export const BOOK = {t0: [.8, 3.9, 5.2, 6.5], t1: [3.9, 5.2, 6.5, 7.8], gaps: 0};
/* every piece's two numbers as the strip shows them, the view on the whole recording: reading them takes up no piece */
export const lines = t => t.see(() => {
  const ls = [...document.querySelectorAll('.tl-edge')].map(e => ({who: e.dataset.who, t: +e.getAttribute('aria-valuenow')})), n = document.querySelectorAll('.tl-band').length;
  let k = 0; const t0 = [ls[k++].t], t1 = [];
  for (let i = 0; i < n; i++) { t1.push(ls[k++].t); if (i + 1 < n) t0.push(k < ls.length && ls[k].who === 's' ? ls[k++].t : t1[i]); }
  return {t0, t1, gaps: document.querySelectorAll('.tl-gap').length};
});
export const stat = t => t.see(() => { const s = document.querySelector('.tl-stat'); return [s.textContent, s.classList.contains('tl-bad')]; });
export const on = t => t.see(() => ['by-text', 'by-sound'].map(x => document.querySelector(`[data-x="${x}"]`).getAttribute('aria-pressed') === 'true'));
export const off = (t, ...xs) => t.see(xs => xs.map(x => document.querySelector(`[data-x="${x}"]`).disabled), xs);
export const inHand = t => t.see(() => document.querySelector('.tl-now .tl-say').textContent.split(' ')[0]);
export const span = async t => parseFloat(await t.text('.tl-span'));
export const secs = (t, edge) => t.see(s => document.querySelector(s).value.split(':').reduce((a, b) => a * 60 + +b, 0), box(edge));
export const put = async (t, edge, v) => { await t.fill(box(edge), v); await t.key('Enter'); await t.blur(); };
export const sheet = async (t, opener) => { await t.press(opener); await t.press(X('all')); };
export const shut = async t => { await t.key('Escape'); if (await t.count('.tl-root')) throw Error('the sheet did not shut'); };
export const seconds = async (t, v) => { await t.fill('.tl-nx-in', v); await t.key('Enter'); };
/* how tall the drawn sound stands at some seconds, in parts of the strip's height */
export const tall = (t, ...at) => t.see(at => {
  const c = document.querySelector('.tl-wave'), g = c.getContext('2d'), [a, b] = [...document.querySelectorAll('.tl-t')].map(n => n.textContent.split(':').reduce((x, y) => x * 60 + +y, 0));
  return at.map(s => { const d = g.getImageData(Math.max(0, Math.min(c.width - 1, Math.round((s - a) / (b - a) * c.width))), 0, 1, c.height).data; let n = 0; for (let y = 3; y < d.length; y += 4) if (d[y]) n++; return n / c.height; });
}, at);
/* SIX PIECES WHOSE EVERY NUMBER IS KNOWN, the sheet opened from the page's own ParsehTimeline.  Their texts have 4, 8, 4, 12, 2 and 12 letters, all that «by the text» looks at.  What
   stands in for the server answers what it was asked, at once or (`held`) when the test says `answers(t)`: 'even' shares the stretch out, 'tail' leaves its last fifth to nobody, 'over' ends past its end. */
export const SIX = {texts: ['zero', 'aaaaaaaa', 'bbbb', 'cccccccccccc', 'dd', 'eeeeeeeeeeee'], t0: [.5, 3, 6, 8, 12, 13], t1: [3, 6, 8, 12, 13, 20], dur: 20};
export const six = async (t, o) => {
  await t.see(o => {
    if (document.querySelector('.tl-root')) document.querySelector('[data-x="cancel"]').click();
    localStorage.setItem('tl_estimate_by', o.by); window.__asked = []; window.__saved = 0;
    const S = o.set;
    ParsehTimeline.open({title: 'six pieces', kind: o.kind, duration: S.dur, marks: S.texts.map((x, i) => ({key: 'k' + i, label: 'p' + i, text: x, t0: S.t0[i], t1: o.kind === 'point' ? null : S.t1[i]})),
      peaks: (a, b, n) => Promise.resolve(o.peaks === 'none' || (o.peaks === 'later' && !window.__drawn) ? null : {ok: true, peaks: new Array(n).fill(.4), start: a, end: b}),
      estimate: o.estimate === false ? undefined : q => { window.__asked.push(q);
        const n = q.texts.length, T = o.shape === 'tail' ? q.start + (q.end - q.start) * .8 : q.end, at = k => q.start + (T - q.start) * k / n;
        const said = {ok: true, method: 'wavealign', confidence: .5, anchored: 1, boundaries: n - 1, words: n, pieces: q.texts.map((_, k) => ({t0: at(k), t1: o.shape === 'over' && k === n - 1 ? q.end + .7 : at(k + 1), confidence: .5}))};
        return o.held ? new Promise(go => { window.__answer = () => go(said); }) : Promise.resolve(said); },
      wave: o.peaks === 'later' ? {why: '', run: () => { window.__drawn = true; return Promise.resolve({rate: 20, peaks: [.4, .4]}); }} : null,
      save: () => { window.__saved++; return Promise.resolve(); }, play: () => {}, stop: () => {}, now: () => null});
  }, {kind: 'span', by: 'sound', set: SIX, ...o});
  await t.settle(); if (o.set?.texts.length !== 0) await t.press(X('all'));
};
export const answers = async t => { await t.see(() => { window.__answer(); }); await t.settle(); };
export const asked = t => t.see(() => window.__asked.map(q => [q.start, q.end, q.texts]));
/* one estimate over the six: a piece taken up (with its END in hand, edge 'e'), the seconds typed, and E */
export const estimated = async (t, o) => {
  await six(t, o); for (let i = 0; i < (o.sel || 1); i++) await t.key('.', {settle: false});
  if (o.edge === 'e') { await t.press(step('e', '+1')); await t.press(step('e', '-1')); }
  if (o.n !== undefined) await seconds(t, String(o.n));
  if (o.press) await t.press(X('rest')); else await t.key('e');
  const {t0, t1, gaps} = await lines(t), [said, bad] = await stat(t);
  return {t0, t1, gaps, said, bad, asked: await asked(t)};
};

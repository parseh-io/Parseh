// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LINKS AT THE FOOT OF PARSEH'S OWN PAGES, as they are drawn (lib/author.py): the first page in both interfaces, Settings, the licences, the guide; in the three themes, from the narrowest
   telephone up, and from right to left.  That nothing is asked of any of these addresses is the stage's own rule.  Where else the name may stand: fn/hub-signature.py. */
/* global Parseh, Guide */
import { page } from '../stage.mjs';
import { faint } from '../scenes/speech-hands.mjs';

const WORDS = ['GitHub', 'parseh.io', 'imbrunoursino.net'], LINE = WORDS.join(' · ');
/* the links of `foot`: their words, in sight, inside the window, one beside the other, the finger's height; and what the foot says */
const drawn = async (t, foot, finger) => {
  await t.bring(foot + ' a[href^="https://"]:last-of-type');
  const got = await t.see(([foot, finger]) => { const f = document.querySelector(foot), all = [...f.querySelectorAll('a[href^="https://"]')], R = all.map(a => a.getBoundingClientRect());
    return {words: all.map(a => a.textContent), wrong: all.filter((a, i) => { const r = R[i], h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !(h && a.contains(h)) || r.left < 0 || r.right > innerWidth || r.height < finger; }).map(a => a.textContent),
      over: R.some((a, i) => R.some((b, j) => i < j && a.left < b.right - .5 && b.left < a.right - .5 && a.top < b.bottom && b.top < a.bottom)), says: f.innerText.replace(/\s+/g, ' ').trim()}; }, [foot, finger]);
  return {...got, sideways: await t.sideways(), faint: await faint(t, foot + ' a[href^="https://"]', 4.5)};
};
const RIGHT = {wrong: [], over: false, sideways: 0, faint: []};
const foot = async (t, where, sel, {finger = 0, words = WORDS, says = LINE, themes = ['light', 'dark', 'sepia'], set = v => Parseh.theme.set(v)} = {}) => {
  for (const theme of themes) {
    await t.see(set, theme); await t.settle();
    const {words: w, says: s, ...how} = await drawn(t, sel, finger);
    t.eq([w, how], [words, RIGHT], `${where}, ${theme}: the links are there, each to be read and pressed`);
    t.ok(s.endsWith(says), `${where}, ${theme}: and the foot ends with them`, s);
    if (words.length === 3) t.lacks(s, /Bruno|Ursino(?!\.net)/, `${where}, ${theme}: with no name of a person`);
  }
};
const hub = (name, o, fn) => page('the foot of ' + name, {scene: 'device/every door', open: true, ...o}, fn);

for (const form of ['desk', 'mobile']) hub('the first page: ' + form, {form}, async t => {
  await t.see(() => Parseh.mode.set('browser'));
  await foot(t, 'the browser\'s', '.hub-browser .foot');
  await t.see(() => { document.documentElement.dir = 'rtl'; });
  await foot(t, 'from right to left', '.hub-browser .foot', {themes: ['light']});
});
for (const width of [320, 340, 360, 375, 390, 412, 430, 1280]) hub(`the first page, mobile, ${width} wide`, {form: width === 1280 ? 'desk' : 'mobile'}, async t => {
  await t.see(() => Parseh.mode.set('mobile'));
  await t.resize(width, 844);
  await foot(t, String(width), '.hub-mobile .m-by', {finger: 48, themes: [320, 390, 430, 1280].includes(width) ? undefined : ['light']});
  t.eq(await t.see(() => { const q = s => document.querySelector('.hub-mobile ' + s).getBoundingClientRect(); return q('.m-ver').bottom <= q('.m-by').top + .5; }), true, 'under the version');
  await t.see(() => { document.documentElement.dir = 'rtl'; });
  await foot(t, 'from right to left', '.hub-mobile .m-by', {finger: 48, themes: ['light']});
  if (width === 390) t.eq(await t.see(() => { const x = [...document.querySelectorAll('.hub-mobile .m-by a')].map(a => a.getBoundingClientRect().left); return x[0] > x[1] && x[1] > x[2]; }), true, 'the first is on the right');
});
for (const form of ['desk', 'mobile']) hub('Settings and the licences: ' + form, {form, open: '/settings/'}, async t => {
  await foot(t, 'Settings', '.settings > p.foot');
  t.eq(await t.see(() => document.querySelector('.settings > p.foot').getBoundingClientRect().top >= document.querySelector('.settings .doors').getBoundingClientRect().bottom), true, 'under its doors');
  for (const other of ['/settings/network/', '/settings/update/', '/settings/reading-help/']) { await t.open(other); t.eq(await t.count('a[aria-label="Parseh on GitHub"], a[href="https://imbrunoursino.net/"]'), 0, other + ' has none'); }
  await t.open('/licences/');
  await foot(t, 'the licences', 'main.notices p.by', {words: ['GitHub', 'imbrunoursino.net'], says: 'Copyright © 2026 Bruno Ursino, the author of Parseh — GitHub · imbrunoursino.net'});
});
for (const form of ['desk', 'mobile']) for (const [name, path] of [['its front page', '/guide/'], ['a page of it', '/guide/site/getting-started/the-hub.html']])
  page(`the foot of the guide, ${name}: ${form}`, {scene: 'guide/served', form, open: path}, async t => {
    await foot(t, name, 'footer.g-foot', {finger: 24, set: v => { localStorage.setItem('parseh_theme', v); Guide.theme.apply(); }});
    t.eq([await t.count('footer.g-foot'), await t.text('.g-top .g-brand .g-name'), /Chorus/.test(await t.see(() => getComputedStyle(document.querySelector('.g-top .g-brand .g-name')).fontFamily))], [1, 'Parseh guide', false], 'one foot; and the guide\'s own name is not in the letters of Parseh\'s');
  });

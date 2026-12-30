// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TWO LOOKUPS AT HAND (lib/lookupboth.js): chosen per language in the Settings, and under every answer of a dictionary
   the other lookup's, asked for by a press or, where "both" is chosen, there where the two differ.  The Dictionary, a
   book's panel, the app's edit sheet, a book whose reader is older than all this.  What each lookup answers:
   fn/dictionary-both.py.  The dictionaries, small and made: scenes/dictionary-both.py. */
import { page } from '../stage.mjs';

const SILENT = {refusals: [/timings\.json/]};           // the book has no recording
const DIFFER = 'نِمی سوزانَند.', AGREE = 'هَنوز چِشمَم';
const THEMES = [['light', {}], ['dark', {dark: true, storage: {parseh_theme: 'dark'}}]];
const PLACES = [['desk', '', {form: 'desk'}], ['phone', ', the app', {form: 'phone'}]];

const choose = (t, code, v) => t.post('/__prefs', {settings: {['dict_lookup:' + code]: {v}}, by: 'test'});
const kept = async (t, code) => (((await t.get('/__prefs')).settings || {})['dict_lookup:' + code] || {}).v || '';
/* the theme is a synced setting, and the app has one of its own: put where the page reads it, before it is opened */
const theme = (t, v) => t.post('/__prefs', {settings: {parseh_theme: {v}}, by: 'test'});
/* the ink of the first element of `sel` on the ground under it, as a ratio of contrast */
const contrast = (t, sel) => t.see(sel => {
  const e = [...document.querySelectorAll(sel)].find(x => x.getClientRects().length); if (!e) return 0;
  const rgb = c => c.match(/[\d.]+/g).map(Number), clear = c => { const v = rgb(c); return v.length > 3 && v[3] === 0; };
  let g = e; while (g && clear(getComputedStyle(g).backgroundColor)) g = g.parentElement;
  const lum = c => { const v = rgb(c).slice(0, 3).map(x => { x /= 255; return x <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
  const a = lum(getComputedStyle(e).color), b = g ? lum(getComputedStyle(g).backgroundColor) : 1;
  return (Math.max(a, b) + .05) / (Math.min(a, b) + .05);
}, sel);
const readable = async (t, sel, name) => { const r = await contrast(t, sel); t.ok(r >= 4.5, name, r); };
/* in the window, and in the panel that holds it with nothing to push sideways for */
const inside = async (t, sel, name) => { const b = await t.box(sel), over = await t.see(s => { let n = 0; for (let e = document.querySelector(s); e; e = e.parentElement) if (getComputedStyle(e).overflowX !== 'visible') n = Math.max(n, e.scrollWidth - e.clientWidth); return n; }, sel);
  t.ok(b && b.left >= 0 && b.right <= b.W + .5 && over <= 1, name, {...b, over}); };
const line = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ').trim();

/* ---------------- the choice, in the Settings */
const ONE = w => `Words are looked up by the ${w} one.`;
const BOTH = /both answers are given where they differ, the default one first\. .*take one: the default\./;
const UNFINISHED = 'The new lookup for Persian is not finished yet: the established one is the default.';
const FRENCH = 'The new lookup for French is complete: it is the default (the new one here); for a word you tap in a book or a video, the established one answers unless you choose “new” or “both” here, whatever its default elsewhere.';

page('dictionary: which lookup, chosen on the computer', {scene: 'dictionary-both/settings', open: true}, async t => {
  const card = code => t.press(`[data-open="${code}"]`);
  for (const c of ['fa', 'fr', 'en', 'tr']) await card(c);
  const SEL = 'select[data-lookup="fa"]', SAID = '[data-lookup-said="fa"]', now = () => t.see(s => document.querySelector(s).value, SEL);
  t.has(await line(t, '[data-lookup-line="fa"]'), 'Dictionary lookup for Persian', 'the line says what is chosen, and for which language');
  t.eq(await t.see(s => [...document.querySelector(s).options].map(o => o.value), SEL), ['established', 'new', 'both'], 'three to choose from');
  t.has(await t.text(SEL + ' option[value="new"]'), 'still being improved', 'the unfinished one says that it is still being improved');
  t.eq(await now(), 'established', 'nothing chosen: Persian stands on its default');
  t.has(await line(t, SAID), UNFINISHED, 'and says that its new lookup is not finished');
  t.eq(await t.see(() => document.querySelector('select[data-lookup="fr"]').value), 'new', 'French stands on its own, the new one');
  t.has(await line(t, '[data-lookup-said="fr"]'), FRENCH, 'French says that its new lookup is complete, and that the panels keep the other');
  t.ok(await t.count('[data-lang-card="en"]') && !await t.count('select[data-lookup="en"]'), 'English, with one lookup only, has nothing to choose');
  for (const v of ['both', 'new', 'established']) {
    await t.choose(SEL, v);
    t.eq(await kept(t, 'fa'), v, `"${v}" is kept`);
    t.eq(await kept(t, 'fr'), '', `"${v}" is kept for Persian alone`);
    await t.reload();
    await card('fa');
    t.eq(await now(), v, `"${v}" is shown as chosen when the page is opened again`);
    t.has(await line(t, SAID), v === 'both' ? BOTH : ONE(v), `"${v}" is said in a sentence`);
  }
});

page('dictionary: which lookup, chosen in the app', {scene: 'dictionary-both/settings, the app', form: 'phone', open: true}, async t => {
  const chip = v => `[data-lookup-set="fa:${v}"]`, SAID = '[data-lookup-said="fa"]';
  const now = () => t.see(() => [...document.querySelectorAll('[data-lookup-set^="fa:"][aria-checked="true"]')].map(e => e.dataset.lookupSet.slice(3)));
  t.eq(await t.see(() => [...document.querySelectorAll('[data-lookup-set^="fa:"]')].map(e => e.dataset.lookupSet.slice(3))), ['established', 'new', 'both'], 'app: three to choose from');
  t.eq(await now(), ['established'], 'app: nothing chosen, Persian stands on its default');
  t.has(await line(t, SAID), UNFINISHED, 'app: and says that its new lookup is not finished');
  t.has(await line(t, '[data-lookup-said="fr"]'), FRENCH, 'app: French says that its new lookup is complete, and that the panels keep the other');
  for (const v of ['both', 'new', 'established']) {
    await t.press(chip(v));
    t.eq(await kept(t, 'fa'), v, `app: "${v}" is kept`);
    t.eq(await now(), [v], `app: "${v}" is shown as chosen`);
    t.has(await line(t, SAID), v === 'both' ? BOTH : ONE(v), `app: "${v}" is said in a sentence`);
    if (v === 'both') await inside(t, SAID, 'app: the sentence is inside the window');
  }
});

/* a language whose default hangs on its word analyzer (Turkish) */
for (const [form, app, opts] of PLACES) for (const here of [false, true])
  page(`dictionary: the lookup that goes with a word analyzer, ${form}, ${here ? 'installed' : 'not installed'}`, {scene: `dictionary-both/settings${here ? ' with an analyzer' : ''}${app}`, open: true, ...opts}, async t => {
    if (!app) for (const c of ['tr', 'fa', 'fr']) await t.press(`[data-open="${c}"]`);
    const RULE = '[data-lookup-rule="tr"]', said = await line(t, RULE), is = `${form}, ${here ? 'installed' : 'not installed'}: `;
    const now = () => t.see(app => app ? document.querySelector('[data-lookup-set^="tr:"][aria-checked="true"]').dataset.lookupSet.slice(3) : document.querySelector('select[data-lookup="tr"]').value, !!app);
    t.has(said, 'By default Turkish uses the new lookup where its word analyzer is installed.', is + 'the rule is said');
    t.has(said, here ? /It is installed on this (computer|device)\./ : app ? 'not in this version of the app' : 'It is not installed on this computer', is + 'and whether the analyzer is here');
    if (!app) t.eq(await t.count(RULE + ' a[href="/settings/analysis/"]'), here ? 0 : 1, is + 'the way to fetch it, only where it is missing');
    t.eq(await now(), here ? 'new' : 'established', is + 'the default shown follows');
    t.eq(await t.see(() => [...document.querySelectorAll('[data-lookup-rule]')].map(e => e.dataset.lookupRule)), ['tr'], is + 'no other language says it');
    await inside(t, RULE, is + 'the line is inside the window');
    const other = here ? 'established' : 'new';
    if (app) await t.press(`[data-lookup-set="tr:${other}"]`); else await t.choose('select[data-lookup="tr"]', other);
    await t.reload();
    if (!app) await t.press('[data-open="tr"]');
    t.eq(await now(), other, is + "a person's own choice wins");
    t.ok(await t.count(RULE), is + 'and the rule is still said');
  });
for (const [name, more] of THEMES) for (const [form, app, opts] of PLACES)
  page(`dictionary: the choice of a lookup is read, ${form}, ${name}`, {scene: 'dictionary-both/settings' + app, ...opts, ...more}, async t => {
    await theme(t, name);
    await t.open(app ? '/m/settings/languages/' : '/settings/reading-help/');
    if (!app) for (const c of ['fa', 'tr']) await t.press(`[data-open="${c}"]`);
    await readable(t, '[data-lookup-said="fa"]', `${form}, ${name}: what is chosen can be read`);
    await readable(t, '[data-lookup-rule="tr"]', `${form}, ${name}: the rule can be read`);
    if (!app) await readable(t, '[data-lookup-rule="tr"] a', `${form}, ${name}: its link can be read`);
  });

/* ---------------- under an answer.  `at`: the block that holds it; `show(which)`: the page asked about `which`, anew */
const CAP = {established: 'The established lookup', new: 'The new lookup'};
async function under(t, is, at, used, show) {
  const other = used === 'new' ? 'established' : 'new', LKB = at + ' .lkb';
  await show('differ');
  t.eq(await t.attr(LKB, 'data-lookup-both'), used, `${is}the answer is the ${used} lookup's`);
  t.eq(await t.texts(LKB + ' .lkb-ask'), ['What the other lookup finds'], `${is}the other lookup is one press away`);
  t.eq(await t.count(LKB + ' .lkb-head'), 0, `${is}and says nothing before it`);
  if (t.size.mouse !== true) t.eq(await t.small(LKB), [], `${is}the button is a finger's size`);
  await readable(t, LKB + ' .lkb-ask', `${is}the button can be read`);
  await t.press(LKB + ' .lkb-ask');
  t.eq(await t.texts(LKB + ' .lkb-head'), [CAP[other] + ' finds:'], `${is}pressed, it says whose answer comes`);
  const rows = await t.see(s => [...document.querySelectorAll(s)].flatMap(e => [...e.children]).filter(e => !e.classList.contains('lkb-head')).map(e => e.textContent), LKB);
  await readable(t, LKB + ' .lkb-head', `${is}the heading can be read`);
  await inside(t, LKB, `${is}the answer is inside the window`);
  await show('agree');
  await t.press(LKB + ' .lkb-ask');
  t.eq(await t.texts(LKB + ' .lkb-same'), [CAP[other] + ' finds the same.'], `${is}where the two agree, it says so`);
  await readable(t, LKB + ' .lkb-same', `${is}and that can be read`);
  return rows.join(' ');
}
async function beside(t, is, at, used, show) {
  const LKB = at + ' .lkb', other = used === 'new' ? 'established' : 'new';
  await show('differ');
  t.eq([await t.attr(LKB, 'data-lookup-both'), await t.attr(LKB, 'data-lookup-also')], [used, other], `${is}"both": the default's answer, and the other's under it`);
  t.eq(await t.texts(LKB + ' .lkb-head'), [CAP[other] + ' finds:'], `${is}"both": under its own name`);
  t.eq(await t.count(LKB + ' .lkb-ask'), 0, `${is}"both": nothing left to press`);
  await show('agree');
  t.ok(await t.count(at) && !await t.count(LKB), `${is}"both": where they agree, one answer and nothing more`);
}

const WORDS = {fa: {differ: 'کتاب', agree: 'خانه'}, fr: {differ: 'allait', agree: 'maison'}};
page('dictionary: the other lookup at the Dictionary is read in the dark', {scene: 'dictionary-both/door', ...THEMES[1][1]}, async t => {
  await theme(t, 'dark');
  await under(t, 'dark: ', '#dd-root', 'established', which => t.open(`/dictionary/fa/?q=${encodeURIComponent(WORDS.fa[which])}`));
});
for (const [form, app, opts] of PLACES)
  page(`dictionary: the other lookup at the Dictionary, ${form}`, {scene: 'dictionary-both/door' + app, ...opts}, async t => {
    const show = code => async which => { await t.open(`/dictionary/${code}/?q=${encodeURIComponent(WORDS[code][which])}`); };
    const at = '#dd-root', drawn = async (code, used) => under(t, `${form}, ${code}: `, at, used, show(code));
    await choose(t, 'fr', 'established');
    t.lacks(await drawn('fa', 'established'), 'scribe', `${form}, fa: what it finds is drawn, and only that`);
    t.has(await drawn('fr', 'established'), 'outward journey', `${form}, fr: what it finds is drawn, the entry the other lacked`);
    await choose(t, 'fa', 'both');
    await choose(t, 'fr', 'both');
    await beside(t, `${form}, fa: `, at, 'established', show('fa'));
    await beside(t, `${form}, fr: `, at, 'new', show('fr'));
    await t.open('/dictionary/en/?q=houses');
    t.ok(await t.count('#dd-root .dd-head') && !await t.count('.lkb'), `${form}: English, with one lookup only, offers no other`);
  });

/* a book's panel: the phrase pointed at with the mouse, or tapped */
const phrase = {
  book: async (t, text) => {
    await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); });       // eslint-disable-line no-undef
    await t.settle();
    const n = await t.see(x => SRC.findIndex(s => s && s[1] === x), text);                                 // eslint-disable-line no-undef
    return `.p1 [data-c="${n}"]`;
  },
};
const PANEL = ':is(#cloud:not([hidden]), .m-dsheet) .ddict';
const point = (t, kind) => async which => {
  await t.open(t.notes.path || t.notes.open);
  const sel = await phrase[kind](t, which === 'differ' ? DIFFER : AGREE);
  if (t.size.mouse) await t.over(sel); else await t.press(sel);
  if (!await t.count(PANEL)) await t.press(':is(#cloud:not([hidden]), .m-dsheet) .mkdict');               // the gloss first: the dictionary is a button of it
};
for (const [kind, path] of [['book', '/books/persian/mini-fa/reader/']]) for (const [form, app, opts] of PLACES) for (const [name, more] of THEMES)
  page(`dictionary: the other lookup in a ${kind}, ${form}, ${name}`, {scene: `dictionary-both/${kind}${app}`, ...SILENT, ...opts, ...more}, async t => {
    const is = `${kind}, ${form}, ${name}: `, show = point(t, kind);
    t.notes.path = path;
    await theme(t, name);
    t.has(await under(t, is, PANEL, 'established', show), 'written together', `${is}what it finds is drawn: the two words are one`);
    if (name === 'dark') return;
    await choose(t, 'fa', 'new');
    t.has(await under(t, `${is}the new one chosen: `, PANEL, 'new', show), /damp(?!.*together).*burning/s, `${is}the new one chosen: what it finds is drawn: a word each`);
    await choose(t, 'fa', 'both');
    await beside(t, is, PANEL, 'established', show);
  });

/* the app's edit sheet: a phrase's sheet, More…, Look it up… */
for (const [name, more] of THEMES)
  page(`dictionary: the other lookup in the app's edit sheet, ${name}`, {scene: 'dictionary-both/book, the app', form: 'phone', ...SILENT, ...more}, async t => {
    const at = '.am-lookup.dk-in', is = `edit sheet, ${name}: `;
    const named = label => t.see(l => { const s = [...document.querySelectorAll('.dk-sheet.dk-in')].pop(), b = [...s.querySelectorAll('button')].find(b => b.textContent.trim().startsWith(l)); b.setAttribute('data-named', l); return `[data-named="${l}"]`; }, label);
    const show = async which => {
      await t.open('/books/persian/mini-fa/reader/');
      await t.press('#am-edit');
      const n = await t.see(x => SRC.findIndex(s => s && s[1] === x), which === 'differ' ? DIFFER : AGREE);   // eslint-disable-line no-undef
      await t.press(`.p1 [data-c="${n}"]`);
      await t.press('.dk-pencil');
      await t.press(await named('More…'));
      await t.press(await named('Look it up'));
    };
    await theme(t, name);
    await under(t, is, at, 'established', show);
    if (name === 'dark') return;
    await show('differ');
    await t.press(at + ' .lkb-ask');
    t.all(await t.see(s => [...document.querySelectorAll(s)].map(e => [getComputedStyle(e).direction, !!e.querySelector('bdi')]), at + ' .lkb-row > div:not(.lkb-hw):not(.lkb-dim)'), ([d, bdi]) => d === 'ltr' && bdi, `${is}its lines are read from the left, the Persian word in its own direction`);
    await choose(t, 'fa', 'both');
    await beside(t, is, at, 'established', show);
  });

/* a book built before this: nothing in its own page draws the button; Parseh's layer adds it when the book is read */
for (const form of ['desk', 'mobile'])
  page(`dictionary: the other lookup in a book built by a0.8.6, ${form}`, {scene: 'dictionary-both/a reader of a0.8.6', form, ...SILENT}, async t => {
    t.notes.path = '/books/persian/mini-fa/reader/';
    const text = await under(t, `a0.8.6's book, ${form}: `, PANEL, 'established', point(t, 'book'));
    t.has(text, 'written together', `a0.8.6's book, ${form}: what it finds is drawn`);
  });

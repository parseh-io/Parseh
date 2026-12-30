// SPDX-License-Identifier: GPL-3.0-or-later
/* THE COLLECTIONS A PAIR'S SENTENCES COME FROM (lib/words.js on the pair's page, Settings → Reading help): chosen, fetched, credited, left out, new since
   then, fetched by an older Parseh.  How each is read: tests/smart/fn/words-outside.py. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-outside/' + scene, form, open: true});
const flat = x => (x || '').replace(/\s+/g, ' ').trim(), said = async (t, s) => flat(await t.text(s));
const SHEET = '.wd-sheet', BOX = k => `${SHEET} [data-coll="${k}"]`, AGAIN = '[data-get-again-failed]', DL = SHEET + ' [data-dl]', GO = SHEET + ' [data-get-go]';
const ticks = (t, a = 'data-coll') => t.see(a => [...document.querySelectorAll(`.wd-sheet [${a}], [data-row] [${a}]`)].map(b => [b.getAttribute(a), b.checked]), a);
const shut = t => t.see(() => [...document.querySelectorAll('.wd-sheet [data-coll]')].filter(b => b.disabled).map(b => b.dataset.coll));      // those that cannot be ticked
const label = (t, k) => t.see(s => document.querySelector(s).closest('.wd-coll').innerText.replace(/\s+/g, ' '), BOX(k));
const THREE = ['storybooks', 'globalvoices', 'commonvoice'];

page('outside: the sentences chosen, fetched, and a pack of them', at('nothing yet'), async t => {
  await t.press('[data-get-corpus]');
  t.eq([await ticks(t), await shut(t)], [THREE.map(k => [k, true]), []], 'the collections of the pair, in the order they are drawn from, all ticked, and each can be left out');
  for (const [k, licence, from] of [['storybooks', 'African Storybook (CC BY 3.0)', /Global Storybooks.* on GitHub/], ['globalvoices', 'Global Voices (CC BY 3.0)', /OPUS.*Global Voices v2018q4/], ['commonvoice', 'Mozilla Common Voice (CC0)', /Common Voice.* on GitHub/]]) {
    const w = await label(t, k);
    t.eq([w.includes(licence), / — [\d.]+ (MB|KB|kB)/.test(w), from.test(w)], [true, true, true], k + ': its licence, its size, where it is from');
  }
  t.eq(await t.count(SHEET + ' [data-coll-slow]'), 0, 'none of these is slow');
  const [dl, go] = [await t.text(DL), await t.text(GO)];
  await t.press(BOX('globalvoices'));
  t.eq([await t.text(DL) !== dl, await t.text(GO) !== go, (await t.text(GO)).includes(await t.text(DL))], [true, true, true], 'one left out, the download is less, on the button too');
  await t.press(GO);
  await t.move(20000);
  t.has(await said(t, '[data-coll-taken="storybooks"]'), 'African Storybook (3 translated, CC BY 3.0)', 'fetched: what came of each is said');
  t.has(await said(t, '[data-coll-failed="commonvoice"]'), /^Mozilla Common Voice could not be had: .*404/, 'and what could not be had, with why');
  t.eq([await said(t, '[data-coll-left]'), await t.shown(AGAIN), await t.count('[data-coll-changed]')], ['Left out by you: Global Voices.', true, 0], 'and what was left out; they can be fetched again');
  const asked = await t.later('asked');
  t.eq(asked.filter(u => !/github|opus|object\.pouta|global-asp|raw\.|tatoeba|wiktionary|kaikki|commonvoice|common-voice/i.test(u)), [], 'nobody else is asked');
  t.eq([await t.later('left out'), asked.some(u => /global-asp/.test(u)), asked.some(u => /sentence-collector/.test(u)), asked.some(u => /globalvoices|pouta/i.test(u))], [['globalvoices'], true, true, false], 'the choice is kept, and what is left out is never asked for');
  if (await t.count('[data-wd-build]')) await t.press('[data-wd-build]');
  await t.move(20000);
  t.has(await t.text('[data-pack-state="current"]'), 'African Storybook', 'the practice pack built from them names the collection');
});
for (const [form, a] of [['desk', ''], ['phone', 'app/']])
  page('outside: a sentence of a story, ' + form, at(a + 'horno', form), async t => {
    const r = await t.see(() => ParsehWords.study.current()), C = '[data-credit="storybooks"]';
    t.eq([r.unit, /^story:0001:[123]\.0$/.test(r.sentence)], ['horno', true], form + ': the word is asked in a sentence of the story');
    await t.press('#btn-origin');
    const w = await said(t, C);
    t.eq(['“El horno”', 'Ana Pérez', 'translated by Cy Ruiz', 'African Storybook', 'CC BY 3.0'].filter(x => !w.includes(x)), [], form + ': its title, who wrote it, who translated it, whose it is and its licence');
    t.eq(await t.texts(C + ' [data-credit-link]'), ['The text', 'Its translation'], form + ': with a link to each text');
    const [one, two] = await t.see(s => [...document.querySelectorAll(s)].map(a => a.getAttribute('href')), C + ' [data-credit-link]');
    t.eq([/global-asp\/global-asp\/blob\/.*\/es\/0001_el-horno\.md$/.test(one), /global-asp\/sbc-source\/blob\/.*\/en\/0001_the-oven\.md$/.test(two)], [true, true], form + ': at the file it was read from');
    const all = await said(t, SHEET + ', [role="dialog"]');
    t.eq([/Tatoeba/.test(all), all.match(/CC BY 3\.0/g).length, await t.see(s => { const e = document.querySelector(s); return e.scrollWidth <= e.clientWidth; }, C), await t.sideways()], [false, 1, true, 0], form + ': never called Tatoeba\'s, the licence once, and it fits its sheet and the screen');
    const o = (await t.texts('#study-stage .ex-option, #study-stage .ex-bank .ex-item')).map(flat);
    t.eq([o.filter(x => /[.!?;:]$/.test(x)), o.filter(x => /^\p{Lu}\p{Ll}/u.test(x)).length === 1], [[], false], form + ': no choice gives itself away by its look');
  });
page('outside: fetched again, the choice is remembered', at('got'), async t => {
  await t.press(AGAIN);
  t.eq(await ticks(t), [['storybooks', true], ['globalvoices', false], ['commonvoice', true]], 'what was left out is still left out');
});
page('outside: what each collection of a pair says', at('Persian'), async t => {
  await t.press('[data-get-corpus]');
  const k = await ticks(t), names = k.map(x => x[0]);
  t.eq([k.every(x => x[1]), await shut(t), names.indexOf('mizan') - names.indexOf('globalvoices')], [true, [], 1], 'every one is ticked, CoVoST too, Mizan drawn from after Global Voices');
  t.has(await label(t, 'covost'), /Slow to fetch.*several minutes/, 'CoVoST says that it is slow, and why');
  t.eq(await t.count(SHEET + ' [data-coll-slow]'), 1, 'and it alone');
  t.has(await label(t, 'mizan'), /Mizan \(CC BY 4\.0\) — 59(\.\d)? MB, about [\d ,]+ translated sentences · OPUS's Mizan v1/, 'Mizan: its licence, its size, what it gives, where it is from');
  const dl = await t.text(DL);
  await t.press(BOX('mizan'));
  t.ok(await t.text(DL) !== dl, 'left out, the download is less', dl);
});
page('outside: a collection this computer cannot read', at('Arabic, no library'), async t => {
  await t.press('[data-get-corpus]');
  t.eq([await t.see(s => { const b = document.querySelector(s); return [b.checked, b.disabled]; }, BOX('covost')), (await ticks(t)).filter(x => !x[1]).map(x => x[0]), await shut(t)], [[false, true], ['covost'], ['covost']], 'it cannot be ticked, and the others are as they were');
  t.has(await label(t, 'covost'), /CoVoST 2 is left out.*Parquet library \(pyarrow\)/, 'and says what it needs');
});
for (const form of ['desk', 'mobile'])
  page('outside: a collection Parseh no longer uses, ' + form, at('dropped', form), async t => {
    const NAMED = /phrase\s*book|wikivoyage/i;
    t.has(await said(t, '[data-coll-changed]'), /no longer uses.*Get the sentences again/, form + ': its sentences are said to be out of use, and to be fetched again');
    t.eq([await t.see(() => [...document.querySelectorAll('[data-coll-taken]')].map(e => e.dataset.collTaken)), NAMED.test(await t.text('body')), await t.sideways()], [['storybooks'], false, 0], form + ': and it is named nowhere');
    await t.press(AGAIN);
    t.eq([(await ticks(t)).map(x => x[0]), NAMED.test(await t.text(SHEET))], [THREE, false], form + ': nor among those to fetch');
  });
page('outside: a file that is not the one Parseh was written for', at('another file'), async t => {
  await t.press(AGAIN);
  await t.press(GO);
  await t.move(20000);
  t.has(await said(t, '[data-coll-failed="commonvoice"]'), /^Mozilla Common Voice could not be had: .*not the file this Parseh was written for, so it was not used/, 'it is not used, and the page says so');
  t.eq([(await t.later('asked')).filter(u => /sentence-collector/.test(u)).length, await t.see(() => [...document.querySelectorAll('[data-coll-taken]')].map(e => e.dataset.collTaken)), await t.shown(AGAIN)], [1, ['storybooks'], true], 'asked for once, the others taken, and all can be fetched again');
});
for (const [scene, what, key, line, mark] of [
  ['older', 'older', 'storybooks', /^African Storybook was fetched by an older Parseh, which got it differently\. Get the sentences again to have it as this one does\.$/, 'fetched by an older Parseh'],
  ['new', 'new', 'commonvoice', /^New since these sentences were fetched: Mozilla Common Voice \(.+\)\. Get the sentences again to add it\.$/, 'new since these sentences were fetched']])
  for (const form of ['desk', 'mobile'])
    page(`outside: a collection ${what === 'new' ? 'offered since' : 'fetched by an older Parseh'}, ${form}`, at(scene, form), async t => {
      t.has(await said(t, `[data-corpus-collections] [data-coll-${what}]`), line, `${what}, ${form}: the pair's page says so`);
      t.eq(await t.sideways(), 0, `${what}, ${form}: nothing goes past the side`);
      await t.press(AGAIN);
      t.eq([(await ticks(t)).find(x => x[0] === key)[1], (await t.text(`${SHEET} [data-coll-mark="${what}"]`)).includes(mark)], [true, true], `${what}, ${form}: and it is ticked and marked among those to fetch`);
    });
for (const [form, a] of [['desk', ''], ['phone', 'app/']])
  page('outside: words with no picture here, ' + form, at(a + 'pictures', form), async t => {
    const {named, missing} = t.notes.pictures;
    t.eq(await said(t, '[data-some-pictures]'), `${missing} words of the practice packs here have no picture on ${a ? 'this device' : 'this computer'} yet: the packs were built again since the pictures were fetched.`, form + ': how many, and why');
    t.has(await said(t, '[data-wd-pictures]'), /^Get the missing pictures · .+…$/, form + ': with a button that says how much');
    t.eq([await t.sideways(), await t.see(() => innerWidth)], [0, form === 'desk' ? 1280 : 390], form + ': the page is as wide as the screen');
    await t.press('[data-wd-pictures]');
    t.has(await said(t, SHEET), `${missing} of the ${named} ARASAAC pictograms the practice packs here name, not here yet`, form + ': and its sheet counts them');
  });

/* ---------------- the same in Settings → Reading help */
const row = async (t, code, key) => { const r = `[data-row="${key}"]`; if (!await t.count(r)) await t.press(`[data-open="${code}"]`); return r; };
page('outside: in Settings, before anything is fetched', at('nothing yet, Settings'), async t => {
  t.has(await said(t, await row(t, 'es', 'corpus:es-en')), /MB of the download from African Storybook \(CC BY 3\.0\), Global Voices \(CC BY 3\.0\), Mozilla Common Voice \(CC0\), for the Words door/, 'the collections are named with their licences, their size told apart');
  t.has(await said(t, await row(t, 'fa', 'corpus:fa-en')), /of the download from .*Global Voices \(CC BY 3\.0\), Mizan \(CC BY 4\.0\), .*for the Words door/, 'and so are those of Persian');
});
for (const form of ['desk', 'mobile'])
  page('outside: in Settings, sentences of six collections, ' + form, at('six, Settings', form), async t => {
    const R = await row(t, 'fa', 'corpus:fa-en');
    t.eq([await said(t, R + ' [data-coll-new]'), await t.attr(R + ' button[data-get]', 'class')], ['Mizan is new since these were built: Rebuild adds it.', 'go'], form + ': what is new is named, and Rebuild stands out');
    t.eq(await t.see(R => [...document.querySelectorAll(R + ' [data-credits] [data-credit]')].map(e => e.dataset.credit), R), ['tatoeba', 'covost', 'storybooks', 'globalvoices', 'commonvoice', 'UD_Persian-PerDT', 'UD_Persian-Seraji'], form + ': what is here is credited, Tatoeba first, and not what is not here');
    const w = await said(t, R);
    t.eq(['Tatoeba (tatoeba.org) · CC BY 2.0 FR', 'CoVoST 2 · CC0', 'African Storybook · CC BY 3.0', 'Global Voices · CC BY 3.0', 'Mozilla Common Voice · CC0', 'UD_Persian-PerDT · CC BY-SA 4.0'].filter(x => !w.includes(x)), [], form + ': each with its licence');
    t.has(w.replace(/(\d),(?=\d{3}\b)/g, '$1'), '271487 sentence pairs: Tatoeba 23000, CoVoST 2 246151, African Storybook 692, Global Voices 1644', form + ': how many sentences, and how many of each');
    await t.press(R + ' button[data-get]');
    t.eq([await t.see(s => document.querySelector(s).checked, R + ' [data-rh-coll="mizan"]'), /new since these sentences were fetched/.test(await t.text(R + ' [data-rh-mark="mizan"]')), /Tatoeba’s own sentences are always taken/.test(await t.text(R)), await t.sideways()], [true, true, true, 0], form + ': to build again, Mizan is ticked and marked new');
  });
page('outside: the licences page names every source', at('licences'), async t => {
  const w = await said(t, '#outside');
  t.eq(['CoVoST 2', 'African Storybook', 'Global Voices', 'Mizan', 'Mozilla Common Voice', 'UD_Persian-PerDT', 'Kashefi'].filter(x => !w.includes(x)), [], 'every one is there');
});
for (const [scene, what, key, line, off, left] of [
  ['older, Settings', 'older', 'storybooks', 'African Storybook was fetched by an older Parseh, which got it differently: Rebuild to have it as this one does.', '', ['globalvoices']],
  ['new, Settings', 'new', 'commonvoice', 'Mozilla Common Voice is new since these were built: Rebuild adds it.', 'storybooks', ['globalvoices', 'storybooks']]])
  page('outside: built again from Settings, ' + what, at(scene), async t => {
    const R = await row(t, 'es', 'corpus:es-en');
    t.eq([await said(t, `${R} [data-coll-${what}]`), await t.attr(R + ' button[data-get]', 'class')], [line, 'go'], what + ': the row says it, and Rebuild stands out');
    await t.press(R + ' button[data-get]');
    t.eq(await ticks(t, 'data-rh-coll'), [['storybooks', true], ['globalvoices', false], ['commonvoice', true]], what + ': the choice made on the pair\'s page is the one here');
    t.has(await said(t, `${R} [data-rh-mark="${key}"]`), what === 'new' ? /new since/ : 'fetched by an older Parseh', what + ': the collection is marked, with why');
    await t.resize(390, 844);
    t.eq(await t.sideways(), 0, what + ': on a narrow screen nothing goes past the side');
    await t.resize(1280, 800);
    if (off) {
      const dl = await t.text(R + ' [data-rh-dl]');
      await t.press(`${R} [data-rh-coll="${off}"]`);
      t.eq([await t.text(R + ' [data-rh-dl]') !== dl, (await t.text(R + ' button[data-yes]')).includes(await t.text(R + ' [data-rh-dl]'))], [true, true], what + ': another one left out, the download is less');
    }
    await t.press(R + ' button[data-yes]');
    await t.move(30000);
    const asked = await t.later('asked');
    t.eq([(await t.later('left out')).sort(), asked.filter(u => /global-asp/.test(u)).length > 0, asked.some(u => /pouta/.test(u))], [left, !off, false], what + ': only what is ticked is fetched, and the choice is kept');
    await t.reload();
    t.eq(await t.count(`${await row(t, 'es', 'corpus:es-en')} [data-coll-${what}]`), 0, what + ': built again, nothing more is said');
    await t.open('/words/es-en/');
    await t.press(AGAIN);
    t.eq((await ticks(t)).filter(x => !x[1]).map(x => x[0]).sort(), left, what + ': and the pair\'s page has the same choice');
  });
for (const form of ['desk', 'mobile'])
  page('outside: a dictionary of an older Parseh, ' + form, at('an old dictionary, Settings', form), async t => {
    const R = await row(t, 'es', 'dict:es');
    t.eq(await said(t, R + ' [data-dict-rules]'), 'Built by an older Parseh, which read Wiktionary differently: Rebuild to have this version’s dictionary. The download is taken again; the old one stays until the new one is whole.', form + ': its row says so, and what Rebuild does');
    t.eq([await t.count(R + ' [data-dict-index]'), await t.attr(R + ' button[data-get]', 'class'), /Built by an older Parseh/.test(await t.text(R + ' .st'))], [0, 'go', true], form + ': Rebuild stands out');
  });

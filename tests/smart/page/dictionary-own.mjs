// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DICTIONARIES IN THEIR OWN LANGUAGE, ON THE READING HELP (lib/lookuppage.py): what each is, whose, how much it holds,
   an example; taken away and offered again; and a pair's sentences reached by their address, as Settings -> Models links
   to them.  How they are fetched and built: tests/test_owndict.py.  Scene: scenes/dictionary-own.py. */
import { page } from '../stage.mjs';

const card = async (t, code) => { if (await t.count(`[data-open="${code}"]`)) await t.press(`[data-open="${code}"]`); };
const row = (t, code, name) => t.see(([code, name]) => { const r = [...document.querySelectorAll(`[data-lang-card="${code}"] .it`)].find(r => r.textContent.includes(name)); if (!r) return null;
  r.setAttribute('data-named', code + name); const b = r.getBoundingClientRect(), right = Math.max(...[r, ...r.querySelectorAll('*')].map(e => e.getBoundingClientRect().right)); return {text: r.textContent.replace(/\s+/g, ' '), left: b.left, right, W: document.documentElement.clientWidth, tags: /<\w/.test(r.textContent)}; }, [code, name]);

for (const form of ['desk', 'mobile'])
  page(`dictionary: each language's own dictionaries, ${form}`, {scene: 'dictionary-own/reading help', form, open: true}, async t => {
    const seen = [];
    for (const r of t.notes.rows) { await card(t, r.code); seen.push({...r, ...(await row(t, r.code, r.name) || {text: ''})}); }
    const all = (pred, name) => { const bad = seen.filter(r => !pred(r)).map(r => r.name + ': ' + r.text); t.eq([seen.length > 11, bad], [true, []], `${form}: ${name}`); };
    all(r => r.text.includes(' · ' + r.name), 'every one the languages declare has its row');
    all(r => /words explained in |a sense to each group of synonyms/.test(r.text), 'each says what it is');
    all(r => r.text.includes(r.word) && !r.tags, 'each shows a word of it');
    all(r => r.text.includes(r.licence) && r.text.includes(r.by.split(' (')[0].split('（')[0]), 'each says whose it is and by which licence');
    all(r => /Installed/.test(r.text) && /1 entr/.test(r.text) && /1 sense/.test(r.text), 'each says that it is here and what it holds');
    all(r => r.left >= -.5 && r.right <= r.W + .5, 'each is inside the window');
  });

page('dictionary: one of its own taken away', {scene: 'dictionary-own/reading help', open: true}, async t => {
  await card(t, 'fa');
  await row(t, 'fa', 'Persian Wiktionary');
  const R = '[data-named="faPersian Wiktionary"]';
  await t.press(R + ' [data-remove]');
  const now = async () => (await row(t, 'fa', 'Persian Wiktionary')).text;
  t.has(await now(), 'Installed', 'the first press takes nothing away: it asks');
  t.ok((await t.later('which files are there')).includes('fa.own.wiktionary.db'), 'and its file is still there');
  await t.press(R + ' .ask [data-yes]');
  t.has(await now(), /Get it/, 'taken away, it is offered again');
  t.has(await now(), '19 MB', 'with what its download weighs');
  t.lacks(await now(), 'Installed', 'and is no longer said to be here');
  t.ok(!(await t.later('which files are there')).includes('fa.own.wiktionary.db'), 'its file is gone');
});

for (const [form, code, gloss] of [['desk', 'tr', 'en'], ['desk', 'fa', 'it'], ['mobile', 'fa', 'en']])
  page(`dictionary: a pair's sentences by their address, ${code} in ${gloss}, ${form}`, {scene: 'dictionary-own/reading help', form}, async t => {
    const is = `${code} in ${gloss}, ${form}: `, id = `#sentences-${code}-${gloss}`;
    await t.open('/settings/reading-help/' + id);
    t.eq(await t.count(id), 1, `${is}the row is there`);
    t.eq(await t.attr(id, 'data-row'), `corpus:${code}-${gloss}`, `${is}it is that pair's`);
    t.has(await t.text(id), 'Sentences people translated', `${is}and is about sentences`);
    const b = await t.box(id);
    t.ok(b && b.top < b.H && b.bottom > 0 && b.h > 0, `${is}the page has gone to it`, b);
  });

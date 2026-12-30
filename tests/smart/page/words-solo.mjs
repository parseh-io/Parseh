// SPDX-License-Identifier: GPL-3.0-or-later
/* SENTENCES NOBODY TRANSLATED (lib/words.js): a word studied in one is asked by the dictionary's meaning; the pair's page says what the pack has of them,
   offers to get older sentences again and follows every download to its end; a machine's reading of them comes with the pack.  How the builder takes them, and
   how the readings are made: tests/test_wordpack.py, tests/test_wordmachine.py. */
import { page } from '../stage.mjs';
import { current } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk', more) => ({scene: 'words-solo/' + scene, form, open: true, ...more});
const S = '#study-stage ', SHEET = '.wd-sheet', flat = x => (x || '').replace(/\s+/g, ' ').trim();
page('solo: the pair\'s page says what they are for', at('Italian'), async t => {
  t.has(await t.text('[data-pack-state="current"]'), /sentences with no translation, shown with the dictionary[’']s meaning \(2 words had too few translated ones\)/, 'the pack has some, for the words with too few translated ones');
  const o = await t.see(() => { const s = document.querySelector('.wd-settings [data-setting="lowest_source"] select'); return [s.value, [...s.options].map(o => [o.value, o.textContent])]; });
  t.eq(o[1][0][1], 'Only sentences a person translated directly', 'the first of them is every direct translation by a person, not Tatoeba\'s alone');
  t.eq([o[0], o[1].map(x => x[0]), /no translation/.test(o[1][3][1]), /everything/i.test(o[1][4][1])], ['6', ['1', '2', '4', '5', '6'], true, true], 'which sentences may be used is a choice of five, everything unless one says otherwise');
});
page('solo: the pack the builder made says it too', at('Spanish'), async t => t.has(await t.text('[data-pack-state="current"]'), 'sentences with no translation', 'Spanish: the pack has some'));
for (const [form, a] of [['desk', ''], ['phone', 'app/']]) for (const [w, refs, f] of [['forno', /^solo:700[12]$/, 1], ['horno', /^solo:800[123]$/, 1], ['forno', /^solo:700[12]$/, 5], ['horno', /^solo:800[123]$/, 5]])
  page(`solo: ${w} asked in one, type ${f}, ${form}`, at(`${a}${w} ${f}`, form), async t => {
    const r = await current(t), n = `${w}, type ${f}, ${form}: `, HELP = S + '.wd-help';
    t.eq([r.unit, r.form, refs.test(r.sentence)], [w, f, true], n + 'from a sentence nobody translated');
    if (f === 1) t.eq([/The word means:(?![^]*oven)/.test(await t.text(S + '.ex-prompt')), (await t.text(S + '[data-wd-cue]')).trim()], [true, 'oven'], n + 'the word\'s meaning stands where a translation would');
    else t.eq([r.answer, await t.texts(S + '.seg-colour')], ['oven', [w]], n + 'the word is in colour, its meaning is the dictionary\'s');
    t.eq([await t.count(HELP), w === 'forno' ? r.help.length >= 2 : r.help.length <= 1], [r.help.length, true], n + (w === 'forno' ? 'every word around it can be asked about' : 'at most one harder word can be asked about'));
    const wrong = [];
    for (let i = 0; i < r.help.length; i++) {
      await t.see(([s, i]) => { document.querySelectorAll('[data-here]').forEach(e => e.removeAttribute('data-here')); document.querySelectorAll(s)[i].setAttribute('data-here', ''); }, [HELP, i]);
      const word = await t.text('[data-here]');
      await t.press('[data-here]');
      const says = await t.text('.wd-help-says');
      if (says !== `${word} — ${r.help.find(x => x.word === word).gloss}`) wrong.push([word, says]);
    }
    t.eq([wrong, await t.sideways()], [[], 0], n + 'and pressed, each says its meaning');
  });
page('solo: where it is from, and a bad one', at('forno 1'), async t => {
  const r = await current(t), no = r.sentence.split(':')[1];
  await t.press('#btn-origin');
  const w = await t.text(SHEET);
  t.eq([/with no translation: the meaning shown is the dictionary[’']s/.test(w), await t.count(`a[href="https://tatoeba.org/sentences/show/${no}"]`), /by (lucia|marco)/.test(w), /CC BY 2\.0 FR/.test(w)], [true, 1, true, true], 'it says that the meaning is the dictionary\'s, and the sentence\'s number, author and licence');
  await t.press('[data-bad]');
  const x = await current(t);
  t.eq([x.unit, /^solo:/.test(x.sentence), x.sentence === r.sentence], ['forno', true, false], 'called bad, the word comes in its other sentence');
});
page('solo: only translated sentences allowed', at('translated only'), async t => {
  t.eq([await t.shown('#study-done'), !!await current(t)], [true, false], 'the words that have none are not asked');
  await t.post('/words/api/settings', {code: 'it', gloss: 'en', changes: {study_choice: {topic: '', levels: [], only: false}}});
  await t.open('/words/it-en/study');
  const r = await current(t);
  t.eq([!!r, /^solo:/.test(r.sentence || '')], [true, false], 'the others are, from translated ones');
});

/* ---------------- older sentences got again; every download followed to its end */
const OLD = '[data-corpus-old]', LOST = {refusals: [/ERR_CONNECTION_RESET/]};
page('solo: older sentences got again', at('Italian'), async t => {
  t.eq([await t.shown('[data-pack-state="current"]'), await t.shown(OLD)], [true, true], 'they still serve, and the page offers to get them again');
  await t.press('[data-get-again]');
  t.eq([await t.text(SHEET + ' [data-dl]'), /3\sMB/.test(await t.text(SHEET + ' [data-solo-size]')), /again/i.test(await t.text(SHEET))], ['13 MB', true, true], 'how much it is comes first, and how much of it are sentences nobody translated');
  await t.press(SHEET + ' [data-get-go]', {settle: false});
  await t.move(5000);
  t.eq(await t.count(OLD), 0, 'got again, the offer goes');
});
for (const nth of [1, 2])
  page(`solo: a question on the way gets no answer, the ${nth === 1 ? 'first' : 'second'}`, at('Italian', 'desk', LOST), async t => {
    await t.press('[data-get-again]');
    let h = nth === 1 && t.holdAnswer(/POST \/lookup\/api\/corpora/, {lose: 'before'});
    await t.press(SHEET + ' [data-get-go]', {settle: false});
    if (nth === 2) { await t.settle(); h = t.holdAnswer(/POST \/lookup\/api\/corpora/, {lose: 'before'}); }
    for (let i = 0; i < 40 && !h.seen; i++) await t.move(100);
    t.ok(h.seen > 0, `question ${nth} is lost`, h.seen);
    await h.go();
    await t.move(12000);
    t.eq(await t.count(OLD), 0, `question ${nth} lost: the page asks again, and the offer goes`);
  });
page('solo: got while the page was looking elsewhere', at('Italian'), async t => {
  const h = t.holdAnswer(/POST \/lookup\/api\/corpora/);
  await t.reload();
  t.eq((await t.post('/lookup/api/getcorpus', {code: 'it', gloss: 'en'})).ok, true, 'they are asked for from another page');
  await t.move(4000);
  t.eq(await t.shown(OLD), true, 'this one still says what it was drawn from');
  await h.go();
  await t.move(12000);
  t.eq(await t.count(OLD), 0, 'its first look finds them there: the offer goes');
});
page('solo: the page drawn again under the open sheet', at('Italian'), async t => {
  await t.post('/words/api/build', {code: 'it', gloss: 'en'});
  await t.reload();
  await t.press('[data-get-again]');
  await t.see(s => { document.querySelector(s).dataset.before = '1'; }, OLD);
  await t.move(8000);
  t.eq(await t.see(s => !!document.querySelector(s) && !document.querySelector(s).dataset.before, OLD), true, 'a build ends: the page is drawn again, the sheet still open');
  await t.press(SHEET + ' [data-get-go]', {settle: false});
  await t.move(12000);
  t.eq(await t.count(OLD), 0, 'pressed in the sheet opened before, the offer goes all the same');
});
for (const [what, scene, get, go, door] of [['a list of sounds', 'sounds to get', '[data-wd-sounds-get]', '[data-wd-sounds-go]', 'sounds'], ['a translator', 'a translator to get', '[data-wd-mach-get]', '[data-wd-mach-go]', 'models'],
  ['a frequency list', 'a frequency list to get', '[data-wd-freq-get]', '[data-wd-freq-go]', 'freq'], ['the dictionary', 'a dictionary to get again', '[data-wd-dict-get]', '[data-wd-dict-go]', 'dicts']])
  page('solo: followed to its end, ' + what, at(scene, 'desk', LOST), async t => {
    t.eq(await t.count(get), 1, what + ' is offered');
    await t.see(s => { for (let d = document.querySelector(s); d; d = d.parentElement.closest('details')) if (d.tagName === 'DETAILS') d.open = true; }, get);
    await t.press(get);
    const h = t.holdAnswer(new RegExp('POST /lookup/api/' + door), {lose: 'before'});
    await t.press(`${SHEET} ${go}`, {settle: false});
    for (let i = 0; i < 40 && !h.seen; i++) await t.move(100);
    await h.go();
    await t.move(20000);
    t.eq([h.seen > 0, await t.count(get)], [true, 0], what + ': one question gets no answer, and the offer goes once it is here');
  });

/* ---------------- a machine's reading of them, kept in the pack */
const CARD = '[data-wd-machine-card]', HAS = '[data-wd-pack-machine]', MAKE = '[data-wd-machine-make]', NAME = 'The made-up translator of the tests', LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR', OWN = "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.";
const card = async t => { if (!await t.see(s => document.querySelector(s).open, CARD)) await t.press(CARD + ' summary'); };
page('solo: a machine\'s readings made on the computer', at('a translator here'), async t => {
  await card(t);
  t.has(await t.text(CARD), 'carries no machine’s reading of its 3 sentences nobody translated', 'the pack has none yet, of three sentences');
  t.eq(await t.text(MAKE), 'Make the machine’s readings with ' + NAME + ' · 3 sentences', 'the button says what it makes, with what, and how many');
  await t.press(MAKE);
  await t.move(8000);
  await t.reload();
  await card(t);
  const w = flat(await t.text(HAS));
  t.eq([/carries a machine’s reading of its 3 sentences/.test(w), w.includes(NAME), w.includes('CC0 (a test fixture)'), /they take \d+ (KB|bytes)/.test(w), await t.count(MAKE)], [true, true, true, true, 0], 'made: whose they are, their licence, how much room, and nothing more to make');
});
page('solo: a device whose pack has none', at('app/no readings', 'phone'), async t => {
  await card(t);
  t.eq([await t.attr(HAS, 'data-wd-pack-machine'), /made on the computer that assembles the pack( \(.+\))?, and come with it/.test(await t.text('[data-wd-pack-machine-where]')), await t.count(MAKE)], ['none', true, 0], 'it says where they are made, and offers nothing');
});
page('solo: a device whose pack has them', at('app/readings', 'phone'), async t => {
  await card(t);
  const w = flat(await t.text(HAS));
  t.eq([/carries a machine’s reading of its 3 sentences nobody translated/.test(w), w.includes(NAME), /with no translator needed on this device/.test(w), await t.count(MAKE)], [true, true, true, 0], 'the pack brought them: no translator is needed here');
  await t.open('/words/it-en/study?topic=noun.artifact');
  const GO = '[data-wd-machine-go]', L = '[data-wd-machine-line]';
  t.eq(await t.count(GO), 0, 'before the answer the reading is not offered');
  await t.press(S + '.ex-option');
  await t.press('#btn-check');
  await t.press(GO);
  t.eq([await t.text(L + ' bdi'), await t.text('[data-wd-machine-by]'), await t.text(L + ' [data-wd-machine-warn]')], [LINE, 'Made by ' + NAME + '.', OWN], 'after it, one press shows it, with its translator and how far to trust it');
  t.eq(t.asked.filter(a => /\/mt\/api\/translate/.test(a.path)).length, 0, 'nobody is asked to translate');
  await t.press('#btn-origin');
  const c = await t.text('[data-wd-machine-credit]');
  t.eq([NAME, 'CC0 (a test fixture)', 'Made on ' + t.notes.office, 'when the pack was assembled, and kept in the pack', OWN].filter(x => !c.includes(x)), [], 'and its credit says where and when it was made');
});

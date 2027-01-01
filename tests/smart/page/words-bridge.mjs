// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAIR WITHOUT ENGLISH ON ITS PAGE, AND A COMPOUND IN A SENTENCE (lib/words.js, lib/wordbridge.py): what a build gets
   first, said before the press; a build stopped, one short of a piece, one behind; both pieces of سفارش دادم one help, and
   after the answer one entry.  Every pair without English, and what each piece costs: tests/test_words_bridge_pages.py. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words/bridge' + scene, form, open: true});
const HELP = '#study-stage .wd-help', SAYS = '.wd-help-says', HEAD = '[data-wd-cloud] .wd-cloud-word', RIGHT = '#study-stage .ex-option[data-correct="1"]';
const ITEMS = '[data-wd-bridge-piece]', BUILD = '[data-wd-build]', LINE = '[data-wd-build-line]', CHECK = '[data-wd-check]';
const NUMBERS = '509 of 875 meanings are words like "non" or "il".';
const flat = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ').trim();
const names = async t => t.texts('[data-need^="english:"][data-need-state="missing"] .wd-need-h b');
const here = t => t.later('what is here');

page('bridge: what the build gets first, on a phone', at('', 'mobile'), async t => {
  t.has(await flat(t, '[data-wd-build-bridge]'), /^Neither language is English, so the build first gets English's material/, 'the card says why the build gets more than the pair\'s own');
  const [fa, it, en, own, ...more] = await t.texts(ITEMS);
  t.eq([more.length, await names(t)], [0, ['Persian–English sentences', 'English–Italian sentences', 'The English dictionary', 'The Italian dictionary']], 'four pieces');
  t.has(fa, /^Tatoeba, CC BY 2\.0 FR;.*\. \d+ MB to download, \d+ MB kept\.$/, 'the Persian–English sentences: from where, under what licence, how large');
  t.has(it, /^Tatoeba, CC BY 2\.0 FR;.*\. \d+ MB to download, \d+ MB kept\.$/, 'the English–Italian sentences: the same');
  t.eq(en, 'Wiktionary via kaikki.org, CC BY-SA 4.0. 3.43 GB to download, 437 MB kept.', 'the English dictionary\'s line');
  t.eq(own, 'Wiktionary via kaikki.org, CC BY-SA 4.0, for its word forms. 779 MB to download, 159 MB kept.', 'the Italian dictionary\'s line');
  t.eq(await flat(t, BUILD), 'Build the practice pack · 4.7 GB', 'the button carries the whole size');
  t.eq(await t.sideways(), 0, 'the four pieces fit a phone\'s width');
});

page('bridge: a build stopped', at(''), async t => {
  await t.press(BUILD, {settle: false});
  await t.move(2000);
  t.has(await flat(t, LINE), /Getting English's material, 1 of 4: Persian–English sentences/, 'the build\'s line says that it gets the first piece');
  await t.move(4000);
  t.has(await flat(t, LINE), /2 of 4: English–Italian/, 'then the second');
  await t.press('[data-wd-build-stop]');
  await t.move(3000);
  t.eq(await t.count(LINE), 0, 'Stop: the build\'s line goes');
  t.eq(await here(t), ['corpus/fa-en.db'], 'stopped during the second piece: the first is kept, the rest is not fetched, no pack is built');
  await t.reload();
  t.eq(await names(t), ['English–Italian sentences', 'The English dictionary', 'The Italian dictionary'], 'the card then lists the three left');
  t.eq(await flat(t, '[data-wd-build-stopped]'), 'The last build was stopped.', 'a Stop is said as stopped');
  t.lacks(await flat(t, '#wd-root'), 'failed', 'and not as a failure');
});

page('bridge: a build without a piece, then behind, then whole', at(', no English dictionary'), async t => {
  await t.press(BUILD, {settle: false});
  await t.move(30000);
  await t.settle();
  t.eq(await here(t), ['corpus/fa-en.db', 'corpus/en-it.db', 'corpus/fa-it.words.db'], 'the English dictionary cannot be had: the pack is built without it, and after "no network" the Italian one is not tried');
  t.eq(await flat(t, '[data-wd-build-bridge-missed="dictionary:en"]'), 'The last build went without the English dictionary (no network). The next build tries again.', 'the card says which piece is missing, and why');
  t.eq(await flat(t, '[data-wd-build-bridge-missed="dictionary:it"]'), 'The last build went without the Italian dictionary (no network). The next build tries again.', 'the Italian dictionary too, with its reason');
  t.eq(((await flat(t, '#wd-root')).match(/without the English dictionary \(no network\)/g) || []).length, 1, 'it is said once');
  t.eq(await flat(t, CHECK), NUMBERS, 'the pack\'s own check: its numbers in plain words');
  t.eq([await t.count(BUILD), await flat(t, '[data-wd-again-builds]')], [0, 'Getting the sentences again builds the practice pack again too.'],
    'beside "Get the sentences again…" there is no second button for the build, and a line says that it does both');

  await t.later('the English dictionary is got from Settings');
  await t.reload();
  t.eq(await flat(t, '[data-pack-state="behind"]'), 'The pack is behind: it was built without the English dictionary, which is on this computer now. It still works; build it again to bring it up to date.', 'the dictionary comes: the pack is behind, in words');
  t.eq(await flat(t, '[data-wd-build-bridge-missed="dictionary:en"]'), 'The last build went without the English dictionary (no network), which is here now.', 'the piece that was missing is here now');
  t.eq([await t.count(BUILD), await t.count('[data-wd-again-builds]')], [1, 1], 'behind for a dictionary: Build it again is there, beside "Get the sentences again…"');
  t.eq(await names(t), ['The Italian dictionary'], 'only the Italian dictionary is left to get');

  await t.press(BUILD, {settle: false});
  await t.move(30000);
  await t.settle();
  t.eq((await here(t)).length, 5, 'built again: every piece is here');
  t.eq([await t.count('[data-wd-build-bridge]'), await t.count('[data-wd-build-bridge-missed]')], [0, 0], 'nothing more is said of English\'s material');
  t.eq(await flat(t, CHECK), NUMBERS, 'the check still says its numbers');
});

page('bridge: a device builds nothing', at(', a device', 'phone'), async t => {
  t.eq([await t.count('[data-wd-build-bridge]'), await t.count(BUILD), await t.count('[data-wd-build-stop]'), await t.count('[data-get-corpus]')], [0, 0, 0, 0], 'on a device: no material nor sentences to get, no build');
  t.eq(await flat(t, CHECK), NUMBERS, 'on a device: the check\'s numbers alone');
});

/* the verdict above the bar, the piece tapped below what stands at the top */
const place = t => t.see(() => {
  const box = s => document.querySelector(s).getBoundingClientRect();
  return {bar: Math.round(box('.dk-answerbar').top), end: Math.round(box(document.querySelector('[data-wd-self-rate]') ? '[data-wd-self-rate]' : '#study-result').bottom), word: Math.round(box('#study-stage .wd-help').top),
    top: Math.round(Math.max(0, ...[...document.querySelectorAll('.m-topbar, .topbar, .dk-bar')].map(b => b.getBoundingClientRect().bottom)))};
});
const low = t => t.see(() => scrollBy(0, document.querySelector('#study-result').getBoundingClientRect().bottom - document.querySelector('.dk-answerbar').getBoundingClientRect().top + 12));
const open = t => t.see(s => [...document.querySelectorAll(s)].map(x => x.getAttribute('aria-expanded')), HELP);

for (const [scene, form] of [[', a compound', 'desk'], [', a compound', 'mobile'], [', app/a compound', 'phone']])
  page('bridge: a compound in a sentence, ' + form, at(scene, form), async t => {
    t.eq(await t.texts(HELP), ['سفارش', 'دادم'], form + ': both pieces of the compound are marked');
    await t.press(HELP + ':last-of-type');
    t.eq([await t.count(SAYS), await flat(t, SAYS)], [1, 'سفارش دادم — to order'], form + ': one line for the compound, with what it means here');
    t.eq(await open(t), ['true', 'true'], form + ': both pieces open together');
    await t.press(RIGHT);
    await t.press('#btn-check');
    for (const n of [0, 1]) {
      await t.key('Escape');
      if (form !== 'desk') await low(t);
      await t.see(([s, n]) => document.querySelectorAll(s).forEach((x, i) => x.toggleAttribute('data-here', i === n)), [HELP, n]);
      await t.press(HELP + '[data-here]', {scroll: form === 'desk'});
      const piece = n ? 'دادم' : 'سفارش';
      t.eq(await t.text(HEAD), 'سفارش دادن', `${form}: after the answer ${piece} opens the compound's entry`);
      t.eq(await open(t), ['true', 'true'], `${form}: ${piece} pressed, both pieces are lit`);
      if (form !== 'desk') { const m = await place(t); t.ok(m.end <= m.bar && m.word >= m.top, `${form}: ${piece} pressed, the verdict still ends above the bar and the piece is in view`, m); }
    }
  });

page('bridge: a harder word pressed after the answer', at(', a harder word', 'mobile'), async t => {
  t.eq(await t.texts(HELP), ['سفارش'], 'a harder word of one piece is marked by itself');
  await t.press(RIGHT);
  await t.press('#btn-check');
  await low(t);
  await t.press(HELP, {scroll: false});
  t.eq(await t.shown(SAYS), true, 'its line opens, above the verdict');
  const m = await place(t);
  t.ok(m.end <= m.bar && m.word >= m.top, 'and the verdict still ends above the bar, the word in view', m);
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* WHERE A PAIR'S LEVELS COME FROM (lib/words.js, "Where the levels come from"): a CEFR list of the person's own names them, a frequency list orders the
   words; what is read, refused, and what each does to the pack. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-levels/' + scene, form, open: true});
const CARD = 'details[data-wd-sources]', FREQ = '[data-wd-freq]', NAMES = '[data-levels] .wd-rname', SAID = '[data-levels-said]', PLAIN = ['Level 1', 'Level 2', 'Level 3'];
const N = n => Array.from({length: n}, (_, i) => i);
const LIST = ['Wort;Niveau', ...N(25).map(i => (i === 3 ? 'A1W3EN' : 'a1w' + i) + ';A1'), ...N(16).map(i => `b1w${i};B1`), ...N(6).map(i => `b1w${16 + i};A2`),
  'c1w0;C1', 'c1w1;C1', 'c1w2;B2', 'fehlt;A1', 'kaputt', 'doppelt;A1;B2'].join('\n') + '\n';
const open = t => t.see(s => document.querySelector(s).open, CARD), pack = t => t.attr('[data-pack-state]', 'data-pack-state');
const bring = async t => {
  await t.page.locator('[data-wd-cefr-file]').setInputFiles({name: 'goethe-a1-b1.csv', mimeType: 'text/csv', buffer: Buffer.from(LIST, 'utf-8')});
  await t.settle();
  const got = [await t.text('[data-wd-cefr-result] [data-said]'), await t.texts('[data-wd-cefr-result] [data-refused] li')];
  await t.press('[data-wd-cefr-done]');
  return got;
};

page('levels: a CEFR list of one\'s own', at('pair'), async t => {
  t.eq(await open(t), false, 'the card is folded');
  await t.press(CARD + ' > summary');
  t.eq([await open(t), await t.texts(NAMES), await pack(t)], [true, PLAIN, 'current'], 'open; the levels are only numbered');
  t.has(await t.text(SAID), 'They are not CEFR levels.', 'and it says that they are not CEFR levels');
  t.eq([await t.see(() => document.querySelector('[data-wd-cefr-import]').firstChild.textContent), await t.count('[data-wd-cefr-remove]')], ['Import a CEFR list…', 0], 'a list can be brought, and there is none to remove');
  t.eq(await bring(t), ['Read 53 lines of goethe-a1-b1.csv: 51 words kept, 50 of them words of this pair’s pack. 2 lines refused:', ['line 53: “kaputt” — no level A1 to C2', 'line 54: “doppelt;A1;B2” — two levels (A1, B2)']], 'it says what was read and kept, and each line refused, with why');
  t.eq(await t.texts(NAMES), ['Level 1 · A1', 'Level 2 · B1', 'Level 3'], 'a level is named after most of its words; one with too few stays a number');
  t.has(await t.text(SAID), 'come from your own list for German', 'and the names are said to be from one\'s own list');
  t.has((await t.text('[data-wd-cefr]')).replace(/\s+/g, ' '), /goethe-a1-b1\.csv.*51 words, 50 of them in this pack/, 'the card names the list, with its figures');
  t.eq(await pack(t), 'current', 'the pack does not change: the list moves no word');
  const f = (await t.later('the lists')).cefr;
  t.eq([/^# CEFR list imported from goethe-a1-b1\.csv on \d{4}-\d{2}-\d{2}\n/.test(f), f.includes('a1w0\tA1\n'), f.includes('A1W3EN\tA1\n'), f.includes('kaputt')], [true, true, true, false], 'the list is kept as it was read');
  await t.press('[data-wd-cefr-remove]');
  await t.press('[data-wd-cefr-remove-go]');
  t.eq([await t.texts(NAMES), /They are not CEFR levels\./.test(await t.text(SAID)), (await t.later('the lists')).cefr], [PLAIN, true, null], 'removed, the names go, and its file');
});
page('levels: a frequency list', {...at('pair'), refusals: [/ERR_CONNECTION_RESET/]}, async t => {
  await t.press(CARD + ' > summary');
  if (!await t.see(() => document.querySelector('[data-wd-needs]').open)) await t.press('[data-wd-needs] > summary');
  t.eq([await t.attr(FREQ, 'data-freq'), await t.text('[data-wd-freq-get]')], ['none', 'Get the frequency list · 1 KB…'], 'none here; the button says how much it is');
  t.has(await t.text(FREQ), 'ranked by how many sentences hold each', 'and what orders the words without it');
  await t.press('[data-wd-freq-get]');
  const w = await t.text('.wd-sheet-body');
  t.eq([/A frequency list for German: 1 KB will be downloaded/.test(w), /This computer has .* free\./.test(w), /CC BY-SA 4\.0/.test(w)], [true, true, true], 'before it is fetched: its size, the room left, its licence');
  const lost = t.holdAnswer(/POST \/lookup\/api\/freq/, {lose: 'before'});
  await t.press('[data-wd-freq-go]', {settle: false});
  for (let k = 0; k < 8 && !lost.seen; k++) await t.move(500);
  await lost.go();
  await t.move(9000);
  t.ok(lost.seen > 0, 'one question how far it is gets no answer', lost.seen);
  t.eq([await t.attr(FREQ, 'data-freq'), (await t.later('the lists')).freq], ['here', 'der\ndie\nund\ntom\na1w0\nb1w0\n'], 'fetched: the words in their order, without the counts');
  t.eq([/6 words/.test(await t.text(FREQ)), await t.count('[data-wd-freq-get]')], [true, 0], 'the card says so, and does not offer it again');
  t.eq([await pack(t), /a frequency list was installed after the pack was built/.test(await t.text('[data-pack-state]'))], ['behind', true], 'the pack is behind it now, and says why');
  const st = await t.post('/lookup/api/status', {}), de = st.languages.find(l => l.code === 'de').freq;
  t.eq([de.have, de.words, /FrequencyWords/.test(st.credits.freq.who)], [true, 6, true], 'the reading help knows the list, with its credit');
  await t.open('/licences/');
  t.has(await t.text('body'), /Words: frequency lists[^]*hermitdave\/FrequencyWords/, 'and the licences name where it is from');
});
page('levels: on a device', at('app/pair', 'phone'), async t => {
  t.eq([await t.attr(FREQ, 'data-freq'), await t.count('[data-wd-freq-get]'), await open(t)], ['device', 0, false], 'no frequency list to get: a device builds no pack');
  await t.press(CARD + ' > summary');
  t.eq([await open(t), (await t.small('[data-wd-sources]')), await t.sideways()], [true, [], 0], 'the card opens, every control the size of a finger');
  t.has((await bring(t))[0], /^Read 53 lines/, 'a list is brought there too');
  t.eq(await t.texts(NAMES), ['Level 1 · A1', 'Level 2 · B1', 'Level 3'], 'and names the levels');
  t.eq([await t.count('[data-wd-cefr-remove]'), await t.small('[data-wd-sources]'), await t.sideways()], [1, [], 0], 'it can be removed again; every control still the size of a finger, and nothing past the side');
  await t.open('/m/settings/reading/');
  t.has(await t.text('li[data-item="freq:de"]'), 'Frequency list', 'the settings of the device have the list\'s row');
});

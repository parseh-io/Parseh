// SPDX-License-Identifier: GPL-3.0-or-later
/* THE MEANINGS A DECK IS LEAST SURE OF, READ BY AN AI ASSISTANT (lib/words.js, lib/glossreview.js; a0.8.11): the line under the pack, the
   dialog in a deck's words, its answers taken in, and a corrected meaning on the word's page with its way back. */
import { page } from '../stage.mjs';
import { faint, theme } from '../../lib/words_read.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-corrected/' + scene, form, open: true});
const flat = x => (x || '').replace(/\s+/g, ' ').trim();
const LINE = '[data-wd-review]', OPEN = '[data-wd-review-open]', BOX = '.pr-box', FIXED = '[data-wd-fixed]';
const press = (t, words) => t.see(([w]) => { const b = [...document.querySelectorAll('.pr-box button')].find(x => x.textContent.trim() === w); b.setAttribute('data-t', w.length); return '[data-t="' + w.length + '"]'; }, [words]).then(s => t.press(s));

for (const form of ['desk', 'phone']) page('corrected: the review from the pair\'s page, ' + form, at('the pair', form), async t => {
  t.has(flat(await t.text(LINE)), 'Parseh is unsure of 2 meanings of this deck, 1 of them the first its word is taught with.', form + ': how many it is unsure of');
  await t.press(OPEN);
  const said = flat(await t.text(BOX));
  t.has(said, 'Have an AI assistant review the meanings', form + ': the dialog is about meanings');
  t.lacks(said, /\bgloss|passage/i, form + ': and never says glosses or passages');
  t.eq((await t.texts('.pr-level b')).map(flat), ['The first meaning of a word', 'Every doubtful meaning'], form + ': two levels');
  t.eq(await t.sideways(), 0, form + ': nothing goes out of the screen');
  await press(t, 'Prepare the folder');
  t.has(flat(await t.text(BOX)), /the least sure meanings of a practice deck/, form + ': the request to send');
  await t.later('the assistant answers');
  await press(t, 'Take the answers in');
  t.has(flat(await t.text(BOX)), /Taken in: 1 changed.*/, form + ': the answer is taken in');
  t.has(flat(await t.text('.pr-list')), /acciuga earth → anchovy/, form + ': and listed');
  await press(t, 'Close');
  t.has(flat(await t.text(LINE)), /unsure of 1 meaning of this deck\. 1 meaning is corrected\./, form + ': the page counts it');
});
page('corrected: on a device a paired computer prepares it', at('app/the pair', 'phone'), async t => {
  await t.press(OPEN);
  const said = flat(await t.text(BOX));
  t.has(said, 'An AI assistant reviews the meanings in a folder on a computer', 'the folder is a computer\'s');
  t.has(said, 'Study computer', 'and the computer is named');
  t.lacks(said, /\bgloss|passage/i, 'still in a deck\'s words');
});
for (const [form, a] of [['desk', ''], ['phone', 'app/']]) for (const [c, now] of [['it', 'anchovy'], ['fa', 'fish']])
  page(`corrected: the word's page, ${c}, ${form}`, at(`${a}the word, ${c}`, form), async t => {
    t.has(flat(await t.text(FIXED)), `The meaning “${now}” was corrected by an AI assistant: the pack says “earth”.`, `${c} ${form}: what was corrected`);
    for (const th of ['light', 'dark', 'sepia']) { await theme(t, th); t.eq(await faint(t, FIXED), [], `${c} ${form}: it reads, ${th}`); }
    t.eq(await t.small(FIXED + ' button'), [], `${c} ${form}: its button takes a finger`);
    await t.press('[data-wd-fix-back]');
    t.eq(await t.count(FIXED), 0, `${c} ${form}: taken back, nothing is said of it`);
    t.has(flat(await t.text('.wd-main')), 'earth', `${c} ${form}: and the pack's meaning is there again`);
  });

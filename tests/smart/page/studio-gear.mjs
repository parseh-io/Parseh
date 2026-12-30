// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS OF THE ⚙ ON A DOCUMENT, IN THE EDITOR AND ON A DECK (static/gear.js): what each setting is called, what is said of
   it, from where to where it goes, and what the phone's list says is set.  What each one does: settings-studio.mjs.  Scene: scenes/settings.py. */
import { page } from '../stage.mjs';

const at = {scene: 'settings/studio', form: 'desk', storage: {parseh_theme: 'light'}};
/* a group as it is read: its caption, then [name, what is said of it, a slider's least, most and step] of each row */
const group = (t, g) => t.see(g => { const e = document.querySelector(`.pg-panel [data-pg-group="${g}"]`); return [e.querySelector('.pg-gtitle').textContent, (e.querySelector('.pg-caption') || {}).textContent, ...[...e.querySelectorAll('.pg-row')].filter(r => !r.hidden).map(r => {
  const i = r.querySelector('input[type=range]'); return [(r.querySelector('.pg-nametext') || r.querySelector('button')).textContent, (r.querySelector('.pg-help') || {textContent: ''}).textContent, ...(i ? [i.min, i.max, i.step].map(Number) : [])]; })]; }, g);
const gear = async (t, g) => { await t.see(g => ParsehGear.mounted().open(g), g); await t.settle(); await t.move(300); };
const KEPT = 'Saved on this device.';
const TEXT = pdf => ({
  fa: ['Persian text size', `How big the Persian text is compared with the Latin text around it (1× = the same size). ${pdf ? 'The PDF you build uses the same size.' : 'Documents use the same size.'}`, .8, 2.6, .02],
  base: ['Latin text size', `How big the Latin-script text (the explanations around the Persian) is, from 13 to 23 pixels.${pdf ? ' The text width follows it unless you set the width yourself.' : ''}`, 13, 23, .5],
  width: ['Text width', 'How wide the column of text may grow on a wide screen; on a narrow screen it always fits.', 420, 1400, 1],
  lead: ['Line spacing', 'The space between lines: 1 is the usual, more is airier.', 1.15, 2, .05],
  voce: ['Headword size', 'How big the word at the top of each dictionary-style entry is, as a multiple of the text size.', 2.2, 4.6, .1],
  justify: ['Justify the text', 'Straight left and right edges, with words hyphenated at line ends, the way the PDF sets it.']});

page('what the ⚙ says of a document, the editor and a deck', at, async t => {
  await t.open(t.notes.at.doc); await gear(t, 'text');
  const text = await group(t, 'text'), D = TEXT(true);
  t.eq(text.slice(0, -1), ['Text', KEPT, D.fa, D.base, D.width, D.lead, D.voce, D.justify], 'a document: the text, with how far each goes');
  t.eq(text.at(-1), ['Put the text back to normal', 'Sets every size above back to the one the PDF starts from.'], 'and the way back');
  t.eq((await group(t, 'exercises')).slice(0, 4), ['Exercises', KEPT, ['Hide transliterations', 'Hides the line that spells how a word sounds in Latin letters on every exercise flashcard, so you read the script itself.'],
    ['Drag to answer', 'Lets you drag words into place in exercises that offer it. Off by default on a touch screen, where tapping is easier.']], 'its exercises');
  t.eq(await group(t, 'page'), ['Page', KEPT, ['Hide the bars', 'Puts the header away so the text has the whole window; a small ⌄ at the top corner brings it back.']], 'its page');
  t.eq([await t.text('#btn-bars'), await t.text('#btn-bars-show')], ['⌃ hide bars', '⌄ show bars'], 'whose own buttons are called alike');
  await t.open(t.notes.at.edit); await gear(t, 'editor');
  t.eq((await group(t, 'editor')).slice(0, 3), ['Editor', 'Saved on this device, for this document.', ['Write the source right to left', 'Which way the source text box runs, for a right-to-left language. Remembered for this document.']], 'the editor: which way it is written, for this document');
  await t.open(t.notes.at.deck); await gear(t, 'text');
  const X = TEXT(false); X.base[1] = (await group(t, 'text'))[3][1];
  t.has(X.base[1], 'How big the Latin-script text (the explanations around the Persian) is, from 13 to 23 pixels.', 'a deck: the size of the Latin text');
  t.eq(await group(t, 'text'), ['Text', KEPT, X.fa, X.base, X.lead, X.justify], 'and of the rest, which documents share');
});
page('what a phone\'s list says is set', {...at, form: 'mobile'}, async t => {
  const said = () => t.see(() => Object.fromEntries([...document.querySelectorAll('.pg-irow')].map(r => [r.dataset.pgIndex, r.querySelector('.pg-isum').textContent])));
  await t.open(t.notes.at.doc); await t.press('[data-parseh-gear]'); await t.move(300);
  let was = await said();
  t.eq(was.text, 'Persian text 1.52×', 'the text by its first size');
  for (const [g, rows] of [['exercises', [['translit', 'transliterations hidden'], ['drag', 'drag']]], ['page', [['bars', 'bars hidden']]]])
    for (const [id, words] of rows) {
      t.ok(!was[g].includes(words), `${g}: not “${words}” yet`, was[g]);
      await gear(t, g); await t.press(`.pg-panel [data-pg-row="${id}"] [role=switch]`);
      was = await said();
      t.has(was[g], words, `turned on, it says “${words}”`);
    }
});
page('the type of the text as an older Parseh kept it', at, async t => {
  await t.open(t.notes.at.doc);
  await t.see(() => { localStorage.setItem('exlex-typo:global', JSON.stringify({fa: 1.9, base: 17, theme: 'dark'})); });
  await t.reload();
  const ground = () => t.see(() => getComputedStyle(document.querySelector('.sheet')).backgroundColor);
  const lit = await ground();
  await t.see(() => { localStorage.setItem('exlex-typo:global', JSON.stringify({fa: 1.9, base: 17})); }); await t.reload();
  t.eq([lit, await t.see(() => document.querySelector('.sheet').style.getPropertyValue('--fa-scale'))], [await ground(), '1.9'], 'a colour that an older Parseh kept with the type of the text is not worn; the type is');
});
page('a document whose ⚙ did not come', at, async t => {
  await t.page.addInitScript(() => Object.defineProperty(window, 'ParsehGear', {get: () => undefined, set: () => {}}));      // the panel's script never read
  await t.open(t.notes.at.doc);
  t.eq([await t.count('[data-parseh-gear]'), await t.shown('#btn-typo')], [0, false], 'shows neither the ⚙ nor Aa, which would do nothing');
  t.eq([await t.shown('.sheet'), await t.shown('#btn-toc'), await t.shown('[data-parseh-theme]')], [true, true, true], 'and is read as ever');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* MANY EXERCISES OF A DECK AT ONCE (static/decks.js): picked one by one, in a range, by what is shown or by a tag; tagged,
   set to new, copied, moved, deleted; crammed.  And a card copied as text on a card sheet, pasted into "Add exercise…".
   Scenes: scenes/exercises-desk.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'exercises/desk: ' + scene, open: true, ...more});
const api = path => '/exercises/api/decks/' + path;
const items = async (t, path = t.notes.deck) => (await t.get(api(path))).items || [];
const toast = t => t.text('#toast');
const nth = (n, sel = '.dk-select') => `.dk-row:nth-child(${n} of .dk-row) ${sel}`;
const picked = t => t.see(() => [...document.querySelectorAll('.dk-row')].map(r => r.querySelector('.dk-select').checked ? 1 : 0).join(''));
const says = t => t.text('#browse-selected');
const shift = async (t, sel) => { await t.page.keyboard.down('Shift'); await t.press(sel); await t.page.keyboard.up('Shift'); };
const answer = async (t, words) => t.press(await t.see(w => { const b = [...document.querySelectorAll('.dk-modal button')].find(b => b.textContent.trim() === w); b.id = 'answered-' + w.replace(/\W/g, ''); return '#' + b.id; }, words));
const kind = (t, c) => t.choose('#browse-type', c);

page('exercises picked', at('many exercises'), async t => {
  t.has(await t.text('.dk-selection-hint'), 'Shift-click', 'the page says how a range is picked');
  await t.press(nth(1)); await shift(t, nth(3));
  t.eq(await picked(t), '111', 'Shift-click on a box picks all from the last one pressed');
  await t.press(nth(3)); await shift(t, nth(1));
  t.eq(await picked(t), '000', 'and lets a range go, backwards too');
  await t.press(nth(1)); await shift(t, nth(3, '.dk-row-toggle'));
  t.eq([await picked(t), await t.count('.dk-row.open')], ['111', 0], 'Shift-click on a row picks as well, and does not open it');
  await kind(t, 'flashcard');
  await t.press(nth(1)); await shift(t, nth(2));
  t.eq([await picked(t), await says(t)], ['00', '1 selected'], 'a range let go leaves picked what the filter hides');
  await kind(t, '');
  await t.press('#btn-select-all');
  t.eq([await picked(t), await says(t)], ['111', '3 selected'], 'Select all');
  await t.press('#btn-deselect-all');
  t.eq(await picked(t), '000', 'Deselect all');
  await kind(t, 'flashcard'); await t.press('#btn-select-shown');
  t.eq([await picked(t), await says(t)], ['11', '2 selected'], 'Select shown picks what the filter leaves');
  await kind(t, ''); await t.press('#btn-select-all'); await kind(t, 'flashcard'); await t.press('#btn-deselect-shown');
  t.eq([await picked(t), await says(t)], ['00', '1 selected'], 'Deselect shown lets go of what is shown');
  await kind(t, '');
  t.eq(await picked(t), '001', 'and only of that');
});
page('exercises tagged, copied, moved and deleted together', at('many exercises'), async t => {
  const tag = async (button, words, name) => { await t.press(button); if (name) await t.fill('.dk-modal input[type=text]', name); await answer(t, words); };
  const tags = () => t.see(() => [...document.querySelectorAll('.dk-row')].map(r => (r.querySelector('.dk-item-tags') || {textContent: ''}).textContent.trim()));
  const ids = t.notes['deck-ids'];
  await t.press('#btn-select-all');
  await t.press('#btn-bulk-new'); await answer(t, 'Set to new');
  t.eq([await t.count('.dk-modal'), await picked(t)], [0, '111'], 'set to new, they stay picked');
  await tag('#btn-bulk-add-tag', 'Add tag', 'Old');
  t.all(await tags(), x => x.includes('old'), 'a tag is given to each');
  t.eq(await picked(t), '111', 'and they stay picked');
  await tag('#btn-bulk-remove-tag', 'Remove tag');
  t.all(await tags(), x => !x.includes('old'), 'and taken from each');
  t.eq(await picked(t), '111', 'and they stay picked still');
  await tag('#btn-bulk-add-tag', 'Add tag', 'New');
  await t.choose('#browse-tag', 'new');
  t.eq(await t.count('.dk-row'), 3, 'the filter by tag finds them');
  await t.choose('#browse-tag', '');
  await t.press('#btn-deselect-all');
  await t.press('#btn-select-tag'); await answer(t, 'Select matching');
  t.eq(await picked(t), '111', 'Select by tag picks all that have it');
  await t.press(`.dk-row[data-id="${ids[2]}"] .dk-select`);
  t.eq(await picked(t), '110', 'one is let go alone');
  await t.press('#btn-bulk-copy'); await t.choose('.dk-modal select', t.notes.target); await answer(t, 'Copy to deck');
  t.eq([(await items(t, t.notes.target)).map(i => i.schedule.state), await picked(t), (await items(t)).length], [['new', 'new'], '110', 3], 'copied to another deck, they start new there, and stay picked here');
  await t.press(`.dk-row[data-id="${ids[2]}"] [data-x="move"]`); await t.choose('.dk-modal select', t.notes.target); await answer(t, 'Move to deck');
  t.eq([await t.count('.dk-row'), (await items(t)).length, (await items(t, t.notes.target)).length], [2, 2, 3], 'one moved from its row is there, and here no more');
  await t.press('#btn-select-all');
  await t.press('#btn-bulk-move'); await t.choose('.dk-modal select', t.notes.target); await answer(t, 'Move to deck');
  t.eq([await t.see(() => location.pathname), await t.count('.dk-row'), await says(t)], [`/exercises/deck/${t.notes.target}/`, 5, '2 selected'], 'moved together, the other deck is opened with them picked');
  await tag('#btn-bulk-add-tag', 'Add tag', 'moved');
  t.eq((await tags()).filter(x => x.includes('moved')).length, 2, 'and they can be tagged there at once');
  await t.press('#btn-select-all');
  await t.press('#btn-bulk-delete'); await answer(t, 'Delete selected');
  t.eq([(await items(t, t.notes.target)).length, await t.shown('#browse-empty'), await says(t)], [0, true, '0 selected'], 'deleted together, the deck is empty and nothing is picked');
});

/* ---------------- crammed */
const STAGE = '#cram-stage ';
const subtype = t => t.attr(STAGE + '.exercise', 'data-subtype');
const place = async t => { const wants = await t.see(() => [...document.querySelectorAll('#cram-stage .ex-match-drop')].map((d, i) => { d.id = 'drop-' + i; return d.dataset.answer; }));
  for (let i = 0; i < wants.length; i++) { await t.press(`${STAGE}.ex-item[data-item="${wants[i]}"]`); await t.press('#drop-' + i); } };
async function rightly(t) {
  const k = await subtype(t);
  if (k === 'flashcard') { await t.press('#cram-show'); await t.press('#cram-correct'); return; }
  if (k === 'true-false') await t.press(STAGE + '.ex-option[data-correct="1"]'); else await place(t);
  await t.press('#cram-check');
  t.eq(await t.text('#cram-result'), 'Correct', k + ' answered right: Correct');
  await t.press('#cram-next');
}
const listed = (t, sel) => t.see(s => [...document.querySelectorAll(s + ' .dk-cram-item')].map(b => [b.querySelector('.ex-kicker').textContent, (b.querySelector('.dk-cram-meta') || {textContent: ''}).textContent]).sort(), sel);
page('a deck crammed', at('many exercises, cramming'), async t => {
  await t.press('#btn-select-all');
  await t.press('#btn-cram');
  t.eq(await t.see(() => location.pathname), `/exercises/deck/${t.notes.deck}/cram`, 'cards and exercises are crammed together');
  // each once: a card wrong, a card right, the choice wrong, the match left empty
  const seen = [];
  let wrong = '';
  for (let n = 0; n < 4; n++) {
    const k = await subtype(t);
    seen.push(k);
    t.eq(await t.shown('#cram-skip'), true, `${n + 1}: not answered yet, it can be skipped`);
    if (k === 'flashcard') {
      const front = await t.text(STAGE + '.ex-card-front');
      await t.press('#cram-show');
      t.eq([await t.count(STAGE + '.ex-flashcard.flipped'), await t.shown('#cram-wrong'), await t.shown('#cram-skip')], [1, true, true], `${n + 1}: a card is shown, then said to be right or wrong, or skipped still`);
      if (wrong) await t.press('#cram-correct'); else { wrong = front; await t.press('#cram-wrong'); }
      continue;
    }
    if (k === 'true-false') await t.press(STAGE + '.ex-option[data-correct="0"]');
    await t.press('#cram-check');
    t.eq([await t.text('#cram-result'), await t.shown('#cram-skip')], ['Not quite', false], `${n + 1}: checked: not quite, and nothing left to skip`);
    if (k === 'match-translations') t.eq(await t.count('#cram-solution .ex-match-drop .ex-item'), 2, 'a match left empty has its right answer below');
    await t.press('#cram-next');
  }
  t.eq([seen.sort(), await t.text('#cram-progress')], [['flashcard', 'flashcard', 'match-translations', 'true-false'], '5 of 7'], 'the four once each, then the three wrong ones again');
  for (let n = 0; n < 3; n++) {
    if (await subtype(t) === 'flashcard') t.eq(await t.text(STAGE + '.ex-card-front'), wrong, 'the card that comes back is the one that was wrong');
    await rightly(t);
  }
  t.eq([await t.shown('#cram-done'), await t.text('#cram-tally')], [true, '4 exercises: 1 right the first time, 3 wrong at least once.'], 'it ends when each has been right, and says how it went');
  t.eq(await listed(t, '#cram-wrong-list'), [['Flashcard', 'wrong once, then right'], ['Match translations', 'wrong once, then right'], ['True or false', 'wrong once, then right']], 'naming those that were wrong');
  t.eq(await t.shown('#cram-skipped-list'), false, 'with none skipped, no list of them');
  await t.press('#cram-wrong-list .dk-cram-item');
  t.eq([await t.attr('#cram-wrong-list .dk-cram-item', 'aria-expanded'), await t.count('#cram-wrong-list .dk-cram-solved:not([hidden]) .exercise')], ['true', 1], 'a press on one shows it solved');
  // the wrong ones again, the first of them skipped
  await t.press('#cram-wrong-list [data-x="again"]');
  t.eq([await t.text('#cram-progress'), await t.shown('#cram-done')], ['1 of 3', false], 'those three can be crammed again');
  const skipped = {'flashcard': 'Flashcard', 'true-false': 'True or false', 'match-translations': 'Match translations'}[await subtype(t)];
  await t.press('#cram-skip');
  await rightly(t); await rightly(t);
  t.eq([await t.text('#cram-tally'), await t.shown('#cram-wrong-list'), (await listed(t, '#cram-skipped-list')).map(x => x[0])], ['3 exercises: 2 right the first time, 1 skipped.', false, [skipped]], 'the end says which was skipped');
  t.eq((await items(t)).map(i => [i.schedule.state, i.reps]), Array(4).fill(['new', 0]), 'cramming changes nothing of what is due');
  await t.press('#cram-done .dk-back');
  t.eq(await picked(t), '1111', 'back in the deck, the same are picked');
});

/* ---------------- a card copied as text, pasted */
const form = t => t.see(() => ({title: document.querySelector('.ex-form-modal h3').textContent, save: document.querySelector('.ex-form-modal [data-x="save"]').textContent, jolly: [...document.querySelectorAll('.ex-form-modal textarea.ex-jolly-text')].map(x => x.value)}));
page('a card pasted into Add exercise', at('a card pasted', {allow: ['clipboard-read', 'clipboard-write']}), async t => {
  const clip = t.notes.clip;
  // the text the card sheets copy, made by the kit they use
  await t.see(() => new Promise((ok, no) => { const s = document.createElement('script'); s.src = '/lib/cardkit.js'; s.onload = ok; s.onerror = no; document.head.append(s); }));
  const cards = await t.see(path => ({
    jolly: ParsehCards.markdown({latin: true, jolly: {'front-primary': '[wound]{tl}\n![](' + path + ')', 'front-secondary': 'waʊnd', 'back-primary': '| tense | form |\n|---|---|\n| past | wound |', 'back-secondary': 'wound the clock'}}, 'jolly'),
    vocab: ParsehCards.markdown({latin: true, fa: 'wound', en: 'past of wind', dir: 'both-random', audio: {side: 'front', path}}, 'vocab')}), clip.path);
  t.all([[cards.jolly, `  ![](${clip.path})\n`], [cards.vocab, `front-audio: ${clip.path}\n`], [cards.vocab, 'direction: both-random\n']], ([text, part]) => text.includes(part), 'a card sheet copies a card with its recording, and which side comes first');
  const copy = words => t.see(w => navigator.clipboard.writeText(w), words);
  await copy('Copied from the reader:\n\n' + cards.jolly + '\n(end)\n');
  await t.press('#btn-add-exercise');
  t.eq(await t.text('.ex-picker button[data-x="paste"]'), 'Paste markdown…', '“Add exercise…” takes text that was copied');
  await t.press('.ex-picker [data-x="paste"]');
  t.eq(await t.see(() => document.activeElement.matches('.ex-picker textarea.ex-paste')), true, 'in a box that has the focus');
  const dir = () => t.attr('.ex-picker textarea.ex-paste', 'dir');
  await t.press('.ex-picker .ex-text-direction');
  const rtl = await dir();
  await t.press('.ex-picker .ex-text-direction');
  t.eq([rtl, await dir()], ['rtl', 'ltr'], 'written from right to left, or from left to right');
  await t.see(() => document.querySelector('.ex-picker textarea.ex-paste').focus());
  await t.key('Control+V');
  await t.press('.ex-picker [data-x="open"]'); await t.move(1000);
  t.eq(await form(t), {title: 'Add Embedded Jolly flashcard', save: 'Add to deck', jolly: ['[wound]{tl}\n![](' + clip.path + ')', 'waʊnd', '| tense | form |\n|---|---|\n| past | wound |', 'wound the clock']}, 'the card opens in its form, field by field, without the words around it');
  t.eq(await t.see(() => { const a = document.querySelector('.ex-form-preview .ex-card-front figure.audio audio'); return [a && new URL(a.currentSrc || a.src || a.querySelector('source').src).pathname, document.querySelectorAll('.ex-form-preview .ex-card-back table').length]; }), ['/clips/media/' + clip.name, 1], 'its preview has the table, and plays the recording still in the tray');
  await t.press('.ex-form-modal [data-x="save"]');
  t.has(await toast(t), /^Added to “Clock deck”$/, 'added, with nothing missing');
  t.eq((await items(t)).map(i => i.markdown), [cards.jolly.trim()], 'the deck has the card as it was copied');
  const size = u => t.see(async u => { const r = await fetch(u); return [r.status, (await r.arrayBuffer()).byteLength]; }, u);
  t.eq([await size(`/exercises/media/${t.notes.deck}/audio/${clip.name}`), await size('/clips/media/' + clip.name)], [[200, 427], [200, 427]], 'the recording came into the deck with it, and the tray keeps its own');
  // straight on the kinds of exercise
  await copy(cards.vocab);
  await t.press('#btn-add-exercise');
  await t.key('Control+V');
  t.eq([(await form(t)).title, await t.see(() => [...document.querySelectorAll('.ex-form-modal .ex-author-field')].find(l => (l.querySelector(':scope > span') || {}).textContent === 'Front recording path').querySelector('input:not([type=file])').value)], ['Add Embedded vocabulary flashcard', clip.path], 'pasted over the kinds of exercise, it opens in its form at once, its recording in its field');
  await t.press('.ex-form-modal [data-x="save"]');
  t.ok((await items(t)).some(i => i.markdown === cards.vocab.trim()), 'and it is saved as it was copied');
  // what is not one exercise
  await t.press('#btn-add-exercise'); await t.press('.ex-picker [data-x="paste"]');
  for (const [text, words] of [['wound the clock', /^There is no :::exercise block to open/], [cards.jolly + '\n' + cards.vocab, /^That is 2 exercises: paste one at a time$/]]) {
    await t.fill('.ex-picker textarea.ex-paste', text);
    await t.press('.ex-picker [data-x="open"]');
    t.has(await toast(t), words, 'what is not one exercise is said: ' + words.source);
    t.eq([await t.count('.ex-form-modal'), await t.see(() => document.querySelector('.ex-picker textarea.ex-paste').value)], [0, text], 'no form is opened, and the text stays: ' + words.source);
  }
  await t.press('.ex-picker [data-x="back"]');
  t.eq([await t.shown('.ex-picker .ex-type-grid'), await t.shown('.ex-picker textarea.ex-paste')], [true, false], 'Back shows the kinds again');
  await t.key('Escape');
  t.eq([await t.count('.ex-picker'), (await items(t)).length], [0, 2], 'Escape closes it, and nothing more is added');
});

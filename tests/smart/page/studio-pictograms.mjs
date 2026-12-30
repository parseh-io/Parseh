// SPDX-License-Identifier: GPL-3.0-or-later
/* THE FRAME THAT LOOKS FOR A PICTOGRAM (lib/pictograms.js), and where it is opened: Settings (to look), the editor (a figure
   at the cursor, ARASAAC's credit at the end), the exercise form of a document and of a deck (exform.js, editor.js).
   Scenes: scenes/studio-pictograms.py; what a word finds: fn/studio-pictograms.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/pictograms: ' + scene, open: true, ...more});
const CREDIT = 'Pictograms author: Sergio Palao. Origin: ARASAAC (http://www.arasaac.org). License: CC (BY-NC-SA). Owner: Government of Aragon (Spain)';
const HOUSES = [2317, 2319, 2318];
const FIG = (word, id) => `![${word}](images/arasaac-${id}.png){width=18 align=center}`, SMALL = (word, id) => `![${word}](images/arasaac-${id}.png)`;
const text = t => t.see(() => document.querySelector('#src').value);
const toast = t => t.text('#toast');
const ids = t => t.see(() => [...document.querySelectorAll('.pg-cell')].map(e => +e.dataset.id));
const under = t => t.texts('.pg-cell .pg-cap');
// a button pressed that opens the frame, and the frame there: its script and its looks are fetched at the first press, by tags put
// in the page then, which the stage does not wait for
const opens = async (t, sel) => {
  await t.press(sel, {settle: false});
  await t.see(async () => {
    const came = e => new Promise(r => { for (const w of ['load', 'error']) e.addEventListener(w, r, {once: true}); });
    const s = document.querySelector('script[src*="/pictograms.js"]'), l = () => document.querySelector('link[data-pictograms]');
    if (s && !window.ParsehPictograms) await came(s);
    if (l() && !l().sheet) await came(l());
  });
  await t.settle();
};
const search = async (t, words) => { await t.fill('.pg-q', words, {settle: false}); await t.key('Enter'); };
const buttons = t => t.see(() => [...document.querySelectorAll('.pg-actions .pg-btn')].map(b => [b.textContent, !b.disabled]));
const gone = async t => await t.count('.pg-overlay') === 0;
const focus = t => t.see(() => { const a = document.activeElement; return a.dataset.id || a.id || a.className; });
// a button by its words
const called = (t, sel, words) => t.see(([sel, words]) => { const b = [...document.querySelectorAll(sel)].find(b => b.textContent.includes(words)); return '#' + (b.id || (b.id = 'b-' + Array.from(words, c => c.codePointAt(0)).join(''))); }, [sel, words]);
const press = async (t, sel, words) => t.press(await called(t, sel, words));
const choose = async (t, word, button) => { await search(t, word); await t.press('.pg-cell'); await press(t, '.pg-actions .pg-btn', button); };
// the picture a document or a deck holds, against the computer's own
const same = (t, path, id) => t.see(async ([path, id]) => { const [a, b] = await Promise.all([path, `/settings/arasaac/picture/${id}.png`].map(p => fetch(p).then(async r => r.ok ? new Uint8Array(await r.arrayBuffer()).join() : p + ': ' + r.status))); return a === b; }, [path, id]);
const mine = (t, id) => same(t, `/studio/media/${t.notes.doc}/images/arasaac-${id}.png`, id);
const credits = s => s.split('Pictograms author').length - 1;
const credited = s => [credits(s), s.trimEnd().endsWith('\n\n' + CREDIT)];

/* ---------------- to look: Settings */
page('looking through the pictograms in Settings', at('the settings'), async t => {
  t.eq(await t.see(() => typeof window.ParsehPictograms), 'undefined', 'the frame is not there before it is asked for');
  await opens(t, '[data-look]');
  t.eq(await t.see(() => { const m = document.querySelector('.pg-modal'); return [m.getAttribute('role'), m.getAttribute('aria-modal'), document.getElementById(m.getAttribute('aria-labelledby')).textContent]; }), ['dialog', 'true', 'Pictograms (ARASAAC)'], 'Look through the pictograms… opens it, named, over the page');
  t.eq([(await ids(t)).length, await t.text('.pg-count'), await t.shown('.pg-more')], [48, '90 pictograms', true], 'with no word typed it lists them all, and shows the first');
  t.has(await t.text('.pg-hidden-note'), /^2 pictograms are left out, because ARASAAC marks them as about violence or sex\. Include them$/, 'and says how many it left out, and why');
  t.all(await t.see(() => Promise.all([...document.querySelectorAll('.pg-cell img')].slice(0, 6).map(i => i.decode().then(() => i.naturalWidth, () => 0)))), w => w > 0, 'their pictures are drawn');
  t.eq([await focus(t), await t.see(() => getComputedStyle(document.documentElement).overflow)], ['pg-q', 'hidden'], 'the keys are in the search, and the page behind does not scroll');
  await t.press('.pg-more');
  t.eq([(await ids(t)).length, await t.shown('.pg-more')], [90, false], 'Show more adds the rest under them');
  await search(t, 'casa');
  t.eq([await ids(t), await under(t), await t.text('.pg-count')], [HOUSES, ['house', 'house', 'detached house'], '3 pictograms for “casa”'], 'a word finds its pictures, the nearest first, and counts them');
  await t.press('.pg-cell');
  t.eq(await t.see(() => { const i = document.querySelector('.pg-big img'); return [i.naturalWidth, i.alt, ...['.pg-word', '.pg-meaning', '.pg-number'].map(s => document.querySelector(s).textContent)]; }), [160, 'house', 'house', 'a building where people live', 'ARASAAC pictogram 2317'], 'one pressed is shown large, with its word, its meaning and its number');
  t.eq([await t.texts('.pg-words dt'), await t.texts('.pg-words dd')], [['English', 'Spanish', 'Persian'], ['house, home', 'casa, hogar', 'خانه']], 'and its words in every language here');
  t.eq([await buttons(t), /^To use a pictogram, open it from the editor/.test(await t.text('.pg-view-only'))], [[], true], 'here it is only looked at, and it says where one is used');
  await t.key('Escape');
  t.eq([await gone(t), await t.see(() => [document.activeElement.hasAttribute('data-look'), getComputedStyle(document.documentElement).overflow !== 'hidden'])], [true, [true, true]], 'Escape shuts it: the keys are back on its button, and the page scrolls again');
});
page('what is looked for', at('the settings'), async t => {
  await opens(t, '[data-look]');
  await search(t, 'casa');
  await t.choose('.pg-lang', 'es');
  t.eq([await under(t), await t.text('.pg-count')], [['casa', 'casa', 'casa unifamiliar'], '3 pictograms for “casa” in Spanish'], 'in one language, the words under the pictures are that language\'s, and the count says which');
  await t.choose('.pg-lang', '');
  // typed, and nothing pressed: it is looked for when the typing stops
  await t.fill('.pg-q', 'خانه', {settle: false});
  await t.move(100);
  t.eq(t.wrote(/search/).filter(w => w.body.q === 'خانه').length, 0, 'while a word is typed nothing is asked');
  await t.move(300);
  t.eq([await ids(t), await t.attr('.pg-cap', 'dir')], [HOUSES, 'auto'], 'then it is found with no key pressed, each word in its own direction');
  await search(t, 'zzzz');
  t.eq([await ids(t), await t.text('.pg-count')], [[], 'No pictogram for “zzzz”.'], 'a word nothing has is said to have none');
  await search(t, 'kiss');
  t.eq([await ids(t), await t.text('.pg-hidden-note')], [[], '1 more pictogram matches but is left out, because ARASAAC marks it as about violence or sex. Include them'], 'one left out is said to be');
  await t.press('.pg-hidden-note .pg-link');
  t.eq([await ids(t), await t.see(() => document.querySelector('.pg-sens input').checked)], [[2500], true], 'Include them lets it in, and ticks the box');
  t.ok(await t.see(() => document.activeElement.matches('.pg-overlay .pg-q')), 'and the keys, whose button is gone, are the search box\'s');
  await t.press('.pg-cell');
  t.eq(await t.texts('.pg-tags .pg-flag'), ['about sex'], 'and it says what ARASAAC says of it');
  await t.press('.pg-sens input');
  t.eq(await ids(t), [], 'unticked, it is left out again');
  // a slow answer never lands over a newer one
  const slow = t.holdAnswer(/POST .*search/, {early: true});
  await t.fill('.pg-q', 'casa', {settle: false});
  await t.key('Enter', {settle: false});
  await t.drawn();
  slow.open = false;
  await search(t, 'árbol');
  await slow.go();
  t.eq(await ids(t), [2400], 'an answer that comes late does not take the place of a later one');
});
page('the frame by the keys', at('the settings'), async t => {
  await opens(t, '[data-look]');
  await search(t, 'house');
  await t.see(() => document.querySelector('.pg-cell').focus());
  await t.key('Enter');
  t.eq(await t.text('.pg-word'), 'house', 'Enter shows the one the keys are on');
  const went = [];
  for (const k of ['ArrowRight', 'End', 'Home', 'ArrowLeft']) { await t.key(k); went.push([await focus(t), await t.attr('.pg-cell[aria-selected=true]', 'data-id')]); }
  t.eq(went, ['2319', '2318', '2317', '2317'].map(x => [x, x]), 'the arrows, End and Home walk the pictures, each shown as it is reached, and stop at the ends');
  const inside = async k => { const at = []; for (let i = 0; i < 12; i++) { await t.key(k, {settle: false}); at.push(await t.see(() => { const e = document.activeElement; return e.closest('.pg-modal') ? e.className || e.tagName : 'OUT'; })); } return at; };
  const fwd = await inside('Tab'), back = await inside('Shift+Tab');
  t.eq([fwd.includes('OUT'), new Set(fwd).size > 3, fwd.lastIndexOf(fwd[0]) > 0, back.includes('OUT')], [false, true, true, false], 'Tab goes round inside the frame, both ways, and never out into the page');
  await t.page.mouse.click(5, 5);
  await t.settle();
  t.eq(await gone(t), true, 'a press outside shuts it');
});

/* ---------------- the editor */
page('a pictogram put on the page', at('an editor'), async t => {
  const id = `/studio/api/docs/${t.notes.doc}`;
  t.eq([await t.see(() => typeof window.ParsehPictograms), await t.see(() => document.querySelector('#btn-images').nextElementSibling.id)], ['undefined', 'btn-pictograms'], 'Pictograms… stands beside Images…, and its frame is not fetched with the page');
  const before = await text(t);
  await opens(t, '#btn-pictograms');
  t.eq(await t.see(() => ['script[src="/lib/pictograms.js"]', 'link[href$="/lib/pictograms.css"]'].map(s => document.querySelectorAll(s).length)), [1, 1], 'it is fetched when the button is pressed, its looks with it');
  t.eq([await t.text('.pg-modal h3'), /images\/ folder/.test(await t.text('.pg-note')), await buttons(t)], ['Add a pictogram to this page', true, [['Add to the page', false], ['Add, keep looking', false]]], 'the frame says what it does and where the copy goes, and adds nothing until one is chosen');
  await search(t, 'árbol');
  t.eq(await under(t), ['árbol'], 'the words under the pictures are in the document\'s language');
  await t.press('.pg-cell');
  t.eq(await buttons(t), [['Add to the page', true], ['Add, keep looking', true]], 'a choice makes both work');
  await press(t, '.pg-actions .pg-btn', 'Add to the page');
  let now = await text(t);
  t.eq([await gone(t), now.includes(FIG('árbol', 2400)), now.startsWith('---\ntitle: Houses\ntarget: es\n---\n')], [true, true, true], 'its figure is in the text under the document\'s header, in a pictogram\'s size, and the frame is shut');
  t.eq([credited(now), /credit/.test(await toast(t))], [[1, true], true], 'ARASAAC\'s credit is the last paragraph, and it is said');
  t.eq(await mine(t, 2400), true, 'the document holds its own copy of the picture');
  t.eq(await t.see(() => { const s = document.querySelector('#src'); return [document.activeElement === s, s.value.slice(s.selectionStart, s.selectionEnd)]; }), [true, 'árbol'], 'the caption is ready to be written over');
  await t.move(400);
  await t.settle();
  t.eq(await t.see(() => { const f = document.querySelector('#sheet figure'); return [f.querySelector('img').naturalWidth, f.querySelector('figcaption').textContent]; }), [160, 'árbol'], 'and the preview draws it');
  await t.key('Control+z');
  t.eq(await text(t), before, 'one undo takes the picture away with the credit it brought');
  for (let i = 0; i < 2; i++) { await opens(t, '#btn-pictograms'); await choose(t, 'árbol', 'Add to the page'); }
  now = await text(t);
  t.eq([now.split(FIG('árbol', 2400)).length - 1, credited(now), (await t.get(id + '/images')).images.map(i => i.name)], [2, [1, true], ['arasaac-2400.png']], 'the same one twice is two figures of one file, with one credit');
});
page('several pictograms added one after the other', at('an editor'), async t => {
  await opens(t, '#btn-pictograms');
  await choose(t, 'perro', 'Add, keep looking');
  t.has(await t.text('.pg-say'), /^Added “perro”\. ARASAAC's credit is now the page's last paragraph\./, 'the frame says what it added, and the first time that the credit was written');
  t.eq([await gone(t), await t.see(() => !!document.activeElement.closest('.pg-modal'))], [false, true], 'it stays, with the keys in it');
  await choose(t, 'gato', 'Add, keep looking');
  t.eq(await t.text('.pg-say'), 'Added “gato”. Choose another, or close this.', 'of the next one it says only that');
  await t.key('Escape');
  const now = await text(t);
  t.eq([now.indexOf(FIG('perro', 2401)) > 0, now.indexOf(FIG('perro', 2401)) < now.indexOf(FIG('gato', 2402)), credited(now)], [true, true, [1, true]], 'both are on the page in the order they were added, with one credit');
});
page('a pictogram where words are selected', at('an editor'), async t => {
  await t.see(() => { const s = document.querySelector('#src'), i = s.value.indexOf('casa'); s.focus(); s.setSelectionRange(i, i + 4); });
  await opens(t, '#btn-pictograms');
  await choose(t, 'sol', 'Add to the page');
  const now = await text(t);
  t.eq([/Una casa/.test(now), now.includes(FIG('sol', 2413)), now.indexOf('casa') < now.indexOf('![sol]')], [true, true, true], 'the words selected stay, and the figure goes in after them');
});
page('a pictogram in a document not saved yet', at('a document not saved yet'), async t => {
  await t.press('#btn-pictograms');
  t.eq([/^Save the document first/.test(await toast(t)), await gone(t)], [true, true], 'it says to save it first, and opens nothing');
});
page('a computer that does not send the frame', at('an editor'), async t => {
  const slow = t.holdAnswer(/GET \/lib\/pictograms\.js/);
  await t.press('#btn-pictograms', {settle: false});
  await t.move(9000);
  t.eq(await toast(t), '', 'it is waited for');
  await t.move(1500);
  t.eq([await toast(t), await gone(t)], ['The pictogram picker did not come: is the computer that runs Parseh reachable?', true], 'for ten seconds, and then it is said');
  await slow.go();
  await opens(t, '#btn-pictograms');
  t.eq(await gone(t), false, 'and the next press asks again');
});
page('an exercise with a pictogram put in from a deck', at('an editor, a deck\'s exercise with one'), async t => {
  await t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await press(t, 'details.dropdown > summary', 'Exercises');
  await t.press('#btn-exercise-deck');
  await t.choose('.ex-from-deck-modal [data-x="deck"]', t.notes.deck);
  await press(t, '.ex-from-deck-modal .dl-item', 'Which house');
  await opens(t, '.ex-from-deck-modal [data-x="insert"]');       // no frame, but the credit is asked of its script
  const now = await text(t);
  t.eq([now.includes('image: images/arasaac-2317.png'), credited(now), await mine(t, 2317)], [true, [1, true], true], 'the page has the exercise, its own copy of the picture, and ARASAAC\'s credit');
});

/* ---------------- the exercise form */
const field = (t, label) => t.see(label => { const f = [...document.querySelectorAll('.ex-form-modal label.ex-author-field')].find(x => x.querySelector('span')?.textContent === label); return '#' + (f.id || (f.id = 'f-' + label.replace(/\W/g, ''))); }, label);
const box = async (t, label) => await field(t, label) + ' :is(input:not([type=file]), textarea)';
const value = async (t, label) => t.see(s => document.querySelector(s).value, await box(t, label));
const fill = async (t, label, words) => t.fill(await box(t, label), words);
const hand = async (t, label) => { await t.press(await box(t, label)); await t.key('Control+End'); };
const form = async (t, type) => { if (!await t.count('details.dropdown[open]:has(#btn-exercise)')) await t.press('details.dropdown:has(#btn-exercise) > summary'); await t.press('#btn-exercise'); await press(t, '.ex-type', type); };
const offers = async t => [await t.text('.pg-modal h3'), (await buttons(t)).map(b => b[0])];
const save = t => t.press('.ex-form-modal [data-x="save"]');
const USE = 'Use this pictogram', PUT = 'Put it in the text';
page('pictograms on a word\'s card', at('an editor'), async t => {
  await form(t, 'Embedded vocabulary flashcard');
  const side = await field(t, 'Front image path');
  t.eq([await t.texts(side + ' .ex-upload-row button'), await t.count(await field(t, 'Front recording path') + ' .ex-pictogram'), await t.shown('[data-x="pictogram"]')], [['Upload…', 'Pictogram…'], 0, true], 'a side\'s picture has Pictogram… beside Upload…, a recording has none, and the form has its own');
  await fill(t, 'Word or expression', 'casa');
  await fill(t, 'Meaning', 'house');
  await opens(t, side + ' .ex-pictogram');
  t.eq(await offers(t), ['A pictogram for this picture', [USE]], 'the frame says what it is for, and offers one thing');
  await choose(t, 'casa', USE);
  t.eq([await gone(t), await value(t, 'Front image path'), await mine(t, 2317)], [true, 'images/arasaac-2317.png', true], 'the document\'s own copy is named in the field');
  await t.move(1000);
  t.eq(await t.see(() => document.querySelector('.ex-form-preview img[src*="arasaac-2317"]').naturalWidth), 160, 'and the form\'s card shows it');
  await hand(t, 'Meaning');
  await opens(t, '[data-x="pictogram"]');
  t.eq(await offers(t), ['A pictogram for this field', [PUT, 'Put it in, keep looking']], 'the form\'s own button puts one in the field the hand was in');
  await choose(t, 'perro', 'Put it in, keep looking');
  t.eq(await value(t, 'Meaning'), 'house ' + SMALL('perro', 2401), 'small, in the line, a space from the word before it');
  await choose(t, 'gato', PUT);
  t.eq([await value(t, 'Meaning'), await t.see(() => document.activeElement.closest('label')?.querySelector('span')?.textContent)], ['house ' + SMALL('perro', 2401) + ' ' + SMALL('gato', 2402), 'Meaning'], 'the next after it, and the keys are in the field again');
  await hand(t, 'Back image path');
  await opens(t, '[data-x="pictogram"]');
  t.eq((await offers(t))[1], [USE], 'in a picture\'s field it is the picture');
  await choose(t, 'sol', USE);
  t.eq(await value(t, 'Back image path'), 'images/arasaac-2413.png', 'and its path goes in');
  await hand(t, 'Front recording path');
  await t.press('[data-x="pictogram"]');
  t.eq([/takes a recording/.test(await toast(t)), await gone(t)], [true, true], 'in a recording\'s field it says that no picture goes there');
  await save(t);
  const now = await text(t);
  t.eq([['front-image: images/arasaac-2317.png', 'back-image: images/arasaac-2413.png', SMALL('perro', 2401) + ' ' + SMALL('gato', 2402)].filter(x => !now.includes(x)), credited(now)], [[], [1, true]], 'the card goes into the page with all of them, and the credit after it, once');
});
page('a pictogram with a question', at('an editor'), async t => {
  await form(t, 'Choose one answer');
  await fill(t, 'Prompt shown to the learner', 'Which is the house?');
  await fill(t, 'Choice 1', 'la casa');
  await fill(t, 'Choice 2', 'el perro');
  const pic = await field(t, 'Picture with the question');
  await opens(t, pic + ' .ex-pictogram');
  await choose(t, 'casa', USE);
  t.eq([await value(t, 'Picture with the question'), await t.see(s => [document.querySelector(s + ' details input[type=number]').value, document.querySelector(s + ' details select').value], pic)], ['images/arasaac-2317.png', ['20', 'center']], 'the question\'s picture is small and in the middle, as a pictogram wants');
  await hand(t, 'Choice 2');
  await opens(t, '[data-x="pictogram"]');
  await choose(t, 'perro', PUT);
  await save(t);
  const now = await text(t);
  t.eq([now.includes('image: images/arasaac-2317.png {width=20 align=center}'), now.includes('el perro ' + SMALL('perro', 2401)), credited(now)], [true, true, [1, true]], 'the exercise goes in with it, and with a small one in a choice');
  await t.move(400);
  await t.settle();
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet img[src*="arasaac-"]')].map(i => i.naturalWidth)), [160, 160], 'and the preview draws both');
});
page('pictograms in a card of blocks', at('an editor'), async t => {
  await form(t, 'Embedded Jolly flashcard');
  const front = 'Front — primary text', back = 'Back — primary text';
  t.eq(await t.texts(await field(t, front) + ' .ex-insert-row button'), ['Image…', 'Recording…', 'Pictogram…'], 'a side has Image…, Recording… and Pictogram…');
  await fill(t, front, 'Una casa');
  await fill(t, back, 'A house');
  await hand(t, front);
  await opens(t, await field(t, front) + ' .ex-insert-pictogram');
  await choose(t, 'gato', USE);
  await hand(t, back);
  await opens(t, '[data-x="pictogram"]');
  await choose(t, 'perro', PUT);
  t.eq([await value(t, front), await value(t, back)], ['Una casa\n' + FIG('gato', 2402), 'A house\n' + FIG('perro', 2401)], 'either way it is a figure on a line of its own, where the cursor was');
  await save(t);
  const now = await text(t);
  t.eq([now.includes(FIG('gato', 2402)), now.includes(FIG('perro', 2401)), credited(now)], [true, true, [1, true]], 'and the card goes in with both, the credit once');
});
page('a pictogram on a deck\'s card', at('a deck'), async t => {
  await t.press('#btn-add-exercise');
  await press(t, '.ex-type', 'Embedded vocabulary flashcard');
  await fill(t, 'Word or expression', 'casa');
  await fill(t, 'Meaning', 'house');
  await opens(t, await field(t, 'Front image path') + ' .ex-pictogram');
  t.has(await t.text('.pg-note'), 'this deck\'s pictures', 'the frame says that the copy goes into the deck');
  await choose(t, 'casa', USE);
  await save(t);
  const all = (await t.get('/exercises/api/decks/' + t.notes.deck)).items;
  t.eq([all.length, all[0].markdown.includes('front-image: images/arasaac-2317.png'), await same(t, `/exercises/media/${t.notes.deck}/images/arasaac-2317.png`, 2317)], [1, true, true], 'the card is in the deck with the deck\'s own copy of the picture');
});

/* ---------------- none here, or a part */
page('no pictograms on the computer', at('none here'), async t => {
  await opens(t, '#btn-pictograms');
  t.has(await t.text('.pg-empty'), 'The pictograms are not on this computer yet.', 'the frame says so');
  t.eq([await t.shown('.pg-grid'), await t.shown('.pg-preview'), await t.text('.pg-credit'), await t.attr('.pg-empty a.pg-primary', 'href')], [false, false, CREDIT, '/settings/arasaac/'], 'shows no list, and leads to where they are got');
  await t.key('Escape');
  // the studio run on its own has no Settings page to lead to: it hands the frame no address for one
  await t.see(() => { ParsehPictograms.open({...pictogramOptions(), door: null}); });
  await t.settle();
  t.eq([await t.count('.pg-empty a'), /Open Parseh's Settings → Pictograms \(ARASAAC\) to get them/.test(await t.text('.pg-empty'))], [0, true], 'a studio on its own says where instead');
  await t.later('they are fetched');
  await press(t, '.pg-empty button', 'Look again');
  t.eq((await ids(t)).length, 48, 'fetched meanwhile, Look again shows them, with the page as it was');
  await t.press('.pg-x');
  await opens(t, '#btn-pictograms');
  t.eq((await ids(t)).length, 48, 'and so does the frame opened again');
});
page('nothing to look through in Settings', {scene: 'studio/pictograms: none here'}, async t => {
  await t.open('/settings/arasaac/');
  t.eq([await t.count('[data-look]'), await t.count('#ar .it, #ar .go-row') > 0], [0, true], 'Settings offers no look at what is not there');
});
page('a part of the pictograms on the computer', at('a part of them here'), async t => {
  await opens(t, '#btn-pictograms');
  t.eq([(await ids(t)).length, await t.text('.pg-count')], [12, '12 pictograms · only 12 of 92 pictures are here'], 'those that are here are shown, and it says how far it got');
  await search(t, 'sun');
  t.has(await t.text('.pg-count'), /^No pictogram for “sun”/, 'one still to come is not found');
  await search(t, 'house');
  t.eq(await ids(t), HOUSES, 'one that is here is');
});

/* ---------------- how it looks */
for (const theme of ['light', 'dark', 'sepia'])
  page('the frame in the ' + theme, at('an editor', {storage: {parseh_theme: theme}}), async t => {
    await opens(t, '#btn-pictograms');
    await search(t, 'casa');
    await t.press('.pg-cell');
    const c = await t.see(() => { const n = s => { const v = s.match(/[\d.]+/g).slice(0, 3).map(Number); return s.startsWith('color(') ? v : v.map(x => x / 255); };
      const lum = s => { const [r, g, b] = n(s).map(v => v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * r + 0.7152 * g + 0.0722 * b; }, css = s => getComputedStyle(document.querySelector(s));
      const k = (a, b) => { const [x, y] = [lum(css(a).color), lum(css(b).backgroundColor)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
      return {read: {words: k('.pg-modal', '.pg-modal'), search: k('.pg-q', '.pg-q'), credit: k('.pg-credit', '.pg-modal'), button: k('.pg-primary', '.pg-primary')}, paper: lum(css('.pg-modal').backgroundColor), warm: (([r, , b]) => r - b)(n(css('.pg-modal').backgroundColor)) > 0.05, tile: css('.pg-tile').backgroundColor}; });
    t.all(Object.entries(c.read), ([, k]) => k >= 4.5, theme + ': its words, its search, its credit and its button are read easily (4.5:1)');
    t.eq([c.tile, theme === 'dark' ? c.paper < 0.2 : c.paper > 0.7, c.warm], ['rgb(255, 255, 255)', true, theme === 'sepia'], theme + ': the frame is in the page\'s colours, and a picture always on white');
  });
page('the frame on a phone', at('an editor', {form: 'phone'}), async t => {
  await opens(t, '#btn-pictograms');
  const b = await t.box('.pg-modal');
  t.eq([b.left, b.top, b.w, b.h >= b.H - 1, await t.sideways() <= 0, await t.shown('.pg-preview')], [0, 0, b.W, true, true, false], 'it fills the screen, and the room is the list\'s until one is chosen');
  await search(t, 'casa');
  await t.press('.pg-cell');
  const big = await t.box('.pg-big'), add = await t.box('.pg-actions .pg-primary');
  t.eq([await t.see(() => document.querySelector('.pg-big img').naturalWidth), big.w >= 200 && big.h >= 200, add.bottom <= add.H && add.left >= 0 && add.right <= add.W, await t.sideways() <= 0], [160, true, true, true], 'a finger on one shows it large over the list, with its buttons on the screen');
  t.has(await focus(t), 'pg-back', 'the keys are on Back');
  await t.at('.pg-actions .pg-primary');
  await t.press('.pg-back');
  t.eq([await t.shown('.pg-preview'), await t.shown('.pg-cell')], [false, true], 'Back returns to the list');
  await t.press('.pg-cell');
  await press(t, '.pg-actions .pg-btn', 'keep looking');
  t.eq([/^Added/.test(await t.text('.pg-say')), await t.shown('.pg-preview')], [true, false], 'Add, keep looking adds it and returns to the list too');
  await t.press('.pg-cell:nth-child(2)');
  await t.press('.pg-actions .pg-primary');
  const now = await text(t);
  t.eq([await gone(t), now.includes(FIG('casa', 2317)), now.includes(FIG('casa', 2319))], [true, true, true], 'and Add shuts it, with both on the page');
});

/* a button that goes away as it is pressed: the keys stay in the frame */
const inside = t => t.see(() => !!document.activeElement.closest('.pg-overlay'));
page('the keys after Look again', at('none here'), async t => {
  await opens(t, '#btn-pictograms');
  await t.key('Escape');
  await t.see(() => { ParsehPictograms.open({...pictogramOptions(), door: null}); });
  await t.settle();
  await t.later('they are fetched');
  await press(t, '.pg-empty button', 'Look again');
  t.ok(await inside(t), 'the keys are still the frame\'s');
  await t.key('Escape');
  t.ok(await gone(t), 'and Escape shuts it');
});
page('the keys after the last Show more', at('an editor'), async t => {
  await opens(t, '#btn-pictograms');
  while (await t.shown('.pg-more')) await t.press('.pg-more');
  t.ok(await inside(t), 'the keys are still the frame\'s');
  await t.key('Escape');
  t.ok(await gone(t), 'and Escape shuts it');
});
page('the keys after Try again', at('an editor'), async t => {
  await opens(t, '#btn-pictograms');
  const lost = t.holdAnswer(/POST .*search/, {lose: 'before'});
  await search(t, 'casa');
  await press(t, '.pg-empty button', 'Try again');
  t.eq([await t.shown('.pg-error'), await inside(t)], [true, true], 'lost once more, the keys are still the frame\'s');
  await lost.go();
  await press(t, '.pg-empty button', 'Try again');
  t.eq([(await ids(t)).length > 0, await inside(t)], [true, true], 'answered, they are too');
});

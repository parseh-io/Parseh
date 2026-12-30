// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DECKS OF EXERCISES ON A COMPUTER (static/decks.js, deckroutes.py): the page of the decks, a deck's own page and all
   that is done to an exercise there, where an exercise came from, and when it is due.  Studied: page/exercises-study.mjs;
   many at once: page/exercises-bulk.mjs.  Scenes: scenes/exercises-desk.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'exercises/desk: ' + scene, open: true, ...more});
const api = path => '/exercises/api/decks/' + path;
const items = async (t, path = t.notes.deck) => (await t.get(api(path))).items || [];
const toast = t => t.text('#toast');
const overlays = t => t.count('#modal-root > .modal-overlay');
const count = t => t.text('#browse-count');
/* the row of an exercise, by what stands in it: `.dk-row:has(…)` or by its words */
const row = async (t, words, sel = '.dk-row') => '#' + await t.see(([sel, words]) => { const r = [...document.querySelectorAll(sel)].find(r => r.textContent.includes(words)); if (!r) throw Error('no row says ' + words); return r.id || (r.id = 'row-' + (window.__rows = (window.__rows || 0) + 1)); }, [sel, words]);
/* a button by its words */
const called = async (t, sel, words) => '#' + await t.see(([sel, words]) => { const b = [...document.querySelectorAll(sel)].filter(b => b.getClientRects().length).find(b => b.textContent.trim() === words); if (!b) throw Error(`no ${sel} says ${words}`); return b.id || (b.id = 'pressed-' + Array.from(words, c => c.codePointAt(0)).join('')); }, [sel, words]);
const answer = async (t, words) => t.press(await called(t, '.dk-modal button', words));
const kind = async (t, words) => t.press(await called(t, '.ex-picker .ex-type, .ex-type', await t.see(w => [...document.querySelectorAll('.ex-type')].map(b => b.textContent.trim()).find(x => x.includes(w)), words)));
const saveForm = (t, o) => t.press('.ex-form-modal [data-x="save"]', o);
/* a field of the form, by its label */
const field = async (t, label) => '#' + await t.see(label => { const l = [...document.querySelectorAll('.ex-form-modal .ex-author-field')].find(x => { const s = x.querySelector(':scope > span'); return s && s.textContent === label; });
  const f = l.querySelector('textarea, input[type=text]'); return f.id || (f.id = 'the-' + label.replace(/\W/g, '')); }, label);
const cards = t => t.see(() => Object.fromEntries([...document.querySelectorAll('.dk-card')].filter(c => c.getClientRects().length).map(c => [c.querySelector('.dk-card-title').textContent, c.dataset.path])));

/* ---------------- the decks */
page('the decks, their cards', at('the decks'), async t => {
  t.eq(await t.see(() => [document.body.dataset.studio, [...document.styleSheets].some(x => x.href && new URL(x.href).pathname === '/studio/static/app.css' && x.cssRules.length > 100), typeof openExercisePicker, typeof bindExercises]),
    ['/studio', true, 'function', 'function'], 'the page has the studio\'s look and its exercises');
  t.eq(Object.keys(await cards(t)).sort(), ['Arabic basics', 'Empty deck', 'Persian practice', 'Persian study'], 'a card for each deck');
  const card = await row(t, 'Persian practice', '.dk-card');
  t.eq(await t.see(c => { c = document.querySelector(c); const x = s => c.querySelector(s); return {lang: x('.badge.lang').textContent, total: x('.dk-total').textContent, new: x('.dk-n.dk-new').textContent, learn: x('.dk-n.dk-learn').textContent, rev: x('.dk-n.dk-rev').textContent,
    off: x('[data-x="study"]').classList.contains('dk-off'), browse: x('[data-x="browse"]').getAttribute('href')}; }, card),
    {lang: 'فارسی', total: '5 exercises', new: '4', learn: '1', rev: '0', off: false, browse: '/exercises/deck/persian/persian-practice/'}, 'a card says its language by its own name, its exercises, what is new and what is being learnt; Study and Browse are open');
  t.eq(await t.see(c => new Set(['.dk-new', '.dk-learn', '.dk-rev'].map(s => getComputedStyle(document.querySelector(c + ' .dk-n' + s)).color)).size > 1, card), true, 'the counts tell themselves apart by colour');
  const empty = await row(t, 'Empty deck', '.dk-card');
  t.eq(await t.see(c => { const s = document.querySelector(c + ' [data-x="study"]'); return [s.classList.contains('dk-off'), s.getAttribute('aria-disabled')]; }, empty), [true, 'true'], 'an empty deck has nothing to study');
  t.has(await t.text(empty + ' .dk-card-study'), /^Empty/, 'and says it is empty');
  t.eq([await t.shown('#decks-empty'), await t.shown('#decks-empty-lang')], [false, false], 'no word that there are no decks');
});
page('no deck yet', at('no deck'), async t => t.eq([await t.shown('#decks-empty'), await t.count('.dk-card')], [true, 0], 'the page says what a deck is and how to make the first'));
page('the decks of one language', at('the decks'), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('.parseh-langs .chip')].map(c => c.dataset.pick).sort()), ['all', 'ar', 'fa'], 'a chip for all, and for each language with a deck');
  await t.press('.parseh-langs .chip[data-pick="ar"]');
  t.eq([Object.keys(await cards(t)), await t.see(() => localStorage.getItem('parseh_lang')), await t.attr('.parseh-langs .chip.on', 'data-pick')], [['Arabic basics'], 'ar', 'ar'], 'the Arabic chip leaves the Arabic deck, is lit, and is the language of every page');
  await t.see(() => localStorage.setItem('parseh_lang', 'ja'));
  await t.reload();
  t.eq([Object.keys(await cards(t)).length, await t.see(() => localStorage.getItem('parseh_lang'))], [4, 'ja'], 'a language picked elsewhere that no deck has reads as all here, and stays the one picked');
  await t.see(() => localStorage.setItem('parseh_lang', 'zz'));
  await t.reload();
  t.eq([Object.keys(await cards(t)).length, await t.see(() => localStorage.getItem('parseh_lang'))], [4, 'all'], 'a language Parseh does not have is put right');
});
page('a deck\'s menu, and the deck deleted', at('the decks'), async t => {
  const ar = await row(t, 'Arabic basics', '.dk-card'), empty = await row(t, 'Empty deck', '.dk-card');
  await t.press(ar + ' summary');
  t.eq(await t.see(c => [...document.querySelectorAll(c + ' .menu a')].map(a => a.getAttribute('href')).slice(0, 2), ar), ['1', '0'].map(n => api(t.notes.arabic) + '/export?scheduling=' + n), 'the menu exports the deck with its scheduling, and without');
  await t.see(() => { document.querySelector('main').click(); }); await t.settle();
  t.eq(await t.see(c => document.querySelector(c + ' details').open, ar), false, 'a click elsewhere closes the menu');
  const ask = async () => { await t.press(empty + ' summary'); await t.press(empty + ' [data-x="delete"]'); };
  await ask();
  t.eq(await t.text('.dk-modal h3'), 'Delete “Empty deck”?', 'to delete is asked first');
  t.has(await t.text('.dk-modal p'), 'exercises/.trash/', 'saying where the deck goes');
  await t.key('Escape');
  t.eq([await overlays(t), await t.count('.dk-card')], [0, 4], 'Escape closes the question, and nothing is deleted');
  await ask();
  await answer(t, 'Delete deck');
  t.has(await toast(t), /moved to exercises\/\.trash/, 'deleted: it says the deck is in the trash');
  t.eq([Object.keys(await cards(t)).includes('Empty deck'), await t.count('.dk-card'), (await t.get('/exercises/api/decks')).decks.length], [false, 3, 3], 'the card is gone, and the deck from the store');
});
page('a deck imported that is already here', at('the decks', {refusals: [/api\/import/]}), async t => {
  const zip = await t.see(async u => Array.from(new Uint8Array(await (await fetch(u)).arrayBuffer())), api(t.notes.arabic) + '/export?scheduling=1');
  t.eq(zip.slice(0, 2), [0x50, 0x4b], 'the export is a zip');
  const bring = async () => { await t.page.setInputFiles('#file-import', {name: 'arabic.zip', mimeType: 'application/zip', buffer: Buffer.from(zip)}); await t.settle(); };
  await bring();
  t.eq(await t.see(() => document.querySelector('.dk-modal input[type=checkbox]').checked), true, '“Keep the scheduling saved in the file” starts ticked');
  await answer(t, 'Import');
  const asked = () => { const u = new URLSearchParams(t.wrote(/api\/import/).at(-1).path.split('?')[1]); return [u.get('scheduling'), u.get('mode'), u.get('name')]; };
  t.eq(asked(), ['1', 'new', 'arabic.zip'], 'the file is sent as a new deck with its scheduling');
  t.eq(await t.text('.dk-modal h3'), 'This deck is already here', 'a deck already here is said to be');
  t.has(await t.text('.dk-modal p'), 'Arabic basics', 'by its name');
  await answer(t, 'Import as a copy');
  t.eq(asked(), ['1', 'copy', 'arabic.zip'], '“Import as a copy” sends it again as a copy');
  t.has(await toast(t), /Imported “Arabic basics \(copy\)”: 2 exercises, with its scheduling/, 'what was imported is said');
  t.eq(await t.count('.dk-card'), 5, 'the copy has its card');
  await bring();
  await t.press('.dk-modal input[type=checkbox]');
  await answer(t, 'Import'); await answer(t, 'Import as a copy');
  t.eq(asked()[0], '0', 'unticked, it is sent without the scheduling');
  t.has(await toast(t), /Imported “Arabic basics \(copy\)”: 2 exercises, all new/, 'and every exercise is new');
});
page('a deck made', at('the decks'), async t => {
  await t.press('#btn-new-deck');
  await answer(t, 'Create deck');
  t.has(await toast(t), /Give the deck a name/, 'a deck with no name is refused');
  t.eq(await overlays(t), 1, 'the question stays open');
  await t.type('.dk-modal input[type=text]', 'Nuovo mazzo');
  await t.choose('.dk-modal select', 'ar');
  await t.see(() => document.querySelector('.dk-modal input[type=text]').focus());
  await t.key('Enter');
  t.eq(await t.see(() => location.pathname), '/exercises/deck/arabic/nuovo-mazzo/', 'Enter makes it and opens its page');
  t.eq([await t.shown('#browse-empty [data-x="empty-deck"]'), await t.see(() => document.querySelector('#btn-study').classList.contains('dk-off'))], [true, true], 'an empty deck says how to fill it, and Study now is greyed');
  await t.press('#btn-delete-deck');
  await answer(t, 'Delete deck');
  t.eq(await t.see(() => location.pathname), '/exercises/', 'deleted from its own page, the decks are opened');
});

/* ---------------- a deck: browsed */
const PRACTICE = 'persian/persian-practice';
page('a deck\'s rows', at('a deck'), async t => {
  t.eq([await t.count('.dk-row'), await count(t), await t.attr('#btn-study', 'href')], [5, '5 exercises', '/exercises/deck/persian/persian-practice/study'], 'a row for each exercise, counted; Study now opens the study page');
  t.has(await t.text('#deck-counts'), '5 exercises · 4 new · 1 learning · 0 in review', 'the deck says what is new, learning and in review');
  t.eq(await t.count('.dk-row .badge.err'), 1, 'the one with errors says it needs attention');
  t.eq(await t.see(() => { const o = document.querySelector('.dk-row .dk-origin:has(a)'); return [o.textContent, o.querySelector('a').getAttribute('href')]; }), ['from Greetings doc', '/studio/doc/' + t.notes.doc], 'one copied from a document names it, and links it');
  t.eq(await t.see(() => { const r = document.querySelector('.dk-row:has(.dk-state-learning)'); return [r.querySelector('.dk-when').textContent, r.querySelector('.dk-reps').textContent]; }), ['due now', '1 review · 0 lapses'], 'one answered Again five minutes ago is due now, once reviewed');
});
page('a deck copied from notes', at('a deck from notes'), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('.dk-row .dk-origin a')].map(a => [a.parentElement.textContent, a.getAttribute('href')])), [['from Arabic grammar notes', '/books/arabic/grammar/notes/doc/' + t.notes.note]], 'an exercise copied from notes beside a book names them and links them where they are');
});
page('a deck filtered', at('a deck'), async t => {
  await t.type('#browse-filter', 'HELLO'); await t.move(400);
  t.eq(await count(t), '2 of 5', 'words are found in either case, and in the exercise\'s own text');
  await t.fill('#browse-filter', ''); await t.move(400);
  t.eq(await t.count('.dk-row'), 5, 'the words taken away, all are back');
  const types = await t.texts('#browse-type option');
  t.ok(types.length === 6 && types.includes('Match translations (1)'), 'the kinds that are there are offered, counted', types);
  await t.choose('#browse-type', 'match-translations');
  t.eq(await t.texts('.dk-row .ex-kicker'), ['Match translations'], 'a kind picked leaves its exercises');
  await t.choose('#browse-type', '');
  await t.choose('#browse-state', 'due');
  t.eq([await t.count('.dk-row'), await count(t)], [1, '1 of 5'], 'due now leaves the one that is due');
  await t.choose('#browse-state', 'review');
  t.eq([await t.shown('#browse-empty [data-x="empty-filter"]'), await t.shown('#browse-empty [data-x="empty-deck"]')], [true, false], 'a filter that leaves nothing says so, and does not call the deck empty');
  await t.choose('#browse-state', 'new');
  t.eq(await t.count('.dk-row'), 4, 'new leaves the four never answered');
});
page('an exercise looked at', at('a deck'), async t => {
  const r = await row(t, 'Pick the right one');
  await t.press(r + ' .dk-excerpt');
  t.eq(await t.see(r => { const x = s => document.querySelectorAll(r + ' ' + s).length; return {sheet: x('.dk-row-preview .sheet.dk-sheet .exercise'), solved: x('.ex-option.selected'), edit: x('.ex-edit'), deck: x('.ex-to-deck'), open: document.querySelector(r + ' .dk-row-toggle').getAttribute('aria-expanded'),
    shadow: getComputedStyle(document.querySelector(r + ' .sheet.dk-sheet')).boxShadow}; }, r), {sheet: 1, solved: 1, edit: 0, deck: 0, open: 'true', shadow: 'none'}, 'a click on a row shows the exercise solved under it, with no Edit or + Deck in it');
  await t.press(r + ' .dk-row-meta');
  t.eq(await t.shown(r + ' .dk-row-preview'), false, 'a second click closes it');
  const m = await row(t, 'Match them');
  await t.press(m + ' .dk-excerpt');
  t.eq(await t.count(m + ' .dk-row-preview .ex-match-drop .ex-item'), 2, 'a match is shown with each word in its row');
});

/* ---------------- a deck: its exercises changed */
page('an exercise edited', at('a deck'), async t => {
  const r = await row(t, 'Pick the right one');
  await t.press(r + ' [data-x="edit"]'); await t.move(1000);
  t.has(await t.text('.ex-form-modal h3'), /^Edit/, 'Edit opens the form');
  t.has(await t.text('.ex-form-preview-status'), /Correct answer shown/, 'with a preview of it solved');
  t.eq(await t.count('.ex-form-preview .exercise'), 1, 'drawn by the deck');
  await t.fill('.ex-form-body textarea', 'Pick the greeting');
  await saveForm(t);
  t.has(t.wrote(/^\/exercises\/api\/decks\/.*\/items\//).at(-1).body.markdown, 'prompt: Pick the greeting', 'Save sends the exercise as edited');
  t.has(await toast(t), /Exercise saved/, 'and says it is saved');
  t.eq([await overlays(t), (await t.texts('.dk-excerpt')).includes('Pick the greeting')], [0, true], 'the form is closed, and the row has the new words');
});
page('an exercise the form cannot show, edited', at('a deck'), async t => {
  await t.press('.dk-row:has(.badge.err) [data-x="edit"]');
  t.has(await t.see(() => document.querySelector('.dk-raw-modal textarea').value), 'mystery-type', 'an exercise of no known kind is edited as text');
  await t.fill('.dk-raw-modal textarea', ':::exercise yes-no\nprompt: Fixed?\n- Is it fixed => yes\n:::');
  await answer(t, 'Save exercise');
  t.has(await toast(t), /Exercise saved/, 'saved');
  t.eq(await t.count('.dk-row .badge.err'), 0, 'and it needs attention no more');
});
page('an exercise duplicated, and deleted', at('a deck'), async t => {
  const r = await row(t, 'Match them'), id = await t.attr(r, 'data-id');
  await t.press(r + ' [data-x="duplicate"]');
  t.eq(await toast(t), 'Duplicated: the copy starts as new', 'a duplicate is said to start as new');
  const all = await items(t, PRACTICE), dup = all.at(-1), was = all.find(i => i.id === id);
  t.eq([all.length, dup.markdown === was.markdown, dup.id !== was.id, dup.origin.duplicate_of, dup.schedule.state], [6, true, true, id, 'new'], 'the deck has it: the same words, an exercise of its own, new');
  t.eq([await t.text(`.dk-row[data-id="${dup.id}"] .dk-origin`), await t.text(`.dk-row[data-id="${dup.id}"] .dk-state`)], ['a duplicate', 'new'], 'its row says what it is');
  const d = await row(t, 'Judge it');
  await t.press(d + ' [data-x="duplicate"]');
  t.has(await t.see(() => [...document.querySelectorAll('.dk-row .dk-origin')].pop().textContent), 'from Greetings doc (a duplicate)', 'a duplicate of one from a document says both');
  await t.press(`.dk-row[data-id="${dup.id}"] [data-x="delete"]`);
  await answer(t, 'Delete exercise');
  t.has(await toast(t), /Exercise deleted/, 'deleted');
  t.eq([(await items(t, PRACTICE)).some(i => i.id === dup.id), await t.count('.dk-row')], [false, 6], 'it is gone from the deck and from the page');
});
page('an exercise added, and the same one again', at('a deck', {refusals: [/\/items$/]}), async t => {
  const add = async () => { await t.press('#btn-add-exercise'); await kind(t, 'Yes / No questions'); await t.fill('.ex-form-row textarea', 'Is this new?'); };
  await add();
  t.eq(await t.text('.ex-form-modal [data-x="save"]'), 'Add to deck', 'the form adds to the deck');
  await saveForm(t);
  t.has(await toast(t), /Added to “Persian practice”/, 'added');
  const last = (await items(t, PRACTICE)).at(-1);
  t.eq([last.subtype, last.origin, last.errors, await t.text(`.dk-row[data-id="${last.id}"] .dk-origin`)], ['yes-no', null, [], 'written here'], 'it is in the deck, and its row says it was written here');
  await add();
  await saveForm(t);
  t.eq([await t.see(() => [...document.querySelectorAll('.dk-modal h3')].pop().textContent), await overlays(t)], ['Already in this deck', 2], 'the same exercise again is asked about, over the form');
  await t.key('Escape');
  t.has(await toast(t), /Not added/, 'Escape: not added');
  t.eq([await overlays(t), await t.shown('.ex-form-modal'), (await items(t, PRACTICE)).length], [1, true, 6], 'the form stays with what was written');
  await saveForm(t);
  await answer(t, 'Add again');
  t.eq([t.wrote(/\/items$/).at(-1).body.force, (await items(t, PRACTICE)).length, await t.count('.dk-row'), await overlays(t)], [true, 7, 7, 0], '“Add again” adds it a second time, and closes the form');
});
page('a deck\'s options and its name', at('a deck', {refusals: [/persian-practice$/]}), async t => {
  await t.press('#btn-options');
  const opt = n => t.see(n => { const i = document.querySelectorAll('.dk-options input')[n]; i.id = i.id || 'opt-' + n; return ['#' + i.id, i.value]; }, n);
  const [first, was] = await opt(0), [steps, minutes] = await opt(2);
  t.eq([was, minutes], ['20', '1 10'], 'the options show how many new a day, and the steps in minutes');
  await t.fill(first, 'abc');
  await answer(t, 'Save options');
  t.has(await toast(t), /a whole number/, 'what is no number is refused');
  await t.fill(first, '7'); await t.fill(steps, '2 20');
  await answer(t, 'Save options');
  t.has(await toast(t), /Options saved/, 'saved');
  const s = (await t.get(api(PRACTICE))).deck.settings;
  t.eq([s.new_per_day, s.learning_steps], [7, [2, 20]], 'and the deck keeps them');
  await t.press('#btn-rename');
  await t.fill('.dk-modal input', 'Persian drills');
  await t.key('Enter');
  t.eq(await t.text('#deck-name'), 'Persian drills', 'renamed with Enter: the heading says so');
  t.has(await t.see(() => document.title), /^Persian drills/, 'and the window\'s title');
  t.eq(await t.attr('#btn-export-plain', 'href'), api(PRACTICE) + '/export?scheduling=0', 'the deck keeps its address');
});

/* ---------------- a deck: pictures sent from the form */
const PNG = {a: 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==', b: 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII='};
const bytes = b => Uint8Array.from(atob(b), c => c.charCodeAt(0));
page('a card\'s pictures sent from the form', at('a deck of one card', {refusals: [/\/images\?/, /fish\.png/]}), async t => {
  await t.press('#btn-add-exercise'); await kind(t, 'Embedded vocabulary flashcard');
  t.eq(await t.count('.ex-form-modal .ex-upload'), 4, 'Upload… stands beside both pictures and both recordings');
  await t.fill(await field(t, 'Word or expression'), '[سگ]{tl}'); await t.fill(await field(t, 'Meaning'), 'dog');
  const front = await field(t, 'Front image path'), back = await field(t, 'Back image path'), value = s => t.see(s => document.querySelector(s).value, s);
  let handed;                                       // what the browser's own chooser is given
  t.page.on('filechooser', c => c.setFiles(handed));
  const send = async (n, name, data) => { handed = {name, mimeType: 'image/png', buffer: Buffer.from(data)}; await t.press(await t.see(n => { const b = document.querySelectorAll('.ex-form-modal .ex-upload')[n]; b.id = b.id || 'upload-' + n; return '#' + b.id; }, n)); await t.settle(); };
  await send(0, 'dog.png', bytes(PNG.a));
  t.eq([await value(front), t.wrote(/\/images/)[0].path], ['images/dog.png', api(t.notes.deck) + '/images?name=dog.png'], 'the picture goes to the deck, and its field names it');
  await send(1, 'dog.png', bytes(PNG.b));
  t.eq(await value(back), 'images/dog-2.png', 'another picture of the same name is kept under another');
  await send(1, 'text.png', new TextEncoder().encode('not a picture at all'));
  t.has(await toast(t), /^Could not upload the picture: /, 'a file that is no picture is refused');
  t.eq([await value(back), await overlays(t)], ['images/dog-2.png', 1], 'the field keeps its picture, and the form stays open');
  await saveForm(t);
  t.has(await toast(t), /^Added to “A deck of one card”$/, 'added, with nothing missing');
  const dog = (await items(t)).find(i => i.markdown.includes('dog'));
  t.all(['front-image: images/dog.png', 'back-image: images/dog-2.png'], l => dog.markdown.includes(l), 'the card names both pictures');
  t.eq(await t.see(async u => { const b = new Uint8Array(await (await fetch(u)).arrayBuffer()); return btoa(String.fromCharCode(...b)); }, `/exercises/media/${t.notes.deck}/images/dog-2.png`), PNG.b, 'and the deck gives the picture back as it was sent');
  await t.press('#btn-add-exercise'); await kind(t, 'Embedded vocabulary flashcard');
  await t.fill(await field(t, 'Word or expression'), '[ماهی]{tl}'); await t.fill(await field(t, 'Front image path'), 'images/fish.png');
  await saveForm(t);
  t.has(await toast(t), /^Added to “A deck of one card”, but front-image: images\/fish\.png is not among this deck's pictures/, 'a picture named that the deck has not is said to be missing');
  // studied: the cat first, rated Easy, then the dog with both its pictures
  await t.open(`/exercises/deck/${t.notes.deck}/study`);
  await t.press('#btn-edit-card');
  t.eq(await t.count('.ex-form-modal .ex-upload'), 4, 'Edit on the study page has the four Upload… too');
  await t.key('Escape');
  await t.press('#btn-show'); await t.key('4');
  const pic = side => t.see(s => { const i = document.querySelector(`#study-stage .ex-card-${s} img.ex-card-image`); return i && !i.closest('[hidden]') && i.complete && i.naturalWidth > 0 && i.getAttribute('src'); }, side);
  t.eq(await pic('front'), `/exercises/media/${t.notes.deck}/images/dog.png`, 'studied, the card shows its front picture');
  await t.press('#btn-show');
  t.eq(await pic('back'), `/exercises/media/${t.notes.deck}/images/dog-2.png`, 'and turned, the back one');
});

/* ---------------- where an exercise came from */
const options = t => t.texts('.dk-source-option');
const source = async (t, words) => t.press(await t.see(w => { const l = [...document.querySelectorAll('.dk-source-option')].find(o => o.textContent.includes(w)), i = l.querySelector('input'); i.id = 'source-' + w.replace(/\W/g, ''); return '#' + i.id; }, words));
page('a deck filtered by where its exercises came from', at('where they came from'), async t => {
  await t.press('#browse-source-filter > summary');
  t.eq((await options(t)).sort(), ['Book: Persian grammar(1)', 'Document: Notebook one(2)', 'Document: Notebook two(1)', 'Video: Lesson video(1)', 'Written here(1)'], 'documents, books, videos and what was written here are each named and counted');
  await source(t, 'Document: Notebook one');
  t.eq([await t.count('.dk-row'), await count(t), await t.text('#browse-source-label')], [2, '2 of 6', 'Sources (1)'], 'one source picked leaves its exercises, and the button says one is picked');
  await source(t, 'Document: Notebook two');
  t.eq(await t.count('.dk-row'), 3, 'two picked leave the exercises of either');
  await source(t, 'Document: Notebook two');
  await t.fill('#browse-filter', 'common provenance'); await t.move(400);
  t.eq(await count(t), '2 of 6', 'words asked for as well: only what has both');
  await t.fill('#browse-filter', ''); await t.choose('#browse-tag', 'lesson'); await t.move(400);
  t.eq([await count(t), (await options(t)).sort()], ['1 of 6', ['Book: Persian grammar(1)', 'Document: Notebook one(1)', 'Document: Notebook two(1)']], 'the sources offered are those the other filters leave, counted anew');
  await t.press('#btn-select-shown');
  t.eq(await t.text('#browse-selected'), '1 selected', 'Select shown takes what the source leaves');
  await t.press('#btn-deselect-shown');
  t.eq(await t.text('#browse-selected'), '0 selected', 'and Deselect shown lets it go');
  await t.choose('#browse-tag', ''); await t.fill('#browse-filter', 'video-source'); await t.move(400);
  t.eq([await count(t), (await options(t)).includes('Document: Notebook one(0)')], ['0 of 6', true], 'a source picked stays in the menu at none, so that it can be let go');
  if (!await t.see(() => document.querySelector('#browse-source-filter').open)) await t.press('#browse-source-filter > summary');
  await source(t, 'Document: Notebook one');
  t.eq([await t.count('.dk-row'), await options(t)], [1, ['Video: Lesson video(1)']], 'let go, it leaves the menu, and the video\'s exercise is shown');
});
page('the menu of sources in the mobile layout', at('where they came from', {form: 'mobile'}), async t => {
  await t.press('#browse-source-filter > summary');
  const m = await t.box('.dk-source-menu'), s = await t.box('#browse-source-filter > summary'), o = await t.box('.dk-source-option');
  t.ok(s.h >= 48 && o.h >= 44, 'the menu and its entries are a finger\'s size', {summary: s.h, option: o.h});
  t.ok(m.left >= 0 && m.right <= m.W + 1 && await t.sideways() <= 1, 'and nothing goes past the screen\'s sides', m);
});
page('a card made in a book or in a video', at('made elsewhere'), async t => {
  const [book, film, hostile, bare, tube, none] = t.notes.made;
  t.eq([book[1], hostile[1], bare[1]], [{title: 'A tale', book: '/books/persian/tale', label: '3.2', url: '/books/persian/tale/reader/#p3.2'}, {book: '/books/persian/other', label: '<b>7</b>'}, {video: 'abc_DEF-123'}],
    'the deck keeps of an origin what can be opened here, and drops the rest');
  const link = id => t.see(id => { const o = document.querySelector(`.dk-row[data-id="${id}"] .dk-origin`), a = o.querySelector('a'); return [o.textContent, a && a.getAttribute('href'), a && a.title]; }, id);
  t.eq(await link(book[0]), ['from A tale · 3.2', '/books/persian/tale/reader/#p3.2', 'The book the card was made from'], 'a book\'s card opens the book where the card was made');
  t.eq(await link(film[0]), ['from A film · 1:05', '/youtube/v/abc_DEF-123/#t=65', 'The video the card was made from'], 'a video\'s card opens the player at its second');
  t.eq([(await link(hostile[0])).slice(0, 2), await t.count('.dk-origin b')], [['from other · <b>7</b>', '/books/persian/other/reader/'], 0], 'an address that is no page of Parseh\'s is not linked: the book\'s own page is, and the label is text');
  t.eq((await link(bare[0])).slice(0, 2), ['from abc_DEF-123', '/youtube/v/abc_DEF-123/'], 'nor one a browser reads as another computer: the player');
  t.eq(await link(tube[0]), ['from abc_DEF-123 · 1:05', '/youtube/v/abc_DEF-123/#t=65', 'The video the card was made from'], 'a card with a YouTube address opens Parseh\'s player at its second');
  t.eq((await link(none[0]))[1], 'https://www.youtube.com/watch?v=abc_DEF-123', 'with no second kept, its own address');
});

/* ---------------- the day an exercise is due, when the clocks change */
page('due days when the clocks change', at('due around a change of the clocks', {zone: 'Europe/Rome'}), async t => {
  // (the page's hour alone goes on, at once and only forward: what is due is counted in the page, from what the deck keeps)
  for (const [now, ...rows] of [
    ['2026-11-01T15:00:00+01:00', ['summer', 'due tomorrow', 0, 'answered in summer time for 2 November: tomorrow, the afternoon before']],
    ['2026-11-02T03:30:00+01:00', ['summer', 'due in 30m', 0, 'half an hour before its day begins'],
                                  ['instant', 'due in 30m', 0, 'a due that is an instant is read as one']],
    ['2026-11-02T04:30:00+01:00', ['summer', 'due now', 1, 'and due once its day has begun']],
    ['2027-03-27T10:00:00+01:00', ['winter', 'due tomorrow', 0, 'the day before the clocks go forward, that day is still tomorrow']],
    ['2027-03-28T04:30:00+02:00', ['winter', 'due now', 1, 'and on it, due once it has begun']]]) {
    await t.page.clock.pauseAt(new Date(now));
    for (const [what, says, listed, words] of rows) {
      await t.reload();
      const row = `.dk-row[data-id="${t.notes[what]}"]`, said = await t.text(row + ' .dk-when');
      await t.choose('#browse-state', 'due');
      t.eq([said, await t.count(row)], [says, listed], words);
    }
  }
});

/* ---------------- the door of Parseh's start page */
page('the exercises\' door on the start page', at('the start page'), async t => {
  const door = '.hub .doors > a.door[href="/exercises/"] ', tags = () => t.texts(door + '.tag');
  const doors = await t.see(() => [...document.querySelectorAll('.hub .doors > a.door')].filter(d => d.getClientRects().length).map(d => { const r = d.getBoundingClientRect(); return [d.getAttribute('href'), Math.round(r.top), r.left, r.right]; }));
  t.eq(doors.findIndex(d => d[0] === '/exercises/') - doors.findIndex(d => d[0] === '/studio/'), 1, 'it stands after the studio\'s');
  t.ok(doors.length === 8 && new Set(doors.slice(0, 4).map(d => d[1])).size === 1 && doors[4][1] > doors[0][1] && doors.slice(1, 4).every((d, i) => d[2] >= doors[i][3]), 'the eight doors are four to a row', doors);
  t.eq([await t.text(door + '.dname'), await t.text(door + '.dfa')], ['Exercises', 'تمرین‌ها'], 'it has its two names');
  t.eq(await tags(), ['3 decks', '6 due'], 'and says how many decks there are, and how much is due');
  await t.press('.parseh-langs .chip[data-pick="fa"]');
  t.eq(await tags(), ['0 decks', '0 due'], 'for the language picked: none in Persian');
  await t.press('.parseh-langs .chip[data-pick="it"]');
  t.eq(await tags(), ['3 decks', '6 due'], 'and three in Italian');
  await t.press(door);
  t.eq(await t.see(() => location.pathname), '/exercises/', 'it opens the decks');
});

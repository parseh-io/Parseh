// SPDX-License-Identifier: GPL-3.0-or-later
/* A DECK STUDIED ON A COMPUTER (static/decks.js): the exercise answered, checked and rated, by the mouse and by the keyboard
   alone; the right answer under a wrong one; typed answers; what happens while an answer is on its way, or is lost; one
   exercise answered in two windows; a card with all a card can hold.  Heard: journey/exercises-recordings.mjs.
   Scenes: scenes/exercises-desk.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'exercises/desk: ' + scene, open: true, ...more});
const api = t => '/exercises/api/decks/' + (t.notes.study || t.notes.deck);
const STAGE = '#study-stage ', RIGHT = STAGE + '.ex-option[data-correct="1"]', WRONG = STAGE + '.ex-option[data-correct="0"]';
const kind = t => t.attr(STAGE + '.exercise', 'data-subtype');
const said = t => t.text('#study-result');
const focus = t => t.see(() => { const a = document.activeElement; return a.dataset.rating || a.id || a.className || a.tagName; });
const toast = t => t.text('#toast');
const reviews = t => t.wrote(/\/review$/).map(a => a.body);
const got = (t, re) => t.asked.filter(a => a.method === 'GET' && re.test(a.path));
const overlays = t => t.count('#modal-root > .modal-overlay');
/* what can be pressed now */
const offers = t => t.see(() => ['#btn-check', '#btn-show', '#rating-bar', '#btn-edit-card', '#btn-skip', '#study-solution', '#study-done'].filter(s => { const e = document.querySelector(s); return e && e.getClientRects().length; }));
/* every question of the exercise answered right */
const right = async t => { for (let n = 0; n < await t.count(STAGE + '.ex-choice-group'); n++) await t.press(await t.see(n => { const o = document.querySelectorAll('#study-stage .ex-choice-group')[n].querySelector('.ex-option[data-correct="1"]'); o.id = 'right-' + n; return '#right-' + n; }, n)); };
/* each word of a match put in its row, or each in another's */
const place = async (t, well, stage = STAGE) => { const wants = await t.see(s => [...document.querySelectorAll(s + '.ex-match-drop')].map((d, i) => { d.id = 'drop-' + i; return d.dataset.answer; }), stage);
  for (let i = 0; i < wants.length; i++) { await t.press(`${stage}.ex-item[data-item="${wants[well ? i : (i + 1) % wants.length]}"]`); await t.press('#drop-' + i); } };
const solved = (t, sel) => t.see(s => [...document.querySelectorAll('#study-solution ' + s)].map(d => { const i = d.querySelector('.ex-item'); return !!i && i.dataset.item === d.dataset.answer; }), sel);

page('a deck studied', at('studying'), async t => {
  t.eq([await t.see(() => document.title), await t.text('#study-counts .dk-new')], ['Study: Persian study — Parseh exercises', '4'], 'the window names the deck, and four are new');
  t.eq(await t.see(() => [...document.querySelectorAll('#study-counts .dk-current')].map(e => e.classList.contains('dk-new'))), [true], 'the count the exercise comes from is underlined');
  t.eq(await offers(t), ['#btn-check', '#btn-edit-card', '#btn-skip'], 'an exercise that can be marked is checked, edited or skipped, and not yet rated');
  await t.key('3');
  t.eq([reviews(t), await offers(t)], [[], ['#btn-check', '#btn-edit-card', '#btn-skip']], 'a rating key before that does nothing');
  // by the keyboard alone: an answer is chosen, not checked
  t.eq(await focus(t), 'btn-check', 'Check has the focus');
  for (let n = 0; n < 6 && !await t.see(s => document.activeElement.matches(s), RIGHT); n++) await t.key('Shift+Tab');
  t.ok(await t.see(s => document.activeElement.matches(s), RIGHT), 'Shift+Tab reaches the right answer');
  await t.key('Enter');
  t.eq([await t.see(s => document.querySelector(s).classList.contains('selected'), RIGHT), await offers(t), await t.shown('#study-result'), await t.see(() => document.querySelector('#study-stage .ex-body').inert)],
    [true, ['#btn-check', '#btn-edit-card', '#btn-skip'], false, false], 'Enter on it chooses it, and checks nothing');
  await t.press(WRONG);
  await t.key('Enter');
  t.eq([await said(t), await t.see(s => document.querySelector(s).classList.contains('selected'), WRONG), await focus(t), await t.see(() => document.querySelector('#study-stage .ex-body').inert), await t.shown('#btn-check')],
    ['Not quite', true, 'again', true, false], 'an answer pressed with the mouse, Enter checks it: not quite, Again has the focus, and the exercise is locked as answered');
  const spans = await t.texts('#rating-bar .dk-ivl');
  t.ok(spans.length === 4 && spans[0] === '1m' && spans[1] === '6m' && spans[2] === '10m' && /^[345]d$/.test(spans[3]), 'each rating says when the exercise comes back', spans);
  t.has(await t.attr('[data-rating="good"]', 'aria-label'), 'comes back in ' + spans[2], 'and says it to a screen reader');
  await t.key('1');
  t.eq(reviews(t)[0], {...reviews(t)[0], item: reviews(t)[0].item, rating: 'again', result: false, skip: [], reps: 0}, 'key 1 rates Again: sent with what was right or wrong, and how often it had been answered');
  t.eq([got(t, /\/items\/[0-9a-f]{12}$/).length, await t.shown('#study-solution')], [0, false], 'a wrong choice marks the right one itself: no solution is asked for');
  // a card
  t.eq(await offers(t), ['#btn-show', '#btn-edit-card', '#btn-skip'], 'a card is shown, not checked');
  await t.press('#btn-show');
  t.eq([await t.see(() => document.querySelector('.ex-flashcard').classList.contains('flipped')), await focus(t)], [true, 'good'], 'Show answer turns it, and Good has the focus');
  await t.key('3');
  t.eq([reviews(t)[1].rating, reviews(t)[1].result], ['good', null], 'key 3 rates it Good: neither right nor wrong');
  // one with errors
  t.eq([await t.count(STAGE + '.ex-invalid'), await offers(t), await focus(t)], [1, ['#btn-edit-card', '#btn-skip'], 'btn-edit-card'], 'an exercise with errors can be edited or skipped');
  await t.blur();
  await t.key('Enter');
  t.eq([await offers(t), await overlays(t)], [['#btn-edit-card', '#btn-skip'], 0], 'Enter does nothing there');
  await t.press('#btn-skip');
  t.eq([got(t, /\/next\?skip=/).length, await kind(t)], [1, 'true-false'], 'Skip goes to the next');
  await right(t);
  await t.press('#btn-check');
  t.eq([await said(t), await focus(t)], ['Correct', 'good'], 'answered right by the button: Correct, and Good has the focus');
  await t.press('[data-rating="easy"]');
  t.eq([reviews(t)[2].rating, reviews(t)[2].result, reviews(t)[2].skip.length], ['easy', true, 1], 'Easy is sent, with the one skipped');
  // the first is back: edited where it is studied
  t.eq(await kind(t), 'single-choice', 'the one rated Again comes back when nothing else is left');
  await t.press('#btn-edit-card');
  await t.key('2');
  t.eq(reviews(t).length, 3, 'a rating key rates nothing while the form is open');
  await t.fill('.ex-form-body textarea', 'Choose again');
  await t.press('.ex-form-modal [data-x="save"]');
  t.has(await toast(t), /^Exercise saved/, 'edited here, it is saved');
  t.has(await t.text(STAGE + '.ex-prompt'), 'Choose again', 'and shown as edited');
  await t.press(RIGHT); await t.press('#btn-check'); await t.key('4');
  t.ok((await offers(t)).includes('#btn-show'), 'the card comes back too');
  await t.press('.ex-flashcard');
  t.ok((await offers(t)).includes('#rating-bar'), 'a card turned by a click on it is a card shown');
  await t.key('4');
  t.eq([await t.text('#study-done h2'), await t.shown('#study-stage'), await t.shown('#study-actions'), await t.attr('#btn-back-deck', 'href')], ['Nothing more to study now', false, false, '/exercises/deck/persian/persian-study/'], 'then nothing more is to be studied now, and the deck is a press away');
  t.has(await t.text('#study-next-due'), /^next exercise (in [345]d|tomorrow)$/, 'it says when the next one is due');
  t.eq(await t.text('.dk-skipped'), '1 exercise skipped this time.', 'and that one was skipped');
  await t.press('.dk-unskip');
  t.eq(await t.count(STAGE + '.ex-invalid'), 1, 'which can be asked for again');
  await t.press('#btn-edit-card');
  t.eq(await t.count('.dk-raw-modal'), 1, 'one with errors is edited as text');
  await t.key('Escape');
  t.eq(await overlays(t), 0, 'Escape closes that');
  const kept = (await t.get(api(t))).items;
  t.eq(kept.map(i => i.reps), [2, 2, 0, 1], 'and the deck has every answer, once each');
});
page('a deck studied, in the dark', at('studying', {storage: {parseh_theme: 'dark'}}), async t => t.eq(await t.see(() => document.body.dataset.theme), 'dark', 'the study page is dark when Parseh is'));
page('Parseh stopped from the study page', at('studying'), async t => {
  const held = t.holdAnswer(/POST \/exercises\/api\/shutdown/);
  await t.press('#btn-stop');
  await t.press(await t.see(() => { const b = [...document.querySelectorAll('.dk-modal button')].find(b => b.textContent === 'Stop server'); b.id = 'stop-it'; return '#stop-it'; }), {settle: false});
  await t.drawn();
  t.eq(t.wrote(/\/shutdown$/).length, 1, 'Stop asks first, then stops Parseh');
  await held.go();
  t.eq(await t.shown('#shutdown-overlay'), true, 'and the page says it is stopped');
});

/* ---------------- the right answer, under a wrong one */
page('a wrong match, and its right answer', at('a wrong match'), async t => {
  t.eq([await kind(t), await t.shown('#study-solution')], ['match-translations', false], 'a match, with no answer shown before it is checked');
  await place(t, false);
  await t.press('#btn-check');
  t.eq([await said(t), got(t, /\/items\/[0-9a-f]{12}$/).map(a => a.path)], ['Not quite', [api(t) + '/items/' + t.notes['deck-ids'][0]]], 'wrong: the deck is asked for the exercise solved');
  t.eq([await t.text('#study-solution .dk-solution-head'), await solved(t, '.ex-match-drop')], ['Correct answer', [true, true]], 'and under it stands the correct answer, each word in its row');
  t.eq([await t.count(STAGE + '.ex-match-drop.answer-wrong'), await t.see(() => document.querySelector('#study-stage .ex-body').inert)], [2, true], 'the answer given stays as it was marked');
  t.eq([await t.count('#study-solution :is(.ex-explanation, .ex-edit, .ex-to-deck, .exercise-correction)'), await t.count(STAGE + '.ex-explanation:not([hidden])')], [0, 1], 'the explanation is shown once, with the exercise');
  t.eq([await t.count(STAGE + '.ex-image-prompt'), await t.count(STAGE + '.ex-image-answer:not([hidden])'), await t.count('#study-solution .ex-image')], [1, 1, 0], 'the exercise\'s pictures are shown with it, the answer\'s once it is checked, and not again below');
  await t.key('1');
  t.eq([await kind(t), await t.shown('#study-solution'), await t.count('#study-solution .exercise')], ['fill-blanks', false, 0], 'the next exercise takes the answer away');
  // the blank, from the keyboard: Enter picks a word, Enter puts it in
  const want = await t.attr(STAGE + '.ex-blank', 'data-answer'), other = await t.attr(`${STAGE}.ex-bank .ex-item:not([data-item="${want}"])`, 'data-item'), word = `${STAGE}.ex-item[data-item="${other}"]`;
  await t.see(s => document.querySelector(s).focus(), word); await t.key('Enter');
  t.eq([await t.see(s => document.querySelector(s).classList.contains('picked'), word), await t.shown('#rating-bar'), await t.shown('#study-result')], [true, false, false], 'Enter on a word reached from the keyboard picks it, and checks nothing');
  await t.see(() => document.querySelector('#study-stage .ex-blank').focus()); await t.key('Enter');
  t.eq([await t.count(`${STAGE}.ex-blank .ex-item[data-item="${other}"]`), await t.shown('#rating-bar')], [1, false], 'Enter on the blank puts it there');
  await t.press('#btn-check');
  t.eq([await said(t), await solved(t, '.ex-blank')], ['Not quite', [true]], 'a wrong blank has its right word below');
  await t.key('4');
  t.eq(await kind(t), 'match-translations', 'the match comes back');
  await place(t, true);
  await t.press('#btn-check');
  t.eq([await said(t), got(t, /\/items\/[0-9a-f]{12}$/).length, await t.shown('#study-solution')], ['Correct', 2, false], 'a right answer has none below');
  await t.key('4');
  t.eq(await t.shown('#study-done'), true, 'and the deck is done');
});

/* ---------------- typed answers */
page('a blank typed, and a sentence translated whole', at('typed answers'), async t => {
  t.eq([await kind(t), await t.see(() => document.activeElement.matches('#study-stage .ex-typed-input'))], ['fill-blanks', true], 'a blank to be typed has the focus at once');
  await t.press(STAGE + '.ex-hint');
  await t.type(null, 'سلان');                       // one letter off
  await t.key('Enter');
  t.eq([await said(t), ...await t.see(() => { const x = document.querySelector('#study-stage .exercise'); return [x.dataset.typo, x.dataset.hintUsed, x.querySelector('.ex-typed-expected').textContent]; }), await focus(t)],
    ['Not quite', '1', '1', 'one letter off: سلام', 'again'], 'Enter in it checks it: one letter off is said so, the hint is remembered, and Again has the focus');
  await t.key('1');
  t.eq([await kind(t), await t.text('#btn-show'), await t.shown('#btn-check'), await t.shown(STAGE + '.ex-translate-bar'), await t.see(() => document.activeElement.matches('#study-stage .ex-translate-input')), await t.text('#study-actions .dk-keys')],
    ['translate-sentence', 'Compare', false, false, true, 'Enter compares · 1–4 rate'], 'a translation is compared, by one button, its box ready to be typed in');
  await t.type(null, 'یک کتاب');
  await t.press('#btn-show');
  t.eq([await said(t), ...await t.see(() => { const x = document.querySelector('#study-stage .exercise'); return [!x.querySelector('.ex-translate-reveal').hidden, x.querySelector('.ex-translate-typed').textContent, x.querySelectorAll('.ex-translate-known li').length, x.querySelector('.ex-body').inert]; }), await offers(t)],
    ['Compare, then rate your answer', true, 'یک کتاب', 2, true, ['#rating-bar', '#btn-edit-card', '#btn-skip']], 'another translation than those known: what was written stands beside them, and the person rates it');
  await t.key('3');
  t.eq(reviews(t).map(r => [r.rating, r.result]), [['again', false], ['good', null]], 'the blank is sent as wrong, the translation as the person rated it');
});
page('a translation crammed', at('typed answers, cramming'), async t => {
  t.eq([await t.text('#cram-show'), await t.shown('#cram-correct')], ['Compare', false], 'Compare, and no Right or Wrong before it');
  await t.type('#cram-stage .ex-translate-input', 'این  کتاب');
  await t.key('Enter');
  t.eq([await t.shown('#cram-correct'), await t.shown('#cram-wrong'), await t.attr('#cram-stage .exercise', 'data-translated'), await t.see(() => document.querySelector('#cram-show').disabled)], [true, true, 'match', true], 'Enter compares: a known translation, spaces aside, and Right and Wrong are offered');
  await t.press('#cram-correct');
  t.eq(await t.shown('#cram-done'), true, 'Right ends it');
});
page('typed answers in the mobile layout', at('typed answers', {form: 'mobile'}), async t => {
  for (const [subtype, answer, button, words] of [['fill-blanks', 'سلام', '#btn-check', 'Correct'], ['translate-sentence', 'کتاب', '#btn-show', 'A known translation']]) {
    t.eq(await kind(t), subtype, subtype + ': it comes');
    const box = await t.box(STAGE + (subtype === 'fill-blanks' ? '.ex-typed-input' : '.ex-translate-input'));
    t.ok(box.left >= 0 && box.right <= box.W && box.w > 20 && await t.sideways() <= 1, subtype + ': its box is on the screen, and nothing goes past the sides', box);
    await t.fill(STAGE + (subtype === 'fill-blanks' ? '.ex-typed-input' : '.ex-translate-input'), answer);
    await t.press(button);
    t.eq([await said(t), await t.shown('#btn-next')], [words, true], subtype + ': answered, with Next below');
    await t.press('#btn-next');
  }
});
page('an order put right with the arrows', at('an order'), async t => {
  const sw = STAGE + '.ex-drag-switch';
  t.eq([await t.count(sw), await t.shown(sw), await t.count(STAGE + '.ex-sequence .ex-move')], [1, true, 6], 'each line has its two arrows, and a switch says whether lines are dragged as well');
  const was = await t.text(sw);
  await t.press(sw);
  t.ok(await t.text(sw) !== was, 'the switch turns', was);
  t.eq(await t.see(s => document.querySelector('#study-stage .ex-sequence .ex-item').draggable === (document.querySelector(s).getAttribute('aria-pressed') === 'true'), sw), true, 'and the lines do as it says');
  const want = (await t.attr(STAGE + '.ex-sequence', 'data-answer')).split(','), now = () => t.see(() => [...document.querySelectorAll('#study-stage .ex-sequence .ex-item')].map(x => x.dataset.item));
  for (let k = 0; k < want.length; k++) for (let n = (await now()).indexOf(want[k]); n > k; n--) await t.press(`${STAGE}.ex-item[data-item="${want[k]}"] [data-move="earlier"]`);
  t.eq(await now(), want, 'the arrows alone put the lines right');
  await t.press('#btn-check');
  t.eq(await said(t), 'Correct', 'and it is marked right');
});

/* ---------------- while an answer is on its way */
const sent = t => t.asked.filter(a => a.path.startsWith(api(t) + '/')).map(a => a.method + ' ' + a.path.slice(api(t).length));
page('an answer that is slow to be saved', at('slow answers'), async t => {
  await right(t); await t.press('#btn-check');
  const n = sent(t).length, held = t.holdAnswer(/POST .*\/review/);
  await t.key('3', {settle: false}); await t.drawn();
  t.eq(await t.see(() => ['#rating-bar button', '#btn-skip', '#btn-edit-card'].map(s => document.querySelector(s).disabled)), [true, true, true], 'the ratings, Skip and Edit wait while it is on its way');
  await t.see(() => { document.querySelector('#btn-skip').click(); document.querySelector('#btn-edit-card').click(); });
  await t.key('4', {settle: false});
  await held.go();
  t.eq([sent(t).slice(n), await overlays(t), await kind(t)], [['POST /review'], 0, 'true-false'], 'so it is neither skipped, nor edited, nor answered twice, and the next one comes');
});
page('a next exercise that is slow to come', at('slow answers'), async t => {
  await right(t); await t.press('#btn-check'); await t.key('3');
  await right(t); await t.press('#btn-check');
  let n = sent(t).length, held = t.holdAnswer(/GET .*\/next/);
  await t.press('#btn-skip', {settle: false}); await t.drawn();
  t.eq(await t.shown('#rating-bar'), false, 'Skip takes the ratings away at once');
  await t.key('3', {settle: false});
  await held.go();
  t.eq([sent(t).slice(n), await kind(t)], [['GET /next?skip=' + t.notes['deck-ids'][1]], 'yes-no'], 'a key pressed after it rates nothing');
  // an edit's own reload still on its way when the exercise is rated
  await right(t); await t.press('#btn-check');
  held = t.holdAnswer(/GET .*\/next/);
  await t.press('#btn-edit-card');
  await t.press('.ex-form-modal [data-x="save"]', {settle: false}); await t.drawn(); await t.move(400);
  t.eq([await toast(t), await overlays(t)], ['Exercise saved: its scheduling is unchanged', 0], 'an exercise edited once checked is saved, its scheduling as it was');
  await t.key('4', {settle: false}); await t.drawn();
  const next = await kind(t);
  await t.see(() => { document.querySelector('#study-stage .exercise').dataset.mark = 'shown'; });
  await held.go();
  t.eq([next, await t.count(STAGE + '.exercise[data-mark="shown"][data-subtype="single-choice"]')], ['single-choice', 1], 'rated meanwhile, the next one stays: what was on its way does not draw over it');
});
page('an answer that is lost', at('slow answers', {}), async t => {
  await right(t); await t.press('#btn-check');
  const lost = t.holdAnswer(/POST .*\/review/, {lose: 'before'});
  await t.key('3');
  t.has(await toast(t), /^The answer may not have been saved: /, 'it is said that it may not have been saved');
  t.eq([got(t, /\/next/).length, await kind(t), await t.see(() => document.querySelector('#study-stage .ex-body').inert), (await offers(t)).includes('#btn-check')], [2, 'single-choice', false, true], 'and the deck says what comes now: the same exercise, to be answered afresh');
  await lost.go();
  await right(t); await t.press('#btn-check'); await t.key('3');
  t.eq((await t.get(api(t))).items.map(i => i.reps), [1, 0, 0], 'answered again, it is counted once');
});
page('an exercise answered in another window meanwhile', at('two tabs', {refusals: [/\/review$/]}), async t => {
  await t.press(RIGHT); await t.press('#btn-check');
  await t.post(api(t) + '/review', {item: t.notes['deck-ids'][0], rating: 'easy', result: true, skip: [], reps: 0});
  await t.key('4');
  t.has(await toast(t), /^This exercise was already answered/, 'it says it was already answered');
  t.eq([await kind(t), await t.see(() => document.querySelector('#toast').classList.contains('err'))], ['yes-no', false], 'and goes on to the next, as no error');
  const one = (await t.get(api(t) + '/items/' + t.notes['deck-ids'][0])).item;
  t.eq([one.reps, one.schedule.state], [1, 'review'], 'the exercise is scheduled once');
});

/* ---------------- a card with all a card can hold */
for (const form of ['desk', 'mobile']) page('a card with a heading, a picture, a recording, a table and a note, ' + form, at('a rich card', {form}), async t => {
  const T = form + ': ';
  t.eq(t.notes.warnings, [], T + 'the card is added with nothing missing');
  await t.press('#btn-study');
  t.eq(await t.see(() => location.pathname), `/exercises/deck/${t.notes.deck}/study`, T + 'Study now opens it');
  const out = () => t.see(() => { const c = document.querySelector('#study-stage .ex-flashcard').getBoundingClientRect();
    return [...document.querySelectorAll('#study-stage .ex-flashcard *')].filter(e => { if (e.closest('[hidden]') || getComputedStyle(e).visibility === 'hidden') return false; const r = e.getBoundingClientRect(); return r.width && (r.left < c.left - 1 || r.right > c.right + 1); }).map(e => e.tagName + '.' + e.className); });
  t.eq(await t.see(() => { const i = document.querySelector('#study-stage .ex-card-front img'); return [i.complete && i.naturalWidth, document.querySelectorAll('#study-stage .ex-card-front figure.audio audio').length]; }), [320, 1], T + 'its front has its picture and its player');
  t.eq([await out(), await t.sideways() <= 1], [[], true], T + 'all of it inside the card, and the card inside the page');
  const unturned = async () => [await t.see(() => document.querySelector('#study-stage .ex-flashcard').classList.contains('flipped')), (await offers(t)).includes('#btn-show')];
  await t.press(STAGE + '.ex-card-front .fnref');
  t.eq([await t.see(() => { const c = getComputedStyle(document.querySelector('#study-stage .ex-card-front .fncloud')); return c.visibility === 'visible' && +c.opacity > 0.9; }), await unturned()], [true, [false, true]], T + 'a press on a note\'s mark opens the note, and does not turn the card');
  await t.press(STAGE + '.ex-card-zoom');
  await t.press('.ex-zoom-overlay .ex-card-front .fnref');
  t.eq([await unturned(), await t.see(() => document.querySelector('.ex-zoom-overlay .ex-flashcard').classList.contains('flipped'))], [[false, true], false], T + 'nor on the card enlarged');
  await t.key('Escape');
  t.eq(await t.count('.ex-zoom-overlay'), 0, T + 'Escape closes the enlarged card');
  await t.press('#btn-show');
  t.eq([await out(), await t.sideways() <= 1, await t.shown(STAGE + '.ex-card-back table'), await t.count(STAGE + '.ex-card-back li'), await t.shown(STAGE + '.ex-card-back .box')], [[], true, true, 2, true], T + 'turned, its table, its list and its box are inside too');
  t.has(await t.text('#study-stage .fncloud, #study-stage .footnotes'), 'the long a', T + 'and the note written on the card is there');
});

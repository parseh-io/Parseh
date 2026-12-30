// SPDX-License-Identifier: GPL-3.0-or-later
/* YOUR OWN SENTENCES (lib/wordsentences.js): a sentence typed with its translation, its words ticked and tied to the translation's,
   then studied; the list, and what the sentence model proposes when it answers late.  How each language is cut and what is
   kept: tests/test_words_own_sentences.py. */
import { page } from '../stage.mjs';
import { faint, theme } from '../../lib/words_read.mjs';
import { current } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-own/' + scene, form, open: true});
const SRC = '[data-ws-src]', DST = '[data-ws-dst]', READ = '[data-ws-read]', SAVE = '[data-ws-save]', DONE = '[data-ws-done]', ROW = '[data-ws-row]';
const DOG = ['Il cane dorme sulla banca del parco.', 'The dog sleeps on the park bench.'], CAT = ['Il gatto mangia il pane.', 'The cat eats the bread.'];
const wide = form => form === 'desk';
const panel = form => wide(form) ? '[data-ws-panel-wide]' : '[data-ws-word-sheet]';
const w = i => `[data-ws-src-row] [data-ws-w="${i}"]`;
const tie = (form, i) => wide(form) ? `[data-ws-dst-row] [data-ws-t="${i}"]` : `[data-ws-word-sheet] [data-ws-pt="${i}"]`;
const on = t => t.see(() => [...document.querySelectorAll('[data-ws-src-row] .ws-on')].map(b => b.firstChild.textContent));
const words = t => t.see(() => [...document.querySelectorAll('[data-ws-src-row] [data-ws-w]')].map(b => b.firstChild.textContent));
const pressed = (t, sel) => t.attr(sel, 'aria-pressed');
const read = async (t, [a, b]) => { await t.fill(SRC, a); await t.fill(DST, b); await t.press(READ); };
const ties = t => t.see(() => { const s = ParsehOwnSentences.edit().state(); return Object.fromEntries(s.words.map((w, i) => [w.form, ((s.links[i] || {}).ties || []).map(x => s.dst.substr(x[0], x[1])).join(' ')])); });
const list = t => t.get('/words/api/own-list?code=it&gloss=en');
const path = t => t.see(() => location.pathname);
// the browser's own question before a page with a change is left: counted, and answered
const asks = t => { const d = {n: 0, yes: false}; t.page.on('dialog', x => { d.n++; return d.yes ? x.accept() : x.dismiss(); }); return d; };
// a button or a field that is not a finger's height
const low = (t, s) => t.see(s => [...document.querySelectorAll(s + ' button,' + s + ' a.wd-btn,' + s + ' input:not([type=checkbox]):not([type=radio])')].filter(e => e.getClientRects().length && e.getBoundingClientRect().height < 47.5).map(e => (e.textContent || e.className) + ' ' + Math.round(e.getBoundingClientRect().height)), s);
const dark = async (t, n) => { await theme(t, 'dark'); t.ok((await t.see(() => getComputedStyle(document.body).backgroundColor.match(/\d+/g).slice(0, 3).map(Number))).every(x => x < 100), n + ': the page can be dark'); t.eq([await faint(t, '[data-ws-src-row]'), await t.sideways()], [[], 0], n + ': its words read well there'); await theme(t, 'light'); };
const wider = t => t.see(() => { const W = document.documentElement.clientWidth; return [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length && e.getBoundingClientRect().right > W + 1).map(e => e.tagName + '.' + e.className).slice(0, 5); });

page('own: a sentence added on a computer', at('list'), async t => {
  const before = await t.later('the schedules');
  t.has(await t.text('[data-ws-counts]'), 'No sentence', 'the list is empty at first');
  await t.press('[data-ws-add]');
  t.eq(await t.shown('[data-ws-translate]'), false, 'no translator here, so no button to translate with');
  await read(t, DOG);
  t.eq(await words(t), ['Il', 'cane', 'dorme', 'sulla', 'banca', 'del', 'parco'], 'the sentence is cut into its words');
  t.eq(await t.see(() => [...document.querySelectorAll('[data-ws-src-row] .ws-pack')].map(b => b.firstChild.textContent)), ['cane', 'banca'], 'the words the pack teaches are marked');
  t.eq([await on(t), await t.count('svg.ws-ties line')], [['cane', 'banca'], 2], 'and ticked, each tied by a line to its word of the translation');
  t.eq(await t.see(() => [...document.querySelectorAll('[data-ws-src-row] [data-ws-w]')].map(b => (b.getAttribute('aria-pressed') === 'true') === b.classList.contains('ws-on')).includes(false)), false, 'which is said to who cannot see it');
  await dark(t, 'on a computer');
  t.has(await t.text('[data-ws-sum]'), 'Counts for 2 words: cane (dog), banca (bench)', 'what will be saved is said');
  await t.press(w(2));
  t.has(await t.text('[data-ws-panel-wide]'), 'does not teach this word', 'dorme: its panel says that the pack does not teach it');
  await t.fill('[data-ws-panel-wide] [data-ws-other]', 'to sleep');
  await t.press(tie('desk', 2));
  t.eq([(await ties(t)).dorme, await t.count('svg.ws-ties line')], ['sleeps', 3], 'with a meaning typed, a press on "sleeps" ties it');
  await t.press(w(4));
  t.eq(await t.see(() => [new Set([...document.querySelectorAll('[data-ws-panel-wide] [data-ws-unit]')].map(p => p.dataset.wsUnit)).size, document.querySelector('[data-ws-panel-wide] [data-ws-meaning="bench"]').checked]), [2, true], 'banca: its two meanings apart, the one of the translation chosen');
  await t.press(SAVE);
  t.eq(await path(t), '/words/it-en/sentences', 'Save goes to the list');
  const row = await t.text(ROW);
  t.eq([DOG[0], 'cane — dog', 'dorme — to sleep', 'banca — bench'].filter(x => !row.includes(x)), [], 'which shows the sentence with its three words');
  const after = await t.later('the schedules');
  t.eq(Object.keys(after).filter(k => after[k] !== before[k]), ['dorme.json'], 'only dorme, a word of your own, joins Your words');
});

page('own: a sentence changed, and left', at('two'), async t => {
  const d = asks(t), row = () => t.see(s => [...document.querySelectorAll(s)].find(r => r.textContent.includes('dorme')).textContent, ROW);
  await t.see(s => [...document.querySelectorAll(s)].find(r => r.textContent.includes('dorme')).querySelector('[data-ws-edit]').click(), ROW);
  await t.settle();
  t.eq([await t.see(s => document.querySelector(s).value, SRC), await on(t)], [DOG[0], ['cane', 'banca']], 'Edit… opens the page filled');
  await t.press(w(4));
  await t.press('[data-ws-panel-wide] [data-ws-meaning="bank"]');
  await t.press('[data-ws-back]');
  t.eq([d.n, /\/sentences\/[0-9a-f]{8}$/.test(await path(t))], [1, true], 'left with a change it asks once, and stays when the answer is no');
  await t.press(SAVE);
  t.eq([(await list(t)).count, (await row()).includes('banca — bank')], [2, true], 'saved: the same sentence, with its new meaning');
  await t.open('/words/it-en/sentences/new');
  await read(t, ['Il pane è buono.', 'The bread is good.']);
  await t.press(w(1));
  await t.press('[data-ws-panel-wide] [data-ws-tick]');
  await t.press(SAVE, {settle: false});
  await t.move(500);
  t.eq([(await t.texts('.wd-toast')).some(x => /Tick at least one word/.test(x)), await path(t), (await list(t)).count], [true, '/words/it-en/sentences/new', 2], 'with no word ticked Save refuses, and says why');
});

page('own: a window of 820 px', at('new'), async t => {
  t.eq(await t.attr('#ws-root', 'data-ws-layout'), 'wide', 'a wide window has the panel beside the words');
  await t.resize(820, 800);
  await t.reload();
  t.eq(await t.attr('#ws-root', 'data-ws-layout'), 'narrow', '820 px: a word opens a sheet instead');
});

for (const [form, scene, px] of [['mobile', 'new'], ['mobile', 'new', 320], ['phone', 'app/new'], ['tablet', 'app/new']]) {
  const n = px ? form + ', 320 px' : form;
  page('own: a sentence added with a finger, ' + n, at(scene, form), async t => {
    const d = asks(t), S = '[data-ws-word-sheet]', app = scene.startsWith('app/');
    if (px) { await t.resize(px, 640); await t.reload(); }
    t.eq(await t.attr('#ws-root', 'data-ws-layout'), 'narrow', n + ': the narrow layout');
    await read(t, CAT);
    t.eq(await on(t), ['gatto', 'pane'], n + ': gatto and pane are proposed');
    await dark(t, n);
    await t.press(w(2));
    const b = await t.box(S + ' .wd-sheet');
    t.ok(b.left >= 0 && b.right <= b.W + 1 && b.bottom >= b.H - 2, n + ': a word opens a sheet from the foot, inside the screen', b);
    if (app) {
      await t.back();
      t.eq([await t.count(S), await path(t)], [0, '/words/it-en/sentences/new'], n + ': Android\'s back closes the sheet, and the page stays');
      await t.press(w(2));
    }
    await t.fill(S + ' [data-ws-other]', 'to eat');
    await t.press(tie(form, 2));
    t.eq(await pressed(t, tie(form, 2)), 'true', n + ': a tap on "eats" in the sheet ties mangia to it');
    t.eq(await low(t, S), [], n + ': the sheet\'s controls can be pressed by a finger');
    await t.press(tie(form, 2));
    t.eq(await pressed(t, tie(form, 2)), 'false', n + ': another tap unties it');
    await t.press(tie(form, 2));
    await t.press(DONE);
    t.eq([await t.count(S), await t.texts('[data-ws-dst-row] [data-ws-t="2"] .ws-num')], [0, ['2']], n + ': closed, the tie is a number on the translation\'s word');
    t.eq([await wider(t), await low(t, '#ws-root')], [[], []], n + ': nothing is wider than the screen, and every control can be pressed by a finger');
    await t.press(SAVE);
    t.has(await t.text(ROW), 'mangia — to eat', n + ': saved, the list shows it');
    t.eq(await wider(t), [], n + ': and the list fits');
    if (!app) return;
    await t.press(ROW + ' [data-ws-edit]');
    await t.fill(DST, 'The cat eats the good bread.');
    await t.back();
    t.eq([d.n, /\/sentences\/[0-9a-f]{8}$/.test(await path(t))], [1, true], n + ': with a change, Android\'s back asks once, and the page stays when the answer is no');
    d.yes = true;
    await t.back();
    t.eq(/\/sentences\/[0-9a-f]{8}$/.test(await path(t)), false, n + ': and is left when it is yes');
    await t.open('/words/it-en/');
    t.eq([await t.text('[data-wl-sents-open]'), await t.see(() => document.querySelector('[data-wl-sents-first]').checked), await low(t, '[data-wl-sents-card]'), await wider(t)], ['Your sentences (1)', true, [], []], n + ': the pair\'s page has Your sentences, first in the exercises');
    await t.later('mangia is the one word studied');
    await t.open('/words/it-en/study');
    const x = await current(t);
    t.eq([x.unit, String(x.sentence).slice(0, 5), await wider(t)], ['mangia', 'mine:', []], n + ': the study begins with mangia, in your sentence');
    await t.press('#btn-origin');
    t.eq([(await t.text('.wd-sheet')).includes('Your own sentence'), await t.count('.wd-sheet [data-wd-mine-edit]')], [true, 1], n + ': ⓘ says that it is yours, with Edit…');
    await t.back();
    t.eq(await t.count('.wd-sheet'), 0, n + ': Android\'s back closes it');
    await t.press('[data-wd-add]');
    t.eq([await t.attr('[data-wd-add-sentence]', 'href'), await wider(t)], ['/words/it-en/sentences/new?from=study', []], n + ': + Add can also add a sentence of your own');
    await t.back();
    t.eq(await t.count('[data-wd-add-sentence]'), 0, n + ': Android\'s back closes that too');
  });
}

/* ---------------- the sentence model's ties, which come after the words */
for (const [form, scene] of [['desk', 'the model'], ['phone', 'app/the model']]) {
  page('own: the model answers late, ' + form, at(scene, form), async t => {
    let h = t.holdAnswer(/own-align/);
    await read(t, CAT);
    await t.press(w(2));
    await t.fill(panel(form) + ' [data-ws-other]', 'to eat');
    await t.press(tie(form, 2));
    await t.press(tie(form, 2));
    t.eq([h.seen, await pressed(t, tie(form, 2))], [1, 'false'], form + ': the model has been asked; mangia is tied and untied before it answers');
    await h.go();
    t.eq(await pressed(t, tie(form, 2)), 'false', form + ': its answer leaves mangia untied');
    await t.press(DONE);
    h = t.holdAnswer(/own-align/);
    await t.press(READ);
    await h.go();
    t.eq((await ties(t)).mangia, '', form + ': the words read again, it is still untied');
  });
  page('own: the model answers while a meaning is typed, ' + form, at(scene, form), async t => {
    const h = t.holdAnswer(/own-align/), box = panel(form) + ' [data-ws-other]';
    await read(t, CAT);
    await t.press(w(0));
    await t.fill(box, 'the');
    await t.press(DONE);
    await t.press(w(2));
    await t.type(box, 'to et');
    await t.key('ArrowLeft');
    await h.go();
    t.eq(await t.see(() => { const e = document.activeElement; return [e.matches('[data-ws-other]'), e.value, e.selectionStart]; }), [true, 'to et', 4], form + ': the keyboard stays in the field, and the cursor where it was');
    await t.type(null, 'a');
    t.eq(await t.see(s => document.querySelector(s).value, box), 'to eat', form + ': the typing goes on');
    t.eq(await t.see(() => document.querySelector('[data-ws-dst-row]:not(.ws-in-panel) [data-ws-t="0"]').classList.contains('ws-tied')), true, form + ': the tie of another word is drawn');
    t.eq((await ties(t)).Il, 'The', form + ': another word, ticked and tied by nobody, is tied meanwhile');
    await t.press(tie(form, 2));
    t.eq(await pressed(t, tie(form, 2)), 'true', form + ': the word being decided was left alone: a tap ties it');
  });
}
page('own: which words the model\'s answer is for', at('the model'), async t => {
  const eat = async i => { await t.press(w(i)); await t.fill('[data-ws-panel-wide] [data-ws-other]', 'to eat'); await t.press(DONE); };
  let h = t.holdAnswer(/own-align/);
  await read(t, CAT);
  await eat(2);
  await t.see(s => document.querySelector(s).focus(), w(1));
  await h.go();
  t.eq([(await ties(t)).mangia, await t.see(() => document.activeElement.getAttribute('data-ws-w'))], ['eats', '1'], 'a word ticked meanwhile and tied by nobody is tied; the keyboard stays on the word it was at');
  await t.press(w(2)); await t.press(tie('desk', 2)); await t.press(DONE);
  await t.press(SAVE);
  await t.press(ROW + ' [data-ws-edit]');
  t.eq((await ties(t)).mangia, '', 'saved untied and opened again, it is still untied when the model has answered');
  await t.open('/words/it-en/sentences/new');
  h = t.holdAnswer(/own-align/);
  await read(t, CAT);
  const second = t.holdAnswer(/own-align/);
  await t.fill(SRC, 'Oggi il gatto mangia il pane.');
  await t.press(READ);
  await eat(3);
  await h.go();
  t.eq((await ties(t)).mangia, '', 'an answer about the words read before ties nothing in the words read since');
  await second.go();
  t.eq((await ties(t)).mangia, 'eats', 'the answer about these words does');
});

page('own: Persian and Japanese', at('Persian', 'mobile'), async t => {
  t.eq(await t.attr(SRC, 'dir'), 'rtl', 'a Persian sentence is typed from right to left');
  await read(t, ['سگ من نان می کنم.', 'My dog, I do bread.']);
  t.eq([(await words(t)).includes('می کنم'), await t.attr('[data-ws-src-row]', 'dir')], [true, 'rtl'], 'a prefix written apart is one word with its verb, and the words run from right to left');
  await t.see(() => { window.onbeforeunload = null; });
  await t.open('/words/ja-en/sentences/new');
  await read(t, ['犬が好きです。', 'I like dogs.']);
  t.eq([(await words(t))[0], (await on(t))[0]], ['犬', '犬'], 'Japanese: 犬 is cut out, and ticked');
});
page('own: a pack made again', at('rebuilt'), async t => {
  const row = await t.text(ROW);
  t.eq(['Needs a look', DOG[0], 'no longer gives “banca” the meaning “bench”'].filter(x => !row.includes(x)), [], 'a sentence that has lost a meaning is kept, stands first, and says what has changed');
  await t.press(ROW + ' [data-ws-edit]');
  t.eq(await t.see(() => [...document.querySelectorAll('[data-ws-w].ws-look')].map(b => [b.firstChild.textContent, getComputedStyle(b).borderTopStyle])), [['banca', 'dashed']], 'and its page draws that word dashed');
});
page('own: sentences deleted', at('two'), async t => {
  const before = await t.later('the schedules');
  await t.press(ROW + ' [data-ws-delete]');
  t.eq((await list(t)).count, 2, 'Delete… asks first');
  await t.press('[data-ws-delete-sheet] [data-ws-where]');
  t.eq([(await list(t)).count, await t.count(ROW)], [1, 1], 'and then deletes that one');
  await t.press('[data-ws-delete-all]');
  t.has(await t.text('[data-ws-delete-all-sheet]'), '1 sentence', 'Delete all says how many');
  await t.press('[data-ws-delete-all-sheet] [data-ws-where]');
  t.eq([(await list(t)).count, await t.count(ROW), await t.later('the schedules')], [0, 0, before], 'and deletes them; every word is as it was');
});

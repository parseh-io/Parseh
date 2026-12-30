// SPDX-License-Identifier: GPL-3.0-or-later
/* ANOTHER SENTENCE FOR THE SAME WORD, AND YOUR OWN SENTENCES ON THE STUDY PAGE AND THE PAIR'S PAGE (lib/words.js
   anotherOffer, drawEarlier, earlierAfter; lib/words-list.js's card): one word seen in every sentence it has, answered
   once.  Which sentence is drawn: fn/words.py, tests/test_words_another.py. */
import { page } from '../stage.mjs';
import { learnt, reach } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk', open = true) => ({scene: 'words-another/' + scene, form, open});
const cur = t => t.see(() => ParsehWords.study.current());
const ANOTHER = '[data-wd-another]', BOX = '[data-wd-earlier]', ITEM = '[data-wd-earlier-item]', RIGHT = '#study-stage .ex-option[data-correct="1"]';
const DST = ['My dog sleeps on the sofa.', 'The dog runs in the park.', 'I have a very small dog.', 'Look, the dog is here now.'];
const told = t => t.see(ds => ds.filter(d => document.body.innerText.includes(d)), DST);
const offer = t => t.see(s => { const b = document.querySelector(s); return [b.textContent.trim(), b.disabled]; }, ANOTHER);
const inSight = t => t.see(s => [...document.querySelectorAll(s)].filter(d => d.getClientRects().length).length, ITEM);
const front = async t => (await t.text('#study-stage .exercise [data-wd-sentence]')).trim();
const word = (t, key) => t.get('/words/api/word?code=es&gloss=en&key=' + encodeURIComponent(key));
/* inside the card, nothing past the screen */
const fits = async (t, name) => {
  const g = await t.see(s => { const b = document.querySelector(s).getBoundingClientRect(), c = document.querySelector('#study-stage').getBoundingClientRect(); return b.width > 0 && b.left >= c.left - 1 && b.right <= c.right + 1; }, BOX);
  t.eq([g, await t.sideways()], [true, 0], name);
};
const low = t => t.see(s => [...document.querySelectorAll(s + ' button, [data-wd-another]')].filter(b => b.getClientRects().length && b.getBoundingClientRect().height < 44).map(b => b.textContent.trim()), BOX);

for (const [scene, form, wide] of [['four sentences', 'desk'], ['four sentences', 'desk', 700], ['four sentences', 'mobile'], ['four sentences', 'mobile', 320], ['app/four sentences', 'phone'], ['app/four sentences', 'tablet']]) {
  const n = form + (wide ? ' ' + wide : '') + ': ', small = form !== 'desk';
  page('another: every sentence of a word, answered once, ' + n.slice(0, -2), at(scene, form), async t => {
    if (wide) await t.resize(wide, 640);
    let r = await cur(t);
    t.eq([r.unit, r.form], ['perro', 5], n + 'perro, its meaning chosen in a sentence');
    t.eq(await offer(t), ['Another sentence · 3 more', false], n + 'Another sentence, three more');
    if (scene.startsWith('app/')) { await reach(t, ANOTHER); const a = await t.box(ANOTHER), foot = await t.box('.dk-answerbar'); t.ok(a.bottom <= foot.top + .5, n + 'the button is whole above the answer\'s buttons', [a, foot]); }
    t.eq(await told(t), [], n + 'no translation is on the page');
    const shown = [await front(t)];

    if (small) await t.press(ANOTHER); else await t.key('a');
    r = await cur(t);
    t.eq([r.unit, r.form], ['perro', 5], n + 'another sentence of the same word, asked the same way');
    shown.push(await front(t));
    t.eq((await t.texts(ITEM + ' [data-wd-earlier-sentence]')), [shown[0]], n + 'the one before stays above the card');
    t.eq(await told(t), [], n + 'and still without a translation');
    await t.press(ITEM + ' .wd-w');
    t.eq(await t.count('[data-wd-cloud]'), 1, n + 'a word of the sentence before opens in the dictionary');
    await t.key('Escape');

    await t.press(ANOTHER);
    shown.push(await front(t));
    t.eq(await offer(t), ['Another sentence · 1 more', false], n + 'one more');
    await t.press(ANOTHER);
    shown.push(await front(t));
    t.eq(new Set(shown).size, 4, n + 'four sentences, none twice');
    t.eq(await offer(t), ['No other sentence', true], n + 'none is left: said, and the button is off');
    if (small) {
      t.eq([await inSight(t), await t.text('[data-wd-earlier-at]')], [1, '3 of 3'], n + 'one sentence before at a time, with its number');
      await t.press('[data-wd-earlier-prev]');
      t.eq([await inSight(t), await t.text('[data-wd-earlier-at]')], [1, '2 of 3'], n + '‹ goes one back');
      t.eq(await low(t), [], n + 'every control is as high as a finger');
    } else t.eq(await inSight(t), 3, n + 'the sentences before stand one under the other');
    await fits(t, n + 'the sentences before are inside the card, and nothing is wider than the screen');

    await t.press(RIGHT);
    await t.press('#btn-check');
    t.eq(await t.count('#study-result'), 1, n + 'answered: one verdict');
    const parts = ['translation', 'origin', 'copy', 'copy-tr'];
    t.eq(await t.see(([s, ps]) => [...document.querySelectorAll(s)].map(d => ps.filter(p => d.querySelectorAll(`[data-wd-earlier-${p}]`).length === 1).length), [ITEM, parts]), [4, 4, 4], n + 'each sentence before has its translation, its ⓘ, and both copy buttons');
    t.eq(await t.count(ITEM + ' .wd-asked[data-wd-asked-open]'), 3, n + 'the word is marked in each, and opens');
    t.eq([(await told(t)).length, await inSight(t)], [4, 3], n + 'every translation is on the page now, every sentence shown');
    if (small) t.eq(await t.see(() => getComputedStyle(document.querySelector('[data-wd-earlier-list]')).overflowY), 'auto', n + 'the list scrolls inside its box');
    if (small) t.eq(await low(t), [], n + 'after the answer too, every control is as high as a finger');
    await fits(t, n + 'after the answer too, inside the card and the screen');

    const h = (await learnt(t, 'es-en', 'perro')).history, refs = [h[0].ref, ...(h[0].also || [])];
    t.eq([h.length, new Set(refs).size, refs.length], [1, 4, 4], n + 'one answer is kept for the word, with the three sentences seen before');

    await t.press(ITEM + ' [data-wd-earlier-origin]');
    if (scene.startsWith('app/')) {
      await t.see(() => { window.__same = 1; });
      await t.back();
      t.eq([await t.count('.wd-sheet'), await t.see(() => [location.pathname, window.__same])], [0, ['/words/es-en/study', 1]], n + 'Android\'s back closes the sentence\'s ⓘ, and the page stays, not loaded again');
      return;
    }
    await t.press('.wd-sheet [data-bad]');
    t.eq(await t.count(ITEM + '[data-wd-earlier-bad]'), 1, n + 'Bad sentence marks the one it was pressed for');
    const ref = await t.attr(ITEM + '[data-wd-earlier-bad]', 'data-ref');
    t.eq((await t.later('what is blocked')).includes(ref), true, n + 'and that one is never drawn again');
  });
}

page('another: a word with one sentence', at('one sentence'), async t => {
  t.eq((await cur(t)).unit, 'gato', 'gato is asked');
  t.eq(await offer(t), ['No other sentence', true], 'one sentence: said from the start');
});

page('another: a cram writes nothing', at('a cram'), async t => {
  for (let i = 0; i < 2 && (await cur(t)).unit !== 'perro'; i++) await t.press('#btn-skip');
  t.eq((await cur(t)).unit, 'perro', 'perro comes in the cram');
  await t.press(ANOTHER);
  t.eq(await t.count(ITEM), 1, 'Another sentence works in a cram');
  await t.press(RIGHT);
  await t.press('#btn-check');
  t.eq(await t.count(BOX + '.wd-earlier-after'), 1, 'it is answered');
  t.eq(await learnt(t, 'es-en', 'perro') === undefined, true, 'and nothing is written of the word');
});

for (const form of ['desk', 'mobile'])
  page('another: right to left, ' + form, at('right to left', form), async t => {
    await t.press(ANOTHER);
    t.eq(await t.see(() => { const x = document.querySelector('[data-wd-earlier-sentence]'); return [x.lang, x.dir, getComputedStyle(x).direction]; }), ['ar', 'rtl', 'rtl'], form + ': the Arabic sentence before says its language and runs right to left');
    await fits(t, form + ': it is inside the card and the screen');
  });

/* ---------------- your own sentence among the word's */
const MINE = 'Mi perro come pan.';
for (const [scene, form, meaning] of [['own, typed', 'mobile', 'doggy'], ['own, typed', 'desk', 'doggy'], ['own, the pack\'s meaning', 'desk', 'dog'], ['own, the pack\'s meaning', 'mobile', 'dog']])
  page('another: your own sentence, its meaning ' + meaning + ', ' + form, at(scene, form), async t => {
    if (form === 'mobile') { await t.resize(320, 640); t.eq(await t.sideways(), 0, meaning + ', 320 px: the card fits the screen'); }
    const n = meaning + ': ', id = 'mine:' + t.notes.mine;
    t.eq(await offer(t), ['Another sentence · 4 more', false], n + 'five sentences, yours among them');
    const drawn = [], asks = [];
    for (let i = 0; i < 5; i++) { if (i) await t.press(ANOTHER); const x = await cur(t); drawn.push(x.sentence); asks.push(x.answer); }
    t.eq([new Set(drawn).size, drawn.filter(x => x.startsWith(id)).length], [5, 1], n + 'each comes once, and yours is one of them');
    const last = drawn[4].startsWith('mine:');
    if (meaning === 'doggy') t.ok([['doggy', 'dog', 'dog', 'dog', 'dog'], ['dog', 'dog', 'dog', 'dog', 'doggy']].some(x => x.join() === asks.join()), n + 'a meaning you typed is the answer asked for with your sentence, and the pack\'s sentences keep together', asks);
    else t.eq([...new Set(asks)], ['dog'], n + 'every sentence asks for dog, yours too');
    await t.press(RIGHT);
    await t.press('#btn-check');
    // yours: the card in front, or one of those before
    await t.see(([s, w]) => { const d = [...document.querySelectorAll(s)].find(x => x.textContent.includes(w)) || document.querySelector('#study-stage .exercise [data-wd-sentence]'); d.setAttribute('data-here', ''); }, [ITEM, MINE]);
    const info = last ? '#btn-origin' : '[data-here] [data-wd-earlier-origin]';
    if (!last) t.has(await t.text('[data-here] [data-wd-earlier-translation]'), 'My dog eats bread.', n + 'yours has its translation, like the others');
    await t.press('[data-here] [data-wd-asked-open]');
    t.eq((await t.text('[data-wd-cloud] [data-wd-cloud-here]')).replace(/\s+/g, ' ').trim(), 'Here ' + meaning, n + 'the word tapped says what you said it means here');
    await t.key('Escape');
    await t.press(info);
    t.has(await t.text('.wd-sheet'), 'Your own sentence', n + 'its ⓘ says that it is your own');
    t.eq([await t.count('.wd-sheet [data-bad]'), await t.count('.wd-sheet [data-wd-mine-edit]')], [0, 1], n + 'with Edit… in place of Bad sentence');
    await t.press('.wd-sheet [data-wd-mine-edit]');
    t.eq(await t.see(() => location.pathname + location.search), `/words/es-en/sentences/${t.notes.mine}?from=study`, n + 'Edit… opens its page');
    await t.press('[data-ws-cancel]');
    t.eq(await t.see(() => location.pathname), '/words/es-en/study', n + 'Cancel comes back to the study page');
  });

for (const form of ['desk', 'mobile'])
  page('another: your sentences on the pair\'s page, ' + form, at('own, typed', form, '/words/es-en/'), async t => {
    if (form === 'mobile') await t.resize(320, 640);
    const first = async () => [await t.see(() => document.querySelector('[data-wl-sents-first]').checked), (await t.get('/words/api/state?code=es&gloss=en')).settings.own_sentences_first];
    t.eq([(await t.text('[data-wl-sents-open]')).trim(), await t.attr('[data-wl-sents-add]', 'href')], ['Your sentences (1)', '/words/es-en/sentences/new'], form + ': Your sentences (1), and Add a sentence…');
    t.eq(await t.sideways(), 0, form + ': the card fits the screen');
    t.eq(await first(), [true, true], form + ': Your sentences first is on');
    await t.press('[data-wl-sents-first]');
    await t.reload();
    t.eq(await first(), [false, false], form + ': taken off, it is off when the page is opened again');
    await t.press('[data-wl-sents-first]');
    t.eq(await first(), [true, true], form + ': and on again');
    await t.open('/words/es-en/study');
    await t.press('[data-wd-add]');
    t.eq(await t.attr('[data-wd-add-sentence]', 'href'), '/words/es-en/sentences/new?from=study', form + ': + Add a word offers a sentence of your own, back to the study page after');
    t.eq(await t.sideways(), 0, form + ': its sheet fits the screen');
  });

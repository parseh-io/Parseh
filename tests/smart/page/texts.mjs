// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TEXTS SHELF: the word tapped goes to your words, a part is given to the review, a text another app shares is read there.
   Scenes: scenes/texts.py. */
import { page } from '../stage.mjs';

const SHEET = '.tx-sheet:not([hidden])', flat = s => (s || '').replace(/\s+/g, ' ').trim();
const FORMS = [['desk', 'texts'], ['phone', 'texts/in the app'], ['phone-sideways', 'texts/in the app']];
// the middle of the words `w` as a chunk draws them, pressed by a finger or a mouse
const tapWord = async (t, w) => {
  const [x, y] = await t.see(w => {
    for (const e of document.querySelectorAll('.tx-c .tx-fa')) { const i = e.textContent.indexOf(w); if (i < 0) continue;
      e.scrollIntoView({block: 'center'}); const r = document.createRange(); r.setStart(e.firstChild, i); r.setEnd(e.firstChild, i + w.length);
      const b = r.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }
  }, w);
  if (t.size.mouse) await t.page.mouse.click(x, y); else await t.page.touchscreen.tap(x, y);
  await t.settle();
};
const rows = t => t.see(s => [...document.querySelectorAll(s + ' .tx-sh-word')].map(r => [r.querySelector('.tx-fa').textContent, decodeURIComponent(r.querySelector('a.tx-words').getAttribute('href')), r.hasAttribute('aria-current')]), SHEET);

for (const [form, scene] of FORMS) page(`texts: the word tapped, to your words, ${form}`, {scene, form, open: true}, async t => {
  await tapWord(t, 'gatto');
  t.eq(await rows(t), [['Il', '/words/it-en/#add=Il', false], ['gatto', '/words/it-en/#add=gatto', true]], 'each word of the chunk has its own way to your words, and the one tapped is marked');
  t.eq(await t.texts(SHEET + ' .tx-sh-acts .tx-words'), ['Add the whole chunk to your words'], 'the whole chunk goes by a button that says so');
  t.has(decodeURIComponent(await t.attr(SHEET + ' .tx-sh-acts .tx-words', 'href')), '#add=Il gatto', 'and it is the chunk');
  await tapWord(t, 'dorme');
  t.eq([await rows(t), await t.count(SHEET + ' .tx-sh-acts .tx-words')], [[['dorme', '/words/it-en/#add=dorme', false]], 0], 'a chunk of one word: the word, without its full stop, and no second button');
  await t.open(t.notes.fa);
  await tapWord(t, 'خانه');
  t.eq((await rows(t)).filter(r => r[2]).map(r => r.slice(0, 2)), [['خانه', '/words/fa-en/#add=خانه']], 'right to left: the word under the finger');
  if (form !== 'desk') t.eq([await t.small(SHEET), (await t.sideways()) <= 0], [[], true], 'every tap area is a finger\'s size, and nothing goes past the edge');
});

for (const [form, scene] of FORMS) page(`texts: a part for the review, ${form}`, {scene, form, open: true}, async t => {
  await t.press('.tx-part');
  t.eq([flat(await t.text('.tx-pick-say')), await t.see(() => document.querySelector('.tx-pick .tx-go').disabled)], ['Tap the first sentence of the part, then the last.', true], 'nothing is chosen yet, and the bar says what to do');
  await t.press('.tx-para:nth-of-type(2) .tx-s:nth-of-type(1)');
  await t.press('.tx-para:nth-of-type(1) .tx-s:nth-of-type(2)');
  t.eq([flat(await t.text('.tx-pick-say')), await t.count(SHEET), await t.see(() => [...document.querySelectorAll('.tx-s')].map(s => s.getAttribute('aria-pressed')))], ['Sentences 2 to 3 of 4.', 0, ['false', 'true', 'true', 'false']], 'two taps in either order: the sentences between them, and no chunk opens');
  if (form !== 'desk') t.eq(await t.small('.tx-pick'), [], 'its buttons are a finger\'s size');
  await t.press('.tx-pick .tx-go');
  t.eq(await t.see(() => [...document.querySelectorAll('.pr-box label[for=pr-ppart], .pr-box label[for=pr-pwhole]')].map(e => e.textContent)), ['the stretch picked: sentences 2 to 3', 'the whole text'], 'the review opens on that part, the whole beside it');
  if (form === 'desk') {
    await t.press('#pr-l-all');
    await t.press('.pr-box button.primary');
    const f = await t.later('the folder');
    t.eq(f.asked, ['Il cane', 'abbaia.', 'La luna', 'sorge.'], 'the folder holds the glosses of those sentences alone');
    t.has(f.says, 'sentences 2 to 3', 'and says which part it is');
  } else {
    await t.back();
    await t.press('.tx-part');
    await t.back();
    t.eq([await t.count('.tx-pick'), await t.see(() => location.pathname) === t.notes.it], [0, true], 'the app\'s Back ends the choosing, and stays on the text');
    await tapWord(t, 'gatto');
    t.eq(await t.count(SHEET), 1, 'after which a tap opens a chunk again');
  }
});

page('texts: what the computer that would gloss it has not', {scene: 'texts/in the app', form: 'phone'}, async t => {
  await t.open(t.notes.new);
  t.has(flat(await t.text('.tx-where')), 'Dictionaries · without the Italian dictionary in Italian', 'before the press: what it has, and the dictionary it is missing');
});

for (const form of ['phone', 'phone-sideways']) page(`texts: what another app shares, ${form}`, {scene: 'texts/shared', form, refusals: [/texts\/api\/gloss/]}, async t => {
  const ways = () => t.see(() => [...document.querySelectorAll('.ans-ways a b')].map(e => e.textContent));
  await t.open(t.notes['answer alone']);
  t.eq([await t.text('h1'), await ways()], ['No page is waiting for this answer', ['Add a video', 'Read it in Texts', 'Back to Parseh']], 'an answer nobody waits for: the add first, Texts a choice');
  await t.open(t.notes.book);
  t.eq([(await ways()).includes('Read it in Texts'), (await t.text('main')).includes('too long to read in Texts')], [false, true], 'one longer than a text is not offered there, and why is said');
  await t.open(t.notes['text alone']);
  t.eq([await ways(), await t.small('main')], [['Read it in Texts', 'Add a video', 'Back to Parseh'], []], 'with none waiting, Texts first');
  t.has(await t.text('.ans-said'), 'Il treno parte alle otto', 'and its first words, so that one knows which it is');
  const before = await t.later('what is still offered as an answer');
  await t.press('[data-ans-texts]');
  t.eq([await t.see(s => document.querySelector(s).value, '.tx-paste'), await t.see(s => document.querySelector(s).value, '.tx-lang')], ['Il treno parte alle otto. Non fare tardi!', 'it'], 'in Texts: the text is in the box and its language guessed');
  t.eq(await t.later('what is still offered as an answer'), before, 'until it is kept it is not used up');
  await t.press('.tx-new .tx-go');
  t.eq([await t.text('.tx-title'), await t.later('what is still offered as an answer')], ['Il treno parte alle otto. Non fare tardi!', before - 1], 'kept on the shelf, and no page offers it as an answer any more');
  const [text, answer] = await t.later('a page waits, and both are shared again');
  t.has(answer, '/m/videos/add/?answer=', 'an answer with a page that waits goes there by itself');
  await t.open(text);
  t.eq([await t.text('h1'), await ways()], ['What should Parseh do with this text?', ['Read it in Texts', 'Gatti']], 'a text is given to no page by itself: Texts, and the page that waits');
});

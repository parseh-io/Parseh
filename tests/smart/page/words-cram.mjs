// SPDX-License-Identifier: GPL-3.0-or-later
/* CRAM… and STUDY AGAIN (lib/words.js, lib/wordlist.js): the words of a topic or of a set gone through with nothing written, and a
   word sent back to the next session.  What is drawn, and that no door of a cram writes: tests/test_words_cram.py. */
import { page } from '../stage.mjs';
import { faint, theme } from '../../lib/words_read.mjs';
import { answer, current } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-cram/' + scene, form, open: true});
const disk = t => t.later('what is on the disk');
const changed = (a, b) => [...new Set([...Object.keys(a), ...Object.keys(b)])].filter(k => a[k] !== b[k]);
const plan = (t, topic) => t.get('/words/api/cram-plan?code=it&gloss=en&topic=' + encodeURIComponent(topic));
const SHEET = '[data-wd-cram-sheet]', MET = SHEET + ' [data-wd-cram="met"]', ALL = SHEET + ' [data-wd-cram="all"]', OVER = '#study-cram-done';
const bar = t => t.text('#study-counts');
const cram = id => `[data-wl-set="${id}"] [data-wl-set-cram]`;
const through = async t => { const asked = []; for (let i = 0; i < 400 && !await t.shown(OVER); i++) asked.push(await answer(t, asked.includes((await current(t)).unit))); return asked; };
const once = asked => [...new Set(asked)].filter(u => asked.filter(x => x === u).length === 1).length;

page('cram: a topic', at('pair'), async t => {
  t.eq(await t.see(s => { const b = document.querySelector(s); return [b.disabled, /first/i.test(b.title)]; }, cram(t.notes['Empty one'])), [true, true], 'an empty set: Cram… is grey, and says why');
  if (await t.attr('[data-wd-tp-toggle]', 'aria-expanded') !== 'true') await t.press('[data-wd-tp-toggle]');
  let topic = '', p = null;
  for (const x of await t.see(() => [...document.querySelectorAll('[data-topics] li[data-topic]')].map(l => l.dataset.topic)))
    if (!topic && !x.startsWith('set:') && (p = await plan(t, x)).met >= 2 && p.met < 200) topic = x;
  const row = `[data-topics] li[data-topic="${topic}"] `;
  t.eq(await t.texts(row + '.wd-btn'), ['Study…', 'Cram…'], 'a topic has Study… and Cram…');
  await t.press(row + '[data-wd-cram-topic]');
  t.has(await t.text(MET), new RegExp(`^Your words in this topic\\s*${p.met} words you have answered`), 'the sheet offers your words in the topic, with their number');
  t.has(await t.text(ALL), new RegExp(`^Every word of the topic\\s*${p.all} words?, met or not`), 'and every word of it');
  t.eq(await t.see(s => document.querySelector(s).classList.contains('wd-primary'), MET), true, 'your words are proposed first');
  const before = await disk(t);
  await t.press(MET);
  t.has(await bar(t), new RegExp(`^Cram · .+ · 1 of ${p.met}$`), 'the bar says that it is a cram, of what, and where it is');
  t.has(await t.text('[data-wd-cram-line]'), /nothing you answer here changes when a word comes back/i, 'and the page that it changes nothing');
  const asked = await through(t);
  t.eq([new Set(asked).size, asked.length > p.met], [p.met, true], 'every word is asked, and a wrong one comes back before the end');
  t.eq((await t.text('[data-wd-cram-said]')).replace(/\s+/g, ' ').trim(), `${p.met} words · ${once(asked)} right at the first try`, 'the end says how many, and how many were right at once');
  t.eq(await t.texts(OVER + ' a, ' + OVER + ' button'), ['Cram again', 'Back'], 'with Cram again and Back');
  t.eq(changed(before, await disk(t)), [], 'no file of the pair has changed');
  await t.press('[data-wd-cram-again]');
  t.has(await bar(t), new RegExp(`· 1 of ${p.met}$`), 'Cram again begins from the start');
});

for (const [form, scene] of [['mobile', 'pair'], ['phone', 'app/pair']])
  page('cram: a set, ' + form, at(scene, form), async t => {
    t.eq(await t.texts(`[data-wl-set="${t.notes.Kitchen}"] .wl-set-acts > *`), ['Study', 'Cram…', 'More…'], form + ': a set has Study, Cram… and More…');
    await t.press(cram(t.notes['Never met']));
    t.eq(await t.see(s => { const b = document.querySelector(s); return [b.disabled, b.textContent.includes('None yet: you have not answered any of its words.')]; }, MET), [true, true], form + ': with none answered yet, Your words is grey and says why');
    await t.key('Escape');
    await t.press(cram(t.notes.Kitchen));
    t.has(await t.text(MET), /^Your words in this set\s*3 words you have answered/, form + ': a set of four, three of them answered');
    const before = await disk(t);
    await t.press(ALL);
    t.eq(await bar(t), 'Cram · Kitchen · 1 of 4', form + ': every word of the set, by its name');
    const asked = await through(t);
    t.eq([new Set(asked).size, asked.length > 4], [4, true], form + ': all four are asked, a wrong one again');
    t.eq(changed(before, await disk(t)), ['pair.json'], form + ': no word has changed, only the choice of the sheet is kept');
    await t.press('[data-wd-cram-back]');
    await t.press(cram(t.notes.Kitchen));
    t.eq(await t.see(s => document.querySelector(s).classList.contains('wd-primary'), ALL), true, form + ': Back; the next time every word is proposed first');
  });
for (const form of ['phone', 'phone-sideways', 'tablet', 'split'])
  page('cram: the sheet, ' + form, at('app/pair', form), async t => {
    await t.press(cram(t.notes.Kitchen));
    const b = await t.box(SHEET + ' .wd-sheet');
    t.eq([b.left >= 0, b.right <= b.W, b.top >= 0, await t.sideways()], [true, true, true, 0], form + ': the sheet fits the screen');
    t.eq(await t.small(SHEET), [], form + ': its buttons can be pressed by a finger');
    await theme(t, 'dark');
    const d = await t.box(SHEET + ' .wd-sheet');
    t.eq([d.left >= 0, d.right <= d.W, await t.sideways(), await faint(t, SHEET + ' .wd-sheet')], [true, true, 0, []], form + ': in the dark it fits, and reads well');
  });

page('cram: Study again, from the list', at('list'), async t => {
  const w = t.notes.word, row = `[data-wl-row="${w.key}"]`, before = await disk(t);
  await t.fill('[data-wl-q]', w.head);
  t.eq(await t.text(row + ' [data-wl-again]'), 'Study again', 'a word studied has Study again in its row');
  await t.press(row + ' [data-wl-again]', {settle: false});
  await t.move(500);
  const s = await t.text(row);
  t.eq(['learning', 'now', 'first in your next session'].filter(x => !s.includes(x)), [], 'the row says at once that it is learning, and comes first in the next session');
  t.eq(changed(before, await disk(t)).length > 0, true, 'and it is written');
  await t.press('[data-wl-again-undo]');
  t.eq(changed(before, await disk(t)), [], 'Undo: every file is as it was');
  await t.fill('[data-wl-q]', t.notes.moot.head);
  t.eq([await t.count(`[data-wl-row="${t.notes.moot.key}"]`), await t.count(`[data-wl-row="${t.notes.moot.key}"] [data-wl-again]`)], [1, 0], 'a word that comes now anyway has none');
  const fresh = (await t.get('/words/api/list?code=it&gloss=en&stage=new&order=alpha&limit=1')).rows[0];
  await t.fill('[data-wl-q]', fresh.head);
  t.eq([await t.count(`[data-wl-row="${fresh.key}"]`), await t.count(`[data-wl-row="${fresh.key}"] [data-wl-again]`)], [1, 0], 'nor has a word never studied');
});
for (const [form, scene] of [['mobile', 'list'], ['phone', 'app/list']])
  page('cram: Study again, from the word\'s page, ' + form, at(scene, form), async t => {
    const SAID = '[data-wd-again-said]', w = t.notes.word;
    t.eq([await t.count('[data-wl-row]') > 0, await t.count('[data-wl-again]')], [true, 0], form + ': the rows of a phone have no Study again');
    await t.open('/words/it-en/word/' + t.notes.moot.file);
    t.eq(await t.count('[data-wd-again]'), 0, form + ': nor has a word that comes now anyway');
    await t.open('/words/it-en/word/' + w.file);
    const before = await disk(t);
    t.eq([await t.text('[data-wd-again]'), await t.text(SAID)], ['Study again', 'Back to learning, and first in your next session:'], form + ': the word\'s page has it, and says what it does');
    await t.press('[data-wd-again]', {settle: false});
    await t.move(500);
    t.eq([await t.text(SAID), await t.shown('[data-wd-again]')], ['learning · comes back: now · first in your next session', false], form + ': pressed, it says so, and the button goes');
    const u = (await t.get('/words/api/word?code=it&gloss=en&key=' + encodeURIComponent(w.key))).units;
    t.eq(u.some(x => x.again && /learning$/.test(x.state)), true, form + ': the word is learning again');
    await t.press('[data-wl-again-undo]');
    t.eq([await t.text(SAID), await t.shown('[data-wd-again]'), changed(before, await disk(t))], ['Back to learning, and first in your next session:', true, []], form + ': Undo puts everything back');
  });

// SPDX-License-Identifier: GPL-3.0-or-later
/* WHICH SENTENCES THE DOOR MAY USE (the pair's settings, lib/words.js), and a word that has none: its picture; a meaning right to left, its word in colour. */
import { page } from '../stage.mjs';
import { current } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-sources/' + scene, form, open: true});
page('sources: only a person\'s direct translations', at('Tatoeba only'), async t => {
  t.eq([await t.shown('#study-done'), !!await current(t)], [true, false], 'a word that has none is not asked: there is nothing to study');
});
page('sources: a word with a picture and no meaning', at('a picture card'), async t => {
  const r = await current(t), IMG = '#study-stage .ex-flashcard .ex-card-front img.ex-card-image';
  t.eq([r.unit, r.form, r.graded, await t.attr('#study-stage .ex-flashcard', 'data-card-type')], ['mela', 7, 'self', 'vocab'], 'it is asked by its picture, on a card to turn, pictures as hints being off');
  t.eq(await t.see(s => { const i = document.querySelector(s); return [i.getAttribute('src'), i.complete && i.naturalWidth > 0]; }, IMG), ['/studio/arasaac/2500.png', true], 'the picture is on its front');
  await t.press('#btn-show');
  t.eq([await t.shown('#rating-bar'), /mela/.test((await t.texts('#study-stage, #study-solution')).join(' '))], [true, true], 'turned, the word, and the person rates it');
});
for (const [form, a] of [['desk', ''], ['phone', 'app/']])
  page('sources: a Persian meaning, ' + form, at(a + 'dog', form), async t => {
    const G = '#study-stage [data-wd-gloss]';
    t.eq([await t.see(s => { const e = document.querySelector(s); return [e.lang, e.dir]; }, G), await t.texts(G + ' .seg-colour')], [['fa', 'rtl'], ['سگ']], form + ': the line runs right to left, the word asked in colour');
    t.eq([await t.shown('#btn-hint'), await t.sideways()], [false, 0], form + ': no Hint for what the line shows already');
  });

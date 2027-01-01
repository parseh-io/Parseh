// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT PARSEH CHOSE FOR A WORD IN ITS SENTENCE, ON A DEVICE (lib/glosspage.js, lib/vocab.js, lib/words.js): asked of the linked computer, said at once that it is
   asked, and nothing under it moves when the answer lands; with no computer nothing is offered.  Who is asked and what is kept: tests/test_choose_job.py. */
import { page } from '../stage.mjs';
import { nth, small } from '../../lib/words_answer.mjs';

const at = scene => ({scene: 'words-chose/' + scene, form: 'phone', open: true, refusals: [/timings\.json/]});
const CLOUD = '[data-wd-cloud]', WRAP = '.vocab-wrap', ASK = WRAP + ' .vr-pch', SHEET = '.m-dsheet';
const kept = async t => Object.values(await t.later('the jobs')).filter(j => Object.keys(j.args).length || j.result);
const list = async t => { await t.see(() => { ((window.ParsehVocabReader && ParsehVocabReader.panel) || ParsehPlayer.vocab.panel()).open(); }); await t.settle(); };
const under = (t, s) => t.see(s => Math.round(document.querySelector(s).getBoundingClientRect().top), s);

/* ---------------- the Words door's cloud */
const word = async t => {
  const w = await t.see(() => { const e = [...document.querySelectorAll('#study-stage [data-wd-sentence] .wd-w:not([data-wd-asked])')].at(-1); e.setAttribute('data-here', ''); return e.textContent.trim(); });
  await t.press('[data-here]');
  return w;
};
page('chose: a word, no computer', at('words, none'), async t => {
  await word(t);
  t.eq([await t.count(CLOUD), await t.count(CLOUD + ' .pchoice')], [1, 0], 'the cloud has the pack\'s answer alone');
});
page('chose: a word in its sentence', at('words, reads'), async t => {
  const h = t.holdAnswer(/POST \/words\/api\/chose/), w = await word(t);
  if (!h.seen) await t.settle();
  t.has(await t.text(CLOUD), 'Asking your computer', 'pressed, it says at once that the computer is asked');
  const UNDER = CLOUD + ' > :not(.pchoice)', y = await under(t, UNDER);
  await h.go();
  t.eq([(await t.text(CLOUD + ' [data-wd-chose] .pch-eq')).startsWith('[' + w), /, on study-pc|^read, on study-pc/.test(await t.text(CLOUD + ' .pch-how'))], [true, true], 'what the computer chose, and which computer said it');
  t.near(await under(t, UNDER), y, 1, 'what stands under it has not moved');
  t.eq([await small(t, CLOUD), await kept(t)], [[], []], 'every button is a finger\'s size, and nothing of the sentence is kept');
});

page('chose: the meaning the cloud gives already', at('words, reads'), async t => {
  await t.later('it chooses the meaning the cloud has');
  const w = await word(t);
  const said = await t.text(CLOUD);
  t.eq([await t.count(CLOUD + ' .pch'), said.split('a word').length - 1], [0, 1], `${w}: its meaning is said once`);
  t.has(said, 'study-pc chose the meaning below.', 'and that the computer chose it');
});

/* ---------------- the Vocabulary list, and the sheet of a phrase, in a book and in a video */
for (const what of ['book', 'video']) {
  page(`chose: the list, no computer, ${what}`, at(`${what}, none`), async t => {
    await list(t);
    t.eq([await t.count(WRAP + ' .vr') > 0, await t.count(ASK)], [true, 0], what + ': the list offers nothing a device cannot get done');
  });
  page(`chose: the list, ${what}`, at(`${what}, reads`), async t => {
    await list(t);
    t.eq([await t.count(ASK) > 0, await small(t, WRAP)], [true, []], what + ': each word can be asked about, with a finger');
    await t.press(WRAP + ' .vocab-test');
    t.eq(await small(t, WRAP), [], what + ', testing oneself: the same');
    await t.press(WRAP + ' .vocab-test');
    for (let i = 0; i < 12 && await t.count(ASK) && !await t.count(WRAP + ' .vr-pchoice .pch-eq'); i++) await t.press(await nth(t, ASK));
    t.has(await t.text(WRAP + ' .vr-pchoice .pch-eq'), /^\[.+\]/, what + ': pressed, it says what the computer chose');
    t.eq(await small(t, WRAP), [], what + ', answered: every button is a finger\'s size');
    await t.later('it accepts no more jobs');
    await t.reload();
    await list(t);
    t.eq(await t.count(ASK), 0, what + ': the computer accepts no more jobs: nothing is offered');
  });
  page(`chose: refused with the list open, ${what}`, at(`${what}, reads`), async t => {
    await list(t);
    await t.later('it accepts no more jobs');
    await t.press(await nth(t, ASK));
    t.has(await t.text(WRAP + ' .vr-pchnone'), 'study-pc does not accept jobs', what + ': it is said where it was pressed');
  });
  page(`chose: a phrase's sheet, ${what}`, at(`${what}, reads`), async t => {
    await t.see(what => {
      if (typeof setHover === 'function') setHover(true);
      const e = what === 'video' ? [...document.querySelectorAll('.seg .fa .w')].find(e => e.textContent.includes('است'))
        : [...document.querySelectorAll('[data-c]')].find(e => SRC[+e.dataset.c] && SRC[+e.dataset.c][1] && !SRC[+e.dataset.c][4]);
      e.setAttribute('data-here', '');
      e.scrollIntoView({block: 'center'});
    }, what);
    const h = t.holdAnswer(/POST .*(__choose|\/api\/choose)/);
    await t.press('[data-here]');
    if (await t.shown('#cloud .mkdict')) await t.press('#cloud .mkdict');
    t.has(await t.text(SHEET), 'Asking your computer', what + ': it says at once that the computer is asked');
    const UNDER = SHEET + ' .ddict', y = await under(t, UNDER);
    await h.go();
    t.eq([await t.count(SHEET + ' .pch') > 0, /, on study-pc|^read, on study-pc/.test(await t.text(SHEET + ' .pch-how'))], [true, true], what + ': what the computer chose, and which computer said it');
    t.near(await under(t, UNDER), y, 1, what + ': what stands under it has not moved');
    t.eq([await small(t, SHEET), await kept(t)], [[], []], what + ': every button is a finger\'s size, and nothing of the sentence is kept');
  });
}
page('chose: the vocabulary line, in either direction', at('words, reads'), async t => {
  for (const [voc, first, last, dir] of [['تماس گرفتن tamās gereftan to call', 'تماس', 'call', 'rtl'], ['casa kaza house', 'casa', 'house', 'ltr']]) {
    const x = await t.see(([voc, first, last, dir]) => {
      const b = ParsehChoice.block([{word: first, lemma: first, equivalent: last, voc, voc_shown: voc, alts: []}], {lang: 'fa', dir, copy: true, kind: 'video'});
      document.body.appendChild(b);
      const n = b.querySelector('.pch-voc code').firstChild, at = w => { const r = document.createRange(); r.setStart(n, n.data.indexOf(w)); r.setEnd(n, n.data.indexOf(w) + w.length); return r.getBoundingClientRect().left; };
      const out = [at(first), at(last)];
      b.remove();
      return out;
    }, [voc, first, last, dir]);
    t.ok(x[0] < x[1], `a ${dir} word's line puts the word first`, x);
  }
});

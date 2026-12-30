// SPDX-License-Identifier: GPL-3.0-or-later
/* THE VERDICT BEFORE THE WRITING (lib/words.js finish(), a0.8.8): a right answer is said right at once; the day it comes
   back, and Next, wait for the server, whose answer the test holds back or loses.  The other verdicts: words-study.mjs. */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words/' + scene, form, open: true});
const FIELD = '#study-stage .ex-typed-input', RESULT = '#study-result', LINE = '[data-wd-unsaved]', AGAIN = '[data-wd-save-again]';
const SAVE = /POST \/words\/api\/answer/;
const seq = t => t.see(() => ParsehWords.study.seq());
const said = async t => (await t.text(RESULT)).trim();
const cane = async t => (await t.get('/words/api/word?code=it&gloss=en&key=cane')).units[0].answers;
const button = (t, id) => t.see(i => { const b = document.getElementById(i); return b.getClientRects().length ? (b.disabled ? 'off' : 'on') : 'not there'; }, id);
const right = async t => { await t.fill(FIELD, 'cane'); await t.press('#btn-check'); };

for (const form of ['desk', 'phone']) {
  page('study: right, while the answer is written, ' + form, at(form === 'phone' ? 'app/typed blank' : 'typed blank', form), async t => {
    const before = await cane(t), save = t.holdAnswer(SAVE), n = await seq(t);
    await right(t);
    t.eq([save.seen, await said(t)], [1, 'Right.'], form + ': the answer is said right before the server has answered');
    t.eq([await button(t, 'btn-next'), await button(t, 'btn-skip'), await button(t, 'btn-check')], ['off', 'off', 'not there'], form + ': Next and Skip are off until then, and Check is gone');
    t.ok(await t.see(() => +getComputedStyle(document.querySelector('#btn-next')).opacity < 1), form + ': Next looks off');
    await t.key('Enter');
    await t.move(5000);
    t.eq([await seq(t), await said(t)], [n, 'Right.'], form + ': five seconds later, and Enter pressed, the same card says the same');
    await save.go();
    t.has(await said(t), /^Right\. (Hard|Good|Easy) — back in \d+\w+\.$/, form + ': the day it comes back is added when the server has answered');
    t.eq([await button(t, 'btn-next'), await button(t, 'btn-skip')], ['on', 'on'], form + ': and Next and Skip are on');
    t.eq(await cane(t), before + 1, form + ': the answer is written once');
    if (form === 'desk') t.eq(await t.see(() => document.activeElement.id), 'btn-next', 'the keyboard is on Next, for Enter');
    await t.press('#btn-next');
    t.ok(await seq(t) > n, form + ': Next goes on');
  });
  page('study: right, and not saved, ' + form, at(form === 'phone' ? 'app/typed blank' : 'typed blank', form), async t => {
    const before = await cane(t), save = t.holdAnswer(SAVE, {lose: 'before'}), n = await seq(t);
    await right(t);
    t.eq(await said(t), 'Right.', form + ': an answer not saved is still said right');
    t.has(await t.text(LINE), /This answer is not saved: Parseh did not answer\. Skip leaves the word as it was\./, form + ': the card says that it is not saved');
    t.eq([await button(t, 'btn-next'), await button(t, 'btn-skip')], ['off', 'on'], form + ': Next stays off, Skip is on');
    const b = await t.box(AGAIN), bar = await t.box('.dk-answerbar');
    if (form === 'phone') t.ok(b.top > 0 && b.bottom <= bar.top, 'phone: Save again stands above the answer bar', [b, bar]);
    if (form === 'phone') t.ok(b.h >= 44, 'phone: Save again is as tall as a finger needs', b);
    await t.press(AGAIN);
    t.eq([await t.count(LINE), save.seen, await seq(t)], [1, 2, n], form + ': Save again asks again; not saved again, it says so again, once');
    await save.go();
    await t.press(AGAIN);
    t.eq(await t.count(LINE), 0, form + ': saved at last, the line is gone');
    t.has(await said(t), /^Right\. (Hard|Good|Easy) — back in \d+\w+\.$/, form + ': and the day it comes back is said');
    t.eq([await button(t, 'btn-next'), await cane(t)], ['on', before + 1], form + ': Next is on, the answer written once');
  });
}
page('study: right, and a computer that says nothing', at('typed blank'), async t => {
  t.holdAnswer(SAVE);
  await right(t);
  await t.move(15000);
  t.eq(await t.count(LINE), 0, 'fifteen seconds of silence: still waited for');
  await t.move(6000);
  t.has(await t.text(LINE), 'Parseh did not answer', 'twenty seconds of silence: said not saved, not waited for for ever');
  const n = await seq(t);
  await t.press('#btn-skip');
  t.ok(await seq(t) > n, 'Skip goes on without it');
  t.eq(await t.count(LINE), 0, 'and the line goes with its card');
});
page('study: right, and refused', {...at('typed blank'), refusals: [/\/words\/api\/answer/]}, async t => {
  const save = t.holdAnswer(SAVE, {lose: 'after'}), before = await cane(t), n = await seq(t);
  await right(t);
  t.eq([await cane(t), await t.count(LINE)], [before + 1, 1], 'an answer written whose reply is lost: said not saved, as far as the page knows');
  await save.go();
  await t.press(AGAIN);
  t.eq([await cane(t), await seq(t) > n], [before + 1, true], 'Save again: it is not counted twice, and the next exercise comes');
});
page('study: right, and the ⓘ open meanwhile', at('typed blank'), async t => {
  const save = t.holdAnswer(SAVE);
  await right(t);
  await t.press('#btn-origin');
  await save.go();
  t.ok(await t.see(() => !!document.activeElement.closest('.wd-sheet')), 'the sheet opened while the answer is written keeps the keyboard');
});

/* A LANGUAGE THAT HAS ONLY WORDS (serve.py hub_counts, lib/parseh.js langApply): chosen once, it stays chosen. */
const KEPT = t => t.see(() => localStorage.getItem('parseh_lang'));
page('hub: a language with only words is kept', {scene: 'words/hub', form: 'desk', open: false}, async t => {
  await t.open('/words/?all');
  await t.press('.wd-langs a[data-pick=it]');
  const counts = t.holdAnswer(/GET \/__hub\/counts/);
  await t.open('/');
  await counts.go();
  t.eq([await t.count('.hub-browser .parseh-langs .chip.on[data-pick=it]'), await KEPT(t)], [1, 'it'], 'the late counts bring its chip, lit, and leave the choice alone');
  await t.press('.hub-browser a.door[href="/words/"]');
  t.eq(await t.see(() => location.pathname), '/words/it-en/', 'Words opens the pair chosen, not the list');
});
page('hub: a page with nothing in the language leaves the choice', {scene: 'words/hub', form: 'desk', open: true}, async t => {
  await t.see(() => localStorage.setItem('parseh_lang', 'it'));
  for (const path of ['/m/books/', '/studio/', '/exercises/']) {
    await t.open(path);
    t.eq([await t.count('.parseh-langs .chip.on[data-pick=all]') > 0, await KEPT(t)], [true, 'it'], path + ' shows all, and Italian stays chosen');
  }
  await t.see(() => localStorage.setItem('parseh_lang', 'zz'));
  await t.open('/m/books/');
  t.eq(await KEPT(t), 'all', 'a code that is no language of Parseh is put right');
});

/* THE PLACE KEPT FOR THE COMPUTER'S ANSWER (lib/glosspage.js wait), in the sheet of a video on another device. */
page('choice: nothing moves in a video\'s sheet when the answer lands', {scene: 'words-chose/video, reads', form: 'phone', open: true, refusals: [/timings\.json/]}, async t => {
  await t.see(() => {
    if (typeof setHover === 'function') setHover(true);
    const e = [...document.querySelectorAll('.seg .fa .w')].find(e => e.textContent.includes('است'));
    e.setAttribute('data-here', '');
    e.scrollIntoView({block: 'center'});
  });
  const h = t.holdAnswer(/POST .*\/api\/choose/), under = () => t.see(() => document.querySelector('.m-dsheet .ddict').getBoundingClientRect().top);
  await t.press('[data-here]');
  if (await t.shown('#cloud .mkdict')) await t.press('#cloud .mkdict');
  const y = await under();
  await h.go();
  t.eq(await t.count('.m-dsheet .pch') > 0, true, 'what the computer chose is there');
  t.near(await under(), y, 1, 'and what stands under it has not moved');
});

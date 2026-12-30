// SPDX-License-Identifier: GPL-3.0-or-later
/* A WORD LEARNT: from the hub to the answer and back, and what is kept when the server is ended with no warning. */
import { journey } from '../journey.mjs';

const IT = '/words/api/state?code=it&gloss=en';
journey('words: from the hub to an answer, and back', {install: {harness: 'tests/words_harness.py', build: ['build', '{tree}'], args: ['serve', '{tree}', '{port}'], ready: '/__activity'}}, async t => {
  const p = t.page, at = path => t.until('the page ' + path, () => p.evaluate(path => location.pathname === path && document.readyState === 'complete', path));
  await p.goto(t.base + '/');
  await p.evaluate(() => localStorage.setItem('parseh_lang', 'it'));
  await p.click('.hub-browser a.door[href="/words/"]');
  await at('/words/it-en/');
  t.eq((await t.get(IT)).counts.due, 0, 'nothing is due before the first word');
  await t.post('/words/api/settings', {code: 'it', gloss: 'en', changes: {cards: 'flip'}});
  await t.post('/words/api/add-confirm', {code: 'it', gloss: 'en', word: 'mela', meaning: 'apple'});
  await p.click('[data-study]');
  await at('/words/it-en/study');
  await p.click('#btn-show');                                    // the word added by hand comes first, a flip card
  await p.click('#rating-bar [data-rating="good"]');
  await t.until('the answer taken by the server', async () => (await t.get(IT)).counts.learning > 0);
  const kept = (await t.get(IT)).counts;
  await t.srv.restart({signal: 'SIGKILL'});
  t.eq((await t.get(IT)).counts, kept, 'the server killed right after the answer: the answer is kept');
  await p.goto(t.base + '/');
  await p.waitForSelector('.hub-browser a.door[href="/words/"] .tag');
  t.eq(await p.textContent('.hub-browser a.door[href="/words/"] .tag'), `${kept.due} due`, 'the hub counts what the door counts');
});

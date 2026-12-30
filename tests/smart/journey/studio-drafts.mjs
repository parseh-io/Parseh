// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT IS HALF WRITTEN WHEN ANDROID ENDS PARSEH: a document in the app's editor and an exercise in a deck's form.
   A page test cannot see it: its server is never ended, and what is kept has to come back from the disk of a new one. */
import { journey } from '../journey.mjs';

const DECK = 'english/everyday-english', FORM = 'exercise:' + DECK + ':new';
const field = () => (document.querySelector('.exa-sheet.dk-in .ex-form-list textarea') || {}).value;
journey('studio: the system ends Parseh with a document and an exercise half written', {install: 'app', form: 'phone'}, async t => {
  const {dev} = t, p = () => dev.page;
  const drafts = async key => ((await t.get('/__drafts')).drafts || []).filter(d => d.key.includes(key)).length;
  const one = async key => ((await t.get('/__drafts/' + encodeURIComponent(key))).draft || {value: {}}).value;
  const doc = (await t.post('/studio/api/docs', {markdown: '---\ntitle: Half written\ntarget: it\n---\n\nFirst line.\n'})).meta.id;
  await p().goto(t.base + `/studio/doc/${doc}/edit`);
  // (its text is read-only until the page holds the document's lease: lib/syncpage.js)
  await t.until('the editor, and its text can be written in', () => p().evaluate(() => !!window.__appEdit && !document.querySelector('#src').readOnly));
  await p().evaluate(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await p().keyboard.insertText('Kept as a draft.');
  await t.until('the document\'s draft on the server', async () => await drafts(doc) > 0);
  await dev.killBySystem();
  await t.until('the editor again', () => p().evaluate(() => !!window.__appEdit));
  await t.until('the text back', () => p().evaluate(() => /Kept as a draft\./.test(document.querySelector('#src').value))).catch(() => {});
  t.has(await p().evaluate(() => document.querySelector('#src').value), /First line\.[\s\S]*Kept as a draft\./, 'after a kill: what was written and not saved is back in the editor');

  await p().goto(t.base + `/exercises/deck/${DECK}/`);
  await t.until('the deck', () => p().evaluate(() => !!document.querySelector('#ad-rows > li')));
  await p().tap('#ad-add');
  await p().tap('.exa-tile[data-type="match-translations"]');
  await t.until('the form', () => p().evaluate(field).then(v => v !== undefined));
  await p().fill('.exa-sheet.dk-in .ex-form-list textarea', 'house');
  await t.until('the exercise\'s draft on the server', async () => /house/.test((await one(FORM)).source || ''));
  await dev.killBySystem();
  await t.until('the form again', () => p().evaluate(field).then(v => v !== undefined)).catch(() => {});
  t.eq(await p().evaluate(field), 'house', 'after a kill: the form opens again by itself, as it was');
});

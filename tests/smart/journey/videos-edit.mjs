// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT IS HALF WRITTEN WHEN ANDROID ENDS PARSEH, in a video and in a book: a meaning being typed, a chatbot's answer half pasted.  A page test cannot see it: its server is never
   ended, and the sheet has to come back from what is on the disk of a new one. */
import { journey } from '../journey.mjs';

const SHEET = '.am-llmsheet.dk-in', FIELD = SHEET + ' textarea';
journey('videos: the system ends Parseh with an answer half pasted, in a video and in a book', {install: 'app', form: 'phone'}, async t => {
  const {dev} = t, sees = (what, fn, a) => t.until(what, () => dev.page.evaluate(fn, a));
  const kept = async path => { const d = ((await t.get('/__drafts/' + encodeURIComponent('llm:chunk:' + path))).draft || {}).value; return d ? d.answer || '' : null; };
  for (const [name, path, unit] of [['a video', '/youtube/v/street-market-a1b2c3/', '#segs .seg[data-i="1"] .w >> nth=0'], ['a book', dev.seeded.readers.en, 'main .sub[data-s="1"] [data-c] >> nth=0']]) {
    const now = () => dev.page.evaluate(([S, F]) => { const f = document.querySelector(F); return {editing: document.documentElement.classList.contains('am-on'), sheet: !!document.querySelector(S), answer: f && f.value, stretch: (document.querySelector(S + ' h2') || {}).textContent}; }, [SHEET, FIELD]);
    await t.open(path);
    await t.press('#am-edit');
    await t.press('.dk-band button:has-text("⋯")');
    await t.press('.am-bandmore button:has-text("Gloss a stretch")');
    await sees('a stretch can be marked', () => !!document.querySelector('.dk-pickbar'));
    await t.press(unit);
    await t.press('.dk-pickbar button:has-text("Next")');
    await t.press(SHEET + ' button:has-text("Copy the prompt")');
    await sees('the prompt is made', () => !!ParsehAppMedia.state.prompt);
    await dev.page.fill(FIELD, 'HALF AN ANSWER');
    await t.until('what was pasted is on the server', async () => await kept(path) === 'HALF AN ANSWER');
    const was = await now();
    t.ok(was.editing && was.sheet && was.stretch, name + ': its sheet, before', was);
    await dev.killBySystem();
    await sees('the sheet is back', F => !!document.querySelector(F) && !!document.querySelector(F).value, FIELD).catch(() => {});
    t.eq(await now(), was, name + ': after a kill: being edited, its sheet open on the same stretch, the answer as it was pasted');
    await t.press(SHEET + ' .dk-x');
    await t.until('thrown away on the server', async () => !await kept(path)).catch(() => {});
    t.eq(await kept(path) || '', '', name + ': closed: the answer is thrown away');
  }
});
journey('videos: the system ends Parseh with a meaning half typed, in a video and in a book', {install: 'app', form: 'phone'}, async t => {
  const {dev} = t, SHEET = '.am-chunk.dk-in', FIELD = SHEET + ' [data-k=en]';
  for (const [name, path, unit] of [['a video', '/youtube/v/street-market-a1b2c3/', '#segs .seg[data-i="1"] .w >> nth=0'], ['a book', dev.seeded.readers.en, 'main .sub[data-s="1"] [data-c] >> nth=0']]) {
    const kept = async () => JSON.stringify(((await t.get('/__drafts/' + encodeURIComponent('chunk:' + path))).draft || {}).value || ''), now = () => dev.page.evaluate(F => ({editing: document.documentElement.classList.contains('am-on'), typed: (document.querySelector(F) || {}).value}), FIELD);
    await t.open(path); await t.press('#am-edit'); await t.press(unit); await t.press('.dk-pencil'); await dev.page.fill(FIELD, 'HALF A MEANING');
    await t.until('what was typed is on the server', async () => (await kept()).includes('HALF A MEANING'));
    await dev.killBySystem();
    await t.until('the sheet is back', () => dev.page.evaluate(F => !!document.querySelector(F), FIELD)).catch(() => {});
    t.eq(await now(), {editing: true, typed: 'HALF A MEANING'}, name + ': after a kill: being edited, its sheet open, as it was typed');
    await t.press(SHEET + ' .dk-x'); await t.until('thrown away on the server', async () => !(await kept()).includes('HALF')).catch(() => {}); t.lacks('kept: ' + await kept(), 'HALF', name + ': closed: it is thrown away');
  }
});

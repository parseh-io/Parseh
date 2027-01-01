// SPDX-License-Identifier: GPL-3.0-or-later
/* THE READING HELP REACHES A READER, in a book and in a video (scenes/core-sources.py): what the panel draws over a chunk nobody glossed; the
   sources beside the fields of the gloss editor, what a button in them puts where, and that nothing is written by it; and a note, said before it is clicked. */
import { page } from '../stage.mjs';
import { flip, gear, said, shut } from '../scenes/reader-hands.mjs';

// what these two have none of: the book no recording, the video no film
const refusals = [/\/timings\.json$/, /film\/wave$/];
const READERS = [
  {what: 'the book', scene: 'core/sources, book', cloud: async t => { await t.press('.pass.p2 .row:not(:has(.voc)) .fa'); },
   editor: (t, row) => pen(t, row), row: '.pass.p2 .row:not(:has(.voc))', door: '#chsrc', body: '#chsrcbody', field: '#chen', voc: '#chvoc',
   parts: {sheet: '#chbox', side: '#chside', main: '#chbox .chmain'}, notes: '/books/persian/mini-fa/notes', gap: '.gap', kind: 'sub'},
  {what: 'the video', scene: 'core/sources, video', cloud: t => over(t, '#segs .seg[data-i="1"] .w[data-j="0"]'),
   editor: async (t, w) => { await over(t, w); await t.press('#cloud .mkedit'); }, row: '#segs .seg[data-i="1"] .w[data-j="0"]', door: '#cloud .esrc', body: '#cloud .esrcbody', field: "#cloud .ef[data-f='en']", voc: "#cloud .ef[data-f='voc']",
   parts: {sheet: '#cloud', side: '#cloud .eside', main: '#cloud .emain'}, notes: '/youtube/v/fA6bK2mQ8sT/notes', gap: '#segs .gap', kind: 'cap'}];
const over = async (t, sel) => { await t.bring(sel); await t.settle(); const {x, y} = await t.at(sel); await t.page.mouse.move(x, y); await t.settle(); };
const pen = async (t, row) => { await over(t, row); await t.press('#chpen'); };
const on = async t => { if (!await t.see(() => document.querySelector('#dictmode').classList.contains('on'))) await t.press('#dictmode'); };
const rects = (t, parts) => t.see(p => { const out = {vw: document.documentElement.clientWidth, vh: document.documentElement.clientHeight};
  for (const [k, s] of Object.entries(p)) { const r = document.querySelector(s)?.getBoundingClientRect(); out[k] = r && r.width && r.height ? {l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width} : null; } return out; }, parts);
const value = (t, sel) => t.see(s => document.querySelector(s).value, sel);
const saves = t => t.wrote(/__edit\/chunk|\/youtube\/api\/edit/).length;

for (const R of READERS) {
  page(`${R.what}: the help over a chunk nobody glossed`, {scene: R.scene, form: 'desk', open: true, refusals}, async t => {
    t.ok(await t.shown('#dictmode'), 'the switch is there');
    await on(t);
    await R.cloud(t);
    const got = await t.see(() => { const c = document.querySelector('#cloud'), st = s => { const e = c.querySelector(s); if (!e) return null; const g = getComputedStyle(e); return [g.borderTopStyle, parseFloat(g.borderTopWidth) >= 1.5]; };
      return {blocks: [...(c.querySelector('.dict')?.children || [])].map(e => e.className.split(' ')[0]), mt: st('.dmt'), pairs: st('.dpairs'), ask: c.querySelectorAll('.mtgo').length,
        out: c.querySelector('.mtout')?.innerText.trim(), here: c.querySelector('.mthere')?.textContent.trim(), said: c.querySelector('.ddict')?.innerText || ''}; });
    t.eq(got.blocks.filter(b => /^(ddict|dmt|dpairs)$/.test(b)), ['ddict', 'dmt', 'dpairs'], 'the dictionary, then the machine\'s reading, then the sentences somebody translated');
    t.has(got.said, R.what === 'the book' ? 'Iran' : 'hello', "the dictionary's own words");
    t.eq([got.mt, got.pairs], [['solid', true], ['solid', true]], 'each ruled off from the one before with a solid line');
    t.eq(got.ask, 0, 'the reading is there, no button asks for it');
    t.has(got.out || '', R.what === 'the book' ? 'Nowhere in the world' : 'how much is an apple', 'the whole sentence is read');
    t.has(got.here || '', R.what === 'the book' ? 'Iran' : /hello/i, "and the chunk's words are marked in it");
  });

  page(`${R.what}: the sources beside the fields`, {scene: R.scene, form: 'desk', open: true, refusals}, async t => {
    await on(t);
    await R.editor(t, R.row);
    const isOn = await t.see(d => document.querySelector(d).classList.contains('on'), R.door);
    if (isOn) await t.press(R.door);
    const shut = await rects(t, {sheet: R.parts.sheet}), was = await value(t, R.field);
    await t.press(R.door);
    const g = await rects(t, R.parts);
    t.ok(g.side && g.main && g.side.r <= g.main.l + 1, 'they open to the left of the fields', g);
    t.ok(g.sheet.w > shut.sheet.w + 40, 'the window grows to hold them', [shut.sheet.w, g.sheet.w]);
    t.ok(g.sheet.l >= -1 && g.sheet.t >= -1 && g.sheet.r <= g.vw + 1 && g.sheet.b <= g.vh + 1, 'and is wholly on the screen', g);
    const heads = await t.see(b => [...document.querySelectorAll(b + ' h4')].map(e => e.textContent.toLowerCase()), R.body);
    if (heads.length > 4) t.has(heads.shift(), 'what parseh chose', 'first, in a video, what Parseh chose in this caption');
    t.eq(heads.map(h => ['dictionary', 'machine', 'translated', 'chatbot'].find(w => h.includes(w))), ['dictionary', 'machine', 'translated', 'chatbot'], 'the four sources, in the order of the panel');
    const label = await t.see(b => { const e = [...document.querySelectorAll(b + ' .sput button')].find(x => /meaning/i.test(x.textContent)); if (e) e.id = 'the-meaning'; return e && e.textContent; }, R.body);
    t.ok(label, 'a button offers to fill the meaning');
    await t.press('#the-meaning');
    const now = await value(t, R.field);
    t.ok(now && now !== was, 'pressed, the meaning is filled', [was, now]);
    t.eq(saves(t), 0, 'and nothing is written: it is in the box, unsaved');
    await t.resize(390, 844);
    const n = await rects(t, R.parts);
    t.ok(n.side && n.main && n.side.t >= n.main.b - 1, 'on a narrow window the sources stand below the fields', n);
  });

  page(`${R.what}: a note says what it is before it is clicked`, {scene: R.scene, form: 'desk', open: true, refusals}, async t => {
    const at = await t.see(s => [...document.querySelectorAll(s)].find(e => e.dataset.at)?.dataset.at, R.gap);
    const j = await t.post(R.notes + '/api/marks', {side: 'before', kind: R.kind, at, target: 'fa'}), id = (j.json || j).note?.id;
    t.ok(id, 'a note is written into the seam', j);
    await t.reload();
    await over(t, R.gap + ' .mark');
    await t.move(600);
    const card = await t.see(() => { const p = document.querySelector('#ntpeek'); return p && {shown: !p.hidden && getComputedStyle(p).display !== 'none', text: p.textContent, tags: [...new Set([...p.querySelectorAll('*')].map(e => e.tagName))]}; });
    t.ok(card && card.shown, 'the pointer over its mark brings the card up', card);
    t.has(card ? card.text : '', 'Written by hand', 'with the text of the note');
    t.eq((card ? card.tags : ['no card']).filter(x => x !== 'DIV'), [], 'and nothing a note could have smuggled in');
    await t.page.mouse.move(4, 796);
    await t.settle();
    t.ok(!await t.shown('#ntpeek'), 'the pointer gone, the card goes');
    await t.press(R.gap + ' .mark');
    const read = await t.see(() => [!document.querySelector('#ntbox').hidden, document.querySelector('#ntframe').contentDocument.body.innerText]);
    t.eq(read[0], true, 'a click on the mark opens the note');
    t.has(read[1], 'Written by hand', 'and it is that note');
  });
}

page('the book: a verb found goes in as a verb', {scene: 'core/sources, book', form: 'desk', open: true, refusals}, async t => {
  await on(t);
  const row = await t.see(() => { const e = [...document.querySelectorAll('.pass.p2 .row')].find(r => /رس/.test(r.querySelector('.fa').textContent.replace(/[\u064b-\u0652]/g, '').replace(/گوشم /, '')) && /گ/.test(r.textContent)); if (e) e.id = 'the-row'; return !!e; });
  t.ok(row, 'the chunk with the verb is on the page');
  await pen(t, '#the-row');
  if (!await t.see(() => document.querySelector('#chsrc').classList.contains('on'))) await t.press('#chsrc');
  await t.fill('#chvoc', '');
  t.ok(await t.see(() => { const b = [...document.querySelectorAll('#chsrcbody .sput button')].find(e => e.textContent.includes('\\vb')); if (b) b.id = 'the-verb'; return !!b; }), 'its sources offer the verb');
  await t.press('#the-verb');
  t.has(await value(t, '#chvoc'), /^\\vb\{رسیدن\}/, 'pressed: the verb, with its stems, is in the vocabulary');
  t.eq(saves(t), 0, 'unsaved');
});

page('the video: a verb found goes in on its word', {scene: 'core/sources, video', form: 'desk', open: true, refusals}, async t => {
  await on(t);
  await over(t, '#segs .seg[data-i="3"] .w[data-j="0"]');
  await t.press('#cloud .mkedit');
  if (!await t.see(() => document.querySelector('#cloud .esrc').classList.contains('on'))) await t.press('#cloud .esrc');
  await t.fill("#cloud .ef[data-f='voc']", '');
  t.ok(await t.see(() => { const b = [...document.querySelectorAll('#cloud .esrcbody .sput button')].find(e => /^add this verb/.test(e.title || '')); if (b) b.id = 'the-verb'; return !!b; }), 'its sources offer the verb');
  await t.press('#the-verb');
  t.has(await value(t, "#cloud .ef[data-f='voc']"), /^\\vb\{خواستن\}.*می\u200cخواهم/, 'pressed: the verb, and the word of the line that is a form of it, are in the vocabulary');
  t.eq(saves(t), 0, 'unsaved');
});

page('the reading help: the synonyms already here', {scene: 'core/synonyms installed', form: 'desk', open: true}, async t => {
  const row = await t.text('[data-row="synonyms:"]');
  for (const w of ['Installed', 'Rebuild', 'Remove']) t.has(row, w, `their row says and offers: ${w}`);
});

/* WHAT THE SWITCH LOOKS IN, SAID TRULY (Parseh.lookIn, a0.8.11): the button, the row, its help and the theme's line, in a book and in a video */
const TRUE_WORDS = [
  [['dictionary', 'sentences', 'translator'], 'dictionary', 'Look words up in a dictionary', 'its words are looked up in the dictionary installed for this language, a sentence somebody translated is shown and the translator reads its line.', 'dictionary'],
  [[], 'written entries', 'Look words up in the written entries', 'its words are looked up in the written entries (AI model) for this language. No dictionary is installed for this language.', 'written entries'],
  [['sentences'], 'written entries', 'Look words up in the written entries', 'written entries (AI model) for this language and a sentence somebody translated is shown. No dictionary', 'written entries, translated sentences'],
  [['translator'], 'written entries', 'Look words up in the written entries', 'written entries (AI model) for this language and the translator reads its line. No dictionary', 'written entries, translator']];
for (const R of READERS) for (const form of ['desk', 'phone'])
  page(`${R.what}: the switch names what it looks in, ${form}`, {scene: R.scene, form, open: true, refusals}, async t => {
    const id = R.what === 'the book' ? 'dictmode' : 'dict', line = async () => (await t.see(() => { const r = document.querySelector('.pg-irow[data-pg-index="looking"]'); return r && r.textContent; })) || '';
    for (const [kept, button, label, help, on] of TRUE_WORDS) {
      const have = await t.later('installed: ' + (kept.join(', ') || 'nothing'));
      t.eq(have, [kept.includes('dictionary'), kept.includes('sentences')], 'here are: ' + (kept.join(', ') || 'nothing'));
      await t.reload();
      t.eq(await t.see(() => document.querySelector('#dictmode').textContent), button, 'the button');
      await gear(t);
      if (form === 'phone') t.has(await line(), button + ' off', 'the theme says what is off');
      await gear(t, 'looking');
      const row = await said(t, id);
      t.eq(row.name, label, 'the row');
      t.has(row.help, help, 'and its help');
      await flip(t, id);
      if (form === 'phone') { await t.press('.pg-panel .pg-back'); t.has(await line(), on, 'the theme says what it is used for'); t.lacks(await line(), ' off', 'and not that it is off'); }
      await flip(t, id);          // off again, as the next one finds it
      await shut(t);
    }
  });
page('the switch with one thing alone', {scene: 'core/sources, book', form: 'desk', open: true, refusals}, async t => {
  const of = h => t.see(h => { const w = Parseh.lookIn(h); return [w.name, w.label, w.help('chunk'), w.state(true), w.state(false), w.title()]; }, h);
  t.eq(await of({pairs: true}), ['translated sentences', 'Show translated sentences', 'Where a chunk has not been glossed, click or tap it: a sentence somebody translated is shown. No dictionary is installed for this language.',
    'translated sentences', 'translated sentences off', 'show a sentence somebody translated — where nothing is glossed'], 'sentences alone (a language, or a language of the glosses, with no written entries)');
  t.eq(await of({mt: true}), ['translator', 'Translate the line', 'Where a chunk has not been glossed, click or tap it: the translator reads its line. No dictionary is installed for this language.',
    'translator', 'translator off', 'translate the line — where nothing is glossed'], 'a translator alone');
});

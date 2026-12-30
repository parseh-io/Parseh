// SPDX-License-Identifier: GPL-3.0-or-later
/* REVIEW LATER WITH WHAT ANOTHER APP SENT IT (docs/later-exchange.md): a group for the sender, its rows, Import…, a file shared
   into the app; and what a device hears when a computer has done its job.  What a file may hold: fn/app-later.py. */
import { page } from '../stage.mjs';

const TEXTS = ['لبخند زدن', 'کتاب‌فروشی', 'دیروز به بازار رفتیم.', 'in bocca al lupo', 'la biblioteca'], KIND = 'application/vnd.parseh.later+json';
const flat = s => (s || '').replace(/\s+/g, ' ').trim(), many = t => t.count('.lp-body li.lr'), b64 = s => btoa(String.fromCharCode(...new TextEncoder().encode(s)));
/* what is drawn of the sender's group */
const group = (t, sender = 'Example Reader') => t.see(sender => { const g = [...document.querySelectorAll('.lp-gh-out')].find(h => h.querySelector('.lp-gname').textContent === sender), n = g.querySelector('.lp-gname'), of = s => (g.querySelector(s) || {}).textContent;
  return {name: n.textContent, link: n.getAttribute('href'), from: of('.lp-gfrom'), meta: of('.lp-gm'), rows: [...g.closest('.lp-group').querySelectorAll('li.lr')].map(li => { const w = li.querySelector('.lr-text'), o = li.querySelector('a.lr-out');
    return {text: w.textContent, lang: w.lang + ' ' + w.dir, place: (li.querySelector('.lr-place') || {}).textContent || '', here: li.querySelectorAll('.lr-go, .lr-card').length, out: o && [o.textContent, o.getAttribute('href')]}; }),
    runs: [...document.querySelectorAll('a[href]')].filter(a => /^\s*(javascript|data|vbscript):/i.test(a.getAttribute('href'))).length}; }, sender);
const mark = (t, words) => t.see(w => { for (const e of document.querySelectorAll('[data-row]')) delete e.dataset.row; [...document.querySelectorAll('li.lr')].find(l => l.querySelector('.lr-text').textContent === w).dataset.row = ''; }, words), ROW = '[data-row] ';
/* a tap on the gloss: the sentence, and its translation under it */
const sentence = async (t, words) => { await mark(t, words); await t.press(ROW + '.lr-gl'); return t.see(() => { const [s, e] = ['.lr-sentence', '.lr-sentence-en'].map(q => document.querySelector('[data-row] ' + q)); return [s && s.textContent, e && e.getClientRects().length > 0 && e.textContent, !!(s && e && s.compareDocumentPosition(e) & 4)]; }); };

page('later: an empty list can be filled from a file', {scene: 'later/nothing', form: 'desk', open: true}, async t => {
  t.eq([await t.shown('.lp-empty'), await t.shown('.lp-import'), await t.shown('.lp-test')], [true, true, false], 'Import… is there, and nothing to test');
});
page('later: what another app sent', {scene: 'later/from another app', form: 'desk', open: true, allow: ['clipboard-read', 'clipboard-write']}, async t => {
  const g = await group(t);
  t.eq([g.name, g.link, g.from, g.meta], ['Example Reader', 'https://example.org/reader', 'from another app', 'Persian · 5 chunks'], 'one group for the sender: its name, its own link, what it is, how many');
  t.eq(g.rows.map(r => [r.text, r.lang]), TEXTS.map((x, i) => [x, i < 3 ? 'fa rtl' : 'it ltr']), 'the rows as they were sent, each in its language and direction');
  t.eq(g.rows.map(r => r.place), ["Tuesday's conversation", "Tuesday's conversation", '', 'Italian idioms', ''], 'the sender’s own group where a book’s flag has its chapter'); t.eq(g.rows.map(r => r.here), [0, 0, 0, 0, 0], 'no ▶ and no card: it has no place in Parseh');
  t.eq([g.rows.map(r => r.out), g.runs], [[null, ['Open in Example Reader', 'https://example.org/reader/item/119'], null, null, null], 0], 'only a web address can be opened: not another app’s, and never a script');
  t.has(flat(await t.text('.lp-status')), '6 chunks in 2 books and videos', 'counted with the rest');
  t.eq(await sentence(t, TEXTS[0]), ['وقتی دیدمش لبخند زد.', 'When I saw her, she smiled.', true], 'a tap on the gloss: its sentence, and the translation under it'); t.eq((await sentence(t, 'wound the clock'))[1], 'ساعت را کوک کرد.', 'a book’s flag has its own'); t.eq(await t.count(ROW + '.lr-go'), 1, 'and keeps its ▶');
  await t.press('.lp-copy'); await t.press('.lp-fmt:nth-child(2)'); const line = (await t.see(() => navigator.clipboard.readText())).split('\n').find(l => l.startsWith(TEXTS[0])).split('\t');
  t.eq([line.length, line[7], line[10], line[11]], [12, 'Example Reader', 'When I saw her, she smiled.', "Tuesday's conversation"], 'copied as a table: who sent it, the translation and the group have their columns');
  await t.press('.lp-test'); await mark(t, TEXTS[3]); await t.press(ROW + '.lr-hit'); await mark(t, TEXTS[3]); await t.press(ROW + '.lr-know'); t.eq(await many(t), 5, 'Test myself, "I know it": off the list'); await t.press('.ls-undo'); t.eq(await many(t), 6, 'Undo puts it back');
  await t.press('.lp-test'); await mark(t, TEXTS[4]); await t.press(ROW + '.lr-x'); await t.move(1000); const gone = async () => (await t.get('/__later?all=1&tomb=1')).items.filter(e => e.gone && e.kind === 'outside').map(e => e.ref); t.eq([await many(t), await gone()], [5, ['@org.example.reader']], '✕ takes it off, here and for the other devices'); await t.press('.ls-undo'); await t.move(3000); t.eq([await many(t), await gone()], [6, []], 'and it comes back the same way');
});
page('later: Import… and a file dropped on the list', {scene: 'later/from another app', form: 'desk', open: true, refusals: [/later\/receive/]}, async t => {
  const said = () => t.texts('.lp-imported li'), F = t.notes.files, bytes = s => Buffer.from(s);
  const asked = []; t.page.once('filechooser', c => asked.push(c)); await t.press('.lp-import'); const [c] = asked; t.eq(c.isMultiple(), true, 'several files at once'); await c.setFiles([['other-sender', 'one.parseh-later.json'], ['refused-version-2', 'two.parseh-later.json']].map(([k, name]) => ({name, mimeType: KIND, buffer: bytes(F[k])}))); await t.settle();
  t.eq(await said(), ['one.parseh-later.json: 1 added from Example Notes', 'two.parseh-later.json: made for a newer Parseh (version 2); this one reads version 1'], 'for each, what became of it'); t.eq([await many(t), (await group(t, 'Example Notes')).rows.length], [7, 1], 'the new sender has its group');
  await t.see(([text, type]) => { const d = new DataTransfer(), v = document.querySelector('.lp-view'); d.items.add(new File([text], 'dropped.parseh-later.json', {type})); for (const e of ['dragover', 'drop']) v.dispatchEvent(new DragEvent(e, {dataTransfer: d, bubbles: true, cancelable: true})); }, [JSON.stringify({format: 'parseh-later', version: 1, source: {id: 'org.example.drop', name: 'Example Drop'}, entries: [{lang: 'it', text: 'buongiorno', en: 'good morning'}]}), KIND]); await t.settle();
  t.eq([await said(), await many(t)], [['dropped.parseh-later.json: 1 added from Example Drop'], 8], 'one dropped on the list is taken the same way');
});
page('later: a telephone, and a reader’s own list', {scene: 'later/from another app', form: 'mobile', open: true}, async t => {
  const g = await group(t); t.eq([g.name, g.from, g.rows.map(r => r.text), await t.shown('.lp-import'), await t.sideways()], ['Example Reader', 'from another app', TEXTS, true, 0], 'the same group, and Import…, on a telephone'); t.eq((await sentence(t, TEXTS[2]))[1], 'Yesterday we went to the market.', 'with its translation'); t.ok((await t.box(ROW + '.lr-x')).h >= 40, '✕ for a finger', await t.box(ROW + '.lr-x'));
  await t.turn('desk'); await t.see(() => { localStorage.setItem('parseh_mode', 'browser'); document.cookie = 'parseh_mode=browser; path=/'; }); await t.open(t.notes.reader); await t.press('.later-btn'); await t.press('.lp-sc:nth-child(2)'); const r = await group(t); t.eq([r.name, r.rows.length, r.rows.map(x => x.here)], ['Example Reader', 5, [0, 0, 0, 0, 0]], 'beside a book, "everything" lists them too, and leads nowhere');
});
for (const form of ['phone', 'phone-sideways', 'tablet', 'tablet-sideways']) page(`later: shared into the app, ${form}`, {scene: 'later/shared on a device', form, open: true}, async t => {
  const g = await group(t); t.eq([g.name, g.from, g.rows.map(r => r.text), g.runs, await t.sideways()], ['Example Reader', 'from another app', TEXTS, 0, 0], `${form}: the sender’s group and its rows`); t.eq(g.rows.map(r => r.out && r.out[1]), ['exreader://item/118', 'https://example.org/reader/item/119', null, null, null], `${form}: in the app what leads to another app can be opened too, a script never`);
  t.eq((await t.texts('.lp-notice .lp-notice-t')).map(flat), ['A file sent to Review later could not be read: made for a newer Parseh (version 2); this one reads version 1.'], `${form}: a file that could not be read is said, and why`); t.eq((await sentence(t, TEXTS[0]))[1], 'When I saw her, she smiled.', `${form}: a tap shows the translation`);
  if (form !== 'phone') return;
  await t.press('.lp-dismiss'); t.eq([await t.count('.lp-notice'), (await t.get('/__later/inbox')).refused], [0, []], 'Dismiss deletes it'); t.app.files.push({name: 'other.parseh-later.json', type: KIND, data: b64(t.notes.files['other-sender'])}); await t.press('.lp-import');
  t.eq([await t.texts('.lp-imported li'), await many(t)], [['other.parseh-later.json: 1 added from Example Notes'], 6], 'Import… is the device’s own chooser'); t.ok(t.app.calls.some(c => c.method === 'pickFile' && /parseh\.later\+json/.test(JSON.stringify(c.args))), 'asked for such files', t.app.calls.map(c => c.method));
});

/* ================================================================ a job another computer did */
/* the system's own notification refused: the result belongs on the page */
const QUIET = () => { window.ParsehApp = {...window.ParsehApp, notify: async () => ({shown: false})}; };
const NOTE = '.dk-notice', pill = (t, thing) => t.see(w => { const p = document.getElementById('parseh-activity'); return !!p && !p.hidden && p.getClientRects().length > 0 && p.innerText.includes(w); }, thing);
for (const [name, at, step, open] of [['the page was in the background', () => '/m/books/', 'it ended two minutes ago', false], ['the page is open', () => '/m/books/', 'it ends now', true], ['a page opened after it', () => '/m/books/', 'it ended two minutes ago', false], ['the editor, being written in', n => n.editor, 'it ended two minutes ago', false]])
  page(`a computer did its job: ${name}`, {scene: "app/a job's end", form: 'phone'}, async t => {
    const later = name.includes('opened after'), edits = name.includes('editor'), {thing} = t.notes, seen = t.holdAnswer(/POST \/__jobs\/news\/seen/), DRAFT = 'A draft I am still writing';
    if (!later) { await t.open(at(t.notes)); await t.move(3000); } if (edits) await t.type('#src', DRAFT);
    if (!later && !open) await t.hide(); await t.page.addInitScript(QUIET); if (!later) await t.see(QUIET); await t.later(step); if (later) await t.open(at(t.notes)); else if (!open) await t.resume();
    let done = false; for (let i = 0; i < 20 && !await t.shown(NOTE); i++) { await t.move(1000); done = done || await pill(t, thing); } done = done || await pill(t, thing);
    t.eq([(await t.texts(NOTE)).some(x => x.includes(thing)), await t.see(() => [...document.querySelectorAll('.dk-notice a')].map(a => a.pathname))], [true, ['/m/settings/jobs/']], 'its end is said, with a way to what it made'); t.eq(seen.seen > 0, true, 'and only then is the computer told it was read'); await seen.go(); await t.move(3000); t.eq((await t.get('/__jobs/news')).news, [], 'so that it is said once');
    if (edits) t.eq(await t.see(() => { const e = document.querySelector('#src'); return [e.value.includes('A draft I am still writing'), document.activeElement === e]; }), [true, true], 'what is being written stays, and the letters still go there'); else t.eq(done || await pill(t, thing), open, open ? 'what goes on says "Done" for a moment too' : 'what goes on does not say it: it is long over');
  });
page('what this app’s build cannot do is said with what the person can', {scene: 'app/without the optional parts', form: 'phone', refusals: [/api\/docs/, /timings\.json/]}, async t => {
  await t.open(t.notes.editor); t.app.files.push({name: 'portrait.heic', type: 'image/heic', data: b64('\0\0\0\x10ftypheic0000')}); await t.press('#ae-more'); await t.press('#ae-m-add'); await t.press('#ae-a-picture'); const words = await t.see(() => { const all = [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length && /portrait\.heic:/.test(e.innerText)); return all.length ? all.pop().innerText : ''; });
  t.has(words, 'Save the picture as a JPEG', 'a picture it cannot read: what to do'); t.lacks(words, 'Settings', 'and not a page that is no help here');
  await t.open(t.notes.chinese); await t.press('#am-edit'); await t.see(() => { [...document.querySelectorAll('main .pass .w[data-c]')].find(e => e.getClientRects().length).setAttribute('data-that', ''); }); await t.press('[data-that]'); await t.see(() => { [...document.querySelectorAll('.dk-pencil')].find(e => e.getClientRects().length).setAttribute('data-pen', ''); }); await t.press('[data-pen]');
  await t.press('.ws-whynot'); const why = await t.see(() => [...document.querySelectorAll('.ws-why')].find(e => e.getClientRects().length).innerText); t.ok(/Chinese/.test(why) && /by hand/.test(why) && !/Settings/.test(why), 'the words of a Chinese line are divided by hand, and it says so', why);
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* DOCUMENTS LINK TO ONE ANOTHER BY NAME, SO NO TWO HAVE THE SAME (static/app.js, the names dialog, "Linked from"; editor.js):
   what is asked when a name is taken, wherever a document is saved or brought in; the links that follow a new name; and who
   links to a document.  The rules of names: tests/test_doclinks.py.  Scenes: scenes/studio-names.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/names: ' + scene, open: true, refusals: [/\/api\/(docs|library)/], ...more});
const S = '/studio', M = '.names-modal ';
const toast = t => t.text('#toast');
const doc = (t, id, base = S) => t.get(`${base}/api/docs/${id}`);
const title = async (t, id, base) => (await doc(t, id, base)).meta.title;
const source = t => t.see(() => document.querySelector('#src').value);
/* the question as a person sees it: each field with its document, what is in it, and what is said under it */
const asks = t => t.see(() => { const m = document.querySelector('.names-modal'); if (!m) return null;
  return {head: m.querySelector('#names-title').textContent, open: [...m.querySelectorAll('.names-open')].map(a => a.getAttribute('href')), fields: [...m.querySelectorAll('.names-field input')].map(i => { const p = i.parentNode.querySelector('.names-problem'), r = i.getBoundingClientRect();
    return {key: i.dataset.key, value: i.value, label: i.parentNode.querySelector('.names-label').textContent, problem: p && !p.hidden ? p.textContent : '', top: document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2) === i, dir: i.dir}; })}; });
const name = (t, key, words) => t.fill(`.names-field input[data-key="${key}"]`, words);
const ok = t => t.press(M + '[data-x="ok"]');
const retitle = async (t, words) => t.fill('#src', (await source(t)).replace(/^title: .*$/m, 'title: ' + words));
const TAKEN = n => `“${n}” is already the name of another document — choose another name`;

page('a document saved under a name another has', at('a document edited'), async t => {
  const {verbs, taken, grammar} = t.notes, there = 'existing:' + taken, mine = 'incoming:' + verbs;
  await retitle(t, 'taken'); await t.press('#btn-save');
  let q = await asks(t);
  t.eq(q.fields.map(f => [f.key, f.value]), [[there, 'Taken'], [mine, 'taken']], 'both documents are asked a name, each with its own in its field');
  t.ok(/already in the library/.test(q.fields[0].label) && /being saved/.test(q.fields[1].label), 'and each says which it is', q.fields.map(f => f.label));
  t.all(q.fields, f => f.top && f.dir === 'auto', 'a name is written in its own direction');
  const b = await t.box(M);
  t.ok(b.left >= 0 && b.right <= b.W && b.top >= 0 && b.bottom <= b.H, 'the question is whole on the screen', b);
  t.eq([q.open[0], await t.see(() => document.querySelector('#btn-save').disabled), await title(t, verbs)], [`${S}/doc/${taken}`, true, 'Verbs of motion'], 'the one already there can be looked at first; Save waits, and nothing is written');
  await name(t, mine, 'Grammar'); await ok(t);
  q = await asks(t);
  t.eq(q.fields.map(f => f.problem), ['', TAKEN('Grammar')], 'a name that is taken too is said to be, under its own field');
  t.eq(await t.see(k => { const i = document.querySelector(`.names-field input[data-key="${k}"]`), p = i.parentNode.querySelector('.names-problem'), d = document.createElement('i'); d.style.color = 'var(--danger)'; document.body.append(d); const c = getComputedStyle(d).color; d.remove();
    return [i.getAttribute('aria-invalid'), p.getBoundingClientRect().top >= i.getBoundingClientRect().bottom - 1, getComputedStyle(p).color === c]; }, mine), ['true', true, true], 'right below it, in the colour of what is wrong');
  t.eq([await title(t, verbs), await title(t, taken)], ['Verbs of motion', 'Taken'], 'and nothing is written yet');
  await name(t, mine, '   '); await ok(t);
  t.has((await asks(t)).fields[1].problem, 'needs a name', 'no name at all is asked for again');
  await name(t, there, 'Taken before'); await name(t, mine, 'Taken'); await ok(t);
  t.eq([await asks(t), await toast(t), await title(t, verbs), await title(t, taken)], [null, 'Saved', 'Taken', 'Taken before'], 'two free names: both documents have them');
  const text = await source(t);
  t.eq([await t.text('.doc-title'), /^title: Taken$/m.test(text), text.includes('See also [myself](doc:Taken).'), await t.see(() => document.querySelector('#btn-save').disabled)], ['Taken', true, true, false], 'the editor has the new name, and the document\'s link to itself follows it');
  t.has((await doc(t, grammar)).markdown, '[the verbs](doc:Taken), and then [](doc:Taken) again', 'another document that linked to it follows it, its own words kept');
  await t.open(`${S}/doc/${grammar}`);
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet a.doclink')].map(a => [a.getAttribute('href'), a.textContent])), [[`${S}/doc/${verbs}`, 'the verbs'], [`${S}/doc/${verbs}`, 'Taken']], 'and its page links there, a link with no words showing the title of now');
});
page('the question refused', at('a lonely document edited'), async t => {
  await retitle(t, 'Grammar');
  const before = await source(t);
  await t.key('Control+s');
  t.eq((await asks(t)).fields.length, 2, 'Ctrl+S asks as Save does');
  await t.key('Escape');
  t.eq([await asks(t), await source(t), await title(t, t.notes.lonely)], [null, before, 'Lonely'], 'Escape: what is written stays in the editor, and nothing is saved');
  t.has(await toast(t), 'Not saved', 'which the page says');
});
page('the question on a narrow screen', at('a lonely document edited', {form: 'phone'}), async t => {
  await retitle(t, 'Grammar');
  await t.see(() => document.querySelector('#btn-save').click()); await t.settle();
  const q = await asks(t), m = await t.box(M), f = await t.see(() => [...document.querySelectorAll('.names-field input')].map(i => { const r = i.getBoundingClientRect(); return [r.left, r.right]; }));
  t.ok(m.left >= 0 && m.right <= m.W && m.bottom <= m.H, 'it is whole on the screen', m);
  t.all(f, ([l, r]) => l >= m.left && r <= m.right, 'its fields within it');
  t.all(q.fields, x => x.top, 'and nothing over them');
});
page('a name that cannot be used', at('a lonely document edited'), async t => {
  const id = t.notes.lonely, mine = 'incoming:' + id;
  await retitle(t, 'Bar | test'); await t.press('#btn-save');
  const q = await asks(t);
  t.eq([q.head, q.fields.map(f => [f.key, f.value])], ['This name cannot be used', [[mine, 'Bar | test']]], 'a name with a | in it is asked about, for this document alone');
  t.has(q.fields[0].problem, 'cannot hold “|”', 'and why is said');
  t.eq(await title(t, id), 'Lonely', 'nothing is written');
  await name(t, mine, 'Bar, test'); await ok(t);
  t.eq([await toast(t), await title(t, id), /^title: Bar, test$/m.test(await source(t))], ['Saved', 'Bar, test', true], 'it is saved under the name given');
});

/* ---------------- brought into the library */
const PASTED = '---\ntitle: Grammar\nsubtitle:\nnote:\nlang: en\ntarget: en\n---\n\nPasted text.\n';
page('an answer pasted under a name another has', at('the library'), async t => {
  await t.press('#menu-llm > summary'); await t.press('#btn-paste-answer');
  await t.fill('.modal textarea', PASTED);
  await t.press('.modal [data-x="ok"]');
  const f = (await asks(t)).fields[1];
  t.ok(f.key === 'incoming:new' && /being added/.test(f.label), 'what is pasted is the one being added', f);
  await t.press(M + '[data-x="cancel"]');
  t.eq(await t.see(() => document.querySelector('.modal textarea').value), PASTED, 'Cancel goes back to what was pasted');
  await t.press('.modal [data-x="ok"]');
  await name(t, 'incoming:new', 'Grammar, pasted'); await ok(t);
  t.has(await t.see(() => location.pathname), /\/doc\/grammar-pasted-/, 'with another name, its document is opened');
  t.eq(await t.text('.doc-title'), 'Grammar, pasted', 'under that name');
});
page('a file uploaded under a name another has', at('the library'), async t => {
  await t.page.setInputFiles('#file-upload', {name: 'grammar.md', mimeType: 'text/markdown', buffer: Buffer.from(PASTED)}); await t.settle();
  t.has((await asks(t)).fields[1].label, 'grammar.md', 'the file is named beside its field');
  await name(t, 'existing:' + t.notes.grammar, 'Grammar, first'); await ok(t);
  t.eq([await t.text('.doc-title'), await title(t, t.notes.grammar)], ['Grammar', 'Grammar, first'], 'the file keeps its name when the one already there is given another');
});
page('a new document first saved under a name another has', at('the library'), async t => {
  await t.open(S + '/new?target=en');
  await retitle(t, 'grammar'); await t.press('#btn-save');
  const f = (await asks(t)).fields[1];
  t.ok(f.key === 'incoming:new' && /being saved/.test(f.label), 'it is asked too', f);
  await name(t, 'incoming:new', 'Grammar, new'); await ok(t);
  t.has(await t.see(() => location.pathname), /\/doc\/grammar-new-[0-9a-f]{6}\/edit$/, 'and made under the name given');
  t.ok(/^title: Grammar, new$/m.test(await source(t)), 'which its text says');
});
page('a document duplicated', at('the library'), async t => {
  await t.open(`${S}/doc/${t.notes.grammar}`);
  await t.see(() => { document.querySelector('#btn-duplicate').closest('details').open = true; });
  await t.press('#btn-duplicate');
  const id = (await t.see(() => location.pathname)).split('/doc/')[1];
  t.eq([id !== t.notes.grammar, await t.text('.doc-title')], [true, 'Grammar (copy)'], 'the copy is opened, with a name of its own');
  t.ok(/^title: Grammar \(copy\)$/m.test((await doc(t, id)).markdown), 'which its text says');
});
const load = async t => { await t.page.setInputFiles('#backup-file', {name: 'backup.zip', mimeType: 'application/zip', buffer: Buffer.from(t.notes.backup, 'base64')}); await t.settle(); };
page('a backup loaded, a name of it taken since', at('a backup, and its name taken since'), async t => {
  const {lonely, impostor} = t.notes;
  await load(t);
  t.eq((await asks(t)).fields.map(f => f.key), ['existing:' + impostor, 'incoming:' + lonely], 'the backup\'s document and the one that has its name now are asked');
  await name(t, 'existing:' + impostor, 'Lonely, too'); await ok(t);
  t.has(await t.text('#modal-root'), 'already here', 'then what is here already is counted');
  await t.press('[data-x="keep"]');
  t.has(await toast(t), '1 document restored', 'kept, the one that was gone is back');
  t.eq([await title(t, lonely), await title(t, impostor)], ['Lonely', 'Lonely, too'], 'each under its name');
});
page('a backup loaded in place of what is here', at('a backup, to replace what is here'), async t => {
  const {alpha, delta, newer} = t.notes, mine = 'incoming:' + delta;
  await load(t);
  t.eq((await asks(t)).fields.map(f => f.key), ['existing:' + newer, mine], 'the backup\'s Delta and the newer one are asked');
  await name(t, mine, 'Alpha'); await ok(t);       // free: Alpha is called Gamma now
  t.has(await t.text('#modal-root'), 'already here', 'then what is here already is counted');
  await t.press('[data-x="replace"]');
  const q = await asks(t);
  t.eq([q.head, q.fields.map(f => f.top)], ['This name is already in use', [true, true]], 'replaced, the backup\'s Alpha takes its name back, and both that want it are asked');
  t.eq(Object.fromEntries(q.fields.map(f => [f.key, [f.value, f.problem]])), {['incoming:' + alpha]: ['Alpha', ''], [mine]: ['Alpha', TAKEN('Alpha')]}, 'the one given that name first is told it is taken');
  await name(t, mine, 'Delta, backed up'); await ok(t);
  t.has(await toast(t), 'restored', 'and it is restored');
  t.eq([await title(t, alpha), await title(t, delta), await title(t, newer)], ['Alpha', 'Delta, backed up', 'Delta'], 'every document under its name');
  t.has((await doc(t, alpha)).markdown, '[the delta](doc:Delta, backed up)', 'and the backup\'s link follows the backup\'s document');
});

/* ---------------- a link written, a link followed */
page('a link put in from the list of documents', at('a lonely document edited'), async t => {
  t.eq(await t.see(names => Object.fromEntries(names.map(n => [n, escapeDocName(n)])), Object.keys(t.notes.escaped)), t.notes.escaped, 'a name is written in a link as Parseh reads it, however awkward');
  await t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); });
  await t.press('#btn-doclink');
  await t.type('.dl-filter', 'شکل');
  await t.press('.dl-modal .dl-item');
  await t.press('.dl-modal [data-x="ok"]'); await t.move(1000);
  t.ok((await source(t)).endsWith('[](doc:شکل کلمه)'), 'the document picked is linked by its name');
  t.ok(await t.count(`#sheet a.doclink[href="${S}/doc/${t.notes.persian}"]`) === 1, 'and the preview links there');
});
page('an editor left open while a document it links to is given another name', at('a document edited'), async t => {
  const {grammar, verbs} = t.notes, at = `${S}/api/docs/${verbs}`;
  await t.open(`${S}/doc/${grammar}/edit`);
  const rename = async words => t.see(async ([u, words]) => { const had = (await (await fetch(u)).json()).markdown; const r = await fetch(u, {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({markdown: had.replace(/^title: .*$/m, 'title: ' + words)})}); if (!r.ok) throw Error(await r.text()); }, [at, words]);
  const write = async line => { await t.see(() => { const s = document.querySelector('#src'); s.focus(); s.setSelectionRange(s.value.length, s.value.length); }); await t.type(null, line); await t.press('#btn-save'); };
  for (const [words, line] of [['Going', '\nA line typed in the open editor.'], ['Going, again', '\nAnother line.']]) {
    await rename(words);
    t.has((await doc(t, grammar)).markdown, `[the verbs](doc:${words})`, words + ': the link follows, in the document as it is kept');
    await write(line);
    const kept = (await doc(t, grammar)).markdown;
    t.ok(kept.includes(`[the verbs](doc:${words})`) && kept.includes(line.trim()), words + ': saved from the editor open all along, its line is in and the link is not put back', kept);
    t.eq(await source(t), kept, words + ': and the editor has the text as it is kept');
  }
});
page('a book\'s notes saved under a name another has', at('a book\'s notes'), async t => {
  const N = '/books/persian/reader/notes', {first, second, grammar} = t.notes;
  await retitle(t, 'A note'); await t.press('#btn-save');
  t.eq((await asks(t)).open[0], `${N}/doc/${first}`, 'the note already there is looked at among the notes');
  await name(t, 'existing:' + first, 'The first note'); await ok(t);
  t.eq([await toast(t), await title(t, first, N), await title(t, second, N)], ['Saved', 'The first note', 'A note'], 'both have their names');
  t.has(await source(t), '[the first note](doc:The first note)', 'and the link from one to the other follows');
  t.eq(await title(t, grammar), 'Grammar', 'the library\'s documents are not touched');
  await t.open(`${N}/doc/${first}`);
  t.eq(await t.text('#btn-backlinks').then(w => w.trim()), '↩ Linked from (1)', 'a note says who links to it');
  await t.press('#btn-backlinks'); await t.move(400);
  t.eq(await t.see(() => [...document.querySelectorAll('#linkspane .link-doc')].map(a => [a.textContent, a.getAttribute('href')])), [['A note', `${N}/doc/${second}`]], 'and opens it among the notes');
});

/* ---------------- who links here */
const drawer = t => t.see(() => { const b = document.querySelector('#btn-backlinks'), p = document.querySelector('#linkspane'), r = p.getBoundingClientRect(), a = document.activeElement; return {label: b.textContent.trim(), open: b.getAttribute('aria-expanded'), seen: getComputedStyle(p).visibility === 'visible' && r.left < innerWidth, whole: r.left >= 0 && r.right <= innerWidth + 0.5 && r.bottom <= innerHeight + 0.5,
  docs: [...p.querySelectorAll('.link-doc')].map(a => a.textContent), said: [...p.querySelectorAll('.link-snippet')].map(s => [s.querySelector('mark').textContent, s.textContent.trim(), s.matches(':dir(rtl)')]), none: (p.querySelector('.links-empty') || {textContent: ''}).textContent, focus: a.id || a.className}; });
for (const form of ['desk', 'phone']) page('who links to a document, ' + form, at('a document read', {form}), async t => {
  const T = form + ': ';
  let d = await drawer(t);
  t.eq([d.label, d.open, d.seen, await t.sideways() <= 0], ['↩ Linked from (3)', 'false', false, true], T + 'a button says how many do; the list is away, and nothing goes past the sides');
  if (form === 'desk') { const r = await t.see(() => Object.fromEntries(['.navstack', '#btn-toc', '#btn-glosses', '#btn-backlinks'].map(s => { const r = document.querySelector(s).getBoundingClientRect(); return [s, {l: r.left, r: r.right, t: r.top, h: r.height}]; })));
    t.ok(Math.abs(r['#btn-backlinks'].t - r['#btn-toc'].t) < 1 && r['#btn-backlinks'].l >= r['#btn-toc'].r && r['.navstack'].h <= r['#btn-toc'].h + r['#btn-glosses'].h + 8, T + 'it stands beside Contents, so that the bar is no taller', r); }
  await t.press('#btn-backlinks'); await t.move(400);
  d = await drawer(t);
  t.eq([d.open, d.seen, d.whole, d.focus], ['true', true, true, 'link-doc'], T + 'pressed, the list is whole on the screen, and its first document has the focus');
  t.eq(d.docs, ['Grammar', 'Old links', 'شکل کلمه'], T + 'it names every document that links here, by its name or as it was once written');
  t.eq(d.said.find(s => s[0] === 'فعل‌های حرکتی'), ['فعل‌های حرکتی', 'کلمه‌ها در فعل‌های حرکتی هم دیده می‌شوند.', true], T + 'with the words around the link, right to left where they are');
  t.has((d.said.find(s => s[0] === 'Verbs of motion') || [])[1] || '', /again, with its title\.$/, T + 'a link with no words shows the title');
  await t.key('Escape'); await t.move(400);
  d = await drawer(t);
  t.eq([d.open, d.seen, d.focus], ['false', false, 'btn-backlinks'], T + 'Escape puts it away, and the focus back on the button');
  await t.press('#btn-backlinks'); await t.move(400);
  await t.press(`#linkspane a[href$="${t.notes.persian}"]`);
  t.eq(await t.see(() => location.pathname), `${S}/doc/${t.notes.persian}`, T + 'a document in it is opened');
  await t.open(`${S}/doc/${t.notes.lonely}`);
  d = await drawer(t);
  t.eq([d.label, d.none], ['↩ Linked from (0)', 'No document links here yet.'], T + 'a document that none links to says so');
});

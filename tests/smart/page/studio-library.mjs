// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STUDIO'S LIBRARY (static/app.js, initIndex): its tags, a download that is refused, and files uploaded whose header is
   not whole.  Its bar, its menus, the downloads that go well and a backup: page/studio-home.mjs.  Scene: scenes/studio-library.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';
import { pressNamed, toast } from '../scenes/exercises-hands.mjs';

const at = more => ({scene: 'studio/library: four documents with tags', open: true, refusals: [/api\/docs(\/zip.*)?$/], ...more});
const shown = t => t.see(() => [...document.querySelectorAll('#cards .card')].filter(c => c.getClientRects().length).map(c => (/Birds of the (?:river|town)|Fish of the river|Stones/.exec(c.textContent) || [c.textContent])[0]).sort());
const tag = (t, words) => pressNamed(t, '#tagbar .tagchip', new RegExp('^\\W*' + words));
page('the documents of a tag, and all but those', at(), async t => {
  await tag(t, 'birds');
  t.eq(await shown(t), ['Birds of the river', 'Birds of the town'], 'a tag pressed shows the documents that have it');
  await tag(t, 'river');
  t.eq(await shown(t), ['Birds of the river'], 'and a second one those that have both');
  await tag(t, 'river');
  t.eq([await shown(t), await t.see(() => [...document.querySelectorAll('#tagbar .tagchip.excluded')].map(b => getComputedStyle(b, '::before').content.replace(/"/g, '')))], [['Birds of the town'], ['−']], 'pressed again, a tag leaves out those that have it, and has a minus before it');
  await t.reload();
  t.eq(await shown(t), ['Birds of the town'], 'the page opened again shows the same');
  await tag(t, 'river');
  t.eq(await shown(t), ['Birds of the river', 'Birds of the town'], 'pressed a third time it does nothing');
});

/* ---------------- a download that is not given */
const download = async t => { await t.press('#btn-download-shown'); await t.press('#dl-shown-md'); };
page('a download refused', at({refusals: [/api\/download/]}), async t => {
  for (const id of Object.values(t.notes.ids)) await t.see(id => fetch('/studio/api/docs/' + id, {method: 'DELETE'}).then(r => r.status), id);
  await download(t);
  t.eq(await toast(t), 'Could not download: no documents to download', 'documents deleted meanwhile from another page: it is said that there are none to download');
  t.eq([(await shown(t)).length, await t.see(() => location.pathname)], [4, '/studio/'], 'and the library stays');
  const steps = await t.see(() => { const x = document.querySelector('#toast'); x.hidden = true; x.textContent = ''; return history.length; });
  await download(t);
  t.eq([await toast(t), await t.see(() => history.length), await t.count('iframe[name="download-sink"]')], ['Could not download: no documents to download', steps, 1], 'asked again it says it again, and Back still leaves the page');
});
page('a download nobody answers', at(), async t => {
  const lost = t.holdAnswer(/POST .*api\/download/, {lose: 'before'});
  await download(t);
  await lost.go();
  t.eq([await toast(t), (await shown(t)).length], ['Could not download: the server did not answer', 4], 'it is said, and the library stays');
});

/* ---------------- files uploaded */
const file = (name, words) => ({name, mimeType: name.endsWith('.zip') ? 'application/zip' : 'text/markdown', buffer: Buffer.from(words, name.endsWith('.zip') ? 'base64' : 'utf8')});
const upload = async (t, f) => { await t.page.setInputFiles('#file-upload', f); await t.settle(); };
const asks = t => t.see(() => { const m = document.querySelector('.header-modal'); return m && [m.querySelector('h3').textContent, [...m.querySelectorAll('[data-key]')].map(i => [i.dataset.key, i.value]), m.querySelector('.header-preview').textContent]; });
const key = k => `.header-modal [data-key="${k}"]`, all = async t => (await t.get('/studio/api/docs')).docs.map(d => d.title).sort();
const FOUR = ['Birds of the river', 'Birds of the town', 'Fish of the river', 'Stones'];
page('a file with no header', at(), async t => {
  await t.press('.parseh-langs .chip[data-pick="it"]');
  await upload(t, file('owls.md', '# Owls\n\nhoot\n'));
  const HEAD = '---\ntitle: Owls\nsubtitle:\nnote:\nlang: en\ntarget: it\n---';
  t.eq(await asks(t), ['“owls.md” has no header', [['title', 'Owls'], ['subtitle', ''], ['note', ''], ['lang', 'en'], ['target', 'it']], HEAD], 'it is asked for, the title taken from the heading and the language from the chip, and shown as it will be written');
  await t.fill(key('title'), '');
  await t.press('.header-modal [data-x="ok"]');
  t.eq([await toast(t), !!(await asks(t))], ['Give the note a title', true], 'a document needs a title');
  await t.fill(key('title'), 'Owls');
  await t.fill(key('subtitle'), 'night birds');
  await t.choose(key('target'), 'fa');
  await t.press('.header-modal [data-x="ok"]');
  const path = await t.see(() => location.pathname);
  t.has(path, /^\/studio\/doc\/owls-/, 'the page goes to the document it became');
  t.eq((await t.get('/studio/api/docs/' + path.split('/').pop())).markdown.split('\n').slice(0, 11), ['---', 'title: Owls', 'subtitle: night birds', 'note:', 'lang: en', 'target: fa', '---', '', '# Owls', '', 'hoot'], 'which has the header as it was filled in, above the text as it was');
});
page('a file with no header, skipped', at(), async t => {
  await upload(t, file('owls.md', '# Owls\n\nhoot\n'));
  await t.press('.header-modal [data-x="skip"]');
  t.eq([await asks(t), await all(t), await t.see(() => location.pathname)], [null, FOUR, '/studio/'], 'it is left out, and the library stays');
});
page('several files in a zip', at(), async t => {
  await upload(t, file('pack.zip', t.notes.zip));
  t.eq(await asks(t), ['“notes/bee.md, in pack.zip”: the header is incomplete', [['subtitle', ''], ['note', '']], '+ subtitle:\n+ note:'], 'a file whose header lacks something is asked for that alone');
  await t.fill(key('subtitle'), 'in summer');
  await t.press('.header-modal [data-x="ok"]');
  t.eq((await asks(t))[0], '“notes/crow.md, in pack.zip” has no header', 'then the next one');
  await t.press('.header-modal [data-x="skip"]');
  t.eq(await all(t), ['Bees', ...FOUR, 'Whole'].sort(), 'the one skipped is left out and the others go in, the whole one asked nothing');
  t.has(await toast(t), /^2 documents imported — .*crane\.png/, 'it says how many, and the picture that was not in the zip');
});

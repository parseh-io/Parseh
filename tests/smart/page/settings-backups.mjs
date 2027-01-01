// SPDX-License-Identifier: GPL-3.0-or-later
/* Settings -> Backups (lib/backupspage.py) as a person meets it: taking one, what loading one would do and choosing, a damaged
   one, and a device let in, which takes and does not load.  What a backup holds, and that a new computer gets all of it back,
   is tests/test_backups.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const at = (name, scene, o, fn) => page('backups: ' + name, {scene, form: 'desk', open: true, ...o}, fn);
const load = async (t, what, note) => {
  await t.press(`[data-load="${what}"]`);
  await t.page.setInputFiles('[data-file]', {name: note + '.zip', mimeType: 'application/zip', buffer: Buffer.from(t.notes[note], 'base64')});
  await t.settle();
};
const said = (t, what) => t.text(`[data-said="${what}"]`);

at('taking one', 'settings/backups', {}, async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('[data-backup-day]')].map(e => e.dataset.backupDay + ': ' + e.textContent)),
    ['everything', 'settings', 'book', 'video', 'studio', 'decks'].map(k => k + ': never backed up'), 'before any, each says it was never backed up');
  t.eq(await t.see(() => [...document.querySelectorAll('a[data-get]')].map(a => a.getAttribute('href') + (a.hasAttribute('download') ? ' (a file)' : ''))),
    ['/settings/api/backups/everything (a file)', '/settings/api/backups/settings (a file)'], 'one link takes everything, one the settings');
  t.eq(await t.see(async () => { const out = []; for (const w of ['everything', 'settings']) { const r = await fetch('/settings/api/backups/' + w), b = new Uint8Array(await r.arrayBuffer()); out.push(r.status, String.fromCharCode(b[0], b[1])); } return out; }), [200, 'PK', 200, 'PK'], 'each is a zip');
  await t.reload();
  t.eq([...new Set(await t.texts('[data-backup-day]'))], ['last backup: today'], 'then every one says today: the backup of everything holds each shelf');
  await t.open('/exercises/');
  t.has(await t.text('body'), 'last backup: today', 'the decks’ page says it too');
  await t.open('/studio/');
  t.has(await t.see(() => document.body.textContent), 'last backup: today', 'and the studio’s Backup menu');
});

at('what is in none', 'settings/backups', {}, async t => {
  const box = '#everything details';
  t.eq(await t.see(s => document.querySelector(s).open, box), false, 'the list of what is left out is folded');
  await t.press(box + ' summary');
  const s = await t.text(box);
  t.ok(['dictionary/online/', 'corpus/', 'stt/'].every(x => s.includes(x)), 'opened, it names each store', s);
  t.ok((await t.see(x => [...document.querySelectorAll(x + ' li')].map(l => l.textContent.split(' — ')[1] || ''), box)).every(x => x.length > 15), 'each with its reason');
  t.has((await t.text('#everything')).replace(/\s+/g, ' '), 'the transcripts waiting for a review', 'and what the smaller parts are is said above it');
  t.eq(await t.sideways(), 0, 'no sideways scroll');
});

at('loading the settings', 'settings/backups', {}, async t => {
  await load(t, 'settings', 'settings');
  const row = s => t.see(x => (document.querySelector('[data-plan]').innerText.split('\n').find(l => l.includes(x)) || '').trim(), s);
  t.has(await said(t, 'settings'), 'Nothing is loaded until you press Load these', 'nothing is loaded yet, and it says so');
  t.has(await row('the later change wins'), 'yours stays', 'the page read further since stays');
  t.has(await row('stays removed'), 'the bell', 'a flag removed since stays removed');
  t.eq(await t.see(() => [...document.querySelectorAll('[data-plan] tr[data-row^="prompts.json:"] input')].map(i => i.value + (i.checked ? ' chosen' : ''))), ['mine chosen', 'backup'],
    'a prompt that differs is offered, yours kept unless the other is picked');
  t.eq(await t.later('what is kept'), {prompt: ['Answer at length.'], place: 9, flags: 1, lookup: 'assist'}, 'reading the backup wrote nothing');
  await t.press('[data-plan] tr[data-row^="prompts.json:"] input[value="backup"]'); await t.press('[data-apply]'); await t.settle();
  t.has(await said(t, 'settings'), 'Loaded:', 'Load these loads them');
  t.eq(await t.later('what is kept'), {prompt: ['Answer in one line.'], place: 9, flags: 1, lookup: 'assist'}, 'the prompt picked is the backup’s, and what was not picked is yours');
});

at('a damaged one', 'settings/backups', {refusals: [/settings\/read/, /everything\/load/]}, async t => {
  await load(t, 'settings', 'settings_bad');
  t.ok(/damaged/.test(await said(t, 'settings')) && /config\/prompts\.json/.test(await said(t, 'settings')), 'the settings: refused, naming the file', await said(t, 'settings'));
  t.eq(await t.shown('[data-plan]'), false, 'with nothing to load');
  await load(t, 'everything', 'everything_bad');
  t.ok(/damaged/.test(await said(t, 'everything')) && /nothing was loaded/.test(await said(t, 'everything')), 'everything: refused whole, and it says nothing was loaded', await said(t, 'everything'));
});

at('loading everything', 'settings/backups', {}, async t => {
  await load(t, 'everything', 'everything');
  const s = await said(t, 'everything');
  t.has(s, 'Loaded from a backup made', 'it says it is loaded, and of when');
  t.eq(['settings', 'studio'].filter(p => !s.includes(p + ':')), [], 'and what became of each part');
  t.has(s, '1 already here and kept', 'what was here already is kept, and named');
  t.lacks(s, 'not loaded', 'no part was refused');
  t.has(s, 'what you kept of dictionary entries: 1 put back', 'a translation kept with a dictionary entry is back');
  t.has(s, 'drafts: 0 put back, 1 already here and kept', 'a draft that is here is kept');
  t.has(await said(t, 'settings'), 'differ from the backup’s and were kept as they are here', 'the settings that differ are offered below');
});

at('a device let in', 'settings/backups, let in', {form: 'mobile'}, async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('[data-load], [data-replace]')].filter(b => !b.disabled).length), 0, 'mobile: loading is shut');
  t.has(await t.text('.lockline'), 'Loading a backup is done on the computer only.', 'mobile: and it says why');
  t.eq(await t.see(() => [...document.querySelectorAll('a[data-get]')].filter(a => a.getClientRects().length).length), 2, 'mobile: taking one is offered');
  t.eq(await t.sideways(), 0, 'mobile: no sideways scroll');
});

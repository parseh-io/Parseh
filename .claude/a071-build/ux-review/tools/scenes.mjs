// SPDX-License-Identifier: GPL-3.0-or-later
// scenes: interactions on many surfaces, in the given forms; shots into ux-review/scenes/
import { device, settle, measure, shot, tap, tapText, sleep, SHOTS } from './common.mjs';
const arg = (n, d) => { const i = Deno.args.indexOf(n); return i >= 0 ? Deno.args[i + 1] : d; };
const FORMSEL = arg('--forms', 'phone,tablet-sideways').split(',');
const ONLY = (arg('--only', '') || '').split(',').filter(Boolean);
const SUB = arg('--sub', 'scenes');
const THEME = arg('--theme', '');
const dev = await device('phone');
const S = dev.seeded; const [dfa, den] = S.docs; const EN = S.decks.en;
await Deno.mkdir(SHOTS + '/' + SUB, {recursive: true});
const txt = p => p.evaluate(() => { const s = [...document.querySelectorAll('.dk-sheet.dk-in, [role=dialog]:not([hidden])')].pop();
  return (s ? 'SHEET: ' + s.innerText : 'PAGE: ' + document.body.innerText).replace(/\n+/g, ' | ').slice(0, 1500); });
const firstChunk = async (p, sel) => { const r = await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length);
  if (!e) return null; e.scrollIntoView({block: 'center'}); return true; }, sel); if (!r) throw Error('no ' + sel); await sleep(300);
  const b = await p.evaluate(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length); const q = e.getClientRects()[0]; return {x: q.x + q.width / 2, y: q.y + q.height / 2}; }, sel);
  await p.touchscreen.tap(b.x, b.y); await sleep(500); };
const SCENES = [
  ['reader-gear', S.readers.fa, async p => { await tap(p, '[data-parseh-gear]'); }],
  ['reader-toc', S.readers.en, async p => { await tap(p, '#toc'); }],
  ['reader-edit', S.readers.fa, async p => { await tap(p, '#am-edit'); }],
  ['reader-edit-sheet', S.readers.fa, async p => { await tap(p, '#am-edit'); await firstChunk(p, 'main .pass .w[data-c]'); await shot(p, `${SUB}/reader-edit-marked--${p.__form}`); await tap(p, '.dk-pencil'); }],
  ['reader-edit-more', S.readers.fa, async p => { await tap(p, '#am-edit'); await tap(p, '.dk-band button[aria-label*="More"], .dk-band .dk-more, .dk-band button:last-child'); }],
  ['player-gear', `/youtube/v/${S.video}/`, async p => { await tap(p, '[data-parseh-gear]'); }],
  ['player-edit', `/youtube/v/${S.video}/`, async p => { await tap(p, '#am-edit'); }],
  ['player-edit-sheet', `/youtube/v/${S.video}/`, async p => { await tap(p, '#am-edit'); await firstChunk(p, '#segs .seg .w'); await tap(p, '.dk-pencil'); }],
  ['doc-more', `/studio/doc/${dfa.id}`, async p => { await tapText(p, '⋯').catch(() => tapText(p, '…')); }],
  ['doc-gear', `/studio/doc/${den.id}`, async p => { await tap(p, '[data-parseh-gear]'); }],
  ['deck-more', `/exercises/deck/${EN.folder}/${EN.slug}/`, async p => { await tapText(p, '⋯').catch(() => tapText(p, '…')); }],
  ['deck-select', `/exercises/deck/${EN.folder}/${EN.slug}/`, async p => { await tapText(p, 'Select'); }],
  ['deck-item', `/exercises/deck/${EN.folder}/${EN.slug}/`, async p => { await tapText(p, 'knight'); }],
  ['deck-new-ex', `/exercises/deck/${EN.folder}/${EN.slug}/`, async p => { await tapText(p, '+ Exercise'); }],
  ['study', `/exercises/deck/${EN.folder}/${EN.slug}/study`, async p => {}],
  ['study-answer', `/exercises/deck/${EN.folder}/${EN.slug}/study`, async p => { await tapText(p, 'Show answer'); }],
  ['shelf-add-books', '/m/books/', async p => { await tapText(p, '+ Add'); }],
  ['shelf-add-studio', '/studio/', async p => { await tapText(p, '+ New'); }],
  ['shelf-add-decks', '/exercises/', async p => { await tapText(p, '+ New'); }],
  ['shelf-hold-videos', '/m/videos/', async p => {}],
  ['editor-en', `/studio/doc/${den.id}/edit`, async p => {}],
  ['editor-en-kb', `/studio/doc/${den.id}/edit`, async p => { await tap(p, 'textarea'); await dev.keyboard(true); await sleep(600); }],
  ['editor-fa-kb', `/studio/doc/${dfa.id}/edit`, async p => { await tap(p, 'textarea'); await dev.keyboard(true); await sleep(600); }],
  ['editor-more', `/studio/doc/${den.id}/edit`, async p => { await tapText(p, '⋯'); }],
  ['add-video-steps', '/m/videos/add/', async p => {}],
  ['add-doc-steps', '/m/docs/add/', async p => {}],
  ['add-book-steps', '/m/books/add/', async p => {}],
  ['add-deck-steps', '/m/decks/add/', async p => {}],
  ['unbuilt', S.unbuilt + '/', async p => {}],
  ['later', '/later/', async p => {}],
  ['settings-holds', '/m/settings/holds/', async p => {}],
  ['settings-jobs', '/m/settings/jobs/', async p => {}],
  ['settings-reading', '/m/settings/reading/', async p => {}],
  ['settings-backups', '/m/settings/backups/', async p => {}],
  ['settings-devices', '/m/settings/devices/', async p => {}],
];
const notes = {};
try {
  if (THEME) console.log('theme', (await dev.devicePost('/__prefs', {theme: THEME})).status);
  for (const form of FORMSEL) {
    for (const [name, path, act] of SCENES.filter(s => !ONLY.length || ONLY.includes(s[0]))) {
      const p = await dev.newPage(form); p.__form = form;
      try {
        await p.goto(dev.base + path, {timeout: 60000}); await settle(p, 1200);
        await act(p); await settle(p, 800);
        await shot(p, `${SUB}/${name}--${form}`);
        const m = await measure(p);
        const t = await txt(p);
        (notes[name] = notes[name] || {})[form] = {m, t, errors: p.errors};
        console.log('##', form, name, m.url, 'small', JSON.stringify(m.small.slice(0, 5)), p.errors.length ? 'ERR ' + p.errors[0] : '');
        console.log('   ', t.slice(0, 700));
      } catch (e) { console.log('##', form, name, 'FAILED', e.message.split('\n')[0]); await shot(p, `${SUB}/${name}--${form}--failed`).catch(() => {}); }
      await p.context().close();
    }
  }
} finally { await Deno.writeTextFile(`${SHOTS}/${SUB}/notes-${FORMSEL.join('_')}.json`, JSON.stringify(notes, null, 1)); await dev.close(); }

// SPDX-License-Identifier: GPL-3.0-or-later
import { device, FORMS, settle, measure, shot, SHOTS, sleep } from './common.mjs';
const arg = (n, d) => { const i = Deno.args.indexOf(n); return i >= 0 ? Deno.args[i + 1] : d; };
const ONLY = (arg('--only', '') || '').split(',').filter(Boolean);
const FORMSEL = (arg('--forms', 'phone,phone-sideways,tablet,tablet-sideways')).split(',');
const SUB = arg('--sub', 'sweep');
const THEME = arg('--theme', '');
const dev = await device('phone');
const S = dev.seeded;
const [dfa, den] = S.docs;
const EN = S.decks.en;
const PAGES = [
  ['hub', '/'], ['books', '/m/books/'], ['videos', '/m/videos/'], ['decks', '/exercises/'], ['studio', '/studio/'],
  ['later', '/later/'], ['settings', '/m/settings/'],
  ...['devices', 'jobs', 'holds', 'backups', 'reading', 'languages', 'prompts', 'about'].map(s => ['settings-' + s, `/m/settings/${s}/`]),
  ['reader-fa', S.readers.fa], ['reader-en', S.readers.en], ['reader-ja', S.readers.ja], ['reader-ar', S.readers.ar],
  ['player', `/youtube/v/${S.video}/`], ['doc-fa', `/studio/doc/${dfa.id}`], ['doc-en', `/studio/doc/${den.id}`],
  ['deck-en', `/exercises/deck/${EN.folder}/${EN.slug}/`], ['study-en', `/exercises/deck/${EN.folder}/${EN.slug}/study`],
  ['add-book', '/m/books/add/'], ['add-video', '/m/videos/add/'], ['add-doc', '/m/docs/add/'], ['add-deck', '/m/decks/add/'],
  ['edit-en', `/studio/doc/${den.id}/edit`], ['edit-fa', `/studio/doc/${dfa.id}/edit`], ['prompt', '/studio/prompt'],
  ['licences', '/licences/'], ['guide', '/guide/'], ['unbuilt', S.unbuilt + '/'],
];
const sel = PAGES.filter(p => !ONLY.length || ONLY.includes(p[0]));
const out = {};
await Deno.mkdir(SHOTS + '/' + SUB, {recursive: true});
try {
  for (const form of FORMSEL) {
    const p = await dev.newPage(form);
    if (THEME) await p.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (_) {} }, THEME);
    for (const [name, path] of sel) {
      try {
        await p.goto(dev.base + path, {timeout: 60000});
        await settle(p, 1500);
        const m = await measure(p);
        m.errors = [...p.errors]; p.errors.length = 0;
        (out[name] = out[name] || {})[form] = m;
        await shot(p, `${SUB}/${name}--${form}`);
        await shot(p, `${SUB}/full--${name}--${form}`, {full: true});
        await dev.touchOn(p);
        console.log(form, name, m.url, m.form, 'small', m.small.length, m.sideways ? 'SIDEWAYS' : '', m.errors.length ? 'ERR ' + m.errors[0].slice(0, 100) : '');
      } catch (e) { console.log(form, name, 'FAILED', e.message.split('\n')[0]); }
    }
    await p.context().close();
  }
} finally {
  await Deno.writeTextFile(`${SHOTS}/${SUB}/measure.json`, JSON.stringify(out, null, 1));
  await dev.close();
}

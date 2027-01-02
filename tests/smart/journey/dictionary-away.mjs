// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DICTIONARY WHILE THE PAIRED COMPUTER GOES SILENT (stopped, so that it neither answers nor refuses): a file copied
   from it, cut and gone on with, and what the device still reads alone.  Two real installs, paired as a person pairs. */
import { ROOT, PY } from '../../lib/applaunch.mjs';
import { journey } from '../journey.mjs';

const SET = "import sqlite3,sys\nc=sqlite3.connect(sys.argv[1]);c.execute(\"UPDATE meta SET value=? WHERE key=?\",sys.argv[2:]);c.commit()";
async function py(...args) {
  const r = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'null', stderr: 'piped'}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr));
}
const folder = () => `${Deno.env.get('TMPDIR') || '/tmp'}/dj-${crypto.randomUUID().slice(0, 8)}`;
const names = d => [...Deno.readDirSync(d)].map(e => e.name).filter(n => n.endsWith('.db'));
async function same(a, b) {
  const [x, y] = [await Deno.readFile(a), await Deno.readFile(b)];
  return x.length === y.length && x.every((v, i) => v === y[i]);
}
const oneLine = async l => (await l.innerText()).replace(/\s+/g, ' ');

journey('dictionary: a file copied from the paired computer, which goes silent mid-way', {install: 'app', form: 'phone', device: async () => {
  const run = folder();
  await py('tests/dictdoor_harness.py', 'fixture', run + '/partner/dict');
  await py('-c', SET, run + '/partner/dict/it.own.wiktionary.db', '1', 'rules');          // as if built by older rules
  await Deno.mkdir(run + '/device/dict', {recursive: true});
  return {tree: 'empty', limits: true, partner: true, run, env: {OWNCOPY_PIECE: '8192', OWNCOPY_WAIT: '3'}, partnerEnv: {OWNCOPY_SLOW: '0.25'}};
}}, async t => {
  const {dev} = t, p = t.page, FA = '/dict/fa.own.wiktionary.db', here = dev.tree + FA, there = dev.run + '/partner' + FA;
  const paired = await dev.pair(); t.eq([paired.status, paired.body.error || paired.body.said || ''], [200, ''], 'the two are paired');
  const me = (await dev.partnerPost('/settings/api/devices/state')).body.this, PC = me.name;
  const copies = async lang => (await t.get('/dictionary/api/copies?lang=' + lang)).keys[lang + '.wiktionary'];
  const copy = async key => { const r = await dev.devicePost('/dictionary/api/copy', {key, computer: (await copies(key.slice(0, 2))).from[0].id});
    if (r.status !== 200) return r.body;
    let st; await t.until(key + ' done with', async () => { st = ((await t.get('/dictionary/api/copying')).copying || {})[key] || {}; return ['done', 'refused', 'stopped'].includes(st.state); });
    return st; };
  const said = r => r.said || r.error || '';

  const offered = (await copies('fa')).from;
  t.eq(offered.map(r => [r.name, r.size, r.refused || '']), [[PC, (await Deno.stat(there)).size, '']], 'the computer\'s Persian file is offered, with its size');
  t.has((await copies('it')).from[0].refused, 'older rules', 'its Italian one, built by older rules, is refused in words');
  t.has(said(await copy('it.wiktionary')), 'older rules', 'and so it is when asked for');

  const openFa = async () => {
    await p.goto(t.base + '/m/settings/reading/');
    await p.waitForSelector('[data-lang-card="fa"] [data-item="own:fa.wiktionary"]', {state: 'attached'});
    await p.evaluate(() => { for (let e = document.querySelector('[data-lang-card="fa"]'); e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true; });
    return p.locator('[data-lang-card="fa"] [data-item="own:fa.wiktionary"]');
  };
  let row = await openFa();
  await row.locator('[data-oc-from]').waitFor();
  const get = await oneLine(row.locator('[data-oc-from]'));
  t.ok(get.startsWith('Get it from ' + PC + ' · ') && / KB$/.test(get), 'the row offers it from the computer, with the size', get);
  t.eq(await row.locator('[data-get]').count(), 1, 'beside the Get of the source');
  await row.locator('[data-oc-from]').click();
  const ask = await oneLine(row.locator('[data-oc-ask]'));
  t.has(ask, /\d+ KB will be copied from /, 'it asks first: how much is copied');
  t.has(ask, /This device has .* free/, 'and the room the device has');
  await row.locator('[data-oc-yes]').click();
  await p.waitForSelector('[data-owncopy="fa.wiktionary"] [data-oc-state="copying"] .oc-bar');
  t.eq(await p.evaluate(() => { const s = document.querySelector('[data-owncopy="fa.wiktionary"] [data-oc-state="copying"]');
    return [/KB of \d+ KB, from/.test(s.textContent), !!s.querySelector('[data-oc-stop]')]; }), [true, true], 'under way: how far and from whom, a bar and Stop');
  await t.until('some of it copied', async () => ((((await t.get('/dictionary/api/copying')).copying || {})['fa.wiktionary'] || {}).done || 0) >= 16384);
  dev.partnerAway();
  try {
    await p.waitForSelector('[data-owncopy="fa.wiktionary"] [data-oc-state="stopped"]');
    const cut = await oneLine(p.locator('[data-owncopy="fa.wiktionary"] [data-oc-state="stopped"]'));
    t.has(cut, PC + ' stopped answering after', 'the computer silent mid-way: the row says who stopped, and after how much');
    t.has(cut, 'Continue from', 'and offers to go on');
    t.eq(names(dev.tree + '/dict'), [], 'nothing of a cut copy is among the dictionaries');
  } finally { dev.partnerBack(); }
  const at = (await t.get('/dictionary/api/copying')).copying['fa.wiktionary'].done;
  const again = p.waitForEvent('load');
  await p.locator('[data-owncopy="fa.wiktionary"] [data-oc-cont]').click();
  await again;                                                              // done: the page is drawn again
  const st = (await t.get('/dictionary/api/copying')).copying['fa.wiktionary'] || {};
  t.ok(st.state === 'done' && st.resumed_from >= at - 8192, 'it goes on from where it stopped', [at, st]);
  t.ok(await same(here, there), 'and the file is the computer\'s, byte for byte');
  row = await openFa();
  await row.locator('[data-drop]').waitFor();
  t.eq(await row.locator('[data-oc-from]').count(), 0, 'the row has Remove, and no copy of the same file');

  t.eq([(await copies('fa')).from[0].newer, (await copies('fa')).source_newer], [false, false], 'the same file is not called newer');
  await py('-c', SET, here, '20251101', 'revision');
  t.eq([(await copies('fa')).from[0].newer, (await copies('fa')).source_newer], [true, true], 'an older one here: the computer\'s and the source\'s are newer');

  dev.partnerAway();
  try {
    await p.goto(t.base + '/dictionary/fa/?q=' + encodeURIComponent('دست'));
    await p.waitForSelector('.dd-hits a.dd-head');
    const hit = await oneLine(p.locator('main'));
    t.has(hit, 'Persian Wiktionary', 'the computer away: the word is found in the copied file, under its source');
    t.has(hit, 'CC BY-SA 4.0', 'and its licence');
  } finally { dev.partnerBack(); }

  await Deno.remove(here);
  const sum = [...new Uint8Array(await crypto.subtle.digest('SHA-256', await Deno.readFile(there)))].map(x => x.toString(16).padStart(2, '0')).join('');
  const home = (await (async () => { for (const h of [dev.tree + '/config/sync', dev.tree + '/root/config/sync']) try { await Deno.stat(h); return h; } catch { /* the other */ } })()) + '/owncopy';
  await Deno.mkdir(home, {recursive: true});
  await Deno.writeFile(`${home}/fa.wiktionary.${sum}.part`, new Uint8Array(offered[0].size));
  t.has(said(await copy('fa.wiktionary')), 'damaged', 'every byte here and none of them right: said to be damaged');
  t.eq([names(dev.tree + '/dict'), [...Deno.readDirSync(home)].filter(e => e.name.startsWith('fa.wiktionary.')).length], [[], 0], 'and nothing of it is kept');

  const from = (await copies('it')).from[0].id;
  await dev.partnerPost('/settings/api/devices/switches', {accept: false});
  t.eq((await copies('fa')).from, [], 'a computer that accepts no jobs offers nothing');
  const no = await dev.devicePost('/dictionary/api/copy', {key: 'fa.wiktionary', computer: from});
  let end = no.body;
  if (no.status === 200) await t.until('the refusal', async () => (end = (await t.get('/dictionary/api/copying')).copying['fa.wiktionary'] || {}).state === 'refused');
  t.has(said(end), 'accept jobs', 'and gives nothing, saying why');
});

const LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
journey('dictionary: a translation made on the paired computer is still here when it goes silent', {install: 'app', form: 'phone', device: async () => {
  const run = folder(), fix = ROOT + '/tests/fixtures/translators';
  await py('tests/dictdoor_harness.py', 'fixture', run + '/device/dict');
  await Deno.mkdir(run + '/partner/dict', {recursive: true});
  return {tree: 'empty', limits: true, partner: true, run, env: {PARSEH_TRANSLATORS: fix + '/pageline.py'},
    partnerEnv: {PARSEH_TRANSLATORS: fix + '/fixedline.py', PARSEH_FIXEDLINE_PAIRS: 'it-en,en-it'}};
}}, async t => {
  const {dev} = t, p = t.page;
  const paired = await dev.pair(); t.eq([paired.status, paired.body.error || paired.body.said || ''], [200, ''], 'the two are paired');
  await p.goto(t.base + '/dictionary/it/?q=casa');
  await p.locator('.dd-hits a.dd-head').first().click();
  await p.locator('[data-dd-translate]').click();
  const send = p.locator('[data-dd-send] [data-pc]').first();
  t.eq(await send.innerText(), 'Send to ' + (await dev.partnerPost('/settings/api/devices/state')).body.this.name, 'no translator on the device: the page offers to send it to the computer, by its name');
  await send.click();
  await p.waitForSelector('[data-dd-mt] >> nth=1');
  t.eq((await p.locator('[data-dd-mt]').allInnerTexts()).map(x => [x.includes(LINE), x.includes('machine translation')]), [[true, true], [true, true]], 'the computer\'s lines come back, each said to be a machine translation');
  t.eq([...Deno.readDirSync(dev.tree + '/root/dictionary/it')].length, 1, 'and are kept in the device\'s own folder');
  dev.partnerAway();
  try {
    await p.reload();
    await p.waitForSelector('[data-dd-mt]');
    const lines = await p.locator('[data-dd-mt]').allInnerTexts();
    t.eq(lines.map(x => x.includes(LINE)), [true, true], 'the entry is read from the device\'s file, with the computer\'s two lines kept');
    await p.goto(t.base + '/dictionary/fa/?q=' + encodeURIComponent('کتاب‌ها'));
    await p.waitForSelector('.dd-hits a.dd-head');
    t.has(await oneLine(p.locator('.dd-hits li').first()), '-hā taken off', 'and a Persian plural is found by its endings');
  } finally { dev.partnerBack(); }
});

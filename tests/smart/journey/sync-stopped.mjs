// SPDX-License-Identifier: GPL-3.0-or-later
/* TWO PAIRED COMPUTERS, ONE OF THEM SILENT, THEN KILLED: a real process stopped by the system shows what the other is told, and what is
   on the disk after it (lib/syncpeer.py, lib/syncexchange.py's journal, lib/syncjobs.py).  The rules themselves are functions'. */
import { journey } from '../journey.mjs';
import { computer, pair, put, read, there } from '../sync-two.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), BOOK = 'books/italian/mini-it';
const FAKE = {deadline: 6, real_reader: true, hold_build: '{tree}/hold'};
async function shelf(tree) {
  await Deno.mkdir(`${tree}/root/${BOOK}`, {recursive: true});
  for (const f of Deno.readDirSync(`${ROOT}/tests/fixtures/${BOOK}`)) if (f.isFile && !f.name.startsWith('.')) await Deno.copyFile(`${ROOT}/tests/fixtures/${BOOK}/${f.name}`, `${tree}/root/${BOOK}/${f.name}`);
}

journey('sync: the other computer is silent, or is killed', {install: computer({...FAKE, caps: {latex: true, reader: true}}, {SYNC_APPLY_HOLD: '1'})}, async t => {
  const {A, B, end} = await pair(t, {...FAKE, caps: {latex: false, reader: true}}, shelf);
  try {
    const gate = A.tree + '/hold', pdf = () => read(`${B.tree}/root/${BOOK}/main.pdf`), partner = async () => (await B.dev('state')).partners.find(p => p.id === A.id);
    const kept = async id => { try { return [...Deno.readDirSync(`${A.tree}/config/sync/jobs/${id}`)].length; } catch { return 0; } };
    const build = async (what, ...holds) => { for (const h of ['', ...holds]) await put(gate + h); const id = await B.lend(`/${BOOK}/__build`, {what: 'pdf'}); await t.until(what, () => there(gate + '.held')); return id; };

    // killed in the middle of writing what B sent
    const says = async c => { try { const d = await c.dev('state', {progress: true}); return (d.progress || d).work.filter(w => w.what === 'sync'); } catch { return []; } };
    await t.until('their first sync over', async () => await there(`${A.tree}/root/${BOOK}/ch1.tex`) && !(await says(A)).length && !(await says(B)).length);
    await put(A.tree + '/recover-delay', '3'); await put(A.tree + '/hold-apply', 'doc:');
    const made = await B.ask('/studio/api/docs', {markdown: '---\ntitle: Made on B\nlanguage: italian\n---\n\nUna frase.\n'});
    t.eq(made.status, 201, 'a document made on B');
    await t.until('A is writing it', () => there(A.tree + '/apply-held'));
    const before = (await says(A)).map(w => w.id), seen = {A: [], B: []};
    t.eq(before.length, 1, 'one line says that they sync');
    const doc = () => { for (const l of Deno.readDirSync(A.tree + '/library')) if (l.isDirectory) for (const d of Deno.readDirSync(`${A.tree}/library/${l.name}`)) if (/made-on-b/i.test(d.name)) return there(`${A.tree}/library/${l.name}/${d.name}/source.md`); return false; };
    await t.srv.down({signal: 'SIGKILL'});
    await t.srv.up();
    await t.until('the document cut in its writing is on A, and both have finished', async () => {
      const now = {A: await says(A), B: await says(B)};
      for (const c of 'AB') seen[c].push(...now[c]);
      return await doc() && !now.A.length && !now.B.length;
    });
    t.eq([await there(A.tree + '/config/sync/applying.json'), [...new Set(seen.A.map(w => w.id))]], [false, before], 'killed while it wrote: it finishes at its start, on the same line');
    t.ok(seen.A.some(w => w.phase === 'recovering') && seen.B.some(w => w.phase === 'recovering'), 'and both say that it is finishing', [seen.A.map(w => w.phase), seen.B.map(w => w.phase)]);

    // silent, as a computer asleep
    let id = await build('A has begun the build');
    t.srv.pause();
    await t.until('the build given back', async () => (await B.job(id)).state === 'waiting');
    t.has((await B.job(id)).say, 'does not answer', 'a computer asleep: the job is given back, and why is said');
    await B.dev('sync-now', {partner: A.id});
    await t.until('B says that A is not there', async () => (await partner()).reachable === false);
    t.eq((await B.job(id)).state, 'waiting', 'with nobody to do it, it waits and does not fail');
    t.srv.resume();
    await Deno.remove(gate);
    await t.until('the build over', async () => (await B.job(id)).state === 'done');
    t.has(await pdf(), A.id, 'awake again, it does the work, and B has what it made');
    await t.until('nothing kept for a job that is over', async () => !await kept(id));

    // killed between keeping what it made and saying so
    await Deno.remove(gate + '.held'); await Deno.remove(`${B.tree}/root/${BOOK}/main.pdf`);
    id = await build('A has begun another', '.keep');
    await Deno.remove(gate);
    await t.until('A holds what it made', () => there(gate + '.keep.at'));
    t.ok(await kept(id) > 0, 'what it made is kept until it is fetched');
    await put(gate);                             // offered again, it is held before it makes anything
    await t.srv.down({signal: 'SIGKILL'});
    await t.srv.up();
    await t.until('nothing of it is left on A', async () => !await kept(id));
    for (const h of ['.keep', '']) await Deno.remove(gate + h);
    await t.until('the job done again', async () => (await B.job(id)).state === 'done');
    t.has(await pdf(), A.id, 'killed with its work ready: it does it again, and B has it');

    // taken off while it sleeps
    B.srv.pause();
    const off = await A.dev('remove', {id: B.id});
    t.eq([off.removed, off.told, /did not answer/.test(off.why), (await A.dev('state')).partners], [true, false, true, []], 'a computer that sleeps is taken off all the same, and it is said that it was not told');
  } finally { await end(); }
});

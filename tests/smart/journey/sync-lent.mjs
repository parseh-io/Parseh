// SPDX-License-Identifier: GPL-3.0-or-later
/* GLOSSING LENT TO ANOTHER COMPUTER, WHICH IS KILLED, SILENT, OR GOES ON ALONE (lib/syncjobs.py _taken_up, lib/tasks.py): only real
   processes show that the work of a killed computer goes on after its start, as the same task.  The work is held at a sentence
   (tests/glossjob_harness.py held_at), so what A is doing when the job is offered again is forced. */
import { journey } from '../journey.mjs';
import { computer, pair, put, read } from '../sync-two.mjs';

const ROOT = new URL('../../..', import.meta.url).pathname.replace(/\/$/, ''), LAST = 60;       // more than one landing long (glossjob.BATCH)
const NAMES = ['one', 'two', 'three'], book = (tree, n) => `${tree}/root/books/persian/${n}`;
const python = async (code, ...args) => {
  const r = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args: ['-c', `import json, os, sys\nsys.path.insert(0, 'tests')\nimport paths; paths.put()\nimport texwrite as X\n${code}`, ...args], cwd: ROOT}).output();
  if (!r.success) throw Error(new TextDecoder().decode(r.stderr));
  return new TextDecoder().decode(r.stdout);
};
/* the Persian fixture book three times, every gloss taken off, its reader made */
const shelf = tree => python(`
import shutil, mobile_harness
from pathlib import Path
for d in map(Path, sys.argv[1:]):
    shutil.copytree('tests/fixtures/books/persian/mini-fa', d, ignore=shutil.ignore_patterns('reader', '*.pdf', '*.aux', '*.log', '*.toc', 'glossing.json'))
    p = str(d / 'ch1.tex')
    for k, r in enumerate(X.read_chunks(p)):
        if r['macro'] != 'chp':
            X.edit_chunk(p, k, {f: '' for f in ('en', 'tr', 'voc', 'kana') if f in r['fields']})
    mobile_harness.built_reader(d)`, ...NAMES.map(n => book(tree, n)));
const glossed = d => python(`print(sum(1 for r in X.read_chunks(sys.argv[1] + '/ch1.tex') if r['macro'] != 'chp' and r.get('en')))`, d).then(Number);

journey('sync: glossing lent to a computer that is killed, or silent', {install: computer({deadline: 3, gloss: .02, hold: '{tree}/hold', caps: {reader: true}})}, async t => {
  const {A, B, end} = await pair(t, {deadline: 3, gloss_none: true, caps: {reader: true}}, shelf);
  try {
    const hold = n => n === null ? Deno.remove(A.tree + '/hold') : put(A.tree + '/hold', String(n));
    const tasks = async () => { const out = []; const dir = A.tree + '/config/tasks'; try { for (const f of Deno.readDirSync(dir)) if (f.name.endsWith('.json')) { const x = JSON.parse(await read(`${dir}/${f.name}`) || 'null'); if (x?.kind === 'gloss') out.push(x); } } catch { /* none yet */ } return out; };
    let n = 0, seen = [], id, old = [];
    const task = async () => (await tasks()).filter(x => !old.includes(x.id));
    const look = async () => { const j = await B.job(id), now = [j.state, j.say]; if (String(seen.at(-1)) !== String(now)) seen.push(now); return j; };
    const lend = async () => { old = (await tasks()).map(x => x.id); seen = []; id = await B.lend(`/books/persian/${NAMES[n]}/reader/__glossjob/start`, {first: 0, last: LAST}); };
    const taken = async since => t.until('taken again', async () => { await look(); return (await A.doing(id)).at > since; });
    const over = async (what, tid) => {
      const j = await (async () => { let j; await t.until(what + ': over', async () => { j = await look(); return !['waiting', 'taken'].includes(j.state); }); return j; })();
      const made = await task(), d = book(B.tree, NAMES[n++]);
      t.eq([j.state, made.map(x => [x.id, x.state])], ['done', [[tid, 'done']]], `${what}: it is done, by the one task that began it`);
      await t.until(what + ': the glosses on B', async () => await glossed(d) === j.result.landed.filled);
      t.eq([j.result.landed.completed, j.result.landed.replaced, j.result.landed.filled > LAST / 2], [0, 0, true], `${what}: each piece is written once`);
    };
    const at = async (k, what) => { let x; await t.until(what, async () => { await look(); x = (await task())[0]; return x && (x.done || 0) === k && x.state === 'running'; }); return x; };

    // killed, and away for longer than a job is waited for
    await hold(8); await lend();
    let mine = await at(8, 'eight sentences glossed, and held');
    t.ok(mine.landed.filled > 0, 'the first of them are in the book', mine.landed);
    await t.srv.down({signal: 'SIGKILL'}); await hold(0);
    await t.until('given back', async () => (await look()).state === 'waiting');
    let since = Date.now() / 1000;
    await t.srv.up(); await taken(since);
    t.eq((await task()).map(x => [x.id, ['running', 'waiting'].includes(x.state)]), [[mine.id, true]], 'started again it goes on with what it was doing');
    await hold(1);
    await t.until('B is told that it goes on', async () => { const j = await look(); return j.state === 'taken' && /Glossing — /.test(j.say); });
    await hold(null);
    await over('killed', mine.id);
    t.ok(seen.some(([s, w]) => s === 'waiting' && /does not answer/.test(w)), 'killed: B was told that it did not answer', seen);
    t.eq(seen.filter(([s]) => ['failed', 'cancelled'].includes(s)), [], 'killed: and never that it failed');

    // silent, given back, and awake again before the sentence in hand is over
    await hold(0); await lend();
    mine = await at(0, 'A at the first sentence, and held');
    t.srv.pause();
    await t.until('given back again', async () => (await look()).state === 'waiting');
    since = Date.now() / 1000;
    t.srv.resume(); await taken(since);
    await t.until('its task is told to stop', async () => (await task())[0].asked === 'stop');
    await hold(null);
    await over('silent', mine.id);

    // killed, and it ends the work by itself before B asks again
    await hold(0); await lend();
    mine = await at(0, 'A at the first sentence again, and held');
    B.srv.pause();
    await t.srv.down({signal: 'SIGKILL'}); await hold(null);
    since = Date.now() / 1000;
    await t.srv.up();
    await t.until('A ended it by itself', async () => (await task())[0].state === 'done');
    t.ok((await A.doing(id)).at < since, 'nobody had offered it again');
    B.srv.resume();
    await over('ended alone', mine.id);
  } finally { await end(); }
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* The JavaScript half of tests/smart/run.py, which starts it: the function tests (fn/*.mjs) and the page tests
   (page/*.mjs), all in one process and, for the pages, one browser.  Internal: under tests/.
     deno run -A run.mjs list <files...>                       {"tests": [{file, name, kind, scene}]}
     deno run -A run.mjs play <line> <jobs.json> <out.json>    jobs: {many, files, jobs: [{test, file, faults?, cover?}]} */
import * as stage from './stage.mjs';
import * as fns from './fn.mjs';

const [verb, ...rest] = Deno.args, LINES = Deno.env.get('PARSEH_SMART_LINES');       // (run.py wrote())
async function read(files) {
  for (const f of files) {
    stage.current.file = fns.current.file = f;
    await import(`${stage.ROOT}/tests/smart/${f}`);
  }
}
if (verb === 'list') {
  await read(rest);
  const tests = [...fns.FNS.map(t => ({file: t.file, name: t.name, kind: 'A', src: String(t.fn)})), ...stage.TESTS.map(t => ({file: t.file, name: t.name, kind: 'B', scene: t.opts.scene, src: String(t.fn)}))];
  console.log('TESTS ' + JSON.stringify(tests));
} else {
  const [line, what, out] = rest, {many, files, jobs} = JSON.parse(await Deno.readTextFile(what)), said = [];
  await read(files);
  // each is written down as it ends: what was played is not lost if this process stops
  const write = (j, kind, t0, checks) => { said.push({job: j.job, file: j.file, test: j.test, kind, checks, cover: checks.cover, ms: performance.now() - t0}); Deno.writeTextFileSync(out + '.l', JSON.stringify(said.at(-1)) + '\n', {append: true}); if (LINES) { const {cover: _, job: __, ...x} = said.at(-1); Deno.writeTextFileSync(LINES, JSON.stringify(x) + '\n', {append: true}); } };
  // an error of a step that nobody waited for has no test to be told by; it is told all the same, and the others go on
  const now = new Set(), lost = [];
  const orphan = e => { e.preventDefault(); lost.push('one of these tests began something and did not wait for it: ' + [...now].join('; ') + '\n' + String(e.reason && e.reason.stack || e.reason).split('\n').slice(0, 8).join('\n')); };
  const pages = [], told = () => { try { Deno.writeTextFileSync(out + '.n', String(said.length)); } catch (_) { /* the run is over */ } };
  for (const j of jobs) {
    const page = stage.TESTS.find(t => t.file === j.file && t.name === j.test);
    if (page) { pages.push([page, j]); continue; }
    const t0 = performance.now();
    if (!j.faults) { write(j, 'A', t0, await fns.playFn(fns.FNS.find(t => t.file === j.file && t.name === j.test))); continue; }
    // the file read again, with the fault in the script it reads
    const n = fns.FNS.length;
    fns.broken.faults = j.faults;
    fns.current.file = j.file;
    try { await import(`${stage.ROOT}/tests/smart/${j.file}?broken=${j.job}`); write(j, 'A', t0, await fns.playFn(fns.FNS.slice(n).find(t => t.name === j.test))); }
    catch (e) { write(j, 'A', t0, [{name: 'the test ran to its end', ok: false, seen: String(e)}]); }
    fns.FNS.length = n; fns.broken.faults = [];
  }
  if (pages.length) {
    await stage.openBrowser();
    globalThis.addEventListener('unhandledrejection', orphan);      // (while tests play, each of which says its own end: below)
    await Promise.all(Array.from({length: many}, async () => {
      for (let x; (x = pages.shift());) { const [t, j] = x, t0 = performance.now(), name = j.file + ' · ' + j.test; now.add(name); write(j, 'B', t0, await stage.play(t, line, j.faults || [], j.cover).catch(e => [{name: 'the test ran to its end', ok: false, seen: String(e && e.stack || e).slice(0, 2500)}])); now.delete(name); told(); }
    }));
    globalThis.removeEventListener('unhandledrejection', orphan);
    await stage.closeBrowser();
  }
  if (lost.length && said.length) said.at(-1).checks.push({name: 'no error is left that no test waited for (this is the last test, not always the one)', ok: false, seen: lost.join('\n\n').slice(0, 4000)});
  await Deno.writeTextFile(out, JSON.stringify(said));
}
Deno.exit(0);

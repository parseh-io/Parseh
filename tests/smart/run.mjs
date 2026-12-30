// SPDX-License-Identifier: GPL-3.0-or-later
/* The JavaScript half of tests/smart/run.py, which starts it: the function tests (fn/*.mjs) and the page tests
   (page/*.mjs), all in one process and, for the pages, one browser.  Internal: under tests/.
     deno run -A run.mjs list <files...>                       {"tests": [{file, name, kind, scene}]}
     deno run -A run.mjs play <line> <out.json> <at once> <faults.json or -> <only: a word, or -> <files...> */
import * as stage from './stage.mjs';
import * as fns from './fn.mjs';

const [verb, ...rest] = Deno.args;
async function read(files) {
  for (const f of files) {
    stage.current.file = fns.current.file = f;
    await import(`${stage.ROOT}/tests/smart/${f}`);
  }
}
if (verb === 'list') {
  await read(rest);
  const tests = [...fns.FNS.map(t => ({file: t.file, name: t.name, kind: 'A'})), ...stage.TESTS.map(t => ({file: t.file, name: t.name, kind: 'B', scene: t.opts.scene}))];
  console.log('TESTS ' + JSON.stringify(tests));
} else {
  const [line, out, many, broken, only, ...files] = rest;
  if (broken !== '-') stage.faults.push(...JSON.parse(await Deno.readTextFile(broken)));
  const said = [], keep = t => only === '-' || JSON.parse(only).includes(t.name);
  await read(files);
  for (const t of fns.FNS.filter(keep)) { const t0 = performance.now(); said.push({file: t.file, test: t.name, kind: 'A', checks: await fns.playFn(t), ms: performance.now() - t0}); }
  const todo = stage.TESTS.filter(keep);
  if (todo.length) {
    await stage.openBrowser();
    await Promise.all(Array.from({length: +many}, async () => {
      for (let t; (t = todo.shift());) { const t0 = performance.now(); said.push({file: t.file, test: t.name, kind: 'B', checks: await stage.play(t, line), ms: performance.now() - t0}); }
    }));
    await stage.closeBrowser();
  }
  await Deno.writeTextFile(out, JSON.stringify(said));
}
Deno.exit(0);

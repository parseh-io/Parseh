// SPDX-License-Identifier: GPL-3.0-or-later
/* Every journey (journey.mjs) of journey/, one after another; journeys.py starts this.  Internal: under tests/. */
import { JOURNEYS, current, play } from './journey.mjs';

const [out, ...words] = Deno.args, here = new URL('journey/', import.meta.url), said = [], LINES = Deno.env.get('PARSEH_SMART_LINES');       // (run.py wrote())
for (const f of [...Deno.readDirSync(here)].map(f => f.name).filter(f => f.endsWith('.mjs') && (!words.length || words.some(w => f.includes(w)))).sort()) {
  current.file = 'journey/' + f;
  await import(new URL(f, here).href);
}
for (const j of JOURNEYS) {
  const t0 = performance.now(), checks = await play(j), ms = performance.now() - t0;
  // (that no page threw is asked of every journey: one that asked no more, and says why, was not run here)
  const none = checks.notRun.length && checks.every(c => c.ok && c.name === 'the page threw no error');
  said.push({file: j.file, test: j.name, kind: 'C', checks: none ? [] : checks, notRun: checks.notRun, ms});
  for (const to of [out + '.l', LINES]) if (to) Deno.writeTextFileSync(to, JSON.stringify(said.at(-1)) + '\n', {append: true});       // as it ends: nothing said is lost
  console.log(`${none ? 'NOT RUN' : checks.every(c => c.ok) ? 'green' : 'RED  '} ${j.name} (${(ms / 1000).toFixed(1)} s)`);
}
await Deno.writeTextFile(out, JSON.stringify(said));
Deno.exit(0);

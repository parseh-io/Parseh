// SPDX-License-Identifier: GPL-3.0-or-later
/* A START OVER WHAT A KILLED PARSEH LEFT: only a real start shows that the work left open is read before the first answer
   (an app's shell lets Parseh stop when that one says nothing is going on), and that the sweep of .tmp/ is one of its steps. */
import { journey } from '../journey.mjs';

const KEY = 'smart-test-key-0123456789abcdefghijklmnopqrs', [OPEN, WAITS, LOST] = ['a', 'b', 'c'].map(x => x.repeat(16));
const left = (id, kind, more = {}) => ({id, kind: 'fetch', state: 'running', line: 'Fetching', label: 'Fetching a film', done: 2, total: 5, at: Date.now() / 1000 - 60, expect: null, act: 'download', resume: {kind}, ...more});
const exists = p => Deno.stat(p).then(() => true, () => false);

async function build(tree) {
  await Deno.mkdir(tree + '/config/tasks', {recursive: true});
  for (const r of [left(OPEN, 'slow-resume'), left(WAITS, 'slow-resume', {state: 'waiting', waiting: 'waiting for Wi-Fi', unmetered: true}), left(LOST, 'nobody-goes-on-with-this')])
    await Deno.writeTextFile(`${tree}/config/tasks/${r.id}.json`, JSON.stringify(r));
  await Deno.mkdir(tree + '/root/.tmp/half-a-backup', {recursive: true});
  await Deno.writeTextFile(tree + '/root/.tmp/just-now', '');
  await Deno.utime(tree + '/root/.tmp/half-a-backup', new Date('2020-01-01'), new Date('2020-01-01'));
}

journey('core: Parseh starts over the work and the files a killed one left', {install: {harness: 'tests/appmode_harness.py', args: ['serve', '{tree}', '{port}'], build, ready: '/m/',
  env: {PARSEH_APP: 'android', PARSEH_APP_KEY: KEY, PARSEH_APP_DEVICE: 'smart-device', PARSEH_APP_NAME: 'Smart device', PARSEH_APP_PORT: '{port}', APPTEST_SLOW_RESUMER: 'slow-resume:600'}}}, async t => {
  const get = async p => (await fetch(t.base + p, {headers: {Cookie: 'parseh_app_key=' + KEY}})).json();
  const first = await get('/__work');
  t.eq([first.busy, first.work.map(w => [w.id, w.resumed]).filter(w => [OPEN, WAITS, LOST].includes(w[0])).sort()], [true, [[OPEN, true], [WAITS, true]]], 'the first answer has the work left open and the work left waiting, once each');
  const lost = async () => JSON.parse(await Deno.readTextFile(`${t.srv.tree}/config/tasks/${LOST}.json`));
  await t.until('what nothing goes on with closed', async () => (await lost()).state === 'stopped');
  t.eq((await lost()).line, 'Stopped when Parseh closed — 40 % was done', 'and it says why');
  await t.until('the old half-made backup cleared away', async () => !await exists(t.srv.tree + '/root/.tmp/half-a-backup'));
  t.ok(await exists(t.srv.tree + '/root/.tmp/just-now'), 'what was staged a moment ago stays');
});

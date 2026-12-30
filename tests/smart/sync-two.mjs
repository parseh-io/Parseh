// SPDX-License-Identifier: GPL-3.0-or-later
/* TWO REAL COMPUTERS PAIRED, for the journeys sync-*.mjs: tests/sync_harness.py twice, each in its own tree.  The journey's own
   server is A, which works; B asks it.  What of A's work is stood in for, and where it is held: `fake` (sync_harness's SYNC_JOBS_FAKE);
   "{tree}" in it is that computer's folder. */
import { startServer } from '../lib/server.mjs';

const program = `
import os, runpy, sys
TREE, PORT = sys.argv[1:3]
os.environ["SYNC_JOBS_FAKE"] = os.environ["SYNC_JOBS_FAKE"].replace("{tree}", TREE)
sys.argv = ["sync_harness.py", "serve", TREE, PORT]
runpy.run_path(os.path.abspath("tests/sync_harness.py"), run_name="__main__")
`;
export const computer = (fake, env = {}, build = null) => ({program, args: ['{tree}', '{port}'], ready: '/__version', build,
  env: {SYNC_JOBS_FAKE: JSON.stringify({caps_ttl: 1, timeout: 4, ...fake}), PARSEH_PARENT_PID: String(Deno.pid), ...env}});

export async function read(path) { try { return await Deno.readTextFile(path); } catch { return null; } }
export const there = path => Deno.stat(path).then(() => true, () => false);
/* written whole: who watches it never reads half */
export const put = async (path, text = '') => { await Deno.writeTextFile(path + '.new', text); await Deno.rename(path + '.new', path); };

/* B started, and paired with A by the code A shows, as a person does it; end() stops it */
export async function pair(t, fake, build, env) {
  const who = srv => ({srv, tree: srv.tree,
    ask: async (path, body) => { const r = await fetch(srv.base + path, body && {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)}); return {status: r.status, ...await r.json()}; }});
  const A = who(t.srv), B = who(await startServer({ms: 90000, guard: false, ...computer(fake, env, build)}));
  try {
    for (const c of [A, B]) {
      c.dev = (what, body = {}) => c.ask('/settings/api/devices/' + what, body);
      await t.until('a computer has its key', async () => (await c.dev('state')).this?.key);
      c.id = (await c.dev('state')).this.install;
      await Deno.mkdir(c.tree + '/config/sync', {recursive: true});
      await put(c.tree + '/config/sync/jobs-switches.json', JSON.stringify(c === A ? {send: false, accept: true} : {send: true}));
    }
    const offer = await A.dev('pair-start');
    const got = await B.dev('pair-enter', {code: offer.said, address: '127.0.0.1:' + A.srv.port, fingerprint: offer.fingerprint});
    t.eq([got.status, got.partner?.id], [200, A.id], 'paired by the code');
  } catch (e) { await B.srv.stop(); throw e; }
  B.job = async id => { const j = await B.ask('/__jobs/state?id=' + id); return {state: j.state, say: j.say || '', result: j.result}; };
  B.lend = async (path, body) => { const r = await B.ask(path, {...body, send_to: A.id}); t.eq(r.status, 202, 'lent: ' + path); return r.job.id; };
  /* the job A was given, as A's disk has it */
  A.doing = async id => (JSON.parse(await read(A.tree + '/config/sync/jobs.json') || '{}').doing || {})[id] || {};
  return {A, B, end: async () => { try { B.srv.resume(); } catch { /* not held */ } await B.srv.stop(); }};
}

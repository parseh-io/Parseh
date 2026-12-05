// SPDX-License-Identifier: GPL-3.0-or-later
/* EVERY /__work ANSWER OF ONE INSTALL, WRITTEN DOWN (a0.7.5, P1), for the suites that hold a sync to one record
   from its start to its end: tests/work_record.py in a child process (a snapshot every 0.2 s and the long poll, as
   the shell has them), stopped by a marker file.

     const rec = await recordWork(dev.base, dev.run + '/device-work.jsonl', {key: dev.key});
     const rec = await recordWork('https://127.0.0.1:' + dev.partnerPort, path, {devices: true});   // a computer
     ...
     const lines = await rec.stop();
     const a = analyse(lines);   // {answers, errors, busyFirst, idleAfter: [t…], endBusy, ids: [...], phases: [...]}
*/
import { ROOT, PY } from './applaunch.mjs';

export async function recordWork(base, out, {key = null, devices = false} = {}) {
  const stop = out + '.stop';
  await Deno.remove(stop).catch(() => {});
  const args = ['tests/work_record.py', base, out, '--stop', stop];
  if (key) args.push('--key', key);
  if (devices) args.push('--devices');
  const proc = new Deno.Command(PY, {args, cwd: ROOT, stdout: 'null', stderr: 'inherit'}).spawn();
  return {
    out,
    async lines() {
      try {
        return (await Deno.readTextFile(out)).split('\n').filter(Boolean).map(l => JSON.parse(l));
      } catch (_) { return []; }
    },
    async stop() {
      await Deno.writeTextFile(stop, 'stop');
      const t = setTimeout(() => { try { proc.kill('SIGKILL'); } catch (_) {} }, 45000);
      await proc.status;
      clearTimeout(t);
      return await this.lines();
    },
  };
}

/* The answers that say the state as it was when they came (a0.8.0): the snapshot and the long poll run at once, so a
   snapshot asked a moment before a change can arrive just after the poll's answer that says the change; its cursor
   (<epoch>-<revision>, lib/workstate.py) is then older than one already written, and it is left out -- the state it
   says had already passed (it read as "idle for an instant" at a sync's start, 2 runs in 12 under load). */
function current(answers) {
  const seen = {};
  return answers.filter(x => {
    const m = /^(.*)-(\d+)$/.exec(String(x.cursor || ''));
    if (!m) return true;
    const rev = Number(m[2]);
    if (rev < (seen[m[1]] ?? -1)) return false;
    seen[m[1]] = Math.max(rev, seen[m[1]] ?? -1);
    return true;
  });
}

/* The answers in time order: when the first one showing a record of `what` came, each busy -> idle after it, whether it ended busy,
   the ids of the records of the kinds `what` in the order first seen, and their phases in order (each change). */
export function analyse(lines, what = ['sync']) {
  const answers = current(lines.filter(x => !('error' in x)).sort((a, b) => a.t - b.t));
  const out = {answers: answers.length, errors: lines.length - answers.length, busyFirst: null, idleAfter: [],
               endBusy: false, ids: [], phases: []};
  // ... and up to the answer after the last one that shows it: other work after its end is not its either
  let last = -1;
  answers.forEach((x, i) => { if (x.work.some(w => what.includes(w.what))) last = i; });
  let prev = null;
  for (const [i, x] of answers.slice(0, last + 2).entries()) {
    // the answer after its end counts as idle when the sync is gone from it (other work may have begun there)
    const busy = i <= last ? x.busy : x.work.some(w => what.includes(w.what));
    for (const w of x.work) {
      if (!what.includes(w.what)) continue;
      if (!out.ids.includes(w.id)) out.ids.push(w.id);
      if (out.phases[out.phases.length - 1] !== w.phase) out.phases.push(w.phase);
    }
    // from the first answer that shows the sync: other work before it (the start's own, a0.7.5 P2) is not its
    if (out.busyFirst === null && x.work.some(w => what.includes(w.what))) out.busyFirst = x.t;
    if (out.busyFirst === null) continue;
    if (prev === true && !busy) out.idleAfter.push(x.t);
    prev = busy;
  }
  out.endBusy = !!prev;
  return out;
}

/* A line for the log: what a side's record shows. */
export function said(name, a) {
  return `${name}: ${a.answers} answers (${a.errors} failed while it was down), idle ${a.idleAfter.length} time(s) ` +
         `after the sync first showed, ${a.ids.length} record id(s) ${JSON.stringify(a.ids)}, phases ${a.phases.join(' → ')}`;
}

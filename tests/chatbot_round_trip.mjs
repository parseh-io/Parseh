// SPDX-License-Identifier: GPL-3.0-or-later
/* THE ROUND TRIP WITH A CHATBOT (a0.7.3 P3; docs/chatbot-round-trip.md), DRIVEN:

     deno run --allow-all tests/chatbot_round_trip.mjs          (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)

   A 300-caption video, every way, on the device (the launcher's device, phone and tablet widths, by touch) and on
   the computer (/youtube/add/, the mode off, through tests/appmode_harness.py):

   ON THE DEVICE (/m/videos/add/)
     * the file way: "Send to a chatbot…" hands parseh-prompt-*.md to the share sheet (the launcher's bridge writes
       it down), holding all 300 captions and the closing section that asks for one answer file;
     * parts, for each preset: every part within the preset's size, every caption line in exactly one part, every
       part's fences closed, "[End of part k of n]" on each; a part copied is ticked;
     * the page killed and restored at the prompt step: the same step, the prompt NOT made again (no second
       /youtube/api/prepare), the tick still there;
     * an honest copy: a clipboard that keeps only half (ParsehApp.copyText / pasteText standing in for the shell's)
       -> the part is not ticked and the page says how much arrived;
     * the answer shared to the app: POST /__answers/incoming (as the shell posts it) with captions [0]-[279] ->
       {"open": "/m/videos/add/?answer=…"}; the page opened there holds it, says "280 of 300" and names
       [280]–[299]; "Copy send the missing ones"; the rest PASTED -> added, "300 of 300 — complete"; killed and
       restored: the answer still there; added: on the shelf, every caption glossed;
     * batches: the batches' closing section in the prompt; batch 1 pasted, batch 2 pasted with [55] left out ->
       "Batch 1 of 8 received", "Copy next" asks for batch 3, [55] named; a pasted block cut in the middle is said;
     * a partial answer kept and completed: Check and add with captions missing -> the question; "Ask for the
       missing ones" keeps it; then "Add it with 20 left to gloss" adds it, those captions blank on the shelf;
     * no sideways scroll on the prompt and answer steps at the phone and tablet widths.
   ON THE COMPUTER (/youtube/add/, the app mode off)
     * "send to a chatbot…"/"download the prompt file": the file saved, its closing section; "or copy it in parts"
       with a preset; an answer file DROPPED on the box and one CHOSEN, added; the coverage line; with captions
       missing, "add it with 20 captions left to gloss in the player" adds it. */
import { startDevice, settle, PY, ROOT } from './lib/applaunch.mjs';
import { chromium } from 'npm:playwright-core@1.52.0';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const results = [];
function check(name, ok, detail = '') {
  results.push({name, ok: !!ok, detail});
  console.log((ok ? '  ok   ' : '  FAIL ') + name + (detail && !ok ? ' -- ' + String(detail).slice(0, 600) : ''));
  return !!ok;
}
const HOME = Deno.env.get('HOME');
const RUN = HOME + '/.cache/parseh-tests-tmp/chatbot-round-trip';
try { await Deno.remove(RUN, {recursive: true}); } catch (_) {}
await Deno.mkdir(RUN, {recursive: true});

/* ---------------- the 300-caption video and its answers */
const N = 300;
const CAPS = [...Array(N)].map((_, i) => ({start: i * 3, text: `This is caption number ${i} of the long round trip.`}));
const fmt = s => Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
const TRANSCRIPT = CAPS.map(c => fmt(c.start) + '\n' + c.text).join('\n');
const range = (a, b) => [...Array(b - a)].map((_, k) => a + k);
const json = (idx, video) => JSON.stringify(Object.assign(video ? {video: {level: 'beginner', blurb: 'A long test.'}} : {},
  {captions: idx.map(i => ({i, start: CAPS[i].start, chunks: [{fa: CAPS[i].text, en: 'gloss ' + i}]}))}));
const block = (idx, video) => '```json\n' + json(idx, video) + '\n```';

/* ============================================================== THE DEVICE */
const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev'});
let p = dev.page;
await p.context().grantPermissions(['clipboard-read', 'clipboard-write'], {origin: dev.base});
const TREE = dev.tree + '/root';
const KEYH = {Cookie: 'parseh_app_key=' + dev.key};
async function exists(path) { try { await Deno.stat(path); return true; } catch (_) { return false; } }
async function rect(sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height}; }, sel);
}
async function tap(sel) {
  await p.evaluate(s => { const e = document.querySelector(s); if (e) e.scrollIntoView({block: 'center'}); }, sel);
  await sleep(60);
  const r = await rect(sel);
  if (!r || !r.w) throw Error('nothing to tap: ' + sel + ' on ' + p.url());
  await p.touchscreen.tap(r.x + r.w / 2, r.y + r.h / 2);
  await sleep(150);
}
async function waitFor(fn, arg, ms = 30000, what = '') {
  const t = Date.now();
  for (;;) {
    let v = false;
    try { v = await p.evaluate(fn, arg); } catch (_) {}
    if (v) return v;
    if (Date.now() - t > ms) throw Error('waited ' + ms + ' ms for ' + (what || String(fn)) + ' on ' + p.url());
    await sleep(150);
  }
}
const stepNow = () => p.evaluate(() => { const s = document.querySelector('#flow > [data-step].dk-current'); return s ? s.id : ''; });
async function waitStep(id, ms = 40000) {
  try { await waitFor(i => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id === i; }, id, ms, 'step ' + id); return true; }
  catch (e) { console.log('    (at ' + await stepNow() + ': ' + (await p.evaluate(() => [...document.querySelectorAll('.af-error, #a-line, .dk-dialog, [role=alertdialog]')].map(e => e.textContent).join(' | ')).catch(() => '')) + ')'); return false; }
}
async function next() { await tap('#flow [data-dk=next]'); await sleep(200); }
async function typeIn(sel, text) {
  await p.evaluate(([s, t]) => { const f = document.querySelector(s); f.value = t; f.dispatchEvent(new Event('input', {bubbles: true})); }, [sel, text]);
  await sleep(100);
}
async function fresh(path) {
  await p.goto('about:blank'); await sleep(300);
  for (const k of ['add:video', 'addup:video', 'addtask:video'])
    await fetch(dev.base + '/__drafts/' + encodeURIComponent(k), {method: 'DELETE', headers: KEYH});
  await dev.open(path); await settle(p, 1500);
}
const prepares = [];
p.on('request', r => { if (r.url().includes('/youtube/api/prepare')) prepares.push(Date.now()); });
const answerVal = () => p.inputValue('#v-ans');
const coverText = () => p.evaluate(() => { const c = document.querySelector('#ans-cover'); return c && !c.hidden ? c.innerText : ''; });
async function noSideways(label) {
  const w = await p.evaluate(() => ({doc: document.documentElement.scrollWidth, win: innerWidth}));
  check(label + ': no sideways scroll', w.doc <= w.win + 1, JSON.stringify(w));
}

async function toPrompt(id, back) {
  await fresh('/m/videos/add/');
  await tap('.af-way[data-v=youtube]');
  await waitStep('s-url');
  await typeIn('#v-url', 'https://youtu.be/' + id);
  await next();
  await waitStep('s-lang');
  await p.selectOption('#v-lang', 'en'); await p.selectOption('#v-gloss', 'en');
  await next();
  await waitStep('s-tr');
  await typeIn('#v-tr', TRANSCRIPT);
  await next();
  await waitStep('s-gl');
  await tap('#gl .af-way[data-v=chatbot]');
  const ok = await waitStep('s-prompt') && !!(await waitFor(() => document.querySelector('#prompt-copy .af-send'), null, 60000, 'the send button').catch(() => null));
  if (back && back !== 'file') { await tap('#back .af-way[data-v=' + back + ']'); await sleep(300); }
  return ok;
}

console.log('the device: the file way, parts, a kill, an honest copy');
const VID = 'rTrip300aaa';
check('device: the prompt step, prepared', await toPrompt(VID));
check('device: "As one file" is the way back chosen', await p.getAttribute('#back .af-way[data-v=file]', 'aria-checked') === 'true');
await noSideways('device, phone: the prompt step');
const sendLabel = (await p.textContent('#prompt-copy .af-send')).trim();
check('device: the first button is "Send to a chatbot…"', sendLabel === 'Send to a chatbot…', sendLabel);
const calls0 = dev.calls.length;
await tap('#prompt-copy .af-send');
await waitFor(() => /Sent as/.test(document.querySelector('.af-sentline').textContent), null, 10000, 'the sent line').catch(() => null);
const shared = dev.calls.slice(calls0).find(c => c.method === 'share');
check('device: the prompt handed to the share sheet as a file', !!shared && /parseh-prompt-.*\.md/.test(shared.args), JSON.stringify(dev.calls.slice(calls0)));
let sharedText = '';
for await (const e of Deno.readDir(dev.downloads)) if (/^parseh-prompt-.*\.md$/.test(e.name)) sharedText = await Deno.readTextFile(dev.downloads + '/' + e.name);
check('device: the file holds all 300 captions', range(0, N).every(i => sharedText.includes(`[${i}] `)), sharedText.length);
check('device: the file ends asking for one answer file', /## How to send your answer: one file[\s\S]*parseh-answer\.json/.test(sharedText));
check('device: with the message "Follow the instructions in the attached file."', shared && /Follow the instructions in the attached file/.test(shared.args), shared && shared.args);

// parts, for each preset
await p.evaluate(() => { document.querySelector('.af-partsway').open = true; });
for (const [id, size] of [['chatgpt', 15000], ['claude', 15000], ['gemini', 10000], ['browser', 30000]]) {
  await p.selectOption('.af-preset', id); await sleep(300);
  const parts = await p.evaluate(() => [...document.querySelectorAll('#prompt-copy .af-copyparts .af-copy')].length);
  const sizes = await p.evaluate(() => [...document.querySelectorAll('#prompt-copy .af-copyparts .af-copy small')].map(s => parseInt(s.textContent, 10)));
  check(`device: preset ${id}: ${parts} parts, each within ${size / 1000}k`,
        parts === Math.max(1, (await p.evaluate(([t, s]) => ParsehRoundTrip.parts(t, s).length, [sharedText, size]))) &&
        sizes.every(k => k <= size / 1000 + 1), `${parts} parts, sizes ${sizes}`);
}
// the parts of the prompt as the page cut them for Gemini, read back off the page's own cutter
await p.selectOption('.af-preset', 'gemini'); await sleep(300);
const cut = await p.evaluate(text => ParsehRoundTrip.parts(text, 10000).map(x => ({text: x.text, from: x.from, to: x.to})), sharedText);
const lines = cut.flatMap(x => x.text.split('\n')).filter(l => /^\[\d+\] /.test(l));
check('device: Gemini parts each within 10,000 characters', cut.every(x => x.text.length <= 10000), cut.map(x => x.text.length).join(','));
check('device: every caption line in exactly one part', lines.length === N && new Set(lines).size === N, lines.length);
check('device: every part\'s fences closed, each ending with its [End of part k of n]',
      cut.every((x, k) => (x.text.match(/^```/mg) || []).length % 2 === 0 && x.text.trim().endsWith(`[End of part ${k + 1} of ${cut.length}]`)));
check('device: each part says which captions it holds', cut.every(x => x.from == null || x.text.startsWith(`[Part `) && x.text.includes(`captions [${x.from}]–[${x.to}]`)));
await tap('#prompt-copy .af-copyparts li:nth-child(1) .af-copy');
check('device: a part copied is ticked', await p.$eval('#prompt-copy .af-copyparts li:nth-child(1) .af-copy', b => b.classList.contains('af-copied')));
const clip1 = await p.evaluate(() => navigator.clipboard.readText());
check('device: the clipboard holds part 1', clip1.startsWith('[Part 1 of ') && clip1.length <= 10000, clip1.slice(0, 80));
await sleep(1500);
const before = prepares.length;
await dev.killBySystem(); await settle(p, 2000);
check('device: killed and restored: the same step', await waitStep('s-prompt', 60000));
await waitFor(() => document.querySelector('#prompt-copy .af-send'), null, 30000, 'the prompt again').catch(() => null);
check('device: the prompt NOT made again', prepares.length === before, `${before} -> ${prepares.length}`);
check('device: the part copied still ticked, the parts still open',
      await p.evaluate(() => { const b = document.querySelector('#prompt-copy .af-copyparts li:nth-child(1) .af-copy'); return !!b && b.classList.contains('af-copied') && document.querySelector('.af-partsway').open; }));
check('device: the file sent still said', /Sent as/.test(await p.textContent('.af-sentline')));
// an honest copy: the shell's clipboard keeps only half
await p.evaluate(() => {
  const old = window.ParsehApp; let held = '';
  window.ParsehApp = Object.assign({}, old, {copyText: t => { held = t.slice(0, Math.floor(t.length / 2)); return true; }, pasteText: () => held});
});
await tap('#prompt-copy .af-copyparts li:nth-child(2) .af-copy');
await sleep(400);
const honest = await p.evaluate(() => { const b = document.querySelector('#prompt-copy .af-copyparts li:nth-child(2) .af-copy');
  return {ticked: b.classList.contains('af-copied'), failed: b.classList.contains('af-copyfail'), said: document.querySelector('.dk-live, [aria-live]') ? [...document.querySelectorAll('[aria-live]')].map(x => x.textContent).join(' | ') : ''}; });
check('device: a copy cut by the clipboard is NOT ticked', !honest.ticked && honest.failed, JSON.stringify(honest));
check('device: and the page says how much arrived', /reached the clipboard/.test(honest.said), honest.said);
await p.reload(); await settle(p, 1500);
await waitStep('s-prompt', 30000);

console.log('the device: the answer shared to the app, the rest pasted, added');
const inc = await fetch(dev.base + '/__answers/incoming?name=parseh-answer.json',
  {method: 'POST', headers: Object.assign({'Content-Type': 'application/json'}, KEYH), body: json(range(0, 280), true)});
const incJ = await inc.json();
check('device: the door answers with the page waiting', inc.status === 200 && incJ.waiting === 1 && incJ.open === '/m/videos/add/?answer=' + incJ.token, JSON.stringify(incJ));
await dev.open(incJ.open); await settle(p, 1500);
check('device: opened on the answer step', await waitStep('s-ans', 30000));
await waitFor(() => /280 of 300/.test((document.querySelector('#ans-cover') || {}).innerText || ''), null, 30000, 'the coverage').catch(() => null);
let cov = await coverText();
check('device: the shared answer in the box, "280 of 300 captions answered"', /280 of 300 captions/.test(cov) && (await answerVal()).includes('"i":279'), cov);
check('device: the missing ones named', /\[280\]–\[299\]/.test(cov), cov);
check('device: the address no longer carries the answer', !/answer=/.test(p.url()), p.url());
await tap('#copy-missing');
const missMsg = await p.evaluate(() => navigator.clipboard.readText());
check('device: "Copy send the missing ones" gives the exact message', /\[280\]–\[299\]/.test(missMsg) && /"captions"/.test(missMsg), missMsg);
const listed = await (await fetch(dev.base + '/__answers/?for=add%3Avideo', {headers: KEYH})).json();
check('device: the shared answer claimed (never added twice)', !listed.answers.some(a => a.token === incJ.token), JSON.stringify(listed));
await p.evaluate(t => navigator.clipboard.writeText(t), json(range(280, 300)));
await tap('#paste-ans');
await waitFor(() => /300 of 300/.test((document.querySelector('#ans-cover') || {}).innerText || ''), null, 30000, 'complete').catch(() => null);
cov = await coverText();
check('device: Paste ADDS: "300 of 300 captions answered — complete"', /300 of 300 captions answered — complete/.test(cov), cov);
check('device: both blocks in the box', ((await answerVal()).match(/```json/g) || []).length === 2);
await noSideways('device, phone: the answer step');
await sleep(1500);
await dev.killBySystem(); await settle(p, 2000);
check('device: killed at the answer step: back there with the whole answer', await waitStep('s-ans', 60000) && ((await answerVal()).match(/```json/g) || []).length === 2);
await next();
let added = await waitStep('s-ready', 120000);
check('device: added', added);
check('device: on the shelf, every caption glossed',
      await exists(TREE + '/youtube/videos/english/' + VID + '/annotations.json') &&
      JSON.parse(await Deno.readTextFile(TREE + '/youtube/videos/english/' + VID + '/annotations.json')).segments.filter(s => (s.chunks || []).some(c => c.en)).length === N);
await sleep(1500);                              // the ready step's draft written (saved a moment after the step)
const drafts = await (await fetch(dev.base + '/__drafts/add%3Avideo', {headers: KEYH})).json();
check('device: once added, the page no longer waits for an answer', !(drafts.draft && drafts.draft.value && drafts.draft.value.waiting),
      JSON.stringify(drafts).slice(0, 200));
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('the device: batches, a cut paste, a partial answer kept and completed');
const VID2 = 'rTrip300bbb';
check('device: the prompt step again, batches chosen', await toPrompt(VID2, 'batches'));
await sleep(400);
await tap('#prompt-copy .af-send');
await sleep(800);
let bfile = '';
for await (const e of Deno.readDir(dev.downloads)) if (/^parseh-prompt-.*\.md$/.test(e.name)) {
  const t = await Deno.readTextFile(dev.downloads + '/' + e.name);
  if (/in 8 batches/.test(t)) bfile = t;
}
check('device: the batches\' closing section, every range listed', /batch 1 = captions \[0\]–\[39\]/.test(bfile) && /batch 8 = captions \[280\]–\[299\]/.test(bfile), bfile.slice(-800));
await next();
check('device: the answer step', await waitStep('s-ans'));
await p.evaluate(t => navigator.clipboard.writeText(t), json(range(0, 40), true));
await tap('#paste-ans');
await p.evaluate(t => navigator.clipboard.writeText(t), json(range(40, 80).filter(i => i !== 55)));
await tap('#paste-ans');
await waitFor(() => /Batch 1 of 8 received/.test((document.querySelector('#ans-cover') || {}).innerText || ''), null, 30000, 'batch line').catch(() => null);
cov = await coverText();
check('device: "Batch 1 of 8 received — captions [0]–[39]", batch 2 in part', /Batch 1 of 8 received — captions \[0\]–\[39\]/.test(cov) && /1 in part/.test(cov), cov);
check('device: [55] named as missing', /Missing in the batches received: \[55\]/.test(cov), cov);
await tap('#copy-next');
const nextMsg = await p.evaluate(() => navigator.clipboard.readText());
check('device: "Copy next" asks for batch 3 by its captions', /^next — batch 3 of 8: captions \[80\]–\[119\]/.test(nextMsg), nextMsg);
const cutText = '```json\n' + json(range(80, 120)).slice(0, 900);
await p.evaluate(t => navigator.clipboard.writeText(t), cutText);
await tap('#paste-ans');
await sleep(400);
const cutSaid = await p.evaluate(() => { const e = document.querySelector('#ans-cut'); return e && !e.hidden ? e.textContent : ''; });
check('device: a paste that arrived cut is said, with its last caption', /arrived cut/.test(cutSaid) && /after caption \[\d+\]/.test(cutSaid), cutSaid);
// the box back to the two good batches, then the rest but captions [280]–[299]
await typeIn('#v-ans', block(range(0, 280), true));
await waitFor(() => /280 of 300/.test((document.querySelector('#ans-cover') || {}).innerText || ''), null, 30000, '280').catch(() => null);
await next();
let dlg = await waitFor(() => { const d = document.querySelector('.dk-dialog.dk-in, [role=alertdialog]'); return d ? d.innerText : ''; }, null, 60000, 'the question').catch(() => '');
check('device: with captions missing, the question: add it with them left, or ask', /20 captions not in the answer/.test(dlg) && /Add it with 20 left to gloss/.test(dlg) && /Ask for the missing ones/.test(dlg), dlg);
await p.evaluate(() => { const d = document.querySelector('.dk-dialog.dk-in, [role=alertdialog]'); if (!d) return; const b = [...d.querySelectorAll('button')].find(x => /Ask for the missing/.test(x.textContent)); if (b) b.click(); });
check('device: "Ask for the missing ones": back on the answer step, the answer kept', await waitStep('s-ans', 30000) && (await answerVal()).includes('"i":279'));
check('device: nothing on the shelf yet', !(await exists(TREE + '/youtube/videos/english/' + VID2)));
await sleep(1000);                              // the question's sheet gone from over Next
await next();
await waitFor(() => [...document.querySelectorAll('button')].some(x => /Add it with 20/.test(x.textContent) && x.getClientRects().length), null, 60000, 'the question again').catch(() => null);
await p.evaluate(() => { const b = [...document.querySelectorAll('button')].find(x => /Add it with 20/.test(x.textContent) && x.getClientRects().length); if (b) b.click(); });
added = await waitStep('s-ready', 120000);
check('device: "Add it with 20 left to gloss": added', added);
const ann2 = await exists(TREE + '/youtube/videos/english/' + VID2 + '/annotations.json') ?
  JSON.parse(await Deno.readTextFile(TREE + '/youtube/videos/english/' + VID2 + '/annotations.json')) : {segments: []};
const glossed2 = ann2.segments.filter(s => (s.chunks || []).some(c => c.en)).length;
const blank2 = ann2.segments.filter(s => (s.chunks || []).length && (s.chunks || []).every(c => !c.en)).length;
check('device: 280 captions glossed, 20 left blank to gloss', glossed2 === 280 && blank2 === 20, `${glossed2} glossed, ${blank2} blank`);
check('device: the ready page counts the blank chunks', /20 chunks left blank/.test(await p.textContent('#r-say')), await p.textContent('#r-say'));
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('the device: the tablet width');
p = dev.page = await dev.newPage('tablet');
await p.context().grantPermissions(['clipboard-read', 'clipboard-write'], {origin: dev.base});
check('device, tablet: the prompt step again', await toPrompt('rTrip300ccc'));
await noSideways('device, tablet: the prompt step');
const errs = p.errors || [];
check('device: no script error', !errs.length, errs.slice(0, 5).join(' | '));
await dev.close();

/* ============================================================== THE COMPUTER */
console.log('the computer: /youtube/add/, the app mode off');
const port = 20000 + Math.floor(Math.random() * 20000);
const CT = RUN + '/computer';
await Deno.mkdir(CT + '/config', {recursive: true});
await Deno.writeTextFile(CT + '/config/network.json', JSON.stringify({lan: false, vpn: false, port}));
const env = Object.fromEntries(Object.entries(Deno.env.toObject()).filter(([k]) => !k.startsWith('PARSEH_APP')));
env.APPTEST_ARGS = '--http --local';
const srv = new Deno.Command(PY, {args: ['tests/appmode_harness.py', 'serve', CT, String(port)], cwd: ROOT, env, clearEnv: true,
                                  stdout: 'piped', stderr: 'piped'}).spawn();
const slog = [];
(async () => { for await (const c of srv.stderr) slog.push(new TextDecoder().decode(c)); })();
(async () => { for await (const c of srv.stdout) slog.push(new TextDecoder().decode(c)); })();
const B = 'http://127.0.0.1:' + port;
for (let t = Date.now(); ;) {
  try { const r = await fetch(B + '/youtube/add/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 60000) throw Error('the computer did not start: ' + slog.join(''));
  await sleep(250);
}
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const ctx = await browser.newContext({viewport: {width: 1280, height: 900}, acceptDownloads: true});
await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], {origin: B});
await ctx.route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, r => r.abort());
const c = await ctx.newPage();
const CID = 'rTrip300ddd';
await c.goto(B + '/youtube/add/?src=yt&by=llm');
await c.fill('#url', 'https://www.youtube.com/watch?v=' + CID);
await c.selectOption('#lang', 'en');
await c.evaluate(t => { const f = document.querySelector('#transcript'); f.value = t; f.dispatchEvent(new Event('input', {bubbles: true})); }, TRANSCRIPT);
await c.click('#prepare');
await c.waitForFunction(() => !document.querySelector('#prow').hidden && document.querySelector('#psend'), null, {timeout: 60000});
const cLabel = (await c.textContent('#psend')).trim();
check('computer: "send to a chatbot…" or "download the prompt file" before the copy', /^(send to a chatbot…|download the prompt file)$/.test(cLabel), cLabel);
const [dl] = await Promise.all([c.waitForEvent('download', {timeout: 15000}).catch(() => null), c.click('#psend')]);
let cfile = '';
if (dl) { const path = RUN + '/computer-prompt.md'; await dl.saveAs(path); cfile = await Deno.readTextFile(path); }
check('computer: the prompt saved as parseh-prompt-*.md, all 300 captions, asking for one file',
      !!dl && /^parseh-prompt-.*\.md$/.test(dl.suggestedFilename()) && range(0, N).every(i => cfile.includes(`[${i}] `)) && /one file/.test(cfile),
      dl ? dl.suggestedFilename() : 'no download');
await c.check('#back-batches');
await sleep(200);
check('computer: batches chosen: the box shows the batches\' section', /in 8 batches/.test(await c.inputValue('#prompt')));
await c.check('#back-file');
await c.evaluate(() => { document.querySelector('#pparts details').open = true; });
await c.selectOption('#pparts .rt-preset', 'gemini');
await sleep(300);
const cParts = await c.$$eval('#pparts .rt-part', bs => bs.length);
check('computer: or copy it in parts: Gemini cuts it in several', cParts >= 3, String(cParts));
await c.click('#pparts .rt-part');
const cclip = await c.evaluate(() => navigator.clipboard.readText());
check('computer: part 1 copied and ticked', cclip.startsWith('[Part 1 of ') && await c.$eval('#pparts .rt-part', b => b.classList.contains('rt-copied')));
// an answer file DROPPED on the box, then one CHOSEN: both added
await c.evaluate(t => {
  const dt = new DataTransfer(); dt.items.add(new File([t], 'parseh-answer.json', {type: 'application/json'}));
  const box = document.querySelector('#answer');
  box.dispatchEvent(new DragEvent('drop', {dataTransfer: dt, bubbles: true, cancelable: true}));
}, json(range(0, 150), true));
await sleep(500);
const [fc] = await Promise.all([c.waitForEvent('filechooser', {timeout: 10000}), c.click('#answerfile')]);
await Deno.writeTextFile(RUN + '/part2.json', json(range(150, 280)));
await fc.setFiles(RUN + '/part2.json');
await c.waitForFunction(() => /280 of 300/.test((document.querySelector('#acover') || {}).innerText || ''), null, {timeout: 30000}).catch(() => null);
const ccov = await c.evaluate(() => document.querySelector('#acover').innerText);
check('computer: dropped and chosen files added: "280 of 300", [280]–[299] missing', /280 of 300 captions/.test(ccov) && /\[280\]–\[299\]/.test(ccov), ccov);
check('computer: two blocks in the box', ((await c.inputValue('#answer')).match(/```json/g) || []).length === 2);
await c.click('#add');
await c.waitForSelector('#addmissing', {timeout: 60000}).catch(() => null);
const offerTxt = (await c.textContent('#addmissing').catch(() => '')) || '';
check('computer: an answer missing captions offers "add it with 20 captions left to gloss"', /add it with 20 captions left to gloss/.test(offerTxt), offerTxt);
await c.click('#addmissing');
await c.waitForFunction(() => /Added\./.test((document.querySelector('#result') || {}).innerText || ''), null, {timeout: 120000}).catch(() => null);
const cres = await c.evaluate(() => document.querySelector('#result').innerText);
check('computer: added, the 20 left blank', /Added\./.test(cres) && /20 chunks were left without a gloss/.test(cres), cres.slice(0, 300));
check('computer: on the shelf', await exists(CT + '/root/youtube/videos/english/' + CID + '/annotations.json'));
await browser.close();
try { srv.kill('SIGTERM'); await srv.status; } catch (_) {}

const failed = results.filter(r => !r.ok);
console.log(`\n${results.length - failed.length} of ${results.length} checks passed`);
if (failed.length) { for (const f of failed) console.log('FAILED: ' + f.name); Deno.exit(1); }
Deno.exit(0);

// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
import { assert, done, sleep } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/glossreview_pages.mjs
//
// THE REVIEW BY AN AI ASSISTANT ON THE PAGES (a0.8.7; lib/glossreview.py, lib/glossreview.js, docs/glossing.md
// "The review by an AI assistant").  SET-UP: no dictionary, analyzer or model (tests/glossjob_harness.py over a
// temporary tree, every store in it); the Persian fixture book and video with glossing.json doubt records written
// in the stored form, and a synthetic Italian text on the Texts shelf with one doubtful chunk.  Every action is the
// page's own: "Have an AI assistant review the glosses…" says how many passages and about how many
// tokens; "Prepare the folder" writes it and shows its path; a SCRIPTED AGENT (this file) reads chunks.jsonl and
// writes answers.jsonl (one correction, one "keep"); "Take the answers in" lists the change; the page shows the new
// gloss; "Take back" restores the old one.  Then the same in the player and on a text.  Light, 1280.  (Asked from
// another device: tests/test_glossreview_sent.py.)
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const td = new TextDecoder();
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}

let made = null, TMP = null;
// the tree built by the harness, then the doubt records written into it, before the server reads it
async function build(tree) {
TMP = tree;
const b = await run(PY, ['tests/glossjob_harness.py', 'build', TMP]);
if (b.code) throw Error(b.err);
made = JSON.parse(b.out.trim().split('\n').pop());
// the doubt records: three doubtful chunks of the book, two of the video (test_glossdoubt's stored form)
const rec = await run(PY, ['-c', String.raw`
import json, os, sys
sys.path[:0] = ['lib', 'youtube/lib', 'tests']
import glossjob, glossland
import test_glossdoubt as D
for surface, where, n in (("book", sys.argv[1], 3), ("video", sys.argv[2], 2)):
    first, last = glossjob.whole(surface, where)
    _c, units = glossland._units(surface, where, first, last)
    chs = [(u, c) for u in units for c in u["chunks"] if c["fa"].strip() and c["vals"]["en"].strip()][:n]
    doc = {"v": 1, "chunks": {"%s#%s" % (u["key"], c["j"]): D.record(c, D.doubt(silent=True)) for u, c in chs}}
    with open(os.path.join(where, glossjob.RECORD), "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
print("ok")
`, made.book_dir, made.video_dir]);
if (rec.code) throw Error(rec.err);
}
const proc = await startServer({harness: 'tests/glossjob_harness.py', build, args: ['serve', '{tree}', '{port}'], ready: '/__version'});
const BASE = proc.base;
// a text kept on the shelf through its own door; its glossed sentences written into the tree's store
const nt = await (await fetch(BASE + '/texts/api/new', {method: 'POST', headers: {'Content-Type': 'application/json'},
  body: JSON.stringify({text: 'Il gatto dorme. Il cane abbaia.', code: 'it', gloss: 'en', title: 'Gatto'})})).json();
assert(nt.ok, 'a text is kept on the shelf');
const st = await run(PY, ['-c', String.raw`
import sys
sys.path[:0] = ['lib', 'tests']
import texts
import test_glossdoubt as D
texts.STORE = sys.argv[1]
texts.keep_sentence("it", "en", "Il gatto dorme.", {"chunks": [{"fa": "Il gatto", "en": "the cat"},
    {"fa": "dorme.", "en": "is asleep", "doubt": D.doubt(silent=True)}], "by": "parseh",
    "translation": {"text": "The cat sleeps.", "by": "opus"}}, None)
texts.keep_sentence("it", "en", "Il cane abbaia.", {"chunks": [{"fa": "Il cane", "en": "the dog"},
    {"fa": "abbaia.", "en": "barks"}], "by": "parseh"}, None)
print("ok")
`, TMP + '/texts']);
if (st.code) throw Error(st.err);

const errors = [];
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN') || undefined});
async function newPage() {
  const ctx = await browser.newContext({viewport: {width: 1280, height: 900}, colorScheme: 'light'});
  await ctx.grantPermissions(['clipboard-read', 'clipboard-write'], {origin: BASE});
  const page = await ctx.newPage();
  await page.addLocatorHandler(page.locator('.pf-bar .pf-stay'), async l => { await l.click(); });
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error' && !/Failed to load resource/.test(m.text())) errors.push('console: ' + m.text()); });
  page.on('dialog', d => d.accept());
  return page;
}
// THE SCRIPTED AGENT: given only the folder, it corrects the first passage and finds the second right
async function agent(folder) {
  const lines = (await Deno.readTextFile(folder + '/chunks.jsonl')).trim().split('\n').map(l => JSON.parse(l));
  const skill = await Deno.readTextFile(folder + '/skill/SKILL.md');
  const md = await Deno.readTextFile(folder + '/REVIEW.md');
  assert(/answers\.jsonl/.test(skill) && md.startsWith('Parseh request · parseh-review') && /level: only what Parseh doubted/.test(md),
         'the folder holds the skill and REVIEW.md');
  const out = [{id: lines[0].id, fa: lines[0].fa, en: 'REVIEWED ' + lines[0].id, class: 'choice', why: 'the other share fits'}];
  if (lines[1]) out.push({id: lines[1].id, keep: true});
  await Deno.writeTextFile(folder + '/answers.jsonl', out.map(x => JSON.stringify(x)).join('\n') + '\n');
  return lines;
}
async function review(page, open, what) {
  await open();
  await page.waitForSelector('.pr-box');
  await page.waitForFunction(() => /Parseh was unsure of/.test(document.querySelector('.pr-box').textContent));
  assert(await page.locator('.pr-box').count() === 1, what + ': one dialog (' + await page.locator('.pr-box').count() + ')');
  await page.waitForFunction(() => /That is/.test(document.querySelector('.pr-box').textContent));
  const est = await page.textContent('.pr-box p.pr-dim[role=status]');
  assert(/That is \d+ passages?, about [\d,]+ tokens/.test(est), what + ': the page says how many passages and tokens: ' + est);
  // the levels (a0.8.8): each with what it would send, the lowest that finds something ticked; a higher one sends more
  const lv = () => page.evaluate(() => [...document.querySelectorAll('.pr-level')].map(r => ({id: r.dataset.prLevel,
    on: r.querySelector('input').checked, n: +(/^(\d+) passages?, about [\d,]+ tokens$/.exec(r.querySelector('.pr-count').textContent) || [0, 0])[1]})));
  const ls = await lv();
  assert(ls.map(l => l.id).join() === 'doubted,odd,all' && ls[0].on && ls[0].n > 0 && ls[2].n >= ls[1].n && ls[1].n >= ls[0].n,
         what + ': three levels, each with its passages: ' + JSON.stringify(ls));
  await page.click('.pr-level[data-pr-level=all] label');
  assert((await lv())[2].on && await page.locator('#pr-kshare').count() === 0, what + ': everything is chosen, and has no limit to set');
  assert((await page.textContent('.pr-box p.pr-dim[role=status]')).startsWith('That is ' + ls[2].n + ' passage'), what + ': the line follows the level');
  await page.click('.pr-level[data-pr-level=doubted] label');
  await page.click('.pr-box button:has-text("Prepare the folder")');
  await page.waitForSelector('.pr-box .pr-path');
  const folder = (await page.textContent('.pr-box .pr-path')).trim();
  assert(folder.startsWith(TMP + '/review/'), what + ': the folder is in the tree\'s own store: ' + folder);
  const req = (await page.textContent('.pr-box .pr-request')).trim();
  assert(req.startsWith('Parseh request · parseh-review · ') && req.endsWith('folder: ' + folder),
         what + ': the request line, with the folder in it: ' + req);
  await page.click('.pr-box button:has-text("Copy the request")');
  assert((await page.evaluate(() => navigator.clipboard.readText())) === req, what + ': Copy the request copies that line');
  const lines = await agent(folder);
  await page.click('.pr-box button:has-text("Take the answers in")');
  await page.waitForFunction(() => /Taken in:/.test(document.querySelector('.pr-box').textContent));
  const box = await page.textContent('.pr-box');
  assert(/Taken in: 1 changed, (1|0) found right, 0 not taken in/.test(box), what + ': taken in, said in a line: ' +
         (box.match(/Taken in:[^.]*/) || [''])[0]);
  assert(box.includes('REVIEWED ' + lines[0].id), what + ': the change is listed');
  return lines;
}
async function takeBack(page, what) {
  await page.click('.pr-box button:has-text("Take back")');
  await page.waitForFunction(() => !document.querySelector('.pr-box li button') || document.querySelector('.pr-box li .pr-said'),
                             null, {timeout: 15000});
  const said = await page.locator('.pr-box li .pr-said').count() ? await page.textContent('.pr-box li .pr-said') : '';
  assert(!said, what + ': taken back without a fault' + (said ? ': ' + said : ''));
  assert(await page.locator('.pr-box li button').count() === 0, what + ': Take back pressed, the list is empty');
}
try {
  console.log('a) the reader');
  let page = await newPage();
  await page.goto(BASE + made.book + '/reader/');
  await page.waitForSelector('#rgn');
  let lines = await review(page, async () => { await page.click('#rgn'); await page.click('#rgreview'); }, 'book');
  await page.click('.pr-box button:has-text("Close")');
  await page.waitForLoadState('load');
  await page.waitForSelector('#rgn');
  await page.waitForFunction(t => document.body.textContent.includes(t), 'REVIEWED ' + lines[0].id, {timeout: 30000});
  assert(true, 'book: the reader, reloaded, shows the corrected gloss');
  // in the app: Back closes the dialog, and it begins under the phone's clock (the Android app, 2026-12-27)
  await page.evaluate(() => {
    window.__backs = [];
    window.ParsehPage = {pushBack: f => { __backs.push(f); return f; }, popBack: f => { __backs = __backs.filter(x => x !== f); }};
    document.documentElement.style.setProperty('--app-inset-top', '40px');
  });
  // and as another device's browser, let in here, is answered: `on` names the computer the folder is on
  await page.route('**/__review/state', async r => { const g = await r.fetch(); await r.fulfill({response: g, json: Object.assign(await g.json(), {on: 'Study'})}); });
  await page.click('#rgn'); await page.click('#rgreview');
  await page.waitForSelector('.pr-box li');
  const top = await page.evaluate(() => document.querySelector('.pr-box').getBoundingClientRect().top);
  assert(top >= 40, 'book: the dialog begins under the inset (' + top + ')');
  // a long one, scrolled, stays under it too: nothing of the dialog is drawn in the clock's strip
  const strip = await page.evaluate(() => {
    const box = document.querySelector('.pr-box'), back = document.querySelector('.pr-back'), tall = document.createElement('div');
    tall.style.height = '3000px'; box.appendChild(tall);
    back.scrollTop = 1500;
    const r = box.getBoundingClientRect(), at = y => !!document.elementFromPoint(r.left + r.width / 2, y).closest('.pr-box');
    const got = [back.scrollTop > 1000, at(20), at(60)];
    tall.remove(); back.scrollTop = 0;
    return got;
  });
  assert(JSON.stringify(strip) === '[true,false,true]', 'book: scrolled, the dialog stays under the inset: ' + JSON.stringify(strip));
  const there = await page.locator('.pr-box button').allTextContents();
  assert(there.includes('Take the answers in') && !there.some(t => /Take back|Remove this|Open the folder/.test(t)),
         'book: a let-in browser is offered no Take back, no Remove, no Open: ' + there.join(' | '));
  // the bridge asks the newest handler and takes off one that took the Back (lib/appbridge.js onBack)
  const backed = await page.evaluate(() => { const n = __backs.length, took = n && __backs.pop()(); return [n, took, !!document.querySelector('.pr-box')]; });
  assert(JSON.stringify(backed) === '[1,true,false]', 'book: the app\'s Back closes the dialog: ' + JSON.stringify(backed));
  await page.click('#rgreview');                 // the stretch panel it was opened from is still there, under it
  await page.click('.pr-box button:has-text("Close")');
  assert(await page.evaluate(() => __backs.length) === 0, 'book: closed by its own button, the dialog leaves no Back behind');
  await page.click('#rgclose');
  await page.unroute('**/__review/state');
  await page.evaluate(() => { delete window.ParsehPage; document.documentElement.style.removeProperty('--app-inset-top'); });
  await page.click('#rgn'); await page.click('#rgreview');
  await page.waitForSelector('.pr-box li');
  await takeBack(page, 'book');
  const tex = await Deno.readTextFile(made.book_dir + '/ch1.tex');
  assert(!tex.includes('REVIEWED'), 'book: the chapter file holds the old gloss again');
  // GLOSSED BEFORE PARSEH KEPT ITS LINE: left out, said, and included by a tick alone
  const gj = made.book_dir + '/glossing.json', rec = JSON.parse(await Deno.readTextFile(gj)), was = JSON.stringify(rec);
  const held = Object.values(rec.chunks).filter(r => 'en' in r); held.forEach(r => { delete r.en; });
  await Deno.writeTextFile(gj, JSON.stringify(rec));
  await page.reload(); await page.click('#rgn'); await page.click('#rgreview');
  await page.waitForSelector('#pr-older');
  const whole = () => page.evaluate(() => [document.querySelector('.pr-level[data-pr-level=all] .pr-count').textContent, document.querySelector('#pr-older').checked]);
  const out = await whole();
  assert(/^none/.test(out[0]) && !out[1] && (await page.textContent('[data-pr-older]')).startsWith(held.length + ' glosses here were written before Parseh kept its own line'),
         'book: the glosses with no line of Parseh\'s are left out, and said: ' + out.join(' | '));
  await page.click('label[for=pr-older]');
  await page.waitForFunction(n => document.querySelector('.pr-level[data-pr-level=all] .pr-count').textContent.startsWith(n + ' passages'), held.length);
  assert((await whole())[1], 'book: ticked, they are counted, and the tick stays');
  await Deno.writeTextFile(gj, was);
  // THE CEILING OF A FOLDER, AND WHOSE THE REST ARE: a big book's numbers put in the answer
  await page.route('**/__review/state', async r => { const x = await (await r.fetch()).json();
    x.older = 0; x.glossed = 1300; x.wrote = 1250; x.corrected = 14; x.asked_at = 'all';
    Object.assign(x.levels[2], {chunks: 400, of: 1240, kept: 10, tokens: 51234}); return r.fulfill({json: x}); });
  await page.reload(); await page.click('#rgn'); await page.click('#rgreview');
  await page.waitForSelector('[data-pr-whose]');
  const big = await page.evaluate(() => [document.querySelector('.pr-level[data-pr-level=all] input').checked,
    document.querySelector('.pr-level[data-pr-level=all] .pr-count').textContent, document.querySelector('[data-pr-whose]').textContent,
    document.querySelector('.pr-box p[role=status]').textContent]);
  assert(big[0] && big[1] === '400 of 1,240 passages now, about 51,234 tokens; the next 400 once these answers are taken in; 10 more found right already',
         'book: the level asked last goes on, 400 a folder, said: ' + big[1]);
  assert(big[2] === '1,250 are Parseh’s own as they stand. 14 were corrected by an assistant already and are not sent again; ' +
         'Take back returns one to Parseh’s line. 36 were written or changed by you or by an assistant, and are never sent.', 'book: the glosses add up: ' + big[2]);
  assert(/ A folder holds 400: take these answers in, and the next 400 are offered here\.$/.test(big[3]), 'book: and under it: ' + big[3]);
  await page.unroute('**/__review/state');

  console.log('b) the player');
  page = await newPage();
  await page.context().route(/^https?:\/\/(?!127\.0\.0\.1[:/])/, route => route.abort());
  await page.goto(BASE + '/youtube/v/' + made.video + '/');
  await page.waitForSelector('#segs .seg');
  lines = await review(page, async () => {
    await page.click('#rgn');
    await page.evaluate(() => document.querySelector('#rgreview').click());
  }, 'video');
  const ann = await Deno.readTextFile(made.video_dir + '/annotations.json');
  assert(ann.includes('REVIEWED ' + lines[0].id), 'video: annotations.json holds the correction');
  await takeBack(page, 'video');
  assert(!(await Deno.readTextFile(made.video_dir + '/annotations.json')).includes('REVIEWED'), 'video: taken back in the file');

  console.log('c) a text');
  page = await newPage();
  await page.goto(BASE + '/texts/' + nt.text.folder + '/' + nt.text.id + '/');
  await page.waitForSelector('button:has-text("Have an AI assistant review")');
  lines = await review(page, async () => { await page.click('button:has-text("Have an AI assistant review")'); }, 'text');
  await page.click('.pr-box button:has-text("Close")');
  await page.waitForFunction(t => document.body.textContent.includes(t), 'REVIEWED ' + lines[0].id, {timeout: 15000});
  assert(true, 'text: the page shows the corrected gloss');
  await page.click('button:has-text("Have an AI assistant review")');
  await page.waitForSelector('.pr-box li');
  await takeBack(page, 'text');
  // EVERYTHING, on a text whose second sentence Parseh never doubted; then nothing is left at any level
  await page.click('.pr-level[data-pr-level=all] label');
  await page.click('.pr-box button:has-text("Prepare the folder again")');       // (the answer taken back waits: confirmed)
  await page.waitForFunction(() => /at “Everything”/.test(document.querySelector('.pr-box').textContent));
  const tf = (await page.textContent('.pr-box .pr-path')).trim();
  const all = (await Deno.readTextFile(tf + '/chunks.jsonl')).trim().split('\n').map(l => JSON.parse(l));
  assert(all.map(l => l.fa).join('|') === 'Il gatto|dorme.|Il cane|abbaia.', 'text: everything is every chunk, in order: ' + all.map(l => l.fa).join('|'));
  await Deno.writeTextFile(tf + '/answers.jsonl', all.map(l => JSON.stringify({id: l.id, keep: true})).join('\n') + '\n');
  await page.click('.pr-box button:has-text("Take the answers in")');
  await page.waitForFunction(() => /0 changed, 4 found right/.test(document.querySelector('.pr-box').textContent));
  const none = await page.evaluate(() => [...document.querySelectorAll('.pr-count')].map(e => e.textContent));
  assert(none.join('|') === 'nothing doubted is left here|none left: a review has read them|none left: a review has read them' &&
         await page.locator('.pr-box button:has-text("Prepare the folder again")').isDisabled(), 'text: read at the highest level, nothing is left: ' + none.join('|'));
  const tfolder = (await page.textContent('.pr-box .pr-path')).trim();
  await page.click('.pr-box button:has-text("Remove this review folder")');
  await page.waitForFunction(() => !document.querySelector('.pr-box .pr-request'));
  assert(!(await Deno.stat(tfolder).then(() => true, () => false)), 'text: Remove this review folder removes it');

  const bad = errors.filter(e => !/favicon|__offline|sw\.js/.test(e));
  assert(!bad.length, 'no page threw or logged an error' + (bad.length ? ': ' + bad.join(' | ') : ''));
} catch (e) {
  console.log(proc.log().slice(-3000));
  throw e;
} finally {
  await browser.close();
  await proc.stop();
}
done();

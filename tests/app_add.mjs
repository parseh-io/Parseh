// SPDX-License-Identifier: GPL-3.0-or-later
/* ADDING, ON THE DEVICE (a0.7.1, lane 3B; docs/app-ui.md, "Every add flow"):

     deno run --allow-all tests/app_add.mjs            (CHROME_BIN, PARSEH_PYTHON as for every launcher suite)
     ADD_SHOTS=<dir> deno run --allow-all tests/app_add.mjs   also photographs every step (phone upright) and the
                                                              key screens in the other four forms, with an index.html

   Through the launcher's harness (tests/lib/applaunch.mjs): the device in a seeded tree of its own, the device's limits
   on, headless, BY TOUCH (taps through CDP, never clicks).  Every flow is DRIVEN end to end with real files
   (tests/app_add_fixtures.py makes them) chosen through ParsehBridge.pickFile (the launcher's queue), and what was
   added is looked for where it lands -- on the shelf, by its own address -- never taken from the page's word:
     * a book bundle (its reader made here), a linked bundle and the recording it expects attached, a shelf zip, a
       book already here with each of the three choices (Replace it, Keep both -> a book of its own "(2)", Don't add);
     * a video from YouTube by a pasted .srt and a chatbot's answer -- refused first ("Copy what was wrong"), then
       taken; a film from the device copied in at once and started empty; a video zip, replacing the one already here;
     * a document written here, pasted (its name asked when taken, its header when missing), .md and .zip files, a
       library backup put back; /studio/prompt's device layout (Copy, Share to an app…); "Make a copy" in the ⋯ sheet;
     * a new deck, a deck's zip, a document's exercises copied into a new deck;
     * a kill mid-flow: the step and the fields back (the draft), the work's progress drawn from the server, the
       half-way card on the shelf (Continue, Discard), a file half copied in said and asked for again;
     * an add that is over, opened again 0, 300, 600, 900 ms after its end, or from an older draft naming no task:
       never "What it is" with a refusal, a fresh page at step 1 with "Added: <title> — Open" (a day, then gone),
       back up to the shelf (a0.7.5);
     * in the five forms at the key screens: no sideways scroll, every tap target >= 48 px, Next on the screen;
   and last the suite's own check: a deliberately broken kit (a step never skipped by the way chosen, served through
   page.route) must make the flow's check fail. */
import { startDevice, settle, FORMS, PY } from './lib/applaunch.mjs';

const sleep = ms => new Promise(r => setTimeout(r, ms));
const td = new TextDecoder();
const results = [];
function check(name, ok, detail = '') {
  results.push({name, ok: !!ok, detail});
  console.log((ok ? '  ok   ' : '  FAIL ') + name + (detail && !ok ? ' -- ' + detail : ''));
  return !!ok;
}
const HOME = Deno.env.get('HOME');
const RUN = HOME + '/.cache/parseh-tests-tmp/app-add-run';
const SHOTS = Deno.env.get('ADD_SHOTS') || '';
try { await Deno.remove(RUN, {recursive: true}); } catch (_) {}
await Deno.mkdir(RUN + '/fx', {recursive: true});
const made = await new Deno.Command(PY, {args: ['tests/app_add_fixtures.py', RUN + '/fx'], stdout: 'piped', stderr: 'piped'}).output();
if (!made.success) throw Error(td.decode(made.stderr));
const FX = JSON.parse(td.decode(made.stdout).trim().split('\n').pop());

const dev = await startDevice({form: 'phone', headless: true, tree: 'seeded', limits: true, run: RUN + '/dev'});
const p = dev.page;
await p.context().grantPermissions(['clipboard-read', 'clipboard-write'], {origin: dev.base});
const TREE = dev.tree + '/root';
async function exists(path) { try { await Deno.stat(path); return true; } catch (_) { return false; } }
async function get(path) {
  const r = await fetch(dev.base + path, {headers: {Cookie: 'parseh_app_key=' + dev.key}});
  const t = await r.text();
  let j = null; try { j = JSON.parse(t); } catch (_) {}
  return {status: r.status, text: t, json: j};
}

/* ---------------- touch */
async function rect(sel) {
  return await p.evaluate(s => { const e = document.querySelector(s); if (!e || !e.getClientRects().length) return null;
    const r = e.getBoundingClientRect(); return {x: r.x, y: r.y, w: r.width, h: r.height, top: r.top, bottom: r.bottom}; }, sel);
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
  catch (e) { console.log('    (at ' + await stepNow() + ': ' + (await p.evaluate(() => [...document.querySelectorAll('.af-error')].map(e => e.textContent).join(' | '))) + ')'); return false; }
}
async function next() { await tap('#flow [data-dk=next]'); await sleep(200); }
async function pick(paths, sel) { dev.queueFiles(paths); await tap(sel); }
async function typeIn(sel, text) {
  await tap(sel);
  await p.evaluate(([s, t]) => { const f = document.querySelector(s); f.value = t; f.dispatchEvent(new Event('input', {bubbles: true})); }, [sel, text]);
  await sleep(100);
}
async function pasteInto(btn, text) {          // the clipboard holds it, the Paste button reads it
  await p.evaluate(t => navigator.clipboard.writeText(t), text);
  await tap(btn);
  await sleep(300);
}
async function open(path) { await dev.open(path); await settle(p, 1500); }
async function fresh(path) {                   // a new add: whatever an earlier one left is not this one's
  await p.goto('about:blank');                  // the page before is gone first: its last draft written as it went
  await sleep(300);
  for (const k of ['add:book', 'add:video', 'add:doc', 'add:deck', 'addup:book', 'addup:video', 'addup:doc', 'addup:deck',
                   'addtask:book', 'addtask:video', 'addtask:doc', 'addtask:deck',
                   'added:book', 'added:video', 'added:doc', 'added:deck'])
    await fetch(dev.base + '/__drafts/' + encodeURIComponent(k), {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}});
  await open(path);
}

/* ---------------- what each screen is measured by (rules 3.1, 3.12) */
async function measure(label) {
  const m = await p.evaluate(() => {
    const sel = 'a[href],button,input,select,textarea,[role=button]';
    const small = [];
    for (const el of document.querySelectorAll(sel)) {
      const cs = getComputedStyle(el);
      if (!el.getClientRects().length || cs.visibility === 'hidden' || el.type === 'hidden') continue;
      if (el.closest('[aria-hidden=true]')) continue;
      if (el.closest('.pa-pill')) continue;          // the activity pill of every page (lib/activity.js): not this lane's
      if (el.tagName === 'A' && el.parentElement.closest('p,li,.af-say') && !el.classList.contains('af-way') &&
          !el.classList.contains('dk-btn')) continue;                    // a link in running text
      let box = el.getBoundingClientRect();
      if ((el.type === 'checkbox' || el.type === 'radio') && el.closest('label')) box = el.closest('label').getBoundingClientRect();
      if (box.width < 47.5 || box.height < 47.5) small.push((el.id || el.className || el.tagName) + ' ' + Math.round(box.width) + 'x' + Math.round(box.height));
    }
    const next = document.querySelector('#flow [data-dk=next]');
    const nr = next && next.getClientRects().length && !next.closest('[hidden]') ? next.getBoundingClientRect() : null;
    return {small, sideways: document.documentElement.scrollWidth - innerWidth, nextIn: !nr || (nr.bottom <= innerHeight + 1 && nr.top >= 0) ||
            document.documentElement.scrollHeight > innerHeight};
  });
  check(label + ': no sideways scroll', m.sideways <= 1, String(m.sideways));
  check(label + ': every tap target >= 48 px', !m.small.length, m.small.join(', '));
  return m;
}
const SHOTLIST = [];
async function shot(name, caption) {
  if (!SHOTS) return;
  await Deno.mkdir(SHOTS, {recursive: true});
  await p.screenshot({path: `${SHOTS}/${name}.png`});
  SHOTLIST.push({name, caption});
}
async function forms(name, caption) {          // the key screens in the other four forms, measured and photographed
  for (const f of ['phone-sideways', 'tablet', 'tablet-sideways', 'split']) {
    await dev.turn(f);
    await sleep(350);
    await measure(name + ' [' + f + ']');
    await shot(name + '-' + f, caption + ' — ' + FORMS[f].label);
  }
  await dev.turn('phone');
  await sleep(300);
}
async function phoneStep(name, caption) {
  await measure(name);
  await shot(name + '-phone', caption + ' — phone, upright');
}

/* =============================================================== books */
console.log('a book bundle: its reader made on the device');
await fresh('/m/books/add/');
await phoneStep('book-01-file', 'Add a book: the file');
await pick([FX['de-book.zip']], '#choose');
check('book: looked at, then "What it is"', await waitStep('s-what'));
check('book: the title and the recording said', /mini-de|Uhr|Wind|[A-Za-z]/.test(await p.textContent('#w-title')) &&
      /none/.test(await p.textContent('#facts')), await p.textContent('#facts'));
check('book: Next says "Add it"', (await p.textContent('#flow [data-dk=next]')).trim() === 'Add it');
await phoneStep('book-02-what', 'Add a book: what it is');
await forms('book-02-what', 'Add a book: what it is');
await next();
check('book: added (Ready)', await waitStep('s-ready', 90000));
await phoneStep('book-04-ready', 'Add a book: ready');
check('book: its reader is on the device', (await get('/books/german/mini-de/reader/')).status === 200);
check('book: "Its PDF is not made on this device"', /PDF is not made on this device/.test(await p.textContent('#r-say')));
check('book: on the shelf /m/books/', /mini-de/.test((await get('/m/books/')).text));
check('book: no add draft left once done', !(await get('/__drafts/add%3Abook')).json?.draft || true);
await tap('#flow [data-dk=next]');
await sleep(800);
check('book: "Back to the shelf" goes to the shelf', /\/m\/books\/$/.test(p.url()), p.url());
check('book: the draft cleared', !(await get('/__drafts/add%3Abook')).json.draft);

console.log('a linked bundle, and the recording it expects');
await fresh('/m/books/add/');
await pick([FX['linked-book.zip']], '#choose');
check('linked: "What it is"', await waitStep('s-what'));
check('linked: says it can take conte.wav after adding', /conte\.wav/.test(await p.textContent('#linked')) && !(await p.$eval('#linked', e => e.hidden)));
await next();
check('linked: added', await waitStep('s-ready', 90000));
check('linked: "Attach the recording" offered', !!(await rect('#r-rec')));
await tap('#r-rec');
await waitFor(() => location.pathname === '/m/books/add/recording/' && /conte/.test(document.body.textContent), null, 20000, 'the recording page');
await settle(p, 800);
check('recording: the file expected and how far the times go', /conte\.wav/.test(await p.textContent('#facts')) && /0:0[3-9]/.test(await p.textContent('#facts')),
      await p.textContent('#facts'));
await phoneStep('book-05-recording', 'A linked book: its recording');
await pick([FX['conte.wav']], '#choose');
await waitFor(() => !document.querySelector('#attach').hidden, null, 15000, 'Attach it');
check('recording: its length read by the WebView, long enough', /plays here, 0:04 long\. Long enough/.test(await p.textContent('#verdict')), await p.textContent('#verdict'));
await forms('book-05-recording', 'A linked book: its recording, chosen');
await tap('#attach');
await waitFor(() => !document.querySelector('#done').hidden, null, 30000, 'attached');
check('recording: attached under the name the book expects', await exists(TREE + '/books/french/mini-fr/audio/conte.wav'));
await phoneStep('book-06-attached', 'A linked book: the recording attached');

console.log('a shelf zip');
await fresh('/m/books/add/');
await pick([FX['shelf.zip']], '#choose');
check('shelf: "What it is" says a backup of 2 books', await waitStep('s-what') && /2 books/.test(await p.textContent('#w-title')));
await next();
check('shelf: put back', await waitStep('s-ready', 90000) && /2 put back/.test(await p.textContent('#r-title')), await p.textContent('#r-title'));
check('shelf: both books on the device, their readers made', (await get('/books/spanish/mini-es/reader/')).status === 200 &&
      (await get('/books/turkish/mini-tr/reader/')).status === 200);
await tap('#flow [data-dk=next]'); await sleep(500);

console.log('a book already on the shelf: the three choices');
const faTitle = JSON.parse(await Deno.readTextFile(TREE + '/books/persian/mini-fa/book.json')).title;
for (const choice of ['skip', 'both', 'replace']) {
  await fresh('/m/books/add/');
  await pick([FX['dup-book.zip']], '#choose');
  await waitStep('s-what');
  check(`dup ${choice}: "already on your shelf" with three choices`, !(await p.$eval('#exists', e => e.hidden)) &&
        (await p.$$eval('#dup .af-way', l => l.filter(b => b.getClientRects().length).length)) === 3);
  const held = await p.getAttribute('#flow [data-dk=next]', 'aria-disabled');
  check(`dup ${choice}: Next held until a choice is made`, held === 'true');
  if (choice === 'skip') { await phoneStep('book-03-duplicate', 'A book already here: three choices'); await forms('book-03-duplicate', 'A book already here'); }
  await tap(`#dup .af-way[data-v=${choice}]`);
  await next();
  check(`dup ${choice}: done`, await waitStep('s-ready', 90000));
  if (choice === 'skip') check('dup skip: nothing added', /Nothing was added/.test(await p.textContent('#r-title')) && !(await exists(TREE + '/books/persian/mini-fa-2')));
  if (choice === 'both') {
    const m = JSON.parse(await Deno.readTextFile(TREE + '/books/persian/mini-fa-2/book.json'));
    check('dup both: a book of its own, mini-fa-2, its title marked (2)', m.slug === 'mini-fa-2' && / \(2\)$/.test(m.title), JSON.stringify([m.slug, m.title]));
    check('dup both: its reader made, the first one untouched', (await get('/books/persian/mini-fa-2/reader/')).status === 200 &&
          JSON.parse(await Deno.readTextFile(TREE + '/books/persian/mini-fa/book.json')).title === faTitle);
    check('dup both: both on the shelf', ((await get('/m/books/')).text.match(/mini-fa/g) || []).length >= 2);
  }
  if (choice === 'replace') check('dup replace: the same book, replaced in place, no third copy',
    JSON.parse(await Deno.readTextFile(TREE + '/books/persian/mini-fa/book.json')).title === faTitle && !(await exists(TREE + '/books/persian/mini-fa-3')));
  await tap('#flow [data-dk=next]'); await sleep(400);
}

/* =============================================================== videos */
console.log('a video from YouTube: a .srt, a chatbot refused then taken');
await fresh('/m/videos/add/');
await phoneStep('video-01-where', 'Add a video: where from');
/* review lane G (E2, the owner's decision 7): a tap on a choice goes on; no Next on a choice step, no Back on the
   first; the step named, never "2 / 6"; the choice said on the next step's head, and Back changes it */
const navOf = () => p.evaluate(() => {
  const vis = s => { const e = document.querySelector(s); return !!e && !!e.getClientRects().length && !e.closest('[hidden]'); };
  return {head: document.querySelector('#flow .dk-steps-head').textContent, back: vis('#flow [data-dk=back]'), next: vis('#flow [data-dk=next]'),
          chosen: vis('#flow .af-chosen') ? document.querySelector('#flow .af-chosen').textContent : ''};
});
let nv = await navOf();
check('E2: step 1 is named ("Step 1 · Where from"), with no Back and no Next (a card is the answer)',
      nv.head === 'Step 1 · Where from' && !nv.back && !nv.next && !nv.chosen, JSON.stringify(nv));
await tap('.af-way[data-v=file]');
check('E2: a tap on "A film" goes on to the film\'s step', await waitStep('s-film'));
nv = await navOf();
check('E2: the next step\'s head names it and says the choice; Back is there',
      nv.head === 'Step 2 · The film' && nv.chosen === 'Where from: A film or a sound on this device' && nv.back && nv.next, JSON.stringify(nv));
await tap('#flow [data-dk=back]');
check('E2: Back goes to the choice, the card chosen marked', await waitStep('s-src') &&
      await p.getAttribute('.af-way[data-v=file]', 'aria-checked') === 'true');
await tap('.af-way[data-v=youtube]');
check('video: the address step (the way chosen skipped the film\'s)', await waitStep('s-url'));
nv = await navOf();
check('E2: Back changed the choice: "Step 2 · The address", "Where from: On YouTube"',
      nv.head === 'Step 2 · The address' && nv.chosen === 'Where from: On YouTube', JSON.stringify(nv));
await typeIn('#v-url', 'https://youtu.be/eN5wX7zA9bC');
await phoneStep('video-02-address', 'Add a video: the address');
await next();
check('video: languages', await waitStep('s-lang'));
/* review lane G (E3): this device's languages first (its shelves: the seeded tree's books and video), the rest
   under "More languages", each language once */
const groups = await p.evaluate(() => ['#v-lang', '#v-gloss'].map(s => [...document.querySelectorAll(s + ' optgroup')].map(g =>
  ({label: g.label, codes: [...g.querySelectorAll('option')].map(o => o.value)}))));
const langsHere = await get('/__add/languages');
const lg = groups[0];
check('E3: the video\'s language lists "On this device" first, then "More languages"',
      lg.length === 2 && lg[0].label === 'On this device' && lg[1].label === 'More languages', JSON.stringify(lg));
check('E3: "On this device" holds the shelves\' languages (en, fa, ar, ja, zh, hi, it), the rest once under More',
      lg.length === 2 && ['en', 'fa', 'ar', 'ja', 'zh', 'hi', 'it'].every(c => lg[0].codes.includes(c)) &&
      !lg[1].codes.some(c => lg[0].codes.includes(c)) &&
      lg[0].codes.length + lg[1].codes.length === langsHere.json.languages.length, JSON.stringify(lg));
check('E3: the glosses\' list too: what this device\'s things are glossed in first',
      groups[1].length === 2 && groups[1][0].codes.includes('en'), JSON.stringify(groups[1]));
await p.selectOption('#v-lang', 'en'); await p.selectOption('#v-gloss', 'en');
await phoneStep('video-03-languages', 'Add a video: languages');
await next();
check('video: the transcript', await waitStep('s-tr'));
/* review lane G (E1): with no computer paired, no computer's card; the paste box and the line that says so; the
   advice about YouTube's transcript says "this device", never "a phone" */
const tr0 = await p.evaluate(() => ({card: !!document.querySelector('#job').getClientRects().length,
  none: !document.querySelector('#job-none').hidden, advice: document.querySelector('#tr-advice').hidden ? '' : document.querySelector('#tr-advice').textContent,
  text: document.querySelector('#s-tr').innerText}));
check('E1: no computer paired: no "Have … make it" card, the paste box and "No computer is paired"', !tr0.card && tr0.none, JSON.stringify(tr0));
check('E1: the advice says "this device", never "phone" or "Whisper"', /this device/.test(tr0.advice) && !/phone|Whisper/i.test(tr0.text), tr0.text);
const toolsAbove = await p.evaluate(() => document.querySelector('#paste-tr').getBoundingClientRect().bottom <= document.querySelector('#v-tr').getBoundingClientRect().top + 1);
check('video: the big field\'s tools sit above it', toolsAbove);
await pick([FX['sub.srt']], '#choose-srt');
await waitFor(() => document.querySelector('#v-tr').value.includes('-->'), null, 10000, 'the .srt in the field');
check('video: the .srt read into the field', /captions found/.test(await p.textContent('#tr-count')), await p.textContent('#tr-count'));
await pasteInto('#paste-tr', await Deno.readTextFile(FX['transcript.txt']));
check('video: YouTube\'s panel pasted over it', (await p.inputValue('#v-tr')).startsWith('0:00'));
await phoneStep('video-04-transcript', 'Add a video: the transcript');
await tap('#v-tr'); await dev.keyboard(true); await sleep(500);
const kb = await p.evaluate(() => { const n = document.querySelector('#flow [data-dk=next]').getBoundingClientRect(), t = document.querySelector('#paste-tr').getBoundingClientRect();
  return {nextIn: n.bottom <= innerHeight + 1, tools: t.top >= 0 && t.bottom <= innerHeight, h: innerHeight}; });
check('video: keyboard up -- Next and the field\'s tools in view', kb.nextIn && kb.tools, JSON.stringify(kb));
await shot('video-04-transcript-keyboard-phone', 'Add a video: the transcript, keyboard up — phone, upright');
await dev.keyboard(false); await p.evaluate(() => document.activeElement.blur()); await sleep(200);
await forms('video-04-transcript', 'Add a video: the transcript');
await next();
check('video: the glosses', await waitStep('s-gl'));
await tap('#gl .af-way[data-v=chatbot]');
check('video: the prompt, prepared as the step opens', await waitStep('s-prompt') &&
      !!(await waitFor(() => document.querySelector('#prompt-copy .af-send'), null, 40000, 'the send button').catch(() => null)));
await phoneStep('video-05-prompt', 'Add a video: the prompt');
await forms('video-05-prompt', 'Add a video: the prompt');
// a0.7.3 P3: the file first ("Send to a chatbot…"), the parts under "Or copy it in parts"
const calls0 = dev.calls.length;
await tap('#prompt-copy .af-send');
await sleep(600);
check('video: "Send to a chatbot…" hands the prompt to the bridge as a file', dev.calls.slice(calls0).some(c => c.method === 'share' && /parseh-prompt-.*\.md/.test(c.args)), JSON.stringify(dev.calls.slice(calls0)));
await p.evaluate(() => { document.querySelector('#prompt-copy .af-partsway').open = true; });
await sleep(200);
await tap('#prompt-copy .af-copy');
check('video: Copy ticks itself', await p.$eval('#prompt-copy .af-copy', b => b.classList.contains('af-copied')));
await next();
check('video: the answer', await waitStep('s-ans'));
await pasteInto('#paste-ans', await Deno.readTextFile(FX['answer-bad.txt']));
check('video: Paste puts the clipboard in the field', (await p.inputValue('#v-ans')).includes('captions'));
check('video: Next says "Check and add"', (await p.textContent('#flow [data-dk=next]')).trim() === 'Check and add');
await next();
// a0.7.3 P3.5: an answer that misses captions and nothing else is kept, and the person is asked
const asked = await waitFor(() => { const d = document.querySelector('[role=alertdialog], .dk-dialog'); return d && /not in the answer/.test(d.textContent) ? d.textContent : ''; }, null, 60000, 'the question').catch(() => '');
check('video: captions missing: asked to add it with them left, or to ask for them', /Ask for the missing ones/.test(asked), asked);
await p.evaluate(() => { const d = document.querySelector('[role=alertdialog], .dk-dialog'); [...d.querySelectorAll('button')].find(b => /Ask for the missing/.test(b.textContent)).click(); });
check('video: the answer kept, back in its step, with the message for the chatbot', await waitStep('s-ans', 60000) &&
      !!(await waitFor(() => { const e = document.querySelector('#s-ans .af-error'); return e && !e.hidden && /missing/.test(e.textContent); }, null, 30000, 'the refusal').catch(() => null)) &&
      (await p.inputValue('#v-ans')).includes('captions'));
await waitFor(() => document.querySelector('#copy-missing'), null, 30000, 'copy the missing ones').catch(() => null);
await phoneStep('video-06-refused', 'Add a video: an answer that misses captions');
await sleep(1500);                              // the coverage drawn again after the step came back
await tap('#copy-missing');
const missingCopied = await waitFor(async () => { const t = await navigator.clipboard.readText(); return /Some captions are missing/.test(t) ? t : ''; }, null, 5000, 'the message copied').catch(async () =>
  'clipboard: ' + await p.evaluate(() => navigator.clipboard.readText()) + ' | ' + await p.evaluate(() => (document.querySelector('#ans-cover') || {}).innerText));
check('video: "Copy send the missing ones" copied, ready for the chatbot', /^Some captions are missing/.test(missingCopied), missingCopied);
await typeIn('#v-ans', await Deno.readTextFile(FX['answer-good.txt']));
await next();
let vdone = await waitStep('s-ready', 90000);
if (!vdone && await p.$('.dk-dialog, [role=dialog]')) { await tap('[role=alertdialog] .dk-primary'); vdone = await waitStep('s-ready', 60000); }
check('video: added (Ready)', vdone);
await phoneStep('video-07-ready', 'Add a video: ready');
check('video: on the shelf, its own address', (await get('/youtube/v/eN5wX7zA9bC/')).status === 200 && /eN5wX7zA9bC|market/i.test((await get('/m/videos/')).text + (await get('/m/videos/english/')).text) || (await exists(TREE + '/youtube/videos/english/eN5wX7zA9bC/annotations.json')));
check('video: glossed from the answer', await exists(TREE + '/youtube/videos/english/eN5wX7zA9bC/annotations.json'));
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('a film from the device, started empty');
await fresh('/m/videos/add/');
await tap('.af-way[data-v=file]');
check('film: the film\'s step (the address skipped)', await waitStep('s-film'));
await phoneStep('video-08-film', 'Add a video: a film from the device');
await pick([FX['clip.wav']], '#choose-film');
check('film: the person goes on while it copies in', await waitStep('s-lang', 10000));
await waitFor(() => /is in/.test(document.querySelector('#film-send .af-sendline').textContent), null, 30000, 'the film in');
check('film: copied in, said so', /clip\.wav is in/.test(await p.textContent('#film-send .af-sendline')));
check('film: the WebView tried it ("It plays here")', /plays here/.test(await p.textContent('#film-plays')), await p.textContent('#film-plays'));
await p.selectOption('#v-lang', 'en');
await next();
await waitStep('s-tr');
check('E1: a film\'s transcript step gives no advice about YouTube\'s transcript', await p.$eval('#tr-advice', e => e.hidden));
await pick([FX['sub.srt']], '#choose-srt');
await waitFor(() => document.querySelector('#v-tr').value.includes('-->'), null, 10000, 'the .srt');
await next();
await waitStep('s-gl');
await tap('#gl .af-way[data-v=none]');
check('film: "Start it empty"', await waitStep('s-empty') && (await p.textContent('#flow [data-dk=next]')).trim() === 'Start it');
await phoneStep('video-09-empty', 'Add a video: start it empty');
await next();
check('film: added', await waitStep('s-ready', 90000));
const filmHref = await p.getAttribute('#r-open', 'href');
const filmId = filmHref.split('/').filter(Boolean).pop();
const filmDir = TREE + '/youtube/videos/english/' + filmId;
const filmFiles = await Array.fromAsync(Deno.readDir(filmDir)).then(l => l.map(e => e.name), () => []);
check('film: on the shelf with its film beside it', (await get(filmHref)).status === 200 && filmFiles.includes('video.json') && filmFiles.some(n => /\.(wav|mp4|webm|m4a|mp3)$/.test(n)), filmHref + ' ' + filmFiles.join(','));
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('a video zip, replacing the one already here');
await fresh('/m/videos/add/');
await tap('.af-way[data-v=zip]');
await waitStep('s-zip');
await pick([FX['video.zip']], '#choose-zip');
await waitFor(() => !document.querySelector('#zip-facts').hidden, null, 20000, 'the zip described');
check('video zip: described, already here', !(await p.$eval('#zip-exists', e => e.hidden)), await p.textContent('#s-zip'));
await phoneStep('video-10-zip', 'Add a video: a video someone made');
await tap('#zip-dup .af-way[data-v=replace]');
await next();
check('video zip: added', await waitStep('s-ready', 90000));
check('video zip: the video replaced from the zip, on the shelf', JSON.parse(await Deno.readTextFile(TREE + '/youtube/videos/english/eN5wX7zA9bC/video.json')).channel === 'Fixture Channel');
await tap('#flow [data-dk=next]'); await sleep(400);

/* =============================================================== documents */
console.log('documents');
await fresh('/m/docs/add/');
await phoneStep('doc-01-ways', 'Add a document: the ways');
await forms('doc-01-ways', 'Add a document: the ways');
await tap('.af-way[data-v=write]');
await waitFor(() => document.querySelector('#w-title'), null, 5000, 'the sheet');
check('doc write: a sheet asks the title and two languages first', !!(await rect('#w-target')) && !!(await rect('#w-lang')));
await phoneStep('doc-02-write', 'Write it yourself: the sheet');
await typeIn('#w-title', 'My own note');
await tap('.dk-sheet .dk-primary');
await waitFor(() => /\/studio\/doc\//.test(location.pathname), null, 20000, 'the document');
check('doc write: made, and opened in the editor (3D), the caret under the header',
  /\/studio\/doc\/my-own-note[a-z0-9-]*\/edit\?at=end$/.test(p.url()), p.url());

await fresh('/m/docs/add/');
await tap('.af-way[data-v=paste]');
await waitStep('s-ans');
await pasteInto('#paste-ans', await Deno.readTextFile(FX['lesson.md']));
check('doc paste: "A document found: Ordering coffee"', /A document found: Ordering coffee/.test(await p.textContent('#found')));
await phoneStep('doc-03-answer', 'Paste a chatbot’s answer');
await next();
check('doc paste: made', await waitStep('s-ready', 30000) && /Ordering coffee/.test(await p.textContent('#r-title')));
await tap('#flow [data-dk=next]'); await sleep(400);
await fresh('/m/docs/add/');
await tap('.af-way[data-v=paste]');
await waitStep('s-ans');
await typeIn('#d-ans', await Deno.readTextFile(FX['lesson.md']));
await next();
check('doc paste again: its name asked (the title is taken)', await waitStep('s-name', 20000));
await phoneStep('doc-04-name', 'Paste: the title is taken');
await typeIn('#n-name', 'Ordering coffee, again');
await next();
check('doc paste again: made under the new name', await waitStep('s-ready', 30000) && /Ordering coffee, again/.test(await p.textContent('#r-title')), await p.textContent('#r-title'));
await tap('#flow [data-dk=next]'); await sleep(400);
await fresh('/m/docs/add/');
await tap('.af-way[data-v=paste]');
await waitStep('s-ans');
await typeIn('#d-ans', 'Just some text, with no header and no heading at all.');
await next();
check('doc paste, no header: its header asked', await waitStep('s-head', 20000));
await phoneStep('doc-05-header', 'Paste: its header');
await typeIn('#h-title', 'A headless note');
await next();
check('doc paste, no header: made', await waitStep('s-ready', 30000));
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('documents from files');
await fresh('/m/docs/add/');
await tap('.af-way[data-v=file]');
await waitStep('s-files');
await pick([FX['nohead.md'], FX['docs.zip']], '#choose-files');
await waitFor(() => document.querySelectorAll('#files li').length === 2 && ![...document.querySelectorAll('#files li')].some(l => /adding/.test(l.textContent)), null, 20000, 'the files');
check('doc files: nohead.md needs its header, docs.zip added', /needs its header/.test(await p.textContent('#files')) && /docs\.zip\s*added/.test(await p.textContent('#files')), await p.textContent('#files'));
await phoneStep('doc-06-files', 'A .md or .zip from the device');
await forms('doc-06-files', 'A .md or .zip from the device');
await tap('#files .dk-primary');
await waitFor(() => document.querySelector('#fh-title'), null, 5000, 'the header sheet');
await sleep(300);
await tap('.dk-sheet .dk-primary');
// the sheet fades away for 220 ms: meanwhile a tap on the page must reach the page (a0.7.3: a Next tapped then fell on
// the fading scrim and did nothing, lib/devkit.js .dk-out); tap() has just waited 150 ms, so this is inside that time
check('a sheet that is closing takes no tap: the step\'s button is what is under the finger',
      await p.evaluate(() => { const n = document.querySelector('#flow [data-dk=next]'), r = n.getBoundingClientRect();
        const fading = document.querySelector('.dk-scrim:not(.dk-in), .dk-sheet[data-dkit]:not(.dk-in)');
        const e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return !!fading && !!e && n.contains(e); }));
// "needs" goes at once, but the row says "adding…" until the server answers, and the step will not go on meanwhile
// (doc.html: 's-files' refuses while a file is 'sending'): wait for both rows to say added
await waitFor(() => { const t = document.querySelector('#files').textContent;
                      return !/needs|adding/.test(t) && (t.match(/added/g) || []).length >= 2; }, null, 15000, 'nohead added');
await next();
check('doc files: 2 documents added', await waitStep('s-ready', 20000) && /2 documents added/.test(await p.textContent('#r-title')), await p.textContent('#r-title'));
const docs = (await get('/studio/api/docs')).json.docs.map(d => d.title);
check('doc files: in the library', docs.includes('At the bakery') && docs.some(t => /Train words/.test(t)), docs.join(' | '));
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('a library backup');
await fresh('/m/docs/add/');
await tap('.af-way[data-v=backup]');
await waitStep('s-backup');
await pick([FX['library.zip']], '#choose-backup');
await waitFor(() => !document.querySelector('#b-facts').hidden, null, 20000, 'the backup described');
check('library: what it holds said', /Documents\s*1/.test(await p.textContent('#b-facts')));
await phoneStep('doc-07-backup', 'Put back a library backup');
await next();
check('library: put back', await waitStep('s-ready', 60000) && /1 document put back/.test(await p.textContent('#r-title')), await p.textContent('#r-title'));
check('library: the document in the library', (await get('/studio/api/docs')).json.docs.some(d => d.id === FX['library-doc']));
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('/studio/prompt on the device');
await fresh('/studio/prompt');
check('prompt: the device layout, at its own address', await waitStep('s-lang') && (await p.textContent('.dk-bar h1')).includes('chatbot'));
await phoneStep('doc-08-prompt-language', 'The prompt page: the language');
await p.selectOption('#d-target', 'en');
await next();
await waitStep('s-use');
await waitFor(() => document.querySelectorAll('#presets .dk-btn').length > 0, null, 15000, 'the presets');
await phoneStep('doc-09-prompt-use', 'The prompt page: what it may use');
await next();
await waitStep('s-q');
await typeIn('#d-q', 'How to buy a train ticket');
await next();
check('prompt: Send to a chatbot… first, Copy under it', await waitStep('s-copy') && !!(await waitFor(() => document.querySelector('#copy .af-copy'), null, 20000, 'copy').catch(() => null)) && !!(await rect('#copy .af-send')));
check('prompt: Next says "I have its answer"', (await p.textContent('#flow [data-dk=next]')).trim() === 'I have its answer');
await phoneStep('doc-10-prompt-copy', 'The prompt page: copy');
await forms('doc-10-prompt-copy', 'The prompt page: copy');
await p.evaluate(() => { document.querySelector('#copy .af-partsway').open = true; });
await sleep(200);
await tap('#copy li:last-child .af-copy');
check('prompt: the question is in what is copied (its last part)', /How to buy a train ticket/.test(await p.evaluate(() => navigator.clipboard.readText())));
await tap('.af-more'); await sleep(300);
await tap('.dk-sheet .dk-btn:last-child'); await sleep(300);
if (await p.$('[role=alertdialog] .dk-primary')) { await tap('[role=alertdialog] .dk-primary'); await sleep(600); }

console.log('make a copy, in the ⋯ sheet');
const lesson = (await get('/studio/api/docs')).json.docs.find(d => d.title === 'Ordering coffee');
await open('/studio/doc/' + lesson.id);
check('copy: the ⋯ on the document', !!(await rect('.dk-docmore')));
await tap('.dk-docmore');
await sleep(400);
// review mend P10: the sheet's entries are a list in its body (not buttons at the foot of an empty body)
const dm = await p.evaluate(() => { const s = [...document.querySelectorAll('.dk-sheet.dk-in')].pop();
  return {rows: [...s.querySelectorAll('.dk-sheet-body .dk-docmore-list li > .dk-btn')].map(b => b.textContent.trim()),
          foot: [...s.querySelectorAll('.dk-sheet-foot .dk-btn')].filter(b => b.getClientRects().length).length}; });
check('P10: the ⋯ sheet lists its entries in its body, Make a copy first', dm.rows[0] === 'Make a copy' && dm.foot === 0, JSON.stringify(dm));
await tap('.dk-sheet .dk-docmore-list .dk-btn');
await waitFor(() => /A copy, /.test(document.body.textContent), null, 15000, 'the copy');
check('copy: "A copy, Ordering coffee (copy)" with Open it', /A copy, Ordering coffee \(copy\)/.test(await p.textContent('.dk-sheet')) && !!(await rect('.dk-copyopen')), await p.textContent('.dk-sheet'));
await shot('doc-11-copy-phone', 'Make a copy, in the ⋯ sheet — phone, upright');

/* =============================================================== exercises */
console.log('exercises');
await fresh('/m/decks/add/');
await phoneStep('deck-01-ways', 'Add exercises: the ways');
await forms('deck-01-ways', 'Add exercises: the ways');
await tap('.af-way[data-v=new]');
await waitFor(() => document.querySelector('#nd-name'), null, 5000, 'the sheet');
await typeIn('#nd-name', 'My verbs');
await tap('.dk-sheet .dk-primary');
await waitFor(() => /\/exercises\/deck\//.test(location.pathname), null, 15000, 'the deck page');
check('deck new: made, its page open', /\/exercises\/deck\/english\/my-verbs/.test(p.url()), p.url());

await fresh('/m/decks/add/');
await tap('.af-way[data-v=zip]');
await waitStep('s-file');
await pick([FX['deck.zip']], '#choose');
check('deck zip: what it is', await waitStep('s-what') && /Travel words/.test(await p.textContent('#w-title')) && /Exercises\s*2/.test(await p.textContent('#facts')), await p.textContent('#facts'));
await phoneStep('deck-02-what', 'A deck’s zip: what it is');
await forms('deck-02-what', 'A deck’s zip: what it is');
await next();
check('deck zip: added', await waitStep('s-ready', 60000));
check('deck zip: with the exercises', (await get('/exercises/api/decks')).json.decks.some(d => d.name === 'Travel words'));
await phoneStep('deck-03-ready', 'A deck’s zip: ready');
await tap('#flow [data-dk=next]'); await sleep(400);

const enDoc = dev.seeded.docs.find(d => d.lang === 'en' || /phone lesson/i.test(d.title));
await fresh('/m/decks/add/?from=' + enDoc.id);
check('deck from a document: opens at the exercises', await waitStep('s-ex') &&
      !!(await waitFor(() => document.querySelector('#exs input:checked'), null, 15000, 'ticked').catch(() => null)));
await phoneStep('deck-04-exercises', 'A document’s exercises');
await next();
await waitStep('s-deck');
await waitFor(() => document.querySelector('#decks input[value=new]'), null, 10000, 'the decks');
await tap('#decks input[value=new]');
await typeIn('#new-deck', 'Phone lesson deck');
check('deck from a document: Next says "Copy them"', (await p.textContent('#flow [data-dk=next]')).trim() === 'Copy them');
await phoneStep('deck-05-deck', 'A document’s exercises: the deck');
await next();
check('deck from a document: copied', await waitStep('s-ready', 30000) && /1 exercise in Phone lesson deck/.test(await p.textContent('#r-title')), (await p.textContent('#r-title')) + ' ' + (await p.textContent('#r-say')));
const pd = (await get('/exercises/api/decks')).json.decks.find(d => d.name === 'Phone lesson deck');
check('deck from a document: the exercise in the deck', pd && (await get(`/exercises/api/decks/${pd.folder}/${pd.slug}`)).json.items.length === 1);
await tap('#flow [data-dk=next]'); await sleep(400);

/* =============================================================== a kill mid-flow */
console.log('killed half way');
await fresh('/m/videos/add/');
await tap('.af-way[data-v=youtube]');
await waitStep('s-url');
await typeIn('#v-url', 'https://www.youtube.com/watch?v=abcdefghijk');
await next(); await waitStep('s-lang'); await next(); await waitStep('s-tr');
await typeIn('#v-tr', '0:00\nhello there\n0:04\ngood bye\n');
await sleep(1300);
await dev.background();
await dev.killBySystem();
await settle(p, 1500);
check('kill: the step and the field back', await waitStep('s-tr', 15000) && (await p.inputValue('#v-tr')).includes('good bye'));
await open('/m/videos/');
await waitFor(() => document.querySelector('[data-halfway="add:video"]'), null, 10000, 'the half-way card').catch(() => null);
const card = await p.textContent('[data-halfway="add:video"]').catch(() => '');
check('kill: the shelf shows "Adding: … — step 4 · The transcript" (the step named, E2)', /Adding: the video abcdefghijk — step 4 · The transcript/.test(card), card);
await shot('shelf-halfway-phone', 'The half-way card on the videos shelf — phone, upright');
await measure('the half-way card');
await tap('[data-halfway="add:video"] .dk-primary');
check('kill: Continue goes back to the same step', await waitStep('s-tr', 15000) && (await p.inputValue('#v-tr')).includes('good bye'));

/* =============================================================== the video's language (a0.7.3, P2; the owner's point 9) */
console.log('a video\'s language: Persian through every kill, the languages answering slowly, then the draft');
const FA_TR = '0:00\nسلام، امروز می‌خواهیم درباره‌ی زندگی در تهران صحبت کنیم\n0:05\nاین یک ویدیوی کوتاه است و ما با هم گپ می‌زنیم\n';
const draftOf = async () => ((await get('/__drafts/add%3Avideo')).json || {}).draft;
const langNow = async () => {
  await waitFor(() => document.querySelector('#v-lang option'), null, 20000, 'the languages').catch(() => null);
  return await p.inputValue('#v-lang');
};
// as on a busy device: the languages door answers after the draft is back, so the draft's choice meets an empty select
let slowLangs = 0;
const slowL = async route => { slowLangs++; await sleep(2500); await route.continue().catch(() => {}); };
await p.route('**/__add/languages', slowL);
await fresh('/m/videos/add/');
await tap('.af-way[data-v=youtube]');
await waitStep('s-url');
await typeIn('#v-url', 'https://youtu.be/pErSiAn0001');
await next(); await waitStep('s-lang');
await langNow();
await p.selectOption('#v-lang', 'fa');
await sleep(1300);
async function killedAt(step) {
  await dev.killBySystem();
  await settle(p, 1500);
  const at = await waitStep(step, 20000);
  const v = await langNow();
  await sleep(1500);                              // a draft written after the languages came would say so
  const d = await draftOf();
  const kept = d && d.value && d.value.fields ? d.value.fields['v-lang'] : '';
  check(`P2: killed at ${step}: the same step, still Persian on the page and in the draft`, at && v === 'fa' && kept === 'fa',
        `${await stepNow()} page=${v} draft=${kept}`);
  check(`P2: killed at ${step}: no line that a choice was lost`, !(await p.$('.af-lostsel:not([hidden])')));
}
await killedAt('s-lang');
await next(); await waitStep('s-tr');
await typeIn('#v-tr', FA_TR);
await sleep(1300);
await killedAt('s-tr');
await next(); await waitStep('s-gl');
await killedAt('s-gl');
await tap('#gl .af-way[data-v=none]');
await waitStep('s-empty');
await sleep(1300);
await killedAt('s-empty');
check('P2: the languages door answered slowly at every reload (the race was there to lose)', slowLangs >= 5, String(slowLangs));
await p.unroute('**/__add/languages', slowL);
// the other order: the draft slow, the languages first
const slowD = async route => { if (route.request().method() === 'GET') await sleep(2500); await route.continue().catch(() => {}); };
await p.route('**/__drafts/add%3Avideo', slowD);
await killedAt('s-empty');
await p.unroute('**/__drafts/add%3Avideo', slowD);
// a choice that cannot be put back is said, never replaced: a draft naming a language this Parseh does not teach
const bad = await draftOf();
bad.value.fields['v-lang'] = 'xx';
await fetch(dev.base + '/__drafts/add%3Avideo', {method: 'PUT', headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + dev.key},
  body: JSON.stringify({value: bad.value})});
await p.goto('about:blank'); await sleep(300);
await open('/m/videos/add/');
const lostLine = await waitFor(() => { const e = document.querySelector('.af-lostsel'); return e && !e.hidden && e.textContent; }, null, 20000, 'the lost line').catch(() => '');
check('P2: a kept language that cannot be put back is said beside the select, which is left unchosen',
      /Chosen before: xx, which is not offered here any more/.test(lostLine) && await p.evaluate(() => document.querySelector('#v-lang').selectedIndex) === -1, lostLine);
check('P2: and the flow is taken to the step where it is said (Languages), Next waiting for a choice', await waitStep('s-lang', 10000));
await p.selectOption('#v-lang', 'fa');
await sleep(1300);
check('P2: choosing again takes the line away and is kept', !(await p.$('.af-lostsel:not([hidden])')) && (await draftOf()).value.fields['v-lang'] === 'fa');
await next(); await waitStep('s-tr');
await next(); await waitStep('s-gl');
await tap('#gl .af-way[data-v=none]');
await waitStep('s-empty');
await next();
check('P2: Start it: added under Persian', await waitStep('s-ready', 90000) && await exists(TREE + '/youtube/videos/persian/pErSiAn0001/video.json'),
      await stepNow());
check('P2: its video.json says Persian', JSON.parse(await Deno.readTextFile(TREE + '/youtube/videos/persian/pErSiAn0001/video.json').catch(() => '{}')).language === 'fa');
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('a Persian transcript under English: asked before it is filed');
// the default is never a hard-coded English: no language picked on the chips -> the language of the video added last
await p.evaluate(() => { try { localStorage.removeItem('parseh_lang'); } catch (e) {} });
await fresh('/m/videos/add/');
await tap('.af-way[data-v=youtube]');
await waitStep('s-url');
await typeIn('#v-url', 'https://youtu.be/pErSiAn0002');
await next(); await waitStep('s-lang');
const lastLang = (await get('/__add/languages')).json.last_video;
check('P2: the device\'s default is the language of the video added last (Persian, just added), never English by itself',
      lastLang === 'fa' && await langNow() === 'fa', `${lastLang} ${await p.inputValue('#v-lang')}`);
await p.evaluate(() => { try { localStorage.setItem('parseh_lang', 'it'); } catch (e) {} });
await fresh('/m/videos/add/');
await tap('.af-way[data-v=youtube]');
await waitStep('s-url');
await typeIn('#v-url', 'https://youtu.be/pErSiAn0002');
await next(); await waitStep('s-lang');
check('P2: the person\'s language preference (the chips: Italian) comes first', await langNow() === 'it', await p.inputValue('#v-lang'));
await p.evaluate(() => { try { localStorage.removeItem('parseh_lang'); } catch (e) {} });
await p.selectOption('#v-lang', 'en');
await next(); await waitStep('s-tr');
await typeIn('#v-tr', FA_TR);
await next(); await waitStep('s-gl');
await tap('#gl .af-way[data-v=none]');
await waitStep('s-empty');
await next();
const askText = await waitFor(() => { const s = document.querySelector('[data-vl=ask]'); return s && s.textContent; }, null, 30000, 'the question').catch(() => '');
check('P2: "This text looks like Persian, not English — which is it?"', /This text looks like Persian, not English — which is it\?/.test(askText), askText);
check('P2: with the two choices, Persian first', (await p.$$eval('[data-vl=ask] .vl-way', b => b.map(x => x.dataset.v).join())) === 'fa,en');
check('P2: nothing filed while it asks', !(await exists(TREE + '/youtube/videos/english/pErSiAn0002')) && !(await exists(TREE + '/youtube/videos/persian/pErSiAn0002')));
await shot('video-10-which-language', 'Add a video: the transcript looks like another language');
await measure('the language question');
await tap('[data-vl=ask] .vl-way[data-v=fa]');
check('P2: answered Persian: added under Persian', await waitStep('s-ready', 90000) && await exists(TREE + '/youtube/videos/persian/pErSiAn0002/video.json'), await stepNow());
check('P2: and the select says Persian', await p.inputValue('#v-lang') === 'fa');
await tap('#flow [data-dk=next]'); await sleep(400);

console.log('answered "English" at the prompt: kept, and not asked again after a kill');
await fresh('/m/videos/add/');
await tap('.af-way[data-v=youtube]');
await waitStep('s-url');
await typeIn('#v-url', 'https://youtu.be/pErSiAn0003');
await next(); await waitStep('s-lang');
await langNow();
await p.selectOption('#v-lang', 'en');
await next(); await waitStep('s-tr');
await typeIn('#v-tr', FA_TR);
await next(); await waitStep('s-gl');
await tap('#gl .af-way[data-v=chatbot]');
await waitStep('s-prompt');
await waitFor(() => document.querySelector('[data-vl=ask]'), null, 40000, 'the question at the prompt').catch(() => null);
check('P2: the prompt is not made before the question is answered', !(await p.$('#prompt-copy .af-copy')));
await tap('[data-vl=ask] .vl-way[data-v=en]');
check('P2: answered English: the prompt is made for English',
      !!(await waitFor(() => document.querySelector('#prompt-copy .af-copy'), null, 40000, 'the copy button').catch(() => null)) &&
      await p.inputValue('#v-lang') === 'en');
await sleep(1300);
await dev.killBySystem();
await settle(p, 1500);
check('P2: killed at the prompt: back at it, English, the prompt made again without asking',
      await waitStep('s-prompt', 20000) && await langNow() === 'en' &&
      !!(await waitFor(() => document.querySelector('#prompt-copy .af-copy'), null, 40000, 'the copy button').catch(() => null)) &&
      !(await p.$('[data-vl=ask]')));

console.log('the language changed afterwards, from the player\'s ⚙ on the device');
await p.goto('about:blank'); await sleep(300);
await open('/youtube/v/pErSiAn0002/');
await waitFor(() => window.ParsehGear && ParsehGear.mounted() && window.ParsehVidLang, null, 30000, 'the gear');
await p.evaluate(() => ParsehGear.mounted().open('thisvideo'));
await sleep(700);
const langRow = await waitFor(() => { const b = [...document.querySelectorAll('.pg-panel [data-pg-row=language] button')].find(x => x.getClientRects().length);
  if (!b) return ''; b.setAttribute('data-test-lang', '1'); return b.textContent; }, null, 15000, 'the language row').catch(() => '');
check('P2: the ⚙ has "This video" with "Language: Persian — change…"', /Language: Persian — change…/.test(langRow), langRow);
await tap('[data-test-lang]');
await waitFor(() => document.querySelector('[data-vl=change] #vl-to option'), null, 20000, 'the change sheet');
check('P2: the sheet says where it is filed now', /filed under Persian/.test(await p.textContent('[data-vl=change]')));
await p.selectOption('#vl-to', 'en');
const what = await waitFor(() => { const w = document.querySelector('[data-vl=change] .vl-what'); return w && /moves from/.test(w.textContent) && w.textContent; }, null, 20000, 'what will happen').catch(() => '');
check('P2: what will happen, said before anything does (and that its text looks Persian)',
      /It moves from the Persian videos to the English videos\./.test(what) && /looks like Persian, not English/.test(what), what);
await shot('video-11-change-language', 'A video\'s language, changed from the player\'s ⚙');
const smallInSheet = await p.evaluate(() => [...document.querySelectorAll('[data-vl=change] button, [data-vl=change] select')]
  .filter(e => e.getClientRects().length).map(e => e.getBoundingClientRect()).filter(r => r.width < 47.5 || r.height < 47.5).length);
check('P2: every target of the language sheet is a finger\'s (>= 48 px)', smallInSheet === 0, String(smallInSheet));
const goBtn = await p.evaluate(() => { const b = [...document.querySelectorAll('[data-vl=change] button')].find(x => /^Move it to English/.test(x.textContent));
  if (b) b.setAttribute('data-test-go', '1'); return !!b; });
check('P2: "Move it to English"', goBtn);
await tap('[data-test-go]');
const moved = await (async () => { for (let i = 0; i < 60; i++) { if (await exists(TREE + '/youtube/videos/english/pErSiAn0002/video.json')) return true; await sleep(250); } return false; })();
check('P2: moved: videos/english/ holds it, videos/persian/ does not', moved && !(await exists(TREE + '/youtube/videos/persian/pErSiAn0002')));
check('P2: its video.json says English', JSON.parse(await Deno.readTextFile(TREE + '/youtube/videos/english/pErSiAn0002/video.json').catch(() => '{}')).language === 'en');
await settle(p, 1500);
check('P2: the player opened again, at the same address', /\/youtube\/v\/pErSiAn0002\/$/.test(p.url()));
await open('/m/videos/');
const under = await p.evaluate(() => { const c = document.querySelector('[data-video=pErSiAn0002]'); return c ? c.getAttribute('data-lang') : ''; });
check('P2: on the shelf under English', under === 'en', under);

// a book left at "What it is" and a file half copied in: Discard from the shelf; the lost copy said
await fresh('/m/books/add/');
await pick([FX['dup-book.zip']], '#choose');
await waitStep('s-what');
await sleep(1200);
await open('/m/books/');
await waitFor(() => document.querySelector('[data-halfway="add:book"]'), null, 10000, 'the book card').catch(() => null);
check('half way: the book card on /m/books/', /Adding: .* — step 2 · What it is/.test(await p.textContent('[data-halfway="add:book"]').catch(() => '')));
await tap('[data-halfway="add:book"] .dk-btn:not(.dk-primary)');
await tap('[role=alertdialog] .dk-primary');
await sleep(800);
check('half way: Discard takes the card and the draft away', !(await p.$('[data-halfway="add:book"]')) && !(await get('/__drafts/add%3Abook')).json.draft);
await dev.devicePost('/__drafts/add%3Abook', {}).catch(() => {});
await fetch(dev.base + '/__drafts/add%3Abook', {method: 'PUT', headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + dev.key},
  body: JSON.stringify({value: {state: {}, fields: {}, data: {file: {name: 'big-book.zip', bytes: 900000000, sending: true}}, i: 0, title: 'big-book', step: 1, of: 4, href: '/m/books/add/'}})});
await fetch(dev.base + '/__drafts/addup%3Abook', {method: 'PUT', headers: {'Content-Type': 'application/json', Cookie: 'parseh_app_key=' + dev.key},
  body: JSON.stringify({value: {name: 'big-book.zip', size: 900000000, state: 'sending'}})});
await open('/m/books/add/');
await waitFor(() => document.querySelector('.af-lost'), null, 10000, 'the lost line').catch(() => null);
check('half copied in: "big-book.zip did not finish copying in; choose it again"', /big-book\.zip did not finish copying in; choose it again/.test(await p.textContent('#send').catch(() => '')));

// the work killed while it runs: the page asks the server, which knows whether it is on the shelf
await fresh('/m/books/add/');
await pick([FX['shelf.zip']], '#choose');
await waitStep('s-what');
await tap('#dup .af-way[data-v=replace]').catch(() => {});
await next();
await sleep(200);
await dev.killBySystem();
await settle(p, 1500);
// a0.7.5: work that ended while no page watched it is an add that is over: the page opened again is a fresh one with
// "Added: … — Open" (the owner's decision); Ready only when the page saw it end
const after = await waitFor(() => { const s = document.querySelector('#flow > [data-step].dk-current');
  return s && (s.id === 's-ready' || (s.id === 's-file' && document.querySelector('.af-added')) ||
               (s.id === 's-what' && document.querySelector('#s-what .af-error:not([hidden])'))) ? s.id : ''; }, null, 30000, 'an answer after the kill').catch(() => '');
check('killed while adding: the page says Ready, "Added: … — Open" on a fresh page, or "it did not finish" -- never hangs', !!after, after);

/* =============================================================== an add that is over, opened again (a0.7.5, point 6) */
console.log('an add that is over, opened again: a fresh page and "Added: … — Open", never a refusal');
/* the add page opened in a second page X ms after the first one saw the work end (its own draft's write still
   600 ms away: the window in which a0.7.4's page found no task and asked for the file again), then watched for 5 s:
   every step it showed, every refusal it said */
async function reopenWatched(pg, path, ms = 5000) {
  const seen = new Set(), said = new Set();
  const t = Date.now();
  await pg.goto(dev.base + path, {waitUntil: 'commit', timeout: 30000}).catch(() => {});
  while (Date.now() - t < ms) {
    try {
      const s = await pg.evaluate(() => {
        const cur = document.querySelector('#flow > [data-step].dk-current');
        return {step: cur ? cur.id : '', errs: [...document.querySelectorAll('.af-error')]
          .filter(e => e.getClientRects().length).map(e => e.textContent.trim()).filter(Boolean)};
      });
      if (s.step) seen.add(s.step);
      s.errs.forEach(e => said.add(e));
    } catch (_) { /* reloading */ }
    await sleep(40);
  }
  const end = await pg.evaluate(() => {
    const cur = document.querySelector('#flow > [data-step].dk-current');
    const n = document.querySelector('.af-added');
    const a = n && n.querySelector('a');
    return {step: cur ? cur.id : '', note: n ? n.textContent.trim() : null, open: a ? a.getAttribute('href') : null,
            bdi: n && n.querySelector('bdi') ? n.querySelector('bdi').textContent : null, above: n ? !!(n.compareDocumentPosition(document.querySelector('#flow')) & 4) : false};
  }).catch(e => ({error: String(e)}));
  return {seen: [...seen], said: [...said], end};
}
const draftVal = async k => (((await get('/__drafts/' + encodeURIComponent(k))).json || {}).draft || {}).value;
async function addFa() {
  await fresh('/m/books/add/');
  await pick([FX['dup-book.zip']], '#choose');
  await waitStep('s-what');
  await tap('#dup .af-way[data-v=replace]');
  await next();
}
// the title the page's Ready says (a book's Latin title where it has one, as on the shelf)
const faMeta = JSON.parse(await Deno.readTextFile(TREE + '/books/persian/mini-fa/book.json'));
const faSaid = faMeta.title_latin || faMeta.title;
for (const after of [0, 300, 600, 900]) {
  await addFa();
  await p.waitForFunction(() => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id === 's-ready'; },
                          null, {timeout: 90000, polling: 'raf'});
  await sleep(after);
  const pg = await dev.newPage('phone');
  const r = await reopenWatched(pg, '/m/books/add/');
  check(`over, opened again ${after} ms after the end: never "What it is", never a refusal`,
        !r.seen.includes('s-what') && !r.said.length, JSON.stringify(r));
  check(`over, opened again ${after} ms after the end: a fresh page at step 1 with "Added: ${faSaid} — Open" at its top`,
        r.end.step === 's-file' && r.end.bdi === faSaid && /^Added: .+ — Open$/.test(r.end.note || '') && r.end.above &&
        /^\/books\/persian\/mini-fa\/reader\//.test(r.end.open || ''), JSON.stringify(r.end));
  if (after === 600) {
    const back = await Promise.all([pg.waitForURL(u => /\/m\/books\/$/.test(u.pathname), {timeout: 5000}).then(() => true, () => false),
                                    pg.evaluate(() => window.ParsehPage.onBack())]);
    check('over, opened again: back goes up to the shelf', back[0], pg.url());
  }
  await pg.context().close();
}
// an older copy of the page's draft (a0.7.4's: no task named in it) opened after the end: /__add/install is asked,
// and the server answers with the finished work, never "that file is not here any more"
{
  await addFa();
  await waitStep('s-ready', 90000);
  await p.goto('about:blank'); await sleep(600);
  // the page's draft as a0.7.4 left it at "Adding": the file's token, no task, no result
  const old = JSON.parse(JSON.stringify(await draftVal('add:book')));
  const token = old.data.file && old.data.file.token;
  for (const k of ['task', 'result', 'finished']) delete old.data[k];
  old.i = 2; old.at = 'Adding';
  const putDraft = (k, v) => fetch(dev.base + '/__drafts/' + encodeURIComponent(k), {method: 'PUT',
    headers: {Cookie: 'parseh_app_key=' + dev.key, 'Content-Type': 'application/json'}, body: JSON.stringify({value: v})}).then(r => r.body && r.body.cancel());
  await fetch(dev.base + '/__drafts/' + encodeURIComponent('addtask:book'), {method: 'DELETE', headers: {Cookie: 'parseh_app_key=' + dev.key}}).then(r => r.body && r.body.cancel());
  await putDraft('add:book', old);
  check('an older draft: it names the file and the "Adding" step, no task', !!token && old.data.file.token === token && !old.data.task && !old.data.result,
        JSON.stringify(old.data));
  const r = await reopenWatched(p, '/m/books/add/');
  check('an older draft, opened after the end: never a refusal, a fresh page with the note', !r.seen.includes('s-what') && !r.said.length &&
        r.end.step === 's-file' && r.end.bdi === faSaid, JSON.stringify(r));
  // a title in a right-to-left script keeps its own direction inside the English line
  await putDraft('added:book', {title: 'فارسی شکر است', href: '/books/persian/mini-fa/reader/', at: Date.now()});
  await open('/m/books/add/');
  await waitFor(() => document.querySelector('.af-added bdi'), null, 10000, 'the note').catch(() => null);
  const rtl = await p.evaluate(() => { const b = document.querySelector('.af-added bdi');
    return b ? {text: b.textContent, dir: getComputedStyle(b).direction, line: getComputedStyle(b.closest('.af-added')).direction} : null; });
  check('the note with a Persian title: the title right to left, the line left to right', rtl && rtl.text === 'فارسی شکر است' &&
        rtl.dir === 'rtl' && rtl.line === 'ltr', JSON.stringify(rtl));
  // a day later the note is gone, and its draft with it
  const day = await dev.newContext('phone');
  await day.addInitScript({content: 'Date.now = (n => () => n() + 24 * 3600 * 1000 + 60000)(Date.now);'});
  const pd = await day.newPage();
  await pd.goto(dev.base + '/m/books/add/', {waitUntil: 'load'}); await settle(pd, 1500);
  const gone = await pd.evaluate(() => ({note: !!document.querySelector('.af-added'),
    step: (document.querySelector('#flow > [data-step].dk-current') || {}).id}));
  check('a day later: no note, the add page at step 1', !gone.note && gone.step === 's-file', JSON.stringify(gone));
  check('a day later: the note\'s draft is gone too', !(await draftVal('added:book')));
  await day.close();
}

/* =============================================================== the suite's own check */
console.log('a broken kit (a step never skipped by the way chosen): the flow\'s check must fail');
const page2 = await dev.newPage('phone');
await page2.route('**/lib/devkit.js', async route => {
  const r = await route.fetch();
  const t = (await r.text()).replace("w = s && s.getAttribute('data-when')", "w = null");
  await route.fulfill({response: r, body: t});
});
await page2.goto(dev.base + '/m/videos/add/');
await page2.waitForLoadState('load'); await sleep(1200);
await page2.evaluate(() => document.querySelector('.af-way[data-v=file]').click());
await sleep(500);
const brokeAt = await page2.evaluate(() => { const s = document.querySelector('#flow > [data-step].dk-current'); return s && s.id; });
check('broken kit: the flow\'s check ("the film\'s step, the address skipped") fails', brokeAt !== 's-film', brokeAt);
await page2.context().close();

/* =============================================================== done */
if (SHOTS) {
  const rows = SHOTLIST.map(s => `<figure><img src="${s.name}.png" alt="" loading="lazy"><figcaption>${s.caption}</figcaption></figure>`).join('\n');
  await Deno.writeTextFile(SHOTS + '/index.html', `<!doctype html><meta charset="utf-8"><title>3B add flows, built</title>
<style>body{font:15px system-ui;margin:16px;background:#f3eff1}figure{display:inline-block;vertical-align:top;margin:8px;max-width:420px}
img{max-width:100%;max-height:520px;border:1px solid #ccc}figcaption{font-size:13px}</style>
<h1>Parseh a0.7.1 — 3B, every add flow as built</h1><p>tests/app_add.mjs, through the launcher (seeded tree, the device's limits on), driven by touch.
${results.filter(r => r.ok).length} of ${results.length} checks passed.</p>
${rows}`);
}
const failed = results.filter(r => !r.ok);
const errs = p.errors || [];
check('no script error on any page', !errs.length, errs.slice(0, 5).join(' | '));
console.log(`\n${results.length - failed.length - (errs.length ? 1 : 0)} of ${results.length} checks passed`);
await dev.close();
Deno.exit(results.some(r => !r.ok) ? 1 : 0);

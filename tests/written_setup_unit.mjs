// SPDX-License-Identifier: GPL-3.0-or-later
// IS ANYTHING SET UP TO LOOK A WORD UP (a0.8.7, lib/written.js ParsehWritten.attach): the written entries ship with
// Parseh (data/written/<code>-en.written.tsv: fa, ar, tr, hi, ja) and are no dictionary, so an answer with no
// dictionary, no corpus of translated sentences and no translator still says "Nothing is set up to look … words up"
// and where to set one up, the written block, where the word has one, under it.  0dc56dc9 counted the written entries
// in the server's `help`, and a Hindi reader with no dictionary said "nothing here has anything to say" instead.
// lib/written.js alone, in a blank page of the computer's Chromium (no server), with the answers the server gives.
//     CHROME_BIN=… deno run --allow-all tests/written_setup_unit.mjs
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done } from './lib/check.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const SRC = await Deno.readTextFile(ROOT + '/lib/written.js');
const br = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
try {
  const p = await (await br.newContext()).newPage();
  const errs = [];
  p.on('pageerror', e => errs.push(e.message));
  // an answer as serve.py _lookup_one gives it, with or without one written entry for the word
  const ans = (o, rows) => Object.assign({ok: true, available: false, corpus_available: false, written_available: true, help: true,
    written_rows: rows ? [{word: 'घर', i: 0, written: [{id: 'w1', headword: 'घर', pos: 'noun', meaning: 'house', explained_in: 'en'}]}] : [],
    written_source: {name: 'Written entries (AI model)', by: 'a model', licence: 'CC BY-SA 4.0'}}, o);
  const draw = (j, lang, o, setup) => p.evaluate(([src, j, lang, o, setup]) => {
    document.body.innerHTML = '<div class="dict m-dict" id="whole"></div>';
    delete window.ParsehWritten; delete window.MT;
    if (setup === 'mt') window.MT = {ready: true};
    if (setup === 'app') document.documentElement.setAttribute('data-app', '1'); else document.documentElement.removeAttribute('data-app');
    // eslint-disable-next-line no-new-func
    new Function(src)();
    const whole = document.getElementById('whole');
    if (setup === 'inner') { const d = document.createElement('div'); whole.appendChild(d); window.ParsehWritten.attach(d, j, lang, o); }
    window.ParsehWritten.attach(whole, j, lang, o);
    if (setup === 'twice') window.ParsehWritten.attach(whole, j, lang, o);
    const hints = [...whole.querySelectorAll('[data-set-up]')];
    const first = whole.firstElementChild;
    return {hints: hints.length, first: first ? first.textContent.replace(/\s+/g, ' ').trim().slice(0, 40) : '',
            bare: whole.querySelectorAll(':scope > .dnone').length, href: hints[0] && hints[0].querySelector('a') ? hints[0].querySelector('a').getAttribute('href') : '',
            written: whole.querySelectorAll('[data-written]').length,
            order: hints[0] && whole.querySelector('[data-written]')
              ? !!(hints[0].compareDocumentPosition(whole.querySelector('[data-written]')) & Node.DOCUMENT_POSITION_FOLLOWING) : null};
  }, [SRC, j, lang, o, setup || '']);

  let f = await draw(ans({}, true), {code: 'hi', dir: 'ltr', name: 'Hindi'}, {mt: false});
  check(f.hints === 1 && f.first === 'Nothing is set up to look Hindi words up' && f.href === '/settings/reading-help/',
     'no dictionary, no corpus, no translator, a written entry: the answer says nothing is set up, and where', f);
  check(f.written === 1 && f.order === true, 'and the written block under it', f);
  f = await draw(ans({}, false), {code: 'hi', name: 'Hindi'}, {mt: false});
  check(f.hints === 1 && f.first === 'Nothing is set up to look Hindi words up' && f.written === 0,
     'no written entry for the word: the same line, no block', f);
  f = await draw(ans({}, false), {code: 'hi'}, {mt: false, name: 'Hindi'});
  check(f.first === 'Nothing is set up to look Hindi words up', "the language's name from the caller (the player)", f);
  f = await draw(ans({available: true}, true), {code: 'fa', name: 'Persian'}, {mt: false});
  check(f.hints === 0 && f.written === 1, 'a dictionary here: no such line, the block as before', f);
  f = await draw(ans({corpus_available: true}, false), {code: 'fa', name: 'Persian'}, {mt: false});
  check(f.hints === 0, 'a corpus of translated sentences here: no such line', f);
  f = await draw(ans({}, false), {code: 'tr', name: 'Turkish'}, {mt: true});
  check(f.hints === 0, "a translator here (the caller's): no such line", f);
  f = await draw(ans({}, false), {code: 'ja', name: 'Japanese'}, undefined, 'mt');
  check(f.hints === 0, "a translator here (the book reader's own MT, a reader built earlier passes nothing): no such line", f);
  f = await draw(ans({}, true), {code: 'ar', name: 'Arabic'}, {mt: false}, 'twice');
  check(f.hints === 1 && f.written === 1, 'drawn twice into the same answer: the line once, the block once', f);
  f = await draw(ans({}, true), {code: 'ar', name: 'Arabic'}, {mt: false}, 'inner');
  check(f.hints === 1, "a part of the answer drawn first, then the whole: the line once, at the answer's head", f);
  check(f.bare === 0, "the line stands when 'what Parseh chose' takes the bare .dnone lines away", f);
  f = await draw(ans({}, true), {code: 'hi', name: 'Hindi'}, {mt: false}, 'app');
  check(f.hints === 1 && f.href === '/m/settings/reading/', "in the app: the link is this device's own page, which the app opens", f);
  check(!errs.length, 'no page error', errs);
} finally { await br.close(); }
done();

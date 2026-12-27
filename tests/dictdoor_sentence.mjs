// SPDX-License-Identifier: GPL-3.0-or-later
// A WORD OPENED WITH ITS SENTENCE at the Dictionary door (docs/dictionary.md "A word with its sentence"), driven in a
// browser: /dictionary/<code>/?q=<word>&s=<sentence>&at=<offset>.  On the fixtures (tests/dictdoor_harness.py
// fixture --bilingual) and the harness's stand-in analyzer for Italian (DD_STAND_IN=it); Persian has no analyzer here.
//   - the sentence is shown under the box, the word marked, with "Without the sentence", which drops it from the address
//   - the reading in the sentence comes first, marked (tu parti: partire; le parti: parte), nothing removed
//   - a language with no analyzer here shows the sentence and says in one line it was not used
//   - an entry page reached from it keeps the way back to the search with its sentence
//   - shown in a sheet of the app (frame=sheet in the address, never guessed), it draws no app bar of its own, and
//     its links keep frame=sheet
//   - a compound the page resolved (pieces=<at>:<len>,...) is answered as given, its pieces marked
//   - the text's variety (variety=<key>) puts its own sections first among those that answer, kept on the links
//   - in a frame, ParsehBridge.app() (lib/appbridge.js) gives a same-origin parent's app object
//   - with no extension, the Dehkhoda block offers its install in Firefox (and says it is for Firefox elsewhere)
//   - NOTHING OF THE SENTENCE LEAVES THE COMPUTER: no request off the computer, and no link the page offers to an
//     online dictionary holds a word of the sentence other than the word itself
//   deno run --allow-all tests/dictdoor_sentence.mjs        (CHROME_BIN, PARSEH_PYTHON)
import { chromium } from 'npm:playwright-core@1.52.0';
import { check as soft, helper, still, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'dds-'});
// a soft check, as the suite's own was (its name first): a failure is said with what was seen and the suite goes on
const checked = (name, ok, detail) => soft(ok, name, ok || !detail ? undefined : detail);
await helper('the fixture dictionaries (tests/dictdoor_harness.py fixture --bilingual)', PY,
             ['tests/dictdoor_harness.py', 'fixture', TMP + '/dicts', '--bilingual'], {cwd: ROOT});
const server = await startServer({harness: 'tests/dictdoor_harness.py', args: ['serve', TMP + '/tree', '{port}', TMP + '/dicts'],
  ready: '/dictionary/', stdout: 'null', env: {DD_STAND_IN: 'it', PARSEH_NO_BROWSER: '1'}});
const base = server.base;
// THE PAGE AT REST: its entries and its words drawn and standing still (what the old 300 ms after the first section
// waited for: a section fills after its own answer)
const atRest = (p, what) => still(() => p.evaluate(() => [document.querySelectorAll('[data-dd-dict] li, ol.dd-senses li').length,
                                                         document.body.innerText.length]), what, {quiet: 400, ms: 20000});
// THE EXTENSION'S HELLO, posted as the extension posts it, and taken in: lib/dictdoor.js reads it in its own message
// handler and redraws the online block there and then; a handler added after the page's runs after it, so its
// answer is the moment the redraw is done (what the old 500 / 600 ms waited for)
const hello = (p, m) => p.evaluate(msg => new Promise(res => {
  addEventListener('message', function h(e) { if (e.data && e.data.from === 'parseh-link') { removeEventListener('message', h); res(); } });
  postMessage(msg, location.origin);
}), m);
const b = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], off = [];
const url = (c, q, s, at) => `${base}/dictionary/${c}/?q=${encodeURIComponent(q)}` + (s == null ? '' : `&s=${encodeURIComponent(s)}&at=${at}`);
const cp = (s, w) => Array.from(s.slice(0, s.indexOf(w))).length;
try {
  for (const [form, vp] of [['computer', {width: 1280, height: 900}], ['phone width', {width: 390, height: 844}]]) {
    const ctx = await b.newContext({viewport: vp});
    await ctx.route(u => !/^(127\.0\.0\.1|localhost)$/.test(new URL(u).hostname), r => { off.push(r.request().url()); r.abort(); });
    const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
    const hits = async src => p.locator(`[data-dd-dict="${src}"] li`).evaluateAll(ls => ls.map(l =>
      l.querySelector('.dd-head').textContent + (l.querySelector('[data-dd-in-sentence]') ? '*' : '')));
    const ready = async () => { await p.locator('[data-dd-dict], .dd-why').first().waitFor({timeout: 60000}); await atRest(p, `${form}: the page at rest`); };

    // Italian, read in its sentence
    let s = 'Domani tu parti presto.';
    await p.goto(url('it', 'parti', s, cp(s, 'parti'))); await ready();
    const shown = await p.locator('[data-dd-sentence] .dd-sent-text').innerText().catch(() => '');
    const marked = await p.locator('[data-dd-sentence] mark').innerText().catch(() => '');
    checked(`${form}: the sentence is shown, the word marked`, shown === s && marked === 'parti', JSON.stringify([shown, marked]));
    checked(`${form}: tu parti reads partire first, marked, parte kept`,
      JSON.stringify(await hits('it.bilingual')) === '["partire*","parte"]', JSON.stringify(await hits('it.bilingual')));
    checked(`${form}: the page says what the sentence read it as`,
      /The analyzer reads it in your sentence as partire, a verb: its entries come first, marked/.test(await p.locator('[data-dd-sentence-said]').innerText()));
    s = 'Conosco le parti del libro.';
    await p.goto(url('it', 'parti', s, cp(s, 'parti'))); await ready();
    checked(`${form}: le parti reads parte first`, JSON.stringify(await hits('it.bilingual')) === '["parte*","partire"]',
      JSON.stringify(await hits('it.bilingual')));
    // a reading no entry has (the real UDPipe: "tu parti" as parte, a verb): said so, nothing marked, nothing moved
    const typedAlone = async () => { await p.goto(url('it', 'parti')); await ready(); return JSON.stringify(await hits('it.bilingual')); };
    const typed = await typedAlone();
    s = 'Domani voi parti presto.';
    await p.goto(url('it', 'parti', s, cp(s, 'parti'))); await ready();
    const line = await p.locator('[data-dd-sentence-said]').innerText();
    checked(`${form}: a reading no entry has is the analyzer's, said so, and nothing moves`,
      /The analyzer reads it in your sentence as parte, a verb: no entry here has that reading/.test(line) &&
      JSON.stringify(await hits('it.bilingual')) === typed, JSON.stringify([line, await hits('it.bilingual'), typed]));
    // the word at the start of its sentence, capitalised there
    s = 'Parti domani per Roma.';
    await p.goto(url('it', 'parti', s, 0)); await ready();
    checked(`${form}: a sentence that starts with the word keeps it`,
      await p.locator('[data-dd-sentence] mark').innerText().catch(() => '') === 'Parti', await p.locator('[data-dd-sentence]').count() + '');
    // nothing of the sentence leaves: the online dictionaries' links hold the word alone
    const outward = await p.evaluate(() => [...document.querySelectorAll('a[href], [data-dd-online] [href], form[action]')]
      .map(a => a.href || a.action).filter(h => !h.startsWith(location.origin)));
    checked(`${form}: no outward link holds the sentence`, !outward.some(h => /Conosco|libro|[?&]s=/.test(decodeURIComponent(h))),
      JSON.stringify(outward));
    // the entry page keeps the way back
    await p.locator('[data-dd-dict="it.bilingual"] a.dd-head').first().click();
    await p.locator('[data-dd-back] a').waitFor({timeout: 30000});
    await p.locator('[data-dd-back] a').click(); await ready();
    checked(`${form}: the entry page leads back to the search with its sentence`,
      new URL(p.url()).searchParams.get('s') === s && await p.locator('[data-dd-sentence]').count() === 1, p.url());
    // without the sentence
    await p.locator('[data-dd-drop-sentence]').click(); await ready();
    const u = new URL(p.url());
    checked(`${form}: "Without the sentence" drops it from the page and the address`,
      !u.searchParams.has('s') && !u.searchParams.has('at') && u.searchParams.get('q') === 'parti' &&
      await p.locator('[data-dd-sentence]').count() === 0 && await p.locator('[data-dd-in-sentence]').count() === 0, p.url());

    // A COMPOUND THE PAGE RESOLVED (pieces=<at>:<len>,...): q taken as given, its pieces marked, no reading claimed
    await p.goto(`${base}/dictionary/it/?q=casa&s=${encodeURIComponent('Ich rufe dich morgen an.')}&pieces=4:4,21:2`); await ready();
    const pm = await p.locator('[data-dd-sentence] mark').allInnerTexts();
    checked(`${form}: pieces mark the compound's pieces, q is answered as given, no reading claimed`,
      JSON.stringify(pm) === '["rufe","an"]' && await p.locator('[data-dd-in-sentence]').count() === 0 &&
      (await hits('it.bilingual')).includes('casa'), JSON.stringify([pm, await hits('it.bilingual')]));
    await p.locator('[data-dd-dict="it.bilingual"] a.dd-head').first().click();
    await p.locator('[data-dd-back] a').click(); await ready();
    checked(`${form}: pieces are kept on the way back from the entry`,
      new URL(p.url()).searchParams.get('pieces') === '4:4,21:2' && (await p.locator('[data-dd-sentence] mark').count()) === 2, p.url());

    // a sentence without the word: dropped, without a word
    await p.goto(url('it', 'parti', 'Una frase qualunque.', 2)); await ready();
    checked(`${form}: a sentence that does not hold the word is dropped silently`,
      await p.locator('[data-dd-sentence]').count() === 0 && !new URL(p.url()).searchParams.has('s'), p.url());

    // Persian, no analyzer here: shown, not used, said why
    s = 'شیر را در لیوان ریختم.';
    await p.goto(url('fa', 'شیر', s, 0)); await ready();
    const why = await p.locator('[data-dd-sentence-said]').innerText().catch(() => '');
    checked(`${form}: Persian without an analyzer shows the sentence and says it was not used`,
      await p.locator('[data-dd-sentence] mark').innerText() === 'شیر' && /not used/.test(why) &&
      await p.locator('[data-dd-in-sentence]').count() === 0, why);
    const outFa = await p.evaluate(() => [...document.querySelectorAll('a[href], form[action]')]
      .map(a => a.href || a.action).filter(h => !h.startsWith(location.origin)));
    checked(`${form}: the online dictionaries are offered with the word alone`,
      outFa.length > 0 && !outFa.some(h => /لیوان|ریختم|[?&]s=/.test(decodeURIComponent(h))), JSON.stringify(outFa));
    checked(`${form}: the right-to-left sentence reads right to left`,
      await p.locator('.dd-sent-text').evaluate(e => getComputedStyle(e).direction) === 'rtl');
    // SHOWN IN A SHEET of the app: the sheet says so by the address (frame=sheet), never guessed from a frame; the
    // door then draws no app bar of its own, and its links keep the word
    await p.evaluate(src => { const f = document.createElement('iframe'); f.id = 'ddf'; f.src = src; document.body.appendChild(f); },
      url('it', 'parti', 'Domani tu parti presto.', 10));
    let fr = await (await p.waitForSelector('#ddf')).contentFrame();
    await fr.waitForSelector('[data-dd-sentence]', {timeout: 60000});
    checked(`${form}: in a frame without frame=sheet, the door is as it is`,
      await fr.evaluate(() => document.documentElement.hasAttribute('data-dd-framed')) === false);
    await p.goto(url('it', 'parti', 'Domani tu parti presto.', 10) + '&frame=sheet'); await ready();
    checked(`${form}: with frame=sheet the door marks itself, so the app's bar is put away`,
      await p.evaluate(() => document.documentElement.hasAttribute('data-dd-framed')));
    await p.locator('[data-dd-dict="it.bilingual"] a.dd-head').first().click();
    await p.locator('[data-dd-back] a').waitFor({timeout: 30000});
    const onEntry = await p.evaluate(() => [new URLSearchParams(location.search).get('frame'), document.documentElement.hasAttribute('data-dd-framed')]);
    await p.locator('[data-dd-back] a').click(); await ready();
    checked(`${form}: frame=sheet is kept on the entry page and on the way back`,
      onEntry[0] === 'sheet' && onEntry[1] && new URL(p.url()).searchParams.get('frame') === 'sheet', JSON.stringify(onEntry) + ' ' + p.url());
    // THE EXTENSION WITHOUT THE SITE (never granted, as after an update from 0.8.3, or taken away): the line is true
    // in both cases and says where to allow it
    await p.goto(url('fa', 'شیر', s, 0)); await ready();
    await hello(p, {from: 'parseh-link', kind: 'hello', v: 1, version: '0.8.7', access: true,
      dict: {v: 1, sites: ['dehkhoda'], access: false}});
    const need = await p.locator('[data-dd-need]').first().innerText().catch(() => '');
    checked(`${form}: a site Firefox does not grant: the line is true whether never granted or taken away, and says where`,
      /^Firefox does not let the Parseh link extension read .+: allow it on Firefox’s Add-ons page \(about:addons\) → Parseh link → Permissions\.$/.test(need), need);
    // AN OLDER EXTENSION THAN THIS PARSEH SHIPS (the extension lane, 12-26: 0.8.7 installed was never offered
    // 0.8.7.1): a quiet line wherever the installed one is older; the needed step only where it cannot read
    await p.route(/\/dictionary\/api\/online\?/, async r => {
      const res = await r.fetch(); const j = await res.json();
      j.link_xpi = {version: '0.8.7.1', url: '/extensions/parseh-link.xpi'};
      await r.fulfill({response: res, json: j});
    });
    const extSays = async version => {
      await p.goto(url('fa', 'شیر', s, 0)); await ready();
      await hello(p, {from: 'parseh-link', kind: 'hello', v: 1, version, access: true,
        dict: version === '0.8.3' ? null : {v: 1, sites: ['dehkhoda'], access: true}});
      return [await p.locator('[data-dd-ext-update]').allInnerTexts(), await p.locator('[data-dd-need]').allInnerTexts()];
    };
    const older = await extSays('0.8.7'), same = await extSays('0.8.7.1'), old = await extSays('0.8.3');
    await p.unroute(/\/dictionary\/api\/online\?/);
    checked(`${form}: an extension older than the one shipped (0.8.7 < 0.8.7.1): a quiet line offers the update`,
      older[0].length === 1 && /Update the extension \(0\.8\.7\.1\)/.test(older[0][0]) && older[1].length === 0, JSON.stringify(older));
    checked(`${form}: the same version: nothing offered`, same[0].length === 0 && same[1].length === 0, JSON.stringify(same));
    checked(`${form}: one that cannot read dictionaries (0.8.3): the needed step, as before`,
      old[0].length === 0 && old[1].some(x => /Update the extension \(0\.8\.7\.1\)/.test(x)), JSON.stringify(old));

    // THE TEXT'S VARIETY (variety=<key>): its own section first among those that answer, kept on the door's links
    await p.goto(`${base}/dictionary/ar/?q=${encodeURIComponent('بيت')}`); await ready();
    const order0 = await p.locator('[data-dd-dict]').evaluateAll(bs => bs.map(b => b.getAttribute('data-dd-dict')));
    await p.goto(`${base}/dictionary/ar/?q=${encodeURIComponent('بيت')}&variety=egy`); await ready();
    const order1 = await p.locator('[data-dd-dict]').evaluateAll(bs => bs.map(b => b.getAttribute('data-dd-dict')));
    await p.locator('[data-dd-dict="ar.bilingual-egy"] a.dd-head').first().click();
    await p.waitForURL(/\/e\//);
    const entryVariety = new URL(p.url()).searchParams.get('variety');
    checked(`${form}: variety=egy puts the Egyptian section first, hides nothing, and is kept on the entry's address`,
      order0[0] === 'ar.bilingual' && order1[0] === 'ar.bilingual-egy' && order1.length === order0.length &&
      entryVariety === 'egy', JSON.stringify([order0, order1, entryVariety]));

    // THE APP'S BRIDGE IN A FRAME: the app's object on the parent only (a same-origin page of Parseh's); the door
    // in the frame reaches it through ParsehBridge.app()
    await p.goto(`${base}/dictionary/`); await atRest(p, `${form}: the door's first page at rest`);
    await p.evaluate(src => {
      window.ParsehApp = {mark: 'the parent\'s', onlineDictionary: {lookUp: () => Promise.resolve({state: 'closed'})}};
      const f = document.createElement('iframe'); f.id = 'ddb'; f.src = src; document.body.appendChild(f);
    }, url('fa', 'شیر', s, 0) + '&frame=sheet');
    const fb = await (await p.waitForSelector('#ddb')).contentFrame();
    await fb.waitForSelector('[data-dd-sentence]', {timeout: 60000});
    const bridge = await fb.evaluate(() => [typeof window.ParsehApp, window.ParsehBridge && window.ParsehBridge.app() && window.ParsehBridge.app().mark]);
    await p.goto(url('fa', 'شیر', s, 0)); await ready();
    const alone = await p.evaluate(() => window.ParsehBridge && window.ParsehBridge.app());
    checked(`${form}: in a frame, the bridge gives the parent's app object; alone, none`,
      bridge[0] === 'undefined' && bridge[1] === "the parent's" && alone === null, JSON.stringify([bridge, alone]));
    const width = await p.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
    checked(`${form}: nothing wider than the page`, width[0] <= width[1], JSON.stringify(width));
    await ctx.close();
  }
  // NO EXTENSION ANSWERED (a Firefox that never had it): the Dehkhoda block offers the install itself where this
  // Parseh carries the signed file, and its guide link leads to a page; another browser is told it is for Firefox
  {
    const xpi = (await (await fetch(`${base}/dictionary/api/online?lang=fa&q=x`)).json()).link_xpi;
    for (const [who, ua] of [['Firefox', 'Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0'], ['Chromium', null]]) {
      const ctx = await b.newContext(ua ? {userAgent: ua} : {});
      await ctx.route(u => !/^(127\.0\.0\.1|localhost)$/.test(new URL(u).hostname), r => { off.push(r.request().url()); r.abort(); });
      const p = await ctx.newPage(); p.on('pageerror', e => errs.push(e.message));
      await p.goto(`${base}/dictionary/fa/?q=${encodeURIComponent('دست')}`);
      await p.locator('[data-dd-need]').first().waitFor({timeout: 60000});
      const got = await p.evaluate(() => ({
        install: (document.querySelector('[data-dd-need] [data-dd-install]') || {}).getAttribute?.('href') || null,
        guide: (document.querySelector('[data-dd-need] [data-dd-guide]') || {}).getAttribute?.('href') || null,
        text: (document.querySelector('[data-dd-need]') || {}).innerText || ''}));
      if (who === 'Firefox')
        checked('Firefox with no extension: the block offers the install (the xpi\'s own address) and says to reload; the guide link is under /guide/site/',
          !!xpi && got.install === xpi.url && /then reload this page/.test(got.text) && /^\/guide\/site\//.test(got.guide || ''), JSON.stringify([xpi, got]));
      else
        checked('another browser: the extension is said to be for Firefox, no install offered, the guide link under /guide/site/',
          got.install === null && /for Firefox/.test(got.text) && /^\/guide\/site\//.test(got.guide || ''), JSON.stringify(got));
      await ctx.close();
    }
  }
  checked('no page error', errs.length === 0, JSON.stringify(errs));
  checked('no request off the computer', off.length === 0, JSON.stringify(off));
} finally {
  await b.close();
  await server.stop();
  await Deno.remove(TMP, {recursive: true});
}
done();

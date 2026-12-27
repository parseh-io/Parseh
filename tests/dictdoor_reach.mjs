// SPDX-License-Identifier: GPL-3.0-or-later
// WHAT A PERSON CAN REACH FROM THE DICTIONARY DOOR (the UI review of a0.8.7, 2026-12-26), driven on fixtures at a
// computer's width and a phone's, dark and light; no request leaves this computer (one that tries is a failure):
//   - the door's first page names each language's online dictionaries beside the installed ones, and has a search box
//     where only those are there; off by the switch, neither
//   - a search's top line names the online dictionaries with the others; a language with nothing installed says so once
//   - every longer entry of a word can be reached (72 of دست: the first few, then "Show all"), on the search and on
//     the entry's page; a headword is listed once among the words that begin with it
//   - an entry's page has the online dictionaries' blocks too
//   - no translator here: Translate links to the pair's translators, and the question before a gloss says it would be
//     word by word, with the link to the pair's card in Settings -> Reading help, which is drawn on an empty shelf
//   - a gloss sent to a paired computer is followed (the routes stubbed in the page): the page says where it is
//   - wiki markup left in a definition (__NOTITLECONVERT__) is not drawn
//   deno run --allow-all tests/dictdoor_reach.mjs        (CHROME_BIN, PARSEH_PYTHON; SHOTS=<dir>)
import { chromium } from 'npm:playwright-core@1.52.0';
import { check, done } from './lib/check.mjs';
import { startServer } from './lib/server.mjs';

const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3', SHOTS = Deno.env.get('SHOTS') || '';
const TMP = await Deno.makeTempDir({prefix: 'ddr-'});
const made = await new Deno.Command(PY, {cwd: ROOT, stdout: 'piped', stderr: 'piped', args: ['-c', `
import sys
sys.path[:0] = ["tests"]
import dictdoor_harness as H
import owndict
from pathlib import Path
d = Path(sys.argv[1]); d.mkdir(parents=True)
H.bilingual_fixture(str(d))
w = owndict.Writer(str(d / "fa.own.wiktionary.db"), "fa")
w.add({"word": "دست", "pos": "noun", "page": "دست", "senses": [{"gloss": "__NOTITLECONVERT__ بخش انتهایی بالاتنه."}, {"gloss": "یک دور از بازی."}]})
for i in range(72):
    w.add({"word": "دست واژه%s" % "".join("ابپتثجچحخد"[int(c)] for c in "%02d" % i), "kind": "idiom", "senses": [{"gloss": "معنی."}]})
for i in range(4):
    w.add({"word": "دستار", "pos": "noun", "page": "دستار %d" % i, "senses": [{"gloss": "معنی %d." % i}]})
w.close(H._meta("fa.wiktionary", "Persian Wiktionary"))
`, TMP + '/dicts']}).output();
if (!made.success) throw Error(new TextDecoder().decode(made.stderr));
const server = await startServer({harness: 'tests/dictdoor_harness.py', args: ['serve', '{tree}', '{port}', TMP + '/dicts'],
  ready: '/dictionary/', env: {DD_STAND_IN: 'none', PARSEH_NO_BROWSER: '1'}});
const base = server.base, FA = encodeURIComponent('دست');
const b = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const errs = [], off = [];
const flat = s => s.replace(/\s+/g, ' ');
try {
  for (const [form, w, h, theme] of [['computer', 1000, 900, 'light'], ['phone', 390, 844, 'dark']]) {
    const ctx = await b.newContext({viewport: {width: w, height: h}, hasTouch: form === 'phone', isMobile: form === 'phone'});
    await ctx.addInitScript(t => { try { localStorage.setItem('parseh_theme', t); } catch (_e) { /* none */ } }, theme);
    await ctx.route(u => !/^(127\.0\.0\.1|localhost)$/.test(new URL(u).hostname), r => { off.push(r.request().url()); r.abort(); });
    const p = await ctx.newPage(); p.setDefaultTimeout(8000);
    p.on('pageerror', e => errs.push(form + ': ' + e.message));
    const shot = async n => { if (SHOTS) await p.screenshot({path: `${SHOTS}/${n}--${form}.png`, fullPage: true}); };
    const see = s => p.locator(s).first().waitFor({timeout: 8000}).then(() => true, () => false);
    const T = m => `${form}: ${m}`;

    await p.goto(base + '/dictionary/'); await see('[data-dd-lang="fa"]');
    const fr = p.locator('[data-dd-lang="fr"]');
    check(/دهخدا.*\(online\)/.test(flat(await p.locator('[data-dd-lang="fa"]').innerText())), T('the door names Persian\'s online dictionary beside the installed ones'));
    check(await fr.locator('input[name="q"]').count() === 1, T('French, nothing installed but an online dictionary: a search box'));
    check(/#lang-fr$/.test(await fr.locator('a.dd-primary').getAttribute('href')), T('Get a dictionary in French… leads to French\'s own card'));
    const sizes = await p.locator('.dd-src', {hasText: 'not here'}).evaluateAll(l => l.map(e => (e.querySelector('a[data-dd-get-src]') || {getAttribute: () => ''}).getAttribute('href')));
    check(sizes.length > 0 && sizes.every(h => /\/(settings\/reading-help|m\/settings\/reading)\/#lang-[a-z]+$/.test(h)), T('each dictionary not here leads to its language\'s card'), sizes.slice(0, 3).join(' '));
    await shot('door');

    await p.goto(`${base}/dictionary/fa/?q=${FA}`); await see('.dd-jump');
    check(/دهخدا/.test(await p.locator('.dd-jump').innerText()), T('the top line names the online dictionary with the others'));
    const sec = p.locator('[data-dd-dict="fa.wiktionary"]');
    const units = () => sec.locator('.dd-chips').first().locator('a:visible').count();
    const few = await units();
    if (await sec.locator('[data-dd-chips-all]').count()) await sec.locator('[data-dd-chips-all]').first().click();
    check(few <= 15 && await units() === 72, T('72 longer entries: the first few, then all of them on a press'), `${few} then ${await units()}`);
    check(await sec.locator('.dd-chips').last().locator('a', {hasText: /^دستار$/}).count() === 1, T('a headword with four entries is listed once'));
    check(!/NOTITLE/.test(await p.locator('main').innerText()), T('no wiki markup in the first definition'));
    await shot('search');

    await sec.locator('a.dd-head').first().click(); await see('ol.dd-senses');
    check(!/NOTITLE/.test(await p.locator('main').innerText()), T('nor on the entry\'s page'));
    check(await see('#dd-online [data-dd-online="dehkhoda"]'), T('the entry\'s page has the online dictionary\'s block'));
    if (await p.locator('[data-dd-chips-all]').count()) await p.locator('[data-dd-chips-all]').first().click();
    check(await p.locator('.dd-chips').first().locator('a:visible').count() === 72, T('the entry\'s page reaches all 72 too'));
    await p.locator('[data-dd-translate]').click();
    check(await see('[data-dd-said] a[href$="#translators-fa-en"]'), T('no translator here: a link to the pair\'s translators'));
    await p.locator('[data-dd-gloss]').click(); await see('[data-dd-gloss-start]');
    const asked = flat(await p.locator('[data-dd-said]').innerText());
    const need = p.locator('[data-dd-said] [data-dd-pair-needs]');
    check(/word by word/.test(asked) && await need.count() === 1, T('before a gloss with no translators: it would be word by word, and where to install them'), asked);
    await shot('entry');
    if (await need.count()) {
      await need.click();
      check(await see('[data-gl-pair="fa-en"] [data-gl-all]'), T('that link opens the pair\'s card, on an empty shelf, with its button'));
      await shot('card');
      await p.goto(base + '/settings/reading-help/'); await see('[data-gl-see]');
      await p.locator('[data-gl-see]').selectOption('tr-en').catch(() => {});
      check(await see('[data-gl-pair="tr-en"]'), T('and with no pair asked for, a language can be chosen there'));
    }

    // two glosses made the same way: how they were made is said once, above the senses, and reads left to right
    await p.route('**/dictionary/api/entry?*', async r => { const x = await (await r.fetch()).json(); x.kept.gloss = {};
      x.sentences.forEach(s => { x.kept.gloss[s.hash] = {alone: true, chunks: [{fa: s.text, en: 'made up'}]}; }); return r.fulfill({json: x}); });
    await p.goto(`${base}/dictionary/fa/?q=${FA}`); await see('.dd-jump');
    await p.goto(new URL(await sec.locator('a.dd-head').first().getAttribute('href'), base).href); await see('.dd-gl');
    check(await p.locator('.dd-gl').count() === 2 && await p.locator('[data-dd-made]').count() === 1 &&
      await p.locator('[data-dd-made]').evaluate(e => getComputedStyle(e).direction) === 'ltr', T('how two glosses were made is said once'), await p.locator('[data-dd-made]').count());
    await p.unroute('**/dictionary/api/entry?*');

    // a gloss sent to a paired computer: the server's answers stubbed, the page's own following real
    await p.route('**/dictionary/api/gloss', r => r.fulfill({json: {ok: true, job: {id: 'j1'}}}));
    await p.route('**/__jobs/state?*', r => r.fulfill({json: {state: 'waiting', say: 'Waiting for the desktop'}}));
    await p.goto(`${base}/dictionary/fa/?q=${FA}`); await see('.dd-jump');
    await sec.locator('a.dd-head').first().click(); await see('ol.dd-senses');
    await p.locator('[data-dd-gloss]').click(); await p.locator('[data-dd-gloss-start]').click();
    await p.waitForFunction(() => /desktop|not defined/.test(document.querySelector('[data-dd-said]').textContent)).catch(() => {});
    const sent = await p.locator('[data-dd-said]').innerText();
    check(/Waiting for the desktop: 2 passages to gloss/.test(sent), T('a gloss sent to a computer: the page says where it is'), sent);

    await p.goto(`${base}/dictionary/fr/?q=mot`); await see('.dd-why');
    const none = flat(await p.locator('main').innerText());
    check((none.match(/No dictionary in French is here yet/g) || []).length === 1, T('nothing installed is said once'), none.slice(0, 300));
    check(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), T('nothing wider than the page'));
    await ctx.close();
  }
  await fetch(base + '/dictionary/api/online-switch', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{"on":false}'});
  const p = await b.newPage(); await p.goto(base + '/dictionary/'); await p.locator('[data-dd-lang="fr"]').waitFor();
  check(await p.locator('[data-dd-online-src]').count() === 0 && await p.locator('[data-dd-lang="fr"] input').count() === 0, 'switched off: no online dictionary is named, and no box that could find nothing');
  check(!errs.length, 'no page error', errs.join(' | '));
  check(!off.length, 'nothing asked of any site', off.join(' '));
} finally {
  await b.close(); await server.stop();
  await Deno.remove(TMP, {recursive: true}).catch(() => {});
}
done();

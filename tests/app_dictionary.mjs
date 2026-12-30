// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DICTIONARY DOOR ON A DEVICE (a0.8.7, lib/dictdoor.py, docs/dictionary.md "On a device").

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode at a phone's width, holding the fixture's own-
   language dictionaries (tests/dictdoor_harness.py fixture: Persian and Italian) and NO translator of its own, and a
   COMPUTER beside it over TLS, paired through the real pairing, its "accept jobs" on, its translator the tests' made-
   up one that runs on it (fixedline, Italian -> English).

     - the hub has the Dictionary door; the door lists the languages, Italian with its dictionary and its licence;
     - a search finds case as a form of casa; its entry shows the definition and the example in Italian;
     - Translate: no translator on the device, so the page offers "Send to <computer>"; the computer's line comes back
       through the jobs, under its original, said to be a machine's, and is KEPT in the device's tree;
     - Gloss with Parseh on the device offers the gloss job (lib/jobs.js), and says when no paired computer can do it;
     - the computer stopped (SIGSTOP): the search and the entry still read, from the device's own file, and the kept
       translation is still drawn;
     - the computer's own door (no dictionary there) says none is here and offers Reading help.
   Screenshots, light and dark, in every form: SHOTS=<dir>.

     deno run --allow-all tests/app_dictionary.mjs */
import { startDevice } from './lib/applaunch.mjs';
import { assert, sleep, done } from './lib/check.mjs';

async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
  return new TextDecoder().decode(out.stdout);
}
const ROOT = await Deno.realPath(new URL('..', import.meta.url));
const FIX = ROOT + '/tests/fixtures/translators';
const FIXED = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR';
const SHOTS = Deno.env.get('SHOTS') || '';
const text = p => p.evaluate(() => document.body.innerText.replace(/\s+/g, ' '));

Deno.env.set('PARSEH_TRANSLATORS', FIX + '/fixedline.py');          // the computer's (the partner takes this env)
Deno.env.set('PARSEH_FIXEDLINE_PAIRS', 'it-en,en-it');              // and English into Italian, for a Persian word explained in English
const RUN = Deno.env.get('DD_RUN') || `${Deno.env.get('TMPDIR') || Deno.env.get('HOME') + '/.cache/parseh-tests-tmp'}/run-dict-${crypto.randomUUID().slice(0, 8)}`;
await py(['tests/dictdoor_harness.py', 'fixture', RUN + '/device/dict', '--bilingual']);
for (const f of ['it', 'ar', 'ar.egy', 'ar.lev']) await Deno.remove(`${RUN}/device/dict/${f}.db`);      // the Persian one alone
// THE COMPUTER HAS NO DICTIONARY OF ITS OWN, whatever this checkout's dict/ holds (core's tree links twenty): its
// tree's own empty dict/ (tests/cardkit_harness.py reads a tree's dict/ where it has one), so it can gloss no pair and
// says so, and its door says no Italian dictionary is here, on any computer
await Deno.mkdir(RUN + '/partner/dict', {recursive: true});
const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN'),
  env: {PARSEH_TRANSLATORS: FIX + '/pageline.py'}});       // a page-run translator, none of it installed: none here
async function shoot(page, name) {
  if (!SHOTS) return;
  for (const theme of ['light', 'dark']) {
    await dev.shots(SHOTS, name + '--' + theme, async p => {
      await p.evaluate(t => { localStorage.setItem('parseh_theme', t); document.documentElement.setAttribute('data-theme', t); }, theme);
      await sleep(300);
    });
  }
}
try {
  // THE COUNT'S ROW SAYS WHAT TO DO (the UI review of a0.8.7), for whatever is missing: it said only that no paired
  // computer accepting jobs had the pair's sentences, with no way on.  Not paired yet; and below, paired with one that has not the sentences (one that takes no jobs: tests/test_glosscount.py)
  const nobody = async why => {
    const p = await dev.newPage('phone');
    await p.goto(dev.base + '/m/settings/reading/', {timeout: 60000});
    await p.waitForSelector('[data-gc="it-en"] [data-gc-nobody="' + why + '"]', {state: 'attached', timeout: 30000}).catch(() => {});
    const got = await p.evaluate(() => { const n = document.querySelector('[data-gc="it-en"] [data-gc-nobody]'), a = n && n.querySelector('a');
      return {why: n && n.getAttribute('data-gc-nobody'), says: (n || document.querySelector('[data-gc="it-en"]') || {}).textContent, to: a && a.getAttribute('href')}; });
    if (SHOTS) { await p.evaluate(() => { for (let e = document.querySelector('[data-gc="it-en"]'); e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true;
      document.querySelector('[data-gc="it-en"]').scrollIntoView({block: 'center'}); }); await p.screenshot({path: SHOTS + '/count-' + why + '.png'}); }
    await p.close();
    return got;
  };
  const alone = await nobody('pair');
  assert(alone.why === 'pair' && alone.to === '/m/settings/devices/', 'no computer paired: the count\'s row says so and links to where one is paired: ' + JSON.stringify(alone));

  assert((await dev.pair()).body.ok, 'the device is paired with the computer, through the real pairing');
  const PC = (await dev.partnerPost('/settings/api/devices/state')).body.this.name;
  const page = dev.page = await dev.newPage('phone');

  await page.goto(dev.base + '/', {timeout: 60000});
  const door = page.locator('a.m-door[href="/dictionary/"]');
  await door.waitFor({timeout: 30000});
  assert(true, 'the hub has the Dictionary door');
  await door.click();
  await page.waitForSelector('[data-dd-lang="it"]', {timeout: 30000});
  const it = await page.locator('[data-dd-lang="it"]').innerText();
  assert(/Italian Wiktionary/.test(it) && /CC BY-SA 4\.0/.test(it), 'the door names Italian\'s dictionary and its licence: ' + it.replace(/\s+/g, ' '));
  assert(await page.evaluate(() => !!document.querySelector('.ab-bar, [data-devkit-bar], .dk-bar') || document.documentElement.classList.contains('ab-dictionary')),
        'the app\'s bar is drawn on the door (html.ab-dictionary)');
  await shoot(page, 'door');

  await page.locator('[data-dd-lang="it"] input[name="q"]').fill('case');
  await page.locator('[data-dd-lang="it"] button[type="submit"]').click();
  await page.waitForSelector('.dd-hits a.dd-head', {timeout: 30000});
  const hit = await page.locator('.dd-hits li').first().innerText();
  assert(/casa/.test(hit) && /case is a form of casa/.test(hit), 'case is found as a form of casa: ' + hit.replace(/\s+/g, ' '));
  await shoot(page, 'search');

  // ONE TITLE: the bar's, which names the language; the page's own heading said it again under a blank band
  const heads = async where => {
    const g = await page.evaluate(() => { const b = document.querySelector('.dk-bar'), m = document.querySelector('main.dd-main'), h = m.querySelector('h1.idx');
      const first = [...m.children].find(e => e.getBoundingClientRect().height > 0);
      return {bar: b ? b.innerText.replace(/\s+/g, ' ') : '', h1: !!h && h.getBoundingClientRect().height > 0, gap: Math.round(first.getBoundingClientRect().top - b.getBoundingClientRect().bottom)}; });
    assert(/Dictionary · Italian/.test(g.bar) && !g.h1 && g.gap <= 24, where + ': one title, the bar\'s, and the page right under it: ' + JSON.stringify(g));
  };
  await heads('the search page');

  await page.locator('.dd-hits a.dd-head').first().click();
  await page.waitForSelector('.dd-senses', {timeout: 30000});
  const body = await text(page);
  assert(/Edificio destinato ad abitazione/.test(body) && /Torno a casa/.test(body), 'the entry shows its definition and its example in Italian');
  assert(/2 passages/.test(body), 'the page counts what it can translate or gloss: 2 passages');

  await heads('an entry');

  await page.locator('[data-dd-translate]').click();
  const send = page.locator('[data-dd-send] [data-pc]').first();
  await send.waitFor({timeout: 30000});
  assert((await send.innerText()) === 'Send to ' + PC, 'no translator on the device: the page offers "Send to ' + PC + '"');
  await send.click();
  await page.waitForFunction(f => document.querySelectorAll('[data-dd-mt]').length === 2 &&
                             [...document.querySelectorAll('[data-dd-mt]')].every(x => x.textContent.includes(f)), FIXED,
                             {timeout: 90000, polling: 200});
  const mt = await page.locator('[data-dd-mt]').first().innerText();
  assert(/machine translation/.test(mt), 'the computer\'s line is under its original, said to be a machine translation: ' + mt);
  const kept = [...Deno.readDirSync(dev.tree + '/root/dictionary/it')].map(e => e.name);
  assert(kept.length === 1, 'the translation is kept in the device\'s own tree: ' + kept.join(', '));
  await shoot(page, 'entry-translated');

  // THE PASSAGES' LANGUAGE IS ASKED, not the headword's: ساختن is explained in English, which the computer translates into
  // Italian; it has nothing for Persian into Italian, and was not offered
  const bp = await dev.newPage('phone');
  await bp.addInitScript(() => localStorage.setItem('parseh_dict_to_fa', 'it'));
  await bp.goto(dev.base + '/dictionary/fa/?q=' + encodeURIComponent('ساختن'), {timeout: 60000});
  await bp.locator('.dd-hits a.dd-head[href*="bilingual"]').first().click();
  await bp.waitForSelector('.dd-senses', {timeout: 30000});
  await bp.locator('[data-dd-translate]').click();
  const bs = bp.locator('[data-dd-send] [data-pc]').first();
  await bs.waitFor({timeout: 30000});
  if (SHOTS) await bp.screenshot({path: SHOTS + '/passages-language.png'});
  assert(await bs.isEnabled(), 'an English definition into Italian: the computer that translates it is offered: ' + (await bp.locator('[data-dd-send]').innerText()).replace(/\s+/g, ' '));
  await bs.click();
  await bp.waitForFunction(f => [...document.querySelectorAll('[data-dd-mt]')].some(x => x.textContent.includes(f)), FIXED, {timeout: 90000, polling: 200});
  await bp.close();

  // AN ONLINE ENTRY READ BY THE APP SAYS SO: the app's object is a stand-in answering the tests' made-up capture
  const cap = JSON.parse(await py(['-c', 'import sys, json\nsys.path[:0] = ["lib", "tests"]\nfrom test_onlinedict_capture import ONE, WORD\nprint(json.dumps([ONE, WORD]))']));
  const op = await dev.newPage('phone');
  await op.route(/dehkhoda/, r => r.request().url().startsWith(dev.base) ? r.continue() : r.abort());
  await op.addInitScript(c => { document.addEventListener('DOMContentLoaded', () => { window.ParsehBridge = Object.assign({}, window.ParsehBridge, {app: () => ({onlineDictionary: {lookUp: () => Promise.resolve(c)}})}); }); }, cap[0]);
  await op.goto(dev.base + '/dictionary/fa/?q=' + encodeURIComponent(cap[1]), {timeout: 60000});
  const ask = op.locator('[data-dd-online="dehkhoda"] [data-dd-ask]').first();
  await ask.waitFor({timeout: 20000}).catch(() => {});
  await ask.click();
  await op.waitForSelector('[data-dd-online="dehkhoda"] .dd-hits a.dd-head', {timeout: 20000});
  const how = (await op.locator('[data-dd-online="dehkhoda"]').innerText()).replace(/\s+/g, ' ');
  assert(/read in the app \d{4}-/.test(how) && !/your browser/.test(how), 'an entry the app read says "read in the app": ' + how.slice(-160));
  await op.locator('[data-dd-online="dehkhoda"] .dd-hits a.dd-head').first().click();
  await op.waitForSelector('.dd-senses', {timeout: 20000});
  assert(/read in the app \d{4}-/.test(await text(op)), 'and so does the entry\'s own page');
  await op.close();

  // Gloss with Parseh on the device: a device never glosses itself, so the gloss job is offered (lib/jobs.js,
  // docs/dictionary.md "Glossing").  This suite's computer has a made-up translator and no glosser for it-en, so the
  // offer says, as it must, that no paired computer can do it; sending it is the pages lane's suites' (glossjob)
  await page.locator('[data-dd-gloss]').click();
  const panel = page.locator('.pj-panel');
  await panel.first().waitFor({timeout: 20000});
  const offered = (await panel.first().innerText()).replace(/\s+/g, ' ');
  assert(/Parseh glosses on a computer/.test(offered) && /No paired computer that can do it is known/.test(offered),
        'Gloss with Parseh on the device offers the gloss job, and says no paired computer can gloss it-en: ' + offered);
  await shoot(page, 'entry-gloss-offered');
  await panel.locator('button', {hasText: 'Close'}).click();
  await page.waitForFunction(() => /glosses on a computer/.test(document.querySelector('[data-dd-said]').textContent) &&
                             !document.querySelector('[data-dd-gloss]').disabled, null, {timeout: 15000});
  assert(true, 'closed, the page says why and its button can be pressed again: ' +
        (await page.locator('[data-dd-said]').innerText()));

  dev.partnerAway();
  await page.reload();
  await page.waitForSelector('[data-dd-mt]', {timeout: 30000});
  assert((await page.locator('[data-dd-mt]').count()) === 2, 'with the computer away the entry reads from the device\'s file, its kept translation drawn');
  await page.goto(dev.base + '/dictionary/fa/?q=' + encodeURIComponent('کتاب‌ها'), {timeout: 30000});
  await page.waitForSelector('.dd-hits a.dd-head', {timeout: 30000});
  const fa = await page.locator('.dd-hits li').first().innerText();
  assert(/کتاب/.test(fa) && /-hā taken off/.test(fa), 'with the computer away a Persian plural is found by its own endings: ' + fa.replace(/\s+/g, ' '));
  dev.partnerBack();

  // the device's Settings -> Reading help: each language's own dictionaries, with their sizes, Get and Remove
  await page.goto(dev.base + '/m/settings/reading/', {timeout: 60000});
  await page.waitForSelector('#as-reading [data-lang-card="it"]', {state: 'attached', timeout: 60000});
  await page.waitForSelector('#as-reading [data-lang-card="tr"]', {state: 'attached', timeout: 60000});
  // the languages past the first ones are in a fold of their own (details.as-more): it and each card opened
  await page.evaluate(() => ['it', 'tr'].forEach(c => {
    for (let e = document.querySelector('[data-lang-card="' + c + '"]'); e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true;
  }));
  const itRow = page.locator('[data-lang-card="it"] [data-item="own:it.wiktionary"]');
  await itRow.waitFor({timeout: 30000});
  const itSaid = (await itRow.innerText()).replace(/\s+/g, ' ');
  assert(/In Italian · Italian Wiktionary \(CC BY-SA 4\.0\)/.test(itSaid) && /✓/.test(itSaid) && /Remove/.test(itSaid),
        'the device\'s Reading help has Italian\'s own dictionary, here, with Remove: ' + itSaid);
  const trRow = page.locator('[data-lang-card="tr"] [data-item="own:tr.wiktionary"]');
  await trRow.waitFor({timeout: 30000});
  const trSaid = (await trRow.innerText()).replace(/\s+/g, ' ');
  assert(/49 MB/.test(trSaid) && /Get/.test(trSaid), 'Turkish\'s own dictionary is offered with its size to download: ' + trSaid);
  await trRow.locator('[data-get]').click();
  await page.waitForFunction(() => /will be downloaded/.test(document.body.innerText), null, {timeout: 30000});
  const sh = (await text(page));
  assert(/49 MB will be downloaded/.test(sh) && /free/i.test(sh),
        'its Get says the size and the room on the device before anything is downloaded');
  // the sheet as it is (dev.shots would load the page again in each form, closing the folds and the sheet)
  if (SHOTS) await page.screenshot({path: SHOTS + '/settings-get--phone.png', fullPage: false});
  await page.getByRole('button', {name: 'Cancel'}).click();
  await page.waitForFunction(() => !/will be downloaded/.test(document.body.innerText), null, {timeout: 10000});
  const trAfter = (await trRow.innerText()).replace(/\s+/g, ' ');
  assert(/Get/.test(trAfter) && !/Remove/.test(trAfter), 'cancelled: nothing downloaded, the row still offers Get', trAfter);

  // THE DOOR'S LINKS LAND WHERE THEY SAY (the UI review of a0.8.7): a language with nothing here, from the door to its
  // own card of Reading help, opened; and a pair's glossing card, asked for by the address, with nothing on the shelf
  await page.goto(dev.base + '/dictionary/', {timeout: 60000});
  await page.locator('[data-dd-lang="fr"] a.dd-primary').click();
  await page.waitForFunction(() => { const c = document.querySelector('[data-lang-card="fr"]'); const r = c && c.getBoundingClientRect();
    return r && c.open && r.top >= 0 && r.top < innerHeight / 2; }, null, {timeout: 30000, polling: 200});
  const card = await page.evaluate(() => ({at: location.pathname, open: document.querySelector('[data-lang-card="fr"]').open}));
  assert(card.at === '/m/settings/reading/' && card.open, 'Get a dictionary in French… lands on French\'s card of the device\'s Reading help, open', JSON.stringify(card));
  await page.goto('about:blank');
  await page.goto(dev.base + '/m/settings/reading/#glossing-it-en', {timeout: 60000});
  await page.waitForSelector('[data-gl-pair="it-en"]', {timeout: 30000});
  assert(true, 'the pair\'s glossing card is drawn on a device with nothing on its shelf');
  // WORDS THAT NAME A PLACE LEAD THERE (the real app, R5): the glossing card's Devices, the door's "19 MB to download"
  const devs = page.locator('[data-gl-pair="it-en"] a[data-gl-devices]');
  assert(await devs.count() === 1, 'no computer glosses the pair: the card\'s "Settings → Devices" is a link: ' + (await page.locator('[data-gl-pair="it-en"]').innerText()).replace(/\s+/g, ' '));
  await devs.click();
  await page.waitForURL('**/m/settings/devices/', {timeout: 20000});
  assert(await page.locator('main:visible, .as-page:visible').count() > 0, 'and opens the app\'s own Devices page');
  for (const [from, l] of [['/dictionary/', 'tr'], ['/dictionary/fr/', 'fr']]) {
    await page.goto(dev.base + from, {timeout: 60000});
    const get = page.locator(`a[data-dd-get-src="${l}.wiktionary"]`);
    await get.waitFor({timeout: 20000}).catch(() => {});
    assert(await get.count() === 1 && /\d MB to download/.test(await get.innerText()), from + ': the size of a dictionary not here is a link: ' + (await page.locator('#dd-root').innerText()).slice(0, 500));
    await get.click();
    await page.waitForFunction(x => { const c = document.querySelector(`[data-lang-card="${x}"]`); return location.pathname === '/m/settings/reading/' && c && c.open; }, l, {timeout: 30000, polling: 200});
    assert(true, from + ': and opens its language\'s card of the app\'s Reading help');
  }

  const noPairs = await nobody('lacks');
  assert(noPairs.why === 'lacks' && noPairs.says.includes(PC) && /no sentences people translated for this pair: get them there/.test(noPairs.says),
        'the paired computer has not the pair\'s sentences: named, with where they are got: ' + JSON.stringify(noPairs));

  const pc = await dev.browser.newContext({ignoreHTTPSErrors: true, viewport: {width: 1280, height: 900}});
  const cp = await pc.newPage();
  await cp.goto('http://localhost:' + dev.partnerPort + '/dictionary/it/?q=casa', {timeout: 60000});
  await cp.waitForSelector('.dd-why', {timeout: 30000});
  assert(/No dictionary in Italian is here yet/.test(await text(cp)), 'the computer with no dictionary says none is here and offers Reading help');
  await pc.close();
} finally {
  await dev.close();
}
done();

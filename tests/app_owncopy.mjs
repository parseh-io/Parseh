// SPDX-License-Identifier: GPL-3.0-or-later
/* A DICTIONARY IN ITS OWN LANGUAGE COPIED FROM A PAIRED COMPUTER, ON A DEVICE (a0.8.7, lib/owncopy.py and .js,
   docs/dictionary.md "A copy from a paired computer"; the owner: "Yes, allow the copy").

   Two REAL installs (tests/lib/applaunch.mjs): a DEVICE in the app mode at a phone's width with NO dictionary, and a
   COMPUTER beside it over TLS, paired through the real pairing, holding tests/dictdoor_harness.py's fixture
   (Persian, Italian). Its pieces are given slowly and asked small, so the copy can be watched and cut.

     - the device's Settings -> Reading help has, under Persian's own dictionary, "Get it from <computer> · <size>";
     - it asks first, in the row: the size to copy and the room the device has; Copy starts it;
     - under way it says how far, from whom, with Stop; the computer stopped (SIGSTOP) mid-way, it says how far it
       got and offers Continue, and nothing is in the device's dict/;
     - continued, the row says the file is here (Remove), the file is the computer's byte for byte, and the door
       finds دست in it with the computer away, credited as the source.
   Screenshots, light and dark: SHOTS=<dir>.

     deno run --allow-all tests/app_owncopy.mjs */
import { startDevice } from './lib/applaunch.mjs';

let n = 0;
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
}
async function sha(path) {
  const b = await Deno.readFile(path);
  return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', b))).map(x => x.toString(16).padStart(2, '0')).join('');
}
const SHOTS = Deno.env.get('SHOTS') || '';
const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-owncopy-${crypto.randomUUID().slice(0, 8)}`;
await py(['tests/dictdoor_harness.py', 'fixture', RUN + '/partner/dict']);
await Deno.mkdir(RUN + '/device/dict', {recursive: true});
const dev = await startDevice({tree: 'empty', partner: true, form: 'phone', run: RUN,
  env: {OWNCOPY_PIECE: '8192', OWNCOPY_WAIT: '3'}, partnerEnv: {OWNCOPY_SLOW: '0.5'}});
const FA = '/dict/fa.own.wiktionary.db';
async function shoot(page, name) {
  if (!SHOTS) return;
  for (const theme of ['light', 'dark']) {
    await page.evaluate(t => document.documentElement.setAttribute('data-theme', t), theme);
    await sleep(250);
    await page.screenshot({path: `${SHOTS}/${name}--${theme}--phone.png`});
  }
}
async function openFa(page) {
  await page.goto(dev.base + '/m/settings/reading/', {timeout: 60000});
  await page.waitForSelector('#as-reading [data-lang-card="fa"]', {state: 'attached', timeout: 60000});
  // the device's Settings page is the pages lane's: until it loads lib/owncopy.js itself, the suite loads it
  // (the script loads once whoever loads it)
  if (!(await page.evaluate(() => !!window.ParsehOwnCopy))) await page.addScriptTag({url: '/lib/owncopy.js'});
  await page.evaluate(() => {
    for (let e = document.querySelector('[data-lang-card="fa"]'); e; e = e.parentElement) if (e.tagName === 'DETAILS') e.open = true;
  });
  const row = page.locator('[data-lang-card="fa"] [data-item="own:fa.wiktionary"]');
  await row.waitFor({timeout: 30000});
  await row.scrollIntoViewIfNeeded();
  return row;
}
try {
  check((await dev.pair()).body.ok, 'the device is paired with the computer, through the real pairing');
  const PC = (await dev.partnerPost('/settings/api/devices/state')).body.this.name;
  const page = dev.page = await dev.newPage('phone');

  let row = await openFa(page);
  const get = row.locator('[data-oc-from]');
  await get.waitFor({timeout: 60000}).catch(async e => {      // say what the page was told, then fail
    console.log('# copies: ' + await page.evaluate(() => fetch('/dictionary/api/copies?lang=fa').then(r => r.text())));
    console.log('# script loaded: ' + await page.evaluate(() => !!window.ParsehOwnCopy));
    throw e;
  });
  const said = (await get.innerText()).replace(/\s+/g, ' ');
  check(said.startsWith('Get it from ' + PC + ' · ') && /\d+ KB$/.test(said), 'under Persian\'s own dictionary, beside Get: "' + said + '"');
  check(await row.locator('[data-get]').count() === 1, 'the Get of the source is still there');
  await shoot(page, 'copy-offered');
  await get.click();
  const ask = row.locator('[data-oc-ask]');
  await ask.waitFor({timeout: 10000});
  const asked = (await ask.innerText()).replace(/\s+/g, ' ');
  check(/\d+ KB will be copied from /.test(asked) && /This device has .* free/.test(asked),
        'it asks first, in the row, with the size and the room: ' + asked);
  await shoot(page, 'copy-asked');
  await row.locator('[data-oc-yes]').click();
  await page.waitForFunction(() => { const s = document.querySelector('[data-owncopy="fa.wiktionary"] [data-oc-state="copying"]');
    return s && /KB of 90 KB, from/.test(s.textContent) && s.querySelector('.oc-bar') && s.querySelector('[data-oc-stop]'); },
    null, {timeout: 60000});
  check(true, 'under way: how far, from whom, a bar and Stop');
  await shoot(page, 'copy-running');
  dev.partnerAway();
  await page.waitForSelector('[data-owncopy="fa.wiktionary"] [data-oc-state="stopped"]', {timeout: 60000});
  const cut = (await page.locator('[data-owncopy="fa.wiktionary"] [data-oc-state="stopped"]').innerText()).replace(/\s+/g, ' ');
  check(cut.includes(PC + ' stopped answering after') && /Continue from/.test(cut), 'the computer gone mid-way: ' + cut);
  let left = [];
  for await (const e of Deno.readDir(RUN + '/device/dict')) left.push(e.name);
  check(left.length === 0, 'nothing is in the device\'s dict/ after the cut: ' + JSON.stringify(left));
  await shoot(page, 'copy-cut');
  dev.partnerBack();
  await page.locator('[data-owncopy="fa.wiktionary"] [data-oc-cont]').click();
  check(true, 'Continue pressed');
  await page.waitForEvent('load', {timeout: 120000});        // done: the page is drawn again, the file here
  row = await openFa(page);
  await row.locator('[data-drop]').waitFor({timeout: 30000});
  const here = (await row.innerText()).replace(/\s+/g, ' ');
  check(/✓/.test(here) && /Remove/.test(here) && await row.locator('[data-oc-from]').count() === 0,
        'the row says the file is here, with Remove, and offers no copy of the same file: ' + here);
  await shoot(page, 'copy-done');
  check(await sha(RUN + '/device' + FA) === await sha(RUN + '/partner' + FA), 'the device\'s file is the computer\'s, byte for byte');
  dev.partnerAway();
  try {
    await page.goto(dev.base + '/dictionary/fa/?q=' + encodeURIComponent('دست'), {timeout: 30000});
    await page.waitForSelector('.dd-hits a.dd-head', {timeout: 30000});
    const hit = (await page.locator('main').innerText()).replace(/\s+/g, ' ');
    check(/دست/.test(hit) && /Persian Wiktionary/.test(hit) && /CC BY-SA 4\.0/.test(hit),
          'with the computer away the door finds دست in the copied file, credited as its source');
    await shoot(page, 'copy-search');
  } finally {
    dev.partnerBack();
  }
  console.log('# ' + n + ' checks passed');
} finally {
  await dev.close();
}

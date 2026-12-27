// SPDX-License-Identifier: GPL-3.0-or-later
// THE VOCABULARY LIST'S DOOR IN THE APP (a0.8.5): a book's reader and a video's player in every form of the app
// (phone, phone sideways, tablet, tablet sideways, split screen), light and dark, on the device's own tree with no
// computer to ask -- what the device holds is all the list is read from.
//   CHROME_BIN=... PARSEH_PYTHON=python3 deno run --allow-all tests/app_vocab_door.mjs
//   SHOTS=<dir> also saves a screenshot of each form's list; FORMS=phone,tablet runs those forms alone
//
// Until a0.8.5 the row «Vocabulary» was in the gear's Interface group, which the app mode does not draw, and the
// header's door is not on a device's bar: the list was on the page and nothing opened it.  Held, in each form, BY A
// FINGER (taps at the middle of what is drawn, nothing opened through a script):
//   a) the gear ⚙, its first theme (Levels & reading / Watching & reading) where the sheet has an index, the row
//      «Vocabulary» in it, right after «Names» (first since a0.8.7's names page), and the list's sheet up with its words;
//   b) a tap on a word takes the sheet down and lights the word's place;
//   a2) Android's back closes the list and the page stays (a0.8.5, the seven points: on rc1 it left for the shelf);
//   c) no Interface group anywhere in the gear (the app has none), and no page error;
//   d) the tree is a COPY of tests/vocab_harness.py's, so config/ and the checkout's shelves are not touched.
import { startDevice, ROOT, PY, FORMS as ALL } from './lib/applaunch.mjs';
import { assert, eq, until, still, failed, sleep, done } from './lib/check.mjs';

Deno.chdir(ROOT);
const td = new TextDecoder();
const SHOTS = Deno.env.get('SHOTS') || '';
const errors = [];
// the gear drawn where it stays (the page lays its bar out after it is ready; a sideways book brings it back on scroll)
// and nothing laid over its middle any more (the first load of a sideways book draws something over it for a moment)
const gearStill = async page => {
  await still(() => page.locator('[data-parseh-gear]').first().boundingBox(), 'the gear ⚙ drawn in its place', {quiet: 300, ms: 10000});
  await until(() => page.evaluate(() => {
    const g = document.querySelector('[data-parseh-gear]'), b = g && g.getBoundingClientRect();
    const t = b && document.elementFromPoint(b.x + b.width / 2, b.y + b.height / 2);
    return !!t && (g === t || g.contains(t));
  }), 'the gear ⚙ is what is under its middle', {ms: 10000});
};
async function run(args) {
  const o = await new Deno.Command(PY, {args, cwd: ROOT, stdout: 'piped', stderr: 'piped'}).output();
  return {code: o.code, out: td.decode(o.stdout), err: td.decode(o.stderr)};
}
const OWN = 'import sys,hashlib;sys.path.insert(0,"tests");import configguard;s=configguard.snapshot();print(hashlib.sha1(repr(sorted(s.items())).encode()).hexdigest())';
const configBefore = (await run(['-c', OWN])).out;

const TMP = await Deno.makeTempDir({prefix: 'parseh-app-vocab-'});
const built = await run(['tests/vocab_harness.py', 'build', TMP]);
if (built.code) throw Error('the toolbox could not be built:\n' + built.err + built.out);
const MADE = JSON.parse(built.out.trim().split('\n').pop());

/* a tap at the middle of what is DRAWN, after checking that it is what is there */
async function tapOn(page, locator, what) {
  await locator.waitFor({state: 'visible', timeout: 8000});
  await locator.scrollIntoViewIfNeeded();
  const b = await locator.boundingBox();
  const x = b.x + b.width / 2, y = b.y + b.height / 2;
  const mine = await locator.evaluate((e, [x, y]) => { const t = document.elementFromPoint(x, y); return !!t && (e === t || e.contains(t)); }, [x, y]);
  assert(mine, what + ': drawn, and what is under its middle is it');
  await page.touchscreen.tap(x, y);
}
const isOpen = page => page.evaluate(() => !!document.querySelector('.vocab-wrap:not([hidden]) .vocab-panel'));

const SCENES = [
  {what: 'book', path: MADE.multi_fa, theme: 'Levels & reading', group: 'levels', words: 4,
   ready: () => window.ParsehVocabReader && ParsehVocabReader.panel, lit: () => [...document.querySelectorAll('.later-flash')].length},
  {what: 'video', path: `/youtube/v/${MADE.fa_macro}/`, theme: 'Watching & reading', group: 'watching', words: 5,
   ready: () => window.ParsehPlayer && ParsehPlayer.vocab && ParsehPlayer.vocab.panel() && document.querySelectorAll('#segs .seg .w').length > 0,
   lit: () => [...document.querySelectorAll('.later-flash')].length},
];
const forms = (Deno.env.get('FORMS') || 'phone,phone-sideways,tablet,tablet-sideways,split').split(',');
const themes = (Deno.env.get('THEMES') || 'light,dark').split(',');

for (const form of forms) {
  if (!ALL[form]) throw Error('no such form: ' + form);
  for (const theme of themes) {
    console.log(`\n== ${ALL[form].label}, ${theme}`);
    const dev = await startDevice({tree: 'copy:' + TMP, partner: false, form});
    try {
      for (const sc of SCENES) {
        const name = `${form} ${theme} ${sc.what}`;
        try {
          await dev.open(sc.path);
          const page = dev.page;
          if (!page.__watched) {
            page.__watched = true;
            page.on('pageerror', e => errors.push(`${name}: ${e.message}`));
          }
          await page.evaluate(t => { try { localStorage.setItem('parseh_theme', t === 'dark' ? 'dark' : 'sepia'); } catch (e) {} }, theme);
          await page.reload();
          await page.waitForFunction(sc.ready, null, {timeout: 40000});
          await gearStill(page);
          eq(await page.evaluate(() => document.documentElement.getAttribute('data-app')), 'android', `${name}: the page is in the app mode`);
          // a) the gear, the first theme, the row
          const openList = async () => {
            await tapOn(page, page.locator('[data-parseh-gear]').first(), `${name}: the gear ⚙`);
            await page.waitForSelector('.pg-panel:not([hidden]), .pg-sheet:not([hidden])', {timeout: 6000});
            await sleep(350);
            const index = page.locator(`.pg-irow[data-pg-index="${sc.group}"]`);
            if (await index.isVisible().catch(() => false)) {
              const ix = (await index.textContent()).trim();
              assert(ix.startsWith(sc.theme), `${name}: the index's theme reads «${ix.slice(0, 40)}»`);
              await tapOn(page, index, `${name}: the index's row ${sc.theme}`);
              await sleep(450);
            }
            eq(await page.evaluate(() => document.querySelectorAll('[data-pg-group="interface"]').length), 0, `${name}: the gear has no Interface group`);
            const top = await page.evaluate(g => {
              const sec = document.querySelector(`[data-pg-group="${g}"]`);
              const acts = sec ? [...sec.querySelectorAll('button')].filter(b => b.getClientRects().length) : [];
              return acts.slice(0, 2).map(b => b.textContent.trim().replace(/\s+/g, ' ').slice(0, 30));
            }, sc.group);
            assert(/^Names/.test(top[0]) && /^Vocabulary/.test(top[1]), `${name}: ${sc.theme} begins with «Names», then «Vocabulary» (${top.join(' | ')})`);
            await tapOn(page, page.locator(`[data-pg-group="${sc.group}"] button.pg-action`, {hasText: 'Vocabulary'}).first(), `${name}: the row «Vocabulary»`);
            await page.waitForSelector('.vocab-wrap:not([hidden]) .vocab-panel', {timeout: 6000});
            await until(() => page.evaluate(n => document.querySelectorAll('.vocab-wrap .vr').length >= n, sc.words), 'the words', {ms: 8000});
            const d = await page.evaluate(() => {
              const box = document.querySelector('.vocab-wrap .vocab-panel').getBoundingClientRect();
              return {sheet: document.querySelector('.vocab-wrap').classList.contains('lp-sheet'), bottom: Math.round(box.bottom), h: innerHeight,
                      inside: box.left >= -1 && box.right <= innerWidth + 1, gear: [...document.querySelectorAll('.pg-panel, .pg-sheet')].some(e => e.getClientRects().length && !e.hidden && getComputedStyle(e).visibility !== 'hidden')};
            });
            assert(d.sheet && d.inside && Math.abs(d.bottom - d.h) <= 1 && !d.gear,
                   `${name}: the list is a sheet from the foot of the screen, inside it, and the gear's sheet went down (${JSON.stringify(d)})`);
          };
          await openList();
          if (SHOTS) { await Deno.mkdir(SHOTS, {recursive: true}); await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-${sc.what}.png`}); }
          // a2) ANDROID'S BACK CLOSES THE LIST, and the page stays (a0.8.5, the seven points, section 0: on rc1 the back
          // left the book or the film for the shelf with the list open)
          const at = await page.evaluate(() => [location.pathname + location.search, performance.timeOrigin, scrollY]);
          await dev.back();
          await until(async () => !(await isOpen(page)), 'the list closed by the back', {ms: 6000});
          const now = await page.evaluate(() => [location.pathname + location.search, performance.timeOrigin, scrollY]);
          assert(!(await isOpen(page)) && now[0] === at[0] && now[1] === at[1] && Math.abs(now[2] - at[2]) < 2,
                 `${name}: Android's back closes the list, and the page stays (${JSON.stringify(now)} was ${JSON.stringify(at)})`);
          // the place stays too; a sideways phone's book hides its bar once the page is scrolled (it was, before the
          // back): the reader scrolls up to show it, as a finger would, before the gear is tapped again
          await page.evaluate(() => scrollTo(0, 0));
          await gearStill(page);
          await openList();
          // b) a word, by a finger: the sheet goes down and its place is lit
          await tapOn(page, page.locator('.vocab-wrap .vr-go').nth(1), `${name}: the second word`);
          await until(async () => !(await isOpen(page)) && (await page.evaluate(sc.lit)) > 0, 'the sheet down and the place lit', {ms: 6000});
          assert(true, `${name}: the sheet went down and the word's place is lit`);
          if (SHOTS) await page.screenshot({path: `${SHOTS}/app-${form}-${theme}-${sc.what}-place.png`});
        } catch (e) {
          const said = String(e && e.message || e).split('\n').slice(0, 3).join(' | ');
          failed(name + ' -- ' + said);
        }
      }
    } finally { await dev.close(); }
  }
}

console.log('\n== nothing went wrong');
try {
  eq(errors, [], 'no page threw');
  eq((await run(['-c', OWN])).out, configBefore, 'the checkout\'s config/ is as it was');
} catch (e) { failed(String(e.message || e).split('\n').slice(0, 3).join(' | ')); }
await Deno.remove(TMP, {recursive: true}).catch(() => {});
done();

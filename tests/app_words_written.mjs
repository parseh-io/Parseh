// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WRITTEN ENTRIES IN A TAPPED WORD'S CLOUD, IN THE APP (a0.8.7, the UI review's lane ui-words), DRIVEN on a device
   holding the pack of tests/words_written_harness.py and no dictionary of Persian, a phone, light and dark:

     a) after the answer, the cloud of a word only the written entries have: the credit is one short line, no
        dictionary's under it; "Licences" reads (4.5 : 1 or more) and takes a tap 12 px above and below its line;
     b) a word nothing here knows: the cloud says the device has no dictionary, and offers no other lookup.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_words_written.mjs */
import { eq, assert, until, failed, done } from './lib/check.mjs';
import { startDevice } from './lib/applaunch.mjs';

const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
Deno.chdir(await Deno.realPath(new URL('..', import.meta.url)));
const KEY = 'قطعا';
let dev = null;
try {
  const errors = [];
  for (const theme of ['light', 'dark']) {
    // a device of its own for each theme: the pack has five words, each new once, and a theme may need all five before
    // it has met both clouds; on one device the second theme came to "done for now"
    if (dev) await dev.close();
    dev = await startDevice({tree: 'empty', partner: false, form: 'phone'});
    const p = dev.page;
    p.on('pageerror', e => errors.push(e.message));
    await Deno.mkdir(dev.tree + '/corpus', {recursive: true});
    const o = await new Deno.Command(PY, {args: ['tests/words_written_harness.py', 'pack', dev.tree + '/corpus/fa-en.words.db'],
                                          stderr: 'piped'}).output();
    if (o.code) throw Error(new TextDecoder().decode(o.stderr));
    await dev.open('/words/fa-en/');
    await p.evaluate(t => localStorage.setItem('parseh_theme', t), theme);
    let wrote = false, none = false;
    for (let n = 0; n < 12 && !(wrote && none); n++) {
      await p.goto(new URL('/words/fa-en/study', p.url()).href);
      await until(() => p.locator('#study-stage [data-wd-sentence] .wd-w').count(), 'an exercise with a sentence', {ms: 15000});
      // the day's date draws the sentence: where it has not the word of the written entries, the page is asked for others
      const there = async () => (await p.locator('#study-stage [data-wd-sentence] .wd-w').allTextContents()).map(t => t.trim()).includes(KEY);
      const other = p.locator('[data-wd-another]');
      while (!wrote && !await there() && await other.count() && await other.isEnabled()) {
        const was = await other.textContent();
        await other.tap();
        await until(async () => await other.textContent() !== was, 'another sentence', {ms: 8000});
      }
      const right = p.locator('#study-stage .ex-option[data-correct="1"]');
      if (await right.count()) await right.first().tap();
      else if (await p.locator('#study-stage .ex-typed-input').count()) await p.locator('#study-stage .ex-typed-input').first().fill('x');
      await p.locator('#btn-check').tap();
      await until(async () => (await p.locator('#study-result').textContent()).trim(), 'the verdict', {ms: 8000});
      const words = p.locator('#study-stage [data-wd-sentence] .wd-w');
      for (let i = 0; i < await words.count() && !(wrote && none); i++) {
        const w = (await words.nth(i).textContent()).trim();
        if (w === KEY ? wrote : none) continue;
        await words.nth(i).tap();
        await until(async () => !/Looking it up/.test(await p.locator('[data-wd-cloud]').textContent()), 'the cloud', {ms: 8000});
        if (w === KEY) {
          wrote = true;
          eq((await p.locator('[data-wd-cloud] [data-wd-written-src]').textContent()).replace(/\s+/g, ' ').trim(),
             'Written by an AI model, checked by a second · Licences', `${theme}: the credit in one line`);
          eq(await p.locator('[data-wd-cloud] [data-wd-dicts-src]').count(), 0, `${theme}: no dictionary credited for a word it has not`);
          const got = await p.evaluate(() => {
            const a = document.querySelector('[data-wd-cloud] [data-wd-written-src] a');
            a.scrollIntoView({block: 'center'});
            const v = s => s.match(/[\d.]+/g).slice(0, 3).map(Number);
            const lum = c => { const f = x => { x /= 255; return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4; };
              return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]); };
            const x = lum(v(getComputedStyle(a).color)), y = lum(v(getComputedStyle(a.closest('.wd-cloud')).backgroundColor));
            const r = a.getBoundingClientRect();
            return {ratio: (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05),
                    taps: [r.top - 12, r.top + r.height / 2, r.bottom + 12].map(h => document.elementFromPoint(r.x + r.width / 2, h) === a)};
          });
          assert(got.ratio >= 4.5, `${theme}: Licences reads (${got.ratio.toFixed(2)} : 1)`);
          eq(got.taps, [true, true, true], `${theme}: Licences takes a tap 12 px above and below its line`);
        } else if (await p.locator('[data-wd-cloud] [data-wd-cloud-none]').count()) {
          none = true;
          assert(/this device has no dictionary of Persian/.test(await p.locator('[data-wd-cloud]').textContent()),
                 `${theme}: "${w}": the device has no dictionary, said`);
          await p.waitForTimeout(400);
          eq(await p.locator('[data-wd-cloud] [data-lookup-ask]').count(), 0, `${theme}: and no other lookup offered`);
        }
        await p.keyboard.press('Escape');
      }
    }
    assert(wrote && none, `${theme}: both clouds were seen`);
  }
  eq(errors, [], 'no page error');
} catch (e) { failed(String(e.stack || e)); }
if (dev) await dev.close();
done();

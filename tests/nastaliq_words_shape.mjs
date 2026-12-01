// SPDX-License-Identifier: GPL-3.0-or-later
// THE SHAPING STEP OF lib/nastaliqwords.py (a0.7.3): each word of the interface that is drawn in Nastaliq, shaped
// by Chromium (HarfBuzz) in lib/fonts/NotoNastaliqUrdu.woff2 and printed to a PDF of its own, with where the run
// stands: its left edge, its baseline and its width, in CSS pixels.  lib/nastaliqwords.py reads the glyphs and their
// places back from the PDF and draws them into one glyph each.  Not a suite: a step of the font's build.
//
//   deno run --allow-all tests/nastaliq_words_shape.mjs <words.json> <out dir>
//   words.json: [[key, word], ...]; writes <out>/<key>.pdf and <out>/shape.json
import {chromium} from 'npm:playwright-core@1.52.0';

const [wordsPath, out] = Deno.args;
const words = JSON.parse(await Deno.readTextFile(wordsPath));
const here = new URL('.', import.meta.url).pathname;
const fontFile = here + '../lib/fonts/NotoNastaliqUrdu.woff2';
const bytes = await Deno.readFile(fontFile);
let bin = '';
for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
const SIZE = 200;                  // px: the PDF's numbers are kept to a hundredth of a point, 1/150 of a unit here
const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), args: ['--no-sandbox']});
const page = await browser.newPage();
const geo = {};
try {
  for (const [key, word] of words) {
    await page.setContent(`<!doctype html><meta charset=utf-8><style>
@font-face{font-family:NQ;src:url(data:font/woff2;base64,${btoa(bin)}) format('woff2')}
html,body{margin:0}
#w{font-family:NQ;font-size:${SIZE}px;line-height:3;position:absolute;left:100px;top:100px;white-space:nowrap}
#m{display:inline-block;width:0;height:0;vertical-align:baseline}</style>
<div id=w><span id=t lang=fa dir=rtl></span><span id=m></span></div>`);
    await page.evaluate(w => { document.getElementById('t').textContent = w; }, word);
    await page.evaluate(() => document.fonts.ready);
    const g = await page.evaluate(() => {
      const t = document.getElementById('t').getBoundingClientRect(), m = document.getElementById('m').getBoundingClientRect();
      return {left: t.left, width: t.width, base: m.top, loaded: document.fonts.check('200px NQ')};
    });
    if (!g.loaded) throw Error('the Nastaliq face did not load for ' + key);
    geo[key] = Object.assign(g, {size: SIZE});
    await page.pdf({path: out + '/' + key + '.pdf', width: '3000px', height: '1200px', printBackground: false});
  }
} finally {
  await browser.close();
}
await Deno.writeTextFile(out + '/shape.json', JSON.stringify(geo, null, 1));

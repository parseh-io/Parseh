// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PERSIAN EZAFE ON A DEVICE (a0.8.4), DRIVEN in the app mode at a phone's width.

   A REAL install (tests/lib/applaunch.mjs) in the app mode, with no analyzer, holding a Persian-English pack made by the
   real builder from a fixture, with the parse's `ezafe` table, and a fixture dictionary (tests/words_ezafe_device.py;
   nothing from outside the checkout).  On its study page:

     - the cloze of حرف in «کتاب من با حرفِ بزرگ شروع می‌شود.»: the line says the answer's gap with no ezafe on it;
     - once answered (its word tapped on the bank, Check), the line whole says harf-e bozorg, the ezafe the sentence
       writes with a kasra, and ketāb-e man: the table's ezafe on کتاب is said as a guess (a0.8.5; a0.8.4 had it off).

     deno run --allow-all tests/app_words_ezafe.mjs
     WORDS_SHOTS=<dir> saves the screenshots.  By hand, on a real pack: PARSEH_EZAFE_FROM=<a Parseh tree> and the
     PARSEH_EZAFE_* of tests/words_ezafe_device.py (never a suite's run). */
import { startDevice } from './lib/applaunch.mjs';

let n = 0;
function check(value, words) { if (!value) throw Error('FAIL: ' + words); n++; console.log('ok - ' + words); }
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(test, ms, what) {
  const end = Date.now() + ms;
  for (;;) {
    const got = await test().catch(() => null);
    if (got) return got;
    if (Date.now() > end) throw Error('FAIL: waited ' + ms + ' ms for ' + what);
    await sleep(200);
  }
}
async function py(args) {
  const out = await new Deno.Command(Deno.env.get('PARSEH_PYTHON') || 'python3', {args, stdout: 'piped', stderr: 'piped'}).output();
  if (!out.success) throw Error(new TextDecoder().decode(out.stderr));
}

const RUN = `${Deno.env.get('HOME')}/.cache/parseh-tests-tmp/applauncher/run-wezafe-${crypto.randomUUID().slice(0, 8)}`;
const SHOTS = Deno.env.get('WORDS_SHOTS') || RUN;
// B (a pack assembled with the analyzer): another word and sentence, and the two lines wanted, by the environment
const E = k => Deno.env.get('PARSEH_EZAFE_' + k);
const WORD = E('WORD') || 'حرف', SENT = E('SENT') || 'کتاب من با حرفِ بزرگ شروع می‌شود.';
// the fixture's (tests/words_ezafe_device.py): the written ezafe said (harf-e), and since a0.8.5 the parse's in the
// pack's table too, as a guess (ketāb-e man: wordgen.RULE_TRANSLIT_EZAFE_SAID on, the owner's yes of 2026-12-21)
const BEFORE = E('BEFORE') || 'ketāb-e man bā ___ bozorg šoru\' mi-šavad.';
const AFTER = E('AFTER') || 'ketāb-e man bā harf-e bozorg šoru\' mi-šavad.';
const TAG = E('TAG') || 'app-ezafe';
await py(['tests/words_ezafe_device.py', 'device', RUN + '/device']);
const dev = await startDevice({tree: 'empty', partner: false, form: 'phone', run: RUN, keep: !!Deno.env.get('KEEP_RUN')});
try {
  const page = dev.page || await dev.newPage('phone');
  dev.page = page;
  await dev.open('/words/fa-en/');
  const set = await page.evaluate(() => fetch('/words/api/settings', {method: 'POST', headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({code: 'fa', gloss: 'en', changes: {direction: 'production'}})}).then(r => r.status));
  check(set === 200, 'the pair studies from the meaning to the word');
  await dev.open('/words/fa-en/study');
  const r = await until(() => page.evaluate(() => window.ParsehWords && ParsehWords.study && ParsehWords.study.current()), 20000, 'an exercise');
  console.log('the exercise: form ' + r.form + ', word ' + JSON.stringify(r.word || r.key || '') + ', sentence ' + JSON.stringify(r.sentence_view && r.sentence_view.text));
  check(r.form === 1 && r.sentence_view, 'a cloze with its sentence: ' + (r.sentence_view && r.sentence_view.text));
  check(r.sentence_view.text === SENT, 'the sentence wanted');
  const tl = page.locator('#study-stage .ex-said.ex-card-transliteration');
  const before = (await tl.textContent()).trim();
  console.log('RAW line before the answer: ' + JSON.stringify(before));
  check(before === BEFORE, 'the answer\'s gap carries no ezafe: ' + BEFORE);
  await page.screenshot({path: SHOTS + '/' + TAG + '-before.png', fullPage: true});
  // A GUESSED SOUND (a0.8.5, part C): only the ezafe is the guess, so -e alone is drawn as a guess, ketāb as usual, and
  // still text: a contrast of 4.5 or more on the card, in light and in dark; its sheet says why
  if (!E('BEFORE')) {
    const look = () => page.evaluate(() => {
      const g = document.querySelector('#study-stage .ex-card-transliteration .wd-lw-guessed');
      if (!g) return null;
      const rgb = c => { const v = (c.match(/[\d.]+/g) || []).slice(0, 3).map(Number);
        return /^color\(srgb/.test(c) ? v.map(x => x * 255) : v; };
      const lum = c => { const v = rgb(c).map(x => x / 255).map(x => x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
      let bg = 'rgb(255, 255, 255)';
      for (let x = g; x; x = x.parentElement) {
        const b = getComputedStyle(x).backgroundColor;
        if (b && !/rgba\(.*, 0\)|transparent/.test(b)) { bg = b; break; }
      }
      const word = g.parentElement, fg = getComputedStyle(g).color, base = getComputedStyle(word).color;
      const L1 = lum(fg), L2 = lum(bg), ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
      return {text: g.textContent, word: word.textContent, fg, base, bg, ratio: Math.round(ratio * 100) / 100,
              italic: getComputedStyle(g).fontStyle, wordItalic: getComputedStyle(word).fontStyle};
    });
    // the app's own themes (its sepia first, then dark), set as the Settings door sets them: the root and the body
    for (const scheme of ['sepia', 'light', 'dark']) {
      await page.evaluate(t => { localStorage.setItem('parseh_theme', t); document.documentElement.dataset.theme = t;
                                 document.body.dataset.theme = t; }, scheme);
      await sleep(200);
      const g = await look();
      console.log('the guessed end, ' + scheme + ': ' + JSON.stringify(g));
      check(g && g.text === '-e' && g.word === 'ketāb-e', scheme + ': only the ezafe of ketāb-e is drawn as a guess');
      check(g.italic === 'italic' && g.wordItalic !== 'italic', scheme + ': the guess is drawn apart from its word (italic)');
      check(g.ratio >= 4.5, scheme + ': the guess still reads as text (contrast ' + g.ratio + ')');
      await page.screenshot({path: SHOTS + '/' + TAG + '-guess-' + scheme + '.png'});
    }
    await page.locator('#study-stage .ex-card-transliteration [data-wd-guess]').first().tap();
    const why = await until(() => page.locator('[data-wd-lp-guess]').textContent(), 5000, 'the sheet of the guess');
    console.log('the sheet says: ' + JSON.stringify(why));
    check(/A guess: the ezafe is the parse/.test(why), 'the sheet says why it is a guess');
    const box = await page.evaluate(() => { const r = document.querySelector('.wd-line-pop').getBoundingClientRect();
      return {left: r.left, right: r.right, width: innerWidth}; });
    console.log('the sheet: ' + JSON.stringify(box));
    check(box.left >= 7.5 && box.right <= box.width - 7.5, 'the sheet inside the screen, its margin kept');
    await page.screenshot({path: SHOTS + '/' + TAG + '-guess-sheet.png'});
    await page.keyboard.press('Escape');
    await page.mouse.click(5, 5);
  }
  // answered on the bank, as a person taps it: its word, then Check
  const bank = page.locator('#study-stage .ex-bank .ex-item, #study-stage .ex-bank button');
  const right = bank.filter({hasText: WORD});
  await ((await right.count()) ? right.first() : bank.first()).tap();
  await page.locator('#btn-check').tap();
  await until(() => tl.getAttribute('data-wd-translit-after').then(v => v !== null), 10000, 'the line whole');
  const after = (await tl.textContent()).trim();
  console.log('RAW line after the answer: ' + JSON.stringify(after));
  check(after === AFTER, 'once answered, the line whole: ' + AFTER);
  await page.screenshot({path: SHOTS + '/' + TAG + '-after.png', fullPage: true});
  console.log(`# ${n} passed`);
} finally {
  await dev.close();
}

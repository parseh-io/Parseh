// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW LONG A BUILD TAKES, SAID BEFORE THE PRESS (lib/words.js, lib/wordpace.py; a0.8.11): not known until a build was timed here. */
import { page } from '../stage.mjs';

const TIME = '[data-wd-build-time]', flat = x => (x || '').replace(/\s+/g, ' ').trim();
for (const form of ['desk', 'phone']) page('pace: a build timed here is said the next time, ' + form, {scene: 'words/ja-en', form, open: true}, async t => {
  t.has(flat(await t.text(TIME)), 'How long building it takes on this computer is not known yet', form + ': never built here, and no guess');
  t.eq(await t.see(([a, b]) => { const x = document.querySelector(a).getBoundingClientRect(), y = document.querySelector(b).getBoundingClientRect(); return x.bottom <= y.top; }, [TIME, '[data-wd-build]']), true, form + ': above the button');
  await t.press('[data-wd-build]', {settle: false});
  await t.move(8000);
  await t.settle();
  t.eq(await t.count('[data-wd-build]') + await t.count(TIME), 0, form + ': just built, there is nothing to build and no time to say');
  await t.later('the Japanese written entries grew');
  await t.reload();
  t.has(flat(await t.text(TIME)), /^Building it takes less than a minute on this computer, as the last time \(\d+ \w+ \d{4}\)\.$/, form + ': built once, its own time');
});

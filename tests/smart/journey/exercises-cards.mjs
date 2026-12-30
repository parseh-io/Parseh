// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT PLAYS ON A FLASHCARD, AND WHAT IS HUSHED.  A page test cannot hear: a recording runs in real time, and is asked of a
   real server a piece at a time.  What a card holds and how it turns: page/exercises-cards.mjs. */
import { journey } from '../journey.mjs';

// six seconds of a low hum, as a WAV
function hum() {
  const rate = 8000, n = 6 * rate, b = new Uint8Array(44 + n), v = new DataView(b.buffer), say = (at, s) => [...s].forEach((c, i) => { b[at + i] = c.charCodeAt(0); });
  say(0, 'RIFF'); v.setUint32(4, 36 + n, true); say(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true);
  v.setUint32(24, rate, true); v.setUint32(28, rate, true); v.setUint16(32, 1, true); v.setUint16(34, 8, true); say(36, 'data'); v.setUint32(40, n, true);
  for (let i = 0; i < n; i++) b[44 + i] = 128 + Math.round(20 * Math.sin(i / 6));
  return b;
}
const markdown = `---
title: Cards heard
target: fa
---

:::exercise flashcard
card-type: jolly
front-primary: |
  ### سلام
  ![](audio/word.wav)
back-primary: |
  hello

  ![](audio/other.wav)
:::

:::exercise flashcard
card-type: vocab
target: خداحافظ
meaning: goodbye
front-audio: audio/other.wav
:::
`;
journey('exercises: the recordings of the cards', {install: {harness: 'tests/decks_harness.py', args: ['parseh'], ready: 'READY'}}, async t => {
  const p = t.page, doc = (await t.post('/studio/api/docs', {markdown})).meta.id;
  for (const name of ['word.wav', 'other.wav']) { const r = await fetch(`${t.base}/studio/api/docs/${doc}/audio?name=${name}`, {method: 'POST', body: hum(), headers: {'Content-Type': 'audio/wav'}}); if (!r.ok) throw Error(await r.text()); await r.body?.cancel(); }
  await t.open('/studio/doc/' + doc);
  const JOLLY = '#sheet [data-card-type=jolly]', VOCAB = '#sheet [data-card-type=vocab]', BIG = '.ex-zoom-overlay .ex-flashcard', PLAY = ' .ex-card-front .ex-card-play', PLAYER = ' .ex-card-front figure.audio audio';
  const plays = sel => p.evaluate(s => { const a = document.querySelector(s); return !!a && !a.paused && a.currentTime > 0; }, sel), heard = (what, sel) => t.until(what, () => plays(sel));
  const quiet = sel => p.evaluate(s => [...document.querySelectorAll(s + ' audio')].filter(a => !a.paused).length, sel), turned = sel => p.evaluate(s => document.querySelector(s).classList.contains('flipped'), sel);
  // the ▶ of the browser's own player
  const player = async sel => { await p.locator(sel).scrollIntoViewIfNeeded(); await t.until('the player drawn', () => p.evaluate(s => document.querySelector(s).readyState >= 1, sel)); const b = await p.locator(sel).boundingBox(); await p.mouse.click(b.x + 20, b.y + b.height / 2); };
  await t.press(VOCAB + PLAY);
  await heard('🔊 heard', VOCAB + ' .ex-card-front audio');
  t.eq([await turned(VOCAB), await p.evaluate(s => document.querySelector(s).classList.contains('playing'), VOCAB + PLAY)], [false, true], '🔊 plays its recording, says that it plays, and turns nothing');
  await player(JOLLY + PLAYER);
  await heard('the player on the other card heard', JOLLY + ' .ex-card-front audio');
  await t.until('the first card hushed', async () => await quiet(VOCAB) === 0);
  t.eq([await turned(JOLLY), await p.evaluate(s => document.querySelector(s).classList.contains('playing'), VOCAB + PLAY)], [false, false], 'a player on another card plays, turns nothing, and the first card is silent');
  await t.press(JOLLY + ' .ex-card-front h3');
  t.eq([await turned(JOLLY), await quiet(JOLLY)], [true, 0], 'the card turned, the side out of sight is silent');
  await player(JOLLY + ' .ex-card-back figure.audio audio');
  await heard('the player on the back heard', JOLLY + ' .ex-card-back audio');
  t.eq(await turned(JOLLY), true, 'the player on the back plays, and turns nothing');
  await p.locator(VOCAB + PLAY).focus();
  await p.keyboard.press('Enter');
  await heard('🔊 heard from the keyboard', VOCAB + ' .ex-card-front audio');
  t.eq(await turned(VOCAB), false, 'Enter on 🔊 plays, and turns nothing');
  await t.press('#sheet .exercise[data-exercise="2"] .ex-card-zoom');
  t.eq([await quiet(VOCAB), await p.evaluate(s => document.querySelector(s).classList.contains('playing'), BIG + PLAY)], [0, false], 'Enlarge hushes the card on the page, and the large one does not say it plays');
  await t.press(BIG + PLAY);
  await heard('🔊 of the large card heard', BIG + ' .ex-card-front audio');
  t.eq([await turned(BIG), await quiet(VOCAB)], [false, 0], 'its own 🔊 plays, and turns nothing');
  await p.keyboard.press(' ');
  t.eq([await turned(BIG), await turned(VOCAB), await quiet('.ex-zoom-overlay')], [true, true, 0], 'the space bar turns it, and it is silent');
  await p.keyboard.press('Escape');
  await t.press(JOLLY + ' .ex-card-back p');
  await t.press('#sheet .exercise[data-exercise="1"] .ex-card-zoom');
  await p.evaluate(() => { window.__keys = 0; document.addEventListener('keydown', () => { window.__keys++; }); });
  await t.until('the large player drawn', () => p.evaluate(s => document.querySelector(s).readyState >= 1, BIG + PLAYER));
  await p.locator(BIG + PLAYER).focus();
  await p.keyboard.press(' ');
  await heard('the large card\'s player heard from the keyboard', BIG + PLAYER);
  t.eq([await turned(BIG), await turned(JOLLY), await p.evaluate(() => window.__keys)], [false, false, 0], 'the space bar on a player of the large card plays it, turns nothing, and the page underneath hears no key');
});

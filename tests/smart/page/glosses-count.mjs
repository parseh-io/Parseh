// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW COMMON EACH MEANING IS (lib/glosscount.py, lib/glosscount.js; the app's own row: lib/appsettings.js): a row at the
   foot of a language's card on the Reading help.  Pressed, stopped, gone on with, done; read from another device and in
   the app.  The rules: fn/glosses-count.py and tests/test_glosscount.py.  Scenes: scenes/glosses-count.py. */
import { page } from '../stage.mjs';

const TR = '[data-gc="tr-en"]', DE = '[data-gc="de-en"]';
const row = t => t.text(TR), state = t => t.attr(TR, 'data-gc-state');
const buttons = (t, sel = TR) => t.see(s => { const r = document.querySelector(s); return r && [...r.querySelectorAll('button')].filter(b => b.getClientRects().length).map(b => b.textContent.trim()); }, sel);
/* a language with nothing on the shelf is a line among "Other languages": opened, its card is drawn */
const card = (t, code) => t.press(`[data-open="${code}"]`);
const percent = async t => +((await row(t)).match(/· (\d+) %/) || [])[1];
/* what of the row stands outside its card, in px */
const outside = t => t.see(sel => { const r = document.querySelector(sel).getBoundingClientRect(), c = document.querySelector('section.lang[data-lang-card="tr"]').getBoundingClientRect(); return Math.max(0, c.left - r.left, r.right - c.right); }, TR);

page('glosses: the count before it is made', {scene: 'glosses-count/a computer', open: true}, async t => {
  await card(t, 'tr');
  await card(t, 'de');
  await t.move(1500);
  t.eq(await state(t), 'ready', 'nothing started by itself on a load');
  t.eq(t.wrote(/\/lookup\/api\/count$/).length, 0, 'and the page asked for no count');
  const said = await row(t);
  t.has(said, /How common each meaning is.*usually given/s, 'the row says what it is');
  t.has(said, /About \d+ minutes? on this computer, up to 3 GB of memory/, 'how long and how much memory');
  t.has(said, 'only when you press Count', 'it says it runs only on a press');
  t.eq(await buttons(t), ['Count'], 'the one button is Count');
  t.eq(await t.attr(DE, 'data-gc-state'), 'refused', 'a language with no sentences is refused');
  t.has(await t.text(DE), 'German → English on this computer: get them under “Sentences people translated”', 'the refusal names the pair and the row that fetches them');
  t.eq(await buttons(t, DE), [], 'no button where nothing can be counted');
});

page('glosses: the count made, stopped and gone on with', {scene: 'glosses-count/a computer', open: true}, async t => {
  await card(t, 'tr');
  await t.press(TR + ' [data-gc-do="start"]');
  await t.move(12000);
  t.eq(await state(t), 'running', 'Count starts it');
  t.has(await row(t), /Reading the sentences · \d+ %/, 'its line says the step and how far it is');
  const at = await percent(t);
  t.ok(at > 0 && at < 100, 'it goes on by itself while the page is looked at', at);
  const bar = await t.box(TR + ' .gc-bar'), full = await t.box(TR + ' .gc-bar i');
  t.near(full.w / bar.w * 100, at, 1.5, 'the bar is as long as the number says');
  t.eq(await buttons(t), ['Stop'], 'while it runs the one button is Stop');
  await t.press(TR + ' [data-gc-do="stop"]');
  t.has(await row(t), 'Stopping: it stops once the sentences being read are in', 'after the press it says it is stopping');
  t.eq(await buttons(t), [], 'with no second Stop');
  await t.move(8000);
  t.eq(await state(t), 'stopped', 'Stop stops it');
  t.has(await row(t), 'Stopped: what was read is kept', 'stopped: what was read is kept');
  await t.reload();
  await card(t, 'tr');
  t.eq([await state(t), await buttons(t)], ['stopped', ['Go on']], 'still stopped after a reload, with Go on');
  await t.press(TR + ' [data-gc-do="go-on"]');
  await t.move(2000);
  t.ok(await percent(t) >= at, 'Go on starts from what was read, not from nothing', await percent(t));
  await t.move(120000);
  t.eq(await state(t), 'done', 'Go on finishes it');
  t.has(await row(t), /✓ Counted on 15 January 2026 · \d+ words with a usual meaning/, 'done, with the date and how many words');
  t.eq(await buttons(t), ['Count again'], 'and it can be counted again');
  t.eq(await outside(t), 0, 'the row inside its card on a wide page');
  await t.resize(390, 900);
  t.eq(await outside(t), 0, 'the row inside its card at 390px');
});

page('glosses: the count from a device let in', {scene: 'glosses-count/a device let in', form: 'mobile', refusals: [/\/lookup\/api\/count$/]}, async t => {
  await t.page.context().addCookies([{name: 'parseh_device', value: t.notes.token, url: 'http://127.0.0.1:8000'}, {name: 'parseh_mode', value: 'browser', url: 'http://127.0.0.1:8000'}]);
  await t.open('/settings/reading-help/');
  await card(t, 'tr');
  const said = await row(t);
  t.has(said, /Counted on 15 January 2026/, 'the device sees the count done');
  t.has(said, 'The count runs on the computer Parseh runs on: this device only shows it', 'it says the count runs on the computer');
  t.eq(await buttons(t), [], 'no Count again on another device');
  const [status, why] = await t.see(async () => { const r = await fetch('/lookup/api/count', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{"code": "tr", "gloss": "en", "do": "start"}'}); return [r.status, (await r.json()).error]; });
  t.eq(status, 403, 'asked all the same, the door refuses it');
  t.has(why, 'changed on the computer Parseh runs on', 'and says where it is done');
});

page('glosses: the count in the app', {scene: 'glosses-count/the app', form: 'phone', open: true}, async t => {
  // the languages with nothing on the shelf are folded together: that fold first, then the language's own
  await t.press('#as-reading details:has([data-lang-card="tr"]):not([data-lang-card]) > summary');
  await t.press('#as-reading [data-lang-card="tr"] summary');
  const said = await row(t);
  t.has(said, 'not counted here', 'the app’s row says it is not counted here');
  t.has(said, 'No computer is paired with this device', 'and why: no computer is paired');
  t.eq(await t.attr(TR + ' a', 'href'), '/m/settings/devices/', 'with the way to pair one');
  t.eq(await buttons(t), [], 'no button in the app without a computer');
});

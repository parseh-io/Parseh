// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK'S NARRATION WHILE A GLOSS IS OPEN (lib/mobilereader.js, the gear's «Pause while a gloss is open»): off, it plays on; on, it waits under the cloud and goes on 350 ms after it shuts,
   by a finger or a mouse; and it never plays what the person stopped.  What is read is the recording's own play and pause events, in their order, and the page's clock between them. */
import { page } from '../stage.mjs';
import { flip, gear, isOn, kept, NO_SOUND, pick, said, shut } from '../scenes/reader-hands.mjs';
import { CLOSED, cloud, dictionary, open, reaches, recording, w } from '../scenes/cloud-hands.mjs';

const PLAY = {mobile: '.nc-dock .nc-play', browser: '#play'};
/* the page's own hands: a phone's finger, a mouse over the browser interface, a mouse over the phone's */
const FORMS = {'a phone': {form: 'mobile', play: PLAY.mobile, finger: true}, 'a computer': {form: 'desk', play: PLAY.browser}, 'a mouse on the phone\'s page': {form: 'desk', mobile: true, play: PLAY.mobile}};
const hear = t => t.see(() => [window.__ev.join(' '), document.getElementById('audio').paused]);
function hands(t, f) {
  const at = {
    press: () => t.press(f.play),
    // playing from the first line on
    start: async () => { await t.see(() => { const a = document.getElementById('audio'); a.pause(); a.currentTime = .85; }); await t.settle(); await at.press(); await at.forget(); },
    forget: () => t.see(() => { window.__ev.length = 0; }),
    onto: async n => { await t.bring(w(n)); if (f.finger) await t.press(w(n), {settle: false, scroll: false}); else { const {x, y} = await t.at(w(n)); await t.page.mouse.move(x, y); } await t.move(f.finger ? 50 : 160); },
    off: async n => { if (f.finger) await t.press(w(n), {settle: false, scroll: false}); else { await t.page.mouse.move(2, 400); await t.move(130); } },
  };
  return at;
}
const pausing = (name, on, fn, forms = FORMS) => { for (const [who, f] of Object.entries(forms)) page(`the narration under a gloss: ${name}, ${who}`, {scene: 'clouds/book-en', form: f.form, mobile: !!f.mobile, refusals: [...NO_SOUND, /\/mt\/.*meta\.json$/], expect: [/Blocked script execution in 'about:srcdoc'/], storage: {bk_hover: '1', bk_lvl: '', ...(on ? {bk_hoverpause: '1'} : {})}}, async t => {
  await recording(t); await t.open('/books/english/mini-en/reader/'); await t.see(() => { cont = false; loop = false; window.__ev = []; });
  await fn(t, hands(t, f), f); }); };

page('the narration under a gloss: its switch', {scene: 'clouds/book-en', form: 'mobile', open: true, refusals: NO_SOUND}, async t => {
  t.eq([await t.shown('#hoverpause'), await kept(t, 'bk_hoverpause')], [false, null], 'the header does not show it, and it is off');
  await gear(t, 'levels');
  t.eq([(await said(t, 'hoverpause')).name, await isOn(t, 'hoverpause'), (await t.box('.pg-panel [data-pg-row=hoverpause]')).h >= 48], ['Pause while a gloss is open', false, true], 'in the gear, a finger high');
  await flip(t, 'hoverpause'); await t.move(3000);
  t.eq([await kept(t, 'bk_hoverpause'), JSON.stringify(await t.get('/__prefs')).includes('hoverpause')], ['1', false], 'on: kept on this device, and not on the computer');
  await t.reload(); await gear(t, 'levels'); t.eq(await isOn(t, 'hoverpause'), true, 'and still on when the page is opened again');
});
page('the narration under a gloss: a book with no recording', {scene: 'clouds/book-fa', form: 'desk', open: true, refusals: NO_SOUND}, async t => { await gear(t, 'levels'); t.eq(await t.shown('.pg-panel [data-pg-row=hoverpause]'), false, 'has no such switch'); });

pausing('off', false, async (t, h) => {
  await h.start(); await h.onto(0); await t.move(600); t.eq([await cloud(t) !== '', await hear(t)], [true, ['', false]], 'the cloud is open and it plays on');
  await h.off(0); await t.move(900); t.eq([await cloud(t), await hear(t)], ['', ['', false]], 'and after it');
});
pausing('on', true, async (t, h) => {
  await h.start(); await h.onto(0); t.eq([await cloud(t) !== '', await hear(t)], [true, ['pause', true]], 'the cloud opens, and it waits');
  const at = () => t.see(() => document.getElementById('audio').currentTime), was = await at(); await t.move(3000);
  t.eq([await at() === was, await cloud(t) !== '', await hear(t)], [true, true, ['pause', true]], 'for as long as the cloud is open');
  await h.off(0); await t.move(250); t.eq([await cloud(t), await hear(t)], ['', ['pause', true]], 'the cloud shut, it waits a moment more'); await t.move(150); t.eq(await hear(t), ['pause play', false], 'then it goes on');
});
pausing('from a word to the next', true, async (t, h) => {
  await h.start(); await h.onto(0); await h.off(0); t.eq(await cloud(t), '', 'one shut'); await h.onto(1); await t.move(1500);
  t.eq([await cloud(t) !== '', await hear(t)], [true, ['pause', true]], 'the next open at once: one pause, and no start between');
  await h.onto(2); await t.move(1500); t.eq([await cloud(t) !== '', await hear(t)], [true, ['pause', true]], 'nor when one opens over the other');
  await h.off(2); await t.move(600); t.eq(await hear(t), ['pause play', false], 'the last shut, it goes on, once');
});
pausing('what the person stopped', true, async (t, h) => {
  await h.start(); await h.press(); await h.onto(0); await h.off(0); await t.move(1500); t.eq(await hear(t), ['pause', true], 'stopped before, it stays stopped');
  await h.start(); await h.onto(0); await t.see(() => document.getElementById('audio').play()); await t.move(50); await t.see(() => document.getElementById('audio').pause()); await t.move(50); await h.off(0); await t.move(1500);
  t.eq(await hear(t), ['pause play pause', true], 'played and stopped under the cloud, it stays stopped too');
});
pausing('the page opening its cloud again', true, async (t, h) => {
  await h.start(); await h.onto(0); await t.see(() => document.getElementById('audio').play()); await t.see(() => { const s = cloudFor; cloudFor = null; openCloud(s); }); await t.move(1000);
  t.eq([await cloud(t) !== '', await hear(t)], [true, ['pause play', false]], 'is no new cloud: what the person started plays on');
});
pausing('switched off meanwhile', true, async (t, h) => {
  await h.start(); await h.onto(0); await t.see(() => { document.getElementById('hoverpause').dispatchEvent(new MouseEvent('click')); }); await t.move(500);
  t.eq([await kept(t, 'bk_hoverpause'), await cloud(t) !== '', await hear(t)], ['0', true, ['pause', true]], 'the cloud is open and it still waits'); await h.off(0); await t.move(600); t.eq(await hear(t), ['pause play', false], 'and goes on after');
  await h.onto(0); await t.move(600); t.eq(await hear(t), ['pause play', false], 'the next cloud leaves it alone');
});
pausing('between two repeats', true, async (t, h, f) => {
  await flip(t, 'loop'); await pick(t, 'gap', '3 s'); await shut(t); await t.bring(w(0));
  await h.start(); await reaches(t, 3.95); await t.move(50);
  t.eq([await t.see(() => waiting != null), await hear(t)], [true, ['pause', true]], 'the line is said, and its repeat is 3 seconds off'); await h.forget(); await h.onto(0); await t.move(5000);
  t.eq(await hear(t), ['', true], 'the repeat does not start under a cloud'); await h.off(0); await t.move(250); t.eq(await hear(t), ['', true], 'nor at once after'); await t.move(1000);
  t.eq([await hear(t), await t.see(() => document.getElementById('audio').currentTime < 2.5)], [['play', false], true], 'then the line is said again, from its start');
}, {'a phone': FORMS['a phone'], 'a computer': FORMS['a computer']});

/* ---- under what else opens over the page */
const PHONE = {'a phone': FORMS['a phone']}, DESK = {'a computer': FORMS['a computer']};
pausing('the dictionary\'s sheet', true, async (t, h) => {
  await h.start(); await h.onto(0); await dictionary(t); await t.move(1500); t.eq([(await open(t)).sheet, await hear(t)], [true, ['pause', true]], 'over the cloud: still the one pause');
  await t.tapAt(20, 20, {settle: false}); await t.move(250); t.eq(await hear(t), ['pause', true], 'shut, it waits the moment'); await t.move(600); t.eq([await open(t), await hear(t)], [CLOSED, ['pause play', false]], 'and goes on once');
  await h.press(); await h.forget(); await h.onto(0); await dictionary(t); await t.tapAt(20, 20); await t.move(1500); t.eq(await hear(t), ['', true], 'stopped by hand, the sheet does not start it');
}, PHONE);
pausing('the sheet with the switch off', false, async (t, h) => {
  await h.start(); await h.onto(0); await dictionary(t); await t.move(1500); t.eq(await hear(t), ['pause', true], 'it waits all the same'); await t.tapAt(20, 20); await t.move(600); t.eq(await hear(t), ['pause play', false], 'and goes on after');
  await h.press(); await h.forget(); await h.onto(0); await dictionary(t); await t.page.goBack(); await t.move(1500); t.eq(await hear(t), ['', true], 'stopped by hand, it stays stopped');
}, PHONE);
pausing('a chunk with nothing written', true, async (t, h) => {
  await flip(t, 'dictmode'); await shut(t); await t.see(() => { document.querySelectorAll('.row[data-c="2"] .gl > *').forEach(e => { e.textContent = ''; }); SRC[2] = [SRC[2][0], SRC[2][1], '', '', '', '', SRC[2][6]]; });
  await h.start(); await h.onto(2); await t.move(1000); t.eq([(await open(t)).sheet, await cloud(t), await hear(t)], [true, '', ['pause', true]], 'its sheet at once: one pause'); await t.tapAt(20, 20); await t.move(900); t.eq(await hear(t), ['pause play', false], 'and one start');
}, PHONE);
const flags = t => t.see(() => [ankiOpen, chOpen, fdShown, rgShown, narrOpen].some(Boolean));
for (const [name, press, close] of [['a card\'s sheet', '#cloud .mkcard', '#acancel'], ['a chunk\'s editor', '#cloud .mkedit', '#chcancel'], ['the fold\'s sheet', '#fold', '#fdcancel'], ['the glossing\'s sheet', '#rgn', '#rgcancel'], ['the recording\'s sheet', '#narr', '#ncancel']]) pausing(name, true, async (t, h) => {
  const go = s => t.see(s => { document.querySelector(s).click(); }, s);
  await h.start(); await h.onto(0); await go(press); await t.move(1500); t.eq([await flags(t), await hear(t)], [true, ['pause', true]], 'opened from the cloud, it stays paused'); await go(close); await t.move(1500); t.eq([await flags(t), await hear(t)], [false, ['pause', true]], 'and after: the person starts it');
  if (press.startsWith('#cloud')) return;
  const runs = []; await t.press('#hovermode'); await t.page.mouse.move(2, 400);
  for (const v of ['1', '0']) { await t.see(v => { localStorage.setItem('bk_hoverpause', v); }, v); await h.start(); await go(press); await t.move(1000); await go(close); await t.move(1500); runs.push(await hear(t)); }
  t.eq(runs[0], runs[1], 'with no cloud it does what it does with the switch off');
}, DESK);

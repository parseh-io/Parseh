// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK AND A FILM HELD WITHOUT THEIR HEAVY FILES (lib/appholds.js; docs/app-ui.md, "What a device holds"): the ⚙'s group On this device and
   its recordings sheet, a narration that meets a recording not here, a film watched from the computer, which goes silent and comes back.
   The device is paired with a computer that is Parseh too (scenes/sync-holds.py); what the rules are is tests/test_sync_holding.py's, a film over a real
   network with its computer stopped journey/sync-film.mjs's. */
import { page } from '../stage.mjs';

const BOOK = '/books/english/mini-far/reader/', FILM = '/youtube/v/far-market-c0ffee/';
const at = (open, form = 'phone') => ({scene: 'holds/a device and its computer', form, open, refusals: [/\/audio\//, /m\/holds\/stream/, /waveform\.json/, /favicon/, /film\/wave/]});
const where = t => t.later('what is where');
const SHEET = '.ah-recsheet.dk-in', FOOT = SHEET + ' .dk-sheet-foot .dk-primary', COVER = '.dk-cover:not([hidden])';
/* a button by its words */
export const called = async (t, scope, words) => '#' + await t.see(([scope, words]) => { const b = [...document.querySelectorAll(scope + ' button')].find(b => b.textContent.includes(words) && b.getClientRects().length); if (!b) throw Error('no button says ' + words); return b.id || (b.id = 'the-' + words.replace(/\W/g, '')); }, [scope, words]);
const fits = async (t, what, scope = '.dk-sheet, .dk-cover, .ah-gear, .dk-pickbar') => t.eq([Math.max(0, await t.sideways() - 1), await t.small(scope)], [0, []], what + ': nothing past the sides, every button a finger’s size');
async function gear(t) {
  await t.press('[data-parseh-gear]');
  if (await t.shown('[data-pg-index=ondevice]')) await t.press('[data-pg-index=ondevice]');
}
async function recordings(t) { await gear(t); await t.press(await called(t, '#ah-gear', 'Choose')); }
const ticks = t => t.see(() => [...document.querySelectorAll('.ah-recsheet .ah-row input')].map(i => i.checked ? 1 : 0).join(''));
/* a finger drawn down the screen, which rests before it lifts */
async function stroke(t, x, from, to) {
  const say = (type, y) => t.cdp.send('Input.dispatchTouchEvent', {type, touchPoints: y === null ? [] : [{x, y}]});
  await say('touchStart', from);
  for (let i = 1; i <= 14; i++) { await say('touchMove', from + (to - from) * i / 14); await t.move(20); }
  await t.move(120); await say('touchEnd', null); await t.settle();
}

page('holds: a book’s recordings', at(BOOK), async t => {
  const w = await where(t), six = ['audio/far2.mp3', 'audio/far3.mp3', 'audio/far4.mp3', 'audio/far5.mp3', 'audio/far6.mp3', 'audio/part1.mp3'];
  t.eq([w.here, w.there, w.same], [[], [...six, 'media.wav'], [true, true]], 'the book and the film came without what is heavy, and both computers say they are the same');
  await gear(t);
  t.has(await t.text('#ah-gear'), 'Recordings · 0 of 6 here', 'the ⚙ says how many are here');
  t.has(await t.text('#ah-gear'), 'more on Study desk', 'and where the others are');
  await fits(t, 'the ⚙');
  await t.press(await called(t, '#ah-gear', 'Choose'));
  const s = await t.see(() => { const b = s => document.querySelector('.ah-recsheet ' + s).getBoundingClientRect(), rows = [...document.querySelectorAll('.ah-recsheet .ah-row[data-sweep]')].map(r => r.getBoundingClientRect());
    return {gear: ParsehGear.mounted().isOpen(), right: b('.ah-list').right, rows: rows.map(r => [r.left, r.right, r.top + r.height / 2])}; });
  t.eq([s.rows.length, s.gear, await t.text(FOOT)], [6, false, 'Nothing to change'], 'the sheet has the six, the ⚙ is closed under it, and its button says there is nothing to do yet');
  await fits(t, 'the sheet');
  await stroke(t, s.rows[1][0] + 30, s.rows[1][2], s.rows[4][2]);
  t.eq(await ticks(t), '011110', 'a finger drawn down four rows ticks those four');
  t.has(await t.text(FOOT), 'Fetch 4 · ', 'and the button says what it will do');
  await stroke(t, (s.rows[0][1] + s.right) / 2, s.rows[0][2], s.rows[5][2]);
  t.eq(await ticks(t), '011110', 'the same stroke in the strip beside them ticks nothing');
  await t.press(FOOT);
  await t.move(8000);
  const got = await where(t);
  t.eq([got.here, got.same], [six.slice(0, 4), [true, true]], 'those four are here, the others still there, and nothing changed for sync');
  t.eq([await ticks(t), await t.see(() => [...document.querySelectorAll('.ah-recsheet .ah-row input')].map(i => i.dataset.was ? 1 : 0).join('')), await t.text(FOOT)], ['011110', '011110', 'Nothing to change'], 'the sheet says what is here now');
  await t.back();
  t.ok(!await t.shown(SHEET), 'back closes the sheet');
});

for (const form of ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways']) page(`holds: the recordings sheet, ${form}`, at(BOOK, form), async t => {
  await recordings(t);
  const m = await t.see(() => { const w = s => document.querySelector('.ah-recsheet ' + s).getBoundingClientRect(); return [w('.ah-row').width / w('.ah-list').width, w('.ah-row').height]; });
  t.ok(Math.abs(m[0] - 0.8) < 0.01 && m[1] >= 55.5, 'a row is four fifths of the list, a finger’s strip beside it, and 56 px high', m);
  await fits(t, form);
  await t.back();
  t.ok(!await t.shown(SHEET), 'back closes it');
});

const WARN = '#warn';
for (const form of ['phone', 'phone-sideways', 'tablet'])
  page(`holds: a book without its recording says where it is, ${form}`, {...at(BOOK), form}, async t => {
    await t.move(500);
    const was = await t.text(WARN) || '';
    t.ok(/^The recording of .* is on Study desk\./.test(was) && /Fetch it · /.test(was), 'the reader says where the recording is', was);
    t.lacks(was, /seekable|pick the file|did not load/, 'and nothing of a fault, or of a file to pick');
    t.eq(await t.small(WARN), [], 'the button is a finger\'s size');
    await fits(t, 'the line', WARN);
    await t.press(WARN + ' .ah-recfetch');
    await t.move(4000);
    t.eq([(await where(t)).here, await t.shown(WARN)], [['audio/part1.mp3'], false], 'fetched from there, and the line is gone');
    await t.press('.nc-play');
    await t.move(1000);
    t.ok((await t.heard()).some(([f, a, b]) => /part1\.mp3/.test(f) && b > a), 'and it plays', await t.heard());
  });

page('holds: a narration meets a recording that is not here', at(BOOK), async t => {
  await t.press('.nc-play');
  await t.move(1000);
  const bar = await t.text('.dk-pickbar') || '';
  t.ok(/is on Study desk · /.test(bar) && /Fetch and go on/.test(bar), 'it stops, says where the recording is and offers to fetch it', bar);
  await fits(t, 'the bar');
  await t.press(await called(t, '.dk-pickbar', 'Fetch and go on'));
  await t.move(4000);
  t.eq((await where(t)).here, ['audio/part1.mp3'], 'that one was fetched');
  t.ok((await t.heard()).some(([f, a, b]) => /part1\.mp3/.test(f) && b > a), 'and it is heard', await t.heard());
});

page('holds: a film watched from the computer', at(FILM), async t => {
  const c = await t.text(COVER) || '';
  t.ok(/The film is on Study desk · 3\.\d MB|The film is on Study desk · 4 MB/.test(c) && /Watch from Study desk/.test(c), 'the cover says where the film is, and its size', c);
  await fits(t, 'the cover');
  await t.press(await called(t, COVER, 'Watch from'));
  await t.move(2000);
  const heard = await t.heard();
  t.ok(heard.length === 1 && /\/m\/holds\/stream\//.test(heard[0][0]) && heard[0][2] > 1, 'it plays, through the device’s own server', heard);
  t.has(await t.text('.ah-chip'), 'from Study desk · nothing kept here', 'and says that nothing of it is kept');
  t.eq((await where(t)).here, [], 'nor is it');
  await t.later('the computer goes silent');
  await t.see(() => document.getElementById('film').dispatchEvent(new Event('error')));      // what the browser says of a film whose answer was cut (that it is: journey/sync-film.mjs)
  await t.move(10000);
  const lost = await t.text(COVER) || '';
  t.ok(/Study desk cannot be reached/.test(lost) && /Stopped at 0:0\d/.test(lost), 'the computer silent: the cover says so, and where the film stopped', lost);
  await fits(t, 'the cover, the computer silent');
  await t.later('the computer is back');
  await t.move(10000);
  const back = await t.text(COVER) || '', at = (await t.player('#film')).at;
  t.ok(/Study desk is back/.test(back) && /Go on from 0:0\d/.test(back), 'it asks by itself, and says that the computer is back', back);
  t.ok((await t.player('#film')).paused, 'nothing plays by itself');
  await fits(t, 'the cover, the computer back');
  await t.press(await called(t, COVER, 'Go on from'));
  await t.move(1500);
  const p = await t.player('#film');
  t.ok(!p.paused && p.at >= at, 'Go on from goes on from there', [at, p]);
});

page('holds: a film fetched, its page left', at(FILM), async t => {
  await t.later('a fetch stops after a megabyte');
  await t.press(await called(t, COVER, 'Fetch the film'));
  await t.move(3000);
  const fetching = async () => (await t.get('/__work')).work.filter(w => w.what === 'fetch').map(w => [w.title, w.bytes_done, w.bytes_total]);
  t.eq(await fetching(), [['Far market', 1048576, 3750044]], 'the app is told which film comes, how much of it is in and how much there is');
  t.ok(t.app.calls.some(c => c.method === 'busy' && JSON.stringify(c.args).includes('Far market')), 'the page says it to the app too', t.app.calls.map(c => c.method));
  await t.page.goto('about:blank');
  t.eq((await fetching()).length, 1, 'with the page gone the film still comes');
  await t.later('the fetch goes on');
  await t.move(5000);
  const w = await t.get('/__work');
  t.eq([(await where(t)).here, w.busy], [['media.wav'], false], 'it came whole, and the app is told that nothing is under way');
  const n = t.app.calls.length;
  await t.open('/');
  t.ok(t.app.calls.slice(n).some(c => c.method === 'idle'), 'and a page opened then says so', t.app.calls.slice(n).map(c => c.method));
});

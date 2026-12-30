// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW THE LAST SYNC ENDED, ON THE ROW: a computer's Settings -> Devices (lib/devicespage.py, ended()) and a device's "Your computers"
   (lib/appsettings.js), read after a sync that went through, one that failed (the other silent, or switched off) and one that went
   through again.  The other computer is a real Parseh (partner.py); one stopped for real is journey/sync-stopped.mjs's. */
import { page } from '../stage.mjs';

const flat = s => (s || '').replace(/\s+/g, ' ').trim(), row = id => `[data-partner="${id}"]`, HM = '(today|yesterday) \\d\\d:\\d\\d';
const GOOD = new RegExp('synced ' + HM + ' · all received'), FAILED = new RegExp('the last sync failed ' + HM + ': [^·]+ · the one before succeeded ' + HM);
const read = async (t, sel) => { await t.reload(); await t.move(2000); return flat(await t.text(sel)); };
const sync = async (t, sel) => { await t.press(sel + ' [data-sync]'); await t.move(40000); };
/* why it failed, in a person's words: once, no address, no kind before it */
const why = (t, said, what) => {
  t.eq([/the last sync failed/g, /did not answer within/g, /could not be reached/g].map(r => (said.match(r) || []).length <= 1), [true, true, true], `${what}: the reason is said once`);
  t.lacks(said, /Connection refused|\.test\b|\d+\.\d+\.\d+\.\d+|Unreachable|no answer;|last error/, `${what}: no address and no word of the program`);
};

page('outcome: a computer’s row of another, and of a device', {scene: 'outcome/a computer', form: 'desk', open: true}, async t => {
  const desk = row(t.notes.ids['Study desk']), phone = row(t.notes.ids.Tablet);
  await sync(t, desk);
  let said = await read(t, desk);
  t.has(said, GOOD, 'a sync that went through says when, and that all came');
  t.lacks(said, /sync failed|error/, 'and no failure');
  t.ok(!await t.shown('[data-first]'), 'the first sync is no longer offered');
  t.eq(flat(await t.text(desk + ' [data-remove]')), 'Remove…', 'unpairing says Remove…, for it asks first');
  const blue = await t.see(() => [...document.querySelectorAll('main a[href="/settings/network/"]')].filter(a => a.getClientRects().length).map(a => getComputedStyle(a).color));
  t.ok(blue.length && !blue.includes('rgb(0, 0, 238)'), 'the link to Network is in the page’s accent', blue);

  for (const [how, words] of [['the other goes silent', /did not answer within \d+ s( ·|, and its other addresses refused)/], ['the other is switched off', /could not be reached: none of its addresses answered/]]) {
    await t.later(how);
    await sync(t, desk);
    said = await read(t, desk);
    t.has(said, FAILED, `${how}: the row says that the sync failed, why, and when the one before went through`);
    t.has(said, words, `${how}: the reason is what happened`);
    why(t, said, how);
    await t.later('the other is back');
    await sync(t, desk);
    said = await read(t, desk);
    t.has(said, GOOD, 'back, and synced: it says so');
    t.lacks(said, /sync failed|error|Unreachable/, 'and the old failure is gone');
  }

  said = await read(t, phone);
  t.has(said, new RegExp('synced ' + HM), 'the row of a device says that it synced');
  t.has(said, new RegExp('it called ' + HM), 'and when it called, in the same style of time');
  t.lacks(said, /sync failed|error|\d{4}, \d\d:\d\d|holds \d+ of \d+ ·/, 'with no failure, no other style of time, and what it holds in a sentence');
});

page('outcome: a computer’s Devices on a narrow screen', {scene: 'outcome/a computer', form: 'phone', open: true}, async t => {
  await t.move(2000);
  await t.bring('[data-new-identity]');
  const b = await t.box('[data-new-identity]');
  t.ok(b.left >= 0 && b.right <= b.W + .5, 'the button "This is a copy…" stays on the screen', b);
  t.eq(await t.sideways(), 0, 'and nothing makes the page scroll sideways');
});

page('outcome: a device’s card of its computer', {scene: 'outcome/a device', form: 'phone', open: true}, async t => {
  const card = row(t.notes.ids['Study desk']);
  for (const how of ['the other goes silent', 'the other is switched off']) {
    await t.later(how);
    await sync(t, card);
    let said = await read(t, card);
    t.has(said, /the last sync failed (just now|\d+ min ago): .+ · the one before succeeded/, `${how}: the card says that the sync failed, why, and when the one before went through`);
    why(t, said, how);
    t.eq(flat(await t.text(card + ' [data-forget]')), 'Remove…', 'unpairing says Remove…, as on the computer');
    await t.later('the other is back');
    await sync(t, card);
    said = await read(t, card);
    t.has(said, /synced (just now|\d+ min ago)/, 'back, and synced: it says so');
    t.lacks(said, /sync failed|Unreachable|not tried yet/, 'the old failure is gone, and it is not "not tried yet" beside "synced"');
  }
  await t.reload();
  const first = flat(await t.text(card));
  t.has(first, 'synced', 'the first drawing, the last visit’s, has the card');
  t.lacks(first, 'not tried yet', 'and does not say "not tried yet"');
  await t.see(() => Parseh.theme.set('dark'));
  await t.move(1000);
  const scheme = await t.see(() => [...document.querySelectorAll('input[name=as-bg]')].filter(i => !i.checked).map(i => getComputedStyle(i).colorScheme));
  t.ok(scheme.length && !scheme.some(c => !/dark/.test(c)), 'in the dark palette the unticked rounds are dark', scheme);
  await t.turn('tablet-sideways');
  await t.move(1000);
  t.eq(await t.see(() => { const b = document.querySelector('.dk-bar-title'); return b && !b.closest('.dk-bar-quiet') && b.getBoundingClientRect().width > 0 ? b.textContent.trim() : ''; }), 'Settings', 'on a tablet held sideways the bar has its title');
});

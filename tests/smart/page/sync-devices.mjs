// SPDX-License-Identifier: GPL-3.0-or-later
/* SETTINGS -> DEVICES (lib/devicespage.py, lib/syncpage.js), and what the other pages show of computers together: the box before a deletion,
   the editor when another computer has a newer version, Network's third door.  Scenes: scenes/sync.py. */
import { page } from '../stage.mjs';

const D = {scene: 'sync/devices', form: 'desk', open: true}, API = '/settings/api/devices/';
const row = id => `[data-partner="${id}"]`, line = id => `li[data-settled="${id}"]`, box = (kind, v) => `[data-sync-${kind}] [data-box="${v}"]`, note = (kind, v) => `[data-sync-${kind}] [data-box-note="${v}"]`;
const overview = t => t.post(API + 'overview', {}), state = t => t.post(API + 'state', {}), editing = async (t, unit) => (await t.post(API + 'unit', {unit})).editing;
const flat = s => (s || '').replace(/\s+/g, ' ').trim(), focus = t => t.see(() => document.activeElement && document.activeElement.getAttribute('data-box'));
const whole = async (t, sel) => { await t.bring(sel); const b = await t.box(sel); return !!b && b.w > 0 && b.left >= 0 && b.right <= b.W; };
const no = async (t, sel) => !await t.shown(sel);

page('devices: what is paired', D, async t => {
  t.has(await t.text('#partners h2'), 'Paired devices', 'the list says what it is');
  t.eq([await t.see(() => !!document.querySelector('[data-name]').value), await t.attr('.sdoor.on', 'href'), await t.attr('.foot a', 'href')], [true, '/settings/devices/', '/guide/site/getting-started/several-computers.html'], 'this computer has its name, the row of doors marks this one, the foot leads to the guide');
  t.has(await t.text('.foot'), 'sync is not a backup', 'sync is not a backup');
  const [laptop, desk, phone] = [flat(await t.text(row('p-laptop'))), flat(await t.text(row('p-desk'))), flat(await t.text(row('p-phone')))];
  t.has(laptop, /laptop.*a computer · .*(does not answer now|not tried yet).*not synced yet/, 'a computer: whether it answers, and that it has not synced');
  t.has(laptop, 'holds little', 'one that holds little says so');
  t.has(desk, 'desk removed this computer on', 'one that removed this computer says so');
  t.eq([await t.count(row('p-desk') + ' [data-remove-too="p-desk"]'), await t.count(row('p-desk') + ' [data-sync]')], [1, 0], 'it can be removed here too, and is not asked to sync');
  t.has(phone, /a device · .*away: it last called.*it only calls: it syncs when it calls this computer/, 'a device that only calls is away, and why');
  t.lacks(phone, /does not answer|not tried yet/, 'never "does not answer"');
  t.eq([await t.count(row('p-phone') + ' [data-sync]'), await t.count(row('p-phone') + ' [data-identical-ask]'), await t.count(row('p-phone') + ' [data-remove="p-phone"]')], [0, 0, 1], 'nothing here can call it; it can be removed');
  t.eq([await t.text('#pair h2'), await t.see(() => ['send', 'accept'].map(k => document.querySelector(`[data-switch="${k}"]`).checked)), await t.count('[data-jobs] [data-job]')], ['Pair a computer or a device', [false, false], 2], 'the jobs, and their two switches off');
  t.has(await t.text('[data-cap]'), 'Whisper, LaTeX', 'what this computer can run');
  t.ok(await t.count('[data-hold-lang]') === 12, 'each language can be left out', await t.count('[data-hold-lang]'));
  t.ok(await t.shown('[data-ood-section]'), 'what was built from an older version is listed');
  t.lacks(await t.text('main'), /git\b/, 'no word of git');
});

page('devices: both fetch from each other', D, async t => {
  await t.later('both computers fetch from each other'); await t.move(6000);
  const way = w => t.see(s => document.querySelector(s)?.innerText || '', `${row('p-laptop')} [data-sync-progress="${w}"]`);
  t.has(await way('receiving'), 'Receiving The book coming in', 'what comes in');
  t.has(await way('sending'), 'Sending The book going out', 'and what goes out, one beside the other');
  await t.later('both are done'); await t.move(10000);
  t.ok(await no(t, row('p-laptop') + ' [data-sync-progress] progress'), 'and neither when they are done');
});

page('devices: what sync settled', D, async t => {
  t.eq([await t.count('li[data-settled]'), await t.count('[data-questions]'), await t.count('[data-kept="k1"]'), await t.count('[data-diffs] [data-diff]')], [3, 0, 1, 2], 'a line for each thing, no question, the version kept and the files of differences');
  t.has(await t.text(line('s1')), 'The change on laptop is newer, so it replaced this computer’s, which is kept for a day and as a diff file.', 'the other’s was newer');
  t.has(flat(await t.text(line('s1') + ' .what small')), /^(today|yesterday) \d\d:\d\d$/, 'and when');
  t.has(await t.text(line('s2')), 'Demo book came back: it was deleted here and changed on laptop', 'a thing that came back');
  t.eq(await t.count(line('s2') + ' [data-settled-put-back]'), 0, 'which has no older version to put back');
  t.has(await t.text(line('s3')), 'The change on this computer is newer, so it won; laptop keeps its older version for a day.', 'this computer’s was newer');
  t.has(await t.text('#diffs .why'), 'The lines a newer version replaced.', 'what a file of differences is');
  t.has(await t.see(async h => (await fetch(h)).text(), await t.attr('[data-settled-diff]', 'href')), '+The bell rang once.', 'and it can be read');
  await t.press('[data-settled-put-back="k2"]');
  await t.press('[data-settled-drop="s3"]');
  await t.press('[data-put-back="k1"]');
  const first = await t.attr('[data-diffs] [data-diff]', 'data-diff');
  await t.press(`[data-diff-delete="${first}"]`);
  const now = await overview(t);
  t.eq([now.kept.map(k => k.id), now.settled.map(e => e.id).includes('s3'), now.diffs.length, now.diffs.some(d => d.id === first)], [[], false, 1, false], 'the two versions put back, a line dismissed, a file of differences deleted');
  await t.open('/settings/devices/question/q1');
  t.has(await t.text('main'), 'no more questions', 'the address of a question of long ago says there are none');
});

page('devices: a code to pair', D, async t => {
  await t.press('[data-pair-start]');
  t.has(flat(await t.text('[data-offer] [data-code]')), /^[A-Z0-9]{3}-[A-Z0-9]{3,4}$/, 'a code');
  t.eq([await t.count('[data-offer] .qr svg path'), await t.count('[data-offer] li.addr') > 0], [1, true], 'as a picture for a camera too, and the addresses to type');
  await t.press('[data-pair-stop]');
  t.eq((await state(t)).pairing, 0, 'and it can be thrown away');
});

page('devices: a switch and a job', D, async t => {
  await t.press('[data-switch="send"]');
  await t.press('[data-cancel="j1"]');
  const now = await overview(t);
  t.eq([now.switches.send, now.jobs.find(j => j.id === 'j1').state], [true, 'cancelled'], 'jobs may be sent, and one is cancelled');
});

page('devices: made identical to another', D, async t => {
  await t.press('[data-identical-ask="p-laptop"]');
  const s = flat(await t.text('[data-summary="p-laptop"]'));
  t.has(s, /4 replaced, 2 added, 1 deleted/, 'first what would change');
  t.has(await t.text('[data-lost]'), 'The bell', 'what would be lost');
  t.has(s, 'Transcribe the interview', 'which jobs would end');
  t.has(s, 'is not changed', 'and that the other stays as it is');
  await t.press('[data-identical-go="p-laptop"]');
  t.has(await t.text('[data-identical]'), 'now identical', 'then it is done');
  t.eq(await t.count('[data-identical] a[download]'), 1, 'and what was lost can be had as a file');
});

page('devices: this folder was copied from another computer', D, async t => {
  t.has(await t.text('[data-copied]'), 'made on oldbox', 'the page says so, and from which');
  t.ok(await no(t, '[data-new-identity-confirm]'), 'nothing is asked before a button is pressed');
  await t.press('[data-new-identity]');
  const c = flat(await t.text('[data-new-identity-confirm]'));
  t.eq(['a new install id and a new key', 'The list of partners is emptied', 'They are not told anything'].filter(w => !c.includes(w)), [], 'what a new identity means');
  await t.press('[data-new-identity-cancel]');
  t.eq([await no(t, '[data-new-identity-confirm]'), (await state(t)).this.install === t.notes.id], [true, true], 'Cancel leaves it');
  await t.press('[data-same-computer]');
  t.eq([await no(t, '[data-copied]'), (await state(t)).this.copied], [true, null], 'it is the same computer: not asked again');
  const gone = await t.post(API + 'remove', {id: 'p-phone'});
  t.eq([gone.removed, gone.told], [true, false], 'a device that only calls is removed without being told');
  t.has(gone.why, 'it learns it at its next call', 'and when it learns it');
  await t.press('[data-remove-too="p-desk"]');
  t.has(await t.text('[data-say]'), 'desk was removed here too', 'one that removed this computer is removed here');
  t.eq(await t.count(row('p-desk')), 0, 'and off the list');
  await t.press('[data-new-identity]'); await t.press('[data-new-identity-go]');
  t.has(await t.text('[data-say]'), /its own identity now.*the 1 partner was taken off the list/, 'a new identity');
  const now = await state(t);
  t.eq([/^[0-9a-f]{32}$/.test(now.this.install) && now.this.install !== t.notes.id, now.partners], [true, []], 'another number, and nobody paired');
  t.has(await t.text('[data-partners]'), 'Nothing is paired yet', 'as the page says');
});

page('devices: Network’s door for them', D, async t => {
  await t.post('/settings/api/network', {paired: false});
  await t.reload();
  t.has(flat(await t.text('[data-door-shut]')), 'Sync from your partners is paused', 'and the page says that sync waits');
  t.eq([await t.shown('[data-door-shut]'), await t.count('[data-door-shut] a[href="/settings/network/"]')], [true, 1], 'and where it is opened');
  await t.open('/settings/network/');
  const its = await t.see(() => { const e = document.querySelector('[data-door="paired"]'); return [e.checked, e.closest('label.door').textContent, document.querySelectorAll('label.door:has([data-door])').length]; });
  t.eq([its[0], its[2]], [false, 3], 'three doors, this one shut');
  t.has(flat(its[1]), /Paired computers.*never a browser/, 'who comes in by it');
  await t.press('[data-door="paired"]'); await t.press('[data-save]');
  t.has(await t.text('[data-doing]'), /^Saved/, 'opened there');
  await t.open('/settings/devices/');
  t.eq([(await state(t)).door, await no(t, '[data-door-shut]')], [true, true], 'and the page says no more of it');
});

page('devices: on a small screen', {...D, form: 'mobile'}, async t => {
  t.ok(await t.sideways() <= 1, 'the page fits', await t.sideways());
  await t.press('[data-copied-new]');
  t.ok(await t.sideways() <= 1, 'the question of a new identity fits');
  for (const s of ['[data-settled-drop="s1"]', '[data-new-identity-go]', '[data-new-identity-cancel]', '[data-same-computer]', '[data-remove-too="p-desk"]']) t.ok(await whole(t, s), 'whole on the screen: ' + s);
  await t.open('/settings/network/');
  t.ok(await t.sideways() <= 1 && await whole(t, 'label.door:has([data-door="paired"])'), 'and so does its door on Network');
});

for (const form of ['desk', 'narrow'])
  page(`devices: before a document is deleted, ${form}`, {...D, open: '/studio/'}, async t => {
    if (form === 'narrow') await t.resize(390, 800);
    await t.press('.card-del');
    t.eq([await t.text(box('delete', 'everywhere')), await t.text(box('delete', 'here'))].map(flat).map(s => s.slice(0, 28)), ['Delete on every device', 'Remove from this device only'], `${form}: everywhere, or here only`);
    t.eq([await t.see(s => document.querySelector(s).disabled, box('delete', 'here')), await focus(t)], [true, 'cancel'], `${form}: here only cannot be while nobody else has it; Enter would cancel`);
    t.has(await t.text(note('delete', 'here')), 'Not possible here: ', `${form}: and it says why`);
    t.has(await t.text(note('delete', 'everywhere')), 'It goes to the trash here. On the other devices it is deleted at the next sync, and kept there for a day.', `${form}: what "every device" does`);
    const d = await t.box('[data-sync-delete] [role=dialog]'), b = {}, n = {};
    for (const v of ['everywhere', 'here', 'cancel']) b[v] = await t.box(box('delete', v));
    for (const v of ['everywhere', 'here']) n[v] = await t.box(note('delete', v));
    t.eq(['everywhere', 'here'].filter(v => !(n[v].top >= b[v].bottom - 1 && n[v].top - b[v].bottom < 12 && Math.abs(n[v].left - b[v].left) < 2)), [], `${form}: each explained right under it`);
    if (form === 'narrow') t.eq([Object.keys(b).filter(v => b[v].left < 0 || b[v].right > b[v].W || b[v].h < 44 || b[v].w < d.w - 40), await t.sideways() <= 1], [[], true], 'narrow: the buttons are as wide as the box, and it fits');
    await t.key('Enter');
    t.eq([await t.count('[data-sync-delete]'), (await t.post(API + 'unit', {unit: t.notes.unit})).unit, await t.count('.card-del')], [0, t.notes.unit, 1], `${form}: Enter closes it, and nothing is deleted`);
  });

page('devices: a document changed on another computer, its page', {...D, open: false}, async t => {
  await t.open('/studio/doc/' + t.notes.doc);
  t.has(await t.text('[data-sync-ood]'), 'Out of date', 'its PDF is of an older version');
  t.eq([await t.text('[data-sync-ood] button[data-sync-rebuild]'), await t.count('[data-sync-banner]')], ['Build again', 0], 'to be built again; nothing is asked');
});

page('devices: a document changed on another computer, its editor', {...D, open: false}, async t => {
  await t.open(`/studio/doc/${t.notes.doc}/edit`);
  const at = '[data-sync-other] [role=dialog] ';
  t.has(flat(await t.text(at + 'p')), /^A newer version of this document is on laptop: changed there (today|yesterday) \d\d:\d\d\.$/, 'where, and when');
  t.eq([await t.text(at + 'p b'), flat(await t.text(box('other', 'take'))), flat(await t.text(box('other', 'keep'))), await focus(t)], ['laptop', 'Take laptop’s version', 'Keep editing this one', 'keep'], 'take it, or keep this one, which Enter does');
  t.has(await t.text(note('other', 'take')), 'this computer’s is kept for a day', 'this one is not lost');
  await t.press(box('other', 'look'));
  t.has(await t.text('[data-sync-other] [data-box-diff]'), /\n-The bell rang twice\.\n\+The bell rang once\.\n/, 'what is different');
  t.eq([await t.text('[data-sync-other] [data-box-diff] .del'), await t.count('[data-sync-other]'), await editing(t, t.notes.unit)], ['-The bell rang twice.\n', 1, 0], 'marked, the question still there, nothing held yet');
  await t.press(box('other', 'keep'));
  t.eq([await editing(t, t.notes.unit), await t.see(() => document.getElementById('src').readOnly)], [1, false], 'kept: it can be written, and no sync writes it meanwhile');
  await t.see(() => { dispatchEvent(new PageTransitionEvent('pagehide')); }); await t.settle();    // (what is sent from a page that has gone never reaches the stage)
  t.eq(await editing(t, t.notes.unit), 0, 'and it is let go of when the page is left');
});

page('devices: a sync writes the document one opens', {...D, refusals: [/lease-open/], open: false}, async t => {
  await t.later('a sync begins to write the document');
  await t.open(`/studio/doc/${t.notes.doc}/edit`);
  await t.press(box('other', 'keep'));
  t.has(await t.text('[data-sync-busy]'), 'Sync is writing this', 'the page says so');
  t.eq(await t.see(() => document.getElementById('src').readOnly), true, 'and nothing can be typed');
  await t.later('the document is written'); await t.move(5000);
  t.eq([await t.count('[data-sync-busy]'), await t.see(() => document.getElementById('src').readOnly), await editing(t, t.notes.unit)], [0, false, 1], 'written, it opens by itself');
});

page('devices: the editor’s question in the dark', {...D, form: 'mobile', dark: true, open: false, storage: {parseh_theme: 'dark'}}, async t => {
  await t.open(`/studio/doc/${t.notes.doc}/edit`);
  const [ground, words] = await t.see(() => {
    const rgb = c => (/(\d+)\D+(\d+)\D+(\d+)/.exec(c) || []).slice(1).map(Number), lum = c => { const v = rgb(c).map(x => (x /= 255) <= .03928 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]; };
    const b = document.querySelector('[data-sync-other] [role=dialog]'), g = getComputedStyle(b).backgroundColor;
    return [lum(g), [...b.querySelectorAll('p, small, button')].map(e => { const own = getComputedStyle(e).backgroundColor, [x, y] = [lum(getComputedStyle(e).color), lum(/rgba\(.*, 0\)|transparent/.test(own) ? g : own)]; return [e.textContent.trim().slice(0, 30), (Math.max(x, y) + .05) / (Math.min(x, y) + .05)]; })];
  });
  t.ok(ground < 0.2, 'on a dark ground', ground);
  t.all(words, ([, r]) => r >= 4.5, 'every word of it can be read');
});

page('devices: a deck’s options hold the deck', {...D, open: false}, async t => {
  const unit = 'deck:' + t.notes.deck;
  await t.open(`/exercises/deck/${t.notes.deck}/`);
  await t.press('#btn-options');
  t.eq([await editing(t, unit), await t.count('.dk-options-modal')], [1, 1], 'while they are open no sync writes it');
  await t.key('Escape');
  t.eq([await editing(t, unit), await t.count('.dk-options-modal')], [0, 0], 'closed, it is let go of');
});

page('devices: how the other pages name them', {...D, open: '/settings/'}, async t => {
  const door = await t.text('a.door[href="/settings/devices/"]');
  t.has(door, /computers and devices/i, 'the door of Settings');
  await t.open('/settings/devices/');
  const strip = await t.attr('a.sdoor[href="/settings/devices/"]', 'title') || await t.text('a.sdoor[href="/settings/devices/"]');
  t.lacks(door + strip, /question/i, 'no word of questions');
  await t.open('/settings/reading-help/');
  const band = await t.text('main');
  t.has(band, /Another device that has been let in/, 'Reading help says "another device"');
  t.lacks(band, /phone/i, 'and not "a phone"');
});

page('devices: on a device', {scene: 'sync/devices, on a device', form: 'phone', open: true}, async t => {
  const card = '#as-devices [data-settled-card] ';
  t.eq([await t.text(card + 'h3'), await t.count(card + 'li[data-settled]'), await t.text(card + '[data-settled-all]')], ['Settled by sync · 7', 5, 'Show all 7'], 'the first five of seven');
  t.eq(await t.text(card + line('s1') + ' .as-settled-line'), 'The bell was changed here and on laptop. The change on laptop is newer, so it replaced this device’s, which is kept for a day.', 'the same words, of this device');
  t.eq([await t.see(s => getComputedStyle(document.querySelector(s)).fontWeight, card + line('s1') + ' .as-settled-line'), await t.count(card + line('s2') + ' [data-settled-put-back]')], ['400', 0], 'a plain sentence; nothing to put back of what came back');
  t.has(flat(await t.text(card + line('s1') + ' [data-settled-at]')), /^(today|yesterday) \d\d:\d\d$/, 'and when');
  t.ok(await t.sideways() <= 1, 'it fits');
  await t.press(card + '[data-settled-all]');
  t.eq(await t.count(card + 'li[data-settled]'), 7, 'all seven');
  await t.press(card + '[data-settled-put-back="k2"]');
  await t.press(card + '[data-settled-drop="s3"]');
  const now = await overview(t);
  t.eq([now.kept.some(k => k.id === 'k2'), now.settled.some(e => e.id === 's3')], [false, false], 'one put back, one dismissed');
  await t.see(u => { ParsehSync.askDelete({unit: u}, {title: 'The bell'}); }, t.notes.unit); await t.settle();
  t.eq([await focus(t), (await t.box(box('delete', 'everywhere'))).w >= (await t.box('[data-sync-delete] [role=dialog]')).w - 40], ['cancel', true], 'the box before a deletion, its buttons as wide as it');
  await t.press(box('delete', 'cancel'));
  await t.see(u => { ParsehSync.otherVersion({unit: u}); }, t.notes.unit); await t.settle();
  t.has(await t.text(note('other', 'take')), 'this device’s is kept for a day (Settings → Your computers can put it back)', 'the editor’s question says where to put it back');
});

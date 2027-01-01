// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS DOOR'S FILES (a0.8.11, lib/wordskeep.js): the card "Backup and export" wherever it stands, a file chosen and what is
   said of it before anything changes, the two ways of putting a backup back, somebody's export taken in, and the page where an
   export is chosen.  What goes in and what is refused: tests/smart/fn/words-backup.py, words-export.py. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';
import { faint, theme } from '../../lib/words_read.mjs';

const at = (scene, form = 'desk', o = {}) => ({scene: 'words-keep/' + scene, form, open: true, ...o});
const CARD = '[data-wk]', SHEET = '.wk-sheet', EX = '[data-wk-export]';
const text = (t, sel) => t.see(s => { const e = document.querySelector(s); return e ? e.innerText.replace(/\s+/g, ' ').trim() : null; }, sel);
const choose = async (t, button, note) => {
  if (t.app) { t.app.files.push({name: note + '.zip', type: 'application/zip', data: t.notes[note]}); await t.press(button); }
  else { t.page.once('filechooser', c => c.setFiles({name: note + '.zip', mimeType: 'application/zip', buffer: Buffer.from(t.notes[note], 'base64')})); await t.press(button); }
  await t.settle(); await t.move(100);
};
// what the browser was told to download: the addresses of Parseh's files it asked for
const downloads = t => t.asked.filter(a => a.method === 'GET' && /^\/words\/api\/(backup|export-file)/.test(a.path)).map(a => a.path);
const kept = t => t.later('what is kept');
const done = async t => { await t.press(SHEET + ' [data-wk-done]'); await t.settle(); };
/* in the three themes: every word of `sel` reads, nothing is wider than the page, and a finger finds each button */
const looks = async (t, sel, n, finger) => {
  for (const th of ['light', 'sepia', 'dark']) { await theme(t, th); t.eq([await faint(t, sel), await t.sideways()], [[], 0], `${n}, ${th}: it reads, and nothing is wider than the page`); }
  await theme(t, 'light');
  if (finger) t.eq(await t.see(s => [...document.querySelectorAll(s)].flatMap(r => [...r.querySelectorAll('button, a.wk-btn, summary, label.wk-tick')]).filter(e => e.getClientRects().length).map(e => [e.textContent.trim().slice(0, 30), Math.round(e.getBoundingClientRect().height), Math.round(e.getBoundingClientRect().width)]).filter(([, h, w]) => h < 44 || w < 44), sel), [], n + ': each is a finger high');
};
/* the sheet stands inside the screen, and its last button is reached */
const inside = async (t, n) => {
  t.ok(await t.see(s => { const r = document.querySelector(s).getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight + 1 && r.left >= 0 && r.right <= innerWidth + 1; }, SHEET), n + ': the sheet is inside the screen', await t.box(SHEET));
  t.ok(await t.see(s => { const e = [...document.querySelectorAll(s + ' .wk-acts button')].pop(); e.scrollIntoView({block: 'nearest'}); const r = e.getBoundingClientRect(), x = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e.contains(x); }, SHEET), n + ': and its last button can be pressed');
};

page('keep: a backup taken on a computer', at('the door'), async t => {
  t.has(await text(t, CARD), 'Never backed up', 'the card says none was ever taken');
  await looks(t, CARD, 'the card');
  await t.press('[data-wk-backup]'); await t.move(3000);
  t.eq(downloads(t).map(p => p.split('?')[0]), ['/words/api/backup'], 'one press downloads the file, once');
  t.has(await text(t, CARD), 'Last backup: today', 'and the card says when');
});

for (const form of ['phone', 'phone-sideways', 'tablet']) page(`keep: a backup saved in the app, ${form}`, at('app/the door', form), async t => {
  await looks(t, CARD, 'the card', true);
  await t.press('[data-wk-backup]'); await t.move(3000);
  t.eq(t.app.calls.filter(c => c.method === 'saveUrl').map(c => c.args[0]), ['/words/api/backup'], 'the app takes the file itself from the server, by its address');
  t.ok(/^parseh-words-backup-.*\.zip$/.test((t.app.saved[0] || {}).name) && t.app.saved[0].bytes > 500, 'and has it', t.app.saved);
  t.has(await text(t, CARD + ' .wk-said'), /^Saved as .*parseh-words-backup/, 'which is said');
});

for (const [form, app] of [['desk', ''], ['phone', 'app/'], ['phone-sideways', 'app/'], ['mobile', '']]) page(`keep: what is missing added, ${form}`, at(app + "another's door", form), async t => {
  await t.later('a set made here');
  await choose(t, '[data-wk-put]', 'backup');
  const b = await text(t, SHEET + ' .wk-body'), add = await text(t, '[data-wk-add]'), back = await text(t, '[data-wk-put-back]');
  t.ok(/Italian · English/.test(b) && /Persian · English/.test(b) && /studied/.test(b) && /Here now: 1 set/.test(b), 'it says what is in it and what is here', b);
  t.ok(/Nothing that is here changes/.test(add) && /2 sentences|3 sentences/.test(add), 'the first way says what comes in', add);
  t.ok(/Put back as it was on \d+ \w+ \d{4}/.test(back) && /saved first/.test(back), 'the second says the day, and what becomes of what is here', back);
  t.eq((await kept(t)).pairs, {'it-en': [0, ['Only here'], 0]}, 'and nothing has changed yet');
  await inside(t, 'the choice'); await looks(t, SHEET, 'the choice', !!app);
  await t.press('[data-wk-add]');
  t.has(await text(t, SHEET), 'Nothing else changed', 'done, it says so');
  const k = await kept(t);
  t.eq([k.pairs['fa-en'], k.pairs['it-en'][1], k.pairs['it-en'][2], k.before], [[3, ['Animals'], 1], ['Animals', 'Only here'], 2, 0], 'what was missing is here beside what was');
  await done(t);
  t.eq(await t.count(SHEET), 0, 'the sheet closes');
  t.has(await t.see(() => document.querySelector('#wd-root').innerText), /studied|due|known/i, 'and the door shows the words that came');
  await choose(t, '[data-wk-put]', 'backup');
  t.eq(await t.see(() => document.querySelector('[data-wk-add]').disabled), true, 'a second time there is nothing to add');
});

for (const [form, app] of [['desk', ''], ['tablet-sideways', 'app/']]) page(`keep: put back as it was, and back again, ${form}`, at(app + "another's door", form), async t => {
  await t.later('a set made here');
  await choose(t, '[data-wk-put]', 'backup');
  await t.press('[data-wk-put-back]');
  let k = await kept(t);
  t.eq([k.pairs['it-en'][1], k.before], [['Animals'], 1], 'the door is the backup’s, and what was here is saved');
  t.has(await text(t, SHEET), 'What was here before a backup was put back', 'where it is, is said');
  await done(t);
  await t.see(() => document.querySelector('.wk-saved').closest('details').open = true);
  await t.press('[data-wk-saved-put]');
  await t.press('[data-wk-put-back]');
  k = await kept(t);
  t.eq([k.pairs, k.before], [{'it-en': [0, ['Only here'], 0]}, 2], 'and that copy is put back the same way');
});

for (const form of ['phone', 'phone-sideways']) page(`keep: what putting back replaces is said first, ${form}`, at('app/a paired computer', form), async t => {
  await t.later('one word answered since');
  await choose(t, '[data-wk-put]', 'backup');
  const b = await text(t, '[data-wk-put-back]'), p = await text(t, '[data-wk-partners]');
  t.ok(/The \d+ words studied here are replaced by the \d+ in the backup\./.test(b) && /1 goes back to how well you knew it then/.test(b), 'how many words learned here, how many in it, and what returns to an earlier day', b);
  t.has(b, /saved first, in this card’s list\. Study desk follows at the next sync\./, 'that it is saved, and that the paired computer follows');
  t.has(p, 'Study desk has newer learning of 1 word that has not come here yet: it stays as learned there', 'and what was learned there since');
  t.eq(await t.see(() => document.querySelector('[data-wk-put-back]').disabled), false, 'known, it can be pressed');
  await inside(t, 'the choice'); await looks(t, SHEET, 'the choice', true);
});
page('keep: a paired computer that does not answer', at('app/a paired computer', 'phone', {faults: true}), async t => {
  await t.later('one word answered since');
  const h = t.holdAnswer(/GET \/words\/api\/file-partners/, {lose: 'before'});
  await choose(t, '[data-wk-put]', 'backup');
  h.open = false;
  t.has(await text(t, '[data-wk-partners]'), /Study desk cannot be asked now: a word answered there and not synced yet keeps that answer/, 'its silence is said');
  t.eq(await t.see(() => document.querySelector('[data-wk-put-back]').disabled), false, 'and never stops the person');
});

page('keep: files that cannot be used', at("another's door", 'desk', {refusals: [/file-look/]}), async t => {
  for (const [note, says] of [['damaged', /damaged/], ['newer', /newer Parseh/]]) {
    await choose(t, '[data-wk-put]', note);
    const s = await text(t, SHEET);
    t.ok(says.test(s) && /Nothing was changed here/.test(s), note + ': refused in words', s);
    await t.key('Escape');
    t.eq([await t.count(SHEET), (await kept(t)).pairs], [0, {}], note + ': nothing is touched, and Escape closes it');
  }
  await choose(t, '[data-wk-put]', 'export');
  t.has(await text(t, SHEET), 'This file is somebody’s export, not a backup', 'an export chosen with the other button is known for what it is');
  await t.press('[data-wk-cancel]');
  await choose(t, '[data-wk-take]', 'backup');
  t.has(await text(t, SHEET), 'This file is a backup, not an export', 'and so is a backup');
});

for (const [form, app] of [['desk', ''], ['phone', 'app/']]) page(`keep: a file here that cannot be read, ${form}`, at(app + 'the door', form), async t => {
  await t.later('one word answered since'); await t.later('a file here that cannot be read');
  await choose(t, '[data-wk-put]', 'backup');
  t.has(await text(t, SHEET + ' .wk-body'), 'Parseh cannot read “it-en/schedule/rotto.json” here. Nothing of it is lost: it stays on this computer, in no backup.', 'it is named before anything is pressed');
  await inside(t, 'the choice'); await looks(t, SHEET, 'the choice', !!app);
  await t.press('[data-wk-put-back]');
  t.has(await text(t, SHEET), 'Parseh could not read “it-en/schedule/rotto.json”, kept on this computer as it was', 'and when it is done');
  await done(t);
  await t.press('[data-wk-backup]'); await t.settle(); await t.move(3000); await t.settle(); await t.move(3000); await t.settle();
  t.has(await text(t, CARD), 'Not in the last backup: 1 thing', 'a backup taken now says it is not in it');
});

for (const [form, app] of [['desk', ''], ['phone-sideways', 'app/']]) page(`keep: a file that cannot go back, ${form}`, at(app + 'the door', form, {refusals: [/file-do/]}), async t => {
  await t.later('one word answered since'); await t.later('a set made here');
  await choose(t, '[data-wk-put]', 'backup');
  const was = await t.later('the folder refuses');
  await t.press('[data-wk-put-back]');
  const s = await text(t, SHEET);
  t.ok(/The backup was not put in/.test(s) && /words\/it-en\/schedule\/[\w%]+\.json/.test(s) && !/Nothing was changed/.test(s), 'it was not put in, and the file that is not as it was is named', s);
  await inside(t, 'the refusal'); await looks(t, SHEET, 'the refusal', !!app);
  await t.press('[data-wk-cancel]'); await t.settle();
  t.has(await text(t, CARD), /A backup that did not go in left “it-en\/schedule\/[\w%]+\.json” not as it was/, 'the card says it from then on');
  await looks(t, CARD, 'the card', !!app);
  t.eq(await t.later('the next start'), was, 'the next start puts it back');
  await t.open('/words/?all');
  t.lacks(await text(t, CARD), 'did not go in', 'and the card says nothing more');
});

for (const [form, app] of [['desk', ''], ['phone', 'app/']]) page(`keep: somebody's export taken in, ${form}`, at(app + "another's door", form), async t => {
  await choose(t, '[data-wk-take]', 'export');
  const s = await text(t, SHEET);
  t.ok(/For Italian glossed in English/.test(s) && /To be added: 2 sentences, 1 set, \d+ words and 1 corrected meaning/.test(s), 'it says of which language it is and what comes in', s);
  await inside(t, 'the export'); await looks(t, SHEET, 'the export', !!app);
  await t.press('[data-wk-take-in]');
  t.has(await text(t, SHEET), 'Added to Italian · English', 'done, it says so');
  t.eq((await kept(t)).pairs, {'it-en': [0, ['Animals', 'Words from others'], 2]}, 'its things are here, and no word is said to be studied');
  await done(t);
  t.eq(await t.see(() => location.pathname), '/words/it-en/', 'then the page of that language');
  await t.open('/words/it-en/sentences');
  t.has(await text(t, '[data-ws-row] [data-ws-of]'), 'From another person’s export', 'and the sentence says whose it is');
});

page('keep: taken in with the computer gone', at("another's door", 'desk', {faults: true}), async t => {
  await choose(t, '[data-wk-take]', 'export');
  const h = t.holdAnswer(/POST \/words\/api\/file-do/, {lose: 'before'});
  await t.press('[data-wk-take-in]');
  h.open = false;
  t.has(await text(t, SHEET), /cannot be reached/, 'an answer that never comes is said');
  t.eq(await t.see(() => [...document.querySelectorAll('.wk-sheet button')].some(b => !b.disabled)), true, 'and the sheet can be closed');
});

page('keep: the card on a language’s page', at('a pair'), async t => {
  await t.press('[data-wk-export-open]');
  t.eq(await t.see(() => location.pathname), '/words/it-en/export', 'its export is this language’s');
});
page('keep: a language’s page with nothing of one’s own', at("another's pair"), async t => {
  t.eq(await t.see(() => [document.querySelector('[data-wk-export-open]').disabled, document.querySelector('[data-wk-put]').disabled]), [true, false], 'nothing to export, and a backup can be put back');
});

for (const [form, app] of [['desk', ''], ['phone', 'app/'], ['phone-sideways', 'app/'], ['mobile', '']]) for (const fa of [false, true]) page(`keep: what goes in an export, ${form}${fa ? ', Persian' : ''}`, at(app + 'the export' + (fa ? ', Persian' : ''), form), async t => {
  t.has(await text(t, EX + ' .wk-bar'), fa ? /In the file: 1 sentence, 1 set, 1 word and 1 corrected meaning/ : /In the file: 2 sentences, 1 set, \d+ words and 1 corrected meaning/, 'all is ticked at first, and counted');
  t.eq(await t.see(() => { const e = document.querySelector('.wk-src'); return [getComputedStyle(e).direction, e.lang]; }), fa ? ['rtl', 'fa'] : ['ltr', 'it'], 'a sentence is written its own way');
  await looks(t, EX, 'the page', !!app);
  t.has(await text(t, EX), fa ? /سگ dog hound/ : /banca bench pew/, 'a corrected meaning is shown beside what the pack says');
  await t.press('[data-wk-all="words"]'); await t.press('[data-wk-item="sets"]'); await t.press('[data-wk-item="meanings"]');
  t.has(await text(t, EX + ' .wk-bar'), fa ? /In the file: 1 sentence\./ : /In the file: 2 sentences\./, 'what is unticked is not counted');
  await t.press('[data-wk-save]'); await t.settle();
  if (app) t.ok(new RegExp('^parseh-words-' + (fa ? 'fa' : 'it') + '-en-\\d{8}\\.zip$').test(t.app.saved[0].name), 'the file is saved, named by its language and the day', t.app.saved);
  else t.eq([downloads(t).length, await t.see(async p => { const r = await fetch(p), b = new Uint8Array(await r.arrayBuffer()); return [r.headers.get('content-disposition').includes('parseh-words-'), String.fromCharCode(b[0], b[1])]; }, downloads(t)[0])], [1, [true, 'PK']], 'the file is downloaded, and it is a zip');
  await t.press('[data-wk-all="sentences"]');
  t.ok(await t.see(() => document.querySelector('[data-wk-save]').disabled) && /Nothing is ticked/.test(await text(t, EX + ' .wk-bar')), 'with nothing ticked there is nothing to save');
});
page('keep: an export shared from the app', at('app/the export', 'phone'), async t => {
  await t.press('[data-wk-share]'); await t.settle();
  t.eq(t.app.calls.filter(c => c.method === 'share').length, 1, 'it goes to the share sheet');
  t.has(await text(t, EX + ' .wk-said'), 'Handed to the share sheet', 'which is said');
});

for (const [name, form] of [['settings', 'desk'], ['app/app settings', 'phone'], ['app/app settings', 'phone-sideways']]) page(`keep: the same card in ${name}, ${form}`, at(name, form), async t => {
  await looks(t, CARD, 'the card', form !== 'desk');
  await choose(t, '[data-wk-put]', 'backup');
  await t.press('[data-wk-put-back]');
  await done(t);
  t.eq((await kept(t)).pairs['fa-en'], [3, ['Animals'], 1], 'a backup is put back from there');
  t.has(await text(t, CARD), 'About', 'and the card is drawn again where it stands');
});

page('keep: a device let in', at('let in', 'mobile'), async t => {
  await choose(t, '[data-wk-put]', 'backup');
  await t.press('[data-wk-add]');
  t.eq((await kept(t)).pairs['fa-en'], [3, ['Animals'], 1], 'it may put its words back: nothing in the file is a program, and what was here stays');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* A MACHINE'S READING, AND WHOSE IT IS (docs/glossing.md; lib/translators.py, lib/mt.js): what the computer says translates, the
   line in the reader and in the Words door, the credit it carries, that none of it is kept, a translator that fails and the
   next that makes the line, none here, one of an older Parseh.  A pack's own readings: page/words-solo.mjs. */
import { page } from '../stage.mjs';
import { contrast, theme } from './dictionary-kit.mjs';
import { current } from '../../lib/words_answer.mjs';
/* global setHover, dictSwitch, DICT, dictBtn, MT, ParsehMT, ParsehWords */

const at = (who, more = {}) => ({scene: 'glosses-machine/' + who, ...more, refusals: [/timings\.json/, /synonyms\.en\.json/, ...more.refusals || []]});
const LINE = 'THE FIXED LINE OF THE MADE-UP TRANSLATOR', NAME = 'The made-up translator of the tests', OWN = "THE MADE-UP TRANSLATOR'S OWN LINE ON ITS RELIABILITY.";
const MOZ = 'Mozilla’s translation models', MOZ_LINE = 'Often wrong: a small model made it, and no person checked it.', MOZ_CARD = 'A machine’s reading is often wrong: it is a small model’s guess, and no person checked it.';
const GO = '[data-wd-machine-go]', L = '[data-wd-machine-line]', CARD = '[data-wd-machine-card]', SAID = '[data-wd-mach-said]', SHEET = '.wd-sheet', S = '#study-stage ', PAIR = '/words/it-en/';
const which = async (t, a, b) => (await t.get(`/mt/api/which?from=${a}&to=${b}`)).translator;
const heard = (t, a = 'it', b = 'en') => t.see(([a, b]) => ParsehMT.has(a, b).then(d => !!d), [a, b]);
const card = async t => { if (!await t.see(s => document.querySelector(s).open, CARD)) await t.press(CARD + ' summary'); return (await t.text(CARD)).replace(/\s+/g, ' '); };
const size = async t => { const p = await t.post('/lookup/api/plan', {kind: 'model', key: 'it-en'}); if (!(p.download > 30e6 && p.measured)) throw Error('no size: ' + JSON.stringify(p)); return Math.round(p.download / 1e6) + ' MB'; };
const translated = t => t.wrote(/mt\/api\/translate$/).map(a => a.body);

/* the button pressed, the line read, and the sheet of where things are from -> what the sheet says of it */
async function read(t, is, who) {
  const r = await current(t);
  t.eq(await t.text(GO), 'Show a machine’s reading', is + 'the button says what it does');
  await t.press(GO);
  t.eq(translated(t).at(-1), {provider: 'fixedline', from: 'it', to: 'en', texts: [r.machine.text]}, is + 'the sentence itself is what is asked, from the language learned into the reader\'s');
  t.eq([await t.count(GO), await t.text(L + ' bdi'), await t.text(L + ' .wd-machine-tag'), await t.text(L + ' [data-wd-machine-warn]'), await t.text(L + ' [data-wd-machine-by]')],
    [0, LINE, 'A machine’s reading', OWN, `Made by ${NAME}.`], is + 'its line in the button\'s place, marked as a machine\'s, with what the translator says of itself and its name');
  const line = await t.box(L), over = await t.box(S + (r.form === 1 ? '.ex-fill-typed, #study-stage .ex-fill' : '.ex-prompt'));
  t.ok(line.top >= over.bottom - 1, is + 'under the sentence', [line, over]);
  await t.press('#btn-origin');
  const c = await t.text('[data-wd-machine-credit]');
  t.eq([[NAME, 'CC0 (a test fixture)', 'kept nowhere', OWN, who].filter(x => !c.includes(x)), /often wrong|small model/i.test(c), /\([a-z]{2}-[a-z]{2}\b[^)]*\)/.test(c)], [[], false, false], is + 'the sheet of where things are from names it, its licence and its own word, and nobody else\'s');
  return r;
}
const nowhere = async (t, is, holds) => {
  const k = await t.later('what is kept');
  t.eq([k.holds, k.book.filter(s => !s.startsWith('Il cane dorme.'))], [[], []], is + 'no file holds the machine\'s reading');
  t.eq(Object.entries(holds).filter(([f, w]) => !(k.text[f] || '').includes(w)).map(x => x[0]), [], is + 'and those of what was done are there, and were read');
};

page('machine: who translates, asked of the computer', at('made-up', {refusals: [/mt\/api\/translate$/, /adapter\/fixedline\.js$/]}), async t => {
  await t.open(t.notes.reader);
  const w = await which(t, 'it', 'en');
  t.eq([w.provider, w.name, w.runs, w.source], ['fixedline', NAME, 'server', NAME], 'Italian into English: the one there is, which runs on the computer');
  t.eq([await which(t, 'fa', 'en'), await which(t, 'fa', 'it'), await which(t, 'it', 'it')], [null, null, null], 'a pair with none, a direction with none, a language into itself: nobody');
  t.eq((await t.post('/mt/api/translate', {provider: 'fixedline', from: 'it', to: 'en', texts: ['Il cane dorme.', 'Ciao.']})).texts, [LINE, LINE], 'it answers a line for each line');
  const got = await t.see(async () => { const ask = async (p, o) => { const r = await fetch(p, o); return [r.status, await r.text()]; };
    return [await ask('/mt/api/translate', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({provider: 'mozilla', from: 'it', to: 'en', texts: ['x']})}), await ask('/mt/api/adapter/mozilla.js'), await ask('/mt/api/adapter/fixedline.js')]; });
  t.eq([got[0][0], got[1][0], /ParsehMT\.engine\(/.test(got[1][1]), got[2][0]], [400, 200, true, 404], 'one that runs in the page is not run on the computer and brings its program; one that runs on the computer has none to bring');
  t.eq(await t.see(() => ParsehMT.reading('it', 'en', 'Il forno è caldo.').then(r => [r.text, r.by.provider, r.by.name])), [LINE, 'fixedline', NAME], 'a page asks for a reading, and gets it with who made it');
});
page('machine: the line in the reader', at('made-up'), async t => {
  await t.open(t.notes.reader); await reader(t);
  t.eq([await t.text('#cloud .dmt .mtout'), await t.text('#cloud .dmt .dsrc')], [LINE, NAME], 'a phrase nobody glossed: its sentence as the translator reads it, under its name');
});
async function reader(t) {
  await t.see(() => { setHover(true); dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle();
  await t.over('.p1 [data-c="0"]');
  if (!await t.shown('#cloud')) throw Error('the panel is not open');
}
page('machine: the pair\'s page says who translates', at('made-up'), async t => {
  await t.open(PAIR);
  t.eq(await t.attr(SAID, 'data-mach'), 'here', 'one is here');
  const c = await card(t), how = (await t.text('[data-wd-mach-how]')).replace(/\s+/g, ' ');
  t.eq([NAME, 'CC0 (a test fixture)', OWN].filter(x => !c.includes(x)), [], 'its name, its licence, and what it says of itself');
  t.ok(how.startsWith('A practice pack’s machine readings are made when the pack is assembled, by the translator of the computer that assembles it, and kept in the pack.')
    && /reads a sentence on this computer when you ask for it, and keeps that reading nowhere\./.test(how) && how.includes('After you answer, it can also translate any sentence of the exercise, a person’s translation included: “Translate it on this computer”'), 'how readings are made: with the pack, or at a press and kept nowhere; and the help after an answer', how);
  t.eq(await t.attr('[data-wd-pack-machine]', 'data-wd-pack-machine'), 'none', 'this pack has none');
  const o = await t.see(() => [...document.querySelectorAll('.wd-settings [data-setting="lowest_source"] option')].map(o => o.textContent));
  t.eq([o[0], o.filter(x => /machine|translator/i.test(x))], ['Only sentences a person translated directly', []], 'which sentences may be used: a machine\'s reading is none of them');
});

page('machine: a sentence nobody translated, read', at('made-up, type 1'), async t => {
  await t.open(t.notes.study);
  const r = await current(t);
  t.eq([r.unit, r.form, r.machine && r.machine.when], ['forno', 1, 'now'], 'a word asked in a sentence nobody translated: its reading can be asked for at once');
  const h = t.holdAnswer(/mt\/api\/translate/);
  await t.press(GO, {settle: false});
  t.eq([await t.text(GO), await t.attr(GO, 'aria-busy'), await t.see(s => document.querySelector(s).disabled, GO), await t.count(L)], ['Reading it…', 'true', true, 0], 'while it works the button says so and is not pressed twice');
  await h.go(); await t.settle();
  t.eq(await t.text(L + ' bdi'), LINE, 'then the line is there');
  await t.reload();
  t.eq([(await current(t)).unit, await t.count(GO), await t.count(L)], ['forno', 1, 0], 'the page opened again: it is asked for again');
  const lost = t.holdAnswer(/mt\/api\/translate/, {lose: 'before'});
  await t.press(GO, {settle: false});
  for (let i = 0; i < 40 && !lost.seen; i++) await t.move(100);
  await lost.go(); await t.settle(); await t.move(6000);
  t.has(await t.text('[data-wd-machine-failed]'), /^The machine’s reading could not be made: .+/, 'no answer: it says so under the button, and still does after six seconds');
  t.eq([await t.shown('[data-wd-machine-failed]'), await t.text(GO), await t.see(s => document.querySelector(s).disabled, GO)], [true, 'Show a machine’s reading', false], 'and the button may be pressed again');
  await read(t, 'pressed again: ', 'this computer');
  t.eq(await t.count('[data-wd-machine-failed]'), 0, 'read: what was said of the failure is gone');
  const sheet = await t.text(SHEET);
  t.eq([/Tatoeba #700[12]/.test(sheet), /CC BY 2\.0 FR/.test(sheet)], [true, true], 'beside the sentence\'s own source');
  await t.press(SHEET + ' [data-keep]'); await t.press('[data-keep-go]');
  const kept = t.wrote(/words\/api\/keep$/).map(a => JSON.stringify(a.body));
  t.eq([kept.length, kept[0].length > 50, /FIXED LINE|machine/i.test(kept[0])], [1, true, false], '"Keep this one" sends the exercise and nothing of the reading');
  if (await t.count(SHEET)) await t.key('Escape');
  const a = (await current(t)).answer;
  await t.press(S + '.ex-blank');
  await t.see(([s, a]) => { [...document.querySelectorAll(s)].find(e => e.textContent.trim() === a).setAttribute('data-right', ''); }, [S + '.ex-cloud .ex-cloud-pick', a]);
  await t.press('[data-right]'); await t.press('#btn-check');
  const said = t.wrote(/words\/api\/answer$/).map(a => [/FIXED LINE/.test(JSON.stringify(a.body))]);
  t.eq(said, [[false]], 'answered after its reading: the answer is written without it');
  await nowhere(t, 'answered: ', {'words/it-en/schedule/': r.sentence, 'exercises/': 'forno', 'config/sync/log.sqlite': 'wordprog:it-en/forno'});
  await t.press('#btn-origin'); await t.press(SHEET + ' [data-bad]');
  t.eq(t.wrote(/words\/api\/block$/).length, 1, 'and called bad after its reading');
  await nowhere(t, 'called bad: ', {'words/it-en/blocked': r.sentence, 'config/sync/log.sqlite': 'wordblock:it-en'});
});
for (const dark of [false, true])
  page('machine: its line can be read, ' + (dark ? 'dark' : 'light'), at('made-up, type 1', {dark}), async t => {
    await t.open(t.notes.study); await theme(t, dark ? 'dark' : 'light'); await t.reload();
    await t.press(GO);
    const faint = []; for (const s of ['.wd-machine-tag', '[data-wd-machine-by]', '[data-wd-machine-warn]']) { const k = await contrast(t, `${L} ${s}`); if (!(k >= 4.5)) faint.push([s, k]); }
    t.eq(faint, [], 'its mark, its name and its warning');
    const g = await t.see(s => { const e = document.querySelector(s), c = getComputedStyle(e); return [c.display, e.getBoundingClientRect().height / parseFloat(c.fontSize)]; }, L + ' .wd-machine-tag');
    t.ok(g[0] === 'inline-block' && g[1] >= 1.3, 'the mark\'s box holds its letters', g);
  });
page('machine: a word asked by its meaning', at('made-up, type 5'), async t => {
  await t.open(t.notes.study);
  const r = await current(t);
  t.eq([r.unit, r.form, r.machine && r.machine.when, await heard(t), await t.count(GO)], ['forno', 5, 'after', true, 0], 'the reading would give it away: none is offered before the answer, though a translator is here');
  await t.press(S + '.ex-option:not([data-correct="1"])'); await t.press('#btn-check');
  await read(t, 'answered: ', 'this computer');
  await t.key('Escape');
  await t.press('#btn-next');
  const said = t.wrote(/words\/api\/answer$/).map(a => [a.body.unit || a.body.key, /"wrong"/.test(JSON.stringify(a.body)), /FIXED LINE/.test(JSON.stringify(a.body))]);
  t.eq(said, [['forno', true, false]], 'the answer goes when one moves on, after the reading and without it');
  await nowhere(t, '', {'words/it-en/schedule/': r.sentence, 'config/sync/log.sqlite': 'wordprog:it-en/forno'});
});
page('machine: sentences a person translated', at('made-up'), async t => {
  await t.open('/words/it-en/study');
  let n = 0;
  for (let i = 0; i < 12 && n < 3; i++) {
    const r = await current(t); if (!r) break;
    if (!/^solo:/.test(r.sentence || '')) { await heard(t); t.eq([r.machine, await t.count(GO)], [null, 0], `exercise ${i + 1}: no machine's reading`); n++; }
    await t.press('#btn-skip');
  }
  t.eq(n, 3, 'three of them were looked at');
});
page('machine: on a device, the pair\'s page', at('made-up, on a device', {form: 'phone'}), async t => {
  await t.open(PAIR);
  t.eq([await t.attr(SAID, 'data-mach'), await t.see(s => document.querySelector(s).open, CARD)], ['here', false], 'one is here, its card folded');
  t.has(await card(t), /on this device when you ask/, 'opened, it says that a reading is made on this device');
  t.eq(await t.sideways(), 0, 'nothing sideways');
});
page('machine: on a device, a sentence nobody translated', at('made-up, type 1, on a device', {form: 'phone'}), async t => {
  await t.open(t.notes.study);
  const b = await t.box(GO);
  t.ok(b.h >= 47, 'the button is a finger high', b);
  await read(t, '', 'this device');
  t.eq(await t.sideways(), 0, 'nothing sideways');
});

for (const who of ['two', 'preferred']) {
  page(`machine: ${who === 'two' ? 'two of them' : 'two, one preferred'}, on the pair's page`, at(who), async t => {
    const [on, off, say] = who === 'two' ? [MOZ, NAME, MOZ_CARD] : [NAME, MOZ, OWN];
    await t.open(PAIR);
    t.eq((await which(t, 'it', 'en')).provider, who === 'two' ? 'mozilla' : 'fixedline', 'the computer names the ' + (who === 'two' ? 'first' : 'preferred') + ' one');
    const c = await card(t);
    t.eq([await t.attr(SAID, 'data-mach'), c.includes(on), c.includes(off), await t.text(CARD + ' [data-wd-machine-warn]')], ['here', true, false, say], 'and so does the page, with that one\'s own word on itself');
  });
}
page('machine: the preferred one makes the line', at('preferred, type 1'), async t => {
  await t.open(t.notes.study);
  await read(t, '', 'this computer');
  const c = await t.text('[data-wd-machine-credit]');
  t.eq([c.includes(MOZ), c.includes(MOZ_LINE)], [false, false], 'the other is not named');
  t.eq(t.asked.filter(a => /adapter\/mozilla/.test(a.path)).length, 0, 'nor is its program asked for');
});
page('machine: the first fails, the next makes the line', at('two, type 1', {refusals: [/mt\/engine/, /mt\/it-en/, /not an engine|import|worker/i]}), async t => {
  await t.open(t.notes.study);
  const r = await current(t);
  await t.press(GO);
  for (let i = 0; i < 100 && !await t.count(L); i++) await t.move(500);
  t.eq([await t.text(L + ' bdi'), await t.text(L + ' [data-wd-machine-warn]'), await t.text(L + ' [data-wd-machine-by]')], [LINE, OWN, `Made by ${NAME}.`], 'its line, its word on itself and its name');
  const f = await t.later('what the log was told');
  t.eq([f.length, f[0] && f[0].slice(0, 3), JSON.stringify(f).includes(r.machine.text)], [1, ['mozilla', 'it', 'en'], false], 'the failure is told to the computer\'s log, without the sentence');
});

page('machine: none here, in the reader', at('none'), async t => {
  await t.open(t.notes.reader); await reader(t);
  t.eq([await which(t, 'it', 'en'), await t.see(() => MT.ready), await t.count('#cloud .dmt')], [null, false, 0], 'no line, and no place for one');
});
page('machine: none here, in the Words door', at('none, type 1'), async t => {
  await t.open(t.notes.study);
  const r = await current(t);
  t.eq([r.unit, !!r.machine, await heard(t), await t.count(GO)], ['forno', true, false, 0], 'a sentence nobody translated: no button');
  await t.open(PAIR);
  t.eq(await t.attr(SAID, 'data-mach'), 'none', 'the pair\'s page says so');
  await card(t);
  await offered(t);
});
async function offered(t) {
  const mb = await size(t);
  t.eq(await t.text('[data-wd-mach-get]'), `Get the translation model · ${mb}…`, 'and offers one, with its size');
  await t.press('[data-wd-mach-get]');
  t.eq([await t.text(SHEET + ' [data-dl]'), await t.count(SHEET + ' [data-room]')], [mb, 1], 'its sheet says the size first, and the room left');
  await t.key('Escape');
}
page('machine: one of an older Parseh', at('old, type 1'), async t => {
  await t.open(t.notes.study);
  t.eq([await t.count(GO), await t.text(GO)], [1, 'Show a machine’s reading'], 'it is found where it always was: the button is offered');
  const w = await which(t, 'it', 'en');
  t.eq([w.provider, w.runs, w.files, w.script, w.model], ['mozilla', 'page', {model: '/mt/it-en/', engine: '/mt/engine/'}, '/mt/api/adapter/mozilla.js', 'it-en 1.0'], 'at the addresses it has always had');
  t.eq([w.reliability, w.reliability_card, w.reliability_credit], [MOZ_LINE, MOZ_CARD, MOZ_LINE], 'with what it says of itself');
  await gone(t);
  await t.open(t.notes.study);
  t.eq([(await current(t)).unit, await heard(t), await t.count(GO)], ['forno', false, 0], 'and on the exercise the button is gone');
});
page('machine: one of an older Parseh, on a device', at('old, on a device', {form: 'phone'}), async t => { await gone(t); t.eq(await t.sideways(), 0, 'nothing sideways'); });
async function gone(t) {
  await t.open(PAIR);
  const c = await card(t);
  t.eq([await t.attr(SAID, 'data-mach'), /\(\d+\s[KM]B\)/.test(await t.text(SAID)), await t.text(CARD + ' [data-wd-machine-warn]')], ['here', true, MOZ_CARD], 'the pair\'s page: here, its size, and its word on itself'); void c;
  await t.press('[data-wd-mach-drop]'); await t.press('[data-wd-mach-drop-go]');
  t.eq([await t.attr(SAID, 'data-mach'), await t.later('the room')], ['none', ['engine']], 'removed: its files are gone, the program that runs it stays');
  if (!await t.shown('[data-wd-mach-get]')) await card(t);
  await offered(t);
}

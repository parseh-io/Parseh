// SPDX-License-Identifier: GPL-3.0-or-later
/* A GLOSS DELETED, AND A STRETCH OF A BOOK GLOSSED WITH A CHATBOT, by the reader's own hands (lib/tex2html.py): the phrase's
   sheet, the stretch's sheet and its outline, the prompt off the clipboard, the answer put in its box, and what is then on the
   page and in the .tex.  What an answer may write is tests/test_glossregion.py's; scenes/glosses-stretch.py has the books. */
import { OPTS, SENTINEL, clip, copied, rowTest, setClip } from './glosses-kit.mjs';
/* global SRC SUBS FOLDED chN chOpen rgShown rgPicker */

const GLOSS = ['kana', 'tr', 'voc', 'en'], ROW = n => `.pass.p2 .row[data-c="${n}"]`;
const GLOSSES = {scene: 'glosses-stretch', refusals: [...OPTS.refusals, /__edit\/chunk$/]};
const dataOf = p => { const b = p.slice(p.lastIndexOf('```json\n') + 8); return JSON.parse(b.slice(0, b.indexOf('\n```'))); };
const fence = d => '```json\n' + JSON.stringify(d, null, 2) + '\n```\n';
const disk = async (t, k) => (await t.later('the books on disk'))[k];
const all = d => d.sentences.flatMap(s => s.chunks);
const under = (t, n) => t.see(s => { const g = document.querySelector(s + ' .gl'); return g && g.textContent.replace(/\s+/g, ' ').trim(); }, ROW(n));
const everyGloss = t => t.see(() => Object.fromEntries([...document.querySelectorAll('.pass.p2 .row[data-c]')].map(r => [r.dataset.c, (r.querySelector('.gl') || {textContent: ''}).textContent.replace(/\s+/g, ' ').trim()])));
const boxes = t => t.see(() => Object.fromEntries(['kana', 'tr', 'voc', 'en'].map(f => [f, document.getElementById('ch' + f).value])));
const open = async (t, k) => { await t.open(t.notes.books[k]); await t.see(() => { window.__stay = 1; }); };
const stayed = async (t, is) => t.eq(await t.see(() => window.__stay), 1, is + 'the page was not loaded again');
async function phrase(t, n) {
  if (t.size.mouse) { await t.page.mouse.move(1, 1); await t.over(ROW(n)); } else await t.press(ROW(n));
  await t.press('#chpen');
  if (!await t.see(n => chOpen && chN === n, n)) throw Error(`the sheet of phrase ${n} is not open`);
}
const remove = async (t, is) => { await t.press('#chdel'); t.has(await t.text('#chstat'), /^gloss deleted/, is + 'the gloss is deleted'); };
async function onTop(t, sel, what) {
  const r = await t.see(s => { const e = document.querySelector(s), r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 12)); return {l: r.left, t: r.top, r: r.right, W: innerWidth, hit: !!h && e.contains(h)}; }, sel);
  t.ok(r.l >= 0 && r.t >= 0 && r.r <= r.W + .5 && r.r - r.l > 10 && r.hit, what + ' is in the window, on top', r);
}
const picked = t => t.see(() => { const p = rgPicker && rgPicker.get(); return p ? [p.lo, p.hi] : null; });
/* a sentence of the outline, its chapter opened all the way, pressed (with Shift: the stretch to it) */
async function sentence(t, ch, label, shift) {
  for (let k = 0; k < 60; k++) {
    if (!await t.see(ch => { document.querySelectorAll('[data-twist]').forEach(e => e.removeAttribute('data-twist')); const c = document.querySelectorAll('#rgbox .oltree > li.ol-ch')[ch], shut = [c, ...c.querySelectorAll('li')].find(e => e.getAttribute('aria-expanded') === 'false'); if (shut) shut.querySelector(':scope > .olr > .oltw').setAttribute('data-twist', ''); return !!shut; }, ch)) break;
    await t.press('[data-twist]');
  }
  const n = await t.see(([ch, label]) => { document.querySelectorAll('[data-this]').forEach(e => e.removeAttribute('data-this')); const c = document.querySelectorAll('#rgbox .oltree > li.ol-ch')[ch], l = [...c.querySelectorAll('li.ol-s')].filter(e => e.querySelector(':scope > .olr > .olk').textContent === label); if (l[0]) l[0].querySelector(':scope > .olr > .olk').setAttribute('data-this', ''); return l.length; }, [ch, label]);
  if (n !== 1) throw Error(`the outline has sentence ${label} ${n} times`);
  if (shift) await t.page.keyboard.down('Shift');
  await t.press('[data-this]');
  if (shift) await t.page.keyboard.up('Shift');
}
/* "copy the prompt" where there is nothing to ask for */
async function nothing(t, is) {
  await setClip(t); await t.press('#rgcopy');
  t.eq(await clip(t), SENTINEL, is + 'nothing is copied');
  return t.text('#rgsum');
}
async function fill(t, answer) { if (answer) await t.fill('#rgans', fence(answer)); await t.press('#rgfill'); return t.text('#rgreport'); }
const listed = (t, head) => t.see(h => { const d = [...document.querySelectorAll('#rgreport details')].find(x => x.querySelector('summary').textContent.startsWith(h)); return d ? [...d.querySelectorAll('li')].map(l => l.textContent) : []; }, head);
const answered = (d, how) => { const a = structuredClone(d); for (const c of all(a)) { const todo = c.todo; delete c.todo; how(c, todo); } return a; };
const giving = r => (c, todo) => { if (todo) for (const f of GLOSS) if (r[f]) c[f] = r[f]; };

for (const [k, name, gloss, g, n, words] of [['fa', 'Persian', 'English', 'en', 1], ['ja', 'Japanese', 'English', 'en', 6, true], ['it', 'Italian', 'English', 'en', 1], ['zh', 'Chinese', 'Italian', 'it', 4]]) {
  rowTest(`stretch, a ${name} book: a gloss deleted, and put back`, GLOSSES, async t => {
    await open(t, k);
    const was = await disk(t, k), r = was.chunks[0][n], shown = await under(t, n), is = name + ': ';
    t.has(shown, r.en, is + '(its gloss is under the phrase)');
    if (words) t.eq([r.macro, r.words.includes('柴刈り(しばかり)')], ['chrw', true], is + '(the phrase has a word line)');
    await phrase(t, n);
    const buttons = () => t.see(() => { const d = document.querySelector('#chdel'), u = document.querySelector('#chundo'); return [d.textContent, !d.hidden, d.disabled, u.textContent, !u.hidden]; });
    t.eq(await buttons(), ['delete gloss', true, false, 'undo delete', false], is + 'its sheet offers "delete gloss", and no undo yet');
    await remove(t, is);
    t.eq([await boxes(t), await buttons(), await under(t, n)], [{kana: '', tr: '', voc: '', en: ''}, ['delete gloss', true, true, 'undo delete', true], ''], is + 'its boxes are empty, nothing is under the phrase, and the delete can be undone');
    t.eq((await disk(t, k)).text, [t.notes.gone[`${k} ${n}`], ...was.text.slice(1)], is + `the .tex has the same \\${r.macro}, its gloss empty, and nothing else moved`);
    await t.press('#chundo');
    t.has(await t.text('#chstat'), /^the deleted gloss is written back/, is + 'undone, it says so');
    t.eq((await disk(t, k)).text, was.text, is + 'the .tex is what it was, to the byte');
    t.eq([await under(t, n), await buttons(), await boxes(t)], [shown, ['delete gloss', true, false, 'undo delete', false], {kana: r.kana, tr: r.tr, voc: r.voc, en: r.en}], is + 'the gloss is under the phrase and in the boxes, and can be deleted again');
    await stayed(t, is);
  });
  rowTest(`stretch, a ${name} book: the prompt and the answer`, GLOSSES, async t => {
    await open(t, k);
    const was = await disk(t, k), recs = was.chunks[0], r = recs[n], glosses = await everyGloss(t), is = name + ': ';
    await phrase(t, n); await remove(t, is);
    const [s, label] = await t.see(sel => { const i = +document.querySelector(sel).closest('.sub').dataset.s; return [i, String(SUBS[i][5])]; }, ROW(n));
    await t.press('#chrgn');
    t.eq([await t.see(() => [rgShown, chOpen]), await picked(t)], [[true, false], [s, s]], is + '"gloss around here" opens the stretch\'s sheet on the phrase\'s own sentence');
    await onTop(t, '#rgbox', is + 'the stretch\'s sheet');
    await t.see(sel => { document.querySelector(sel).__mine = 1; }, ROW(n));
    const prompt = await copied(t, '#rgbox'), data = dataOf(prompt), inside = recs.filter(x => x.label === r.label), j = inside.findIndex(x => x.index === n), sent = data.sentences[0].chunks;
    t.has(await t.text('#rgsum'), '1 to gloss', is + 'the sheet says that one is to be glossed');
    t.has(prompt, new RegExp(`^Parseh prompt · [^\\n]+\\n\\n# Gloss part of an? ${name} book, in ${gloss}, for Parseh`), is + 'the prompt is for this language and this gloss');
    t.has(prompt, `- language: ${name} (\`${k}\`)`, is + 'it names the language'); t.has(prompt, `- gloss language: **${gloss}** (\`${g}\`)`, is + 'and the language of the gloss');
    t.eq([data.sentences.map(x => x.at), sent.map(c => c.fa)], [['ch1:' + r.label], inside.map(x => x.fa)], is + 'it has the sentence, divided as the book divides it');
    t.eq(sent[j], {fa: r.fa, ...(words ? {words: r.words} : {}), todo: true}, is + 'the phrase with no gloss is to be done' + (words ? ', with its word line' : ''));
    t.eq(sent.filter((_c, i) => i !== j).map(c => [c.todo, ...GLOSS.map(f => c[f] || '')]), inside.filter((_c, i) => i !== j).map(c => [undefined, ...GLOSS.map(f => c[f] || '')]), is + 'the others go with their gloss, as it is written');
    let rep = await fill(t, answered(data, giving(r)));
    t.has(rep, 'filled 1 · completed 0 · replaced 0', is + 'the answer fills it'); t.lacks(rep, 'nothing was written', is + 'and it is written');
    t.eq(await t.count('#rgreport details'), 0, is + 'nothing is kept, dropped or left unanswered');
    t.eq((await disk(t, k)).text, was.text, is + 'the .tex is what it was before, to the byte');
    t.eq([await everyGloss(t), await t.see(([sel, n]) => [document.querySelector(sel).__mine, SRC[n].slice(2, 6)], [ROW(n), n])], [glosses, [1, [r.kana, r.tr, r.voc, r.en]]], is + 'the page shows it again, in the same place, and has it for its sheets');
    await t.press('#rgclose');
    t.eq(await t.see(() => [rgShown, document.querySelector('#rgbox').hidden]), [false, true], is + 'the sheet shuts');

    /* two sentences, from the button at the top, and an answer that writes over everything */
    await phrase(t, n);
    t.eq(await t.shown('#chundo'), true, is + 'the phrase\'s sheet still offers to undo its delete');
    await remove(t, is); await t.press('#chcancel'); await t.press('#rgn');
    await onTop(t, '#rgbox', is + 'the stretch\'s sheet, from the top of the page');
    t.eq(await picked(t), [s, s], is + 'it opens on what was picked when it was shut');
    await sentence(t, 0, label, false); await sentence(t, 0, await t.see(s => String(SUBS[s + 1][5]), s), true);
    t.eq(await picked(t), [s, s + 1], is + 'a press and a press with Shift pick the two sentences');
    t.has(await t.text('#rgbox .olsay'), '2 subparagraphs', is + 'and the outline says two');
    const next = recs.find(y => y.index > inside.at(-1).index).label, two = recs.filter(x => [r.label, next].includes(x.label));
    const both = dataOf(await copied(t, '#rgbox')), flat = all(both), others = flat.filter(c => !c.todo).length;
    t.eq([both.sentences.map(x => x.at), flat.map(c => c.fa), flat.filter(c => c.todo).map(c => c.fa)], [['ch1:' + r.label, 'ch1:' + next], two.map(x => x.fa), [r.fa]], is + 'the prompt has the two, and one phrase to do');
    t.has(await t.text('#rgsum'), `${two.length} chunks, 1 to gloss, ${others} glossed sent as context`, is + 'the sheet counts them');
    rep = await fill(t, answered(both, (c, todo) => { if (todo) giving(r)(c, true); else Object.assign(c, {en: 'REWRITTEN ' + (c.en || ''), tr: 'rewritten', voc: ''}, words ? {kana: 'かきかえ'} : {}); }));
    t.has(rep, 'filled 1 · completed 0 · replaced 0', is + 'an answer that rewrites everything fills the one that was to do');
    const kept = await listed(t, 'kept');
    t.eq([kept.length, kept.filter(x => !/already glossed/.test(x))], [others, []], is + 'every other is said to be kept, and why');
    t.eq([(await disk(t, k)).text, await everyGloss(t)], [was.text, glosses], is + 'nothing that was glossed moved, in the .tex or on the page');
    await t.key('Escape');
    t.eq(await t.see(() => rgShown), false, is + 'Escape shuts the sheet');
    await stayed(t, is);
  });
}

rowTest('stretch: a text changed, its paragraph let free', GLOSSES, async t => {
  await open(t, 'it');
  const n = 3, r = (await disk(t, 'it')).chunks[0][n], NEW = 'un legno di gran lusso,';
  t.eq(r.fa, 'un legno di lusso,', '(the phrase as the source has it)');
  await phrase(t, n);
  await t.fill('#chfa', NEW); await t.press('#chsave');
  t.eq([await t.attr('#chstat', 'class'), (await disk(t, 'it')).chunks[0][n].fa], ['bad', r.fa], 'another text is refused while the paragraph must be the source\'s, and nothing is written');
  await t.press('#chrgn');
  t.has(await t.text('#chstat'), 'not saved yet', '"gloss around here" over boxes nobody saved says so');
  t.eq(await t.see(() => [chOpen, rgShown, document.querySelector('#chfa').value]), [true, false, NEW], 'and leaves the sheet and its boxes as they are');
  await t.press('#chfree'); await t.press('#chsave');
  t.has(await t.text('#chstat'), /^saved fa/, 'ticked "need not reproduce the source", it is saved');
  const now = await disk(t, 'it');
  t.eq([now.free.includes('1:1'), now.chunks[0][n].fa, now.source['ch1_p00.txt'].includes(r.fa)], [true, NEW, true], 'the paragraph is free, the text is in the .tex, the source is as it was');
  await remove(t, ''); await t.press('#chrgn');
  const prompt = await copied(t, '#rgbox'), data = dataOf(prompt);
  t.eq([data.sentences.map(x => x.at), all(data).filter(c => c.todo).map(c => c.fa)], [['ch1:1.2'], [NEW]], 'the prompt has the text as it is now');
  t.lacks(prompt, r.fa, 'and nowhere the source\'s');
  t.has(await fill(t, answered(data, (c, todo) => todo && Object.assign(c, {tr: 'un lénnyo di gran lusso', voc: r.voc, en: 'a very fine wood,'}))), 'filled 1 · completed 0 · replaced 0', 'an answer to it lands');
  const of = async () => { const c = (await disk(t, 'it')).chunks[0][n]; return [c.fa, c.tr, c.voc, c.en]; };
  t.eq(await of(), [NEW, 'un lénnyo di gran lusso', r.voc, 'a very fine wood,'], 'beside the new text');
  t.has(await under(t, n), 'a very fine wood,', 'and the page shows it');
  await t.press('#rgclose'); await phrase(t, n);
  t.eq([await boxes(t), await t.shown('#chundo')], [{kana: '', tr: 'un lénnyo di gran lusso', voc: r.voc, en: 'a very fine wood,'}, true], 'its sheet has the chatbot\'s gloss, and still "undo delete"');
  await t.press('#chundo');
  t.eq(await of(), [NEW, r.tr, r.voc, r.en], 'which writes back the gloss that was deleted, on the new text');
  t.has(await under(t, n), r.en, 'and the page shows that');
  await stayed(t, '');
});

rowTest('stretch: a phrase half glossed by hand', GLOSSES, async t => {
  await open(t, 'fa');
  const n = 2, was = await disk(t, 'fa'), r = was.chunks[0][n];
  t.eq([r.voc, !!r.tr, !!r.en], ['', true, true], '(a phrase with no vocabulary)');
  await phrase(t, n); await remove(t, '');
  await t.fill('#chen', r.en); await t.press('#chsave');
  t.has(await t.text('#chstat'), /^saved en/, 'one box filled by hand is saved');
  const half = (await disk(t, 'fa')).chunks[0][n];
  t.eq([half.tr, half.voc, half.en], ['', '', r.en], 'half a gloss, in the .tex');
  await t.press('#chrgn');
  t.has(await nothing(t, 'a phrase with any gloss is left as it is: '), 'nothing was copied', 'and the sheet says so');
  await t.press('#rgperfield');
  const data = dataOf(await copied(t, '#rgbox'));
  t.eq(all(data).filter(c => c.todo).map(c => [c.fa, c.todo, c.en]), [[r.fa, ['tr', 'voc'], r.en]], '"also fill the empty boxes": it is asked for its empty boxes, with the meaning it has');
  t.has(await t.text('#rgsum'), '1 to gloss', 'and is counted');
  const rep = await fill(t, answered(data, (c, todo) => todo && Object.assign(c, {tr: r.tr, voc: '', en: 'CHANGED BY THE CHATBOT'})));
  t.has(rep, 'filled 0 · completed 1 · replaced 0', 'the answer completes it');
  t.has(rep, /already glossed[^]*changed `en`/, 'and the meaning it changed is said to be kept');
  t.eq((await disk(t, 'fa')).text, was.text, 'the .tex is what it was before all this, to the byte');
  t.has(await under(t, n), r.tr, 'the page shows it'); t.lacks(await under(t, n), 'CHANGED', 'with the meaning somebody wrote');
  await stayed(t, '');
});

rowTest('stretch: across a paragraph folded away, glossed again', GLOSSES, async t => {
  await open(t, 'en');
  const was = await disk(t, 'en'), [c1, c2] = was.chunks;
  t.eq(await t.see(() => FOLDED), [['1:2', '1:2']], '(a paragraph is folded away)');
  await t.press('#rgn');
  await onTop(t, '#rgbox', 'the stretch\'s sheet');
  t.eq(await t.see(() => ['#rgcopy', '#rgfill'].map(s => document.querySelector(s).disabled)), [true, true], 'nothing picked: neither copy nor fill can be pressed');
  await sentence(t, 0, '2.1', false); await sentence(t, 0, '2.2', true);
  const no = await nothing(t, 'a stretch that is all folded away: ');
  t.has(no, 'only paragraphs folded away in the reader', 'and the sheet says why'); t.has(await t.attr('#rgsum', 'class'), 'bad', 'as something refused');
  await sentence(t, 0, '1.1', false); await sentence(t, 1, '1.1', true);
  t.eq(await t.see(p => p.map(i => [SUBS[i][5], SUBS[i][2]]), await picked(t)), [['1.1', 0], ['1.1', 1]], 'a stretch from one chapter to the next is picked');
  t.ok(await t.count('#rgbox .oltag.olfold'), 'the outline marks what is folded away inside it');
  const done = await nothing(t, 'all of it glossed: ');
  t.has(done, 'nothing was copied', 'the sheet says so'); t.has(done, 'tick re-gloss', 'and what can be done');
  await t.press('#rgregloss');
  const prompt = await copied(t, '#rgbox'), data = dataOf(prompt), flat = all(data), inside = [...c1.filter(x => ['1.1', '1.2'].includes(x.label)), ...c2.filter(x => x.label === '1.1')], N = flat.length;
  t.eq(data.sentences.map(x => x.at), ['ch1:1.1', 'ch1:1.2', 'ch2:1.1'], 'the prompt has the sentences on both sides of the fold, and none inside it');
  t.eq(flat, inside.map(x => ({fa: x.fa, todo: true})), 'every phrase is to be done, and no gloss is sent');
  t.eq(c1.filter(x => x.para === 2 && prompt.includes(JSON.stringify(x.fa))).map(x => x.fa), [], 'nothing of the folded paragraph is in it');
  t.has(await t.text('#rgsum'), '1 folded paragraph left out', 'the sheet says that one was left out'); t.has(prompt, '1 paragraph inside it is folded away', 'and so does the prompt');
  const answer = answered(data, c => { c.en = 'NEW ' + c.fa.toUpperCase(); });
  answer.sentences.push({at: 'ch1:2.1', chunks: c1.filter(x => x.label === '2.1').map(x => ({fa: x.fa, en: 'FOLDED ' + x.fa}))});
  const same = async what => t.eq((await disk(t, 'en')).text, was.text, what + ': nothing is written');
  await t.press('#rgregloss');                                       // the box as it is when the answer is filled decides
  t.has(await fill(t, answer), 'filled 0 · completed 0 · replaced 0 — nothing was written', 'unticked before the answer is filled: nothing is replaced');
  t.eq((await listed(t, 'kept')).length, N, 'and all are said to be kept'); await same('unticked');
  await t.press('#rgregloss');
  const button = () => t.see(() => { const b = document.querySelector('#rgfill'); return [b.textContent, b.classList.contains('armed')]; }), ARMED = [`replace ${N} glosses — press again`, true], PLAIN = ['fill from the answer', false];
  let rep = await fill(t);
  t.eq(await button(), ARMED, 'ticked: the first press asks for another'); t.has(rep, `${N} existing glosses will be replaced`, 'says how many it would replace'); t.has(rep, 'nothing has been written yet', 'and that nothing is written'); await same('pressed once');
  await t.move(2000);
  t.eq(await button(), ARMED, 'two seconds later it still waits');
  await t.move(2500);
  t.eq(await button(), PLAIN, 'left alone more than four seconds, it is as it was');
  await fill(t); t.eq(await button(), ARMED, 'pressed again, it asks again');
  await t.see(() => { const a = document.querySelector('#rgans'); a.focus(); a.setSelectionRange(a.value.length, a.value.length); }); await t.type('', ' ');
  t.eq(await button(), PLAIN, 'the answer changed: it is as it was'); await same('the answer changed');
  await fill(t); t.eq(await button(), ARMED, 'and once more');
  rep = await fill(t);
  t.has(rep, `filled 0 · completed 0 · replaced ${N}`, 'the second press replaces them');
  const dropped = await listed(t, 'dropped');
  t.ok(dropped.length, 'the folded sentence the answer names is dropped'); t.eq(dropped.filter(x => !/ch1:2\.1/.test(x)), [], 'and it alone');
  const now = await disk(t, 'en'), f = x => [x.macro, x.col, x.fa, x.kana, x.tr, x.voc, x.en, x.words, x.label], NEW = inside.map(x => 'NEW ' + x.fa.toUpperCase());
  t.eq([...now.chunks[0].filter(x => ['1.1', '1.2'].includes(x.label)), ...now.chunks[1].filter(x => x.label === '1.1')].map(x => [x.fa, x.tr, x.voc, x.en]), inside.map((x, i) => [x.fa, '', '', NEW[i]]), 'every phrase of the stretch has its new gloss, in both chapters');
  t.eq([now.chunks[0].filter(x => x.para === 2).map(f), now.chunks[1].filter(x => x.label !== '1.1').map(f), now.text[2]], [c1.filter(x => x.para === 2).map(f), c2.filter(x => x.label !== '1.1').map(f), was.text[2]], 'the folded paragraph and all the rest are as they were');
  t.eq(await t.see(ns => ns.map(n => document.querySelector(`.pass.p2 .row[data-c="${n}"] .gl .en`).textContent), [...c1.filter(x => ['1.1', '1.2'].includes(x.label)).map(x => x.index), ...c2.filter(x => x.label === '1.1').map(x => c1.length + x.index)]), NEW, 'and the page shows every one');
  await stayed(t, '');
});

rowTest('stretch: the computer\'s pages on a small screen, by touch', {...GLOSSES, form: 'mobile', storage: {...OPTS.storage, parseh_mode: 'browser'}}, async t => {
  await open(t, 'ja');
  const n = 11, was = await disk(t, 'ja'), r = was.chunks[0][n], seen = async (sel, what) => { await t.bring(sel); await onTop(t, sel, what); };
  await phrase(t, n);
  await seen('#chdel', '"delete gloss"'); await remove(t, '');
  t.eq((await disk(t, 'ja')).text[0], t.notes.gone['ja 11'], 'the gloss is gone from the .tex, and nothing else');
  await t.press('#chrgn');
  await onTop(t, '#rgbox', 'the stretch\'s sheet');
  t.eq([await t.sideways(), await t.see(() => { const b = document.querySelector('#rgbox'); return b.scrollWidth - b.clientWidth; })], [0, 0], 'nothing is wider than the screen');
  await seen('#rgcopy', '"copy the prompt"');
  const data = dataOf(await copied(t, '#rgbox'));
  t.eq(all(data).filter(c => c.todo).length, 1, 'the prompt has the phrase to do');
  await t.fill('#rgans', fence(answered(data, giving(r)))); await seen('#rgfill', '"fill from the answer"');
  t.has(await fill(t), 'filled 1 · completed 0 · replaced 0', 'its answer lands');
  t.eq((await disk(t, 'ja')).text, was.text, 'the .tex is what it was, to the byte'); t.has(await under(t, n), r.en, 'and the page shows it');
  await stayed(t, '');
});

rowTest('stretch: a phrase as a draft leaves it', GLOSSES, async t => {
  await open(t, 'zh');
  const n = 12, r = (await disk(t, 'zh')).chunks[0][n], seed = () => t.attr(ROW(n), 'data-seed');
  t.eq([r.macro, r.tr, r.voc, r.en, r.words, await seed()], ['chw', 'kàn shū,', '', '', '看(kàn) 书(shū) ，', 'kàn shū,'], 'a word line and the reading proposed from it, which the page knows for a proposal');
  await phrase(t, n);
  t.eq(await t.see(() => { const d = document.querySelector('#chdel'); return [d.hidden, d.disabled, document.querySelector('#chtr').value]; }), [false, true, 'kàn shū,'], 'there is no gloss to delete: a proposal is nobody\'s');
  await t.press('#chrgn');
  const prompt = await copied(t, '#rgbox'), data = dataOf(prompt);
  t.eq(all(data).filter(c => c.todo), [{fa: '看书，', words: r.words, tr: 'kàn shū,', todo: true}], 'the prompt asks for it, with its words and the reading proposed');
  t.has(await t.text('#rgsum'), '1 to gloss', 'counted'); t.has(prompt, /may already carry a `tr` the software\s+read off its words/, 'and says that the reading is a proposal');
  t.has(await fill(t, answered(data, (c, todo) => { if (todo) c.en = 'legge,'; })), 'filled 1 · completed 0 · replaced 0', 'the answer lands');
  const now = (await disk(t, 'zh')).chunks[0][n];
  t.eq([now.macro, now.tr, now.voc, now.en, now.words, await seed()], ['chw', 'kàn shū,', '', 'legge,', r.words, null], 'its words and its reading are kept, and the reading is no proposal any more');
  await t.press('#rgclose'); await phrase(t, n);
  t.eq(await t.see(() => document.querySelector('#chdel').disabled), false, 'now it has a gloss that can be deleted');
  await stayed(t, '');
});

rowTest('stretch: a browser that will not take the prompt', GLOSSES, async t => {
  await open(t, 'zh'); await phrase(t, 8); await remove(t, ''); await t.press('#chrgn'); await setClip(t);
  await t.see(() => { const real = navigator.clipboard.writeText; window.refuse = true; navigator.clipboard.writeText = x => window.refuse ? Promise.reject(new DOMException('denied', 'NotAllowedError')) : real(x); document.execCommand = () => false; });
  await t.press('#rgcopy');
  t.eq(await clip(t), SENTINEL, 'nothing is copied'); t.has(await t.text('#rgcopysay'), 'would not put it on the clipboard', 'the sheet says so');
  const held = await t.see(() => { const x = document.querySelector('#rgout'); return [!document.querySelector('#rgoutrow').hidden, document.activeElement === x && x.selectionStart === 0 && x.selectionEnd === x.value.length, x.value]; });
  t.eq([held[0], held[1], all(dataOf(held[2])).filter(c => c.todo).length], [true, true, 1], 'the prompt is there, selected, to copy by hand');
  await t.see(() => { window.refuse = false; });
  t.eq([await copied(t, '#rgbox'), await t.see(() => document.querySelector('#rgoutrow').hidden)], [held[2], true], 'pressed again, that same prompt is copied, and the box goes');
});

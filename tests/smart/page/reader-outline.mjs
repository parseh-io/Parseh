// SPDX-License-Identifier: GPL-3.0-or-later
// A BOOK AS AN OUTLINE: its chapters and sections named, what is folded away, the contents, and the one control that picks a stretch of it.
import { page } from '../stage.mjs';
import { handing, NO_SOUND } from '../scenes/reader-hands.mjs';

const at = (book, form = 'desk') => ({scene: 'reader/' + book, form, open: true, refusals: NO_SOUND});
const rows = (t, sel) => t.see(s => [...document.querySelectorAll(s + ' li[role="treeitem"]')].filter(li => li.offsetParent).map(li => (li.querySelector('.olk').textContent + ' ' + li.querySelector('.olt').textContent).trim()), sel);
const says = (t, sel) => t.text(sel + ' .olsay');
const ch = (box, n) => `${box} li.ol-ch:nth-child(${n}) > .olr`;
const tags = (t, sel) => t.see(s => [...document.querySelectorAll(s)].map(li => [...li.querySelectorAll(':scope > .olr .oltag')].map(e => e.textContent).join()), sel);
/* the row that says `words` */
const named = (t, sel, words) => t.see(([s, w]) => { document.querySelectorAll('[data-row-named]').forEach(e => e.removeAttribute('data-row-named')); [...document.querySelectorAll(s)].find(li => li.querySelector('.olt').textContent.includes(w)).querySelector(':scope > .olr').setAttribute('data-row-named', ''); return '[data-row-named]'; }, [sel, words]);
const shift = async (t, sel) => { await t.page.keyboard.down('Shift'); await t.press(sel); await t.page.keyboard.up('Shift'); };
/* a sheet is over the page where the person is, not at the foot of it */
const over = (t, sel) => t.see(s => { const b = document.querySelector(s), r = b.getBoundingClientRect(), m = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return [r.top >= 0 && r.left >= 0 && r.bottom <= innerHeight + 1 && r.right <= innerWidth + 1, r.width > 200 && r.height > 80, !!m && b.contains(m)]; }, sel);
const bar = t => t.see(() => [...document.querySelectorAll('.foldbar')].map(b => [b.dataset.run, b.querySelector('button').textContent]));
const para = (t, p) => t.see(p => [...document.querySelectorAll(`.para[data-p="${p}"]`)].map(e => e.offsetParent !== null), p);
const paras = t => t.see(() => [...document.querySelectorAll('.para[data-p]')].map(e => [e.dataset.p, e.offsetParent !== null]));

page('an outline: what can be picked', at('outline-en'), async t => {
  const P = '#fdpick';
  await t.press('#fold');
  t.eq(await rows(t, P), ['chapter 1 The Clock', 'chapter 2 The Wind', 'chapter 3'], 'the book is its chapters, by number and name');
  t.eq([await says(t, P), await t.see(() => document.getElementById('fddo').disabled)], ['nothing picked yet', true], 'nothing is picked, and there is nothing to do yet');
  await t.press(ch(P, 2));
  t.eq([await says(t, P), await t.see(() => document.getElementById('fddo').disabled)], ['chapter 2 · ⁨The Wind⁩ · 2 paragraphs', false], 'one press takes a chapter, and says which and how much');
  t.eq(await t.see(() => [...document.querySelectorAll('#fdpick li.ol-ch')].map(li => [li.classList.contains('in'), li.getAttribute('aria-selected')])), [[false, 'false'], [true, 'true'], [false, 'false']], 'it is marked, for an eye and for a voice');
  await shift(t, ch(P, 3));
  t.eq([await says(t, P), await tags(t, P + ' li.ol-ch')], ['chapters 2–3 · 4 paragraphs', ['', 'from', 'to']], 'Shift stretches it, and its ends are marked');
  await t.press(ch(P, 2));
  await t.press(ch(P, 2));
  t.eq([await t.attr(P + ' li.ol-ch:nth-child(2)', 'aria-expanded'), await rows(t, P + ' li.ol-ch:nth-child(2) > ul'), await says(t, P)], ['true', ['§ Morning', '§ Evening'], 'chapter 2 · ⁨The Wind⁩ · 2 paragraphs'],
    'pressed again, what is picked opens to its sections and stays picked');
  await t.press(P + ' .olstretch');
  t.eq(await t.attr(P + ' .olstretch', 'aria-pressed'), 'true', '«stretch it to…» waits');
  t.has(await t.text(P + ' .olhint'), 'Now pick where it ends', 'and says for what');
  await t.press(ch(P, 1));
  t.eq([await says(t, P), await t.attr(P + ' .olstretch', 'aria-pressed')], ['chapters 1–2 · 4 paragraphs', 'false'], 'the next press is the other end, backwards too');
  await t.press(P + ' .olopen');
  t.eq(await rows(t, P), ['chapter 1 The Clock', '¶ 1 The old man wound the clock', '§ The Child', '¶ 2 A child came in and asked', 'chapter 2 The Wind', '§ Morning', '¶ 1 Then The old man Then wound', '§ Evening',
    '¶ 2 Then A child came in Then', 'chapter 3', '¶ 1 So The old man So wound', '¶ 2 So A child came in So'], '«open all» opens everything, a paragraph by its first words');
  await t.press(P + ' .olshut');
  t.eq((await rows(t, P)).length, 3, '«close all» closes it');
});

page('an outline: with the keyboard, and what is looked for', at('outline-en'), async t => {
  const P = '#fdpick', focus = s => t.see(s => document.querySelector(s).focus(), s);
  await t.press('#fold');
  await focus(P + ' li.ol-ch:nth-child(1)');
  for (const k of ['ArrowDown', 'ArrowRight', 'ArrowDown']) await t.key(k);
  t.eq(await t.see(() => document.activeElement.querySelector('.olt').textContent), 'Morning', 'the arrows walk the rows and open a chapter');
  await t.key('Enter');
  t.eq(await says(t, P), 'the section ⁨Morning⁩, in chapter 2 · 1 paragraph', 'Enter picks');
  await t.key('ArrowDown'); await t.key('Shift+Enter');
  t.eq(await says(t, P), 'chapter 2 · ⁨The Wind⁩ · 2 paragraphs', 'Shift with Enter stretches, and two sections that are a chapter are called the chapter');
  await t.press(P + ' .olstretch');
  await focus(P + ' li.ol-ch:nth-child(1)');
  await t.key('Escape');
  t.eq([await t.shown('#fdbox'), await t.attr(P + ' .olstretch', 'aria-pressed')], [true, 'false'], 'Escape lets a stretch go before the sheet');
  await t.fill(P + ' .olq', 'then a child');
  t.eq(await rows(t, P), ['chapter 2 The Wind', '§ Evening', '¶ 2 Then A child came in Then'], 'a paragraph is found by its words, and shown where it is');
  await t.fill(P + ' .olq', 'nothing like this');
  t.ok(await t.shown(P + ' .olnone'), 'what is not there is said');
  await focus(P + ' .olq');
  await t.key('Enter');
  t.ok(await t.shown('#fdbox'), 'Enter in the box does not open the book anew');
  await t.key('Escape');
  t.eq([await t.see(() => document.querySelector('#fdpick .olq').value), await t.shown('#fdbox')], ['', true], 'Escape empties the box first');
  await t.see(() => document.querySelector('#fdpick .olq').blur());
  const was = await t.see(() => cur);
  await t.key('ArrowRight'); await t.key(' ');
  t.eq([await t.see(() => cur), await t.shown('#fdbox')], [was, true], 'and the book under the sheet does not move');
});

page('an outline: folding what is picked', at('outline-en'), async t => {
  const P = '#fdpick';
  await t.press('#fold');
  await t.press(P + ' .olopen');
  await t.press(await named(t, P + ' li.ol-sec', 'Evening'));
  await shift(t, P + ' li.ol-ch:nth-child(3) li.ol-p:first-child > .olr');
  t.eq(await says(t, P), 'chapter 2, ¶ 2 → chapter 3, ¶ 1 · 2 paragraphs', 'a stretch over the end of a chapter is said by its two ends');
  await t.press('#fddo');
  t.has(await t.text('#fdstat'), 'folded away', 'it is folded');
  t.eq(t.wrote(/__reading\/fold/).map(w => [w.body.from, w.body.to, w.body.on]), [['2:2', '3:1', true]], 'those two paragraphs and no other');
  t.eq(await t.texts('#fdlist .fdsee'), ['chapter 2, ¶ 2 → chapter 3, ¶ 1 · 2 paragraphs'], 'it is in the list by the same words');
  t.eq(await t.see(() => [...document.querySelectorAll('#fdpick li.ol-p, #fdpick li.ol-sec')].filter(li => li.querySelector(':scope > .olr .olfold')).map(li => li.querySelector('.olt').textContent)),
    ['Evening', 'Then A child came in Then', 'So The old man So wound'], 'and its rows say they are folded');
  await t.reload();
  await t.see(async () => { for (const s of document.querySelectorAll('section.chapter[data-part]')) await needChapters(+s.dataset.ch); });
  t.eq(await paras(t), [['1:1', true], ['1:2', true], ['2:1', true], ['2:2', false], ['3:1', false], ['3:2', true]], 'opened again, the book is folded there');
  await t.press('#fold');
  await t.press('#fdlist .fdrun button:not(.fdsee)');
  t.eq([await bar(t), await t.count('#fdlist .fdrun')], [[], 0], 'and unfolded from the list, it is whole');
});

page('an outline: naming chapters and sections', at('outline-en'), async t => {
  const P = '#secpick', asks = () => t.see(() => ['secchrow', 'secrow'].map(i => !document.getElementById(i).hidden));
  await t.press('#toc');
  await t.press('#tocsecs');
  t.eq(await over(t, '#secbox'), [true, true, true], 'the sheet is over the page');
  t.eq(await asks(), [false, false], 'nothing is picked, and nothing can be named');
  await t.press(ch(P, 3));
  t.eq(await asks(), [true, false], 'a chapter can be given a name');
  await t.fill('#secchname', 'Night');
  await t.key('Enter');
  t.has(await t.text('#secstat'), 'named', 'it is named');
  await t.press(ch(P, 3));
  await t.press(P + ' li.ol-ch:nth-child(3) li.ol-p:nth-child(2) > .olr');
  t.eq([await asks(), await t.text('#secdo'), await t.see(() => document.getElementById('secdel').hidden)], [[false, true], 'start a section here', true], 'at a paragraph a section can start');
  await t.fill('#secname', 'The End');
  await t.press('#secdo');
  t.has(await t.text('#secstat'), 'written', 'it starts');
  await t.press(ch(P, 2));
  await t.press(ch(P, 2));
  await t.press(await named(t, P + ' li.ol-sec', 'Morning'));
  t.eq(await t.see(() => [document.getElementById('secdo').textContent, document.getElementById('secname').value, !document.getElementById('secdel').hidden]), ['rename this section', 'Morning', true], 'a section can be named anew or taken away');
  await t.press(await named(t, P + ' li.ol-sec', 'Morning') + ' > .oltw');
  t.eq(await t.see(() => [...document.querySelectorAll('#secpick li.part')].map(li => li.querySelector('.olt').textContent)), ['The Wind', 'Morning'], 'a closed row with what is picked in it is marked');
  await t.press('#secdel');
  t.has(await t.text('#secstat'), 'taken away', 'it is taken away');
  await t.key('Escape');
  t.ok(!await t.shown('#secbox'), 'Escape closes the sheet');
  await t.reload();
  await t.see(async () => { for (const s of document.querySelectorAll('section.chapter[data-part]')) await needChapters(+s.dataset.ch); });
  t.eq(await t.see(() => [...document.querySelectorAll('.chhead .chname, .sechead')].map(e => e.textContent.trim())), ['The Clock', 'The Child', 'The Wind', 'Evening', 'Night', 'The End'], 'and the book opened again has just these names, each in its place');
});

page('an outline: recordings of a chapter each', at('outline-en'), async t => {
  const add = async (n, name) => { await t.press('#naddbtn'); await t.press(ch('#naddpick', n)); const said = await says(t, '#naddpick'); await handing(t, '#npaudio', name, 64); return said; };
  const kept = async () => (await t.get('/books/english/outline-en/reader/__narration/status')).narrations.map(n => [n.id, n.lo, n.hi]);
  await t.press('#narr');
  await t.press('#naddbtn');
  t.eq(await says(t, '#naddpick'), 'the whole book', 'a recording is of the whole book till one says otherwise');
  await t.press('#naddbtn');
  t.eq(await add(2, 'part-a.wav'), 'chapter 2 · ⁨The Wind⁩ · 4 subparagraphs', 'one of chapter 2 is picked, by its subparagraphs');
  t.eq(await kept(), [['n1', 4, 7]], 'and is kept as chapter 2\'s, whose numbers are chapter 1\'s too');
  await add(1, 'part-b.wav');
  t.eq(await kept(), [['n1', 4, 7], ['n2', 0, 3]], 'beside one of chapter 1');
  await t.reload();
  t.eq(await t.see(() => SUBS.map((s, i) => (narrFor(i) || {}).id || '-')), ['n2', 'n2', 'n2', 'n2', 'n1', 'n1', 'n1', 'n1', '-', '-', '-', '-'], 'each chapter is played from its own, and chapter 3 from neither');
  await t.press('#narr');
  const one = '#nlist .nitem:first-child ';
  await t.press(one + '.ntog');
  t.eq(await t.text(one + '[data-x="covsay"]'), 'chapter 2 · ⁨The Wind⁩ · 4 subparagraphs', 'a recording says what it covers');
  await t.press(one + '[data-x="covchg"]');
  t.eq([await tags(t, one + 'li.ol-ch'), await t.see(s => [...document.querySelectorAll(s)].map(li => li.classList.contains('in')), one + 'li.ol-ch')], [['n2', '', ''], [false, true, false]], 'its outline shows it, and where the other one is');
  await shift(t, one + 'li.ol-ch:nth-child(3) > .olr');
  await t.press(one + '[data-x="savecovers"]');
  t.eq(await kept(), [['n1', 4, 11], ['n2', 0, 3]], 'and stretched to chapter 3, it is kept so');
});

page('a paragraph folded away: reading past it', at('fold-en'), async t => {
  t.eq([await paras(t), await bar(t)], [[['1:1', false], ['1:2', true]], [['1:1|1:1', '1 paragraph folded away']]], 'its text is not shown, and one bar says how much is folded');
  await t.key('ArrowRight');
  t.eq(await t.see(() => cur), 2, 'the arrow goes past it, with nothing recorded');
  await t.key('ArrowLeft');
  t.eq(await t.see(() => cur), 2, 'and back stops before it');
  await t.press('.foldbar button');
  t.eq([await para(t, '1:1'), (await bar(t))[0][1]], [[true], 'fold them away again'], 'the bar opens it to look');
  t.eq(await t.see(() => nextStop(0, 1)), 2, 'while it stays folded in the book');
  await t.press('.foldbar button');
  t.eq(await para(t, '1:1'), [false], 'and closes it');
  await t.see(() => { document.activeElement.blur(); playSub(2, false); });
  await t.press('#fold');
  await t.press('#fdpick .olopen');
  await t.press(await named(t, '#fdpick li.ol-p', 'A child'));
  await t.press('#fddo');
  t.eq(await bar(t), [['1:1|1:2', '2 paragraphs folded away']], 'the paragraph being read is folded too, and the two are one run');
  await t.key('Escape');
  t.eq([await t.shown('#fdbox'), await t.shown('#fdback'), await t.see(() => cur)], [false, false, -1], 'the sheet closed, the place is in no fold: here there is no other');
  await t.press('#toc');
  await t.press('#toclist a.toce[href="#par-1-2"]');
  t.eq([await para(t, '1:2'), (await bar(t))[0][1]], [[true], 'fold them away again'], 'the contents go to it all the same, and open it to look');
});

page('a paragraph folded away: the sheet', at('fold-en'), async t => {
  await t.press('#fold');
  t.eq(await over(t, '#fdbox'), [true, true, true], 'it is over the page');
  t.eq(await t.see(() => { const r = document.getElementById('fdback').getBoundingClientRect(); return [r.width >= innerWidth, r.height >= innerHeight]; }), [true, true], 'with the page dimmed behind it');
  await t.see(() => scrollTo(0, document.body.scrollHeight));
  await t.settle();
  t.eq(await over(t, '#fdbox'), [true, true, true], 'and stays there when the book is moved');
  await t.press('#fdpick .olopen');
  t.eq(await tags(t, '#fdpick li.ol-p'), ['folded', ''], 'the one folded says so');
  t.eq(await t.see(() => [...document.querySelectorAll('#fdlist .fdrun')].map(r => [r.querySelector('.fdsee').textContent, r.querySelectorAll('button').length])), [['chapter 1, ¶ 1 · 1 paragraph', 2]], 'and is listed, with its own «unfold»');
});

page('a paragraph folded away: a run that grows', at('fold-en'), async t => {
  await t.press('.foldbar button');
  await t.see(() => { folded = [['1:1', '1:2']]; foldRanges(); applyFold(); });
  t.eq([await para(t, '1:1'), (await bar(t)).map(b => b[1])], [[true], ['fold them away again']], 'a run somebody has open stays open when it grows');
  await t.press('.foldbar button');
  await t.see(() => { folded = []; foldRanges(); applyFold(); folded = [['1:1', '1:1']]; foldRanges(); applyFold(); });
  t.eq(await para(t, '1:1'), [false], 'and one folded a second time is closed');
});

page('a paragraph folded away: its notes', {...at('fold-en'), refusals: [...NO_SOUND, /\/notes\/note\/n\d$/]}, async t => {
  await t.see(() => {
    const g = document.querySelector('.para[data-p="1:1"] .gap'), anchor = g.dataset.at ? {kind: 'sub', side: 'before', at: g.dataset.at} : {kind: 'sub', side: 'after', at: g.dataset.after}, real = window.fetch;
    window.fetch = (u, o) => /\/api\/marks/.test(String(u)) ? Promise.resolve(new Response(JSON.stringify({ok: true, notes: [1, 2, 3, 4, 5].map(i => ({id: 'n' + i, title: 'Note ' + i, excerpt: 'what it says', anchor}))}))) : real(u, o);
    return loadNotes();
  });
  await t.settle();
  t.eq([await t.texts('.foldbar .fnotes .mark'), await t.text('.foldbar .fmore')], [['Note 1', 'Note 2', 'Note 3'], '+2 more'], 'the bar shows the notes it hides: three, and how many more');
  await t.press('.foldbar .fmore');
  t.eq([await t.count('.foldbar .fnotes .mark'), await t.count('.foldbar .fmore')], [5, 0], '«+2 more» shows them all');
  await t.press('.foldbar button');
  t.eq([await t.shown('.foldbar .fnotes'), await t.count('.para[data-p="1:1"] .gap .mark'), await t.shown('.para[data-p="1:1"] .gap .mark')], [false, 5, true], 'opened, they are in their own place');
});

page('a paragraph folded away: other shapes of a book', at('split-en'), async t => {
  t.eq(await t.see(async () => { for (const s of document.querySelectorAll('section.chapter[data-part]')) await needChapters(+s.dataset.ch); return [0, 1, 2, 3, 4].map(i => inFolded(i)); }), [false, false, true, true, true], 'a paragraph written in two files is folded whole');
  t.eq([await para(t, '1:2'), await t.count('.foldbar')], [[false, false], 1], 'the half that came later too, under one bar');
  await t.see(() => playSub(1, false));
  await t.key('ArrowRight');
  t.eq(await t.see(() => cur), 1, 'and there is nothing after it to go to');
});
page('a paragraph folded away: one between that is not', at('aside-en'), async t => {
  t.eq(await t.see(() => [[0, 1, 2, 3, 4, 5].map(i => inFolded(i)), nextStop(0, 1)]), [[true, true, true, true, false, true], 4], 'a paragraph nothing hides is read, though the folded run goes round it');
});

page('a chapter and a section, in the text and in the contents', at('fold-en'), async t => {
  const head = await t.see(() => { const s = document.querySelector('.sechead'), n = document.querySelector('.chhead .chnum'); return [n.textContent.trim(), document.querySelector('.chhead .chname').textContent.trim(), s.textContent.trim(), !!s.closest('.para'), parseFloat(getComputedStyle(s).fontSize) < parseFloat(getComputedStyle(n).fontSize)]; });
  t.eq(head, ['1', 'Water & Waste', 'The Spillway', false, true], 'the chapter says its number and name, and the section its own, smaller and outside what can be folded');
  await t.press('#toc');
  const seen = s => t.see(s => [...document.querySelectorAll(s)].map(e => e.getClientRects().length > 0), s);
  t.eq(await t.see(() => [...document.querySelectorAll('#toclist .tocchn, #toclist .tocsecn')].map(e => e.textContent.trim())), ['Water & Waste', 'The Spillway'], 'the contents have both');
  t.eq([await seen('#toclist a.toce'), await t.count('#toclist .tocgrp > .tocbody > .tocsgrp > .tocbody > a.toce')], [[true, true], 1], 'open, and the section\'s paragraph under it');
  await t.press('#toclist .tocgrp > .tocch > .tocfold');
  t.eq([await seen('#toclist a.toce'), await seen('#toclist .tocgrp > .tocch')], [[false, false], [true]], 'a chapter folds to its own row');
  await t.press('#tocopenall');
  t.eq(await seen('#toclist a.toce'), [true, true], '«open all» opens them');
  await t.press('#tocfoldall');
  t.eq([await seen('#toclist a.toce'), await t.count('#toclist .closed')], [[false, false], 2], '«fold all» folds them');
  await t.fill('#tocq', 'child');
  t.eq(await t.see(() => [...document.querySelectorAll('#toclist a.toce')].filter(a => a.getClientRects().length).length), 1, 'what is looked for is shown, folded or not');
  t.eq(await t.see(() => [crossesBound(1, 2), crossesBound(2, 3)]), [true, false], 'a section is a place where the listening can stop');
});

page('a book of three chapters: what is fetched, and when', at('lazy-fa'), async t => {
  const parts = () => t.asked.filter(a => /\/ch-\d+\.html/.test(a.path || a)).map(a => (a.path || a).match(/ch-\d+/)[0]);
  t.eq([await t.count('section.chapter'), parts().includes('ch-2')], [3, false], 'all three are in the page, and the last is not fetched till it is wanted');
  await t.press('#toc');
  const want = await t.see(() => { const all = [...document.querySelectorAll('#toclist a.toce')], a = all[all.length - 1]; a.setAttribute('data-last', ''); return a.getAttribute('href').slice(1); });
  t.ok(!await t.see(id => !!document.getElementById(id), want), 'the contents have a paragraph that is not here');
  await t.press('[data-last]');
  t.eq([await t.see(id => { const r = document.getElementById(id).getBoundingClientRect(); return r.top >= 0 && r.top < innerHeight; }, want), parts().filter(p => p === 'ch-2').length], [true, 1], 'pressed, it is fetched once and gone to');
  await t.see(async () => { for (const s of document.querySelectorAll('section.chapter[data-part]')) await needChapters(+s.dataset.ch); });
  const n = await t.see(() => [...document.querySelectorAll('.pass.p2 .row[data-c]')].map(e => +e.dataset.c));
  t.eq([n.length > 100, n.map((c, i) => [i ? n[i - 1] : c - 1, c]).filter(([a, b]) => b !== a + 1)], [true, []], 'and the chunks are numbered through');
});

page('the bar of a book on a phone', at('lazy-fa', 'mobile'), async t => {
  const gone = () => t.see(() => document.body.classList.contains('barhidden'));
  await t.see(() => scrollTo(0, 900));
  await t.move(1000);
  t.eq(await gone(), false, 'a book that goes to a place by itself keeps its bar');
  await t.page.mouse.move(195, 400);
  await t.page.mouse.wheel(0, 300);
  await t.move(1000);
  t.eq(await gone(), true, 'a person going down takes it away');
  await t.see(() => scrollBy(0, -40));
  await t.move(1000);
  t.eq([await gone(), await t.see(() => pageYOffset > 400)], [false, true], 'and a little way up brings it back, wherever that is');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STUDIO'S EDITOR ON A DEVICE (static/appedit.js, editor.js, lib/devkit.js; docs/app-ui.md, "The editor (3D)"), by
   touch: its layouts in every form, the insert row and the caret above the keyboard, what is put at the cursor, what is
   saved, the draft, back, a note of a book.  Scenes: scenes/studio-docs.py.  That a draft outlives the server is
   tests/test_drafts.py's (it is a file) and journey/kit.mjs's (the server killed). */
import { page } from '../stage.mjs';

const at = (scene, form = 'phone') => ({scene: 'studio/app: ' + scene, form, open: true});
const RESTS = '#sheet, [aria-hidden=true], .dk-keybar[hidden], header.topbar, #editor-livebar';       // studied as it is, or not on the screen
const text = t => t.see(() => document.querySelector('#src').value);
const state = t => t.text('#ae-state');
const words = b => (b.body && b.body.value && b.body.value.text) || '';
const draft = async t => ((await t.get('/__drafts/' + encodeURIComponent('editor:/studio/doc/' + t.notes.doc))).draft || {value: null}).value;
const file = async t => (await t.get('/studio/api/docs/' + t.notes.doc)).markdown;
const titles = async t => JSON.stringify(await t.get('/studio/api/docs'));
/* the caret at the i-th letter (-1: the end), the keyboard up */
async function write(t, i = -1, words = '') {
  await t.see(i => { const s = document.querySelector('#src'), k = i < 0 ? s.value.length : i; s.focus(); s.setSelectionRange(k, k); }, i);
  await t.keyboard(true);
  if (words) await t.type(null, words);
}
async function stop(t) { await t.see(() => document.activeElement && document.activeElement.blur()); await t.keyboard(false); }
const caret = t => t.see(() => { const c = Devkit.caret(document.querySelector('#src')), bar = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden);
  return {top: Math.round(c.top), bottom: Math.round(c.bottom), row: bar ? Math.round(bar.getBoundingClientRect().top) : null}; });
const above = c => c.row !== null && c.bottom <= c.row + 1 && c.top >= -1;
/* the editor never scrolls sideways (its body is cut at the screen's edge): what would go past the edge cannot be reached */
async function fits(t, what) {
  const off = await t.see(rests => [...document.querySelectorAll('a[href],button,input,select,textarea')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden' && !e.closest(rests + ', .dk-keybar-row'))
    .map(e => [e.id || e.className || e.tagName, e.getBoundingClientRect()]).filter(([, r]) => r.left < -1 || r.right > innerWidth + 1).map(([n, r]) => `${n} ${Math.round(r.left)}-${Math.round(r.right)} of ${innerWidth}`), RESTS);
  t.eq({off, small: await t.small('body', RESTS)}, {off: [], small: []}, what + ': every control is on the screen, in a finger\'s size');
}
async function more(t, id) { await t.press('#ae-more'); await t.press('.ae-moresheet #' + id); }
async function add(t, id) { await more(t, 'ae-m-add'); await t.press('.ae-addsheet #' + id); }
const mode = t => t.see(() => __appEdit.P.mode());
const isOn = t => t.see(() => window.__appEdit ? __appEdit.P.shown() : 'left');

/* ---------------- the five forms */
for (const form of ['phone', 'phone-sideways', 'split', 'tablet', 'tablet-sideways']) {
  const T = form + ': ', wide = form === 'tablet-sideways', short = form === 'phone-sideways';
  page(`the editor's keyboard, ${form}`, at('the lesson', form), async t => {
    t.eq([await mode(t), await t.shown('#ae-switch')], wide ? ['two', false] : ['one', true], T + 'side by side on a tablet sideways, else one at a time with a switch');
    const bar = await t.see(() => { const c = [...document.querySelectorAll('.dk-bar.ae-bar button, .dk-bar.ae-bar a[href]')].filter(e => e.getClientRects().length);
      return {items: c.map(e => e.id || e.getAttribute('data-dk-bar-item')).filter(x => x !== 'home'), rows: new Set(c.map(e => Math.round(e.getBoundingClientRect().top))).size, out: c.filter(e => e.getBoundingClientRect().right > innerWidth + 0.5).length}; });
    t.eq(bar, {items: ['ae-back', 'ae-title', ...(wide ? [] : ['ae-switch']), 'ae-save', 'ae-more'], rows: 1, out: 0}, T + 'the bar is ←, the title, Preview, Save and ⋯, in one row on the screen');
    await fits(t, T + 'the editor');
    await write(t);
    const kb = await t.see(() => { const bar = [...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden), m = bar.querySelector('[data-dk=more]').getBoundingClientRect();
      return {keys: [...bar.querySelectorAll('.dk-keybar-row:not([hidden]) [data-dk-key]')].map(b => b.dataset.dkKey), more: m.left >= 0 && m.right <= innerWidth + 0.5 && m.width >= 47.5}; });
    t.eq(kb.keys, ['undo', 'tl', 'colour', 'note', 'zwnj'], T + 'the insert row is ↺ [tl] ● [^] ZWNJ');
    t.ok(kb.more, T + 'and its ⋯ is on the screen', kb);
    if (short) t.eq([await t.shown('.ae-bar'), await t.shown('.preview-pane')], [false, false], T + 'with the keyboard up, only the text and the insert row');
    let c = await caret(t);
    t.ok(above(c), T + 'the caret at the end of the text stands above the row', c);
    await t.type(null, '\nTyped on the device.');
    c = await caret(t);
    t.ok(above(c), T + 'typing, the caret stays above the row', c);
    await fits(t, T + 'the keyboard up');
    // a job's result said while typing (Devkit.notice)
    await t.see(() => Devkit.notice('n'.repeat(24), 'Drawings ready', 'Drawing for the lesson — drawn on Desk computer.', '/m/settings/jobs/'));
    await t.settle();
    const n = await t.see(() => {
      const box = e => { const r = e.getBoundingClientRect(); return {top: r.top, bottom: r.bottom, left: r.left, right: r.right}; }, cut = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
      const notice = box(document.querySelector('.dk-notices')), c = Devkit.caret(document.querySelector('#src'));
      const under = {'the insert row': box([...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden)), 'the line typed': {top: c.top, bottom: c.bottom, left: 0, right: innerWidth}};
      for (const e of document.querySelectorAll('.ae-bar button, .ae-bar a[href]')) if (e.getClientRects().length) under[e.id || 'home'] = box(e);
      return {covers: Object.keys(under).filter(k => cut(notice, under[k])), seen: notice.bottom > notice.top && notice.top >= 0 && notice.bottom <= innerHeight + 1, typing: document.activeElement === document.querySelector('#src')}; });
    t.eq(n, {covers: [], seen: true, typing: true}, T + 'a notice while typing covers neither the row, the line nor the bar, and the typing goes on');
    await t.press('.dk-notice button');
    await write(t);
    // the rest of the inserts: a sheet, or on a phone sideways a second row in place of the first
    await t.press('.dk-keybar:not([hidden]) [data-dk=more]');
    const M = short ? '.dk-keybar:not([hidden]) .dk-keybar-more' : '.dk-keymore.dk-in';
    t.eq([await t.count(M + ' [data-dk-key=latex]'), await t.count(M + ' [data-dk-key=maths]'), await t.count('.dk-keymore')], [1, 1, short ? 0 : 1], T + 'the row\'s ⋯ gives the other inserts, LaTeX drawing and Maths among them');
    await t.back();
    t.eq([await t.count(M), await t.see(() => location.pathname.endsWith('/edit'))], [0, true], T + 'back closes them and stays in the editor');
  });

  page(`the editor's preview, ${form}`, at('the lesson', form), async t => {
    if (!wide) {
      await t.see(() => __appEdit.L.toText(30, 0));
      await t.settle();
      const was = await t.see(() => __appEdit.L.fromText());
      await t.press('#ae-switch');
      t.eq([await isOn(t), await t.shown('#src'), await t.text('#ae-switch')], ['b', false, 'Text'], T + 'Preview shows the preview in place of the text');
      t.near(await t.see(() => __appEdit.L.fromPreview()), was, 6, T + 'the preview opens at the words the text was at');
      await fits(t, T + 'the preview');
    }
    // a tap on a block: marked, with a ✎, which goes to its text
    const b = await t.see(() => { const b = [...document.querySelectorAll('#sheet > [data-src-line]')].find(x => /bookshop is a good place/.test(x.textContent)); b.scrollIntoView({block: 'center'}); return +b.dataset.srcLine; });
    await t.settle();
    const [x, y] = await t.see(line => { const r = document.querySelector(`#sheet > [data-src-line="${line}"]`).getBoundingClientRect(); return [r.left + 30, r.top + 10]; }, b);
    await t.tapAt(x, y);
    t.eq(await t.see(() => [...document.querySelectorAll('#sheet .dk-picked')].map(e => e.dataset.srcLine)), [String(b)], T + 'a tap marks the block');
    const pen = await t.box('#ae-pencil');
    t.ok(pen.w >= 47.5 && pen.h >= 47.5 && pen.right <= pen.W + 1, T + 'and puts a ✎ of a finger\'s size beside it', pen);
    await t.press('#ae-pencil', {scroll: false});
    t.eq(await t.text('.ae-blocksheet.dk-in h2'), 'This paragraph', T + 'the ✎ opens the block\'s sheet');
    await fits(t, T + 'the block\'s sheet');
    await t.press('.ae-blocksheet .dk-primary');
    await t.keyboard(true);
    t.eq(await t.see(() => { const s = document.querySelector('#src'); return [document.activeElement === s, s.value.slice(0, s.selectionStart).split('\n').length - 1, __appEdit.P.shown()]; }), [true, b, 'a'], T + 'Go to its text puts the caret on the block\'s line');
    const c = await caret(t);
    t.ok(above(c), T + 'which is in sight above the row', c);
  });

  page(`the editor's layouts, ${form}`, at('the lesson', form), async t => {
    for (const v of ['two', 'stacked', 'one']) {
      await more(t, 'ae-m-layout');
      if (v === 'two') await fits(t, T + 'the layout sheet');
      await t.press(`.ae-layoutsheet [data-layout=${v}]`);
      const a = await t.box('.editor-pane'), b = await t.box('.preview-pane');
      t.ok(v === 'one' ? a.w > 0 && b.w === 0 : v === 'two' ? a.right <= b.left + 1 && b.w > 0 : b.bottom <= a.top + 1 && b.h > 0, T + {two: 'side by side: the text beside its preview', stacked: 'stacked: the preview above the text', one: 'one at a time: the text alone'}[v], [a, b]);
      if (v !== 'one') await fits(t, T + {two: 'side by side', stacked: 'stacked'}[v]);
      if (v === 'two') {
        await t.see(() => { __appEdit.L.toText(40, 0.35); document.querySelector('#src').dispatchEvent(new Event('scroll')); });
        await t.settle();
        const [a, b] = await t.see(() => [__appEdit.L.fromText(), __appEdit.L.fromPreview()]);
        t.ok(a > 5 && Math.abs(a - b) <= 12, T + 'side by side, the preview follows the text as it scrolls', [a, b]);
      }
    }
    await more(t, 'ae-m-layout');
    await t.press('.ae-layoutsheet [data-layout=stacked]');
    await t.reload();
    t.eq(await mode(t), 'stacked', T + 'the layout chosen is there after a reload');
  });
}
page('each form keeps its own layout', {...at('the lesson'), storage: {'parseh_editor_layout:narrow': 'one', 'parseh_editor_layout:wide': 'stacked'}}, async t => {
  t.eq(await mode(t), 'one', 'the phone upright has the layout chosen for it');
  await t.turn('tablet-sideways');
  t.eq(await mode(t), 'stacked', 'turned wide, the layout is the one chosen for that shape');
});
page('the preview at its end, side by side', at('the lesson', 'tablet-sideways'), async t => {
  const look = () => t.see(() => { const s = document.querySelector('.preview-scroll'); return {scroll: Math.round(s.scrollTop), end: Math.round(s.scrollHeight - s.clientHeight), marked: document.querySelectorAll('#sheet .dk-picked').length, pen: !document.querySelector('#ae-pencil').hidden}; });
  await t.see(() => { const s = document.querySelector('.preview-scroll'); s.scrollTop = s.scrollHeight; });
  await t.settle();
  const was = await look();
  t.ok(was.end > 100 && Math.abs(was.scroll - was.end) <= 1, 'the preview scrolls to its end', was);
  const [x, y] = await t.see(() => { const r = [...document.querySelectorAll('#sheet > [data-src-line]')].pop().getBoundingClientRect(); return [r.left + 30, r.top + 10]; });
  await t.tapAt(x, y);
  await t.move(7000);                                            // the editor lines the panes up again every 3 s
  const now = await look();
  t.near(now.scroll, was.scroll, 1, 'and stays there while the editor lines the panes up again');
  t.eq([now.marked, now.pen], [1, true], 'the block marked there keeps its mark and its ✎');
});

/* ---------------- what is put into the text, and saved */
page('written on the device and saved', at('the lesson'), async t => {
  await t.see(() => { const s = document.querySelector('#src'), w = 'کتاب را باز کن', k = s.value.indexOf(w + '. A line typed'); s.focus(); s.setSelectionRange(k, k + w.length); });
  await t.keyboard(true);
  await t.press('.dk-keybar:not([hidden]) [data-dk-key=tl]');
  t.has(await text(t), '[کتاب را باز کن]{tl}. A line typed', '[tl] wraps the words selected');
  const c = await caret(t);
  t.ok(above(c) && await t.see(() => document.activeElement.id === 'src'), 'and the typing goes on, the caret above the row', c);
  await write(t, -1, '\n\nWritten on the phone: a new paragraph.');
  await t.press('.dk-keybar:not([hidden]) [data-dk-key=note]');
  await t.fill('.dk-in input', 'A note typed on the device.');
  await t.press('.dk-in .dk-primary');
  t.has(await text(t), /a new paragraph\.\[\^n1\]$/, '[^] asks for the note and writes its mark at the cursor');
  t.has(await text(t), /\n\[\^1\]: ZWNJ[^\n]*\n\[\^n1\]: A note typed on the device\.\n/, 'and its text after the notes there are');
  await stop(t);
  t.eq(await state(t), 'Not saved yet · kept on this device as you type', 'the bar says it is not saved yet');
  await t.press('#ae-save');
  t.eq(await state(t), 'Saved.', 'Save says Saved');
  const kept = await file(t);
  t.has(kept, '[کتاب را باز کن]{tl}. A line typed', 'saved: the wrap is in the document');
  t.has(kept, /Written on the phone: a new paragraph\.\[\^n1\]/, 'saved: the typing is in the document');
  t.eq(await draft(t), null, 'saved: nothing is left half written');
});
page('a picture and a recording at the cursor', {...at('the lesson'), allow: ['microphone']}, async t => {
  await t.see(() => { const s = document.querySelector('#src'); s.setSelectionRange(s.value.length, s.value.length); });
  await more(t, 'ae-m-add');
  await fits(t, 'Add at the cursor');
  t.app.files = [t.picture('shelf.png', 'lib/icons/apple-touch-icon.png')];
  await t.press('#ae-a-picture');
  t.has(await text(t), /pay all the same\.[\s\S]*!\[[^\]]*\]\(images\/[^)]+\.png\)/, 'a picture of the device\'s is written at the cursor');
  await add(t, 'ae-a-record');
  await t.press('[data-dk=rec]', {settle: false});
  await t.move(2000);
  await t.press('[data-dk=rec]');
  await t.press('[data-dk=use]');
  t.has(await text(t), /\]\(audio\/[^)]+\.webm\)/, 'a recording made on the device is written at the cursor');
  await t.press('#ae-save');
  t.has(await file(t), /\(images\/[^)]+\)[\s\S]*\(audio\/[^)]+\)/, 'saved: both are in the document');
  const names = await t.see(() => /\((images\/[^)]+)\)[\s\S]*\((audio\/[^)]+)\)/.exec(document.querySelector('#src').value).slice(1));
  t.eq(await t.see(async ([doc, names]) => Promise.all(names.map(async n => (await fetch(`/studio/media/${doc}/${n}`)).status)), [t.notes.doc, names]), [200, 200], 'and both files are kept beside it');
});
page('an exercise at the cursor', at('the lesson'), async t => {
  await add(t, 'ae-a-exercise');
  await t.press('.exa-pickersheet #exa-paste');
  await t.fill('.dk-in textarea', ':::exercise single-choice\nprompt: Which one is a shop?\n- [x] a bookshop on the phone\n- [ ] a cloud\n:::');
  await t.see(() => [...document.querySelectorAll('.dk-in .dk-primary')].pop().click());
  await t.settle();
  t.eq(await t.see(() => [...document.querySelectorAll('.exa-sheet input, .exa-sheet textarea')].filter(e => e.value === 'a bookshop on the phone').length), 1, 'an exercise pasted opens in the form, its answers in their fields');
  await t.press('.exa-sheet .exa-save');
  t.has(await text(t), /:::exercise single-choice[\s\S]*Which one is a shop\?[\s\S]*- \[x\] a bookshop on the phone/, 'and the form writes it into the text');
  t.eq(await t.count('.dk-sheet'), 0, 'the form is gone after it');
});
page('title and languages', {...at('the lesson, and another document'), refusals: [/api\/docs\//]}, async t => {
  await t.press('#ae-title');
  await fits(t, 'Title and languages');
  t.eq(await t.see(() => ['title', 'lang', 'target'].map(k => document.querySelector('#ae-t-' + k).value)), ['Persian at the bookshop', 'en', 'fa'], 'Title and languages shows the document\'s own');
  await t.fill('#ae-t-title', 'Persian at the bookstall');
  await t.press('.ae-titlesheet .dk-primary');
  t.has(await text(t), /^---\ntitle: Persian at the bookstall\nlang: en\ntarget: fa\n---\n/, 'a new title is written into the text\'s first lines');
  await t.press('#ae-save');
  t.has(await titles(t), 'Persian at the bookstall', 'and the document has it once saved');
  await t.see(() => ParsehEditor.setSource(document.querySelector('#src').value.replace(/^title: .*$/m, 'title: A taken name')));
  await t.press('#ae-save');
  t.eq(await t.text('.dk-dialog.dk-in h2, .dk-in h2'), 'This name is already in use', 'a name another document has is refused in words');
  await t.fill('.dk-in input', 'A free name');
  await t.press('.dk-in .dk-primary');
  t.has(await titles(t), 'A free name', 'and the document is saved under the name given then');
});
page('drawings and maths from the row', at('the lesson'), async t => {
  for (const [key, sheet, what] of [['latex', '.latex-overlay', 'the LaTeX drawing sheet'], ['maths', '.math-overlay', 'the maths sheet']]) {
    await write(t);
    await t.press('.dk-keybar:not([hidden]) [data-dk=more]');
    await t.press(`.dk-keymore [data-dk-key=${key}]`);
    t.ok(await t.shown(sheet), 'the row\'s ⋯ opens ' + what);
    await stop(t);
    await t.back();
    t.eq([await t.count(sheet), await t.see(() => location.pathname.endsWith('/edit'))], [0, true], 'back closes ' + what);
  }
});
page('exercises a chatbot wrote', at('the lesson'), async t => {
  await add(t, 'ae-a-llm');
  await t.fill('#ae-llm-answer', 'Here are no exercises at all.');
  await t.press('.ae-llmsheet .dk-sheet-foot .dk-primary');
  t.has(await t.text('#ae-llm-wrong'), /^No exercise was found in the answer.*Copy what was wrong$/, 'an answer with no exercise is refused, with the reason to copy');
  t.lacks(await text(t), 'no exercises at all', 'and nothing of it goes into the text');
  await t.fill('#ae-llm-answer', ':::exercise single-choice\nprompt: A bookshop sells books.\n- [x] yes\n- [ ] no\n:::');
  await t.press('.ae-llmsheet .dk-sheet-foot .dk-primary');
  t.has(await text(t), /:::exercise single-choice\nprompt: A bookshop sells books\./, 'an answer with exercises goes in at the cursor');
});
page('a word in the preview', at('the lesson'), async t => {
  await t.press('#ae-switch');
  await t.see(() => { document.querySelector('#sheet .fa[data-fa]').id = 'a-word'; });
  await t.press('#a-word');
  t.ok(await t.shown('.fapal'), 'a tap on a word opens its cloud');
  t.eq(await t.count('#sheet .dk-picked'), 1, 'and marks its block');
});

/* ---------------- half written: the draft */
page('what is typed is kept as it is typed', at('the lesson'), async t => {
  await write(t);
  await t.type(null, '\nKept as a draft.', {settle: false});
  await t.move(1000);
  t.ok(t.wrote(/^\/__drafts\/editor/).some(a => words(a).endsWith('Kept as a draft.')), 'what is typed is on the server within a second of the last key', t.wrote(/drafts/).length);
  const n = t.wrote(/^\/__drafts\/editor/).length;
  await t.type(null, ' And more.', {settle: false});
  await t.hide({settle: false});
  await t.drawn();
  t.ok(t.wrote(/^\/__drafts\/editor/).slice(n).some(a => words(a).endsWith('And more.')), 'sent to the background in the middle of a word: it is written at once', t.wrote(/drafts/).length);
  await t.resume();
  await t.reload();
  t.has(await text(t), 'Kept as a draft. And more.', 'after a reload what was typed is back');
  t.eq(await state(t), 'Your changes not yet saved are back, as you left them.', 'and the bar says so');
  await t.press('#ae-back');
  t.eq(await t.see(() => location.pathname), '/studio/doc/' + t.notes.doc, '← leaves at once, unsaved or not');
  t.has(await t.text('.dk-unsaved'), /^Changes not saved yet · /, 'the document\'s page says there are changes not saved');
});
page('the page of a half-written document', at('the lesson, half written: its page'), async t => {
  await fits(t, 'the document\'s page with the changes not saved');
  t.ok(await t.sideways() <= 1, 'and it does not scroll sideways', await t.sideways());
  t.ok(await t.shown('.dk-docedit'), 'the document\'s page has ✎ Edit');
  await t.press('.dk-unsaved button:nth-child(2)');
  t.has(await file(t), 'Kept as a draft.', 'Save them writes the changes into the document');
  t.eq([await draft(t), await t.count('.dk-unsaved')], [null, 0], 'and nothing is left half written');
  t.has(await t.text('#sheet'), 'Kept as a draft.', 'the page then shows them');
});
page('a half-written document thrown away', at('the lesson, half written: its page'), async t => {
  await t.press('.dk-unsaved button:nth-child(3)');
  t.ok(await draft(t), 'Throw them away asks first');
  await t.press('.dk-in .dk-primary');
  t.eq([await draft(t), await t.count('.dk-unsaved')], [null, 0], 'Throw them away: the changes are gone');
  t.lacks(await file(t), 'Kept as a draft.', 'and the document is as it was saved');
});
page('the shelf with a half-written document', at('the lesson, half written: the shelf'), async t => {
  t.has(await t.text('.dk-unsaved'), /^Persian at the bookshop: Changes not saved yet · /, 'the shelf names the document that has changes not saved');
  await t.press('.dk-unsaved .dk-primary');
  t.eq(await t.see(() => location.pathname), `/studio/doc/${t.notes.doc}/edit`, 'Continue opens the editor');
  t.has(await text(t), 'Kept as a draft.', 'with what was typed');
});
page('undo after Android ended the page', at('the lesson'), async t => {
  await write(t, -1, ' UNDOA');
  await t.move(1000);                                            // a person who stops for a moment makes a new step
  await t.type(null, ' UNDOB');
  const cut = t.holdAnswer(/PUT \/__drafts/, {lose: 'before'});  // ended: the page sends nothing on its way out
  await t.reload();
  await cut.go();
  t.has(await text(t), /UNDOA UNDOB$/, 'ended with no warning, what was typed is back');
  await t.see(() => ParsehEditor.undo());
  await t.settle();
  t.has(await text(t), / UNDOA$/, 'undo takes back the last step typed before it');
  await t.see(() => ParsehEditor.redo());
  await t.settle();
  t.has(await text(t), / UNDOA UNDOB$/, 'and redo puts it back');
});
page('a document longer than a draft holds', at('a document of 2.1 MB'), async t => {
  await write(t, -1, ' LONGEND');
  const d = await draft(t);
  t.eq([d.text, d.patch && d.patch.mid], [undefined, ' LONGEND'], 'a very long text: only what changed is kept');
  await t.reload();
  t.has((await text(t)).slice(-40), / LONGEND\s*$/, 'and it is back in the whole text after a reload');
  await t.see(() => ParsehEditor.setSource(document.querySelector('#src').value.replace('長い', '短い') + 'x'));
  await t.move(2000);
  t.has(await state(t), 'too long to keep as you type: save to keep it', 'changes too long to keep are said to be');
});

/* ---------------- back, and what a device with no computer has */
page('back, in order', at('the lesson'), async t => {
  await t.press('#ae-switch');
  const [x, y] = await t.see(() => { const r = document.querySelectorAll('#sheet > [data-src-line]')[3].getBoundingClientRect(); return [r.left + 20, r.top + 8]; });
  await t.tapAt(x, y);
  await t.press('#ae-more');
  const seen = async () => [await t.count('.ae-moresheet'), await t.count('.dk-picked'), await isOn(t)], steps = [await seen()];
  for (let i = 0; i < 3; i++) { await t.back(); steps.push(await seen()); }
  t.eq(steps, [[1, 1, 'b'], [0, 1, 'b'], [0, 0, 'b'], [0, 0, 'a']], 'back closes the sheet, then the mark, then the preview');
  await t.back();
  t.eq(await t.see(() => location.pathname), '/studio/doc/' + t.notes.doc, 'and then leaves the editor');
});
page('no computer to draw or to print', at('a drawing nobody has drawn'), async t => {
  await t.press('#ae-more');
  t.eq(await t.count('#ae-m-pdf'), 0, 'with no computer paired there is no PDF button');
  t.has(await t.text('.ae-nopdf'), 'a PDF needs LaTeX, and no computer is paired to make it', 'and the reason is said');
  await t.back();
  await t.press('#ae-switch');
  t.eq([await t.count('#sheet .latex-fail'), await t.count('#sheet [data-latex-lend]')], [1, 0], 'a drawing not made shows its frame, with no button to send it');
});
page('a note of a book', at('a book'), async t => {
  await t.press('#am-edit');
  await t.see(() => { const g = document.querySelectorAll('.gap .plus')[2]; g.id = 'plus'; g.scrollIntoView({block: 'center'}); });
  await t.settle();
  const [was, reader] = await t.see(() => [scrollY, location.pathname]);
  await t.press('#plus', {scroll: false});
  t.has(await t.see(() => location.pathname), /^\/books\/.*\/notes\/doc\/[^/]+\/edit$/, 'the + of a seam opens the note in the editor, a page of its own');
  await fits(t, 'a note in the editor');
  await write(t, -1, '\nA note written on the device.');
  await stop(t);
  await t.press('#ae-save');
  const [, notes, id] = /^(.*\/notes)\/doc\/([^/]+)\/edit$/.exec(await t.see(() => location.pathname));
  t.has((await t.get(`${notes}/api/docs/${id}`)).markdown, 'A note written on the device.', 'the note is saved');
  t.has(JSON.stringify(await t.get(notes + '/api/marks')), id, 'and is one of the book\'s');
  await t.press('#ae-back');
  t.eq(await t.see(() => location.pathname), reader, '← goes back to the book');
  t.ok(was > 200 && Math.abs(await t.see(() => scrollY) - was) < 120, 'at the seam it was written in', [was, await t.see(() => scrollY)]);
});

/* ---------------- how the text is written: its face, its direction, its spelling, its theme */
/* where words of the text are drawn: the field's own style on a copy of its text (a field gives no box for a part of it) */
const drawn = (t, ...parts) => t.see(parts => {
  const s = document.querySelector('#src'), cs = getComputedStyle(s), m = document.createElement('div');
  for (const k of ['direction', 'unicodeBidi', 'textAlign', 'font', 'lineHeight', 'paddingLeft', 'paddingRight']) m.style[k] = cs[k];
  Object.assign(m.style, {position: 'absolute', left: '0', top: '0', visibility: 'hidden', whiteSpace: 'pre-wrap', width: s.clientWidth + 'px', boxSizing: 'border-box'});
  m.textContent = s.value; document.body.appendChild(m);
  const out = parts.map(p => { const i = s.value.indexOf(p), r = document.createRange(); r.setStart(m.firstChild, i); r.setEnd(m.firstChild, i + p.length); const b = r.getBoundingClientRect(), w = m.getBoundingClientRect().width; return b.left <= 20 ? 'left' : w - b.right <= 20 ? 'right' : 'middle'; });
  m.remove();
  return out;
}, parts);
for (const form of ['phone', 'tablet-sideways']) page(`each line its own way, ${form}`, at('a Persian document', form), async t => {
  t.eq(await drawn(t, 'title:', ':::exercise single-choice', '# سلام'), ['left', 'left', 'right'], `${form}: the markup starts at the left, a Persian line at the right`);
});
page('every line one way', at('a Persian document'), async t => {
  await more(t, 'ae-m-dir');
  await fits(t, 'the direction sheet');
  t.eq(await t.attr('.ae-dirsheet [data-dir=own]', 'aria-pressed'), 'true', 'each line its own way is how it starts');
  await t.press('.ae-dirsheet [data-dir=rtl]');
  t.eq(await drawn(t, 'title:', '# سلام'), ['right', 'right'], 'Every line right to left turns the whole text');
  await t.reload();
  t.eq(await drawn(t, 'title:'), ['right'], 'and it is so again after a reload');
  await more(t, 'ae-m-dir');
  await t.press('.ae-dirsheet [data-dir=own]');
  await t.reload();
  t.eq(await drawn(t, 'title:', '# سلام'), ['left', 'right'], 'Each line its own way brings them back, kept');
});
page('the face of a right-to-left text', at('a Persian document, its text read right to left'), async t => {
  const f = await t.see(() => { const s = document.querySelector('#src'), cs = getComputedStyle(s), own = getComputedStyle(document.documentElement).getPropertyValue('--tl-font-fa').trim();
    const w = face => { const c = document.createElement('canvas').getContext('2d'); c.font = cs.fontSize + ' ' + face; return c.measureText('سلام دنیا، این یک متن است').width; };
    return {dir: s.dir, used: w(cs.fontFamily), want: w(own), other: w('monospace')}; });
  t.eq(f.dir, 'rtl', 'a Persian document about Persian is written right to left');
  t.ok(f.want !== f.other && Math.abs(f.used - f.want) < 0.5, 'in the face of its language', f);
});
page('spelling', at('the lesson'), async t => {
  const on = () => t.see(() => { const s = document.querySelector('#src'); return [s.spellcheck, s.getAttribute('autocorrect')]; });
  t.eq(await on(), [false, 'off'], 'spelling suggestions are off at first');
  await more(t, 'ae-m-spell');
  await t.reload();
  t.eq(await on(), [true, 'on'], 'turned on in ⋯, they are on after a reload');
});
for (const [scene, form] of [['the lesson', 'phone'], ['the lesson', 'phone-sideways'], ['a Persian document', 'phone'], ['English about Italian', 'phone']])
  page(`the words under the row's signs: ${scene}, ${form}`, at(scene, form), async t => {
    await write(t);
    const row = await t.see(() => [...[...document.querySelectorAll('.dk-keybar')].find(x => !x.hidden).querySelectorAll('.dk-keybar-row:not([hidden]) .dk-btn, [data-dk=more]')].map(b => {
      const r = b.getBoundingClientRect(), w = b.querySelector('.dk-key-word').getBoundingClientRect(), g = b.querySelector('.dk-key-glyph').getBoundingClientRect(), word = b.querySelector('.dk-key-word').textContent;
      return {word, wrong: [w.top < g.bottom - 1 && 'not under', (w.left < r.left || w.right > r.right + 0.5) && 'wider than its button', (r.left < 0 || r.right > innerWidth + 0.5) && 'off the screen', (r.width < 47.5 || r.height < 47.5) && 'too small', !b.getAttribute('aria-label').startsWith(word) && 'read aloud otherwise'].filter(Boolean)}; }));
    const T = `${scene}, ${form}: `;
    t.eq(row.map(r => r.word), ['Undo', 'Translit', 'Colour', 'Note', scene === 'English about Italian' ? 'Quotes' : 'ZWNJ', 'More'], T + 'the row\'s words');
    t.eq(row.filter(r => r.wrong.length), [], T + 'each word is under its sign, in a finger\'s button, on the screen');
  });
const light = () => {
  const rgb = c => c.match(/[\d.]+/g).map(Number), lum = c => { const a = c.slice(0, 3).map(v => (v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4); return 0.2126 * a[0] + 0.7152 * a[1] + 0.0722 * a[2]; };
  const behind = e => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.length < 4 || c[3] > 0.5) return lum(c); } return 1; };
  const seen = s => [...document.querySelectorAll(s)].find(x => x.getClientRects().length), R = '.dk-keybar:not([hidden]) ';
  const out = {grounds: {}, faint: []};
  for (const [k, s] of [['page', 'body'], ['text', '#src'], ['row', R], ['sheet', '.ae-moresheet']]) if (seen(s)) out.grounds[k] = +behind(seen(s)).toFixed(3);
  for (const s of ['#src', '#ae-title', R + '.dk-key-word', R + '.dk-key-glyph']) { const e = seen(s); if (!e) continue; const a = lum(rgb(getComputedStyle(e).color)), b = behind(e), c = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); if (c < 4.5) out.faint.push([s, c]); }
  return out;
};
for (const theme of ['dark', 'sepia', 'light']) page(`the editor in the ${theme}`, {...at('the lesson'), storage: {parseh_theme: theme}}, async t => {
  const right = g => Object.values(g).every(v => theme === 'dark' ? v < 0.05 : theme === 'sepia' ? v > 0.6 && v < 0.96 : v > 0.6);
  await write(t);
  const a = await t.see(light);
  t.ok(Object.keys(a.grounds).length === 3 && right(a.grounds), theme + ': the page, the text and the row take the theme', a.grounds);
  t.eq(a.faint, [], theme + ': the words on them are read easily (4.5:1)');
  await stop(t);
  await t.press('#ae-more');
  const b = await t.see(light);
  t.ok(b.grounds.sheet !== undefined && right(b.grounds), theme + ': so does a sheet', b.grounds);
});
page('a preview behind the text', {...at('the lesson', 'tablet-sideways')}, async t => {
  t.eq([await t.text('.preview-head .ae-pv-name'), await t.text('#pv-status')], ['Preview', ''], 'the preview has its name, and no time while it is the text');
  const h = t.holdAnswer(/POST .*api\/preview/, {lose: 'before'});
  await write(t, -1, ' STALE');
  await t.move(3000);
  t.has(await t.text('#pv-status'), /shows the text of \d\d:\d\d/, 'a preview that could not follow the text says the time of the text it shows');
  await h.go();
  await t.type(null, '!');
  t.eq(await t.text('#pv-status'), '', 'drawn again, the time goes');
  t.has(await t.text('#sheet'), 'STALE!', 'and it shows the text as it is');
});

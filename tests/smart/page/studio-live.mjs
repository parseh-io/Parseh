// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PREVIEW THAT LEADS BACK TO THE TEXT, AND THE PREVIEW IN A WINDOW OF ITS OWN (static/live.js, editor.js): a double-click
   on a word goes to that word in the text; the other window shows what is being typed, unsaved, and each window says what has
   become of the other.  Two windows of one browser, on one clock.  Scenes: scenes/studio-live.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/live: ' + scene, open: true, ...more});
const KEY = 'parseh_editor_preview_tab';
const live = t => `/studio/doc/${t.notes.doc}?live=1`;
/* another window of the same browser; its own errors are the test's */
const threw = [];
const look = q => q.evaluate(() => window.__stage ? window.__stage.look() : null).catch(() => null);
async function together(t, ...others) { for (let n = 0; n < 4; n++) { for (const q of others) await look(q); await t.move(300); } }
async function another(t, path) { const q = await t.page.context().newPage(); q.on('pageerror', e => threw.push(e.message)); await q.goto(new URL(path, t.page.url()).href, {waitUntil: 'commit'}); await together(t, q); return q; }
const text = (q, sel) => q.evaluate(s => document.querySelector(s).textContent, sel);
const shown = (q, sel) => q.evaluate(s => [...document.querySelectorAll(s)].some(e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden'), sel);
/* the nth `word` of the first `sel` that has `within` in it, double-clicked in that window */
async function twice(t, q, sel, word, nth = 0, within = '') {
  const find = () => q.evaluate(([sel, word, nth, within]) => {
    const root = [...document.querySelectorAll(sel)].find(e => e.textContent.includes(within)), w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    for (let node, seen = -1; (node = w.nextNode());) for (let i = -1; (i = node.data.indexOf(word, i + 1)) >= 0;) if (++seen === nth) {
      const r = document.createRange(); r.setStart(node, i); r.setEnd(node, i + word.length);
      node.parentElement.scrollIntoView({block: 'center'});
      const b = r.getBoundingClientRect(); return {x: b.left + b.width / 2, y: b.top + b.height / 2}; }
    throw Error(`no ${word} in ${sel}`);
  }, [sel, word, nth, within]);
  // scrolled to, until it stays: the text follows the preview, and the preview the text
  let p = null, was;
  do { was = p; await together(t, q); p = await find(); } while (!was || Math.abs(was.y - p.y) > 0.5 || Math.abs(was.x - p.x) > 0.5);
  await q.mouse.dblclick(p.x, p.y);
  await together(t, q);
}
const chosen = q => q.evaluate(() => { const s = document.querySelector('#src'); return [s.value.slice(s.selectionStart, s.selectionEnd), s.selectionStart]; });
/* where a word is in the text: the nth one from the line that has `line` in it */
const where = (whole, line, word, nth = 0) => { let i = whole.indexOf('\n' + line) + 1; for (i = whole.indexOf(word, i); nth-- > 0;) i = whole.indexOf(word, i + 1); return i; };
const caret = (q, needle) => q.evaluate(n => { const s = document.querySelector('#src'), i = n ? s.value.indexOf(n) : 0; s.focus(); s.setSelectionRange(i, i); if (!n) s.scrollTop = 0; }, needle);

/* ---------------- beside the text */
page('a double-click on the preview goes to the text', at('the editor'), async t => {
  const p = t.page, T = t.notes.text;
  t.eq([await t.see(() => document.querySelector('.split').classList.contains('own-tab')), await t.shown('#editor-livebar')], [false, false], 'the preview is beside the text to begin with');
  for (const [sel, word, nth, line, what] of [['#sheet p', 'apple', 1, 'Second paragraph', 'the second “apple” of the second paragraph, not the first, nor another paragraph\'s'], ['#sheet p', 'cat', 1, 'The cat sat', 'the second “cat”'],
    ['#sheet li', 'pear', 0, '- list item two with pear', 'a word of a list'], ['#sheet p', 'end', 0, 'Last paragraph', 'a word of the last paragraph']]) {
    await caret(p, '');
    await twice(t, p, sel, word, nth, line.replace(/^- /, ''));
    t.eq([await chosen(p), await t.see(() => document.activeElement.id)], [[word, where(T, line, word, nth)], 'src'], what + ' is selected in the text');
  }
  t.ok(await t.see(() => { const s = document.querySelector('#src'); return s.scrollTop > 0 && s.scrollHeight > s.clientHeight; }), 'the text is scrolled to it');
  const kicker = (await t.text('#sheet .ex-kicker')).trim().split(/\s+/)[0];
  await twice(t, p, '#sheet .ex-kicker', kicker);
  t.eq(await chosen(p), [':::exercise true-false', T.indexOf(':::exercise')], 'a word the page adds of itself goes to the first line of what it was added to');
  await caret(p, '');
  await twice(t, p, '#sheet h1', 'Live');
  t.eq(await chosen(p), ['Live', T.indexOf('Live preview')], 'the title goes to the document\'s own header');
});
page('the preview at its end stays there', at('a long document edited'), async t => {
  await t.move(3500);
  const now = () => t.see(() => { const s = document.querySelector('.preview-scroll'); return {at: Math.round(s.scrollTop), end: Math.round(s.scrollHeight - s.clientHeight), room: parseFloat(document.querySelector('#sheet').style.marginTop) || 0}; });
  await t.see(() => { const s = document.querySelector('.preview-scroll'); s.scrollTop = s.scrollHeight; }); await t.settle();
  const was = await now();
  t.ok(was.room > 20 && Math.abs(was.at - was.end) <= 1, 'the preview has room put above it to stand beside the text, and is at its end', was);
  await t.move(7000);
  t.near((await now()).at, was.at, 1, 'lined up with the text again and again, it stays at its end');
});

/* ---------------- in a window of its own */
page('the preview in a window of its own', at('the editor'), async t => {
  const p = t.page, T = t.notes.text, ADDED = 'Added above the block, a whole paragraph of it.\n\n';
  let q = null;
  p.on('popup', w => { q = w; w.on('pageerror', e => threw.push(e.message)); });
  t.eq(await t.shown('#pv-own-tab'), true, 'a button over the preview offers it');
  await t.press('#pv-own-tab');
  await together(t, q);
  t.eq([await t.see(() => document.querySelector('.split').classList.contains('own-tab')), await t.shown('.preview-pane'), await t.shown('#editor-livebar')], [true, false, true], 'the preview leaves the editor, and a line says where it is');
  const src = await t.box('#src');
  t.ok(src.w > src.W * 0.9, 'the text has the whole width', src);
  t.eq([await q.evaluate(() => location.pathname + location.search), await q.evaluate(() => document.body.dataset.live)], [live(t), '1'], 'the other window is the document\'s page, as it is read');
  t.has(await t.text('#editor-live-say'), 'open and follows', 'the editor says the other window follows it');
  t.has(await text(q, '#live-say'), 'From the editor tab', 'and the other window that it is drawn from the editor');
  t.eq(await q.evaluate(() => document.querySelectorAll('#sheet .exercise').length), 1, 'it has the document\'s exercise');
  t.eq([await shown(q, '#btn-toc'), await shown(q, '#btn-build'), await shown(q, '#pdf-options'), await shown(q, '.metabar')], [true, false, false, false], 'and its contents, but nothing that works on the saved text');
  t.eq(await t.see(k => localStorage.getItem(k), KEY), '1', 'the choice is kept');
  // what is typed
  await caret(p, 'Last paragraph'); await t.type(null, 'NEWWORD '); await together(t, q);
  t.has(await text(q, '#sheet'), 'NEWWORD', 'what is typed is in the other window');
  t.lacks((await t.get('/studio/api/docs/' + t.notes.doc)).markdown, 'NEWWORD', 'before it is saved');
  // its place kept
  const top = () => q.evaluate(() => [...document.querySelectorAll('#sheet [data-src-line]')].find(x => x.textContent.includes('Second paragraph')).getBoundingClientRect().top);
  await q.evaluate(() => { document.querySelector('#live-follow').checked = false; [...document.querySelectorAll('#sheet [data-src-line]')].find(x => x.textContent.includes('Second paragraph')).scrollIntoView({block: 'start'}); });
  await together(t, q);
  const was = await top();
  await caret(p, '## A section'); await t.type(null, ADDED); await together(t, q);
  t.has(await text(q, '#sheet'), 'Added above the block', 'a paragraph typed above what is being read is drawn too');
  t.near(await top(), was, 4, 'and what is being read stays where it is');
  // back to the text
  const now = await t.see(() => document.querySelector('#src').value);
  await caret(p, '');
  await twice(t, q, '#sheet p', 'apple', 2, 'Second paragraph');
  t.eq(await chosen(p), ['apple', where(now, 'Second paragraph', 'apple', 2)], 'a double-click there selects the word in the text as it is now: the third “apple”');
  t.has(await t.see(() => document.title), /^↩/, 'and the editor\'s window says that it has been led there');
  await twice(t, q, '#sheet p', 'دوباره', 0, 'دوست من');
  t.eq((await chosen(p))[0], 'دوباره', 'a Persian word, right to left, too');
  await caret(p, '');
  await twice(t, q, '#sheet h1', 'Live');
  t.eq((await chosen(p))[0], 'Live', 'and the title');
  t.eq(threw.splice(0), [], 'the other window throws no error');
});
page('two previews, and an editor that is closed', at('the preview, alone'), async t => {
  const say = q => text(q, '#live-say'), p = t.page;
  await t.move(5000);
  t.has(await say(p), 'No editor tab is open', 'a preview with no editor says so');
  t.has(await t.text('#live-editor'), 'Open the editor', 'and offers to open one');
  const editor = await another(t, `/studio/doc/${t.notes.doc}/edit`), second = await another(t, live(t));
  await together(t, editor, second);
  t.eq([/From the editor/.test(await say(p)), /From the editor/.test(await say(second))], [true, true], 'an editor opened, both previews are drawn from it');
  await second.close(); await together(t, editor);
  t.has(await say(p), 'From the editor tab', 'one preview closed is not the editor closed: the other says nothing of it');
  const third = await another(t, live(t));
  await together(t, editor, third);
  await editor.close({runBeforeUnload: false}); await together(t, third);
  const both = async () => [/editor tab was closed/.test(await say(p)), /editor tab was closed/.test(await say(third))];
  t.eq(await both(), [true, true], 'the editor closed, both say so');
  await t.move(7000); await together(t, third);
  t.eq(await both(), [true, true], 'and go on saying so: neither takes the other for the editor');
  t.eq(threw.splice(0), [], 'none of the windows throws an error');
});
page('the document\'s page as it is read', at('the document read'), async t => t.eq([await t.shown('#livebar'), await t.shown('#btn-build'), await t.see(() => !!window.StudioLive)], [false, true, false], 'opened as ever, it has nothing of the preview in it'));

/* ---------------- the choice */
page('the choice of the preview\'s place, kept and changed', at('the editor', {storage: {[KEY]: '1'}}), async t => {
  const own = async () => [await t.see(() => document.querySelector('.split').classList.contains('own-tab')), await t.shown('.preview-pane'), await t.shown('#editor-livebar')];
  let q = null;
  t.page.on('popup', w => { q = w; });
  t.eq([await own(), await t.shown('#editor-live-here')], [[true, false, true], true], 'an editor opened again has it where it was left, and can put it back');
  t.has(await t.text('#editor-livebar'), 'not open', 'and says that the other window is not open');
  await t.see(() => ParsehGear.mounted().open('editor')); await t.settle();
  const G = '.pg-panel [data-pg-group="editor"] ', sw = G + '[data-pg-row="tab"] [role=switch]';
  t.eq(await t.see(g => [...document.querySelectorAll(g + '.pg-row')].filter(r => !r.hidden).map(r => r.getAttribute('data-pg-row')), G), ['dir', 'tab', 'opentab'], 'the ⚙ has the same choice, and a button that opens the window');
  t.eq(await t.attr(sw, 'aria-checked'), 'true', 'turned on');
  await t.press(sw);
  t.eq([await t.attr(sw, 'aria-checked'), await own()], ['false', [false, true, false]], 'turned off, the preview is beside the text again');
  await t.press(sw);
  await together(t, q);
  t.eq([await t.attr(sw, 'aria-checked'), await own(), await q.evaluate(() => location.pathname + location.search)], ['true', [true, false, true], live(t)], 'turned on, the window opens on the document\'s page');
  await t.see(() => ParsehGear.mounted().close()); await t.settle();
  await t.press('#editor-live-here');
  t.eq([await own(), await t.see(k => localStorage.getItem(k), KEY)], [[false, true, false], '0'], 'one press in the editor puts it back, and that is kept');
});
page('the preview elsewhere, on a narrow screen', at('the editor', {form: 'phone', storage: {[KEY]: '1'}}), async t => {
  const b = await t.see(() => [...document.querySelectorAll('#editor-livebar button')].filter(b => b.getClientRects().length).map(b => b.getBoundingClientRect().right - innerWidth));
  t.eq([b.length, b.filter(x => x > 0).length, await t.sideways() <= 0], [2, 0, true], 'both buttons of the line are on the screen, and nothing goes past the sides');
  t.eq([await t.shown('.preview-pane'), await t.shown('#src')], [false, true], 'and the text has the screen');
});
page('a document never saved', at('the editor'), async t => {
  await t.open('/studio/new');
  t.eq(await t.shown('#pv-own-tab'), false, 'has no page yet, so no window is offered for it');
  await t.see(() => ParsehGear.mounted().open('editor')); await t.settle();
  t.eq(await t.see(() => [...document.querySelectorAll('.pg-panel [data-pg-group="editor"] .pg-row')].filter(r => !r.hidden).map(r => r.getAttribute('data-pg-row'))), ['dir'], 'nor in the ⚙');
});

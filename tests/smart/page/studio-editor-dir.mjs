// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DIRECTION THE STUDIO'S SOURCE IS WRITTEN IN (editor.js applyEditorDir, "⇤ RTL editor"): the prose language's own till the
   button says otherwise, the face it is drawn in, the two panes lined up, writing from the right.  What the server says of each
   language: tests/test_studio_editor_dir.py.  Scene: scenes/studio-editor-dir.py. */
import { page } from '../stage.mjs';

const S = {scene: 'studio/direction'}, RTL = ['rtl', 'right', 'Vazirmatn', '⇥ LTR editor'], LTR = ['ltr', 'start', 'ui-monospace', '⇤ RTL editor'];
// which way the source goes, from which side, in which face, and what the button offers
const source = t => t.see(() => { const e = document.querySelector('#src'), c = getComputedStyle(e); return [c.direction, c.textAlign, c.fontFamily.split(',')[0].replace(/["']/g, '').trim(), document.querySelector('#btn-editor-dir').textContent]; });
const kept = t => t.see(() => Object.fromEntries(Object.entries(localStorage).filter(([k]) => k.startsWith('parseh_editor_dir:')).map(([k, v]) => [k.split(':')[1], v])));
const words = t => t.see(() => document.querySelector('#src').value);
const sheet = t => t.see(() => document.querySelector('#sheet').innerHTML);
const edit = (t, name) => t.open(`/studio/doc/${t.notes[name]}/edit`);
const turn = t => t.press('#btn-editor-dir');
// (the preview is drawn again once the writing has paused)
const paused = t => t.move(1500);
const write = async (t, from, to) => { await t.fill('#src', (await words(t)).replace(from, to)); await paused(t); };
/* the faces the source's text is really drawn in, as the browser that draws it says: a face that is named and did not come is not
   among them.  (The text of a textarea is in a root of the browser's own.) */
async function drawnIn(t) {
  await t.cdp.send('DOM.enable');
  await t.cdp.send('CSS.enable');
  const {root} = await t.cdp.send('DOM.getDocument', {depth: -1, pierce: true});
  const find = n => n.nodeName === 'TEXTAREA' && (n.attributes || []).join(' ').includes('id src') ? n : [...(n.children || []), ...(n.shadowRoots || [])].reduce((f, c) => f || find(c), null);
  const {fonts} = await t.cdp.send('CSS.getPlatformFontsForNode', {nodeId: find(root).shadowRoots[0].children.find(c => c.nodeName === 'DIV').nodeId});
  return fonts.filter(f => f.isCustomFont).map(f => f.familyName);
}

page('which way the source goes: the prose decides', S, async t => {
  for (const [name, want] of [['Persian', RTL], ['Arabic', ['rtl', 'right', 'Noto Naskh Arabic', '⇥ LTR editor']], ['English', LTR], ['Japanese', LTR]]) {
    await edit(t, name);
    t.eq([await source(t), await kept(t)], [want, {}], `${name}: the source goes the way its prose is written, in a face for it, and nothing is kept`);
    const faces = await drawnIn(t);
    if (want[0] === 'rtl') t.has(faces.join(), want[2], `${name}: and that is the face its letters are drawn in`);
    else t.eq(faces, [], `${name}: its letters are the computer's own monospace`);
    t.has(await t.attr('#btn-editor-dir', 'title'), `The source is written ${want[0] === 'rtl' ? 'right to left' : 'left to right'}. Click to write it`, `${name}: the button says how it is written now`);
    t.eq(await t.see(() => { const e = document.querySelector('#sheet'); return [getComputedStyle(e).direction, e.getAttribute('dir')]; }), ['ltr', null], `${name}: the preview keeps its own direction`);
  }
});
page('the button turns it, and the document remembers', S, async t => {
  await edit(t, 'English');
  const was = await sheet(t);
  await turn(t);
  t.eq(await source(t), RTL, 'English prose turned: from the right, in the face of the Persian it teaches');
  t.has((await drawnIn(t)).join(), 'Vazirmatn', 'which is what it is drawn in');
  t.eq([await sheet(t) === was, await t.see(() => document.activeElement.id), await kept(t)], [true, 'src', {[t.notes.English]: 'rtl'}], 'the preview is as it was, the writing goes on in the source, the choice is kept');
  await t.reload();
  t.eq(await source(t), RTL, 'opened again it is as it was left');
  await turn(t);
  await t.reload();
  t.eq([await source(t), await kept(t)], [LTR, {[t.notes.English]: 'ltr'}], 'turned back, that is kept too');
  await edit(t, 'Persian');
  await turn(t);
  await t.reload();
  t.eq((await source(t))[0], 'ltr', 'a Persian document turned left to right stays so');
  await edit(t, 'Japanese');
  await turn(t);
  t.eq(await source(t), ['rtl', 'right', 'ui-monospace', '⇥ LTR editor'], 'with no language of the page written from the right, it is turned in the monospace');
});
page('the two panes line up, whichever way it goes', S, async t => {
  await edit(t, 'Persian');
  for (const way of ['rtl', 'ltr']) {
    if (way === 'ltr') await turn(t);
    const line = await t.see(() => {
      const src = document.querySelector('#src'), all = [...document.querySelectorAll('#sheet [data-src-line]')], line = +all[Math.floor(all.length / 2)].dataset.srcLine;
      src.scrollTop = parseFloat(src.style.paddingTop) + document.querySelector('.src-mirror').children[line].offsetTop / 20 * parseFloat(src.style.lineHeight) - src.clientHeight * 0.35;
      return line;
    });
    await t.settle();
    const a = await t.see(line => {
      const src = document.querySelector('#src'), m = document.querySelector('.src-mirror'), c = getComputedStyle(src), d = getComputedStyle(m), lh = parseFloat(src.style.lineHeight), p = document.querySelector('.preview-scroll');
      return {same: [c.direction, d.direction, c.fontFamily === d.fontFamily, getComputedStyle(m.firstElementChild).unicodeBidi === c.unicodeBidi], lh, counted: parseFloat(src.style.paddingTop) + m.scrollHeight / 20 * lh + parseFloat(c.paddingBottom), real: src.scrollHeight,
        want: p.clientHeight * 0.35, got: document.querySelector(`#sheet [data-src-line="${line}"]`).getBoundingClientRect().top - p.getBoundingClientRect().top};
    }, line);
    t.eq(a.same, [way, way, true, true], `${way}: the rows are counted in the direction and the face the source has`);
    t.near(a.counted, a.real, a.lh / 2, `${way}: and there are as many as are counted`);
    t.near(a.got, a.want, 4, `${way}: a line scrolled to has its block beside it`);
  }
});

/* where a press at one end of a line puts the cursor, counted from the line's start */
async function cursor(t, line, side) {
  const at = await t.see(([line, side]) => {
    const e = document.querySelector('#src'), lines = e.value.split('\n'), i = lines.indexOf(line), c = getComputedStyle(e), lh = parseFloat(c.lineHeight), y = parseFloat(c.paddingTop) + document.querySelector('.src-mirror').children[i].offsetTop / 20 * lh;
    e.scrollTop = Math.max(0, y - e.clientHeight / 3);
    const r = e.getBoundingClientRect();
    return {start: lines.slice(0, i).join('\n').length + (i ? 1 : 0), y: r.top + e.clientTop + y - e.scrollTop + lh / 2,
      x: side === 'right' ? r.left + e.clientLeft + e.clientWidth - parseFloat(c.paddingRight) - 2 : r.left + e.clientLeft + parseFloat(c.paddingLeft) + 2};
  }, [line, side]);
  await t.settle();
  await t.page.mouse.click(at.x, at.y);
  await t.settle();
  return await t.see(() => document.querySelector('#src').selectionStart) - at.start;
}
/* the parts of a line from the right: a textarea gives no box for a letter, so the line is laid out again in a copy of it */
const fromTheRight = (t, line, parts) => t.see(([line, parts]) => {
  const e = document.querySelector('#src'), c = getComputedStyle(e), r = e.getBoundingClientRect(), copy = document.createElement('div');
  for (const p of ['direction', 'unicodeBidi', 'fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'lineHeight', 'letterSpacing', 'wordSpacing', 'textAlign', 'tabSize', 'whiteSpace', 'overflowWrap', 'wordBreak', 'paddingLeft', 'paddingRight']) copy.style[p] = c[p];
  Object.assign(copy.style, {position: 'fixed', left: r.left + 'px', top: r.top + 'px', width: e.clientWidth + 'px', boxSizing: 'border-box'});
  copy.textContent = line;
  document.body.append(copy);
  const range = document.createRange(), x = p => { const i = p === '.' ? line.lastIndexOf('.') : line.indexOf(p); range.setStart(copy.firstChild, i); range.setEnd(copy.firstChild, i + p.length); const b = range.getBoundingClientRect(); return b.left + b.width / 2; };
  const out = [...parts].sort((a, b) => x(b) - x(a));
  copy.remove();
  return out;
}, [line, parts]);
page('lines written from the right', S, async t => {
  await edit(t, 'Persian');
  for (const [line, what, parts] of [
    ['prompt: این واژه را به یاد بسپارید.', 'a key and a Persian sentence, its full stop on the left where it ends', ['prompt', 'این', '.']],
    ['meaning: بلند شدن، درآوردن', 'a key and Persian words', ['meaning', 'بلند']],
    ['## درس 1', 'a heading', ['##', 'درس']],
    [':::exercise flashcard', 'a line of Latin letters alone', [':::', 'exercise']],
    ['context: The plane took off at six.', 'an English sentence, itself read from the left', ['six', 'context', '.']],
    ['title: English for Persians', 'the head of the page', null]]) {
    t.eq([await cursor(t, line, 'right'), await cursor(t, line, 'left')], [0, line.length], `${what}: a press at its right is at its start, at its left at its end`);
    if (parts) t.eq(await fromTheRight(t, line, parts), parts, `${what}: its parts stand in their order from the right`);
  }
  t.eq(await cursor(t, t.notes.para, 'right'), 0, 'a paragraph of several rows starts at the right');
});
page('writing from the right', S, async t => {
  await edit(t, 'Persian');
  const NEW = 'سلام دنیا، این یک آزمایش است.', end = async () => (await words(t)).slice(-(NEW.length + 2)), shown = () => t.text('#sheet');
  await t.see(() => { const e = document.querySelector('#src'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); });
  await t.type('', '\n\n' + NEW);
  await paused(t);
  t.eq(await end(), '\n\n' + NEW, 'what is typed at the end is there');
  t.has(await shown(), NEW, 'and in the preview');
  await t.press('#ins-guill');
  t.eq([await end(), await t.see(() => { const e = document.querySelector('#src'); return e.value.length - e.selectionStart; })], [NEW + '«»', 1], 'the quotation marks go in at the cursor, the cursor between them');
  const bare = '\n\n' + NEW, quoted = NEW + '«»';
  await t.press('#btn-undo');
  const undone = await end();
  await t.press('#btn-redo');
  t.eq([undone, await end()], [bare, quoted], 'Undo takes them out, Redo puts them back');
  await t.see(() => document.querySelector('#src').focus());
  await t.key('Control+z');
  const again = await end();
  await t.key('Control+y');
  t.eq([again, await end()], [bare, quoted], 'and so do the keys');
  await t.key('Control+End');
  await t.see(b64 => {
    const e = document.querySelector('#src'), d = new DataTransfer();
    d.items.add(new File([Uint8Array.from(atob(b64), c => c.charCodeAt(0))], 'dot.png', {type: 'image/png'}));
    for (const type of ['dragover', 'drop']) e.dispatchEvent(new DragEvent(type, {dataTransfer: d, bubbles: true, cancelable: true}));
  }, 'iVBORw0KGgoAAAANSUhEUgAAADwAAAAoCAIAAAAt2Q6oAAAAO0lEQVR42u3OQQkAAAgEsItjOjMZ1RQ+hMECLNXzTqSlpaWlpaWlpaWlpaWlpaWlpaWlpaWlpaWlpS8tUIta5t7QVXgAAAAASUVORK5CYII=');
  await t.settle();
  await paused(t);
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet img')].filter(i => i.src.endsWith('/images/dot.png')).map(i => i.naturalWidth)), [60], 'a picture dropped on it is kept, named in the text and shown');
  await t.press('#btn-save');
  t.has(await t.text('#toast'), 'Saved', 'it is saved');
  const saved = await t.see(p => fetch(p).then(r => r.text()), `/studio/download/${t.notes.Persian}/md`);
  t.eq([NEW + '«»', 'images/dot.png'].filter(w => !saved.includes(w)), [], 'with all that was written');
});
page('another prose language typed', S, async t => {
  await edit(t, 'English');
  await write(t, /^lang: en$/m, 'lang: fa');
  t.eq([await source(t), await kept(t)], [RTL, {}], 'the source follows it, and nothing is kept');
  t.has((await drawnIn(t)).join(), 'Vazirmatn', 'and is drawn in the face of that language');
  await write(t, /^lang: fa$/m, 'lang: en');
  t.eq(await source(t), LTR, 'typed back, it is as before');
  await turn(t);
  await write(t, /^lang: en$/m, 'lang: it');
  t.eq((await source(t))[0], 'rtl', 'once chosen by the button, the choice stands');
});
page('a new document', S, async t => {
  t.page.on('dialog', d => d.accept());                     // leaving a page written in
  const own = () => t.see(() => (history.state || {}).editorDir || null);
  await t.open('/studio/new?target=fa');
  t.eq((await source(t))[0], 'ltr', 'it goes the way its starter is written');
  await turn(t);
  t.eq([await source(t), await own(), await kept(t)], [RTL, 'rtl', {}], 'turned, the choice is this page\'s, not every new document\'s');
  await t.reload();
  t.eq((await source(t))[0], 'rtl', 'opened again it has it');
  await write(t, /^title:.*$/m, 'title: A new one');
  await t.press('#btn-save');
  const id = await t.see(() => location.pathname.split('/')[3]);
  t.eq([await t.see(() => /\/doc\/[^/]+\/edit$/.test(location.pathname)), (await source(t))[0], await kept(t)], [true, 'rtl', {[id]: 'rtl'}], 'saved, the choice is the document\'s own');
  await t.open('/studio/new?target=it');
  t.eq([(await source(t))[0], await own()], ['ltr', null], 'the next new document starts from its own prose');
  await write(t, /^lang:.*$/m, 'lang: fa');
  t.eq((await source(t))[0], 'rtl', 'and follows the language typed');
  await turn(t);
  t.eq([(await source(t))[0], await own()], ['ltr', 'ltr'], 'till it is turned');
  await t.open('/studio/new?target=fa');
  await write(t, /^lang:.*$/m, 'lang: fa');
  t.eq([(await source(t))[0], await own(), Object.keys(await kept(t))], ['rtl', null, [id]], 'which the one after it does not take over');
});
page('the fields of an exercise have a direction of their own', S, async t => {
  await edit(t, 'Persian');
  await t.press('details.dropdown:has(#btn-exercise) > summary');
  await t.press('#btn-exercise');
  await t.see(() => { [...document.querySelectorAll('.ex-type')].find(e => e.textContent.includes('Embedded vocabulary flashcard')).id = 'a-card'; });
  await t.press('#a-card');
  const field = () => t.see(() => { const e = document.querySelector('.ex-form-modal .ex-dir-field textarea, .ex-form-modal .ex-dir-field input[type=text]'); return [e.dir, getComputedStyle(e).direction]; });
  t.eq((await field())[0], 'auto', 'a field goes the way of what is typed in it');
  await t.press('.ex-form-modal .ex-dir-field .ex-text-direction');
  t.eq([(await field())[1], (await source(t))[0]], ['rtl', 'rtl'], 'its own button turns it, and not the source');
});
page('the direction on a phone', {...S, form: 'mobile'}, async t => {
  await edit(t, 'Persian');
  const b = await t.box('#btn-editor-dir');
  t.eq([(await source(t))[0], b.left >= 0 && b.right <= b.W && b.top >= 0 && b.bottom <= b.H, await t.sideways() <= 0], ['rtl', true, true], 'the source goes from the right, the button is on the screen, nothing is wider than it');
  await t.press('#btn-editor-dir', {scroll: false});
  t.eq([(await source(t))[0], await kept(t)], ['ltr', {[t.notes.Persian]: 'ltr'}], 'a tap turns it');
});

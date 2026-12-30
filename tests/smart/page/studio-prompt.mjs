// SPDX-License-Identifier: GPL-3.0-or-later
/* THE STUDIO'S PROMPT PAGE, AND THE DIALOG THAT ASKS FOR EXERCISES (static/promptpick.js, app.js initPrompt, editor.js
   exercisePrompt): the boxes that say what the model is taught, the ready-made choices, the level, the length, the scheme of
   the transliteration, the sizes, the copy.  What is drawn is held against what the server answers at that moment: no name,
   size, count or list is written here.  What the prompt says: tests/test_prompts.py.  Scenes: scenes/studio-prompt.py. */
import { page } from '../stage.mjs';

const said = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',') + ' characters';
const ends = s => s.replace(/\n*$/, '\n');
const shown = r => r.boxes.filter(b => b.shown).map(b => b.id);
const route = (t, target = 'fa', o = {}) => t.get(`/studio/api/prompt?target=${target}` + Object.entries(o).map(([k, v]) => `&${k}=${v}`).join(''));
const clip = t => t.see(() => navigator.clipboard.readText());
const asked = (t, from = 0) => t.asked.slice(from).filter(a => /\/api\/prompt\?/.test(a.path)).map(a => decodeURIComponent(a.path.split('?')[1]));
// a panel of boxes as it is drawn: the page's, or the dialog's
const panel = (t, root = '#prompt-boxes') => t.see(root => {
  const m = document.querySelector(root), at = (l, s) => l.querySelector(s).textContent;
  const item = l => ({id: l.dataset.box || l.dataset.type, name: at(l, '.pp-name'), line: at(l, '.pp-says'), group: l.closest('fieldset').dataset.group,
    said: at(l, '.pp-size'), on: l.querySelector('input').checked, off: l.querySelector('input').disabled && l.classList.contains('pp-off'), why: at(l, '.pp-offwhy')});
  return {boxes: [...m.querySelectorAll('[data-box]')].map(item), types: [...m.querySelectorAll('[data-type]')].map(item),
    groups: [...m.querySelectorAll('.pp-group legend')].map(l => l.textContent),
    presets: [...m.querySelectorAll('.pp-preset')].map(b => [b.dataset.preset, b.textContent]),
    chosen: [...m.querySelectorAll('.pp-preset[aria-pressed=true]')].map(b => b.dataset.preset)};
}, root);
const on = async (t, root) => (await panel(t, root)).boxes.filter(b => b.on).map(b => b.id);
const drawn = r => r.boxes.filter(b => b.shown).map(b => [b.id, b.name, b.line, b.group, said(b.chars)]);
const seen = list => list.map(b => [b.id, b.name, b.line, b.group, b.said]);
const text = t => t.see(() => document.querySelector('#prompt-text').value);
const size = (t, words) => t.see(w => ParsehLLMRow.promptSize(w), words);
const box = id => `#prompt-boxes [data-box="${id}"] .pp-name`;
// the boxes ticked by hand till they are these
const tick = async (t, ids) => { for (const b of (await panel(t)).boxes) if (b.on !== ids.includes(b.id)) await t.press(box(b.id)); };

/* ---------------- the page */
page('the prompt, opened', {scene: 'studio/prompt', open: true}, async t => {
  const r = await route(t), p = await panel(t), lesson = r.presets.find(x => x.default);
  t.eq(asked(t).length, 1, 'the prompt is asked for once');
  t.eq(seen(p.boxes), drawn(r), 'every box Persian can use is there, with its name, its line, its group and its size in words');
  t.eq(p.groups, [...new Set(r.boxes.filter(b => b.shown).map(b => b.group))], 'each group has its heading, once');
  t.eq(p.boxes.map(b => b.id).indexOf('colourparts') - p.boxes.map(b => b.id).indexOf('colours'), 1, 'colour inside a word stands right after the colour marks');
  t.eq(p.presets, r.presets.map(x => [x.id, x.name]), 'the ready-made choices are there by name');
  t.eq([p.boxes.filter(b => b.on).map(b => b.id), p.chosen], [shown(r).filter(id => lesson.boxes.includes(id)), [lesson.id]], 'a lesson is what is chosen, and its boxes are ticked');
  t.eq(await t.see(() => { const w = document.querySelector('#prompt-boxes .pp-why'), g = document.querySelector('#prompt-boxes .pp-group'); return [['not tick', 'reserved', 'by accident'].filter(x => w.textContent.includes(x)).length, w.getBoundingClientRect().bottom <= g.getBoundingClientRect().top]; }),
    [3, true], 'a line above the boxes says that what is not ticked is still named, so that it is not written by accident');
  t.eq(await text(t), ends(r.prompt), 'the prompt is in the box');
  const s = await size(t, r.prompt), total = await t.text('#prompt-boxes .pp-total');
  t.has(total, s.line, 'its length is said under the boxes');
  t.has(total, said(r.always_chars), 'with how much of it is there whatever is ticked');
  t.has(await t.text('#llm-row .llmrow-size'), s.line, 'and the same length beside the copy');
  const hint = await t.attr('#question', 'placeholder');
  t.has(hint, 'hot and cold', 'the question has an example');
  t.lacks(hint, /Persian|Italian|Farsi|italiano/i, 'which is of no one language');
  t.eq([await t.see(() => ['btn-edit-prompt', 'btn-save-prompt', 'btn-cancel-edit', 'btn-reset-prompt'].filter(i => document.getElementById(i))), await t.see(() => document.querySelector('#prompt-text').readOnly)], [[], true],
    'the box is to be read: a prompt of one\'s own is written from the menu alone');
});
page('a box ticked, and the ready-made choices', {scene: 'studio/prompt', open: true}, async t => {
  const r = await route(t), was = await text(t), lesson = r.presets.find(x => x.default), more = r.boxes.find(b => b.shown && !lesson.boxes.includes(b.id));
  const total = () => t.see(() => Number(document.querySelector('#prompt-boxes .pp-total').dataset.chars)), before = await total();
  await t.press(box(more.id));
  t.eq(await text(t), ends((await route(t, 'fa', {boxes: [...lesson.boxes, more.id]})).prompt), 'a box ticked: the prompt teaches it too');
  t.near((await total()) - before, more.chars, more.chars * 0.3, 'and is longer by what the box says');
  t.eq((await panel(t)).chosen, [], 'no ready-made choice is shown as chosen');
  await t.press(box(more.id));
  t.eq([await text(t) === was, await total(), (await panel(t)).chosen], [true, before, [lesson.id]], 'unticked: all is as it was, and the lesson is chosen again');
  for (const p of r.presets) {
    await t.press(`#prompt-boxes [data-preset="${p.id}"]`);
    const now = await panel(t);
    t.eq([now.boxes.filter(b => b.on).map(b => b.id), now.chosen, await text(t) === ends((await route(t, 'fa', {boxes: p.boxes})).prompt)],
      [shown(r).filter(id => p.boxes.includes(id)), [p.id], true], `“${p.name}” ticks its boxes, is the one chosen, and gives its prompt`);
    if (!p.boxes.length) t.eq(await total(), r.always_chars, 'with nothing ticked, what is left is as long as was said');
  }
});
page('a prompt that is slow to come', {scene: 'studio/prompt', open: true}, async t => {
  const r = await route(t), lesson = r.presets.find(x => x.default).boxes, copy = () => t.see(() => { const b = document.querySelector('#llm-row .llmrow-copy'); return [b.disabled, b.title]; });
  const slow = t.holdAnswer(/GET \/studio\/api\/prompt\?.*boxes=(?!.*latex).*math/, {early: true});
  await t.press(box('math'), {settle: false});
  t.eq((await copy())[0], true, 'at once the prompt of before is no more to be copied');
  t.has((await copy())[1], 'being made again', 'and the button says why');
  await t.move(200);
  t.eq(slow.seen, 1, 'the prompt is on its way');
  await t.press(box('latex'), {settle: false});
  await t.move(200);
  // (while one answer is held the stage does not wait for another: the copy given back says that it has come)
  await t.page.locator('#llm-row .llmrow-copy:enabled').getAttribute('class');
  const both = ends((await route(t, 'fa', {boxes: [...lesson, 'math', 'latex']})).prompt);
  t.eq([await text(t) === both, (await copy())[0]], [true, false], 'the prompt for the last choice comes first: it is shown, and can be copied');
  await t.see(() => { const e = document.querySelector('#prompt-text'), d = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value'); window.__put = 0;
    Object.defineProperty(e, 'value', {configurable: true, get() { return d.get.call(this); }, set(v) { window.__put++; d.set.call(this, v); }}); });
  await slow.go();
  t.eq([await t.see(() => window.__put), await text(t) === both, (await on(t)).filter(id => id === 'math' || id === 'latex')], [0, true, ['math', 'latex']], 'the late one, made for the choice before, is never shown');
});
page('the prompt, language by language', {scene: 'studio/prompt', open: true}, async t => {
  const have = {}, scheme = () => t.see(() => { const o = document.querySelector('.pp-under .llmrow-opt[data-option=translit]'), s = o && o.querySelector('select'); return o && [o.textContent.split(':')[0], [...s.options].map(x => [x.value, x.textContent]), s.value]; });
  for (const code of ['it', 'ja', 'zh', 'ar', 'fa']) {
    await t.choose('#prompt-target', code);
    const r = await route(t, code), o = r.options.find(x => x.name === 'translit');
    have[code] = (await panel(t)).boxes.map(b => b.id);
    t.eq([have[code], await text(t) === ends(r.prompt)], [shown(r), true], `${code}: the boxes it can use, and its prompt`);
    t.eq(await scheme(), o ? [o.label, o.choices.map(c => [c.id, c.label]), o.value || o.choices[0].id] : null, `${code}: ${o ? 'the schemes of its transliteration, by its own word for it' : 'no scheme to choose'}`);
  }
  t.eq(['rtl', 'reading'].map(b => Object.keys(have).filter(c => have[c].includes(b)).sort()), [['ar', 'fa'], ['ja']], 'right-to-left lines are for Persian and Arabic, reading marks for Japanese');
  await t.choose('#prompt-target', 'ja');
  await tick(t, ['reading', 'math']);
  await t.choose('.pp-under .llmrow-opt select', 'ipa');
  const want = (await route(t, 'ja', {boxes: 'reading,math', translit: 'ipa'})).prompt;
  t.eq(await text(t), ends(want), 'IPA chosen for Japanese: the prompt asks for it');
  t.has(want.split('\n')[0], '· IPA', 'and says so in its first line');
  await t.choose('#prompt-target', 'fa');
  t.eq([await on(t), (await scheme())[2]], [['math'], 'classic'], 'in Persian the reading marks are not there, and the scheme is its own');
  await t.choose('#prompt-target', 'ja');
  t.eq([await on(t), (await scheme())[2]], [['reading', 'math'], 'ipa'], 'back in Japanese both are as they were left');
});
page('level, length, a question, and the copy; the page opened again', {scene: 'studio/prompt', open: true, allow: ['clipboard-read', 'clipboard-write']}, async t => {
  const r = await route(t), options = s => t.see(s => [...document.querySelector(s).options].map(o => [o.value, o.textContent]), s), picked = () => t.see(() => ['#prompt-level', '#prompt-length'].map(s => document.querySelector(s).value));
  t.eq([await options('#prompt-level'), await options('#prompt-length')], [r.levels, r.lengths].map(l => l.map(x => [x.id, x.name])), 'the levels and the lengths are offered');
  t.eq(await picked(), ['', ''], 'neither is said at first');
  const mine = shown(r).filter(id => ['vocab', 'math', 'forms'].includes(id)), level = r.levels[2].id, length = r.lengths[2].id;
  await tick(t, mine);
  await t.choose('#prompt-level', level);
  await t.choose('#prompt-length', length);
  const want = ends((await route(t, 'fa', {boxes: mine, level, length})).prompt), q = 'The words for hot and cold: uses, registers, opposites.';
  t.eq(await text(t), want, 'both go into the prompt');
  await t.press('#llm-row .llmrow-copy');
  t.eq(await clip(t), want, 'the copy is what the box shows');
  await t.fill('#question', q);
  await t.press('#llm-row .llmrow-copy');
  t.eq(await clip(t), want + '\n' + q + '\n', 'a question written is copied after it');
  t.has(await t.text('#llm-row .llmrow-say'), /^copied/, 'which is said');
  t.has(await t.text('#llm-row .llmrow-size'), (await size(t, want + '\n' + q + '\n')).line, 'and the length is that of both');
  let from = t.asked.length;
  await t.reload();
  t.eq([await on(t), await picked(), await text(t) === want, (await panel(t)).chosen], [mine, [level, length], true, []], 'opened again: the boxes, the level, the length and the prompt are as they were');
  t.eq(asked(t, from).length, 1, 'asked for once, as they were');
  await t.press('#prompt-boxes [data-preset=none]');
  await t.reload();
  t.eq([await on(t), (await panel(t)).chosen], [[], ['none']], 'nothing ticked is a choice too: opened again, still nothing');
});
page('a browser that keeps nothing', {scene: 'studio/prompt'}, async t => {
  await t.page.addInitScript(() => Object.defineProperty(window, 'localStorage', {get() { throw Error('storage is refused'); }}));
  await t.open('/studio/prompt');
  t.eq((await panel(t)).chosen, ['lesson'], 'the page opens with a lesson');
  await t.press(box('math'));
  t.ok((await on(t)).includes('math'), 'a box can be ticked');
  await t.reload();
  t.eq((await panel(t)).chosen, ['lesson'], 'opened again, it is forgotten and nothing broke');
});
page('what was kept by a Parseh that had other boxes', {scene: 'studio/prompt', open: true, refusals: [/api\/prompt\?.*never-had/],
  storage: {parseh_prompt_boxes: '["vocab","a-box-this-version-never-had","tables"]', parseh_prompt_level: '"a-level-of-the-past"'}}, async t => {
  t.eq([await on(t), await t.see(() => document.querySelector('#prompt-level').value)], [['vocab', 'tables'], ''], 'the boxes there still are, are ticked; a level that is gone is not said');
  t.eq(await text(t), ends((await route(t, 'fa', {boxes: 'vocab,tables'})).prompt), 'the prompt is for those');
  t.eq(await t.see(() => { const e = document.querySelector('#toast.err'); return !!e && !e.hidden && e.getClientRects().length > 0; }), false, 'and no error is said');
});
page('a prompt of one\'s own', {scene: 'studio/prompt: one of your own, copied whole', open: true}, async t => {
  const was = await text(t);
  await t.see(() => [...document.querySelectorAll('#llm-row .llmrow-pbtn')].find(b => /new/i.test(b.textContent)).setAttribute('id', 'new-one'));
  await t.press('#new-one');
  t.eq([await t.shown('#llm-row .llmrow-editor'), (await panel(t)).boxes.filter(b => b.off).length, await t.count('#prompt-boxes .pp-preset:disabled')], [true, 0, 0], 'while one is being written the page\'s boxes can still be ticked');
  await t.see(() => [...document.querySelectorAll('#llm-row .llmrow-editor button')].find(b => /close/i.test(b.textContent)).setAttribute('id', 'close-it'));
  await t.press('#close-it');
  t.eq([await t.count('#llm-row .llmrow-editor'), await text(t) === was], [0, true], 'closed: the prompt is as it was');
  await t.choose('#llm-row .llmrow-pm select', t.notes.prompt);
  const p = await panel(t);
  t.has(await text(t), 'Write me a poem.', 'one in place of Parseh\'s, chosen: it is what is shown');
  t.all(p.boxes, b => b.off && b.said === '' && b.why === '', 'the boxes, which would change nothing in it, are greyed, with no size');
  t.has(await t.text('#prompt-boxes .pp-busy'), 'these boxes change nothing', 'and why is said once above them');
  t.eq(await t.count('#prompt-boxes .pp-preset:not(:disabled)'), 0, 'the ready-made choices are off too');
  await t.press(box(p.boxes[0].id));
  t.eq((await panel(t)).boxes.map(b => b.on), p.boxes.map(b => b.on), 'and a press on a box changes nothing');
});
for (const form of ['desk', 'mobile']) page(`the prompt on the screen: ${form}`, {scene: 'studio/prompt', open: true, form, storage: {parseh_theme: form === 'desk' ? 'sepia' : 'dark'}}, async t => {
  t.eq(await t.see(() => document.body.dataset.theme), form === 'desk' ? 'sepia' : 'dark', `${form}: the page has the colours chosen`);
  t.eq([await t.sideways() <= 1, await t.see(() => [...document.querySelectorAll('#prompt-boxes .pp-box, #prompt-boxes .pp-preset, #prompt-under select, #llm-row button')].filter(e => { const r = e.getBoundingClientRect(); return r.width && (r.left < -0.5 || r.right > document.documentElement.clientWidth + 0.5); }).map(e => e.textContent.slice(0, 30)))], [true, []],
    `${form}: nothing is wider than the screen`);
  t.eq(await t.see(() => [...document.querySelectorAll('#prompt-boxes .pp-box, #prompt-boxes .pp-preset')].filter(e => { e.scrollIntoView({block: 'center'}); const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 12)); return !h || !e.contains(h); }).map(e => e.dataset.box || e.dataset.preset)), [],
    `${form}: no box or choice is covered`);
  t.eq(await t.see(() => { document.querySelectorAll('#prompt-boxes .pp-group')[1].scrollIntoView({block: 'center'}); const r = document.querySelector('#prompt-boxes .pp-total').getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight + 0.5; }), true, `${form}: the length stays in sight while the boxes are being ticked`);
});

/* ---------------- the dialog */
const D = '.ex-prompt-modal', dialog = {scene: 'studio/prompt: the dialog', open: true, allow: ['clipboard-read', 'clipboard-write']};
const opened = async t => { await t.press('details:has(#btn-exercise-prompt) > summary'); await t.press('#btn-exercise-prompt'); };
const source = t => t.see(() => document.querySelector('#src').value);
const forExercises = async (t, more) => t.post('/studio/api/exercise-prompt', {markdown: await source(t), decks: [], ...more});
const copied = async t => { await t.press(D + ' .llmrow-copy'); return clip(t); };
const item = (kind, id) => `${D} [data-${kind}="${id}"] .pp-name`;
page('exercises asked of a chatbot: what the page uses', {...dialog, storage: {parseh_prompt_boxes: '["math","latex"]'}}, async t => {
  await opened(t);
  const r = await forExercises(t), p = await panel(t, D);
  t.eq(seen(p.boxes), drawn(r), 'the boxes are there with their names, lines and sizes, the exercises and the right-to-left rule left out');
  t.eq(p.types.map(x => [x.id, x.name, x.line, x.said]), r.types.map(x => [x.id, x.name, x.line, said(x.chars)]), 'and every type of exercise');
  t.has(p.groups.join('\n'), 'the exercises to ask for', 'the types have a heading');
  t.eq([p.boxes.filter(b => b.on).map(b => b.id), p.types.filter(b => b.on).map(b => b.id)], [shown(r).filter(id => r.preticked.boxes.includes(id)), ['fill-blanks']], 'what the page uses is ticked, not what the prompt page was left with');
  t.eq(['tables', 'colourparts', 'math', 'latex'].map(id => r.preticked.boxes.includes(id)), [true, true, false, false], 'its table and its word coloured in parts among them');
  t.has(await t.text(D + ' .llmrow-size'), (await size(t, r.prompt)).line, 'the length is said before anything is copied');
  t.eq(await copied(t), r.prompt, 'the copy is the prompt');
  await t.press(item('box', 'math'));
  t.eq(await t.see(() => JSON.parse(localStorage.getItem('parseh_prompt_boxes'))), ['math', 'latex'], 'a box ticked here leaves the prompt page\'s own choice alone');
  await t.press(D + ' [data-x=cancel]');
  t.eq(await t.count(`${D}, .pp, .llmrow`), 0, 'Close takes it away');
});
page('exercises asked of a chatbot: other choices', {...dialog}, async t => {
  await opened(t);
  const r = await forExercises(t), boxes = r.preticked.boxes, status = () => t.text(D + ' .ex-copy-status'), from = t.asked.length;
  const lists = await route(t);
  t.eq(await t.texts(D + ' .ex-deck'), ['Persian basics · Persian · 2 cards', 'Persian verbs · Persian · 1 card'], 'the decks of the page\'s language are offered, and no other');
  t.eq(await t.see(D => ['level', 'length'].map(k => [...document.querySelectorAll(`${D} select[data-key=${k}] option`)].map(o => [o.value, o.textContent])), D), [lists.levels, lists.lengths].map(l => l.map(x => [x.id, x.name])), 'and the levels and the lengths');
  await t.press(item('type', 'fill-blanks'));
  t.has(await status(), 'tick at least one exercise type', 'no type left: one is asked for');
  t.eq([t.asked.slice(from).filter(a => /exercise-prompt/.test(a.path)).length, await t.text(D + ' .llmrow-size')], [0, ''], 'no prompt is made, and no length said');
  await t.press(item('type', 'flashcard'));
  t.lacks(await status() + '.', 'tick at least', 'a type ticked: the warning goes');
  t.eq(await copied(t), (await forExercises(t, {boxes, types: ['flashcard']})).prompt, 'and the copy asks for that type alone');
  await t.press(item('box', 'math'));
  t.eq(await copied(t), (await forExercises(t, {boxes: [...boxes, 'math'], types: ['flashcard']})).prompt, 'a box ticked is in the next copy');
  await t.choose(D + ' select[data-key=level]', 'advanced');
  await t.choose(D + ' select[data-key=length]', 'short');
  await t.choose(D + ' .llmrow-opt select', 'ipa');
  await t.press(D + ' .ex-deck input');
  const all = {boxes: [...boxes, 'math'], types: ['flashcard'], level: 'advanced', length: 'short', translit: 'ipa', decks: [await t.see(D => document.querySelector(D + ' .ex-deck input').value, D)]};
  const got = await copied(t);
  t.eq(got, (await forExercises(t, all)).prompt, 'so are the level, the length, the scheme and a deck');
  t.has(got.split('\n')[0], '· IPA', 'the scheme is in its first line');
  t.has(got, 'واژه‌ی 1', 'the words of the deck are in it');
  t.has(await status(), '2 known items from your decks are in it', 'and how many they are is said');
});
for (const [form, h] of [['desk', 800], ['mobile', 700]]) page(`the dialog on the screen: ${form}`, {...dialog, form, storage: {parseh_theme: 'dark'}}, async t => {
  if (form === 'desk') await opened(t);
  else {
    await t.resize(390, h);
    await opened(t);
  }
  t.eq(await t.see(D => { const m = document.querySelector(D).getBoundingClientRect(), b = document.querySelector('.ex-prompt-body');
    const top = s => { const e = document.querySelector(`${D} ${s}`), r = e.getBoundingClientRect(), x = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!x && e.contains(x); };
    return [m.left >= 0 && m.right <= innerWidth && m.top >= 0 && m.bottom <= innerHeight + 0.5, b.scrollHeight > b.clientHeight, top('.llmrow-copy'), top('[data-x=cancel]')]; }, D), [true, true, true, true],
    `${form}: the dialog is whole on the screen, its boxes scroll in it, and the copy and Close stay in reach`);
  t.eq([await t.sideways() <= 1, await t.see(() => document.body.dataset.theme)], [true, 'dark'], `${form}: nothing is wider than the screen, in the dark too`);
});

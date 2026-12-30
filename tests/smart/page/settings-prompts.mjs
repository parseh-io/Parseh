// SPDX-License-Identifier: GPL-3.0-or-later
/* Settings -> Your prompts, Settings -> Skills for your chatbot, and the row beside the studio's prompt that uses both
   (lib/promptspage.py, lib/skillspage.py, lib/llmrow.js).  The store's own rules are tests/test_prompts_store.py and
   fn/settings-prompts.py; the row on every other page is lane 5's. */
import { Buffer } from 'node:buffer';
import { page } from '../stage.mjs';

const at = (name, scene, o, fn) => page('prompts: ' + name, {scene: 'settings/prompts, ' + scene, form: 'desk', open: true, ...o}, fn);
const flat = s => (s || '').replace(/\s+/g, ' ').trim();
/* the card of one prompt, by its name */
const card = (t, name, fn) => t.see(([n, f]) => { const c = [...document.querySelectorAll('.pk')].find(x => x.querySelector('h3').textContent.trim() === n); return c && new Function('c', 'return ' + f)(c); }, [name, fn]);
const names = t => t.texts('.pk h3');
const file = async (t, name, body) => { await t.page.setInputFiles('[data-import]', {name, mimeType: 'application/json', buffer: Buffer.from(body)}); await t.settle(); };

at('none yet', 'none', {}, async t => {
  t.has(flat(await t.text('[data-none]')), 'You have no prompts of your own yet', 'an empty page says so');
  t.has(flat(await t.text('[data-none]')), 'prompt menu beside the button that copies a prompt', 'and where one is made');
  t.has(flat(await t.text('#pr')), 'Import a prompt', 'one can be imported');
  t.has(flat(await t.text('.whomay')), 'Any device that has been let in may keep, import or delete one of these', 'who may is said');
  t.eq([await t.count('[data-lock], .lockline'), await t.count('#pr button:disabled')], [0, 0], 'nothing is locked or dead');
});

at('listed by the place they are for', 'some', {}, async t => {
  t.eq((await t.texts('#pr section h2')).map(flat).slice(0, 5), ["the studio's prompt for a new document1", 'a stretch of a video, glossed by an LLM2', 'a stretch of a book, glossed by an LLM1',
    'Ask LLM, one sentence in the sources2', 'Import a prompt'], 'a section for each place, with how many');
  t.has(flat(await card(t, 'British spellings', 'c.innerText')), 'added after Parseh’s instructions · for every language · 47 characters · changed a moment ago', 'what one is, in one line');
  t.has(flat(await card(t, 'Persian own rules', 'c.innerText')), 'in place of Parseh’s instructions · for Persian only', 'one in place of Parseh’s, for one language');
  t.eq(await card(t, 'قواعد من', '[c.querySelector("h3"), c.querySelector("pre")].map(e => getComputedStyle(e).direction)'), ['rtl', 'rtl'], 'a right-to-left name and text run right to left');
  t.eq(await t.count('.pk details[open]'), 0, 'its words are folded');
  await t.press('.pk summary');
  t.has(await t.text('.pk details[open] pre'), 'اكتب كل شيء بالعربية.', 'until they are asked for');
  const bad = 'a & <b>bold</b> <img src=x onerror=alert(1)>';
  t.has(await names(t), bad, 'a name with tags in it is drawn as it was written');
  t.has(await card(t, bad, 'c.querySelector("pre").textContent'), 'Say "hi" & </script><script>alert(1)</script> <img src=x onerror=alert(2)>', 'and so are its words');
  t.eq(await t.count('#pr img, #pr b, #pr script'), 0, 'none of it is an element');
});

at('Delete asks', 'two', {refusals: [/prompts\/delete/]}, async t => {
  await t.see(() => document.querySelector('[data-delete]').focus()); await t.key('Enter');
  t.has(flat(await t.text('.sure')), 'Delete British spellings? It cannot be got back.', 'it asks, naming what goes');
  t.eq(await t.see(() => document.activeElement.textContent), 'Keep it', 'with the keyboard on the safe answer');
  await t.key('Enter');
  t.eq([await t.count('.sure'), await t.see(() => document.activeElement.textContent.trim()), (await names(t)).length], [0, 'Delete…', 2], 'Keep it keeps it, and the keyboard is where it was');
  await t.press('[data-delete]'); await t.press('[data-delete-yes]');
  t.has(await t.text('[data-said]'), 'Deleted “British spellings”.', 'Delete it says what it deleted');
  t.eq(await names(t), ['Persian own rules'], 'and it is gone from the page');
  await t.later('another device deleted them all');
  await t.press('[data-delete]'); await t.press('[data-delete-yes]');
  t.has(await t.text('[data-said]'), 'there is no prompt of yours with that id', 'one another device has deleted already: it says so');
  t.eq(await t.count('.pk'), 0, 'and the page is right again');
});

at('Export, and Import never writes over', 'two', {refusals: [/prompts\/import/]}, async t => {
  const link = await card(t, 'British spellings', '[...c.querySelectorAll("a")].filter(a => /Export/.test(a.textContent)).map(a => [a.getAttribute("aria-label"), a.getAttribute("href")])[0]');
  t.eq(link[0], 'Export British spellings', 'Export is named for what it exports');
  const got = await t.get(link[1]), good = typeof got === 'string' ? JSON.parse(got) : got.json || got;
  t.eq([good.format, good.software, good.prompt], ['parseh-prompt/1', 'Parseh', {name: 'British spellings', surface: 'video-region', kind: 'added', languages: [], text: 'Prefer British spellings in {{GLOSS_LANGUAGE}}.'}], 'the file says what it is, and holds the prompt');
  await file(t, 'again.json', JSON.stringify(good));
  t.has(await t.text('[data-said]'), 'Imported as “British spellings (2)”: you have a prompt called “British spellings” for this already, and an import never writes over', 'where the name is taken it comes in under another');
  t.eq(await names(t), ['British spellings', 'Persian own rules', 'British spellings (2)'], 'and both are listed');
  for (const [what, body, said] of [
    ['no JSON', 'this is not json', 'that file is not a prompt exported by Parseh'],
    ['another format', JSON.stringify({format: 'parseh-latex-theme/1'}), 'that file is not a prompt this Parseh reads (it wants parseh-prompt/1)'],
    ['a newer one', JSON.stringify({...good, format: 'parseh-prompt/2'}), 'exported by a newer Parseh (it says parseh-prompt/2)'],
    ['a name Parseh does not fill in', JSON.stringify({...good, prompt: {...good.prompt, text: 'Be brief. {{FROM_LATER}}'}}), '{{FROM_LATER}} is not something Parseh fills in for this prompt'],
    ['no words', JSON.stringify({...good, prompt: {...good.prompt, text: '  '}}), 'no words in it'],
    ['no such place', JSON.stringify({...good, prompt: {...good.prompt, surface: 'the-moon'}}), 'is not a place Parseh hands a prom']]) {
    await file(t, 'bad.json', body);
    t.ok((await t.text('[data-said].bad') || '').includes(said), `${what}: refused, and it says why`, await t.text('[data-said]'));
  }
  t.eq((await names(t)).length, 3, 'and nothing of those is kept');
});

at('Parseh’s own has changed', 'two', {}, async t => {
  t.eq(await t.count('[data-old]'), 0, 'nothing is said while it is what it was');
  await t.later('Parseh\'s own prompt has changed'); await t.reload();
  t.eq(await t.see(() => [...document.querySelectorAll('.pk')].filter(c => c.querySelector('[data-old]')).map(c => c.querySelector('h3').textContent.trim())), ['Persian own rules'], 'the prompt in its place says it, one added after it does not');
  t.has(await t.text('[data-old]'), 'Parseh’s own prompt has changed since you started from this one.', 'in those words');
});

/* the row beside the studio's prompt: the menu of your prompts, and the skill's button */
const pick = async (t, name) => { await t.choose('#llm-row .llmrow-pm select', (await t.see(n => [...document.querySelectorAll('#llm-row .llmrow-pm option')].find(o => o.textContent.includes(n)).value, name))); await t.settle(); };
const first = async t => (await t.see(() => document.querySelector('#prompt-text').value)).split('\n')[0];

at('the menu beside the studio’s prompt', "the studio's", {refusals: [/\/studio\/api\/prompt/]}, async t => {
  t.eq((await t.texts('#llm-row .llmrow-pm option')).map(flat), ['Parseh’s', 'british', 'my own way'], 'Parseh’s own and yours are in the menu, wherever they were written');
  await pick(t, 'british');
  t.ok(/custom: british$/.test(await first(t)), 'the one chosen is in the prompt', await first(t));
  t.has(await t.see(() => document.querySelector('#prompt-text').value), 'Prefer British spellings.', 'with its words');
  await t.reload();
  t.ok(/custom: british$/.test(await first(t)), 'and this device remembers it', await first(t));
  await pick(t, 'my own way');
  await t.later('Parseh\'s own prompt has changed'); await t.reload();
  t.has((await t.texts('#llm-row .llmrow-pm option')).map(flat), 'my own way · Parseh’s has changed', 'the menu says which one Parseh’s own has moved on from');
  const note = flat(await t.text('#llm-row .llmrow-pmnote'));
  t.ok(note.startsWith('Parseh’s prompt changed since you started from it') && note.includes('mine stands'), 'chosen, the row says it', note);
  await t.press('#llm-row .llmrow-pmnote button');
  const diff = await t.see(() => [...document.querySelectorAll('#llm-row .llmrow-diff div')].map(d => d.className + ' ' + d.textContent));
  t.ok(diff.some(l => /^add \+ .*You are writing a document, for/.test(l)) && diff.some(l => /^del - .*You are writing a document for/.test(l)), 'see what changed shows the line taken away and the one put there', diff);
  t.ok(diff.length <= 12, 'and little else', diff.length);
  await t.see(() => [...document.querySelectorAll('#llm-row .llmrow-editor button')].find(b => b.textContent === 'mine stands as it is').click()); await t.settle();
  t.eq([await t.shown('#llm-row .llmrow-pmnote'), (await t.texts('#llm-row .llmrow-pm option')).some(o => /has changed/.test(o))], [false, false], 'mine stands: the note and the mark go');

  await t.later('another device deleted them all');
  await t.press('#prompt-boxes [data-box="math"] .pp-name');
  t.has(await t.text('#llm-row .llmrow-pmsay'), 'is gone — it may have been deleted on another device. Parseh’s own prompt is chosen.', 'one another device deleted is said to be gone');
  t.ok(/^Parseh prompt/.test(await first(t)) && !/custom:/.test(await first(t)), 'and Parseh’s own is in its place', await first(t));
  t.eq(await t.see(() => document.querySelector('#llm-row .llmrow-copy').disabled), false, 'to be copied');
});

at('the request for the skill', "the studio's", {allow: ['clipboard-read', 'clipboard-write']}, async t => {
  const row = async () => flat(await t.text('#llm-row .llmrow-skillnote')), clip = () => t.see(() => navigator.clipboard.readText());
  t.has(await t.text('#llm-row .llmrow-skill'), 'copy the request for the skill', 'the button says what it copies');
  t.has(await row(), 'in a chat where the parseh-markdown skill is installed, paste this', 'and beside it, where to paste it');
  t.ok(/— [\d,]+ characters instead of [\d,]+\./.test(await row()), 'what it saves', await row());
  t.has(await row(), 'copy the prompt instead', 'and what to do without the skill');
  t.eq(await t.attr('#llm-row .llmrow-skillnote a', 'href'), '/settings/skills/', 'with the page of the skills linked');
  await t.press('#llm-row .llmrow-skill');
  const said = await clip(), head = said.split('\n')[0], st = await t.see(() => fetch('/settings/api/skills/state').then(r => r.json()));
  t.has(head, 'Parseh request · parseh-markdown · ', 'what is copied is the request');
  t.has(head, ' · ' + st.skills.find(s => s.name === 'parseh-markdown').hash + ' · ', 'with the skill Parseh would make now');
  t.has(head, 'features: ', 'and the boxes ticked');
  t.ok(said.length < 900, 'and it is short', said.length);
  await t.reload();
  const order = await t.see(() => [...document.querySelectorAll('#llm-row .llmrow-bar button')].map(b => b.className.split(' ')[0]));
  t.ok(order.indexOf('llmrow-skill') >= 0 && order.indexOf('llmrow-skill') < order.indexOf('llmrow-copy'), 'the button used last comes first', order);
  await pick(t, 'british'); await t.press('#llm-row .llmrow-skill');
  t.ok((await clip()).split('\n')[0].includes('custom: british') && (await clip()).includes('Prefer British spellings.'), 'a prompt added to Parseh’s goes with it', await clip());
  t.has(await row(), 'Your prompt “british” goes with it', 'and the row says so');
  await pick(t, 'my own way');
  t.has(await row(), 'takes the place of Parseh', 'one in place of Parseh’s cannot go, and the row says so');
  t.eq(await t.see(() => document.querySelector('#llm-row .llmrow-skill').disabled), true, 'and the button is off');
});

page('skills: what each is and how to install it', {scene: 'settings/skills', form: 'desk', open: true}, async t => {
  const st = await t.see(() => fetch('/settings/api/skills/state').then(r => r.json()));
  t.eq(st.skills.map(s => s.name).sort(), ['parseh-book', 'parseh-gloss', 'parseh-markdown', 'parseh-review'], 'the four skills');
  for (const s of st.skills) {
    const says = flat(await t.text(`[data-skill="${s.name}"]`));
    t.eq([s.version, s.hash, s.what.slice(0, 30), 'download (.zip)'].filter(w => !says.includes(flat(w))), [], `${s.name}: its version, what it does and its download`);
  }
  const body = flat(await t.text('main'));
  t.eq(['claude.ai and the Claude desktop app', 'Claude Code', 'Codex, Gemini CLI, Cursor, GitHub Copilot and VS Code', 'The Gemini app', 'ChatGPT', 'A phone', 'A chatbot with no skills',
    'Customize → Skills', '.agents/skills/', 'not documented, so nothing more is promised'].filter(w => !body.includes(w)), [], 'how to install it in each tool');
  t.ok(await t.count('main a[href^="https://"]') >= 8, 'with each tool’s own help linked');
  t.eq(await t.count('main button'), 0, 'and no install button');
  t.has(flat(await t.text('.whomay')), 'there is no install button', 'which it says');

  /* what this device remembers of the skill it took */
  const old = '[data-skill="parseh-markdown"] [data-old]', KEY = 'parseh_skill_parseh-markdown', now = st.skills.find(s => s.name === 'parseh-markdown').hash;
  t.eq(await t.shown(old), false, 'before a download nothing is said');
  await t.press('[data-skill="parseh-markdown"] [data-download]');
  t.eq(await t.see(k => localStorage.getItem(k), KEY), now, 'the one downloaded is remembered here');
  await t.reload();
  t.eq(await t.shown(old), false, 'and nothing is said while it is the one Parseh would make');
  await t.see(k => localStorage.setItem(k, 'zzzz'), KEY); await t.reload();
  t.has((await t.text(old)).replace(/\s+/g, ' '), 'your skill may be older than this Parseh — download it again', 'an older one is said to be');
  await t.press('[data-skill="parseh-markdown"] [data-download]');
  t.eq(await t.shown(old), false, 'until it is downloaded again');
});

page('skills: a telephone', {scene: 'settings/skills', form: 'mobile', open: true}, async t => {
  t.ok((await t.box('h1.idx')).top < 300, 'the heading is in the first screen', await t.box('h1.idx'));
  t.eq([await t.shown('a.sup'), await t.shown('.sdoors')], [true, false], 'one line back to all settings, in the place of the row of doors');
  const doors = await t.see(() => [...document.querySelectorAll('.sdoor')].map(a => a.getAttribute('href')));
  await t.press('a.sup');
  const hub = await t.see(() => [...document.querySelectorAll('a.door')].map(a => a.getAttribute('href')));
  t.ok(doors.length > 10, 'which has a door to each', doors.length);
  t.eq(doors.filter(h => !hub.includes(h)), [], 'and leads to every one of them');
});

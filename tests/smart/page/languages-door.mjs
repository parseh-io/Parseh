// SPDX-License-Identifier: GPL-3.0-or-later
/* SETTINGS -> LANGUAGES (lib/languagespage.py): every language with what it has, one added, its conventions written with a
   chatbot, and the same from another device, which adds none.  Scenes: scenes/languages-door.py. */
import { page } from '../stage.mjs';

const card = c => `details.lang[data-code="${c}"]`, seen = (t, sel) => t.see(s => (document.querySelector(s) || {}).innerText || '', sel), o = {scene: 'languages-door', open: true};
const CONVENTIONS = ['# Basque — the annotation conventions', '', 'Written for the test.', '', ...['The text field', 'Reading', 'Transliteration', 'Vocabulary', 'Never gloss', 'Chunking'].flatMap(s => ['## ' + s, '', 'What holds for Basque here.', '']),
  '## Example', '', '```json', '{"fa": "kaixo", "en": "hello"}', '```', ''].join('\n');
const send = async (t, code) => { for (const [k, v] of [['code', code], ['name', 'Basque'], ['native', 'euskara']]) await t.fill(`[data-add] input[name=${k}]`, v); await t.press('[data-add] button[type=submit]'); };

page('languages: each with what it has', o, async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('details.lang')].map(d => d.dataset.code)), t.notes.shipped, 'every language that Parseh has, in its order');
  await t.press(card('ca') + ' > summary');
  const ca = await seen(t, card('ca'));
  t.has(ca, 'Annotation conventions', 'one opened: what it has'); t.has(ca, 'UDPipe', 'and what reads it');
  t.eq(await t.count(card('ca') + ' button[data-write]'), 0, 'nothing to write in one of Parseh\'s own, which an update would replace');
  await t.open('/settings/');
  t.has(await t.text('a[href="/settings/languages/"]'), 'Languages', 'Settings has the door');
});
for (const [w, dark] of [[1280, false], [390, true]])
  page(`languages: nothing is wider than the window, ${w} px`, {...o, dark}, async t => {
    await t.resize(w, 800); await t.press(card('ar') + ' > summary');
    t.ok(await t.sideways() <= 0, `${w} px: a language with varieties, opened`, await t.sideways());
  });

page('languages: one is added, and its conventions written', {...o, refusals: [/api\/languages\/(add|answer)$/]}, async t => {
  await send(t, 'it');
  t.has(await t.text('[data-addout] .say'), 'already', 'a code that is taken: refused, and it says why');
  await t.choose('[data-add] select[name=like]', 'es'); await t.fill('[data-add] input[name=iso3]', 'eus'); await send(t, 'eu');
  t.eq(await t.count(card('eu')), 1, 'added: it is in the list at once');
  t.eq(await t.later('the files of Basque'), {row: true, files: [true, true, true], checkout: false, conventions: 'missing'}, 'its row, its files and the rules of cutting of the language it resembles are written, in this computer\'s own');
  t.has(await t.text('[data-addout]'), 'Still yours to write', 'what is left to write is said');
  const eu = await seen(t, card('eu')); t.has(eu, 'added here', 'its card says whose it is'); t.has(eu, 'still needed: Annotation conventions', 'and what it still needs');
  await t.press(card('eu') + ' li[data-feature="conventions"] button[data-write]');
  const pane = card('eu') + ' li[data-feature="conventions"] [data-pane]';
  t.eq(await t.see(s => document.querySelector(s).value, pane + ' select[data-like]'), 'es', 'asking a chatbot for them: after Spanish\'s');
  const {prompt} = await t.post('/settings/api/languages/prompt', {code: 'eu', piece: 'conventions', like: 'es'});
  t.has(prompt, 'Spanish\'s, as the model', 'the request holds the ones of that language'); t.has(prompt, 'Basque', 'and names the new one');
  await t.see(() => { Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: async x => { window.took = x; }}}); });
  await t.press(pane + ' [data-copy]');
  t.eq(await t.see(() => window.took), prompt, 'copied, it is that request'); t.has(await t.text(pane + ' [data-cmsg]'), /copied/i, 'and it says so');
  await t.fill(pane + ' textarea[data-answer]', '````\n# Basque\n\n## The text field\nonly this\n````'); await t.press(pane + ' [data-take]');
  t.has(await t.text(pane + ' [data-tmsg].bad'), 'lack these sections', 'an answer with sections missing is refused, and it says which');
  await t.fill(pane + ' textarea[data-answer]', 'Here they are:\n````markdown\n' + CONVENTIONS + '````\nHope it helps!'); await t.press(pane + ' [data-take]');
  t.has(await t.text('#lg-say'), 'Written', 'a whole one is written');
  t.eq((await t.later('the files of Basque')).conventions, 'have', 'and is the language\'s own');
  t.lacks(await seen(t, card('eu')), 'still needed: Annotation conventions', 'its card asks for them no more');
});

page('languages: from another device', {...o, scene: 'languages-door/let in', refusals: [/api\/languages\/add$/]}, async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('details.lang')].map(d => d.dataset.code)), t.notes.shipped, 'every language is there to be read');
  t.eq(await t.see(() => document.querySelector('[data-add] button[type=submit]').disabled), true, 'none can be added');
  t.has(await t.text('#lg-add'), 'on the computer Parseh runs on only', 'and it says where one can');
  t.eq(await t.see(() => fetch('/settings/api/languages/add', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({code: 'eu', name: 'Basque', native: 'euskara'})}).then(r => r.status)), 403, 'asked all the same, the server refuses');
  t.eq((await t.later('the files of Basque')).row, false, 'and nothing is written');
});

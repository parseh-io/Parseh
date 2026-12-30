// SPDX-License-Identifier: GPL-3.0-or-later
/* SETTINGS -> MODELS (lib/sentmodelpage.py), the two the glossing asks: the light sentence model and the writing model, from their
   Install to their Remove, stopped and gone on with after a restart, a file of one's own, and another device.  LaBSE, the
   third, is page/settings-models.mjs.  Scenes: scenes/glosses-models.py. */
import { page } from '../stage.mjs';

const o = {scene: 'glosses-models', open: true}, flat = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ');
const LIGHT = '[data-lm]', WRITING = '[data-wm]', SMALL = '[data-wm-get="small"]', later = async (t, n) => { for (let i = 0; i < n; i++) await t.move(1000); await t.settle(); };
/* the made-up downloads and questions end within half a minute of the test's clock */
const ended = t => later(t, 30);

page('models: the light one', o, async t => {
  t.has(await flat(t, LIGHT), 'no PyTorch', 'it needs no PyTorch, and says so'); t.eq(await t.count(LIGHT + ' [data-lm-state="absent"]'), 1, 'it is not here');
  t.has(await flat(t, '#lm-get'), 'MB to fetch', 'Install says how much it fetches');
  await t.press('#lm-get'); await later(t, 2);
  t.has(await flat(t, LIGHT), 'Fetching the model', 'installing: it says what is fetched');
  await ended(t); t.eq(await t.count('[data-lm-state="installed"]'), 1, 'and ends installed');
  t.has(await flat(t, '[data-lm-kept]'), 'MB', 'with what it takes on the disk'); t.has(await flat(t, '[data-lm-here]'), /About \d.* seconds on this computer/, 'and what a page of a book takes, as measured here');
  t.eq((await t.later('on the disk')).light, ['measured.json', 'model.onnx', 'parseh-model.json', 'tokenizer.json'], 'its files are in their place, and no piece of a download is left');
  await t.press('#lm-ask'); t.has(await flat(t, LIGHT + ' .ask'), 'Remove the light sentence model?', 'Remove asks first');
  await t.press('#lm-keep'); t.eq([await t.count('#lm-ask'), await t.count('[data-lm-state="installed"]')], [1, 1], '"Keep it" keeps it');
  await t.press('#lm-ask'); await t.press('#lm-remove');
  t.eq([await t.count('[data-lm-state="absent"]'), (await t.later('on the disk')).light], [1, []], 'removed: from the page, and from the disk');
});

page('models: the writing one', o, async t => {
  t.has(await flat(t, WRITING), 'It is optional', 'it is optional, and says so'); t.lacks(await flat(t, WRITING), /LM likelihood/i, 'and sends nobody to another page of Settings');
  t.has(await flat(t, '[data-wm-credit="small"]'), 'licence', 'who made it, and its licence, before its button');
  await t.press(SMALL); await later(t, 1);
  t.has(await flat(t, WRITING), 'Step 1 of 3. Fetching the program', 'installing: the program first'); await later(t, 4);
  t.has(await flat(t, WRITING), 'Step 2 of 3. Fetching the small writing model', 'then the model');
  await t.press('#wm-stop'); await later(t, 2);
  t.has(await flat(t, '[data-wm-stopped]'), 'What arrived of the model is kept', 'stopped: what arrived is kept');
  await t.later('Parseh is started again'); await t.later('what was asked'); await t.reload();
  t.has(await flat(t, SMALL), /Go on: \d+ MB of \d+ MB fetched/, 'and so after Parseh is started again: the button goes on from there');
  await t.press(SMALL); await ended(t);
  t.has((await t.later('what was asked')).from, /^bytes [1-9]/, 'only the rest was asked for');
  const w = await flat(t, WRITING);
  t.eq(await t.count('[data-wm-inuse="small"]'), 1, 'it is in use, with no button');
  t.eq([await flat(t, '[data-wm-earned="fa"]'), await flat(t, '[data-wm-earned="tr"]')], ['choosing a meaning and ordering meanings', 'nothing'], 'what it earned is said for each language');
  t.eq([await flat(t, '[data-wm-smooth][data-wm-from="fa"]'), await flat(t, '[data-wm-smooth][data-wm-from="tr"]')], ['made natural', 'left as they are'], 'so for phrases, by the language they come from');
  t.eq([await flat(t, '[data-wm-write][data-wm-from="fa"]'), await flat(t, '[data-wm-write][data-wm-from="tr"]')], ['glosses written where a translation is there; the rest made word by word', 'nothing: made word by word'], 'and for the glosses it writes');
  t.has(await flat(t, '[data-wm-page]'), 'up to 17 s more on this computer', 'and what a page of a book takes at most');
  t.lacks(w, /\d+ %|\d+ of \d+ right/, 'no score is on the page');
  await t.press('#wm-again'); await later(t, 1);
  t.has(await flat(t, WRITING), /Asking the writing model what Parseh knows: \d of 3/, '"Ask it again" asks it again'); await ended(t); t.eq(await t.count('#wm-again'), 1, 'and ends');
  await t.press('#wm-ask'); t.has(await flat(t, WRITING), 'Remove the model? The program stays.', 'Remove asks first');
  await t.press('#wm-remove');
  const d = await t.later('on the disk'); t.eq([await t.count('[data-wm-state="installed"]'), d.writing, d.record, d.program], [0, false, null, true], 'removed: from the page and from the disk; its program stays');
});

page('models: a file of one\'s own', {...o, refusals: [/api\/sentence-model\/get$/]}, async t => {
  await t.fill('#wm-path', t.notes.missing); await t.press('#wm-own');
  t.has(await flat(t, '#sm-say, .err'), /missing|unreadable/, 'a file that is not there: it says so');
  await t.fill('#wm-path', t.notes.mine); await t.press('#wm-own'); await ended(t);
  t.has(await flat(t, '[data-wm-state="installed"]'), 'your own file', 'one that is: tried, and in use as one\'s own');
  t.eq(await t.count('[data-wm-earned]'), 2, 'with what it earned'); t.lacks(await flat(t, WRITING), /\d+ %|\d+ of \d+ right/, 'and no score');
  await t.press('#wm-ask'); t.has(await flat(t, WRITING), 'So does your own file, where it is', 'Remove says that the file stays');
  await t.press('#wm-remove'); const d = await t.later('on the disk'); t.eq([d.record, d.mine], [null, true], 'and so it does');
});

page('models: another device', {...o, scene: 'glosses-models/let in', form: 'mobile', refusals: [/api\/sentence-model\/get$/]}, async t => {
  t.eq(await t.see(() => document.querySelector('#wm-own').disabled), true, 'a file of this computer cannot be tried from there');
  const [status, said] = await t.see(() => fetch('/settings/api/sentence-model/get', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({model: 'writing', path: '/etc/hostname'})}).then(async r => [r.status, await r.text()]));
  t.eq(status, 403, 'asked all the same, the server refuses'); t.has(said, 'computer', 'and says where it can be done');
});
for (const form of ['desk', 'mobile', 'phone']) for (const dark of [false, true])
  page(`models: installed, ${form}${dark ? ', dark' : ''}`, {...o, form, dark}, async t => {
    await t.press('#lm-get'); await ended(t); await t.press(SMALL); await ended(t);
    t.eq([await t.count('[data-lm-state="installed"]'), await t.count('[data-wm-inuse="small"]')], [1, 1], 'both installed');
    t.ok(await t.sideways() <= 0, 'nothing is wider than the screen', await t.sideways());
    if (form === 'desk') { await t.resize(390, 800); t.ok(await t.sideways() <= 0, 'nor in a narrow window', await t.sideways()); }
  });

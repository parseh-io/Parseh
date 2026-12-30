// SPDX-License-Identifier: GPL-3.0-or-later
/* THE KIT WHEN ANDROID ENDS PARSEH: the server killed with nothing said to it, started again, the page opened anew. */
import { journey } from '../journey.mjs';

const TEXT = 'سلام دنیا و بیشتر';
const ready = () => !!(window.__kit && window.__kit.draft && window.__kit.draft.ready);
journey('kit: the system ends Parseh in the middle of a draft and a long task', {install: 'app', form: 'phone'}, async t => {
  const {dev} = t, p = () => dev.page, draft = async () => ((await t.get('/__drafts/kit%3Adraft')).draft || {value: {}}).value.text;
  await p().goto(t.base + '/m/__kit/');
  await t.until('the page of samples ready', () => p().evaluate(ready));
  await p().tap('#steps [data-dk=next]');
  await t.until('the second step', () => p().evaluate(() => __kit.steps.index() === 1));
  await p().tap('#task-start');
  await t.until('the long task under way', () => p().evaluate(() => (document.querySelector('#task progress') || {}).value > 0));
  const at = await p().evaluate(() => document.querySelector('#task progress').value);
  await p().fill('#draft', TEXT);
  await dev.background();
  await t.until('the draft on the server', async () => await draft() === TEXT);
  await dev.killBySystem();
  await t.until('the page of samples back', () => p().evaluate(ready));
  await t.until('everything drawn again', () => p().evaluate(at => __kit.steps.index() === 1 && document.querySelector('#draft').value && (document.querySelector('#task progress') || {}).value > at, at)).catch(() => {});
  const back = await p().evaluate(() => ({text: document.querySelector('#draft').value, step: __kit.steps.index(), at: (document.querySelector('#task progress') || {}).value, line: (document.querySelector('#task .dk-progress-line') || {}).textContent}));
  t.eq(back.text, TEXT, 'after a kill: the draft is back');
  t.eq(back.step, 1, 'after a kill: the step reached is back');
  t.ok(back.at > at, 'after a kill: the progress is drawn from the server and goes on', [at, back.at]);
  t.has(back.line, /of 40 s/, 'and says how much is left');
});

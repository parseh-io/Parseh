// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS OF AN EXPORTED PAGE: a word of the language pointed at, pressed and written on, by a student who has no Parseh
   (static/export.js, static/app.js bindWordCloud), and the line that says that nothing is kept.  The rest of the file:
   page/studio-export.mjs.  Scenes: scenes/studio-notes.py. */
import { page } from '../stage.mjs';
import { exported } from '../scenes/exercises-hands.mjs';

const FA = '.sheet .fa[data-fa]', LINE = '.xp-unsaved', CLOUD = '.fapal';
const opened = t => exported(t, t.notes.file);
const at = more => ({scene: 'studio/notes: a document in fa', ...more});
const state = t => t.see(fa => [...document.querySelectorAll(fa)].map(e => e.dataset.translit || ''), FA), lines = t => t.count(LINE);
const cloud = t => t.see(s => { const c = document.querySelector(s); return !!c && c.getClientRects().length > 0; }, CLOUD);

page('a word of an exported page', at(), async t => {
  await opened(t);
  const was = await state(t);
  await t.over(FA);
  await t.move(1000);
  t.eq([await cloud(t), await lines(t)], [true, 0], 'pointed at, a word opens its cloud, and no line comes: nothing was changed');
  t.lacks(await t.text(CLOUD), /saved|this page|only here/i, 'the cloud is the studio\'s own: it says nothing of keeping');
  await t.press(CLOUD + ' .tr-add', {scroll: false});
  const said = await t.see(line => { const n = document.querySelector(line), r = n.getBoundingClientRect(), hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2), z = s => +getComputedStyle(document.querySelector(s)).zIndex;
    return {says: n.textContent, role: n.getAttribute('role'), live: n.getAttribute('aria-live'), middle: Math.abs((r.left + r.right) / 2 - innerWidth / 2) <= 2, underBar: r.top >= document.querySelector('.xp-bar').getBoundingClientRect().bottom, whole: r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight,
      through: !(hit && hit.closest(line)), overToast: z(line) > z('#toast')}; }, LINE);
  t.eq(said, {says: 'Changes made here are not saved', role: 'status', live: 'polite', middle: true, underBar: true, whole: true, through: true, overToast: true}, 'the first press in it brings the line, whole, under the bar and in the middle, in nobody\'s way, and said to a screen reader');
  await t.type(CLOUD + ' .tr-in', 'salaam');
  await t.key('Enter');
  t.eq((await state(t))[0], 'salaam', 'a transliteration written there is on the word');
  await t.move(8000);
  t.eq(await lines(t), 0, 'the line goes by itself');
  await t.over(FA);
  await t.move(1000);
  t.eq(await lines(t), 0, 'and does not come back');
  t.eq([t.asked.map(a => a.path), await t.see(() => [...Object.keys(localStorage).filter(k => k !== 'parseh_mode'), ...Object.keys(sessionStorage).filter(k => !['__stage', '__touched'].includes(k))])], [[], []], 'nobody was asked anything, and nothing is kept');
  await opened(t);
  t.eq(await state(t), was, 'opened again the page is as it was exported');
});
page('what is pressed on an exported page that is no word', at(), async t => {
  await opened(t);
  const p = await t.see(() => { const x = [...document.querySelectorAll('.sheet p')].find(p => !p.closest('.exercise') && p.firstChild.nodeType === 3); x.scrollIntoView({block: 'center'}); const r = document.createRange(); r.setStart(x.firstChild, 0); r.setEnd(x.firstChild, 2); const b = r.getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; });
  await t.page.mouse.click(...p);
  await t.press('.exercise .ex-item .fa[data-fa]');
  await t.move(1000);
  t.eq(await lines(t), 0, 'a press on the text around, or an answer given, brings no line');
  await t.press(FA);
  t.eq(await lines(t), 1, 'a press on a word does');
  await t.key('Escape');
  await t.move(1000);
  t.eq(await lines(t), 0, 'and Escape puts it away');
});
page('a word of an exported page tapped on a phone', at({form: 'phone'}), async t => {
  await opened(t);
  await t.press(FA);
  t.eq([await cloud(t), await lines(t)], [true, 1], 'a tap opens the cloud, and brings the line');
  t.eq(await t.see(line => { const n = document.querySelector(line), r = n.getBoundingClientRect(); return [r.left >= 0 && r.right <= innerWidth && r.top >= 0, r.height < 2 * parseFloat(getComputedStyle(n).lineHeight)]; }, LINE), [true, true], 'whole, on one line');
  t.ok(await t.sideways() <= 0, 'and the page does not go sideways', await t.sideways());
});

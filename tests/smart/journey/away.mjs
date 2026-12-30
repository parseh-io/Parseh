// SPDX-License-Identifier: GPL-3.0-or-later
/* THE COMPUTER GOES AWAY AND COMES BACK, with the page's own service worker at work: switched off (its port refuses, at
   once) and silent (it answers nothing: a phone out of its reach), which a page can only tell apart by waiting. */
import { journey } from '../journey.mjs';

const title = t => t.page.evaluate(() => (document.querySelector('h1') || {}).textContent), GONE = 'Parseh cannot be reached';
journey('away: the computer switched off, and on again', {scene: 'words/door', form: 'mobile', open: '/m/books/'}, async t => {
  await t.worker();
  await t.off();
  await t.page.goto(t.base + '/words/');
  t.eq(await title(t), GONE, 'a page never kept on this device says that Parseh cannot be reached');
  await t.press('#again');
  await t.until('it said that it tried', () => t.page.evaluate(() => /^Still cannot reach it/.test((document.getElementById('tried') || {}).textContent)));
  t.eq(await title(t), GONE, 'Try again, with the computer still off: it tried, and says so');
  await t.on();
  await t.press('#again');
  await t.until('the page that was asked for', () => t.page.evaluate(() => !document.getElementById('again') && location.pathname.startsWith('/words/')));
  t.ok(true, 'Try again, with the computer on: the page itself');
});
journey('away: the computer silent, and back', {scene: 'words/door', form: 'mobile', open: '/m/books/'}, async t => {
  await t.worker();
  t.silent();
  await t.page.goto(t.base + '/words/', {timeout: 60000});
  t.eq(await title(t), GONE, 'a computer that answers nothing: the page says it too, and does not wait for ever');
  t.on();
  await t.press('#again');
  await t.until('the page that was asked for', () => t.page.evaluate(() => !document.getElementById('again') && location.pathname.startsWith('/words/')));
  t.ok(true, 'and when it answers again: the page itself');
});

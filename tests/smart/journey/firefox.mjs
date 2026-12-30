// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh in Firefox: a page opened, a press, words typed, an answer from the server.  What an area has that an engine does its
   own way is that area's journey, with engine: 'firefox'. */
import { journey } from '../journey.mjs';

journey('firefox: the first page, and a door pressed', {scene: 'words/hub', engine: 'firefox', open: '/'}, async t => {
  t.ok(/Firefox\//.test(await t.page.evaluate(() => navigator.userAgent)), 'it is Firefox');
  t.eq(await t.page.evaluate(() => getComputedStyle(document.body).fontFamily.length > 0 && document.querySelectorAll('a[href="/words/"],a[href^="/words"]').length > 0), true, 'the first page is drawn, with the Words door on it');
  await t.press('a[href^="/words"]');
  await t.until('the Words door', () => t.page.evaluate(() => location.pathname.startsWith('/words/') && document.readyState === 'complete'));
  await t.rest();
  t.ok(await t.page.evaluate(() => /Italian/.test(document.body.innerText)), 'the Words door, with its languages');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* A PAGE MADE FOR A WEBSITE, OPENED FROM THE DISK in a browser that never saw Parseh.  A page test cannot see it: there the
   page has no file:// address, no recording is heard, and no download reaches the disk. */
import { journey } from '../journey.mjs';

const WATCH = 'https://www.youtube.com/watch?v=aqz-KE-bpKQ&t=10s';
journey('studio: a document made a page, and the page opened from the disk', {install: {harness: 'tests/decks_harness.py', args: ['parseh'], ready: 'READY'}}, async t => {
  const p = t.page, markdown = await Deno.readTextFile(new URL('../../../markdown/exlex/starters/it.md', import.meta.url));
  const doc = (await t.post('/studio/api/docs', {markdown})).meta.id;
  await p.goto(t.base + '/studio/doc/' + doc);
  await p.evaluate(() => { document.querySelector('details.dropdown:has(#dl-html)').open = true; });
  const [download] = await Promise.all([p.waitForEvent('download'), p.click('#dl-html')]);
  t.eq(download.suggestedFilename(), doc.replace(/-[0-9a-f]{6}$/, '') + '.html', 'the file is named after the document');
  const dir = await Deno.makeTempDir({prefix: 'parseh-journey-'}), file = dir + '/page.html';
  try {
    await download.saveAs(file);
    const other = more => p.context().browser().newContext({colorScheme: 'dark', ...more});
    const bare = await (await other({javaScriptEnabled: false})).newPage();
    await bare.goto('file://' + file);
    t.eq(await bare.evaluate(() => [document.body.dataset.theme, document.documentElement.style.getPropertyValue('--xp-width')]), ['sepia', ''], 'before any script of its own has run it is sepia already');
    const ctx = await other(), q = await ctx.newPage();
    q.setDefaultTimeout(30000);
    await q.goto('file://' + file);
    t.eq(await q.textContent('.xp-video-note'), 'YouTube plays this video only when the page is on a website — watch it on YouTube', 'from the disk, a line under the video says why it will not play');
    t.eq(await q.evaluate(() => { const a = document.querySelector('.xp-video-note a'); return [a.href, a.target, a.rel]; }), [WATCH, '_blank', 'noopener noreferrer'], 'and opens it on YouTube, where it begins');
    const clip = '#sheet figure.audio:not(.exercise *) audio', heard = i => q.evaluate(([s, i]) => { const a = document.querySelectorAll(s)[i]; return a.paused ? a.currentTime : -1; }, [clip, i]);
    await q.evaluate(([s]) => document.querySelectorAll(s)[1].play(), [clip]);
    await t.until('the clip played to its end', async () => await heard(1) > 0);
    t.near(await heard(1), 0.4, 0.2, 'the clip plays, and stops where it ends');
    const card = q.locator('#sheet .ex-flashcard', {has: q.locator('.ex-card-play')}).first();
    await card.locator('.ex-card-hint').click();
    await q.evaluate(() => { window.__heard = []; document.addEventListener('playing', e => window.__heard.push(e.target.src.slice(0, 5)), true); });
    await card.locator('.ex-card-play').click();
    await t.until('the card heard', () => q.evaluate(() => window.__heard.length > 0));
    t.eq(await q.evaluate(() => window.__heard[0]), 'blob:', 'a card\'s recording plays, from inside the file');
  } finally { await Deno.remove(dir, {recursive: true}).catch(() => {}); }
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* THE GUIDE OPENED FROM THE DISK, with no Parseh behind it.  A page test has no file:// address, and it is the address that decides
   it: nothing may be fetched there, and YouTube's player, which plays in no such page, is a card that leads to YouTube.  All that
   does not hang on the address: page/settings-guide.mjs. */
import { journey } from '../journey.mjs';

journey('the guide opened from the disk', {scene: 'guide/served'}, async t => {
  const p = t.page, missing = [], disk = `file://${t.srv.tree}/html-guide/`;
  await p.route(/^https?:/, r => r.abort());                   // (nothing outside is asked for by a test)
  p.on('requestfailed', r => { if (r.url().startsWith('file:')) missing.push(r.url()); });
  // (the scene gives the player an address of Parseh's; from the disk it has the one the guide is compiled with)
  for (const f of ['showcase.html', 'dialect/media.html']) { const at = `${t.srv.tree}/html-guide/site/${f}`; await Deno.writeTextFile(at, (await Deno.readTextFile(at)).replaceAll('src="/guide/assets/favicon.svg?', 'src="https://')); }
  await p.goto(disk + 'index.html');
  await t.until('the list of its pages', _ => document.querySelectorAll('#g-nav a').length > 60);
  t.eq([await p.isVisible('.g-hub'), await p.isVisible('[data-guide-compile]')], [false, false], 'no way to a Parseh that is not there, and nothing to compile');
  await p.goto(disk + 'site/showcase.html');
  await t.until('the formulas are drawn', _ => !!document.querySelector('.g-article .math svg'));
  await t.until('the player is a card, and the picture it could not have is gone', _ => !!document.querySelector('a.g-yt') && !document.querySelector('a.g-yt img'));
  // the card as it is drawn: what it says, whole, on one line, inside it, clear of the play mark, and what a press on its middle reaches
  const card = () => p.evaluate(() => {
    const f = document.querySelector('figure.video'), a = f.querySelector('a.g-yt'), s = a.querySelector('.g-yt-say'), m = a.querySelector('.g-yt-play');
    a.scrollIntoView({block: 'center'});
    const [ra, rs, rm] = [a, s, m].map(e => e.getBoundingClientRect()), hit = document.elementFromPoint(ra.left + ra.width / 2, ra.top + ra.height / 2);
    return {player: f.querySelectorAll('iframe').length, href: a.href, target: a.target, says: s.innerText.trim(), note: (f.querySelector('.g-yt-note') || {}).innerText || '', free: !!hit && a.contains(hit),
      whole: s.scrollWidth <= s.clientWidth && rs.height < 2 * parseFloat(getComputedStyle(s).lineHeight), inside: rs.left >= ra.left && rs.right <= ra.right && rs.top >= ra.top && rs.bottom <= ra.bottom,
      clear: getComputedStyle(m).display === 'none' || rs.right <= rm.left || rs.left >= rm.right || rs.bottom <= rm.top || rs.top >= rm.bottom};
  });
  let c = await card();
  t.eq([c.player, c.href, c.target, c.free], [0, 'https://www.youtube.com/watch?v=aqz-KE-bpKQ&t=30s', '_blank', true], 'the film is a card that opens it on YouTube, from its moment');
  t.has(c.says, /^Watch on YouTube, from 0:30/, 'it says so');
  t.has(c.note, 'player works when the guide is served', 'and a line says where the player works');
  for (const page of ['showcase.html', 'dialect/media.html']) for (const width of [390, 360]) {
    await p.setViewportSize({width, height: 780});
    await p.goto(disk + 'site/' + page);
    await t.until('the card', _ => !!document.querySelector('a.g-yt'));
    c = await card();
    t.eq([/YouTube/.test(c.says), /\d:\d\d/.test(c.says), c.whole, c.inside, c.clear], [true, true, true, true, true], `${page}, ${width} px: its words are whole, with the moment, clear of the mark`);
  }
  await p.setViewportSize({width: 1280, height: 800});
  await p.goto(disk + 'site/dialect/colours-and-pronunciation.html');
  // (the word brought into the window first: a scroll puts the cloud away)
  await p.evaluate(() => new Promise(go => { document.querySelector('.fa[data-fa="تند"]').scrollIntoView({block: 'center'}); requestAnimationFrame(() => requestAnimationFrame(go)); }));
  await p.hover('.fa[data-fa="تند"]');
  await t.until('the cloud over a word', _ => { const e = document.querySelector('.fapal'); return !!e && getComputedStyle(e).display !== 'none'; });
  t.eq(await p.evaluate(() => { const e = document.querySelector('.fapal'); return [e.dataset.lang, e.querySelector('.tr-val').textContent, getComputedStyle(e).borderTopLeftRadius]; }), ['fa', 'tond', '99px'], 'a word’s cloud opens, dressed');
  await p.fill('[data-guide-search]', 'nested fences');
  await t.until('what is found', _ => !!document.querySelector('.g-results a'));
  await p.press('[data-guide-search]', 'Enter');
  await t.until('the page found', _ => location.protocol === 'file:' && /code-blocks\.html$/.test(location.pathname));
  t.eq(missing, [], 'no file it asks for is missing');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TEXT KEEPS ITS PLACE UNDER A BAR WHOSE CONTROLS COME LATE (a0.8.8).  Every page that wears a bar is opened as a new browser opens it,
   with every script but the head's own held back until the page is drawn, and then let go: from the first frame to the last the first
   thing under the bar does not move, and once the bar is whole it holds no empty room.  scenes/hub-bars.json IS THE WHOLE LIST: the pages Parseh links to
   are followed from the hub, and one that is not named here is red.  The app's forms: tests/app_bar_rooms.mjs; a kept book: journey/hub-bars.mjs. */
import { page } from '../stage.mjs';
import { opened, watched, wrong } from '../scenes/hub-bars.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';

// name, its address as a pattern (none: a page of Settings, whose index is asked), the address opened: the scenes are made of the same list
const LIST = JSON.parse(Deno.readTextFileSync(new URL('../scenes/hub-bars.json', import.meta.url)));
const at = (list, more) => list.map(width => ({width, ...more})), CASES = {
  desk: at([1000, 560, 360]),
  mobile: [{width: 390, mobile: true}, {width: 360, zoom: 150, mobile: true}, {width: 390, touch: true}]};                 // the last: a finger, and no layout chosen yet
const SHELL = ['560', '390 mobile'];                                                        // Settings' own pages have one bar between them
const said = c => c.width + (c.mobile ? ' mobile' : c.touch ? ' touch' : '') + (c.zoom ? ` at ${c.zoom} %` : '');
const QUIET = {refusals: [...NO_SOUND, /waveform\.json$/, /favicon/]}, away = t => t.page.addInitScript(() => { window.YT = {Player: function () {}}; });
for (const [name] of [...LIST.pages, ...LIST.words]) for (const form of ['desk', 'mobile']) for (const c of CASES[form].filter(c => !name.startsWith('Settings, ') || SHELL.includes(said(c))))
  page(`bars: ${name}, ${said(c)}`, {scene: 'bars/' + name, form, ...QUIET}, async t => {
    await away(t);
    await watched(t);
    const g = await opened(t, t.notes.url, t.notes.waits, c);
    // (a deck studied on a phone has no bar at all)
    t.eq(g ? wrong(g) : 'no bar', c.mobile && /^(studying|cramming) a deck/.test(name) ? 'no bar' : '', 'what is under the bar keeps its place, and no empty room is left');
  });

page('bars: every page Parseh links to that wears one is in this list', {scene: 'bars/the hub', open: true, refusals: [/./]}, async t => {
  const {unknown, seen, settings} = await t.see(async known => {
    const seen = new Set(), next = ['/', '/settings/'], unknown = new Set(), res = known.map(s => new RegExp(s));
    while (next.length && seen.size < 400) {
      const url = next.shift();
      if (seen.has(url)) continue;
      seen.add(url);
      const r = await fetch(url);
      if (!r.ok || !/text\/html/.test(r.headers.get('content-type') || '')) continue;
      const html = await r.text(), here = new URL(r.url).pathname;
      if (/class="(parseh-bar|topbar|m-topbar)|<header/.test(html) && !/\/reader\/|^\/(studio\/note|lookup|settings)\//.test(here) && !res.some(re => re.test(here))) unknown.add(here);
      if (/^\/names\//.test(here)) continue;
      for (const m of html.replace(/<script[\s\S]*?<\/script>/g, '').matchAll(/<a\b[^>]*\bhref="([^"#?]+)/g)) {
        const u = new URL(m[1].replace(/&amp;/g, '&'), r.url);
        if (u.origin === location.origin && !/\/(guide|api|lib|download)\/|__|\.(zip|pdf|md|tex)$/.test(u.pathname) && !seen.has(u.pathname)) next.push(u.pathname);
      }
    }
    return {unknown: [...unknown], seen: seen.size, settings: [...seen].filter(u => /^\/settings\/./.test(u)).map(u => u.split('/')[2]).sort()};
  }, [...LIST.pages, ...LIST.words].filter(p => p[1]).map(p => p[1]));
  t.eq([unknown, seen > 40, settings], [[], true, LIST.pages.filter(p => /^\/settings\/./.test(p[2])).map(p => p[2].split('/')[2]).sort()], 'none is missing from it, nor any page of Settings');
});

/* A PHONE'S HEADER OVER THE PLAYER AND OVER A BOOK: «gloss a stretch» joins it where the computer can gloss, ⚑ where a phrase is flagged, «checking…» where the
   computer is slow, and the first frame is drawn before any of them is known.  One line, whatever is said, and what is under it does not move: the first
   opening, one that knows what the first came to, and one that has heard of the flag and learnt no height. */
const header = t => t.see(() => { const h = __bar(), b = [...h.querySelectorAll('a,button')].filter(e => e.getClientRects().length); return [h.offsetHeight <= 62, h.scrollWidth <= h.clientWidth, b.length > 2, h.closest('.reader') || b.filter(e => e.offsetWidth < 44 || e.offsetHeight < 44).map(e => e.className).join(' ')]; });
const SAYS = {'can gloss': [true, null], 'cannot gloss': [false, null], 'no answer to be had': [true, {lose: 'before'}], 'nothing yet': [true, {}]};
for (const at of ['player', 'book']) for (const flagged of [false, true]) for (const [what, [can, held]] of Object.entries(SAYS)) for (const width of [320, 345, 360, 390, 430])
  page(`bars: the ${at} on a phone, ${width}, ${what}${flagged ? ', a phrase flagged' : ''}`, {scene: `bars/a computer that ${can ? 'can' : 'cannot'} gloss${flagged ? ', a phrase flagged' : ''}`, form: 'mobile', ...QUIET}, async t => {
    const {url, waits} = t.notes[at], bad = [];
    await watched(t);
    for (const [time, again] of [['the first time', false], ['the second', true], ...(flagged ? [['the flag heard of, no height learnt', true]] : [])]) {
      if (/learnt/.test(time)) await t.see(() => { localStorage.removeItem('bk_barroom'); });
      const h = held && t.holdAnswer(/glossjob\/state/, held), g = await opened(t, url, waits, {width, mobile: true, again}), say = g ? wrong(g) : 'no bar', [line, fits, some, small] = await header(t);
      if (say || !line || !fits || !some || at === 'book' && small) bad.push(`${time}: ${say} ${[line, fits, some, small]}`);
      if (flagged) t.eq(await t.see(() => ParsehLater.count({ref: ParsehLater.refOf(location.pathname)})), 1, time + ': the flag is known');
      if (h) await h.go();
    }
    t.eq(bad, [], 'one line of whole controls, and what is under it keeps its place');
  });
for (const at of ['player', 'book']) for (const width of [320, 390]) page(`bars: the ${at} on a phone, ${width}, the computer slow to answer`, {scene: 'bars/a computer that can gloss', form: 'mobile', ...QUIET}, async t => {
  const {url, waits} = t.notes[at];
  await watched(t);
  t.holdAnswer(/__activity/);
  const g = await opened(t, url, waits, {width, mobile: true}, () => t.move(7000));
  const w = await t.see(() => { const e = document.querySelector('header .kp-wait'), w = e?.getBoundingClientRect(); return !!w && [w.left >= 0 && w.right <= innerWidth && w.width > 40, e.textContent.trim(), document.elementFromPoint(w.left + w.width / 2, w.top + w.height / 2) === e]; });
  t.eq([wrong(g), g.bar[1] <= 62, w], ['', true, [true, 'checking…', true]], '«checking…» is on the screen, the bar is one line and what is under it keeps its place');
});
page('bars: the "?" and the guide link, refused the first time, come after all', {scene: 'bars/a computer that can gloss', form: 'mobile', refusals: [/./], expect: [/ERR_/]}, async t => {
  const h = t.holdAnswer(/^GET \/lib\/(explain|guidelink)\.js$/, {lose: 'before'});
  await t.open(t.notes.book.url);
  await t.move(3000);
  t.eq([h.seen, await t.count('header .px-guide'), await t.count('header .px-ask')], [2, 1, 1], 'both scripts are asked for again, and both buttons are there');
});

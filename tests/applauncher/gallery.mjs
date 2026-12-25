// SPDX-License-Identifier: GPL-3.0-or-later
/* THE "BEFORE" GALLERY (the brief, 1B and 2A): today's mobile pages, as a device shows them, one screenshot per page
   per form, under a device's limits, over the launcher's seeded sample shelf -- what every design of a0.7.1 is
   measured against.  Internal: under tests/, never shipped.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/applauncher/gallery.mjs [--out <dir>] [--only a,b] [--forms f,g]

   Writes <dir>/<page>--<form>.png (what the screen shows), <dir>/full/<page>--<form>.png (the whole page), and
   <dir>/index.html, a grid to look at (a row per page, a column per form) with what was measured of each: the
   address it ended on, its title, a page error, a sideways scroll, a target under 48 px.  The default <dir> is
   .claude/a071-build/gallery-before/ under the checkout. */
import { startDevice, FORMS, settle, ROOT } from '../lib/applaunch.mjs';

const arg = (name, dflt) => { const i = Deno.args.indexOf(name); return i >= 0 ? Deno.args[i + 1] : dflt; };
const OUT = arg('--out', ROOT + '/.claude/a071-build/gallery-before');
const ONLY = (arg('--only', '') || '').split(',').filter(Boolean);
const ONLY_FORMS = (arg('--forms', '') || '').split(',').filter(Boolean);
const sleep = ms => new Promise(r => setTimeout(r, ms));

const tap = async (page, sel) => {
  const l = page.locator(sel).filter({visible: true}).first();
  await l.waitFor({state: 'visible', timeout: 15000});
  await l.tap();
  await sleep(500);
};
const gear = page => tap(page, '[data-parseh-gear]');

const dev = await startDevice({tree: 'seeded', headless: true, limits: true, log: l => console.log('  ' + l)});
const S = dev.seeded;
const EN = S.decks.en, FA = S.decks.fa;
const [docFa, docEn] = S.docs;
// [name, address, what it shows, what is done before the screenshot]
const ALL = [
  ['hub', '/', 'the hub, in the mobile mode'],
  ['shelf', '/m/books/', 'the book shelf'],
  ['reader-fa', S.readers.fa, 'a Persian book\'s reader (right to left)'],
  ['reader-en', S.readers.en, 'an English book\'s reader, narrated'],
  ['reader-gear', S.readers.fa, 'the reader with its ⚙ sheet open', gear],
  ['reader-contents', S.readers.en, 'the reader\'s contents open', p => tap(p, '#toc')],
  ['videos', '/m/videos/', 'the videos'],
  ['player', `/youtube/v/${S.video}/`, 'a video\'s player'],
  ['player-gear', `/youtube/v/${S.video}/`, 'the player with its ⚙ sheet open', gear],
  ['decks', '/exercises/', 'the exercise decks'],
  ['deck', `/exercises/deck/${EN.folder}/${EN.slug}/`, 'an English deck'],
  ['study', `/exercises/deck/${EN.folder}/${EN.slug}/study`, 'studying the English deck'],
  ['study-fa', `/exercises/deck/${FA.folder}/${FA.slug}/study`, 'studying the Persian deck (a flashcard)'],
  ['studio', '/studio/', 'the studio\'s library'],
  ['doc-fa', `/studio/doc/${docFa.id}`, 'a Persian document'],
  ['doc-en', `/studio/doc/${docEn.id}`, 'an English document with an exercise'],
  ['doc-gear', `/studio/doc/${docEn.id}`, 'the document with its ⚙ sheet open', gear],
  ['kept', '/m/kept/', 'what is kept on this phone'],
  ['later', '/later/', 'Review later'],
  ['install', '/m/install/', 'installing the mobile interface as an app'],
  ['settings', '/settings/', 'Settings (a browser page: the mobile pages have no door to it)'],
  ['settings-devices', '/settings/devices/', 'Settings → Devices (a browser page)'],
  ['licences', '/licences/', 'the licences'],
];
const PAGES = ALL.filter(p => !ONLY.length || ONLY.includes(p[0]));
const forms = Object.keys(FORMS).filter(f => !ONLY_FORMS.length || ONLY_FORMS.includes(f));

await Deno.mkdir(OUT + '/full', {recursive: true});
// a run narrowed by --only or --forms adds to the gallery already there rather than replacing it
let results = {};
if (ONLY.length || ONLY_FORMS.length) {
  try { results = JSON.parse(await Deno.readTextFile(OUT + '/results.json')).pages || {}; } catch (_) {}
  // in the order of the list, and only what is still on it
  results = Object.fromEntries(ALL.filter(p => results[p[0]]).map(p => [p[0], results[p[0]]]));
}
try {
  for (const form of forms) {
    console.log('\n== ' + FORMS[form].label);
    const page = await dev.newPage(form);
    for (const [name, path, what, prepare] of PAGES) {
      const r = {what, path};
      page.errors.length = 0;
      try {
        await page.goto(dev.base + path, {timeout: 60000});
        await settle(page);
        if (prepare) {
          try { await prepare(page); } catch (e) { r.prepare = 'could not: ' + e.message.split('\n')[0]; }
          await settle(page);
        }
        Object.assign(r, await page.evaluate(() => {
          const de = document.documentElement;
          const small = [...document.querySelectorAll('a[href], button, input, select, textarea, [role=button], summary')]
            .filter(el => {
              const b = el.getBoundingClientRect(), cs = getComputedStyle(el);
              return b.width > 0 && b.height > 0 && cs.visibility !== 'hidden' && b.bottom > 0 && b.top < innerHeight
                     && (b.width < 48 || b.height < 48);
            }).length;
          return {url: location.pathname + location.search, title: document.title, mode: de.dataset.mode || '',
                  app: de.dataset.app || '', sideways: de.scrollWidth > innerWidth + 1, small};
        }));
        await page.screenshot({path: `${OUT}/${name}--${form}.png`});
        await page.screenshot({path: `${OUT}/full/${name}--${form}.png`, fullPage: true});
        await dev.touchOn(page);
      } catch (e) {
        r.failed = e.message.split('\n')[0];
      }
      r.errors = [...page.errors];
      (results[name] = results[name] || {})[form] = r;
      console.log(`  ${name}: ${r.failed ? 'FAILED ' + r.failed : r.url + (r.errors.length ? ' (page errors: ' + r.errors.length + ')' : '')}`);
    }
    await page.context().close();
  }
  const limits = await dev.limitsLog();
  await Deno.writeTextFile(OUT + "/index.html", indexHtml(results, limits));
  await Deno.writeTextFile(OUT + '/results.json', JSON.stringify({made: new Date().toISOString(), forms: FORMS,
                                                                  pages: results, limits}, null, 1));
  console.log('\nthe gallery: ' + OUT + '/index.html');
} finally {
  await dev.close();
}

function esc(s) { return String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c])); }
function indexHtml(results, limits) {
  const forms = Object.keys(FORMS);
  const head = forms.map(f => `<th>${esc(FORMS[f].label)}<br><small>${FORMS[f].w}×${FORMS[f].h} @${FORMS[f].dsf}</small></th>`).join('');
  const rows = Object.entries(results).map(([name, byForm]) => {
    const first = Object.values(byForm)[0] || {};
    const cells = forms.map(f => {
      const r = byForm[f] || {};
      const notes = [];
      if (r.failed) notes.push('<b class=bad>failed: ' + esc(r.failed) + '</b>');
      if (r.prepare) notes.push('<span class=bad>' + esc(r.prepare) + '</span>');
      if (r.url && r.url !== first.path) notes.push('ended on ' + esc(r.url));
      if (r.mode && r.mode !== 'mobile') notes.push('<span class=bad>mode: ' + esc(r.mode) + '</span>');
      if (r.sideways) notes.push('<span class=bad>scrolls sideways</span>');
      if (r.small) notes.push(r.small + ' target(s) under 48 px on screen');
      if (r.errors && r.errors.length) notes.push('<span class=bad>page errors: ' + esc(r.errors.join(' | ')) + '</span>');
      const img = `${name}--${f}.png`;
      return `<td><a href="full/${img}" title="the whole page"><img loading=lazy src="${img}" style="width:${Math.round(FORMS[f].w / 3.2)}px"></a>` +
             `<div class=n>${notes.join('<br>')}</div></td>`;
    }).join('');
    return `<tr><th class=row>${esc(name)}<br><small>${esc(first.what)}<br><code>${esc(first.path)}</code></small></th>${cells}</tr>`;
  }).join('\n');
  const refused = limits.filter(l => l.refused);
  const ran = limits.filter(l => l.refused === false);
  return `<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Before gallery</title><style>
:root{--ink:#1d1d1b;--paper:#fbfaf7;--line:#d9d6cf;--bad:#a1132b}
@media (prefers-color-scheme: dark){:root{--ink:#ecebe6;--paper:#1b1b1a;--line:#3a3936;--bad:#ff7d8f}}
body{margin:16px;font:14px/1.4 system-ui,sans-serif;color:var(--ink);background:var(--paper)}
table{border-collapse:collapse}td,th{border:1px solid var(--line);padding:6px;vertical-align:top}
th.row{text-align:left;position:sticky;left:0;background:var(--paper);max-width:180px}
thead th{position:sticky;top:0;background:var(--paper);z-index:1}
img{display:block;border:1px solid var(--line)}.n{font-size:12px;max-width:400px}.bad{color:var(--bad)}
</style></head><body>
<h1>Before: today's mobile pages on a device</h1>
<p>Made ${esc(new Date().toISOString())} by <code>tests/applauncher/gallery.mjs</code>: the launcher's seeded shelf, a device's
limits on, touch emulated (an Android WebView's user agent), the app-mode switch set (ignored until lane 1A is merged).
A picture is what the screen shows; a click opens the whole page. "Targets under 48 px" counts links, buttons and fields
drawn on the first screen that are less than 48 px wide or high.</p>
<p>The device's server ran ${ran.length} command(s) and was refused ${refused.length}:
${refused.map(l => '<br><code>' + esc(l.caller) + '</code>: ' + esc((l.argv || []).join(' '))).join('')}</p>
<table><thead><tr><th></th>${head}</tr></thead><tbody>
${rows}
</tbody></table></body></html>
`;
}

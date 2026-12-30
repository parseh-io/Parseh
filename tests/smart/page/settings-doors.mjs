// SPDX-License-Identifier: GPL-3.0-or-later
/* EVERY PAGE OF PARSEH, OPENED ONCE on a computer and once on a telephone's browser, for what each of them owes a person: a link
   to its own page of the guide that can be pressed (lib/guidelink.js), no command to type, no sideways scroll, and a heading that
   can be read in the light, the dark and the sepia theme.  The app's own pages are the tests/app_*.mjs suites'. */
import { page } from '../stage.mjs';
import { faint, look } from './app-looks.mjs';

const COMMAND = '(python3? [\\w/.-]+\\.py|\\./(?:serve|build)\\.sh|pip install|conda run)';
/* the guide links on the screen, and whether a bar has two */
const links = t => t.see(() => ({
  seen: [...document.querySelectorAll('a[href^="/guide"]')].filter(a => { const r = a.getBoundingClientRect(); return r.width && r.height && getComputedStyle(a).visibility !== 'hidden' && r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth; })
    .map(a => ({href: a.getAttribute('href'), h: a.getBoundingClientRect().height, bar: !!a.closest('.parseh-bar, header')})),
  twice: [...document.querySelectorAll('.parseh-bar, header.topbar, header.m-topbar, body > header')].filter(b => b.querySelectorAll('a[href^="/guide"]').length > 1).length}));

/* where a page has no room in its bar: its line at the foot, or the foot of the ⚙ sheet */
async function guide(t) {
  let l = await links(t);
  if (l.seen.length) return {...l, where: 'bar'};
  if (await t.shown('.px-guide-end a')) { await t.bring('.px-guide-end a'); l = await links(t); return {...l, where: 'foot'}; }
  if (!await t.shown('[data-parseh-gear]')) return {...l, where: 'nowhere'};
  await t.press('[data-parseh-gear]');
  if (await t.shown('.pg-panel .px-guide-foot')) await t.bring('.pg-panel .px-guide-foot');
  l = await links(t);
  return {...l, where: 'sheet'};
}

const PARTS = 4;
for (const form of ['desk', 'mobile']) for (let k = 0; k < PARTS; k++)
  page(`${form}: every page, ${k + 1} of ${PARTS}`, {scene: 'device/every door', form, refusals: [/timings\.json/]}, async t => {
    const all = [...Object.entries(t.notes.doors), ...t.notes.settings.map(p => [p, ''])];
    for (const [path, want] of all.filter((_, i) => i % PARTS === k)) {
      const tag = `${form} ${path.replace(/^\/(books|exercises\/deck)\/.*?\/([^/]*\/?)$/, '/$1/…/$2').replace(/^\/youtube\/v\/.*/, '/youtube/v/…/')}`;
      await t.open(path);
      // a reader asks where to go when it opens on a device that has not read the book
      if (await t.shown('.pf-bar .pf-stay')) await t.press('.pf-bar .pf-stay');
      t.eq(await t.sideways(), 0, `${tag}: no sideways scroll`);
      t.eq(await look(t, 'past'), '', `${tag}: nothing sticks out of the page`);
      t.eq(await t.see(re => (document.body.innerText.match(new RegExp(re, 'g')) || []), path === '/youtube/' ? COMMAND + '|PROMPT\\.md' : COMMAND), [], `${tag}: it tells nobody to type a command`);
      for (const theme of ['light', 'dark', 'sepia']) {
        t.eq((await faint(t, theme, 'h1.idx, .lang-head .name', 3)).out, [], `${tag}: its heading can be read, ${theme}`);
        t.eq((await faint(t, theme, 'h2.part, .foot')).out, [], `${tag}: and its parts’ headings and its foot, ${theme}`);
        if (/settings|dictionary|words|licences|texts/.test(path)) t.eq((await faint(t, theme, 'main a[href]')).out, [], `${tag}: and every link and button it leads on with, ${theme}`);
      }
      const g = await guide(t);
      if (form === 'mobile' && path.includes('likelihood')) continue;                 // no door leads a telephone there
      t.ok(g.seen.length > 0, `${tag}: a link to the guide can be seen`, g);
      if (want) t.has(g.seen.map(a => a.href), '/guide/site/' + want, `${tag}: to its own page of it`);
      t.eq(g.twice, 0, `${tag}: no bar has two`);
      if (g.where === 'foot') t.ok((await t.box('.px-guide-end a')).h >= 44, `${tag}: a finger finds it`);
      if (g.seen.length) t.eq((await t.see(h => fetch(h).then(r => r.status), g.seen[0].href.split('#')[0])), 200, `${tag}: and that page is there`);
    }
  });

/* the Dictionary's filled buttons are links too: the links' colour once hid their words, magenta on magenta */
for (const form of ['desk', 'mobile'])
  page(`${form}: the Dictionary's links and buttons`, {scene: 'device/every door', form, open: '/dictionary/'}, async t => {
    t.ok((await t.texts('main a.dd-primary')).some(x => /^Get a dictionary in /.test(x)), `${form}: it offers a dictionary that is not here`);
    for (const theme of ['light', 'dark', 'sepia']) { const f = await faint(t, theme, 'main a[href]'); t.eq([f.of > 5, f.out], [true, []], `${form}: each can be read, ${theme}`); }
  });

/* the hub has the guide already, on both layouts */
for (const form of ['desk', 'mobile'])
  page(`${form}: the first page`, {scene: 'device/every door', form, open: true}, async t => {
    t.eq(await t.count('.px-guide, .px-guide-end'), 0, `${form}: the first page keeps its own links to the guide and gains none`);
    t.eq(await t.sideways(), 0, `${form}: and has no sideways scroll`);
  });

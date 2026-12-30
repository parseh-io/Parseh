// SPDX-License-Identifier: GPL-3.0-or-later
/* IN THE APP, THE TEXT KEEPS ITS PLACE UNDER THE BAR (a0.8.8): page/hub-bars.mjs's measure on every page the app has, the device held in each of
   its seven forms.  The app's one bar (lib/appbar.js) comes once the page is read, since it says the page's title: its room is there from the
   first frame (lib/appbar.css). */
import { page, APP_FORMS } from '../stage.mjs';
import { opened, watched, wrong } from '../scenes/hub-bars.mjs';
import { GROUPS, OPENED, ABSENT } from './app-looks.mjs';

for (const [group, all] of Object.entries(GROUPS)) for (const half of [0, 1])
  page(`under the app's bar: ${group}, ${half ? 'held sideways and beside another app' : 'held upright'}`, {scene: 'app/every bar', form: 'phone', refusals: [/\/timings\.json$/, /__add\/book\?book=$/, /waveform\.json$/, ABSENT]}, async t => {
    await watched(t);
    for (const name of all.filter(n => !OPENED[n])) {
      const bad = [];
      for (const form of APP_FORMS.filter(f => /sideways|split|1133/.test(f) === !!half)) {
        await t.turn(form);
        const g = await opened(t, t.notes.at[name], t.notes.waits[name], {app: true}), say = g ? wrong(g) : 'no bar';
        if (say) bad.push(`${form}: ${say} ${JSON.stringify(g)}`);
      }
      t.eq(bad, [], `${name}: what is under the bar keeps its place, and no empty room is left`);
    }
  });

/* THE EDITOR IS A DEVICE'S FROM ITS FIRST PAINT (a0.8.8): the computer's bar, "Stop server" among its buttons, was there until its scripts came */
page('an editor whose scripts are late', {scene: 'app/every bar', form: 'phone'}, async t => {
  await t.page.addInitScript(() => { const S = window.__stop = []; new MutationObserver(() => { const b = document.querySelector('#btn-stop'); if (b && b.getClientRects().length) S.push(document.readyState); }).observe(document, {childList: true, subtree: true, attributes: true}); });
  await t.open('/licences/');
  const where = () => t.see(() => { const r = document.querySelector('#src').getBoundingClientRect(), c = getComputedStyle(document.querySelector('#src')); return [Math.round(r.left + parseFloat(c.paddingLeft)), Math.round(r.top + parseFloat(c.paddingTop)), Math.round(r.width), c.fontSize, c.direction]; });
  for (const name of ['the editor', 'the Persian editor', "a note's edit"]) for (const [form, layout] of [['phone', ''], ['phone-sideways', ''], ['tablet', ''], ['tablet-sideways', ''], ['tablet-sideways', 'one'], ['tablet', 'two'], ['phone', 'stacked'], ['phone-sideways', 'stacked'], ['tablet', 'stacked']]) {
    const at = `${name}, ${form}${layout && ', the layout chosen: ' + layout}`;
    await t.turn(form);
    await t.see(l => { for (const k of ['narrow', 'short', 'medium', 'wide']) if (l) localStorage.setItem('parseh_editor_layout:' + k, l); else localStorage.removeItem('parseh_editor_layout:' + k); }, layout);
    const h = t.holdAnswer({test: said => /^GET [^?]+\/static\/(app|exform|live|editor|gear|appedit|promptpick)\.js/.test(said)});
    await t.page.goto('http://127.0.0.1:8000' + t.notes.at[name], {waitUntil: 'commit'});
    let is = false; for (let k = 0; k < 300 && !is; k++) { await t.drawn(); is = await t.see(() => !!document.querySelector('#src') && document.querySelector('#src').getClientRects().length > 0); }
    const first = is && await where(), bars = await t.see(() => [...document.querySelectorAll('header.topbar,#editor-livebar,#btn-stop')].filter(e => e.getClientRects().length).length);
    t.eq([is, bars], [true, 0], `${at}: the text is there before the scripts, and nothing of the computer's bar`);
    await h.go(); await t.move(1500); await t.settle();
    const last = await where();
    t.ok(Math.abs(first[0] - last[0]) <= 1 && Math.abs(first[1] - last[1]) <= 1 && Math.abs(first[2] - last[2]) <= 50 && first[3] === last[3] && first[4] === last[4], `${at}: the text does not move when they come`, [first, last]);      // (50: the divider's two buttons)
    t.eq(await t.see(() => window.__stop), [], `${at}: "Stop server" can be pressed at no moment`);
  }
});

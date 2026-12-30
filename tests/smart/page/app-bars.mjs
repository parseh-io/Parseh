// SPDX-License-Identifier: GPL-3.0-or-later
/* IN THE APP, THE TEXT KEEPS ITS PLACE UNDER THE BAR (a0.8.8): page/hub-bars.mjs's measure on every page the app has, the device held in each of
   its seven forms.  The app's one bar (lib/appbar.js) comes once the page is read, since it says the page's title: its room is there from the
   first frame (lib/appbar.css). */
import { page, APP_FORMS } from '../stage.mjs';
import { opened, watched, wrong } from '../scenes/hub-bars.mjs';
import { GROUPS, OPENED } from './app-looks.mjs';

// FOUND HERE AND REPORTED (2026-12-30): until its scripts have come an editor wears the computer's bar, 140 to 356 px of it, and the text jumps
const REPORTED = /^(the editor|the Persian editor|a note's edit)$/;
for (const [group, all] of Object.entries({...GROUPS, 'the looking up': ['the dictionary', 'the texts', 'the names of a video']})) for (const half of [0, 1])
  page(`under the app's bar: ${group}, ${half ? 'held sideways and beside another app' : 'held upright'}`, {scene: 'app/every bar', form: 'phone', refusals: [/\/timings\.json$/, /__add\/book\?book=$/, /waveform\.json$/]}, async t => {
    await watched(t);
    for (const name of all.filter(n => !OPENED[n] && !REPORTED.test(n))) {
      const bad = [];
      for (const form of APP_FORMS.filter(f => /sideways|split|1133/.test(f) === !!half)) {
        await t.turn(form);
        const g = await opened(t, t.notes.at[name], t.notes.waits[name], {app: true}), say = g ? wrong(g) : 'no bar';
        if (say) bad.push(`${form}: ${say} ${JSON.stringify(g)}`);
      }
      t.eq(bad, [], `${name}: what is under the bar keeps its place, and no empty room is left`);
    }
  });

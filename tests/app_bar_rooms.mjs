// SPDX-License-Identifier: GPL-3.0-or-later
/* IN THE APP, THE TEXT KEEPS ITS PLACE UNDER THE BAR (a0.8.8): tests/smart/page/hub-bars.mjs's measure on the pages the app has, in every
   form of tests/lib/applaunch.mjs, a book's reader and Settings' own index among them.  The app's one bar (lib/appbar.js) comes
   once the page is read, since it says the page's title: its room is there from the first frame (lib/appbar.css).

     CHROME_BIN=... PARSEH_PYTHON=... deno run --allow-all tests/app_bar_rooms.mjs
   BAR_ONLY=<regex on the page's name>: less of it.  BAR_TABLE=1 prints every page's px. */
import { startDevice } from './lib/applaunch.mjs';
import { heads, measured, watch, wrong } from './lib/barrooms.mjs';
import { check, done } from './lib/check.mjs';

Deno.chdir(await Deno.realPath(new URL('..', import.meta.url)));
const TABLE = !!Deno.env.get('BAR_TABLE'), ONLY = new RegExp(Deno.env.get('BAR_ONLY') || '.');
  const dev = await startDevice({form: 'phone', tree: 'seeded', headless: true});
  const s = dev.seeded, deck = `/exercises/deck/${s.decks.en.folder}/${s.decks.en.slug}`, paths = {'Books': '/m/books/', 'Videos': '/m/videos/', 'the studio library': '/studio/', 'Exercises': '/exercises/', 'Texts': '/texts/', 'Dictionary': '/dictionary/',
    'Review later': '/later/', 'Words': '/words/', 'Settings': '/settings/', 'the hub': '/', 'the studio editor': '/studio/new', 'Add a book': '/m/books/add/', 'Add a video': '/m/videos/add/', 'a book': s.readers.fa, 'a book in Japanese': s.readers.ja, 'the player': `/youtube/v/${s.video}/`,
    'a deck': deck + '/', 'studying a deck': deck + '/study', 'cramming a deck': deck + '/cram', 'a studio document': `/studio/doc/${s.docs[1].id}`};
  for (const m of (await (await fetch(dev.base + '/settings/', {headers: {Cookie: 'parseh_app_key=' + dev.key}})).text()).matchAll(/href="(\/settings\/[a-z-]+\/)"/g)) paths['Settings, ' + m[1].split('/')[2]] = m[1];
  await dev.page.context().route(u => u.hostname !== 'localhost' && u.hostname !== '127.0.0.1', r => r.abort());
  await dev.page.addInitScript(watch);
  for (const [name, url] of Object.entries(paths)) {
    if (!url || !ONLY.test(name)) continue;
    const bad = [], all = [];
    for (const form of ['phone', 'phone-sideways', 'tablet', 'tablet-sideways', 'split']) {
      await dev.turn(form);
      const {ok, wait} = await heads(dev.base, url, 'parseh_app_key=' + dev.key);
      if (!ok) { all.push(form + ': not in the app'); continue; }
      const g = await measured(dev.page, dev.base, url, wait);
      await dev.page.unrouteAll({behavior: 'ignoreErrors'});
      all.push(`${form}: ${g ? g.moved + ` (${g.bar[1]})` : 'no bar'}`);
      if (wrong(g)) bad.push(form + ': ' + wrong(g));
    }
    if (TABLE) console.log('  == the app,', name, '|', all.join('; '));
    check(!bad.length, `the app, ${name}: what is under the bar keeps its place in every form`, bad.join(' | '));
  }
  await dev.close();
done();

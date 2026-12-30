// SPDX-License-Identifier: GPL-3.0-or-later
/* WHICH OF TWO RELEASES IS THE OLDER, as the page says it (lib/keep.js older): the table lib/version.py's rule is asked too
   (core-mobile-pages.py). */
import { fn } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

fn('which of two releases is the older', t => {
  const body = Deno.readTextFileSync(ROOT + '/lib/keep.js').split('function vkey(v) {')[1].split('  function released(')[0];
  const older = new Function('function vkey(v) {' + body + '; return older;')();
  for (const [a, b, before] of JSON.parse(Deno.readTextFileSync(ROOT + '/tests/fixtures/versions.json')))
    t.eq(older(a, b), before, `${a} ${before ? 'is' : 'is not'} older than ${b}`);
});

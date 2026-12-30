// SPDX-License-Identifier: GPL-3.0-or-later
/* WHICH FIREFOX A TEST MAY START (tests/lib/firefox_webdriver.mjs): one that Playwright keeps; the computer's own, whoever
   names it and by whatever link, only where PARSEH_TEST_SYSTEM_FIREFOX=1 says so.  Nothing is started here: homes of the test's own, with empty files in them. */
import { fn } from '../fn.mjs';
import { firefoxPaths, noFirefox } from '../../lib/firefox_webdriver.mjs';

fn('firefox: one that Playwright keeps, the own one only by the switch', t => {
  const at = Deno.realPathSync(Deno.makeTempDirSync({prefix: 'ff-'})), was = ['HOME', 'FIREFOX_BIN', 'GECKODRIVER', 'PARSEH_TEST_SYSTEM_FIREFOX'].map(k => [k, Deno.env.get(k)]);
  const file = p => { Deno.mkdirSync(at + '/' + p.replace(/\/[^/]*$/, ''), {recursive: true}); Deno.writeTextFileSync(at + '/' + p, ''); return at + '/' + p; };
  const which = (home, named) => { Deno.env.set('HOME', at + '/' + home); if (named) Deno.env.set('FIREFOX_BIN', named); else Deno.env.delete('FIREFOX_BIN'); return firefoxPaths().bin; };
  try {
    Deno.env.delete('GECKODRIVER'); Deno.env.delete('PARSEH_TEST_SYSTEM_FIREFOX');
    const own = file('snap/firefox/firefox'), kept = file('b/.cache/ms-playwright/firefox-1999/firefox/firefox');
    Deno.mkdirSync(at + '/a/.cache/ms-playwright', {recursive: true});
    Deno.mkdirSync(at + '/c/.cache/ms-playwright/firefox-2000/firefox', {recursive: true});
    Deno.symlinkSync(own, at + '/c/.cache/ms-playwright/firefox-2000/firefox/firefox');
    t.eq([which('none'), which('a')], ['', ''], 'none kept: none, whatever the computer has');
    t.ok(/only with PARSEH_TEST_SYSTEM_FIREFOX=1/.test(noFirefox()), 'and it is said why');
    t.eq([which('a', own), which('b', own)], ['', ''], "the computer's own, named: refused, also beside one that is kept");
    t.eq(which('c'), '', "a link in Playwright's folder to the computer's own: refused");
    t.eq([which('b'), which('b', kept), noFirefox()], [kept, kept, ''], 'the one kept is taken');
    for (const v of ['', '0', 'no']) { Deno.env.set('PARSEH_TEST_SYSTEM_FIREFOX', v); t.eq(which('a', own), '', 'the switch says ' + JSON.stringify(v) + ': refused'); }
    Deno.env.set('PARSEH_TEST_SYSTEM_FIREFOX', '1');
    t.eq([which('a', own), firefoxPaths().own, noFirefox()], [own, true, ''], 'the switch on: the own one, and it is known for that');
    t.eq([which('b'), firefoxPaths().own], [kept, false], 'and one that is kept comes before it');
  } finally {
    for (const [k, v] of was) if (v === undefined) Deno.env.delete(k); else Deno.env.set(k, v);
    Deno.removeSync(at, {recursive: true});
  }
});

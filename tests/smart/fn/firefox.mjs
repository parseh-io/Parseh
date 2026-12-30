// SPDX-License-Identifier: GPL-3.0-or-later
/* WHICH FIREFOX A TEST MAY START (tests/lib/firefox_webdriver.mjs): one that Playwright keeps, never the computer's own, whoever
   names it and by whatever link.  Nothing is started here: homes of the test's own, with empty files in them. */
import { fn } from '../fn.mjs';
import { firefoxPaths, noFirefox } from '../../lib/firefox_webdriver.mjs';

fn('firefox: only one that Playwright keeps', t => {
  const at = Deno.realPathSync(Deno.makeTempDirSync({prefix: 'ff-'})), was = ['HOME', 'FIREFOX_BIN', 'GECKODRIVER'].map(k => [k, Deno.env.get(k)]);
  const file = p => { Deno.mkdirSync(at + '/' + p.replace(/\/[^/]*$/, ''), {recursive: true}); Deno.writeTextFileSync(at + '/' + p, ''); return at + '/' + p; };
  const which = (home, named) => { Deno.env.set('HOME', at + '/' + home); if (named) Deno.env.set('FIREFOX_BIN', named); else Deno.env.delete('FIREFOX_BIN'); return firefoxPaths().bin; };
  try {
    Deno.env.delete('GECKODRIVER');
    const own = file('snap/firefox/firefox'), kept = file('b/.cache/ms-playwright/firefox-1999/firefox/firefox');
    Deno.mkdirSync(at + '/a/.cache/ms-playwright', {recursive: true});
    Deno.mkdirSync(at + '/c/.cache/ms-playwright/firefox-2000/firefox', {recursive: true});
    Deno.symlinkSync(own, at + '/c/.cache/ms-playwright/firefox-2000/firefox/firefox');
    t.eq([which('none'), which('a')], ['', ''], 'none kept: none, whatever the computer has');
    t.ok(/never started/.test(noFirefox()), 'and it is said why');
    t.eq([which('a', own), which('b', own)], ['', ''], "the computer's own, named: refused, also beside one that is kept");
    t.eq(which('c'), '', "a link in Playwright's folder to the computer's own: refused");
    t.eq([which('b'), which('b', kept), noFirefox()], [kept, kept, ''], 'the one kept is taken');
  } finally {
    for (const [k, v] of was) if (v === undefined) Deno.env.delete(k); else Deno.env.set(k, v);
    Deno.removeSync(at, {recursive: true});
  }
});

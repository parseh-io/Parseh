// SPDX-License-Identifier: GPL-3.0-or-later
/* Settings -> Models (lib/sentmodelpage.py) as a person meets it: LaBSE's install with its Stop, Go on, failure and Remove, and
   the writing model's program and file.  The download is made up (scenes/settings.py); the installer itself, pip and the
   worker are tests/test_sentmodel.py, the writing model's tests/test_glossmodel*.py. */
import { page } from '../stage.mjs';

const at = (name, o, fn) => page('models: ' + name, {scene: 'settings/models', form: 'desk', open: true, ...o}, fn);
const flat = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ');
const DOOR = 'a.door[href="/settings/sentence-model/"]';
const later = async (t, n) => { for (let i = 0; i < n; i++) await t.move(1000); await t.settle(); };

at('before it is installed', {}, async t => {
  t.has(await flat(t, '[data-sm-download]'), 'PyTorch and transformers', 'the download is said, in its two parts');
  t.has(await flat(t, '[data-sm-kept]'), 'MB', 'and what is kept on disk');
  const credit = await flat(t, '[data-sm-credit]');
  t.eq(['Apache-2.0', 'PyTorch', 'BSD-3-Clause', 'transformers', 'no part of the model'].filter(w => !credit.includes(w)), [], 'the licences come before any button is pressed');
  t.ok(/^Install: \d+ MB to fetch$/.test(await t.text('#sm-get')), 'one Install names what it fetches', await t.text('#sm-get'));
  await t.open('/settings/');
  t.has(await flat(t, DOOR), 'Models', 'Settings has the door');
  t.has(await flat(t, DOOR), 'none installed', 'which says nothing is installed');
});

at('Install, Stop, Go on', {}, async t => {
  await t.press('#sm-get'); await later(t, 2);
  t.has(await t.text('[data-sm-getting]'), 'Fetching the model', 'its line says what is fetched');
  const bar = +(await t.attr('.sm .bar[role="progressbar"]', 'aria-valuenow'));
  await later(t, 1);
  t.ok(bar > 0 && +(await t.attr('.sm .bar', 'aria-valuenow')) > bar, 'the bar moves', bar);
  await t.press('#sm-stop'); await later(t, 2);
  t.has(await t.text('[data-sm-stopped]'), 'What arrived is kept', 'Stop says what is kept');
  t.has(await t.text('#sm-get'), 'Go on', 'and the button says Go on');
  await t.later('what was asked');
  await t.press('#sm-get'); await later(t, 30);
  t.eq(await t.count('[data-sm-state="installed"]'), 1, 'Go on ends installed');
  const asked = await t.later('what was asked');
  t.ok(/^bytes [1-9]/.test(asked.from || ''), 'it asked for the rest only', asked);
  t.eq(asked.files.filter(f => f.startsWith('/w/')), [], 'and not for the program again');
  await t.open('/settings/');
  t.has(await flat(t, DOOR), 'LaBSE installed', 'the door says it is installed');
});

at('a server that fails', {}, async t => {
  await t.later('the server is busy');
  await t.press('#sm-get'); await later(t, 40);
  const said = await t.text('[data-sm-failed]');
  t.has(said, '503', 'it says what the server answered');
  t.has(said, 'Go on', 'and what to do');
  t.ok(!/Traceback|Error:/.test(said), 'in words', said);
  await t.later('the server answers again');
  await t.press('#sm-get'); await later(t, 30);
  t.eq(await t.count('[data-sm-state="installed"]'), 1, 'and Go on installs it');

  await t.press('#sm-ask');
  t.has(await t.text('.sm .ask'), 'Remove the sentence model?', 'Remove asks first');
  await t.press('#sm-keep');
  t.eq(await t.count('[data-sm-state="installed"]'), 1, 'Keep it keeps it');
  await t.press('#sm-ask'); await t.press('#sm-remove'); await later(t, 1);
  t.eq(await t.count('[data-sm-state="absent"]'), 1, 'Remove takes it');
  t.ok(/^Install: /.test(await t.text('#sm-get')), 'and it can be installed again', await t.text('#sm-get'));
});

at('the writing model, its program and its file', {}, async t => {
  t.eq([await t.count('[data-wm-program="absent"]'), await t.count('[data-wm-model="absent"]')], [1, 1], 'neither is here, and it says so');
  t.has(await t.text('[data-wm-get="small"]'), 'Install it and its program', 'one Install fetches both');
  t.eq(await t.see(() => document.querySelector('[data-wm-get="small"]').disabled), false, 'and it can be pressed');
  await t.later('a writing model put there by hand'); await t.reload();
  const says = await flat(t, '[data-wm-model="here"]');
  t.has(says, 'here already', 'a file put there by hand is said to be here');
  t.has(says, 'Not tried yet', 'and not in use');
  t.ok(/^Use it and install its program: \d+ MB$/.test(await t.text('[data-wm-get="small"]')), 'its button names the program and how much that fetches', await t.text('[data-wm-get="small"]'));
  t.has(await t.text('[data-wm-get="medium"]'), 'Install it and its program', 'the other sizes are still to fetch');
});

at('a device let in, where the program has to be built', {scene: 'settings/models, let in', form: 'mobile'}, async t => {
  t.has(await flat(t, '[data-wm-elsewhere]'), 'open this page there', 'it says where to do it');
  t.eq(await t.see(() => ['#sm-get', '[data-wm-get="small"]'].map(s => document.querySelector(s).disabled)), [false, true], 'LaBSE can be installed from here, the program not');
  t.has(await flat(t, '.whomay'), 'some controls changed on the computer only', 'and the page says some controls are the computer’s');
  t.eq(await t.see(() => [...document.querySelectorAll('#sm button')].map(e => [e.textContent.slice(0, 24), Math.round(e.getBoundingClientRect().height)]).filter(x => x[1] && x[1] < 44)), [], 'every button is a finger tall');
});

/* one look at each drawing: the computer's page and a telephone's */
for (const form of ['desk', 'mobile'])
  at(`${form}: it fits`, {form}, async t => {
    t.eq(await t.sideways(), 0, `${form}: no sideways scroll`);
    t.eq(await t.see(() => [...document.querySelectorAll('main *')].filter(e => e.getBoundingClientRect().right > document.documentElement.clientWidth + 1).map(e => e.tagName + '.' + e.className)), [], `${form}: nothing is wider than the page`);
    if (form === 'mobile') return;
    await t.see(() => localStorage.setItem('parseh_mode', 'mobile')); await t.page.context().addCookies([{name: 'parseh_mode', value: 'mobile', url: t.page.url()}]);
    await t.open('/settings/');
    t.eq(await t.shown(DOOR), false, 'the phone form of Settings has no door to it');
    await t.open('/settings/sentence-model/');
    t.eq(await t.shown('.sdoors a[href="/settings/sentence-model/"]'), false, 'nor has the row of doors');
  });

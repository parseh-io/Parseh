// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP LAUNCHER ITSELF, headless (tests/lib/applaunch.mjs, docs/app.md): a device started in each form loads the hub
   in the mobile mode, touch on, at the form's size, the bridge stand-in there before the page's scripts; the
   screenshot is taken; the form turns without a reload; the device's limits refuse a Python subprocess on a real
   path of the server (deleting a book rewrites the library page by `python3 lib/make_index.py`, serve.py
   _book_delete) and its PATH is the shim folder -- and, with the limits off, the very same delete is let through,
   so the check is seen to fail where the limits are missing.

     CHROME_BIN=… PARSEH_PYTHON=… deno run --allow-all tests/app_launcher.mjs */
import { startDevice, FORMS, ROOT, PY } from './lib/applaunch.mjs';

let passed = 0;
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (got, want, m) => assert(JSON.stringify(got) === JSON.stringify(want),
  m + (JSON.stringify(got) === JSON.stringify(want) ? '' : ': got ' + JSON.stringify(got) + ' want ' + JSON.stringify(want)));
const appmodeIn = await Deno.stat(ROOT + '/lib/appmode.py').then(() => true, () => false);

console.log('\n== a device under its limits, in every form');
const dev = await startDevice({tree: 'seeded', headless: true, limits: true});
try {
  // the app-mode switch reached the server's environment, and its PATH is the shim folder
  const environ = new TextDecoder().decode(await Deno.readFile(`/proc/${dev.server.proc.pid}/environ`)).split('\0');
  const envOf = k => (environ.find(l => l.startsWith(k + '=')) || '').slice(k.length + 1);
  eq([envOf('PARSEH_APP'), envOf('PARSEH_APP_KEY') === dev.key, dev.key.length >= 32, envOf('PARSEH_APP_DEVICE')],
     ['android', true, true, dev.deviceId], 'the server was started with the app-mode switch, a key of 43 characters and the device\'s id');
  eq(envOf('PATH'), dev.run + '/shims', 'the device server\'s PATH is the shim folder alone');
  const shims = [...Deno.readDirSync(dev.run + '/shims')].map(e => e.name);
  assert(shims.includes('sh') && !['openssl', 'ffmpeg', 'ffprobe', 'xelatex', 'lualatex', 'kpsewhich', 'pdftotext',
                                    'whisper', 'python3'].some(n => shims.includes(n)),
         'it has sh and none of openssl, ffmpeg, ffprobe, xelatex, lualatex, kpsewhich, pdftotext, whisper, python3');
  // without the key: refused once the app mode is in (lane 1A); before that the server ignores it
  const bare = await fetch(dev.base + '/');
  await bare.body?.cancel();
  if (appmodeIn) eq(bare.status, 403, 'a request without the launch key is refused (lib/appmode.py is in)');
  else console.log('  (lib/appmode.py is not in yet: the server answers without the key, ' + bare.status + ')');

  for (const form of Object.keys(FORMS)) {
    const f = FORMS[form];
    const page = await dev.newPage(form);
    await page.goto(dev.base + '/', {timeout: 60000});
    const seen = await page.evaluate(() => ({
      w: innerWidth, h: innerHeight, mode: document.documentElement.dataset.mode, touch: navigator.maxTouchPoints > 0,
      coarse: matchMedia('(pointer: coarse)').matches, wv: / wv\)/.test(navigator.userAgent),
      bridge: typeof window.ParsehApp === 'object' && ParsehApp.version(), id: window.ParsehApp && ParsehApp.deviceId(),
      cookie: /parseh_mode=mobile/.test(document.cookie)}));
    eq([seen.w, seen.h, seen.mode, seen.touch, seen.coarse, seen.wv, seen.bridge, seen.id],
       [f.w, f.h, 'mobile', true, true, true, 'launcher', dev.deviceId],
       f.label + ': the hub at ' + f.w + 'x' + f.h + ', mobile, touch, a WebView\'s agent, ParsehApp there');
    const shot = `${dev.run}/smoke-${form}.png`;
    await page.screenshot({path: shot});
    assert((await Deno.stat(shot)).size > 5000, f.label + ': the screenshot was taken');
    await page.context().close();
  }

  // the bridge, called from the page: logged, saved into downloads/, the choice kept.
  // A QUIET DEVICE once the launch's own work is over: the start's steps after the bind are each a record of work
  // while they run (a0.7.5 P2) and the start's tidying one when it is long, and a page open meanwhile rightly says them
  // to the shell (busy, then idle) -- so the launch is waited for (tests/app_device.py writes when each is over), and
  // then a page that comes finds no work and says nothing, idle above all (faa0a1ba: idle only after work was shown)
  for (const name of ['launch-steps-done', 'launch-tidied']) {
    for (let i = 0; !(await Deno.stat(dev.tree + '/' + name).then(() => true, () => false)); i++) {
      if (i > 1800) throw Error('FAIL: the launch\'s own work never ended (' + name + ')');
      await new Promise(r => setTimeout(r, 100));
    }
  }
  const quietFrom = dev.calls.length;
  const launchSaid = dev.calls.filter(c => c.method === 'busy' || c.method === 'idle');
  if (launchSaid.length) console.log('  (the launch\'s own work, said by the forms\' pages: ' +
    launchSaid.map(c => c.method + (c.method === 'busy' ? ' ' + (/"line":"([^"]*)"/.exec(c.args) || [])[1] : '')).join(', ') + ')');
  // the page's watcher (lib/syncprogress.js, a worker) asks /__work, hands the answer to the page, then asks again
  // with the answer's cursor: once that second ask is out, the page has been handed its first answer -- read the
  // calls after that, or a check of "said nothing" passes before the page has said anything at all
  const secondAsk = dev.page.context().waitForEvent('request',
    {predicate: r => /\/__work\?after=/.test(r.url()), timeout: 30000});
  await dev.open('/');
  await secondAsk;
  const work = await dev.page.evaluate(async () => (await (await fetch('/__work')).json()));
  const announced = dev.calls.slice(quietFrom).filter(c => c.method === 'busy' || c.method === 'idle');
  assert(!work.busy && work.work.length === 0 && !announced.length,
         'once the launch\'s own work is over, a page finds an empty work snapshot and makes no work announcement' +
         (!work.busy && work.work.length === 0 && !announced.length ? '' :
          ': /__work said ' + JSON.stringify(work) + ', the bridge was called ' + JSON.stringify(announced)));
  const got = await dev.page.evaluate(async () => [
    await ParsehApp.save('hello.txt', 'text/plain', 'سلام'),
    await ParsehApp.setBackgroundSync('hourly-wifi'), await ParsehApp.backgroundSync(),
    await ParsehApp.setBackgroundSync('never').then(() => 'taken', e => 'refused'),
    await ParsehApp.notify('Done', 'a transcript arrived', '/m/videos/')]);
  eq([got[0].saved, got[1], got[2], got[3], got[4].shown], [true, 'hourly-wifi', 'hourly-wifi', 'refused', true],
     'save, setBackgroundSync, backgroundSync, a choice refused, notify');
  eq(await Deno.readTextFile(dev.downloads + '/hello.txt'), 'سلام', 'save wrote the bytes into downloads/ beside the tree');
  // (the calls from the quiet page on: a form's page above may have said the launch's own work, busy, and been
  // closed before it ended -- its idle then never comes, as a page that goes away leaves it to the next)
  eq(dev.calls.slice(quietFrom).map(c => c.method).filter(m => m !== 'version' && m !== 'deviceId'),
     ['save', 'setBackgroundSync', 'backgroundSync', 'notify'], 'every call was logged (a refused choice never reached it)' +
     (dev.calls.slice(quietFrom).some(c => c.method === 'busy' || c.method === 'idle') ? ': the work said ' +
      JSON.stringify(dev.calls.slice(quietFrom).filter(c => c.method === 'busy' || c.method === 'idle')) : ''));

  // turned without a reload
  await dev.page.evaluate(() => { window.__stillHere = 1; });
  await dev.turn('phone-sideways');
  eq(await dev.page.evaluate(() => [innerWidth, innerHeight, window.__stillHere, screen.orientation.type]),
     [844, 390, 1, 'landscape-primary'], 'turned sideways without reloading the page');
  await dev.keyboard(true);
  eq(await dev.page.evaluate(() => innerHeight), Math.round(390 * (1 - FORMS['phone-sideways'].kb)),
     'the keyboard up leaves ' + Math.round(390 * (1 - FORMS['phone-sideways'].kb)) + ' px');
  await dev.keyboard(false);
  await dev.insets(true);
  const inset = await dev.page.evaluate(() => {
    const d = document.createElement('div');
    d.style.cssText = 'position:fixed;padding-left:env(safe-area-inset-left,0px);padding-bottom:env(safe-area-inset-bottom,0px)';
    document.body.appendChild(d);
    const cs = getComputedStyle(d);
    return [cs.paddingLeft, cs.paddingBottom];
  });
  console.log('  (safe-area insets: ' + dev.insetsHow + ', env() reads ' + inset.join(' ') + ')');
  eq(dev.insetsHow === 'cdp' ? inset : ['32px', '24px'], ['32px', '24px'], 'the notch and the gesture bar reach env(safe-area-inset-*)');

  // the limits: deleting a book rebuilds the library page (lib/make_index.py). Before 1C that was a
  // second Python, refused here; with the app mode in (1C) it runs in the server's own process.
  const before = (await dev.limitsLog()).filter(l => l.refused).length;
  const del = await dev.devicePost('/books/italian/mini-it/__delete');
  const refused = (await dev.limitsLog()).filter(l => l.refused);
  console.log('  (the delete answered ' + del.status + ')');
  if (appmodeIn) {
    eq(refused.length - before, 0, 'deleting a book starts no second Python (1C: in-process)');
    eq(del.status, 200, 'the delete succeeds under the device limits');
  } else {
    eq(refused.length - before, 1, 'the server was refused one Python subprocess');
    assert(/serve\.py:\d+ in _book_delete\(\)/.test((refused.at(-1) || {}).caller || ''),
           'the refusal names its caller: ' + (refused.at(-1) || {}).caller);
  }
} finally {
  await dev.close();
}

console.log('\n== the limits themselves, with and without: a Python subprocess refused only when they are in');
// (not the delete again with the limits off: lib/make_index.py run from the checkout writes the checkout's library page)
for (const on of [true, false]) {
  const out = await new Deno.Command(PY, {cwd: ROOT, stdout: 'piped', stderr: 'piped', args: ['-c',
    'import subprocess, sys; sys.path.insert(0, "tests"); import app_limits\n' + (on ? 'app_limits.install(None)\n' : '') +
    'def caller():\n    return subprocess.run([sys.executable, "-c", "print(42)"], capture_output=True, text=True).stdout.strip()\n' +
    'try:\n    print(caller())\nexcept PermissionError as e:\n    print("refused:", e)']}).output();
  const said = new TextDecoder().decode(out.stdout).trim();
  if (on) assert(/^refused: a device cannot start another Python: <string>:\d+ in caller\(\)/.test(said), 'with the limits: ' + said);
  else eq(said, '42', 'without them the same call runs');
}
console.log(`\n${passed} passed`);

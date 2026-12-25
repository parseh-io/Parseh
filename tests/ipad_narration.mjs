// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK'S NARRATION ON AN IPAD (a0.8.1, workstream 1), driven in WebKit -- Safari's engine -- dressed as an iPad:
   Safari on an iPad says "Macintosh" in its user agent and is told apart only by its touch (maxTouchPoints 5),
   so the context is WebKit's own Mac user agent with touch and a tablet's 820x1180.

   WHAT THE OWNER SAW: tapping a line played nothing, or played from the start under "audio cannot be seeked --
   open this book from Parseh's library (a plain file server ...)", on a book that came from Parseh.  What was
   read here, request by request: the server answers a range with 206 and Content-Range, through the worker too,
   kept or not, the computer stopped or not; the file is a plain CBR MP3.  The cause was the reader's own test.
   iOS loads NOTHING of a sound before a gesture, whatever `preload` says -- so (b) a tap on a line held its seek
   for metadata that never came, and (c) after ▶ the sound arrives as it plays, its seekable part growing, and
   the old reader judged it unseekable on its first look and blamed the server.  The reader now loads the sound
   on the tap and gives its verdict on evidence (lib/tex2html.py, seekTo).

   iOS's refusal to preload is played here by serving the reader with preload="none" (a route), which is what
   WebKit does on an iPad with any value; Playwright's WebKit on Linux plays sound through GStreamer, not
   Safari's CoreMedia, so what this suite cannot hold is a real iPad's media stack, its home-screen icon and
   Tailscale itself.

   A WORD ON THE PROBE: nothing here reads `seekable` or `duration` from a media event of its own before the
   page has -- read during loadstart, WebKit on Linux was seen to settle on a duration of 0 and nothing
   seekable for good, which once looked like a fault of the worker.  The page is read only after the fact.

   Parts: a) as built, through the worker; b) nothing preloaded, a line tapped; c) nothing preloaded, ▶ and
   then a line; d) ⚙ → On this device: the recordings with their sizes, kept, the computer STOPPED (SIGSTOP:
   silence, as a computer out of reach is), reloaded, a line plays where it is; freed again; e) the warning's
   words where a seek really cannot land; f) a video's film, nothing preloaded, a line tapped. */
import { webkit } from 'npm:playwright-core@1.52.0';
import { gearOpen, gearClose } from './lib/gear_driver.mjs';
// WebKit absent from this computer (Playwright's browsers are fetched one by one): skipped whole and saying so,
// before anything is built or served.  Present but failing to launch stays a red, below.
{
  const wk = webkit.executablePath();
  let here = false;
  try { here = !!wk && Deno.statSync(wk).isFile; } catch (_) {}
  if (!here) {
    console.log(`SKIP: Playwright's WebKit is not installed on this computer (no ${wk || 'executable path'}; docs/releasing.md, "Before you start")`);
    Deno.exit(77);
  }
}

const root = new URL('..', import.meta.url).pathname;
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const td = new TextDecoder();
const sleep = ms => new Promise(r => setTimeout(r, ms));
let passed = 0;
const fails = [];
const assert = (v, m) => { if (!v) throw Error('FAIL: ' + m); passed++; console.log('  ok', m); };
const eq = (a, b, m) => assert(JSON.stringify(a) === JSON.stringify(b), `${m} -- got ${JSON.stringify(a)}, wanted ${JSON.stringify(b)}`);
async function until(page, fn, arg, ms, what) {
  try { return await page.waitForFunction(fn, arg, {timeout: ms, polling: 200}); }
  catch (e) { throw Error('FAIL: ' + what + ' -- ' + JSON.stringify(await state(page))); }
}
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }
async function run(cmd, args) {
  const o = await new Deno.Command(cmd, {args, cwd: root, stdout: 'piped', stderr: 'piped'}).output();
  if (!o.success) throw Error(cmd + ' ' + args.join(' ') + ': ' + td.decode(o.stderr));
  return td.decode(o.stdout);
}

// ---- the toolbox, its narrated book given a quarter of an hour of sound (the owner's are 96 kbit/s CBR MP3s
// with an ID3 tag, about fifteen minutes long: a short one is whole before anyone can tap)
const WORK = await Deno.makeTempDir({prefix: 'parseh-ipad-'});
const MADE = JSON.parse((await run(PY, ['tests/mobile_harness.py', 'build', WORK])).trim().split('\n').pop());
const READER = MADE.readers.en;
const SOUND = `${WORK}/root${READER.replace(/reader\/$/, '')}audio/part1.mp3`;
await run('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=frequency=330:duration=900:sample_rate=44100',
                     '-ac', '1', '-b:a', '96k', '-metadata', 'title=narration', SOUND]);
// THE FILM, as WebM under its own name: Playwright's WebKit on Linux has no H.264 or AAC (the harness's film says
// MEDIA_ERR_SRC_NOT_SUPPORTED), and what is driven here is the player's seek, not a codec a real iPad has
{
  const film = `${WORK}/root/youtube/videos/english/${MADE.video}/media.mp4`;
  await Deno.rename(film, film + '.h264');
  await run('ffmpeg', ['-y', '-loglevel', 'error', '-i', film + '.h264', '-c:v', 'libvpx', '-b:v', '200k', '-c:a', 'libvorbis',
                       '-f', 'webm', film]);
}
const port = freePort();
const log = [];
const hub = new Deno.Command(PY, {args: ['tests/mobile_harness.py', 'serve', WORK, String(port)], cwd: root,
                                  stdout: 'piped', stderr: 'piped'}).spawn();
for (const s of [hub.stdout, hub.stderr])
  (async () => { for await (const c of s.pipeThrough(new TextDecoderStream())) log.push(c); })();
const B = `http://127.0.0.1:${port}`;
for (const t = Date.now();;) {
  try { const r = await fetch(B + '/'); await r.body?.cancel(); if (r.ok) break; } catch (_) {}
  if (Date.now() - t > 60000) throw Error('the hub did not start:\n' + log.join(''));
  await sleep(250);
}

let browser;
try { browser = await webkit.launch(); }
catch (e) {
  // the hub is already up: stopped here, or it outlives the suite holding suite-run.sh's lock (it once kept every
  // later suite waiting an hour)
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status.catch(() => {});
  await Deno.remove(WORK, {recursive: true}).catch(() => {});
  console.error('WebKit did not launch -- this suite needs Playwright\'s WebKit (docs/releasing.md, "Before you start"): ' + e.message);
  Deno.exit(2);
}

/* an iPad: WebKit's Mac user agent, touch, five touch points, a tablet's size, the Mobile pages chosen.
   `none` serves the reader and the player's film with nothing preloaded, as iOS does with any preload;
   `stuck` makes every seek a no-op (a sound that really cannot be moved in); `whole` serves the sound with
   no ranges at all (a server that does not answer for a part of a file) */
async function ipad({none = false, stuck = false, whole = false, worker = true} = {}) {
  const ctx = await browser.newContext({viewport: {width: 820, height: 1180}, hasTouch: true,
                                        serviceWorkers: worker ? 'allow' : 'block'});
  await ctx.addInitScript(([none, stuck]) => {
    try { Object.defineProperty(Navigator.prototype, 'maxTouchPoints', {get: () => 5}); } catch (e) {}
    try { localStorage.setItem('parseh_mode', 'mobile'); } catch (e) {}
    const P = HTMLMediaElement.prototype;
    if (none) {
      const d = Object.getOwnPropertyDescriptor(P, 'preload');
      Object.defineProperty(P, 'preload', {get() { return d.get.call(this); }, set() { d.set.call(this, 'none'); }});
    }
    if (stuck) {
      const d = Object.getOwnPropertyDescriptor(P, 'currentTime');
      Object.defineProperty(P, 'currentTime', {get() { return d.get.call(this); }, set() {}});
    }
  }, [none, stuck]);
  if (none) await ctx.route(/\/reader\/(index\.html)?$/, async route => {
    const res = await route.fetch();
    await route.fulfill({response: res, body: (await res.text()).replace(/preload="[a-z]*"/g, 'preload="none"')});
  });
  // a server with no ranges, as the reader's own question finds it: its ask for two bytes answered with the
  // whole file (WebKit's media loads cannot be routed here, so the answer is given to the page's fetch)
  if (whole) await ctx.addInitScript(() => {
    const f = window.fetch;
    window.fetch = (u, o) => (o && o.headers && o.headers.Range)
      ? f(u).then(r => r.blob()).then(b => new Response(b, {status: 200, headers: {'Content-Type': 'audio/mpeg'}}))
      : f(u, o);
  });
  const page = await ctx.newPage();
  page.touch = true;
  return page;
}
const state = page => page.evaluate(() => {
  const A = document.getElementById('audio') || document.getElementById('film');
  const w = document.getElementById('warn');
  return A && {rs: A.readyState, t: +A.currentTime.toFixed(2), paused: A.paused, dur: A.duration,
               warn: w && getComputedStyle(w).display !== 'none' ? w.textContent.trim() : '',
               ondevice: ((document.querySelector('#kp-ondevice') || {}).textContent || '').slice(0, 200)};
}).catch(e => String(e));
// the third line of the book, and where its sound begins and ends (SUBS, the reader's own times)
async function line3(page) {
  await page.waitForSelector('.sub[data-s]');
  return page.evaluate(() => { const s = [...document.querySelectorAll('.sub[data-s]')]; return SUBS[+(s[2] || s[0]).dataset.s]; });
}
// a press on the line, as the books' suites press one (the reader plays a line on its click)
// the bars hide while the page is read or played; a small scroll up brings them back (tests/mobile_pages.mjs)
async function reveal(page) {
  if (!(await page.evaluate(() => document.body.classList.contains('barhidden')))) return;
  await page.evaluate(() => scrollBy(0, -12));
  await page.waitForFunction(() => !document.body.classList.contains('barhidden'));
  await sleep(250);
}
const tapLine3 = page => page.locator('main .sub[data-s]').nth(2).click();
async function opened(page, path = READER) {
  await page.goto(B + path);
  await page.waitForFunction(() => navigator.serviceWorker && navigator.serviceWorker.controller, null, {timeout: 60000})
    .catch(() => {});
  await page.reload();          // the second visit is the worker's, as every visit after the first is
  await page.waitForSelector('#audio, #film', {state: 'attached'});
}
// the line plays: the sound is inside it and moving (it stops by itself at the line's end)
async function playsAt(page, [s, e], what) {
  await until(page, ([s, e]) => { const A = document.getElementById('audio');
    return A.currentTime >= s + 0.15 && A.currentTime <= e + 0.6; }, [s, e], 15000, what);
  const st = await state(page);
  eq(st.warn, '', what + ': and no warning');
}

const parts = {
  async a() {
    console.log('a) as built, through the worker: a line tapped plays there');
    const page = await ipad();
    await opened(page);
    const L = await line3(page);
    await tapLine3(page);
    await playsAt(page, L, `a tap on line 3 plays it, at ${L[0]} s`);
    await page.context().close();
  },
  async b() {
    console.log('b) nothing preloaded, as on an iPad: the tap itself loads the sound');
    const page = await ipad({none: true});
    await opened(page);
    eq(await page.evaluate(() => document.getElementById('audio').readyState), 0, 'nothing of the sound is loaded before a tap');
    const L = await line3(page);
    await tapLine3(page);
    await playsAt(page, L, `a tap on line 3 loads the sound and plays the line, at ${L[0]} s`);
    await page.context().close();
  },
  async c() {
    console.log('c) nothing preloaded, ▶ first: the sound arrives as it plays, and a line is still reached');
    const page = await ipad({none: true});
    await opened(page);
    const L = await line3(page);
    await page.locator('.nc-dock .nc-play').click();    // the phone's ▶ is the dock's
    await until(page, () => !document.getElementById('audio').paused, null, 15000, '▶ plays');
    await sleep(600);
    await tapLine3(page);
    await playsAt(page, L, `then a tap on line 3 goes to it (${L[0]} s), and nothing blames the server`);
    await page.context().close();
  },
  async d() {
    console.log('d) ⚙ → On this device: the recordings, kept, the computer silent, the line played; freed');
    // as built (a route on the page would stand between the worker and what it keeps); (b) and (c) hold the
    // preload an iPad refuses
    const page = await ipad();
    page.on('dialog', d => d.accept());                // a keep this big, and a removal, are asked first
    await opened(page);
    await gearOpen(page, 'interface');
    await until(page, () => /Recordings · \d+ · [\d.]+ MB · none here/.test((document.querySelector('#kp-ondevice') || {}).textContent || ''),
                null, 15000, 'On this device lists the recording, its size, none here');
    const rec = await page.evaluate(() => [...document.querySelectorAll('#kp-ondevice .kp-odrec')].map(li => li.textContent.trim()));
    assert(rec.length >= 1 && rec.every(r => /[\d.]+ MB · on the computer$/.test(r)),
           'each recording by its name, its size and where it is: ' + JSON.stringify(rec));
    assert(await page.evaluate(() => { const b = document.querySelector('.pg-panel .kp-keep'); return !!b && !b.hidden; }),
           'and Keep stands under it, in the same theme');
    await page.locator('.pg-panel .kp-keep').tap();
    await page.waitForSelector('.kp-sheet');
    // the narration of chapter 1 only (slow.wav is the harness's deliberately slow file, for the suites that time a keep)
    await page.locator('.kp-row', {hasText: 'chapter 1'}).locator('input').check();
    await page.locator('.kp-go').tap();
    await until(page, p => { try { return !!JSON.parse(localStorage.getItem('parseh_kept') || '{}')[p]; } catch (e) { return false; } },
                READER, 120000, 'the book is kept');
    await sleep(800);
    await gearClose(page).catch(() => {});
    await gearOpen(page, 'interface');
    await until(page, () => /Recordings · 1 of 2 here/.test((document.querySelector('#kp-ondevice') || {}).textContent || ''),
                null, 15000, 'On this device says the narration of chapter 1 is here, of two');
    await gearClose(page).catch(() => {});
    Deno.kill(hub.pid, 'SIGSTOP');
    try {
      await page.reload({timeout: 60000});
      await page.waitForSelector('.sub[data-s]', {timeout: 60000});
      const L = await line3(page);
      await tapLine3(page);
      await playsAt(page, L, `the computer silent, reloaded: a tap on line 3 plays it from this device, at ${L[0]} s`);
    } finally { Deno.kill(hub.pid, 'SIGCONT'); }
    await page.evaluate(() => document.getElementById('audio').pause());
    await reveal(page);
    await gearOpen(page, 'interface');
    await page.locator('.pg-panel .kp-drop').tap();
    await until(page, p => { try { return !JSON.parse(localStorage.getItem('parseh_kept') || '{}')[p]; } catch (e) { return false; } },
                READER, 60000, 'Remove from this phone frees it');
    await gearClose(page).catch(() => {});
    await reveal(page);
    await gearOpen(page, 'interface');
    await until(page, () => /none here/.test((document.querySelector('#kp-ondevice') || {}).textContent || ''),
                null, 15000, 'and On this device says the recording is on the computer again');
    await page.context().close();
  },
  async e() {
    console.log('e) a seek that really cannot land: the warning, in words that fit where the book came from');
    for (const [opt, said, why] of [[{stuck: true}, /would not jump in it, though it was served whole/, 'served whole by Parseh'],
                                    [{stuck: true, whole: true}, /does not answer for a part of a file/, 'a server with no ranges']]) {
      const page = await ipad({...opt, worker: false});
      await page.goto(B + READER, {waitUntil: 'domcontentloaded'});
      await line3(page);
      await tapLine3(page);
      await until(page, () => { const w = document.getElementById('warn'); return w && getComputedStyle(w).display !== 'none'; },
                  null, 30000, why + ': the warning comes');
      const w = await page.evaluate(() => document.getElementById('warn').textContent);
      assert(said.test(w) && !/plain file server/.test(w), `${why}: «${w.trim().slice(0, 120)}»`);
      assert(await page.evaluate(() => !!document.querySelector('#warn #pick')), `${why}: and it offers to pick the file`);
      await page.context().close();
    }
  },
  async f() {
    console.log("f) a video's film, nothing preloaded: a line tapped plays there");
    const page = await ipad({none: true});
    await opened(page, `/youtube/v/${MADE.video}/`);
    await page.waitForSelector('#segs .seg[data-i="2"] .lab');
    await page.evaluate(() => document.querySelector('#segs .seg[data-i="2"] .lab').click());
    await until(page, () => { const f = document.getElementById('film'); return !f.paused && f.currentTime >= 4.7; },
                null, 15000, 'the film plays from the third line (5 s)');
    assert(true, 'the film plays from the third line (5 s)');
    await page.context().close();
  },
};

const only = Deno.args.length ? Deno.args : Object.keys(parts);
for (const k of only) {
  try { await parts[k](); }
  catch (e) { fails.push(k + ': ' + e.message.split('\n')[0]); console.log('  FAILED part ' + k + ' -- ' + e.message.split('\n')[0]); }
}
await browser.close();
try { hub.kill('SIGCONT'); } catch (_) {}
try { hub.kill('SIGTERM'); } catch (_) {}
await Deno.remove(WORK, {recursive: true}).catch(() => {});
console.log(fails.length ? `\n${passed} checks passed, and ${fails.length} failed:\n  ` + fails.join('\n  ') : `\nipad_narration: ${passed} checks passed`);
Deno.exit(fails.length ? 1 : 0);

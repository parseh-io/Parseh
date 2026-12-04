// SPDX-License-Identifier: GPL-3.0-or-later
import { chromium } from 'npm:playwright-core@1.52.0';
// Run: CHROME_BIN=/path/to/chrome PARSEH_PYTHON=/path/to/python3 deno run --allow-all tests/video_language.mjs
//      PARSEH_KEEP=1 keeps the temporary tree
//
// A VIDEO'S LANGUAGE ON THE COMPUTER (a0.7.3, P2; the owner's point 9: a Persian video filed under English), on the
// REAL hub (serve.main() over a temporary tree, tests/cardkit_harness.py's), by a person's clicks:
//  a) /youtube/add/ starts on the language of the video added last when the chips name none (Italian, here), and on
//     the chips' language when they do; never on a fixed one;
//  b) a Persian transcript with English chosen: "Start it empty" stops and asks "This text looks like Persian, not
//     English — which is it?", nothing filed meanwhile; Persian chosen: filed under videos/persian/, language "fa";
//     English chosen for another: filed under English all the same (lang_sure);
//  c) the player's video info sheet: language English, change… -> the sheet says what will happen (the move, what is
//     kept, the variety and the word divisions that go, that its text looks Persian when the language chosen is
//     another) -> Move it to Persian: videos/english/<id>/ is now videos/persian/<id>/, video.json says "fa" and has
//     no variety, the word lines are gone, the glosses and the film are kept, the player opens again at the same
//     address and says Persian; the index lists its channel under Persian; refused in words: the same language, and
//     the place taken;
//  d) no page threw; the hub printed no traceback.
const root = await Deno.realPath(new URL('..', import.meta.url));
Deno.chdir(root);
const PY = Deno.env.get('PARSEH_PYTHON') || 'python3';
const TMP = await Deno.makeTempDir({prefix: 'parseh-vidlang-'});
const td = new TextDecoder();
let passed = 0;
const fails = [];
const assert = (v, m) => { if (!v) { fails.push(m); console.log('  FAIL', m); return false; } passed++; console.log('  ok', m); return true; };
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, ms = 20000) {
  const t = Date.now();
  for (;;) {
    let v; try { v = await fn(); } catch (_) { v = null; }
    if (v) return v;
    if (Date.now() - t > ms) return v;
    await sleep(100);
  }
}
async function exists(p) { try { await Deno.stat(p); return true; } catch (_) { return false; } }
function freePort() { const l = Deno.listen({hostname: '127.0.0.1', port: 0}); const p = l.addr.port; l.close(); return p; }

const BUILD = String.raw`
import json, os, sys
from pathlib import Path
REPO = Path(os.getcwd())
tmp = Path(sys.argv[1])
root = tmp / 'root'
for d in ('youtube/videos', 'books'):
    (root / d).mkdir(parents=True, exist_ok=True)
for d in ('library', 'exercises', 'anki', 'tray', 'config'):
    (tmp / d).mkdir(parents=True, exist_ok=True)
os.symlink(str(REPO / 'lib'), str(root / 'lib'))
os.symlink(str(REPO / 'youtube' / 'lib'), str(root / 'youtube' / 'lib'))
def video(folder, vid, lang, added, segs, transcript, **extra):
    d = root / 'youtube' / 'videos' / folder / vid
    d.mkdir(parents=True)
    meta = dict({'id': vid, 'url': 'https://www.youtube.com/watch?v=' + vid, 'title': 'Video ' + vid, 'channel': 'Chan ' + vid,
                 'language': lang, 'gloss': 'en', 'level': 'beginner', 'added': added}, **extra)
    (d / 'video.json').write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')
    (d / 'annotations.json').write_text(json.dumps({'segments': segs}, ensure_ascii=False, indent=2), encoding='utf-8')
    (d / 'transcript.txt').write_text(transcript, encoding='utf-8')
    return d
FA = [{'start': 0, 'text': 'سلام، امروز می‌خواهیم', 'chunks': [{'fa': 'سلام،', 'en': 'hello', 'words': 'سلام،'},
                                                                   {'fa': 'امروز می‌خواهیم', 'en': 'today we want'}]},
      {'start': 5, 'text': 'این یک ویدیوی کوتاه است', 'chunks': [{'fa': 'این یک ویدیوی کوتاه است', 'en': 'this is a short video'}]}]
d = video('english', 'fAwrongEN01', 'en', '2026-11-01', FA,
          '0:00\nسلام، امروز می‌خواهیم\n0:05\nاین یک ویدیوی کوتاه است\n', variety='x')
(d / 'media.mp4').write_bytes(b'\0' * 4096)
video('italian', 'iTlastADD01', 'it', '2026-11-29', [{'start': 0, 'text': 'Ciao a tutti', 'chunks': [{'fa': 'Ciao a tutti', 'en': 'hi all'}]}],
      '0:00\nCiao a tutti\n')
print('{}')
`;
const b = await new Deno.Command(PY, {args: ['-c', BUILD, TMP], cwd: root, stdout: 'piped', stderr: 'piped'}).output();
if (!b.success) throw Error(td.decode(b.stderr));
const VIDS = TMP + '/root/youtube/videos';
const port = freePort();
const hub = new Deno.Command(PY, {args: ['tests/cardkit_harness.py', 'serve', TMP, String(port)], cwd: root,
                                  env: {PARSEH_NO_BROWSER: '1'}, stdout: 'piped', stderr: 'piped'}).spawn();
const hubOut = [];
for (const s of [hub.stdout, hub.stderr])
  (async () => { const r = s.pipeThrough(new TextDecoderStream()).getReader(); for (;;) { const {value, done} = await r.read(); if (done) break; hubOut.push(value); } })();
const BASE = `http://127.0.0.1:${port}`;
await until(async () => (await fetch(BASE + '/youtube/')).ok, 60000);

const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true});
const ctx = await browser.newContext({viewport: {width: 1280, height: 860}});
const page = await ctx.newPage();
const errors = [];
page.on('pageerror', e => errors.push(e.message));
page.on('dialog', d => d.dismiss());
try {
  console.log('a) the add page\'s default language');
  await page.goto(BASE + '/youtube/add/');
  await page.evaluate(() => { localStorage.removeItem('parseh_lang'); localStorage.removeItem('yt_add_draft'); });
  await page.reload();
  assert(await page.inputValue('#lang') === 'it', 'no language on the chips: the language of the video added last (Italian)');
  await page.evaluate(() => { localStorage.setItem('parseh_lang', 'fa'); localStorage.removeItem('yt_add_draft'); });
  await page.reload();
  assert(await page.inputValue('#lang') === 'fa', 'the chips\' language (Persian) comes first');
  await page.evaluate(() => { localStorage.removeItem('parseh_lang'); localStorage.removeItem('yt_add_draft'); });

  console.log('b) a Persian transcript with English chosen');
  async function startEmpty(id, lang) {
    await page.goto(BASE + '/youtube/add/');
    await page.evaluate(() => localStorage.removeItem('yt_add_draft'));
    await page.reload();
    await page.click('[data-src=yt]');
    await page.click('[data-by=empty]');            // both questions answered: the form opens
    await page.fill('#url', 'https://youtu.be/' + id);
    await page.selectOption('#lang', lang);
    await page.evaluate(() => { for (const [k, v] of [['ov_title', 'A test'], ['ov_channel', 'Testers']]) { const e = document.getElementById(k); if (e) e.value = v; } });
    await page.fill('#transcript', '0:00\nسلام، امروز می‌خواهیم درباره‌ی زندگی در تهران صحبت کنیم\n0:05\nاین یک ویدیوی کوتاه است و ما با هم گپ می‌زنیم\n');
    await page.click('#empty');
  }
  await startEmpty('qQ7Ab3dE9fG', 'en');
  const ask = await until(() => page.evaluate(() => { const d = document.querySelector('[data-vl=ask]'); return d && d.textContent; }));
  assert(/This text looks like Persian, not English — which is it\?/.test(ask || ''), 'asked: "This text looks like Persian, not English — which is it?"');
  assert((await page.$$eval('[data-vl=ask] .vl-way', b => b.map(x => x.dataset.v).join())) === 'fa,en', 'the two choices, Persian first');
  // the question takes the focus 30 ms after it is drawn (lib/vidlang.js ask()): wait for it rather than look once
  assert(await until(() => page.evaluate(() => document.activeElement && document.activeElement.dataset.v === 'fa'), 2000),
         'the first choice has the focus');
  assert(!(await exists(VIDS + '/english/qQ7Ab3dE9fG')) && !(await exists(VIDS + '/persian/qQ7Ab3dE9fG')), 'nothing filed while it asks');
  await page.click('[data-vl=ask] .vl-way[data-v=fa]');
  assert(await until(() => exists(VIDS + '/persian/qQ7Ab3dE9fG/video.json'), 30000), 'Persian chosen: filed under videos/persian/');
  assert(JSON.parse(await Deno.readTextFile(VIDS + '/persian/qQ7Ab3dE9fG/video.json')).language === 'fa', 'its video.json says "fa"');
  assert(await page.inputValue('#lang').catch(() => 'fa') === 'fa' || /\/youtube\/v\//.test(page.url()), 'the language select followed (or the player opened)');
  assert(await until(() => /\/youtube\/v\//.test(page.url()), 30000), 'the page went on to the player');
  await page.waitForLoadState('load');
  await startEmpty('rR8Bc4eF0gH', 'en');
  await until(() => page.$('[data-vl=ask]'));
  await page.click('[data-vl=ask] .vl-way[data-v=en]');
  assert(await until(() => exists(VIDS + '/english/rR8Bc4eF0gH/video.json'), 30000), 'English chosen: filed under English all the same');
  // the add page goes on to the player by itself once the video is filed: wait for it, or the next page.goto races it
  assert(await until(() => /\/youtube\/v\//.test(page.url()), 30000), 'and the page went on to the player');
  await page.waitForLoadState('load');
  await startEmpty('sS9Cd5fG1hI', 'en');
  await until(() => page.$('[data-vl=ask]'));
  await page.keyboard.press('Escape');
  await sleep(800);
  assert(!(await page.$('[data-vl=ask]')) && !(await exists(VIDS + '/english/sS9Cd5fG1hI')) && !(await exists(VIDS + '/persian/sS9Cd5fG1hI')),
         'Escape closes the question and nothing is added');
  assert(/looks like Persian/.test(await page.textContent('#eresult').catch(() => '')), 'and the page says why nothing was added');

  console.log('c) the video info sheet: the language changed afterwards');
  const V = 'fAwrongEN01';
  await page.goto(BASE + '/youtube/v/' + V + '/');
  await until(() => page.evaluate(() => !!window.ParsehVidLang));
  await page.click('#vidinfo');
  assert((await page.textContent('#vmlang')).trim() === 'English', 'the info sheet says its language: English');
  await page.click('#vmlangchange');
  await until(() => page.$('[data-vl=change] #vl-to option'));
  assert(/filed under English/.test(await page.textContent('[data-vl=change]')), 'the sheet says where it is filed now');
  assert(await page.evaluate(() => document.querySelector('.vl-go').disabled), 'Move it waits for a language');
  await page.selectOption('#vl-to', 'en');
  await sleep(300);
  assert(await page.evaluate(() => document.querySelector('.vl-go').disabled), 'the same language: nothing to move');
  await page.selectOption('#vl-to', 'de');
  const deWhat = await until(() => page.evaluate(() => { const w = document.querySelector('.vl-what'); return /moves from/.test(w.textContent) && w.textContent; }));
  assert(/Its text looks like Persian, not German/.test(deWhat || ''), 'German chosen: its text does not look German, said');
  await page.selectOption('#vl-to', 'fa');
  const what = await until(() => page.evaluate(() => { const w = document.querySelector('.vl-what'); return /Persian videos/.test(w.textContent) && w.textContent; }));
  assert(/It moves from the English videos to the Persian videos\./.test(what || ''), 'what will happen: the move');
  assert(/transcript, timings, glosses, notes and film are kept/.test(what || ''), 'what is kept');
  assert(/variety \(x\)/.test(what || '') && /word divisions of 1 chunk/.test(what || ''), 'what goes: the variety and the word divisions');
  assert(!/looks like/.test(what || ''), 'Persian text under Persian: no warning');
  assert((await page.textContent('.vl-go')).trim() === 'Move it to Persian', 'the button says what it does');
  await page.click('.vl-go');
  assert(await until(() => exists(VIDS + '/persian/' + V + '/video.json'), 20000), 'moved: videos/persian/' + V + '/');
  assert(!(await exists(VIDS + '/english/' + V)), 'and no longer under videos/english/');
  // the folder is renamed first and its files rewritten after: wait for the rewrite, not only for the address
  await until(async () => { try { return JSON.parse(await Deno.readTextFile(VIDS + '/persian/' + V + '/video.json')).language === 'fa'; } catch (_) { return false; } }, 10000);
  await sleep(300);
  const meta = JSON.parse(await Deno.readTextFile(VIDS + '/persian/' + V + '/video.json'));
  assert(meta.language === 'fa' && !('variety' in meta) && meta.title === 'Video ' + V, 'video.json says "fa", no variety, the rest kept');
  const ann = JSON.parse(await Deno.readTextFile(VIDS + '/persian/' + V + '/annotations.json'));
  const chunks = ann.segments.flatMap(s => s.chunks || []);
  assert(!chunks.some(c => 'words' in c) && chunks.map(c => c.en).join('|') === 'hello|today we want|this is a short video',
         'the word lines gone, the glosses kept');
  assert(await exists(VIDS + '/persian/' + V + '/media.mp4'), 'the film kept');
  await page.waitForLoadState('load');
  await until(() => page.evaluate(() => !!window.ParsehVidLang));
  assert(new URL(page.url()).pathname === '/youtube/v/' + V + '/', 'the player opened again at the same address');
  await page.click('#vidinfo');
  assert((await page.textContent('#vmlang')).trim() === 'Persian', 'and its info sheet says Persian');
  await page.click('#vmcancel');
  await page.goto(BASE + '/youtube/');
  assert(await page.evaluate(v => !!document.querySelector('a.book.chan[data-lang=fa]') &&
                             [...document.querySelectorAll('a.book.chan[data-lang=fa]')].some(a => /Chan fAwrongEN01/.test(a.textContent)), V),
         'the index lists its channel under Persian');
  assert(!(await page.evaluate(() => [...document.querySelectorAll('a.book.chan[data-lang=en]')].some(a => /Chan fAwrongEN01/.test(a.textContent)))),
         'and no longer under English');
  // refusals, in words, from the door the sheet uses
  const same = await (await fetch(BASE + '/youtube/api/language?video=' + V + '&to=fa')).json();
  assert(same.refused === 'It is in Persian already.', 'the same language: refused in words');
  await Deno.mkdir(VIDS + '/english/' + V, {recursive: true});
  const taken = await (await fetch(BASE + '/youtube/api/language', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                                                    body: JSON.stringify({video: V, to: 'en'})})).json();
  assert(!taken.ok && /already filed under English/.test(taken.error || ''), 'the place taken: refused in words, nothing moved');
  assert(await exists(VIDS + '/persian/' + V + '/video.json'), 'it stays where it was');

  console.log('d) clean');
  assert(!errors.length, 'no page threw: ' + errors.join(' | '));
  assert(!/Traceback/.test(hubOut.join('')), 'the hub printed no traceback');
} catch (e) {
  fails.push(String(e && e.stack || e));
  console.log('  FAIL', e && e.stack || e);
} finally {
  await browser.close();
  try { hub.kill('SIGTERM'); } catch (_) {}
  await hub.status;
  if (!Deno.env.get('PARSEH_KEEP')) await Deno.remove(TMP, {recursive: true}).catch(() => {});
  else console.log('kept: ' + TMP);
}
console.log(`\n${passed} passed, ${fails.length} failed`);
Deno.exit(fails.length ? 1 : 0);

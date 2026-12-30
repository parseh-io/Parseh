// SPDX-License-Identifier: GPL-3.0-or-later
/* A TAB REALLY RECORDED: Chrome's own recorder, over a frame of another origin that plays tones as YouTube's plays a video.  What the pages say, refuse and put back is
   on the test's clock (page/videos-tab*.mjs, page/speech-tab.mjs), over a stand-in for the recorder; here are the few things only the real one can say: that it starts, that
   what it hears is cut where Parseh says, and that the sound arrives and is transcribed by a program of its own (lib/sttworker.py, over the stand-in faster-whisper).
   ITS SECONDS ARE THE COMPUTER'S, and so are its limits: the recorder hears a tab as it plays, twelve seconds of video take twelve seconds, and no clock of a test's is
   heard by it.  The browser is its own: one that is muted records silence, and nobody is there to press Chrome's «Allow». */
import { chromium } from 'npm:playwright-core@1.52.0';
import { journey } from '../journey.mjs';
import { amiss, misdrawn, strays, tones, wavOf } from '../tabsound.mjs';

const YT = 'kL9mN1oP3qR', ZOO = 'jNQXAC9IVRw', NEW = 'zA1bC2dE3fG', CUT = '.pc-cut ', REAL = Deno.env.get('YT_REAL') === '1';
const program = `
import json, os, shutil, sys
from pathlib import Path
root, tmp = Path.cwd(), Path(os.environ["PARSEH_TEST_TREE"])
sys.path[:0] = [str(root / d) for d in (".", "lib", "youtube/lib", "markdown/app", "markdown/exlex", "tests", "tests/lib")]
import addstt_fakes
addstt_fakes.configure(str(tmp / "sttfake"), runtime=True, models=["large-v3-turbo"], fake={"segments": [[0, 2, " Buongiorno a tutti"], [2.5, 4.5, " oggi andiamo al mercato"], [6, 8, " compriamo la frutta"]]})
sys.modules["getstt"] = addstt_fakes.make(str(tmp / "sttfake"))
import clips, decks, latexdraw, serve, store, stores, texpackages, ytpages
home = tmp / "root/youtube/videos"
for d in (home / "italian", tmp / "tray", tmp / "exercises", tmp / "anki/inbox", tmp / "library"):
    d.mkdir(parents=True, exist_ok=True)
for at in ("lib", "youtube/lib"):
    (tmp / "root" / at).symlink_to(root / at)
for vid in ("${YT}", "${ZOO}"):
    shutil.copytree(root / "tests/fixtures/videos/italian/${YT}", home / "italian" / vid)
    for name, change in (("video.json", {"id": vid, "url": "https://www.youtube.com/watch?v=" + vid}), ("annotations.json", {"video": vid})):
        f = home / "italian" / vid / name
        what = dict(json.loads(f.read_text(encoding="utf-8")), **change)
        if vid == "${ZOO}" and name == "annotations.json":                 # (nineteen seconds long)
            what["segments"] = [s for s in what["segments"] if s["start"] < 15]
        f.write_text(json.dumps(what, ensure_ascii=False), encoding="utf-8")
clips.set_dir(tmp / "tray"); decks.set_dir(tmp / "exercises"); decks.set_clips_dir(tmp / "tray")
for st in {store, serve.studio.store}:
    st.LIB = tmp / "library"
    st.set_clips_dir(tmp / "tray")
serve.ROOT = serve._AtRoot.directory = str(tmp / "root")
ytpages.VIDEOS, ytpages.INBOX, serve.ANKI, ytpages.ANKI = str(home), str(tmp / "anki/inbox"), str(tmp / "anki"), str(tmp / "anki")
ytpages.oembed_why = lambda vid: ({"title": "A video", "channel": "A channel"}, "")
latexdraw.DRAWN, texpackages.TREE = str(tmp / "latex-drawn"), str(tmp / "texmf")
stores.point(tmp)
sys.argv = ["serve.py", "--http", "--local", sys.argv[1]]
serve.main()
`;
/* ---------------------------------------------------------------- not YouTube: its script, its frame, and the tones that frame plays */
const wav = seconds => { const n = 48000 * seconds, b = new Uint8Array(44 + 2 * n), v = new DataView(b.buffer), put = (o, s) => { for (let i = 0; i < s.length; i++) b[o + i] = s.charCodeAt(i); };
  put(0, 'RIFF'); v.setUint32(4, 36 + 2 * n, true); put(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, 48000, true); v.setUint32(28, 96000, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); put(36, 'data'); v.setUint32(40, 2 * n, true);
  for (let i = 0; i < n; i++) { const x = i / 48000; v.setInt16(44 + 2 * i, x % 1 < .5 ? Math.round(16000 * Math.sin(2 * Math.PI * (300 + 50 * Math.floor(x)) * x)) : 0, true); }
  return b; };
const FRAME = `<!doctype html><meta charset="utf-8"><body style="margin:0;background:#1d2733;color:#cde"><b id="at"></b><audio id="a" preload="auto"></audio><script>
const a = document.getElementById('a'), q = new URLSearchParams(location.search); let stall = q.get('stall') === '1', loading = false, started = false, wait = 0;
a.src = q.get('s') + '.wav';
const say = m => parent.postMessage(JSON.stringify(m), '*'), post = () => say({event: 'info', info: {at: a.currentTime, length: a.duration || 0, state: a.ended ? 0 : !started ? 5 : loading ? 3 : a.paused ? 2 : 1, muted: a.muted, volume: Math.round(a.volume * 100), rate: a.playbackRate}});
(function loop() { post(); document.getElementById('at').textContent = a.currentTime.toFixed(2); requestAnimationFrame(loop); })();
const play = () => a.play().then(() => { if (stall) { stall = false; wait = setTimeout(() => { a.pause(); loading = true; wait = setTimeout(() => { loading = false; a.play(); }, 400); }, 1500); } });
addEventListener('message', e => { let m; try { m = JSON.parse(e.data); } catch (_) { return; } const x = m.args && m.args[0];
  ({seekTo: () => { a.currentTime = x; }, playVideo: () => { started = true; play(); }, pauseVideo: () => { clearTimeout(wait); loading = false; a.pause(); }, mute: () => { a.muted = true; }, unMute: () => { a.muted = false; }, setVolume: () => { a.volume = x / 100; }, setPlaybackRate: () => { a.playbackRate = x; }}[m.func] || (() => {}))(); post(); });
a.addEventListener('loadedmetadata', () => say({event: 'ready'}), {once: true});
</script>`;
const api = src => `window.YT = {PlayerState: {UNSTARTED: -1, ENDED: 0, PLAYING: 1, PAUSED: 2, BUFFERING: 3, CUED: 5}, Player: function (id, o) {
  const me = this, el = typeof id === 'string' ? document.getElementById(id) : id, f = document.createElement('iframe'), on = o.events || {}, i = {at: 0, length: 0, state: -1, muted: false, volume: 100, rate: 1}; let ready = false;
  f.id = el.id; f.allow = 'autoplay'; f.src = ${JSON.stringify(src)}; el.replaceWith(f); (window.__players = window.__players || []).push(me);
  addEventListener('message', e => { if (e.source !== f.contentWindow) return; const m = JSON.parse(e.data), was = i.state; if (m.info) { Object.assign(i, m.info); if (ready && was !== i.state && on.onStateChange) on.onStateChange({target: me, data: i.state}); } else if (!ready) { ready = true; on.onReady && on.onReady({target: me}); } });
  const send = (func, set) => (...args) => { if (set) Object.assign(i, set(...args)); f.contentWindow.postMessage(JSON.stringify({func, args}), '*'); };
  Object.assign(me, {getIframe: () => f, destroy: () => f.remove(), getCurrentTime: () => i.at, getDuration: () => i.length, getPlayerState: () => i.state, isMuted: () => i.muted, getVolume: () => i.volume, getPlaybackRate: () => i.rate, playVideo: send('playVideo'), pauseVideo: send('pauseVideo'),
    seekTo: send('seekTo', x => ({at: x})), mute: send('mute', () => ({muted: true})), unMute: send('unMute', () => ({muted: false})), setVolume: send('setVolume', x => ({volume: x})), setPlaybackRate: send('setPlaybackRate', x => ({rate: x}))});
}}; setTimeout(() => window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady(), 0);`;

/* the browser that records, and its pages.  `seconds`: how long the video is; `stall`: it loads for 0.4 s, 1.5 s in; `before`: put in the page before its scripts */
const recording = (name, fn, opts = {}) => journey('videos: a tab really recorded, ' + name, {install: {program, args: ['{port}'], ready: '/clips/api/status'}, ...opts}, async t => {
  const sounds = {}, off = new AbortController(), threw = [];
  const other = Deno.serve({hostname: '127.0.0.1', port: 0, signal: off.signal, onListen() {}}, q => { const p = new URL(q.url).pathname, s = /^\/(\d+)\.wav$/.exec(p);
    if (!s) return new Response(FRAME, {headers: {'content-type': 'text/html; charset=utf-8'}});
    const b = sounds[s[1]] = sounds[s[1]] || wav(+s[1]), r = /bytes=(\d+)-(\d*)/.exec(q.headers.get('range') || ''), h = {'content-type': 'audio/wav', 'accept-ranges': 'bytes'};
    if (!r) return new Response(b, {headers: h});
    const z = r[2] ? Math.min(+r[2], b.length - 1) : b.length - 1; return new Response(b.slice(+r[1], z + 1), {status: 206, headers: {...h, 'content-range': `bytes ${r[1]}-${z}/${b.length}`}}); });
  const browser = await chromium.launch({executablePath: Deno.env.get('CHROME_BIN'), headless: true, ignoreDefaultArgs: ['--mute-audio'], args: ['--auto-accept-this-tab-capture', '--autoplay-policy=no-user-gesture-required', '--disable-audio-output']});
  t.tab = async (path, {seconds = 42, stall = false, before, real = false} = {}) => {
    const ctx = await browser.newContext({viewport: {width: 1280, height: 900}});
    await ctx.addInitScript(() => { window.__asked = []; window.__shares = []; const md = navigator.mediaDevices; if (!md) return; const ask = md.getDisplayMedia.bind(md); md.getDisplayMedia = o => { __asked.push(!!o.audio); return ask(window.__first && !__shares.length ? {...o, audio: false} : o).then(s => { __shares.push(s); return s; }); }; });
    if (before) await ctx.addInitScript(before);
    if (!real) { await ctx.route(/^https?:\/\/(?!127\.0\.0\.1|localhost)/, r => r.abort()); await ctx.route('https://www.youtube.com/iframe_api', r => r.fulfill({contentType: 'text/javascript', body: api(`http://localhost:${other.addr.port}/frame?s=${seconds}${stall ? '&stall=1' : ''}`)})); }
    const p = await ctx.newPage(); p.setDefaultTimeout(30000); p.on('pageerror', e => threw.push(String(e))); p.on('dialog', d => d.accept());
    await p.goto(t.base + path);
    return p;
  };
  try { await fn(t); } finally { await browser.close(); off.abort(); }
  t.eq(threw, [], 'no page of it threw an error');
});
const text = (p, s) => p.evaluate(s => document.querySelector(s).textContent, s), shown = (p, s) => p.evaluate(s => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; }, s);
const sheet = async (t, p, i, j, k) => { await t.until('the player is ready', () => p.evaluate(() => window.__players && __players[0] && __players[0].getDuration() > 1)); await p.locator(`.seg[data-i="${i}"] .w[data-j="${j}"] .wd`).nth(k).click({modifiers: ['Alt']}); await t.until('the card\'s sheet', () => shown(p, '#asnd')); };
const recorded = async (t, p) => { await t.until('the stretch recorded', async () => { const s = await text(p, '.pc-stat'); if (await p.evaluate(() => document.querySelector('.pc-stat').classList.contains('pc-bad'))) throw Error('it said: ' + s); return /^recorded /.test(s); }); };
/* any sound of the tree, as samples */
const heard = async path => { const r = await new Deno.Command('ffmpeg', {args: ['-v', 'error', '-i', path, '-ac', '1', '-ar', '48000', '-f', 's16le', '-']}).output(); if (r.code) throw Error(new TextDecoder().decode(r.stderr)); return {rate: 48000, x: new Int16Array(r.stdout.slice(0, r.stdout.length >> 1 << 1).buffer)}; };
const tray = t => [...Deno.readDirSync(t.srv.tree + '/tray')].map(f => f.name).filter(n => /\.(mp3|m4a|wav)$/.test(n));
const saved = async (t, p) => { const was = tray(t); await p.click(CUT + '.pc-save'); await t.until('the clip saved', async () => /saved to the clip tray/.test(await text(p, '.pc-stat'))); const [s, e] = await p.evaluate(() => ['e0', 'e1'].map(c => +document.querySelector('.pc-cut input.' + c).value)); return {s, e, name: tray(t).find(n => !was.includes(n))}; };
const exact = async (t, c, what) => t.eq(amiss(tones(await heard(`${t.srv.tree}/tray/${c.name}`)), c.s, c.e), '', what);
const framed = async (t, p) => { await p.evaluate(() => document.querySelector('#ashotimg').removeAttribute('src')); await p.click('#ashot'); await t.until('a frame of the video', () => p.evaluate(() => { const i = document.querySelector('#ashotimg'); return i.getClientRects().length > 0 && i.naturalWidth > 100; })); };

recording('for a card: a frame, then a clip', async t => {
  const p = await t.tab(`/youtube/v/${YT}/`, {before: () => { window.__first = true; }}), kinds = () => p.evaluate(() => __shares.map(s => s.getTracks().map(t => t.kind + ' ' + t.readyState).sort().join(', ')));
  await sheet(t, p, 3, 1, 1);
  await framed(t, p);
  t.eq(await kinds(), ['video live'], 'a frame is taken off a share given without its sound');
  await p.click('#asnd');
  t.has(await text(p, '.pc-take-text'), /Chrome asks first/, 'for the sound, it says that Chrome will ask again');
  await p.click(CUT + '.pc-record'); await recorded(t, p);
  t.eq([await p.evaluate(() => __asked), await kinds()], [[true, true], ['video ended', 'audio live, video live']], 'asked a second time, the first share is let go for the new one');
  const c = await saved(t, p);
  t.has(c.name, /\.(mp3|m4a)$/, 'the clip is a small file, made by ffmpeg');
  await exact(t, c, 'and holds the tones its edges say, within 25 ms');
  await p.click(CUT + '.pc-use');
  await framed(t, p);
  t.eq(await p.evaluate(() => __asked.length), 2, 'the next frame comes off the same share: Chrome is not asked a third time');
});
recording('for a card, with no track processor and a muted player', async t => {
  const p = await t.tab(`/youtube/v/${YT}/`, {before: () => { delete window.MediaStreamTrackProcessor; }});
  await t.until('the player is ready', () => p.evaluate(() => window.__players && __players[0].getDuration() > 1));
  await p.evaluate(() => { __players[0].mute(); __players[0].setVolume(40); });
  await sheet(t, p, 5, 1, 0);
  await p.click('#asnd'); await p.click(CUT + '.pc-record'); await recorded(t, p);
  await exact(t, await saved(t, p), 'the kit\'s own worklet hears it, and the clip is as exact');
  await t.until('the player muted again', () => p.evaluate(() => { const y = __players[0]; return y.isMuted() && y.getVolume() === 40 && y.getPlayerState() === 2; }));
});
recording('for the picture of its sound', async t => {
  const p = await t.tab(`/youtube/v/${YT}/`, {seconds: 12});
  await t.until('the player is ready', () => p.evaluate(() => window.__players && __players[0].getDuration() > 1));
  await p.click('#captimes'); await p.click('[data-x="wave"]');
  await t.until('the sound drawn', async () => /^the sound is drawn/.test(await text(p, '.tl-stat')));
  const {rate, peaks} = JSON.parse(await Deno.readTextFile(`${t.srv.tree}/root/youtube/videos/italian/${YT}/waveform.json`));
  t.eq([rate, peaks.length, Math.max(...peaks), misdrawn(peaks, [1, 3, 5, 7, 9, 10])], [20, 241, 1, []], 'the file beside the video is tall where it sounds and flat where it is silent');
});
recording('to be transcribed, though it stops to load', async t => {
  const p = await t.tab('/youtube/add/?src=yt&by=empty', {seconds: 12, stall: true}), pieces = [], state = () => p.evaluate(() => document.querySelector('#stt').getAttribute('data-state')), is = s => t.until('the block is: ' + s, async () => await state() === s); let marks = [], job = '';
  p.on('request', r => { const u = new URL(r.url()); if (/transcribe\/audio$/.test(u.pathname)) { pieces.push(r.postDataBuffer() || new Uint8Array()); job = u.searchParams.get('job'); } if (/transcribe\/marks$/.test(u.pathname)) marks = r.postDataJSON().marks; });
  await p.fill('#url', 'https://www.youtube.com/watch?v=' + NEW); await p.selectOption('#lang', 'it');
  await t.until('Transcribe is there', () => shown(p, '#stt_go'));
  await p.click('#stt_go'); await is('ready'); await p.click('#stt_rec'); await is('recording'); await is('review');
  const all = new Uint8Array(pieces.reduce((n, b) => n + b.length, 0)); pieces.reduce((n, b) => (all.set(b, n), n + b.length), 0);
  const got = tones({rate: 16000, x: new Int16Array(all.buffer)}), off = strays(got, marks.map(m => Array.isArray(m) ? m : [m.frame, m.video]));
  t.eq([pieces.length > 2, got.seconds > 12.2 && got.seconds < 14, off.length >= 8, off.filter(e => Math.abs(e[1]) > .15)], [true, true, true, []], 'the whole sound came, in pieces, longer than the video by the stop, and its marks put every tone where the video has it');
  const asked = (await Deno.readTextFile(t.srv.tree + '/sttfake/fake.log')).split('\n').filter(l => /"transcribe"/.test(l)).map(l => JSON.parse(l));
  t.eq([asked.length, asked[0].samples, asked[0].peak > .3, asked[0].language], [1, all.length / 2, true, 'it'], 'the program that transcribes was given that sound, to the last sample');
  await p.click('#stt_use'); await is('idle');
  t.eq((await p.inputValue('#transcript')).trim().split('\n').filter((_, i) => i % 2), ['Buongiorno a tutti', 'oggi andiamo al mercato', 'compriamo la frutta'], 'and its words are in the box');
  await p.click('#empty'); await p.waitForURL(`**/youtube/v/${NEW}/`);
  const {rate, peaks} = JSON.parse(await Deno.readTextFile(`${t.srv.tree}/root/youtube/videos/italian/${NEW}/waveform.json`));
  t.eq([rate, peaks.length >= 241 && peaks.length <= 243, misdrawn(peaks, [3, 6, 9])], [20, true, []], 'the video made of them has the picture of its sound');
  /* a page that is left while it records */
  const q = await t.tab('/youtube/add/?src=yt&by=empty', {seconds: 12}), at = s => t.until('the block is: ' + s, async () => await q.evaluate(() => document.querySelector('#stt').getAttribute('data-state')) === s); let left = '';
  q.on('request', r => { const m = /transcribe\/audio\?job=([^&]+)/.exec(r.url()); if (m) left = decodeURIComponent(m[1]); });
  await q.fill('#url', 'https://www.youtube.com/watch?v=zD1eF2gH3iJ'); await q.selectOption('#lang', 'it'); await t.until('Transcribe is there', () => shown(q, '#stt_go'));
  await q.click('#stt_go'); await at('ready'); await q.click('#stt_rec'); await t.until('a piece of it sent', () => !!left);
  await q.goto('about:blank');
  await t.until('the computer told to let it go', async () => (await t.post('/youtube/api/transcribe/status', {job: left})).state === 'cancelled');
  t.eq([...Deno.readDirSync(t.srv.tree + '/sttfake/stt/tmp')].map(f => f.name), [], 'left while it records, nothing of the sound stays on the computer');
});
recording('of YouTube\'s own', async t => {
  for (const [i, from] of [[1, null], [0, '0']]) {
    const p = await t.tab(`/youtube/v/${ZOO}/`, {real: true});
    await t.until('the player is ready', () => p.evaluate(() => !!document.querySelector('.seg .wd'))); await p.locator(`.seg[data-i="${i}"] .w[data-j="0"] .wd`).first().click({modifiers: ['Alt']});
    await t.until('YouTube\'s player is ready', () => p.evaluate(() => !document.querySelector('#asnd').disabled));
    await p.click('#asnd'); await p.click(CUT + '.pc-record'); await recorded(t, p);
    if (from) for (const [e, v] of [['e0', from], ['e1', '2']]) { await p.fill(CUT + 'input.' + e, v); await p.press(CUT + 'input.' + e, 'Enter'); }
    const c = await saved(t, p), {x} = await heard(`${t.srv.tree}/tray/${c.name}`), loud = (a, z) => Math.sqrt(x.slice(a, z).reduce((n, v) => n + v * v, 0) / (z - a)) / 32768;
    t.eq([Math.abs(x.length / 48000 - (c.e - c.s)) < .03, x.reduce((m, v) => Math.max(m, Math.abs(v)), 0) / 32768 > .02], [true, true], (from ? 'its beginning' : 'its middle') + ': a clip as long as its edges say, with a sound in it');
    if (from) t.eq([0, 1, 2, 3].filter(k => loud(k * 2400, (k + 1) * 2400) <= .003), [], 'whose first moments are the video\'s, not a silence before it');
  }
}, REAL ? {} : {without: 'two stretches of a real YouTube video recorded: a test asks nobody outside the computer (YT_REAL=1 asks YouTube)'});

// SPDX-License-Identifier: GPL-3.0-or-later
/* ONE RECORDING OF THE TAB, FOR ITS PICTURE AND FOR ITS WORDS (youtube/lib/tabcapture.js), asked for as the add page asks for it, on that page: the sound in pieces of
   five seconds at 16 kHz, with marks that say where the video was.  The share: tests/smart/tabsound.mjs, over tones that say which second is heard.  Chrome's own recorder:
   journey/videos-tab.mjs.  The same from the add page's own buttons: page/speech-tab.mjs. */
import { page } from '../stage.mjs';
import { misdrawn, strays, tabsound, tones } from '../tabsound.mjs';

const YT = 'kL9mN1oP3qR', NONE = [], near = (a, b, by) => Math.abs(a - b) <= by;
/* a player asked for, and YouTube's script come or refused.  The page adds that script itself, and the browser may say later than the page that it is asked for: until then
   the stage knows of nothing to wait for, and would move the page's clock past a player that is not there yet */
const embed = async (t, o = {}, id = YT) => { await t.see(([o, id]) => { __try(o, id); const s = document.querySelector('script[data-tc-yt]'); return window.YT || !s ? null : new Promise(go => { s.addEventListener('load', () => go()); s.addEventListener('error', () => go()); }); }, [o, id]); };
/* and that player there: it says so in the page's own time, the same on every computer */
const there = async t => { for (let k = 0; !await t.see(() => !!window.__p); k++) { if (k > 30) throw Error('the player never came: ' + JSON.stringify(await tried(t))); await t.move(100); } };
/* `video`: its seconds; `embed: false`: no player yet */
const rec = (name, conf, fn, {video = 12, embed: has = true, before, youtube = {[YT]: {length: video}}} = {}) => page('the tab recorded: ' + name, {scene: 'speech-adding/not installed', youtube}, async t => {
  await t.page.addInitScript(tabsound, {free: true, ...conf});
  if (before) await t.page.addInitScript(before);
  await t.open('/youtube/add/?src=yt&by=empty');
  await t.press('#url');                                                       // (YouTube plays in a page that was touched)
  await t.see(() => { const b = Object.assign(document.createElement('div'), {id: 'box'}); document.body.append(b); window.__try = (o, id = 'kL9mN1oP3qR') => { const r = {said: []}; window.__got_player = r; ParsehTabCapture.embed(b, id, {...o, onError: (c, w) => r.said.push([c, w])}).then(p => { window.__p = p; r.ready = typeof p.getDuration; }, e => { r.why = e.message; r.code = e.code; }); }; });
  if (has) { await embed(t); await there(t); await t.see(() => { window.__timers = [...__tab.timers.values()].sort().join(); }); }
  await fn(t);
});
/* a recording begun; what it says is kept in the page */
const start = async (t, o = {}, wait = 100) => { await t.see(o => {
  const g = window.__got = {chunks: [], marks: [], prog: [], ended: [], started: 0};
  window.__rec = ParsehTabCapture.record({player: __p, wave: true, pcm: true, keepShare: false, onStart: () => { g.started++; }, onProgress: (t, d) => g.prog.push([t, d]), onPeaks: (p, r) => { g.peaks = [r, p.length]; }, onChunk: (pcm, off, sig) => { g.chunks.push({off, pcm, sig}); }, onMark: (f, t) => g.marks.push([f, t]), onEnd: r => g.ended.push(r), ...o});
  __rec.promise.then(r => { g.result = r; }, e => { g.error = [e.message, e.reason]; });
}, o); await t.move(wait); };
const got = t => t.see(() => ({error: __got.error || null, ended: __got.ended, started: __got.started, result: __got.result || null, prog: __got.prog, peaks: __got.peaks}));
const how = async t => { const g = await got(t); return [g.error, g.result && g.result.reason, g.ended]; };
const player = t => t.see(() => { const v = __p._; return {on: v.track.on, at: v.track.at, rate: v.rate, muted: v.muted, volume: v.volume}; });
/* all that a recording holds: [busy, contexts, tracks of each share, clones, the page's own timers] */
const held = t => t.see(() => [ParsehTabCapture.busy(), __tab.contexts.filter(c => c.state !== 'closed').length, __tab.streams.map(s => s.getTracks().map(t => t.readyState).join()).join(' | '), __tab.clones.filter(c => c.readyState === 'live').length, [...__tab.timers.values()].sort().join() === __timers]);
const gone = n => [false, 0, Array(n).fill('ended,ended').join(' | '), 0, true];
async function sound(t) {
  const r = await t.see(() => { const all = new Int16Array(__got.chunks.reduce((a, c) => a + c.pcm.length, 0)); let at = 0; for (const c of __got.chunks) { all.set(c.pcm, at); at += c.pcm.length; }
    const b = new Uint8Array(all.buffer); let s = ''; for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode.apply(null, b.subarray(i, i + 0x8000)); return {b: btoa(s), pieces: __got.chunks.map(c => [c.off, c.pcm.length]), marks: __got.marks}; });
  const x = new Int16Array(Uint8Array.from(atob(r.b), c => c.charCodeAt(0)).buffer), m = tones({rate: 16000, x});
  return {...r, seconds: x.length / 16000, tones: m, off: strays(m, r.marks)};
}
const placed = (t, s, least, name) => t.eq([s.off.length >= least, s.off.filter(e => Math.abs(e[1]) > .15)], [true, NONE], name);

rec('the whole of a video, once for both', {}, async t => {
  t.eq(await t.see(() => [typeof ParsehCards, typeof ParsehTimeline, typeof ParsehTabCapture]), ['undefined', 'undefined', 'object'], 'the recorder stands alone: neither the card\'s editor nor the timings are on this page');
  await start(t); await t.move(44500);
  const g = await got(t), s = await sound(t);
  t.eq([g.error, g.result.reason, g.ended, g.started], [null, 'ended', ['ended'], 1], 'it begins once, and ends once, because the video did');
  t.eq(await t.see(() => [__tab.asked.length, __tab.mic, __tab.speakers, __tab.contexts.map(c => c.sampleRate)]), [1, 0, 0, [48000, 16000]], 'one question of Chrome\'s for both, no microphone, nothing to the speakers; one reader at the browser\'s own rate, one at 16000');
  t.eq(await held(t), gone(1), 'and all of it is let go: the share, the copy of its sound, both readers, every timer');
  t.eq([s.pieces.map(p => p[0]), s.pieces.slice(0, -1).every(p => p[1] === 80000), g.result.samples], [s.pieces.map((_, i) => i * 80000), true, Math.round(s.seconds * 16000)], 'the sound comes in pieces of five seconds, each where the last ended, and the last is what was left');
  t.eq([s.seconds > 42 && s.seconds < 43.5, s.tones.tones.filter(r => r[1] - r[0] >= .4).length], [true, 42], 'as long as the video, with every tone of it');
  t.eq(s.tones.tones.filter(r => r[1] - r[0] >= .4 && Math.abs((r[2] - 300) % 50 > 25 ? 50 - (r[2] - 300) % 50 : (r[2] - 300) % 50) > 25), NONE, 'each at its own pitch');
  placed(t, s, 40, 'and the marks put each where the video has it');
  t.eq([s.marks[0][0] < 16000, s.marks.every((m, i) => !i || m[0] > s.marks[i - 1][0] && m[1] >= s.marks[i - 1][1] - .001)], [true, true], 'the first mark is made as the sound begins, and they go on in order');
  t.eq([g.peaks, misdrawn(g.result.peaks, [2, 9, 17, 26, 34, 40]), Math.max(...g.result.peaks)], [[20, 841], NONE, 1], 'the picture comes of the same recording: tall at the tones, flat between');
  t.eq([g.prog.length >= 40, g.prog.at(-1)[0] >= 40.9, g.prog.every((p, i) => p[1] === 42 && (!i || p[0] >= g.prog[i - 1][0]))], [true, true, true], 'how far it is, is the video\'s hour over its length, and never goes back');
  t.eq(await t.see(() => [__tab.wake.asked, __tab.wake.released]), [['screen'], 1], 'the screen is kept awake meanwhile, and let sleep after');
}, {video: 42});
rec('a muted video that stops to load', {stall: true}, async t => {
  await t.see(() => { __p.mute(); __p.setVolume(40); }); await t.move(100);
  await start(t, {unmute: true}, 900);
  const p = await player(t); t.eq([p.on, p.muted, p.volume], [true, false, 100], 'aloud and at full volume while it records');
  await t.move(14000);
  t.eq(await how(t), [null, 'ended', ['ended']], 'it ends as any other');
  const q = await player(t); t.eq([q.on, q.muted, q.volume], [false, true, 40], 'and is muted again, at its own volume');
  const s = await sound(t); let still = 0;
  s.marks.forEach((m, i) => { if (!i) return; const a = (m[0] - s.marks[i - 1][0]) / 16000, v = m[1] - s.marks[i - 1][1]; if (a >= .1 && v < .5 * a) still += a - v; });
  t.eq([s.seconds > 12.2 && s.seconds < 13.5, still > .15 && still < .9], [true, true], 'the sound is longer than the video by the stop, and the marks say that it stood still');
  placed(t, s, 8, 'so every tone is where the video has it, before the stop and after');
});
rec('a video that says late that it plays', {late: true}, async t => {
  await start(t); await t.move(14000);
  t.eq(await how(t), [null, 'ended', ['ended']], 'recorded to its end');
  placed(t, await sound(t), 8, 'every tone where the video has it');
});
for (const [name, answer, pcm, says] of [['its sound left out', 'silent', true, 'the share came without its sound — share this tab again and turn on “Share tab audio”'],
  ['its sound left out, for the picture alone', 'silent', false, 'the share came without its sound — share this tab again and leave “Also allow tab audio” turned on'],
  ['the whole screen', 'monitor', true, 'a window or the whole screen was shared, not this tab — share this tab again, with “Share tab audio” turned on']])
  rec(name, {answer}, async t => {
    await t.see(() => __yt.calls.splice(0));
    await start(t, {pcm});
    t.eq((await got(t)).error, [says, 'error'], 'said at once, in words');
    t.eq(await t.see(() => [__yt.calls, __p._.track.at, __got.chunks.length, __got.marks.length, __got.ended, __tab.contexts.length, __tab.mic, ParsehTabCapture.busy(), __tab.streams.at(-1).getTracks().some(t => t.readyState === 'live')]), [[], 0, 0, 0, ['error'], 0, 0, false, false], 'before anything plays: nothing is recorded, and the share is let go');
    if (answer !== 'monitor') return;
    await start(t, {pcm: false}, 500);
    t.eq(await t.see(() => __rec.state), 'listening', 'for the picture alone it is taken as it always was');
  });
for (const [name, before, why, asks] of [
  ['Chrome', () => {}, ''], ['Firefox and Safari', () => { Object.defineProperty(Navigator.prototype, 'userAgentData', {get: () => undefined}); }, 'only Chrome and Edge, on a computer, can record the sound of a tab'],
  ['a page that is not https', () => { Object.defineProperty(window, 'isSecureContext', {get: () => false}); }, 'recording this tab needs the page opened at this computer’s address, or at the https address from another device, in Chrome or Edge'],
  ['a phone', () => { const ua = navigator.userAgentData; Object.defineProperty(Navigator.prototype, 'userAgentData', {get: () => ({brands: ua.brands, mobile: true})}); }, 'only Chrome and Edge, on a computer, can record the sound of a tab'],
  ['no worklet', () => { delete window.AudioWorkletNode; }, 'this browser cannot read the sound of a shared tab', true]])
  rec('whether it can be: ' + name, {}, async t => {
    const r = await t.see(async why => { const c = ParsehTabCapture.capability(), e = why ? await ParsehTabCapture.record({player: {getDuration: () => 42}, pcm: true}).promise.then(() => '', e => e.message) : ''; return [c, ParsehTabCapture.problem(), e, __tab.asked.length, ParsehTabCapture.capability({pcm: false}).ok]; }, why);
    t.eq(r, [{ok: !why, why}, why, why, 0, !why || !!asks], (why ? 'no, and it refuses in those words, asking Chrome nothing' : 'yes') + (asks ? '; the picture alone still can' : ''));
  }, {embed: false, before});
for (const [name, ad] of [['its length changes', () => { __p.getDuration = () => 15; }], ['its hour goes back', () => { const g = __p.getCurrentTime; __p.getCurrentTime = () => g() - 4; }]])
  rec('an ad of YouTube\'s: ' + name, {}, async t => {
    await start(t); await t.move(3500); await t.see(ad); await t.move(2000);
    t.eq([(await got(t)).error, (await got(t)).ended], [['YouTube played an ad, so the recording was stopped — an ad’s sound would end up in the transcript', 'ad'], ['ad']], 'it stops, and says so');
    t.eq([await held(t), (await player(t)).on], [gone(1), false], 'all is let go, and the video is paused');
  }, {video: 42});
/* the player says at once that it is at 0, or, until it has gone there, where it was: either way it is the recorder's own way back */
for (const at of [1.5, 6]) for (const quick of [false, true])
  rec(`a video that stood at ${at} s, whose player says ${quick ? 'at once' : 'late'} that it is at 0`, {}, async t => {
    await t.see(at => __p.seekTo(at, true), at); await t.move(100); await t.see(() => __p.pauseVideo()); await t.move(100);
    if (quick) await t.see(() => { const go = __p.seekTo; __p.seekTo = (s, a) => { __p._.track.go(s); go(s, a); }; });
    await start(t); await t.move(4000);
    t.eq([await how(t), await t.see(() => __rec.state)], [[null, null, []], 'listening'], 'it records');
    await t.see(() => { const g = __p.getCurrentTime; __p.getCurrentTime = () => g() - 2; }); await t.move(200);
    t.eq([(await got(t)).ended, (await player(t)).on], [['ad'], false], 'and a way back that is not its own still stops it, as an ad');
  }, {video: 42});
rec('cancelled on its way, and begun again', {}, async t => {
  const leaving = () => t.see(() => { const e = new Event('beforeunload', {cancelable: true}); dispatchEvent(e); return e.defaultPrevented; });
  await t.see(() => __p.setPlaybackRate(1.25)); await t.move(100);
  await start(t, {pcm: {chunkSeconds: 1}}); await t.move(4500);
  t.eq([await t.see(() => __got.chunks.length >= 2 && __got.marks.length >= 1), await leaving(), (await player(t)).rate], [true, true, 1], 'pieces of one second come, the page asks before it is left, and the video goes at the sound\'s own speed');
  t.eq(await t.see(() => ParsehTabCapture.record({player: __p, onEnd() {}}).promise.then(() => 'begun', e => e.message)), 'a recording is already under way in this page', 'a second one is refused meanwhile');
  await t.see(() => { __rec.cancel(); }); await t.move(100);
  const n = await t.see(() => __got.chunks.length);
  t.eq([await how(t), await t.see(() => [__rec.state, __got.chunks.every(c => c.sig.aborted), __tab.wake.released]), await leaving()], [[null, 'cancelled', ['cancelled']], ['done', true, 1], false], 'cancelled, once; what was being sent is told to stop, and the page may be left');
  const p = await player(t); t.eq([await held(t), p.on, p.rate], [gone(1), false, 1.25], 'all is let go, the video paused at its own speed');
  await t.move(1500);
  t.eq(await t.see(() => [__got.chunks.length, __tab.mic]), [n, 0], 'nothing comes after');
  await start(t); await t.move(14000);
  t.eq([await how(t), await held(t), await t.see(() => __tab.asked.length)], [[null, 'ended', ['ended']], gone(2), 2], 'begun again it asks again, and goes to the end');
});
rec('the picture alone, cancelled', {}, async t => {
  await start(t, {pcm: false}, 700);
  t.eq(await t.see(() => [__rec.state, ParsehTabCapture.busy()]), ['listening', true], 'it listens');
  await t.see(() => { __rec.cancel(); }); await t.move(100);
  t.eq([await how(t), await held(t)], [[null, 'cancelled', ['cancelled']], gone(1)], 'cancelled, all is let go');
  await start(t, {pcm: false, keepShare: true}, 700); await t.see(() => { __rec.cancel(); }); await t.move(100);
  t.eq([await how(t), (await held(t))[2]], [[null, 'cancelled', ['cancelled']], 'ended,ended | live,live'], 'a second one works, and a share that is to be kept is kept');
});
rec('a video that stands still, and a share that is stopped', {}, async t => {
  await start(t); await t.move(4500); await t.see(() => __p.pauseVideo()); await t.move(12000);
  const {result: r} = await got(t);
  t.eq(await how(t), [null, 'stalled', ['stalled']], 'ten seconds of standing still end it, once, as that');
  t.eq([r.reached > 4.2 && r.reached < 6, r.samples > 13 * 16000, await held(t)], [true, true, gone(1)], 'it says how far it came, and lets all go');
  await start(t, {}, 600); await t.see(() => __tab.stop()); await t.move(200);
  t.eq([(await got(t)).error, (await got(t)).ended, await held(t)], [['the tab stopped being shared while its sound was being recorded', 'share-ended'], ['share-ended'], gone(2)], 'a share stopped by the person ends it too, in words');
});

/* YouTube's length is rounded up to a whole second and its clock stops where the video does: the end is what its player says, near the end */
rec('a video shorter than its player says', {over: .6}, async t => {
  await start(t); await t.move(14000);
  const {result: r} = await got(t), s = await sound(t);
  t.eq([await how(t), Math.round(r.duration * 10) / 10, near(r.reached, 12, .05)], [[null, 'ended', ['ended']], 12.6, true], 'it ends where the video does, and not as one that stood still');
  t.eq([s.seconds > 12 && s.seconds < 14, s.off.at(-1)[0], Math.min(...r.peaks.slice(223, 228)) > .5], [true, 11, true], 'it did not wait, and has the last tone, in the sound and in the picture');
  placed(t, s, 10, 'each where the video has it');
  t.eq(await held(t), gone(1), 'all is let go');
});
rec('the picture of such a video', {over: .6}, async t => {
  await start(t, {pcm: false}); await t.move(11500);
  t.eq((await got(t)).result, null, 'half a second before its end it goes on');
  await t.move(1500);
  const {result: r} = await got(t);
  t.eq([await how(t), near(r.reached, 12, .05), Math.min(...r.peaks.slice(223, 228)) > .5], [[null, 'ended', ['ended']], true, true], 'a second after it, it has ended, with the last tone in it');
});
rec('paused three seconds from such an end', {over: .6}, async t => {
  await start(t); await t.move(9200); await t.see(() => __p.pauseVideo()); await t.move(12000);
  const {result: r} = await got(t);
  t.eq([await how(t), r.reached > 9 && r.reached < 10.5, r.samples > 18 * 16000], [[null, 'stalled', ['stalled']], true, true], 'it was not played to its end, and is not said to have been');
});
rec('a player that cannot say what it does', {over: .6}, async t => {
  await t.see(() => { Object.defineProperty(__p, 'getPlayerState', {value: undefined}); });
  await start(t); await t.move(24500);
  const {result: r} = await got(t);
  t.eq([await how(t), near(r.reached, 12, .05), r.samples > 21.5 * 16000 && r.samples < 27 * 16000], [[null, 'ended', ['ended']], true, true], 'ten seconds of standing still near the end are the end');
});
rec('a player that still says «ended» of the play before', {over: .6, ghost: .5}, async t => {
  await start(t); await t.move(5000);
  const {result: r} = await got(t);
  t.eq([await how(t), near(r.reached, 3, .05), r.samples > 3 * 16000 && r.samples < 5 * 16000], [[null, 'ended', ['ended']], true, true], 'the video of three seconds is recorded to its own end');
}, {video: 3});
rec('a video whose sound is off', {deaf: true}, async t => {
  await start(t, {unmute: true}); await t.move(11000);
  t.eq((await got(t)).error, null, 'while it plays nothing is said: it may be a silent beginning');
  await t.move(3000);
  t.eq([(await got(t)).error, await held(t)], [['nothing was heard — the tab was shared without its sound, or the video is muted', 'error'], gone(1)], 'at the end it is');
});
for (const noise of [false, true]) rec('a video that never starts' + (noise ? ', with another sound in the tab' : ''), {never: true}, async t => {
  await t.see(n => { __tab.noise = n; }, noise);
  await start(t); await t.move(12000);
  const g = await got(t);
  t.eq([g.result, g.error, g.ended, g.peaks], [null, ['the video did not start playing — its clock never moved. Check that it plays in the player (it may be unavailable, or slow to start), then try again', 'error'], ['error'], undefined], 'said, and nothing is handed on');
  t.eq(await held(t), gone(1), 'all is let go');
});
rec('the picture of the share dropped, and a share that is kept', {}, async t => {
  const tracks = () => t.see(() => __tab.streams.at(-1).getTracks().map(t => t.kind + ' ' + t.readyState));
  await start(t, {dropVideo: true}, 500);
  t.eq(await tracks(), ['video ended', 'audio live'], 'its picture stops, its sound goes on');
  await t.move(14000);
  const g = await got(t), s = await sound(t);
  t.eq([await how(t), s.tones.tones.filter(r => r[1] - r[0] >= .4).length, g.result.peaks.length, misdrawn(g.result.peaks, [2, 5, 9])], [[null, 'ended', ['ended']], 12, 241, NONE], 'all of the sound is there, and its picture');
  placed(t, s, 8, 'each tone where the video has it');
  await start(t, {dropVideo: true, keepShare: true}, 500);
  t.eq(await tracks(), ['video live', 'audio live'], 'a share that is to be kept keeps its picture');
  await t.see(() => { __rec.cancel(); }); await t.move(100);
  await start(t, {keepShare: true}, 500);
  t.eq(await t.see(() => [__rec.state, __tab.asked.length, __tab.streams.length]), ['listening', 2, 2], 'and serves the next recording: Chrome is not asked again');
});
rec('an hour of sound', {}, async t => {
  await t.see(() => { (async () => {
    const PIECE = 80000, BLOCK = 4000, BLOCKS = 3600 * 4, ctl = new AbortController(), o = window.__hour = {};
    let sent = 0, next = 0, gaps = 0, most = 0, failed = null;
    const line = ParsehTabCapture._pipeline(PIECE, (pcm, off) => { if (off !== next) gaps++; next = off + pcm.length; sent += pcm.length; return __tab.wait(0); }, ctl.signal, e => { failed = e.message; });
    for (let i = 0; i < BLOCKS; i++) { line.push(new Int16Array(BLOCK)); most = Math.max(most, line.held() + line.queued()); if (i % 20 === 19) await __tab.wait(2); }
    await line.end();
    o.easy = [sent, gaps, failed, most <= 2 * PIECE + BLOCK, line.held(), line.queued()];
    let said = null, top = 0;
    const jam = ParsehTabCapture._pipeline(PIECE, () => new Promise(() => {}), ctl.signal, e => { said = e.message; });
    for (let i = 0; i < BLOCKS && !said; i++) { jam.push(new Int16Array(BLOCK)); top = Math.max(top, jam.held() + jam.queued()); }
    o.stuck = [said, top <= 300 * 16000 + PIECE + BLOCK, jam.held(), jam.queued()];
    const bad = ParsehTabCapture._pipeline(PIECE, () => Promise.reject(new Error('the server said no')), ctl.signal, e => { o.boom = e.message; });
    bad.push(new Int16Array(PIECE));
  })(); });
  await t.move(4000);
  const h = await t.see(() => __hour);
  t.eq(h.easy, [3600 * 16000, 0, null, true, 0, 0], 'goes through in order and whole, and never do more than two pieces wait');
  t.eq(h.stuck, ['the sound could not be sent as fast as it was recorded, so the recording was stopped', true, 0, 0], 'one that is not taken is held for five minutes of sound and no more, then given up, in words');
  t.eq(h.boom, 'the server said no', 'one that is refused ends with what was said');
}, {embed: false});

/* ---------------------------------------------------------------- YouTube's player, for a recording */
const WORDS = {2: 'YouTube does not know this address', 5: 'YouTube will not play this video in this browser', 100: 'this video is gone from YouTube — it was taken down, or it was made private', 101: 'the owner of this video does not allow it to be played outside YouTube', 150: 'the owner of this video does not allow it to be played outside YouTube', 7: 'YouTube would not play this video (error 7)'};
const ID = c => ('refused' + c + '-----------').slice(0, 11), tried = t => t.see(() => __got_player), AWAY = 'YouTube’s player could not be fetched — Parseh itself is answering, so it is YouTube this computer cannot reach';
rec('YouTube\'s refusals', {unknown: true}, async t => {
  for (const [c, w] of Object.entries(WORDS)) { await embed(t, {}, ID(c)); await t.move(300); t.eq(await tried(t), {said: [[+c, w]], why: w, code: +c}, `its error ${c}, in words`); }
}, {embed: false, youtube: Object.fromEntries(Object.keys(WORDS).map(c => [ID(c), {error: +c}]))});
rec('a player that knows how long the video is', {}, async t => {
  await embed(t, {lengthWait: 400}); await t.move(150);
  t.eq((await tried(t)).ready, 'function', 'is ready at once');
}, {embed: false});
rec('a player that does not', {unknown: true}, async t => {
  await embed(t, {lengthWait: 400}); await t.move(400);
  t.eq((await tried(t)).ready, undefined, 'is waited for');
  await t.move(400);
  t.eq((await tried(t)).ready, 'function', 'for a moment, and no longer');
}, {embed: false});
rec('a player that never comes', {}, async t => {
  await t.see(() => { window.YT = {Player: function () {}}; __try({timeout: 300}); }); await t.move(400);
  t.eq((await tried(t)).why, 'YouTube’s player did not start', 'is given up, in words');
}, {embed: false});
const YOUTUBE = {script: 'away'};
rec('YouTube out of reach, and there again', {}, async t => {
  YOUTUBE.script = 'away';
  await embed(t); await t.move(300);
  t.eq((await tried(t)).why, AWAY, 'said to be YouTube, and not Parseh');
  YOUTUBE.script = '';
  await embed(t, {timeout: 8000}); await t.move(500);
  t.eq([(await tried(t)).ready, await t.count('script[data-tc-yt]'), t.tube.asked.filter(u => /iframe_api/.test(u)).length], ['function', 1, 2], 'tried again it is asked for again, and its player comes at once');
}, {embed: false, youtube: YOUTUBE});
rec('what its pages allow', {}, async t => {
  t.eq(await Promise.all(['/youtube/add/'].map(async p => (await t.fetched(p)).headers.filter(([k]) => /content-security-policy/i.test(k)))), [NONE], 'the page sets no policy against a worklet made in it');
}, {embed: false});

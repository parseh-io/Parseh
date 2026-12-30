// SPDX-License-Identifier: GPL-3.0-or-later
/* A TAB SHARED WITH ITS SOUND, IN THE PAGE'S OWN TIME (kind B; a0.8.8).  Internal: under tests/, which no release carries.

   Chrome's recorder hears a tab as it plays, in the computer's time; a page test's clock stands.  This is put in the place of what the
   browser gives a page to record a tab with: getDisplayMedia, the share and its tracks, MediaStreamTrackProcessor, AudioContext and
   the worklet.  THE WORKLETS THEMSELVES ARE PARSEH'S: their code is taken from the address they are given at, and run.  What sounds is
   the stand-in player of youtube.mjs: second k of any video is a tone of 300 + 50k Hz over [k, k + .5), silence after, so where a
   clip's tones begin, and which they are, says where it was cut.  That the real recorder does all this: journey/videos-tab.mjs.

     await t.page.addInitScript(tabsound, {...});  before t.open(), with `youtube: {ID: {length: 42}}` among the test's options

     answer: 'refused' | 'silent' | 'monitor'    what Chrome's question comes to: no, a share without its sound, the whole screen
     free: true         the share may be asked for with no press before it (a test that asks the module itself)
     processor: false   a browser with no MediaStreamTrackProcessor
     over: .6  late: true  stall: true  ghost: .5  deaf: true  never: true  unknown: true   the video: longer by its player's word than it is; PLAYING said
                        .18 s late at each play; 0.4 s of loading at 1.5 s, once; ENDED said for the first .5 s; its sound off; it does not start;
                       its length never known

   In the page, window.__tab: asked, streams, clones, contexts, speakers (what was sent to them), mic, wake, timers (the page's own), and
   what a test may set: answer, sound ('tones' | 'steady', a tone of 1000 Hz), noise (a sound of the tab's that is not the video's),
   levels (the loudness at each reading of the shape, one by one: k is the last read), stop() (Chrome's «Stop sharing»), wait(ms) of its own time. */
export function tabsound(conf) {
  if (window !== window.top) return;
  const S = window.__stage, STEP = 8, LAG = 20, now = () => performance.now(), later = (f, ms) => window.setTimeout(f, ms);
  const every = window.setInterval.bind(window), unevery = window.clearInterval.bind(window);
  const K = window.__tab = {asked: [], streams: [], clones: [], contexts: [], speakers: 0, mic: 0, wake: {asked: [], released: 0}, timers: new Map(),
    answer: conf.answer || '', sound: 'tones', noise: false, levels: null, k: -1, wait: ms => new Promise(go => later(go, ms)), stop: () => K.streams.at(-1).getTracks().forEach(t => t.end())};
  window.setInterval = (f, ms, ...a) => { const id = every(f, ms, ...a); K.timers.set(id, ms); return id; };
  window.clearInterval = id => { K.timers.delete(id); unevery(id); };
  let touch = -1e9;
  for (const w of ['pointerup', 'keydown']) addEventListener(w, e => { if (e.isTrusted) touch = now(); }, true);

  /* ---- the video, dressed as its player is said to be */
  const dress = p => {
    const v = p._, turn = (k, f) => { let own; Object.defineProperty(p, k, {configurable: true, enumerable: true, get: () => own && (() => f(own)), set: x => { own = x; }}); };
    if (conf.unknown) turn('getDuration', () => 0);
    if (conf.over) turn('getDuration', f => f() + conf.over);
    if (conf.late) turn('getPlayerState', f => v.track.on && now() - v.track.since < 180 ? 3 : f());
    if (conf.ghost) turn('getPlayerState', f => v.track.on && v.track.at < conf.ghost ? 0 : f());
    if (conf.never) v.begin = () => {};
    if (conf.stall) {
      const begin = v.begin, pause = v.does.pauseVideo; let once = true, wait = 0;
      v.begin = () => { begin(); if (once) { once = false; later(() => { if (!v.track.on) return; v.track.stop(); v.to(3); wait = later(() => { wait = 0; begin(); }, 400); }, 1500); } };
      v.does.pauseVideo = () => { if (wait) { window.clearTimeout(wait); wait = 0; v.to(2); } else pause(); };
    }
  };
  const players = [];
  players.push = p => { dress(p); return Array.prototype.push.call(players, p); };
  window.__yt = {players, calls: []};

  /* ---- what the tab gives out: n samples from the hour `from` on */
  const wave = x => K.sound === 'steady' ? .37 * Math.sin(2 * Math.PI * 1000 * x) : x % 1 < .5 ? .5 * Math.sin(2 * Math.PI * (300 + 50 * Math.floor(x)) * x) : 0;
  const sounds = (from, n, rate) => {
    const out = new Float32Array(n), t = now();
    for (const {_: v} of players) {
      if (!v.track.on || v.muted || conf.deaf || !v.volume) continue;
      const at = v.track.at - (t - from) / 1000 * v.track.rate, by = v.track.rate / rate;
      for (let i = 0; i < n; i++) { const x = at + i * by; if (x >= v.track.from) out[i] += wave(x) * v.volume / 100; }
    }
    if (K.noise) for (let i = 0; i < n; i++) out[i] += .2 * Math.sin(2 * Math.PI * 700 * (from / 1000 + i / rate));
    return out;
  };
  const ears = new Set(); let beat = 0;
  const hear = e => { ears.add(e); if (!beat) beat = every(() => { for (const e of [...ears]) e.tick(); }, STEP); };
  const deaf = e => { ears.delete(e); if (!ears.size && beat) { unevery(beat); beat = 0; } };

  /* ---- the share */
  class Track extends EventTarget {
    constructor(kind, set) { super(); Object.assign(this, {kind, set, readyState: 'live', enabled: true}); }
    getSettings() { return {...this.set}; }
    stop() { this.readyState = 'ended'; }
    end() { if (this.readyState === 'live') { this.readyState = 'ended'; this.dispatchEvent(new Event('ended')); } }
    clone() { const c = new Track(this.kind, this.set); K.clones.push(c); return c; }
  }
  const Real = window.MediaStream;
  class Shared { constructor(l) { this.l = [...l]; } getTracks() { return this.l.slice(); } getAudioTracks() { return this.l.filter(t => t.kind === 'audio'); } getVideoTracks() { return this.l.filter(t => t.kind === 'video'); } }
  window.MediaStream = function (l) { return Array.isArray(l) && l.some(t => t instanceof Track) ? new Shared(l) : new Real(l); };
  const md = navigator.mediaDevices;
  if (md) {
    md.getDisplayMedia = o => {
      K.asked.push({audio: !!o.audio, preferCurrentTab: o.preferCurrentTab, video: o.video});
      if (!conf.free && now() - touch > 5000) return Promise.reject(new DOMException('must be called from a user gesture handler', 'InvalidStateError'));
      if (K.answer === 'refused') return Promise.reject(new DOMException('Permission denied', 'NotAllowedError'));
      const s = new Shared([new Track('video', {displaySurface: K.answer === 'monitor' ? 'monitor' : 'browser'}), ...(o.audio && K.answer !== 'silent' ? [new Track('audio', {})] : [])]);
      K.streams.push(s);
      return Promise.resolve(s);
    };
    const mic = md.getUserMedia.bind(md);
    md.getUserMedia = o => { K.mic++; return mic(o); };
  }
  Object.defineProperty(navigator, 'wakeLock', {configurable: true, value: {request: async w => { K.wake.asked.push(w); return {release: async () => { K.wake.released++; }, addEventListener() {}}; }}});

  /* ---- its sound, read: by a track processor (each piece bears the hour it began) */
  if (conf.processor === false) delete window.MediaStreamTrackProcessor;
  else window.MediaStreamTrackProcessor = class {
    constructor({track}) {
      const have = [], wait = [], give = v => { if (wait.length) wait.shift()({done: !v, value: v}); else if (v) have.push(v); };
      const me = {tick() {
        if (track.readyState !== 'live') { deaf(me); give(null); return; }
        const from = now() - STEP, n = 48 * STEP, d = sounds(from, n, 48000);
        give({numberOfFrames: n, numberOfChannels: 1, sampleRate: 48000, timestamp: from * 1000, copyTo: to => to.set(d), close() {}});
      }};
      hear(me);
      this.readable = {getReader: () => ({read: () => have.length ? Promise.resolve({done: false, value: have.shift()}) : new Promise(go => wait.push(go)), cancel: async () => { deaf(me); give(null); }})};
    }
  };
  /* ---- or by an AudioContext */
  const blobs = new Map(), url = URL.createObjectURL;
  URL.createObjectURL = b => { const u = url.call(URL, b); blobs.set(u, b); return u; };
  class Context {
    constructor(o = {}) {
      Object.assign(this, {sampleRate: o.sampleRate || 48000, state: 'running', frames: 0, made: {}, nodes: new Set(), destination: {}});
      this.audioWorklet = {addModule: async u => {
        const ac = this, scope = {registerProcessor: (n, C) => { ac.made[n] = C; }, AudioWorkletProcessor: class { constructor() { this.port = ac.port; } }, get currentFrame() { return ac.frames; }, sampleRate: ac.sampleRate};
        new Function('scope', 'with (scope) {' + await blobs.get(u).text() + '}')(scope);
      }};
      K.contexts.push(this);
    }
    get currentTime() { return this.frames / this.sampleRate; }
    async resume() { hear(this); }
    async close() { this.state = 'closed'; deaf(this); }
    tick() {
      const n = this.sampleRate * STEP / 1000, from = now() - STEP;
      const said = [...this.nodes].map(w => [w, w.source && w.source.readyState === 'live' ? sounds(from, n, this.sampleRate) : null]);
      for (let i = 0; i < n; i += 128, this.frames += 128) for (const [w, d] of said) w.own.process([d ? [d.subarray(i, i + 128)] : []], [], {});
    }
    createMediaStreamSource(s) { return {connect: to => { if (to === this.destination) K.speakers++; to.source = s.getAudioTracks()[0]; return to; }, disconnect() {}}; }
    createAnalyser() {
      return {fftSize: 2048, connect: to => { if (to === this.destination) K.speakers++; return to; }, disconnect() {}, getFloatTimeDomainData(b) {
        if (K.levels) { const v = K.levels[++K.k] || 0; b.fill(0); b[3] = v * .25; b[b.length >> 1] = -v; return; }
        b.set(this.source && this.source.readyState === 'live' ? sounds(now() - b.length / 48, b.length, 48000) : new Float32Array(b.length));
      }};
    }
  }
  window.AudioContext = Context;
  window.AudioWorkletNode = class {
    constructor(ac, name) {
      const out = this.port = {onmessage: null, postMessage: m => later(() => into.onmessage && into.onmessage({data: m}), 0)};
      const into = ac.port = {onmessage: null, postMessage: m => later(() => out.onmessage && out.onmessage({data: m}), LAG)};
      this.own = new ac.made[name]({});
      this.ac = ac; ac.nodes.add(this);
    }
    connect(to) { if (to === this.ac.destination) K.speakers++; return to; }
    disconnect() { this.ac.nodes.delete(this); }
  };
}

/* ---------------------------------------------------------------- a sound, measured (here and in the journey) */
/* the samples of a WAV, 16 bits and one channel, as Parseh writes them */
export function wavOf(b) { const v = new DataView(b.buffer, b.byteOffset, b.length); return {rate: v.getUint32(24, true), x: new Int16Array(b.slice(44, 44 + (b.length - 44 >> 1 << 1)).buffer)}; }
/* its tones, [[begins, ends, Hz], ...] in seconds: where the loudness of 5 ms passes 0.1, and the pitch of the middle of each */
export function tones({rate, x}) {
  const W = Math.round(rate / 200), out = []; let from = null;
  for (let i = 0, k = 0; i <= x.length; i += W, k++) {
    let e = 0; if (i + W <= x.length) for (let j = i; j < i + W; j++) e += x[j] * x[j];
    if (Math.sqrt(e / W) / 32768 > .1) { if (from === null) from = k; continue; }
    if (from !== null) { const n = (k - from) * W, a = from * W + Math.floor(n / 5), b = k * W - Math.floor(n / 5); let z = 0; for (let j = a + 1; j < b; j++) if (x[j - 1] < 0 !== x[j] < 0) z++;
      out.push([from * W / rate, k * W / rate, Math.round(z / 2 / ((b - a) / rate))]); from = null; }
  }
  return {seconds: x.length / rate, tones: out};
}
/* what [s, e] of the video is wrong in, as the sound of a clip of it: '' where every tone is the right one, within 25 ms of its place */
export function amiss(got, s, e) {
  const want = [], near = (a, b, by) => Math.abs(a - b) <= by, has = got.tones.filter(r => r[1] - r[0] >= .015);
  for (let k = Math.floor(s) - 1; k <= Math.ceil(e); k++) { const a = Math.max(k, s), b = Math.min(k + .5, e); if (b - a >= .02) want.push([a - s, b - s, 300 + 50 * k]); }
  const right = near(got.seconds, e - s, .03) && has.length === want.length && want.every((w, i) => near(has[i][0], w[0], .025) && near(has[i][1], w[1], .025) && (w[1] - w[0] < .1 || near(has[i][2], w[2], 25)));
  return right ? '' : `${got.seconds} s for ${s} to ${e}: ${JSON.stringify(has)}, want ${JSON.stringify(want)}`;
}
/* where the video was at sample f of a recording (16 kHz), by its marks alone: on from the last at the speed of the sound, unless the
   next says that the video stood still over that stretch */
function videoAt(marks, f) {
  const i = Math.max(0, marks.findLastIndex(m => m[0] <= f)), m = marks[i], next = marks[i + 1];
  if (next && f > m[0] && next[0] - m[0] >= 1600 && next[1] - m[1] < .5 * (next[0] - m[0]) / 16000) return m[1];
  return m[1] + (f - m[0]) / 16000;
}
/* by how much the marks miss each whole tone: [[second of the video, error], ...] */
export const strays = (got, marks) => got.tones.filter(r => r[1] - r[0] >= .4 && r[0] > .05).map(r => { const k = Math.round((r[2] - 300) / 50); return [k, Math.round((videoAt(marks, Math.round(r[0] * 16000)) - k) * 1000) / 1000]; });
/* the seconds whose picture is not tall in the tone and flat in the silence after it */
export const misdrawn = (peaks, seconds) => seconds.filter(k => !(Math.min(...peaks.slice(k * 20 + 3, k * 20 + 8)) > .5 && Math.max(...peaks.slice(k * 20 + 13, k * 20 + 18)) < .1));

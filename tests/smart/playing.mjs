// SPDX-License-Identifier: GPL-3.0-or-later
/* SOUND AND FILM IN THE PAGE'S OWN TIME (kind B; a0.8.8).  Internal: under tests/, which no release carries.

   The page's clock stands until a test moves it (stage.mjs); a recording that ran on the browser's own would be somewhere
   else at every look.  So the PLAYING of every <audio> and <video> is done here, on the page's clock: t.move(3000) with
   something playing is three seconds of it, on any computer.  The rest is the browser's: the file is really asked of the
   server and really read, `duration`, `readyState`, `error` and a file that cannot be read are its own.
     play, pause, seek, the end, the speed and `loop`, with their events in the order the standard gives them, `timeupdate`
     every quarter of a second; play() is refused (NotAllowedError) before the person has touched the page, unless muted.
   What was HEARD is written down: t.heard() -> [[what, from, to], ...], the seconds of each file that sounded, in order.
   What this cannot show -- that sound comes out, a recording made of it, a picture of a film -- is a journey's.

   playing() is put into the page before its own scripts; `S` is the stage's (stage.mjs inPage). */
export function playing() {
  const S = window.__stage, ON = new Map(), heard = [], M = HTMLMediaElement.prototype, own = n => Object.getOwnPropertyDescriptor(M, n);
  const real = {rate: own('playbackRate'), src: own('src'), load: M.load, play: M.play, set: M.setAttribute};
  const now = () => performance.now();
  /* whether the person has touched the page, or one of this address before it in this tab, as the browser reckons it for
     sound (what a test asks of a page counts as a touch to navigator.userActivation: not here).  From one page to the next
     it goes by the tab's store, put there as the one is left and taken out before the next one's scripts: no page finds it */
  try { if (sessionStorage.getItem('__touched')) { S.felt = true; sessionStorage.removeItem('__touched'); } } catch (_) { /* a page with no storage */ }
  addEventListener('pagehide', () => { if (S.felt) try { sessionStorage.setItem('__touched', '1'); } catch (_) { /* the same */ } });
  addEventListener('pageshow', e => { if (e.persisted) try { sessionStorage.removeItem('__touched'); } catch (_) { /* the same */ } });
  S.touched = () => !!S.felt;
  for (const w of ['pointerup', 'mousedown', 'touchend', 'keydown']) addEventListener(w, e => { if (e.isTrusted) S.felt = true; }, true);
  const round = x => Math.round(x * 1000) / 1000;
  /* WHERE SOMETHING PLAYS IS: one for each element, and for each player of YouTube's (youtube.mjs) */
  class Track {
    constructor(what, length) { this.what = what; this.length = length; this.from = 0; this.since = 0; this.rate = 1; this.on = false; this.timers = []; }
    get at() { return this.on ? Math.min(this.from + (now() - this.since) / 1000 * this.rate, this.length()) : this.from; }
    said() { if (this.span) this.span[2] = round(this.at); }
    run(each, end) {
      this.each = each; this.end = end; this.on = true; this.since = now(); ON.set(this, 1);
      heard.push(this.span = [this.what(), round(this.from), round(this.from)]);
      this.set();
    }
    set() {
      this.unset();
      const left = (this.length() - this.from) / this.rate * 1000;
      this.timers = [window.setInterval(() => { if (this.on) this.each(); }, 250)];
      if (Number.isFinite(left)) this.timers.push(window.setTimeout(() => { if (this.on) this.end(); }, Math.max(0, left)));
    }
    unset() { const [i, e] = this.timers; window.clearInterval(i); window.clearTimeout(e); this.timers = []; }
    stop(at = this.at) { if (!this.on) return; this.said(); this.from = at; this.on = false; this.span = null; this.unset(); ON.delete(this); }
    go(at) { const was = this.on; if (was) this.stop(); this.from = Math.max(0, Math.min(at, this.length() || at)); if (was) this.run(this.each, this.end); }
    speed(r) { if (this.on) { this.from = this.at; this.since = now(); this.rate = r; this.set(); } else this.rate = r; }
  }
  Object.assign(S, {Track, playing: ON, heard: () => { for (const t of ON.keys()) t.said(); return heard.map(x => x.slice()); }});

  const all = new WeakMap();
  const name = e => { const u = e.currentSrc || e.src || ''; try { const x = new URL(u); return x.protocol === 'blob:' ? 'blob' : decodeURIComponent(x.pathname + x.search); } catch (_) { return u; } };
  const of = e => { let x = all.get(e); if (!x) { x = {paused: true, wait: [], track: new Track(() => name(e), () => Number.isFinite(e.duration) ? e.duration : Infinity), queue: Promise.resolve()}; all.set(e, x); } return x; };
  const over = e => { const x = of(e); return e.readyState > 0 && !e.loop && Number.isFinite(e.duration) && x.track.at >= e.duration; };
  // what the browser says of a player, said one after another once the page's own line has run to its end
  const says = (e, ...words) => { const x = of(e); for (const w of words) x.queue = x.queue.then(() => { typeof w === 'function' ? w() : e.dispatchEvent(new Event(w)); }).catch(() => {}); };
  const refuse = (x, why, text) => { const ps = x.wait.splice(0); return () => { for (const p of ps) p.no(new DOMException(text, why)); }; };
  const begin = e => {
    const x = of(e), ps = x.wait.splice(0);
    x.track.rate = e.playbackRate;
    x.track.run(() => e.dispatchEvent(new Event('timeupdate')), () => {
      if (e.loop) { x.track.stop(0); begin(e); return; }
      x.track.stop(e.duration);
      e.dispatchEvent(new Event('timeupdate'));
      x.paused = true;
      e.dispatchEvent(new Event('pause'));
      e.dispatchEvent(new Event('ended'));
    });
    says(e, 'playing', () => { for (const p of ps) p.yes(); });
  };
  // (between a new address and the first look for it the browser says "no source", as it does when there is none)
  const anew = e => { const x = of(e); if (x.drop) x.drop(); x.choosing = true; e.addEventListener('loadstart', () => { x.choosing = false; }, {once: true}); x.track.stop(); x.track.from = 0; const was = !x.paused; x.paused = true; if (was || x.wait.length) says(e, refuse(x, 'AbortError', 'The play() request was interrupted by a new load request.')); };
  M.play = function () {
    const e = this, x = of(e);
    return new Promise((yes, no) => {
      if (!e.muted && !S.touched()) { no(new DOMException("play() failed because the user didn't interact with the document first.", 'NotAllowedError')); return; }
      if (e.error || e.networkState === 3 && !x.choosing) { no(new DOMException('The element has no supported sources.', 'NotSupportedError')); return; }
      x.wait.push({yes, no});
      if (over(e)) x.track.go(0);
      if (!x.paused) { if (x.track.on) says(e, () => { for (const p of x.wait.splice(0)) p.yes(); }); return; }
      x.paused = false;
      says(e, 'play');
      if (e.readyState >= 3) { begin(e); return; }
      // not read yet: the browser reads it now, and it plays when it can
      says(e, 'waiting');
      if (e.preload === 'none' || e.preload === 'metadata') e.preload = 'auto';
      S.kept(new Promise(go => {
        const can = () => { done(); if (!x.paused && !x.track.on) begin(e); }, cannot = () => { done(); x.paused = true; says(e, refuse(x, 'NotSupportedError', 'The element has no supported sources.')); };
        const done = () => { e.removeEventListener('canplay', can); e.removeEventListener('error', cannot, true); x.drop = null; go(); };
        x.drop = done;
        e.addEventListener('canplay', can); e.addEventListener('error', cannot, true);
      }));
    });
  };
  M.pause = function () {
    const x = of(this);
    if (x.paused) return;
    x.track.stop();
    x.paused = true;
    says(this, 'timeupdate', 'pause', refuse(x, 'AbortError', 'The play() request was interrupted by a call to pause().'));
  };
  M.load = function () { anew(this); return real.load.call(this); };
  M.fastSeek = function (s) { this.currentTime = s; };
  M.setAttribute = function (k, v) { if (String(k).toLowerCase() === 'src') anew(this); return real.set.call(this, k, v); };
  const prop = (n, d) => Object.defineProperty(M, n, {configurable: true, enumerable: true, ...d});
  prop('src', {get: real.src.get, set(v) { anew(this); real.src.set.call(this, v); }});
  prop('paused', {get() { return of(this).paused; }});
  prop('ended', {get() { return over(this) && of(this).paused; }});
  prop('currentTime', {get() { return of(this).track.at; }, set(v) {
    if (!Number.isFinite(+v)) throw new TypeError("Failed to set the 'currentTime' property on 'HTMLMediaElement': The provided double value is non-finite.");
    of(this).track.go(+v);
    if (this.readyState > 0) says(this, 'seeking', 'timeupdate', 'seeked');
  }});
  prop('playbackRate', {get() { return real.rate.get.call(this); }, set(r) { const was = this.playbackRate; real.rate.set.call(this, r); of(this).track.speed(+r); if (+r !== was) S.kept(new Promise(go => this.addEventListener('ratechange', go, {once: true}))); }});
  // `autoplay`: the browser's own would run on the browser's time
  document.addEventListener('loadstart', e => { const m = e.target; if (m.autoplay) { m.autoplay = false; if (m.paused) m.play().catch(() => {}); } }, true);
}

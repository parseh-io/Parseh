// SPDX-License-Identifier: GPL-3.0-or-later
/* YOUTUBE'S PLAYER, ONE STAND-IN FOR ALL (kind B; a0.8.8).  Internal: under tests/, which no release carries.

   A page test that says `youtube` gets this in place of https://www.youtube.com/iframe_api; it plays in the page's time
   (playing.mjs) and what was heard is in t.heard() as [id, from, to].

     youtube: true                                     every id is a video of 60 seconds
     youtube: {ID: {length: 45, title: '…', error: 150}, …}   what is known of a video; `error`: YouTube's number for its refusal
     youtube: {script: 'away'}                         YouTube cannot be reached
     youtube: {script: 'waits'}                        its script has not come, until await t.tube.arrives()

   t.tube.calls()            what the page told the player, in order: [['seekTo', 12.5, true], ['playVideo']]; emptied by the asking
   t.tube.state()            {at, state, rate, muted, id} of the newest player
   t.tube.person('play')     a person at the frame's own controls: 'play', 'pause', ['seek', 12], ['rate', 1.5]
   t.tube.asked              what was asked of YouTube's computers

   WHAT IT KEEPS OF THE REAL ONE, because pages have been wrong about each:
     * the methods are there only once onReady has been called; before it a call throws;
     * a command is a message to the frame: it lands 30 ms later, and until then every question has the answer from before it;
     * the frame says BUFFERING (3) before PLAYING (1) at the first play and after a jump while it plays;
     * seekTo from a video only cued begins to play it; paused, it stays paused; past the end it is at the end;
     * nothing plays by itself before the person has touched the page.
   It is a stand-in: that YouTube still behaves so is for the journey that asks the real one (parts, `installed`). */
export function youtube(conf) {
  const S = window.__stage, LAND = 30, Y = window.__yt = window.__yt || {players: [], calls: []};
  const STATE = {UNSTARTED: -1, ENDED: 0, PLAYING: 1, PAUSED: 2, BUFFERING: 3, CUED: 5};
  class Player {
    constructor(where, o = {}) {
      const el = typeof where === 'string' ? document.getElementById(where) : where, me = this;
      if (!el) throw Error('YouTube\'s player was given no place: ' + where);
      const p = this._ = {o, hear: {}, id: o.videoId || '', state: -1, rate: 1, muted: !!(o.playerVars || {}).mute, volume: 100, ready: false, gone: false, el};
      for (const [k, f] of Object.entries(o.events || {})) this.addEventListener(k, f);
      const f = document.createElement('iframe'), v = {...o.playerVars, enablejsapi: 1, origin: location.origin};
      f.id = el.id; f.className = el.className; f.width = o.width || 640; f.height = o.height || 360; f.allow = 'autoplay; encrypted-media; picture-in-picture'; f.allowFullscreen = true;
      f.src = (o.host || 'https://www.youtube.com') + '/embed/' + encodeURIComponent(p.id) + '?' + new URLSearchParams(v);
      el.replaceWith(f); p.frame = f;
      p.track = new S.Track(() => p.id, () => p.known().length || 60);
      p.known = () => conf[p.id] || {};
      p.say = (word, data) => { for (const h of p.hear[word] || []) (typeof h === 'function' ? h : window[h])({target: me, data}); };
      p.to = s => { if (p.state !== s) { p.state = s; p.say('onStateChange', s); } };
      p.begin = () => { if (p.state === STATE.ENDED) p.track.go(0); if (p.state !== STATE.PAUSED) p.to(STATE.BUFFERING); if (!p.track.on) p.track.run(() => {}, () => { p.track.stop(p.track.length()); p.to(STATE.ENDED); }); p.to(STATE.PLAYING); };
      p.does = {
        playVideo() { if (!p.known().error && p.state !== STATE.PLAYING && (p.muted || S.touched())) p.begin(); },
        pauseVideo() { if (p.track.on) { p.track.stop(); p.to(STATE.PAUSED); } },
        stopVideo() { p.track.stop(0); p.to(STATE.CUED); },
        seekTo(s) { const on = p.track.on; p.track.go(+s || 0); if (p.known().error) return; if (on) { p.to(STATE.BUFFERING); p.to(STATE.PLAYING); } else if (p.state !== STATE.PAUSED) p.does.playVideo(); },
        setPlaybackRate(r) { if (Player.RATES.includes(+r) && +r !== p.rate) { p.rate = +r; p.track.speed(+r); p.say('onPlaybackRateChange', +r); } },
        mute() { p.muted = true; }, unMute() { p.muted = false; }, setVolume(v) { p.volume = +v; }, setSize(w, h) { f.width = w; f.height = h; },
        cueVideoById(x, at) { p.open(x, at); p.to(STATE.CUED); }, loadVideoById(x, at) { p.open(x, at); p.does.playVideo(); },
      };
      p.open = (x, at) => { p.track.stop(0); p.id = typeof x === 'object' ? x.videoId : x; p.track.go((typeof x === 'object' ? x.startSeconds : at) || 0); p.state = -1; p.refused(); };
      p.refused = () => { if (p.known().error) p.say('onError', p.known().error); };
      const asks = {getCurrentTime: () => p.track.at, getDuration: () => p.known().length || 60, getPlayerState: () => p.state, getPlaybackRate: () => p.rate,
        getAvailablePlaybackRates: () => Player.RATES.slice(), isMuted: () => p.muted, getVolume: () => p.volume, getVideoLoadedFraction: () => 1,
        getVideoUrl: () => 'https://www.youtube.com/watch?v=' + p.id, getVideoData: () => ({video_id: p.id, title: p.known().title || '', author: p.known().author || ''})};
      Y.players.push(this);
      window.setTimeout(() => {
        if (p.gone) return;
        Object.assign(me, asks);
        for (const k of Object.keys(p.does)) me[k] = (...a) => { Y.calls.push([k, ...a]); window.setTimeout(() => { if (!p.gone) p.does[k](...a); }, LAND); };
        p.ready = true;
        if (p.id) p.state = STATE.CUED;
        p.say('onReady', null);
        p.refused();
        if ((o.playerVars || {}).autoplay) p.does.playVideo();
      }, 100);
    }
    addEventListener(k, f) { (this._.hear[k] = this._.hear[k] || []).push(f); }
    removeEventListener(k, f) { this._.hear[k] = (this._.hear[k] || []).filter(x => x !== f); }
    getIframe() { return this._.frame; }
    destroy() { const p = this._; p.track.stop(); p.gone = true; p.frame.replaceWith(p.el); Y.players.splice(Y.players.indexOf(this), 1); }
  }
  Player.RATES = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2];
  Y.person = ([what, v]) => { const p = Y.players.at(-1)._; ({play: p.begin, pause: p.does.pauseVideo, seek: () => { p.track.go(v); if (p.track.on) { p.to(3); p.to(1); } }, rate: () => p.does.setPlaybackRate(v)})[what](); };
  Y.now = () => { const p = Y.players.at(-1); return p && {at: Math.round(p._.track.at * 1000) / 1000, state: p._.state, rate: p._.rate, muted: p._.muted, id: p._.id}; };
  window.YT = {Player, PlayerState: STATE, loaded: 1, ready: f => window.setTimeout(f, 0)};
  if (typeof window.onYouTubeIframeAPIReady === 'function') window.setTimeout(window.onYouTubeIframeAPIReady, 0);
}

/* the stage's side: what YouTube's computers are asked, answered */
const DOT = 'R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
export function tube(t, o) {
  const conf = o === true ? {} : o;
  let arrive; const here = conf.script === 'waits' ? new Promise(go => { arrive = go; }) : null;
  t.tube = {
    asked: [],
    calls: () => t.page.evaluate(() => __yt.calls.splice(0)),
    state: () => t.page.evaluate(() => window.__yt ? __yt.now() : undefined),
    person: async what => { await t.page.evaluate(w => __yt.person(w), [].concat(what)); await t.settle(); },
    arrives: async () => { arrive(); await t.settle(); },
  };
  /* -> true where the address is YouTube's */
  return async (route, url) => {
    if (!/(^|\.)(youtube(-nocookie)?\.com|ytimg\.com|youtu\.be)$/.test(url.hostname)) return false;
    t.tube.asked.push(url.href);
    if (conf.script === 'away') { await route.abort('internetdisconnected'); return true; }
    if (url.pathname === '/iframe_api') { t.tube.waits = !!here; await here; t.tube.waits = false; await route.fulfill({contentType: 'text/javascript', body: `(${youtube})(${JSON.stringify(conf)});`}); return true; }
    if (/ytimg/.test(url.hostname)) { await route.fulfill({contentType: 'image/gif', body: Uint8Array.from(atob(DOT), c => c.charCodeAt(0))}); return true; }
    await route.fulfill({contentType: 'text/html', body: '<!DOCTYPE html><title>a video</title><body style="background:#000">'});
    return true;
  };
}

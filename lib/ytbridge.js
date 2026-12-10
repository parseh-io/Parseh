// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — a player with YT.Player's shape, behind which the video plays somewhere else (a0.8.3).

   The video door (youtube/lib/player.js), ParsehPlayer, lib/narrctl.js and lib/appmedia.js talk to a YouTube
   player through YT.Player's methods and events.  When the video plays elsewhere -- in a YouTube tab beside
   Parseh, linked by the Parseh link extension (youtube/lib/ytlink.js) -- they talk to this instead, and do
   not know the difference.  This file is only the generic part: the method list, the state kept from the
   reports, and the events.  Where the commands go and where the reports come from is the caller's.

     var ctl = ParsehYTBridge.create({send: fn(cmd), events: {onReady, onStateChange, onPlaybackRateChange,
                                      onError}, rates: [..] | null, iframe: () => Element|null})
       send(cmd)          cmd = {cmd: 'play'|'pause'|'seek'|'rate'|'mute'|'unmute'|'volume', t|r|v, seq}:
                          `seq` counts the commands, 1, 2, 3 ...
       ctl.handle         the YT.Player-shaped object (below)
       ctl.push(snap)     a report: {t, d, state (YT's number), rate, muted?, volume?, rates?, ack?}; any
                          field left out keeps its last value; `ack` is the seq of the last command the far
                          side has carried out
       ctl.ready()        onReady, once (and always after the constructor has returned)
       ctl.error(code)    onError({data: code})
       ctl.forget()       drop what is held from local commands (a new far side, which never saw them)
       ctl.destroy()      no more commands, no more events
     ParsehYTBridge.Player(start)
       a constructor with YT.Player's signature -- new P(elementOrId, {videoId, playerVars, events}) --
       which makes `ctl` from the options' events and calls start(ctl, element, options) to wire it.
     ParsehYTBridge.METHODS, .STATES, .YT_RATES

   THE HANDLE: playVideo pauseVideo seekTo(t) getCurrentTime getDuration getPlayerState getPlaybackRate
   setPlaybackRate(r) getAvailablePlaybackRates isMuted mute unMute getVolume setVolume(v) getIframe destroy
   addEventListener(name, fn) removeEventListener(name, fn).

   GETTERS ARE SYNCHRONOUS: they answer from the last report.  A local command is held until a report says
   the far side has done it (its `ack` reaches the command's seq), or until a report comes more than 1.5 s
   after it (a far side that never acknowledges): after seekTo(t), getCurrentTime() is t; after
   pauseVideo(), getPlayerState() is 2; after setPlaybackRate(r), getPlaybackRate() is r.  A play is not
   held -- the far side may refuse it -- and is seen when the report says so. */
(function () {
  'use strict';
  if (window.ParsehYTBridge) return;

  var METHODS = ['playVideo', 'pauseVideo', 'seekTo', 'getCurrentTime', 'getDuration', 'getPlayerState',
                 'getPlaybackRate', 'setPlaybackRate', 'getAvailablePlaybackRates', 'isMuted', 'mute', 'unMute',
                 'getVolume', 'setVolume', 'getIframe', 'destroy', 'addEventListener', 'removeEventListener'];
  var STATES = {unstarted: -1, ended: 0, playing: 1, paused: 2, buffering: 3, cued: 5};
  // the speeds YouTube's own player offers
  var YT_RATES = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2];
  var HOLD_MS = 1500;

  function finite(x) { return typeof x === 'number' && isFinite(x); }

  function create(o) {
    o = o || {};
    var events = o.events || {};
    var snap = {t: 0, d: 0, state: -1, rate: 1, muted: false, volume: 100, rates: o.rates || YT_RATES};
    var held = {};                // field -> {v, seq, at}
    var seq = 0, dead = false, isReady = false, listeners = {};

    function fire(name, data) {
      if (dead) return;
      var e = {target: handle, data: data};
      var f = events['on' + name];
      if (typeof f === 'function') { try { f(e); } catch (x) { if (window.console) console.error(x); } }
      (listeners['on' + name] || []).slice().forEach(function (g) { try { g(e); } catch (x) {} });
    }
    function command(c, field, v) {
      if (dead) return;
      c.seq = ++seq;
      if (field) held[field] = {v: v, seq: c.seq, at: Date.now()};
      try { o.send(c); } catch (x) {}
    }
    function get(field) { return held[field] ? held[field].v : snap[field]; }

    var handle = {
      playVideo: function () { command({cmd: 'play'}); },
      pauseVideo: function () { command({cmd: 'pause'}, 'state', STATES.paused); },
      seekTo: function (t) {
        t = +t;
        if (!finite(t)) return;
        t = Math.max(0, t);
        command({cmd: 'seek', t: t}, 't', t);
      },
      getCurrentTime: function () { return get('t'); },
      getDuration: function () { return snap.d; },
      getPlayerState: function () { return get('state'); },
      getPlaybackRate: function () { return get('rate'); },
      setPlaybackRate: function (r) {
        r = +r;
        if (!finite(r) || r <= 0) return;
        command({cmd: 'rate', r: r}, 'rate', r);
      },
      getAvailablePlaybackRates: function () { return snap.rates ? snap.rates.slice() : null; },
      isMuted: function () { return get('muted'); },
      mute: function () { command({cmd: 'mute'}, 'muted', true); },
      unMute: function () { command({cmd: 'unmute'}, 'muted', false); },
      getVolume: function () { return get('volume'); },
      setVolume: function (v) {
        v = +v;
        if (!finite(v)) return;
        v = Math.max(0, Math.min(100, v));
        command({cmd: 'volume', v: v}, 'volume', v);
      },
      getIframe: function () { return typeof o.iframe === 'function' ? o.iframe() : null; },
      destroy: function () { ctl.destroy(); },
      addEventListener: function (name, fn) {
        if (typeof fn !== 'function') return;
        (listeners[name] = listeners[name] || []).push(fn);
      },
      removeEventListener: function (name, fn) {
        var l = listeners[name] || [], k = l.indexOf(fn);
        if (k >= 0) l.splice(k, 1);
      }
    };

    var ctl = {
      handle: handle,
      push: function (s) {
        if (dead || !s) return;
        var now = Date.now(), ack = finite(s.ack) ? s.ack : null;
        Object.keys(held).forEach(function (k) {
          var h = held[k];
          if (ack === null || ack >= h.seq || now - h.at > HOLD_MS) delete held[k];
        });
        var was = {state: snap.state, rate: snap.rate};
        if (finite(s.t)) snap.t = Math.max(0, s.t);
        if (finite(s.d)) snap.d = Math.max(0, s.d);
        if (finite(s.state)) snap.state = s.state;
        if (finite(s.rate) && s.rate > 0) snap.rate = s.rate;
        if (typeof s.muted === 'boolean') snap.muted = s.muted;
        if (finite(s.volume)) snap.volume = s.volume;
        if (Array.isArray(s.rates)) snap.rates = s.rates.filter(finite);
        if (snap.state !== was.state) fire('StateChange', snap.state);
        if (snap.rate !== was.rate) fire('PlaybackRateChange', snap.rate);
      },
      ready: function () {
        if (isReady || dead) return;
        isReady = true;
        setTimeout(function () { fire('Ready'); }, 0);
      },
      error: function (code) { setTimeout(function () { fire('Error', code); }, 0); },
      forget: function () { held = {}; },
      seq: function () { return seq; },
      snapshot: function () {
        return {t: snap.t, d: snap.d, state: snap.state, rate: snap.rate, muted: snap.muted, volume: snap.volume};
      },
      destroy: function () { dead = true; held = {}; listeners = {}; }
    };
    return ctl;
  }

  function Player(start) {
    return function BridgePlayer(el, opts) {
      opts = opts || {};
      var node = typeof el === 'string' ? document.getElementById(el) : el;
      var wire = {send: function () {}};
      var ctl = create({
        events: opts.events || {},
        rates: opts.rates,
        send: function (c) { wire.send(c); },
        iframe: function () { return null; }
      });
      ctl.wire = wire;
      start(ctl, node, opts);
      return ctl.handle;
    };
  }

  window.ParsehYTBridge = {create: create, Player: Player, METHODS: METHODS, STATES: STATES, YT_RATES: YT_RATES};
})();

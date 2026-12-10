// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- on a YouTube page (https://www.youtube.com/*, the top frame only).

   IT ONLY READS AND OBEYS.  It reads the page's video element from the extension's side -- its time, its
   length, whether it plays, waits or has ended, its speed -- the video's id from the address, and whether
   YouTube says an ad is playing (the player's own `ad-showing` / `ad-interrupting` mark).  It reports on
   every change and about ten times a second while the video plays.  It obeys the four commands of
   common.js, and only when they come through the extension from a Parseh tab linked to this one.

   IT NEVER: adds, hides, moves or restyles anything on the page; runs code in the page's own scripts; plays
   anything by itself; touches an ad -- while one plays it reports "ad" and ignores every command, so it
   cannot skip, mute, speed up or seek past one.  It sends nothing anywhere but to the extension.

   YouTube changes videos without loading a new page, so the address is read again at every report and a
   new id is reported as soon as it appears. */
(function () {
  'use strict';
  if (window.top !== window) return;
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var C = globalThis.ParsehLinkCommon;
  if (!C || !C.isYouTube(location.href)) return;

  var port = null, ack = 0, lastKey = '', lastSent = 0, watched = null, timer = 0;
  var EVENTS = ['play', 'playing', 'pause', 'seeked', 'seeking', 'ratechange', 'waiting', 'ended',
                'loadedmetadata', 'durationchange', 'emptied'];

  function video() {
    return document.querySelector('#movie_player video') || document.querySelector('video.html5-main-video');
  }
  function adPlaying() {
    var p = document.getElementById('movie_player');
    return !!(p && p.classList && (p.classList.contains('ad-showing') || p.classList.contains('ad-interrupting')));
  }
  function snapshot() {
    var v = video(), ad = adPlaying();
    var s = {video: C.watchId(location.href), ad: ad, ack: ack, st: 'unstarted', t: null, d: null, rate: null};
    if (!v) return s;
    s.st = v.ended ? 'ended'
      : v.paused ? (v.readyState === 0 && !v.currentTime ? 'unstarted' : 'paused')
      : (v.seeking || v.readyState < 3) ? 'buffering' : 'playing';
    if (!ad) {
      s.t = +v.currentTime || 0;
      s.d = isFinite(v.duration) ? +v.duration : 0;
      s.rate = +v.playbackRate || 1;
    }
    return s;
  }
  function send(force) {
    if (!port) return;
    var s = snapshot();
    // the time is in the key only while it runs: a paused video is reported when something changes, and
    // once in a while all the same so the background is not left thinking the tab is gone
    var key = [s.video, s.st, s.ad, s.rate, s.d, s.ack, s.st === 'playing' ? '' : s.t].join('|');
    var now = Date.now();
    if (!force && key === lastKey && s.st !== 'playing' && now - lastSent < 10000) return;
    lastKey = key;
    lastSent = now;
    try { port.postMessage({kind: 'state', s: s}); } catch (e) {}
  }
  function watch() {
    var v = video();
    if (v === watched) return;
    if (watched) EVENTS.forEach(function (n) { watched.removeEventListener(n, onEvent); });
    watched = v;
    if (v) EVENTS.forEach(function (n) { v.addEventListener(n, onEvent); });
  }
  function onEvent() { send(false); }
  function loop() {
    watch();
    send(false);
    var v = video();
    clearTimeout(timer);
    timer = setTimeout(loop, v && !v.paused ? 100 : 400);
  }

  function obey(c) {
    ack = Math.max(ack, c.seq || 0);
    var v = video();
    // AN AD IS YOUTUBE'S: nothing is done to the player while one plays
    if (!v || adPlaying()) { send(true); return; }
    if (c.cmd === 'play') {
      // a play asked while a jump is still under way waits for it: started at once, YouTube's player goes
      // back to where it stood before the jump (seen on youtube.com, 2026-12-10)
      if (v.seeking) {
        v.addEventListener('seeked', function once() { v.removeEventListener('seeked', once); play(v); });
      } else play(v);
    } else if (c.cmd === 'pause') {
      v.pause();
    } else if (c.cmd === 'seek') {
      var d = isFinite(v.duration) && v.duration > 0 ? v.duration : Infinity;
      v.currentTime = Math.min(c.t, d);
    } else if (c.cmd === 'rate') {
      v.playbackRate = c.r;
    }
    send(true);
  }
  function play(v) {
    if (adPlaying()) return;
    var p;
    try { p = v.play(); } catch (e) { refused(); }
    if (p && typeof p.then === 'function') p.then(null, function () { refused(); });
  }
  // the browser would not start the video: it wants a press on YouTube's own page first
  function refused() {
    try { port.postMessage({kind: 'refused', cmd: 'play'}); } catch (e) {}
  }

  function connect() {
    try { port = api.runtime.connect({name: 'youtube'}); } catch (e) { port = null; return; }
    lastKey = '';
    port.onMessage.addListener(function (m) {
      if (m && m.kind === 'poll') { send(false); return; }
      if (!m || m.kind !== 'cmd') return;
      var c = C.command(m.c);
      if (c) obey(c);
    });
    port.onDisconnect.addListener(function () {
      port = null;
      // the background was put to sleep: connect again, and say where things stand
      setTimeout(function () { connect(); send(true); }, 200);
    });
    send(true);
  }
  connect();
  loop();
})();

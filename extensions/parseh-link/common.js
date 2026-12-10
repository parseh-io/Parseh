// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- what the three scripts share: the protocol's version, the fixed list of commands and the
   checks every message passes before anything acts on it.  Loaded first, in the background and in both
   content scripts (manifest.json); it defines one global, ParsehLinkCommon, and touches nothing.

   THE COMMANDS ARE FOUR, and nothing else is ever carried or obeyed:
     {cmd: 'play'}  {cmd: 'pause'}  {cmd: 'seek', t: seconds >= 0}  {cmd: 'rate', r: 0.0625 .. 16}
   each with an optional `seq` (a whole number the page counts its commands with, which the YouTube tab
   echoes back as `ack` so the page knows when a report already reflects a command). */
(function () {
  'use strict';
  var root = globalThis;
  if (root.ParsehLinkCommon) return;

  var PROTOCOL = 1;
  var LOOPBACK = ['localhost', '127.0.0.1', '[::1]'];
  var VIDEO_ID = /^[A-Za-z0-9_-]{11}$/;
  var STATES = ['unstarted', 'playing', 'paused', 'buffering', 'ended'];

  function num(x, lo, hi) {
    return typeof x === 'number' && isFinite(x) && x >= lo && x <= hi;
  }
  function seqOf(m) {
    var s = m && m.seq;
    return (typeof s === 'number' && isFinite(s) && s >= 0 && Math.floor(s) === s) ? s : 0;
  }
  // a command as it may travel on: a fresh object of the four shapes, or null
  function command(m) {
    if (!m || typeof m !== 'object') return null;
    var c = m.cmd, s = seqOf(m);
    if (c === 'play' || c === 'pause') return {cmd: c, seq: s};
    if (c === 'seek' && num(m.t, 0, 1e7)) return {cmd: 'seek', t: m.t, seq: s};
    if (c === 'rate' && num(m.r, 0.0625, 16)) return {cmd: 'rate', r: m.r, seq: s};
    return null;
  }
  function videoId(v) { return typeof v === 'string' && VIDEO_ID.test(v) ? v : null; }
  // what the YouTube tab reports, rebuilt field by field: nothing else passes
  function report(m) {
    if (!m || typeof m !== 'object') return null;
    var ad = m.ad === true;
    return {
      video: videoId(m.video),
      st: STATES.indexOf(m.st) >= 0 ? m.st : 'unstarted',
      ad: ad,
      // during an ad the times and the speed are the ad's, and are not the video's
      t: !ad && num(m.t, 0, 1e7) ? m.t : null,
      d: !ad && num(m.d, 0, 1e7) ? m.d : null,
      rate: !ad && num(m.rate, 0.0625, 16) ? m.rate : null,
      ack: seqOf({seq: m.ack})
    };
  }
  function hostOf(url) {
    try { return new URL(url); } catch (e) { return null; }
  }
  // Parseh's pages: http or https on a loopback name, any port
  function isLoopback(url) {
    var u = hostOf(url);
    return !!u && (u.protocol === 'http:' || u.protocol === 'https:') && LOOPBACK.indexOf(u.hostname) >= 0;
  }
  function isYouTube(url) {
    var u = hostOf(url);
    return !!u && u.protocol === 'https:' && u.hostname === 'www.youtube.com';
  }
  // the id of the video a YouTube address shows, or null (only a watch page counts)
  function watchId(url) {
    var u = hostOf(url);
    if (!u || u.pathname !== '/watch') return null;
    return videoId(u.searchParams.get('v'));
  }

  root.ParsehLinkCommon = {
    PROTOCOL: PROTOCOL, LOOPBACK: LOOPBACK,
    command: command, report: report, videoId: videoId,
    isLoopback: isLoopback, isYouTube: isYouTube, watchId: watchId
  };
})();

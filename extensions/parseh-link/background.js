// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- the background: the wire between a Parseh tab and a YouTube tab.

   Each side opens a port (runtime.connect) from its content script: 'parseh' from a Parseh page on a
   loopback address, 'youtube' from a YouTube page.  A port is accepted only from the top frame of a page of
   its own kind (the sender's address is checked here again, whatever the manifest says).  Nothing is kept
   anywhere but in these two maps, and nothing leaves the browser: no request, no storage, no analytics.

   PAIRING.  A Parseh tab says which video it wants; it is linked to ONE YouTube tab whose page plays that
   video and which no other Parseh tab holds -- the tab that Parseh tab opened first (Firefox tells which
   tab opened which: tab.openerTabId), otherwise the newest.  The link ends when either tab goes (its port
   disconnects: the tab was closed, reloaded or left) or when the YouTube tab moves to another video; the
   Parseh tab is told why, and is linked again as soon as a tab with its video is there.

   If the browser suspends this script while nothing happens, the ports drop and both content scripts
   connect again at once: every state here is rebuilt from what they say when they do. */
(function () {
  'use strict';
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var C = globalThis.ParsehLinkCommon;
  var YT_ORIGINS = ['https://www.youtube.com/*'];
  var ALL_ORIGINS = YT_ORIGINS.concat(['*://localhost/*', '*://127.0.0.1/*', '*://[::1]/*']);

  var P = new Map();      // Parseh tab id -> {port, video, yt}
  var Y = new Map();      // YouTube tab id -> {port, video, opener, since, parseh, last}
  var clock = 0;

  function post(port, m) {
    try { port.postMessage(m); } catch (e) {}
  }
  function unlink(pid, why) {
    var p = P.get(pid);
    if (!p || p.yt == null) return;
    var y = Y.get(p.yt);
    if (y && y.parseh === pid) y.parseh = null;
    p.yt = null;
    if (why) post(p.port, {kind: 'lost', why: why});
  }
  function pair() {
    P.forEach(function (p, pid) {
      if (p.yt != null || !p.video) return;
      var best = null;
      Y.forEach(function (y, yid) {
        if (y.parseh != null || y.video !== p.video) return;
        var mine = y.opener === pid, bestMine = best && best.y.opener === pid;
        if (!best || (mine && !bestMine) || (mine === bestMine && y.since > best.y.since)) best = {id: yid, y: y};
      });
      if (!best) return;
      p.yt = best.id;
      best.y.parseh = pid;
      post(p.port, {kind: 'linked', opened: best.y.opener === pid});
      if (best.y.last) post(p.port, {kind: 'state', s: best.y.last});
    });
  }

  function fromParseh(port, pid) {
    var p = {port: port, video: null, yt: null};
    P.set(pid, p);
    port.onMessage.addListener(function (m) {
      if (!m || typeof m !== 'object') return;
      if (m.kind === 'want') {
        var v = C.videoId(m.video);
        if (v !== p.video) { unlink(pid, null); p.video = v; }
        pair();
        if (p.yt == null) post(port, {kind: 'waiting'});
        return;
      }
      if (m.kind === 'cmd') {
        var c = C.command(m.c);
        var y = p.yt != null ? Y.get(p.yt) : null;
        if (c && y) post(y.port, {kind: 'cmd', c: c});
        return;
      }
      // 'ping' and anything else: nothing to do (a ping only keeps this script awake)
    });
    port.onDisconnect.addListener(function () {
      unlink(pid, null);
      if (P.get(pid) === p) P.delete(pid);
    });
  }

  /* THE PACE.  A YouTube tab beside Parseh in another window is visible, but one left as a background tab of
     the same window has its timers slowed to once a second by Firefox -- and Parseh's line would follow a
     second behind.  So while a linked tab plays, this asks it for a report ten times a second: a message
     on its port is not slowed. */
  var pacer = 0;
  function pace() {
    var any = false;
    Y.forEach(function (y) {
      if (y.parseh != null && y.last && y.last.st === 'playing') { any = true; post(y.port, {kind: 'poll'}); }
    });
    if (!any) { clearInterval(pacer); pacer = 0; }
  }
  function paceOn() { if (!pacer) pacer = setInterval(pace, 100); }

  function fromYouTube(port, tab) {
    var yid = tab.id;
    var y = {port: port, video: null, opener: typeof tab.openerTabId === 'number' ? tab.openerTabId : null,
             since: ++clock, parseh: null, last: null};
    Y.set(yid, y);
    port.onMessage.addListener(function (m) {
      if (!m || typeof m !== 'object') return;
      if (m.kind === 'state') {
        var s = C.report(m.s);
        if (!s) return;
        if (s.video !== y.video) {
          var had = y.parseh;
          y.video = s.video;
          y.last = s;
          if (had != null) unlink(had, 'moved');
          pair();
          return;
        }
        y.last = s;
        if (s.st === 'playing' && y.parseh != null) paceOn();
        if (y.parseh != null) {
          var p = P.get(y.parseh);
          if (p) post(p.port, {kind: 'state', s: s});
        }
        return;
      }
      if (m.kind === 'refused' && (m.cmd === 'play') && y.parseh != null) {
        var q = P.get(y.parseh);
        if (q) post(q.port, {kind: 'refused', cmd: 'play'});
      }
    });
    port.onDisconnect.addListener(function () {
      if (Y.get(yid) !== y) return;
      if (y.parseh != null) unlink(y.parseh, 'closed');
      Y.delete(yid);
      pair();
    });
  }

  api.runtime.onConnect.addListener(function (port) {
    var s = port.sender || {};
    var tab = s.tab;
    if (!tab || typeof tab.id !== 'number' || s.frameId !== 0 || s.id !== api.runtime.id) {
      try { port.disconnect(); } catch (e) {}
      return;
    }
    if (port.name === 'parseh' && C.isLoopback(s.url)) return fromParseh(port, tab.id);
    if (port.name === 'youtube' && C.isYouTube(s.url)) return fromYouTube(port, tab);
    try { port.disconnect(); } catch (e) {}
  });

  /* SITE ACCESS.  In Manifest V3 the sites an extension may read are the person's to grant and to take
     back (Firefox grants the ones asked for at install, and its add-ons page can withdraw them).  The
     extension never goes on without saying so: a Parseh page asks here, its hello carries the answer, and
     the door says what is missing; and where YouTube's access is gone at install or at the browser's
     start, the extension's own page opens with the button that asks for it again. */
  function access(origins) {
    return api.permissions.contains({origins: origins || YT_ORIGINS}).catch(function () { return false; });
  }
  api.runtime.onMessage.addListener(function (m, sender) {
    if (!m || m.kind !== 'access' || !sender || !C.isLoopback(sender.url)) return undefined;
    return access().then(function (ok) { return {access: !!ok}; });
  });
  function checkAccess() {
    access(ALL_ORIGINS).then(function (ok) {
      if (!ok) api.runtime.openOptionsPage().catch(function () {});
    });
  }
  api.runtime.onInstalled.addListener(checkAccess);
  api.runtime.onStartup.addListener(checkAccess);
})();

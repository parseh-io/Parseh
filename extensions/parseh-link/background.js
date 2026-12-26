// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- the background: the wire between a Parseh tab and a YouTube tab, and (a0.8.7) between a
   Parseh tab and a dictionary page that its Dictionary door opened.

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
   connect again at once: every state here is rebuilt from what they say when they do.

   A DICTIONARY PAGE (sites.js) is opened here and nowhere else: on a Parseh tab's `lookup`, which its
   content script passes on only on the person's own press, this builds the one address from the table's row
   and the word, opens it in a new tab next to the Parseh tab, and keeps that tab's id.  Only a tab kept
   here is ever read, and only on the page asked; it is read once, what it gives goes to that Parseh tab
   and to nothing else, and the tab is forgotten.  A newer press forgets the older tab ('replaced'); a
   closed tab is said ('closed').  The site is asked nothing by this script: the tab loads its page as any
   tab does, with the person's own browser, and its cookies are never read here (no `cookies` permission,
   none asked). */
(function () {
  'use strict';
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var C = globalThis.ParsehLinkCommon;
  var S = globalThis.ParsehLinkSites;
  var YT_ORIGINS = ['https://www.youtube.com/*'];
  var ALL_ORIGINS = YT_ORIGINS.concat(['*://localhost/*', '*://127.0.0.1/*', '*://[::1]/*']);

  var P = new Map();      // Parseh tab id -> {port, video, yt}
  var Y = new Map();      // YouTube tab id -> {port, video, opener, since, parseh, last}
  var D = new Map();      // dictionary tab id -> {pid, id, site, word, url, port}: tabs opened here, unread
  var L = new Map();      // Parseh tab id -> the dictionary tab id of its one lookup under way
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
      if (m.kind === 'lookup') { lookup(pid, p, m); return; }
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
      if (P.get(pid) === p) { P.delete(pid); forget(pid, null); }
    });
  }

  /* ---- the dictionary tab ---- */
  function toParseh(pid, m) {
    var p = P.get(pid);
    if (p) post(p.port, m);
  }
  // the lookup of this Parseh tab, if one is under way, forgotten: its tab is never read
  function forget(pid, why) {
    var tid = L.get(pid);
    if (tid == null) return;
    L.delete(pid);
    var d = D.get(tid);
    if (!d) return;
    D.delete(tid);
    if (d.port) { post(d.port, {kind: 'stop'}); try { d.port.disconnect(); } catch (e) {} }
    if (why) toParseh(pid, {kind: 'dict-lost', id: d.id, why: why});
  }
  function lookup(pid, p, m) {
    var id = S.validId(m.id);
    if (!id) return;
    var row = S.site(m.site);
    if (!row) { post(p.port, {kind: 'dict-refused', id: id, why: 'site'}); return; }
    var url = S.address(row.key, m.word);
    if (!url) { post(p.port, {kind: 'dict-refused', id: id, why: 'word'}); return; }
    access([row.match]).then(function (ok) {
      if (P.get(pid) !== p) return;
      if (!ok) { post(p.port, {kind: 'dict-refused', id: id, why: 'access'}); return; }
      forget(pid, 'replaced');
      return api.tabs.create({url: url, openerTabId: pid, active: true}).then(function (tab) {
        D.set(tab.id, {pid: pid, id: id, site: row.key, word: S.word(m.word), url: url, port: null});
        L.set(pid, tab.id);
        post(p.port, {kind: 'dict-opened', id: id, url: url});
      }, function () { post(p.port, {kind: 'dict-refused', id: id, why: 'open'}); });
    });
  }
  function fromDict(port, tab, url) {
    var d = D.get(tab.id);
    // a tab this script did not open for the door, or opened for another site: never read
    if (!d || S.siteOf(url) !== d.site) { try { port.disconnect(); } catch (e) {} return; }
    // another page of the site in that tab (a browser check on its own address, a link the person
    // followed): not read; the tab may still come back to the page asked
    if (!S.sameAsked(url, d.url)) {
      toParseh(d.pid, {kind: 'dict-waiting', id: d.id, why: 'check'});
      try { port.disconnect(); } catch (e) {}
      return;
    }
    if (d.port) { try { d.port.disconnect(); } catch (e) {} }
    d.port = port;
    port.onMessage.addListener(function (m) {
      if (!m || typeof m !== 'object' || D.get(tab.id) !== d) return;
      if (m.kind === 'waiting') { toParseh(d.pid, {kind: 'dict-waiting', id: d.id, why: 'check'}); return; }
      if (m.kind !== 'captured') return;
      var cap = S.answer(d.site, d.word, S.sameAsked(m.url, d.url) ? String(m.url) : d.url, m.state, m.content, m.found);
      if (!cap) return;
      // once: the tab is forgotten before anything is passed on
      D.delete(tab.id);
      if (L.get(d.pid) === tab.id) L.delete(d.pid);
      try { port.disconnect(); } catch (e) {}
      // the seam's one shape (docs/dictionary.md "Dehkhoda: the seam"), and the container's text beside it
      toParseh(d.pid, {kind: 'dict-result', id: d.id, at: new Date().toISOString(), capture: cap,
                       text: cap.state === 'entry' && typeof m.text === 'string' ? m.text.slice(0, S.MAX_CAPTURE) : ''});
    });
    port.onDisconnect.addListener(function () { if (d.port === port) d.port = null; });
    post(port, {kind: 'read', site: d.site});
  }
  api.tabs.onRemoved.addListener(function (tid) {
    var d = D.get(tid);
    if (!d) return;
    D.delete(tid);
    if (L.get(d.pid) === tid) L.delete(d.pid);
    toParseh(d.pid, {kind: 'dict-lost', id: d.id, why: 'closed'});
  });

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
    if (port.name === 'dict' && S.siteOf(s.url)) return fromDict(port, tab, s.url);
    try { port.disconnect(); } catch (e) {}
  });

  /* SITE ACCESS.  In Manifest V3 the sites an extension may read are the person's to grant and to take
     back (Firefox grants the ones asked for at install, and its add-ons page can withdraw them).  The
     extension never goes on without saying so: a Parseh page asks here, its hello carries the answer, and
     the door says what is missing; and where a site is missing at an install or an update (any of them: an
     update's new site is not granted by Firefox), or YouTube's at the browser's start, the extension's own
     page opens with the button that asks for it again. */
  function access(origins) {
    return api.permissions.contains({origins: origins || YT_ORIGINS}).catch(function () { return false; });
  }
  var DICT_ORIGINS = S.SITES.map(function (r) { return r.match; });
  api.runtime.onMessage.addListener(function (m, sender) {
    if (!m || m.kind !== 'access' || !sender || !C.isLoopback(sender.url)) return undefined;
    return Promise.all([access(), access(DICT_ORIGINS)]).then(function (ok) { return {access: !!ok[0], dict: !!ok[1]}; });
  });
  function checkAccess(origins) {
    access(origins).then(function (ok) {
      if (!ok) api.runtime.openOptionsPage().catch(function () {});
    });
  }
  // an install or an update (Firefox does not grant a site an update adds): every site, the dictionary's too;
  // a browser's start: YouTube's and Parseh's only (a dictionary site taken back on purpose is said by the door)
  api.runtime.onInstalled.addListener(function () { checkAccess(ALL_ORIGINS.concat(DICT_ORIGINS)); });
  api.runtime.onStartup.addListener(function () { checkAccess(ALL_ORIGINS); });
})();

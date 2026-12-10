// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- on Parseh's pages, at a loopback address only (localhost, 127.0.0.1, [::1], any port; the
   top frame only).

   It tells the page that it is there, and passes messages between the page and the YouTube tab the
   background links it to.  It writes nothing to the page: everything goes by window.postMessage, to and
   from the page's own origin.

   FROM THE PAGE (each {to: 'parseh-link', kind, ...}):
     ask                     -> it answers hello
     want {video}            this page follows that video: link it to a YouTube tab playing it
     cmd {c: {cmd, t|r, seq}} one of the four commands (common.js), passed on only when linked
     bye                     this page follows no video any more
   TO THE PAGE (each {from: 'parseh-link', kind, ...}):
     hello {v, version, access}   v is the protocol's version; access is false when Firefox has taken away
                                  the extension's access to YouTube's pages
     waiting                      no YouTube tab plays the video yet
     linked {opened}              linked (opened: to the tab this page opened)
     state {s}                    the YouTube tab's report (common.js report())
     lost {why}                   'closed' | 'moved': the YouTube tab went, or went to another video
     refused {cmd}                Firefox would not start the video from here */
(function () {
  'use strict';
  if (window.top !== window) return;
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var C = globalThis.ParsehLinkCommon;
  if (!C || !C.isLoopback(location.href)) return;

  var VERSION = api.runtime.getManifest().version;
  var port = null, want = null, access = null, asked = false, pinger = 0;

  function toPage(m) {
    m.from = 'parseh-link';
    window.postMessage(m, location.origin);
  }
  function hello() {
    toPage({kind: 'hello', v: C.PROTOCOL, version: VERSION, access: access !== false});
  }
  // whether YouTube's pages may still be read; the hello waits for the answer (a few milliseconds)
  function askAccess() {
    if (asked) return;
    asked = true;
    Promise.resolve(api.runtime.sendMessage({kind: 'access'})).then(function (r) {
      access = !!(r && r.access);
    }, function () { access = null; }).then(hello);
  }

  function connect() {
    if (port || !want) return;
    try { port = api.runtime.connect({name: 'parseh'}); } catch (e) { port = null; return; }
    port.onMessage.addListener(function (m) {
      if (!m || typeof m !== 'object') return;
      if (m.kind === 'state') { var s = C.report(m.s); if (s) toPage({kind: 'state', s: s}); }
      else if (m.kind === 'linked') toPage({kind: 'linked', opened: m.opened === true});
      else if (m.kind === 'waiting') toPage({kind: 'waiting'});
      else if (m.kind === 'lost') toPage({kind: 'lost', why: m.why === 'moved' ? 'moved' : 'closed'});
      else if (m.kind === 'refused') toPage({kind: 'refused', cmd: 'play'});
    });
    port.onDisconnect.addListener(function () {
      port = null;
      clearInterval(pinger);
      // the background was put to sleep: connect again and say what this page wants
      if (want) setTimeout(function () { connect(); }, 200);
    });
    port.postMessage({kind: 'want', video: want});
    clearInterval(pinger);
    pinger = setInterval(function () { try { port.postMessage({kind: 'ping'}); } catch (e) {} }, 20000);
  }

  window.addEventListener('message', function (e) {
    if (e.source !== window || e.origin !== location.origin) return;
    var d = e.data;
    if (!d || typeof d !== 'object' || d.to !== 'parseh-link') return;
    var kind = d.kind;
    if (kind === 'ask') {
      if (access === null && !asked) askAccess(); else hello();
    } else if (kind === 'want') {
      var v = C.videoId(d.video);
      if (!v) return;
      want = v;
      if (port) port.postMessage({kind: 'want', video: v}); else connect();
    } else if (kind === 'cmd') {
      var c = C.command(d.c && {cmd: d.c.cmd, t: d.c.t, r: d.c.r, seq: d.c.seq});
      if (c && port) port.postMessage({kind: 'cmd', c: c});
    } else if (kind === 'bye') {
      want = null;
      if (port) { var p = port; port = null; clearInterval(pinger); try { p.disconnect(); } catch (x) {} }
    }
  });
  askAccess();
})();

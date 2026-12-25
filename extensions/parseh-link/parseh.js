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
     lookup {site, word, id} (a0.8.7) open the word's page of a dictionary site of sites.js in a new tab and
                             read it once -- passed on ONLY while the page has the person's press (transient
                             user activation: send it inside the press's own handler)
   TO THE PAGE (each {from: 'parseh-link', kind, ...}):
     hello {v, version, access, dict}   v is the protocol's version; access is false when Firefox has taken
                                  away the extension's access to YouTube's pages; dict (a0.8.7) is
                                  {v: 1, sites: ['dehkhoda'], access}: the dictionary sites it reads, and false
                                  access when Firefox has taken that away.  A hello with no dict is an older
                                  extension.
     waiting                      no YouTube tab plays the video yet
     linked {opened}              linked (opened: to the tab this page opened)
     state {s}                    the YouTube tab's report (common.js report())
     lost {why}                   'closed' | 'moved': the YouTube tab went, or went to another video
     refused {cmd}                Firefox would not start the video from here
     dict-opened {id, url}        the word's page is open in a new tab
     dict-refused {id, why}       'press' (no press on the page), 'site', 'word', 'access', 'open'
     dict-waiting {id, why}       'check': the tab shows neither an entry nor "no entry" (the site's check)
     dict-result {id, at, capture, text}   capture: {state: 'entry' | 'absent' | 'unreadable', source,
                                  word, url, content, truncated?: {kept, of}} (sites.js answer(),
                                  docs/dictionary.md "Dehkhoda: the seam");
                                  text: the container's text, beside it (the door may ignore it)
     dict-lost {id, why}          'closed' (the tab went before a reading), 'replaced' (a newer press),
                                  'reset' (the extension started again: press again) */
(function () {
  'use strict';
  if (window.top !== window) return;
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var C = globalThis.ParsehLinkCommon;
  var S = globalThis.ParsehLinkSites;
  if (!C || !S || !C.isLoopback(location.href)) return;

  var VERSION = api.runtime.getManifest().version;
  var port = null, want = null, access = null, dictAccess = null, asked = false, pinger = 0;
  var pending = {};        // the ids of the lookups under way
  var SITE_KEYS = S.SITES.map(function (r) { return r.key; });

  function toPage(m) {
    m.from = 'parseh-link';
    window.postMessage(m, location.origin);
  }
  function hello() {
    toPage({kind: 'hello', v: C.PROTOCOL, version: VERSION, access: access !== false,
            dict: {v: 1, sites: SITE_KEYS.slice(), access: dictAccess !== false}});
  }
  // whether YouTube's pages may still be read; the hello waits for the answer (a few milliseconds)
  function askAccess() {
    if (asked) return;
    asked = true;
    Promise.resolve(api.runtime.sendMessage({kind: 'access'})).then(function (r) {
      access = !!(r && r.access);
      dictAccess = !!(r && r.dict);
    }, function () { access = null; dictAccess = null; }).then(hello);
  }

  // whether the page has the person's press right now (a click, a key): a lookup needs one
  function pressed() {
    var ua = navigator.userActivation;
    return !!(ua && ua.isActive);
  }
  function close() {
    var p = port;
    port = null;
    clearInterval(pinger);
    try { p.disconnect(); } catch (x) {}
  }
  function busy() { return !!want || Object.keys(pending).length > 0; }
  function dictMessage(m) {
    var id = S.validId(m.id);
    if (!id) return;
    if (m.kind === 'dict-opened') { toPage({kind: m.kind, id: id, url: String(m.url || '')}); return; }
    if (m.kind === 'dict-waiting') { toPage({kind: m.kind, id: id, why: 'check'}); return; }
    delete pending[id];
    if (port && !busy()) close();
    if (m.kind === 'dict-refused') toPage({kind: m.kind, id: id, why: String(m.why || '')});
    else if (m.kind === 'dict-lost') toPage({kind: m.kind, id: id, why: m.why === 'replaced' ? 'replaced' : 'closed'});
    else if (m.kind === 'dict-result')
      toPage({kind: m.kind, id: id, at: String(m.at || ''), capture: S.cleanCapture(m.capture),
              text: typeof m.text === 'string' ? m.text.slice(0, S.MAX_CAPTURE) : ''});
  }
  function connect() {
    if (port || !busy()) return;
    try { port = api.runtime.connect({name: 'parseh'}); } catch (e) { port = null; return; }
    port.onMessage.addListener(function (m) {
      if (!m || typeof m !== 'object') return;
      if (m.kind === 'state') { var s = C.report(m.s); if (s) toPage({kind: 'state', s: s}); }
      else if (m.kind === 'linked') toPage({kind: 'linked', opened: m.opened === true});
      else if (m.kind === 'waiting') toPage({kind: 'waiting'});
      else if (m.kind === 'lost') toPage({kind: 'lost', why: m.why === 'moved' ? 'moved' : 'closed'});
      else if (m.kind === 'refused') toPage({kind: 'refused', cmd: 'play'});
      else if (typeof m.kind === 'string' && m.kind.indexOf('dict-') === 0) dictMessage(m);
    });
    port.onDisconnect.addListener(function () {
      port = null;
      clearInterval(pinger);
      // the background started again and knows no lookup any more: each one under way is said lost
      Object.keys(pending).forEach(function (id) { toPage({kind: 'dict-lost', id: id, why: 'reset'}); });
      pending = {};
      // the background was put to sleep: connect again and say what this page wants
      if (want) setTimeout(function () { connect(); }, 200);
    });
    if (want) port.postMessage({kind: 'want', video: want});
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
    } else if (kind === 'lookup') {
      var id = S.validId(d.id);
      if (!id) return;
      if (!pressed()) { toPage({kind: 'dict-refused', id: id, why: 'press'}); return; }
      pending[id] = true;
      connect();
      if (port) port.postMessage({kind: 'lookup', id: id, site: String(d.site || ''), word: d.word});
      else { delete pending[id]; toPage({kind: 'dict-refused', id: id, why: 'open'}); }
    } else if (kind === 'bye') {
      want = null;
      if (port && !busy()) close();
      else if (port) port.postMessage({kind: 'want', video: null});
    }
  });
  askAccess();
})();

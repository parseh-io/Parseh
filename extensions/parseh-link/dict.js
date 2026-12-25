// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- on a dictionary site of sites.js (https://dehkhoda.ut.ac.ir/*, the top frame only), a0.8.7.

   IT READS ONE PAGE, ONCE, AND ONLY WHEN TOLD.  It asks the background whether this tab is one that Parseh's
   Dictionary door opened, on the page the door asked for.  Unless the answer is "read", it does nothing at
   all and goes: a tab of that site the person opened themselves, or any other page of it, is never read.

   Told to read, it waits until the page is an entry page or the "no entry" page (sites.js capture(): a
   browser check, or a page still loading, is neither, and the background is told the tab waits), reads it
   once -- each entry's parts and body, and the container's text: text only, no link, no markup --
   hands that to the background, and stops.  The background passes it to the Parseh tab that asked, and to
   nothing else, and forgets the tab.

   IT NEVER: presses, follows or opens anything, loads another page or another word, sends a request, reads
   or keeps the site's cookies or any pass, writes to the page or reaches into its scripts.  Getting past
   the site's browser check is the person's, in this tab, as on any visit. */
(function () {
  'use strict';
  if (window.top !== window) return;
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var S = globalThis.ParsehLinkSites;
  if (!S || !S.siteOf(location.href)) return;

  var port = null, key = null, done = false, said = false, timer = 0, watcher = null, pinger = 0;

  function post(m) { try { port.postMessage(m); } catch (e) {} }
  function stop() {
    clearInterval(timer);
    clearInterval(pinger);
    timer = pinger = 0;
    if (watcher) { watcher.disconnect(); watcher = null; }
    if (port) { var p = port; port = null; try { p.disconnect(); } catch (e) {} }
  }
  function attempt() {
    if (done || !key) return;
    var r = S.capture(document, key);
    if (r.state === 'wait') {
      if (!said) { said = true; post({kind: 'waiting'}); }
      return;
    }
    done = true;
    post({kind: 'captured', state: r.state, content: r.content, found: r.found || 0, text: r.text || '', url: location.href});
    stop();
  }
  function begin(site) {
    key = site;
    attempt();
    if (done) return;
    // the page changes under a browser check, or loads its entry late: look again on every change, and
    // twice a second all the same
    watcher = new MutationObserver(function () { attempt(); });
    watcher.observe(document, {subtree: true, childList: true, characterData: true});
    timer = setInterval(attempt, 500);
    // while the person deals with the check, keep the background awake (a message on a port does)
    pinger = setInterval(function () { post({kind: 'ping'}); }, 20000);
  }

  try { port = api.runtime.connect({name: 'dict'}); } catch (e) { port = null; return; }
  port.onMessage.addListener(function (m) {
    if (!m || typeof m !== 'object') return;
    if (m.kind === 'read' && !done && !key && S.site(m.site)) begin(m.site);
    else if (m.kind === 'stop') stop();
  });
  port.onDisconnect.addListener(function () { port = null; done = true; stop(); });
})();

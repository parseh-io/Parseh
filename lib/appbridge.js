// SPDX-License-Identifier: GPL-3.0-or-later
/* THE APP MODE'S PAGE SIDE (a0.7.1, lane 2B; docs/app.md "The bridge", docs/app-ui.md).

   Loaded on every page: lib/parseh.js loads it beside itself (as it loads keep.js), and the studio's and the
   exercises' templates, which do not load parseh.js, name it in their head.  With the app mode OFF (no
   `parseh_app` cookie, no <html data-app>) it defines its three objects and does NOTHING else: no link is
   touched, no worker is unregistered, no download is rerouted -- a0.7.0 exactly.

   window.ParsehBridge   the page's way to the app, with a fallback for every call when window.ParsehApp is
                         absent (a browser, the phone's browser on a computer, the launcher's real-phone door):
     .app()                          -> window.ParsehApp, else a same-origin parent window's (a page in a frame),
                                        or null
     .on()                           -> true in the app mode
     .pickFile(accept, multiple)     -> Promise<File[]>   ParsehApp.pickFile, else an <input type=file>
                                                          (call it from a tap: a browser wants the gesture)
     .save(name, mime, bytes)        -> Promise<{saved, how: 'app'|'download', path?}>
                                                          ParsehApp.save, else a blob: download
     .share(name, mime, bytes, text) -> Promise<{shared, how: 'app'|'web'|'download'}>
                                                          ParsehApp.share, else navigator.share, else save
     .notify(title, text, link)      -> Promise<{shown}>  ParsehApp.notify, else {shown: false}
     .saveUrl(path, name)            -> Promise<{saved, how: 'app'|'download'|'bytes', path?}>
                                                          a file of this server's, big as it may be (a backup):
                                                          ParsehApp.saveUrl -- the app reads it with the key and
                                                          writes it, so it never crosses the bridge as text --
                                                          else an app without it gets the bytes through save(),
                                                          else a browser's own download of the address
     .freeSpace()                    -> Promise<number|null>  bytes free on the device: ParsehApp.freeSpace, else
                                                          what the server finds on its own disk
                                                          (/m/settings/api/free), else null
     .scanCode()                     -> Promise<string|null>  ParsehApp.scanCode, else null
     .network()                      -> Promise<'wifi'|'metered'|'none'|null>  the network's kind (a0.7.1, 4A: "on
                                                          mobile data" in a fetch's sheet and a streamed film's chip):
                                                          ParsehApp.network, else navigator.connection's guess, else null
     .deviceId() / .version()        -> string            ParsehApp's, else ''
     .backgroundSync()               -> Promise<choice|null>  null without the app
     .setBackgroundSync(choice)      -> Promise<choice>   rejects without the app or for another choice
     .words                          the far end named (below)
     .allowed(url)                   -> whether a link to url may be drawn in the app mode
   `bytes`: a Blob, an ArrayBuffer, a typed array, or a string (UTF-8 text).

   window.ParsehPage     what the app calls on the page, and the registry the kit's sheets and flows use:
     .onBack()            -> true when the page used the back (a handler pushed took it, or it went to its parent:
                             up() below); false on the hub only: the app goes to the background
     .onResume()          the app came back from the background: fires `parseh:resume` on window
     .pushBack(fn)        -> fn; ONE-SHOT: the next back calls the newest fn, and a fn that takes it (returns
                          anything but false) is taken off -- a sheet pushes when it opens, and its fn closes it;
                          fn returning false passes the back on to the one pushed before
     .popBack(fn)         takes fn off again (a sheet closed by its own ×); no fn: the newest
     .setInsets({top, right, bottom, left})  the safe-area insets in CSS px, where the WebView does not give
                          them to env(): on <html> as --app-inset-top/right/bottom/left
     .setKeyboard(px)     the on-screen keyboard's height in CSS px (0: down), where the WebView does not resize
                          for it: --app-keyboard on <html>, `parseh:keyboard` on window ({detail: {height}})

   In the app mode only, and once the document is there:
     * a link whose target has no mobile version is not drawn (`allowed`; the guide excepted), the same rule the
       server keeps for an address typed or remembered (lib/appframe.py);
     * a service worker found is unregistered and its caches emptied (the pages are on the device already);
     * an <a download> -- a blob: one a page made, or a file of the server's -- goes through ParsehApp.save. */
(function () {
  'use strict';
  if (window.ParsehBridge) return;
  var html = document.documentElement;

  function cookie(name) {
    var m = new RegExp('(?:^|;\\s*)' + name + '=([^;]*)').exec(document.cookie || '');
    return m ? m[1] : null;
  }
  var appMark = cookie('parseh_app');
  if (appMark && /^[a-z0-9][a-z0-9_-]*$/.test(appMark) && !html.hasAttribute('data-app'))
    html.setAttribute('data-app', appMark);
  function on() { return !!html.getAttribute('data-app'); }
  // A PAGE SHOWN IN A FRAME of Parseh's own page (a0.8.7: the Dictionary door in a sheet over a text) may not have the
  // app's object injected into its own window: then the parent's, where the parent is another window of the same
  // origin -- never a page of another site, which cannot be read anyway (the try)
  function app() {
    if (window.ParsehApp) return window.ParsehApp;
    try {
      var p = window.parent;
      if (p && p !== window && p.location.origin === location.origin && p.ParsehApp) return p.ParsehApp;
    } catch (e) { /* another origin */ }
    return null;
  }

  /* ------------------------------------------------------------ the far end, named (decision 8, 2B)
     One place for the words a page shows about what is not on the device.  The partner is the paired computer
     the server names in the cookie `parseh_app_far` (lib/appframe.py: the one computer's name, "a paired
     computer" when there are several, absent when there is none).  The server's twin is lib/appframe.py. */
  var CANNOT = {
    latex: 'needs LaTeX, which this device does not have',
    build: 'a book is built with LaTeX, which this device does not have',
    pdf: 'a PDF is made with LaTeX, which this device does not have',
    whisper: 'needs speech to text (Whisper), which this device does not have',
    ffmpeg: 'needs ffmpeg, which this device does not have',
    record: 'recording a video’s sound needs a browser’s tab capture, which this device does not have'
  };
  var words = {
    partner: function () {
      var v = cookie('parseh_app_far');
      if (!v) return '';
      try { return decodeURIComponent(v); } catch (e) { return ''; }
    },
    // the partner's name, or "a paired computer"; '' when there is none
    far: function () { return words.partner(); },
    // what the device cannot do, said without promising a computer
    cannot: function (what) { return CANNOT[what] || 'is not something this device can do'; },
    // "made on <partner>" with one, what the device cannot do without
    elsewhere: function (what, verb) {
      var p = words.partner();
      return p ? (verb || 'made') + ' on ' + p : words.cannot(what);
    },
    // "Offline" in the app mode: no partner reachable -- said only where it matters (a fetch, a job, Devices)
    offline: function () {
      return words.partner() ? words.partner() + ' cannot be reached' : 'no paired computer can be reached';
    },
    tap: 'tap', hold: 'hold',
    /* A hint written for a mouse, said for a finger (decision 8): "click" -> "tap", "double-click" ->
       "double-tap", "hover" -> "hold"; a sentence about a modifier key (Shift-click) goes, since a finger has
       none.  In the app mode the titles and labels of every page pass through this (`touchTitles`): they are
       what lib/explain.js shows one tap away. */
    touch: function (s) {
      if (!s || !/click|hover|Click|Hover/.test(s)) return s;
      return String(s)
        .replace(/(^|[.;\u2014\u2013]\s*)(?:Shift|Ctrl|Alt|Cmd)-click[^.;\u2014\u2013]*[.;]?\s*/g, '$1')
        .replace(/\b([Dd])ouble-click/g, function (m, d) { return d === 'D' ? 'Double-tap' : 'double-tap'; })
        .replace(/\b([Cc])lick(ed|ing|s)?\b/g, function (m, c, end) {
          return (c === 'C' ? 'Tap' : 'tap') + ({ed: 'ped', ing: 'ping', s: 's'}[end] || '');
        })
        .replace(/\b([Hh])over(ed|ing|s)?\b/g, function (m, h, end) {
          return (h === 'H' ? 'Hold' : 'hold') + ({ed: '', ing: 'ing', s: 's'}[end] || '');
        })
        .replace(/\s*[\u2014\u2013]\s*$/, '').trim();
    }
  };
  var TOUCHED = ['title', 'aria-label'];
  function touchOne(e) {
    for (var i = 0; i < TOUCHED.length; i++) {
      var v = e.getAttribute && e.getAttribute(TOUCHED[i]);
      if (!v) continue;
      var t = words.touch(v);
      if (t === v) continue;
      if (t) e.setAttribute(TOUCHED[i], t); else e.removeAttribute(TOUCHED[i]);
    }
  }
  function touchTitles(root) {
    if (!root || root.nodeType !== 1) return;
    touchOne(root);
    var es = root.querySelectorAll('[title],[aria-label]');
    for (var i = 0; i < es.length; i++) touchOne(es[i]);
  }

  /* ------------------------------------------------------------ where a link may lead in the app mode
     The mobile pages, each as its path: lib/parseh.js's MOBILE_PAGES (a browser path whose mobile version
     exists, routed there) and the mobile pages' own paths; the guide.  NOT /m/kept/, /m/install/, /m/offline/:
     the keep layer and the install door are not in the app.  tests/test_appframe.py holds this list, the
     server's (lib/appframe.py, PAGES) and MOBILE_PAGES together. */
  var PAGES = [
    '^/(index\\.html)?$',
    '^/books/(index\\.html)?$',
    '^/m/books/$',
    '^/books/(?:[^/]+/){1,2}reader/(index\\.html)?$',
    '^/exercises/.*$',
    '^/words/.*$',
    '^/dictionary/.*$',
    '^/texts/.*$',
    '^/names/(?:book|video)/.*$',
    '^/youtube/(index\\.html)?$',
    '^/youtube/c/[^/]+/?$',
    '^/m/videos/(?:[^/]+/)?$',
    '^/youtube/v/[^/]+/(index\\.html)?$',
    '^/studio/(doc/[^/]+/?)?$',
    '^/studio/doc/[^/]+/edit$',
    '^/(?:books/[^/]+(?:/[^/]+)?|youtube/v/[^/]+)/notes/doc/[^/]+/edit$',
    '^/studio/prompt$',
    '^/m/(?:(?:books|videos|docs|decks)/add|books/add/recording)/$',
    '^/licences/$',
    '^/later/$',
    '^/m/settings/(?:[a-z-]+/)?$',
    '^/guide(/.*)?$'
  ].map(function (s) { return new RegExp(s); });
  // a file, not a page: an extension other than .html, a route of the server's own (/api/, __x)
  function isFile(path) {
    return /\.[A-Za-z0-9]{1,6}$/.test(path) && !/\.html?$/.test(path) || /\/api\/|\/__/.test(path) ||
           /^\/lib\/|^\/licences\/[^\/]+$/.test(path);
  }
  function allowed(url) {
    var u;
    try { u = new URL(url, location.href); } catch (e) { return true; }
    if (u.origin !== location.origin) return true;           // another site: not a browser layout of Parseh's
    if (!/^https?:$/.test(u.protocol)) return true;
    if (u.pathname === location.pathname && (u.hash || url.charAt(0) === '#')) return true;
    if (isFile(u.pathname)) return true;
    for (var i = 0; i < PAGES.length; i++) if (PAGES[i].test(u.pathname)) return true;
    return false;
  }
  /* A link that may not be drawn: a link alone (a button, a foot link, a card) is hidden; a link inside running
     text gives back its words, so the sentence still reads. */
  function inRunningText(a) {
    var p = a.parentNode;
    if (!p) return false;
    for (var n = p.firstChild; n; n = n.nextSibling)
      if (n !== a && n.nodeType === 3 && /\S{2}/.test(n.nodeValue)) return true;
    return false;
  }
  function judge(a) {
    if (a.hasAttribute('data-app-judged')) return;
    a.setAttribute('data-app-judged', '');
    var h = a.getAttribute('data-parseh-href') || a.getAttribute('href');
    if (!h || allowed(h)) return;
    // where a dictionary, a corpus and a model are set up: the device has that page too, under its own address (a0.8.7)
    if (/\/settings\/reading-help\/?(?:[?#]|$)/.test(h) && !a.hasAttribute('data-parseh-href')) { a.href = '/m/settings/reading/'; return; }
    if (inRunningText(a)) {
      var s = document.createElement('span');
      s.className = a.className;
      s.setAttribute('data-app-unlinked', h);
      while (a.firstChild) s.appendChild(a.firstChild);
      a.parentNode.replaceChild(s, a);
    } else {
      a.hidden = true;
      a.setAttribute('data-app-hidden', h);
      a.style.setProperty('display', 'none', 'important');
    }
  }
  function judgeAll(root) {
    if (!root || !root.querySelectorAll) return;
    if (root.matches && root.matches('a[href]')) judge(root);
    var as = root.querySelectorAll('a[href]');
    for (var i = 0; i < as.length; i++) judge(as[i]);
  }
  function watchLinks() {
    judgeAll(document);
    touchTitles(document.documentElement);
    if (!window.MutationObserver) return;
    new MutationObserver(function (ms) {
      for (var i = 0; i < ms.length; i++) {
        var m = ms[i];
        if (m.type === 'attributes') {
          if (m.attributeName === 'href') {
            if (m.target.matches && m.target.matches('a[href]')) {
              m.target.removeAttribute('data-app-judged');
              judge(m.target);
            }
          } else touchOne(m.target);
        } else for (var j = 0; j < m.addedNodes.length; j++) {
          judgeAll(m.addedNodes[j]);
          touchTitles(m.addedNodes[j]);
        }
      }
    }).observe(document.documentElement, {childList: true, subtree: true, attributes: true,
                                          attributeFilter: ['href', 'title', 'aria-label']});
  }

  /* ------------------------------------------------------------ no service worker in the app */
  function noWorker() {
    try {
      if (navigator.serviceWorker && navigator.serviceWorker.getRegistrations)
        navigator.serviceWorker.getRegistrations().then(function (rs) {
          rs.forEach(function (r) { r.unregister(); });
        }, function () {});
      if (window.caches && caches.keys)
        caches.keys().then(function (ks) { ks.forEach(function (k) { caches.delete(k); }); }, function () {});
    } catch (e) {}
  }

  /* ------------------------------------------------------------ the bridge, with its fallbacks */
  function toBlob(bytes, mime) {
    if (bytes instanceof Blob) return bytes;
    return new Blob([bytes == null ? '' : bytes], {type: mime || 'application/octet-stream'});
  }
  function download(name, blob) {
    var url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url;
    a.download = name || 'file';
    a.hidden = true;
    a.setAttribute('data-app-bridged', '');                 // not taken back into save() below
    (document.body || html).appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 30000);
  }
  function chooser(accept, multiple, opts) {
    return new Promise(function (resolve) {
      var inp = document.createElement('input'), done = false;
      inp.type = 'file';
      // `capture` (3C's Take a photo): the camera rather than the files, where the WebView offers one
      if (opts && opts.capture) inp.setAttribute('capture', String(opts.capture));
      if (accept) inp.accept = Array.isArray(accept) ? accept.join(',') : String(accept);
      inp.multiple = !!multiple;
      inp.style.cssText = 'position:fixed;left:-9999px;top:0';
      function finish(list) { if (done) return; done = true; inp.remove(); resolve(list); }
      inp.addEventListener('change', function () { finish(Array.prototype.slice.call(inp.files || [])); });
      inp.addEventListener('cancel', function () { finish([]); });
      (document.body || html).appendChild(inp);
      inp.click();
    });
  }
  var CHOICES = ['hourly-wifi', 'hourly-any', 'open-only'];
  var NOTIFY_WHY = 'Parseh shows what it does in the background — a sync with your computer, a file it fetches, ' +
                   'work a computer does for this device — in a notification with how far it has got, and tells ' +
                   'you when a job is done.';
  var bridge = {
    on: on, app: app, words: words, allowed: allowed, CHOICES: CHOICES.slice(),
    pickFile: function (accept, multiple, opts) {
      var A = app();
      // opts.capture: the camera (the app's side is the Android brief's; a third argument it may ignore)
      if (A && A.pickFile) return Promise.resolve(opts && opts.capture ? A.pickFile(accept || '', !!multiple, String(opts.capture))
                                                                     : A.pickFile(accept || '', !!multiple)).then(function (l) {
        return Array.prototype.slice.call(l || []);
      });
      return chooser(accept, multiple, opts);
    },
    save: function (name, mime, bytes) {
      var A = app();
      name = String(name || 'file');
      if (A && A.save) return Promise.resolve(A.save(name, String(mime || ''), bytes)).then(function (r) {
        r = r || {};
        return {saved: r.saved !== false, how: 'app', path: r.path};
      });
      download(name, toBlob(bytes, mime));
      return Promise.resolve({saved: true, how: 'download'});
    },
    share: function (name, mime, bytes, text) {
      var A = app();
      if (A && A.share) return Promise.resolve(A.share(String(name || 'file'), String(mime || ''), bytes,
                                                       text == null ? '' : String(text)))
        .then(function (r) { r = r || {}; return {shared: r.shared !== false, how: 'app', path: r.path}; });
      try {
        var f = new File([toBlob(bytes, mime)], String(name || 'file'), {type: mime || ''});
        if (navigator.canShare && navigator.canShare({files: [f]}))
          return navigator.share({files: [f], text: text || undefined}).then(function () {
            return {shared: true, how: 'web'};
          });
      } catch (e) {}
      return bridge.save(name, mime, bytes).then(function (r) { return {shared: false, how: r.how}; });
    },
    busy: function (work) {
      var a = app();
      if (a && a.busy) return a.busy(work);
    },
    // WHEN NOTIFICATIONS START TO MATTER (a0.7.3 P4, docs/app.md): the first pairing with a computer and the first
    // sync.  The shell asks for the permission then, with `text` as the reason.  In the app mode only; a browser
    // hears nothing.  reason: 'pairing' | 'sync'.  The sentence goes as `why` (what the shell reads, its
    // docs/webview.md) and as `text`.
    wantsNotifications: function (reason) {
      if (!on()) return;
      window.dispatchEvent(new CustomEvent('parseh:wants-notifications', {detail: {reason: reason,
        why: NOTIFY_WHY, text: NOTIFY_WHY}}));
    },
    idle: function () {
      var a = app();
      if (a && a.idle) return a.idle();
    },
    notify: function (title, text, link) {
      var A = app();
      if (A && A.notify) return Promise.resolve(A.notify(String(title || ''), String(text || ''),
                                                         link == null ? '' : String(link)));
      return Promise.resolve({shown: false});
    },
    saveUrl: function (path, name) {
      var A = app(), u;
      try { u = new URL(String(path || ''), location.href); } catch (e) { return Promise.reject(e); }
      if (u.origin !== location.origin) return Promise.reject(new Error('saveUrl takes a file of this server'));
      var rel = u.pathname + u.search;
      name = name == null ? '' : String(name);
      if (A && A.saveUrl) return Promise.resolve(A.saveUrl(rel, name)).then(function (r) {
        r = r || {};
        return {saved: r.saved !== false, how: 'app', path: r.path, name: r.name};
      });
      if (A && A.save) {
        // an app without saveUrl: the only way left is the bytes, through save()
        var res = null;
        return fetch(rel, {credentials: 'same-origin'}).then(function (r) {
          if (!r.ok) throw new Error('HTTP ' + r.status);
          res = r;
          return r.blob();
        }).then(function (b) {
          var a = document.createElement('a');
          if (name) a.setAttribute('download', name);
          return bridge.save(nameFrom(a, res, u.href), b.type || 'application/octet-stream', b);
        }).then(function (r) { return {saved: r.saved, how: 'bytes', path: r.path}; });
      }
      var a = document.createElement('a');
      a.href = rel;
      a.setAttribute('download', name);
      a.hidden = true;
      a.setAttribute('data-app-bridged', '');
      (document.body || html).appendChild(a);
      a.click();
      setTimeout(function () { a.remove(); }, 1000);
      return Promise.resolve({saved: true, how: 'download'});
    },
    freeSpace: function () {
      var A = app();
      function num(v) { v = Number(v); return isFinite(v) && v >= 0 ? v : null; }
      function server() {
        return fetch('/m/settings/api/free', {credentials: 'same-origin'}).then(function (r) {
          return r.ok ? r.json() : null;
        }).then(function (j) { return j ? num(j.free) : null; }, function () { return null; });
      }
      if (A && A.freeSpace) return Promise.resolve(A.freeSpace()).then(function (v) {
        return num(v) === null ? server() : num(v);
      }, server);
      return server();
    },
    scanCode: function () {
      var A = app();
      return A && A.scanCode ? Promise.resolve(A.scanCode()) : Promise.resolve(null);
    },
    network: function () {
      var A = app();
      function kind(v) { v = String(v || ''); return ['wifi', 'metered', 'none'].indexOf(v) >= 0 ? v : null; }
      function guess() {
        var c = navigator.connection;
        if (!c) return null;
        if (c.type === 'wifi' || c.type === 'ethernet') return 'wifi';
        if (c.type === 'cellular' || c.saveData) return 'metered';
        if (c.type === 'none') return 'none';
        return null;
      }
      if (A && A.network) return Promise.resolve(A.network()).then(function (v) { return kind(v) || guess(); }, guess);
      return Promise.resolve(guess());
    },
    deviceId: function () { var A = app(); return A && A.deviceId ? String(A.deviceId() || '') : ''; },
    version: function () { var A = app(); return A && A.version ? String(A.version() || '') : ''; },
    backgroundSync: function () {
      var A = app();
      return A && A.backgroundSync ? Promise.resolve(A.backgroundSync()) : Promise.resolve(null);
    },
    setBackgroundSync: function (choice) {
      var A = app();
      if (CHOICES.indexOf(choice) < 0)
        return Promise.reject(new Error('background sync is one of ' + CHOICES.join(', ')));
      if (!A || !A.setBackgroundSync) return Promise.reject(new Error('only the app syncs in the background'));
      return Promise.resolve(A.setBackgroundSync(choice));
    }
  };

  /* A DOWNLOAD IN THE APP goes to ParsehApp.save: a WebView has no download bar to put it in.  Any <a download>
     (a blob: a page made -- the studio's exports -- or a file of the server's -- a backup, a narration),
     whatever made it, caught in the capture phase before the WebView would act on it. */
  function nameFrom(a, res, url) {
    var n = a.getAttribute('download');
    if (n) return n;
    var cd = res && res.headers.get('Content-Disposition') || '';
    var m = /filename\*=UTF-8''([^;]+)/i.exec(cd) || /filename="?([^";]+)"?/i.exec(cd);
    if (m) { try { return decodeURIComponent(m[1]); } catch (e) { return m[1]; } }
    try { return decodeURIComponent(new URL(url).pathname.split('/').filter(Boolean).pop() || 'file'); }
    catch (e) { return 'file'; }
  }
  function onDownload(e) {
    if (!on() || !app() || !app().save) return;
    var a = e.target && e.target.closest && e.target.closest('a[download][href]');
    if (!a || a.hasAttribute('data-app-bridged')) return;
    var url = a.href;
    if (!/^(blob:|https?:)/.test(url) || (/^https?:/.test(url) && new URL(url).origin !== location.origin)) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    var res = null;
    fetch(url, {credentials: 'same-origin'}).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      res = r;
      return r.blob();
    }).then(function (b) {
      return bridge.save(nameFrom(a, res, url), b.type || 'application/octet-stream', b);
    }).catch(function (err) {
      try { console.warn('save through the app failed:', err); } catch (x) {}
    });
  }

  /* BACK IS UP, NEVER HISTORY (a0.7.3, the owner's 2026-12-01: "the back button should not work like the back in a
     browser, it should always send to the previous page instead").  With nothing open on the page (no sheet, no step
     to go back to), back goes to the page's PARENT -- the one its bar's ← names (lib/appbar.js, the add flows, the
     editor), or a <meta name="parseh-up" content="/…"> where a page has no bar -- and never to whatever page came
     before in the WebView's history.  The hub has no parent: false, and the app goes to the background.  Any other
     page without either goes to the hub.  The ← is clicked rather than followed, so that what it does first (a
     flow's draft sent, the editor's leave) is done; it waits for nothing (Devkit.leave). */
  function up() {
    var bk = document.querySelector('.dk-bar [data-dk-bar-item=back]');
    if (bk) { bk.click(); return true; }
    var m = document.querySelector('meta[name="parseh-up"]');
    var to = m && m.getAttribute('content');
    if (!to && /^\/(index\.html)?$/.test(location.pathname)) return false;
    to = to || '/';
    if (window.Devkit && Devkit.leave) Devkit.leave(to); else location.href = to;
    return true;
  }

  /* ------------------------------------------------------------ ParsehPage: what the app calls */
  var backs = [], base = null;
  /* a handler that throws has NOT taken back (a0.7.5): it is left where it is, the error said -- in the console and
     through the browser's own report of an uncaught error (window.reportError: the page's 'error' event and the
     WebView's console; the pages keep no error report of their own) -- and the next one is asked, then the page's own, then up(): a broken
     handler never eats the back key. */
  function thrown(e) {
    try { console.error('a back handler threw; back goes on to the next one:', e); } catch (x) {}
    try {
      if (typeof window.reportError === 'function') window.reportError(e);
      else setTimeout(function () { throw e; }, 0);
    } catch (x) {}
  }
  /* A SHEET THAT PUSHED A HISTORY ENTRY (a0.8.7): the ⚙ sheet and its themes, the dictionary's sheet, "for later", the
     Vocabulary, a video on the whole screen.  A browser's back gesture leaves the entry, and that closes the sheet;
     the app's Back calls onBack instead, and went straight up() to the shelf with the sheet open.  One rule for them
     all, whoever they are: an entry THIS page pushed, and stands on, is stepped back.  An entry of before a reload is
     not one (its sheet is gone), nor is a sheet's that was closed by its ✕ (it steps back itself; a Back in that
     instant waits for it, so nothing is stepped twice).  `depth`: the handlers there were when it was pushed -- one
     registered since is of something opened over the sheet, and goes first. */
  var pushed = {}, going = false, asked = false;
  function key(s) { try { return s && typeof s === 'object' ? JSON.stringify(s) : ''; } catch (e) { return ''; } }
  function standing() { var k = key(history.state); return k && Object.prototype.hasOwnProperty.call(pushed, k) ? k : ''; }
  ['pushState', 'replaceState'].forEach(function (what) {
    var was = history[what];
    history[what] = function (s) {
      var over = what === 'replaceState' && standing(), r = was.apply(history, arguments), k = key(s);
      if (k && (what === 'pushState' || over)) pushed[k] = over ? pushed[over] : backs.length;
      return r;
    };
  });
  ['back', 'go'].forEach(function (what) {
    var was = history[what];
    history[what] = function (n) {
      if (standing() && (what === 'back' || n < 0)) {
        going = true;
        setTimeout(function () { going = false; asked = false; }, 1000);        // a step that never lands holds nothing
      }
      return was.apply(history, arguments);
    };
  });
  window.addEventListener('popstate', function () {
    going = false;
    // after the page's own listeners, which close what the entry was for
    if (asked) { asked = false; setTimeout(function () { page.onBack(); }, 0); }
  });
  var page = {
    onBack: function () {
      if (going) { asked = true; return true; }
      var on = standing();
      if (on && backs.length <= pushed[on]) { history.back(); return true; }
      for (var i = backs.length - 1; i >= 0; i--) {
        var fn = backs[i], took;
        try { took = fn(); } catch (e) { thrown(e); continue; }
        if (took !== false) {
          // a handler that did not take itself off is taken off now: one back, one step
          var k = backs.indexOf(fn);
          if (k >= 0) backs.splice(k, 1);
          return true;
        }
      }
      // then the page's own (a page that set ParsehPage.onBack before this loaded): asked, never taken off
      if (base) { try { if (base()) return true; } catch (e) { thrown(e); } }
      if (on) { history.back(); return true; }
      return up();
    },
    onResume: function () {
      try { window.dispatchEvent(new CustomEvent('parseh:resume')); } catch (e) {}
    },
    pushBack: function (fn) { if (typeof fn === 'function') backs.push(fn); return fn; },
    popBack: function (fn) {
      if (fn === undefined) return backs.pop() || null;
      var k = backs.lastIndexOf(fn);
      if (k >= 0) backs.splice(k, 1);
      return k >= 0 ? fn : null;
    },
    backs: function () { return backs.length; },
    setInsets: function (o) {
      o = o || {};
      ['top', 'right', 'bottom', 'left'].forEach(function (s) {
        html.style.setProperty('--app-inset-' + s, (Number(o[s]) || 0) + 'px');
      });
    },
    setKeyboard: function (px) {
      var h = Math.max(0, Number(px) || 0);
      html.style.setProperty('--app-keyboard', h + 'px');
      try { window.dispatchEvent(new CustomEvent('parseh:keyboard', {detail: {height: h}})); } catch (e) {}
    }
  };
  /* AND A PANEL THAT PUSHES NO ENTRY (a0.8.7): "gloss a stretch" of a reader, whose script is in its built page, and
     of the player.  While one is open a handler is registered for it, which presses its own close button; so it takes
     its turn with everything else open over the page, the last opened first.  A page's own dialog registers itself:
     ParsehPage.pushBack(fn) on opening, popBack(fn) on closing.
     AND THE GLOSS CLOUD of either (#cloud: a word's, a chunk's, a caption's phrase, over the whole-screen video too),
     closed as a tap beside it closes it; with a phrase being written in it, by that form's own Cancel, as Esc does.
     Under the dictionary's sheet it is hidden, and goes with the sheet. */
  function shut(el) {
    if (el.id !== 'cloud') { var x = el.querySelector('#rgclose'); if (x) x.click(); return; }
    var no = el.classList.contains('editing') && el.querySelector('.ecancel');
    if (no) no.click();
    else if (window.ParsehPlayer && ParsehPlayer.ungloss) ParsehPlayer.ungloss();
    else if (typeof window.closeCloud === 'function') window.closeCloud();
  }
  function panels() {
    if (!window.MutationObserver) return;
    ['rgbox', 'rgpanel', 'cloud'].forEach(function (id) {
      var el = document.getElementById(id), fn = null;
      if (!el) return;
      function look() {
        if (!el.hidden && !fn) fn = page.pushBack(function () {
          fn = null;
          shut(el);
          look();                                         // it would not close (it is filling): still there for the next
        });
        else if (el.hidden && fn) { page.popBack(fn); fn = null; }
      }
      new MutationObserver(look).observe(el, {attributes: true, attributeFilter: ['hidden']});
      look();
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', panels); else panels();

  // a page that set its own onResume/onBack before this loaded keeps them, called after the registry
  var before = window.ParsehPage;
  if (before) {
    if (typeof before.onBack === 'function') base = before.onBack;
    if (typeof before.onResume === 'function') window.addEventListener('parseh:resume', function () { before.onResume(); });
  }

  window.ParsehPage = page;
  window.ParsehBridge = bridge;

  /* ------------------------------------------------------------ the shelves' Add, and their columns (3A)
     docs/app-ui.md "The hub and the shelves": on a shelf -- the books, the videos, a channel, the studio's
     library, the decks -- lib/appshelf.js puts the Add door (a floating "+ Add" low at the right on a phone,
     "+ Add a book" beside the title on a tablet) and, on the books' and the videos' shelves, lays each language's
     group out as a block beside the next on a tablet; on the hub (only its look, lib/appshelf.css) the doors go
     1, 2, 2, 3 across like the shelves and the Settings door is drawn as a solid card.  Loaded here, in the app mode only, so no page has to name
     it and no page outside the app ever asks for it. */
  var SHELVES = /^\/(index\.html|m\/books\/|m\/videos\/(?:[^\/]+\/)?|studio\/|exercises\/)?$/;
  function shelfKit() {
    if (!SHELVES.test(location.pathname) || document.querySelector('script[data-appshelf]')) return;
    var l = document.createElement('link');
    l.rel = 'stylesheet';
    l.href = '/lib/appshelf.css';
    var s = document.createElement('script');
    s.src = '/lib/appshelf.js';
    s.setAttribute('data-appshelf', '');
    (document.head || html).appendChild(l);
    (document.head || html).appendChild(s);
  }

  /* ------------------------------------------------------------ what a device holds (4A)
     docs/app-ui.md "What a device holds (4A)": lib/appholds.js draws the shelves' "on <partner>" cards, the gear's
     group *On this device* (registered here, before any gear mounts, as window.ParsehGearGroups: the toolkit adds
     it after the page's own groups; it shows only once appholds.js has drawn #ah-gear), the recordings sheet, the
     streamed film's cover, Remove from this device and Settings -> What this device holds.  On every page of the
     app; it decides by the address what it draws. */
  function holdsKit() {
    if (document.querySelector('script[data-appholds]')) return;
    var gs = window.ParsehGearGroups = window.ParsehGearGroups || [];
    if (!gs.some(function (g) { return g.id === 'ondevice'; })) gs.push({
      id: 'ondevice', title: 'On this device', layouts: 'both',
      caption: function () { var g = document.getElementById('ah-gear'); return g ? g.getAttribute('data-caption') || '' : ''; },
      summary: function () { var g = document.getElementById('ah-gear'); return g ? g.getAttribute('data-summary') || '' : ''; },
      when: function () { var g = document.getElementById('ah-gear'); return !!(g && !g.hidden); },
      rows: [{id: 'ondevice', kind: 'node', el: function () { return document.getElementById('ah-gear'); }}]});
    var l = document.createElement('link');
    l.rel = 'stylesheet';
    l.href = '/lib/appholds.css';
    var s = document.createElement('script');
    s.src = '/lib/appholds.js';
    s.setAttribute('data-appholds', '');
    (document.head || html).appendChild(l);
    (document.head || html).appendChild(s);
  }

  if (on()) {
    noWorker();
    var progressScript = document.createElement('script');
    progressScript.src = '/lib/syncprogress.js';
    (document.head || html).appendChild(progressScript);
    shelfKit();
    holdsKit();
    document.addEventListener('click', onDownload, true);
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', watchLinks);
    else watchLinks();
  }
  try { document.dispatchEvent(new CustomEvent('parseh:bridge')); } catch (e) {}
})();

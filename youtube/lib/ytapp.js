// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — in the Android app, a YouTube video plays in a player of the app's own (a0.8.3).

   The app offers it as ParsehApp.player (docs/app.md).  Then the video door's YouTube player is not in this
   page at all: the app loads youtube/lib/appplayer.html in a WebView of its own, underneath this one, whose
   address is the app's ID, and lays it out under the player's box.  This page leaves the box (#yt, the same
   place, the same size, the same id) see-through, so the picture shows through it, and everything Parseh draws
   over the picture -- the line being said on the whole screen, ⛶, the dock, the gloss cloud, a sheet -- stays
   where it is.  A tap on the picture reaches YouTube's player; a tap on anything of Parseh's over it reaches
   Parseh: this page tells the app where the box is and what lies over it, whenever either changes.

   WHEN: a YouTube video (CFG.id, not a film or a sound of this machine) and an app that offers the player.
   Anywhere else (a browser, the internal launcher, an older app) this file does nothing and the door embeds
   YouTube as before.

   youtube/lib/player.js makes its player with this file's Player in place of YT.Player: a lib/ytbridge.js
   handle whose commands go to the app and whose state comes back from it, through ParsehApp.player's own
   channel and no other (no window message is listened to).  ParsehPlayer, lib/narrctl.js and lib/appmedia.js
   do not know the difference.

     ParsehYtApp.on()          the video plays in the app's own player
     ParsehYtApp.Player        YT.Player's constructor, backed by the app
     ParsehYtApp.watch(fail)   fail('fetch') when YouTube's script could not be fetched, fail('slow') when no
                               player was ready after 25 s; asked again by a second call (the door's "Try
                               again"), which loads the player page anew */
(function () {
  'use strict';
  if (window.ParsehYtApp) return;
  var html = document.documentElement;
  var ID = /^[A-Za-z0-9_-]{11}$/;
  var WAIT_MS = 25000;

  function cfg() { return window.YTFRANK || {}; }
  function host() {
    var a = window.ParsehApp, p = a && a.player;
    return p && typeof p.open === 'function' && typeof p.listen === 'function' ? p : null;
  }
  function on() {
    var c = cfg();
    return !!(host() && window.ParsehYTBridge && c.id && ID.test(String(c.id)) && !c.local && !c.media);
  }

  var H = null, ctl = null, node = null, fs = 0, failFn = null, waitTimer = null, isReady = false;

  function finite(x) { return typeof x === 'number' && isFinite(x); }

  /* ---- what comes back, from the app's channel only ---- */
  function hear(m) {
    if (!ctl || !m || typeof m !== 'object') return;
    if ((m.kind === 'ready' || m.kind === 'state') && m.snap && typeof m.snap === 'object') {
      ctl.push(m.snap);
      if (m.kind === 'ready') { isReady = true; clearTimeout(waitTimer); ctl.ready(); }
    } else if (m.kind === 'error' && finite(m.code)) {
      ctl.error(m.code);
    } else if (m.kind === 'failed' || m.kind === 'gone') {
      clearTimeout(waitTimer);
      if (!isReady && failFn) failFn(m.kind === 'failed' ? 'fetch' : 'slow');
    }
  }

  function open() {
    isReady = false;
    if (ctl) ctl.forget();
    H.open(String(cfg().id), fs).catch(function () { if (failFn) failFn('slow'); });
    last = '';
    place();
  }

  /* ---- where the box is, and what of Parseh's lies over it ---- */
  var last = '', queued = false;
  function round(r) {
    return {x: Math.round(r.left * 10) / 10, y: Math.round(r.top * 10) / 10,
            w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10};
  }
  // the box's own ancestors paint nothing over it (see-through); anything else the finger would hit is Parseh's
  function own(el) { return el === node || (el && el.contains(node)); }
  function overs(r) {
    var seen = [], out = [], vw = innerWidth, vh = innerHeight;
    var x0 = Math.max(0, r.left), y0 = Math.max(0, r.top);
    var x1 = Math.min(vw, r.right), y1 = Math.min(vh, r.bottom);
    if (x1 <= x0 || y1 <= y0) return out;
    var step = 16, xs = [], ys = [], x, y;
    for (x = x0 + 1; x < x1 - 1; x += step) xs.push(x);
    xs.push(x1 - 1);
    for (y = y0 + 1; y < y1 - 1; y += step) ys.push(y);
    ys.push(y1 - 1);
    for (var i = 0; i < ys.length; i++) {
      for (var j = 0; j < xs.length; j++) {
        var el = document.elementFromPoint(xs[j], ys[i]);
        if (!el || own(el) || seen.indexOf(el) >= 0) continue;
        seen.push(el);
        var b = el.getBoundingClientRect();
        var l = Math.max(b.left, r.left), t = Math.max(b.top, r.top);
        var rr = Math.min(b.right, r.right), bb = Math.min(b.bottom, r.bottom);
        if (rr > l && bb > t) out.push(round({left: l, top: t, width: rr - l, height: bb - t}));
        if (out.length >= 48) return out;
      }
    }
    return out;
  }
  /* NOTHING BEHIND THE BOX PAINTS IN IT.  What lies under the player's box -- the transcript scrolling under the
     pinned video, the header and the text under the whole-screen layout -- was hidden by the box's own black;
     with the box see-through it would be drawn over the picture.  So each of the page's parts that lies below
     the box (a child of <body> under #playerwrap) has the box cut out of it, kept in step as the page moves. */
  var cut = [];
  function zOf(el) { var z = parseInt(getComputedStyle(el).zIndex, 10); return isFinite(z) ? z : 0; }
  function holes(r, shown) {
    var wrap = node, body = document.body;
    while (wrap && wrap.parentElement !== body) wrap = wrap.parentElement;
    var now = [];
    if (shown && wrap) {
      var wz = zOf(wrap);
      for (var el = body.firstElementChild; el; el = el.nextElementSibling) {
        if (el === wrap || /^(SCRIPT|STYLE|LINK|TEMPLATE)$/.test(el.tagName) || zOf(el) >= wz) continue;
        var b = el.getBoundingClientRect(), x = r.left - b.left, y = r.top - b.top;
        var x2 = x + r.width, y2 = y + r.height, far = '-100000px', end = '100000px';
        var clip = 'polygon(evenodd, ' + far + ' ' + far + ', ' + end + ' ' + far + ', ' + end + ' ' + end +
          ', ' + far + ' ' + end + ', ' + far + ' ' + far + ', ' + x + 'px ' + y + 'px, ' + x2 + 'px ' + y + 'px, ' +
          x2 + 'px ' + y2 + 'px, ' + x + 'px ' + y2 + 'px, ' + x + 'px ' + y + 'px)';
        // set only when it moved: the page's own mutations are watched, and this is one
        if (el.ytaClip !== clip) { el.ytaClip = clip; el.style.clipPath = clip; }
        now.push(el);
      }
    }
    cut.forEach(function (el) { if (now.indexOf(el) < 0) { el.ytaClip = ''; el.style.clipPath = ''; } });
    cut = now;
  }
  function place() {
    queued = false;
    if (!H || !node) return;
    var r = node.getBoundingClientRect();
    var shown = !document.hidden && r.width >= 1 && r.height >= 1 && node.isConnected &&
                getComputedStyle(node).visibility !== 'hidden';
    holes(r, shown);
    var box = shown ? round(r) : {x: 0, y: 0, w: 0, h: 0};
    var over = shown ? overs(r) : [];
    var key = JSON.stringify([box, over]);
    if (key === last) return;
    last = key;
    H.place(box, over).catch(function () {});
  }
  function soon() {
    if (queued) return;
    queued = true;
    requestAnimationFrame(place);
  }
  function follow() {
    addEventListener('resize', soon);
    addEventListener('scroll', soon, {capture: true, passive: true});
    addEventListener('orientationchange', soon);
    if (window.visualViewport) visualViewport.addEventListener('resize', soon);
    document.addEventListener('visibilitychange', soon);
    document.addEventListener('transitionend', soon, true);
    document.addEventListener('animationend', soon, true);
    // a sheet, the dock, the gloss cloud, the whole-screen layout: each is a change of the page
    new MutationObserver(soon).observe(document.documentElement, {subtree: true, childList: true, attributes: true,
      attributeFilter: ['class', 'style', 'hidden', 'open', 'data-mode', 'aria-expanded']});
    if (window.ResizeObserver) new ResizeObserver(soon).observe(node);
    // and what moves without a mutation (a fade, a sticky box), looked at twice a second, said only when changed
    setInterval(place, 500);
    addEventListener('pagehide', function () { if (H) H.close().catch(function () {}); });
  }

  function start(c, el, opts) {
    ctl = c;
    node = el;
    H = host();
    var vars = (opts && opts.playerVars) || {};
    fs = vars.fs ? 1 : 0;
    html.classList.add('yta');
    c.wire.send = function (cmd) {
      H.send(cmd).catch(function () {});
    };
    var handle = c.handle, destroy = handle.destroy;
    handle.destroy = function () {
      destroy();
      if (H) H.close().catch(function () {});
    };
    H.listen(hear);
    follow();
    open();
  }

  function watch(fail) {
    failFn = fail;
    clearTimeout(waitTimer);
    // the door's "Try again": the player page loaded anew
    if (ctl && !isReady && watch.asked) open();
    watch.asked = true;
    waitTimer = setTimeout(function () { if (!isReady && failFn) failFn('slow'); }, WAIT_MS);
  }

  window.ParsehYtApp = {
    on: on,
    watch: watch,
    Player: window.ParsehYTBridge ? window.ParsehYTBridge.Player(start) : null
  };
})();

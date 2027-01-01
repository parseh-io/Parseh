// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — THE DEVICE KIT (a0.7.1, docs/app-ui.md part one, "6. The kit, as built").

   2A's rules built once, for every surface of the app mode to be built on: the form, sheets and dialogs, steps, the
   select mode, the bar above the keyboard, two panes, bars that fold, drafts kept on the server, progress for long
   work, IME composition respected, the back order.  window.Devkit is the whole of it.

   LOADED IN THE APP MODE ONLY, synchronously in the head (so the form is on <html> before the first paint):
   lib/parseh.js writes its tag (and lib/devkit.css's) when <html data-app> is set, and
   markdown/app/deckroutes.MODE_SCRIPT does the same for the studio's pages.  Nothing here runs with the mode off.

   BACK.  Through 2B's registry in lib/appbridge.js (ParsehPage.pushBack / popBack / onBack): see BACK below. */
(function () {
  'use strict';
  if (window.Devkit) return;
  var root = document.documentElement;
  var A = Array.prototype;

  // Runs in the head, before parsing the body of a reader, a player, the studio or a shelf.
  if (root.hasAttribute('data-app')) {
    var saved = /(?:^|;\s*)parseh_app_palette=(auto|dark|light|sepia):([0-9.e+-]+)/.exec(document.cookie || '');
    var theme = saved ? saved[1] : 'sepia';
    try {
      var times = JSON.parse(localStorage.getItem('parseh_at') || '{}');
      var local = localStorage.getItem('parseh_theme');
      var legacy = localStorage.getItem('yt_theme') || localStorage.getItem('bk_theme');
      if (!local && /^(dark|light)$/.test(legacy)) local = legacy;
      var at = Number(saved && saved[2]) || 0;
      if (/^(auto|dark|light|sepia)$/.test(local) && (times.parseh_theme || 0) >= at) {
        theme = local;
        if (!at && local !== (saved && saved[1]) && !times.parseh_theme) times.parseh_theme = Date.now() / 1000;
      } else times.parseh_theme = at;
      localStorage.setItem('parseh_at', JSON.stringify(times));
      localStorage.setItem('parseh_theme', theme);
    } catch (e) { /* the server's choice still paints this page */ }
    if (theme !== 'auto') root.setAttribute('data-theme', theme);
    var tint = document.createElement('meta');
    tint.name = 'theme-color';
    document.head.prepend(tint);
    var system = matchMedia('(prefers-color-scheme: dark)');
    function tintPage() {
      var palette = root.getAttribute('data-theme') || (system.matches ? 'dark' : 'light');
      tint.content = {sepia: '#ece5d4', light: '#f3eff1', dark: '#171214'}[palette];
    }
    new MutationObserver(tintPage).observe(root, {attributes: true, attributeFilter: ['data-theme']});
    system.addEventListener('change', tintPage);
    tintPage();
  }

  /* ================= THE FORM (section 2) and THE KEYBOARD (a state of its own, decision 2) ================= */
  var full = {};                 // the window's height with the keyboard down, by width
  var bridgeKb = null;           // the keyboard's height when the WebView says it (Devkit.setKeyboard)
  var state = {form: null, kb: 0, over: 0, wasUp: false};
  var EDIT_TYPES = /^(text|search|email|url|tel|password|number|date|time|datetime-local|month|week|)$/i;

  function editable(el) {
    if (!el || el.nodeType !== 1) return false;
    if (el.isContentEditable) return true;
    if (el.tagName === 'TEXTAREA') return !el.readOnly;
    if (el.tagName === 'INPUT') return EDIT_TYPES.test(el.type || '') && !el.readOnly;
    return false;
  }
  function formOf(w, h) {
    if (h < 500) return 'short';
    if (w < 600) return 'narrow';
    if (w < 960) return 'medium';
    return 'wide';
  }
  var remeasure = null;
  function measure() {
    var w = window.innerWidth, h = window.innerHeight;
    var focused = editable(document.activeElement);
    var fh = full[w];
    var kb = 0, shrink = 0, over = 0;
    if (!fh) {
      // a width not seen yet (a turn): the screen's height in this orientation, as a guess, if a field is in use
      var sw = screen.width, sh = screen.height;
      if (Math.abs(sh - w) < Math.abs(sw - w)) { var t = sw; sw = sh; sh = t; }
      fh = focused && Math.abs(sw - w) < 160 ? Math.max(h, Math.round(sh * 0.9)) : h;
    }
    if (h >= fh) fh = h;
    else if (focused && h < fh * 0.85) kb = shrink = fh - h;      // the window resized by the keyboard
    else if (!focused && state.wasUp) {                            // a field left while the keyboard goes down:
      clearTimeout(remeasure);                                     // wait for the window to grow back
      remeasure = setTimeout(function () { state.wasUp = false; measure(); }, 700);
      kb = shrink = fh - h;
    } else fh = h;                                                 // the window itself is smaller (a split screen)
    full[w] = fh;
    var vv = window.visualViewport;
    // OVER: the share of the keyboard that lies OVER the window (visualViewport shrunk, the window not).  What the
    // window already lost to it must not be taken off a sheet a second time (3C: a full sheet shrank to nothing)
    if (vv && focused && vv.height < h * 0.85) {
      over = Math.max(0, Math.round(h - vv.height - vv.offsetTop));
      kb = Math.max(kb, over);
    }
    if (bridgeKb != null) { kb = bridgeKb; over = shrink ? 0 : bridgeKb; }
    set(formOf(w, fh), kb > 40 ? Math.round(kb) : 0, kb > 40 ? over : 0);
  }
  function set(form, kb, over) {
    var was = state.form, wasKb = state.kb;
    state.form = form;
    state.kb = kb;
    state.over = kb ? (over || 0) : 0;
    if (kb) state.wasUp = true;
    if (root.getAttribute('data-form') !== form) root.setAttribute('data-form', form);
    if (kb) root.setAttribute('data-keyboard', 'up'); else root.removeAttribute('data-keyboard');
    root.style.setProperty('--dk-kb', kb + 'px');
    root.style.setProperty('--dk-kb-over', (over || 0) + 'px');
    if (was && was !== form) fire('devkit:form', {form: form, was: was});
    if (!!wasKb !== !!kb || (kb && wasKb !== kb)) fire('devkit:keyboard', {up: !!kb, height: kb});
  }
  function fire(name, detail) {
    try { document.dispatchEvent(new CustomEvent(name, {detail: detail})); } catch (e) {}
  }
  measure();                              // before the first paint: this script is in the head
  window.addEventListener('resize', measure);
  window.addEventListener('orientationchange', function () { setTimeout(measure, 60); });
  if (window.visualViewport) window.visualViewport.addEventListener('resize', measure);
  document.addEventListener('focusin', function () { setTimeout(measure, 30); });
  document.addEventListener('focusout', function () { setTimeout(measure, 30); });
  /* 2B's BRIDGE (lib/appbridge.js): where the WebView neither resizes for the keyboard nor shrinks visualViewport,
     the app says the height itself -- ParsehPage.setKeyboard(px) fires `parseh:keyboard` on window and leaves
     --app-keyboard on <html>.  The kit takes that height as the keyboard's, the whole of it lying OVER the window.
     (A bridge that ran before this file: its height read from <html>.)  The insets the bridge gives
     (--app-inset-*) are devkit.css's business: --dk-safe-* takes the larger of them and env(). */
  window.addEventListener('parseh:keyboard', function (e) {
    bridgeKb = Math.max(0, +(e && e.detail && e.detail.height) || 0);
    measure();
  });
  (function () {
    var v = root.style.getPropertyValue('--app-keyboard');
    if (v) { bridgeKb = Math.max(0, parseFloat(v) || 0); measure(); }
  })();
  // the lowest line of the window a person can see: above the keyboard, however it was learnt
  function visBottom() {
    var vv = window.visualViewport;
    var b = vv ? vv.offsetTop + vv.height : window.innerHeight;
    if (state.over) b = Math.min(b, window.innerHeight - state.over);
    return b;
  }

  /* ================= IME COMPOSITION (section 3.10): no action while a keyboard composes ================= */
  var composingNow = false;
  document.addEventListener('compositionstart', function () { composingNow = true; }, true);
  document.addEventListener('compositionend', function () {
    // the Enter that ends a composition arrives with it: let it pass before anything may act again
    setTimeout(function () { composingNow = false; }, 0);
  }, true);
  function composing(e) {
    return composingNow || !!(e && (e.isComposing || e.keyCode === 229));
  }

  /* ================= A HARDWARE KEYBOARD (section 3.3, decision 8) ================= */
  document.addEventListener('keydown', function (e) {
    if (composing(e)) return;
    if (!state.kb && e.key && e.key.length && e.key !== 'Unidentified' && e.key !== 'Process')
      root.setAttribute('data-hwkb', '');
    if (e.key === 'Escape' && own.length) {         // Escape is the back of section 3.6
      e.preventDefault();
      back();
    }
  }, true);

  /* ================= THE HARDWARE-KEYBOARD SHORTCUTS (section 3.3, decision 6) =================
     The small set decided: Escape = back (above); Ctrl+S = save; Ctrl+Enter = save and close a sheet; Space and
     the arrows in the reader and the player; Space and 1-4 in studying; / = a list's filter.  The pages keep their
     own handlers for these (the deck's /, the editor's Ctrl+S, the study page's grades, narrctl's arrows); the kit
     gives them one shared place and one guard:
       * NOTHING WHILE AN IME COMPOSES: a key that would act (Enter, Space, a digit, /, an arrow, a Ctrl or Cmd
         chord) is stopped at the window, before any page's handler, while a composition is under way;
       * a plain key never acts from inside a field (it is typing there); a Ctrl chord may (Ctrl+S saves the text
         being typed);
       * Devkit.shortcut('ctrl+s' | ['1','2'] | 'space' | 'arrowleft' | '/', fn, {field, when}) -> off(): fn(e)
         runs for the key (newest first; one returning false passes it on); `field`: a Ctrl chord also from a field;
       * data-dk-shortcut="ctrl+s" on a button or link: the key clicks it while it can be seen -- with a kit sheet
         open, only what is inside that sheet;
       * Ctrl+Enter in an open kit sheet clicks its primary action.
     A key a page's own handler already took (preventDefault) is left alone. */
  var ACTS = /^(Enter| |Spacebar|\/|[0-9]|Arrow(Left|Right|Up|Down)|PageUp|PageDown)$/;
  window.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' || !composing(e)) return;
    if (ACTS.test(e.key || '') || e.ctrlKey || e.metaKey || e.keyCode === 229 && e.code === 'Enter')
      e.stopImmediatePropagation();
  }, true);
  function keyName(e) {
    var k = e.key || '';
    if (k === ' ' || k === 'Spacebar') k = 'space';
    k = k.toLowerCase();
    return (e.ctrlKey || e.metaKey ? 'ctrl+' : '') + (e.altKey ? 'alt+' : '') + (e.shiftKey && k.length > 1 ? 'shift+' : '') + k;
  }
  function keyList(k) {
    return (Array.isArray(k) ? k : String(k).split(/\s*,\s*|\s+/)).filter(Boolean).map(function (x) {
      x = String(x).toLowerCase().replace(/\bcmd\b|\bmeta\b/g, 'ctrl');
      return x === ' ' ? 'space' : x;
    });
  }
  var shortcuts = [];
  function shortcut(keys, fn, o) {
    var r = {keys: keyList(keys), fn: fn, o: o || {}};
    shortcuts.push(r);
    return function () { var i = shortcuts.indexOf(r); if (i >= 0) shortcuts.splice(i, 1); };
  }
  function seen(n) {
    return !!(n.getClientRects().length) && getComputedStyle(n).visibility !== 'hidden' && !n.disabled &&
           !n.closest('[hidden],[inert],[aria-hidden=true]');
  }
  document.addEventListener('keydown', function (e) {
    if (e.defaultPrevented || composing(e) || e.key === 'Escape') return;
    var name = keyName(e), chord = /^(ctrl|alt)\+/.test(name);
    var t = e.target && e.target.nodeType === 1 ? e.target : document.activeElement;
    var inField = editable(t) || !!(t && t.tagName === 'SELECT');
    if (inField && !chord) return;
    var top = null;
    A.forEach.call(document.querySelectorAll('.dk-sheet[data-dkit].dk-in'), function (n) { top = n; });
    for (var i = shortcuts.length - 1; i >= 0; i--) {
      var r = shortcuts[i];
      if (r.keys.indexOf(name) < 0 || (inField && !r.o.field) || (top && !r.o.sheet)) continue;
      if (r.o.when && !r.o.when()) continue;
      if (r.fn(e) !== false) { e.preventDefault(); return; }
    }
    var marked = top ? top.querySelectorAll('[data-dk-shortcut]') : document.querySelectorAll('[data-dk-shortcut]');
    for (var j = marked.length - 1; j >= 0; j--) {
      var b = marked[j];
      if (keyList(b.getAttribute('data-dk-shortcut')).indexOf(name) < 0 || !seen(b)) continue;
      e.preventDefault();
      b.click();
      return;
    }
    if (name === 'ctrl+enter' && top) {
      var p = top.querySelector('.dk-sheet-foot .dk-primary');
      if (p && seen(p)) { e.preventDefault(); p.click(); }
    }
  });

  /* ================= BACK (section 3.6): the open sheet first, then a step, then the page =================
     Through 2B's registry (lib/appbridge.js, ParsehPage.pushBack/popBack/onBack), which the app's back button
     and the launcher's dev.back() call; Escape asks the same registry.  Each thing the kit opens is one entry:
     the handler takes its own entry off before it runs, so a sheet that closes itself leaves nothing behind. */
  var own = [];                       // what the kit pushed, newest last: {fn, reg}
  function registry() { return window.ParsehPage && ParsehPage.pushBack ? ParsehPage : null; }
  function pushBack(fn) {
    var entry = {fn: fn};
    entry.reg = function () {
      var i = own.indexOf(entry);
      if (i >= 0) own.splice(i, 1);
      return fn();
    };
    own.push(entry);
    var r = registry();
    if (r) r.pushBack(entry.reg);
    return entry;
  }
  function popBack(entry) {
    var i = own.indexOf(entry);
    if (i < 0) return;
    own.splice(i, 1);
    var r = registry();
    if (r) r.popBack(entry.reg);
  }
  // back as Android (or Escape) gives it: the newest thing closes itself
  function back() {
    if (!own.length) return false;
    var r = registry();
    if (r) return r.onBack();
    own[own.length - 1].reg();        // no bridge loaded (should not happen in the app mode): the kit's own
    return true;
  }

  /* ================= small things ================= */
  // THE KIT'S MARK (review lane A): everything the kit makes carries data-dkit, and lib/devkit.css's rules for the
  // nine class names the studio also uses (dk-sheet, dk-row, ...) ask for it, so the studio's own never take them
  function mark(n) { if (n && n.setAttribute) n.setAttribute('data-dkit', ''); return n; }
  function el(tag, cls, text) {
    var n = mark(document.createElement(tag));
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function button(label, cls, title) {
    var b = el('button', 'dk-btn' + (cls ? ' ' + cls : ''), label);
    b.type = 'button';
    if (title) { b.title = title; b.setAttribute('aria-label', title); }
    // feedback the moment a finger lands (section 3.1), before any click
    b.addEventListener('pointerdown', function () { b.classList.add('dk-pressed'); });
    ['pointerup', 'pointercancel', 'pointerleave'].forEach(function (t) {
      b.addEventListener(t, function () { b.classList.remove('dk-pressed'); });
    });
    return b;
  }
  function nodeOf(content) {
    if (content == null) return null;
    if (typeof content === 'string') { var d = el('div'); d.innerHTML = content; return d; }
    return content;
  }
  var live = null;
  function say(text) {                       // a live region: TalkBack says what a background task did
    if (!live) { live = el('div', 'dk-live'); live.setAttribute('aria-live', 'polite'); live.setAttribute('role', 'status');
                 (document.body || root).appendChild(live); }
    live.textContent = '';
    setTimeout(function () { live.textContent = text; }, 30);
  }
  // A durable foreground announcement. Leave keyboard focus, the page and its draft where they are.
  // NEVER OVER WHAT IS OPEN (a0.8.8): the cards lie above everything on the page, and lay over the Close of a dialog.
  // While they would cover a dialog, a sheet or a panel, or any button that closes something, they wait unseen and
  // come when it is closed; one that waits is not said to be seen (announce(), below), so leaving the page loses none.
  var OPENED = '[role=dialog],[role=alertdialog],[aria-modal=true],dialog[open]';
  var CLOSER = ':is(button,a,[role=button]):is([aria-label="Close" i],[aria-label^="Close " i],[title="Close" i],[title^="Close " i])';
  function railCovers(rail) {
    var a = rail.getBoundingClientRect();
    return A.some.call(document.querySelectorAll(OPENED + ',' + CLOSER), function (n) {
      if (rail.contains(n) || n.classList.contains('dk-out') || !n.getClientRects().length) return false;
      var b = n.getBoundingClientRect();
      return a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom &&
             getComputedStyle(n).visibility !== 'hidden';
    });
  }
  var railWatch = null;
  function placeRail() {
    var rail = document.querySelector('.dk-notices[data-dkit]');
    if (!rail) { if (railWatch) railWatch(); return; }
    var wait = railCovers(rail);
    if (wait === rail.hasAttribute('data-dk-wait')) return;
    rail.toggleAttribute('data-dk-wait', wait);
    railSize();
    if (!wait) news();                     // on the screen now: said to be seen
  }
  function watchRail() {
    if (railWatch) return;
    var asked = false, seen = new MutationObserver(function () {
      if (asked) return;
      asked = true;
      requestAnimationFrame(function () { asked = false; placeRail(); });
    });
    seen.observe(document.body, {subtree: true, childList: true, attributes: true,
                                 attributeFilter: ['class', 'style', 'hidden', 'open', 'role']});
    var on = ['resize', 'scroll', 'transitionend'];
    on.forEach(function (t) { window.addEventListener(t, placeRail, true); });
    var every = setInterval(placeRail, 500);   // what moves with none of these
    railWatch = function () {
      seen.disconnect(); clearInterval(every); railWatch = null;
      on.forEach(function (t) { window.removeEventListener(t, placeRail, true); });
    };
  }
  function notice(id, title, text, link) {
    var rail = document.querySelector('.dk-notices[data-dkit]');
    if (!rail) {
      rail = el('aside', 'dk-notices');
      rail.setAttribute('aria-label', 'Job results');
      rail.setAttribute('aria-live', 'polite');
      document.body.appendChild(rail);
      // its height, for a text that leaves room at its foot for the insert row (the editor's #src) to leave it for these
      if (window.ResizeObserver) new ResizeObserver(railSize).observe(rail);
    }
    var previous = Array.from(rail.children).find(function (n) { return n.dataset.job === id; });
    if (previous) return previous;
    var item = el('div', 'dk-notice');
    item.dataset.job = id;
    var result = el('a', '', title);
    var url;
    try { url = new URL(link, location.href); } catch (_) {}
    result.href = url && url.origin === location.origin ? url.href : '/m/settings/jobs/';
    result.appendChild(el('span', '', text));
    var close = button('×', '', 'Dismiss ' + title);
    close.addEventListener('click', function () { item.remove(); if (!rail.children.length) rail.remove(); railSize(); });
    item.appendChild(result);
    item.appendChild(close);
    rail.appendChild(item);
    railSize();
    placeRail();
    watchRail();
    // the line being typed stays clear of it: the focused field kept above the notices and the insert row
    var at = document.activeElement;
    if (at && editable(at)) {
      var kb = A.filter.call(document.querySelectorAll('.dk-keybar'), function (k) { return !k.hidden; })[0];
      keepInView(at, kb ? kb.offsetHeight : 0);
    }
    return item;
  }
  function jobSent(job, kind) {
    window.dispatchEvent(new CustomEvent('parseh:job-sent', {detail: {id: job.id || job, kind: job.kind || kind}}));
  }
  var FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),' +
                  'textarea:not([disabled]),[tabindex]:not([tabindex="-1"]),[contenteditable=true]';
  function visibleFocusables(box) {
    return A.filter.call(box.querySelectorAll(FOCUSABLE), function (n) { return n.offsetParent !== null || n === document.activeElement; });
  }

  /* ================= SHEETS AND DIALOGS (sections 2, 3.6, 3.13; decision 4) =================
     Devkit.sheet({title, content, actions:[{label, primary, run(sheet)}], dialog, dir, label, onClose,
                   initialFocus}) -> {el, body, foot, close(why), open, setTitle(t)}
     One call: a bottom sheet on narrow, a side sheet at the right elsewhere (full height on short), a dialog centred
     off narrow.  Back and Escape close it first; the focus goes in and comes back; TalkBack hears a dialog with a
     name.  It turns into the other kind on a turn by its CSS alone and stays open. */
  var sheetSeq = 0;
  function sheet(o) {
    o = o || {};
    var id = 'dk-sheet-' + (++sheetSeq);
    var before = document.activeElement;
    var full = o.size === 'full' && !o.dialog;
    var scrim = el('div', 'dk-scrim' + (o.dialog ? '' : full ? ' dk-for-full' : ' dk-for-sheet'));
    var box = el('div', 'dk-sheet' + (o.dialog ? ' dk-dialog' : '') + (full ? ' dk-full' : ''));
    box.id = id;
    // BELOW AN ELEMENT (3E, kit item 4): {below: el, belowForms: ['narrow', 'medium']} -- on those forms, with the
    // keyboard down, the sheet's top sits at the element's foot (the video stays in sight above it) and the scrim
    // covers only what the sheet covers; with the keyboard up, or on another form, the kit's own rules
    var belowOn = null;
    if (o.below && !o.dialog && !full) {
      var forms = o.belowForms || ['narrow', 'medium'];
      belowOn = function () {
        if (!api.open) return;
        var on = forms.indexOf(state.form) >= 0 && !state.kb && o.below.isConnected;
        var y = on ? Math.max(0, Math.round(o.below.getBoundingClientRect().bottom)) : 0;
        if (on && y > window.innerHeight - 160) on = false;     // too little room under it: the kit's own sheet
        box.classList.toggle('dk-below', on); scrim.classList.toggle('dk-below', on);
        box.style.setProperty('--dk-below', y + 'px'); scrim.style.setProperty('--dk-below', y + 'px');
      };
    }
    box.setAttribute('role', o.dialog ? 'alertdialog' : 'dialog');
    box.setAttribute('aria-modal', 'true');
    box.setAttribute('aria-labelledby', id + '-t');
    box.tabIndex = -1;
    if (o.dir) box.setAttribute('dir', o.dir);
    var grip = el('div', 'dk-grip');
    grip.setAttribute('aria-hidden', 'true');
    // a <div role=group>, never a <header>: the player's and the reader's mobile rules for `header > …` folded a
    // sheet's head to 13 px and hid its title and × (3E, kit item 1)
    var head = el('div', 'dk-sheet-head');
    head.setAttribute('role', 'group');
    var h = el('h2', '', o.title || '');
    h.id = id + '-t';
    var x = button('×', 'dk-x', o.closeLabel || 'Close');
    head.appendChild(h);
    // HEAD BUTTONS (3C, kit item 2): a switch beside the × -- the form's Preview on a phone
    var heads = (o.head || []).map(function (hb) {
      var b = button(hb.label, 'dk-headbtn' + (hb.cls ? ' ' + hb.cls : ''), hb.title || hb.label);
      if (hb.id) b.id = hb.id;
      b.addEventListener('click', function () { if (hb.run) hb.run(api, b); });
      head.appendChild(b);
      return b;
    });
    head.appendChild(x);
    var body = el('div', 'dk-sheet-body');
    var c = nodeOf(o.content);
    if (c) body.appendChild(c);
    var foot = el('footer', 'dk-sheet-foot');
    box.appendChild(grip); box.appendChild(head); box.appendChild(body); box.appendChild(foot);
    var api = {el: box, body: body, foot: foot, head: head, heads: heads, open: true,
               setTitle: function (t) { h.textContent = t; }};
    (o.actions || []).forEach(function (a) {
      var b = button(a.label, a.primary ? 'dk-primary' : '', a.title);
      b.addEventListener('click', function () { if (a.run) a.run(api); else api.close(a.label); });
      foot.appendChild(b);
      a.button = b;
    });
    document.body.appendChild(scrim);
    document.body.appendChild(box);
    var entry = pushBack(function () { finish('back'); });
    if (belowOn) {
      belowOn();
      window.addEventListener('resize', belowOn);
      document.addEventListener('devkit:form', belowOn);
      document.addEventListener('devkit:keyboard', belowOn);
      api.place = belowOn;
    }
    function finish(why) {
      if (!api.open) return;
      api.open = false;
      if (belowOn) {
        window.removeEventListener('resize', belowOn);
        document.removeEventListener('devkit:form', belowOn);
        document.removeEventListener('devkit:keyboard', belowOn);
      }
      settled();
      box.classList.remove('dk-in', 'dk-snap'); scrim.classList.remove('dk-in', 'dk-snap');
      // while it slides and fades away (220 ms) it takes no tap: the page under it has them at once (a0.7.3: a tap
      // on Next right after a sheet closed fell on the fading scrim and did nothing)
      box.classList.add('dk-out'); scrim.classList.add('dk-out');
      sideMark();                          // review lane E
      document.removeEventListener('focusin', trap, true);
      setTimeout(function () { box.remove(); scrim.remove(); }, 220);
      if (before && before.focus && document.contains(before)) try { before.focus({preventScroll: true}); } catch (e) {}
      if (o.onClose) o.onClose(why);
    }
    api.close = function (why) {
      if (!api.open) return;
      popBack(entry);
      finish(why || 'closed');
    };
    x.addEventListener('click', function () { api.close('x'); });
    scrim.addEventListener('click', function () { api.close('scrim'); });
    // the focus stays inside while the sheet is modal (on wide the page beside it stays usable)
    function trap(e) {
      if (!api.open || box.contains(e.target)) return;
      if (state.form === 'wide' && !o.dialog && !full) return;
      // only the newest sheet holds the focus (two sheets taking it from each other never end), and what opened
      // over it -- the bar above the keyboard, a page's own overlay -- keeps the focus it took (3C)
      var sheets = document.querySelectorAll('.dk-sheet[data-dkit]');
      if (sheets[sheets.length - 1] !== box) return;
      if (e.target.closest && e.target.closest('.dk-keybar, .dk-sheet[data-dkit], .latex-overlay, .pg-overlay, #modal-root, .toast')) return;
      var f = visibleFocusables(box);
      (f[0] || box).focus();
    }
    document.addEventListener('focusin', trap, true);
    // a finger pulls a bottom sheet down by its grip or its head (the × does the same: never the only way)
    var y0 = null;
    function dragStart(e) { if (full || state.form !== 'narrow' || e.target.closest('button')) return; y0 = e.clientY; }
    function dragMove(e) { if (y0 == null) return; var d = Math.max(0, e.clientY - y0); box.style.setProperty('--dk-drag', d + 'px'); }
    function dragEnd(e) {
      if (y0 == null) return;
      var d = e.clientY - y0; y0 = null; box.style.removeProperty('--dk-drag');
      if (d > 90) api.close('drag');
    }
    [grip, head].forEach(function (n) {
      n.addEventListener('pointerdown', dragStart);
      n.addEventListener('pointermove', dragMove);
      n.addEventListener('pointerup', dragEnd);
      n.addEventListener('pointercancel', dragEnd);
    });
    /* A TAP WHILE IT SLIDES IN (a0.7.5; docs/app-ui.md "A tap while a sheet slides in"): measured with real touches
       (tests/smart/page/app-foot.mjs holds it), a tap in the 200 ms of the slide fell on what was passing under the finger when it
       came up -- the scrim (the sheet closed), a heading, the tile above the one aimed at -- or on nothing.  A finger
       that comes down while the sheet slides ends the slide at once: the sheet is where it comes to rest, with no
       transition, before the finger comes up, so the tap is hit-tested -- and acted on by the browser as any tap --
       against the sheet in its place. */
    var sliding = true;
    function shown() {
      if (box.classList.contains('dk-in') || !api.open) return;
      box.classList.add('dk-in'); scrim.classList.add('dk-in');
      sideMark();                          // review lane E: the page narrows beside a side sheet
      var first = o.initialFocus ? box.querySelector(o.initialFocus) : null;
      try { (first || box).focus({preventScroll: true}); } catch (e) {}
    }
    function settled() {
      if (!sliding) return;
      sliding = false;
      document.removeEventListener('pointerdown', snap, true);
    }
    function snap() {
      if (!sliding || !api.open) return;
      box.classList.add('dk-snap'); scrim.classList.add('dk-snap');
      shown();
      settled();
      // in place, its transitions back for what comes next (a pull down, the slide out)
      setTimeout(function () { box.classList.remove('dk-snap'); scrim.classList.remove('dk-snap'); }, 400);
    }
    document.addEventListener('pointerdown', snap, true);
    box.addEventListener('transitionend', function (e) { if (e.target === box) settled(); });
    setTimeout(settled, 450);
    requestAnimationFrame(shown);
    say(o.title || o.label || 'sheet');
    return api;
  }

  /* Devkit.dialog({title, text, field: {label, value, dir, placeholder} | null, ok, cancel}) -> Promise<value|true|null>
     A question or a name.  Enter confirms -- never while an IME composes; Escape and back cancel. */
  function dialog(o) {
    o = o || {};
    return new Promise(function (resolve) {
      var wrap = el('div');
      if (o.text) wrap.appendChild(el('p', '', o.text));
      var inp = null;
      if (o.field) {
        var lab = el('label', '', o.field.label || '');
        lab.style.display = 'block';
        inp = el('input', 'dk-field');
        inp.type = 'text';
        inp.value = o.field.value || '';
        inp.setAttribute('dir', o.field.dir || 'auto');
        if (o.field.placeholder) inp.placeholder = o.field.placeholder;
        if (o.field.label) inp.setAttribute('aria-label', o.field.label);
        lab.appendChild(inp);
        wrap.appendChild(lab);
      }
      var done = false;
      function end(v) { if (done) return; done = true; resolve(v); }
      var s = sheet({title: o.title, content: wrap, dialog: true, initialFocus: inp ? 'input' : null,
        onClose: function () { end(null); },
        actions: [{label: o.cancel || 'Cancel', run: function (api) { api.close('cancel'); }},
                  {label: o.ok || 'OK', primary: true, run: function (api) { var v = inp ? inp.value : true; end(v); api.close('ok'); }}]});
      s.el.addEventListener('keydown', function (e) {
        if (e.key !== 'Enter' || composing(e)) return;
        e.preventDefault();
        var v = inp ? inp.value : true;
        end(v);
        s.close('ok');
      });
    });
  }

  /* ================= STEPS (section 4; what the add flows asked for, 3B) =================
     Devkit.steps(container, {draft, next, done, back, state, ready(i, el), onDone(), onStep(i, el), outline})
       -> {go(i), next(), back(), index(), mode(), refresh(), reporting(), el}
     The container's children [data-step] (each with data-title) are the steps.  narrow and short: one per screen,
     Next low (a rail at the right on short); medium and wide: every asking step on one page when it fits the height,
     with one Done -- and on a tablet Next follows the step's content, never the far foot of the screen (rule 3.8).
     Back goes back a step.  `draft`: a key under which the step reached is kept on the server.
       data-when="key=a|b" (or "key!=a")  the step is skipped unless `state[key]` is one of them: the way chosen
                                          decides; the count "2 / 4" leaves skipped steps out
       fit: false                         one step per screen on every form (a flow of big fields)
       data-next="Add it"                 the step's own name for Next (the last asking step's, on a tablet's page)
       data-outcome                       a step that only reports (the work running, Ready): kept off a tablet's
                                          one page and shown in its place after Done; no Back from it (back
                                          leaves the flow: the work goes on)
       ready(i, el) -> true | "what is missing"   Next is held back until the step has what it needs, the line says
                                          why; refresh() asks again (a field typed, a file in)
       data-choice                        review lane G (decision 7): a step whose only question is a choice of
                                          cards -- a tap on a card is the answer and goes on (the flow calls next),
                                          so one-per-screen shows no Next on it; Back changes the choice
     review lane G (E2): the head names the step, "Step 2 · The address", never "2 / 6": a count that changed under
     the person once the way was chosen; Back is hidden on the first step (it had nowhere to go).
     On wide a list of the steps stands at the left, the one open marked (`outline: false` for none). */
  function steps(box, o) {
    o = o || {};
    var list = A.filter.call(box.children, function (n) { return n.hasAttribute('data-step'); });
    var st8 = o.state || {};
    box.classList.add('dk-steps');
    mark(box); list.forEach(mark);         // adopted: the kit puts dk-current on them
    var outline = null;
    if (o.outline !== false) {
      outline = el('ol', 'dk-steps-outline');
      outline.setAttribute('aria-label', 'Steps');
      box.insertBefore(outline, box.firstChild);
    }
    var head = el('div', 'dk-steps-head');
    head.setAttribute('aria-live', 'polite');
    box.insertBefore(head, outline ? outline.nextSibling : box.firstChild);
    var why = el('div', 'dk-steps-why');
    why.setAttribute('role', 'status');
    why.hidden = true;
    var nav = el('div', 'dk-steps-nav');
    var bBack = button(o.back || 'Back', '', o.back || 'Back');
    bBack.setAttribute('data-dk', 'back');
    var bNext = button(o.next || 'Next', 'dk-primary', o.next || 'Next');
    bNext.setAttribute('data-dk', 'next');
    nav.appendChild(bBack); nav.appendChild(bNext);
    box.appendChild(why);
    box.appendChild(nav);
    var i = 0, mode = null, entries = [], reporting = false;
    var api = {index: function () { return i; }, mode: function () { return mode; }, el: box, state: st8,
               reporting: function () { return reporting; }};
    var kept = o.draft ? draft(o.draft, {get: function () { return {step: i}; },
                                          set: function (v) { if (v && typeof v.step === 'number') api.go(v.step, true); }})
                       : null;
    function outcome(k) { return !!list[k] && list[k].hasAttribute('data-outcome'); }
    function skipped(k) {
      var s = list[k], w = s && s.getAttribute('data-when');
      if (!w) return false;
      var m = /^([\w-]+)(!?=)(.*)$/.exec(w);
      if (!m) return false;
      var hit = m[3].split('|').indexOf(String(st8[m[1]] == null ? '' : st8[m[1]])) >= 0;
      return m[2] === '=' ? !hit : hit;
    }
    function shown(k) { return k >= 0 && k < list.length && !skipped(k); }
    function step(k, dir) { for (k += dir; k >= 0 && k < list.length; k += dir) if (shown(k)) return k; return -1; }
    function asking() { var a = []; for (var k = 0; k < list.length; k++) if (shown(k) && !outcome(k)) a.push(k); return a; }
    function firstOutcome() { for (var k = 0; k < list.length; k++) if (shown(k) && outcome(k)) return k; return -1; }
    function fits() {
      // every asking step at once, with the nav, inside the height a keyboard-down window has
      box.classList.remove('dk-one'); box.classList.add('dk-all');
      var hgt = box.getBoundingClientRect().height;
      if (outline && state.form === 'wide') hgt = Math.max(0, hgt - outline.getBoundingClientRect().height);
      return hgt <= (full[window.innerWidth] || window.innerHeight) - 40;
    }
    function layout() {
      var one = o.fit === false || state.form === 'narrow' || state.form === 'short' || (!reporting && !fits());
      mode = one ? 'one' : 'all';
      box.classList.toggle('dk-one', one);
      box.classList.toggle('dk-all', !one);
      box.classList.toggle('dk-outlined', !!outline && state.form === 'wide');
      draw();
    }
    function readyOf(k) {
      if (!o.ready) return true;
      var r = o.ready(k, list[k]);
      return r === undefined || r === null ? true : r;
    }
    function blocker() {
      // what holds Next back: this step's, or on a tablet's page the first asking step's that is not ready
      var ks = mode === 'all' && !reporting ? asking() : [i];
      for (var n = 0; n < ks.length; n++) { var r = readyOf(ks[n]); if (r !== true) return r || 'Not ready yet'; }
      return true;
    }
    function draw() {
      list.forEach(function (s, k) {
        var on = reporting ? k === i : (mode === 'one' ? k === i : !outcome(k));
        s.hidden = skipped(k);
        mark(s); s.classList.toggle('dk-current', k === i);
        s.classList.toggle('dk-shown', on && !skipped(k));
        s.setAttribute('aria-hidden', on ? 'false' : 'true');
      });
      box.classList.toggle('dk-reporting', reporting);
      var ask = asking(), pos = ask.indexOf(i);
      var total = ask.length + (firstOutcome() >= 0 ? 1 : 0);
      var n = pos >= 0 ? pos + 1 : total;
      // review lane G (E2): the step named, not counted against a total the way chosen still changes
      head.textContent = 'Step ' + n + (list[i] && list[i].dataset.title ? ' · ' + list[i].dataset.title : '');
      var label;
      if (mode === 'all' && !reporting) {
        var lastAsk = list[ask[ask.length - 1]];
        label = (lastAsk && lastAsk.dataset.next) || o.done || 'Done';
      } else {
        var last = step(i, 1) < 0;
        label = (list[i] && list[i].dataset.next) || (last ? (o.done || 'Done') : (o.next || 'Next'));
      }
      bNext.textContent = label;
      bNext.setAttribute('aria-label', label);
      var b = blocker();
      bNext.setAttribute('aria-disabled', b === true ? 'false' : 'true');
      bNext.classList.toggle('dk-held', b !== true);
      if (b === true) { why.hidden = true; why.textContent = ''; }
      else if (!why.hidden) why.textContent = b;
      bBack.disabled = step(i, -1) < 0 || outcome(i);
      bBack.hidden = outcome(i);
      // review lane G (E2): no dead Back on the first step (dk-first: gone, but on short its place in the rail kept)
      var first = step(i, -1) < 0 && !outcome(i);
      bBack.classList.toggle('dk-first', first);
      // review lane G (decision 7): a choice step's card is its answer, so one per screen shows no Next on it
      bNext.hidden = mode === 'one' && !reporting && !!list[i] && list[i].hasAttribute('data-choice');
      if (outline) {
        outline.innerHTML = '';
        list.forEach(function (s, k) {
          if (skipped(k)) return;
          var li = el('li', '', s.dataset.title || '');
          var now = reporting ? k === i : (mode === 'all' ? !outcome(k) : k === i);
          li.className = now ? 'dk-now' : (k < i ? 'dk-done' : '');
          if (now) li.setAttribute('aria-current', 'step');
          outline.appendChild(li);
        });
      }
      // a step that has no Next of its own (the work running: it moves on by itself) says data-nonav
      nav.hidden = (!!list[i] && list[i].hasAttribute('data-nonav')) || (reporting && !list[i].dataset.next && step(i, 1) < 0 && !o.onDone) ||
                   ((bBack.hidden || first) && bNext.hidden);
    }
    function syncBack() {
      // back goes back a step: one entry per asking step beyond the first, in the one-per-screen mode
      var want = mode === 'one' && !outcome(i) ? Math.max(0, asking().indexOf(i)) : 0;
      while (entries.length > want) popBack(entries.pop());
      while (entries.length < want) entries.push(pushBack(function () {
        entries.pop();
        var k = step(i, -1); if (k >= 0) i = k;
        draw(); if (kept) kept.save(); if (o.onStep) o.onStep(i, list[i]);
      }));
    }
    api.go = function (k, quiet) {
      k = Math.max(0, Math.min(list.length - 1, k));
      if (skipped(k)) { var f = step(k, 1); k = f >= 0 ? f : step(k, -1); }
      if (k < 0) return;
      i = k;
      var rep = outcome(i);
      if (rep !== reporting) { reporting = rep; layout(); } else draw();
      syncBack();
      if (!quiet && kept) kept.save();
      if (o.onStep) o.onStep(i, list[i]);
      var f2 = list[i] && visibleFocusables(list[i])[0];
      if (!quiet && f2 && state.form !== 'narrow') try { f2.focus({preventScroll: true}); } catch (e) {}
      if (!quiet && (mode === 'one' || reporting)) try { box.scrollIntoView({block: 'start'}); } catch (e) {}
    };
    api.next = function () {
      var b = blocker();
      if (b !== true) { why.textContent = b; why.hidden = false; say(b); return false; }
      why.hidden = true;
      var k = mode === 'all' && !reporting ? firstOutcome() : step(i, 1);
      if (k < 0 || (mode === 'all' && !reporting && k < 0)) {
        if (o.onDone) o.onDone();
        if (kept) kept.clear();
        return true;
      }
      api.go(k);
      return true;
    };
    api.back = function () {
      if (outcome(i) || step(i, -1) < 0) return;
      if (entries.length) back(); else api.go(step(i, -1));
    };
    api.refresh = function () { draw(); };
    bNext.addEventListener('click', function () { api.next(); });
    bBack.addEventListener('click', function () { api.back(); });
    // Enter in a step's field is Next -- never while an IME composes (section 3.10); Ctrl+Enter from anywhere in it
    box.addEventListener('keydown', function (e) {
      if (e.key !== 'Enter' || composing(e)) return;
      if (!(e.ctrlKey || e.metaKey)) {
        if (e.target.tagName === 'TEXTAREA' || e.target.tagName === 'BUTTON') return;
        if (!editable(e.target)) return;
      }
      e.preventDefault();
      api.next();
    });
    box.addEventListener('input', function () { draw(); });
    // whether the flow is on the screen (the rail of `short` is drawn only then)
    if (window.IntersectionObserver)
      new IntersectionObserver(function (es) { box.classList.toggle('dk-inview', es[es.length - 1].isIntersecting); }).observe(box);
    else box.classList.add('dk-inview');
    if (skipped(0)) i = Math.max(0, step(0, 1));
    layout();
    syncBack();
    document.addEventListener('devkit:form', function () { layout(); syncBack(); });
    return api;
  }

  /* ================= THE SELECT MODE (section 4) =================
     Devkit.select(list, {item, label(item), actions:[{label, run(items), primary, keep, enabled(items), id}], more:[{label,
                          run, free, note, id}], button, done, onChange(items)})
       -> {enter(item?), leave(), selected(), active()}
     A long press (500 ms) on an item or a tap on the Select button enters it; 48 px boxes; the bar at the bottom (a
     rail at the right on short) with the count and the actions; a tap toggles an item; back leaves. */
  function select(list, o) {
    o = o || {};
    var itemSel = o.item || '[data-item]';
    var on = false, entry = null;
    var bar = el('div', 'dk-actionbar');
    bar.hidden = true;
    bar.setAttribute('role', 'toolbar');
    bar.setAttribute('aria-label', o.barLabel || 'Selection');
    /* review lane F1: ONE SELECT BAR (the review's A4 and D1, the owner's decision 2 of 2026-11-27).  Done comes
       first, then the count, then the actions in one row, then More.  Every action is disabled while nothing is
       selected, and a primary action is drawn as one only once something is (at 0 it is a plain, greyed button).
       When the actions do not fit the bar in one row (a phone upright), the last ones go into More, at its top,
       and come back when there is room (layoutBar).  A row of More that works with nothing selected (Select all,
       ...) says so with `free: true`; the others are greyed at 0 as the bar's buttons are. */
    var bDone = button(o.done || 'Done', 'dk-seldone', o.done || 'Done');
    bDone.setAttribute('data-dk', 'seldone');
    bDone.addEventListener('click', function () { api.leave(); });
    bar.appendChild(bDone);
    var count = el('span', 'dk-count');
    count.setAttribute('aria-live', 'polite');
    bar.appendChild(count);
    var acts = (o.actions || []).map(function (a) {
      var b = button(a.label, '', a.title);
      if (a.id) b.id = a.id;
      b.setAttribute('data-dk', 'selact');
      if (a.label.length > 14) b.classList.add('dk-selwrap');     // may take two lines on a phone upright
      b.addEventListener('click', function () { if (!b.disabled && api.selected().length) a.run(api.selected()); });
      bar.appendChild(b);
      return {a: a, b: b, out: false};
    });
    // MORE (3C, kit item 4): the bar holds the actions and More, a sheet of the rest; with `range`, its first
    // line is "Select between the first and the last ticked" (Shift-click's range on touch, decision 2)
    var bMore = button(o.moreLabel || 'More', 'dk-selmore', o.moreLabel || 'More');
    bMore.setAttribute('data-dk', 'selmore');
    bMore.addEventListener('click', function () { api.more(); });
    bar.appendChild(bMore);
    var ownMore = !!((o.more && o.more.length) || o.range);
    // an action may also ask whether it applies to what is selected: `enabled(items)` (Remove from this device,
    // live only for a thing a computer holds)
    function paintBar(n) {
      var its = n ? api.selected() : [];
      acts.forEach(function (x) {
        var on = n > 0 && (!x.a.enabled || !!x.a.enabled(its));
        x.b.disabled = !on;
        x.b.classList.toggle('dk-primary', !!x.a.primary && on);
      });
    }
    function layoutBar() {
      if (bar.hidden) return;
      acts.forEach(function (x) { x.out = false; x.b.hidden = false; });
      bMore.hidden = !ownMore;
      // a rail (short) is a column: everything fits it
      if (state.form === 'short') return;
      var row = function () {
        var top = bDone.offsetTop, h = bDone.offsetHeight;
        return bar.scrollWidth <= bar.clientWidth + 1 &&
          A.slice.call(bar.children).every(function (c) { return c.hidden || c.offsetTop < top + h / 2; });
      };
      for (var k = acts.length - 1; k >= 0 && !row(); k--) {
        if (acts[k].a.keep) continue;
        acts[k].out = true; acts[k].b.hidden = true; bMore.hidden = false;
      }
    }
    document.addEventListener('devkit:form', function () { layoutBar(); });
    window.addEventListener('resize', function () { layoutBar(); });
    var lastTapped = null;
    function rangeTo(a, b) {
      var all = items(), i = all.indexOf(a), j = all.indexOf(b);
      if (i < 0 || j < 0) return 0;
      if (i > j) { var t = i; i = j; j = t; }
      for (var k = i; k <= j; k++) mark(all[k], true);
      return j - i + 1;
    }
    document.body.appendChild(bar);
    function items() { return A.slice.call(list.querySelectorAll(itemSel)); }
    function boxOf(it) {
      var b = it.querySelector(':scope > .dk-select-box');
      if (!b) {
        b = el('label', 'dk-select-box');
        var c = el('input');
        c.type = 'checkbox';
        c.tabIndex = -1;
        c.setAttribute('aria-label', (o.label ? o.label(it) : it.textContent.trim().slice(0, 60)));
        b.appendChild(c);
        it.insertBefore(b, it.firstChild);
      }
      return b;
    }
    function mark(it, yes) {
      it.classList.toggle('dk-chosen', yes);
      it.setAttribute('aria-selected', yes ? 'true' : 'false');
      boxOf(it).firstChild.checked = yes;
    }
    function update() {
      var n = api.selected().length;
      count.textContent = (o.countText ? o.countText(n) : n + ' selected');
      paintBar(n);
      layoutBar();          // the count's words grow ("12 selected"): what fits is looked at again
      if (o.onChange) o.onChange(api.selected());
    }
    var api = {
      active: function () { return on; },
      selected: function () { return items().filter(function (it) { return it.classList.contains('dk-chosen'); }); },
      enter: function (first) {
        if (!on) {
          on = true;
          list.classList.add('dk-selecting');
          list.setAttribute('aria-multiselectable', 'true');
          items().forEach(function (it) { boxOf(it); mark(it, false); });
          bar.hidden = false;
          document.documentElement.classList.add('dk-selecting-on');
          entry = pushBack(function () { entry = null; api.leave(true); });
          if (o.button) o.button.setAttribute('aria-pressed', 'true');
        }
        if (first) { mark(first, true); lastTapped = first; }
        update();
      },
      // every item between the first and the last ticked, ticked
      range: function () {
        var ch = api.selected();
        if (ch.length < 2) return 0;
        var n = rangeTo(ch[0], ch[ch.length - 1]);
        update();
        say(api.selected().length + ' selected');
        return n;
      },
      // tick these (all, or those `keep` passes); untick with `off`
      tick: function (keep, off) {
        if (!on) api.enter();
        items().forEach(function (it) { if (!keep || keep(it)) mark(it, !off); });
        update();
      },
      more: function () {
        var ul = el('ul', 'dk-menu');
        var rows = [], n = api.selected().length;
        // the bar's actions that did not fit it come first (review lane F1)
        acts.forEach(function (x) { if (x.out) rows.push({label: x.a.label, title: x.a.title, id: x.a.id ? x.a.id + '-more' : '',
                                                          danger: x.a.danger, off: x.b.disabled, run: function (its) { x.a.run(its); }}); });
        if (o.range) rows.push({label: o.rangeLabel || 'Select between the first and the last ticked',
                                note: o.rangeNote || '', id: 'dk-sel-range', need: 2, run: function () { api.range(); }});
        (o.more || []).forEach(function (r) { rows.push(r); });
        var sh = sheet({title: (o.countText ? o.countText(api.selected().length) : api.selected().length + ' selected'), content: ul});
        sh.el.classList.add('dk-selmore-sheet');
        rows.forEach(function (r) {
          var li = el('li');
          var b = button(r.label, r.danger ? 'dk-danger' : '', r.title || r.label);
          if (r.id) b.id = r.id;
          if (r.note) { var sm = el('small', '', r.note); b.appendChild(sm); }
          if (r.off || (!r.free && n < (r.need || 1))) b.disabled = true;
          b.addEventListener('click', function () { sh.close('used'); r.run(api.selected(), api); });
          li.appendChild(b); ul.appendChild(li);
        });
        return sh;
      },
      leave: function (fromBack) {
        if (!on) return;
        on = false;
        list.classList.remove('dk-selecting');
        items().forEach(function (it) { mark(it, false); it.removeAttribute('aria-selected'); });
        bar.hidden = true;
        if (!document.querySelector('.dk-actionbar:not([hidden])')) document.documentElement.classList.remove('dk-selecting-on');
        lastTapped = null;
        if (!fromBack && entry) popBack(entry);
        entry = null;
        if (o.button) o.button.setAttribute('aria-pressed', 'false');
        update();
      }
    };
    if (o.button) o.button.addEventListener('click', function () { if (on) api.leave(); else api.enter(); });
    // a long press: 500 ms without moving more than 10 px
    var timer = null, x0 = 0, y0 = 0, pressed = null, fired = false;
    list.addEventListener('pointerdown', function (e) {
      var it = e.target.closest(itemSel);
      if (!it || !list.contains(it) || (e.pointerType === 'mouse' && e.button !== 0)) return;
      pressed = it; x0 = e.clientX; y0 = e.clientY; fired = false;
      clearTimeout(timer);
      timer = setTimeout(function () {
        fired = true;
        // in the mode, a hold on a second item ticks everything between it and the last one tapped (decision 2)
        if (!on) api.enter(it);
        else if (lastTapped && lastTapped !== it && document.contains(lastTapped)) { rangeTo(lastTapped, it); lastTapped = it; update(); }
        else { mark(it, !it.classList.contains('dk-chosen')); lastTapped = it; update(); }
        if (navigator.vibrate) try { navigator.vibrate(15); } catch (err) {}
      }, 500);
    });
    function cancel(e) {
      if (!timer) return;
      if (e.type === 'pointermove' && Math.abs(e.clientX - x0) < 10 && Math.abs(e.clientY - y0) < 10) return;
      clearTimeout(timer); timer = null;
    }
    ['pointermove', 'pointerup', 'pointercancel'].forEach(function (t) { list.addEventListener(t, cancel); });
    list.addEventListener('contextmenu', function (e) { if (e.target.closest(itemSel)) e.preventDefault(); });
    // in the mode a tap toggles (and a link in the item does not go anywhere)
    list.addEventListener('click', function (e) {
      var it = e.target.closest(itemSel);
      if (!it) return;
      if (fired) { fired = false; e.preventDefault(); e.stopPropagation(); return; }
      if (!on) return;
      e.preventDefault(); e.stopPropagation();
      mark(it, !it.classList.contains('dk-chosen'));
      lastTapped = it;
      update();
    }, true);
    return api;
  }

  /* ================= THE BAR ABOVE THE KEYBOARD (sections 3.2, 3.9, 3.10) =================
     Devkit.keybar(fields, {buttons:[{label, word?, title, text | wrap:[before, after] | run(field, range)}], more:[...],
                            moreWord?})
       -> {el, show(), hide(), wrap(field, before, after)}
     Shown while one of `fields` has the focus, riding on the keyboard's top edge (visualViewport), the field kept in
     view above it.  A tap on a button never takes the focus or the selection: pointerdown is stopped, and the
     field's range is kept from before the tap.  Its row scrolls sideways inside itself only.  More opens a sheet. */
  var ranges = new WeakMap();           // field -> its last selection, kept across a tap on the bar
  function keepRange(f) {
    if (typeof f.selectionStart === 'number') ranges.set(f, [f.selectionStart, f.selectionEnd]);
  }
  document.addEventListener('selectionchange', function () {
    var a = document.activeElement;
    if (a && (a.tagName === 'TEXTAREA' || a.tagName === 'INPUT')) keepRange(a);
  });
  function rangeOf(f) {
    if (document.activeElement === f && typeof f.selectionStart === 'number') return [f.selectionStart, f.selectionEnd];
    return ranges.get(f) || [f.value.length, f.value.length];
  }
  function insert(f, text, r) {
    r = r || rangeOf(f);
    f.focus({preventScroll: true});
    f.setSelectionRange(r[0], r[1]);
    // execCommand keeps the field's own undo; setRangeText where it is refused
    if (!document.execCommand || !document.execCommand('insertText', false, text)) {
      f.setRangeText(text, r[0], r[1], 'end');
      f.dispatchEvent(new Event('input', {bubbles: true}));
    }
  }
  function wrapIn(f, before, after, r) {
    r = r || rangeOf(f);
    var inner = f.value.slice(r[0], r[1]);
    insert(f, before + inner + after, r);
    var s = r[0] + before.length;
    f.setSelectionRange(s, s + inner.length);
    keepRange(f);
  }
  // the box that scrolls around a field: a sheet's own body (3C, kit item 7), or any [data-dk-scroll]
  function scrollerOf(f) {
    for (var n = f.parentElement; n && n !== document.body; n = n.parentElement) {
      if (n.hasAttribute('data-dk-scroll') || n.classList.contains('dk-sheet-body')) {
        if (n.scrollHeight > n.clientHeight + 1) return n;
      }
      var cs = getComputedStyle(n);
      if (/(auto|scroll)/.test(cs.overflowY) && n.scrollHeight > n.clientHeight + 1 && n.closest('.dk-sheet[data-dkit]')) return n;
    }
    return null;
  }
  /* THE CARET OF A TEXTAREA (3D, kit item 2): where its line is in the window, measured in a mirror of the field
     (the same font, padding, width and wrapping), so a long text that scrolls itself can keep that line in view */
  var caretMirror = null;
  function caret(ta) {
    if (!ta || ta.tagName !== 'TEXTAREA') return null;
    var cs = getComputedStyle(ta);
    if (!caretMirror) { caretMirror = el('div'); caretMirror.setAttribute('aria-hidden', 'true'); document.body.appendChild(caretMirror); }
    var m = caretMirror.style;
    m.position = 'absolute'; m.visibility = 'hidden'; m.top = '0'; m.left = '-9999px'; m.whiteSpace = 'pre-wrap';
    m.overflowWrap = 'break-word'; m.wordBreak = cs.wordBreak; m.boxSizing = 'border-box'; m.width = ta.clientWidth + 'px';
    m.font = cs.font; m.lineHeight = cs.lineHeight; m.letterSpacing = cs.letterSpacing; m.tabSize = cs.tabSize;
    m.padding = cs.padding; m.direction = cs.direction; m.unicodeBidi = cs.unicodeBidi; m.textAlign = cs.textAlign;
    var at = ta.selectionEnd == null ? ta.value.length : ta.selectionEnd;
    caretMirror.textContent = ta.value.slice(0, at);
    var mark = el('span'); mark.textContent = '\u200b';
    caretMirror.appendChild(mark);
    var lh = parseFloat(cs.lineHeight) || (parseFloat(cs.fontSize) || 16) * 1.5;
    var r = ta.getBoundingClientRect(), y = mark.offsetTop;
    var top = r.top + (parseFloat(cs.borderTopWidth) || 0) + y - ta.scrollTop;
    return {top: top, bottom: top + lh, line: lh, y: y, boxTop: r.top, boxBottom: r.bottom};
  }
  // the job notices (notice(), below) stand at the foot, over the insert row when it is shown: a field or a caret kept
  // in view is kept above them too
  function railH() {
    var r = document.querySelector('.dk-notices[data-dkit]');
    return r && r.getClientRects().length && !r.hasAttribute('data-dk-wait') ? r.offsetHeight + 4 : 0;
  }
  function railSize() { root.style.setProperty('--dk-notices-h', railH() + 'px'); }
  function caretInView(ta, barH) {
    var c = caret(ta);
    if (!c) return false;
    var vv = window.visualViewport;
    var bottom = Math.min(visBottom() - (barH || 0) - railH() - 8, c.boxBottom - 4);
    var top = Math.max(c.boxTop + 4, vv ? vv.offsetTop : 0);
    if (c.bottom > bottom) ta.scrollTop += c.bottom - bottom + c.line;
    else if (c.top < top) ta.scrollTop -= top - c.top + c.line;
    return true;
  }
  function keepInView(f, barH) {
    if (!f || !f.getBoundingClientRect) return;
    var vv = window.visualViewport;
    var bottom = visBottom() - (barH || 0) - railH() - 8;
    var top = vv ? vv.offsetTop : 0;
    var r = f.getBoundingClientRect();
    // A LONG TEXT THAT SCROLLS ITSELF (3D): its caret's line is what is kept above the bar, by its own scroll
    if (f.tagName === 'TEXTAREA' && f.scrollHeight > f.clientHeight + 1 && !scrollerOf(f)) {
      // its box first: its top in view with room for a few lines above the bar (a page that scrolls), then its line
      var room = 3 * (parseFloat(getComputedStyle(f).lineHeight) || 24);
      if (r.top < top - 1 || r.top > bottom - room) window.scrollBy(0, r.top - top - 8);
      caretInView(f, barH);
      // the text at its end cannot scroll its last line any higher: the page goes the rest of the way
      var c2 = caret(f);
      if (c2 && c2.bottom > bottom) window.scrollBy(0, Math.min(c2.bottom - bottom, c2.top - top - 8));
      return;
    }
    // INSIDE A SHEET the sheet's body scrolls, never the window: within the body's own box, above the bar
    var sc = scrollerOf(f);
    if (sc) {
      var b = sc.getBoundingClientRect();
      var lo = Math.min(bottom, b.bottom - 8), hi = Math.max(top, b.top) + 8;
      if (r.bottom > lo) sc.scrollTop += Math.min(r.bottom - lo, r.top - hi);
      else if (r.top < hi) sc.scrollTop -= hi - r.top;
      return;
    }
    // a tall field: its caret line is what matters, so its top is brought in rather than its bottom
    if (r.bottom > bottom) window.scrollBy(0, Math.min(r.bottom - bottom, r.top - top - 8));
    else if (r.top < top) window.scrollBy(0, r.top - top - 8);
  }
  /* ================= review lane H: A WORD UNDER AN INSERT'S GLYPH (finding F3; the owner's decision 8, 2026-11-27) ===
     Devkit.keybar's buttons (and More, by o.moreWord) take `word`: the glyph stays, a small word under it says what
     it is (Undo · Translit · Colour · Note · ZWNJ · More); the button keeps its 48 px.  Its name for TalkBack starts
     with the word a person sees ("Translit: the language being learnt…"), so the word said and the word shown agree. */
  function worded(b, spec) {
    b.textContent = '';
    b.classList.add('dk-key-worded');
    b.appendChild(el('span', 'dk-key-glyph', spec.label)).setAttribute('aria-hidden', 'true');
    b.appendChild(el('span', 'dk-key-word', spec.word)).setAttribute('aria-hidden', 'true');
    var t = spec.title || '';
    var name = t && t.toLowerCase().indexOf(spec.word.toLowerCase()) === 0 ? t : spec.word + (t ? ': ' + t : '');
    b.setAttribute('aria-label', name);
    b.title = name;
  }
  function keybar(fields, o) {
    o = o || {};
    fields = fields.length != null ? A.slice.call(fields) : [fields];
    var bar = el('div', 'dk-keybar');
    bar.hidden = true;
    bar.setAttribute('role', 'toolbar');
    bar.setAttribute('aria-label', o.label || 'Insert');
    var current = null;
    function act(spec) {
      var f = current || fields[0];
      var r = ranges.get(f) || rangeOf(f);
      if (spec.wrap) wrapIn(f, spec.wrap[0], spec.wrap[1], r);
      else if (spec.text != null) { insert(f, spec.text, r); keepRange(f); }
      else if (spec.run) spec.run(f, r);
    }
    function add(spec, into) {
      var b = button(spec.label, '', spec.title || spec.label);
      if (spec.word) worded(b, spec);                                        // review lane H: a word under the glyph
      // THE SELECTION KEPT ACROSS THE TAP: the finger landing must not move the focus out of the field
      b.addEventListener('pointerdown', function (e) { e.preventDefault(); });
      b.addEventListener('mousedown', function (e) { e.preventDefault(); });
      b.addEventListener('click', function () { if (spec.close) spec.close(); if (spec.room && !spec.close) roomFirst(spec); act(spec); });
      into.appendChild(b);
      return b;
    }
    var first = el('div', 'dk-keybar-row');
    bar.appendChild(first);
    (o.buttons || []).forEach(function (s) { var b = add(s, first); if (s.id) b.setAttribute('data-dk-key', s.id); });
    /* MORE (3D, kit items 3 and 6): pinned at the end of the row, never scrolled out of sight.  On a phone sideways
       with the keyboard up there is no room for a sheet, so More puts a second row in place of the first (one row
       of inserts, nothing else: 2A); back, or its ‹, brings the first row again.  An entry that needs room (`room`:
       a sheet with fields, the colours with their names) takes the keyboard down first. */
    var second = null, secondBack = null;
    function roomFirst(spec) {
      if (!spec.room) return;
      var f = current || fields[0];
      if (f && document.activeElement === f) f.blur();
      api.hide();
    }
    function firstRow() {
      if (!second) return;
      second.remove(); second = null; first.hidden = false; bar.classList.remove('dk-keybar-second');
      if (secondBack) { popBack(secondBack); secondBack = null; }
    }
    function moreSpec(s, after) {
      return {label: s.label, title: s.title, wrap: s.wrap, text: s.text, room: s.room, id: s.id,
              run: s.run && function (f, r) { roomFirst(s); s.run(f, r); },
              close: after};
    }
    if (o.more && o.more.length) {
      var m = add({label: o.moreLabel || 'More', word: o.moreWord, title: o.moreTitle || o.moreLabel || 'More', run: function (f, r) {
        if (state.form === 'short' && state.kb) {
          first.hidden = true;
          second = el('div', 'dk-keybar-row dk-keybar-more');
          bar.classList.add('dk-keybar-second');
          var lt = add({label: '‹', title: 'Back to the first row', run: firstRow}, second);
          lt.setAttribute('data-dk', 'less');
          o.more.forEach(function (s) { var b = add(moreSpec(s, null), second); if (s.id) b.setAttribute('data-dk-key', s.id); });
          bar.appendChild(second);
          secondBack = pushBack(function () { secondBack = null; firstRow(); });
          return;
        }
        var wrap = el('div', 'dk-row');
        var sh = sheet({title: o.moreSheetTitle || o.moreLabel || 'More', content: wrap});
        sh.el.classList.add('dk-keymore');
        o.more.forEach(function (s) {
          var b = add(moreSpec(s, function () { sh.close('used'); }), wrap);
          if (s.id) b.setAttribute('data-dk-key', s.id);
        });
      }}, bar);
      m.setAttribute('data-dk', 'more');
    }
    document.body.appendChild(bar);
    function place() {
      if (bar.hidden) return;
      var bottom = visBottom();
      var hgt = bar.offsetHeight;
      root.style.setProperty('--dk-keybar-h', hgt + 'px');            // the notices stand on it (notice())
      bar.style.transform = 'translateY(' + Math.round(bottom - hgt) + 'px)';
    }
    var api = {el: bar, fields: fields,
      // while the bar is up, a sheet's foot stands above it (3C: Add to deck never under the bar)
      show: function () { bar.hidden = false; root.classList.add('dk-keybar-on'); root.style.setProperty('--dk-keybar-h', bar.offsetHeight + 'px');
                          place(); keepInView(current, bar.offsetHeight); },
      hide: function () { bar.hidden = true; firstRow(); if (!document.querySelector('.dk-keybar:not([hidden])')) root.classList.remove('dk-keybar-on'); },
      wrap: wrapIn, insert: insert};
    function bind(f) {
      f.addEventListener('focus', function () { current = f; if (o.onFocus) o.onFocus(f, api); api.show(); });
      f.addEventListener('blur', function () {
        setTimeout(function () { if (!fields.some(function (g) { return g === document.activeElement; })
                                     && !bar.contains(document.activeElement)) api.hide(); }, 150);
      });
      ['select', 'keyup', 'pointerup', 'input'].forEach(function (t) { f.addEventListener(t, function () { keepRange(f); }); });
    }
    fields.forEach(bind);
    // a field drawn later (a form whose rows are drawn again): added, and shown at once if it has the focus (3C)
    api.add = function (f) {
      if (fields.indexOf(f) >= 0) return;
      fields.push(f); bind(f);
      if (document.activeElement === f) { current = f; if (o.onFocus) o.onFocus(f, api); api.show(); }
    };
    api.current = function () { return current; };
    api.remove = function () { bar.remove(); };
    function onChange() { place(); if (current && document.activeElement === current) setTimeout(function () { place(); keepInView(current, bar.offsetHeight); }, 50); }
    window.addEventListener('resize', onChange);
    if (window.visualViewport) { window.visualViewport.addEventListener('resize', onChange); window.visualViewport.addEventListener('scroll', place); }
    document.addEventListener('devkit:keyboard', onChange);
    return api;
  }

  // a field of a sheet with the focus, the keyboard coming up: kept in view in the sheet's body, above any bar
  function sheetFieldInView() {
    var a = document.activeElement;
    if (!a || !editable(a) || !a.closest('.dk-sheet[data-dkit]') || !state.kb) return;
    var kbBar = null;
    A.forEach.call(document.querySelectorAll('.dk-keybar'), function (k) { if (!k.hidden) kbBar = k; });
    keepInView(a, kbBar ? kbBar.offsetHeight : 0);
  }
  document.addEventListener('devkit:keyboard', function () { setTimeout(sheetFieldInView, 80); });
  document.addEventListener('focusin', function () { setTimeout(sheetFieldInView, 140); });

  /* ================= WORDS KEPT IN VIEW ACROSS A TURN (section 3.4) =================
     Devkit.anchor(scroller, {blocks}) -> {save(), restore()}: the first block on the screen, by its words, and how
     far down it is; restored after a change of form.  scroller = document.scrollingElement for the page.
     What stays put while the rest scrolls (fixed or sticky: a page's bar and its title) is no words of the reader's,
     and the screen starts under it (a0.8.8: a whole page kept its bar's title, which never moves, so it kept nothing). */
  var BLOCKS = 'p,li,h1,h2,h3,h4,h5,blockquote,pre,dt,dd,tr,[data-block],[data-item]';
  function anchor(scroller, o) {
    o = o || {};
    var sel = o.blocks || BLOCKS;
    var page = scroller === document.scrollingElement || scroller === document.documentElement || scroller === document.body;
    var kept = null, busy = false;
    // the fixed or sticky box `n` is in, inside the scroller; null: it scrolls
    function stuck(n) {
      for (; n && n !== scroller && n !== document.documentElement; n = n.parentElement)
        if (/fixed|sticky/.test(getComputedStyle(n).position)) return n;
      return null;
    }
    // where the words begin: a pane's top; on a page, the foot of what is stuck over its top there (looked at, two deep
    // at most; what covers half the screen is no bar but something open over the page, and is not counted)
    function top() {
      if (!page) return scroller.getBoundingClientRect().top;
      for (var k = 0, at = 0; k < 2; k++) {
        var n = stuck(document.elementFromPoint(window.innerWidth / 2, at + 1));
        var foot = n ? n.getBoundingClientRect().bottom : 0;
        if (foot <= at || foot > window.innerHeight / 2) break;
        at = foot;
      }
      return at;
    }
    function save() {
      if (busy) return;
      var t = top(), best = null;
      var all = scroller.querySelectorAll(sel);
      for (var k = 0; k < all.length; k++) {
        var r = all[k].getBoundingClientRect();
        if (r.height && r.bottom > t + 1 && !stuck(all[k])) { best = all[k]; break; }
      }
      if (!best) { kept = null; return; }
      var words = (best.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80);
      var same = A.filter.call(all, function (n) { return (n.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80) === words; });
      kept = {words: words, nth: same.indexOf(best), off: best.getBoundingClientRect().top - t};
    }
    function restore() {
      if (!kept) return;
      var all = scroller.querySelectorAll(sel), seen = 0;
      for (var k = 0; k < all.length; k++) {
        if ((all[k].textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80) !== kept.words) continue;
        if (seen++ < kept.nth) continue;
        busy = true;
        var d = all[k].getBoundingClientRect().top - top() - kept.off;
        if (page) window.scrollBy(0, d); else scroller.scrollTop += d;
        setTimeout(function () { busy = false; }, 80);
        return;
      }
    }
    var tick = null;
    (page ? window : scroller).addEventListener('scroll', function () {
      if (tick) return;
      tick = setTimeout(function () { tick = null; save(); }, 80);
    }, {passive: true});
    document.addEventListener('devkit:form', function () { requestAnimationFrame(function () { requestAnimationFrame(restore); }); });
    save();
    return {save: save, restore: restore, kept: function () { return kept; }};
  }

  /* ================= TWO PANES (section 2, decision 5) =================
     Devkit.panes(box, {labels:[a, b], show:'a'|'b', split, step, backToA}) -> {show(which), shown(), two()}
     box holds two children [data-pane=a] and [data-pane=b].  On wide: side by side, the divider moved by two 48 px
     buttons (and dragged by a mouse or a pen).  On every narrower form: one pane, with a switch to the other; back
     on pane b goes to a (a list and its item).  Nothing reloads on a turn; each pane keeps its words in view.
     `twoFrom: px` (a0.7.1, 3A): side by side on medium too, once the window is that wide (Settings: 720). */
  function panes(box, o) {
    o = o || {};
    var a = box.querySelector(':scope > [data-pane=a]'), b = box.querySelector(':scope > [data-pane=b]');
    box.classList.add('dk-panes');
    var tabs = el('div', 'dk-panes-tabs');
    tabs.setAttribute('role', 'tablist');
    var labels = o.labels || ['First', 'Second'];
    var ta = button(labels[0]), tb = button(labels[1]);
    [ta, tb].forEach(function (t) { t.setAttribute('role', 'tab'); tabs.appendChild(t); });
    var row = el('div', 'dk-panes-row');
    var div = el('div', 'dk-divider');
    div.setAttribute('role', 'separator');
    div.setAttribute('aria-orientation', 'vertical');
    var lt = button('◀', '', o.narrowerLabel || 'Make the first pane narrower');
    var gt = button('▶', '', o.widerLabel || 'Make the first pane wider');
    div.appendChild(lt); div.appendChild(gt);
    box.insertBefore(tabs, a);
    box.insertBefore(row, a);
    row.appendChild(a); row.appendChild(div); row.appendChild(b);
    var split = o.split || 45, step = o.step || 10, shown = o.show || 'a', entry = null;
    /* THE LAYOUT CHOSEN BY THE PERSON (3D, the owner's decision 2): 'auto' (the form decides, as below), 'one' (one
       pane at a time on every form), 'two' (side by side on every form) or 'stacked' (b above a on every form) */
    var layout = o.layout || 'auto';
    function apply() {
      // twoFrom (a0.7.1, 3A's Settings, decision 1): two side by side on a tablet upright too, from that width
      var two = layout === 'two' || (layout === 'auto' &&
                (state.form === 'wide' || (!!o.twoFrom && state.form === 'medium' && window.innerWidth >= o.twoFrom)));
      // STACKED (3C, kit item 3): on medium, b above a -- at most a third of the height, scrolling on its own,
      // folded to its title while the keyboard is up (a tap on the title unfolds it)
      var stacked = !two && (layout === 'stacked' || (layout === 'auto' && !!o.stacked && state.form === 'medium'));
      box.setAttribute('data-dk-layout', two ? 'two' : stacked ? 'stacked' : 'one');
      box.classList.toggle('dk-stacked', stacked);
      if (stacked) { box.classList.remove('dk-two'); a.classList.add('dk-shown'); b.classList.add('dk-shown'); if (entry) { popBack(entry); entry = null; } changed(); return; }
      box.classList.toggle('dk-two', two);
      box.style.setProperty('--dk-split', split + '%');
      a.classList.toggle('dk-shown', two || shown === 'a');
      b.classList.toggle('dk-shown', two || shown === 'b');
      ta.setAttribute('aria-selected', String(shown === 'a')); tb.setAttribute('aria-selected', String(shown === 'b'));
      var wantBack = !two && shown === 'b' && o.backToA !== false;
      if (wantBack && !entry) entry = pushBack(function () { entry = null; shown = 'a'; apply(); });
      if (!wantBack && entry) { popBack(entry); entry = null; }
      changed();
    }
    // a page whose switch is its own (the editor's bar, kit item 1) hears every change: a turn, back, a choice
    var last = '';
    function changed() {
      var now = box.getAttribute('data-dk-layout') + ':' + shown;
      if (now === last) return;
      last = now;
      if (o.onChange) try { o.onChange({layout: box.getAttribute('data-dk-layout'), shown: shown}); } catch (e) {}
    }
    var api = {
      show: function (w) { shown = w === 'b' ? 'b' : 'a'; apply(); },
      toggle: function () { shown = shown === 'b' ? 'a' : 'b'; apply(); return shown; },
      layout: function (l) { if (l === undefined) return layout; layout = /^(auto|one|two|stacked)$/.test(l) ? l : 'auto'; apply(); return layout; },
      mode: function () { return box.getAttribute('data-dk-layout'); },
      shown: function () { return shown; },
      two: function () { return box.classList.contains('dk-two'); },
      stacked: function () { return box.classList.contains('dk-stacked'); },
      split: function () { return split; },
      anchors: {a: anchor(a, o), b: anchor(b, o)}
    };
    ta.addEventListener('click', function () { api.show('a'); });
    tb.addEventListener('click', function () { api.show('b'); });
    lt.addEventListener('click', function () { split = Math.max(20, split - step); apply(); });
    gt.addEventListener('click', function () { split = Math.min(80, split + step); apply(); });
    // a drag for a mouse or a pen (a finger has the buttons)
    var dragging = false;
    div.addEventListener('pointerdown', function (e) {
      if (e.target.closest('button') || e.pointerType === 'touch') return;
      dragging = true; div.setPointerCapture(e.pointerId); e.preventDefault();
    });
    div.addEventListener('pointermove', function (e) {
      if (!dragging) return;
      var r = row.getBoundingClientRect();
      split = Math.max(20, Math.min(80, Math.round((e.clientX - r.left) / r.width * 100)));
      apply();
    });
    div.addEventListener('pointerup', function () { dragging = false; });
    if (o.tabs === false) tabs.classList.add('dk-notabs');
    if (o.stacked) {
      // b's title line: what shows of it while folded, a tap unfolds it until the keyboard goes down
      var bt = b.querySelector(':scope > [data-pane-title]');
      if (bt) bt.addEventListener('click', function () { if (box.classList.contains('dk-stacked')) b.classList.toggle('dk-unfold'); });
      document.addEventListener('devkit:keyboard', function (e) { if (!e.detail.up) b.classList.remove('dk-unfold'); });
    }
    apply();
    document.addEventListener('devkit:form', apply);
    if (o.twoFrom) window.addEventListener('resize', apply);
    return api;
  }

  /* ================= THE SAME WORDS IN A TEXT AND ITS PREVIEW (3D, kit item 4) =================
     Devkit.lines(textarea, scroller, {blocks}) -> {fromText(), fromPreview(), toText(line), toPreview(line),
                                                     save(), restore()}
     A preview whose blocks carry the source line they were drawn from (data-src-line): the first line in view on
     either side, and either side brought to a line.  save()/restore() keep the place across a redraw of the
     preview: the block found again by its words (its first 80 characters, live.js's rule), then the nearest line. */
  function lines(ta, sc, o) {
    o = o || {};
    var sel = o.blocks || '[data-src-line]';
    var mirror = null, kept = null;
    function tops() {
      if (!mirror) { mirror = el('div'); mirror.setAttribute('aria-hidden', 'true'); document.body.appendChild(mirror); }
      var cs = getComputedStyle(ta), m = mirror.style;
      m.position = 'absolute'; m.visibility = 'hidden'; m.top = '0'; m.left = '-9999px'; m.whiteSpace = 'pre-wrap';
      m.overflowWrap = 'break-word'; m.boxSizing = 'border-box'; m.width = ta.clientWidth + 'px'; m.font = cs.font;
      m.lineHeight = cs.lineHeight; m.padding = cs.padding; m.direction = cs.direction; m.unicodeBidi = cs.unicodeBidi;
      mirror.textContent = '';
      var frag = document.createDocumentFragment();
      ta.value.split('\n').forEach(function (l) { var d = el('div'); d.textContent = l || '\u200b'; frag.appendChild(d); });
      mirror.appendChild(frag);
      return A.map.call(mirror.children, function (c) { return c.offsetTop; });
    }
    function blocks() { return A.slice.call(sc.querySelectorAll(sel)); }
    function words(n) { return (n.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 80); }
    function fromText() {
      var t = tops(), ln = 0, y = ta.scrollTop + 4;
      while (ln + 1 < t.length && t[ln + 1] <= y) ln++;
      return ln;
    }
    function firstBlock() {
      var top = sc.getBoundingClientRect().top, all = blocks();
      for (var k = 0; k < all.length; k++) { var r = all[k].getBoundingClientRect(); if (r.height && r.bottom > top + 4) return all[k]; }
      return null;
    }
    function fromPreview() { var b = firstBlock(); return b ? +b.getAttribute('data-src-line') : 0; }
    function toText(line, at) {
      var t = tops();
      ta.scrollTop = Math.max(0, (t[Math.max(0, Math.min(line, t.length - 1))] || 0) - (at || 0) * ta.clientHeight);
    }
    function blockFor(line) {
      var best = null;
      blocks().forEach(function (b) { var l = +b.getAttribute('data-src-line'); if (l <= line && (!best || l >= +best.getAttribute('data-src-line'))) best = b; });
      return best;
    }
    function bring(b, at) {
      if (!b) return;
      sc.scrollTop += b.getBoundingClientRect().top - sc.getBoundingClientRect().top - (at || 0) * sc.clientHeight;
    }
    function toPreview(line, at) { bring(blockFor(line), at); }
    function save() {
      var b = firstBlock();
      kept = b ? {words: words(b), line: +b.getAttribute('data-src-line'),
                  off: b.getBoundingClientRect().top - sc.getBoundingClientRect().top} : null;
      return kept;
    }
    function restore() {
      if (!kept) return;
      var hit = null;
      blocks().some(function (b) { if (words(b) === kept.words) { hit = b; return true; } return false; });
      if (!hit) hit = blockFor(kept.line);
      if (hit) sc.scrollTop += hit.getBoundingClientRect().top - sc.getBoundingClientRect().top - kept.off;
    }
    return {fromText: fromText, fromPreview: fromPreview, toText: toText, toPreview: toPreview, tops: tops,
            blockFor: blockFor, save: save, restore: restore};
  }

  /* ================= A TAP THAT MARKS A BLOCK (3D, kit item 5; 3E's chunks want the same) =================
     Devkit.blockTap(container, {blocks, skip, onPick(block), label, scroller}) -> {clear(), picked(), mark(block)}
     A tap on a block (data-src-line by default) outlines it and puts a 48 px ✎ at its top corner; a tap elsewhere,
     a scroll, or back takes it away.  What inside the block takes a tap already (a link, a ▶, a field, a card that
     turns: `skip`) keeps its tap and gives no ✎.  The ✎'s tap calls onPick(block). */
  var TAP_SKIP = 'a[href],button,audio,video,input,select,textarea,summary,label,[role=button],[contenteditable],' +
                 '.flashcard,.fc,.exercise .choice,.ex-choice,sup a,.fnref';
  function blockTap(box, o) {
    o = o || {};
    var sel = o.blocks || '[data-src-line]';
    var pen = button('✎', 'dk-pencil', o.label || 'Edit this');
    pen.setAttribute('aria-label', o.label || 'Edit this');
    pen.hidden = true;
    document.body.appendChild(pen);
    var picked = null, entry = null, downAt = null, upAt = 0;
    // `when()` (3E): the taps are taken only while it says so (a page's edit mode); without it, always
    var active = function () { return !o.when || !!o.when(); };
    function clear() {
      if (picked) picked.classList.remove('dk-picked');
      picked = null; pen.hidden = true;
      if (entry) { popBack(entry); entry = null; }
    }
    function place() {
      if (!picked) return;
      var r = picked.getBoundingClientRect(), s = (o.scroller || box).getBoundingClientRect();
      var top = Math.max(r.top - 8, s.top + 4), left = Math.min(r.right - 44, window.innerWidth - 56, s.right - 52);
      if (r.bottom < s.top || r.top > s.bottom) { clear(); return; }
      pen.style.top = Math.round(top) + 'px';
      pen.style.left = Math.round(Math.max(s.left + 4, left)) + 'px';
    }
    function mark(b) {
      clear();
      picked = b; b.classList.add('dk-picked');
      pen.hidden = false; place();
      markedAt = Date.now();
      entry = pushBack(function () { entry = null; clear(); });
      fire('devkit:blocktap', {block: b});
    }
    function blockOf(t) {
      var b = t && t.closest && t.closest(sel);
      while (b && b.parentElement && b.parentElement.closest(sel) && box.contains(b.parentElement.closest(sel))) b = b.parentElement.closest(sel);
      return b && box.contains(b) ? b : null;
    }
    function taken(e) {
      if (downAt && Math.abs(e.clientX - downAt[0]) + Math.abs(e.clientY - downAt[1]) > 12) return;
      var skip = o.skip ? TAP_SKIP + ',' + o.skip : TAP_SKIP;
      if (e.target.closest && e.target.closest(skip)) return;
      var b = blockOf(e.target);
      if (!b) { clear(); return; }
      if (b === picked) return;
      mark(b);
    }
    // EXCLUSIVE (3E, kit item 2): while active, the page's own handlers for a tap on a block -- pointerdown,
    // pointerup, touchstart, touchend, mouseup, click, contextmenu -- never run (a player's hold menu, a reader's
    // play-from-here); the tap is the kit's alone.  Caught on the window, before any listener of the page.
    if (o.exclusive) {
      ['pointerdown', 'pointerup', 'touchstart', 'touchend', 'mousedown', 'mouseup', 'contextmenu', 'dblclick'].forEach(function (t) {
        window.addEventListener(t, function (e) {
          if (!active() || !box.contains(e.target) || e.target === pen) return;
          var skip = o.skip ? TAP_SKIP + ',' + o.skip : TAP_SKIP;
          if (e.target.closest && e.target.closest(skip)) return;
          if (!blockOf(e.target)) return;
          if (t === 'pointerdown') downAt = [e.clientX, e.clientY];
          // the tap is taken on its pointerup: a page that cancels its touchend (the reader) leaves no click to take
          if (t === 'pointerup') { upAt = Date.now(); taken(e); }
          if (t === 'contextmenu') e.preventDefault();
          e.stopImmediatePropagation();
        }, true);
      });
      window.addEventListener('click', function (e) {
        if (!active() || !box.contains(e.target)) return;
        var skip = o.skip ? TAP_SKIP + ',' + o.skip : TAP_SKIP;
        if (e.target.closest && e.target.closest(skip)) return;
        if (!blockOf(e.target)) return;
        e.preventDefault(); e.stopImmediatePropagation();
        if (Date.now() - upAt > 600) taken(e);         // a click with no pointerup before it (a keyboard's Enter)
      }, true);
    } else {
      box.addEventListener('pointerdown', function (e) { downAt = [e.clientX, e.clientY]; }, true);
      box.addEventListener('click', function (e) { if (active()) taken(e); });
    }
    // THE ✎ ACTS ON ITS POINTERUP when no click follows within 80 ms (3E, kit item 3): a page that cancels a
    // touchend of its own (the reader) leaves the browser making no click from the tap
    var acted = 0, markedAt = 0, penDownAt = 0;
    pen.addEventListener('pointerdown', function () { penDownAt = Date.now(); });
    function act() {
      // the click the marking tap itself makes (the ✎ came up under the finger on its pointerup) is not a tap on
      // it: a tap on the ✎ began on the ✎, after the mark
      if (Date.now() - acted < 400 || penDownAt < markedAt) return;
      acted = Date.now();
      var b = picked; clear(); if (b && o.onPick) o.onPick(b);
    }
    pen.addEventListener('click', function (e) { e.stopPropagation(); if (e.detail === 0) penDownAt = Date.now(); act(); });  // a key's Enter
    pen.addEventListener('pointerup', function () { setTimeout(function () { if (!pen.hidden && picked) act(); }, 80); });
    (o.scroller || box).addEventListener('scroll', clear, {passive: true});
    window.addEventListener('resize', place);
    return {clear: clear, picked: function () { return picked; }, mark: mark, el: pen, place: place};
  }

  /* ================= A BAND IN THE TOP BAR'S PLACE (3E, kit item 5) =================
     Devkit.band({done, doneLabel, title, actions: [{label, title, run(btn), cls, id}], cover, under, side}) ->
       {el, close(why), setTitle(t), buttons, open}
     review lane D: `under` (an element, the page's own top bar) puts the band at that element's foot instead of over
     it, for a mode whose subject is the bar itself (explain the buttons: the bar's buttons are the first to be asked
     about, so they must stay to be seen and tapped).
     A contextual bar for a mode: as tall as the bar it covers (`cover`, the page's own top bar), over it; in the back
     order (back = Done).  It ends at the edge of a kit sheet that leaves the page usable beside it (a side sheet on
     wide, no scrim), so nothing of it is under the panel.
     REVIEW LANE E (C3): ONE BAND on every page that has one: the title first, the actions, then *Done ✓* LAST, at the
     thumb's side, the same words everywhere.  It is drawn in the interface's direction (left to right, like the
     kit's sheets), never the page's: a Persian book's reader had turned it round (⋯ at the left, Done at the right)
     while a video's player had Done at the left. */
  function band(o) {
    o = o || {};
    var bar = el('div', 'dk-band');
    bar.setAttribute('role', 'toolbar');
    bar.setAttribute('aria-label', o.title || 'Mode');
    bar.setAttribute('dir', o.dir || 'ltr');
    var done = button(o.doneLabel || 'Done ✓', 'dk-primary dk-band-done', o.doneTitle || 'Done');
    var t = el('span', 'dk-band-title', o.title || '');
    bar.appendChild(t);
    var buttons = (o.actions || []).map(function (a) {
      var b = button(a.label, a.cls || '', a.title || a.label);
      if (a.id) b.id = a.id;
      b.addEventListener('click', function () { if (a.run) a.run(b); });
      bar.appendChild(b);
      return b;
    });
    bar.appendChild(done);
    document.body.appendChild(bar);
    var api = {el: bar, buttons: buttons, open: true, setTitle: function (s) { t.textContent = s; }};
    function place() {
      if (!api.open) return;
      var h = 56, top = 0;
      var c = o.cover && o.cover.isConnected ? o.cover.getBoundingClientRect() : null;
      if (c && c.height) { h = Math.max(56, Math.round(c.height)); top = Math.max(0, Math.round(c.top)); }
      // review lane D: under an element, at its foot (kept there as the page scrolls: place() runs four times a second)
      var u = o.under && o.under.isConnected ? o.under.getBoundingClientRect() : null;
      if (u && u.height) top = Math.max(0, Math.round(u.bottom));
      bar.style.top = top + 'px'; bar.style.minHeight = h + 'px';
      /* review mend (P2): a band UNDER an element makes its own room there -- a spacer as tall as the band, in the
         page's flow right after that element -- so what the page drew under its bar (a document's ☰ Contents and ⋯,
         a deck's first lines, a book's chapter heading) moves down beside the band instead of lying under it, and
         can still be tapped (and explained) while the band stands */
      if (o.under && o.under.isConnected && o.under.parentNode) {
        if (!room) { room = el('div', 'dk-band-room'); room.setAttribute('aria-hidden', 'true'); }
        if (room.previousSibling !== o.under) o.under.parentNode.insertBefore(room, o.under.nextSibling);
        room.style.height = bar.offsetHeight + 'px';
      }
      // the side sheet with no scrim (wide): the band ends at its edge
      var right = 0;
      if (state.form === 'wide') A.forEach.call(document.querySelectorAll('.dk-sheet[data-dkit].dk-in:not(.dk-dialog):not(.dk-full)'), function (s) {
        var r = s.getBoundingClientRect(); if (r.width && r.left > 0) right = Math.max(right, window.innerWidth - r.left);
      });
      bar.style.right = right + 'px';
    }
    var room = null;
    var tick = setInterval(place, 250);
    place();
    window.addEventListener('resize', place);
    document.addEventListener('devkit:form', place);
    var entry = pushBack(function () { finish('back'); });
    function finish(why) {
      if (!api.open) return;
      api.open = false;
      clearInterval(tick);
      window.removeEventListener('resize', place);
      document.removeEventListener('devkit:form', place);
      bar.remove();
      if (room) room.remove();
      if (o.onClose) o.onClose(why);
    }
    api.close = function (why) { if (!api.open) return; popBack(entry); finish(why || 'closed'); };
    api.place = place;
    done.addEventListener('click', function () { api.close('done'); });
    return api;
  }

  /* ================= A BAR FOR PICKING ON THE PAGE (3E, kit item 6) =================
     Devkit.pickBar({text, actions: [{label, primary, run(bar)}], onClose(why)}) -> {el, setText(t), close(why), open}
     A sheet folds to this bar at the foot while the person taps on the page (a stretch of captions); back drops it. */
  function pickBar(o) {
    o = o || {};
    var bar = el('div', 'dk-pickbar');
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-live', 'polite');
    var t = el('span', 'dk-pickbar-text', o.text || '');
    bar.appendChild(t);
    var api = {el: bar, open: true, setText: function (s) { t.textContent = s; }};
    (o.actions || []).forEach(function (a) {
      var b = button(a.label, a.primary ? 'dk-primary' : '', a.title);
      b.addEventListener('click', function () { if (a.run) a.run(api); else api.close(a.label); });
      bar.appendChild(b);
    });
    document.body.appendChild(bar);
    var entry = pushBack(function () { finish('back'); });
    function finish(why) {
      if (!api.open) return;
      api.open = false; bar.remove();
      if (o.onClose) o.onClose(why);
    }
    api.close = function (why) { if (!api.open) return; popBack(entry); finish(why || 'closed'); };
    say(o.text || '');
    return api;
  }

  /* ================= review lane C: THE APP BAR (findings B1-B4, F4, G1, H4; the owner's decision 1, 2026-11-27) =====
     Devkit.bar({back, brand, title, titleLang, titleDir, heading, sub, big, lead, actions, more, gear, place})
       -> {el, add(action, {lead}), remove(id), get(id), setTitle(t, {lang, dir}), setSub(t), setBack(b), height()}
     ONE bar for every app-mode page: ← to the parent · the page's title · at most two page actions · ⚙.
       back     {to: 'Books', href} | {to, run(e)}: "←", named "Back to Books" for TalkBack; an <a> for href
       brand    true on the hub only: "پ Parseh" (to the hub) in back's place
       title    a string or a node (adopted: an editor's title button, a deck's own h1); titleLang/titleDir for a
                string in the book's language (a <bdi>); heading: true draws it as the page's <h1>
       sub      a second, smaller line under the title (the editor's "Not saved")
       big      an element of the page that says the title large (a shelf's h1): the bar's title is drawn only
                once it has gone under the bar, so the words are never said twice on the screen
       lead     actions before the title (the reader's ☰)
       actions  after the title, AT MOST TWO; a third and on go into a ⋯ the bar adds itself (one row, always)
       more     an action at the end, before ⚙ (the editor's ⋯)
       gear     true (default): ⚙ when the page has a gear (ParsehGear), drawn and hidden as it mounts
       place    {into: el} (first child: the reader's and the player's header, which slide away with it),
                {before: el}, or nothing (the first child of <body>, a <header>)
     An action: {id, label, name (TalkBack), title, run(btn) | href | proxy: el | el, cls, primary, pressed}
       el      a page's own control, ADOPTED (moved into the bar, its handlers and ids kept: the deck's ⋯, ✎ Edit)
       proxy   a page's own control left where it is (its page keeps moving it): a bar button that clicks it and
               mirrors its aria-expanded, aria-pressed, disabled and hidden; the focus comes back to the bar's
     One row at every width (3.1, 3.12): the buttons never shrink; the title wraps to two lines and then ellipsises,
     and never pushes an action off.  56 px high (48 on short, where it folds while reading down: data-dk-fold).
     --dk-bar-h on <html> holds its height, for what sticks under it.  `devkit:bar` {bar} on document once made: a
     later layer adds its one action to Devkit.bar.current(). */
  var barNow = null;
  function bar(o) {
    o = o || {};
    if (barNow && barNow.el.isConnected) barNow.destroy();
    var pl = o.place || {};
    var inside = !!pl.into;
    var b = el(inside ? 'div' : 'header', 'dk-bar' + (inside ? ' dk-bar-in' : ''));
    b.setAttribute('data-dk-fold', '');
    if (inside) { b.setAttribute('role', 'group'); b.setAttribute('aria-label', 'The page’s bar'); }
    var start = el('div', 'dk-bar-start'), lead = el('div', 'dk-bar-lead'), tbox = el('div', 'dk-bar-tbox'),
        acts = el('div', 'dk-bar-acts'), end = el('div', 'dk-bar-end');
    [start, lead, tbox, acts, end].forEach(function (n) { b.appendChild(n); });
    var api = {el: b, items: {}};
    var watchers = [];

    function setBack(bk) {
      start.innerHTML = '';
      if (o.brand && !bk) {
        var br = el('a', 'dk-bar-brand');
        br.href = typeof o.brand === 'string' ? o.brand : '/';
        br.innerHTML = '<span class="dk-bar-glyph" lang="fa" aria-hidden="true">پ</span><span class="dk-bar-word">Parseh</span>';
        br.setAttribute('aria-label', 'Parseh, the hub');
        start.appendChild(br);
        return;
      }
      if (!bk) return;
      var name = 'Back to ' + (bk.to || 'the page before');
      var a;
      if (bk.href) {
        a = el('a', 'dk-btn dk-bar-back'); a.href = bk.href; a.textContent = '←';
        // a0.7.3: what a draft has not yet written goes with the page, never awaited (leave())
        a.addEventListener('click', function (e) {
          if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
          e.preventDefault(); leave(a.href);
        });
      }
      else a = button('←', 'dk-bar-back');
      if (bk.cls) a.className += ' ' + bk.cls;
      a.setAttribute('aria-label', name);
      a.title = name;
      a.setAttribute('data-dk-bar-item', 'back');
      if (bk.id) a.id = bk.id;
      if (bk.run) a.addEventListener('click', function (e) { bk.run(e); });
      start.appendChild(a);
      api.back = a;
      homeTo(bk);
    }
    /* ⌂ HOME (a0.7.3, the owner's 2026-12-01: "the go back home buttons should be obvious and most importantly work
       immediately"): beside ← on every app page whose ← does not already go to the hub.  A plain way to the hub,
       which waits for nothing on the page (leave()); in the app mode only -- a computer's pages are as they were */
    function homeTo(bk) {
      api.home = null;
      if (o.home === false || !root.hasAttribute('data-app') || !bk || bk.href === '/' || bk.href === location.origin + '/') return;
      var h = el('a', 'dk-btn dk-bar-home');
      h.href = '/';
      h.innerHTML = '<span aria-hidden="true">⌂</span>';
      h.setAttribute('aria-label', 'Home: the hub');
      h.title = 'Home: the hub, with your books, videos, documents and exercises';
      h.setAttribute('data-dk-bar-item', 'home');
      h.addEventListener('click', function (e) {
        if (e.defaultPrevented || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
        e.preventDefault(); leave('/');
      });
      start.appendChild(h);
      api.home = h;
      roomForHome();
    }
    /* a title that is itself a button (the editor's: Title and languages) keeps its 48 px: where the row has no room
       for it and ⌂ both (a big font, a big zoom, a split screen), ⌂ gives way -- ← is still there, and the page above
       has its own ⌂ -- and comes back when there is room again (with the width it gives back, so it never flickers) */
    var HOME_W = 52;
    function roomForHome() {
      var h = api.home;
      if (!h || !tnode.querySelector('button,a')) return;
      var w = tbox.getBoundingClientRect().width;
      if (!w) return;
      if (!h.hidden && w < 48) h.hidden = true;
      else if (h.hidden && w - HOME_W >= 48) h.hidden = false;
    }
    if (window.ResizeObserver) {
      var homeRO = new ResizeObserver(function () { roomForHome(); });
      homeRO.observe(tbox);
      watchers.push(function () { homeRO.disconnect(); });
    }
    var tnode = el('span', 'dk-bar-title'), snode = el('span', 'dk-bar-sub');
    snode.hidden = true;
    tbox.appendChild(tnode); tbox.appendChild(snode);
    function setTitle(t, oo) {
      oo = oo || {};
      var tag = (oo.heading != null ? oo.heading : o.heading) ? 'h1' : 'span';
      if (tnode.tagName.toLowerCase() !== tag) {
        var n = el(tag, 'dk-bar-title');
        tnode.replaceWith(n); tnode = n;
      }
      tnode.innerHTML = '';
      if (t && t.nodeType) { t.classList.add('dk-bar-own'); mark(t); tnode.appendChild(t); return; }
      var bd = document.createElement('bdi');
      bd.textContent = t || '';
      var lang = oo.lang || o.titleLang, dir = oo.dir || o.titleDir;
      if (lang) bd.setAttribute('lang', lang);
      bd.setAttribute('dir', dir || 'auto');
      tnode.appendChild(bd);
    }
    function setSub(t) {
      snode.innerHTML = '';
      if (t && t.nodeType) snode.appendChild(t); else snode.textContent = t || '';
      snode.hidden = !snode.textContent && !(t && t.nodeType);
      b.classList.toggle('dk-bar-hassub', !snode.hidden);
    }

    /* an action: a page's control adopted, a proxy for one, or a button of the bar's own */
    function make(a) {
      var n;
      if (a.el) {
        n = mark(a.el);
        n.classList.add('dk-bar-act');
        if (!n.classList.contains('dk-btn') && n.tagName !== 'H1') n.classList.add('dk-btn');
      } else if (a.href) {
        n = el('a', 'dk-btn dk-bar-act' + (a.cls ? ' ' + a.cls : ''), a.label);
        n.href = a.href;
      } else {
        n = button(a.label, 'dk-bar-act' + (a.primary ? ' dk-primary' : '') + (a.cls ? ' ' + a.cls : ''));
      }
      if (a.id && !a.el) n.id = a.id;
      if (a.name) n.setAttribute('aria-label', a.name);
      if (a.title) n.title = a.title;
      else if (a.name && !n.title) n.title = a.name;
      if (a.pressed != null) n.setAttribute('aria-pressed', String(!!a.pressed));
      n.setAttribute('data-dk-bar-item', a.id || a.label || '');
      if (a.run) n.addEventListener('click', function (e) { a.run(n, e); });
      if (a.proxy) proxyOf(n, a.proxy);
      return n;
    }
    function proxyOf(n, p) {
      var ATTRS = ['aria-expanded', 'aria-pressed', 'disabled', 'hidden'];
      function copy() {
        ATTRS.forEach(function (k) {
          if (p.hasAttribute(k)) n.setAttribute(k, p.getAttribute(k)); else n.removeAttribute(k);
        });
        // closed again with the focus lost (the page gave it back to its own button, which is not drawn): ours
        var a = document.activeElement;
        if (n.getAttribute('aria-expanded') === 'false' && n.__dkOpen && (!a || a === document.body || a === p))
          try { n.focus({preventScroll: true}); } catch (e) {}
        n.__dkOpen = n.getAttribute('aria-expanded') === 'true';
      }
      n.addEventListener('click', function () { p.click(); });
      copy();
      if (window.MutationObserver) {
        var mo = new MutationObserver(copy);
        mo.observe(p, {attributes: true, attributeFilter: ATTRS});
        watchers.push(function () { mo.disconnect(); });
      }
    }
    var overflow = null, extra = [];
    function fit() {
      // at most two page actions in the row: the rest under a ⋯ of the bar's own
      var list = A.filter.call(acts.children, function (n) { return n !== overflow; });
      extra = list.slice(2);
      list.forEach(function (n, i) { n.classList.toggle('dk-bar-over', i >= 2); });
      if (extra.length && !overflow) {
        overflow = button('⋯', 'dk-bar-act dk-bar-overflow', 'More');
        overflow.setAttribute('data-dk-bar-item', 'overflow');
        overflow.addEventListener('click', function () {
          var box = el('div', 'dk-bar-overlist');
          extra.forEach(function (x) {
            var c = button(x.getAttribute('aria-label') || x.textContent.trim(), '', x.title || '');
            if (x.disabled) c.disabled = true;
            c.addEventListener('click', function () { s.close('used'); x.click(); });
            box.appendChild(c);
          });
          var s = sheet({title: 'More', content: box});
        });
      }
      if (overflow) {
        if (extra.length) acts.appendChild(overflow);
        else if (overflow.parentNode) overflow.parentNode.removeChild(overflow);
      }
    }
    api.add = function (a, oo) {
      oo = oo || {};
      var n = make(a);
      if (a.id) api.items[a.id] = n;
      if (oo.lead) lead.appendChild(n);
      else if (oo.end) end.insertBefore(n, gearBtn && gearBtn.parentNode === end ? gearBtn : null);
      else { acts.insertBefore(n, oo.first ? acts.firstChild : null); fit(); }   // first: review lane F2's Add door
      return n;
    };
    api.remove = function (id) {
      var n = api.items[id];
      if (n && n.parentNode) n.parentNode.removeChild(n);
      delete api.items[id];
      fit();
    };
    api.get = function (id) { return api.items[id] || null; };
    api.setTitle = setTitle;
    api.setSub = setSub;
    api.setBack = setBack;
    api.height = function () { return b.getBoundingClientRect().height; };

    /* ⚙: the page's gear (lib/pagesettings.js), pressed through its handle; drawn while one is mounted */
    var gearBtn = null;
    if (o.gear !== false) {
      gearBtn = button('⚙', 'dk-bar-gear', 'Settings of this page: how it looks, how it reads, how it plays');
      gearBtn.setAttribute('aria-label', 'Settings of this page');
      gearBtn.setAttribute('aria-haspopup', 'dialog');
      gearBtn.setAttribute('aria-expanded', 'false');
      gearBtn.setAttribute('data-parseh-gear', '');
      gearBtn.setAttribute('data-dk-bar-item', 'gear');
      var offToggle = null;
      var gearSync = function () {
        var g = window.ParsehGear && ParsehGear.mounted && ParsehGear.mounted();
        gearBtn.hidden = !g;
        if (offToggle) { try { offToggle(); } catch (e) {} offToggle = null; }
        if (g && g.onToggle) offToggle = g.onToggle(function (open) {
          gearBtn.setAttribute('aria-expanded', String(!!open));
          if (!open) setTimeout(function () {
            var a = document.activeElement;
            if (!a || a === document.body || a === g.button) try { gearBtn.focus({preventScroll: true}); } catch (e) {}
          }, 0);
        });
      };
      gearBtn.addEventListener('click', function () {
        var g = window.ParsehGear && ParsehGear.mounted && ParsehGear.mounted();
        if (g) g.toggle();
      });
      end.appendChild(gearBtn);
      gearSync();
      document.addEventListener('parseh:gear', gearSync);
      watchers.push(function () { document.removeEventListener('parseh:gear', gearSync); if (offToggle) offToggle(); });
      api.gear = gearBtn;
    }

    setBack(o.back);
    setTitle(o.title);
    if (o.sub) setSub(o.sub);
    (o.lead || []).forEach(function (a) { api.add(a, {lead: true}); });
    (o.actions || []).forEach(function (a) { api.add(a); });
    if (o.more) api.add(o.more, {end: true});

    // where it goes
    if (pl.into) pl.into.insertBefore(b, pl.into.firstChild);
    else if (pl.before) pl.before.parentNode.insertBefore(b, pl.before);
    else (document.body || root).insertBefore(b, (document.body || root).firstChild);
    root.classList.add('dk-barred');
    root.classList.toggle('dk-bar-sticky', !inside);   // a bar of its own at the top: what is scrolled to stops under it

    /* the title large on the page (a shelf's h1): the bar's own drawn once that one has gone under the bar */
    function bigSync(shown) {
      b.classList.toggle('dk-bar-quiet', !!shown);
      if (shown) tnode.setAttribute('aria-hidden', 'true'); else tnode.removeAttribute('aria-hidden');
    }
    /* review mend (P7): the page's large title may change (Settings: the list's h1, then a section's h2), so
       bar.setBig(el | null) watches another one, or none (the bar's title drawn at once) */
    var io = null;
    function setBig(n) {
      if (io) { io.disconnect(); io = null; }
      if (!n || !window.IntersectionObserver) { bigSync(false); return; }
      io = new IntersectionObserver(function (es) {
        var e = es[es.length - 1];
        bigSync(e.isIntersecting);
      }, {rootMargin: '-' + Math.round(api.height() || 56) + 'px 0px 0px 0px', threshold: 0});
      io.observe(n);
      bigSync(true);
    }
    api.setBig = setBig;
    if (o.big) setBig(o.big);
    watchers.push(function () { if (io) io.disconnect(); });
    // its height, for what sticks under it
    function sizeVar() { root.style.setProperty('--dk-bar-h', Math.round(api.height()) + 'px'); }
    sizeVar();
    if (window.ResizeObserver) {
      var ro = new ResizeObserver(sizeVar);
      ro.observe(b, {box: 'border-box'});                // its padding too: the clock's strip comes after the page
      watchers.push(function () { ro.disconnect(); });
    }
    api.destroy = function () {
      watchers.forEach(function (w) { try { w(); } catch (e) {} });
      if (b.parentNode) b.parentNode.removeChild(b);
      root.classList.remove('dk-barred', 'dk-bar-sticky');
      if (barNow === api) barNow = null;
    };
    barNow = api;
    fire('devkit:bar', {bar: api});
    return api;
  }
  bar.current = function () { return barNow && barNow.el.isConnected ? barNow : null; };

  /* ================= BARS THAT FOLD (section 4): on short, away while reading down, back on the way up ======= */
  // ONLY ONCE THE PERSON HAS TOUCHED THE PAGE (a0.8.8): a book opened on a paragraph's link, on a /later/ link or at its
  // saved place scrolls by itself, and that put the bar away -- the gear, the way back -- before anybody had read a line
  (function () {
    var lastY = window.scrollY, begun = false, HANDS = ['pointerdown', 'touchstart', 'wheel', 'keydown'];
    function hand(ev) {
      if (!ev.isTrusted) return;
      begun = true;
      HANDS.forEach(function (n) { window.removeEventListener(n, hand, true); });
    }
    HANDS.forEach(function (n) { window.addEventListener(n, hand, {capture: true, passive: true}); });
    window.addEventListener('scroll', function () {
      var y = window.scrollY;
      if (!begun) { lastY = y; return; }
      if (state.form !== 'short') { root.classList.remove('dk-folded'); lastY = y; return; }
      if (y > lastY + 8 && y > 40) root.classList.add('dk-folded');
      else if (y < lastY - 8 || y < 40) root.classList.remove('dk-folded');
      lastY = y;
    }, {passive: true});
  })();

  // syncpage.js says so once it has put the page's drafts aside (parseh:drafts-aside): the drafts stop writing
  var draftsAside = false;
  window.addEventListener('parseh:drafts-aside', function () { draftsAside = true; });
  window.addEventListener('parseh:drafts-kept', function () { draftsAside = false; });     // it could not: they go on

  /* ================= DRAFTS KEPT ON THE SERVER (section 3.5; lib/drafts.py) =================
     Devkit.draft(key, target, {delay, onRestore(value)}) -> {ready: Promise, save(), flush(), clear(), key}
     target: a field (input, textarea, contenteditable) or {get(), set(value)}.  Saved as it is typed (`delay` ms
     after the last key, 600 by default, never more than 1 s; never mid-composition), at once when the page is hidden
     or left; brought back on a reload, on a resume, and after the server was stopped and started again.  clear()
     when the work is saved or thrown away. */
  var DRAFTS = '/__drafts/';
  function draftUrl(key) { return DRAFTS + encodeURIComponent(key); }
  function draft(key, target, o) {
    o = o || {};
    var isField = target && target.nodeType === 1;
    var get = isField ? function () {
      var v = target.isContentEditable ? target.innerHTML : target.value;
      return typeof target.selectionStart === 'number' ? {text: v, sel: [target.selectionStart, target.selectionEnd]} : {text: v};
    } : target.get;
    var put = isField ? function (v) {
      if (v == null || typeof v.text !== 'string') return;
      if (target.isContentEditable) target.innerHTML = v.text; else target.value = v.text;
      if (v.sel && typeof target.setSelectionRange === 'function') try { target.setSelectionRange(v.sel[0], v.sel[1]); keepRange(target); } catch (e) {}
      target.dispatchEvent(new Event('input', {bubbles: true}));
    } : target.set;
    var delay = Math.min(o.delay || 600, 1000);
    var timer = null, dirty = false, lastSent = null, restoring = false;
    // every change made here counts one: a read of the server's copy that set out before a change came back after
    // it, and must not put the older copy over what the page has moved on to (the add flow's files lost, a0.7.1 fix C)
    var edits = 0;
    function same(a, b) { return JSON.stringify(a) === JSON.stringify(b); }
    function send(keepalive) {
      clearTimeout(timer); timer = null;
      // the page's drafts taken aside (syncpage.js, Look at theirs): nothing written again, not even on leaving --
      // a last send here would put back what was just moved out of the page's way (a0.7.1)
      if (draftsAside) { dirty = false; return Promise.resolve(false); }
      if (composingNow) { dirty = true; return Promise.resolve(false); }
      var v = get();
      var body = JSON.stringify({value: v});
      if (lastSent === body) { dirty = false; return Promise.resolve(true); }
      lastSent = body;
      dirty = false;
      var sent = fetch(draftUrl(key), {method: 'PUT', body: body, keepalive: !!keepalive && body.length < 60000,
                                   headers: {'Content-Type': 'application/json'}, credentials: 'same-origin'})
        .then(function (r) { if (!r.ok) { lastSent = null; dirty = true; } return r.ok; })
        .catch(function () { lastSent = null; dirty = true; return false; });
      // a read of the server's copy waits for the write in flight: else it may be answered with the copy before it
      // (a resume right after a hide: the hide's write still on its way, the older copy put over the page)
      var mine = inflight = sent.then(function (ok) { if (inflight === mine) inflight = null; return ok; });
      return mine;
    }
    var inflight = null;
    function schedule() {
      if (restoring) return;
      edits++;
      dirty = true;
      clearTimeout(timer);
      timer = setTimeout(send, delay);
    }
    function load() {
      var at = edits;
      return (inflight || Promise.resolve()).then(function () {
        return fetch(draftUrl(key), {credentials: 'same-origin', cache: 'no-store'});
      })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) {
          var d = j && j.draft;
          if (!d || dirty || edits !== at) return d ? d.value : null;
          lastSent = JSON.stringify({value: d.value});
          if (!same(d.value, get())) {
            restoring = true;
            try { put(d.value); } finally { restoring = false; }
            if (o.onRestore) o.onRestore(d.value);
            fire('devkit:draft', {key: key, restored: true});
          }
          return d.value;
        })
        .catch(function () { return null; });
    }
    if (isField) {
      target.addEventListener('input', function (e) { if (!e.isComposing) schedule(); });
      target.addEventListener('compositionend', function () { setTimeout(schedule, 0); });
    }
    function onHidden() { if (document.visibilityState === 'hidden' && (dirty || timer)) send(true); }
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'hidden') onHidden();
      else if (!dirty) load();                     // a resume: what the server holds, if nothing new was typed
    });
    window.addEventListener('pagehide', function () { if (dirty || timer) send(true); });
    var api = {key: key, ready: load(), save: schedule, flush: function () { return send(false); },
      /* LEAVING NEVER WAITS (a0.7.3, the owner's 2026-12-01: back and home did nothing for minutes while a draft's
         write waited on a busy server).  What is not yet written goes now; the promise answers at once when there is
         nothing to send, or when it fits a keepalive request (the browser carries those past the page's end), and
         otherwise after at most LEAVE_WAIT ms -- a big value (a video's transcript and prompt) that the browser would
         drop with the page.  What can be lost: the changes of the last LEAVE_WAIT ms of a value over 60 KB, when the
         server has not even taken the request in that time; everything written before (every 600 ms of typing) stays.
         A write already on its way is not waited for: the server has it, or will. */
      leave: function () {
        if (!(dirty || timer)) return Promise.resolve(true);
        var v = get();
        var small = JSON.stringify({value: v}).length < 60000;
        var sent = send(small);
        if (small) return Promise.resolve(true);
        return Promise.race([sent, new Promise(function (r) { setTimeout(function () { r(false); }, LEAVE_WAIT); })]);
      },
      clear: function () {
        clearTimeout(timer); timer = null; dirty = false; lastSent = null;
        // keepalive: a flow that is done clears its draft on the way out, and the page goes before the answer may
        return fetch(draftUrl(key), {method: 'DELETE', credentials: 'same-origin', keepalive: true})
          .then(function (r) { return r.ok; }, function () { return false; });
      },
      reload: load};
    drafts.push(api);
    return api;
  }
  /* every draft this page made, so that a way out (the bar's ←, ⌂, a flow's back) sends what each has not written */
  var drafts = [], LEAVE_WAIT = 300;
  /* LEAVE FOR href, AT ONCE: the drafts' last changes sent (keepalive, or LEAVE_WAIT ms at most), then the page goes;
     it never waits on an answer of the server (a0.7.3) */
  /* UP KEEPS ITS PLACE (a0.7.3): leave() loads the page above afresh (never history.back()), which would start it at
     its top -- a note's ← would lose the seam it was written in.  So every page remembers how far it was scrolled
     when it is left, and the page leave() goes to scrolls back there once it has arrived, unless the reader has
     already moved it. */
  var PLACE = 'dk-place:', UP = 'dk-up';
  function session(k, v) {
    try {
      if (v === undefined) return sessionStorage.getItem(k);
      if (v === null) sessionStorage.removeItem(k); else sessionStorage.setItem(k, v);
    } catch (e) { return null; }
  }
  addEventListener('pagehide', function () { session(PLACE + location.pathname, String(Math.round(scrollY))); });
  (function back() {
    if (session(UP) !== location.pathname) return;
    session(UP, null);
    var y = +session(PLACE + location.pathname) || 0, moved = false;
    if (!y) return;
    ['wheel', 'touchstart', 'keydown'].forEach(function (t) {
      addEventListener(t, function () { moved = true; }, {once: true, passive: true});
    });
    var put = function () { if (!moved && Math.abs(scrollY - y) > 2) scrollTo(0, y); };
    if (document.readyState === 'complete') put(); else addEventListener('load', put, {once: true});
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(put);
    setTimeout(put, 600);
  })();
  function leave(href) {
    try { session(UP, new URL(href, location.href).pathname); } catch (e) { /* a bad address goes as it is */ }
    var dirty = drafts.filter(function (d) { return d.leave; });
    var go = function () { location.href = href; };
    if (!dirty.length) { go(); return Promise.resolve(); }
    return Promise.race([Promise.all(dirty.map(function (d) { return d.leave().catch(function () {}); })),
                         new Promise(function (r) { setTimeout(r, LEAVE_WAIT); })]).then(go, go);
  }
  // every draft kept (for a page that offers "drafts kept on this device")
  draft.list = function () {
    return fetch(DRAFTS, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); });
  };

  /* ================= PROGRESS FOR LONG WORK (section 3.11) =================
     Devkit.progress(box, {key, poll(id) -> Promise<{state:'running'|'done'|'failed', done, total, line}>, every,
                           note, onEnd(st)}) -> {track(id), stop(), id()}
     Drawn from the server's state, never the page's memory: the task's id is kept as a draft under `key`, so after the
     background, a kill or a reopened page the same call finds it again and goes on polling; a resume polls at once.
     When the task ends the id stays in the draft until onEnd(st) -- which may answer a promise -- is done. */
  // A live meter for work which the server already tracks, with no page draft or extra request.
  function meter(box) {
    box.classList.add('dk-progress');
    box.setAttribute('data-dkit', '');
    var bar = el('progress'), line = el('div', 'dk-progress-line');
    line.setAttribute('role', 'status');
    line.setAttribute('aria-live', 'polite');
    box.appendChild(bar);
    box.appendChild(line);
    return function (done, total, words) {
      bar.max = total || 1;
      if (total) bar.value = Math.min(done || 0, total); else bar.removeAttribute('value');
      if (line.textContent !== words) line.textContent = words;
      bar.setAttribute('aria-label', words);
    };
  }

  function progress(box, o) {
    o = o || {};
    var paint = meter(box);
    var note = el('div', 'dk-progress-note', o.note || 'If the network goes, the work goes on; this line catches up when it is back.');
    box.appendChild(note);
    box.hidden = true;
    var id = null, ended = null, timer = null, every = o.every || 1500;
    // `ended`: the task that has just ended, its id kept in the draft until onEnd's own record is written -- never
    // tracked again from it (a resume reads the draft back)
    var kept = draft(o.key, {get: function () { return {id: id != null ? id : ended}; },
                             set: function (v) { if (v && v.id != null && id == null && v.id !== ended) api.track(v.id, true); }});
    function tick() {
      clearTimeout(timer); timer = null;
      if (id == null) return;
      var mine = id;
      Promise.resolve(o.poll(id)).then(function (st) {
        if (mine !== id || !st) return;
        var total = st.total || 0;
        var words = st.line || (total ? Math.round(100 * (st.done || 0) / total) + ' %' : '');
        paint(st.done, total, words);
        box.setAttribute('data-state', st.state || 'running');
        if (st.state === 'done' || st.state === 'failed') {
          // the id is kept until what onEnd keeps has been written (a0.7.5, point 6: cleared at once, a page reopened
          // before the page's own draft held the result found neither, and asked for the work a second time).
          // onEnd may answer a promise: its end is waited for, 5 s at most
          ended = id; id = null;
          var end = null;
          try { end = o.onEnd ? o.onEnd(st) : null; } catch (e) { console.error(e); }
          var clear = function () { if (id == null && ended === mine) { ended = null; kept.clear(); } };
          Promise.race([Promise.resolve(end), new Promise(function (r) { setTimeout(r, 5000); })]).then(clear, clear);
          say(words);
          return;
        }
        timer = setTimeout(tick, every);
      }, function () { paint(0, 0, o.away || 'Waiting for an answer…'); timer = setTimeout(tick, every * 2); });
    }
    var api = {
      track: function (newId, fromDraft) {
        id = newId; ended = null; box.hidden = false;
        if (!fromDraft) kept.flush();
        tick();
      },
      stop: function () { clearTimeout(timer); id = null; ended = null; kept.clear(); box.hidden = true; },
      id: function () { return id; },
      ready: kept.ready
    };
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible' && id != null) tick(); });
    return api;
  }

  /* ================= A FILE FROM THE DEVICE, SENT IN (3B) =================
     Devkit.upload(file, door, {key, onProgress(done, total)}) -> Promise<the door's answer>
     The file is the body of a POST to `door` (?name=<its name> added), streamed, never read into the page: what
     the film door and the add flows' /__add/file take.  While it goes, the draft `key` says so ({name, size,
     state: 'sending'}); once in, it holds the answer ({state: 'in', answer}).  A page opened again finds it with
     Devkit.upload.check(key): 'in' with the answer, or 'lost' -- the page that was sending it is gone, and so is
     the half copy (the server throws a .part away) -- whose line is Devkit.upload.lostLine(name). */
  function upload(file, door, o) {
    o = o || {};
    var key = o.key;
    function keep(v) {
      if (!key) return Promise.resolve();
      return fetch(draftUrl(key), {method: 'PUT', body: JSON.stringify({value: v}), credentials: 'same-origin',
                                   headers: {'Content-Type': 'application/json'}}).catch(function () {});
    }
    if (door === '/youtube/api/film') return pieces(file, door, o, keep);
    var url = door + (door.indexOf('?') < 0 ? '?' : '&') + 'name=' + encodeURIComponent(o.name || file.name || 'file');
    return keep({name: file.name, size: file.size, state: 'sending', door: door, at: Date.now()}).then(function () {
      return new Promise(function (resolve, reject) {
        var x = new XMLHttpRequest();
        x.open('POST', url);
        x.withCredentials = true;
        x.setRequestHeader('Content-Type', 'application/octet-stream');
        if (x.upload) x.upload.onprogress = function (e) { if (o.onProgress) o.onProgress(e.loaded, e.lengthComputable ? e.total : file.size); };
        x.onload = function () {
          var j = null;
          try { j = JSON.parse(x.responseText); } catch (e) {}
          if (x.status >= 200 && x.status < 300 && j && j.ok !== false) {
            keep({name: file.name, size: file.size, state: 'in', door: door, answer: j}).then(function () { resolve(j); });
          } else {
            var why = (j && j.error) || ('the file could not be sent (' + x.status + ')');
            if (key) fetch(draftUrl(key), {method: 'DELETE', credentials: 'same-origin'}).catch(function () {});
            reject(new Error(why));
          }
        };
        x.onerror = x.onabort = function () {
          reject(new Error(upload.lostLine(file.name)));
        };
        x.send(file);
      });
    });
  }
  /* A FILM, SENT IN PIECES (a0.7.5 P4.2; youtube/lib/filmdoor.py begin/have/piece): each piece PUT at the offset
     Parseh says it has, so a cut -- Parseh restarted, the page in the background -- costs nothing sent twice: the
     page asks where it stopped and goes on, for as long as PIECES_PATIENCE ms of failures in a row.  The same file
     chosen again after the page itself was closed goes on with the send that has most of it. */
  var PIECE = 4 << 20, PIECES_PATIENCE = 180000;
  function pieces(file, door, o, keep) {
    var size = file.size, up = null, failingSince = 0;
    function j(r) {
      return r.json().catch(function () { return {}; }).then(function (a) {
        if (!r.ok || a.ok === false) { var e = new Error(a.error || ('the file could not be sent (' + r.status + ')')); e.said = true; throw e; }
        return a;
      });
    }
    function again(err) {
      // a refusal in words ends it; a cut (no answer at all) is asked about again, a little later each time
      if (err && err.said) throw err;
      var now = Date.now();
      if (!failingSince) failingSince = now;
      if (now - failingSince > PIECES_PATIENCE) throw new Error(upload.lostLine(file.name));
      return new Promise(function (r) { setTimeout(r, Math.min(5000, 500 + (now - failingSince) / 4)); })
        .then(function () { return fetch(door + '/have?up=' + up, {credentials: 'same-origin', cache: 'no-store'}).then(j); })
        .then(function (st) { failingSince = 0; return st.done ? send(size) : send(st.have); }, again);
    }
    function send(off) {
      if (o.onProgress) o.onProgress(off, size);
      var body = file.slice(off, Math.min(size, off + PIECE));
      return fetch(door + '/piece?up=' + up + '&offset=' + off, {method: 'PUT', body: body, credentials: 'same-origin',
                                                                 headers: {'Content-Type': 'application/octet-stream'}})
        .then(j).then(function (a) {
          failingSince = 0;
          if (a.done) return a;
          return send(a.have);
        }, again);
    }
    return fetch(door + '/begin', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                                   body: JSON.stringify({name: o.name || file.name || 'file', bytes: size})})
      .then(j).then(function (b) {
        up = b.up;
        return keep({name: file.name, size: size, state: 'sending', door: door, up: up, at: Date.now()})
          .then(function () { return send(b.have || 0); });
      }).then(function (a) {
        if (o.onProgress) o.onProgress(size, size);
        return keep({name: file.name, size: size, state: 'in', door: door, answer: a}).then(function () { return a; });
      });
  }
  upload.lostLine = function (name) { return (name || 'The file') + ' did not finish copying in; choose it again.'; };
  upload.check = function (key) {
    return fetch(draftUrl(key), {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var v = j && j.draft && j.draft.value;
        if (!v) return {state: 'none'};
        if (v.state === 'in') return {state: 'in', name: v.name, size: v.size, answer: v.answer};
        fetch(draftUrl(key), {method: 'DELETE', credentials: 'same-origin'}).catch(function () {});
        return {state: 'lost', name: v.name, size: v.size, line: upload.lostLine(v.name)};
      }, function () { return {state: 'none'}; });
  };

  /* ================= AN ADD LEFT HALF WAY, ON ITS SHELF (3B, the owner's decision 1) =================
     A flow keeps its draft under add:<kind> with {title, step, at, of, href, token}; the shelf it fills shows a card
     "Adding: <title> — step 6 · The answer" (at: the step's name; review lane G) with Continue and Discard, first in the shelf.  Drawn by the kit on the four
     shelves, so no shelf page has to know the flows. */
  var HALFWAY = {'/m/books/': ['book'], '/m/videos/': ['video'], '/studio/': ['doc'], '/exercises/': ['deck']};
  function halfway(kinds, into) {
    return fetch(DRAFTS, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var keys = ((j && j.drafts) || []).map(function (d) { return d.key; })
          .filter(function (k) { return kinds.indexOf(k.replace(/^add:/, '')) >= 0 && /^add:/.test(k); });
        return Promise.all(keys.map(function (k) {
          return fetch(draftUrl(k), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); })
            .then(function (d) { return {key: k, v: d && d.draft && d.draft.value}; });
        }));
      }).then(function (got) {
        var cards = [];
        (got || []).forEach(function (g) {
          var v = g.v;
          if (!v || !v.href || !v.step) return;
          if (v.data && v.data.finished) return;   // an add that is over is not half way (a0.7.5)
          var card = el('div', 'dk-halfway');
          card.setAttribute('data-halfway', g.key);
          var t = el('div', 'dk-halfway-what');
          // review lane G (E2): the step by its name, as the flow's head says it ("step 4 · The transcript")
          t.textContent = 'Adding: ' + (v.title || 'something') + ' — step ' + v.step + (v.at ? ' · ' + v.at : ' of ' + v.of);
          var row = el('div', 'dk-halfway-row');
          var go = button('Continue', 'dk-primary', 'Continue adding ' + (v.title || ''));
          go.addEventListener('click', function () { location.href = v.href; });
          var drop = button('Discard', '', 'Discard this add');
          drop.addEventListener('click', function () {
            dialog({title: 'Discard this add?', text: 'What was chosen and typed for ' + (v.title || 'it') +
                    ' goes; nothing on the shelf changes.', ok: 'Discard', cancel: 'Keep it'}).then(function (yes) {
              if (!yes) return;
              var all = [fetch(draftUrl(g.key), {method: 'DELETE', credentials: 'same-origin'})];
              (v.tokens || (v.token ? [v.token] : [])).forEach(function (tk) {
                all.push(fetch('/__add/file/' + tk, {method: 'DELETE', credentials: 'same-origin'}));
              });
              (v.drafts || []).forEach(function (k2) { all.push(fetch(draftUrl(k2), {method: 'DELETE', credentials: 'same-origin'})); });
              Promise.all(all).then(function () { card.remove(); say('Discarded.'); }, function () {});
            });
          });
          row.appendChild(go); row.appendChild(drop);
          card.appendChild(t);
          if (v.data && v.data.job && v.data.job.id) halfwayJob(card, v.data.job);    // 4B: the job's line
          card.appendChild(row);
          cards.push(card);
        });
        if (cards.length) {
          var box = into || document.querySelector('main') || document.body;
          var at = box.querySelector('h1, .m-h1, .m-title');
          cards.reverse().forEach(function (c) {
            if (at && at.parentNode === box) box.insertBefore(c, at.nextSibling); else box.insertBefore(c, box.firstChild);
          });
        }
        return cards.length;
      }).catch(function () { return 0; });
  }
  function halfwayHere() {
    var kinds = HALFWAY[location.pathname];
    if (!kinds) return;
    var run = function () { halfway(kinds); };
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', run); else run();
  }
  halfwayHere();

  /* A BIG FIELD WITH THE KEYBOARD UP: its tools above it stay in view with it (the field is kept short enough by
     devkit.css), so the screen shows the tools, the field and the Next bar -- never the field alone */
  function bigInView() {
    var a = document.activeElement, big = a && a.closest && a.closest('.dk-bigfield');
    if (!big || !state.kb || state.form === 'short') return;
    try { big.scrollIntoView({block: 'start'}); } catch (e) {}
  }
  document.addEventListener('devkit:keyboard', function () { setTimeout(bigInView, 60); });
  document.addEventListener('focusin', function () { setTimeout(bigInView, 120); });

  /* ================= A DOCUMENT'S ⋯ SHEET: MAKE A COPY (3B) =================
     Today's Duplicate, on a device: one tap in the document's ⋯ sheet, then "A copy, <title> (2)" with Open it.
     Drawn by the kit on a studio document's page (body[data-page=doc]) until 3D's page has a ⋯ of its own, which
     takes this action over (it is Devkit.copyDoc). */
  function copyDoc(id) {
    return fetch('/studio/api/docs/' + encodeURIComponent(id) + '/duplicate', {method: 'POST', credentials: 'same-origin'})
      .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || 'The copy could not be made.'); return j.meta || j; }); });
  }
  function docMore() {
    var b = document.body;
    var m = /^\/studio\/doc\/([a-z0-9\-]+)\/?$/.exec(location.pathname);
    if (!b || b.getAttribute('data-page') !== 'doc' || !m || document.querySelector('.dk-docmore')) return;
    var bar = document.querySelector('.toolbar .navstack') || document.querySelector('.toolbar');
    if (!bar) return;
    var more = button('⋯', 'dk-docmore', 'More');
    more.setAttribute('aria-label', 'More');
    more.addEventListener('click', function () {
      // the review's lane C (B4): "Linked from" is here, and only when something links to this document
      var bl = document.getElementById('btn-backlinks');
      var nLinks = bl ? +((/\((\d+)\)/.exec(bl.textContent) || [0, 0])[1]) : 0;
      var links = nLinks ? [{label: '↩ Linked from (' + nLinks + ')', run: function (s) {
        s.close('used'); setTimeout(function () { bl.click(); }, 0);
      }}] : [];
      var sh = sheet({title: 'This document', content: '<p class="dk-say" aria-live="polite"></p>', actions: links.concat([
        {label: 'Make a copy', run: function (s) {
          var said = s.body.querySelector('.dk-say');
          said.textContent = 'Making a copy…';
          copyDoc(m[1]).then(function (meta) {
            said.textContent = 'A copy, ' + (meta.title || '') + '.';
            var open = button('Open it', 'dk-primary dk-copyopen', 'Open the copy');
            open.addEventListener('click', function () { location.href = '/studio/doc/' + encodeURIComponent(meta.id); });
            said.appendChild(document.createTextNode(' ')); said.appendChild(open);
            say('A copy was made.');
          }, function (e) { said.textContent = e.message; });
        }}])});
      /* review mend (P10): the sheet's entries are its BODY, a list of rows (the kit's dk-menu, as a select bar's
         More), not buttons at its foot under an empty body.  ✎ Edit and PDF… are added to the foot by their own
         pieces (docEdit, pdfHooks) just after it opens: all are gathered here once they are in */
      setTimeout(function () {
        if (!sh || !sh.el || !sh.el.isConnected) return;
        var foot = sh.el.querySelector('.dk-sheet-foot');
        if (!foot) return;
        var ul = el('ul', 'dk-menu dk-docmore-list');
        A.slice.call(foot.querySelectorAll('button, a')).forEach(function (b) {
          var li = el('li'); b.classList.remove('dk-primary'); li.appendChild(b); ul.appendChild(li);
        });
        if (!ul.children.length) return;
        sh.body.insertBefore(ul, sh.body.firstChild);
        foot.hidden = true;
      }, 120);
    });
    bar.appendChild(more);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', docMore); else docMore();

  /* ================= THE EDITOR'S WAY IN, AND ITS HALF-WRITTEN WORK (3D, decisions 6 and 8) =================
     On a studio document's page: ✎ Edit in the mobile bar and in its ⋯ sheet, the editor opened at the words that
     are at the top of the page (?line=).  On that page and on the documents' shelf (/studio/): a card for each text
     typed in the editor and not saved -- "Changes not saved yet · kept 3 minutes ago" with Continue, Save them and
     Throw them away (the draft lib/drafts.py keeps under editor:<the document's address>). */
  function editUrl(docPath, line) { return docPath + '/edit' + (line != null ? '?line=' + line : ''); }
  function topLine() {
    var all = document.querySelectorAll('[data-src-line]');
    for (var k = 0; k < all.length; k++) { var r = all[k].getBoundingClientRect(); if (r.height && r.bottom > 60) return +all[k].getAttribute('data-src-line'); }
    return null;
  }
  function docEdit() {
    var b = document.body;
    var m = /^\/studio\/doc\/([a-z0-9\-]+)\/?$/.exec(location.pathname);
    if (!b || b.getAttribute('data-page') !== 'doc' || !m || document.querySelector('.dk-docedit')) return;
    var path = '/studio/doc/' + m[1];
    var bar = document.querySelector('header.m-topbar');
    var go = function () { location.href = editUrl(path, topLine()); };
    if (bar) {
      // the ✎ alone on a phone upright (its word would push the bar onto a second row); "✎ Edit" from medium up
      var ed = button('', 'dk-docedit', 'Edit this document');
      ed.innerHTML = '✎<span class="dk-docedit-word"> Edit</span>';
      ed.setAttribute('aria-label', 'Edit');
      ed.addEventListener('click', go);
      var at = bar.querySelector('.m-theme');
      bar.insertBefore(ed, at || null);
    }
    var more = document.querySelector('.dk-docmore');
    if (more) more.addEventListener('click', function () {
      setTimeout(function () {
        var sh = document.querySelectorAll('.dk-sheet[data-dkit].dk-in');
        var foot = sh.length && sh[sh.length - 1].querySelector('.dk-sheet-foot');
        if (!foot || foot.querySelector('.dk-docmore-edit')) return;
        var e2 = button('✎ Edit', 'dk-docmore-edit', 'Edit this document');
        e2.addEventListener('click', go);
        foot.appendChild(e2);              // after Make a copy, the sheet's own first action
      }, 0);
    });
    unsaved([path]);
  }
  function ago(sec) {
    sec = Math.max(0, Math.round(sec));
    if (sec < 60) return 'kept just now';
    var mn = Math.round(sec / 60);
    if (mn < 60) return 'kept ' + mn + ' minute' + (mn === 1 ? '' : 's') + ' ago';
    var h = Math.round(mn / 60);
    if (h < 48) return 'kept ' + h + ' hour' + (h === 1 ? '' : 's') + ' ago';
    return 'kept ' + Math.round(h / 24) + ' days ago';
  }
  // paths: the documents to look for (a document's page), or null for every studio document (the shelf)
  function unsaved(paths, into) {
    return fetch(DRAFTS, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var now = (j && j.now) || Date.now() / 1000;
        var list = ((j && j.drafts) || []).filter(function (d) {
          var k = d.key.replace(/^editor:/, '');
          return /^editor:\/studio\/doc\/[a-z0-9\-]+$/.test(d.key) && (!paths || paths.indexOf(k) >= 0);
        });
        return Promise.all(list.map(function (d) {
          return fetch(draftUrl(d.key), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); })
            .then(function (x) { return {key: d.key, at: d.at, v: x && x.draft && x.draft.value, now: now}; });
        }));
      }).then(function (got) {
        var cards = [];
        (got || []).forEach(function (g) {
          if (!g.v || typeof g.v.text !== 'string') return;
          var path = g.key.replace(/^editor:/, ''), id = path.split('/').pop();
          var card = el('div', 'dk-halfway dk-unsaved');
          card.setAttribute('data-unsaved', path);
          var t = el('div', 'dk-halfway-what');
          var name = paths ? '' : ((/^title:[ \t]*(.+)$/m.exec(g.v.text.slice(0, 600)) || [])[1] || id) + ': ';
          t.textContent = name + 'Changes not saved yet · ' + ago(g.now - (g.at || g.now));
          var say1 = el('p', 'dk-halfway-say');
          say1.setAttribute('aria-live', 'polite');
          var row = el('div', 'dk-halfway-row');
          var go = button('Continue', 'dk-primary', 'Continue writing');
          go.addEventListener('click', function () { location.href = editUrl(path); });
          var keep = button('Save them', '', 'Save the changes');
          keep.addEventListener('click', function () {
            say1.textContent = 'Saving…';
            fetch('/studio/api/docs/' + encodeURIComponent(id), {credentials: 'same-origin', cache: 'no-store'})
              .then(function (r) { return r.json(); }).then(function (cur) {
                return fetch('/studio/api/docs/' + encodeURIComponent(id), {method: 'PUT', credentials: 'same-origin',
                  headers: {'Content-Type': 'application/json'},
                  body: JSON.stringify({markdown: g.v.text, since: cur.names_mark || ''})});
              }).then(function (r) {
                if (r.status === 409) { say1.textContent = 'Its new name is used by another document: Continue, and give it another.'; return; }
                if (!r.ok) throw new Error('The changes could not be saved (' + r.status + ').');
                return fetch(draftUrl(g.key), {method: 'DELETE', credentials: 'same-origin'}).then(function () {
                  card.remove(); say('Saved.');
                  if (paths) location.reload();
                });
              }).catch(function (e) { say1.textContent = e.message; });
          });
          var drop = button('Throw them away', '', 'Throw away the changes');
          drop.addEventListener('click', function () {
            dialog({title: 'Throw away the changes?', text: 'What was typed since the last save goes; the document stays as it was saved.',
                    ok: 'Throw them away', cancel: 'Keep them'}).then(function (yes) {
              if (!yes) return;
              Promise.all([fetch(draftUrl(g.key), {method: 'DELETE', credentials: 'same-origin'}),
                           fetch(draftUrl('llm:' + g.key), {method: 'DELETE', credentials: 'same-origin'})])
                .then(function () { card.remove(); say('Thrown away.'); }, function () {});
            });
          });
          row.appendChild(go); row.appendChild(keep); row.appendChild(drop);
          card.appendChild(t); card.appendChild(row); card.appendChild(say1);
          cards.push(card);
        });
        if (cards.length) {
          var box = into || document.querySelector('main') || document.querySelector('#sheet') || document.body;
          if (box.id === 'sheet' && box.parentNode) { cards.forEach(function (c) { box.parentNode.insertBefore(c, box); }); }
          else {
            var at = box.querySelector('h1, .m-h1, .m-title');
            cards.reverse().forEach(function (c) {
              if (at && at.parentNode === box) box.insertBefore(c, at.nextSibling); else box.insertBefore(c, box.firstChild);
            });
          }
        }
        return cards.length;
      }).catch(function () { return 0; });
  }
  function editorWays() {
    docEdit();
    if (location.pathname === '/studio/' && document.body && !document.querySelector('.dk-unsaved')) unsaved(null);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', editorWays); else editorWays();

  /* A NOTE IN A SEAM IS EDITED ON A PAGE OF ITS OWN (3D, decision 8): the reader's and the player's note viewer put the
     studio's editor in their frame (ntShow(…, 'edit')); in the app mode that address is opened as the page itself,
     full screen, and back returns to the reader or the player, which keeps its place. */
  function notesAsPages() {
    var box = document.getElementById('ntbox');
    if (!box) return;
    new MutationObserver(function () {
      var f = document.getElementById('ntframe');
      var url = f && f.getAttribute('src');
      if (!url || !/\/notes\/doc\/[^\/]+\/edit$/.test(url)) return;
      f.setAttribute('src', 'about:blank');
      var close = document.getElementById('ntclose') || box.querySelector('[data-x="close"], .ntclose');
      if (close) close.click();
      location.href = url;
    }).observe(box, {childList: true, subtree: true, attributes: true, attributeFilter: ['src']});
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', notesAsPages); else notesAsPages();

  /* ================= A FILE FROM THE DEVICE (3C) =================
     Devkit.pickFile(accept, {capture}) -> Promise<File|null>: ParsehBridge.pickFile (the app's chooser, the camera
     with `capture`), else the page's own <input type=file>. */
  function pickFile(accept, o) {
    o = o || {};
    var B = window.ParsehBridge;
    if (B && B.pickFile) return Promise.resolve(B.pickFile(accept || '', false, o)).then(function (l) { return (l && l[0]) || null; });
    return new Promise(function (resolve) {
      var inp = el('input'); inp.type = 'file'; inp.accept = accept || ''; inp.hidden = true;
      if (o.capture) inp.setAttribute('capture', o.capture);
      inp.addEventListener('change', function () { resolve((inp.files && inp.files[0]) || null); inp.remove(); });
      inp.addEventListener('cancel', function () { resolve(null); inp.remove(); });
      document.body.appendChild(inp); inp.click();
    });
  }
  function clock(s) { s = Math.max(0, Math.round(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }

  /* ================= THE RECORDER (3C, kit item 5) =================
     Devkit.record({title, key, onState(state), choose: true}) -> Promise<File|null>
     A sheet: Ready (a 96 px Record, the permission line) -> Recording (the time, a level, a 96 px Stop) -> Recorded
     (Listen, Record again, Use it).  MediaRecorder in the page, KEPT AS THE DEVICE RECORDS IT (WebM/Opus on Android's
     WebView, MP4/AAC where that is what it makes; no ffmpeg).  Sent to the background while recording, it stops and
     keeps what was recorded; killed before the stop, it is lost, and the next recorder under the same `key` says so
     (a draft "rec:<key>" marks a recording under way).  Refused: the line about Android's settings, and Choose a file. */
  var REC_TYPES = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4;codecs=mp4a.40.2', 'audio/mp4', 'audio/ogg;codecs=opus'];
  function record(o) {
    o = o || {};
    var mark = 'rec:' + (o.key || 'any');
    return new Promise(function (resolve) {
      var c = el('div', 'dk-rec');
      var line = el('p', 'dk-rec-line');
      var time = el('div', 'dk-rec-time', '0:00');
      var meter = el('div', 'dk-rec-meter'); var lvl = el('span'); meter.appendChild(lvl);
      var big = button('● Record', 'dk-rec-big dk-primary', 'Record');
      big.setAttribute('data-dk', 'rec');
      var audio = el('audio'); audio.controls = true; audio.className = 'dk-rec-audio';
      var again = button('Record again', '', 'Record again'); again.setAttribute('data-dk', 'again');
      var pickB = button('Choose a file', '', 'Choose a recording file'); pickB.setAttribute('data-dk', 'recfile');
      var note = el('p', 'dk-rec-note');
      c.appendChild(line); c.appendChild(time); c.appendChild(meter); c.appendChild(big);
      c.appendChild(audio); c.appendChild(again); c.appendChild(note); c.appendChild(pickB);
      var st = '', stream = null, rec = null, chunks = [], t0 = 0, tick = null, actx = null, raf = null, blob = null, made = null, done = false;
      var useA = {label: 'Use it', primary: true, run: function () { finishWith(made); }};
      var sh = sheet({title: o.title || 'Record', content: c, actions: [useA], onClose: function () { stopAll(); end(null); }});
      sh.el.classList.add('dk-recorder');
      var useB = useA.button; useB.setAttribute('data-dk', 'use');
      function end(v) { if (done) return; done = true; fetch(draftUrl(mark), {method: 'DELETE', credentials: 'same-origin'}).catch(function () {}); resolve(v); }
      function finishWith(f) { end(f); sh.close('used'); }
      function show(s, why) {
        st = s; c.setAttribute('data-state', s); sh.el.setAttribute('data-rec', s);
        time.hidden = meter.hidden = s !== 'recording' && s !== 'recorded';
        meter.hidden = s !== 'recording';
        audio.hidden = again.hidden = s !== 'recorded';
        useB.hidden = s !== 'recorded';
        big.hidden = s === 'recorded' || s === 'refused';
        pickB.hidden = s !== 'refused' && s !== 'ready' || o.choose === false;
        big.textContent = s === 'recording' ? '■ Stop' : '● Record';
        big.setAttribute('aria-label', s === 'recording' ? 'Stop' : 'Record');
        line.textContent = s === 'ready' ? (words.micAsk || 'The first time, Android asks whether Parseh may use the microphone.')
          : s === 'recording' ? 'Leaving Parseh stops it and keeps what was recorded.'
          : s === 'refused' ? (why || words.micOff || 'The microphone is off for Parseh. You can allow it in Android’s settings, or choose a recording file.')
          : s === 'recorded' ? 'Kept as the device recorded it' + (made ? ' (' + (made.type || 'audio').split(';')[0] + ')' : '') + '.' : '';
        if (o.onState) try { o.onState(s); } catch (e) {}
        say(line.textContent);
      }
      function stopAll() {
        clearInterval(tick); tick = null;
        if (raf) cancelAnimationFrame(raf); raf = null;
        if (rec && rec.state !== 'inactive') try { rec.stop(); } catch (e) {}
        if (stream) stream.getTracks().forEach(function (t) { try { t.stop(); } catch (e) {} });
        stream = null;
        if (actx) try { actx.close(); } catch (e) {}
        actx = null;
      }
      function start() {
        if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia || !window.MediaRecorder) return show('refused', 'This device cannot record here; choose a recording file.');
        big.disabled = true;
        navigator.mediaDevices.getUserMedia({audio: true}).then(function (s) {
          big.disabled = false;
          if (done) { s.getTracks().forEach(function (t) { t.stop(); }); return; }
          stream = s; chunks = [];
          var type = '';
          for (var i = 0; i < REC_TYPES.length; i++) if (MediaRecorder.isTypeSupported && MediaRecorder.isTypeSupported(REC_TYPES[i])) { type = REC_TYPES[i]; break; }
          rec = type ? new MediaRecorder(s, {mimeType: type}) : new MediaRecorder(s);
          rec.ondataavailable = function (e) { if (e.data && e.data.size) chunks.push(e.data); };
          rec.onstop = function () {
            var mt = (rec.mimeType || type || 'audio/webm');
            blob = new Blob(chunks, {type: mt});
            var ext = /mp4|aac|m4a/.test(mt) ? 'm4a' : /ogg/.test(mt) ? 'ogg' : 'webm';
            var d = new Date(), stamp = d.getFullYear() + ('0' + (d.getMonth() + 1)).slice(-2) + ('0' + d.getDate()).slice(-2) + '-' +
              ('0' + d.getHours()).slice(-2) + ('0' + d.getMinutes()).slice(-2) + ('0' + d.getSeconds()).slice(-2);
            made = new File([blob], 'recording-' + stamp + '.' + ext, {type: mt.split(';')[0]});
            made.seconds = (Date.now() - t0) / 1000;
            audio.src = URL.createObjectURL(blob);
            time.textContent = clock(made.seconds);
            fetch(draftUrl(mark), {method: 'DELETE', credentials: 'same-origin'}).catch(function () {});
            show('recorded');
            if (stoppedBy) { note.textContent = stoppedBy; stoppedBy = ''; } else note.textContent = '';
          };
          rec.start(250);
          t0 = Date.now();
          fetch(draftUrl(mark), {method: 'PUT', body: JSON.stringify({value: {state: 'recording', at: t0}}), credentials: 'same-origin',
                                 headers: {'Content-Type': 'application/json'}}).catch(function () {});
          tick = setInterval(function () { time.textContent = clock((Date.now() - t0) / 1000); }, 250);
          try {
            actx = new (window.AudioContext || window.webkitAudioContext)();
            var an = actx.createAnalyser(); an.fftSize = 512;
            actx.createMediaStreamSource(s).connect(an);
            var buf = new Uint8Array(an.fftSize);
            var draw = function () {
              an.getByteTimeDomainData(buf);
              var peak = 0; for (var k = 0; k < buf.length; k++) peak = Math.max(peak, Math.abs(buf[k] - 128));
              lvl.style.width = Math.min(100, Math.round(peak / 128 * 140)) + '%';
              raf = requestAnimationFrame(draw);
            };
            draw();
          } catch (e) {}
          show('recording');
        }, function (e) {
          big.disabled = false;
          show('refused');
        });
      }
      var stoppedBy = '';
      function stop() { stopAll(); }
      big.addEventListener('click', function () { if (st === 'recording') stop(); else start(); });
      again.addEventListener('click', function () { made = null; audio.removeAttribute('src'); note.textContent = ''; start(); });
      pickB.addEventListener('click', function () {
        pickFile('audio/*').then(function (f) { if (f) finishWith(f); });
      });
      // SENT TO THE BACKGROUND MID-RECORDING: stopped, and what was recorded kept
      function hidden() {
        if (document.visibilityState === 'hidden' && st === 'recording') { stoppedBy = 'Leaving Parseh stopped the recording; what was recorded is kept.'; stop(); }
      }
      document.addEventListener('visibilitychange', hidden);
      var unhook = sh.el; // listeners die with the promise's end
      show('ready');
      // killed before a stop the last time: said, once
      fetch(draftUrl(mark), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        if (j && j.draft && j.draft.value && j.draft.value.state === 'recording' && st === 'ready') {
          note.textContent = 'The last recording did not finish: Parseh was closed while it was recording.';
          fetch(draftUrl(mark), {method: 'DELETE', credentials: 'same-origin'}).catch(function () {});
        }
      }).catch(function () {});
    });
  }

  /* ================= A MEDIA SLOT (3C, kit item 6) =================
     Devkit.slot(kind 'image'|'audio', {label, value, url, upload(file) -> Promise<{path, url}>, pictogram() ->
                 Promise<{path, url}|null>, record: true, key, onChange(path, url)}) -> {el, value(), set(path, url), clear()}
     Empty: Take a photo / Choose a picture / Pictogram, or Record / Choose a file.  Filling: the copy's progress.
     Filled: the thumbnail or a play button and the length, the path in small, Change and Remove.  Never a typed path. */
  function slot(kind, o) {
    o = o || {};
    var box = el('div', 'dk-slot');
    box.setAttribute('data-kind', kind);
    var head = el('div', 'dk-slot-label', o.label || (kind === 'image' ? 'Picture' : 'Recording'));
    var row = el('div', 'dk-slot-row');
    var say1 = el('p', 'dk-slot-say');
    say1.setAttribute('aria-live', 'polite');
    box.appendChild(head); box.appendChild(row); box.appendChild(say1);
    var path = o.value || '', url = o.url || '', changing = false;
    function done(got) {
      if (!got) { draw(); return; }
      path = got.path || ''; url = got.url || '';
      changing = false;
      draw();
      if (o.onChange) o.onChange(path, url);
      say((kind === 'image' ? 'Picture' : 'Recording') + ' in: ' + path);
    }
    function fail(e) { say1.textContent = (e && e.message) || 'It could not be copied in.'; changing = false; draw(true); }
    function take(file) {
      if (!file) return;
      row.innerHTML = ''; box.setAttribute('data-state', 'filling');
      say1.textContent = 'Copying in ' + (file.name || '') + '…';
      Promise.resolve(o.upload(file)).then(function (got) { say1.textContent = ''; done(got); }, fail);
    }
    function add(label, cls, title, fn) { var b = button(label, cls, title); b.addEventListener('click', fn); row.appendChild(b); return b; }
    function draw(keepSay) {
      row.innerHTML = '';
      if (!keepSay) say1.textContent = '';
      if (path && !changing) {
        box.setAttribute('data-state', 'filled');
        if (kind === 'image') {
          var im = el('img', 'dk-slot-thumb'); im.alt = ''; im.src = url || path; row.appendChild(im);
        } else {
          var au = el('audio'); au.preload = 'metadata'; au.src = url || path;
          var len = el('span', 'dk-slot-len', '');
          au.addEventListener('loadedmetadata', function () { if (isFinite(au.duration)) len.textContent = clock(au.duration); });
          var play = add('▶', 'dk-slot-play', 'Listen');
          play.addEventListener('click', function () { if (au.paused) au.play().catch(function () {}); else au.pause(); });
          row.appendChild(len); box.appendChild(au); au.hidden = true;
        }
        var p = el('span', 'dk-slot-path', path); row.appendChild(p);
        add('Change', 'dk-slot-change', 'Change it', function () { changing = true; draw(); });
        add('Remove', 'dk-slot-remove', 'Remove it', function () { path = ''; url = ''; draw(); if (o.onChange) o.onChange('', ''); });
        return;
      }
      box.setAttribute('data-state', 'empty');
      if (kind === 'image') {
        add('Take a photo', 'dk-slot-take', 'Take a photo', function () { pickFile('image/*', {capture: 'environment'}).then(take); });
        add('Choose a picture', 'dk-slot-pick', 'Choose a picture', function () { pickFile('image/*').then(take); });
        if (o.pictogram) add('Pictogram', 'dk-slot-picto', 'An ARASAAC pictogram', function () {
          Promise.resolve(o.pictogram()).then(function (got) { if (got) done(got); }, fail);
        });
      } else {
        if (o.record !== false) add('● Record', 'dk-slot-rec', 'Record with the microphone', function () {
          record({title: o.label || 'Record', key: o.key}).then(take);
        });
        add('Choose a file', 'dk-slot-pick', 'Choose a recording file', function () { pickFile('audio/*').then(take); });
      }
      if (changing) add('Keep it', 'dk-slot-keep', 'Keep the one there', function () { changing = false; draw(); });
    }
    draw();
    return {el: box, value: function () { return path; },
            set: function (p2, u2) { path = p2 || ''; url = u2 || ''; changing = false; draw(); },
            clear: function () { path = ''; url = ''; draw(); }};
  }

  /* ================= 4B: THE JOBS A DEVICE SENDS (a0.7.1; docs/app-ui.md "The jobs a device sends (4B)") =================
     Devkit.tiles(box, {items: [{v, title, sub, warn, off, why}], value, label, onChange}) -> {value(), set(v), el}
         a choice of one among several: role=radiogroup, 64 px tiles, the arrow keys move it
     Devkit.chip(text, ok) -> a small chip for a card ("⏳ PDF: on Desk computer")
     Devkit.jobWords(job, now) -> {title, line, bar: [done, total] | null, steps, end: '' | 'done' | 'failed' | 'cancelled'}
         the card's words for a job as /__jobs/state says it (the computer named, never a code)
     Devkit.job(box, {id, key, kind, onDone(job), onFailed(job), onCancelled(job), again(), paste()}) -> {stop(), id}
         THE CARD: title, sentence, bar, the steps, "Cancel the job"; follows the job every few seconds while the
         page is open; failed: the computer's reason, "Send it again", "Paste a transcript instead" (where given)
     Devkit.sendJob({kind, args, thing, link, film, what, reader, send(to, extra)}) -> Promise<job | null>
         THE SEND SHEET: which computer (several), how it will be made (said before sending, from the computer's
         capabilities), the review choice (transcripts: the last one marked), the More fold (the computer's Whisper
         models and exact word times, decision 7); Send to <partner> / Not now.  Transcripts go through
         /__jobs/send; the other kinds through `send(to, extra)`, the page's own door. */
  var JOB_EVERY = 2500;
  function jget(u) { return fetch(u, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); }); }
  function jpost(u, b) {
    return fetch(u, {method: 'POST', credentials: 'same-origin', cache: 'no-store', headers: {'Content-Type': 'application/json'},
                     body: JSON.stringify(b || {})}).then(function (r) { return r.json().then(function (j) { j.status = r.status; return j; }); });
  }
  function tiles(box, o) {
    o = o || {};
    var g = el('div', 'dk-tiles');
    g.setAttribute('role', 'radiogroup');
    if (o.label) g.setAttribute('aria-label', o.label);
    var val = o.value, btns = [];
    (o.items || []).forEach(function (it) {
      var b = el('button', 'dk-tile' + (it.warn ? ' dk-warn' : ''));
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.setAttribute('data-v', it.v);
      var t = el('b', '', it.title);
      b.appendChild(t);
      if (it.sub) b.appendChild(el('span', 'dk-tile-sub', it.sub));
      if (it.off) { b.setAttribute('aria-disabled', 'true'); b.classList.add('dk-off'); }
      b.addEventListener('click', function () { if (!it.off) set(it.v, true); });
      b.addEventListener('keydown', function (e) {
        var d = {ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1}[e.key];
        if (!d) return;
        e.preventDefault();
        var on = btns.filter(function (x) { return !x.it.off; });
        var i = on.map(function (x) { return x.it.v; }).indexOf(val);
        var n = on[(i + d + on.length) % on.length];
        if (n) { set(n.it.v, true); n.b.focus(); }
      });
      btns.push({b: b, it: it});
      g.appendChild(b);
    });
    function set(v, user) {
      val = v;
      btns.forEach(function (x) {
        var on = x.it.v === v;
        x.b.setAttribute('aria-checked', on ? 'true' : 'false');
        x.b.tabIndex = on ? 0 : -1;
      });
      if (user && o.onChange) o.onChange(v);
    }
    set(val);
    if (box) box.appendChild(g);
    return {el: g, value: function () { return val; }, set: function (v) { set(v); }};
  }
  function chip(text, ok) { return el('span', 'dk-chip' + (ok ? ' dk-chip-ok' : ''), text); }
  function agoWords(sec) {
    sec = Math.max(0, Math.round(sec));
    if (sec < 60) return 'just now';
    if (sec < 3600) return Math.round(sec / 60) + ' min ago';
    if (sec < 86400) return Math.round(sec / 3600) + ' h ago';
    return Math.round(sec / 86400) + ' d ago';
  }
  function mb(n) { return n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : Math.max(1, Math.round(n / 1e6)) + ' MB'; }
  function sinceWords(at, now) {
    var d = new Date(at * 1000), hour = d.toTimeString().slice(0, 5);
    return d.toDateString() === new Date(now * 1000).toDateString() ? hour : d.toLocaleDateString([], {day: 'numeric', month: 'short'}) + ' ' + hour;
  }
  var TRANSCRIPT = {'record-transcribe': 1, 'transcribe': 1};
  function jobWords(j, now) {
    now = now || Date.now() / 1000;
    var who = j.taken_by_name || j.prefer_name || j.asked_of_name || 'a computer';
    var a = j.args || {}, st = j.stage, p = j.progress;
    var out = {title: '', line: '', bar: null, steps: [], end: ''};
    var heard = j.heard ? now - j.heard : null;
    var tr = !!TRANSCRIPT[j.kind];
    if (j.state === 'done') { out.title = 'Made on ' + who; out.line = 'It is here.'; out.end = 'done'; }
    else if (j.state === 'failed') {
      out.title = 'Not made';
      out.line = who + ' said: ' + (j.reason || 'it failed').replace(/\.$/, '') + '.';
      out.end = 'failed';
    } else if (j.state === 'cancelled') {
      out.title = 'Cancelled'; out.line = 'The job was taken back; ' + who + ' was told.'; out.end = 'cancelled';
    } else if (j.state === 'waiting' && st === 'sending' && j.sending) {
      out.title = 'Sending the film to ' + who;
      out.line = mb(j.sending[0]) + ' of ' + mb(j.sending[1]) + '. Keep Parseh open until it is sent; if it stops, it goes on from where it was.';
      out.bar = j.sending;
    } else if (j.state === 'waiting') {
      var asked = now - (j.asked_at || j.at || now);
      var away = j.note && /silent|went|does not answer/.test(j.note);
      if (j.stuck && !away) {                      // it answers and does not take it: its reason
        out.title = 'Waiting for ' + who;
        out.line = (j.say || '').replace(/^w/, 'W') + '.';
      } else if (away || asked > 60) {
        out.title = 'Waiting for ' + who + (away && j.since ? ' since ' + sinceWords(j.since, now) : '');
        out.line = who + ' is away' + (j.heard_partner ? ': last heard ' + agoWords(now - j.heard_partner) : '') +
          '. It starts when the computer is on and this device syncs with it; nothing is lost meanwhile.';
      } else { out.title = 'Sent to ' + who; out.line = 'Waiting for it to start.'; }
    } else if (st === 'recording') {
      out.title = 'Recording on ' + who;
      out.line = (p && p[1] ? clock(p[0]) + ' of ' + clock(p[1]) + ' · ' : '') + 'it takes as long as the video. Nothing plays here.';
      if (p && p[1]) out.bar = [p[0], p[1]];
    } else if (st === 'person') {
      out.title = 'Waiting for somebody at ' + who;
      out.line = 'It cannot record YouTube by itself: the job waits in its Activity with “Record it now”. The recording then takes as long as the video.';
    } else if (st === 'transcribing') {
      out.title = 'Transcribing on ' + who;
      out.line = 'Speech to text' + (j.say ? ': ' + j.say.replace(/^on [^:]*:\s*/, '') : ' is writing it.');   // review lane G (E1): the person's words
      if (p && p[1]) out.bar = [p[0], p[1]];       // a0.7.3 P4: the seconds done of the recording, where counted
    } else if (st === 'review') {
      out.title = 'Waiting for the review on ' + who;
      out.line = 'Speech to text is done; somebody there is to listen and correct it. It comes back when they say it is done.';
    } else {
      out.title = (j.kind === 'latex-draw' ? 'Being drawn on ' : 'Making it on ') + who;
      out.line = (j.say || '').replace(/^on [^:]*:\s*/, '') || 'At work.';
      if (p && p[1]) out.bar = [p[0], p[1]];       // a0.7.3 P4: drawings made of all, where the computer counts
    }
    if (!out.end && j.state === 'taken' && heard != null && heard > 60) out.line += ' (last heard ' + agoWords(heard) + ')';
    if (tr) {
      var order = (a.film_name ? ['Film sent'] : []).concat(['Sent'], a.film_name ? [] : ['Recorded'], ['Transcribed'],
                  a.review ? ['Reviewed there'] : [], ['Back here']);
      var at = {sending: 0, recording: a.film_name ? 1 : 1, person: 1, transcribing: a.film_name ? 2 : 2, review: order.indexOf('Reviewed there')};
      var k = j.state === 'done' ? order.length : j.state === 'waiting' ? (st === 'sending' ? 0 : a.film_name ? 1 : 0)
        : at[st] != null ? at[st] : 1;
      if (j.state === 'waiting' && !a.film_name) k = 0;
      out.steps = order.map(function (t, i) { return {t: t, s: i < k ? 'past' : i === k ? 'now' : 'next'}; });
    }
    return out;
  }
  function job(box, o) {
    o = o || {};
    var timer = null, stopped = false, last = null;
    var card = el('div', 'dk-job');
    card.setAttribute('data-job', o.id);          // lib/jobs.js: this page is the job's own, no notification
    card.setAttribute('role', 'status');
    card.setAttribute('aria-live', 'polite');
    var head = el('div', 'dk-job-head'), spin = el('span', 'dk-job-spin'), title = el('b', 'dk-job-title');
    spin.setAttribute('aria-hidden', 'true');
    head.appendChild(spin); head.appendChild(title);
    var line = el('p', 'dk-job-line'), bar = el('progress'), steps = el('ol', 'dk-job-steps'), sent = el('p', 'dk-job-sent');
    var row = el('div', 'dk-job-row');
    card.appendChild(head); card.appendChild(line); card.appendChild(bar); card.appendChild(steps); card.appendChild(sent); card.appendChild(row);
    box.appendChild(card);
    function act(label, cls, run) { var b = button(label, cls); b.addEventListener('click', run); row.appendChild(b); return b; }
    function draw(j) {
      last = j;
      var w = jobWords(j);
      card.setAttribute('data-state', j.state);
      card.setAttribute('data-stage', j.stage || '');
      card.classList.toggle('dk-job-bad', w.end === 'failed');
      title.textContent = w.title;
      line.textContent = w.line;
      bar.hidden = !w.bar;
      if (w.bar) { bar.max = w.bar[1] || 1; bar.value = w.bar[0] || 0; }
      steps.innerHTML = '';
      w.steps.forEach(function (s) { var li = el('li', 'dk-step-' + s.s, (s.s === 'past' ? '✓ ' : s.s === 'now' ? '● ' : '○ ') + s.t); steps.appendChild(li); });
      steps.hidden = !w.steps.length;
      var a = j.args || {};
      sent.textContent = (o.what || (TRANSCRIPT[j.kind] ? 'The transcript' : j.title || '')) + (a.lang ? ' · ' + a.lang : '') +
        (a.review ? ' · reviewed there first' : '') + ' · sent ' + new Date((j.asked_at || j.at) * 1000).toTimeString().slice(0, 5);
      row.innerHTML = '';
      spin.hidden = !!w.end;
      if (!w.end) act('Cancel the job', 'dk-job-cancel', cancel);
      if (w.end === 'failed') {
        if (o.again) act('Send it again', 'dk-primary', function () { o.again(j); });
        if (o.paste) act('Paste a transcript instead', '', function () { o.paste(j); });
      }
    }
    function cancel() {
      var tr = last && TRANSCRIPT[last.kind];
      var who = (last && (last.taken_by_name || last.prefer_name)) || 'the computer';
      dialog({title: tr ? 'Cancel the transcript?' : 'Cancel the job?',
              text: who + ' stops and drops what it has.' + (tr ? ' The address and the languages stay here; you can send it again or paste a transcript.' : ''),
              ok: 'Cancel the job', cancel: 'Keep it going'}).then(function (yes) {
        if (!yes) return;
        jpost('/__jobs/cancel', {id: o.id}).then(function () { tick(); });
      });
    }
    function tick() {
      clearTimeout(timer);
      if (stopped) return;
      jget('/__jobs/state?id=' + encodeURIComponent(o.id)).then(function (j) {
        if (stopped) return;
        if (!j || j.ok === false) { title.textContent = 'This job is not known here any more.'; line.textContent = ''; return; }
        draw(j);
        if (j.state === 'done' || j.state === 'failed') {
          card.dataset.jobEnd = j.state;
          if (!document.hidden && card.getClientRects().length)
            jpost('/__jobs/news/seen', {ids: [o.id]}).catch(function () {});
        }
        if (j.state === 'done') { stopped = true; if (o.onDone) o.onDone(j); return; }
        if (j.state === 'failed') { if (o.onFailed) o.onFailed(j); return; }
        if (j.state === 'cancelled') { stopped = true; if (o.onCancelled) o.onCancelled(j); return; }
        timer = setTimeout(tick, document.hidden ? JOB_EVERY * 4 : JOB_EVERY);
      }, function () { timer = setTimeout(tick, JOB_EVERY * 2); });
    }
    document.addEventListener('visibilitychange', function () { if (!document.hidden && !stopped) tick(); });
    tick();
    return {el: card, id: o.id, stop: function () { stopped = true; clearTimeout(timer); card.remove(); }, refresh: tick,
            last: function () { return last; }};
  }
  // Every device page, including the editor, loads the kit. A hidden page leaves news for the
  // worker or the next foreground page. The foreground acknowledges only a delivered result.
  var NEWS_EVERY = 15000, newsTimer = null, newsBusy = false;
  async function announce(n) {
    if (document.hidden) return;
    var own = Array.from(document.querySelectorAll('.dk-job[data-job]')).find(function (card) {
      return card.dataset.job === n.id && card.getClientRects().length;
    });
    if (own) return own.dataset.jobEnd === n.state ? n.id : null;  // its next draw acknowledges the result
    var here = location.pathname + location.search, B = window.ParsehBridge;
    var held = A.some.call(document.querySelectorAll('.dk-notice[data-dkit]'), function (c) { return c.dataset.job === n.id; });
    if (!held && (n.link !== here || /^\/m\/settings\//.test(here))) {
      try {
        var posted = B && await B.notify(n.title, n.text, n.link);
        if (posted && posted.shown === true) return n.id;
      } catch (_) {}                       // refused or unavailable: the result belongs on the open page
    }
    if (document.hidden) return;
    var rail = notice(n.id, n.title, n.text, n.link).parentElement;
    return rail && !rail.hasAttribute('data-dk-wait') ? n.id : null;   // one that waits is not seen yet
  }
  function news() {
    clearTimeout(newsTimer);
    if (newsBusy || document.hidden) { newsTimer = setTimeout(news, NEWS_EVERY); return; }
    newsBusy = true;
    jget('/__jobs/news').then(async function (j) {
      var shown = await Promise.all((j.news || []).map(announce));
      var seen = shown.filter(Boolean);
      if (seen.length) return jpost('/__jobs/news/seen', {ids: seen});
    }).catch(function () {}).finally(function () {
      newsBusy = false;
      clearTimeout(newsTimer);
      newsTimer = setTimeout(news, NEWS_EVERY);
    });
  }
  if (document.documentElement.getAttribute('data-app')) {
    setTimeout(news, 1500);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) news(); });
    window.addEventListener('parseh:resume', news);
  }

  function sendJob(o) {
    o = o || {};
    var tr = !!TRANSCRIPT[o.kind];
    var q = '/__jobs/who?kind=' + encodeURIComponent(o.kind) + (o.args && o.args.lang ? '&lang=' + encodeURIComponent(o.args.lang) : '') +
            // review lane F1 (C5): a book's reader alone ({what: 'html'}) needs no LaTeX there, so who can is asked for that
            (o.args && o.args.what ? '&what=' + encodeURIComponent(o.args.what) : '');
    return jget(q).then(function (w) {
      var ps = (w.partners || []).filter(function (p) { return p.can !== false || o.showAll !== false; });
      return new Promise(function (resolve) {
        var box = el('div', 'dk-send');
        var whoBox = el('div', 'dk-send-who'), how = el('div', 'dk-send-how'), rev = el('div', 'dk-send-review'),
            more = el('details', 'dk-send-more'), foot = el('p', 'dk-send-note');
        var choose = null, review = null, model = null, exact = null;
        var first = ps.filter(function (p) { return p.can !== false && p.id !== o.failedOn; })[0] || ps.filter(function (p) { return p.can !== false; })[0];
        var pid = first ? first.id : null;
        function P() { return ps.filter(function (p) { return p.id === pid; })[0] || {name: 'a computer', caps: {}}; }
        if (ps.length > 1) {
          whoBox.appendChild(el('h3', 'dk-send-h', 'Which computer'));
          choose = tiles(whoBox, {label: 'Which computer', value: pid, onChange: function (v) { pid = v; fill(); },
            items: ps.map(function (p) {
              var c = p.caps || {}, bits = [];
              if (p.can === false) bits.push('Cannot: ' + (p.why || 'it cannot do this job'));
              else if (p.reachable === false) bits.push('Away' + (p.heard ? ': last called ' + agoWords(Date.now() / 1000 - p.heard) : '') +
                ' · it takes the job when it is on and this device syncs');
              else bits.push('Can reach it now');
              if (p.can !== false && o.kind === 'record-transcribe') bits.push(c.recorder ? 'records YouTube by itself' : 'needs a person to record');
              return {v: p.id, title: p.name + (p.id === o.failedOn ? ' (it failed there)' : ''), sub: bits.join(' · '), off: p.can === false};
            })});
        }
        box.appendChild(whoBox); box.appendChild(how);
        if (tr) { box.appendChild(rev); box.appendChild(more); }
        box.appendChild(foot);
        var lastReview = !!w.review;
        function fill() {
          var p = P(), c = p.caps || {}, n = p.name;
          how.innerHTML = '';
          var h = el('div', 'dk-send-line'), sub = el('p', 'dk-send-sub');
          if (o.kind === 'record-transcribe') {
            if (c.recorder) { h.textContent = 'Recorded by itself on ' + n + '.'; sub.textContent = 'A hidden, silent Chrome plays the video there: it takes as long as the video. Then speech to text writes the transcript, with its word times.'; }
            else { h.textContent = 'Somebody at ' + n + ' records it.'; h.classList.add('dk-warn-line');
                   sub.textContent = n + ' cannot play YouTube by itself (no Chrome found there), so the job waits there until a person taps “Record it now”.'; }
          } else if (o.kind === 'transcribe') {
            h.textContent = 'The film goes first' + (o.film && o.film.size ? ': ' + mb(o.film.size) : '') + '.';
            sub.textContent = 'Keep Parseh open while it is sent; if it stops, it goes on from where it was. Then speech to text writes the transcript on ' + n + '.';
          } else if (o.kind === 'book-build' && o.args && o.args.what === 'html') {
            // review lane F1 (C5): a book that arrived without its reader
            h.textContent = n + ' builds its reader.';
            sub.textContent = 'It comes back here and is kept with the book; then the book opens from the shelf.';
          } else if (o.kind === 'book-build') {
            h.textContent = n + ' makes its PDF with LaTeX' + (o.reader ? ', and its reader too' : '') + '.';
            sub.textContent = 'It comes back and is kept with the book.';
          } else if (o.kind === 'doc-build') {
            h.textContent = n + ' makes the document’s PDF with XeLaTeX.';
            sub.textContent = (o.options ? o.options + '. ' : '') + 'It comes back and is kept with the document.';
          } else if (o.kind === 'latex-draw') {
            h.textContent = 'All the page’s missing drawings go as one job.';
            sub.textContent = 'Each comes back into its frame.';
          }
          how.appendChild(el('div', 'dk-send-what', o.thing || ''));
          how.appendChild(h); how.appendChild(sub);
          if (tr) {
            rev.innerHTML = '';
            rev.appendChild(el('h3', 'dk-send-h', 'The transcript'));
            review = tiles(rev, {label: 'The transcript', value: lastReview ? 'review' : 'asis', onChange: function (v) { lastReview = v === 'review'; },
              items: [{v: 'asis', title: 'Receive it as it is', sub: 'The transcript comes straight back, with its word times; you go on adding here.'},
                      {v: 'review', title: 'Review it on ' + n + ' first', sub: 'Somebody there listens and corrects it; it comes back when they say it is done.'}]});
            more.innerHTML = '';
            var sm = el('summary', 'dk-send-moreh', 'More: the speech-to-text model, exact word times');
            more.appendChild(sm);
            var models = (c.whisper || []).slice();
            model = tiles(more, {label: 'The speech-to-text model', value: '',
              items: [{v: '', title: n + '’s own choice', sub: 'Its best model for the language'}].concat(models.map(function (m) { return {v: m, title: m}; }))});
            var has = (c.aligners || []).indexOf((o.args || {}).lang) >= 0;
            var lab = el('label', 'dk-switch dk-send-exact');
            exact = el('input');
            exact.type = 'checkbox'; exact.setAttribute('role', 'switch'); exact.checked = has; exact.disabled = !has;
            lab.appendChild(exact);
            lab.appendChild(el('span', '', has ? 'Exact word times (' + n + ' has the aligner)' : 'Exact word times: ' + n + ' has no aligner for this language'));
            more.appendChild(lab);
          }
          foot.textContent = 'You can leave Parseh meanwhile: a notification says when it is back. Follow it in Settings → Work sent to a computer.';
          if (sendA.button) sendA.button.textContent = 'Send to ' + n;
        }
        var sendA = {label: 'Send to …', primary: true, run: function (sh) {
          if (!pid) return;
          sendA.button.disabled = true;
          var extra = {review: tr && review ? review.value() === 'review' : false, model: model ? model.value() : '',
                       exact: exact ? exact.checked : true};
          var meta = {link: o.link || (location.pathname + location.search), thing: o.thing || ''};
          var go = tr ? jpost('/__jobs/send', {kind: o.kind, to: pid, film: o.film && o.film.path, meta: meta,
                          args: Object.assign({}, o.args, {review: extra.review, model: extra.model, exact: extra.exact})})
                      : o.send(pid, {meta: meta});
          Promise.resolve(go).then(function (j) {
            var jb = j && (j.job || (j.id ? j : null));
            if (!jb) { sendA.button.disabled = false; say((j && j.error) || 'It was refused.'); sh.body.appendChild(el('p', 'dk-send-bad', (j && j.error) || 'It was refused.')); return; }
            jobSent(jb, o.kind);
            sh.close('sent'); resolve(jb);
          }, function (e) { sendA.button.disabled = false; sh.body.appendChild(el('p', 'dk-send-bad', e.message || String(e))); });
        }};
        var titles = {'record-transcribe': 'make the transcript', transcribe: 'make the transcript', 'book-build': 'make its PDF',
                      'doc-build': 'make its PDF', 'latex-draw': 'draw them'};
        if (o.kind === 'book-build' && o.args && o.args.what === 'html') titles['book-build'] = 'build its reader';
        var sh = sheet({title: 'Have ' + (ps.length > 1 ? 'a computer' : P().name) + ' ' + (titles[o.kind] || 'do it'), content: box,
                        actions: [sendA, {label: 'Not now', run: function (s) { s.close('not now'); }}],
                        onClose: function (why) { if (why !== 'sent') resolve(null); }});
        sh.el.classList.add('dk-send-sheet');
        if (!pid) {
          rev.remove(); more.remove(); foot.remove();
          how.textContent = 'No paired computer can do this now' + (ps[0] && ps[0].why ? ': ' + ps[0].name + ' — ' + ps[0].why : '') + '.';
          sendA.button.disabled = true; return;
        }
        fill();
      });
    });
  }
  function halfwayJob(card, j) {
    // THE HALF-WAY CARD'S JOB LINE (decision 6): "Transcript: recording on Desk computer · 1:40 of 3:12"
    var line = el('div', 'dk-halfway-job dk-jobnote', 'Transcript: ' + (j.line || 'sent to a computer'));
    card.appendChild(line);
    jget('/__jobs/state?id=' + encodeURIComponent(j.id)).then(function (s) {
      if (!s || s.ok === false) return;
      var w = jobWords(s);
      var p = s.progress && s.progress[1] ? ' · ' + clock(s.progress[0]) + ' of ' + clock(s.progress[1]) : '';
      line.textContent = 'Transcript: ' + (w.end === 'done' ? 'back here: continue to check it' :
        w.end === 'failed' ? 'not made — ' + w.line : w.title.charAt(0).toLowerCase() + w.title.slice(1) + p);
    }, function () {});
  }
  function partnerSays() {
    // the one computer's name (lib/appframe.py's cookie), or "a computer" with several; '' with none
    var m = /(?:^|;\s*)parseh_app_far=([^;]*)/.exec(document.cookie);
    if (!m) return '';
    try { return decodeURIComponent(m[1]); } catch (e) { return m[1]; }
  }
  /* 4B: A BOOK'S OR A DOCUMENT'S PDF, made on a paired computer.  Devkit.pdfSheet({kind: 'book' | 'doc', page, thing})
     says the state (no PDF / being made / here / failed) with its tile; Devkit.pdfSend(...) sends it.  The book's
     door is its own __build ({what: 'pdf', send_to}), the document's the studio's build: both lend (serve.py _lend). */
  function pdfDoor(o) {
    if (o.kind === 'book') return o.page.split('?')[0].replace(/reader\/.*$/, '') + '__build';
    var m = /^\/studio\/doc\/([a-z0-9\-]+)/.exec(o.page);
    return m ? '/studio/api/docs/' + m[1] + '/build' : null;
  }
  function pdfSend(o) {
    var door = pdfDoor(o);
    return sendJob({kind: o.kind === 'book' ? 'book-build' : 'doc-build', thing: o.thing, reader: o.reader,
                    options: o.options, link: o.page.split('?')[0] + '?pdf=1', failedOn: o.failedOn,
                    send: function (to, extra) {
                      return jpost(door, {what: 'pdf', send_to: to, job_meta: extra.meta});
                    }});
  }
  function pdfSheet(o) {
    var kindJ = o.kind === 'book' ? 'book-build' : 'doc-build';
    var c = el('div', 'dk-pdf'), p = partnerSays(), card = null;
    var sh = sheet({title: 'PDF', content: c, actions: [], onClose: function () { if (card) card.stop(); }});
    sh.el.classList.add('dk-pdf-sheet');
    function load() {
      jget('/__jobs/latest?kind=' + kindJ + '&page=' + encodeURIComponent(o.page.split('?')[0])).then(draw, function () {
        c.textContent = 'Parseh cannot be reached.';
      });
    }
    function tileTo(label, sub, again) {
      var b = el('button', 'dk-tile');
      b.type = 'button';
      b.appendChild(el('b', '', label)); b.appendChild(el('span', 'dk-tile-sub', sub));
      b.addEventListener('click', function () {
        pdfSend({kind: o.kind, page: o.page, thing: o.thing, reader: o.reader, failedOn: again}).then(function (j) { if (j) load(); });
      });
      return b;
    }
    function draw(L) {
      if (card) { card.stop(); card = null; }
      c.innerHTML = '';
      var j = L.job, who = j && (j.taken_by_name || j.prefer_name) || p || 'a computer';
      if (j && (j.state === 'waiting' || j.state === 'taken')) {
        c.appendChild(el('h3', 'dk-send-h', 'Making the PDF on ' + who));
        card = job(c, {id: j.id, what: 'The PDF', onDone: load, onCancelled: load});
        return;
      }
      if (j && j.state === 'failed') {
        card = job(c, {id: j.id, what: 'The PDF', again: function () { pdfSend({kind: o.kind, page: o.page, thing: o.thing, failedOn: j.taken_by}).then(function (x) { if (x) load(); }); }});
      }
      if (L.pdf) {
        var d = new Date(L.pdf.at * 1000), today = d.toDateString() === new Date().toDateString();
        c.appendChild(el('h3', 'dk-send-h dk-pdf-here', 'Its PDF is here'));
        c.appendChild(el('p', 'dk-send-sub', 'Made' + (j && j.state === 'done' ? ' on ' + who : '') + (today ? ' today at ' + d.toTimeString().slice(0, 5) : ' on ' + d.toLocaleDateString()) +
          ' · ' + (L.pdf.size >= 1e6 ? (L.pdf.size / 1e6).toFixed(1) + ' MB' : Math.max(1, Math.round(L.pdf.size / 1e3)) + ' kB')));
        if (L.pdf.url) {
          var a = button('Open the PDF', 'dk-primary dk-pdf-open');
          a.addEventListener('click', function () { location.href = L.pdf.url; });
          c.appendChild(a);
        }
        if (p) c.appendChild(tileTo('Make it again on ' + p, 'If the ' + (o.kind === 'book' ? 'book' : 'document') + ' changed since.'));
        return;
      }
      if (!j || j.state !== 'failed') c.appendChild(el('p', 'dk-send-sub dk-pdf-none', 'Its PDF is not made on this device: a PDF needs LaTeX.'));
      if (p && !(j && j.state === 'failed')) c.appendChild(tileTo('Have ' + p + ' make it', 'It comes back and is kept with the ' + (o.kind === 'book' ? 'book.' : 'document.')));
    }
    load();
    return sh;
  }
  /* the shelf's chips (4A's cards untouched: a chip goes under the card that links to the job's thing) and the
     landing of a notification's tap (?pdf=1 opens the PDF sheet) */
  function jobChips() {
    if (!/^\/(m\/books\/|studio\/)$/.test(location.pathname) || !partnerSays()) return;
    jget('/__jobs/list').then(function (L) {
      var now = L.now || Date.now() / 1000;
      (L.jobs || []).filter(function (j) { return (j.kind === 'book-build' || j.kind === 'doc-build') && j.meta && j.meta.link &&
          (j.state === 'waiting' || j.state === 'taken' || (j.state === 'done' && now - j.at < 86400)); })
        .forEach(function (j) {
          var base = j.meta.link.split('?')[0].replace(/reader\/$/, '');
          var a = document.querySelector('a[href^="' + base.replace(/"/g, '') + '"]');
          var cardEl = a && (a.closest('li, article, .card, .m-card, .as-card') || a);
          if (!cardEl || cardEl.querySelector('.dk-chip[data-job="' + j.id + '"]')) return;
          var who = j.taken_by_name || j.prefer_name || 'a computer';
          var ch = chip(j.state === 'done' ? '✓ PDF made on ' + who : '⏳ PDF: on ' + who + ' · started ' +
                        new Date((j.asked_at || j.at) * 1000).toTimeString().slice(0, 5), j.state === 'done');
          ch.setAttribute('data-job', j.id);
          cardEl.appendChild(ch);
        });
    }, function () {});
  }
  function pdfHooks() {
    var path = location.pathname, book = /^\/books\/.+\/reader\/(index\.html)?$/.test(path), doc = /^\/studio\/doc\/[a-z0-9\-]+\/?$/.test(path);
    var title = function () { return (document.title || '').replace(/\s*[—|-]\s*Parseh.*$/, ''); };
    if ((book || doc) && /[?&]pdf=1/.test(location.search)) setTimeout(function () { pdfSheet({kind: book ? 'book' : 'doc', page: path, thing: title()}); }, 600);
    if (doc) {
      var more = document.querySelector('.dk-docmore');
      if (more) more.addEventListener('click', function () {
        setTimeout(function () {
          var sh = document.querySelectorAll('.dk-sheet[data-dkit].dk-in, .dk-sheet[data-dkit]');
          var foot = sh.length && sh[sh.length - 1].querySelector('.dk-sheet-foot');
          if (!foot || foot.querySelector('.dk-docmore-pdf')) return;
          var b = button('PDF…', 'dk-docmore-pdf', 'This document’s PDF');
          b.addEventListener('click', function () { pdfSheet({kind: 'doc', page: path, thing: title()}); });
          foot.appendChild(b);
        }, 30);
      });
    }
    // the shelves draw their cards after their own fetch: looked for again a little later (a chip is never doubled)
    jobChips(); setTimeout(jobChips, 1500); setTimeout(jobChips, 4000);
  }
  if (root.getAttribute('data-app')) {
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { setTimeout(pdfHooks, 300); });
    else setTimeout(pdfHooks, 300);
  }
  var JOBKIT = {tiles: tiles, chip: chip, jobWords: jobWords, job: job, sendJob: sendJob, partnerSays: partnerSays,
                agoWords: agoWords, pdfSheet: pdfSheet, pdfSend: pdfSend};
  /* ================= 4A: WHAT A DEVICE HOLDS (docs/app-ui.md "What a device holds (4A)", "What the kit must add") =========
     Devkit.sweep(list, {row, box})   keep.js's `dragging`, lifted: a finger drawn down the rows sets every box it
       crosses to what the first became; the click after it is swallowed; the strip (what is not a row) stays free
       to scroll.  -> {off()}
     Devkit.mini(box, {stop})         a compact progress inside a card or a row: one line, a 6 px bar, Stop.
       -> {set(done, total, line), state(s), el}
     Devkit.cover(box, {title, text, actions, note})  a cover over a media box (the film not here, the stream lost,
       it is back), above its native controls.  -> {el, set(o), show(), hide(), shown()} */
  function sweep(list, o) {
    o = o || {};
    var rowSel = o.row || '[data-sweep]', boxSel = o.box || 'input[type=checkbox]';
    var on = false, want = null, took = false, start = null;
    function rowAt(x, y) {
      var t = document.elementFromPoint(x, y);
      var r = t && t.closest ? t.closest(rowSel) : null;
      return r && list.contains(r) ? r : null;
    }
    function set(r) {
      var b = r && r.querySelector(boxSel);
      if (!b || b.disabled || b.checked === want) return;
      b.checked = want;
      b.dispatchEvent(new Event('change', {bubbles: true}));
    }
    function down(x, y, e) {
      var r = rowAt(x, y);
      if (!r) return;
      var b = r.querySelector(boxSel);
      if (!b || b.disabled) return;
      on = true; took = false; start = r;
      want = !b.checked;
      if (e && e.cancelable && e.type === 'pointerdown' && e.pointerType !== 'touch') e.preventDefault();
    }
    function move(x, y, e) {
      if (!on) return;
      var r = rowAt(x, y);
      if (r && (r !== start || took)) {
        if (!took) { took = true; set(start); }
        set(r);
      }
      if (took && e && e.cancelable) e.preventDefault();
    }
    function up() { on = false; }
    function tp(e) { var t = e.touches && e.touches[0]; return t ? [t.clientX, t.clientY] : null; }
    var h = {
      ts: function (e) { var p = tp(e); if (p) down(p[0], p[1], e); },
      tm: function (e) { var p = tp(e); if (p) move(p[0], p[1], e); },
      pd: function (e) { if (e.pointerType !== 'touch') down(e.clientX, e.clientY, e); },
      pm: function (e) { if (e.pointerType !== 'touch') move(e.clientX, e.clientY, e); },
      click: function (e) { if (took) { took = false; e.preventDefault(); e.stopPropagation(); } }
    };
    list.addEventListener('touchstart', h.ts, {passive: true});
    list.addEventListener('touchmove', h.tm, {passive: false});
    list.addEventListener('touchend', up);
    list.addEventListener('touchcancel', function () { on = false; took = false; });
    list.addEventListener('pointerdown', h.pd);
    list.addEventListener('pointermove', h.pm);
    document.addEventListener('pointerup', up);
    list.addEventListener('click', h.click, true);
    list.classList.add('dk-sweep');
    return {off: function () {
      list.removeEventListener('touchstart', h.ts); list.removeEventListener('touchmove', h.tm);
      list.removeEventListener('pointerdown', h.pd); list.removeEventListener('pointermove', h.pm);
      list.removeEventListener('click', h.click, true); document.removeEventListener('pointerup', up);
    }};
  }

  function mini(box, o) {
    o = o || {};
    var wrap = el('div', 'dk-mini');
    var line = el('span', 'dk-mini-line');
    line.setAttribute('role', 'status');
    line.setAttribute('aria-live', 'polite');
    var bar = el('progress', 'dk-mini-bar');
    bar.max = 1; bar.value = 0;
    wrap.appendChild(line);
    if (o.stop) {
      var s = button(o.stopLabel || 'Stop', 'dk-mini-stop', o.stopLabel || 'Stop');
      s.addEventListener('click', function (e) { e.stopPropagation(); o.stop(); });
      wrap.appendChild(s);
    }
    wrap.appendChild(bar);
    box.appendChild(wrap);
    return {
      el: wrap,
      set: function (done, total, text) {
        if (total) { bar.max = total; bar.value = Math.min(done || 0, total); } else bar.removeAttribute('value');
        line.textContent = text || '';
      },
      state: function (st) { wrap.setAttribute('data-state', st || ''); }
    };
  }

  function cover(box, o) {
    var c = el('div', 'dk-cover');
    c.setAttribute('role', 'region');
    var t = el('div', 'dk-cover-title'), x = el('div', 'dk-cover-text'), row = el('div', 'dk-cover-acts'), n = el('div', 'dk-cover-note');
    c.appendChild(t); c.appendChild(x); c.appendChild(row); c.appendChild(n);
    var host = box.parentNode;
    if (getComputedStyle(host).position === 'static') host.style.position = 'relative';
    host.insertBefore(c, box.nextSibling);
    function place() {
      c.style.left = box.offsetLeft + 'px'; c.style.top = box.offsetTop + 'px';
      c.style.width = box.offsetWidth + 'px'; c.style.minHeight = Math.max(box.offsetHeight, 180) + 'px';
    }
    var api = {
      el: c,
      set: function (p) {
        p = p || {};
        t.textContent = p.title || ''; x.textContent = p.text || ''; n.textContent = p.note || '';
        x.hidden = !p.text; n.hidden = !p.note;
        row.innerHTML = '';
        (p.actions || []).forEach(function (a) {
          var b = button(a.label, a.primary ? 'dk-primary' : '', a.title || a.label);
          if (a.disabled) b.disabled = true;
          b.addEventListener('click', function () { a.run(api); });
          row.appendChild(b);
        });
        c.setAttribute('aria-label', p.title || '');
        api.show();
        return api;
      },
      show: function () { place(); c.hidden = false; box.setAttribute('data-covered', ''); },
      hide: function () { c.hidden = true; box.removeAttribute('data-covered'); },
      shown: function () { return !c.hidden; }
    };
    window.addEventListener('resize', function () { if (!c.hidden) place(); });
    document.addEventListener('devkit:form', function () { if (!c.hidden) place(); });
    if (o) api.set(o); else api.hide();
    return api;
  }

  /* ================= review lane F2: THE SHELF HEAD AND THE ADD DOOR (the review's D3, D4, A6) =====================
     Devkit.shelfHead({title, add, tools, chips, place}) -> {el, row, title, tools, panel, chips, side, fab, tool(a)}
     ONE head on every shelf (Books, Videos, Documents, Exercises), under the app bar:
       title   the shelf's h1 (adopted: the bar's `big` watches it) or a string (an h1 is made); every shelf's is
               drawn alike (dk-shelfhead-title), whatever its page drew it with before
       add     {href, what: 'a book'}: "+ Add a book" beside the title on a tablet (medium, wide), and on a phone
               (narrow, short) ONE floating "+ Add" low at the right, named "Add a book" for TalkBack; the same
               words on every shelf.  Hidden while the keyboard is up and while a select bar is up
       tools   [{id, label, name, run(btn), controls}]: small actions in the title's row before Add (the library's 🔍)
       chips   the language chips' row (adopted): ONE row that scrolls sideways, chips 48 px, a fade at an edge only
               where more chips are hidden behind it
       place   {before: el} | {into: el} (first child) -- where the head goes when the title is a string
     panel   a box under the title's row, hidden until a tool opens it (the library's search and its two options).
     Devkit.addDoor(el, {phone, wide, name}) -> {place()}
     A page whose title is in the app bar (a deck): its Add button (`el`, the page's own, its id and handlers kept)
     floats low at the right on a phone with the words `phone` ("+ Add"), and on a tablet is the bar's first action
     beside the title with the words `wide` ("+ Add an exercise"): never a floating button on a tablet. */
  function chipsRow(row) {
    mark(row);
    row.classList.add('dk-chips');
    function edges() {
      var max = row.scrollWidth - row.clientWidth, x = Math.abs(row.scrollLeft);
      var rtl = getComputedStyle(row).direction === 'rtl';
      var before = max > 1 && x > 1, after = max > 1 && x < max - 1;
      row.classList.toggle('dk-chips-l', rtl ? after : before);
      row.classList.toggle('dk-chips-r', rtl ? before : after);
    }
    row.addEventListener('scroll', edges, {passive: true});
    window.addEventListener('resize', edges);
    document.addEventListener('devkit:form', edges);
    if (window.ResizeObserver) new ResizeObserver(edges).observe(row);
    edges();
    // the picked chip in view (a language picked on another shelf, far along the row)
    var on = row.querySelector('.chip.on');
    if (on && on.scrollIntoView && row.scrollWidth > row.clientWidth) {
      var r = on.getBoundingClientRect(), b = row.getBoundingClientRect();
      if (r.right > b.right || r.left < b.left) row.scrollLeft += (r.left - b.left) - 16;
    }
    return row;
  }
  function shelfHead(o) {
    o = o || {};
    var head = el('div', 'dk-shelfhead'), row = el('div', 'dk-shelfhead-row'), tools = el('div', 'dk-shelfhead-tools');
    var t = o.title;
    if (!t || !t.nodeType) { t = el('h1', '', t || ''); }
    var pl = o.place || {};
    if (o.title && o.title.nodeType && o.title.parentNode) o.title.parentNode.insertBefore(head, o.title);
    else if (pl.before) pl.before.parentNode.insertBefore(head, pl.before);
    else if (pl.into) pl.into.insertBefore(head, pl.into.firstChild);
    else (document.querySelector('main') || document.body).insertBefore(head, (document.querySelector('main') || document.body).firstChild);
    mark(t);
    t.classList.add('dk-shelfhead-title');
    row.appendChild(t); row.appendChild(tools);
    head.appendChild(row);
    var panel = el('div', 'dk-shelfhead-panel');
    panel.hidden = true;
    panel.id = 'dk-shelfhead-panel';
    var api = {el: head, row: row, title: t, tools: tools, panel: panel, side: null, fab: null, chips: null};
    api.tool = function (a) {
      var b = button(a.label, 'dk-shelfhead-tool', a.name || a.title || '');
      if (a.id) b.id = a.id;
      if (a.controls) { b.setAttribute('aria-controls', a.controls.id || panel.id); b.setAttribute('aria-expanded', 'false'); }
      b.addEventListener('click', function () { a.run(b); });
      tools.appendChild(b);
      return b;
    };
    (o.tools || []).forEach(api.tool);
    if (o.add && o.add.href) {
      var what = o.add.what || '';
      var side = el('a', 'dk-btn dk-primary dk-shelfhead-add', '+ Add' + (what ? ' ' + what : ''));
      side.href = o.add.href;
      row.appendChild(side);
      var fab = el('a', 'dk-btn dk-primary dk-fab', '+ Add');
      fab.href = o.add.href;
      fab.setAttribute('aria-label', 'Add' + (what ? ' ' + what : ''));
      fab.title = fab.getAttribute('aria-label');
      document.body.appendChild(fab);
      api.side = side; api.fab = fab;
      root.classList.add('dk-has-fab');
    }
    head.appendChild(panel);
    if (o.chips) { head.appendChild(o.chips); api.chips = chipsRow(o.chips); }
    return api;
  }
  function addDoor(n, o) {
    o = o || {};
    var home = document.createComment('dk-adddoor');
    n.parentNode.insertBefore(home, n);
    mark(n);
    n.classList.add('dk-adddoor');
    if (o.name) { n.setAttribute('aria-label', o.name); n.title = o.name; }
    var inBar = null;
    function place() {
      var wide = state.form === 'medium' || state.form === 'wide';
      var b = bar.current();
      if (wide && b) {
        n.textContent = o.wide || o.phone || n.textContent;
        if (inBar !== b) { b.add({id: 'dk-adddoor', el: n}, {first: true}); inBar = b; }
        n.classList.add('dk-adddoor-in');
      } else {
        n.textContent = o.phone || n.textContent;
        if (inBar) { inBar.remove('dk-adddoor'); inBar = null; }
        n.classList.remove('dk-adddoor-in', 'dk-bar-act', 'dk-bar-over');
        if (n.previousSibling !== home) home.parentNode.insertBefore(n, home.nextSibling);
      }
    }
    place();
    document.addEventListener('devkit:form', place);
    document.addEventListener('devkit:bar', function () { inBar = null; place(); });
    return {place: place, el: n};
  }
  var KIT_4A = {sweep: sweep, mini: mini, cover: cover};

  /* ================= REVIEW LANE E: A SIDE SHEET OPEN, AND ROWS THAT EDIT A LIST (a0.7.1 review C1, C2) =================
     THE PAGE BESIDE A SIDE SHEET (C1, the owner's decision 5 of the review).  A side sheet stays at the right, also in a
     right-to-left book (part one, decision 4); while one is open (any form but narrow, not a dialog, not a full sheet,
     not a sheet under the video) <html> carries data-dk-side and --dk-side-open (the sheet's width in px), and
     `devkit:side` ({width}) is fired on the document when it changes.  A page narrows its reading column by it, so
     nothing of the text is under the sheet (lib/appmedia.css does it for the reader), and brings what the sheet is
     about into view (Devkit.sideOpen() -> the width, 0 when none).
       Devkit.rows(box, {items, draw(item, i) -> node | string, edit(i), remove(i), editLabel(item, i),
                         removeLabel(item, i), adds: [{label, title, run()}], empty}) -> {el, set(items), items()}
     A list edited as rows (C2: a book's vocabulary): each row what `draw` gives, then ✎ and ×, both 48 px and named
     for TalkBack by the row; under them the `adds` (＋ word, ＋ verb).  The rows hold no editing of their own: ✎ and ×
     call the page, which owns what a row means and calls set() again. */
  var sideW = 0;
  function sideMark() {
    var w = 0;
    if (state.form !== 'narrow') A.forEach.call(document.querySelectorAll(
      '.dk-sheet[data-dkit].dk-in:not(.dk-dialog):not(.dk-full):not(.dk-below)'), function (s) {
      if (getComputedStyle(s).display !== 'none') w = Math.max(w, s.offsetWidth);
    });
    if (state.form !== 'narrow') w = Math.max(w, pageSides());
    w = Math.min(w, window.innerWidth);
    if (w) { root.setAttribute('data-dk-side', ''); root.style.setProperty('--dk-side-open', w + 'px'); }
    else { root.removeAttribute('data-dk-side'); root.style.removeProperty('--dk-side-open'); }
    if (w !== sideW) { sideW = w; fire('devkit:side', {width: w}); }
  }
  /* review mend (P1, LT4, T6, T8, LT5): A PAGE'S OWN SIDE SHEET counts as the kit's.  The ⚙ sheet (lib/pagesettings.js)
     and a book's contents (#tocpanel, lib/mobilereader.js) are not the kit's sheets, but they stand at the right as
     its side sheets do; each carries data-dk-side-sheet in the app mode, and while one is drawn at the right edge
     (fixed, not the whole width) it marks <html> as a kit side sheet does, so the reading column narrows beside it on
     every form but narrow -- a phone sideways too, where the start of a right-to-left line was under the ⚙ sheet.
     Its showing and hiding is followed by the `hidden` attributes of the page (the ⚙ panel's, the contents' wrap). */
  function pageSides() {
    var w = 0;
    A.forEach.call(document.querySelectorAll('[data-dk-side-sheet]'), function (s) {
      if (!s.getClientRects().length) return;
      var cs = getComputedStyle(s);
      if (cs.position !== 'fixed' || cs.visibility === 'hidden') return;
      var r = s.getBoundingClientRect();
      if (r.width && r.left > 0 && r.right >= window.innerWidth - 2) w = Math.max(w, Math.round(r.width));
    });
    return w;
  }
  if (window.MutationObserver) new MutationObserver(function (ms) {
    for (var i = 0; i < ms.length; i++) {
      var t = ms[i].target;
      if (t.nodeType === 1 && (t.hasAttribute('data-dk-side-sheet') || (t.querySelector && t.querySelector('[data-dk-side-sheet]')))) {
        // after the page has drawn it where it goes (its classes are set in the same task)
        requestAnimationFrame(sideMark);
        return;
      }
    }
  }).observe(root, {attributes: true, subtree: true, attributeFilter: ['hidden', 'data-dk-side-sheet']});
  window.addEventListener('resize', function () { if (sideW || document.querySelector('.dk-sheet[data-dkit].dk-in, [data-dk-side-sheet]')) sideMark(); });
  document.addEventListener('devkit:form', sideMark);
  function rows(box, o) {
    o = o || {};
    var list = el('div', 'dk-rows');
    list.setAttribute('role', 'list');
    var foot = el('div', 'dk-rows-adds');
    var items = [];
    function draw() {
      list.textContent = '';
      if (!items.length && o.empty) list.appendChild(el('p', 'dk-rows-empty', o.empty));
      items.forEach(function (it, i) {
        var r = el('div', 'dk-rows-row');
        r.setAttribute('role', 'listitem');
        var main = el('div', 'dk-rows-main');
        var c = o.draw ? o.draw(it, i) : String(it);
        if (typeof c === 'string') main.textContent = c; else if (c) main.appendChild(c);
        r.appendChild(main);
        var e = button('✎', 'dk-rows-edit', o.editLabel ? o.editLabel(it, i) : 'Change this row');
        e.addEventListener('click', function () { if (o.edit) o.edit(i); });
        var x = button('×', 'dk-rows-remove', o.removeLabel ? o.removeLabel(it, i) : 'Remove this row');
        x.addEventListener('click', function () { if (o.remove) o.remove(i); });
        r.appendChild(e); r.appendChild(x);
        list.appendChild(r);
      });
    }
    (o.adds || []).forEach(function (a) {
      var b = button(a.label, 'dk-rows-add', a.title || a.label);
      b.addEventListener('click', function () { if (a.run) a.run(); });
      foot.appendChild(b);
    });
    box.appendChild(list);
    if (foot.childNodes.length) box.appendChild(foot);
    var api = {el: list, adds: foot, items: function () { return items.slice(); },
               set: function (v) { items = (v || []).slice(); draw(); }};
    api.set(o.items);
    return api;
  }
  KIT_4A.rows = rows;
  KIT_4A.sideOpen = function () { return sideW; };

  /* ================= WORDS (decision 8): one place for the device's words ================= */
  var words = {tap: 'tap', hold: 'hold', partner: '', partnerName: function () { return words.partner || 'a paired computer'; },
    cannot: function (what, why) { return what + ' needs ' + why + ', which this device does not have.'; }};

  window.Devkit = Object.freeze(Object.assign(KIT_4A, {
    version: 1,
    tiles: JOBKIT.tiles, chip: JOBKIT.chip, jobWords: JOBKIT.jobWords, job: JOBKIT.job, sendJob: JOBKIT.sendJob,  // 4B
    pdfSheet: JOBKIT.pdfSheet, pdfSend: JOBKIT.pdfSend, partnerSays: JOBKIT.partnerSays,                          // 4B
    form: function () { return state.form; },
    keyboard: function () { return state.kb; },
    setKeyboard: function (px) { bridgeKb = px == null ? null : Math.max(0, +px || 0); measure(); },
    measure: measure, shortcut: shortcut,
    composing: composing,
    pushBack: pushBack, popBack: popBack, back: back,
    sheet: sheet, dialog: dialog, steps: steps, select: select, keybar: keybar, panes: panes, anchor: anchor,
    draft: draft, leave: leave, meter: meter, progress: progress, upload: upload, halfway: halfway, copyDoc: copyDoc, say: say,
    notice: notice, jobSent: jobSent, news: news, button: button, insert: insert, wrap: wrapIn,
    record: record, slot: slot, pickFile: pickFile,
    keepInView: keepInView, caret: caret, caretInView: caretInView, lines: lines, blockTap: blockTap, words: words,
    band: band, pickBar: pickBar,
    bar: bar,                                                                 // review lane C: the app bar
    shelfHead: shelfHead, addDoor: addDoor, chips: chipsRow                   // review lane F2: the shelf head
  }));
})();

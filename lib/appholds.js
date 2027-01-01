// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A DEVICE HOLDS, the page side (a0.7.1, lane 4A; docs/app-ui.md "What a device holds (4A)" and its "Decided
   with the owner (2026-11-26)").  Loaded by lib/appbridge.js in the app mode only, on every page; it decides by the
   address what it draws:

   * THE SHELVES (/m/books/, /m/videos/, a channel's page, /studio/, /exercises/): each thing a paired computer holds
     and this device does not is a dashed "on <partner>" card in its language's group, saying both sizes in one line
     (decision 1), with Fetch (its sheet: the light fetch or with everything) and, for a video, ▶ Watch.  A hold on a
     card here enters the kit's select mode with *Remove from this device* (decision 6); on the decks and the studio's
     library too, and a deck's own ⋯ has it (fix A).
   * THE GEAR's group *On this device* (the reader, the player, a document): the recordings, the film, the notes'
     recordings, and Remove from this device…; the recordings sheet with the finger drawn down the boxes.
   * THE NARRATION reaching a recording not here stops, with *Fetch and go on* (decision 5).
   * THE PLAYER of a video held without its film: the cover, ▶ Watch from <partner> (streamed through this
     device's own server, nothing kept), the chip, the partner gone mid-film, *<partner> is back* (decision 2).
   * SETTINGS -> What this device holds: AppHolds.settings(sec, body, ctx), called by lib/appsettings.js.
   The doors are lib/appholds.py's (/m/holds/api/...). */
(function () {
  'use strict';
  if (window.AppHolds) return;
  var API = '/m/holds/api/';
  var path = location.pathname;
  var K = null, B = null;

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function btn(label, cls, title) { return K.button(label, cls || '', title || label); }
  function size(n) {
    if (n == null) return 'size not known';
    // a0.8.1: the units Settings' own sizes use (KB), so that one page never says both
    return n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? Math.max(1, Math.round(n / 1e6)) + ' MB' : Math.max(1, Math.round(n / 1e3)) + ' KB';
  }
  // two sizes in figures fine enough to tell apart (the room before and after a Take all): one more decimal, then two;
  // still the same, null (the page says "nearly all of it left after")
  function finer(a, b) {
    function at(n, d) {
      n = +n || 0;
      var u = n >= 1e9 ? [1e9, ' GB'] : n >= 1e6 ? [1e6, ' MB'] : [1e3, ' KB'];
      return parseFloat((n / u[0]).toFixed(d)) + u[1];
    }
    if (size(a) !== size(b)) return [size(a), size(b)];
    for (var d = 1; d <= 2; d++) if (at(a, d) !== at(b, d)) return [at(a, d), at(b, d)];
    return [size(a), null];
  }
  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : (many || one + 's')); }
  function answer(r) {
    return r.text().then(function (t) {
      var j = {};
      try { j = t ? JSON.parse(t) : {}; } catch (e) { j = {ok: false, error: t.slice(0, 200)}; }
      if (!r.ok || j.ok === false) throw new Error(j.error || ('HTTP ' + r.status));
      return j;
    });
  }
  function getJ(what) { return fetch(API + what, {credentials: 'same-origin'}).then(answer); }
  function postJ(what, body) {
    return fetch(API + what, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                              body: JSON.stringify(body || {})}).then(answer);
  }
  function ago(t) {
    if (!t) return '';
    var s = Math.max(0, Date.now() / 1000 - t);
    if (s < 90) return 'a moment ago';
    if (s < 3600) return Math.round(s / 60) + ' min ago';
    var d = new Date(t * 1000), now = new Date();
    var hm = ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2);
    if (d.toDateString() === now.toDateString()) return 'today at ' + hm;
    var y = new Date(now); y.setDate(now.getDate() - 1);
    if (d.toDateString() === y.toDateString()) return 'yesterday at ' + hm;
    return d.toISOString().slice(0, 10) + ' at ' + hm;
  }
  function clock(s) { s = Math.max(0, Math.round(s || 0)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
  function heavyWord(kind, n) { return kind === 'video' ? 'its film' : plural(n || 0, 'recording'); }
  function closeGear() { try { var g = window.ParsehGear && ParsehGear.mounted(); if (g && g.isOpen()) g.close(); } catch (e) {} }
  // a fetch's end, said by a notification only when it ran while the app was in the background (decision 8)
  var hiddenSince = null;
  document.addEventListener('visibilitychange', function () { hiddenSince = document.hidden ? Date.now() : null; });
  function ended(title, text, link) {
    if (document.hidden || hiddenSince) B.notify(title, text, link || location.pathname).catch(function () {});
    else K.say(text);
  }

  /* ============================================================ THE SHELVES: "on <partner>" cards */
  var SHELF = [[/^\/m\/books\/$/, ['book']], [/^\/m\/videos\/$/, ['video']], [/^\/m\/videos\/(?!add\/)[^\/]+\/$/, ['video']],
               [/^\/studio\/$/, ['doc']], [/^\/exercises\/$/, ['deck']]];
  function shelfKinds() { for (var i = 0; i < SHELF.length; i++) if (SHELF[i][0].test(path)) return SHELF[i][1]; return null; }

  function cardLine(c) {
    var p = c.partners[0] || {name: ''};
    var names = c.partners.map(function (x) { return x.name; });
    var who = names.length > 1 ? names.slice(0, 2).join(' and ') : p.name;
    // a0.8.1: the third state, in the words every page uses -- On <computer>
    var line = el('div', 'ah-where');
    line.setAttribute('data-ah-state', 'elsewhere');
    line.appendChild(el('span', 'ah-pin', '⇣ '));
    line.appendChild(document.createTextNode('On '));
    line.appendChild(el('b', '', who));
    var sizes = c.light != null ? ' · ' + size(c.light) + (c.heavy_n ? ', ' + heavyWord(c.kind, c.heavy_n) + ' ' + size(c.heavy) : '') : '';
    line.appendChild(document.createTextNode(sizes));
    return line;
  }

  function card(c, reachable) {
    var p = c.partners[0] || {name: 'a paired computer'};
    var box = el('div', 'm-book app-else');
    box.setAttribute('data-lang', c.lang || '');
    box.setAttribute('data-owner', c.owner);
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', (c.latin || c.title) + ', on ' + p.name);
    if (NEW[c.owner]) { box.setAttribute('data-ah-new', ''); box.appendChild(el('span', 'ah-newmark', 'New')); }
    var ti = el('div', 'm-btitle', c.title);
    // lang and dir as the shelf's own cards have them (lib/mobile.py), else the title's own first letter decides
    if (c.code) ti.setAttribute('lang', c.code);
    ti.setAttribute('dir', c.dir || 'auto');
    box.appendChild(ti);
    if (c.latin) box.appendChild(el('div', 'm-blat', c.latin));
    box.appendChild(cardLine(c));
    var state = el('div', 'ah-state');
    box.appendChild(state);
    var row = el('div', 'ah-cardrow');
    // "<computer> cannot be reached" stands beside the buttons, in the room they have anyway: said later, it moves no card
    row.appendChild(el('span', 'ah-gone'));
    if (c.kind === 'video') {
      var w = btn('▶ Watch', 'ah-watch', 'Watch from ' + p.name + ', streamed');
      w.addEventListener('click', function (e) { e.stopPropagation(); watchFromCard(box, c); });
      row.appendChild(w);
    }
    var f = btn('Take', 'dk-primary ah-fetch', 'Take it onto this device from ' + p.name);
    f.addEventListener('click', function (e) { e.stopPropagation(); fetchSheet(box, c); });
    row.appendChild(f);
    box.appendChild(row);
    box.addEventListener('click', function () { if (!box.classList.contains('ah-busy') && !box.classList.contains('ah-away')) fetchSheet(box, c); });
    box._c = c;
    away(box, !reachable);
    return box;
  }
  function away(box, on) {
    var c = box._c, p = c.partners[0] || {name: ''};
    box.classList.toggle('ah-away', !!on);
    box.querySelectorAll('.ah-fetch, .ah-watch').forEach(function (b) { b.disabled = !!on; });
    box.querySelector('.ah-gone').textContent = on ? p.name + ' cannot be reached' : '';
  }

  function placeCard(node, c) {
    var shelf = document.querySelector('.m-shelf');
    if (shelf) {
      var group = shelf.querySelector('.app-group[data-lang="' + CSS.escape(c.lang) + '"]');
      if (group) { group.appendChild(node); return; }
      var head = shelf.querySelector('.m-lhead[data-lang="' + CSS.escape(c.lang) + '"]');
      if (head) {
        var n = head.nextElementSibling, last = head;
        while (n && !n.classList.contains('m-lhead')) { last = n; n = n.nextElementSibling; }
        last.parentNode.insertBefore(node, last.nextSibling);
        return;
      }
    }
    var box = document.querySelector('.ah-elsewhere');
    if (!box) {
      box = el('section', 'ah-elsewhere');
      box.appendChild(el('h2', 'm-lhead ah-lhead', 'On your computers'));
      var host = shelf || document.querySelector('.m-main, main') || document.body;
      host.appendChild(box);
    }
    box.appendChild(node);
  }

  var NEW = {};
  function newLine(kinds, n) {
    var old = document.querySelector('.ah-newline');
    if (old) old.remove();
    var cards = document.querySelectorAll('.app-else[data-ah-new]');
    if (!cards.length) return;
    var P = n.partner || 'your computer';
    var b = btn(cards.length + ' new on ' + P, 'ah-newline', 'Show what is new on ' + P);
    b.setAttribute('data-ah-newline', String(cards.length));
    b.addEventListener('click', function () { cards[0].scrollIntoView({block: 'center', behavior: 'smooth'}); });
    var shelf = document.querySelector('.m-shelf') || document.querySelector('#deck-cards') || document.querySelector('#cards');
    if (shelf && shelf.parentNode) shelf.parentNode.insertBefore(b, shelf);
    // seen once the shelf has shown it: the mark goes at the next look (decision 9)
    setTimeout(function () { postJ('seen', {}).catch(function () {}); }, 4000);
  }
  /* ---- NOTHING THAT CAN BE PRESSED MOVES BY ITSELF (a0.8.11; docs/app-ui.md "The list") ----
     The page stood with this device's own things open and in sight, and 200 to 400 ms later they were put in groups with the
     computer's and folded: a finger that came down in between pressed something else, or nothing.  Where a computer is
     paired the server now sends the list out of sight, its room kept (lib/appholds.py waiting()), and it is shown here, in
     the same step that groups it.  The page shows it by itself after two seconds, whatever became of this script; from
     there on what is in sight stays where it is, and what comes after is offered in a line under the list (later()). */
  function hidden() { return !!(window.ParsehShelfWait && window.ParsehShelfWait.on); }
  // every sheet of styles the page asked for is in: one that comes after gives the cards another height
  function dressed() {
    return Promise.all([].map.call(document.querySelectorAll('link[rel=stylesheet]'), function (l) {
      return l.sheet || l.disabled ? null : new Promise(function (ok) { l.addEventListener('load', ok); l.addEventListener('error', ok); });
    }));
  }
  function show() {
    if (!hidden()) return;
    var end = function () { if (!hidden()) return; if (BAR) BAR.settle(); window.ParsehShelfWait.end(); };
    // the letters of the titles now in the list are asked for as it is laid out: theirs are other heights too
    if (document.body.offsetHeight && document.fonts && document.fonts.status === 'loading') document.fonts.ready.then(end, end);
    else end();
  }
  function listOf() {
    if (/^\/words\/$/.test(path)) return document.querySelector('[data-words-page] ul.wd-langs');
    var D = doorOf();
    return D && document.querySelector(D.shelf ? '.m-shelf' : D.list);
  }
  // does the list stand before the person, with something in it to press?  (the words an empty one has, and their Add, too)
  function inSight() {
    var l = listOf();
    if (hidden() || !l || l.inert) return false;
    var lit = function (n) { return n.getClientRects().length > 0; };
    return [].some.call(l.querySelectorAll('.m-book, .card, .dk-card, li'), lit) ||
           [].some.call(document.querySelectorAll('.m-empty, main .empty'), lit);
  }
  // the page's own list, where the page draws it from an answer of its own: once it has (data-drawn) -> true when it has
  // this very moment, and nobody can have pressed anything in it
  function drawn(l) {
    if (!l || l.hasAttribute('data-drawn')) return Promise.resolve(false);
    var full = function () { return !!l.firstElementChild && !l.inert; }, was = full();
    return new Promise(function (ok) {
      var mo = new MutationObserver(function () {
        var now = full();
        if (l.hasAttribute('data-drawn') || (now && !was && !hidden())) { mo.disconnect(); ok(now && !was); }
        was = now;
      });
      mo.observe(l, {childList: true, attributes: true, attributeFilter: ['data-drawn', 'inert']});
    });
  }
  /* LATER: what may be put in order only when the person says so -- a line under the list, never over it */
  function later(words, go) {
    var row = document.querySelector('.ah-late');
    if (!row) {
      row = el('div', 'ah-late');
      row.appendChild(el('span', ''));
      row.appendChild(btn('Show', ''));
      var l = listOf(), root = l && l.closest('[data-words-page]');
      var after = root || l || document.querySelector('main').lastElementChild;
      while (after.nextElementSibling && after.nextElementSibling.matches('.m-empty, .empty')) after = after.nextElementSibling;
      after.parentNode.insertBefore(row, after.nextSibling);
    }
    row.firstChild.textContent = words;
    row.lastChild.onclick = go;
  }
  function gather() {
    // the server said that a computer is paired: the bar is asked for with the rest, not after it
    var bar = window.ParsehShelfWait ? loadBar() : null, D = doorOf();
    return Promise.all([getJ('new').catch(function () { return {}; }), getJ('elsewhere'), getJ('here').catch(function () { return null; }), bar,
                        bar && D.takeAll ? fetch('/settings/api/tasks/state?kinds=take-all', {credentials: 'same-origin', cache: 'no-store'})
                          .then(answer).catch(function () { return {}; }) : {}]).then(function (g) {
      var got = {fresh: g[0], j: g[1], here: g[2], tasks: (g[4] || {}).tasks || []};
      return (got.j.partners || []).length ? loadBar().then(dressed).then(function () { return got; }) : got;
    });
  }
  var PLACED = '', HERE = null, MARK = null, LATE = false;
  function cardsFor(kinds, j) {
    var chan = /^\/m\/videos\/([^\/]+)\/$/.exec(path);
    return j.cards.filter(function (c) {
      // a channel's page: only that channel's (a card whose channel was not said is on /m/videos/ only)
      return kinds.indexOf(c.kind) >= 0 && (!chan || c.channel === decodeURIComponent(chan[1]));
    });
  }
  function shelves(kinds) {
    return gather().then(function (g) {
      var paired = (g.j.partners || []).length > 0, D = doorOf();
      if (!paired && !BAR) { place(kinds, g); return; }
      return (D.shelf ? Promise.resolve(false) : drawn(listOf())).then(function (fresh) {
        var P = (g.j.partners[0] || {}).name || 'your computer', cs = cardsFor(kinds, g.j);
        var now = JSON.stringify(cs.map(function (c) { return [c.owner, c.title, c.light, c.heavy]; }));
        if (BAR) {
          // the app brought back: the same things are there, and stay as they stand
          if (now === PLACED) return;
          BAR.later('What is on ' + P + ' has changed', function () { place(kinds, g); });
          return;
        }
        if (fresh || !inSight()) { place(kinds, g); return; }
        LATE = true;
        know(g);
        begin();
        later(cs.length ? plural(cs.length, D.noun[0], D.noun[1]) + ' more on ' + P : 'All the ' + D.noun[1] + ' by language, with a search', function () {
          if (window.AppHolds.select) window.AppHolds.select.leave();
          place(kinds, g);
        });
      });
    });
  }
  function know(g) {
    NEW = {};
    (g.fresh.owners || []).forEach(function (o) { NEW[o] = 1; });
    PARTNERS = g.j.partners || [];
    HERE = g.here;
  }
  // the select mode, once; its lines on the cards again wherever the list is put in order
  function begin() { if (MARK) MARK(); else if (!SELECTS) { SELECTS = true; oneSelect(); } }
  var SELECTS = false;
  function place(kinds, g) {
    var j = g.j, cs = cardsFor(kinds, j), row = document.querySelector('.ah-late');
    know(g);
    LATE = false;
    if (row) row.remove();
    shelfBar(j, g.here);
    document.querySelectorAll('.app-else').forEach(function (n) { n.remove(); });
    var nodes = [];
    cs.forEach(function (c) {
      var node = card(c, c.partners.some(function (p) { return p.reachable; }));
      if (BAR) nodes.push(node); else placeCard(node, c);
    });
    PLACED = JSON.stringify(cs.map(function (c) { return [c.owner, c.title, c.light, c.heavy]; }));
    if (BAR) {
      BAR.away(nodes);
      // looked at, whatever is new or not: decision 9, as newLine() does where there is no bar
      setTimeout(function () { if (!document.hidden) postJ('seen', {}).catch(function () {}); }, 4000);
    } else newLine(kinds, g.fresh);
    begin();
    reachCheck(j);
    resumeTasks();
    // a Take all that runs, or stopped, has its piece over the list: drawn first
    var box = BAR && g.tasks.length && BAR.tasks();
    if (!box || box.firstChild) return show();
    var mo = new MutationObserver(function () { mo.disconnect(); show(); });
    mo.observe(box, {childList: true});
  }

  /* review 2: is the computer there?  The cards say what its last sync said; a computer stopped since answers nothing,
     and the shelf looked as if it could be taken from.  Asked at once (lib/syncheavy.py reach: one cheap ask, 4 s),
     then again every 20 s while it is away and when the app comes back: away, the bar says so over the list and every
     card's Take waits (away()); back, they are as before. */
  var REACH = null;
  function reachCheck(j) {
    var first = (j.cards || []).filter(function (c) { return shelfKinds() && shelfKinds().indexOf(c.kind) >= 0; })[0];
    if (!first || !BAR) return;
    var P = (first.partners[0] || {}).name || 'your computer';
    function ask() {
      clearTimeout(REACH);
      getJ('reach?owner=' + encodeURIComponent(first.owner)).then(function (r) {
        var off = !r.reachable;
        document.querySelectorAll('.app-else').forEach(function (box) { if (box._c) away(box, off); });
        BAR.notice(off ? P + ' cannot be reached now: what is on it can be taken when it answers again.' : null, 'Try again', function () {
          BAR.notice(P + ' cannot be reached now: asking again…'); ask(); });
        if (off) REACH = setTimeout(ask, 20000);
      }, function () { REACH = setTimeout(ask, 20000); });
    }
    ask();
    if (!REACHON) { REACHON = true; window.addEventListener('parseh:resume', ask); }
  }
  var REACHON = false;
  function fetchSheet(box, c) {
    var p = c.partners[0] || {name: 'a paired computer'};
    var content = el('div', 'ah-fetchsheet');
    var ul = el('ul', 'ah-what');
    function li(a, b) { var x = el('li'); x.appendChild(el('span', '', a)); x.appendChild(el('span', 'ah-size', b)); ul.appendChild(x); }
    li('Its text, pictures and what it needs to open', size(c.light));
    if (c.heavy_n) li(c.kind === 'video' ? 'The film: stays on ' + p.name + ' unless you take it'
                                          // review 17: no sentence ending on a bare ⚙ (alone on a line on a phone)
                                          : (c.heavy_n === 1 ? 'The recording: fetched later, where it is played'
                                                             : 'The ' + c.heavy_n + ' recordings: each fetched later, where it is played'), size(c.heavy));
    content.appendChild(ul);
    var roomP = el('p', 'ah-room');
    content.appendChild(roomP);
    Promise.all([B.freeSpace(), B.network()]).then(function (got) {
      var free = got[0], net = got[1];
      roomP.textContent = (free != null ? size(free) + ' free on this device' : '') + (net === 'metered' ? ' · on mobile data' : '');
      content._free = free;
    });
    function go(whole, s) {
      var need = (c.light || 0) + (whole ? (c.heavy || 0) : 0);
      if (content._free != null && need > content._free) {
        roomP.textContent = 'Not enough room: ' + size(need - content._free) + ' more are needed.';
        roomP.classList.add('ah-warn');
        return;
      }
      start(box, c, whole);
      try { s.close('ok'); } catch (e) {}
    }
    var actions = [];
    if (c.heavy_n) actions.push({label: 'Take with everything · ' + size((c.light || 0) + (c.heavy || 0)), run: function (s) { go(true, s); }});
    actions.push({label: 'Take · ' + size(c.light), primary: true, run: function (s) { go(false, s); }});
    K.sheet({title: c.title, content: content, actions: actions});
    content.insertBefore(el('p', 'ah-where-now', 'On ' + p.name + ' · not on this device. Take it, and it stays on this device ' +
      'until you leave it on ' + p.name + ' again.'), content.firstChild);
  }

  var TASKS = {};
  function start(box, c, whole, then) {
    return postJ('fetch', {owner: c.owner, whole: !!whole}).then(function (j) { track(box, c, j.task, then); },
      function (e) { box.querySelector('.ah-state').textContent = e.message; });
  }
  function track(box, c, tid, then) {
    var p = c.partners[0] || {name: ''};
    box.classList.add('ah-busy');
    var st = box.querySelector('.ah-state');
    st.textContent = '';
    var row = box.querySelector('.ah-cardrow');
    row.hidden = true;
    var m = K.mini(st, {});
    try { sessionStorage.setItem('ah-task:' + c.owner, tid); } catch (e) {}
    function tick() {
      getJ('task?id=' + encodeURIComponent(tid)).then(function (t) {
        var total = t.total || 0;
        m.set(t.done, total, (then ? 'Getting the transcript and the glosses · ' + size(total) + ' · then it plays from ' + p.name
                                   : 'Fetching · ' + size(t.done) + ' of ' + size(total)));
        m.state(t.state);
        if (t.state === 'running') { TASKS[c.owner] = setTimeout(tick, 700); return; }
        try { sessionStorage.removeItem('ah-task:' + c.owner); } catch (e) {}
        if (t.state === 'done') {
          ended('Fetched', '“' + c.title + '” is on this device.');
          if (then) return then();
          // the card becomes an ordinary card in place: the shelf drawn again where it is -- once the shelf's page
          // has it (a0.8.3 item 5: the library's page is written again after the fetch, and a reload before that
          // showed the thing nowhere, neither here nor On <computer>)
          var y = window.scrollY;
          try { sessionStorage.setItem('ah-scroll', String(y)); } catch (e) {}
          var name = c.owner.split(':').slice(1).join(':'), t0 = Date.now();
          (function ready() {
            fetch(location.href, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.text(); }).then(function (h) {
              if (!/^\/m\//.test(path) || h.indexOf(name) >= 0 || h.indexOf(name.split('/').pop()) >= 0 || Date.now() - t0 > 15000) location.reload();
              else setTimeout(ready, 600);
            }, function () { location.reload(); });
          })();
          return;
        }
        box.classList.remove('ah-busy');
        st.textContent = '';
        var pct = total ? Math.round(100 * (t.done || 0) / total) : 0;
        var why = /could not be reached|cannot be reached/.test(t.error || '')
          ? 'Stopped at ' + pct + ' %: ' + p.name + ' could not be reached. It goes on from there by itself when ' + p.name + ' is back.'
          : (t.error || 'It stopped.');
        st.appendChild(el('span', 'ah-fail', why));
        var again = btn('Try now', 'ah-again');
        again.addEventListener('click', function (e) { e.stopPropagation(); st.textContent = ''; start(box, c, t.whole, then); });
        st.appendChild(again);
        row.hidden = false;
        ended('Not fetched', '“' + c.title + '”: ' + why);
      }, function () { TASKS[c.owner] = setTimeout(tick, 2000); });
    }
    tick();
  }
  // (the place kept over a reload: before the list is shown, and never again after)
  function resumeTasks() {
    document.querySelectorAll('.app-else').forEach(function (box) {
      var tid = null;
      try { tid = sessionStorage.getItem('ah-task:' + box._c.owner); } catch (e) {}
      if (tid) track(box, box._c, tid);
    });
    try { var y = sessionStorage.getItem('ah-scroll'); if (y) { sessionStorage.removeItem('ah-scroll'); window.scrollTo(0, +y); } } catch (e) {}
  }

  function watchFromCard(box, c) {
    start(box, c, false, function () {
      getJ('here').then(function (j) {
        var t = j.things.filter(function (x) { return x.owner === c.owner; })[0];
        if (t && t.href) location.href = t.href + '?watch=1';
        else location.reload();
      });
    });
  }


  /* ============================================================ THE TAKE BAR on each door (a0.8.3 item 5)
     lib/takebar.js's one control -- search, Language / Kind / On this device · Without its recordings · On <computer>
     · N new, the list grouped by language and folded, the place kept -- mounted here on each door that lists things
     this device can take: the books, the videos (and a channel's page), the studio's documents (with *Take all N
     shown*), the decks, the Words pairs and Settings -> What this device holds.  On the shelves the page's cards
     (lib/mobile.py's) are moved into the bar's list, and the shelf's own find bar and language chips stand down: the
     bar's search and Language filter are theirs.  The studio's and the decks' lists stay the page's own (their
     scripts redraw them); the bar groups them in place. */
  var BAR = null, BARP = null;
  function loadBar() {
    if (window.ParsehTakeBar) return Promise.resolve();
    if (BARP) return BARP;
    BARP = new Promise(function (ok) {
      var l = document.createElement('link');
      l.rel = 'stylesheet'; l.href = '/lib/takebar.css';
      document.head.appendChild(l);
      var s = document.createElement('script');
      s.src = '/lib/takebar.js';
      s.onload = function () { ok(); };
      s.onerror = function () { ok(); };
      document.head.appendChild(s);
    });
    return BARP;
  }
  function loadTasks() {
    if (window.ParsehTasks) return Promise.resolve();
    return new Promise(function (ok) {
      var s = document.createElement('script');
      s.src = '/lib/tasklist.js';
      s.onload = s.onerror = function () { ok(); };
      document.head.appendChild(s);
    });
  }
  var DOORS = [
    [/^\/m\/books\/$/, {door: 'books', kind: 'book', noun: ['book', 'books'], light: 'Without its recordings', shelf: true}],
    [/^\/m\/videos\/$/, {door: 'videos', kind: 'video', noun: ['video', 'videos'], light: 'Without its film', shelf: true, subs: true}],
    [/^\/m\/videos\/(?!add\/)([^\/]+)\/$/, {door: 'channel', kind: 'video', noun: ['video', 'videos'], light: 'Without its film', shelf: true}],
    [/^\/studio\/$/, {door: 'docs', kind: 'doc', noun: ['document', 'documents'], light: 'Without its recordings', list: '#cards',
                      item: 'a.card[data-id]', takeAll: true}],
    // review 15: the door is Exercises: its things are "exercise decks", as Settings' Kind filter says them
    [/^\/exercises\/$/, {door: 'decks', kind: 'deck', noun: ['exercise deck', 'exercise decks'], light: null, list: '#deck-cards', item: 'article.dk-card'}]];
  function doorOf() { for (var i = 0; i < DOORS.length; i++) { var m = DOORS[i][0].exec(path); if (m) return Object.assign({m: m}, DOORS[i][1]); } return null; }
  function cardText(n) {
    return [].slice.call(n.querySelectorAll('h3, .m-btitle, .m-blat, .m-bsub, .sub, .m-bauthor')).map(function (x) { return x.textContent; }).join(' ') ||
           n.getAttribute('data-find') || n.textContent.slice(0, 200);
  }
  function shelfBar(j, here) {
    var D = doorOf();
    // only where a computer is paired: with none, nothing here can be taken and the page stays as it was
    if (BAR || !D || !(j.partners || []).length || !window.ParsehTakeBar) return;
    var byHref = {}, byOwner = {};
    ((here || {}).things || []).forEach(function (t) { byOwner[t.owner] = t; if (t.href) byHref[t.href] = t; });
    var list, before = null;
    if (D.shelf) {
      var shelf = document.querySelector('.m-shelf');
      if (!shelf) return;
      list = el('div', 'tb-shelf');
      shelf.parentNode.insertBefore(list, shelf.nextSibling);
      [].slice.call(shelf.querySelectorAll('.m-book:not(.app-else)')).forEach(function (n) {
        // a video's channel, from the heading it stood under (lib/mobile.py's .m-chead)
        var h = n.previousElementSibling;
        while (h && !h.classList.contains('m-chead') && !h.classList.contains('m-lhead')) h = h.previousElementSibling;
        if (D.subs && h && h.classList.contains('m-chead')) {
          n._tbSub = h.getAttribute('data-find-title') || (h.querySelector('.m-chname') || h).textContent.trim();
          n._tbSubHref = h.getAttribute('data-chan') ? '/m/videos/' + encodeURIComponent(h.getAttribute('data-chan')) + '/' : '';
        }
        list.appendChild(n);
      });
      shelf.hidden = true;
      shelf.classList.add('tb-gone');
      document.querySelectorAll('.shelf-find, .ah-elsewhere').forEach(function (x) { x.hidden = true; });
    } else {
      list = document.querySelector(D.list);
      if (!list) return;
    }
    // the page's own language chips: the bar's Language filter stands for them
    document.querySelectorAll('.dk-shelfhead .parseh-langs').forEach(function (x) { x.hidden = true; x.classList.add('tb-gone'); });
    var P = (j.partners[0] || {}).name || 'your computer';
    function describe(n) {
      var c = n._c;
      if (c) return {lang: c.code || '', kind: c.kind, where: 'away', key: c.owner, bytes: c.light || 0, isNew: !!NEW[c.owner],
                     find: [c.title, c.latin, c.channel_name].join(' '),
                     // a video whose computer named no channel (about() says "Unknown channel") stands with the
                     // device's own under "No channel", as the shelf words it
                     sub: D.subs ? (c.channel && c.channel_name && c.channel_name !== 'Unknown channel' ? c.channel_name : 'No channel') : '',
                     subHref: D.subs && c.channel && c.channel_name !== 'Unknown channel' ? '/m/videos/' + c.channel + '/' : ''};
      var href = n.getAttribute('href') || '';
      var t = D.kind === 'deck' ? byOwner['deck:' + n.getAttribute('data-path')] : byHref[href];
      if (!t && D.kind === 'doc') t = byHref['/studio/doc/' + n.getAttribute('data-id')];
      // a book whose reader is not built yet has no link, only its folder (lib/mobile.py data-book)
      if (!t && n.hasAttribute('data-book')) t = byOwner['book:' + n.getAttribute('data-book')] || {owner: 'book:' + n.getAttribute('data-book')};
      return {lang: n.getAttribute('data-lang') || '', kind: D.kind, where: t && t.state === 'light' ? 'light' : 'here',
              key: t ? t.owner : href || n.getAttribute('data-path') || n.getAttribute('data-id') || '',
              find: cardText(n), sub: D.subs ? (n._tbSub || 'No channel') : '', subHref: n._tbSubHref || ''};
    }
    BAR = ParsehTakeBar.mount({
      hidden: hidden, door: D.door + (D.door === 'channel' ? ':' + D.m[1] : ''), list: list, before: before, partner: P,
      languages: j.languages || [], kinds: [{kind: D.kind}], light: D.light, noun: D.noun,
      items: function (l) { return [].slice.call(l.querySelectorAll(':scope > ' + (D.item || '.m-book'))); },
      describe: describe,
      takeAll: D.takeAll ? function (shown) { takeAll(shown, P, D); } : null});
    if (D.takeAll) loadTasks().then(function () { takeAllTasks(); });
  }
  // THE WORDS PAIRS (the Words page's list of every language, lib/words.js): a row a language, what is here for it --
  // its practice pack, or the computer that offers one (taken on the pair's page, its own door)
  function wordsBar() {
    var root = document.querySelector('[data-words-page]');
    if (!root || BAR) return show();
    Promise.all([loadBar().then(dressed), getJ('elsewhere'), getJ('kinds').catch(function () { return {}; })]).then(function (got) {
      var j = got[1];
      if (!window.ParsehTakeBar || BAR || !(j.partners || []).length) return show();
      var P = (j.partners[0] || {}).name || 'your computer';
      var PACKS = {};
      (got[2].words || []).forEach(function (w) { if (!w.here && w.partner_id) PACKS[w.code] = w; });
      /* review 13: a row says what there is for its language in every case, and a pack on the computer has its Take
         in the row, as every other door's things have: the pack is asked for here, and its page (where the bar of its
         coming is drawn) opens */
      function rowState(li, code, s) {
        if (!s && !li.querySelector('[data-tb-none]')) {
          var no = el('span', 'wd-hubstate', 'no pack here or on ' + P);
          no.setAttribute('data-tb-none', '');
          (li.querySelector('a.wd-lang') || li).appendChild(no);
        }
        var w = PACKS[code];
        if (s === 'offered' && w && !li.querySelector('[data-tb-take]')) {
          var tk = btn('Take · ' + size(w.bytes), 'dk-primary', 'Take the ' + w.title + ' pack from ' + w.partner);
          tk.setAttribute('data-tb-take', code);
          tk.addEventListener('click', function (e) {
            e.preventDefault(); e.stopPropagation();
            tk.disabled = true;
            fetch('/words/api/pack-get', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                  body: JSON.stringify({code: w.code, gloss: w.gloss, from: w.partner_id})}).then(answer).then(function () {
              location.href = w.href;
            }, function (er) { tk.disabled = false; K.say(er.message); });
          });
          var row = el('div', 'tb-wtake');
          row.appendChild(tk);
          li.appendChild(row);
        }
      }
      var mountIt = function () {
        if (BAR || !root.querySelector('ul.wd-langs')) return;
        BAR = ParsehTakeBar.mount({
          hidden: hidden, door: 'words', list: function () { return root.querySelector('ul.wd-langs'); }, watch: root, partner: P,
          languages: j.languages || [], kinds: [{kind: 'pair'}], light: null, noun: ['language', 'languages'],
          describe: function (li) {
            var a = li.querySelector('a.wd-lang'), st = li.querySelector('[data-hub-state]');
            var s = st ? st.getAttribute('data-hub-state') : '';
            rowState(li, a ? a.getAttribute('data-pick') : '', s);
            return {lang: a ? a.getAttribute('data-pick') : '', kind: 'pair', where: s === 'pack' ? 'here' : s === 'offered' ? 'away' : 'none',
                    key: a ? a.getAttribute('data-pick') : '',
                    // the language's names, not the row's words of state (review 13 added "no pack here…")
                    find: [].slice.call(li.querySelectorAll('.wd-native, .wd-name, .wd-also')).map(function (x) { return x.textContent; }).join(' ')};
          }});
      };
      // the list as this launch answers it, not the last one's (words.js draws that first, faded); already in sight, it
      // is put in order when the person says so (later())
      var stood = !!root.querySelector('ul.wd-langs');
      function look() {
        if (BAR || !root.querySelector('ul.wd-langs')) return false;
        var was = stood;
        stood = true;
        if (was && inSight()) later('The practice packs here and on ' + P, function () { document.querySelector('.ah-late').remove(); mountIt(); });
        else if (root.hasAttribute('data-last-known')) return false;
        else { mountIt(); show(); }
        return true;
      }
      if (!look()) new MutationObserver(function (ms, mo) { if (look()) mo.disconnect(); }).observe(root, {childList: true, subtree: true, attributes: true, attributeFilter: ['data-last-known']});
    }, show);
  }
  // THE STUDIO'S *Take all N shown · size* (the owner, 2026-12-09): the count and the size first, then the room left;
  // nothing is fetched before the sheet's button.  One task of the device's (lib/appholds.py take_all): its bar, Stop
  // and Start again are lib/tasklist.js's, and a cut one goes on after a restart.
  function takeAll(shown, P, D) {
    var cs = shown.map(function (n) { return n._c; }).filter(Boolean);
    if (!cs.length) return;
    var bytes = cs.reduce(function (s, c) { return s + (c.light || 0); }, 0);
    var content = el('div', 'ah-fetchsheet');
    content.appendChild(el('p', 'ah-where-now', plural(cs.length, D.noun[0], D.noun[1]) + ' on ' + P + ', ' + size(bytes) +
      ' together. What is already on this device is not counted. Each comes without its recordings; a recording is fetched where it is played.'));
    var roomP = el('p', 'ah-room');
    roomP.setAttribute('data-tb-room', '');
    content.appendChild(roomP);
    var free = null;
    Promise.resolve(B.freeSpace()).then(function (f) {
      free = f;
      // review 22: the room before and after in figures fine enough to differ ("2 MB free · 2 MB left after" said nothing)
      if (f != null) {
        var two = finer(f, f - bytes);
        roomP.textContent = two[0] + ' free on this device · ' + (f - bytes > 0 ? (two[1] ? two[1] + ' left after' : 'nearly all of it left after') : 'not enough room: ' + size(bytes - f) + ' more are needed');
      }
    }, function () {});
    K.sheet({title: 'Take all ' + cs.length + ' shown', content: content, actions: [
      {label: 'Take all ' + cs.length + ' · ' + size(bytes), primary: true, run: function (s) {
        if (free != null && bytes > free) {
          roomP.textContent = 'Not enough room: ' + size(bytes - free) + ' more are needed.';
          roomP.classList.add('ah-warn');
          return;
        }
        postJ('take-all', {owners: cs.map(function (c) { return c.owner; })}).then(function () {
          try { s.close('ok'); } catch (e) {}
          K.say('Taking ' + plural(cs.length, D.noun[0], D.noun[1]) + ' from ' + P + '…');
          takeAllTasks(true);
        }, function (e) { roomP.textContent = e.message; roomP.classList.add('ah-warn'); });
      }}]});
  }
  var TAKING = false, TASKBOX = null;
  function takeAllTasks(started) {
    var box = BAR && BAR.tasks();
    if (!box || !window.ParsehTasks) return;
    if (!box.dataset.on) {
      box.dataset.on = '1';
      TASKBOX = ParsehTasks.mount(box, ['take-all']);
    } else if (started && TASKBOX) TASKBOX.refresh();      // the piece asks again now, not in 15 s
    // the cards become ordinary cards once it is done: the list drawn again where it is, the place kept
    (function look() {
      fetch('/settings/api/tasks/state?kinds=take-all', {credentials: 'same-origin', cache: 'no-store'}).then(answer).then(function (j) {
        var live = (j.tasks || []).some(function (t) { return t.state === 'running' || t.state === 'waiting'; });
        if (BAR) BAR.taking(live);
        if (live) { TAKING = true; setTimeout(look, 1500); return; }
        if (TAKING || started) { TAKING = false; started = false; location.reload(); }
      }, function () { setTimeout(look, 3000); });
    })();
  }

  /* ============================================================ ONE SELECT BAR ON EVERY SHELF
     review lane F1 (the review's D1; the owner's decision 2 of 2026-11-27).  The books, the videos (and a channel's
     page), the documents (the studio's library) and the decks: a hold on a card (or Select) enters the kit's select
     mode, and the bar is the same on all four -- Done first, the count, *Remove from this device* (drawn when a
     computer is paired; live for a selection holding at least one thing a computer's last sync agreed with:
     removeFlow below decides each), *Delete…* (asks; to the bin, Put back in Settings for 30 days), neither filled
     red, both greyed at nothing selected.  The deletions are each kind's own door, the ones its own page uses:
       a book      POST /books/<folder>/<slug>/__delete        (books/.trash/; Put back: /m/holds/api/bin-restore)
       a video     POST /youtube/api/delete {video}             (3E's bin, Settings' Recently deleted videos)
       a document  DELETE /studio/api/docs/<id>                (library/.trash/ in the app mode; bin-restore)
       a deck      DELETE /exercises/api/decks/<folder>/<slug>  (3C's bin, Settings' Recently deleted decks)
     The cards are drawn (and drawn again) by the page's own script on the studio's two shelves, so they are marked
     as they come.  The "on <partner>" cards are not selectable: nothing of them is here. */
  var PARTNERS = [];
  function delOf(card) {
    var h = card.getAttribute('href') || '', m;
    if (card.classList.contains('app-else')) return null;
    if (card.hasAttribute('data-video')) return {kind: 'video', id: card.getAttribute('data-video')};
    if (card.hasAttribute('data-book')) return {kind: 'book', id: card.getAttribute('data-book')};
    if ((m = /^\/books\/(.+)\/reader\/(index\.html)?$/.exec(h))) return {kind: 'book', id: decodeURIComponent(m[1])};
    if (card.matches('article.dk-card[data-path]')) return {kind: 'deck', id: card.getAttribute('data-path')};
    if (card.matches('a.card[data-id]')) return {kind: 'doc', id: card.getAttribute('data-id')};
    return null;
  }
  /* A NOTICE WITH ONE ANSWER (a0.8.5): the kit's sheet as a dialog, Cancel beside the main button only when the
     main button does something more than take a card off -> Promise<true|null> */
  function sheetAsk(title, text, ok, cancel) {
    return new Promise(function (resolve) {
      var done = false;
      function end(v) { if (!done) { done = true; resolve(v); } }
      var acts = [{label: ok, primary: true, run: function (s) { end(true); s.close('ok'); }}];
      if (cancel) acts.unshift({label: 'Cancel', run: function (s) { s.close('cancel'); }});
      K.sheet({title: title, content: el('p', '', text), dialog: true, onClose: function () { end(cancel ? null : true); },
               actions: acts});
    });
  }
  function deleteOne(d) {
    var seg = function (x) { return String(x).split('/').map(encodeURIComponent).join('/'); };
    var go = d.kind === 'book' ? fetch('/books/' + seg(d.id) + '/__delete', {method: 'POST', credentials: 'same-origin'})
      : d.kind === 'video' ? fetch('/youtube/api/delete', {method: 'POST', credentials: 'same-origin',
                                    headers: {'Content-Type': 'application/json'}, body: JSON.stringify({video: d.id})})
      : d.kind === 'deck' ? fetch('/exercises/api/decks/' + seg(d.id), {method: 'DELETE', credentials: 'same-origin'})
      : fetch('/studio/api/docs/' + encodeURIComponent(d.id), {method: 'DELETE', credentials: 'same-origin'});
    return go.then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        // a0.8.5: a thing that was no longer here -- its door says where it went ({gone, said}); the studio's own
        // door answers 404 for a document already gone, which is what was asked for
        if (r.ok && j.gone) return {gone: j.said || 'It was already gone from this device.'};
        if (r.ok && j.ok !== false) return null;
        if (d.kind === 'doc' && r.status === 404) return {gone: 'It was already gone from this device.'};
        return {why: (j && (j.error || j.message)) || 'the server answered ' + r.status};
      });
    }, function (e) { return {why: 'the server did not answer (' + ((e && e.message) || e) + ')'}; });
  }
  /* WHAT THE DELETE BOX KNOWS OF EACH (a0.8.5): a thing sync already deleted, or one kept on the computer only,
     is not "to the bin on this device" -> [ {state, said} | null ] in the order given; null when nothing is paired */
  function goneOf(ds) {
    if (!PARTNERS.length) return Promise.resolve(ds.map(function () { return null; }));
    return Promise.all(ds.map(function (d) {
      return fetch('/settings/api/devices/delete-choice', {method: 'POST', credentials: 'same-origin',
                   headers: {'Content-Type': 'application/json'}, body: JSON.stringify({kind: d.kind, id: d.id})})
        .then(function (r) { return r.json(); })
        .then(function (j) { var g = j && j.gone; return g && (g.state === 'deleted' || g.state === 'elsewhere') ? g : null; },
              function () { return null; });
    }));
  }
  function oneSelect() {
    var decks = /^\/exercises\/$/.test(path), studio = /^\/studio\/$/.test(path);
    var shelfPage = /^\/m\/(books|videos)\/$/.test(path) || /^\/m\/videos\/(?!add\/)[^\/]+\/$/.test(path);
    if (!(decks || studio || shelfPage) || !K.select) return;
    var list = decks ? document.querySelector('#deck-cards') : studio ? document.querySelector('#cards')
             : document.querySelector('.tb-shelf') || document.querySelector('.m-shelf');      // the take bar's list first
    if (!list) return;
    // a shelf not in order yet (later()): what holds it, so that a hold works before and after
    if (LATE && shelfPage) list = list.parentNode;
    var noun = decks ? 'exercise deck' : studio ? 'document' : /^\/m\/books\//.test(path) ? 'book' : 'video';
    var asked = HERE ? {then: function (f) { f(HERE); }} : getJ('here');        // known already: in the same step
    asked.then(function (j) {
      var byHref = {}, docs = {}, held = {}, titles = {}, states = {};
      j.things.forEach(function (t) {
        states[t.owner] = t;
        if (t.href) byHref[t.href] = t.owner;
        if (t.kind === 'doc') docs[t.owner.split('/').pop()] = t.owner;
        held[t.owner] = !!t.held;
      });
      function titleOf(card) {
        var t = card.querySelector('h3, .m-blat, .m-btitle');
        return t ? t.textContent.trim() : '';
      }
      function mark() {
        list.querySelectorAll(decks ? 'article.dk-card[data-path]' : studio ? 'a.card[data-id]' : '.m-book').forEach(function (c) {
          var d = delOf(c);
          if (!d) return;
          c.setAttribute('data-ah-del', d.kind + ':' + d.id);
          c.classList.add('dk-item');
          var o = decks ? 'deck:' + d.id : studio ? docs[d.id] : d.kind === 'book' ? 'book:' + d.id : byHref[c.getAttribute('href') || ''];
          if (o) { c.setAttribute('data-ah-item', o); titles[o] = titleOf(c); }
          // a0.8.1 (decisions 10, 12): the card says its state, and the line opens Where it is
          var t = o && states[o];
          if (t && PARTNERS.length && !LATE && !c.querySelector('.ah-here')) {
            var ln = el('button', 'ah-where ah-here', (t.made_here ? '✓ On this device · made here' : '✓ ' + t.words));
            ln.type = 'button';
            ln.setAttribute('data-ah-state', t.made_here ? 'made' : t.state);
            ln.setAttribute('aria-label', 'Where it is: ' + (t.made_here ? 'on this device, made here' : t.words));
            ln.addEventListener('click', function (e) {
              e.preventDefault(); e.stopPropagation();
              if (c.closest('.dk-selecting')) return;
              var ti = {}, sw = {}; ti[o] = titles[o]; sw[o] = t.words;
              removeFlow([o], function (gone) { if (gone && gone.length) location.reload(); }, ti, sw);
            });
            c.appendChild(ln);
          }
        });
      }
      mark();
      MARK = mark;
      if (decks || studio) new MutationObserver(mark).observe(list, {childList: true});
      var ownersOf = function (items) { return items.map(function (it) { return it.getAttribute('data-ah-item'); }).filter(Boolean); };
      var actions = [];
      // a0.8.1 (decision 13): never the holding pair beside Delete -- *Where it is…* opens the sheet that says where each
      // selected thing is and holds Leave on <computer>
      if (PARTNERS.length) actions.push({label: 'Where it is…', id: 'ah-sel-where',
        title: 'Where it is: on this device, on ' + (PARTNERS[0].name || 'your computer') + ', or both',
        enabled: function (items) { return ownersOf(items).some(function (o) { return held[o]; }); },
        run: function (items) { removeFlow(ownersOf(items), function () { location.reload(); }, titles); }});
      actions.push({label: 'Delete…', id: 'ah-sel-delete', keep: true,
        title: 'Delete: to the bin on this device, put back from Settings for 30 days',
        run: function (items) {
          var ds = items.map(delOf).filter(Boolean);
          if (!ds.length) return;
          var one = ds.length === 1 ? (titleOf(items[0]) || 'this ' + noun) : '';
          goneOf(ds).then(function (gone) {
            var away = gone.filter(Boolean), kept = ds.length - away.length;
            var ask;
            if (one && away.length) {
              // one thing, not on this device: what is true, and OK takes the card away (the door answers "gone";
              // one kept on the computer only is deleted there)
              ask = sheetAsk('“' + one + '”', away[0].said + (away[0].state === 'elsewhere'
                ? ' Deleting deletes it there at the next sync, and it is kept there for a day.' : ' It is taken off this page.'),
                away[0].state === 'elsewhere' ? 'Delete on every device' : 'OK', away[0].state === 'elsewhere');
            } else {
              ask = K.dialog({title: one ? 'Delete “' + one + '”?' : 'Delete ' + plural(ds.length, noun) + '?',
                        text: (kept === 1 ? 'It goes' : 'They go') + ' to the bin on this device; Settings → What this ' +
                              'device holds puts ' + (kept === 1 ? 'it' : 'them') + ' back for 30 days.' +
                              (away.length ? ' ' + plural(away.length, noun) + ' of them ' + (away.length === 1 ? 'is' : 'are') +
                                             ' no longer on this device: only taken off this page.' : ''),
                        ok: 'Delete', cancel: 'Keep ' + (ds.length === 1 ? 'it' : 'them')});
            }
            return ask;
          }).then(function (yes) {
            if (!yes) return;
            ds.reduce(function (p, d) { return p.then(function (out) {
              return deleteOne(d).then(function (x) {
                if (x && x.why) out.bad.push(x.why); else if (x && x.gone) out.gone.push(x.gone); else out.binned++;
                return out;
              });
            }); }, Promise.resolve({bad: [], gone: [], binned: 0})).then(function (out) {
              if (out.bad.length) { sel.leave(); K.sheet({dialog: K.form() !== 'narrow', title: 'Not deleted',
                content: el('p', '', out.bad.join('; ')), actions: [{label: 'OK', primary: true, run: function (s2) { s2.close('ok'); }}]});
                return; }
              var said = [];
              if (out.binned) said.push(out.binned === 1 ? 'Deleted: it is in the bin for 30 days.'
                                                         : out.binned + ' deleted: they are in the bin for 30 days.');
              if (out.gone.length) said.push(one ? '“' + one + '”: ' + out.gone[0]
                                                 : plural(out.gone.length, noun) + ' already gone: taken off this page.');
              try { sessionStorage.setItem('ah-said', said.join(' ')); } catch (e) {}
              location.reload();
            });
          });
        }});
      var sel = K.select(list, {item: '[data-ah-del]', barLabel: noun.replace(/^./, function (x) { return x.toUpperCase(); }) + 's selected',
        label: function (it) { return 'Select ' + titleOf(it); },
        countText: function (n) { return n + ' selected'; },
        actions: actions});
      window.AppHolds.select = sel;
    }, function () {});
  }
  // what a deletion said, once the shelf has come back
  try {
    var said = sessionStorage.getItem('ah-said');
    if (said) { sessionStorage.removeItem('ah-said'); setTimeout(function () { if (K) K.say(said); var t = el('div', 'ah-toast', said);
      t.setAttribute('role', 'status'); document.body.appendChild(t); setTimeout(function () { t.remove(); }, 3200); }, 400); }
  } catch (e) {}

  /* ============================================================ WHERE IT IS (a kit sheet; a0.8.1)
     The one sheet that says where a thing is, in the three states every page uses, and holds *Leave on <computer>*
     (what "Remove from this device" was: nothing deleted anywhere).  Opened from the select bar, the ⚙ of a thing's
     page, a deck's ⋯ and Settings' list. */
  function titleOf(o, fallback) { return fallback || o.split('/').pop(); }
  function removeFlow(owners, after, titles, states) {
    titles = titles || {};
    postJ('can-remove', {owners: owners}).then(function (j) {
      var A = j.answers, ok = owners.filter(function (o) { return A[o] && A[o].ok; });
      var no = owners.filter(function (o) { return !(A[o] && A[o].ok); });
      var box = el('div', 'ah-remove');
      var title, actions;
      if (owners.length === 1 && no.length === 1) {
        var a = A[owners[0]] || {};
        if (a.reason === 'only-copy') {
          title = 'Only on this device';
          box.setAttribute('data-ah-only', '');
          box.appendChild(el('p', '', 'It was made here and no paired computer has it yet, so it cannot be left anywhere: it stays on this device. Deleting it is Delete…, on its own page.'));
          actions = [{label: 'Keep it', primary: true, run: function (s) { s.close('keep'); }}];
        } else if (a.reason === 'unsent') {
          var who = (a.partners || [])[0] || 'your computer';
          title = 'On this device · not yet on ' + who;
          box.appendChild(el('p', '', 'A change made here has not reached ' + who + '.'));
          actions = [{label: 'Not now', run: function (s) { s.close('no'); }},
                     {label: 'Sync now, then leave it on ' + who, primary: true, run: function (s) { s.close('sync'); doRemove(owners, true, after); }}];
        } else {
          title = a.reason === 'editor' ? 'Open in the editor' : a.reason === 'pending' ? 'Sync is not finished with it' : 'Stays on this device';
          box.appendChild(el('p', '', (a.why || 'It cannot be left there now.').replace(/^./, function (x) { return x.toUpperCase(); }) + '.'));
          actions = [{label: 'OK', primary: true, run: function (s) { s.close('ok'); }}];
        }
      } else {
        var first = A[ok[0]] || {}, p = (first.partners || [])[0] || {name: 'your computer'};
        var bytes = ok.reduce(function (n, o) { return n + ((A[o] || {}).bytes || 0); }, 0);
        title = ok.length === 1 ? '“' + titleOf(ok[0], titles[ok[0]]) + '” · where it is' : ok.length + ' things · where they are';
        var st = (states || {})[ok[0]];
        box.appendChild(el('p', 'ah-rm-state', (ok.length === 1 && st ? st : 'On this device') + ' · and on ' + p.name +
                                               (p.reachable === false ? ' (cannot be reached now; it had exactly this version at its sync ' + ago(p.at) + ')'
                                                                      : ' (as of its sync ' + ago(p.at) + ')') + '.'));
        box.appendChild(el('p', 'ah-rm-said', 'Leave ' + (ok.length === 1 ? 'it' : 'them') + ' on ' + p.name + ': ' + size(bytes) +
                                              ' freed here, nothing deleted anywhere; the shelf shows ' + (ok.length === 1 ? 'it' : 'them') +
                                              ' as On ' + p.name + ', and Take brings ' + (ok.length === 1 ? 'it' : 'them') + ' back.'));
        if (no.length) {
          box.appendChild(el('p', 'ah-rm-no', 'Stays on this device:'));
          var ul = el('ul');
          no.forEach(function (o) { ul.appendChild(el('li', '', titleOf(o, titles[o]) + ': ' + ((A[o] || {}).why || 'it cannot be left there now'))); });
          box.appendChild(ul);
        }
        actions = ok.length ? [{label: 'Keep it here', run: function (s) { s.close('keep'); }},
                               {label: 'Leave on ' + p.name, primary: true, run: function (s) { s.close('remove'); doRemove(ok, false, after, p.name); }}]
                            : [{label: 'OK', primary: true, run: function (s) { s.close('ok'); }}];
      }
      K.sheet({dialog: K.form() !== 'narrow', title: title, content: box, actions: actions});
    }, function (e) { K.say(e.message); });
  }
  function doRemove(owners, syncFirst, after, P) {
    postJ('remove', {owners: owners, sync: true}).then(function (j) {
      var gone = owners.filter(function (o) { return j.answers[o] && j.answers[o].ok; });
      var left = owners.filter(function (o) { return !(j.answers[o] && j.answers[o].ok); });
      if (left.length && syncFirst) return removeFlow(left, after);
      K.say(gone.length ? 'Left on ' + (P || 'your computer') + '.' : 'Nothing was left there: it stays on this device.');
      if (after) after(gone, j);
    }, function (e) { K.say(e.message); });
  }

  /* ============================================================ A THING'S OWN PAGE: the gear's group */
  function ownerOfPage() {
    var m = /^\/books\/([^\/]+\/[^\/]+)\/reader\//.exec(path);
    if (m) return Promise.resolve('book:' + decodeURIComponent(m[1]));
    if (/^\/youtube\/v\/[^\/]+\/$/.test(path) || /^\/studio\/doc\/[^\/]+$/.test(path)) {
      return getJ('here').then(function (j) {
        var t = j.things.filter(function (x) { return x.href === path; })[0];
        return t ? t.owner : null;
      });
    }
    return Promise.resolve(null);
  }

  var U = null, owner = null, gearBox = null, pollT = 0;
  function gearGroup() {
    gearBox = document.getElementById('ah-gear');
    if (!gearBox) {
      gearBox = el('div', 'ah-gear');
      gearBox.id = 'ah-gear';
      gearBox.hidden = true;
      // its home is a hidden holder: the gear borrows the group while it is up and gives it back after
      var home = el('div', 'ah-home');
      home.hidden = true;
      home.appendChild(gearBox);
      (document.body || document.documentElement).appendChild(home);
    }
    return gearBox;
  }
  function loadUnit() {
    return getJ('unit?owner=' + encodeURIComponent(owner)).then(function (u) { U = u; drawGear(); return u; });
  }
  function counts(files) {
    var c = {n: files.length, here: 0, hereB: 0, awayB: 0, fetching: 0, waiting: 0, failed: 0};
    files.forEach(function (f) {
      if (f.here) { c.here++; c.hereB += f.size || 0; } else c.awayB += f.size || 0;
      if (f.state === 'fetching') c.fetching++;
      if (f.state === 'waiting' || f.state === 'editor') c.waiting++;
      if (f.state === 'failed') c.failed++;
    });
    return c;
  }
  function gearRow(label, line, buttons) {
    var r = el('div', 'ah-grow');
    var t = el('div', 'ah-gtext');
    t.appendChild(el('div', 'ah-glabel', label));
    if (line) t.appendChild(el('div', 'ah-gline', line));
    r.appendChild(t);
    var bs = el('div', 'ah-gbtns');
    (buttons || []).forEach(function (b) { bs.appendChild(b); });
    r.appendChild(bs);
    return r;
  }
  function drawGear() {
    var g = gearGroup();
    g.innerHTML = '';
    if (!U || !U.here) { g.hidden = true; return; }
    var p = U.partner || {name: ''}, P = p.name || 'your computer';
    var c = counts(U.files);
    var show = !!p.id || c.here < c.n;
    if (U.kind === 'book' || U.kind === 'doc') {
      if (c.n) {
        if (U.made_here) g.appendChild(gearRow('Recordings · ' + c.n + ' · ' + size(c.hereB), 'made on this device: its recordings stay'));
        else {
          var bits = [];
          if (c.fetching) bits.push('fetching ' + c.fetching);
          if (c.waiting) bits.push(c.waiting + ' waiting');
          if (c.awayB) bits.push(size(c.awayB) + ' more on ' + P);
          var choose = btn('Choose…', '', 'Choose which recordings are on this device');
          choose.addEventListener('click', function () { closeGear(); recordingsSheet(); });
          g.appendChild(gearRow('Recordings · ' + c.here + ' of ' + c.n + ' here · ' + size(c.hereB), bits.join(', '), [choose]));
        }
      }
    } else if (U.kind === 'video' && c.n) {
      var f = U.files[0];
      if (f.here) {
        var bs = [];
        if (!U.made_here && !U.free_refused) {
          var free = btn('Free ' + size(f.size));
          free.addEventListener('click', function () { postJ('free-files', {unit: owner, inners: [f.inner]}).then(function () { K.say('Freed.'); loadUnit(); }, function (e) { K.say(e.message); }); });
          bs.push(free);
        }
        g.appendChild(gearRow('The film · here · ' + size(f.size), U.made_here ? 'made on this device: its film stays' : '', bs));
      } else {
        var w = btn('▶ Watch from ' + P, 'dk-primary');
        w.addEventListener('click', function () { closeGear(); if (window.AppHolds._watch) window.AppHolds._watch(); });
        var fe = btn('Fetch · ' + size(f.size));
        fe.addEventListener('click', function () { postJ('fetch-files', {unit: owner, inners: [f.inner]}).then(function () { closeGear(); poll(); if (window.AppHolds._fetching) window.AppHolds._fetching(); }); });
        var line = f.state === 'fetching' ? 'fetching ' + (f.size ? Math.round(100 * (f.have || 0) / f.size) + ' %' : '') : f.state === 'failed' ? 'stopped: ' + (f.error || '') : '';
        g.appendChild(gearRow('The film · on ' + P + ' · ' + size(f.size), line, [w, fe]));
      }
    }
    if (U.notes && U.notes.n) {
      var nb = [];
      if (U.notes.here < U.notes.n) {
        var nf = btn('Fetch');
        nf.addEventListener('click', function () { notesDo('fetch'); });
        nb.push(nf);
      }
      g.appendChild(gearRow('The notes’ recordings · ' + U.notes.n + ' · ' + size(U.notes.bytes + U.notes.away_bytes),
                            U.notes.here + ' here', nb));
    }
    // a0.8.1: the state in the words every page uses, and *Where it is…* (Leave on <computer> inside it)
    var stw = U.made_here ? 'On this device · made here' : c.n && c.here < c.n
      ? 'On this device, without its ' + (U.kind === 'video' ? 'film' : 'recordings') : 'On this device';
    var rm = btn('Where it is…', 'ah-gwhere');
    rm.addEventListener('click', function () {
      closeGear();
      var t = {}, sw = {}; t[owner] = U.title; sw[owner] = stw;
      removeFlow([owner], function (gone) {
        if (gone.length) location.href = owner.indexOf('book:') === 0 ? '/m/books/' : owner.indexOf('video:') === 0 ? '/m/videos/' : '/studio/';
      }, t, sw);
    });
    var gr = gearRow(stw, p.id ? 'and on ' + P : '', [rm]);
    gr.setAttribute('data-ah-state', U.made_here ? 'made' : c.n && c.here < c.n ? 'light' : 'whole');
    g.appendChild(gr);
    g.setAttribute('data-summary', c.n ? (U.kind === 'video' ? (c.here ? 'the film here' : 'the film on ' + P) : c.here + ' of ' + c.n + ' recordings here') : '');
    g.hidden = !show && !c.n;
    if (c.fetching || c.waiting) poll();
    try { var gear = window.ParsehGear && ParsehGear.mounted(); if (gear && gear.refresh) gear.refresh(); } catch (e) {}
  }
  function notesDo() {
    postJ('fetch-notes', {owner: owner}).then(function () { poll(); }, function (e) { K.say(e.message); });
  }
  function poll() {
    clearTimeout(pollT);
    pollT = setTimeout(function () { loadUnit().then(function () { if (sheetApi && sheetApi.open) sheetApi.redraw(); }); }, 1500);
  }

  /* ============================================================ THE RECORDINGS SHEET (the keep sheet, in the app) */
  var sheetApi = null;
  function recordingsSheet() {
    if (!U) return;
    var P = (U.partner || {}).name || 'your computer';
    var box = el('div', 'ah-recs');
    var sw = el('label', 'ah-switch');
    var swIn = el('input');
    swIn.type = 'checkbox';
    swIn.setAttribute('role', 'switch');
    swIn.checked = !!U.keep_all;
    sw.appendChild(swIn);
    sw.appendChild(el('span', '', 'Keep all of this ' + (U.kind === 'doc' ? 'document' : 'book') + '’s recordings here, new ones too'));
    box.appendChild(sw);
    box.appendChild(el('p', 'ah-lead', 'Ticked is on this device. Tick to fetch from ' + P + ', untick to give the room back. ' +
                    'A finger drawn down the boxes takes every one it crosses; the strip at the right scrolls.'));
    var two = el('div', 'ah-two');
    var all = btn('Select all'), none = btn('Clear all');
    two.appendChild(all); two.appendChild(none);
    box.appendChild(two);
    var list = el('div', 'ah-list');
    list.setAttribute('role', 'group');
    list.setAttribute('aria-label', 'Recordings');
    box.appendChild(list);
    var ticks = [];
    function draw() {
      list.innerHTML = '';
      ticks = [];
      var chap = null;
      U.files.forEach(function (f) {
        var w = f.where || {};
        if ((w.chapter || '') !== chap) {
          chap = w.chapter || '';
          if (chap) list.appendChild(el('div', 'ah-chap', chap));
        }
        var row = el('label', 'ah-row');
        row.setAttribute('data-sweep', '');
        row.setAttribute('data-state', f.state);
        var b = el('input');
        b.type = 'checkbox';
        b.checked = f.here || f.state === 'fetching' || f.state === 'waiting' || f.state === 'editor';
        b.dataset.was = b.checked ? '1' : '';
        b.dataset.size = f.size || 0;
        b.dataset.inner = f.inner;
        row.appendChild(b);
        var t = el('span', 'ah-rtext');
        t.appendChild(el('span', 'ah-rsec', w.section || w.line || f.inner.split('/').pop()));
        var sub = f.state === 'fetching' ? 'fetching ' + (f.size ? Math.round(100 * (f.have || 0) / f.size) : 0) + ' %'
          : f.state === 'waiting' ? 'waiting' : f.state === 'editor' ? 'waiting for the editor to close'
          : f.state === 'failed' ? 'stopped: ' + (f.error || P + ' cannot be reached') : (w.from ? w.from + (w.to ? ' – ' + w.to : '') : '');
        t.appendChild(el('span', 'ah-rdim', sub));
        if (f.state === 'fetching') { var pb = el('progress', 'ah-rbar'); pb.max = f.size || 1; pb.value = f.have || 0; t.appendChild(pb); }
        row.appendChild(t);
        row.appendChild(el('span', 'ah-size', size(f.size)));
        b.addEventListener('change', total);
        list.appendChild(row);
        ticks.push(b);
      });
      if (U.notes && U.notes.n) {
        var nr = el('div', 'ah-row ah-notesrow');
        nr.appendChild(el('span', 'ah-rtext', 'The notes’ recordings · ' + U.notes.n));
        nr.appendChild(el('span', 'ah-size', size(U.notes.bytes + U.notes.away_bytes)));
        list.appendChild(nr);
      }
      total();
    }
    var foot = null;
    function plan() {
      var get = [], fr = [], gb = 0, fb = 0;
      ticks.forEach(function (t) {
        if (t.checked && !t.dataset.was) { get.push(t.dataset.inner); gb += +t.dataset.size; }
        if (!t.checked && t.dataset.was) { fr.push(t.dataset.inner); fb += +t.dataset.size; }
      });
      return {get: get, free: fr, gb: gb, fb: fb};
    }
    function total() {
      if (!foot) return;
      var p = plan();
      var words = p.get.length && p.free.length ? 'Fetch ' + p.get.length + ' · ' + size(p.gb) + ', free ' + p.free.length
        : p.get.length ? 'Fetch ' + p.get.length + ' · ' + size(p.gb)
        : p.free.length ? 'Free ' + p.free.length + ' · ' + size(p.fb) : 'Nothing to change';
      foot.textContent = words;
      foot.disabled = !p.get.length && !p.free.length;
    }
    all.addEventListener('click', function () { ticks.forEach(function (t) { t.checked = true; }); total(); });
    none.addEventListener('click', function () { ticks.forEach(function (t) { t.checked = false; }); total(); });
    swIn.addEventListener('change', function () {
      postJ('keep-all', {owner: owner, on: swIn.checked}).then(function () { loadUnit().then(draw); }, function (e) { K.say(e.message); });
    });
    var acts = [{label: 'Nothing to change', primary: true, run: function (s) {
      var p = plan();
      var room = p.gb ? B.freeSpace() : Promise.resolve(null);
      room.then(function (free) {
        if (free != null && p.gb > free) { K.say('Not enough room: ' + size(p.gb - free) + ' more are needed.'); foot.textContent = 'Not enough room: ' + size(p.gb - free) + ' more'; return; }
        var jobs = [];
        if (p.free.length) jobs.push(postJ('free-files', {unit: owner, inners: p.free}));
        if (p.get.length) jobs.push(postJ('fetch-files', {unit: owner, inners: p.get}));
        Promise.all(jobs).then(function () { loadUnit().then(draw); poll(); }, function (e) { K.say(e.message); });
      });
    }}];
    sheetApi = K.sheet({title: 'Recordings on this device', content: box, actions: acts});
    sheetApi.el.classList.add('ah-recsheet');
    foot = acts[0].button;
    sheetApi.redraw = function () {
      var y = sheetApi.body.scrollTop;
      draw();
      sheetApi.body.scrollTop = y;
    };
    draw();
    K.sweep(list, {row: '.ah-row[data-sweep]'});
  }

  /* ============================================================ THE NARRATION meets a recording not here (decision 5) */
  function narration() {
    var bar = null, line = null;
    function missingFor(media) {
      if (!U || !U.files) return null;
      var src = '';
      try { src = decodeURIComponent(new URL(media.currentSrc || media.src, location.href).pathname); } catch (e) { return null; }
      return U.files.filter(function (f) { return !f.here && src.slice(-(f.inner.length + 1)) === '/' + f.inner; })[0] || null;
    }
    function nameOf(f) {
      var w = f.where || {};
      return (w.chapter ? w.chapter.replace(/^chapter\s+/i, '') + ' · ' : '') + (w.section || f.inner.split('/').pop());
    }
    // one recording fetched: `here` once it is on this device, `not` with the reason otherwise
    function bring(f, here, not) {
      var p = U.partner || {name: 'your computer'};
      postJ('fetch-files', {unit: owner, inners: [f.inner]}).then(function () {
        (function wait() {
          loadUnit().then(function () {
            var g = U.files.filter(function (x) { return x.inner === f.inner; })[0];
            if (g && g.here) { here(); return; }
            if (g && g.state === 'failed') { not(g.error || p.name + ' cannot be reached'); return; }
            setTimeout(wait, 1000);
          }, function () { setTimeout(wait, 1000); });
        })();
      }, function (e) { not(e.message); });
    }
    /* THE READER'S OWN LINE ABOUT A SOUND THAT DID NOT LOAD (#warn, lib/tex2html.py), where the book is held without
       that recording: nothing is broken and there is no file to pick, so it says where the recording is and fetches it
       (a0.8.11; it said "audio not seekable — pick the file").  Said as the page opens, for the sound it opens with,
       and again for each other one it comes to; taken away when a sound loads. */
    function warnSays(media) {
      var w = document.getElementById('warn'), f = w && media ? missingFor(media) : null;
      if (!f) { if (line) { line.remove(); line = null; w.style.display = 'none'; } return; }
      if (line && line._f === f.inner && line.isConnected) return;
      var p = U.partner, reach = p && p.reachable !== false, one = U.files.length === 1, at = f.where || {};
      w.textContent = '';
      line = el('span', 'ah-recline');
      line._f = f.inner;
      var said = el('span', '', (one ? 'Its recording' : 'The recording of ' + ([at.chapter, at.section].filter(Boolean).join(' · ') || nameOf(f))) +
                    (p ? ' is on ' + p.name + (reach ? '' : ', which cannot be reached now') : ' is not on this device') + '.');
      said.setAttribute('role', 'status');
      line.appendChild(said);
      if (reach) {
        var b = btn('Fetch it · ' + size(f.size), 'ah-recfetch');
        b.addEventListener('click', function () {
          b.disabled = true;
          said.textContent = 'Fetching it from ' + p.name + '…';
          bring(f, function () { if (media.error || missingFor(media) === null) media.load(); warnSays(media); },
                function (why) { said.textContent = 'Not fetched: ' + why; b.disabled = false; });
        });
        line.appendChild(b);
      }
      w.appendChild(line);
      w.style.display = 'inline';
    }
    var sound = document.getElementById('audio');
    if (sound) {
      ['error', 'emptied', 'loadedmetadata'].forEach(function (n) { sound.addEventListener(n, function () { warnSays(sound); }); });
      warnSays(sound);
    }
    function stop(media, f) {
      try { media.pause(); } catch (e) {}
      if (bar && bar.open) return;
      var p = U.partner || {name: 'your computer'}, name = nameOf(f);
      var reach = p.reachable !== false;
      var acts = reach ? [{label: 'Fetch and go on', primary: true, run: function (api) {
        api.setText('Fetching ' + name + ' from ' + p.name + '…');
        bring(f, function () { api.close('done'); media.load(); var pr = media.play(); if (pr) pr.catch(function () {}); },
              function (why) { api.setText('Not fetched: ' + why); });
      }}] : [];
      bar = K.pickBar({text: 'The next recording, ' + name + ', is on ' + p.name + (reach ? ' · ' + size(f.size) : ', which cannot be reached'),
                       actions: acts.concat([{label: 'Close', run: function (api) { api.close('x'); }}])});
    }
    function look(e) {
      var m = e.target;
      if (!m || !/^(AUDIO|VIDEO)$/.test(m.tagName)) return;
      var f = missingFor(m);
      if (f) stop(m, f);
    }
    document.addEventListener('play', look, true);
    // a recording not here fails to load before anybody presses ▶ (its error came before this script), and an
    // element in error never plays nor says "play": the ask to play is where the narration meets it
    // and the reader's own ▶ (or a paragraph's number) never asks an element in error to play: its seek waits for
    // metadata that never come.  So a tap on them is looked at a moment later, once the reader chose its file
    document.addEventListener('click', function (e) {
      var t = e.target && e.target.closest ? e.target.closest('#play, .nc-play, .lab, [data-sub], .sub-num') : null;
      if (!t) return;
      setTimeout(function () {
        var a = document.getElementById('audio');
        var f = a ? missingFor(a) : null;
        if (f) stop(a, f);
      }, 350);
    }, true);
    var real = HTMLMediaElement.prototype.play;
    HTMLMediaElement.prototype.play = function () {
      var f = /^(AUDIO|VIDEO)$/.test(this.tagName) ? missingFor(this) : null;
      if (f) { stop(this, f); return Promise.resolve(); }
      return real.apply(this, arguments);
    };
  }

  /* ============================================================ THE PLAYER of a video held without its film (decision 7) */
  function player() {
    // the page's config is written further down the page than this script's start (lib/appmedia.js, CFG)
    if (!window.YTFRANK && document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', player, {once: true}); return; }
    var CFG = window.YTFRANK || {};
    var S = CFG.streamed;
    if (!S) return;
    var film = document.getElementById('film');
    if (!film) { setTimeout(player, 300); return; }
    var P = (U && U.partner && U.partner.name) || 'your computer';
    var cov = K.cover(film), chip = null, lastT = 0, stall = 0, watching = false, told = false, probing = 0;
    film.setAttribute('data-ah-streamed', '');
    function chipShow(extra) {
      if (!chip) { chip = el('div', 'ah-chip'); film.parentNode.insertBefore(chip, film.nextSibling); }
      chip.textContent = '⇄ from ' + P + ' · nothing kept here' + (extra || '');
      chip.style.left = (film.offsetLeft + 8) + 'px'; chip.style.top = (film.offsetTop + 8) + 'px';
      chip.hidden = false;
      clearTimeout(chip._t);
      chip._t = setTimeout(function () { chip.hidden = true; }, 4000);
    }
    function first() {
      cov.set({title: 'The film is on ' + P + ' · ' + size(S.size), note: 'The lines, the glosses and the notes are here.',
               actions: [{label: '▶ Watch from ' + P, primary: true, run: watch},
                         {label: 'Fetch the film · ' + size(S.size), run: fetchFilm}]});
    }
    function watch() {
      cov.hide();
      watching = true;
      film.preload = 'auto';
      var pr = film.play();
      if (pr) pr.catch(function () { if (!watching) return; first(); });
      B.network().then(function (n) {
        chipShow(n === 'metered' && !told ? ' · on mobile data, about 300 MB an hour' : '');
        if (n === 'metered') told = true;
      });
    }
    function lost() {
      if (!watching) return;
      watching = false;
      lastT = film.currentTime || lastT;
      try { film.pause(); } catch (e) {}
      cov.set({title: P + ' cannot be reached', text: 'Stopped at ' + clock(lastT) + '. It tries again by itself; the lines stay here.',
               actions: [{label: 'Try now', primary: true, run: probe},
                         {label: 'Fetch the film when it is back', run: function () { postJ('fetch-files', {unit: S.unit, inners: [S.inner]}).then(function () { K.say('It is fetched when ' + P + ' is back.'); }); }}]});
      clearInterval(probing);
      probing = setInterval(probe, 3000);
    }
    function probe() {
      getJ('reach?owner=' + encodeURIComponent(S.unit)).then(function (r) {
        if (!r.reachable) return;
        clearInterval(probing);
        cov.set({title: P + ' is back', actions: [{label: '▶ Go on from ' + clock(lastT), primary: true, run: function () {
          var src = film.currentSrc || film.src;
          film.src = src;
          film.currentTime = lastT;
          watch();
        }}]});
      }, function () {});
    }
    function fetchFilm() {
      postJ('fetch-files', {unit: S.unit, inners: [S.inner]}).then(function () {
        cov.set({title: 'Fetching the film from ' + P, text: 'It plays from this device once it is in.'});
        (function wait() {
          getJ('unit?owner=' + encodeURIComponent(S.unit)).then(function (u) {
            var f = (u.files || []).filter(function (x) { return x.inner === S.inner; })[0];
            if (f && f.here) { ended('Fetched', 'The film is on this device.'); location.href = location.pathname; return; }
            if (f && f.state === 'failed') { cov.set({title: 'Not fetched', text: f.error || '', actions: [{label: 'Try now', primary: true, run: fetchFilm}]}); return; }
            cov.set({title: 'Fetching the film from ' + P, text: (f && f.size ? Math.round(100 * (f.have || 0) / f.size) + ' % of ' + size(f.size) : '')});
            setTimeout(wait, 1200);
          });
        })();
      }, function (e) { K.say(e.message); });
    }
    film.addEventListener('timeupdate', function () { if (film.currentTime > lastT) { lastT = film.currentTime; stall = Date.now(); } });
    film.addEventListener('play', function () { if (!watching && cov.shown()) { film.pause(); } });
    film.addEventListener('playing', function () { stall = Date.now(); });
    ['waiting', 'stalled', 'error'].forEach(function (n) {
      film.addEventListener(n, function () {
        if (!watching) return;
        var since = Date.now();
        (function check() {
          if (!watching || film.paused && n !== 'error') return;
          if (stall > since) return;                 // it went on
          if (Date.now() - since < 5000 && n !== 'error') return setTimeout(check, 1000);
          getJ('reach?owner=' + encodeURIComponent(S.unit)).then(function (r) { if (!r.reachable) lost(); else if (n === 'error') lost(); }, lost);
        })();
      });
    });
    window.addEventListener('parseh:resume', function () { if (!watching && !cov.shown()) first(); });
    window.AppHolds._watch = watch;
    window.AppHolds._fetching = fetchFilm;
    first();
    if (/[?&]watch=1/.test(location.search)) watch();
  }

  /* ============================================================ a0.8.1: THE PAIRING'S QUESTION and THE RULES
     After the first pairing of a device that holds little, the exchange takes nothing of the library (the mode "ask",
     lib/syncexchange.py ask_at_pairing) until the person answers, with this library's figures (/m/holds/api/offer):
     *Everything* or *What I choose*.  The same question is a card in Settings while it is unanswered. */
  function offerText(o) {
    var P = o.partner || 'your computer';
    return P + ' holds ' + plural(o.n, 'thing') + ': ' + size(o.light) + (o.heavy ? ', and ' + size(o.heavy) + ' more of recordings and films' : '') + '.';
  }
  function askWith(o, then) {
    var P = o.partner || 'your computer';
    var box = el('div', 'ah-ask');
    box.setAttribute('data-ah-ask', '');
    box.appendChild(el('p', 'ah-ask-figs', offerText(o)));
    box.appendChild(el('p', 'as-why', '“What I choose” brings nothing yet: the shelves show what is on ' + P + ', and you take what you want. ' +
                                      'Either can be changed later in Settings → What this device holds.'));
    Promise.resolve(B.freeSpace()).then(function (free) { if (free != null) box.appendChild(el('p', 'as-dim', size(free) + ' free on this device.')); }, function () {});
    function go(mode, s) { s.close(mode); postJ('mode', {mode: mode}).then(function () { K.say(mode === 'all' ? 'Everything comes from ' + P + '.' : 'Nothing comes until you take it.'); if (then) then(mode); }, function (e) { K.say(e.message); }); }
    K.sheet({title: 'What comes onto this device?', content: box, actions: [
      // decision 2: on a device the pre-selected answer is *What I choose*
      {label: 'Everything', run: function (s) { go('all', s); }},
      {label: 'What I choose', primary: true, run: function (s) { go('chosen', s); }}]});
  }
  // A pair's pack taken from the list: the fetch is a task of the device's (lib/syncpacks.py start_get), so the row
  // is followed until the pack is here -- then the list is drawn again with it "On this device" and the page says so
  // -- or until the task says it failed, in its own words.  Before this the row kept "On <computer>" and a dead Take
  // for good, whatever had happened (seen in the Android app, a0.8.1 lane G).
  function followTake(w, tid, tk, ctx) {
    var t0 = Date.now();
    (function look() {
      if (!document.contains(tk)) return;
      Promise.all([getJ('kinds'), fetch('/settings/api/tasks/state', {credentials: 'same-origin', cache: 'no-store'})
                     .then(answer).catch(function () { return {tasks: []}; })]).then(function (got) {
        var here = (got[0].words || []).some(function (x) { return x.pair === w.pair && x.here; });
        if (here) { ctx.said('The ' + w.title + ' pack is on this device.'); ctx.redraw(); return; }
        var t = (got[1].tasks || []).filter(function (x) { return x.id === tid; })[0];
        if (t && (t.state === 'failed' || t.state === 'cancelled')) {
          tk.disabled = false; tk.textContent = 'Take';
          ctx.said(t.say || ('The ' + w.title + ' pack did not come.'), true);
          return;
        }
        if (Date.now() - t0 < 30 * 60 * 1000) setTimeout(look, 1500);
      }, function () { setTimeout(look, 3000); });
    })();
  }
  function pairQuestion(then, tries) {
    tries = tries || 0;
    return getJ('offer').then(function (o) {
      if (o.mode !== 'ask') return;
      if (!o.ready && tries < 90) { setTimeout(function () { pairQuestion(then, tries + 1); }, 1000); return; }
      askWith(o, then);
    }, function () {});
  }
  function askCard(ctx) {
    var card = el('div', 'as-card');
    card.setAttribute('data-ah-askcard', '');
    card.appendChild(el('h3', '', 'What comes onto this device?'));
    var p = el('p', 'as-why', 'Nothing of your computer’s library comes until you answer.');
    card.appendChild(p);
    var b = btn('Answer…', 'dk-primary');
    b.addEventListener('click', function () { getJ('offer').then(function (o) { askWith(o, function () { ctx.redraw(); }); }); });
    card.appendChild(b);
    getJ('offer').then(function (o) { if (o.ready) p.textContent = offerText(o) + ' Nothing of it comes until you answer.'; }, function () {});
    return card;
  }
  // the language × kind grid of *What I choose* (decision 6): a tick takes all of that language's things of that kind,
  // and later ones as they come; an untick takes nothing away
  function rulesGrid(ctx, P) {
    var box = el('div', 'ah-rules');
    box.setAttribute('data-ah-rules', '');
    box.appendChild(el('p', 'as-why', 'Always bring, and later ones as they come:'));
    getJ('choices').then(function (c) {
      // one name for the kind (the owner, 2026-12-11): "Exercise decks", as the Exercises door and the Kind filter say it
      var KN = {book: 'Books', video: 'Videos', doc: 'Documents', deck: 'Exercise decks'};
      var has = function (lang, kind) { return c.rules.some(function (r) { return r.lang === lang && r.kind === kind; }); };
      var tbl = el('table', 'ah-grid');
      var hr = el('tr'); hr.appendChild(el('th', '', ''));
      Object.keys(KN).forEach(function (k) { hr.appendChild(el('th', '', KN[k])); });
      tbl.appendChild(hr);
      var rows = [{lang: '*', name: 'Every language', kinds: {}}].concat(c.languages);
      rows.forEach(function (L) {
        var tr = el('tr');
        tr.appendChild(el('th', '', L.name || L.lang || 'No language'));
        Object.keys(KN).forEach(function (k) {
          var td = el('td');
          var slot = (L.kinds || {})[k];
          if (L.lang === '*' || (slot && slot.n)) {
            var i = el('input');
            i.type = 'checkbox';
            i.checked = has(L.lang, k);
            i.setAttribute('data-ah-rule', L.lang + ':' + k);
            i.setAttribute('aria-label', (L.name || L.lang) + ' · ' + KN[k] + (slot ? ' · ' + slot.n + ' · ' + size(slot.bytes) : ''));
            i.addEventListener('change', function () {
              var rules = c.rules.filter(function (r) { return !(r.lang === L.lang && r.kind === k); });
              if (i.checked) rules.push({lang: L.lang, kind: k});
              c.rules = rules;
              postJ('rules', {rules: rules}).then(function () {
                ctx.said(i.checked ? 'Kept: they come at the next sync.' : 'Kept: what is here stays; new ones no longer come by themselves.');
              }, function (e) { i.checked = !i.checked; ctx.said(e.message, true); });
            });
            // the whole 48 px cell takes the finger, not only the 28 px box (docs/app-ui.md: no target under 48 px)
            var cell = el('label', 'ah-cell');
            cell.appendChild(i);
            td.appendChild(cell);
            if (slot) td.appendChild(el('span', 'as-dim ah-gridn', ' ' + slot.n));
          }
          tr.appendChild(td);
        });
        tbl.appendChild(tr);
      });
      box.appendChild(tbl);
    }, function () {});
    return box;
  }

  /* ============================================================ SETTINGS -> What this device holds */
  var NEWH = {};
  function settings(sec, body, ctx) {
    var host = el('div', 'ah-settings');
    body.appendChild(host);
    // (the bar with the questions, not after them: the list is put in groups in the step that draws it)
    return Promise.all([getJ('kinds'), getJ('new').catch(function () { return {}; }), loadBar().then(dressed)]).then(function (got) {
      var h = got[0];
      NEWH = {};
      (got[1].owners || []).forEach(function (o) { NEWH[o] = 1; });
      var P = (h.partners[0] || {}).name || 'your computer';
      // a0.8.1: the pairing's question, until it is answered (decision 1); then ONE LIST (decision 18)
      if (h.mode === 'ask') host.appendChild(askCard(ctx));
      // decision 4: a device paired before a0.8.1 keeps everything, and is offered the choice once
      else if (h.mode === 'all' && !h.offered && h.partners.length) {
        var oc = el('div', 'as-card');
        oc.setAttribute('data-ah-offer', '');
        oc.appendChild(el('h3', '', 'Choose what this device holds'));
        oc.appendChild(el('p', 'as-why', 'Everything on ' + P + ' comes here now. With “What I choose”, what is here stays, and only what you take or tick below comes.'));
        var orow = el('div', 'dk-row'); orow.setAttribute('data-dkit', '');
        var keep = btn('Keep everything'), pick = btn('What I choose', 'dk-primary');
        keep.addEventListener('click', function () { postJ('offered', {}).then(function () { ctx.redraw(); }); });
        pick.addEventListener('click', function () { postJ('mode', {mode: 'chosen'}).then(function () { ctx.redraw(); }); });
        orow.appendChild(keep); orow.appendChild(pick);
        oc.appendChild(orow);
        host.appendChild(oc);
      }
      // 1. the one list: every thing -- here, and on the computer -- its state in the words every page uses, its size;
      // the total and the room left.  a0.8.3 item 5: one list under the take bar (lib/takebar.js), grouped by
      // language and folded, the Kind filter standing for the rows by kind it had before
      var card1 = el('div', 'as-card');
      card1.setAttribute('data-ah-list', '');
      card1.appendChild(el('h3', '', 'On this device'));
      var tot = el('p', 'as-why ah-total');
      tot.setAttribute('data-ah-total', String(h.total));
      tot.textContent = 'Together ' + size(h.total) + ', the files of the things on this device.';
      card1.appendChild(tot);
      var codeOf = {};
      (h.registry || []).forEach(function (L) { codeOf[L.folder] = L.code; });
      var KW = {book: 'Book', video: 'Video', doc: 'Document', deck: 'Exercise deck', pair: 'Words pair'};
      var listEl = el('div', 'ah-things ah-holdlist');
      function row(d, title, line) {
        var li = el('div', 'as-line ah-thing');
        li._tb = d;
        li._tbd = d;
        var tx = el('span', 'as-grow');
        var b = el('b', '', title);
        if (d.lang) { b.setAttribute('lang', d.lang); b.setAttribute('dir', 'auto'); }
        tx.appendChild(b);
        tx.appendChild(el('br'));
        // review 20: the size keeps to the words before it (a lone "· 1 KB" on a line of its own)
        tx.appendChild(el('span', 'as-dim', (KW[d.kind] + ' · ' + line).replace(/ · ([\d.]+) ([KMG]B)/g, '\u00a0·\u00a0$1\u00a0$2')));
        li.appendChild(tx);
        listEl.appendChild(li);
        return li;
      }
      h.kinds.forEach(function (k) {
        k.things.forEach(function (t) {
          var words = t.made_here ? t.state + ' · made here' : t.state;
          var li = row({lang: codeOf[t.lang] || '', kind: k.kind, where: t.code === 'light' ? 'light' : 'here', key: t.owner, find: t.title},
                       t.title, words + ' · ' + size(t.bytes));
          li.setAttribute('data-ah-owner', t.owner);
          li.setAttribute('data-ah-bytes', String(t.bytes || 0));
          if (t.can_free) {
            var fr = btn('Free ' + size(t.heavy_here));
            fr.addEventListener('click', function () { fr.disabled = true; postJ('free-all', {owner: t.owner}).then(function () { ctx.redraw(); }, function (e) { fr.disabled = false; ctx.said(e.message, true); }); });
            li.appendChild(fr);
          }
          var rm = btn('Where it is…');
          rm.addEventListener('click', function () { var ti = {}, sw = {}; ti[t.owner] = t.title; sw[t.owner] = t.state;
            removeFlow([t.owner], function () { ctx.redraw(); }, ti, sw); });
          li.appendChild(rm);
        });
      });
      // decision 15: the Words pairs, as they are (the sync keeps a pack here up to date by itself; a pair a computer
      // offers comes on a tap, the Words page's own door); the same state words
      (h.words || []).forEach(function (w) {
        var li = row({lang: w.code || '', kind: 'pair', where: w.here ? 'here' : 'away', key: 'pair:' + w.pair, find: w.title, bytes: w.bytes},
                     w.title, w.words + ' · ' + size(w.bytes) + (w.behind ? ' · ' + w.behind : ''));
        li.setAttribute('data-ah-pair', w.pair);
        if (w.here) li.setAttribute('data-ah-bytes', String(w.bytes || 0));
        if (w.here) {
          var op = btn('Open', '', 'Open the ' + w.title + ' pair');
          op.addEventListener('click', function () { location.href = w.href; });
          li.appendChild(op);
        } else {
          var tk = btn('Take', '', 'Take the ' + w.title + ' pack from ' + w.partner);
          tk.setAttribute('data-ah-take-pair', w.pair);
          tk.addEventListener('click', function () {
            tk.disabled = true;
            fetch('/words/api/pack-get', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                  body: JSON.stringify({code: w.code, gloss: w.gloss, from: w.partner_id})}).then(answer).then(function (j) {
              ctx.said('Taking the ' + w.title + ' pack · ' + size(w.bytes) + '…');
              tk.textContent = 'Taking…';
              followTake(w, j.task, tk, ctx);
            }, function (e) { tk.disabled = false; ctx.said(e.message, true); });
          });
          li.appendChild(tk);
        }
      });
      // what is on the computer only, with Take
      h.on_partner.forEach(function (c) {
        var li = row({lang: c.code || '', kind: c.kind, where: 'away', key: c.owner, find: [c.title, c.latin, c.channel_name].join(' '),
                      bytes: c.light, isNew: !!NEWH[c.owner]},
                     c.title, c.state + ' · ' + size(c.light) + (c.heavy_n ? ' (+ ' + heavyWord(c.kind, c.heavy_n) + ' ' + size(c.heavy) + ')' : ''));
        li.setAttribute('data-ah-elsewhere', c.owner);
        var tk = btn('Take', '', 'Take “' + c.title + '” onto this device');
        tk.addEventListener('click', function () {
          tk.disabled = true;
          // followed until it is here (or says why not), then the list is drawn again: the bar keeps its place
          postJ('fetch', {owner: c.owner, whole: false}).then(function (j) {
            ctx.said('Taking “' + c.title + '”…');
            tk.textContent = 'Taking…';
            (function look() {
              getJ('task?id=' + encodeURIComponent(j.task)).then(function (t) {
                if (t.state === 'running') { setTimeout(look, 700); return; }
                if (t.state === 'done') { ctx.said('“' + c.title + '” is on this device.'); ctx.redraw(); return; }
                tk.disabled = false; tk.textContent = 'Take';
                ctx.said('“' + c.title + '”: ' + (t.error || 'it stopped.'), true);
              }, function () { setTimeout(look, 2000); });
            })();
          }, function (e) { tk.disabled = false; ctx.said(e.message, true); });
        });
        li.appendChild(tk);
      });
      if (!listEl.children.length) listEl.appendChild(el('p', 'as-dim', 'Nothing here.'));
      card1.appendChild(listEl);
      host.appendChild(card1);
      loadBar().then(function () {
        if (!window.ParsehTakeBar || !listEl.querySelector('.ah-thing')) return;
        var kinds = [{kind: 'book', label: 'Books'}, {kind: 'video', label: 'Videos'}, {kind: 'doc', label: 'Documents'},
                     {kind: 'deck', label: 'Exercise decks'}, {kind: 'pair', label: 'Words pairs'}];
        ParsehTakeBar.mount({door: 'holds', list: listEl, partner: P, languages: h.registry || [], light: 'Without its recordings',
                             kinds: kinds.filter(function (k) { return [].some.call(listEl.children, function (n) { return n._tbd && n._tbd.kind === k.kind; }); }),
                             noun: ['thing', 'things'], describe: function (n) { return n._tbd; }});
      });
      // 2. what comes from your computers: Everything | What I choose, the language × kind rules, the light switches
      var card2 = el('div', 'as-card');
      card2.setAttribute('data-holding-choices', '');
      card2.appendChild(el('h3', '', 'What comes from ' + P));
      card2.appendChild(el('p', 'as-why', 'What this device made stays whole, always. Nothing here is taken away by a change: ' +
                                          'what is on this device stays until you leave it on ' + P + '.'));
      var modes = el('div', 'ah-modes');
      [['all', 'Everything', 'all that ' + P + ' holds comes, and stays up to date'],
       ['chosen', 'What I choose', 'what you take, and what the ticks below bring']].forEach(function (m) {
        var lab = el('label', 'ah-switchrow');
        var i = el('input');
        i.type = 'radio'; i.name = 'ah-mode'; i.value = m[0]; i.checked = h.mode === m[0];
        i.setAttribute('data-ah-mode', m[0]);
        var tx = el('span', 'as-grow');
        tx.appendChild(el('b', '', m[1])); tx.appendChild(el('br')); tx.appendChild(el('span', 'as-dim', m[2]));
        lab.appendChild(tx); lab.appendChild(i);
        i.addEventListener('change', function () {
          if (!i.checked) return;
          postJ('mode', {mode: m[0]}).then(function () { ctx.said(m[0] === 'all' ? 'Everything on ' + P + ' comes at the next sync.'
                                                                             : 'Kept. What is here stays; the ticks below say what else comes.'); ctx.redraw(); },
            function (e) { ctx.said(e.message, true); });
        });
        modes.appendChild(lab);
      });
      card2.appendChild(modes);
      if (h.mode === 'chosen') card2.appendChild(rulesGrid(ctx, P));
      [['book', 'Books without their recordings', 'each recording fetched from the book’s ⚙'],
       ['video', 'Videos without their film', 'watched streamed, or fetched from the player’s ⚙'],
       ['doc', 'Documents without their recordings', 'each fetched where it is played']].forEach(function (r) {
        var lab = el('label', 'ah-switchrow');
        var i = el('input');
        i.type = 'checkbox'; i.setAttribute('role', 'switch'); i.checked = !!h.light[r[0]];
        i.setAttribute('data-light', r[0]);
        var tx = el('span', 'as-grow');
        tx.appendChild(el('b', '', r[1])); tx.appendChild(el('br')); tx.appendChild(el('span', 'as-dim', r[2]));
        lab.appendChild(tx); lab.appendChild(i);
        i.addEventListener('change', function () {
          var kinds = {}; kinds[r[0]] = i.checked;
          postJ('light', {kinds: kinds}).then(function () { ctx.said('Kept. What is here stays as it is; new things come ' + (i.checked ? 'without them.' : 'whole.')); },
            function (e) { i.checked = !i.checked; ctx.said(e.message, true); });
        });
        card2.appendChild(lab);
      });
      host.appendChild(card2);
      // 3. fetching now
      h.tasks = h.tasks.filter(function (t) { return t.state !== 'done'; });
      if (h.fetching.length || h.tasks.length) {
        var card3 = el('div', 'as-card');
        card3.appendChild(el('h3', '', 'Fetching now'));
        var ul = el('ul', 'as-list');
        h.fetching.forEach(function (j) {
          var li = el('li', 'as-line');
          var tx = el('span', 'as-grow');
          tx.appendChild(el('b', '', j.title + ' · ' + j.inner.split('/').pop()));
          tx.appendChild(el('br'));
          tx.appendChild(el('span', 'as-dim', j.state === 'fetching' ? (j.size ? Math.round(100 * j.have / j.size) : 0) + ' % of ' + size(j.size)
                                              : j.state === 'failed' ? 'stopped: ' + (j.error || '') : 'waiting'));
          li.appendChild(tx);
          var b2 = j.state === 'failed' ? btn('Try now') : btn('Stop');
          b2.addEventListener('click', function () {
            (j.state === 'failed' ? postJ('fetch-files', {unit: j.unit, inners: [j.inner]}) : postJ('stop', {unit: j.unit, inner: j.inner}))
              .then(function () { ctx.redraw(); });
          });
          li.appendChild(b2);
          ul.appendChild(li);
        });
        h.tasks.forEach(function (t) {
          ul.appendChild(el('li', 'as-line', t.title + ' · ' + (t.state === 'failed' ? 'stopped: ' + (t.error || '') : size(t.done) + ' of ' + size(t.total))));
        });
        card3.appendChild(ul);
        host.appendChild(card3);
      }
      // 4. the bins, under one heading
      var head = el('h2', 'ah-binhead', 'Recently deleted, for 30 days');
      host.appendChild(head);
      binCards(head, ctx);
      return h;
    });
  }

  /* review lane F1: RECENTLY DELETED BOOKS AND DOCUMENTS (the owner's decision 2 of the review: Delete… on every
     shelf, to the bin, Put back for 30 days).  Under the heading, before 3C's decks and 3E's videos (lib/appsettings.js
     draws those after it); the same rows and the same Put back. */
  function binCards(head, ctx) {
    getJ('bin').then(function (t) {
      var days = t.days || 30;
      [['book', 'books', 'Recently deleted books', 'No book was deleted in the last ' + days + ' days.',
        'A deleted book stays here ' + days + ' days, with its glosses, its recordings and its notes.', 'the books’ shelf'],
       ['doc', 'docs', 'Recently deleted documents', 'No document was deleted on this device in the last ' + days + ' days.',
        'A deleted document stays here ' + days + ' days, with its pictures and recordings.', 'the studio’s library']].reverse().forEach(function (k) {
        var card = el('div', 'as-card');
        card.setAttribute('data-bin-' + k[0], '');
        card.appendChild(el('h3', '', k[2]));
        var rows = t[k[1]] || [];
        if (!rows.length) { card.appendChild(el('p', 'as-why', k[3])); head.after(card); return; }
        card.appendChild(el('p', 'as-why', k[4]));
        var ul = el('ul', 'as-list');
        rows.forEach(function (r) {
          var li = el('li', 'as-line');
          li.setAttribute('data-' + k[0] + '-trash', r.name);
          var tx = el('span', 'as-grow');
          tx.appendChild(el('b', '', r.title));
          tx.appendChild(el('br'));
          tx.appendChild(el('span', 'as-dim', [r.language || r.folder || '', 'deleted ' + String(r.deleted).replace('T', ' ').slice(0, 16)]
            .filter(Boolean).join(' · ') + (r.taken ? ' · one of the same name is here again' : '')));
          li.appendChild(tx);
          var b = btn('Put back', 'dk-primary', 'Put “' + r.title + '” back');
          b.setAttribute('data-putback-' + k[0], r.name);
          b.addEventListener('click', function () {
            b.disabled = true;
            postJ('bin-restore', {kind: k[0], name: r.name}).then(function () {
              ctx.said('“' + r.title + '” is back on ' + k[5] + '.');
              K.say('Put back.');
              li.remove();
            }, function (e) { b.disabled = false; ctx.said(e.message, true); });
          });
          li.appendChild(b);
          ul.appendChild(li);
        });
        card.appendChild(ul);
        head.after(card);
      });
    }, function () {});
  }

  /* ============================================================ start */
  function boot() {
    K = window.Devkit; B = window.ParsehBridge;
    if (!K || !B || !document.documentElement.getAttribute('data-app')) return;
    var kinds = shelfKinds();
    if (/^\/words\/$/.test(path)) wordsBar();
    if (kinds) shelves(kinds).catch(function () { begin(); show(); });
    window.addEventListener('parseh:resume', function () { if (kinds) shelves(kinds).catch(function () {}); else if (owner) loadUnit().catch(function () {}); });
    ownerOfPage().then(function (o) {
      if (!o) return;
      owner = o;
      gearGroup();
      loadUnit().then(function () {
        if (/^\/books\//.test(path) || /^\/studio\/doc\//.test(path)) narration();
        if (/^\/youtube\/v\//.test(path)) player();
      }, function () {});
    });
  }
  window.AppHolds = {settings: settings, removeFlow: removeFlow, pairQuestion: pairQuestion, version: 2, unit: function () { return U; }};
  var tries = 0, begun = false;
  function when() {
    if (begun) return;
    if (window.Devkit && window.ParsehBridge && document.body) { begun = true; boot(); return; }
    if (++tries < 60) setTimeout(when, 100);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', when);
  else when();
})();

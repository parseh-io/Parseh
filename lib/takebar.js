// SPDX-License-Identifier: GPL-3.0-or-later
/* THE TAKE BAR (a0.8.3 item 5; docs/app-ui.md "Finding what is on <computer>").  The app mode only: ONE control,
   in the same words and the same place, at the head of every list of things a device can take from a paired
   computer -- the books, the videos (and a channel's page), the studio's documents, the exercise decks, the Words
   pairs and Settings -> What this device holds.  lib/appholds.js mounts it on each door; this file knows no door.

     var bar = ParsehTakeBar.mount({
       door:     'books',                       the key its search, filters, folds and place are kept under
       list:     function () { return el },     the element holding the items (asked again: a page may redraw it)
       watch:    el,                            a stable ancestor watched for the page's own redraws (else list())
       items:    function (list) { return [nodes] },   the items, in the page's order (default: its children)
       describe: function (node) { return {lang, kind, where, find, sub, subHref, key, bytes, isNew} },
                 lang: a registry code ('' none); kind: book|video|doc|deck|pair; where: here | light | away | none
                 (On this device | without its recordings | On <computer> | neither); find: the words a search
                 looks in (the language's names are added here); sub: a heading inside the language (a channel)
       partner:  'Desk computer',               the computer named in the chips
       languages: [{code, name, native, dir}],  the registry, in its order
       kinds:    [{kind, label}],               more than one: a Kind filter
       light:    'Without its recordings',      the light state's words on this door; null: no such chip
       noun:     ['document', 'documents'],
       before:   el,                            the bar is put before it (default: list())
       takeAll:  function (items) {}            the studio's "Take all N shown · size" (the owner, 2026-12-09)
     });
     bar.away([nodes])                  the items another script draws (the "On <computer>" cards), all at once in place
                                        of those before; kept when the page redraws its list

   What it draws: a search field (titles and the language's names, as typed; folded as lib/shelffind.js folds), the
   filter chips (Language, Kind where there are several, On this device · Without its recordings · On <computer>,
   "N new on <computer>"), and the list grouped by language, each group a 48-px heading that folds it with its counts
   (*7 here · 33 on Desk computer*).  A long list starts folded; a search or a filter opens the groups it finds in.
   The search, the filters, the folds and the place (the item at the top of the screen) are kept per door on this
   device (localStorage parseh_takebar:<door>), so coming back from a thing finds the list as it was left.
   It hides with classes of its own (.tb-out, .tb-folded); the page's `hidden` (its language chips) is overruled
   inside the list, the bar's Language filter standing for them. */
(function () {
  'use strict';
  if (window.ParsehTakeBar) return;

  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  /* the fold of lib/shelffind.js (and lib/languages.py find_fold), here too: a door without the find bar (the studio,
     the decks, Settings) folds the same -- case, accents and vowel marks, the joins nobody types, the Persian and
     Arabic spellings of one letter, the digits of every script */
  var MARKS = /[̀-֑ͯ-ׇؐ-ًؚ-ٰٟۖ-ۭ࣓-़ࣿ᪰-᫿᷀-᷿⃐-⃿︠-︯]/g;
  var MAP = {'ي': 'ی', 'ى': 'ی', 'ك': 'ک', 'ة': 'ه', 'ە': 'ه',
             'ٱ': 'ا', 'ـ': '', '‌': '', '‍': '', '‎': '', '‏': '', '­': '',
             'ı': 'i', 'ς': 'σ'};
  var MAPPED = /[يىكةەٱـ‌-‏­ıς٠-٩۰-۹०-९]/g;
  function fold(s) {
    if (window.ParsehFind && ParsehFind.fold) return ParsehFind.fold(s);
    s = String(s == null ? '' : s);
    if (s.normalize) s = s.normalize('NFKD').replace(MARKS, '').normalize('NFC');
    s = s.toLowerCase().replace(MAPPED, function (c) {
      var k = c.charCodeAt(0);
      if (k >= 0x0660 && k <= 0x0669) return String(k - 0x0660);
      if (k >= 0x06f0 && k <= 0x06f9) return String(k - 0x06f0);
      if (k >= 0x0966 && k <= 0x096f) return String(k - 0x0966);
      return MAP[c];
    });
    return s.split(/\s+/).filter(Boolean).join(' ');
  }
  function size(n) {
    n = +n || 0;
    return n >= 1e9 ? (n / 1e9).toFixed(1) + ' GB' : n >= 1e6 ? Math.max(1, Math.round(n / 1e6)) + ' MB' : Math.max(1, Math.round(n / 1e3)) + ' KB';
  }
  function lget(k) { try { var v = JSON.parse(localStorage.getItem(k) || 'null'); return v && typeof v === 'object' ? v : null; } catch (e) { return null; } }
  function lset(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

  function mount(o) {
    var KEY = 'parseh_takebar:' + o.door;
    var P = o.partner || 'your computer';
    var LANGS = o.languages || [];
    var BY = {};
    LANGS.forEach(function (L, i) { BY[L.code] = {L: L, i: i}; });
    var kept = lget(KEY) || {};
    var S = {q: kept.q || '', lang: kept.lang || '', kind: kept.kind || '', where: kept.where || '', nw: !!kept.nw,
             open: kept.open && typeof kept.open === 'object' ? kept.open : {},
             // review 3: what was taken under "On <computer>" stays in sight there, as it is now, until the person
             // changes a filter or the search (it left the list without a word: "Nothing found among 374 things")
             took: Array.isArray(kept.took) ? kept.took : []};
    var added = [], busy = 0, items = [], placed = false, mo = null;
    // what the bar itself moved is no redraw of the page's: its records are dropped as it ends
    function done() { busy--; if (!busy && mo) mo.takeRecords(); }
    var listOf = typeof o.list === 'function' ? o.list : function () { return o.list; };

    /* ---- the bar ---- */
    var bar = el('div', 'tb-bar');
    bar.setAttribute('role', 'search');
    bar.setAttribute('data-tb-door', o.door);
    var q = el('input', 'tb-q');
    q.type = 'search';
    q.setAttribute('dir', 'auto');
    q.setAttribute('autocomplete', 'off');
    q.setAttribute('enterkeyhint', 'search');
    // review 18: a title is no misspelling (the red wavy line under "lunghissima")
    q.setAttribute('spellcheck', 'false');
    q.setAttribute('autocorrect', 'off');
    q.setAttribute('autocapitalize', 'off');
    q.placeholder = 'Find by title or language';
    q.setAttribute('aria-label', 'Find by title or language');
    q.value = S.q;
    bar.appendChild(q);
    var chips = el('div', 'tb-chips');
    bar.appendChild(chips);
    function pick(label, f) {
      var lab = el('label', 'tb-chip tb-pick');
      var sel = el('select');
      sel.setAttribute('data-tb-f', f);
      sel.setAttribute('aria-label', label);
      lab.appendChild(sel);
      chips.appendChild(lab);
      sel.addEventListener('change', function () { S[f] = sel.value; if (f === 'lang' && sel.value) S.open[sel.value] = true; changed(); });
      return sel;
    }
    var langSel = pick('Language', 'lang');
    var kindSel = (o.kinds || []).length > 1 ? pick('Kind', 'kind') : null;
    // review 5: "N new on <computer>" comes right after the selects, where a phone held upright still shows it
    var newB = el('button', 'tb-chip tb-new');
    newB.type = 'button';
    newB.setAttribute('data-tb-new', '');
    newB.hidden = true;
    newB.addEventListener('click', function () { S.nw = !S.nw; changed(); });
    chips.appendChild(newB);
    var WHERE = [['here', 'On this device'], ['light', o.light || ''], ['away', 'On ' + P]].filter(function (w) { return w[1]; });
    var whereB = {};
    WHERE.forEach(function (w) {
      var b = el('button', 'tb-chip tb-where');
      b.type = 'button';
      b.setAttribute('data-tb-where', w[0]);
      b.addEventListener('click', function () { S.where = S.where === w[0] ? '' : w[0]; changed(); });
      whereB[w[0]] = b;
      chips.appendChild(b);
    });
    // review 4: the row's ends fade where more chips are, out of sight
    function edges() {
      var l = chips.scrollLeft > 2, r = chips.scrollLeft + chips.clientWidth < chips.scrollWidth - 2;
      chips.classList.toggle('tb-more-l', l);
      chips.classList.toggle('tb-more-r', r);
    }
    chips.addEventListener('scroll', edges, {passive: true});
    window.addEventListener('resize', edges);
    // review 2: one line over the list for what the page has to say of the computer (it cannot be reached)
    var note = el('p', 'tb-note');
    note.setAttribute('role', 'status');
    note.setAttribute('data-tb-note', '');
    note.hidden = true;
    var said = el('p', 'tb-said');
    said.setAttribute('aria-live', 'polite');
    // the two share a row that keeps its height: what comes to be said later lies over the count, and moves nothing
    var line = el('div', 'tb-line');
    line.appendChild(note);
    line.appendChild(said);
    bar.appendChild(line);
    var takeB = null, taking = false;
    if (o.takeAll) {
      takeB = el('button', 'tb-takeall');
      takeB.type = 'button';
      takeB.setAttribute('data-tb-takeall', '');
      takeB.hidden = true;
      takeB.addEventListener('click', function () { o.takeAll(shownAway()); });
      bar.appendChild(takeB);
      bar.appendChild(el('div', 'tb-tasks'));
    }
    document.addEventListener('click', function (e) {
      var it = e.target.closest && e.target.closest('.tb-item');
      if (!it || !it._tb || it._tb.where !== 'away' || S.where !== 'away' || !it._tb.key) return;
      if (S.took.indexOf(it._tb.key) < 0) { S.took.push(it._tb.key); keep(); }
    }, true);
    var tq = null;
    q.addEventListener('input', function () { clearTimeout(tq); tq = setTimeout(function () { S.q = q.value; changed(); }, 120); });
    q.addEventListener('keydown', function (e) { if (e.key === 'Escape' && q.value) { q.value = ''; S.q = ''; changed(); } if (e.key === 'Enter') q.blur(); });

    function put() {
      var list = listOf();
      if (!list || !list.parentNode) return false;
      var before = o.before || list;
      if (bar.parentNode !== before.parentNode || bar.nextSibling !== before) before.parentNode.insertBefore(bar, before);
      list.classList.add('tb-list');
      return true;
    }

    /* ---- the items, grouped ---- */
    function langOf(code) { return BY[code] ? BY[code].L : null; }
    function collect() {
      var list = listOf();
      if (!list) return [];
      var got = o.items ? o.items(list) : [].slice.call(list.children).filter(function (n) { return !n.classList.contains('tb-head') && !n.classList.contains('tb-sub'); });
      added.forEach(function (n) { if (got.indexOf(n) < 0) got.push(n); });
      got.forEach(function (n) {
        var d = o.describe(n) || {};
        var L = langOf(d.lang);
        d.hay = fold([d.find || '', L ? L.name + ' ' + L.native + ' ' + L.code : ''].join(' '));
        n._tb = d;
        n.classList.add('tb-item');
        texts(n);
      });
      return got;
    }
    /* review 12: each line of an item set the way its own words run -- a Persian title or description at the right,
       an Italian one at the left -- where the page gave it no direction (dir="auto" cannot do it: it skips a child
       with a dir of its own, as the studio's titles are); review 16: the shelf card's second line (the title in Latin
       letters, the author's) stands down when it only says the title and the author again */
    var RTL = /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]/, STRONG = /[A-Za-z\u00c0-\u024f\u0370-\u03ff\u0400-\u04ff\u0590-\u08ff\u0900-\u0dff\u3040-\u30ff\u4e00-\u9fff\uac00-\ud7af\ufb1d-\ufdff\ufe70-\ufeff]/;
    function texts(n) {
      [].slice.call(n.querySelectorAll('h3, .m-btitle, .m-bby, .m-blat, .m-bblurb, .sub')).forEach(function (t) {
        if (t.hasAttribute('dir') && t.getAttribute('dir') !== 'auto') return;
        var m = STRONG.exec(t.textContent || '');
        if (m) t.setAttribute('dir', RTL.test(m[0]) ? 'rtl' : 'ltr');
      });
      var ti = n.querySelector('.m-btitle'), la = n.querySelector('.m-blat'), by = n.querySelector('.m-bby');
      if (ti && la) {
        var a = fold(la.textContent).replace(/[—–-]/g, ' ').replace(/\s+/g, ' ').trim();
        var b = fold(ti.textContent + (by ? ' ' + by.textContent : '')).replace(/[—–-]/g, ' ').replace(/\s+/g, ' ').trim();
        la.classList.toggle('tb-same', a === b || a === fold(ti.textContent).trim());
      }
      if (ti && n.classList.contains('app-else') && !ti.title) ti.title = ti.textContent;
    }
    function rebuild() {
      var list = listOf();
      if (!list || !put()) return;
      busy++;
      try {
        items = collect();
        // the headings are kept and reused, and nothing is moved when the order is already right: a node moved under
        // a finger loses its hold (the select mode's long press), and a list drawn again needlessly jumps
        var want = [];
        var groups = {}, order = [];
        items.forEach(function (n, i) {
          var g = n._tb.lang || '';
          if (!groups[g]) { groups[g] = []; order.push(g); }
          groups[g].push(n);
          n._tbi = i;
        });
        order.sort(function (a, b) { return (BY[a] ? BY[a].i : 999) - (BY[b] ? BY[b].i : 999); });
        // every group of one thing (the Words pairs: a language each): the list stays flat, the filters still work
        var flat = order.every(function (g) { return groups[g].length < 2; });
        list.classList.toggle('tb-flat', flat);
        order.forEach(function (g) {
          var its = groups[g];
          // within a language: what is here first, then what is on the computer; a channel's things together
          var rank = function (n) { return n._tb.where === 'away' ? 1 : 0; };
          var subs = [];
          its.forEach(function (n) { var s = n._tb.sub || ''; if (subs.indexOf(s) < 0) subs.push(s); });
          its.sort(function (a, b) {
            return (subs.indexOf(a._tb.sub || '') - subs.indexOf(b._tb.sub || '')) || (rank(a) - rank(b)) || (a._tbi - b._tbi);
          });
          if (!flat) want.push(headOf(g));
          var lastSub = null;
          its.forEach(function (n) {
            var s = n._tb.sub || '';
            if (!flat && s && s !== lastSub) want.push(subOf(g, s, n._tb.subHref));
            lastSub = s;
            n._tbg = g;
            want.push(n);
          });
        });
        var now = [].slice.call(list.children).filter(function (n) { return n.classList.contains('tb-head') || n.classList.contains('tb-sub') || n._tb; });
        if (want.length !== now.length || want.some(function (n, i) { return n !== now[i]; })) {
          now.forEach(function (n) { if (want.indexOf(n) < 0 && (n.classList.contains('tb-head') || n.classList.contains('tb-sub'))) n.remove(); });
          want.forEach(function (n) { list.appendChild(n); });
        }
      } finally { done(); }
      apply();
      if (!placed) { placed = true; restorePlace(); }
    }
    var HEADS = {}, SUBS = {};
    function headOf(g) {
      if (HEADS[g]) return HEADS[g];
      var head = el('button', 'tb-head');
      head.type = 'button';
      head.setAttribute('data-tb-group', g);
      var L = langOf(g);
      var nm = el('span', 'tb-hname');
      nm.appendChild(el('span', 'tb-fold', '▸'));
      nm.appendChild(el('span', 'tb-hen', L ? L.name : 'No language'));
      if (L && L.native && L.native !== L.name) {
        var nat = el('bdi', 'tb-hnative', L.native);
        nat.setAttribute('lang', L.code);
        nat.setAttribute('dir', L.dir || 'auto');
        nm.appendChild(nat);
      }
      head.appendChild(nm);
      head.appendChild(el('span', 'tb-hn'));
      head.addEventListener('click', function () { S.open[g] = !isOpen(g); changed(true); });
      head._g = g;
      return (HEADS[g] = head);
    }
    function subOf(g, s, href) {
      var k = g + '\n' + s;
      if (SUBS[k]) return SUBS[k];
      var sh = el(href ? 'a' : 'div', 'tb-sub', s);
      if (href) sh.href = href;
      sh._g = g;
      sh._sub = s;
      return (SUBS[k] = sh);
    }
    function isOpen(g) {
      if (S.open[g] != null) return !!S.open[g];
      return items.length <= 24;               // a short list is open at first; a long one stays short
    }

    /* ---- the filters ---- */
    function words() { return fold(S.q).split(' ').filter(Boolean); }
    function passes(d, skip) {
      var w = words();
      if (skip !== 'q' && w.length && !w.every(function (x) { return d.hay.indexOf(x) >= 0; })) return false;
      if (skip !== 'lang' && S.lang && d.lang !== S.lang) return false;
      if (skip !== 'kind' && S.kind && d.kind !== S.kind) return false;
      if (skip !== 'where' && S.where && !(d.where === S.where || (S.where === 'here' && d.where === 'light') ||
                                           (S.where === 'away' && S.took.indexOf(d.key) >= 0))) return false;
      if (skip !== 'nw' && S.nw && !d.isNew) return false;
      return true;
    }
    function narrowing() { return !!(words().length || S.where || S.nw || S.kind || S.lang); }
    function shownAway() {
      return items.filter(function (n) { return n._tb.where === 'away' && passes(n._tb); });
    }
    function apply() {
      busy++;
      try {
        var list = listOf();
        var by = {}, shown = 0, nar = narrowing();
        items.forEach(function (n) {
          var ok = passes(n._tb);
          n.classList.toggle('tb-out', !ok);
          var g = n._tbg;
          by[g] = by[g] || {here: 0, away: 0, all: 0};
          if (ok) { by[g].all++; by[g][n._tb.where === 'away' ? 'away' : 'here']++; shown++; }
        });
        var groupsShown = Object.keys(by).filter(function (g) { return by[g].all; }).length;
        var open = function (g) { return groupsShown === 1 || (nar && S.open[g] == null) || isOpen(g) || (words().length > 0); };
        items.forEach(function (n) { n.classList.toggle('tb-folded', !open(n._tbg)); });
        if (list) [].slice.call(list.querySelectorAll(':scope > .tb-head')).forEach(function (h) {
          var c = by[h._g] || {all: 0, here: 0, away: 0};
          h.hidden = !c.all;
          var op = open(h._g);
          h.setAttribute('aria-expanded', String(op));
          h.querySelector('.tb-fold').textContent = op ? '▾' : '▸';
          var bits = [];
          if (c.here) bits.push(c.here + ' here');
          if (c.away) bits.push(c.away + ' on ' + P);
          h.querySelector('.tb-hn').textContent = bits.join(' · ');
          h.setAttribute('aria-label', h.querySelector('.tb-hname').textContent.replace(/^[▸▾]/, '') + ', ' + bits.join(', '));
        });
        if (list) [].slice.call(list.querySelectorAll(':scope > .tb-sub')).forEach(function (s) {
          s.hidden = !open(s._g) || !items.some(function (n) { return n._tbg === s._g && (n._tb.sub || '') === s._sub && !n.classList.contains('tb-out'); });
        });
        // the chips: their counts against the other filters
        var cnt = function (skip, test) { return items.filter(function (n) { return test(n._tb) && passes(n._tb, skip); }).length; };
        fill(langSel, [['', 'Every language', cnt('lang', function () { return true; })]].concat(
          LANGS.filter(function (L) { return items.some(function (n) { return n._tb.lang === L.code; }); }).map(function (L) {
            // review 11: the own name isolated (U+2068 ... U+2069), so a right-to-left one does not take the count into
            // its run ("Persian · 14 · فارسی")
            return [L.code, L.name + (L.native && L.native !== L.name ? ' · \u2068' + L.native + '\u2069' : ''), cnt('lang', function (d) { return d.lang === L.code; })];
          })), S.lang);
        langSel.parentNode.classList.toggle('tb-on', !!S.lang);
        if (kindSel) {
          fill(kindSel, [['', 'Every kind', cnt('kind', function () { return true; })]].concat(o.kinds.map(function (k) {
            return [k.kind, k.label, cnt('kind', function (d) { return d.kind === k.kind; })];
          })), S.kind);
          kindSel.parentNode.classList.toggle('tb-on', !!S.kind);
        }
        WHERE.forEach(function (w) {
          var b = whereB[w[0]];
          var n = cnt('where', function (d) { return d.where === w[0] || (w[0] === 'here' && d.where === 'light'); });
          b.textContent = w[1] + ' · ' + n;
          b.setAttribute('aria-pressed', String(S.where === w[0]));
        });
        var nNew = items.filter(function (n) { return n._tb.isNew; }).length;
        if (!nNew && S.nw) S.nw = false;
        newB.hidden = !nNew;
        newB.textContent = nNew + ' new on ' + P;
        newB.setAttribute('aria-pressed', String(!!S.nw));
        // what the list shows, in words, and the way back to all of it
        said.textContent = '';
        var noun = o.noun || ['thing', 'things'];
        // review 8: where Take all counts only what is on the computer, the line says how many of them there are
        var awayN = takeB ? items.filter(function (n) { return n._tb.where === 'away' && passes(n._tb); }).length : 0;
        var onP = takeB && awayN && S.where !== 'away' ? ' · ' + awayN + ' on ' + P : '';
        if (nar) {
          // review 4: every filter that is on, by name -- a chip scrolled out of sight still says itself here
          var on = [];
          if (S.lang) { var LL = langOf(S.lang); on.push(LL ? LL.name : S.lang); }
          if (S.kind) on.push(((o.kinds || []).filter(function (k) { return k.kind === S.kind; })[0] || {label: S.kind}).label);
          if (S.where) on.push((WHERE.filter(function (w) { return w[0] === S.where; })[0] || ['', ''])[1]);
          if (S.nw) on.push('new');
          var line = el('span', 'tb-saidtext');
          line.appendChild(document.createTextNode(shown ? shown + ' of ' + items.length + ' ' + noun[1] + ' shown' : 'Nothing found among ' + items.length + ' ' + noun[1]));
          if (on.length) {
            line.appendChild(document.createTextNode(shown ? ': ' : ' with '));
            var onS = el('span', 'tb-on-said', on.join(' · '));
            onS.setAttribute('data-tb-on', '');
            line.appendChild(onS);
          }
          if (onP) line.appendChild(document.createTextNode(onP));
          said.appendChild(line);
          var clr = el('button', 'tb-clear', 'Show all');
          clr.type = 'button';
          clr.setAttribute('data-tb-clear', '');
          clr.addEventListener('click', clear);
          said.appendChild(clr);
        } else said.textContent = items.length + ' ' + (items.length === 1 ? noun[0] : noun[1]) + onP;
        if (takeB) {
          var aw = shownAway(), bytes = aw.reduce(function (s, n) { return s + (+n._tb.bytes || 0); }, 0);
          takeB.hidden = !aw.length || taking;
          takeB.textContent = 'Take all ' + aw.length + ' shown · ' + size(bytes);
          takeB.setAttribute('data-n', String(aw.length));
        }
      } finally { done(); }
      edges();
    }
    function fill(sel, opts, val) {
      sel.textContent = '';
      opts.forEach(function (x) { var op = el('option', '', x[1] + ' · ' + x[2]); op.value = x[0]; sel.appendChild(op); });
      if (val && !opts.some(function (x) { return x[0] === val; })) { var op = el('option', '', val + ' · 0'); op.value = val; sel.appendChild(op); }
      sel.value = val || '';
    }
    /* `free`: the person pressed something, and the list may move: the note has a row of its own, over the count.
       Otherwise it lies over the count, in the count's own room (tb-quiet), until the next press */
    var NOTE = {said: null, news: null};
    function drawNote(free) {
      var n = NOTE.news || NOTE.said;
      if (free || (o.hidden && o.hidden())) note.classList.remove('tb-quiet');
      else if (note.hidden) note.classList.add('tb-quiet');
      // its own row, and nothing more to say: the room stays until the next press
      if (!n && !note.hidden && !free && !note.classList.contains('tb-quiet')) { note.textContent = P + ' answers again.'; return; }
      note.hidden = !n;
      note.textContent = '';
      if (!n) return;
      note.appendChild(el('span', 'tb-notetext', n.text));
      var add = function (label, f, mark) {
        var b = el('button', 'tb-clear', label);
        b.type = 'button';
        b.setAttribute(mark, '');
        b.addEventListener('click', f);
        note.appendChild(b);
      };
      if (n.label && n.run) add(n.label, n.run, 'data-tb-note-do');
      if (note.classList.contains('tb-quiet') && narrowing()) add('Show all', clear, 'data-tb-clear');
    }
    function clear() { S.q = ''; q.value = ''; S.lang = ''; S.kind = ''; S.where = ''; S.nw = false; changed(); }
    function keep() { lset(KEY, Object.assign(lget(KEY) || {}, {q: S.q, lang: S.lang, kind: S.kind, where: S.where, nw: S.nw, open: S.open, took: S.took})); }
    function changed(foldOnly) {
      drawNote(true);
      if (!foldOnly) S.took = [];
      keep();
      apply();
      if (!foldOnly) savePlace();
    }

    /* ---- the place: the item at the top of the screen, found again when the person comes back ---- */
    function top() {
      var best = null;
      for (var i = 0; i < items.length; i++) {
        var n = items[i];
        if (n.classList.contains('tb-out') || n.classList.contains('tb-folded') || !n.isConnected) continue;
        var r = n.getBoundingClientRect();
        if (r.bottom > 60) { if (!best || r.top < best.r.top) best = {n: n, r: r}; }
      }
      return best;
    }
    // what scrolls the list: the window, or a panel it sits in (Settings beside its list on a tablet)
    function scroller() {
      for (var e = listOf(); e && e !== document.body && e !== document.documentElement; e = e.parentElement) {
        var oy = getComputedStyle(e).overflowY;
        if ((oy === 'auto' || oy === 'scroll') && e.scrollHeight > e.clientHeight + 1) return e;
      }
      return null;
    }
    function scrolled() { var sc = scroller(); return sc ? sc.scrollTop : window.scrollY; }
    function scrollByY(dy) { var sc = scroller(); if (sc) sc.scrollTop += dy; else window.scrollTo(0, Math.max(0, window.scrollY + dy)); }
    function savePlace() {
      var t = top();
      var v = lget(KEY) || {};
      v.place = {y: scrolled(), key: t && t.n._tb.key || null, off: t ? Math.round(t.r.top) : 0, at: Date.now()};
      lset(KEY, v);
    }
    function restorePlace() {
      // a list not in sight yet goes to its place once, as it is shown (settle()): nobody is to have it move after
      if (o.hidden && o.hidden()) { settling = true; return; }
      var v = (lget(KEY) || {}).place;
      if (!v || scrolled() > 40) return;
      // once, and never again by itself: a list put back where it was a second later went from under the finger (a0.8.11)
      var n = v.key && items.filter(function (x) { return x._tb.key === v.key && !x.classList.contains('tb-out') && !x.classList.contains('tb-folded'); })[0];
      if (n) scrollByY(n.getBoundingClientRect().top - (v.off || 0));
      else if (v.y) scrollByY(v.y - scrolled());
    }
    var settling = false;
    window.addEventListener('pagehide', savePlace);
    document.addEventListener('visibilitychange', function () { if (document.hidden) savePlace(); });
    document.addEventListener('click', function (e) { if (e.target.closest && e.target.closest('.tb-item a, a.tb-item, .tb-item[href]')) savePlace(); }, true);
    var st = null;
    // a panel's scroll does not bubble: caught on the way down
    document.addEventListener('scroll', function () { clearTimeout(st); st = setTimeout(savePlace, 400); }, {passive: true, capture: true});

    /* ---- the page redraws its list: drawn again, the filters kept ----
       AT ONCE, before the screen shows it (a0.8.11).  It was 60 ms later: a list that had grown past the 24 a short one
       may have stood open for that long, then folded, and a card pressed meanwhile was gone from under the finger. */
    var watched = o.watch || listOf();
    if (window.MutationObserver && watched) mo = new MutationObserver(function (ms) {
      if (busy) return;
      var list = listOf();
      if (list && !list.classList.contains('tb-list')) return rebuild();
      if (ms.some(function (m) {
        return [].slice.call(m.addedNodes).concat([].slice.call(m.removedNodes)).some(function (n) {
          return n.nodeType === 1 && !n.classList.contains('tb-head') && !n.classList.contains('tb-sub') && n !== bar;
        });
      })) rebuild();
    });
    if (mo) mo.observe(watched, {childList: true, subtree: !!o.watch});

    var api = {
      el: bar,
      // the computer's cards, all of them, in place of those of before: one step, so that whether the list is a long one
      // is asked once, of the whole of it
      away: function (nodes) {
        var l = listOf();
        busy++;
        try {
          added.forEach(function (n) { n.remove(); });
          added = nodes.slice();
          if (l) added.forEach(function (n) { l.appendChild(n); });
        } finally { done(); }
        rebuild();
      },
      state: function () { return JSON.parse(JSON.stringify(S)); },
      shown: function () { return items.filter(function (n) { return !n.classList.contains('tb-out'); }); },
      tasks: function () { return bar.querySelector('.tb-tasks'); },
      // while a Take all runs its button is not offered again (its bar, under it, says how far it is)
      taking: function (on) { if (taking !== !!on) { taking = !!on; apply(); } },
      // review 2: what there is to say of the computer (it cannot be reached), with one button; notice(null) takes it away
      notice: function (text, label, run) { NOTE.said = text ? {text: text, label: label, run: run} : null; drawNote(); },
      // the list has changed on the computer since it was drawn: said, and drawn again when the person presses Show
      later: function (text, run) { NOTE.news = {text: text, label: 'Show', run: function () { NOTE.news = null; drawNote(true); run(); }}; drawNote(); },
      // the list is about to be shown: where it was left
      settle: function () { if (settling) { var h = o.hidden; o.hidden = null; restorePlace(); o.hidden = h; } }
    };
    rebuild();
    return api;
  }

  window.ParsehTakeBar = {mount: mount, size: size};
})();

// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — editing inside a video and a book, on a device (a0.7.1, lane 3E; docs/app-ui.md, "Editing inside a video
   and a book (3E)" and its nine decisions).

   Loaded by lib/parseh.js IN THE APP MODE ONLY, beside the kit (lib/devkit.js), on three pages: a video's player
   (/youtube/v/<id>/), a book's reader (/books/…/reader/) and a channel's videos (/m/videos/<channel>/).  With the app
   mode off it is never asked for, and the player, the reader and the mobile pages are a0.7.0's.

   THE EDIT MODE (decision 1): ✎ in the page's top bar turns it on; the bar is covered by a band (Devkit.band):
   "Editing · tap a phrase", ✱ n (a video with notes, decision 7), ⋯, Done ✓ last (review C3).  In it a tap on a phrase or a chunk marks it and gives a
   48 px ✎ (Devkit.blockTap, exclusive: the page's own tap does not happen); the ✎ opens the chunk's sheet.  The video
   or the narration pauses when the mode turns on and stays paused (decision 2); the unit's lease is held for the whole
   mode.  Every write goes through the computer's own doors, whose checks and refusals are the computer's:
     a video   /youtube/api/edit, /api/divide, /api/region/prompt|apply, /api/editmeta, /api/delete
     a book    __edit/chunk, __reading/free, __divide/chunk, __region/prompt|apply, __edit/meta, __struct/chapter
   A book after a cut, a join, a stretch filled, its details or a chapter's name reloads itself at once, at the same
   chunk, back in the edit mode (decision 9); a chunk's own save repaints in place.  The words themselves are a field,
   with the computer's "need not reproduce" box (decision 4).  Deleting a video (decision 8) from the band's ⋯ here; on
   the shelves from the one select bar (lib/appholds.js, review lane F1); Settings puts it back for 30 days. */
(function () {
  'use strict';
  if (window.ParsehAppMedia) return;
  var html = document.documentElement;
  if (!html.getAttribute('data-app')) return;
  var PATH = location.pathname;
  var VIDEO = /^\/youtube\/v\/[^\/]+\/(index\.html)?$/.test(PATH);
  var BOOK = /^\/books\/.+\/reader\/(index\.html)?$/.test(PATH);
  var SHELF = /^\/m\/videos\/[^\/]+\/$/.test(PATH);
  if (!VIDEO && !BOOK && !SHELF) return;
  var AM = window.ParsehAppMedia = {state: {}};
  if (BOOK) html.classList.add('am-book');          // review lane E: the reader's own rules (lib/appmedia.css)
  var A = Array.prototype;
  function $(s, r) { return (r || document).querySelector(s); }
  function $$(s, r) { return A.slice.call((r || document).querySelectorAll(s)); }
  function el(tag, cls, text) { var n = document.createElement(tag); if (cls) n.className = cls; if (text != null) n.textContent = text; return n; }
  function K() { return window.Devkit; }
  function btn(label, cls, run, title) {
    var b = K().button(label, cls || '', title);
    if (run) b.addEventListener('click', function (e) { run(e, b); });
    return b;
  }
  function postJ(url, body) {
    return fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                       body: JSON.stringify(body || {})})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'the server answered ' + r.status + ' with no sentence'}; }); },
            function (e) { return {ok: false, error: 'the server did not answer (' + ((e && e.message) || e) + ') — nothing was written'}; });
  }
  function toast(t, ms) {
    var d = el('div', 'am-toast', t); d.setAttribute('role', 'status');
    document.body.appendChild(d);
    setTimeout(function () { d.remove(); }, ms || 2600);
    if (K()) K().say(t);
    AM.state.toast = t;
  }
  function wait(test, every, max) {
    return new Promise(function (resolve) {
      var t0 = Date.now();
      (function go() { var v = null; try { v = test(); } catch (e) {} if (v) return resolve(v);
        if (Date.now() - t0 > (max || 20000)) return resolve(null); setTimeout(go, every || 100); })();
    });
  }
  var FLAG = 'am-edit:' + PATH;          // a reload this page asked for itself (decision 9): come back editing

  /* THE CHANNEL'S VIDEOS (decision 8): the select mode and its Delete… are the shelves' one select bar now
     (review lane F1, the owner's decision 2 of the review: lib/appholds.js oneSelect, on every shelf alike). */
  if (SHELF) return;

  /* ======================================================================== THE PAGE, A VIDEO OR A BOOK */
  // The player's own config, read when it is used: this script is loaded async from the head (lib/parseh.js), and on a
  // slow device it can run before the parser reaches the page's `window.YTFRANK = …` -- a copy taken now stayed empty,
  // and every cut, join and edit asked for "no such video" (a0.7.3, found by tests/repeat.py --stress).
  var CFG = {};
  ['id', 'ann', 'editable', 'lang'].forEach(function (k) {
    Object.defineProperty(CFG, k, {get: function () { return (window.YTFRANK || {})[k]; }});
  });
  var PE = function () { return window.ParsehPlayer && window.ParsehPlayer.edit; };
  var BLOCK = VIDEO ? '.seg .w' : '.sub [data-c], .para [data-c]';
  var UNIT = VIDEO ? '.seg' : '.sub';
  var on = false, band = null, tap = null, lease = null, stretch = null, notesOn = false, walk = null, downAt = null;
  var noun = VIDEO ? 'phrase' : 'chunk';
  function L() { return VIDEO ? (PE() ? PE().lang() : (CFG.lang || {})) : (typeof LANG !== 'undefined' ? LANG : {}); }  // eslint-disable-line no-undef
  function media() { return VIDEO ? null : document.getElementById('audio'); }
  function pause() {
    if (VIDEO && window.ParsehPlayer && ParsehPlayer.pause) try { ParsehPlayer.pause(); } catch (e) {}
    $$('audio, video').forEach(function (m) { try { if (!m.paused) m.pause(); } catch (e) {} });
  }
  function header() { return $('header'); }

  /* ---- the switch: ✎ in the top bar, beside ⚙ ---- */
  function addSwitch() {
    if ($('#am-edit')) return;
    var b = btn('✎', 'am-edit', function () { setOn(true); }, VIDEO ? 'Edit this video' : 'Edit this book');
    b.id = 'am-edit';
    var gear = $('header [data-parseh-gear]');
    var h = header(); if (!h) return;
    if (gear && gear.parentNode) gear.parentNode.insertBefore(b, gear);
    else ($('header .hrow') || h).appendChild(b);
  }

  /* ---- the mode ---- */
  function setOn(v, quiet) {
    if (v === on) return;
    on = v;
    html.classList.toggle('am-on', v);
    if (v) {
      pause();
      if (VIDEO && PE()) PE().close();
      var cloud = $('#cloud'); if (cloud && !VIDEO) cloud.hidden = true;
      // ONE BAND on the reader and the player (review C3): the kit's, "Editing · tap a …", ✱ n on a video only when
      // a phrase has a note (3E decision 7), ⋯, and Done ✓ last at the thumb's side, the same words on both pages
      var acts = [];
      if (VIDEO) acts.push({label: '✱ ' + noteCount(), id: 'am-notes', title: 'The phrases with a note', run: function () { toggleNotes(); }});
      acts.push({label: '⋯', id: 'am-more', title: 'More', run: function () { openMore(); }});
      band = K().band({title: 'Editing · tap a ' + noun, cover: header(), actions: acts,
                       onClose: function () { band = null; setOn(false); }});
      band.el.classList.add('am-band');
      notesButton();
      // THE LEASE FOR THE WHOLE MODE, not per sheet: a sync waiting on the unit waits; let go on Done and pagehide
      if (window.ParsehLease && !lease) window.ParsehLease.hold({path: PATH}, 'edit').then(function (l) {
        if (on) lease = l; else l.release();
      }, function () {});
      if (!quiet) K().say('Editing: tap a ' + noun);
    } else {
      if (tap) tap.clear();
      if (notesOn) toggleNotes();
      dropStretch();
      if (band) { var b0 = band; band = null; b0.close('done'); }
      if (lease) { try { lease.release(); } catch (e) {} lease = null; }
      try { sessionStorage.removeItem(FLAG); } catch (e) {}
    }
    AM.state.on = v;
    floatSync();
  }
  AM.setOn = setOn;
  AM.on = function () { return on; };

  /* ---- a tap while editing: the kit marks it, exclusive; the page's tap elsewhere on the text is held too ---- */
  function initTap() {
    var box = VIDEO ? $('#segs') : ($('main') || document.body);
    tap = K().blockTap(box, {blocks: BLOCK, exclusive: true, label: VIDEO ? 'Edit this phrase' : 'Edit this chunk',
      skip: '.gap, .tocedit', when: function () { return on && !stretch; }, onPick: function (b) { openChunk(b); }});
    AM.tap = tap;
    // the page's own taps on the text around the blocks (a caption's time, a paragraph's number) are not taken
    // while editing, and a tap there clears the mark; in a stretch being picked a tap picks a unit
    ['pointerdown', 'pointerup', 'touchstart', 'touchend', 'mousedown', 'mouseup', 'contextmenu', 'click'].forEach(function (t) {
      window.addEventListener(t, function (e) {
        if (!on || !e.target.closest) return;
        var tg = e.target;
        if (tg.closest('.dk-sheet[data-dkit], .dk-band, .dk-pickbar, .dk-pencil, .am-walk, .gap, #tocwrap, header, a[href]')) return;
        var unit = tg.closest(VIDEO ? '#segs .seg' : 'main .sub, main .para');
        if (!unit) return;
        // taken on the pointerup, as the kit takes a block's: the reader cancels its touchend, and no click follows
        if (t === 'pointerdown') downAt = [e.clientX, e.clientY];
        var still = t === 'pointerup' && downAt && Math.abs(e.clientX - downAt[0]) + Math.abs(e.clientY - downAt[1]) <= 12;
        if (stretch) {
          if (still) { var u = tg.closest(UNIT); if (u) pickUnit(u); }
        } else if (tg.closest(BLOCK)) return;
        else if (still) tap.clear();
        if (t === 'click' || t === 'contextmenu') e.preventDefault();
        e.stopImmediatePropagation();
      }, true);
    });
  }

  /* ======================================================================== WHERE A BLOCK IS */
  function where(b) {
    if (VIDEO) {
      var seg = b.closest('.seg'), si = +seg.dataset.i, ci = +b.dataset.j;
      var segs = PE().segs(), sg = segs[si], ch = (sg && sg.chunks && sg.chunks[ci]) || {};
      return {key: si + '.' + ci, si: si, ci: ci, ch: ch, sg: sg, last: !(sg && sg.chunks && ci < sg.chunks.length - 1),
              name: 'Phrase ' + (ci + 1) + ' of caption ' + (si + 1), start: sg ? +sg.start : 0,
              next: segs[si + 1] ? +segs[si + 1].start : null};
    }
    var n = +b.dataset.c, s = srcOf(n);                         // eslint-disable-line no-undef
    var p = typeof paraOfChunk === 'function' ? paraOfChunk(n) : '';   // eslint-disable-line no-undef
    var para = b.closest('.para'), k = 0;
    if (para) { var seen = []; $$('[data-c]', para).forEach(function (x) { if (seen.indexOf(x.dataset.c) < 0) seen.push(x.dataset.c); }); k = seen.indexOf(String(n)) + 1; }
    var row = typeof rowOf === 'function' ? rowOf(n) : null;    // eslint-disable-line no-undef
    return {key: String(n), n: n, ch: s, para: p, glossed: !!(row && row.querySelector('.gl')),
            name: (p ? p + ' · ' : '') + 'chunk ' + (k || n)};
  }
  function blockOf(key) {
    if (VIDEO) { var p = String(key).split('.'); return $('#segs .seg[data-i="' + p[0] + '"] .w[data-j="' + p[1] + '"]'); }
    return $('main [data-c="' + key + '"]');
  }


  /* ======================================================================== REVIEW LANE E, C1: BESIDE A SIDE SHEET
     The owner's decision 5 of the review: a side sheet stays at the right, also in a right-to-left book; while it is
     open the reading column narrows to the space beside it (lib/appmedia.css, by the kit's html[data-dk-side] and
     --dk-side-open) and the chunk being edited is brought into view.  A bottom sheet (narrow) and the sheet under the
     video change nothing. */
  var viewed = null;
  function inView(b) {
    viewed = b || null;
    if (!b) return;
    // twice: the column narrows as the sheet comes in, and the words take their new lines after it
    [60, 320].forEach(function (ms) { setTimeout(function () { showBlock(b); }, ms); });
  }
  function showBlock(b) {
    if (!b || !b.isConnected || !K().sideOpen()) return;
    var r = b.getClientRects()[0] || b.getBoundingClientRect();
    var top = 0, bd = $('.dk-band'); if (bd) top = Math.max(0, bd.getBoundingClientRect().bottom);
    var right = window.innerWidth - K().sideOpen();
    var seen = r.top >= top && r.bottom <= window.innerHeight && r.left >= 0 && r.right <= right + 1;
    if (!seen) b.scrollIntoView({block: 'center', inline: 'nearest'});
    AM.state.inView = {top: Math.round(r.top), right: Math.round(r.right), room: right, moved: !seen};
  }
  document.addEventListener('devkit:side', function (e) {
    var b = viewed && viewed.isConnected ? viewed : (cur && blockOf(cur.at.key));
    if (!b) return;
    // the sheet gone, the column wide again: the chunk stays where the eye was
    if (!(e.detail && e.detail.width)) { requestAnimationFrame(function () { b.scrollIntoView({block: 'nearest'}); }); viewed = null; return; }
    requestAnimationFrame(function () { requestAnimationFrame(function () { showBlock(b); }); });
  });

  /* ======================================================================== REVIEW LANE E, C2: THE VOCABULARY AS ROWS
     The owner's decision 4 of the review: a book's vocabulary is edited as rows (word · transliteration · meaning,
     each with ✎ and ×; ＋ word and ＋ verb add one), written back as the same macros; the raw source behind
     More → Edit the source of the vocabulary.  The macros are the book's (lib/texparse.py's VOC_MACROS, which
     lib/vocline.js reads too): \dw{word}{translit} meaning, \vb{…7 groups, the last the meaning…}, \bw{}{}{},
     \pw{word}, \textit / \emph, \nobreak and \, beside them; entries are parted by `;` at the top of the line.

     ROUND TRIP.  The line is cut at its top-level `;` and every piece is kept as it is written: rows.join(';') is the
     line, byte for byte.  An edited row changes only the parts whose shown value changed (a group's insides, a
     meaning's run), so what was not edited is written back unchanged; an entry the rows cannot show as fields (a
     compound verb with its \bw, a note that is not an entry) keeps its source and is changed only as source.
     A shown value is the macro's text read plainly (ParsehVocline.flatten); a changed meaning is written back with the
     words in the book's own script marked \pw{…}, as the computer's sheet writes them.  What the book's checks refuse
     in a vocabulary ($ % & # _ ^ ~, braces, a backslash) is refused in the row's sheet, in words. */
  var VOC_ENTRY = /\\(dw|vb|bw)(?![a-zA-Z])/;
  function vgroup(s, i) {          // a {…} group at i (spaces before it skipped): [innerStart, innerEnd, end] or null
    while (i < s.length && ' \t\r\n'.indexOf(s.charAt(i)) >= 0) i++;
    if (s.charAt(i) !== '{') return null;
    var d = 0;
    for (var j = i; j < s.length; j++) {
      var c = s.charAt(j);
      if (c === '\\') { j++; continue; }
      if (c === '{') d++;
      else if (c === '}' && --d === 0) return [i + 1, j, j + 1];
    }
    return null;
  }
  function vocSplit(line) {        // the line cut at its top-level ';' -- joined with ';' it is the line again
    var out = [], d = 0, from = 0;
    for (var i = 0; i < line.length; i++) {
      var c = line.charAt(i);
      if (c === '\\') { i++; continue; }
      if (c === '{') d++; else if (c === '}') d = Math.max(0, d - 1);
      else if (c === ';' && d === 0) { out.push(line.slice(from, i)); from = i + 1; }
    }
    out.push(line.slice(from));
    return out;
  }
  var VKIND = {dw: ['w', 't'], vb: ['w', 't', 'p', 'pt', 's', 'st', 'm'], bw: ['w', 't', 'm'], pw: ['w'], textit: ['w'], emph: ['w']};
  // one piece: {src, kind, parts: {name: [a, b]}, gEnd, mEnd}.  Kinds: dw (a word), vb (a verb), cv (a compound verb:
  // \vb with its \bw), bw, pw (a word of the text), it (a form in italics), note (no entry at all: a remark between
  // entries), each followed by its meaning; 'other' (anything else) is kept and changed only as source.
  function vocPiece(src) {
    var r = {src: src, kind: 'other', parts: {}};
    if (!src.trim()) { r.kind = 'blank'; return r; }
    var other = {src: src, kind: 'other', parts: {}};
    var k = src.search(/\S/), end = src.replace(/\s+$/, '').length;
    var m = /^\\([a-zA-Z]+)/.exec(src.slice(k));
    if (!m || !VKIND[m[1]]) {
      if (VOC_ENTRY.test(src)) return other;
      r.kind = 'note'; r.parts.m = [k, end]; return r;
    }
    function groups(names, i, pre) {
      for (var n = 0; n < names.length; n++) {
        var g = vgroup(src, i); if (!g) return -1;
        r.parts[(pre || '') + names[n]] = [g[0], g[1]]; i = g[2];
      }
      return i;
    }
    var i = groups(VKIND[m[1]], k + m[0].length);
    if (i < 0) return other;
    var kind = m[1] === 'textit' || m[1] === 'emph' ? 'it' : m[1];
    if (kind === 'vb') {             // a compound verb: the verb's entry and, with nothing between them, its \bw
      var b = /^\s*\\bw(?![a-zA-Z])/.exec(src.slice(i));
      if (b) {
        r.parts.vm = r.parts.m; delete r.parts.m;
        i = groups(['w', 't', 'm'], i + b[0].length, 'b');
        if (i < 0) return other;
        kind = 'cv';
      }
    }
    var rest = src.slice(i);
    if (VOC_ENTRY.test(rest)) return other;
    if (kind === 'vb' || kind === 'bw') { if (rest.trim()) return other; }
    else {                           // the meaning: the loose text after the groups
      var ms = i + (rest.length - rest.replace(/^\s+/, '').length);
      r.parts.m = [Math.min(ms, end), Math.max(ms, end)]; r.gEnd = i;
    }
    r.kind = kind;
    return r;
  }
  function vocPieces(line) { return vocSplit(line || '').map(vocPiece); }
  function vflat(t) {
    try { return window.ParsehVocline ? ParsehVocline.flatten(t, L()) : t; } catch (e) { return t; }
  }
  function vshown(p, name) { var q = p.parts[name]; return q ? vflat(p.src.slice(q[0], q[1])) : ''; }
  function vtex(v, meaning) {      // a value typed in a row, as the source writes it
    v = (v || '').replace(/\s+/g, ' ').trim();
    if (/[{}\\]/.test(v)) throw new Error('Braces { } and the backslash \\ belong to the source: More → Edit the source of the vocabulary.');
    // the book's own checks (lib/check_batch.py BADTEX) refuse these in a vocabulary, escaped or not: said here, first
    var bad = /[$%&#_^~]/.exec(v);
    if (bad) throw new Error('A vocabulary may not hold “' + bad[0] + '” (the book’s checks refuse $ % & # _ ^ ~)' + (bad[0] === '&' ? ': write “and”.' : '.'));
    var lang = L();
    if (meaning && lang.chars && lang.script && lang.script !== 'latin') {
      try {
        var run = new RegExp('[' + lang.chars + ']+(?:[\\s\\u200c]+[' + lang.chars + ']+)*', 'g');
        v = v.replace(run, function (w) { return '\\pw{' + w + '}'; });
      } catch (e) {}
    }
    return v;
  }
  // a piece with the values of a row's fields: only what changed is written, the rest stays as it is
  function vocApply(p, vals) {
    var src = p.src, edits = [];
    Object.keys(p.parts).forEach(function (name) {
      if (!(name in vals) || vals[name] === vshown(p, name)) return;
      var q = p.parts[name], nv = vtex(vals[name], name === 'm' || name === 'bm' || name === 'vm');
      if (name === 'm' && p.gEnd != null) {
        if (!nv) edits.push([p.gEnd, q[1], '']);
        else if (q[0] === q[1]) edits.push([p.gEnd, q[1], ' ' + nv]);
        else edits.push([q[0], q[1], nv]);
      } else edits.push([q[0], q[1], nv]);
    });
    edits.sort(function (a, b) { return b[0] - a[0]; }).forEach(function (e) { src = src.slice(0, e[0]) + e[2] + src.slice(e[1]); });
    return src;
  }
  function vocNew(kind, vals) {
    var t = function (k, m) { return vtex(vals[k], m); };
    if (kind === 'vb') return '\\vb{' + t('w') + '}{' + t('t') + '}{' + t('p') + '}{' + t('pt') + '}{' + t('s') + '}{' + t('st') + '}{' + t('m', true) + '}';
    var m = t('m', true);
    return '\\dw{' + t('w') + '}{' + t('t') + '}' + (m ? ' ' + m : '');
  }
  AM.voc = {split: vocSplit, pieces: vocPieces, apply: vocApply, make: vocNew, shown: vshown,
            join: function (ps) { return ps.map(function (p) { return p.src; }).join(';'); }};

  function vocRows(box, value) {
    var lang = L(), roman = lang.translit_label || 'transliteration';
    roman = roman.charAt(0).toUpperCase() + roman.slice(1);
    box.appendChild(el('span', 'am-flab', 'Vocabulary'));
    var f = el('textarea', 'am-in am-vocsrc'); f.dataset.k = 'voc'; f.value = value || ''; f.hidden = true;
    box.appendChild(f);
    var wrap = el('div', 'am-vocrows');
    box.appendChild(wrap);
    var pieces = [];
    function idx(i) {             // the i-th row's piece (blank pieces are not rows)
      for (var k = 0, n = -1; k < pieces.length; k++) if (pieces[k].kind !== 'blank' && ++n === i) return k;
      return -1;
    }
    function shownRow(p) {
      var d = el('div', 'am-vocrow');
      try { d.innerHTML = window.ParsehVocline ? ParsehVocline.render(p.src.trim(), lang) : ''; } catch (e) { d.innerHTML = ''; }
      if (!d.innerHTML) d.textContent = vflat(p.src.trim()) || p.src.trim();
      return d;
    }
    function nameOf(p) { var w = p.kind === 'cv' ? vshown(p, 'bw') + ' ' + vshown(p, 'w') : vshown(p, 'w'); return w ? '“' + w + '”' : p.kind === 'note' ? 'this note' : 'this entry'; }
    var rows = K().rows(wrap, {
      draw: function (p) { return shownRow(p); },
      editLabel: function (p) { return 'Change ' + nameOf(p); },
      removeLabel: function (p) { return 'Remove ' + nameOf(p) + ' from the vocabulary'; },
      edit: function (i) { var k = idx(i); if (k >= 0) rowSheet(pieces[k].kind, pieces[k], function (src) { pieces[k] = vocPiece(src); write(); }); },
      remove: function (i) {
        var k = idx(i); if (k < 0) return;
        var was = pieces.map(function (p) { return p.src; });
        was.splice(k, 1);
        write(was.join(';').replace(/^[\s;]+/, '').replace(/[\s;]+$/, ''));
        K().say('Removed from the vocabulary; Save the ' + noun + ' to keep it');
      },
      adds: [{label: '＋ word', title: 'Add a word', run: function () { rowSheet('dw', null, add); }},
             {label: '＋ verb', title: 'Add a verb', run: function () { rowSheet('vb', null, add); }}],
      empty: 'No words yet.'});
    function add(src) {
      var base = f.value.replace(/[\s;]+$/, '');
      write(base ? base + '; ' + src : src);
    }
    function draw() {
      pieces = vocPieces(f.value);
      rows.set(pieces.filter(function (p) { return p.kind !== 'blank'; }));
    }
    function write(line) {
      f.value = line != null ? line : AM.voc.join(pieces);
      f.dispatchEvent(new Event('input', {bubbles: true}));   // the draft, and the rows drawn again
    }
    f.addEventListener('input', draw);
    draw();
    box._voc = {field: f, rows: rows, redraw: draw};
  }
  // a row's own sheet: its fields, Done puts it back in the rows (written with the chunk's Save)
  function rowSheet(kind, p, done) {
    var lang = L(), dir = lang.dir || 'auto';
    var roman = lang.translit_label || 'transliteration'; roman = roman.charAt(0).toUpperCase() + roman.slice(1);
    var forms = lang.vb_forms || [], labels = lang.vb_labels || ['pres.', 'past'];
    var box = el('div', 'am-body am-vocedit');
    var spec;
    var verb = [['w', 'The verb' + (forms[0] ? ' (' + forms[0] + ')' : ''), 1], ['t', roman, 0],
                ['p', forms[1] ? cap(forms[1]) : 'Its ' + labels[0] + ' form', 1], ['pt', roman, 0],
                ['s', forms[2] ? cap(forms[2]) : 'Its ' + labels[1] + ' form', 1], ['st', roman, 0]];
    if (kind === 'vb') spec = verb.concat([['m', 'Meaning', 2]]);
    else if (kind === 'cv') spec = [['bw', 'The word the verb carries', 1], ['bt', roman, 0], ['bm', 'What the compound means', 2]]
                                   .concat(verb, [['m', 'After it', 2]]);
    else if (kind === 'note') spec = [['m', 'A note between the words', 2]];
    else if (kind === 'dw' || kind === 'bw') spec = [['w', kind === 'bw' ? 'The word of the compound' : 'Word', 1], ['t', roman, 0], ['m', 'Meaning', 2]];
    else if (kind === 'pw') spec = [['w', 'Word', 1], ['m', 'Meaning', 2]];
    else if (kind === 'it') spec = [['w', 'In italics', 0], ['m', 'Meaning', 2]];
    else spec = null;
    function cap(x) { return x.charAt(0).toUpperCase() + x.slice(1); }
    var said = el('p', 'am-said'); said.setAttribute('aria-live', 'polite');
    if (spec) spec.forEach(function (q) {
      var v = p ? vshown(p, q[0]) : '';
      box.appendChild(field(q[1], 'v-' + q[0], v, q[2] === 2 ? {rows: 2} : {line: true, dir: q[2] === 1 ? dir : 'ltr', lang: q[2] === 1 ? lang.code : ''}));
    });
    else {
      box.appendChild(el('p', 'am-note', 'This entry is more than a word, its ' + roman.toLowerCase() + ' and a meaning (a compound, or a note beside the words), so it is changed as it is written.'));
      box.appendChild(field('As it is written', 'v-src', p ? p.src.trim() : '', {rows: 3}));
    }
    box.appendChild(el('p', 'am-note', 'It is written into the book with the ' + noun + '’s Save.'));
    box.appendChild(said);
    var title = !p ? (kind === 'vb' ? 'A new verb' : 'A new word')
                   : kind === 'cv' ? vshown(p, 'bw') + ' ' + vshown(p, 'w') : kind === 'note' ? 'A note' : (vshown(p, 'w') || 'An entry');
    var s = K().sheet({title: title, content: box, dir: 'ltr', actions: [{label: 'Done', primary: true, run: function () { finish(); }}]});
    s.el.classList.add('am-sheet', 'am-vocsheet');
    // the fields' keys are the row's own, never the chunk's (data-k is what the chunk's sheet reads)
    $$('[data-k]', box).forEach(function (x) { x.dataset.v = x.dataset.k.slice(2); x.removeAttribute('data-k'); });
    box.addEventListener('keydown', function (e) {
      if (K().composing(e)) return;
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || (e.target.tagName === 'INPUT'))) { e.preventDefault(); finish(); }
    });
    function finish() {
      var vals = {};
      $$('[data-v]', box).forEach(function (x) { vals[x.dataset.v] = x.value; });
      var src;
      try {
        if (!spec) src = p ? p.src.replace(/^(\s*)[\s\S]*?(\s*)$/, function (a, l, r) { return l + vals.src.trim() + r; }) : vals.src.trim();
        else if (p) src = vocApply(p, vals);
        else {
          if (!(vals.w || '').trim()) throw new Error('A ' + (kind === 'vb' ? 'verb' : 'word') + ' first: its field is empty.');
          src = vocNew(kind, vals);
        }
      } catch (e) { said.textContent = e.message; said.classList.add('bad'); return; }
      s.close('done');
      if (!p || src !== p.src) done(src);
    }
    AM.rowSheet = s;
    return s;
  }
  // More → Edit the source of the vocabulary: the line as the book writes it, with the computer's four inserts
  function vocSource(cbox) {
    var v = cbox._voc; if (!v) return;
    var box = el('div', 'am-body am-vocsource');
    box.appendChild(el('p', 'am-note', 'The vocabulary as the book’s source writes it, with its macros. It goes back into the rows with Done, and into the book with the ' + noun + '’s Save.'));
    var f = field('The source', 'x-voc', v.field.value, {rows: 5});
    var ta = $('textarea', f); ta.removeAttribute('data-k'); ta.classList.add('am-vocraw');
    box.appendChild(f);
    var ins = el('div', 'am-row am-ins');
    [['dw', '＋ word'], ['vb', '＋ verb'], ['bw', '＋ compound'], ['pw', '＋ word in a meaning']].forEach(function (k) {
      var x = btn(k[1], '', function () { if (window.ParsehVocButtons) ParsehVocButtons.insert(ta, k[0]); reads(); }, 'Insert ' + k[1].slice(2));
      x.addEventListener('pointerdown', function (e) { e.preventDefault(); });
      ins.appendChild(x);
    });
    box.appendChild(ins);
    var out = el('div', 'am-reads'); out.setAttribute('aria-label', 'Reads as'); box.appendChild(out);
    function reads() {
      var t = ta.value.trim(); out.textContent = '';
      if (!t) return;
      try { out.innerHTML = window.ParsehVocline && ParsehVocline.isMacro(t) ? ParsehVocline.render(t, L()) : ''; } catch (e) { out.innerHTML = ''; }
      if (!out.innerHTML) out.textContent = t;
    }
    ta.addEventListener('input', reads); reads();
    var s = K().sheet({title: 'The vocabulary’s source', content: box, dir: 'ltr', actions: [{label: 'Done', primary: true, run: function () {
      s.close('done');
      if (ta.value !== v.field.value) { v.field.value = ta.value; v.field.dispatchEvent(new Event('input', {bubbles: true})); }
    }}]});
    s.el.classList.add('am-sheet', 'am-vocsource-sheet');
    AM.vocSource = s;
    return s;
  }

  /* ======================================================================== THE CHUNK'S SHEET */
  var COLS = [['', 'None'], ['red', 'Red'], ['blue', 'Blue'], ['orange', 'Orange'], ['green', 'Green']];
  var cur = null;            // {at, box, sheet}
  function field(lbl, key, val, o) {
    o = o || {};
    var l = el('label', 'am-f'); l.appendChild(el('span', 'am-flab', lbl));
    var f = el(o.line ? 'input' : 'textarea', 'am-in');
    if (o.line) f.type = 'text'; else f.rows = o.rows || 2;
    f.value = val || ''; f.dataset.k = key; f.spellcheck = false;
    f.setAttribute('autocapitalize', 'off'); f.setAttribute('autocorrect', 'off');
    f.setAttribute('dir', o.dir || 'auto');
    if (o.lang) f.lang = o.lang;
    l.appendChild(f);
    return l;
  }
  function values(box) {
    var v = {f: {}};
    $$('[data-k]', box).forEach(function (f) { v.f[f.dataset.k] = f.value; });
    var c = $('.am-col[aria-pressed=true]', box); v.col = c ? c.dataset.col : '';
    var fr = $('.am-free input', box); v.free = !!(fr && fr.checked);
    if (box._strip) v.f.words = box._strip.value();              // the word line (Japanese, Chinese), fix D
    return v;
  }
  // the sheet's values as they were opened: only the fields it shows count (a language with no reading has no kana)
  function same(v, was) {
    if ((v.col || '') !== (was.col || '') || !!v.free !== !!was.free) return false;
    return Object.keys(v.f).every(function (k) { return (v.f[k] || '').trim() === (was.f[k] || '').trim(); });
  }
  function wasOf(at) {
    var c = at.ch || {};
    return {f: {fa: c.fa || '', kana: c.kana || '', tr: c.tr || '', voc: c.voc || '', en: c.en || '', note: c.note || '', words: c.words || ''},
            col: c.col || '', free: VIDEO ? !!c.free : !!(at.para && typeof FREESET !== 'undefined' && FREESET.has(at.para))};  // eslint-disable-line no-undef
  }
  function readsAs(box) {
    var v = $('[data-k=voc]', box), out = $('.am-reads', box);
    if (!v || !out) return;
    var s = v.value.trim();
    if (!s) { out.textContent = ''; return; }
    try { out.innerHTML = window.ParsehVocline && ParsehVocline.isMacro(s) ? ParsehVocline.render(s, L()) : ''; }
    catch (e) { out.textContent = ''; }
    if (!out.innerHTML) out.textContent = s;
  }
  function openChunk(b, restore) {
    if (!b) return;
    var at = where(b);
    // ONE DRAFT PER PAGE: another chunk's unsaved changes are answered first
    if (kept && kept.at !== at.key && !restore) return askKept(function () { openChunk(b); });
    if (cur && cur.sheet && cur.sheet.open) cur.sheet.close('other');
    var lang = L(), dir = lang.dir || 'auto';
    var was = wasOf(at), v = restore || was;
    var box = el('div', 'am-body');
    box.appendChild(field('The words', 'fa', v.f.fa, {rows: 2, dir: dir, lang: lang.code}));
    var free = el('label', 'am-free');
    var fb = document.createElement('input'); fb.type = 'checkbox'; fb.checked = !!v.free;
    free.appendChild(fb);
    free.appendChild(document.createTextNode(VIDEO ? ' This phrase need not reproduce the transcript'
                                                   : ' This paragraph need not reproduce its source'));
    box.appendChild(free);
    box.appendChild(el('p', 'am-note', VIDEO
      ? 'Changed words are checked against the transcript, as on a computer; ticked, this caption is yours and the check is off for it.'
      : 'Changed words are checked against the book’s source, as on a computer; ticked, this paragraph is yours and the check is off for it.'));
    var row = el('div', 'am-row am-cols'); row.setAttribute('role', 'group'); row.setAttribute('aria-label', 'Colour');
    COLS.forEach(function (c) {
      var x = btn('', 'am-col', function () {
        $$('.am-col', row).forEach(function (y) { y.setAttribute('aria-pressed', 'false'); });
        x.setAttribute('aria-pressed', 'true'); changed();
      }, c[1]);
      x.dataset.col = c[0]; x.setAttribute('aria-pressed', String((v.col || '') === c[0]));
      var dot = el('i', c[0] ? 'hl-' + c[0] : 'am-nocol'); x.appendChild(dot); x.appendChild(document.createTextNode(' ' + c[1]));
      row.appendChild(x);
    });
    box.appendChild(el('span', 'am-flab', 'Colour'));
    box.appendChild(row);
    var glossed = VIDEO || at.glossed;
    if (glossed) {
      if (lang.reading) box.appendChild(field(lang.reading_label || 'Reading', 'kana', v.f.kana, {line: true, dir: dir, lang: lang.code}));
      box.appendChild(field('Transliteration', 'tr', v.f.tr, {line: true, dir: 'ltr'}));
      if (lang.words) wordLine(box, at, v.f.words != null ? v.f.words : (at.ch.words || ''), function () { changed(); });
      if (BOOK) vocRows(box, v.f.voc);          // review C2: a book's vocabulary as rows, the source behind More
      else {
      box.appendChild(field('Vocabulary', 'voc', v.f.voc, {rows: 3}));
      var ins = el('div', 'am-row am-ins');
      [['dw', '＋ word'], ['vb', '＋ verb'], ['bw', '＋ compound'], ['pw', '＋ word in a meaning']].forEach(function (k) {
        var x = btn(k[1], '', function () { var t = $('[data-k=voc]', box); if (window.ParsehVocButtons) ParsehVocButtons.insert(t, k[0]); }, 'Insert ' + k[1].slice(2));
        x.addEventListener('pointerdown', function (e) { e.preventDefault(); });      // the field keeps the focus
        ins.appendChild(x);
      });
      box.appendChild(ins);
      var reads = el('div', 'am-reads'); reads.setAttribute('aria-label', 'Reads as'); box.appendChild(reads);
      }
      box.appendChild(field('Meaning', 'en', v.f.en, {rows: 2}));
      if (VIDEO) box.appendChild(field('Note', 'note', v.f.note, {rows: 2}));
    } else box.appendChild(el('p', 'am-note', 'A plain chunk: its words and its colour, and no gloss.'));
    var said = el('p', 'am-said'); said.setAttribute('aria-live', 'polite'); box.appendChild(said);
    var head = [];
    if (VIDEO) head.push({label: '▶', title: 'Hear this caption once', run: function () { hear(at); }});
    var s = K().sheet({title: at.name, content: box, head: head, dir: 'ltr',
      below: VIDEO ? ($('#vid') || $('#playerwrap')) : null,
      onClose: function (why) {
        if (cur && cur.sheet === s) cur = null;
        /* review mend (LT2): the focus goes back to the chunk the sheet was about (TalkBack's place), not to <body>:
           the ✎ that opened it is gone with its mark.  Not when another chunk's sheet takes over (`reopen`, next) */
        if (why !== 'reopen' && why !== 'next') setTimeout(function () {
          var a = document.activeElement, t = b && b.isConnected ? b : blockOf(at.key);
          if (!t || (a && a !== document.body && a.isConnected && !s.el.contains(a))) return;
          if (!t.hasAttribute('tabindex')) t.setAttribute('tabindex', '-1');
          try { t.focus({preventScroll: true}); } catch (e) {}
        }, 0);
        // × throws the changes away; back, the scrim and another chunk keep them as a draft (3D's decision 6)
        if (why === 'x' || why === 'saved') { kept = null; draft.clear(); }
        else if (why !== 'reopen') { var vv = values(box); if (!same(vv, was)) { kept = {at: at.key, v: vv}; draft.flush(); } else { kept = null; draft.clear(); } }
      },
      actions: [{label: 'More…', run: function () { chunkMore(at); }},
                {label: 'Save', primary: true, run: function () { save(); }}]});
    s.el.classList.add('am-sheet', 'am-chunk');
    cur = {at: at, box: box, sheet: s, was: was};
    inView(b);
    AM.cur = cur;
    readsAs(box);
    function changed() { kept = {at: at.key, v: values(box)}; draft.save(); }
    box.addEventListener('input', function (e) { if (e.target.dataset && e.target.dataset.k === 'voc') readsAs(box); changed(); });
    fb.addEventListener('change', changed);
    box.addEventListener('keydown', function (e) {
      if (K().composing(e)) return;
      if (e.key === 'Enter' && (e.ctrlKey || e.metaKey || (e.target.tagName === 'INPUT' && e.target.type === 'text'))) { e.preventDefault(); save(); }
    });
    if (restore) { kept = {at: at.key, v: restore}; }
    function save() {
      var now = values(box), fields = {};
      Object.keys(now.f).forEach(function (k) { if (now.f[k].trim() !== (was.f[k] || '').trim()) fields[k] = now.f[k]; });
      if (now.col !== was.col) fields.col = now.col;
      // THE WORD LINE with any changed text of a chunk that has one or is given one, as the computer sends it: the
      // server holds the two together and refuses a text its words no longer give back
      if (box._strip && fields.fa !== undefined && ((was.f.words || '').trim() || (now.f.words || '').trim())) fields.words = now.f.words;
      if (box._strip && fields.words !== undefined && !fields.words.trim()) fields.words = '';
      var freeMoved = now.free !== was.free;
      if (!Object.keys(fields).length && !freeMoved) { said.textContent = 'Nothing changed.'; return; }
      said.textContent = 'Saving…'; said.classList.remove('bad');
      var go;
      if (VIDEO) {
        if (freeMoved) fields.free = now.free;
        go = postJ('/youtube/api/edit', {video: CFG.id, segment: at.si, chunk: at.ci, fields: fields}).then(function (j) {
          if (!j.ok) throw new Error(j.error || 'the edit was refused');
          PE().took(at.si, at.ci, j.chunk_now || {}, j.text);
          return 'Saved';
        });
      } else {
        go = (freeMoved && at.para ? postJ('__reading/free', {para: at.para, on: now.free}).then(function (j) {
          if (!j.ok) throw new Error(j.error || 'the mark was refused');
          if (now.free) FREESET.add(at.para); else FREESET.delete(at.para);      // eslint-disable-line no-undef
        }) : Promise.resolve()).then(function () {
          if (!Object.keys(fields).length) return 'Saved';
          return postJ('__edit/chunk', {index: at.n, fields: fields}).then(function (j) {
            if (!j.ok) throw new Error(j.error || 'the edit was refused');
            if (j.reader && !j.reader.ok) throw new Error('The words are written, but the reader would not rebuild: ' + (j.reader.error || 'no reason given'));
            chTake(at.n, j.chunk || {}, false);                                  // eslint-disable-line no-undef
            return repaintChunks([at.n]).then(function () { return 'Saved'; });  // eslint-disable-line no-undef
          });
        });
      }
      go.then(function (msg) {
        kept = null; draft.clear();
        AM.state.saved = (AM.state.saved || 0) + 1;
        notesButton();
        s.close('saved'); toast(msg);
        var b2 = blockOf(at.key); if (b2) b2.classList.add('am-just');
      }, function (e) { said.textContent = (e && e.message) || String(e); said.classList.add('bad'); });
    }
    AM.save = save;
    return s;
  }
  AM.openChunk = function (key) { openChunk(blockOf(key)); };
  function hear(at) {
    var P = window.ParsehPlayer; if (!P) return;
    P.seek(at.start); P.play();
    if (at.next == null) return;
    var t = setInterval(function () { if (P.time() >= at.next - 0.05 || P.paused()) { clearInterval(t); P.pause(); } }, 80);
  }

  /* ---- the draft: one per page, chunk:<page address> -- which chunk, every field, the colour (3.5) ---- */
  var kept = null;
  var draft = {save: function () {}, flush: function () {}, clear: function () {}};
  function initDraft() {
    draft = K().draft('chunk:' + PATH, {
      get: function () { if (cur && cur.sheet && cur.sheet.open) return {at: cur.at.key, v: values(cur.box)}; return kept; },
      set: function (d) {
        if (!d || !d.at || !d.v) return;
        if (cur && cur.sheet && cur.sheet.open && cur.at.key === d.at) return;
        restoreDraft(d);
      }}, {});
  }
  function restoreDraft(d) {
    var go = function () {
      var b = blockOf(d.at);
      if (!b) return false;
      if (!on) setOn(true, true);
      b.scrollIntoView({block: 'center'});
      kept = d; openChunk(b, d.v);
      toast('Your changes not yet saved are back');
      AM.state.restored = d.at;
      return true;
    };
    if (go()) return;
    if (BOOK && typeof needChapters === 'function') needChapters(chapOfChunk(+d.at)).then(go);   // eslint-disable-line no-undef
    else wait(function () { return blockOf(d.at); }, 150, 15000).then(function (b) { if (b) go(); });
  }
  function askKept(then) {
    var box = el('div'); box.appendChild(el('p', '', 'The changes to another ' + noun + ' are not saved yet.'));
    var s = K().sheet({title: 'Changes not saved yet', content: box, dialog: true, actions: [
      {label: 'Throw them away', run: function (x) { kept = null; draft.clear(); x.close('drop'); then(); }},
      {label: 'Go back to them', primary: true, run: function (x) { x.close('back'); var k = kept; var b = blockOf(k.at); if (b) openChunk(b, k.v); }}]});
    s.el.classList.add('am-sheet');
  }

  /* ======================================================================== MORE: cut, join, a stretch, delete */
  function chunkMore(at) {
    var box = el('div', 'am-menu');
    var s = K().sheet({title: at.name, content: box, dir: 'ltr'});
    s.el.classList.add('am-sheet', 'am-more');
    var first = VIDEO ? at.ci === 0 : false;
    box.appendChild(btn('✂ Cut in two…', '', function () { s.close('pick'); divide(at, 'split'); }));
    if (!at.last) box.appendChild(btn('Join it to the next…', '', function () { s.close('pick'); divide(at, 'merge'); }));
    if (!first) box.appendChild(btn('Join the previous to it…', '', function () { s.close('pick'); divide(at, 'merge', true); }));
    box.appendChild(btn('Gloss from here with an LLM…', '', function () { s.close('pick'); startStretch(at); }));
    box.appendChild(btn('Look it up…', 'am-lookbtn', function () { s.close('pick'); lookUp(at); }));
    if (BOOK && cur && cur.box && cur.box._voc)
      box.appendChild(btn('Edit the source of the vocabulary…', 'am-srcbtn', function () { s.close('pick'); vocSource(cur.box); }));
    box.appendChild(btn('Delete the gloss', 'am-danger', function () { s.close('pick'); deleteGloss(at); }));
  }

  /* ---- THE WORD LINE of a language divided into words (Japanese, Chinese; fix D): the computer's own strip
     (Parseh.wordstrip) under the reading, made again keeping its line whenever the words or the reading change; its
     line saved with the chunk as the computer's sheet saves it.  Propose only where the server says it can. ---- */
  var proposing = null, canPropose = false, noPropose = '';
  function askPropose() {
    if (!proposing) proposing = postJ(VIDEO ? '/youtube/api/words' : '__words/propose', VIDEO ? {video: CFG.id, text: ''} : {text: ''})
      .then(function (j) { canPropose = !!(j && j.ok && j.available); noPropose = (j && j.ok && j.why) || ''; });
    return proposing;
  }
  function wordLine(box, at, value, onchange) {
    if (!window.Parseh || !Parseh.wordstrip) return;
    var lang = L();
    var wrap = el('div', 'am-words'); wrap.appendChild(el('span', 'am-flab', 'Words, one by one'));
    box.appendChild(wrap);
    function reading() { var r = $('[data-k=' + (lang.reading ? 'kana' : 'tr') + ']', box); return r ? r.value : ''; }
    function mount(v) {
      if (box._strip) box._strip.destroy();
      var fa = $('[data-k=fa]', box);
      var o = {lang: lang, fa: fa ? fa.value : (at.ch.fa || ''), value: v, reading: reading(), door: VIDEO ? 'video' : 'book',
               reorders: VIDEO ? !!(CFG.editable || {}).reorders : !!(typeof META !== 'undefined' && META.reorders),  // eslint-disable-line no-undef
               onchange: function () { onchange(); }};
      if (canPropose) o.propose = function () {
        return postJ(VIDEO ? '/youtube/api/words' : '__words/propose',
                     Object.assign(VIDEO ? {video: CFG.id} : {}, {text: fa ? fa.value : at.ch.fa, reading: reading()}))
          .then(function (j) { if (!j || !j.ok) throw new Error((j && j.error) || 'nothing could be proposed'); return j.available ? (j.words || '') : ''; });
      };
      else if (noPropose) o.nopropose = noPropose;
      box._strip = Parseh.wordstrip(o);
      wrap.appendChild(box._strip.el);
    }
    mount(value);
    box.addEventListener('input', function (e) {
      var k = e.target.dataset && e.target.dataset.k;
      if (k === 'fa' || k === 'kana' || k === 'tr') mount(box._strip ? box._strip.value() : value);
    });
    askPropose().then(function () {
      if ((canPropose || noPropose) && box._strip && !box._strip.el.contains(document.activeElement)) mount(box._strip.value());
    });
  }

  /* ---- LOOK IT UP (fix D; design: More → Look it up…, a sheet over the chunk's): what the computer's sources column
     shows of the words, from the same doors (/youtube/api/lookup, the reader's __lookup): the dictionary's entries
     and the sentences somebody translated, each with the computer's buttons that put it into the chunk's sheet
     (romanisation →, → vocabulary, meaning →).  Nothing is written before the chunk's own Save. ---- */
  function sentenceOf(at) {
    if (VIDEO) return (at.sg && at.sg.text) || '';
    var b = blockOf(at.key), u = b && b.closest('.sub');
    if (!u) return '';
    var out = [];
    for (var i = +u.dataset.from; i <= +u.dataset.to; i++) { var c = srcOf(i); if (c && c.fa) out.push(c.fa); }   // eslint-disable-line no-undef
    return out.join(' ');
  }
  function lookUp(at) {
    var src = cur && cur.box;
    var faF = src && $('[data-k=fa]', src);
    var text = (faF ? faF.value : at.ch.fa) || '';
    var box = el('div', 'am-body am-look');
    var w = el('div', 'am-phrase', text); w.setAttribute('dir', L().dir || 'auto'); if (L().code) w.lang = L().code;
    box.appendChild(w);
    box.appendChild(el('h3', 'am-lh', 'The dictionary'));
    var dict = el('div', 'am-ldict'); dict.appendChild(el('p', 'am-note', 'Looking the words up…')); box.appendChild(dict);
    box.appendChild(el('h3', 'am-lh', 'Sentences somebody translated'));
    var pairs = el('div', 'am-lpairs'); pairs.appendChild(el('p', 'am-note', 'Looking…')); box.appendChild(pairs);
    var said = el('p', 'am-said'); said.setAttribute('aria-live', 'polite'); box.appendChild(said);
    var s = K().sheet({title: 'Look it up', content: box, dir: 'ltr', below: VIDEO ? ($('#vid') || $('#playerwrap')) : null});
    s.el.classList.add('am-sheet', 'am-lookup');
    var MACRO = !VIDEO || !!window.ParsehVocline;
    function put(k, t, sep) {
      var f = src && $('[data-k=' + k + ']', src);
      if (!f || !t) return;
      var had = (f.value || '').trim();
      f.value = had ? had + (sep == null ? ' ' : sep) + t : t;
      f.dispatchEvent(new Event('input', {bubbles: true}));
      var name = {tr: 'the transliteration', voc: 'the vocabulary', en: 'the meaning'}[k];
      said.textContent = 'Put in ' + name + '. Save the ' + noun + ' to keep it.';
      K().say(said.textContent);
      AM.state.put = (AM.state.put || 0) + 1;
    }
    function entry(h) {
      var vb = h.vb && (VIDEO ? h.vb.here : h.vb.tex) ? h.vb : null;
      var sense = (h.senses || [])[0] || '';
      var head = h.spelled || h.headword || '';
      if (vb) return VIDEO ? (MACRO && vb.tex_video ? vb.tex_video : vb.here) : vb.tex;
      var said2 = typeof h.head_sound === 'string' ? h.head_sound : (h.said || (h.of_form ? '' : (h.translit || '')));
      said2 = said2 || LISTED_PUT[head] || '';
      if (!MACRO) return head + (said2 ? ' ' + said2 : '') + (sense ? ' ' + sense : '');
      return '\\dw{' + head + '}{' + (said2 || '') + '}' + (sense ? ' ' + sense : '');
    }
    // A LIST OF SOUNDS' ANSWER (a0.8.5, lib/soundlist.py), as the computer's editors draw it: the sound with the one mark
    // (lib/parseh.js), that it has no meaning, romanisation -> saying whose sound it puts; -> vocabulary writes it only
    // once it has been put in the transliteration (LISTED_PUT)
    var LISTED_PUT = {};
    function listedRow(wd) {
      var x = wd.listed, LS = window.Parseh && Parseh.listed;
      if (!x || !x.sound || !LS) return null;
      var n = (wd.hits || []).length, name = (x.source || {}).name || 'a list of sounds';
      var alts = (x.alts || []).map(function (a) { return a.sound; }).filter(Boolean);
      var row = el('div', 'am-lrow am-llisted');
      var head = el('div', 'am-lhead');
      if (n) head.appendChild(document.createTextNode('this form · '));
      else { var hw = el('bdi', '', wd.word || ''); if (L().code) hw.lang = L().code; head.appendChild(hw); head.appendChild(document.createTextNode(' · ')); }
      var snd = el('span', '', x.sound); snd.dir = 'ltr'; head.appendChild(snd);
      head.appendChild(LS.mark(name));
      row.appendChild(head);
      var sub = (n ? '' : 'A sound only: no meaning in Parseh’s dictionary.') +
        (alts.length ? (n ? '' : ' ') + (x.several ? 'One of ' + (alts.length + 1) + ' sounds; or ' : 'Also said ') + alts.join(', ') + '.' : '');
      if (sub) row.appendChild(el('div', 'am-lsense', sub));
      var acts = el('div', 'am-row');
      if (src && $('[data-k=tr]', src)) acts.appendChild(btn('romanisation →', '', function () { put('tr', x.sound); LISTED_PUT[wd.word] = x.sound; },
        'Put ' + x.sound + ', the sound ' + name + ' gives' + (x.several ? ' first of ' + (alts.length + 1) : '') + ', in the transliteration'));
      row.appendChild(acts);
      return row;
    }
    var body = {text: text, sentence: sentenceOf(at)};
    var line = src && src._strip ? src._strip.value() : (at.ch.words || '');
    if (L().words && line && line.trim()) body.words = line;
    if (VIDEO) { body.video = CFG.id; body.register = 'spoken'; }
    postJ(VIDEO ? '/youtube/api/lookup' : '__lookup', body).then(function (j) {
      AM.state.lookup = j;
      dict.textContent = ''; pairs.textContent = '';
      if (!j || j.ok === false) { dict.appendChild(el('p', 'am-said bad', (j && j.error) || 'The dictionary could not be reached.')); return; }
      var hits = 0;
      (j.words || []).forEach(function (wd) {
        var lr = listedRow(wd);
        if (lr) { hits++; dict.appendChild(lr); }
        (wd.hits || []).forEach(function (h) {
          hits++;
          var row = el('div', 'am-lrow');
          var head = el('div', 'am-lhead');
          var hw = el('bdi', '', h.spelled || h.headword || wd.word || ''); if (L().code) hw.lang = L().code;
          head.appendChild(hw);
          if (h.translit) head.appendChild(document.createTextNode(' · ' + h.translit));
          row.appendChild(head);
          var sense = (h.senses || [])[0] || '';
          if (sense) row.appendChild(el('div', 'am-lsense', sense));
          var acts = el('div', 'am-row');
          if (h.translit && src && $('[data-k=tr]', src)) acts.appendChild(btn('romanisation →', '', function () { put('tr', h.translit); }, 'Put it in the transliteration'));
          if (src && $('[data-k=voc]', src)) acts.appendChild(btn('→ vocabulary', '', function () { put('voc', entry(h), MACRO ? '; ' : ' · '); }, 'Add this word to the vocabulary'));
          if (sense && src && $('[data-k=en]', src)) acts.appendChild(btn('meaning →', '', function () { put('en', sense); }, 'Put this sense in the meaning'));
          row.appendChild(acts);
          dict.appendChild(row);
        });
      });
      if (!hits) dict.appendChild(el('p', 'am-note', 'The dictionary has nothing for these words.'));
      // BOTH LOOKUPS AT HAND (a0.8.7, lib/lookupboth.js): the other lookup's answer, beside or on demand
      if (window.ParsehLookupBoth) ParsehLookupBoth.add(dict, j, {ask: function (x) {
        return postJ(VIDEO ? '/youtube/api/lookup' : '__lookup', Object.assign({}, body, x)); }});
      // and the written entries, under their own label and credit, as every panel has them (lib/written.js)
      if (window.ParsehWritten) ParsehWritten.attach(dict, j, {code: L().code, dir: L().dir});
      (j.pairs || []).forEach(function (pr) {
        var row = el('div', 'am-lrow');
        var a = el('div', 'am-lhead', pr.src || ''); a.setAttribute('dir', 'auto'); row.appendChild(a);
        row.appendChild(el('div', 'am-lsense', pr.dst || ''));
        var acts = el('div', 'am-row');
        if (src && $('[data-k=en]', src)) acts.appendChild(btn('its meaning →', '', function () { put('en', pr.dst); }, 'Put the translation in the meaning'));
        row.appendChild(acts);
        pairs.appendChild(row);
      });
      if (!(j.pairs || []).length) pairs.appendChild(el('p', 'am-note', 'Nothing in the corpus is about this ' + noun + '.'));
    });
    AM.look = s;
    return s;
  }
  AM.lookUp = function () { if (cur) lookUp(cur.at); };
  function deleteGloss(at) {
    var keys = ['kana', 'tr', 'voc', 'en'], old = {}, fields = {};
    keys.forEach(function (k) { if (at.ch[k]) { old[k] = at.ch[k]; fields[k] = ''; } });
    if (!Object.keys(fields).length) { toast('There is no gloss to delete'); return; }
    var send = function (f) {
      return VIDEO ? postJ('/youtube/api/edit', {video: CFG.id, segment: at.si, chunk: at.ci, fields: f}).then(function (j) {
        if (!j.ok) throw new Error(j.error); PE().took(at.si, at.ci, j.chunk_now || {}, j.text); })
        : postJ('__edit/chunk', {index: at.n, fields: f}).then(function (j) {
        if (!j.ok) throw new Error(j.error); chTake(at.n, j.chunk || {}, true); return repaintChunks([at.n]); });  // eslint-disable-line no-undef
    };
    if (cur && cur.sheet) cur.sheet.close('reopen');
    send(fields).then(function () {
      var bar = K().pickBar({text: 'The gloss is deleted', actions: [
        {label: 'Undo', primary: true, run: function (x) { x.close('undo'); send(old).then(function () { toast('The gloss is back'); }, function (e) { toast(e.message, 5000); }); }}]});
      setTimeout(function () { bar.close('timeout'); }, 6000);
    }, function (e) { toast(e.message || String(e), 5000); });
  }

  /* ---- cut in two / join: the server's preview says where; nothing written before the button ---- */
  function divide(at, mode, prev) {
    var url = VIDEO ? '/youtube/api/divide' : '__divide/chunk';
    var idx = VIDEO ? (prev ? at.ci - 1 : at.ci) : (prev ? at.n - 1 : at.n);
    var base = VIDEO ? {video: CFG.id, segment: at.si, chunk: idx} : {index: idx};
    var box = el('div', 'am-body'), said = el('p', 'am-said', 'Reading the ' + noun + '…');
    said.setAttribute('aria-live', 'polite');
    box.appendChild(said);
    var act = {label: mode === 'split' ? 'Cut it here' : 'Join them', primary: true, run: function () { commit(); }};
    var s = K().sheet({title: mode === 'split' ? 'Cut in two' : 'Join', content: box, dir: 'ltr', actions: [act],
                       below: VIDEO ? ($('#vid') || $('#playerwrap')) : null});
    s.el.classList.add('am-sheet', 'am-divide');
    act.button.disabled = true;
    var data = null, pick = -1, cols = [];
    var lang = L();
    function col(head, ch) {
      var c = el('div', 'am-half'); c.appendChild(el('h3', '', head));
      var fa = el('div', 'am-phrase', ch.fa || ''); fa.setAttribute('dir', lang.dir || 'auto'); c.appendChild(fa);
      c._ch = ch;
      if (VIDEO || ch.tr !== undefined || ch.en !== undefined) {
        if (ch.words) c.appendChild(field('Words, one by one', 'words', ch.words, {rows: 1}));
        if (lang.reading) c.appendChild(field(lang.reading_label || 'Reading', 'kana', ch.kana, {line: true}));
        c.appendChild(field('Transliteration', 'tr', ch.tr, {line: true, dir: 'ltr'}));
        c.appendChild(field('Vocabulary', 'voc', ch.voc, {rows: 2}));
        c.appendChild(field('Meaning', 'en', ch.en, {rows: 2}));
      }
      return c;
    }
    function read(c) {
      var o = {fa: c._ch.fa || ''};
      $$('[data-k]', c).forEach(function (t) { o[t.dataset.k] = t.value.trim(); });
      if (c._ch.col || !VIDEO) o.col = c._ch.col || '';
      return o;
    }
    postJ(url, Object.assign({action: 'preview'}, base)).then(function (j) {
      if (!j.ok) { said.textContent = j.error || 'It could not be read.'; said.classList.add('bad'); return; }
      data = j; said.textContent = ''; AM.state.divide = j;
      if (mode === 'split') {
        var cuts = j.cuts || [];
        if (!cuts.length) { said.textContent = lang.word_sep === false ? 'A single character: nothing to cut.' : 'One word: a ' + noun + ' is cut at a space. Join it to a neighbour instead.'; return; }
        box.insertBefore(el('p', 'am-note', 'Tap where it is cut. Nothing is written until “Cut it here”.'), said);
        var row = el('div', 'am-cuts'); row.setAttribute('dir', lang.dir || 'auto');
        var halves = el('div', 'am-halves');
        (j.pieces || []).forEach(function (pc, i) {
          row.appendChild(el('span', 'am-piece', pc.text));
          if (i >= cuts.length) return;
          var x = btn('✂', 'am-cut', function () { choose(i); }, 'Cut after “' + pc.text.trim() + '”');
          row.appendChild(x);
        });
        box.insertBefore(row, said); box.insertBefore(halves, said);
        var choose = function (i) {
          pick = i;
          $$('.am-cut', row).forEach(function (y, k) { y.setAttribute('aria-pressed', String(k === i)); });
          var c = cuts[i], first = Object.assign({}, c.first), second = Object.assign({}, c.second);
          var sep = j.voc_sep || '; ';
          if (c.entries && c.entries.length) {
            first.voc = c.entries.filter(function (e) { return e.side === 'a'; }).map(function (e) { return e.text; }).join(sep);
            second.voc = c.entries.filter(function (e) { return e.side === 'b'; }).map(function (e) { return e.text; }).join(sep);
          }
          halves.textContent = '';
          cols = [col('The first half', first), col('The second half', second)];
          cols.forEach(function (c2) { halves.appendChild(c2); });
          act.button.disabled = false;
        };
        AM.state.choose = choose;
        choose(0);
      } else {
        if (!j.merge) { said.textContent = j.merge_error || 'These two cannot be joined.'; said.classList.add('bad'); return; }
        var two = el('div', 'am-phrase', (j.chunk.fa || '') + '  ·  ' + ((j.next || {}).fa || ''));
        two.setAttribute('dir', lang.dir || 'auto');
        box.insertBefore(two, said);
        cols = [col('Together', j.merge.fields)];
        box.insertBefore(cols[0], said);
        act.button.disabled = false;
      }
    });
    function commit() {
      if (!data || !cols.length) return;
      var body = mode === 'split'
        ? Object.assign({action: 'split', expect: data.chunk.fa, first: read(cols[0]), second: read(cols[1])}, base)
        : Object.assign({action: 'merge', expect: data.chunk.fa, expect_next: (data.next || {}).fa, fields: read(cols[0])}, base);
      act.button.disabled = true; said.textContent = 'Writing…'; said.classList.remove('bad');
      postJ(url, body).then(function (j) {
        if (!j.ok) { said.textContent = j.error || 'refused'; said.classList.add('bad'); act.button.disabled = false; return; }
        var done = mode === 'split' ? 'Cut in two' : 'Joined';
        if (cur && cur.sheet) cur.sheet.close('reopen');
        kept = null; draft.clear();
        if (VIDEO) { s.close('done'); PE().chunks(at.si, j.chunks); toast(done); AM.state.divided = done; return; }
        if (j.reader && !j.reader.ok) { said.textContent = 'The book is written, but the reader would not rebuild: ' + (j.reader.error || 'no reason given'); said.classList.add('bad'); return; }
        reloadAt(j.index != null ? j.index : at.n, done);
      });
    }
  }

  /* ---- decision 9: the book reloads itself at the same chunk, back in the edit mode, saying what was done ---- */
  function reloadAt(n, said) {
    try {
      if (n != null && typeof MINE === 'function') sessionStorage.setItem(MINE('at'), String(n));  // eslint-disable-line no-undef
      sessionStorage.setItem(FLAG, JSON.stringify({said: said || 'Saved', at: n}));
    } catch (e) {}
    if (lease) { try { lease.release(); } catch (e) {} lease = null; }
    location.reload();
  }
  function cameBack() {
    var f = null;
    try { f = JSON.parse(sessionStorage.getItem(FLAG) || 'null'); sessionStorage.removeItem(FLAG); } catch (e) {}
    if (!f) return false;
    setOn(true, true);
    toast(f.said || 'Saved');
    AM.state.cameBack = f;
    return true;
  }

  /* ======================================================================== A STRETCH GLOSSED BY AN LLM */
  function unitIndex(u) { return VIDEO ? +u.dataset.i : +u.dataset.s; }
  function unitName(i) { return VIDEO ? 'caption ' + (i + 1) : 'sentence ' + (i + 1); }
  var pick = null;
  function startStretch(at) {
    var from = null;
    if (at) {
      var b = blockOf(at.key), u = b && b.closest(UNIT);
      if (u) from = unitIndex(u);
    }
    if (cur && cur.sheet && cur.sheet.open) { cur.sheet.el.classList.add('am-folded'); html.classList.add('am-sheetfolded'); }
    if (tap) tap.clear();
    stretch = {from: from, to: null};
    pick = K().pickBar({text: '', actions: [
      {label: 'Cancel', run: function (x) { x.close('cancel'); }},
      {label: 'Next', primary: true, run: function (x) { if (stretch.from == null) return; var st = stretch; x.close('next'); llmSheet(st); }}],
      onClose: function (why) { pick = null; if (why !== 'next') dropStretch(); }});
    pick.el.classList.add('am-pick');
    said();
    markStretch();
  }
  AM.startStretch = startStretch;
  function said() {
    if (!pick || !stretch) return;
    var u = VIDEO ? 'caption' : 'sentence';
    pick.setText(stretch.from == null ? 'Tap the first ' + u
      : 'From ' + unitName(stretch.from) + (stretch.to != null ? ' to ' + unitName(stretch.to) : ' · tap the last one'));
  }
  function pickUnit(u) {
    if (!stretch) return;
    var i = unitIndex(u);
    if (stretch.from == null || stretch.to != null) { stretch.from = i; stretch.to = null; }
    else if (i < stretch.from) { stretch.to = stretch.from; stretch.from = i; } else stretch.to = i;
    said(); markStretch();
  }
  function markStretch() {
    html.classList.toggle('am-stretch', !!stretch);
    $$('.am-in').forEach(function (x) { x.classList.remove('am-in'); });
    if (!stretch || stretch.from == null) return;
    var a = stretch.from, z = stretch.to == null ? a : stretch.to;
    $$(VIDEO ? '#segs .seg' : 'main .sub').forEach(function (x) { var i = unitIndex(x); if (i >= a && i <= z) x.classList.add('am-in'); });
  }
  function dropStretch() {
    stretch = null; markStretch();
    if (pick) { var p0 = pick; pick = null; p0.close('drop'); }
    $$('.am-folded').forEach(function (x) { x.classList.remove('am-folded'); });
    html.classList.remove('am-sheetfolded');
  }
  /* the round trip with a chatbot (a0.7.3 P3; lib/roundtrip.js, docs/chatbot-round-trip.md): loaded beside this */
  (function () {
    if (window.ParsehRoundTrip) return;
    var s = document.createElement('script'); s.src = '/lib/roundtrip.js'; s.async = true;
    (document.head || document.documentElement).appendChild(s);
  })();
  function RT() { return window.ParsehRoundTrip; }
  /* HONEST COPY (P3.7): -> Promise<{ok, cut}>, ok only when the copy worked */
  function copyText(t) {
    if (RT()) return RT().copy(t);
    if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(t).then(function () { return {ok: true}; }, function () { return {ok: false}; });
    return Promise.resolve({ok: false});
  }
  var llmKept = null;
  function llmSheet(st) {
    var a = st.from, z = st.to == null ? st.from : st.to;
    var range = function () {
      if (VIDEO) return Promise.resolve({video: CFG.id, from: a, to: z});
      var ua = $('main .sub[data-s="' + a + '"]'), uz = $('main .sub[data-s="' + z + '"]');
      return Promise.resolve({first: +ua.dataset.from, last: +uz.dataset.to});
    };
    var box = el('div', 'am-body am-llm');
    box.appendChild(el('p', 'am-note', 'From ' + unitName(a) + ' to ' + unitName(z) + '.'));
    var sw = el('div', 'am-menu');
    var opts = {regloss: false, perfield: false};
    [['regloss', 'Gloss again what is already glossed'], ['perfield', 'Also fill the empty boxes of half-glossed ones']].forEach(function (o) {
      var x = btn('', 'am-toggle', function () { opts[o[0]] = !opts[o[0]]; x.setAttribute('aria-pressed', String(opts[o[0]])); llmDraft.save(); });
      x.textContent = o[1]; x.setAttribute('aria-pressed', 'false'); x.dataset.opt = o[0];
      sw.appendChild(x);
    });
    box.appendChild(sw);
    var row = el('div', 'am-row');
    var said2 = el('p', 'am-said'); said2.setAttribute('aria-live', 'polite');
    var made = null, copied = !!st.copied;     // the prompt went to a chatbot: the sheet comes back after a stop (fix D)
    function wentOut() { copied = true; llmDraft.save(); }
    function make() {
      return range().then(function (r) {
        return postJ(VIDEO ? '/youtube/api/region/prompt' : '__region/prompt', Object.assign({}, r, opts));
      }).then(function (j) {
        AM.state.prompt = j;
        if (!j.ok) throw new Error(j.error || 'The prompt could not be made.');
        made = j;
        var n = +j.fill || 0;
        said2.textContent = (j.region ? j.region + ' · ' : '') + (+j.chunks || 0) + ' ' + noun + 's, ' + n + ' to gloss' +
          (n ? '' : ' · nothing here needs glossing; tick “Gloss again” to ask for them anyway') +
          (j.notes && j.notes.length ? '\n' + j.notes.map(function (x) { return typeof x === 'string' ? x : (x.where ? x.where + ': ' : '') + (x.note || x.why || ''); }).join('\n') : '');
        return n ? j.prompt : '';
      });
    }
    // a0.7.3 P3.1: the prompt as a FILE first ("Send to a chatbot…"), its closing section asking for the answer as a
    // file; Copy beside it copies the prompt as it is, and ticks only when the copy worked (P3.7)
    var canSend = !RT() || RT().canSend();
    row.appendChild(btn(canSend ? 'Send to a chatbot…' : 'Download the prompt file', 'dk-primary am-send', function () {
      make().then(function (p) {
        if (!p) return;
        var R = RT();
        var name = R.fileName((VIDEO ? 'video ' : 'book ') + unitName(a) + '-' + unitName(z));
        return R.sendFile(R.withWay(p, {back: 'file', unit: noun}), name, R.MESSAGE).then(function (r) {
          if (r.shared || r.saved) { wentOut(); said2.textContent += '\n' + (r.how === 'download' ? 'Saved as ' + name + ': attach it in your chatbot.' :
            'Sent as ' + name + '. When the chatbot has answered, share its file to Parseh, or choose it below.'); }
        });
      }).catch(function (e) { said2.textContent = e.message; });
    }));
    row.appendChild(btn('Copy the prompt', '', function () {
      make().then(function (p) {
        if (!p) return;
        return copyText(p).then(function (r) {
          if (!r.ok) { said2.textContent += '\n' + (r.cut && RT() ? RT().cutLine(r) : 'It could not be copied: send it as a file instead.'); return; }
          wentOut();
          said2.textContent += '\nThe prompt is copied (' + Math.round(p.length / 1000) + ' kB): paste it into your chatbot.'; K().say('The prompt is copied.');
        });
      }).catch(function (e) { said2.textContent = e.message; });
    }));
    box.appendChild(row); box.appendChild(said2);
    var ans = field('Its answer', 'answer', '', {rows: 6, dir: 'ltr'}), answer = $('textarea', ans);
    box.appendChild(ans);
    var row2 = el('div', 'am-row');
    // P3.2, P3.4: the answer file chosen, or pasted; either is ADDED to what is there (a unit given again later wins)
    function addAnswer(t) {
      answer.value = RT() ? RT().addTo(answer.value, t) : t;
      answer.dispatchEvent(new Event('input', {bubbles: true}));
      var cut = RT() && RT().looksCut(t);
      if (cut) said2.textContent += '\n' + cut;
    }
    row2.appendChild(btn('Choose the answer file', '', function () {
      if (RT()) RT().chooseFile().then(function (f) { if (f) addAnswer(f.text); });
    }));
    row2.appendChild(btn('Paste', '', function () {
      (RT() ? RT().paste() : Promise.resolve(null))
        .then(function (t) { if (!t) throw new Error(); addAnswer(t); })
        .catch(function () { said2.textContent = 'Nothing could be read from the clipboard: hold the field and choose Paste.'; });
    }));
    box.appendChild(row2);
    var report = el('div', 'am-report'); report.setAttribute('aria-live', 'polite'); box.appendChild(report);
    var llmDraft = K().draft('llm:chunk:' + PATH, {
      // waiting for a chatbot's answer once the prompt went out: one shared to the app is given here (lib/answers.py)
      get: function () { return {from: a, to: z, answer: answer.value, opts: opts, copied: copied,
                                 waiting: copied ? {href: PATH, title: (VIDEO ? 'This video' : 'This book') + ' · ' + unitName(a) + '–' + unitName(z),
                                                    what: 'Gloss with an LLM · the chatbot’s answer'} : undefined}; },
      set: function (d) { if (d && d.from === a && d.to === z) { answer.value = d.answer || ''; Object.assign(opts, d.opts || {});
        $$('.am-toggle', box).forEach(function (x) { x.setAttribute('aria-pressed', String(!!opts[x.dataset.opt])); }); } }});
    answer.addEventListener('input', function () { llmDraft.save(); });
    // an answer shared to the app for this stretch (a0.7.3 P3.2), now and whenever the page comes back to the screen
    (function takeShared(n) {
      if (!RT()) { if (n < 20) setTimeout(function () { takeShared(n + 1); }, 250); return; }
      RT().waiting('llm:chunk:' + PATH, function (t) { addAnswer(t); llmDraft.save(); K().say('The chatbot’s answer is here.'); });
    })(0);
    var confirm = false;
    var fill = {label: 'Fill from the answer', primary: true, run: function () { apply(); }};
    var s = K().sheet({title: 'Gloss with an LLM', content: box, size: 'full', dir: 'ltr', actions: [fill],
      onClose: function (why) {
        stretch = null; markStretch();
        $$('.am-folded').forEach(function (x) { x.classList.remove('am-folded'); });
        html.classList.remove('am-sheetfolded');
        if (why === 'x' || why === 'done') llmDraft.clear(); else llmDraft.flush();
      }});
    s.el.classList.add('am-sheet', 'am-llmsheet');
    AM.llm = {sheet: s, answer: answer};
    function apply() {
      if (!answer.value.trim()) { report.textContent = 'Paste the chatbot’s answer first.'; return; }
      report.textContent = confirm ? 'Replacing…' : 'Reading the answer…';
      range().then(function (r) {
        return postJ(VIDEO ? '/youtube/api/region/apply' : '__region/apply', Object.assign({}, r, opts, {answer: answer.value, confirm: confirm}));
      }).then(function (j) {
        AM.state.applied = j;
        confirm = false;
        if (!j.ok) { report.textContent = j.error || 'The answer was refused.'; return; }
        if (j.confirm_needed) {
          return K().dialog({title: 'Replace ' + (+j.replace || 0) + ' glosses?', text: 'Glosses already written in this stretch will be replaced by the answer’s.',
                             ok: 'Replace them', cancel: 'Keep them'}).then(function (yes) { if (yes) { confirm = true; apply(); } });
        }
        var n = (+j.filled || 0) + (+j.replaced || 0) + (+j.completed || 0) || (+j.wrote || 0);
        j.written_n = n;
        var lines = ['Written: ' + n + ' (' + (+j.filled || 0) + ' filled, ' + (+j.replaced || 0) + ' replaced, ' + (+j.completed || 0) + ' completed).'];
        (j.dropped || []).forEach(function (d) { lines.push('Dropped: ' + (typeof d === 'string' ? d : (d.where || '') + (d.why ? ' — ' + d.why : ''))); });
        (j.unanswered || []).forEach(function (d) { lines.push('Not answered: ' + (typeof d === 'string' ? d : (d.where || ''))); });
        report.textContent = lines.join('\n');
        if (!n) return;
        llmDraft.clear();
        if (VIDEO) { PE().captions(j.segments || {}); toast('Filled from the answer'); return; }
        if (j.reader && !j.reader.ok) { report.textContent += '\nThe book is written, but the reader would not rebuild: ' + (j.reader.error || ''); return; }
        reloadAt(r0(), 'Filled from the answer');
      });
    }
    function r0() { var u = $('main .sub[data-s="' + a + '"]'); return u ? +u.dataset.from : null; }
    return s;
  }

  /* ======================================================================== THE BAND'S ⋯ */
  function openMore() {
    var box = el('div', 'am-menu');
    var s = K().sheet({title: VIDEO ? 'This video' : 'This book', content: box, dir: 'ltr'});
    s.el.classList.add('am-sheet', 'am-bandmore');
    box.appendChild(btn(VIDEO ? 'Information and level…' : 'The book’s details…', '', function () { s.close('pick'); info(); }));
    box.appendChild(btn('Gloss a stretch with an LLM…', '', function () { s.close('pick'); startStretch(null); }));
    if (BOOK) box.appendChild(btn('Name the chapters…', '', function () { s.close('pick'); var t = $('#toc'); if (t && $('#tocwrap') && $('#tocwrap').hidden) t.click(); }));
    // 4B: the book's PDF, made on a paired computer (Devkit.pdfSheet)
    if (BOOK && K().pdfSheet) box.appendChild(btn('PDF…', 'am-pdf', function () { s.close('pick'); K().pdfSheet({kind: 'book', page: PATH, thing: (document.title || '').replace(/\s*[—|-]\s*Parseh.*$/, '')}); }));
    if (VIDEO) box.appendChild(btn('Delete this video…', 'am-danger', function () { s.close('pick'); delVideo(); }));
  }
  AM.openMore = openMore;
  function info() {
    var box = el('div', 'am-body'), was = {};
    if (VIDEO) {
      var m = CFG.editable || {};
      was = {title: m.title || '', title_native: m.title_native || '', channel: m.channel || '', level: m.level || '', blurb: m.blurb || ''};
      box.appendChild(field('Title', 'title', was.title, {line: true}));
      box.appendChild(field('Title in the language', 'title_native', was.title_native, {line: true, dir: (L().dir || 'auto'), lang: L().code}));
      box.appendChild(field('Channel', 'channel', was.channel, {line: true}));
      var l = el('label', 'am-f'); l.appendChild(el('span', 'am-flab', 'Level'));
      var sel = el('select', 'am-in'); sel.dataset.k = 'level';
      var opts = $$('#vmlevel option');
      if (!opts.length) opts = ['', 'beginner', 'lower-intermediate', 'intermediate', 'upper-intermediate', 'advanced'].map(function (v) { var o = el('option', '', v || 'not set'); o.value = v; return o; });
      opts.forEach(function (o) { var c = o.cloneNode(true); sel.appendChild(c); });
      sel.value = was.level; l.appendChild(sel); box.appendChild(l);
      box.appendChild(field('About it', 'blurb', was.blurb, {rows: 3}));
      was.reorders = !!m.reorders;
    } else {
      var e = (typeof META !== 'undefined' && META.editable) || {};          // eslint-disable-line no-undef
      was = {title: e.title || '', title_latin: e.title_latin || '', title_en: e.title_en || '', author: e.author || '',
             author_latin: e.author_latin || '', year: e.year || '', blurb: e.blurb || ''};
      var d = L().dir || 'auto';
      box.appendChild(field('Title', 'title', was.title, {line: true, dir: d}));
      box.appendChild(field('Title, transliterated', 'title_latin', was.title_latin, {line: true, dir: 'ltr'}));
      box.appendChild(field('Title in English', 'title_en', was.title_en, {line: true, dir: 'ltr'}));
      box.appendChild(field('Author', 'author', was.author, {line: true, dir: d}));
      box.appendChild(field('Author, transliterated', 'author_latin', was.author_latin, {line: true, dir: 'ltr'}));
      box.appendChild(field('Year', 'year', was.year, {line: true, dir: 'ltr'}));
      box.appendChild(field('About it', 'blurb', was.blurb, {rows: 3}));
      was.reorders = !!e.reorders;
    }
    // THE KANBUN SWITCH (fix D): "read out of its written order", the computer's, only where chunks have words
    var reorders = null;
    if (L().words) {
      box.appendChild(el('span', 'am-flab', 'Order'));
      reorders = btn('Read out of its written order (kanbun)', 'am-toggle am-reorders', function () {
        reorders.setAttribute('aria-pressed', String(reorders.getAttribute('aria-pressed') !== 'true'));
      });
      reorders.setAttribute('aria-pressed', String(!!was.reorders));
      var rr = el('div', 'am-menu'); rr.appendChild(reorders); box.appendChild(rr);
      // a video's page is not given "reorders" (CFG.editable): its video.json says it, as the player reads it at boot
      if (VIDEO && CFG.ann) fetch(String(CFG.ann).replace(/annotations\.json$/, 'video.json'), {cache: 'no-store'})
        .then(function (r) { return r.ok ? r.json() : {}; }).then(function (m2) {
          was.reorders = !!(m2 && m2.reorders); reorders.setAttribute('aria-pressed', String(was.reorders));
        }, function () {});
    }
    var said = el('p', 'am-said'); said.setAttribute('aria-live', 'polite'); box.appendChild(said);
    var s = K().sheet({title: VIDEO ? 'Information and level' : 'The book’s details', content: box, dir: 'ltr',
      below: VIDEO ? ($('#vid') || $('#playerwrap')) : null,
      actions: [{label: 'Save', primary: true, run: function () { go(); }}]});
    s.el.classList.add('am-sheet', 'am-info');
    box.addEventListener('keydown', function (e2) { if (e2.key === 'Enter' && !K().composing(e2) && (e2.ctrlKey || e2.target.tagName === 'INPUT')) { e2.preventDefault(); go(); } });
    function go() {
      var fields = {};
      $$('[data-k]', box).forEach(function (f) { if (f.value !== was[f.dataset.k]) fields[f.dataset.k] = f.value; });
      if (reorders && (reorders.getAttribute('aria-pressed') === 'true') !== !!was.reorders) fields.reorders = reorders.getAttribute('aria-pressed') === 'true';
      if (!Object.keys(fields).length) { said.textContent = 'Nothing changed.'; return; }
      said.textContent = 'Saving…';
      postJ(VIDEO ? '/youtube/api/editmeta' : '__edit/meta', VIDEO ? {video: CFG.id, fields: fields} : {fields: fields}).then(function (j) {
        if (!j.ok) { said.textContent = j.error || 'The edit was refused.'; said.classList.add('bad'); return; }
        if (j.reader && !j.reader.ok) { said.textContent = 'Written, but the reader would not rebuild: ' + (j.reader.error || ''); said.classList.add('bad'); return; }
        reloadAt(null, 'Saved');
      });
    }
  }
  AM.info = info;
  function delVideo() {
    // with a paired computer (a0.8.0): on every device, or on this device only (lib/syncpage.js askDelete)
    var ask = window.ParsehSync ? window.ParsehSync.askDelete({kind: 'video', id: CFG.id}, {what: 'video', question: 'Delete this video?'})
                                : Promise.resolve('plain');
    ask.then(function (how) {
      if (how === 'here') { location.href = '/m/videos/'; return null; }
      if (how === 'everywhere') return true;
      if (how !== 'plain') return null;
      return K().dialog({title: 'Delete this video?', text: 'It goes to the bin on this device; Settings → What this device holds puts it back for 30 days.',
                         ok: 'Delete', cancel: 'Keep it'});
    }).then(function (yes) {
      if (!yes) return;
      if (lease) { try { lease.release(); } catch (e) {} lease = null; }
      postJ('/youtube/api/delete', {video: CFG.id}).then(function (j) {
        if (!j.ok) { toast(j.error || 'It could not be deleted.', 5000); return; }
        try { sessionStorage.removeItem(FLAG); } catch (e) {}
        location.href = '/m/videos/';
      });
    });
  }

  /* ======================================================================== ✱ THE PHRASES WITH A NOTE (decision 7) */
  function noted() {
    var out = [];
    if (!VIDEO || !PE()) return out;
    PE().segs().forEach(function (sg, si) { (sg.chunks || []).forEach(function (c, ci) { if (c && c.note) out.push(si + '.' + ci); }); });
    return out;
  }
  function noteCount() { return noted().length; }
  // ✱ only when there are notes (review C3): its count kept with the phrases, hidden at none (a note saved or emptied
  // in a phrase's sheet changes it while the mode is on)
  function notesButton() {
    var nb = $('#am-notes'); if (!nb) return;
    var n = noteCount();
    nb.textContent = '✱ ' + n;
    nb.hidden = !n;
    if (!n && notesOn) toggleNotes();
  }
  AM.notesButton = notesButton;
  var wi = -1;
  function toggleNotes() {
    notesOn = !notesOn;
    html.classList.toggle('am-notes', notesOn);
    var nb = $('#am-notes'); if (nb) nb.setAttribute('aria-pressed', String(notesOn));
    $$('.am-hasnote').forEach(function (x) { x.classList.remove('am-hasnote'); });
    if (!notesOn) { if (walk) walk.hidden = true; return; }
    var list = noted();
    list.forEach(function (k) { var b = blockOf(k); if (b) b.classList.add('am-hasnote'); });
    if (!walk) {
      walk = el('div', 'am-walk'); walk.setAttribute('role', 'group'); walk.setAttribute('aria-label', 'The phrases with a note');
      var cnt = el('span', 'am-walkn'); cnt.setAttribute('aria-live', 'polite');
      walk.appendChild(btn('‹', '', function () { go(-1); }, 'The previous phrase with a note'));
      walk.appendChild(cnt);
      walk.appendChild(btn('›', '', function () { go(1); }, 'The next phrase with a note'));
      document.body.appendChild(walk);
      var go = function (d) {
        var l = noted(); if (!l.length) { cnt.textContent = 'No notes'; return; }
        wi = (wi + d + l.length) % l.length;
        var b = blockOf(l[wi]); if (!b) return;
        b.scrollIntoView({block: 'center'});
        setTimeout(function () { tap.mark(b); }, 60);
        cnt.textContent = (wi + 1) + ' of ' + l.length;
      };
      AM.walk = go;
    }
    walk.hidden = false; wi = -1;
    AM.walk(1);
  }

  /* ======================================================================== A BOOK'S CHAPTER NAMES */
  function chapters() {
    document.addEventListener('click', function (e) {
      var ed = on && e.target.closest && e.target.closest('.tocedit[data-kind=chapter]');
      if (!ed) return;
      e.preventDefault(); e.stopImmediatePropagation();
      var row = ed.closest('.tocch'), nm = row && $('.tocchn', row) ? $('.tocchn', row).textContent.trim() : '';
      K().dialog({title: 'Chapter ' + ed.dataset.ch + '’s name', text: 'Shown under the chapter’s number and in the contents. Empty: called by its number alone.',
                  field: {label: 'Name', value: nm, dir: L().dir || 'auto'}, ok: 'Save', cancel: 'Cancel'}).then(function (v) {
        if (v == null || v.trim() === nm) return;
        postJ('__struct/chapter', {chapter: ed.dataset.ch, title: v}).then(function (j) {
          if (!j.ok) { toast(j.error || 'The name was refused.', 5000); return; }
          if (j.reader && !j.reader.ok) { toast('Written, but the reader would not rebuild: ' + (j.reader.error || ''), 5000); return; }
          reloadAt(null, v.trim() ? 'The chapter is named' : 'The chapter’s name is taken away');
        });
      });
    }, true);
  }

  /* ---- AN LLM SHEET OPEN WHEN THE APP WAS STOPPED (fix D): its draft (llm:chunk:<page>, the stretch, the pasted answer,
     the switches) brings the page back in the edit mode with the sheet open on the same stretch ---- */
  function llmBack() {
    fetch('/__drafts/' + encodeURIComponent('llm:chunk:' + PATH), {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { return r.ok ? r.json() : null; }).then(function (j) {
        var d = j && j.draft && j.draft.value;
        if (!d || typeof d.from !== 'number' || !(d.copied || (d.answer || '').trim())) return;
        var a = d.from, z = typeof d.to === 'number' ? d.to : a;
        var unitSel = function (i) { return VIDEO ? '#segs .seg[data-i="' + i + '"]' : 'main .sub[data-s="' + i + '"]'; };
        wait(function () { return $(unitSel(a)) && $(unitSel(z)); }, 150, 15000).then(function (ok) {
          if (!ok || (AM.llm && AM.llm.sheet && AM.llm.sheet.open)) return;
          if (!on) setOn(true, true);
          llmSheet({from: a, to: z, copied: !!d.copied});
          toast('Your changes not yet saved are back');
          AM.state.llmBack = {from: a, to: z};
        });
      }, function () {});
  }

  /* ---- ✎ WITHIN REACH (fix D): on a phone the top bar scrolls away with the page while the video plays (the player
     follows it); when the ✎ in the bar is out of sight a 48 px ✎ floats at the foot, at the right, until the bar is
     back or the edit mode is on ---- */
  var floatBtn = null, floatOut = false;
  function floatSync() { if (floatBtn) floatBtn.hidden = !floatOut || on; }
  function floatSwitch() {
    var sw = $('#am-edit');
    if (!sw || !window.IntersectionObserver || floatBtn) return;
    floatBtn = btn('✎', 'am-editfloat', function () { setOn(true); }, VIDEO ? 'Edit this video' : 'Edit this book');
    floatBtn.id = 'am-edit-float'; floatBtn.hidden = true;
    document.body.appendChild(floatBtn);
    new IntersectionObserver(function (es) {
      var e = es[es.length - 1];
      floatOut = !e.isIntersecting;
      floatSync();
    }, {threshold: 0.6}).observe(sw);
  }
  function start() {
    if (!K()) return;
    addSwitch();
    // the gear may come after this script: the ✎ is put beside it once it is there
    wait(function () { return $('header [data-parseh-gear]'); }, 200, 6000).then(function (g) {
      var b = $('#am-edit'); if (g && b && b.nextElementSibling !== g) g.parentNode.insertBefore(b, g);
    });
    initTap();
    if (BOOK) chapters();
    initDraft();
    cameBack();
    llmBack();
    floatSwitch();
    // THE "CHANGED ON <PARTNER>" NOTICE (lib/syncpage.js, fix D) reloads the page: what is typed goes first, the lease
    // is let go, and a page in the edit mode with nothing open comes back in it
    window.addEventListener('parseh:unit-reload', function () {
      if (cur && cur.sheet && cur.sheet.open) { kept = {at: cur.at.key, v: values(cur.box)}; draft.flush(); }
      if (on && !kept) try { sessionStorage.setItem(FLAG, JSON.stringify({said: 'Reloaded', at: null})); } catch (e) {}
      if (lease) { try { lease.release(); } catch (e) {} lease = null; }
    });
    // a reload, a kill, a resume: nothing to lose with the lease; let go when the page goes
    window.addEventListener('pagehide', function () { if (lease) try { lease.release(); } catch (e) {} });
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'hidden' && cur) draft.flush(); });
    AM.ready = true;
  }
  var ready = VIDEO ? function () { return K() && PE() && $('#segs .seg') && header(); }
                    : function () { return K() && typeof srcOf === 'function' && header(); };   // eslint-disable-line no-undef
  wait(ready, 100, 30000).then(function (ok) { if (ok) start(); });
})();

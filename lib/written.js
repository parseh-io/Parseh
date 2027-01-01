// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — THE WRITTEN DATABASE ON A PAGE (a0.8.7, lane written-use): the one renderer of its entries wherever a
   reader shows them -- a book's and a video's word panel, their Vocabulary list -- always under its own label and its
   credit, never among a dictionary's rows (an entry an AI model wrote is never shown as if a dictionary had it).

   The server's look-up answer carries, beside its `words` (which it does not change), `written_rows`: [{word, i,
   written: [{id, headword, kind, pos, meaning, when, labels, example, explained_in}]}] and `written_source`: {name,
   by, licence, home} (lib/lookupwritten.py, serve.py _lookup_answer).

     ParsehWritten.block(box, j, lang)  a panel's block of its own, after the dictionary's: every written entry of the
                                        chunk's words, its label, and the credit whole at its foot; nothing where none
                                        (lang: {code, dir}, the page's language, for the headwords and examples)
     ParsehWritten.attach(box, j, lang, o) the same, at the foot of a panel's dictionary box, once (the panel's order);
                                        where nothing is set up to look the word up (o.mt: the page's translator,
                                        o.name: the language's name), that said at the head of the answer, once
     ParsehWritten.line(entries)        one plain line of them, for a list ("to dare; to have the nerve")
     ParsehWritten.mark(src)            the short mark beside such a line, with the credit as its title

   Nothing is stored, nothing is sent. The meanings are English (explained_in): drawn lang="en" dir="ltr", the
   headword and the example in the page's language. */
(function () {
  'use strict';
  if (window.ParsehWritten) return;
  var NAME = 'Written entries (AI model)';
  // no opacity on any of its text: a small dimmed line in a reader's cloud fell under 4.5:1 (3.3:1 measured)
  var CSS = '.pw-written{margin:.35em 0 .2em;padding:.3em .55em;border-inline-start:3px dashed currentColor;' +
    'border-radius:2px}.pw-written .pw-head{font-size:.78em;letter-spacing:.02em;font-style:italic}' +
    '.pw-written .pw-e{margin:.15em 0}.pw-written .pw-hw{font-weight:600}.pw-written .pw-pos{font-style:italic;font-size:.85em}' +
    '.pw-written .pw-when,.pw-written .pw-ex{font-size:.88em}.pw-credit{font-size:.75em;font-style:italic;' +
    'margin:.6em 0 .2em}.pw-credit a{color:inherit!important;text-decoration:underline;position:relative}' +
    // the note stays one small line; a finger is given 48px of it (the panel's accent was 3.9:1 on it)
    'html:is([data-app],[data-mode=mobile]) .pw-credit a::after{content:"";position:absolute;inset:-18px -10px}.pw-mark{font-size:.75em;margin-inline-start:.4em;' +
    'border:1px dashed currentColor;border-radius:3px;padding:0 .3em;white-space:nowrap}' +
    // the readers draw a .dnone in --faint (2.3:1); this one is a thing to do, so it is read (tests: 4.5:1 and more)
    '#cloud .dict [data-set-up] .dnone{color:var(--dim)}' +
    // its link in the line's own ink: a reader gives a link no colour, and the browser's blue is not read on dark
    '.dict [data-set-up] a{color:inherit;text-decoration:underline}';
  function style() {
    if (document.getElementById('pw-written-css')) return;
    var s = document.createElement('style');
    s.id = 'pw-written-css'; s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function nameOf(src) { return (src && src.name) || NAME; }

  // `before`: the entry drawn just above.  A word may have a second entry (a head asked once more): it stands under the
  // word with its own meaning, and the word is not said again, nor its part of speech where it is the same
  function entryEl(e, lang, before) {
    var row = el('div', 'pw-e');
    row.setAttribute('data-written-id', e.id || '');
    var same = !!before && before.headword === e.headword;
    if (!same) {
      var hw = el('bdi', 'pw-hw', e.headword || '');
      hw.lang = (lang && lang.code) || ''; hw.dir = (lang && lang.dir) || 'auto';
      row.appendChild(hw);
    }
    if (e.pos && !(same && before.pos === e.pos)) row.appendChild(el('span', 'pw-pos', ' ' + e.pos));
    var m = el('span', 'pw-m', ' — ' + (e.meaning || ''));
    m.lang = e.explained_in || 'en'; m.dir = 'ltr';
    row.appendChild(m);
    var notes = (e.labels || []).concat(e.when ? [e.when] : []);
    if (notes.length) {
      var n = el('div', 'pw-when', notes.join(' · '));
      n.dir = 'auto';
      row.appendChild(n);
    }
    if (e.example && e.example.text) {
      var x = el('div', 'pw-ex');
      var t0 = el('bdi', null, e.example.text);
      t0.lang = (lang && lang.code) || ''; t0.dir = (lang && lang.dir) || 'auto';
      x.appendChild(t0);
      if (e.example.trans) {
        var t = el('span', null, ' — ' + e.example.trans);
        t.lang = 'en'; t.dir = 'ltr';
        x.appendChild(t);
      }
      if (e.example.ref) x.title = 'a sentence from ' + e.example.ref + ', with its translation by a person';
      row.appendChild(x);
    }
    return row;
  }

  function creditEl(src) {
    var p = el('p', 'pw-credit');
    p.setAttribute('data-written-credit', '');
    // a panel's one line (the coordinator's ruling of 12-26): who wrote and who checked, and Licences; the whole
    // statement stays where a person goes to read it (the Dictionary's section, the Licences page)
    p.appendChild(document.createTextNode(src.short ? src.short + (src.home ? ' · ' : '')
                                                    : (src.by || '') + (src.licence ? ' ' + src.licence + '.' : '') + ' '));
    if (src.home) {
      var a = el('a', null, 'Licences');
      a.href = src.home;
      p.appendChild(a);
    }
    return p;
  }

  function block(box, j, lang) {
    var rows = (j && j.written_rows) || [];
    var src = (j && j.written_source) || {};
    if (!box || !rows.some(function (r) { return (r.written || []).length; })) return null;
    style();
    var b = el('div', 'pw-written');
    b.setAttribute('data-written', '');
    b.appendChild(el('div', 'pw-head', nameOf(src) + ' — not a published dictionary'));
    rows.forEach(function (r) {
      (r.written || []).forEach(function (e, n, all) {
        var x = entryEl(e, lang, all[n - 1]);
        if (r.word && r.word !== e.headword) x.title = 'for ' + r.word;
        b.appendChild(x);
      });
    });
    b.appendChild(creditEl(src));
    box.appendChild(b);
    return b;
  }

  function line(entries) {
    // each meaning once: "must; must, to have to" of two entries is "must; to have to"
    var seen = {};
    return (entries || []).map(function (e) {
      var m = e.meaning || '', by = /[()]/.test(m) ? ';' : /[;,]/;
      var parts = m.split(by).map(function (x) { return x.trim(); }).filter(Boolean);
      var fresh = parts.filter(function (x) { var k = x.toLowerCase(); if (seen[k]) return false; seen[k] = 1; return true; });
      return fresh.length === parts.length ? m : fresh.join(', ');
    }).filter(Boolean).join('; ');
  }

  function mark(src) {
    style();
    var s = el('span', 'pw-mark', 'AI');
    s.title = nameOf(src) + (src && src.by ? ': ' + src.by : '');
    s.setAttribute('data-written-mark', '');
    return s;
  }

  /* THE PANEL (a0.8.7): one order wherever a reader shows a word's answer -- the dictionary's rows, the other
     lookup's block (lib/lookupboth.js), the dictionary's credit, then these entries under their own label and credit.
     attach() puts the block at the foot of the dictionary's box, once; nothing where the answer has none. */
  function attach(box, j, lang, o) {
    if (!box) return null;
    unset(box, j, lang, o);
    if (box.querySelector('[data-written]')) return null;
    return block(box, j, lang);
  }

  /* IS ANYTHING SET UP TO LOOK THE WORD UP (a0.8.7): these entries ship with Parseh (fa, ar, tr, hi, ja) and are no
     dictionary.  Where the answer says no dictionary and no corpus of translated sentences are here (serve.py
     _lookup_one: `available`, `corpus_available`) and the page has no translator (`o.mt`, the caller's, else the book
     reader's own MT.ready), the answer still says nothing is set up and where to set one up, as before these entries
     came, at the head of the answer and once; the block, where the word has one, under it.  The server's `help` (is
     there anything behind the switch) counts these entries, so the switch is there; it is not asked here. */
  function setUp(j, mt) { return !!(mt || (j && (j.available || j.corpus_available))); }
  function pageMT() { try { return typeof MT === 'object' && !!MT && !!MT.ready; } catch (_e) { return false; } }  /* global MT */
  /* where one is set up: the computer's page, or in the app this device's own (lib/appbridge.js strips a link to a page
     the app does not open) */
  function door() { return document.documentElement.getAttribute('data-app') ? '/m/settings/reading/' : '/settings/reading-help/'; }
  function hint(name) {
    style();
    // in a part of its own: the readers take a bare .dnone off the answer when "what Parseh chose" comes after it
    var w = el('div'), d = el('div', 'dnone', 'Nothing is set up to look ' + (name || 'these') +
               ' words up: a dictionary, a corpus of translated sentences or a model. ');
    w.setAttribute('data-set-up', '');
    var a = el('a', '', 'Set any of them up');
    a.href = door();
    d.appendChild(a);
    d.appendChild(document.createTextNode(' — it takes a couple of minutes.'));
    w.appendChild(d);
    return w;
  }
  function unset(box, j, lang, o) {
    if (!j || setUp(j, o && 'mt' in o ? o.mt : pageMT())) return;
    var whole = (box.closest && box.closest('.dict')) || box;
    if (whole.querySelector('[data-set-up]')) return;
    whole.insertBefore(hint((o && o.name) || (lang && lang.name) || ''), whole.firstChild);
  }

  style();   // the phone's Dictionary sheet draws the same line itself (lib/mobilereader.js, youtube/lib/player.js)
  window.ParsehWritten = {block: block, attach: attach, line: line, mark: mark,  NAME: NAME};

  /* A BOOK BUILT BEFORE THIS FILE (as lib/lookupboth.js and lib/dictlink.js do): a reader's page script
     (lib/tex2html.py dictFill) calls attach; a reader built earlier has no such call, and this file is loaded from
     Parseh at view time (lib/parseh.js), so it wraps that reader's own dictFill (the cloud's and the phone's sheet's
     drawing of an answer, which the server now fills with `written_rows`): what it draws, then the block, before
     the caller fits the cloud.  A reader built since does it itself and is not touched. */
  /* global dictFill, LANG */
  function oldReader() {
    try { return typeof dictFill === 'function' && !/ParsehWritten/.test(String(dictFill)); } catch (_e) { return false; }
  }
  function wrapOld() {
    if (!oldReader()) return;
    var drawn = dictFill;
    window.dictFill = function (box, j) {
      var r = drawn.apply(this, arguments);
      try {
        var lang = typeof LANG === 'object' && LANG ? {code: LANG.code, dir: LANG.dir, name: LANG.name} : null;
        if (box && j) attach(box.querySelector('.ddict') || box, j, lang);
        // its own "nothing here has anything to say about this chunk", drawn before these were: not beside them
        if (box && box.querySelector('[data-set-up],[data-written]'))
          [].slice.call(box.children).forEach(function (x) {
            if (x.className === 'dnone' && /^nothing here has anything to say/.test(x.textContent)) x.remove();
          });
      } catch (_e) { /* the reader's own answer stands */ }
      return r;
    };
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wrapOld);
  else wrapOld();
})();

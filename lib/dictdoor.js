// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DICTIONARY DOOR, the page's side (a0.8.7; lib/dictdoor.py draws the shells, docs/dictionary.md the contract).

   Three pages, one script: the door (the languages and their dictionaries), a language's search, an entry.  An
   entry has three buttons, each its own fact: Translate (the page's seam, lib/mt.js; on a device with no translator
   for the pair, a paired computer's through the jobs), Gloss with Parseh (on a computer; sent from a device once the
   gloss job exists) and, once it is glossed, Have an AI assistant review the glosses… (lib/glossreview.js).  Whatever they make is kept by
   the server, by a hash of the sentence, and drawn at once on the next visit. */
(function () {
  'use strict';
  var root = document.getElementById('dd-root');
  if (!root) return;
  var API = '/dictionary/api/';
  var page = root.getAttribute('data-dd-page');
  var code = root.getAttribute('data-code') || '';
  var dir = root.getAttribute('data-dir') || 'ltr';
  var LANGS = null;
  // the lang and dir of an entry's senses: the language they are written in (the server's explained_in), English for
  // a bilingual dictionary's, so that a Persian page's "hand" reads left to right; its examples keep the word's own
  function writtenIn(x) {
    return langDir((x && x.explained_in) || code);
  }
  function langDir(l) {
    var L = (LANGS || []).filter(function (y) { return y.code === l; })[0];
    return ' lang="' + l + '" dir="' + (l === code ? dir : (L && L.dir) || 'ltr') + '"';
  }

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  // a gloss's vocabulary line is written in the books' macros (\dw{word}{rom} meaning; \vb...): drawn as the reader
  // draws it (lib/vocline.js), by the language's registry record; a line it cannot read is shown as its plain words
  var LANG = null;
  try { LANG = JSON.parse(root.getAttribute('data-lang') || 'null'); } catch (_) { LANG = null; }
  function vocHtml(line) {
    var V = window.ParsehVocline;
    if (V && LANG) {
      try { return V.isMacro(line) ? V.render(line, LANG) : esc(line); }
      catch (_) { try { return esc(V.flatten(line, LANG)); } catch (__) { /* below */ } }
    }
    return esc(line);
  }
  function size(n) {
    if (!n) return '';
    if (window.ParsehSize) return window.ParsehSize(n);
    return n < 1e6 ? Math.max(1, Math.round(n / 1e3)) + ' KB' : n < 1e9 ? Math.round(n / 1e6) + ' MB' : (n / 1e9).toFixed(1) + ' GB';
  }
  function answer(r) {
    return r.text().then(function (t) {
      var j;
      try { j = JSON.parse(t); } catch (e) { j = {ok: r.ok, error: t.slice(0, 200)}; }
      if (!r.ok || j.ok === false) throw Object.assign(new Error(j.error || ('the answer was ' + r.status)), {status: r.status});
      return j;
    });
  }
  // A JOB IS FOLLOWED TO ITS END, as the Words door follows a download (lib/words.js): an answer that does not come -- the
  // network gone for a moment, a server error -- is asked for again after RETRY, for as long as `at` is on the page; one
  // that refuses (no such entry, no such job) is the end, and is said
  var RETRY = 4000;
  function lost(e, at) { return at.isConnected && (!e.status || e.status >= 500); }
  function getJ(what, q) {
    var u = API + what + '?' + Object.keys(q || {}).map(function (k) {
      return encodeURIComponent(k) + '=' + encodeURIComponent(q[k]);
    }).join('&');
    return fetch(u, {credentials: 'same-origin'}).then(answer);
  }
  function postJ(what, body) {
    return fetch(API + what, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                              body: JSON.stringify(body || {})}).then(answer);
  }
  // WHAT THE ADDRESS CARRIES BEYOND THE WORD, kept on every link of the door: shown in a sheet of the app
  // (frame=sheet) and the text's variety (variety=<key>, its own sections first among those that answer)
  var KEEP = (function () {
    var P = new URLSearchParams(location.search), k = [];
    if (P.get('frame') === 'sheet') k.push(['frame', 'sheet']);
    if (/^[a-z]{2,12}$/.test(P.get('variety') || '')) k.push(['variety', P.get('variety')]);
    return k;
  })();
  var FRAME = KEEP.map(function (x) { return x[0] + '=' + encodeURIComponent(x[1]); }).join('&');
  function searchUrl(c, q) { return '/dictionary/' + c + '/?q=' + encodeURIComponent(q) + (FRAME ? '&' + FRAME : ''); }
  function entryUrl(c, id) {
    var u = '/dictionary/' + c + '/e/' + encodeURIComponent(id) + BACK;
    return FRAME ? u + (BACK ? '&' : '?') + FRAME : u;
  }
  if (FRAME) document.addEventListener('DOMContentLoaded', function () {
    // the search box and the door's own links up keep the sheet's word too
    document.querySelectorAll('form.dd-search').forEach(function (f) {
      KEEP.forEach(function (x) {
        var i = document.createElement('input'); i.type = 'hidden'; i.name = x[0]; i.value = x[1]; f.appendChild(i);
      });
    });
    document.querySelectorAll('a.dd-up').forEach(function (a) { a.href += (a.href.indexOf('?') < 0 ? '?' : '&') + FRAME; });
  });
  // A SEARCH WITH A SENTENCE (docs/dictionary.md "A word with its sentence"): its entry pages keep the way back to it
  var BACK = '';
  function backTo() {
    var b = new URLSearchParams(location.search).get('back') || '';
    return /^\/dictionary\/[a-z]{2,3}(-[a-z]+)?\/\?/.test(b) ? b : '';      // this door's own search, nothing else
  }
  var KIND = {idiom: 'idiom', proverb: 'proverb', 'compound-verb': 'compound verb', phrase: 'phrase', word: ''};
  /* A HEADWORD'S WIKI MARKUP LEFT IN A TEXT (zh 书: "__NOTITLECONVERT__ 關於…"): not drawn.  For the eye alone: the
     stored text, which Translate, the gloss and their hashes read, is as the dictionary has it. */
  function plain(t) { return String(t == null ? '' : t).replace(/(^|\s)__[A-Z]{3,}__\s*/g, '$1'); }
  // Settings -> Reading help, on this language's card (#lang-fa) or this pair's glossing card (#glossing-fa-en)
  function helpUrl(at) { return (DEVICE ? '/m/settings/reading/' : '/settings/reading-help/') + (at ? '#' + at : ''); }
  // a dictionary that is not here: what it is or its size, leading to its language's card, where it is got
  function getLink(c, s, what) {
    return '<a data-dd-get-src="' + esc(s.id) + '" href="' + helpUrl('lang-' + c) + '">' + (s.bilingual ? what : size(s.download) + ' to download') + '</a>';
  }
  function langName(c) {
    var L = (LANGS || []).filter(function (x) { return x.code === c; })[0];
    return L ? L.name : c;
  }
  function srcLine(s) {
    var bits = [esc(s.name)];
    if (s.licence) bits.push('<span class="dd-lic">' + esc(s.licence) + '</span>');
    if (s.by) bits.push('<span class="dd-by">' + esc(s.by) + '</span>');     // the credit whole, as its licence asks
    return bits.join(' · ');
  }
  // under a dictionary's own block: its credit in its own wording, whole (zh.moe's licence asks for the Ministry's)
  function byLine(g) { return g.by ? '<p class="dd-src-line dd-by" data-dd-by>' + esc(g.by) + '</p>' : ''; }

  /* ---------------------------------------------------------------- the door */
  function drawDoor() {
    getJ('langs').then(function (j) {
      LANGS = j.langs;
      DEVICE = !!j.device;
      var h = '';
      j.langs.forEach(function (L) {
        var srcs = L.sources.map(function (s) {
          var state = s.installed
            ? '<span class="dd-size">' + (s.entries ? s.entries.toLocaleString('en') + ' entries · ' : '') + size(s.size) + '</span>'
            : '<span class="dd-size">not here · ' + getLink(L.code, s, 'it is the ' + esc(L.name) + ' dictionary of Reading help') + '</span>';
          return '<p class="dd-src">' + srcLine(s) + ' — ' + state + (s.older ? ' <a class="dd-older" href="' + helpUrl('lang-' + L.code) + '">built by an older Parseh: update it…</a>' : '') + '</p>';
        }).join('') + (L.online || []).map(function (o) {
          // an online dictionary is another dictionary of the language, never a fallback (the owner, 2026-12-25)
          return '<p class="dd-src" data-dd-online-src="' + esc(o.key) + '">' + esc(o.name) + ' (online) · <span class="dd-by">' + esc(o.by) +
            '</span> — <span class="dd-size">asked only when you press its button</span></p>';
        }).join('');
        var get = L.installed ? '' :
          '<p class="dd-row"><a class="dd-btn dd-primary" href="' + helpUrl('lang-' + L.code) +
          '">Get a dictionary in ' + esc(L.name) + '…</a></p>';
        var form = L.installed || (L.online || []).length ?
          '<form class="dd-search" action="/dictionary/' + L.code + '/" method="get" role="search">' +
          '<input type="search" name="q" lang="' + L.code + '" dir="' + L.dir + '" placeholder="A word in ' + esc(L.name) +
          '" aria-label="A word in ' + esc(L.name) + '"><button type="submit">Find</button></form>' : '';
        h += '<section class="dd-card dd-lang' + (L.installed ? '' : ' dd-none') + '" data-dd-lang="' + L.code + '">' +
          '<h2><a href="/dictionary/' + L.code + '/" class="dd-native" lang="' + L.code + '" dir="' + L.dir + '">' + esc(L.native) +
          '</a><span class="dd-en">' + esc(L.name) + '</span></h2>' + srcs + get + form + '</section>';
      });
      root.innerHTML = h + '<p class="dd-src-line dd-switch"><label><input type="checkbox" data-dd-online-switch> ' +
        'Look words up in online dictionaries</label> <span class="dd-dim">— an online dictionary is asked only when you ' +
        'press its button, one word at a time; off, nothing leaves this install.</span></p>';
      getJ('online', {}).then(function (o) {
        var c = root.querySelector('[data-dd-online-switch]');
        c.checked = !!o.on;
        c.addEventListener('change', function () { postJ('online-switch', {on: c.checked}).then(drawDoor, drawDoor); });
      });
    }).catch(function (e) { root.innerHTML = '<p class="dd-warn">' + esc(e.message) + '</p>'; });
  }

  /* ---------------------------------------------------------------- a search */
  function drawSearch() {
    var P = new URLSearchParams(location.search);
    var q = P.get('q') || '', sIn = P.get('s'), atIn = P.get('at'), piecesIn = P.get('pieces');
    var box = document.getElementById('dd-q');
    if (box && !q) { box.focus(); }
    if (!q) {
      getJ('search', {lang: code, q: ''}).then(function (j) { root.innerHTML = sourcesBlock(j.sources, true); });
      return;
    }
    root.innerHTML = '<p class="dd-dim">Looking for ' + esc(q) + '…</p>';
    var ask = {lang: code, q: q};
    KEEP.forEach(function (x) { if (x[0] === 'variety') ask.variety = x[1]; });
    if (sIn) { ask.s = sIn; if (piecesIn) ask.pieces = piecesIn; else ask.at = atIn || ''; }
    // the online dictionaries' rows with the search (this install's own answer; no site is asked): the top line names
    // them with the others, and nothing moves when their blocks are drawn
    Promise.all([getJ('search', ask), getJ('online', {lang: code, q: q}).catch(function () { return null; })]).then(function (got) {
      var j = got[0], online = got[1] && got[1].on ? got[1].rows : [];
      if (!TO) TO = localStorage.getItem(toKey()) || j.to || '';     // the reader's language, before the cards are drawn
      var h = '';
      if (j.sentence) {
        BACK = '?back=' + encodeURIComponent(location.pathname + location.search);
        h += sentenceBlock(q, j.sentence);
      } else if (sIn) {
        history.replaceState(null, '', searchUrl(code, q));        // a sentence without the word: dropped, said nowhere
      }
      if (j.notice) h += '<p class="dd-why" data-dd-notice="' + esc(j.notice.what) + '">' + esc(j.notice.why) +
        (DEVICE ? ' It is turned on in Settings → Linguistic analysis, on a computer.'
                : ' <a href="/settings/analysis/">Linguistic analysis…</a>') + '</p>';
      var groups = j.groups || [];
      var hit = groups.filter(function (g) { return g.entries.length || g.units.length || g.starting.length; });
      // EVERY DICTIONARY IN ITS OWN RIGHT: a block for each, in the registry's order, under its own name, foldable;
      // with more than one, a line at the top names them all and what each found
      if (groups.length > 1 || (groups.length && online.length)) {
        h += '<p class="dd-src-line dd-jump">In ' + groups.length + (groups.length > 1 ? ' dictionaries: ' : ' dictionary: ') + groups.map(function (g) {
          return '<a href="#dd-g-' + esc(g.source) + '">' + esc(g.name) + '</a> <span class="dd-dim">(' +
            (g.entries.length ? g.entries.length + (g.entries.length > 1 ? ' entries' : ' entry') : 'no entry') + ')</span>';
        }).join(' · ') + (online.length ? '; online, asked when you press: ' + online.map(function (r) {
          return '<a href="#dd-o-' + esc(r.key) + '">' + esc(r.name) + '</a>';
        }).join(' · ') : '') + '</p>';
      }
      var none = !(j.sources || []).some(function (s) { return s.installed; });
      if (none) h += sourcesBlock(j.sources, false);      // nothing installed: said once, with the way to get one
      else if (!j.entries.length) {
        h += '<div class="dd-why"><p><b>' + esc(q) + '</b> is not found as written' +
          (j.tried.length > 1 ? ', nor by ' + j.tried.slice(1).map(function (t) {
            return {variant: 'another spelling of its letters', forms: 'another dictionary’s forms', analyzer: 'the analyzer', bilingual: 'the dictionary’s look-up', endings: 'taking its endings off'}[t] || t;
          }).join(', ') : '') + (groups.length > 1 ? ', in any of them' : '') + '.</p>';
        (j.nowhere || []).forEach(function (n) {
          h += '<p>' + esc(q) + ' is a form of <b lang="' + code + '">' + esc(n.lemma) + '</b>, which ' +
            esc(sourceName(j.sources, n.source)) + ' has no entry for.</p>';
        });
        (j.missing || []).forEach(function (m) {
          var link = m.what === 'bilingual' ? ' <a href="' + helpUrl('lang-' + code) + '">Reading help…</a>'
            : m.what === 'analyzer' && !DEVICE ? ' <a href="/settings/analysis/">Linguistic analysis…</a>'
            : m.what === 'dictionary' ? ' <a href="' + helpUrl('lang-' + code) + '">Get one…</a>' : '';
          h += '<p>' + esc(m.why) + link + '</p>';
        });
        h += '</div>';
      }
      groups.forEach(function (g) {
        var found = g.entries.length || g.units.length || g.starting.length;
        if (!found && !hit.length) return;          // nothing anywhere: said once above
        h += '<details class="dd-dict" id="dd-g-' + esc(g.source) + '" data-dd-dict="' + esc(g.source) + '"' + (found ? ' open' : '') + '>' +
          '<summary><span class="dd-dict-name">' + esc(g.name) + '</span>' + (g.licence ? '<span class="dd-dim"> · ' + esc(g.licence) + '</span>' : '') +
          '<span class="dd-dim"> · ' + (g.entries.length ? g.entries.length + (g.entries.length > 1 ? ' entries' : ' entry') : 'no entry for ' + esc(q)) + '</span></summary>' + byLine(g);
        if (g.entries.length) {
          h += '<ul class="dd-hits">' + g.entries.map(function (e) {
            var via = '';
            if (e.via === 'form') via = esc(q) + ' is a form of ' + esc(e.of) + (e.tags && e.tags.length ? ' (' + esc(e.tags.join(', ')) + ')' : '');
            else if (e.via === 'redirect') via = esc(q) + ' leads to ' + esc(e.of);
            else if (e.via === 'lemma') via = esc(e.how);
            return '<li><a class="dd-head" lang="' + code + '" dir="' + dir + '" href="' + entryUrl(code, e.id) + '">' + esc(e.headword) +
              '</a><span class="dd-meta">' + esc([e.pron === e.headword ? '' : e.pron, e.pos, KIND[e.kind] || ''].filter(Boolean).join(' · ')) + '</span>' +
              (e.in_sentence ? '<span class="dd-in-sent" data-dd-in-sentence>the reading in your sentence</span>' : '') +
              (via ? '<span class="dd-via">' + via + '</span>' : '') +
              '<span class="dd-first"' + writtenIn(e) + '>' + esc(plain(e.first)) + '</span>' + card(e.id, e.senses, e.first_langs) + '</li>';
          }).join('') + '</ul>';
        } else if (found) {
          h += '<p class="dd-dim dd-small">No entry for ' + esc(q) + ' in ' + esc(g.name) + ' as written' +
            (g.tried.length > 1 ? ' nor by form' : '') + '.</p>';
        }
        if (g.units.length) {
          h += '<h3 class="dd-h3">Longer entries with ' + esc(g.entries.length && g.entries[0].via ? g.entries[0].headword : q) +
            ' <span class="dd-dim">in ' + esc(g.name) + '</span></h3>' + chips(g.units);
          if (g.units_more) h += '<p class="dd-dim dd-small">and ' + g.units_more + ' more</p>';
        }
        if (g.starting.length) h += '<h3 class="dd-h3">Words that begin with ' + esc(q) + ' <span class="dd-dim">in ' + esc(g.name) + '</span></h3>' + chips(g.starting);
        h += '</details>';
      });
      h += '<div id="dd-online" data-dd-online-for="' + esc(q) + '"></div>';
      if (!none) h += sourcesBlock(j.sources, false);
      root.innerHTML = h;
      wireCards(root);
      // BOTH LOOKUPS AT HAND (a0.8.7, lib/lookupboth.js): the other lookup's entries, beside or on demand
      if (window.ParsehLookupBoth) {
        var lb = document.createElement('div');
        lb.setAttribute('data-dd-lookups', '');
        root.insertBefore(lb, document.getElementById('dd-online'));
        ParsehLookupBoth.add(lb, j, {ask: function (x) { return getJ('search', Object.assign({}, ask, x)); },
          entry: function (e, g) {
            return '<div class="lkb-row"><div><a class="dd-head" lang="' + code + '" dir="' + dir + '" href="' + entryUrl(code, e.id) + '">' +
              esc(e.headword) + '</a> <span class="dd-meta">' + esc([e.pos, g.name].filter(Boolean).join(' · ')) + '</span></div>' +
              (e.via === 'form' && e.of ? '<div class="dd-via">' + esc(q) + ' is a form of ' + esc(e.of) + '</div>' : '') +
              (e.first ? '<div class="dd-first"' + writtenIn(e) + '>' + esc(plain(e.first)) + '</div>' : '') + '</div>'; }});
      }
      drawOnline(q, got[1]);
    }).catch(function (e) { root.innerHTML = '<p class="dd-warn">' + esc(e.message) + '</p>'; });
  }

  /* ---------------------------------------------------------------- the word's sentence
     Shown under the box, the word marked, with a control of its own that drops it; what it was read as, or in one
     quiet line why it was not used.  It is never sent to an online dictionary (those are opened with the word); a
     device with no analyzer asks the person's own paired computer to read it, and the line names that computer. */
  function sentenceBlock(q, S) {
    // the word, or a compound's pieces the page resolved (pieces, in code points as Python counts them)
    var t = Array.from(S.text), marks = S.pieces || [[S.at, S.len]], at = 0, txt = '';
    marks.forEach(function (m) {
      txt += esc(t.slice(at, m[0]).join('')) + '<mark>' + esc(t.slice(m[0], m[0] + m[1]).join('')) + '</mark>';
      at = m[0] + m[1];
    });
    txt += esc(t.slice(at).join(''));
    var h = '<div class="dd-sent" data-dd-sentence><p class="dd-sent-text" lang="' + code + '" dir="' + dir + '">' + txt + '</p>' +
      '<p class="dd-sent-row"><span class="dd-dim dd-small" data-dd-sentence-said>';
    if (S.used) {
      var pos = S.upos && UPOS_WORD[S.upos] ? ', ' + UPOS_WORD[S.upos] : '';
      // the ANALYZER's reading, said as its own (a real one can be wrong: UDPipe read "tu parti" as parte, a verb)
      h += (S.by ? 'The analyzer on ' + esc(S.by) : 'The analyzer') + ' reads it in your sentence as <b lang="' + code + '" dir="' + dir + '">' + esc(S.lemma) + '</b>' + esc(pos) +
        (S.marked === 0 ? ': no entry here has that reading, so the entries stand as for the word alone.'
                        : ': its entries come first, marked.');
    } else {
      h += esc(S.why) + (S.what === 'pair' ? ' <a href="/m/settings/devices/">Pair a computer…</a>' : S.what === 'analyzer' || S.what === 'lacks' ? (DEVICE ? ' An analyzer is fetched on a computer, in Settings → Linguistic analysis.'
                                                      : ' <a href="/settings/analysis/">Linguistic analysis…</a>') : '');
    }
    h += '</span> <a class="dd-btn dd-small" data-dd-drop-sentence href="' + esc(searchUrl(code, q)) + '">Without the sentence</a></p></div>';
    return h;
  }
  var UPOS_WORD = {NOUN: 'a noun', PROPN: 'a name', VERB: 'a verb', AUX: 'a verb', ADJ: 'an adjective', ADV: 'an adverb',
                   PRON: 'a pronoun', ADP: 'a preposition', NUM: 'a number', DET: 'a determiner', CCONJ: 'a conjunction',
                   SCONJ: 'a conjunction', INTJ: 'an interjection', PART: 'a particle'};

  /* ---------------------------------------------------------------- online dictionaries (lib/onlinedict.py)
     Another dictionary beside the installed ones, never a fallback: a block of its own, offered for every word,
     asked only on a press (one request for that word), its answer kept on this install and shown with its source,
     its link and the day; "Fetch again" asks once more.  Offline the press says so at once, in words. */
  var ONLINE = {}, LINK_XPI = null;

  /* ---- a dictionary read in the person's own browser (kind "capture": Dehkhoda), docs/dictionary.md "Dehkhoda:
     the seam".  The app's own view first, then the Parseh link extension (Firefox, on this computer's address),
     else a plain link to the word's page with one line: the door never asks that site itself. */
  var EXT = {hello: null, fns: []};
  function toExt(m) { m.to = 'parseh-link'; window.postMessage(m, location.origin); }
  window.addEventListener('message', function (e) {
    if (e.source !== window || e.origin !== location.origin) return;
    var d = e.data;
    if (!d || typeof d !== 'object' || d.from !== 'parseh-link') return;
    if (d.kind === 'hello') {
      if (d.v !== 1) return;
      EXT.hello = {version: String(d.version || ''), access: d.access !== false, dict: d.dict || null};
      document.querySelectorAll('[data-dd-online][data-dd-capture]').forEach(function (el) { el.dispatchEvent(new Event('dd-redraw')); });
      return;
    }
    EXT.fns.forEach(function (f) { try { f(d); } catch (x) {} });
  });
  var LOCAL = ['localhost', '127.0.0.1', '[::1]'].indexOf(location.hostname) >= 0;    // the extension answers here only
  if (LOCAL) toExt({kind: 'ask'});
  // the app's object through the bridge (lib/appbridge.js ParsehBridge.app: this window's, else a same-origin
  // parent's, the door shown in a sheet of the app)
  function theApp() { return (window.ParsehBridge && window.ParsehBridge.app && window.ParsehBridge.app()) || window.ParsehApp || null; }
  function appReader() { var A = theApp(); return !!(A && A.onlineDictionary && typeof A.onlineDictionary.lookUp === 'function'); }
  function inApp() { return document.documentElement.hasAttribute('data-app') || !!theApp(); }
  // THE BRIDGE MAY COME AFTER THE ROWS (lib/parseh.js adds lib/appbridge.js to the page, and nothing waits for it): in a
  // sheet's frame the app is reached through it alone, so a row drawn before it said a newer app was needed, for good.
  // It says when it is there (parseh:bridge); each row that would now be drawn otherwise is drawn again
  function decided(key) { return captureWay(key) + (inApp() ? ' in the app' : ''); }
  document.addEventListener('parseh:bridge', function () {
    document.querySelectorAll('[data-dd-online][data-dd-capture]').forEach(function (el) {
      if (el.__decided && el.__decided !== decided(el.getAttribute('data-dd-online'))) el.dispatchEvent(new Event('dd-redraw'));
    });
  });
  // 'app' | 'ext' | 'old' (an extension too old, or its access to the site taken away) | 'none'
  function captureWay(key) {
    if (appReader()) return 'app';
    var h = EXT.hello;
    if (!h) return 'none';
    var dd = h.dict;
    if (!dd || dd.v !== 1 || (dd.sites || []).indexOf(key) < 0) return 'old';
    return dd.access === false || h.access === false ? 'noaccess' : 'ext';
  }
  function captureNeed(r, q, way) {
    var page = r.page.replace('{word}', encodeURIComponent(q));
    var open = '<a class="dd-btn" data-dd-open href="' + esc(page) + '" target="_blank" rel="noopener noreferrer">Open ' + esc(q) + ' in ' + esc(r.name) + '</a>';
    var why = way === 'noaccess'
      // true whether the site was never granted (an update from 0.8.3) or taken away: says where it is allowed
      ? 'Firefox does not let the Parseh link extension read ' + esc(r.name) + ': allow it on Firefox’s Add-ons page ' +
        '(about:addons) → Parseh link → Permissions.'
      : inApp() ? 'Reading this entry into Parseh needs a newer Parseh app: this one can only open the page.'
      : way === 'none' ? noExtension()
      : 'Reading this entry into Parseh needs the Parseh link extension in Firefox: <a data-dd-guide href="' + EXT_GUIDE + '">how to add it</a>.';
    var upd = way === 'old' && LINK_XPI && newer(LINK_XPI.version, (EXT.hello || {}).version) ? ' <a href="' + esc(LINK_XPI.url) + '">Update the extension</a> (' + esc(LINK_XPI.version) + ').'
      : way === 'old' ? ' The extension in this Firefox is older than that: a newer one is needed.' : '';
    return '<p class="dd-row">' + open + '</p><p class="dd-dim" data-dd-need>' + why + upd + '</p>';
  }
  // NO EXTENSION ANSWERED: in Firefox on this computer, with the signed file in this Parseh, the block offers the
  // install itself, as the player's ⚙ row does (youtube/lib/ytlink.js offer(): the same browser and address test);
  // in another browser it says the extension is for Firefox, with no install
  var EXT_GUIDE = '/guide/site/videos/firefox-link.html#dehkhoda-pages-for-the-dictionary-door';
  function firefox() { var ua = navigator.userAgent || ''; return /\bFirefox\//.test(ua) && !/Android|Mobile/.test(ua); }
  function noExtension() {
    var guide = '<a data-dd-guide href="' + EXT_GUIDE + '">how it works</a>';
    if (!firefox()) return 'Reading this entry into Parseh needs the Parseh link extension, which is for Firefox on this computer (' + guide + ').';
    if (LINK_XPI && LINK_XPI.url && LOCAL)
      return 'Reading this entry into Parseh needs the Parseh link extension. <a class="dd-btn dd-small" data-dd-install href="' +
        esc(LINK_XPI.url) + '">Install the Parseh link extension' + (LINK_XPI.version ? ' (' + esc(LINK_XPI.version) + ')' : '') +
        '</a>, then reload this page (' + guide + ').';
    return 'Reading this entry into Parseh needs the Parseh link extension in Firefox: <a data-dd-guide href="' + EXT_GUIDE + '">how to add it</a>.';
  }
  function newer(a, b) {                                // is version a newer than b ("0.9.0" > "0.8.3")
    var x = String(a || '').split('.'), y = String(b || '').split('.');
    for (var i = 0; i < Math.max(x.length, y.length); i++) {
      var m = parseInt(x[i] || '0', 10) || 0, n = parseInt(y[i] || '0', 10) || 0;
      if (m !== n) return m > n;
    }
    return false;
  }
  var TOKEN = 0;
  function captureAsk(el, r, q) {
    var body = el.querySelector('[data-dd-online-body]');
    var way = captureWay(r.key);
    function post(c) {
      return postJ('captured', {lang: code, key: r.key, capture: c, by: way}).then(function (d) {
        r.kept = d;                              // what a redraw draws
        body.innerHTML = onlineBody(r, d, q);
      });
    }
    function line(t) { body.innerHTML = '<p class="dd-dim" data-dd-asking>' + t + '</p>'; }
    if (way === 'app') {
      line('Opening ' + esc(q) + ' in ' + esc(r.name) + '…');
      Promise.resolve(theApp().onlineDictionary.lookUp(r.key, q)).then(function (c) {
        c = c || {};
        if (c.state === 'entry' || c.state === 'absent') return post(c);
        body.innerHTML = (c.state === 'closed' ? '<p class="dd-dim">The ' + esc(r.name) + ' page was closed before its entry was read.</p>'
          : '<p class="dd-warn">Parseh could not read the ' + esc(r.name) + ' page.</p>') + onlineBody(r, null, q);
      }).catch(function (e) { body.innerHTML = '<p class="dd-warn">' + esc(String(e.message || e)) + '</p>' + onlineBody(r, null, q); });
      return;
    }
    // the extension: sent inside the press itself (it refuses a lookup without the page's user activation)
    var id = 'dd.' + (++TOKEN) + '.' + Date.now();
    var done = false;
    function on(d) {
      if (done || d.id !== id) return;
      if (d.kind === 'dict-opened' || d.kind === 'dict-waiting') {
        line(esc(r.name) + ' is open in another tab: its entry is read into Parseh as soon as it is there. ' +
             (d.kind === 'dict-waiting' ? '<b>Finish the check in the ' + esc(r.name) + ' tab.</b>'
                                        : 'The site may ask you to confirm you are a person; do that in the tab.'));
        return;
      }
      done = true;
      EXT.fns.splice(EXT.fns.indexOf(on), 1);
      if (d.kind === 'dict-result') { post(d.capture || {}).catch(function (e) { body.innerHTML = '<p class="dd-warn">' + esc(String(e.message || e)) + '</p>'; }); return; }
      if (d.kind === 'dict-lost' && d.why === 'replaced') return;
      if (d.kind === 'dict-lost') {                // 'closed', or 'reset' (the extension restarted): the button again
        body.innerHTML = '<p class="dd-dim">' + (d.why === 'reset' ? 'The Parseh link extension restarted before the entry was read.'
          : 'The ' + esc(r.name) + ' tab was closed before its entry was read.') + '</p>' + onlineBody(r, null, q);
        return;
      }
      if (d.kind === 'dict-refused' && d.why === 'open') {
        body.innerHTML = '<p class="dd-warn">Firefox would not open the ' + esc(r.name) + ' tab.</p>' + onlineBody(r, null, q);
        return;
      }
      if (d.kind === 'dict-refused') body.innerHTML = captureNeed(r, q, d.why === 'access' ? 'noaccess' : 'none');
    }
    EXT.fns.push(on);
    toExt({kind: 'lookup', site: r.key, word: q, id: id});
    line('Opening ' + esc(q) + ' in ' + esc(r.name) + '…');
  }

  // on a search, and on an entry's page for its headword (the owner, 2026-12-25: "give the option also when the
  // wikitionary entry is present and the same always"); `but` is the online entry the page itself shows
  function drawOnline(q, got, but) {
    var box = document.getElementById('dd-online');
    if (!box) return;
    // a kept online entry (Dehkhoda's) is a card like any: wired whenever the block draws one
    if (window.MutationObserver) new MutationObserver(function () { wireCards(box); }).observe(box, {childList: true, subtree: true});
    (got ? Promise.resolve(got) : getJ('online', {lang: code, q: q})).then(function (j) {
      if (!j.on) { box.innerHTML = ''; return; }          // switched off: nothing shown, nothing asked
      LINK_XPI = j.link_xpi || null;
      box.innerHTML = j.rows.filter(function (r) { return r.key !== but; }).map(function (r) {
        ONLINE[r.key] = r;
        return '<details class="dd-dict dd-online" open id="dd-o-' + esc(r.key) + '" data-dd-online="' + esc(r.key) + '"' + (r.kind === 'capture' ? ' data-dd-capture' : '') +
          '><summary><span class="dd-dict-name">' +
          esc(r.name) + ' (online)</span><span class="dd-dim"> · ' + esc(r.by) + '</span></summary><div data-dd-online-body>' +
          onlineBody(r, r.kept, q) + '</div></details>';
      }).join('');
      box.querySelectorAll('[data-dd-online]').forEach(wireOnline);
    }).catch(function () { box.innerHTML = ''; });
  }
  function onlineAsk(r, q, path) {
    return '<button type="button" class="dd-btn" data-dd-ask="' + esc(path || '') + '">' +
      (path ? 'Open in ' + esc(r.name) : 'Look up ' + esc(q) + ' in ' + esc(r.name)) + '</button>';
  }
  // AN EXTENSION OLDER THAN THE ONE THIS PARSEH SHIPS (the extension lane, 12-26): wherever it can read, a quiet
  // line offers the update; where it cannot read dictionaries at all, captureNeed says it as the needed step
  function extUpdate(way) {
    var h = EXT.hello;
    if (!h || !LINK_XPI || !LINK_XPI.url || (way !== 'ext' && way !== 'noaccess') || !newer(LINK_XPI.version, h.version)) return '';
    return '<p class="dd-dim dd-small" data-dd-ext-update>A newer Parseh link extension comes with this Parseh: <a href="' +
      esc(LINK_XPI.url) + '">Update the extension</a> (' + esc(LINK_XPI.version) + ').</p>';
  }
  function onlineBody(r, d, q) {
    return onlineBody0(r, d, q) + (r.kind === 'capture' ? extUpdate(captureWay(r.key)) : '');
  }
  function onlineBody0(r, d, q) {
    var cap = r.kind === 'capture';
    if (!d && cap) {
      var way = captureWay(r.key);
      if (way !== 'app' && way !== 'ext') return captureNeed(r, q, way);
    }
    if (!d) return '<p class="dd-row">' + onlineAsk(r, q) + '</p>';
    var link = d.link ? ' <a href="' + esc(d.link) + '" target="_blank" rel="noopener noreferrer">the page on its site</a>' : '';
    var again = ' <button type="button" class="dd-btn dd-small" data-dd-again>' + (cap ? 'Read again' : 'Fetch again') + '</button>';
    if (cap && captureWay(r.key) !== 'app' && captureWay(r.key) !== 'ext') again = '';
    var when = d.day ? '<span class="dd-dim"> · ' + (d.via ? 'read in ' + esc(d.via) + ' ' : 'asked ') + esc(d.day) + '</span>' : '';
    if (d.state === 'entry' && d.truncated) {
      when += '<span class="dd-dim" data-dd-truncated> · Parseh read the first ' + d.truncated.kept + ' of ' + d.truncated.of +
        ' entries; <a href="' + esc(d.link) + '" target="_blank" rel="noopener noreferrer">open the page</a> for the rest</span>';
    }
    if (d.state === 'entry' && (d.more || d.others)) {
      when += '<span class="dd-dim"> · ' + [d.more ? d.more + ' more on the site\'s page' : '',
        d.others ? d.others + ' from other dictionaries on the site\'s page, not read' : ''].filter(Boolean).join(', ') + '</span>';
    }
    if (d.state === 'entry') {
      var ids = d.ids || [d.id];
      return '<ul class="dd-hits">' + (d.entries || []).map(function (e0, k) {
        return '<li><a class="dd-head" lang="' + code + '" dir="' + dir + '" href="' + entryUrl(code, ids[k] || '') + '">' +
          esc(e0.headword) + (e0.homograph ? ' <sup>' + esc(e0.homograph) + '</sup>' : '') + '</a><span class="dd-meta">' + esc(e0.pos || '') +
          '</span><span class="dd-first" lang="' + code + '" dir="' + dir + '">' + esc((e0.senses[0] || {}).definition || '') +
          '</span><span class="dd-via">' + esc(r.name) + ' (online)' + (e0.senses.length > 1 ? ' · ' + e0.senses.length + ' senses' : '') +
          '</span>' + card(ids[k] || '', e0.senses.length) + '</li>';
      }).join('') + '</ul><p class="dd-src-line">' + esc(r.credit) + when + ' ·' + link + again + '</p>';
    }
    if (d.state === 'list') {
      return '<p>' + esc(r.name) + ' has more than one entry for ' + esc(d.word) + ': choose one.</p><p class="dd-row">' +
        d.list.map(function (x) { return onlineAsk(r, x.headword, x.path).replace('Open in ' + esc(r.name), esc(x.headword)); }).join(' ') +
        '</p><p class="dd-src-line">' + esc(r.credit) + when + ' ·' + link + again + '</p>';
    }
    var cls = d.state === 'absent' ? '' : ' dd-warn';
    return '<p class="' + cls + '">' + esc(d.said || '') + (d.state === 'unreadable' || d.state === 'offline' ? link : '') + '</p>' +
      (d.state === 'absent' ? '<p class="dd-src-line">' + esc(r.credit) + when + again + '</p>' : '<p class="dd-row">' + onlineAsk(r, d.word || '') + '</p>');
  }
  /* ---- A RESULT CARD: Translate and Gloss with Parseh on the entry's first sense, in place (EntryView, card) */
  // why Translate and Gloss with Parseh are not offered, where nothing shown is written in the language looked up
  function notHere(l) {
    return 'Written in ' + langName(l) + (l === TO ? ', the language you read: nothing to translate or gloss.'
      : ': Translate and Gloss with Parseh are for what is written in ' + langName(code) + '.');
  }
  function allOf(n) { return (n === 2 ? 'Both' : 'All ' + n) + ' senses'; }
  var CARDS_AT_ONCE = 12;              // the cards whose kept translations and glosses are drawn as the page opens
  function card(id, senses, langs) {
    if (!id) return '';
    // nothing to do on the card where none of its sense's texts is in the language looked up: the note alone (w4)
    var none = TO && langs && langs.length && langs.indexOf(code) < 0;
    return '<div class="dd-card-x" data-dd-card="' + esc(id) + '"><div class="dd-tools dd-row dd-card-tools">' +
      (none ? '<p class="dd-said dd-small dd-dim" data-dd-said>' + esc(notHere(langs[0])) + '</p>'
           : '<button type="button" class="dd-btn dd-small" data-dd-card-act="translate">Translate</button>' +
             '<button type="button" class="dd-btn dd-small" data-dd-card-act="gloss">Gloss with Parseh</button>') +
      (senses > 1 ? '<a class="dd-small" data-dd-all href="' + entryUrl(code, id) + '">' + allOf(senses) + '</a>' : '') +
      '</div></div>';
  }
  function openCard(el, act) {
    if (el.__dd) { if (act) el.__dd[act](); return Promise.resolve(); }
    if (!TO) TO = localStorage.getItem(toKey()) || '';
    return getJ('entry', {lang: code, id: el.getAttribute('data-dd-card'), to: TO}).then(function (e) {
      TO = TO || e.to;
      var tr = e.kept.translation || {}, gl = e.kept.gloss || {};
      var n = e.senses.length ? e.senses[0].n : 1;
      var mine = e.sentences.filter(function (s) { return s.key === 's' + n || s.key.indexOf('s' + n + '.e') === 0; });
      if (!act && !mine.some(function (s) { return tr[s.hash] || gl[s.hash]; })) return;    // nothing kept: as it is
      var first = el.parentNode.querySelector('.dd-first');
      if (first) first.hidden = true;                    // the view draws the first sense, its work under it
      el.__dd = EntryView(el, e, {card: true});
      el.__dd.draw();
      if (act) el.__dd[act]();
    }).catch(function (x) { if (act) el.insertAdjacentHTML('beforeend', '<p class="dd-warn dd-small">' + esc(x.message) + '</p>'); });
  }
  function wireCards(box) {
    var all = box.querySelectorAll('[data-dd-card]:not([data-dd-wired])');
    all.forEach(function (el, i) {
      el.setAttribute('data-dd-wired', '');
      el.addEventListener('click', function (ev) {
        var b = ev.target.closest('[data-dd-card-act]');
        if (!b) return;
        b.disabled = true;
        openCard(el, b.getAttribute('data-dd-card-act'));
      });
      if (i < CARDS_AT_ONCE) openCard(el, null);        // what was done on the entry's page shows here too
    });
  }
  function wireOnline(el) {
    var key = el.getAttribute('data-dd-online'), r = ONLINE[key];
    var q = document.getElementById('dd-online').getAttribute('data-dd-online-for');
    el.__decided = decided(key);
    el.addEventListener('dd-redraw', function () {       // the extension, or the app's bridge, came after the block was drawn
      el.__decided = decided(key);
      if (!el.querySelector('[data-dd-asking]')) el.querySelector('[data-dd-online-body]').innerHTML = onlineBody(r, r.kept, q);
    });
    el.addEventListener('click', function (ev) {
      var b = ev.target.closest('[data-dd-ask],[data-dd-again]');
      if (!b) return;
      ev.preventDefault();
      if (r.kind === 'capture') { captureAsk(el, r, q); return; }
      var path = b.getAttribute('data-dd-ask') || '';
      var body = el.querySelector('[data-dd-online-body]');
      el.querySelectorAll('button').forEach(function (x) { x.disabled = true; });
      var said = document.createElement('p');
      said.className = 'dd-dim'; said.setAttribute('data-dd-asking', '');
      said.textContent = 'Asking ' + r.name + ' for ' + (b.textContent.replace(/^Look up | in .*$/g, '') || q) + '…';
      body.appendChild(said);
      postJ('ask', {lang: code, key: key, word: q, path: path, again: b.hasAttribute('data-dd-again')}).then(function (d) {
        body.innerHTML = onlineBody(r, d, q);
      }).catch(function (e) { body.innerHTML = '<p class="dd-warn">' + esc(String(e.message || e)) + '</p>' + onlineBody(r, null, q); });
    });
  }
  var DEVICE = false;
  function sourceName(ss, id) {
    var s = (ss || []).filter(function (x) { return x.id === id; })[0];
    return s ? s.name + (s.licence ? ' (' + s.licence + ')' : '') : id;
  }
  /* THE FIRST FEW, THEN A BUTTON FOR THE REST: دست has 113 longer entries, and on a phone they stood between the
     dictionaries for four screens; past the first sixty they were counted and could not be reached. */
  var CHIPS = 12;
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('[data-dd-chips-all]');
    if (!b) return;
    var first = b.parentNode.querySelector('.dd-chip[hidden]');
    b.parentNode.querySelectorAll('.dd-chip[hidden]').forEach(function (c) { c.hidden = false; });
    b.remove();
    if (first) first.focus();
  });
  function chips(xs) {
    var fold = xs.length > CHIPS + 3;
    return '<div class="dd-chips">' + xs.map(function (u, i) {
      return '<a class="dd-chip"' + (fold && i >= CHIPS ? ' hidden' : '') + ' lang="' + code + '" dir="' + dir + '" href="' + entryUrl(code, u.id) + '">' + esc(u.headword) +
        (KIND[u.kind] ? '<bdi class="dd-kind" dir="ltr">' + esc(KIND[u.kind]) + '</bdi>' : '') + '</a>';
    }).join('') + (fold ? '<button type="button" class="dd-btn dd-small" data-dd-chips-all>Show all ' + xs.length + '</button>' : '') + '</div>';
  }
  function sourcesBlock(ss, open) {
    var have = ss.filter(function (s) { return s.installed; });
    if (!have.length) {
      return '<div class="dd-why"><p>No dictionary in ' + esc(root.getAttribute('data-name')) + ' is here yet.</p>' +
        ss.map(function (s) { return '<p class="dd-src">' + srcLine(s) + ' — ' + getLink(code, s, 'the dictionary of Reading help') + '</p>'; }).join('') +
        '<p><a class="dd-btn dd-primary" href="' + helpUrl('lang-' + code) + '">Get it in Reading help…</a></p></div>';
    }
    return '<p class="dd-src-line">' + (open ? 'Searching ' : 'From ') + have.map(srcLine).join('; ') + '</p>';
  }

  /* ---------------------------------------------------------------- an entry */
  var TO = '';
  function toKey() { return 'parseh_dict_to_' + code; }
  function words(text, lang) {
    // each word a link to its own search, in the language the text is written in (a bilingual dictionary's English
    // definition: English): letters and marks, with the joiners a word is written with
    var l = lang && lang !== code ? ' data-l="' + esc(lang) + '"' : '';
    return esc(text).replace(/([\p{L}\p{M}\u200c\u200d'’-]+)/gu, '<span class="dd-w" data-w="$1"' + l + '>$1</span>');
  }
  function drawEntry() {
    var id = root.getAttribute('data-id');
    DEVICE = root.getAttribute('data-device') === '1';
    TO = localStorage.getItem(toKey()) || '';
    Promise.all([getJ('entry', {lang: code, id: id, to: TO}), getJ('langs')]).then(function (rs) {
      LANGS = rs[1].langs;
      TO = rs[0].to;
      EntryView(root, rs[0], {}).draw();
      // beside the entry, not in it: the entry is drawn again at each translation, an online dictionary's answer is not
      var box = document.createElement('div');
      box.id = 'dd-online';
      // the headword as a person types it: without the vowel marks an Arabic or Persian dictionary writes on it
      var q = rs[0].headword.replace(/[\u064B-\u0652\u0670]/g, '');
      box.setAttribute('data-dd-online-for', q);
      root.parentNode.insertBefore(box, root.nextSibling);
      drawOnline(q, null, rs[0].source && rs[0].source.online ? String(id).replace(/^online\./, '').split(':')[0] : '');
    }).catch(function (e) { root.innerHTML = '<p class="dd-warn">' + esc(e.message) + '</p>'; });
  }
  /* ONE DRAWING OF AN ENTRY, its own page and a result card alike (the owner, 2026-12-26: "it should have also shown
     upon request the translation and glossing of the entry"): EntryView(container, entry, {card}) draws it and does
     its Translate and Gloss with Parseh through the same routes and stores, so what is done on one shows on the
     other.  A card acts on the senses it shows (its first, with its examples). */
  function EntryView(root, E, opt) {
    opt = opt || {};
    var JOBS = [], TIMER = null, GTIMER = null, GTASK = null, ASKED = 0, WHERE = null, TWHERE = null, TREADY = null;      // ASKED: the sentences of the press
    // A SENSE'S CITATIONS after its opening run (a row's senses_open, onlinedict.opening_run): Translate and Gloss act
    // on the runs first; the citations only once asked for, by their own control (CITES)
    var CITES = false;
    function cites() { return opt.card ? [] : E.sentences.filter(function (s) { return s.cite && (s.lang || code) === code; }); }
    // WHY A CHUNK WEARS THE DOTTED LINE, said under it on a tap, a click or Enter: a hover title says nothing to a finger
    function why(ev) {
      var d = ev.target.closest('.dd-doubt');
      if (!d || !root.contains(d) || (ev.type === 'keydown' && ev.key !== 'Enter' && ev.key !== ' ')) return;
      ev.preventDefault();
      var line = d.nextElementSibling, open = line && line.classList.contains('dd-doubt-say');
      if (open) line.remove();
      else {
        line = document.createElement('p');
        line.className = 'dd-doubt-say';
        line.setAttribute('role', 'status');
        line.textContent = d.title + '.';
        d.parentNode.insertBefore(line, d.nextSibling);
      }
      d.setAttribute('aria-expanded', open ? 'false' : 'true');
    }
    root.addEventListener('click', why);
    root.addEventListener('keydown', why);
    // the press's own controls, drawn in its said line: Start / Not now after the time is said, Stop while it runs
    root.addEventListener('click', function (ev) {
      var x = ev.target.closest('[data-dd-gloss-start],[data-dd-gloss-not],[data-dd-gloss-stop],[data-dd-cites]');
      if (!x || !root.contains(x)) return;
      if (x.hasAttribute('data-dd-cites')) { CITES = true; drawEntryBody(); said(cites().length + ' senses\u2019 citations added: Translate and Gloss with Parseh act on them too.'); return; }
      if (x.hasAttribute('data-dd-gloss-start')) startGloss(x.getAttribute('data-dd-gloss-start') === 'again');
      else if (x.hasAttribute('data-dd-gloss-not')) { said(''); var b = root.querySelector('[data-dd-gloss]'); if (b) b.disabled = false; }
      else if (GTASK) {
        x.disabled = true;
        fetch('/dictionary/api/gloss-stop', {method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({lang: code, id: E.id, to: TO, task: GTASK})}).catch(function () {});
      }
    });
    function shown() {
      if (!opt.card) return E.sentences;
      var n = E.senses.length ? E.senses[0].n : 1;
      return E.sentences.filter(function (s) { return s.key === 's' + n || s.key.indexOf('s' + n + '.e') === 0; });
    }
    // THE TEXTS TRANSLATE AND GLOSS WITH PARSEH ACT ON: those written in the language looked up, never another's (the
    // English definitions of a bilingual dictionary; the owner, 2026-12-30) -- dictdoor._work, the server's same rule
    function sents() {
      return shown().filter(function (s) { return (s.lang || code) === code && (!s.cite || CITES); });
    }
    function ownLang() { return notHere((shown()[0] || {}).lang || code); }
    function drawEntryBody() {
      if (opt.card) return drawCard();
      var e = E, h = '';
      var back = backTo();
      if (back) {
        BACK = '?back=' + encodeURIComponent(back);
        h += '<p class="dd-small" data-dd-back><a href="' + esc(back) + '">← Back to ' + esc(new URLSearchParams(back.split('?')[1]).get('q') || '') +
          ' in your sentence</a></p>';
      }
      var tr = e.kept.translation || {}, gl = e.kept.gloss || {};
      var n = sents().length, nT = sents().filter(function (s) { return tr[s.hash]; }).length,
          nG = sents().filter(function (s) { return gl[s.hash]; }).length;
      var opts = (LANGS || []).filter(function (L) { return L.code !== code; }).map(function (L) {
        return '<option value="' + L.code + '"' + (L.code === TO ? ' selected' : '') + '>' + esc(L.name) + '</option>';
      }).join('');
      h += '<div class="dd-entry-head"><span class="dd-word" lang="' + code + '" dir="' + dir + '">' + esc(e.headword) + '</span>' +
        (e.prons && e.prons.length && e.prons.join() !== e.headword ? '<span class="dd-pron" lang="' + code + '">' + esc(e.prons.join(' · ')) + '</span>'
         : e.hint ? '<span class="dd-pron">' + esc(e.hint) + '</span>' : '') +
        '<span class="dd-meta">' + esc([e.pos, KIND[e.kind] || ''].concat(e.labels || []).filter(Boolean).join(' · ')) + '</span></div>';
      if (e.under) h += '<p class="dd-dim dd-small">Under <a href="' + entryUrl(code, e.under) + '">its word</a></p>';
      h += '<div class="dd-tools dd-row" data-dd-tools>' +
        '<label class="dd-small dd-dim">Into <select data-dd-to>' + opts + '</select></label>' +
        tools(n, nT, nG, '') +
        (cites().length && !CITES ? '<button type="button" class="dd-btn" data-dd-cites title="each sense\u2019s citations after its opening run, translated and glossed only when asked">The citations too (' +
          cites().length + ' senses)</button>' : '') +
        ((nG || (e.review && e.review.changes)) && window.ParsehReview ? '<button type="button" class="dd-btn" data-dd-review title="prepare a folder of the glosses Parseh wrote here, for an AI assistant of yours to correct: only the doubtful ones, or more">Have an AI assistant review the glosses…</button>' : '') +
        (n - nT ? '<div class="dd-where" data-dd-where-tr></div>' : '') +
        (n - nG ? '<div class="dd-where" data-dd-where></div>' : '') +
        '<p class="dd-said" data-dd-said aria-live="polite">' + esc(counts(n, nT, nG)) + '</p></div>';
      h += sensesHtml(e.senses);
      var groups = {};
      // an idiom that has an entry of its own is under "Longer entries", with its link to it: not named twice
      var own = {};
      (e.units || []).forEach(function (u) { own[u.headword] = 1; });
      (e.related || []).forEach(function (r) { if (!own[r[1]] || !/^(idiom|proverb|compound-verb)$/.test(r[0])) (groups[r[0]] = groups[r[0]] || []).push(r[1]); });
      var RELN = {syn: 'Synonyms', ant: 'Opposites', idiom: 'Idioms', proverb: 'Proverbs', 'compound-verb': 'Compound verbs',
                  derived: 'Derived words', see: 'See also'};
      Object.keys(groups).forEach(function (k) {
        h += '<h3 class="dd-h3">' + esc(RELN[k] || k) + '</h3><p class="dd-rel">' + rel(groups[k]) + '</p>';
      });
      if (e.units && e.units.length) h += '<h3 class="dd-h3">Longer entries with ' + esc(e.headword) + '</h3>' + chips(e.units);
      h += e.source && e.source.online
        ? '<p class="dd-src-line">' + esc(e.source.credit || e.source.name) + (e.source.via ? ' · read in ' + esc(e.source.via) + ' ' : ' · asked ') + esc(e.source.day || '') +
          (e.source.more ? ' · ' + e.source.more + ' more on the site\'s page' : '') +
          ' · <a href="' + esc(e.source.url || '') + '" target="_blank" rel="noopener">the page on its site</a> · kept on this install only</p>'
        : '<p class="dd-src-line">' + srcLine(e.source || {name: ''}) + (e.page ? ' · page “' + esc(e.page) + '”' : '') + '</p>';
      // THE SAME WORD IN EACH DICTIONARY THAT HAS IT: a block each, under its own name and credit, foldable; each entry
      // opens on its own page, with its own Translate and Gloss
      (e.elsewhere || []).forEach(function (g) {
        var own = e.source && g.source === e.source.id;
        h += '<details class="dd-dict" data-dd-else="' + esc(g.source) + '" open><summary><span class="dd-dict-name">' +
          (own ? 'More of ' + esc(e.headword) + ' in ' + esc(g.name) : esc(g.name) + ' also has ' + esc(e.headword)) + '</span>' +
          (g.licence ? '<span class="dd-dim"> · ' + esc(g.licence) + '</span>' : '') +
          '<span class="dd-dim"> · ' + g.entries.length + (g.entries.length > 1 ? ' entries' : ' entry') + '</span></summary>' +
          byLine(g) + '<ul class="dd-hits">' + g.entries.map(function (x) {
            return '<li><a class="dd-head" lang="' + code + '" dir="' + dir + '" href="' + entryUrl(code, x.id) + '">' + esc(x.headword) +
              '</a><span class="dd-meta">' + esc([x.pron === x.headword ? '' : x.pron, x.pos, KIND[x.kind] || ''].filter(Boolean).join(' · ')) + '</span>' +
              '<span class="dd-first"' + writtenIn(x) + '>' + esc(plain(x.first)) + '</span>' +
              (x.senses > 1 ? '<span class="dd-via">' + x.senses + ' senses</span>' : '') + '</li>';
          }).join('') + '</ul></details>';
      });
      root.innerHTML = h;
      wireEntry();
    }
    // THE SENSES AS THEY ARE DRAWN, the entry's page and a result card alike (each sentence's translation and gloss
    // under it, from the same stores)
    function transBy(c) {
      // the written database's example is a collection's sentence with a person's translation (its ref names it)
      return E.trans_by === 'person' ? '(a person’s translation' + (c.ref ? ', ' + esc(String(c.ref).split(',')[0]) : '') + ')'
                                     : '(the dictionary’s)';
    }
    function sensesHtml(list) {
      var e = E, h = '';
      var bySense = {};
      E.sentences.forEach(function (s) { bySense[s.key] = s; });
      h += madeOnce() + '<ol class="dd-senses"' + writtenIn(e) + '>' + list.map(function (s) {
        var d = bySense['s' + s.n];
        var x = '<li data-n="' + s.n + '">' + (s.labels && s.labels.length ? '<span class="dd-labels">' + esc(s.labels.join(', ')) + '</span>' : '') +
          (s.gov ? '<span class="dd-labels">' + esc(s.gov) + '</span>' : '') +
          '<span class="dd-def"' + writtenIn(e) + '>' + words(plain(s.definition), d ? d.lang : (e.explained_in || code)) + '</span>' + added(d);
        if (s.citations && !opt.card) {
          var dc = bySense['s' + s.n + '.c'];
          x += '<div class="dd-cites" data-dd-cites-of="' + s.n + '"' + writtenIn(e) + '>' + words(s.citations, dc ? dc.lang : (e.explained_in || code)) + '</div>' + added(dc);
        }
        (s.cited || []).forEach(function (c, m) {
          var dx = bySense['s' + s.n + '.e' + m];
          x += '<div class="dd-ex"><span lang="' + code + '" dir="' + dir + '">' + words(c.text) + '</span>' +
            (c.ref ? '<span class="dd-ref">' + esc(c.ref) + '</span>' : '') +
            (c.trans ? '<span class="dd-mt">' + esc(c.trans) + '<span class="dd-by">' + transBy(c) + '</span></span>' : '') + added(dx) + '</div>';
        });
        if ((s.synonyms || []).length) x += '<p class="dd-rel">≈ ' + rel(s.synonyms) + '</p>';
        if ((s.antonyms || []).length) x += '<p class="dd-rel">≠ ' + rel(s.antonyms) + '</p>';
        return x + '</li>';
      }).join('') + '</ol>';
      return h;
    }
    // A RESULT CARD (the search's page): the entry's first sense, its own Translate and Gloss with Parseh acting on that
    // sense in place, through the same routes and stores as the entry's page, and the way to all of its senses
    function drawCard() {
      var e = E, h = '';
      var tr = e.kept.translation || {}, gl = e.kept.gloss || {};
      var n = sents().length, nT = sents().filter(function (s) { return tr[s.hash]; }).length,
          nG = sents().filter(function (s) { return gl[s.hash]; }).length;
      h += sensesHtml(e.senses.slice(0, 1));
      h += '<div class="dd-tools dd-row dd-card-tools" data-dd-tools>' +
        tools(n, nT, nG, ' dd-small') +
        (e.senses.length > 1 ? '<a class="dd-small" data-dd-all href="' + entryUrl(code, e.id) + '">' + allOf(e.senses.length) + '</a>' : '') +
        (n - nG ? '<div class="dd-where" data-dd-where></div>' : '') +
        '<p class="dd-said" data-dd-said aria-live="polite">' + (n ? '' : esc(ownLang())) + '</p></div>';
      root.innerHTML = h;
      wireEntry();
    }
    /* A PRESS DOES AT MOST 40 SENTENCES (an entry has 1-3 as a rule, French faire 213): past that the button names the
       next forty and how many are left, so the page always says how many remain */
    var PER_PRESS = 40;
    function tools(n, nT, nG, small) {
      // A CONTROL WITH NOTHING TO DO IS NOT OFFERED (the coordinator, 12-26, shot w4): every text in the reader's
      // language, and the note alone says so
      if (!n) return '';
      return '<button type="button" class="dd-btn' + small + '" data-dd-translate' + (nT === n ? ' disabled' : '') + '>' +
          label('Translate', 'Translated', n - nT, n) + '</button>' +
        '<button type="button" class="dd-btn' + small + '" data-dd-gloss' + (nG === n ? ' disabled' : '') + '>' +
          (DEVICE ? label('Gloss with Parseh', 'Glossed by Parseh', n - nG, n)       // a device sends 40 a job
                  : (n - nG ? 'Gloss with Parseh' + (nG ? ': ' + (n - nG) + ' left' : '') : 'Glossed by Parseh')) + '</button>';
    }
    function label(verb, done, left, n) {
      if (!n) return verb;                  // nothing to do (every text in the reader's language): never "done"
      if (!left) return done;
      if (left > PER_PRESS) return verb + ': the next ' + PER_PRESS + ' (' + left + ' left)';
      return verb;
    }
    // A PASSAGE is one definition or one example, whatever its sentences: the page said "3 sentences" and the gloss of
    // the same three "6 sentences" (the UI review of a0.8.7); the gloss counts sentences, which is what takes the time
    function counts(n, nT, nG) {
      if (!n) return shown().length ? ownLang() : 'Nothing on this page to translate or gloss.';
      var bits = [n + (n === 1 ? ' passage' : ' passages')];
      if (nT) bits.push(nT + ' translated');
      if (nG) bits.push(nG + ' glossed by Parseh');
      return bits.join(' · ');
    }
    function rel(ws) {
      return ws.map(function (w) {
        return '<a lang="' + code + '" dir="' + dir + '" href="' + searchUrl(code, w) + '">' + esc(w) + '</a>';
      }).join(' ');
    }
    // what made it, and better where it can be had (docs/texts.md "Gloss again")
    function madeText(s) {
      var g = (E.kept.gloss || {})[s.hash];
      if (!g || !(g.chunks || []).length) return '';
      var made = [];
      if (g.on) made.push('Glossed on ' + esc(g.on) + '.');
      if ((s.lang || code) !== code) return made.join(' ');      // kept from before a0.8.8: shown, never glossed again
      if (g.alone) made.push('Glossed with the dictionary alone: no translator was installed for this pair. ' +
        '' + pairLink(s.lang) + '.');
      else if (g.measured === false) made.push('Glossed word by word from the dictionaries: no translator was used when it was glossed, so it may be hard to follow.' +
        (g.better && g.better.length ? '' : ' ' + pairLink(s.lang) + '.'));
      if (g.better && g.better.length) made.push('This install could gloss it better now (' + esc(g.better.join('; ')) + '). ' +
        '<button type="button" class="dd-btn dd-small" data-dd-again-gloss>Gloss again</button>');
      return made.join(' ');
    }
    function madeHtml(s) { var t = madeText(s); return t ? '<p class="dd-made dd-dim" data-dd-made="' + s.hash + '">' + t + '</p>' : ''; }
    // SAID ONCE WHERE IT IS ONE FACT: an entry of twenty senses glossed in one press had the same sentence, link and
    // button under each; where every glossed text says the same, it stands above the senses and not under them
    var MADE_ONCE = false;
    function madeOnce() {
      var ts = shown().filter(function (s) { return (E.kept.gloss || {})[s.hash]; });
      MADE_ONCE = ts.length > 1 && !!madeText(ts[0]) && ts.every(function (s) { return madeText(s) === madeText(ts[0]); });
      return MADE_ONCE ? madeHtml(ts[0]) : '';
    }
    function added(s) {
      if (!s) return '';
      var h = '';
      // the sentence's translation first, above its chunks: what a reader follows first
      var t = (E.kept.translation || {})[s.hash];
      if (t && t.text) {
        h += '<span class="dd-mt" data-dd-mt="' + s.hash + '">' + esc(t.text) + '<span class="dd-by">machine translation' +
          (t.by && t.by.name ? ', ' + esc(t.by.name) : '') + '</span></span>';
      }
      var g = (E.kept.gloss || {})[s.hash];
      if (g && g.chunks) {
        h += '<div class="dd-gl" data-dd-gl="' + s.hash + '">' + g.chunks.map(function (c) {
          var doubt = (c.unsure || []).length;          // the reader's decision and its reasons (lib/glossdoubt.py unsure)
          return '<span class="dd-ch' + (doubt ? ' dd-doubt' : '') + '"' + (doubt ? ' role="button" tabindex="0" aria-expanded="false" title="Parseh was not sure of this one: ' + esc(c.unsure.join('; ')) + '"' : '') +
            '><span class="dd-fa"' + langDir(s.lang || code) + '>' + esc(c.fa) + '</span>' +
            (c.tr ? '<span class="dd-tr">' + esc(c.tr) + '</span>' : '') +
            (c.en ? '<span class="dd-en">' + esc(c.en) + '</span>' : '') + '</span>';
        }).join('') + '</div>';
        var voc = g.chunks.map(function (c) { return c.voc; }).filter(Boolean);
        if (voc.length) h += '<div class="dd-voc">' + voc.map(vocHtml).join(' · ') + '</div>';
        if (!MADE_ONCE) h += madeHtml(s);
      }
      return h;
    }
    // what the pair needs, with its sizes and one button: its card in Settings -> Reading help
    function pairLink(l) {
      return '<a data-dd-pair-needs href="' + helpUrl('glossing-' + (l || code) + '-' + TO) + '">Install what this pair needs</a>';
    }
    function said(t, bad) {
      var p = root.querySelector('[data-dd-said]');
      if (p) { p.textContent = t; p.classList.toggle('dd-warn', !!bad); }
    }
    function saidHtml(h) {
      var p = root.querySelector('[data-dd-said]');
      if (p) { p.innerHTML = h; p.classList.remove('dd-warn'); }
    }
    function wireEntry() {
      root.querySelectorAll('.dd-w').forEach(function (w) {
        w.addEventListener('click', function () { location.href = searchUrl(w.getAttribute('data-l') || code, w.getAttribute('data-w')); });
      });
      var sel = root.querySelector('[data-dd-to]');
      if (sel) sel.addEventListener('change', function () {
        TO = sel.value; localStorage.setItem(toKey(), TO);
        getJ('entry', {lang: code, id: E.id, to: TO}).then(function (j) { E = j; drawEntryBody(); });
      });
      var bt = root.querySelector('[data-dd-translate]');
      if (bt) bt.addEventListener('click', translate);
      var bg = root.querySelector('[data-dd-gloss]');
      if (bg) bg.addEventListener('click', function () { glossIt(false); });
      // WHERE THE GLOSS RUNS, chosen before the press (a0.8.8, lib/jobs.js): this computer or a paired one, with what
      // each has for the language of the next press
      var hw = root.querySelector('[data-dd-where]');
      WHERE = hw && window.Parseh && Parseh.where ? Parseh.where(hw, {kind: 'gloss', compact: !!opt.card,
        legend: opt.card ? 'Glosses run on' : '',
        args: function () {
          var u = untouched(), a = {surface: 'sentences', code: code, gloss: TO};
          if (!opt.card && code !== 'zh' && code !== 'ja')
            a.words = u.reduce(function (n, s) { return n + s.text.split(/\s+/).filter(Boolean).length; }, 0);
          return a;
        }}) : null;
      // and Translate, where a paired computer could do it too: drawn only then (a device has no translator the door
      // knows of here, and asks its computers at the press, as before)
      var ht = root.querySelector('[data-dd-where-tr]'), MT = window.ParsehMT;
      TWHERE = TREADY = null;
      if (ht && !DEVICE && MT && window.Parseh && Parseh.where) {
        TREADY = MT.has(code, TO).then(function (d) {
          if (!ht.isConnected) return;
          TWHERE = Parseh.where(ht, {kind: 'translate', compact: true, quiet: true, hereToo: !!d,
                                     legend: 'Translations run on', args: {from: code, to: TO}});
          return TWHERE.ready;
        }, function () {});
      }
      root.querySelectorAll('[data-dd-again-gloss]').forEach(function (x) {
        x.addEventListener('click', function () { glossIt(true); });
      });
      // the review by an AI assistant (lib/glossreview.js, the dialog a book, a video and a text open): Parseh hands
      // over the folder, never launches the agent, takes the answers back and lists each change with Take back
      var br = root.querySelector('[data-dd-review]');
      if (br) br.addEventListener('click', function () {
        window.ParsehReview.open({url: function (w) { return '/dictionary/api/review/' + w; },
          body: {lang: code, id: E.id, to: TO}, noun: 'entry',
          after: function () { getJ('entry', {lang: code, id: E.id, to: TO}).then(function (j) { E = j; drawEntryBody(); }); }});
      });
    }

    /* ---- translating: here where a translator is, else sent from a device */
    function untranslated() {
      var tr = E.kept.translation || {};
      return sents().filter(function (s) { return !tr[s.hash]; });
    }
    function translate() {      // pressed before it is known where it can run: waits for that, never decides by itself
      var ready = TREADY;
      if (!ready) { translateNow(); return; }
      said('Looking at where it can run…');
      ready.then(function () { if (ready === TREADY) { said(''); translateNow(); } });
    }
    function translateNow() {
      var all = untranslated();
      if (!sents().length) { said(ownLang()); return; }
      if (!all.length) { said((opt.card ? 'This sense is translated.' : 'Every passage of this page is translated.')); return; }
      var from = code, MT = window.ParsehMT, at = TWHERE && TWHERE.place();
      if (at && at !== 'here') {
        var box = sendBox();
        said('');
        sendTo(at, TWHERE.name(), box);
        return;
      }
      said('Looking for a translator of ' + langName(from) + ' into ' + langName(TO) + '…');
      (MT ? MT.has(from, TO) : Promise.resolve(null)).then(function (desc) {
        if (desc) return translateHere(all, from);
        if (DEVICE) return offerSend(all);
        var a = TWHERE && TWHERE.answer();
        if (a && a.send && (a.computers || []).length) return offerSend(all);       // none here: the paired computers, by name
        saidHtml('No translator of ' + esc(langName(from)) + ' into ' + esc(langName(TO)) + ' is installed here: <a href="' +
          helpUrl('translators-' + esc(from) + '-' + esc(TO)) + '">Settings → Reading help</a> gets one.');
      }).catch(function (e) { said(String(e.message || e), true); });
    }
    function translateHere(todo, from) {
      var batch = todo.slice(0, PER_PRESS);
      said('Translating ' + batch.length + ' of ' + todo.length + ' on ' + hereSaid() + '…');
      return window.ParsehMT.reading(from || code, TO, batch.map(function (s) { return s.text; })).then(function (r) {
        var texts = Array.isArray(r.text) ? r.text : [r.text];
        var items = batch.map(function (s, i) { return {hash: s.hash, text: texts[i] || '', by: r.by || {}}; })
                         .filter(function (x) { return x.text; });
        return postJ('keep', {lang: code, id: E.id, to: TO, kind: 'translation', items: items});
      }).then(function () { return getJ('entry', {lang: code, id: E.id, to: TO}); }).then(function (j) {
        E = j; drawEntryBody();
        var left = untranslated().length;
        if (left) said(left + ' passages left: press Translate again for the next ones.');
      });
    }
    function offerSend(todo) {
      said('No translator for this pair on ' + (DEVICE ? 'this device' : hereSaid()) + ': asking the paired computers…');
      return getJ('where', {lang: code, to: TO}).then(function (w) {
        var box = sendBox();
        if (!w.send) {
          box.innerHTML = '<p>Sending jobs to paired computers is off on this device: <a href="/m/settings/devices/">Settings → Devices</a> turns it on, under Jobs.</p>';
        } else if (!(w.computers || []).length) {
          box.innerHTML = '<p>No computer is paired with this device: <a href="/m/settings/devices/">Settings → Devices</a> pairs one.</p>';
        } else {
          box.innerHTML = '<p>Translate ' + todo.length + (todo.length === 1 ? ' passage' : ' passages') + ' on another device:</p>' +
            w.computers.map(function (c) {
              return '<p class="dd-row"><button type="button" class="dd-btn" data-pc="' + esc(c.id) + '"' + (c.can === false ? ' disabled' : '') +
                '>Send to ' + esc(c.name) + '</button>' + (c.why ? '<span class="dd-dim">' + esc(c.why) + '</span>' : '') + '</p>';
            }).join('');
          box.querySelectorAll('[data-pc]').forEach(function (b) {
            b.addEventListener('click', function () { sendTo(b.getAttribute('data-pc'), b.textContent.replace(/^Send to /, ''), box); });
          });
        }
        said('');
      });
    }
    function sendBox() {
      var tools = root.querySelector('[data-dd-tools]'), old = root.querySelector('[data-dd-send]'), box = document.createElement('div');
      if (old) old.remove();
      box.className = 'dd-card dd-small';
      box.setAttribute('data-dd-send', '');
      tools.parentNode.insertBefore(box, tools.nextSibling);
      return box;
    }
    function sendTo(pc, name, box) {
      box.innerHTML = '<p class="dd-wait">Sending to ' + esc(name) + '…</p>';
      postJ('send', {lang: code, id: E.id, to: TO, kind: 'translate', computer: pc,
                     keys: opt.card ? shown().map(function (s) { return s.key; }) : undefined}).then(function (j) {
        JOBS = j.jobs;
        box.innerHTML = '<p class="dd-wait" data-dd-wait>Waiting for ' + esc(name) + '…</p><p><button type="button" class="dd-btn" data-dd-cancel>Cancel</button></p>';
        box.querySelector('[data-dd-cancel]').addEventListener('click', function () {
          clearTimeout(TIMER);
          postJ('cancel', {jobs: JOBS.map(function (x) { return x.job; })}).then(function () { box.remove(); said('Cancelled.'); });
        });
        followJobs(name, box);
      }).catch(function (e) { box.innerHTML = '<p class="dd-warn">' + esc(e.message) + '</p>'; });
    }
    function followJobs(name, box) {
      var q = JOBS.map(function (x) { return x.job + ':' + x.hash; }).join(',');
      getJ('follow', {lang: code, id: E.id, to: TO, jobs: q}).then(function (j) {
        E.kept.translation = j.kept;
        var open = j.jobs.filter(function (x) { return x.state === 'waiting' || x.state === 'taken'; });
        var done = j.jobs.filter(function (x) { return x.state === 'done'; }).length;
        var failed = j.jobs.filter(function (x) { return x.state === 'failed' || x.state === 'cancelled'; });
        var w = box.querySelector('[data-dd-wait]');
        if (open.length) {
          var taken = open.some(function (x) { return x.state === 'taken'; });
          if (w) w.textContent = (taken ? 'On ' + name : 'Waiting for ' + name) + ': ' + done + ' of ' + j.jobs.length + ' passages translated';
          TIMER = setTimeout(function () { followJobs(name, box); }, 1500);
          return;
        }
        drawEntryBody();
        if (failed.length) said(failed.length + ' not translated: ' + (failed[0].reason || 'the job ended'), true);
      }, function (e) {
        if (!lost(e, box)) throw e;
        TIMER = setTimeout(function () { followJobs(name, box); }, RETRY);
      }).catch(function (e) { if (box.isConnected) box.innerHTML = '<p class="dd-warn">' + esc(e.message) + '</p>'; });
    }

    function cap(t) { t = String(t || ''); return t.charAt(0).toUpperCase() + t.slice(1); }
    function untouched() { var gl = E.kept.gloss || {}; return sents().filter(function (s) { return !gl[s.hash]; }); }
    // where the work runs, in the words of the choice: "this computer", or the computer's name in another device's browser
    function hereSaid() { var a = WHERE && WHERE.answer(); return a && a.here ? a.here.label : 'this computer'; }
    /* ---- glossing: by Parseh's engine, through the sentence store (lib/texts.py): on a computer its task, followed
       here; on a device the gloss job to a paired computer (lib/jobs.js offers "Send to <computer>"), whose records
       come back by sync */
    function glossIt(again) {
      var gl = E.kept.gloss || {};
      var todo = sents().filter(function (s) { return !gl[s.hash]; });
      if (again) todo = sents().filter(function (s) { return gl[s.hash] && gl[s.hash].better && gl[s.hash].better.length; });
      if (!again && !sents().length) { said(ownLang()); return; }
      if (!todo.length) { said(again ? 'Nothing here could be glossed better now.' : (opt.card ? 'This sense is glossed by Parseh.' : 'Every passage of this page is glossed by Parseh.')); return; }
      ASKED = todo.length;
      var b = root.querySelector('[data-dd-gloss]');
      if (b) b.disabled = true;
      // THE TIME, SAID BEFORE IT STARTS (the reader's own kept pace): a long press, or one not timed yet, asks first;
      // the card's one sense starts at once (the cheap first press, which times the pair)
      var q = {lang: code, id: E.id, to: TO};
      if (opt.card) q.keys = shown().map(function (s) { return s.key; }).join(',');
      if (again) q.again = '1';
      if (CITES) q.cites = '1';
      // timed here only where it runs here: the time on the other computer was said in the choice
      var at = WHERE && WHERE.place();
      if (DEVICE || (at && at !== 'here')) { startGloss(again); return; }
      getJ('gloss-estimate', q).then(function (est) {
        if (est.ask && !opt.card) {
          saidHtml((est.needs ? '<span class="dd-needs" data-dd-needs>' + esc(est.needs) + ' ' + pairLink(est.lang) + '.</span> ' : '') + esc(est.say) + ' <button type="button" class="dd-btn dd-small" data-dd-gloss-start="' + (again ? 'again' : '') +
            '">Start</button> <button type="button" class="dd-btn dd-small" data-dd-gloss-not>Not now</button>' +
            (est.say_more ? '<br><span class="dd-dim dd-small" data-dd-say-more>' + esc(est.say_more) + '</span>' : ''));
          return;
        }
        startGloss(again, est.say);
      }).catch(function () { startGloss(again); });
    }
    function startGloss(again, say) {
      var b = root.querySelector('[data-dd-gloss]');
      if (b) b.disabled = true;
      var to = WHERE && WHERE.place(), away = to && to !== 'here';
      said(away ? 'Sending to ' + WHERE.name() + '…' : say || 'Glossing with Parseh…');
      var body = JSON.stringify(Object.assign({lang: code, id: E.id, to: TO, again: !!again, cites: CITES, keys: opt.card ? shown().map(function (s) { return s.key; }) : undefined}, WHERE ? WHERE.body() : {}));
      var go = Parseh.lend('/dictionary/api/gloss', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: body}, {defer: true});
      go.then(function (r) { return r.json(); }).then(function (j) {
        if (j.job) { followGlossJob(j.job.id || j.job, ASKED); return; }
        if (!j.ok) { if (b) b.disabled = false; said(j.error || 'Not glossed.', true); return; }
        E.kept.gloss = j.gloss; if (j.translation) E.kept.translation = j.translation;
        if (j.task) { followGloss(j.task, j.left); return; }
        drawEntryBody();
        if (j.left) said(j.left + ' passages left: press Gloss with Parseh again for the next ones.');
      }).catch(function (e) { if (b) b.disabled = false; said(String(e.message || e), true); });
    }
    function followGloss(task, left) {
      clearTimeout(GTIMER);
      getJ('glossed', {lang: code, id: E.id, to: TO, task: task}).then(function (j) {
        E.kept.gloss = j.gloss; if (j.translation) E.kept.translation = j.translation;
        if (j.review) E.review = j.review;
        if (j.state === 'running' || j.state === 'queued' || j.state === 'starting') {
          GTASK = task;
          // one press at a time: nothing else that glosses is offered while it runs
          root.querySelectorAll('[data-dd-gloss],[data-dd-again-gloss],[data-dd-cites]').forEach(function (x) { x.disabled = true; });
          var stopped = root.querySelector('[data-dd-gloss-stop][disabled]');
          saidHtml(esc(j.total ? 'Glossing ' + j.done + ' of ' + j.total + (j.total === 1 ? ' sentence' : ' sentences') + ' with Parseh on ' + hereSaid() +
                                 (j.left_say ? ' · ' + j.left_say + ' left' : '') : (j.line || 'Glossing') + ' on ' + hereSaid()) + '… ' +
            '<button type="button" class="dd-btn dd-small" data-dd-gloss-stop' + (stopped ? ' disabled' : '') +
            ' title="the sentences glossed so far are kept">Stop</button>');
          GTIMER = setTimeout(function () { followGloss(task, left); }, 1500);
          return;
        }
        GTASK = null;
        drawEntryBody();
        if (j.state === 'stopped') said((j.line || 'Stopped') + '. Gloss with Parseh goes on from there.');
        else if (j.state && j.state !== 'done') said('The gloss ended: ' + (j.line || j.state), true);
        else if (left) said(left + ' passages left: press Gloss with Parseh again for the next ones.');
      }, function (e) {
        if (!lost(e, root)) throw e;
        GTIMER = setTimeout(function () { followGloss(task, left); }, RETRY);
      }).catch(function (e) { GTASK = null; drawEntryBody(); said(String(e.message || e), true); });
    }
    function followGlossJob(id, n) {
      clearTimeout(GTIMER);
      fetch('/__jobs/state?id=' + encodeURIComponent(id)).then(answer).then(function (v) {
        if (v.state && ['done', 'failed', 'cancelled', 'refused', 'gone'].indexOf(v.state) < 0) {
          said((v.state === 'taken' && window.ParsehJobs && ParsehJobs.said ? ParsehJobs.said(v, 'Glossing').replace(/\u2026$/, '')
                : cap(v.say || 'sent to a paired computer')) + ': ' + n + (n === 1 ? ' passage' : ' passages') + ' to gloss.');
          root.querySelectorAll('[data-dd-gloss],[data-dd-again-gloss],[data-dd-cites]').forEach(function (x) { x.disabled = true; });
          GTIMER = setTimeout(function () { followGlossJob(id, n); }, 2000);
          return;
        }
        if (v.state !== 'done') {
          drawEntryBody();                          // the button and the choice again
          if (v.state === 'cancelled') said('Taken back: nothing was glossed. Choose where it runs, and press again.');
          else said('The gloss job ended' + (v.taken_by_name ? ' on ' + v.taken_by_name : '') + ': ' + (v.reason || v.say || v.state), true);
          return;
        }
        var tries = 0, coming = 'Glossed on ' + (v.taken_by_name || 'the paired computer') + ': the glosses arrive here with the next sync.';
        said(coming);
        (function back() {                          // the records come back by ordinary sync
          getJ('glossed', {lang: code, id: E.id, to: TO}).then(function (j) {
            E.kept.gloss = j.gloss; if (j.translation) E.kept.translation = j.translation;
            var miss = sents().filter(function (s) { return !E.kept.gloss[s.hash]; }).length;
            if (j.review) E.review = j.review;
            drawEntryBody();
            // the glosses say themselves where they were made (madeText); here only where one does not
            if (!miss && sents().some(function (s) { return !E.kept.gloss[s.hash].on; })) said('Glossed on ' + (v.taken_by_name || 'the paired computer') + '.');
            if (miss) said(coming);                 // drawn again, the line said its counts and not where the glosses are
            if (miss && ++tries < 40) GTIMER = setTimeout(back, 3000);
          }, function (e) {
            if (lost(e, root) && ++tries < 40) GTIMER = setTimeout(back, RETRY);
          });
        })();
      }, function (e) {
        if (!lost(e, root)) throw e;
        GTIMER = setTimeout(function () { followGlossJob(id, n); }, RETRY);
      }).catch(function (e) { drawEntryBody(); said(String(e.message || e), true); });
    }
    return {draw: drawEntryBody, translate: translate, gloss: function () { glossIt(false); }};
  }

  if (page === 'door') drawDoor();
  else if (page === 'search') {
    getJ('langs').then(function (j) { LANGS = j.langs; DEVICE = !!j.device; drawSearch(); });
  } else if (page === 'entry') drawEntry();
})();

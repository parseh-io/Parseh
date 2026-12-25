// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- the dictionary sites it may read (a0.8.7), as DATA, and the one reading of such a page.

   Loaded in the background (to build the one address a press asks for, and to tell the site's pages from any
   other) and in the dictionary tab's content script (dict.js, to read the page once).  It defines one global,
   ParsehLinkSites, and touches nothing: no request, no storage, no cookie, nothing written to any page.

   A ROW says everything that is the site's own: its key, the origin and the manifest's match, the address of
   a word's page ({word} is the word, percent-encoded), and how its page is read -- the container whose parts
   say "entry" or "no entry", the parts of an entry, its body (the long text first, the short one where there
   is no long one), and the attribute that holds an entry's own key.  The door's reader parts the senses.  A page that shows neither an
   entry nor "no entry" in the container -- a browser check, a page still loading, a page of another shape --
   gives nothing, and is waited on.

   Only Dehkhoda has a row (the owner's choice of 2026-12-25).  Another dictionary site is a row more, the
   same host permission and content-script match in manifest.json, and the owner's decision: none is added. */
(function () {
  'use strict';
  var root = globalThis;
  if (root.ParsehLinkSites) return;

  var SITES = [
    {
      key: 'dehkhoda',
      name: 'Dehkhoda Dictionary (University of Tehran)',
      lang: 'fa',
      origin: 'https://dehkhoda.ut.ac.ir',
      match: 'https://dehkhoda.ut.ac.ir/*',
      address: 'https://dehkhoda.ut.ac.ir/en/dictionary/{word}',
      container: '.words-container',
      entry: '.word-wrapper',
      none: '.list-view .empty',
      summary: '.summary',
      fields: {
        dictionary: '.glossary-text',
        headword: '.word',
        pron: '.pronunciation',
        source: '.source',
        pos: '.grammatical-identity'
      },
      body: ['.definitions .full-text', '.definitions .short-text'],
      keyAttr: 'data-key'
    }
  ];

  var MAX_WORD = 64, MAX_TEXT = 200000, MAX_BLOCKS = 100, MAX_CAPTURE = 200000;
  var CONTROL = /[\u0000-\u001f\u007f-\u009f]/;
  var ID = /^[A-Za-z0-9_.:-]{1,64}$/;

  function site(key) {
    for (var i = 0; i < SITES.length; i++) if (SITES[i].key === key) return SITES[i];
    return null;
  }
  // the word as it may be asked: a string of 1 to 64 characters, trimmed, with no control character
  function word(w) {
    if (typeof w !== 'string') return null;
    w = w.trim();
    var n = Array.from(w).length;
    if (!n || n > MAX_WORD || CONTROL.test(w)) return null;
    return w;
  }
  function validId(x) { return typeof x === 'string' && ID.test(x) ? x : null; }
  // the one address a press asks for: the row's, with the word percent-encoded (a slash stays in the word)
  function address(key, w) {
    var r = site(key), v = word(w);
    if (!r || v === null) return null;
    return r.address.replace('{word}', encodeURIComponent(v));
  }
  function parse(url) {
    try { return new URL(url); } catch (e) { return null; }
  }
  // the key of the site an address is on (https, its own host exactly), or null
  function siteOf(url) {
    var u = parse(url);
    if (!u) return null;
    for (var i = 0; i < SITES.length; i++) if (u.origin === SITES[i].origin) return SITES[i].key;
    return null;
  }
  function decoded(path) {
    try { return decodeURIComponent(path); } catch (e) { return path; }
  }
  // whether a tab's address is the page asked: the same origin and path (a query or fragment the site adds
  // does not make it another page; another word, the word's detail page or any other page does)
  function sameAsked(url, asked) {
    var u = parse(url), a = parse(asked);
    return !!u && !!a && u.origin === a.origin && decoded(u.pathname) === decoded(a.pathname);
  }

  function plain(s) { return String(s || '').replace(/\s+/g, ' ').trim(); }
  function textOf(el) { return el ? plain(el.textContent) : ''; }
  var DIGITS = /[\u06f0-\u06f9\u0660-\u0669]/g;
  function latin(s) {
    return s.replace(DIGITS, function (d) { var c = d.charCodeAt(0); return String((c >= 0x06f0 ? c - 0x06f0 : c - 0x0660)); });
  }
  // "Showing 1-15 of 15 items." -> {shown: 15, total: 15}; only the first page of a list is ever read
  function summary(el) {
    if (!el) return null;
    var b = el.querySelectorAll('b');
    if (b.length < 2) return null;
    var range = latin(textOf(b[0])).match(/^(\d+)\s*-\s*(\d+)$/), total = latin(textOf(b[1])).match(/^\d+$/);
    if (!range || !total) return null;
    return {shown: Math.max(0, +range[2] - +range[1] + 1), total: +total[0]};
  }
  // an entry's own key: the attribute the site puts on the entry or on the element around it, inside the box
  function keyOf(el, r, box) {
    for (var n = el; n && n !== box; n = n.parentElement) {
      var k = n.getAttribute && n.getAttribute(r.keyAttr);
      if (k) return plain(k).slice(0, 200);
    }
    return '';
  }
  function block(el, r, box) {
    var b = {key: keyOf(el, r, box)};
    Object.keys(r.fields).forEach(function (k) { b[k] = textOf(el.querySelector(r.fields[k])); });
    var body = null;
    for (var i = 0; i < r.body.length && !body; i++) body = el.querySelector(r.body[i]);
    // the body whole, its spaces made plain, the site's own sense marks (||) left where they stand
    b.body = textOf(body);
    return b;
  }

  /* THE READING.  {state: 'entry', content, found, text} | {state: 'absent', content: null} | {state: 'wait'}.
     content = {summary: {shown, total} | null, blocks: [{key, dictionary, headword, pron, source, pos, body}]}
     and text, the container's whole text: text only -- no link, no markup, nothing of the page outside the
     container (docs/dictionary.md "Dehkhoda: the seam"). */
  function capture(doc, key) {
    var r = site(key);
    if (!r || !doc || !doc.querySelector) return {state: 'wait'};
    var box = doc.querySelector(r.container);
    if (!box) return {state: 'wait'};
    var entries = box.querySelectorAll(r.entry);
    if (!entries.length) return box.querySelector(r.none) ? {state: 'absent', content: null} : {state: 'wait'};
    var blocks = [];
    for (var i = 0; i < entries.length && i < MAX_BLOCKS; i++) blocks.push(block(entries[i], r, box));
    return {state: 'entry', content: {summary: summary(box.querySelector(r.summary)), blocks: blocks},
            found: entries.length, text: textOf(box).slice(0, MAX_TEXT)};
  }

  /* What a capture may carry on, rebuilt field by field wherever it crosses a boundary (the background, the
     Parseh tab's content script): strings and whole numbers of the shape above, cut to their limits;
     anything else is dropped. */
  var FIELDS = ['key', 'dictionary', 'headword', 'pron', 'source', 'pos'];
  function str(x, n) { return typeof x === 'string' ? x.slice(0, n) : ''; }
  function whole(x) { return typeof x === 'number' && isFinite(x) && x >= 0 && Math.floor(x) === x ? x : 0; }
  function clean(c) {
    if (!c || typeof c !== 'object') return null;
    var s = c.summary && typeof c.summary === 'object' ? {shown: whole(c.summary.shown), total: whole(c.summary.total)} : null;
    var blocks = Array.isArray(c.blocks) ? c.blocks.slice(0, MAX_BLOCKS).map(function (b) {
      b = b && typeof b === 'object' ? b : {};
      var o = {};
      FIELDS.forEach(function (k) { o[k] = str(b[k], 2000); });
      o.body = str(b.body, MAX_CAPTURE);
      return o;
    }) : [];
    return {summary: s, blocks: blocks};
  }
  function size(x) { return JSON.stringify(x).length; }
  var ROOM = 64;          // kept free under MAX_CAPTURE for the truncated mark
  /* The capture the door posts, in the seam's one shape:
       {state: 'entry' | 'absent' | 'unreadable', source, word, url, content: null | clean()'s shape,
        truncated?: {kept, of}}
     ONE BEHAVIOUR with the app (the coordinator, 2026-12-25): whole blocks only, in order, while the whole
     stays under MAX_CAPTURE characters of its JSON; nothing is ever cut inside a block.  Where blocks were
     left out -- past the size, or past the MAX_BLOCKS a page may give (`found`, the entries on the page) --
     the capture says `truncated: {kept, of}`, and the door says "Parseh read the first n of m entries".  A
     first block over the limit is the one case that answers 'unreadable' (no content).  The site's own
     summary is left as the site says it.  Null where the word, the site or the address is not right. */
  function answer(key, w, url, state, content, found) {
    var r = site(key), v = word(w);
    if (!r || v === null || siteOf(url) !== r.key) return null;
    if (state !== 'entry' && state !== 'absent' && state !== 'unreadable') return null;
    var cap = {state: state, source: r.key, word: v, url: String(url).slice(0, 2000), content: null};
    if (state !== 'entry') return cap;
    var c = clean(content) || {summary: null, blocks: []};
    var of = Math.max(c.blocks.length, whole(found));
    cap.content = {summary: c.summary, blocks: []};
    for (var i = 0; i < c.blocks.length; i++) {
      cap.content.blocks.push(c.blocks[i]);
      if (size(cap) >= MAX_CAPTURE - ROOM) { cap.content.blocks.pop(); break; }
    }
    var kept = cap.content.blocks.length;
    if (!kept && c.blocks.length) return {state: 'unreadable', source: r.key, word: v, url: cap.url, content: null};
    if (kept < of) cap.truncated = {kept: kept, of: of};
    return cap;
  }
  // a capture that came across a boundary, rebuilt: the same checks again; a truncated mark is kept only
  // where it adds up (kept is the number of blocks it carries, of is more)
  function cleanCapture(c) {
    if (!c || typeof c !== 'object') return null;
    var t = c.truncated, n = c.content && Array.isArray(c.content.blocks) ? c.content.blocks.length : -1;
    var found = t && typeof t === 'object' && whole(t.kept) === n && t.kept === n && whole(t.of) > n ? t.of : 0;
    return answer(c.source, c.word, c.url, c.state, c.content, found);
  }

  root.ParsehLinkSites = {
    SITES: SITES, site: site, word: word, validId: validId, address: address, siteOf: siteOf,
    sameAsked: sameAsked, capture: capture, clean: clean, answer: answer, cleanCapture: cleanCapture,
    MAX_CAPTURE: MAX_CAPTURE
  };
})();

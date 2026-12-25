// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- the dictionary sites it may read (a0.8.7), as DATA, and the one reading of such a page.

   Loaded in the background (to build the one address a press asks for, and to tell the site's pages from any
   other) and in the dictionary tab's content script (dict.js, to read the page once).  It defines one global,
   ParsehLinkSites, and touches nothing: no request, no storage, no cookie, nothing written to any page.

   A ROW says everything that is the site's own: its key, the origin and the manifest's match, the address of
   a word's page ({word} is the word, percent-encoded), and how its page is read -- the main content, the
   container whose parts say "entry" or "no entry", the parts of an entry, its body (the long text first, the
   short one where there is no long one), and the mark that parts its senses.  A page that shows neither an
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
      main: '.main-content',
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
      sep: '||'
    }
  ];

  var MAX_WORD = 64, MAX_TEXT = 500000, MAX_BLOCKS = 100, MAX_SENSES = 400, MAX_SENSE = 50000;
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
  // a body's senses: its text, parted at every element whose whole text is the row's mark
  function senses(body, sep) {
    var out = [], cur = '';
    function walk(node) {
      for (var n = node.firstChild; n; n = n.nextSibling) {
        if (n.nodeType === 3) cur += n.nodeValue;
        else if (n.nodeType === 1) {
          if (plain(n.textContent) === sep) { out.push(cur); cur = ''; }
          else if (n.firstChild && n.querySelector && hasSep(n, sep)) walk(n);
          else cur += ' ' + n.textContent + ' ';
        }
      }
    }
    walk(body);
    out.push(cur);
    return out.map(function (s) { return plain(s).slice(0, MAX_SENSE); })
              .filter(function (s) { return s; }).slice(0, MAX_SENSES);
  }
  function hasSep(el, sep) {
    var all = el.querySelectorAll('*');
    for (var i = 0; i < all.length; i++) if (plain(all[i].textContent) === sep) return true;
    return false;
  }
  function block(el, r) {
    var b = {};
    Object.keys(r.fields).forEach(function (k) { b[k] = textOf(el.querySelector(r.fields[k])); });
    var body = null;
    for (var i = 0; i < r.body.length && !body; i++) body = el.querySelector(r.body[i]);
    b.senses = body ? senses(body, r.sep) : [];
    return b;
  }

  /* THE READING.  {state: 'entry', content} | {state: 'none', content: null} | {state: 'wait'}.
     content = {summary: {shown, total} | null, text, blocks: [{dictionary, headword, pron, source, pos,
     senses: [text...]}]}: text only -- no link, no markup, nothing of the page outside its main content. */
  function capture(doc, key) {
    var r = site(key);
    if (!r || !doc || !doc.querySelector) return {state: 'wait'};
    var box = doc.querySelector(r.container);
    if (!box) return {state: 'wait'};
    var entries = box.querySelectorAll(r.entry);
    if (!entries.length) return box.querySelector(r.none) ? {state: 'none', content: null} : {state: 'wait'};
    var blocks = [];
    for (var i = 0; i < entries.length && i < MAX_BLOCKS; i++) blocks.push(block(entries[i], r));
    var main = doc.querySelector(r.main) || box;
    return {state: 'entry', content: {
      summary: summary(box.querySelector(r.summary)),
      text: textOf(main).slice(0, MAX_TEXT),
      blocks: blocks
    }};
  }

  /* What a capture may carry on, rebuilt field by field wherever it crosses a boundary (the background, the
     Parseh tab's content script): strings and whole numbers of the shape above, cut to their limits;
     anything else is dropped. */
  function str(x, n) { return typeof x === 'string' ? x.slice(0, n) : ''; }
  function whole(x) { return typeof x === 'number' && isFinite(x) && x >= 0 && Math.floor(x) === x ? x : 0; }
  function clean(c) {
    if (!c || typeof c !== 'object') return null;
    var s = c.summary && typeof c.summary === 'object' ? {shown: whole(c.summary.shown), total: whole(c.summary.total)} : null;
    var blocks = Array.isArray(c.blocks) ? c.blocks.slice(0, MAX_BLOCKS).map(function (b) {
      b = b && typeof b === 'object' ? b : {};
      return {
        dictionary: str(b.dictionary, 2000), headword: str(b.headword, 2000), pron: str(b.pron, 2000),
        source: str(b.source, 2000), pos: str(b.pos, 2000),
        senses: Array.isArray(b.senses) ? b.senses.slice(0, MAX_SENSES).map(function (x) { return str(x, MAX_SENSE); })
                                                 .filter(function (x) { return x; }) : []
      };
    }) : [];
    return {summary: s, text: str(c.text, MAX_TEXT), blocks: blocks};
  }

  root.ParsehLinkSites = {
    SITES: SITES, site: site, word: word, validId: validId, address: address, siteOf: siteOf,
    sameAsked: sameAsked, capture: capture, clean: clean
  };
})();

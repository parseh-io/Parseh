// SPDX-License-Identifier: GPL-3.0-or-later
/* lib/dictlink.js -- OPEN IN THE DICTIONARY (a0.8.7): the one piece every panel makes the control with.
   Loaded by lib/parseh.js beside it (the readers, the player) and by the Words door's study page, which has the
   studio's scripts and not lib/parseh.js: window.ParsehDictLink {seek, href, el, html, sheet, MAX, TEXT}. */
(function () {
  'use strict';
  if (window.ParsehDictLink) return;
  /* A WORD OF A TEXT, OPENED IN THE DICTIONARY DOOR (a0.8.7, the owner 2026-12-26: "I like this, do it now").
     One control of its own under a word's row in the reader's and the player's dictionary panel and in the Words
     door's cloud, "Open in the Dictionary", whose address carries the word as the text writes it and its sentence,
     so the door can pick the homograph the sentence means:
         /dictionary/<code>/?q=<the word>&s=<its sentence, plain text>&at=<the word's first character in s>
     `at` counts Unicode code points (Array.from), not UTF-16 units: an emoji before the word is one.  A sentence
     longer than MAX code points is cut around the word, at a space where one is near; a word the sentence does
     not hold (a normalised form) goes with the sentence and no `at`.  The address is Parseh's own server's: the
     sentence goes nowhere else.  On a computer it opens in a new tab, as the reader's other doors do, so the text
     and a video stay where they are; in the app mode, which has no tabs, in a sheet over the page, the door in a
     frame, closed by its ← or by the app's Back (ParsehPage.pushBack), the text and the video under it as they were.
     The sheet's frame adds frame=sheet, on which the door puts its own bar away (the coordinator's ruling).
       dictLink.seek(s, parts, from)  each part found in s in order from `from` -> [UTF-16 index, or -1]
       dictLink.href(o)               {code, word, sentence, at (UTF-16 index in sentence), variety (its key), extra}
                                      a compound: word = its headword, pieces = [[at, len], ...] in CODE POINTS of
                                      sentence (lookup.in_context's own), no at
       dictLink.el(o) / .html(o)      the control, as an element or as HTML */
  var DICTLINK_MAX = 600;
  function dlSeek(s, parts, from) {
    var out = [], at = from || 0;
    for (var i = 0; i < parts.length; i++) {
      var p = parts[i], k = p ? String(s).indexOf(p, at) : -1;
      out.push(k);
      if (k >= 0) at = k + p.length;
    }
    return out;
  }
  // the part of a sentence sent: all of it up to MAX code points, else MAX of them around [a, a + n), cut at a space
  // where one is near, never into [a, a + n) -> [start, end) in code points; a run longer than MAX is not cut into
  function dlWindow(A, a, n) {
    var s0 = 0, s1 = A.length, i;
    if (A.length <= DICTLINK_MAX) return [s0, s1];
    if (n >= DICTLINK_MAX) return [a, a + n];
    s0 = Math.max(0, Math.min(a - Math.floor((DICTLINK_MAX - n) / 2), A.length - DICTLINK_MAX));
    if (s0 > a) s0 = a;
    s1 = Math.min(A.length, s0 + DICTLINK_MAX);
    if (s0 > 0) for (i = s0; i < Math.min(a, s0 + 40); i++) if (/\s/.test(A[i])) { s0 = i + 1; break; }
    if (s1 < A.length) for (i = s1 - 1; i > Math.max(a + n, s1 - 40); i--) if (/\s/.test(A[i])) { s1 = i; break; }
    return [s0, s1];
  }
  // a compound's pieces, [[at, len], ...] in code points of the sentence: 1 to 8, in order, apart, inside it; else null
  function dlPieces(ps, len) {
    if (!Array.isArray(ps) || !ps.length || ps.length > 8) return null;
    var out = [], end = 0;
    for (var k = 0; k < ps.length; k++) {
      var p = ps[k], a = p && +p[0], n = p && +p[1];
      if (!(a >= end) || !(n > 0) || a + n > len || a !== Math.floor(a) || n !== Math.floor(n)) return null;
      out.push([a, n]);
      end = a + n;
    }
    return out;
  }
  function dlHref(o) {
    var word = String(o.word || ''), sentence = String(o.sentence || ''), at = o.at;
    // the punctuation a row's word may carry at either end (سلام، , «کتاب») is not the word: the door is asked the word
    var lead = (word.match(/^[\p{P}\s]+/u) || [''])[0], tail = (word.match(/[\p{P}\s]+$/u) || [''])[0];
    if (lead.length + tail.length < word.length) {
      word = word.slice(lead.length, word.length - tail.length);
      if (typeof at === 'number' && at >= 0) at += lead.length;
    }
    var q = '?q=' + encodeURIComponent(word);
    var A = Array.from(sentence), ps = dlPieces(o.pieces, A.length);
    if (sentence && ps) {
      // A COMPOUND (an entry of several words: هیچ‌جا over هیچ جایِ, rufe … an): q is its headword as the dictionary
      // heads it, and `pieces` says where its words stand in s, in code points; no `at` (the door ignores it)
      var e = ps[ps.length - 1][0] + ps[ps.length - 1][1];
      // pieces spanning more than MAX: no sentence at all (the door would drop it); else every piece inside what is sent
      var w = e - ps[0][0] <= DICTLINK_MAX ? dlWindow(A, ps[0][0], e - ps[0][0]) : null;
      if (w && w[0] <= ps[0][0] && w[1] >= e) {
        q += '&s=' + encodeURIComponent(A.slice(w[0], w[1]).join('')) + '&pieces=' +
             ps.map(function (p) { return (p[0] - w[0]) + ':' + p[1]; }).join(',');
      }
    } else if (o.pieces) {
      // pieces that are not the compound's (out of order, past the end): its headword alone, never a search for it in s
    } else if (sentence && typeof at === 'number' && at >= 0 && word && sentence.substr(at, word.length) === word) {
      var a = Array.from(sentence.slice(0, at)).length, n = Array.from(word).length, ww = dlWindow(A, a, n);
      q += '&s=' + encodeURIComponent(A.slice(ww[0], ww[1]).join('')) + '&at=' + (a - ww[0]);
    } else if (sentence) {
      q += '&s=' + encodeURIComponent(A.slice(0, DICTLINK_MAX).join(''));
    }
    // a text in a variety (Arabic's dialects): the door puts that variety's sections first; its key as the registry names it
    if (o.variety) q += '&variety=' + encodeURIComponent(o.variety);
    var extra = o.extra || {};
    Object.keys(extra).forEach(function (k) { if (extra[k]) q += '&' + encodeURIComponent(k) + '=' + encodeURIComponent(extra[k]); });
    // the door's page is the language's (/dictionary/ar-egy/ is no page): the variety goes as its own parameter
    return '/dictionary/' + encodeURIComponent(String(o.code || '').split(/[.\-_]/)[0]) + '/' + q;
  }
  var DL_TEXT = 'Open in the Dictionary';
  var DL_TITLE = 'This word in Parseh\u2019s Dictionary, with its sentence, so the Dictionary can tell which word it is';
  function dlApp() { return !!document.documentElement.getAttribute('data-app'); }
  function dlStyle() {
    if (document.getElementById('pz-dictlink-css')) return;
    var st = document.createElement('style');
    st.id = 'pz-dictlink-css';
    st.textContent =
      '.pz-dictlink{display:inline-block;margin:.25em 0 .1em;font-size:.88em;color:var(--link,var(--accent,#a0144f));' +
      'text-decoration:underline;text-underline-offset:2px}' +
      // A FINGER'S TARGET ON A PHONE AND IN THE APP (48 px), ON A LINE OF 32: the link stood on a row of its own,
      // 48 px and more under every word of a phrase, and a phrase of two words made the phone's dictionary sheet 108 px
      // taller than a0.8.6's -- enough to cover the phrase tapped under a pinned video (tests/smart/page/reader-clouds.mjs).  The
      // row is 32 px; the tap reaches 8 px above and below it, through a transparent ::after, to a full 48
      'html[data-mode=mobile] .pz-dictlink,html[data-app] .pz-dictlink{display:inline-flex;align-items:center;' +
      'position:relative;min-height:32px;padding:0 4px;margin:0}' +
      'html[data-mode=mobile] .pz-dictlink::after,html[data-app] .pz-dictlink::after{content:"";position:absolute;' +
      'left:-4px;right:-4px;top:-8px;bottom:-8px}' +
      '.pz-dlsheet{position:fixed;inset:0;z-index:2147483000;display:flex;flex-direction:column;' +
      'background:var(--bg,#fff);color:var(--ink,#222)}' +
      '.pz-dlbar{display:flex;align-items:center;gap:8px;min-height:56px;padding:0 8px;' +
      'padding-top:var(--app-inset-top,0px);border-bottom:1px solid var(--rule,#ccc)}' +
      '.pz-dlback{min-height:48px;min-width:48px;padding:0 12px;font:inherit;font-size:16px;background:none;' +
      'border:0;color:inherit;cursor:pointer}' +
      '.pz-dlsheet iframe{flex:1 1 auto;width:100%;border:0;background:var(--bg,#fff)}';
    (document.head || document.documentElement).appendChild(st);
  }
  function dlEl(o) {
    dlStyle();
    var a = document.createElement('a');
    a.className = 'pz-dictlink';
    a.setAttribute('data-pz-dictlink', '');
    a.setAttribute('lang', 'en');
    a.setAttribute('dir', 'ltr');
    a.href = dlHref(o);
    a.title = DL_TITLE;
    a.textContent = DL_TEXT;
    if (!dlApp()) { a.target = '_blank'; a.rel = 'noopener'; }
    return a;
  }
  function dlHtml(o) { var d = document.createElement('div'); d.appendChild(dlEl(o)); return d.innerHTML; }
  // in the app: the door in a sheet over the page; the page is told first (the player pauses its video)
  var dlOpen = null;
  function dlSheet(href) {
    if (dlOpen) dlOpen.close();
    try { window.dispatchEvent(new CustomEvent('parseh:dictlink', {detail: {href: href}})); } catch (e) {}
    var back = document.createElement('div');
    back.className = 'pz-dlsheet';
    back.setAttribute('role', 'dialog');
    back.setAttribute('aria-modal', 'true');
    back.setAttribute('aria-label', 'The Dictionary');
    back.setAttribute('lang', 'en');
    back.setAttribute('dir', 'ltr');
    var bar = document.createElement('div');
    bar.className = 'pz-dlbar';
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'pz-dlback';
    b.setAttribute('data-pz-dlback', '');
    b.textContent = '\u2190 Back to the text';
    bar.appendChild(b);
    var f = document.createElement('iframe');
    // frame=sheet: the door puts its own bar away (the sheet's ← is the way back) and keeps it on its links
    f.src = href + (href.indexOf('?') >= 0 ? '&' : '?') + 'frame=sheet';
    f.title = 'The Dictionary';
    back.appendChild(bar);
    back.appendChild(f);
    document.body.appendChild(back);
    var fn = null, me = {close: function (how) {
      if (!back.parentNode) return;
      back.remove();
      if (dlOpen === me) dlOpen = null;
      if (how !== 'back' && fn && window.ParsehPage && ParsehPage.popBack) ParsehPage.popBack(fn);
    }};
    if (window.ParsehPage && ParsehPage.pushBack) fn = ParsehPage.pushBack(function () { me.close('back'); return true; });
    b.addEventListener('click', function () { me.close(); });
    dlOpen = me;
    b.focus();
    return me;
  }
  document.addEventListener('click', function (e) {
    var a = e.target && e.target.closest && e.target.closest('a[data-pz-dictlink]');
    if (!a || !dlApp() || e.defaultPrevented) return;
    e.preventDefault();
    e.stopPropagation();
    dlSheet(a.getAttribute('href'));
  }, true);
  window.ParsehDictLink = {seek: dlSeek, href: dlHref, el: dlEl, html: dlHtml, sheet: dlSheet, MAX: DICTLINK_MAX, TEXT: DL_TEXT};

  /* A BOOK BUILT BEFORE a0.8.7 (the Dictionary lane asked, 2026-12-26).  A reader's own page script (lib/tex2html.py
     dictFill) puts the link under each word; a reader built earlier has no such call, and this file is loaded from
     Parseh at view time (lib/parseh.js), so it gives that reader the link itself: each word row of its panel (the
     cloud, and the phone's sheet) that has none gets one, as dictFill makes it -- the word as the row heads it, the
     sentence its chunk stands in, where the word is found there from where the chunk starts.  A compound's own row is
     left as it was: an old page does not hold its pieces.  A reader built since does it itself and is not touched. */
  function dlOldReader() {
    try {
      return typeof dictFill === 'function' && !/ParsehDictLink/.test(String(dictFill)) &&     // eslint-disable-line no-undef
             typeof chunkCtx === 'function' && typeof cloudC === 'number' && typeof SRC !== 'undefined' &&  // eslint-disable-line no-undef
             typeof LANG === 'object' && LANG && LANG.code;                                    // eslint-disable-line no-undef
    } catch (_e) { return false; }
  }
  function dlFillOld() {
    /* global dictFill, chunkCtx, cloudC, SRC, LANG */
    var boxes = document.querySelectorAll('#cloud .ddict, .m-dsheet .ddict');
    for (var b = 0; b < boxes.length; b++) {
      var rows = Array.prototype.filter.call(boxes[b].children, function (r) {
        return r.classList.contains('dw') && !r.classList.contains('dcpd') && !r.querySelector('.pz-dictlink');
      });
      if (!rows.length || cloudC < 0) continue;
      var ctx = chunkCtx(cloudC) || {}, sentence = ctx.sentence || '';
      if (!sentence) continue;
      var start = typeof ctx.start === 'number' ? ctx.start : Math.max(0, sentence.indexOf((SRC[cloudC] || [])[1] || ''));
      var words = rows.map(function (r) {
        var h = r.querySelector('.dwd');
        return ((h && h.firstChild && h.firstChild.textContent) || '').trim();
      });
      var at = dlSeek(sentence, words, start);
      rows.forEach(function (r, k) {
        if (words[k]) r.appendChild(dlEl({code: LANG.code, word: words[k], sentence: sentence, at: at[k], variety: ''}));
      });
    }
  }
  function dlWatchOld() {
    if (!dlOldReader() || !document.body) return;
    new MutationObserver(dlFillOld).observe(document.body, {childList: true, subtree: true});
    dlFillOld();
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', dlWatchOld);
  else dlWatchOld();
})();

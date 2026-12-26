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
  function dlHref(o) {
    var word = String(o.word || ''), sentence = String(o.sentence || ''), at = o.at;
    // the punctuation a row's word may carry at either end (سلام، , «کتاب») is not the word: the door is asked the word
    var lead = (word.match(/^[\p{P}\s]+/u) || [''])[0], tail = (word.match(/[\p{P}\s]+$/u) || [''])[0];
    if (lead.length + tail.length < word.length) {
      word = word.slice(lead.length, word.length - tail.length);
      if (typeof at === 'number' && at >= 0) at += lead.length;
    }
    var q = '?q=' + encodeURIComponent(word);
    var A = Array.from(sentence);
    if (sentence && typeof at === 'number' && at >= 0 && word && sentence.substr(at, word.length) === word) {
      var a = Array.from(sentence.slice(0, at)).length, n = Array.from(word).length, s0 = 0, s1 = A.length;
      if (A.length > DICTLINK_MAX) {
        s0 = Math.max(0, Math.min(a - Math.floor((DICTLINK_MAX - n) / 2), A.length - DICTLINK_MAX));
        if (s0 > a) s0 = a;
        s1 = Math.min(A.length, s0 + DICTLINK_MAX);
        // the cut at a space where one is near, never into the word
        var i;
        if (s0 > 0) for (i = s0; i < Math.min(a, s0 + 40); i++) if (/\s/.test(A[i])) { s0 = i + 1; break; }
        if (s1 < A.length) for (i = s1 - 1; i > Math.max(a + n, s1 - 40); i--) if (/\s/.test(A[i])) { s1 = i; break; }
      }
      q += '&s=' + encodeURIComponent(A.slice(s0, s1).join('')) + '&at=' + (a - s0);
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
      '.pz-dictlink{display:inline-block;margin:.25em 0 .1em;font-size:.88em;color:var(--accent,#a0144f);' +
      'text-decoration:underline;text-underline-offset:2px}' +
      // a finger's target on a phone and in the app (48 px)
      'html[data-mode=mobile] .pz-dictlink,html[data-app] .pz-dictlink{display:inline-flex;align-items:center;' +
      'min-height:48px;padding:0 4px;margin:0}' +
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
})();

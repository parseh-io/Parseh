// SPDX-License-Identifier: GPL-3.0-or-later
/* "Get it from <computer>": an own-language dictionary copied from a paired computer, beside Get (a0.8.7,
 * docs/dictionary.md "A copy from a paired computer"; lib/owncopy.py does the copy).
 *
 * Loaded by the two pages that list those dictionaries -- Settings -> Reading help on a computer
 * (lib/lookuppage.py, rows [data-row="own:<key>"]) and in the app (lib/appsettings.js, rows
 * [data-item="own:<key>"]) -- it adds, under each such row, what each reachable paired computer holds:
 *   - "Get it from <computer> · <size>" (or "Update from <computer>" where its copy is newer), which asks first,
 *     in the row: the size to copy and the room this device has, then Copy / Not now;
 *   - a copy under way: how far, from whom, and Stop; a cut one: how far it got, and Continue;
 *   - why a computer's copy cannot be taken, in words (built by older rules...);
 *   - where the file is here: "Update: the source has a newer one" / "Update: <computer> has a newer one".
 * The pages redraw their rows; the marks are drawn again on each redraw from what was asked last.
 */
(function () {
  'use strict';
  if (window.ParsehOwnCopy) return;                         // loaded once, whoever loads it
  window.ParsehOwnCopy = true;
  var SEL = '[data-item^="own:"], [data-row^="own:"]';
  var KNOWN = {}, ASKED = {}, COPYING = {}, FREE = null, OPEN = {}, TIMER = null;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function size(n) {
    if (window.ParsehSize) return window.ParsehSize(n);
    n = Number(n) || 0;
    return n < 1e6 ? Math.max(1, Math.round(n / 1e3)) + ' KB' : n < 1e9 ? Math.round(n / 1e6) + ' MB' : (n / 1e9).toFixed(1) + ' GB';
  }
  function getJ(u) { return fetch(u, {cache: 'no-store'}).then(function (r) { return r.json(); }); }
  function postJ(u, b) {
    return fetch(u, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b || {})})
      .then(function (r) { return r.json(); });
  }
  function keyOf(row) {
    var v = row.getAttribute('data-item') || row.getAttribute('data-row') || '';
    return v.slice(4);
  }
  // the room on this device: the app's own number where it has one (ParsehApp.freeSpace), else the server's
  function free() {
    try {
      if (window.ParsehApp && typeof window.ParsehApp.freeSpace === 'function') {
        var f = Number(window.ParsehApp.freeSpace());
        if (f >= 0) return f;
      }
    } catch (_) { /* below */ }
    return FREE;
  }

  function ask(code) {
    if (ASKED[code]) return;
    ASKED[code] = true;
    getJ('/dictionary/api/copies?lang=' + encodeURIComponent(code)).then(function (j) {
      if (!j || !j.ok) return;
      Object.keys(j.keys || {}).forEach(function (k) { KNOWN[k] = j.keys[k]; });
      if (j.free != null) FREE = j.free;
      COPYING = j.copying || COPYING;
      drawAll();
      follow();
    }, function () { ASKED[code] = false; });
  }

  function follow() {
    var busy = Object.keys(COPYING).some(function (k) { return /^(asking|copying|checking)$/.test(COPYING[k].state); });
    clearTimeout(TIMER);
    if (!busy) return;
    TIMER = setTimeout(function () {
      getJ('/dictionary/api/copying').then(function (j) {
        var before = COPYING;
        COPYING = (j && j.copying) || {};
        var done = Object.keys(COPYING).some(function (k) {
          return COPYING[k].state === 'done' && (before[k] || {}).state !== 'done';
        });
        if (done) return location.reload();                  // the row is the page's: it says the file is here
        drawAll();
        follow();
      }, follow);
    }, 1000);
  }

  function lines(key) {
    var K = KNOWN[key], C = COPYING[key], h = '';
    if (C && C.state !== 'done') {
      var busy = /^(asking|copying|checking)$/.test(C.state);
      var pc = C.size ? Math.min(100, Math.round(100 * (C.done || 0) / C.size)) : 0;
      h += '<div class="oc-line' + (C.state === 'refused' ? ' oc-warn' : '') + '" data-oc-state="' + esc(C.state) + '">' +
        '<span class="oc-said">' + esc(C.said || '') + '</span>' +
        (busy && C.size ? '<span class="oc-bar"><span style="width:' + pc + '%"></span></span>' : '') +
        (busy ? '<button type="button" class="oc-btn" data-oc-stop="' + esc(key) + '">Stop</button>' : '') +
        (C.state === 'stopped' ? '<button type="button" class="oc-btn oc-go" data-oc-from="' + esc(C.computer) +
          '" data-oc-size="' + (C.size || 0) + '" data-oc-name="' + esc(C.name) + '" data-oc-cont>Continue from ' +
          esc(C.name) + '</button>' : '') + '</div>';
      if (busy) return h;
    }
    if (!K) return h;
    if (K.have && K.source_newer) h += '<div class="oc-line oc-dim" data-oc-update="source">Update: the source has a newer one.</div>';
    (K.from || []).forEach(function (f) {
      if (f.refused) {
        h += '<div class="oc-line oc-dim" data-oc-refused="' + esc(f.id) + '">' + esc(f.refused) + '</div>';
        return;
      }
      if (K.have && !f.newer) return;                       // the same or older there: nothing to take
      if (C && C.state === 'stopped' && C.computer === f.id) return;   // its Continue is above
      if (K.have) h += '<div class="oc-line oc-dim" data-oc-update="' + esc(f.id) + '">Update: ' + esc(f.name) +
        ' has a newer one.</div>';
      if (OPEN[key] === f.id) {
        var room = free();
        var fits = room == null || room >= f.size;
        h += '<div class="oc-ask" data-oc-ask="' + esc(f.id) + '"><span>' +
          '<b>' + size(f.size) + '</b> will be copied from ' + esc(f.name) + '. ' +
          (room == null ? '' : 'This device has ' + size(room) + ' free' + (fits ? '.' : ', not enough: make room first.')) +
          '</span>' + (fits ? '<button type="button" class="oc-btn oc-go" data-oc-yes="' + esc(f.id) + '">Copy</button>' : '') +
          '<button type="button" class="oc-btn" data-oc-no>Not now</button></div>';
        return;
      }
      h += '<div class="oc-line"><button type="button" class="oc-btn" data-oc-from="' + esc(f.id) + '">' +
        (K.have ? 'Update from ' : 'Get it from ') + esc(f.name) + ' · ' + size(f.size) + '</button></div>';
    });
    return h;
  }

  function draw(row) {
    var key = keyOf(row);
    if (!key) return;
    ask(key.split('.')[0]);
    var box = row.querySelector(':scope > .oc');
    var h = lines(key);
    if (!h) { if (box) box.remove(); return; }
    if (!box) {
      box = document.createElement('div');
      box.className = 'oc';
      box.setAttribute('data-owncopy', key);
      row.appendChild(box);
    }
    if (box.getAttribute('data-h') !== h) {
      box.innerHTML = h;
      box.setAttribute('data-h', h);
    }
  }
  function drawAll() { Array.prototype.forEach.call(document.querySelectorAll(SEL), draw); }

  document.addEventListener('click', function (e) {
    var t = e.target.closest && e.target.closest('[data-oc-from], [data-oc-yes], [data-oc-no], [data-oc-stop]');
    if (!t) return;
    var box = t.closest('[data-owncopy]');
    var key = box && box.getAttribute('data-owncopy');
    if (!key) return;
    e.preventDefault();
    if (t.hasAttribute('data-oc-stop')) {
      postJ('/dictionary/api/stop', {key: key}).then(function (j) { COPYING = j.copying || COPYING; drawAll(); follow(); });
      return;
    }
    if (t.hasAttribute('data-oc-no')) { delete OPEN[key]; return drawAll(); }
    if (t.hasAttribute('data-oc-from') && !t.hasAttribute('data-oc-cont')) { OPEN[key] = t.getAttribute('data-oc-from'); return drawAll(); }
    var pc = t.getAttribute('data-oc-yes') || t.getAttribute('data-oc-from');
    delete OPEN[key];
    postJ('/dictionary/api/copy', {key: key, computer: pc}).then(function (j) {
      if (j.copying) COPYING = j.copying;
      else COPYING[key] = {state: 'refused', said: j.said || j.error || 'Refused'};
      drawAll();
      follow();
    });
  });

  var css = document.createElement('style');
  css.textContent =
    '.oc{margin:4px 0 2px;font-size:.92em}' +
    '.oc-line,.oc-ask{display:flex;flex-wrap:wrap;align-items:center;gap:6px 10px;margin:4px 0}' +
    '.oc-dim{color:var(--dim,#6b5f65)}.oc-warn{color:var(--warn-ink,var(--warn,#b3261e))}' +
    '.oc-ask{padding:8px 10px;border:1px solid var(--rule,#e3d9dd);border-radius:10px}' +
    '.oc-btn{font:inherit;padding:4px 12px;border-radius:14px;border:1px solid var(--rule,#d8ccd1);' +
    'background:transparent;color:var(--ink,inherit);cursor:pointer;min-height:32px}' +
    // the kit's primary on a device, the page's accent on a computer: the same pair of colours as Get beside it
    '.oc-go{background:var(--dk-accent,var(--accent,#be3455));border-color:var(--dk-accent,var(--accent,#be3455));' +
    'color:var(--dk-accent-fg,var(--accent-fg,#fff))}' +
    '.oc-bar{flex:1 1 120px;height:6px;border-radius:3px;background:var(--rule,#e3d9dd);overflow:hidden;min-width:80px}' +
    '.oc-bar>span{display:block;height:100%;background:var(--dk-accent,var(--accent,#be3455))}';
  document.head.appendChild(css);

  var mo = new MutationObserver(function (ms) {
    if (ms.some(function (m) { return !(m.target.closest && m.target.closest('.oc')); })) drawAll();
  });
  function start() { mo.observe(document.body, {childList: true, subtree: true}); drawAll(); }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();

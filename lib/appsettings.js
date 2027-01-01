// SPDX-License-Identifier: GPL-3.0-or-later
/* SETTINGS IN THE APP, the page's side (a0.7.1, lane 3A; lib/appsettings.py draws the page, docs/app-ui.md
   "Settings (3A)" is the design the owner agreed on 2026-11-25).

   Pane a is the list of sections, pane b the open one (Devkit.panes, two side by side on a tablet sideways and on a
   tablet upright from 720 px, decision 1).  Each section is drawn when it is first opened and drawn again on
   `parseh:resume` (the app back from the background: a sync or a job may have changed it).  Every action goes
   through the routes the computer's own Settings pages use, or lib/appsettings.py's API, and every file in or out
   through window.ParsehBridge: saveUrl for a backup (never its bytes through the page), share for a small file,
   pickFile for a file coming in, freeSpace before anything is downloaded (decision 6). */
(function () {
  'use strict';
  function start() {
    var K = window.Devkit, B = window.ParsehBridge;
    if (!K || !B || window.__appSettings) return;
    var $ = function (s, r) { return (r || document).querySelector(s); };
    var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
    var box = $('#as-panes'), host = $('#as-sections');
    var A = B.app();
    var S = window.__appSettings = {drawn: {}, open: null};

    /* ---------------------------------------------------------------- small things */
    function esc(s) {
      return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
        return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
      });
    }
    function size(n) {
      if (n == null || isNaN(n)) return '';
      n = Number(n);
      if (n < 1000) return 'under 1 KB';
      if (n < 1e6) return Math.max(1, Math.round(n / 1e3)) + ' KB';
      if (n < 1e9) return Math.round(n / 1e6) + ' MB';
      return (n / 1e9).toFixed(1) + ' GB';
    }
    function el(html) { var d = document.createElement('div'); d.innerHTML = html.trim(); return d.firstElementChild; }
    function frag(html) { var d = document.createElement('div'); d.innerHTML = html; return d; }
    function answer(r) {
      return r.text().then(function (t) {
        var j;
        try { j = JSON.parse(t); } catch (e) { j = {ok: r.ok, text: t}; }
        if (!r.ok || j.ok === false) throw new Error(j.error || ('the answer was ' + r.status));
        return j;
      });
    }
    // what a page FOLLOWS (a walk, a count, a download) goes on though one answer does not come: asked for again after
    // this, for as long as it is on the page (as lib/words.js follows a download)
    var RETRY = 4000;
    function getJ(u) { return fetch(u, {credentials: 'same-origin'}).then(answer); }
    function postJ(u, body) {
      return fetch(u, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                       body: JSON.stringify(body || {})}).then(answer);
    }
    function said(sec, text, bad) {
      var p = $('.as-said', sec);
      if (!p) return;
      p.textContent = text || '';
      p.classList.toggle('as-bad', !!bad);
      if (text) K.say(text);
    }
    // "Get translated sentences · English–Italian": a label's first word lowered for a sentence, never the names in it
    // nor a name that leads it (a0.8.3 phase 2, review-settings 4: "Get opus-mt's …", "· english–italian").  A name
    // is told by its shape, never by a list of names: a possessive (Somebody’s …), a word with more capitals or a
    // hyphen (ABC-DE), a pair of languages (A–B), or a word an arrow follows (A → B) is left as it is.
    function lowerFirst(t) {
      t = String(t || '');
      return /^[A-Z][a-z]+(?:\s|$)/.test(t) && !/^\S+\s+→/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t;
    }
    function btn(label, cls, attrs) {
      return '<button type="button" class="dk-btn' + (cls ? ' ' + cls : '') + '"' + (attrs || '') + '>' + label + '</button>';
    }
    // the room on the device (decision 6): {free, need, fits}
    function room(need) {
      return B.freeSpace().then(function (free) {
        return {free: free, need: need, fits: free == null || need == null || need <= free};
      }, function () { return {free: null, need: need, fits: true}; });
    }
    function roomLine(r) {
      if (r.free == null) return '';
      return r.fits ? 'This device has ' + size(r.free) + ' free.'
        : 'This device has ' + size(r.free) + ' free, and this needs ' + size(r.need) + '. Make room first: ' +
          'remove something under Reading help, or something you no longer read.';
    }

    /* ---------------------------------------------------------------- the panes and the list */
    var panes = K.panes(box, {labels: ['Settings', 'Section'], split: 34, twoFrom: 720});
    function rowSay(id, text, warn) {
      var r = $('[data-said="' + id + '"]');
      if (!r) return;
      r.textContent = text || '';
      r.classList.toggle('as-warn', !!warn);
    }
    function addressOf(id) { return '/m/settings/' + (id ? id + '/' : ''); }
    function open(id, quiet) {
      if (!DRAW[id]) id = 'devices';
      S.open = id;
      var sec = $('#as-' + id);
      if (!sec) {
        sec = el('<section class="as-sec" id="as-' + id + '" aria-labelledby="as-h-' + id + '">' +
          btn('&lsaquo; Settings', 'as-back', ' data-back') +
          '<h2 id="as-h-' + id + '">' + esc(NAMES[id]) + '</h2><div class="as-body"></div>' +
          '<p class="as-said" role="status"></p></section>');
        host.appendChild(sec);
        $('[data-back]', sec).addEventListener('click', function () { K.back(); });
      }
      $$('.as-sec', host).forEach(function (s) { s.classList.toggle('as-open', s === sec); });
      $$('.as-row[data-go]').forEach(function (r) { r.setAttribute('aria-current', String(r.getAttribute('data-go') === id)); });
      if (!quiet) panes.show('b');
      try { history.replaceState(history.state, '', addressOf(id)); } catch (e) {}
      if (!S.drawn[id]) { S.drawn[id] = true; DRAW[id](sec, $('.as-body', sec)); }
      if (panes.two()) $('[data-pane=b]', box).scrollTop = 0; else window.scrollTo(0, 0);
      return sec;
    }
    function redraw(id) {
      var sec = $('#as-' + id);
      if (sec && S.drawn[id]) DRAW[id](sec, $('.as-body', sec));
    }
    S.open_ = open;
    $$('.as-row[data-go]').forEach(function (r) {
      r.addEventListener('click', function (e) {
        e.preventDefault();
        open(r.getAttribute('data-go'));
      });
    });
    // back from a section to the list (where the two are not side by side): the kit's panes push it; the address
    // follows
    var wasShown = panes.shown();
    setInterval(function () {
      var now = panes.shown();
      if (now !== wasShown) {
        wasShown = now;
        if (now === 'a' && !panes.two()) try { history.replaceState(history.state, '', addressOf('')); } catch (e) {}
      }
    }, 200);
    function twoChanged() {
      if (panes.two() && !S.open) open('devices', true);
    }
    document.addEventListener('devkit:form', twoChanged);
    window.addEventListener('resize', twoChanged);

    /* ---------------------------------------------------------------- what the last launch knew (a0.8.0) */
    // lib/lastknown.py: the server writes the summary it last gave (and the size this device holds) into the page,
    // and the lines and the computers are drawn from it at once, faded and not tappable, until this launch's answers
    // replace them in the same places.  Never from it: a sync running now, or whether a computer can be reached.
    var KNOWN = (function () {
      try { return JSON.parse($('#parseh-last-known').textContent) || {}; } catch (e) { return {}; }
    })();
    function known(k) { return KNOWN[k] && KNOWN[k].answer; }
    function lastSync(s) {
      var ps = s.partners || [];
      if (!ps.length) return 'No computer is paired';
      var last = Math.max.apply(null, ps.map(function (p) { return Number(p.last_ok) || 0; }));
      return (ps.length === 1 ? ps[0].name : ps.length + ' computers') + (last ? ' · synced ' + when(last) : ' · not synced yet');
    }
    function stale(id, on) {
      var r = $('[data-said="' + id + '"]');
      if (r) { if (on) r.setAttribute('data-last-known', ''); else r.removeAttribute('data-last-known'); }
    }

    /* ---------------------------------------------------------------- the summary: the list's lines */
    function summaryKnown() {
      var s = known('settings-summary');
      if (!s || S.summary) return;
      rowSay('devices', lastSync(s));
      rowSay('backups', (s.backup && s.backup.said) || 'Never backed up', s.backup && s.backup.warn);
      rowSay('languages', 'The theme, the levels’ names');
      rowSay('prompts', 'Copy one into a chatbot app');
      rowSay('about', 'Parseh ' + s.version + ' · ' + appSaid().short);
      ['devices', 'backups'].forEach(function (id) { stale(id, true); });
      var h = known('settings-holds');
      if (h && h.total != null) { rowSay('holds', size(h.total) + ' here'); stale('holds', true); }
    }
    function summary() {
      return getJ('/m/settings/api/summary').then(function (s) {
        S.summary = s;
        ['devices', 'backups'].forEach(function (id) { stale(id, false); });
        rowSay('devices', s.sync || 'No computer is paired');
        rowSay('jobs', s.partners.length ? 'Nothing under way' : 'No computer is paired');
        if (s.partners.length) getJ('/__jobs/list').then(function (L) {
          var n = (L.jobs || []).filter(function (j) { return j.state === 'waiting' || j.state === 'taken'; }).length;
          rowSay('jobs', n ? n + ' under way' : 'Nothing under way');
        }, function () {});
        holdsLine();
        rowSay('backups', s.backup.said || 'Never backed up', s.backup.warn);
        // the start's walk of the shelves not over yet (a0.7.3): every line above is said now, and the backup's once
        // the walk has told what was made here
        if (s.pending) setTimeout(function again() {
          getJ('/m/settings/api/summary').then(function (t) {
            if (t.pending) { setTimeout(again, 2000); return; }
            S.summary = t;
            rowSay('backups', t.backup.said || 'Never backed up', t.backup.warn);
          }, function () { setTimeout(again, RETRY); });
        }, 2000);
        rowSay('languages', 'The theme, the levels’ names');
        rowSay('prompts', 'Copy one into a chatbot app');
        rowSay('about', 'Parseh ' + s.version + ' · ' + appSaid().short);
        return s;
      }).catch(function () {});
    }
    // review lane I, H1: ONE "free" number for this device -- the bridge's (ParsehApp.freeSpace(), else the server's
    // through B.freeSpace) -- and the list's line says what the section holds: "14 MB here · 17 GB free"
    function holdsLine() {
      return Promise.all([getJ('/m/settings/api/holds').catch(function () { return null; }), B.freeSpace()])
        .then(function (got) {
          var h = got[0], f = got[1], parts = [];
          if (h) parts.push(size(h.total) + ' here');
          if (f != null) parts.push(size(f) + ' free');
          rowSay('holds', parts.join(' · '));
          stale('holds', false);
        }).catch(function () {});
    }
    // A browser supplies no version, the launcher says exactly "launcher", and the shell gives its version name.
    function appSaid() {
      var v = String(B.version() || '');
      if (!v) return {short: 'in this browser', name: 'Where it runs', long: 'In this browser'};
      if (v !== 'launcher') return {short: 'the Android app ' + v, name: 'The Android app', long: v};
      return {short: 'in a test window', name: 'Where it runs',
              long: 'In a test window that stands in for the Android app (the launcher)'};
    }

    /* ================================================================ DEVICES */
    function drawDevices(sec, body) {
      body.innerHTML = '<p class="as-why" data-sync-why>Your books, videos, documents and decks stay the same here and ' +
        'on these computers. Parseh brings them up to date when it opens and when you tap <b>Sync now</b>.</p><div data-me></div><div data-partners></div><div data-bg></div><div data-mobile></div>' +
        '<div class="as-card" data-pair><h3>Pair a computer</h3>' +
        '<p class="as-why">On your computer: Settings &rarr; Devices &rarr; <b>Show a code</b>. Then here:</p>' +
        '<div class="dk-row" data-dkit>' + (A && A.scanCode ? btn('Scan its code', 'dk-primary', ' data-scan') : '') +
        btn('Paste what it shows', '', ' data-paste') + btn('Type its code', '', ' data-type') + '</div></div>' +
        '<div data-settled></div><div data-history></div>';
      var pairBox = $('[data-pair]', body);
      drawMobileData($('[data-mobile]', body));

      if ($('[data-scan]', pairBox)) $('[data-scan]', pairBox).addEventListener('click', function () {
        B.scanCode().then(function (got) { if (got) pairPayload(sec, got); });
      });
      $('[data-paste]', pairBox).addEventListener('click', function () {
        K.dialog({title: 'Paste the pairing code', field: {label: 'What your computer shows begins parseh-pair:', value: '', dir: 'ltr'},
                  ok: 'Next'}).then(function (v) { if (v) pairPayload(sec, v.trim()); });
      });
      $('[data-type]', pairBox).addEventListener('click', function () { typeSheet(sec); });
      return loadDevices(sec, body);
    }
    // The overview (the sync's state, what it settled) waits for the exchange while a sync is under way -- the first
    // one after pairing sends the whole shelf -- so the computers are drawn from the state at once, and drawn again
    // with the overview when it comes (fix A)
    var OV_WAIT = 2500;
    function loadDevices(sec, body, ovGiven) {
      var ovP = ovGiven ? Promise.resolve(ovGiven) : postJ('/settings/api/devices/overview').catch(function () { return {}; });
      var late = false, drawn;
      var answered = Promise.all([postJ('/settings/api/devices/state'),
                          Promise.race([ovP, new Promise(function (r) { setTimeout(function () { late = true; r(null); }, OV_WAIT); })])])
        .then(drawn = function (got) {
          var st = got[0], ov = got[1] || {}, lastKnown = !!got[2];
          if (got[1] === null && late) ovP.then(function (o) {
            if (o && body.isConnected && $('[data-me]', body)) loadDevices(sec, body, o);
          });
          // a drawing from the last launch is faded and not tappable; this launch's answer makes it live again
          ['[data-me]', '[data-partners]'].forEach(function (s) {
            var b = $(s, body);
            if (!b) return;
            if (lastKnown) b.setAttribute('data-last-known', ''); else b.removeAttribute('data-last-known');
            b.inert = lastKnown;
          });
          if (lastKnown) S.devicesKnown = true; else S.devices = {state: st, overview: ov};
          var me = $('[data-me]', body);
          me.innerHTML = '<div class="as-card"><h3>This device</h3><div class="as-line"><span class="as-grow">' +
            '<b data-name dir="auto">' + esc(st.this.name) + '</b><br><span class="as-dim">the name your computers ' +
            'see</span></span>' + btn('Rename', '', ' data-rename') + '</div></div>';
          $('[data-rename]', me).addEventListener('click', function () {
            K.dialog({title: 'This device’s name', field: {label: 'What your computers call it', value: st.this.name, dir: 'auto'},
                      ok: 'Rename'}).then(function (v) {
              if (!v || !v.trim()) return;
              postJ('/settings/api/devices/rename', {name: v.trim()}).then(function () {
                said(sec, 'Renamed.'); loadDevices(sec, body); summary();
              }, function (e) { said(sec, e.message, true); });
            });
          });
          var ps = (st.partners || []).filter(function (p) { return !p.removed_you; });
          var status = ((ov.status || {}).partners) || {};
          var pbox = $('[data-partners]', body);
          pbox.innerHTML = '';
          ps.forEach(function (p) {
            var s = status[p.id] || {};
            var last = typeof s.last_ok === 'number' ? s.last_ok : null;
            // a0.8.3: how the last sync ended -- a failure newer than the last good one says why, and when the one
            // before went through; a good one clears it (the same as the computer's Settings -> Devices)
            var badAt = typeof s.last_error_at === 'number' ? s.last_error_at : null;
            var failed = s.last_error && (!last || !badAt || badAt >= last);
            // whether it answers is this launch's verdict alone: the last launch's drawing says nothing of it, and a
            // computer synced with is never "not tried yet" (a0.8.3 phase 2, review-settings 21)
            var where = lastKnown ? '' : p.reachable === false ? '<span class="as-away">&#9679; cannot be reached</span>'
              : p.reachable ? '<span class="as-ok">&#9679; reachable</span>'
              : last || s.state === 'running' ? '' : '<span class="as-dim">&#9679; not tried yet</span>';
            var c = el('<div class="as-card" data-partner="' + esc(p.id) + '"><h3 dir="auto">' + esc(p.name) + '</h3>' +
              '<div class="as-line"><span class="as-grow">' + where + (where ? ' ' : '') + '<span class="as-dim">' + (where ? '&middot; ' : '') +
              (s.state === 'running' ? 'syncing now' : failed ? '<span data-sync-failed>the last sync failed' +
                (badAt ? ' ' + when(badAt) : '') + ': ' + esc(whyFailed(s.last_error)) + '</span> &middot; ' +
                (last ? 'the one before succeeded ' + when(last) : 'none has succeeded yet')
                : last ? 'synced ' + when(last) : 'not synced yet') + '</span></span></div>' +
              '<div class="dk-row" data-dkit>' + btn('Sync now', 'dk-primary', ' data-sync') + btn('Remove&hellip;', '', ' data-forget') + '</div></div>');
            $('[data-sync]', c).addEventListener('click', function () {
              var b = this; b.disabled = true;
              postJ('/settings/api/devices/sync-now', {partner: p.id}).then(function () {
                said(sec, 'Syncing with ' + p.name + '…');
                setTimeout(function () { loadDevices(sec, body); summary(); }, 1500);
              }, function (e) { said(sec, e.message, true); }).then(function () { b.disabled = false; });
            });
            $('[data-forget]', c).addEventListener('click', function () {
              // ONE NAME FOR UNPAIRING (review-settings 24): Remove…, as the computer's Settings -> Devices says it
              K.dialog({title: 'Remove ' + p.name + '?', text: 'This device stops syncing with it. Nothing is deleted ' +
                        'on either; what this device holds stays.', ok: 'Remove', cancel: 'Keep it'}).then(function (ok) {
                if (!ok) return;
                postJ('/settings/api/devices/remove', {id: p.id}).then(function () {
                  said(sec, p.name + ' is removed.'); loadDevices(sec, body); summary();
                }, function (e) { said(sec, e.message, true); });
              });
            });
            pbox.appendChild(c);
          });
          if (ps.length > 1) {
            var all = el('<div class="dk-row" data-dkit>' + btn('Sync now with every computer', '', ' data-sync-all') + '</div>');
            $('[data-sync-all]', all).addEventListener('click', function () {
              postJ('/settings/api/devices/sync-now', {}).then(function () { said(sec, 'Syncing with every computer…'); },
                function (e) { said(sec, e.message, true); });
            });
            pbox.appendChild(all);
          }
          drawBackground($('[data-bg]', body), ps.length > 0);
          drawSettled(sec, body, $('[data-settled]', body), ov);
          var kept = (ov.kept || []).length, diffs = (ov.diffs || []).length;
          $('[data-history]', body).innerHTML = (kept || diffs) ? '<details class="as-card as-more"><summary>History &middot; ' +
            kept + ' kept for a day, ' + diffs + ' diff file' + (diffs === 1 ? '' : 's') + '</summary><p class="as-why">' +
            'Every version a sync replaced or deleted here stays for a day.</p></details>' : '';
        }).catch(function (e) { said(sec, e.message, true); });
      // the first drawing, before any answer: this device's name and its computers as the last launch knew them
      // (lib/lastknown.py) -- each one's last whole sync, a time that stays true; never whether it can be reached or
      // is syncing now, which only this launch's answer says
      var k = !S.devices && !S.devicesKnown && known('settings-summary');
      if (k && k.me) drawn([{this: {name: k.me}, partners: (k.partners || []).map(function (p) { return {id: p.id, name: p.name}; })},
        {status: {partners: (k.partners || []).reduce(function (o, p) { o[p.id] = {last_ok: p.last_ok}; return o; }, {})}}, true]);
      return answered;
    }
    // WHY A SYNC FAILED, IN WORDS (review-settings 20): the reason without its kind ("Unreachable: ") and without
    // the list of every address tried, which is the log's, never the card's
    function whyFailed(e) {
      return String(e || '').replace(/^(Unreachable|Refused|Away): /, '').replace(/ \(.*\)$/, '').replace(/\.$/, '');
    }
    function when(at) {
      var s = Math.max(0, Date.now() / 1000 - Number(at));
      if (s < 90) return 'just now';
      if (s < 3600) return Math.round(s / 60) + ' min ago';
      if (s < 172800) return Math.round(s / 3600) + ' h ago';
      return Math.round(s / 86400) + ' days ago';
    }
    // WORK LEFT OPEN BY A RESTART (a0.7.5 P4.6, lib/tasklist.js): at the top of the section that started it, one
    // sentence and its own buttons each; nothing is drawn when there is nothing to say
    function leftOpen(body, kinds, opts) {
      var box = el('<div data-tasks-left hidden></div>');
      body.insertBefore(box, body.firstChild);
      function go() { window.ParsehTasks.mount(box, kinds, opts); }
      if (window.ParsehTasks) { go(); return; }
      var s = document.createElement('script');
      s.src = '/lib/tasklist.js';
      s.onload = go;
      document.head.appendChild(s);
    }
    // MOBILE DATA (a0.7.5 P4.5): whether work that goes on by itself after a restart may use it (off by default)
    function drawMobileData(box) {
      var c = el('<div class="as-card" data-mobile-data><h3>Mobile data</h3>' +
        '<label class="as-choice"><input type="checkbox" data-mobile-resume><span>Resume large downloads on mobile data' +
        '<small>Off: a download, the files coming from a computer or a film being sent that goes on after Parseh ' +
        'restarted waits for Wi-Fi, with its own <b>Go on over mobile data</b>. What you start yourself is never held ' +
        'back.</small></span></label></div>');
      box.innerHTML = '';
      box.appendChild(c);
      var cb = $('[data-mobile-resume]', c);
      getJ('/settings/api/mobile-data').then(function (j) { cb.checked = !!j.on; }, function () {});
      cb.addEventListener('change', function () {
        postJ('/settings/api/mobile-data', {on: cb.checked}).catch(function () { cb.checked = !cb.checked; });
      });
    }
    // SYNCING IN THE BACKGROUND: only when the bridge offers it AND a computer is paired
    function drawBackground(box, paired) {
      box.innerHTML = '';
      if (!paired || !A || !A.backgroundSync || !A.setBackgroundSync) return;
      var c = el('<div class="as-card" data-background><h3>Syncing in the background</h3>' +
        '<p class="as-why">Parseh always syncs as soon as it is opened.</p>' +
        '<ul class="as-list" role="radiogroup" aria-label="syncing in the background">' +
        '<li><label class="as-choice"><input type="radio" name="as-bg" value="hourly-wifi"><span>Every hour, on Wi-Fi only</span></label></li>' +
        '<li><label class="as-choice"><input type="radio" name="as-bg" value="hourly-any"><span>Every hour, on any network' +
        '<small>May use mobile data: a recording or a film fetched counts too.</small></span></label></li>' +
        '<li><label class="as-choice"><input type="radio" name="as-bg" value="open-only"><span>Only while Parseh is open</span></label></li>' +
        '</ul></div>');
      box.appendChild(c);
      B.backgroundSync().then(function (v) { var r = $('input[value="' + v + '"]', c); if (r) r.checked = true; });
      $$('input[name=as-bg]', c).forEach(function (r) {
        r.addEventListener('change', function () { B.setBackgroundSync(r.value).catch(function () {}); });
      });
    }
    // SETTLED BY SYNC (a0.8.0): sync asks no questions (until a0.8.0 they were answered here too).  What it settled
    // by itself -- a thing that came back because it was changed here while deleted elsewhere, or the other way
    // round; a version replaced by a newer one; a practice pack brought or held back -- is said in a line each, in
    // the words of the computer's Settings -> Devices (the server's `said`, lib/devicespage.py settled_said), each
    // with its time and what can be done there: put this device's version back, make room, dismiss (UX review 12)
    var SETTLED_SHOWN = 5;
    function short(t) {
      if (!t) return '';
      var d = new Date(t * 1000), now = new Date();
      var hm = d.toLocaleTimeString('en-GB', {hour: '2-digit', minute: '2-digit'});
      var day = function (x) { return new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime(); };
      var n = Math.round((day(now) - day(d)) / 864e5);
      if (n === 0) return 'today ' + hm;
      if (n === 1) return 'yesterday ' + hm;
      return d.toLocaleDateString('en-GB', d.getFullYear() === now.getFullYear() ? {day: 'numeric', month: 'short'}
        : {day: 'numeric', month: 'short', year: 'numeric'}) + ', ' + hm;
    }
    function drawSettled(sec, body, box, ov, all) {
      var rows = ov.settled || [];
      box.innerHTML = '';
      if (!rows.length) return;
      var kept = {};
      (ov.kept || []).forEach(function (k) { kept[k.id] = true; });
      var c = el('<div class="as-card" data-settled-card><h3>Settled by sync &middot; ' + rows.length + '</h3><ul class="as-list"></ul></div>');
      (all ? rows : rows.slice(0, SETTLED_SHOWN)).forEach(function (e) {
        var li = el('<li class="as-settled" data-settled="' + esc(e.id) + '" data-settled-what="' + esc(e.what) + '">' +
          '<p class="as-settled-line" dir="auto">' + esc(e.said || e.title || e.unit) + '</p>' +
          '<span class="as-dim" data-settled-at>' + esc(short(e.at)) + (e.what === 'back' && e.units > 1 ? ' &middot; ' +
          e.units + ' parts' : '') + '</span><div class="dk-row" data-dkit></div></li>');
        var row = $('.dk-row', li);
        if (e.kept && kept[e.kept]) {
          row.insertAdjacentHTML('beforeend', btn('Put this device’s back', '', ' data-settled-put-back="' + esc(e.kept) + '"'));
          $('[data-settled-put-back]', row).addEventListener('click', function () {
            var b = this; b.disabled = true;
            postJ('/settings/api/devices/put-back', {id: e.kept}).then(function () {
              said(sec, (e.title || e.unit) + ' is back, as this device’s change.'); loadDevices(sec, body);
            }, function (x) { b.disabled = false; said(sec, x.message, true); });
          });
        }
        if (e.what === 'pack-held') {
          // the place to make room, or to take a language back in
          row.insertAdjacentHTML('beforeend', btn('What this device holds', '', ' data-settled-holds'));
          $('[data-settled-holds]', row).addEventListener('click', function () { open('holds'); });
        }
        row.insertAdjacentHTML('beforeend', btn('Dismiss', '', ' data-settled-drop="' + esc(e.id) + '"'));
        $('[data-settled-drop]', row).addEventListener('click', function () {
          postJ('/settings/api/devices/settled-drop', {id: e.id}).then(function () { loadDevices(sec, body); },
            function (x) { said(sec, x.message, true); });
        });
        $('ul', c).appendChild(li);
      });
      if (!all && rows.length > SETTLED_SHOWN) {
        var more = el('<div class="dk-row" data-dkit>' + btn('Show all ' + rows.length, '', ' data-settled-all') + '</div>');
        $('[data-settled-all]', more).addEventListener('click', function () { drawSettled(sec, body, box, ov, true); });
        c.appendChild(more);
      }
      box.appendChild(c);
    }
    // PAIRING: a payload (scanned or pasted) asks once, then pairs; the code and the address typed pair at once
    function parsePayload(text) {
      var m = /^parseh-pair:(\d+)\?(.*)$/.exec(String(text || '').trim());
      if (!m) return null;
      var q = new URLSearchParams(m[2]);
      var at = (q.get('at') || '').split(',').map(function (s) { return s.trim(); }).filter(Boolean);
      if (!q.get('code') || !at.length) return null;
      return {code: q.get('code'), fp: q.get('fp') || '', at: at};
    }
    function pairPayload(sec, text) {
      var p = parsePayload(text);
      if (!p) { said(sec, 'That is not a pairing code: it begins parseh-pair:', true); return; }
      var fp = p.fp ? p.fp.slice(0, 5) + '…' + p.fp.slice(-5) : '';
      K.dialog({title: 'Pair with the Parseh at ' + p.at[0] + '?',
                text: (fp ? 'Fingerprint ' + fp + '. ' : '') + 'The two will keep one shelf. This device calls it; it never listens.',
                ok: 'Pair', cancel: 'Cancel'}).then(function (ok) {
        if (!ok) return;
        said(sec, 'Pairing…');
        var i = 0;
        (function next(err) {
          if (i >= p.at.length) { said(sec, err ? err.message : 'It could not be reached.', true); return; }
          var addr = p.at[i++];
          postJ('/settings/api/devices/pair-enter', {code: p.code, address: addr, fingerprint: p.fp || null}).then(function (j) {
            said(sec, 'Paired with ' + (((j.partner || {}).name) || addr) + '.');
            redraw('devices'); summary();
            if (window.ParsehBridge && ParsehBridge.wantsNotifications) ParsehBridge.wantsNotifications('pairing');
          // a0.8.1: the pairing's question, with this library's figures, before anything of it comes (lib/appholds.js)
          if (window.AppHolds && AppHolds.pairQuestion) AppHolds.pairQuestion(function () { redraw('devices'); });
          }, function (e) { next(e); });
        })();
      });
    }
    function typeSheet(sec) {
      var c = frag('<p class="as-why">As your computer shows them beside its code, in Settings &rarr; Devices. The code lasts fifteen minutes.</p>' +
        '<label class="as-field"><span>The code</span><input class="dk-field" autocomplete="off" autocapitalize="characters" data-code></label>' +
        '<label class="as-field"><span>Its address</span><input class="dk-field" autocomplete="off" inputmode="url" data-address></label>' +
        '<label class="as-field"><span>Its fingerprint (optional)</span><input class="dk-field" autocomplete="off" data-fp></label>');
      var code = $('[data-code]', c), addr = $('[data-address]', c), fp = $('[data-fp]', c);
      var kept = K.draft('settings:pair-typed', {get: function () { return {code: code.value, address: addr.value, fp: fp.value}; },
        set: function (v) { if (v) { code.value = v.code || ''; addr.value = v.address || ''; fp.value = v.fp || ''; } }});
      [code, addr, fp].forEach(function (f) { f.addEventListener('input', function () { kept.save(); }); });
      function pair(s) {
        said(sec, 'Pairing…');
        postJ('/settings/api/devices/pair-enter', {code: code.value.trim().toUpperCase(), address: addr.value.trim(),
                                                    fingerprint: fp.value.trim() || null}).then(function (j) {
          kept.clear(); s.close('paired');
          said(sec, 'Paired with ' + (((j.partner || {}).name) || addr.value.trim()) + '.');
          redraw('devices'); summary();
          if (window.ParsehBridge && ParsehBridge.wantsNotifications) ParsehBridge.wantsNotifications('pairing');
          // a0.8.1: the pairing's question, with this library's figures, before anything of it comes (lib/appholds.js)
          if (window.AppHolds && AppHolds.pairQuestion) AppHolds.pairQuestion(function () { redraw('devices'); });
        }, function (e) { said(sec, e.message, true); });
      }
      var sh = K.sheet({title: 'Type its code', content: c, initialFocus: '[data-code]', actions: [
        {label: 'Cancel', run: function (s) { s.close('cancel'); }},
        {label: 'Pair', primary: true, run: pair}]});
      // Enter in the code goes to the address; in the address it pairs (never while an IME composes)
      code.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !K.composing(e)) { e.preventDefault(); addr.focus(); } });
      addr.addEventListener('keydown', function (e) { if (e.key === 'Enter' && !K.composing(e)) { e.preventDefault(); pair(sh); } });
    }

    /* ================================================================ JOBS (4B: the send switch removed, decision 5) */
    var KIND_WORD = {'record-transcribe': 'Transcript', transcribe: 'Transcript', 'book-build': 'PDF', 'doc-build': 'PDF',
                     'latex-draw': 'Drawings'};
    var KIND_ICON = {'record-transcribe': '🎙', transcribe: '🎙', 'book-build': '📄', 'doc-build': '📄', 'latex-draw': '✏'};
    function jobThing(j) { return (j.meta && j.meta.thing) || (j.args && (j.args.url || j.args.film_name)) || j.title || 'A job'; }
    function drawJobs(sec, body) {
      return Promise.all([getJ('/__jobs/list').catch(function () { return {jobs: []}; }),
                          getJ('/m/settings/api/summary')]).then(function (got) {
        var L = got[0] || {}, s = got[1];
        var html = '<p class="as-why">Work this device cannot do &mdash; a transcript, a PDF, a LaTeX drawing &mdash; ' +
          'is sent to a computer from the thing&rsquo;s own page. This device never runs another&rsquo;s jobs.</p>';
        if (!s.partners.length) {
          body.innerHTML = html + '<div class="as-card"><p>No computer is paired.</p><div class="dk-row" data-dkit>' +
            btn('Pair one in Your computers', '', ' data-to-devices') + '</div></div>';
          $('[data-to-devices]', body).addEventListener('click', function () { open('devices'); });
          return;
        }
        body.innerHTML = html + '<div class="as-card" data-jobs-open><h3>Under way</h3><ul class="as-list as-jobs"></ul></div>' +
          '<div class="as-card" data-jobs-done><h3>The last day</h3><ul class="as-list as-jobs"></ul></div>';
        var jobs = (L.jobs || []), now = L.now;
        var open_ = jobs.filter(function (j) { return j.state === 'waiting' || j.state === 'taken'; });
        var ended = jobs.filter(function (j) { return !(j.state === 'waiting' || j.state === 'taken'); });
        [[open_, '[data-jobs-open] ul', 'Nothing under way.'], [ended, '[data-jobs-done] ul', 'Nothing ended in the last day.']].forEach(function (g) {
          var ul = $(g[1], body);
          if (!g[0].length) { ul.innerHTML = '<li class="as-dim">' + g[2] + '</li>'; return; }
          g[0].forEach(function (j) {
            var w = K.jobWords(j, now);
            var li = el('<li><button type="button" class="as-jobrow" data-job="' + esc(j.id) + '" data-state="' + esc(j.state) + '">' +
              '<span class="as-jobic" aria-hidden="true">' + (KIND_ICON[j.kind] || '⚙') + '</span><span class="as-grow"><b dir="auto">' +
              esc(jobThing(j)) + '</b><br><span class="as-dim">' + esc((KIND_WORD[j.kind] || 'A job') + ' · ' + w.title) +
              '</span></span></button></li>');
            $('button', li).addEventListener('click', function () { jobSheet(sec, j); });
            ul.appendChild(li);
          });
        });
      }).catch(function (e) { said(sec, e.message, true); });
    }
    function jobSheet(sec, j) {
      var c = document.createElement('div');
      var card = K.job(c, {id: j.id, what: KIND_WORD[j.kind] || 'The job'});
      var to = j.taken_by_name || j.prefer_name || j.asked_of_name || 'a computer';
      c.appendChild(el('<p class="as-dim">Asked ' + esc(new Date((j.asked_at || j.at) * 1000).toTimeString().slice(0, 5)) +
        ' on this device · to ' + esc(to) + ((j.kind === 'record-transcribe' || j.kind === 'transcribe') ?
        (j.args && j.args.review ? ' · reviewed there first' : ' · received as Whisper gives it') : '') + '</p>'));
      var link = j.meta && j.meta.link, ended = !(j.state === 'waiting' || j.state === 'taken');
      var acts = [];
      // a0.7.5 (P4.6): one sentence for a job that went on after Parseh restarted, and its own button when its film
      // waits for Wi-Fi after the restart
      if (j.resumed) c.appendChild(el('<p data-job-resumed>Resumed after Parseh restarted' +
        (j.wifi && /^Waiting for Wi-Fi/.test(j.say || '') ? ' &middot; ' + esc(j.say) : '') + '</p>'));
      if (j.wifi) acts.push({label: 'Go on over mobile data', run: function (sh) {
        postJ('/settings/api/tasks/act', {task: j.id, do: 'mobile'}).then(function () { sh.close('mobile'); redraw('jobs'); },
          function (e) { said(sec, e.message, true); });
      }});
      if (link) acts.push({label: 'Open ' + (KIND_WORD[j.kind] === 'Transcript' ? 'the add' : 'it'), primary: true,
                           run: function (sh) { sh.close('open'); location.href = link; }});
      if (ended) acts.push({label: 'Remove from the list', run: function (sh) {
        postJ('/__jobs/remove', {id: j.id}).then(function () { sh.close('removed'); redraw('jobs'); summary(); },
          function (e) { said(sec, e.message, true); });
      }});
      K.sheet({title: jobThing(j), content: c, actions: acts, onClose: function () { card.stop(); redraw('jobs'); summary(); }});
    }

    /* ================================================================ WHAT THIS DEVICE HOLDS (4A fills the choices) */
    function drawHolds(sec, body) {
      return getJ('/m/settings/api/holds').then(function (h) {
        // the bridge's number only (it asks the server itself when the app has none): never the server's beside it
        return B.freeSpace().then(function (f) { h.free = f; return h; });
      }).then(function (h) {
        var colours = ['var(--accent)', '#b7791f', '#2f7a45', '#6b5ea8', '#888'];
        var all = h.total + (h.free || 0);
        // the list's line from the same two numbers the section shows (review lane I, H1)
        rowSay('holds', size(h.total) + ' here' + (h.free != null ? ' · ' + size(h.free) + ' free' : ''));
        body.innerHTML = '<div class="as-card"><div class="as-line"><span class="as-grow"><b data-used>' + size(h.total) +
          '</b> <span class="as-dim">used by Parseh' + (h.free != null ? ' &middot; ' + size(h.free) + ' free on this device' : '') +
          '</span></span></div><div class="as-meter" aria-hidden="true">' + h.rows.map(function (r, i) {
            return '<span style="width:' + (all ? Math.max(0, 100 * r.bytes / all).toFixed(2) : 0) + '%;background:' + colours[i] + '"></span>';
          }).join('') + '</div><ul class="as-list">' + h.rows.filter(function (r) {
            // a0.8.1 (decision 18): the library's kinds are in ONE list below (lib/appholds.js), each thing in it;
            // this card keeps the whole of what Parseh uses and what is not a thing of the library
            return !(window.AppHolds && AppHolds.version >= 2 && /^(books|videos|library|exercises)$/.test(r.kind));
          }).map(function (r) {
            return '<li class="as-line"><span class="as-grow">' + esc(r.name) + '</span><span>' + size(r.bytes) + '</span></li>';
          }).join('') + '</ul></div>';
        // 4A: by kind (biggest first, Free and Remove), what comes from your computers, fetching now, and the bins
        // under one heading -- lib/appholds.js draws them (window.AppHolds, loaded by appbridge.js in the app mode)
        var ctx = {said: function (t, bad) { said(sec, t, bad); }, redraw: function () { redraw('holds'); }};
        return new Promise(function (res) {
          var n = 0;
          (function wait() { if (window.AppHolds || ++n > 50) res(); else setTimeout(wait, 100); })();
        }).then(function () {
          return window.AppHolds ? window.AppHolds.settings(sec, body, ctx).catch(function (e) { said(sec, e.message, true); }) : null;
        }).then(function () {
          // a0.7.5 (P4.3): the files coming from your computers, put back in the queue after Parseh restarted
          leftOpen(body, ['fetch-queue']);
          return Promise.all([drawBin(sec, body), drawVideoBin(sec, body)]);
        });
      }).catch(function (e) { said(sec, e.message, true); });
    }
    /* RECENTLY DELETED DECKS (3C, the owner's decision 8): a deck deleted on the device goes to the bin it always
       went to (exercises/.trash/); here each one of the last 30 days has Put back.  Here until 4A's page of what the
       device holds takes it over. */
    function drawBin(sec, body) {
      var card = body.querySelector('[data-bin]');
      if (!card) { card = el('<div class="as-card" data-bin><h3>Recently deleted exercise decks</h3><div data-bin-list></div></div>'); body.appendChild(card); }
      var list = card.querySelector('[data-bin-list]');
      return getJ('/exercises/api/trash').then(function (t) {
        var ds = t.decks || [];
        if (!ds.length) { list.innerHTML = '<p class="as-why">No exercise deck was deleted in the last ' + (t.days || 30) + ' days.</p>'; return; }
        list.innerHTML = '<p class="as-why">A deleted deck stays here ' + (t.days || 30) + ' days, its exercises and their scheduling with it.</p>' +
          '<ul class="as-list">' + ds.map(function (d) {
            return '<li class="as-line" data-trash="' + esc(d.name) + '"><span class="as-grow"><b>' + esc(d.deck) + '</b><br><span class="as-dim">' +
              esc(d.language) + ' &middot; ' + d.exercises + (d.exercises === 1 ? ' exercise' : ' exercises') + ' &middot; deleted ' +
              esc(d.deleted.replace('T', ' ').slice(0, 16)) + (d.taken ? ' &middot; a deck of that name is here now: it comes back beside it' : '') +
              '</span></span></li>';
          }).join('') + '</ul>';
        $$('[data-trash]', list).forEach(function (li) {
          var b = el(btn('Put back', 'dk-primary', ' data-putback="' + esc(li.getAttribute('data-trash')) + '"'));
          li.appendChild(b);
          b.addEventListener('click', function () {
            b.disabled = true;
            postJ('/exercises/api/trash/' + encodeURIComponent(li.getAttribute('data-trash')) + '/restore', {}).then(function (r) {
              said(sec, '\u201c' + r.deck.name + '\u201d is back with its ' + r.deck.counts.total + ' exercises.');
              K.say('Put back.');
              drawBin(sec, body);
            }, function (e) { b.disabled = false; said(sec, e.message, true); });
          });
        });
      }).catch(function (e) { list.textContent = e.message; });
    }

    /* RECENTLY DELETED VIDEOS (3E, the owner's decision 8): a video deleted on the device -- from its edit mode's ⋯ or
       from a channel's page -- goes to videos/.trash/; here each one of the last 30 days has Put back. */
    function drawVideoBin(sec, body) {
      var card = body.querySelector('[data-vbin]');
      if (!card) { card = el('<div class="as-card" data-vbin><h3>Recently deleted videos</h3><div data-vbin-list></div></div>'); body.appendChild(card); }
      var list = card.querySelector('[data-vbin-list]');
      return getJ('/youtube/api/trash').then(function (t) {
        var vs = t.videos || [];
        if (!vs.length) { list.innerHTML = '<p class="as-why">No video was deleted in the last ' + (t.days || 30) + ' days.</p>'; return; }
        list.innerHTML = '<p class="as-why">A deleted video stays here ' + (t.days || 30) + ' days, with its glosses and its notes.</p>' +
          '<ul class="as-list">' + vs.map(function (v) {
            return '<li class="as-line" data-vtrash="' + esc(v.name) + '"><span class="as-grow"><b>' + esc(v.title) + '</b><br><span class="as-dim">' +
              esc(v.language || v.folder || '') + ' &middot; deleted ' + esc(v.deleted.replace('T', ' ').slice(0, 16)) +
              (v.taken ? ' &middot; a video with the same id is on the shelf again' : '') + '</span></span></li>';
          }).join('') + '</ul>';
        $$('[data-vtrash]', list).forEach(function (li) {
          var b = el(btn('Put back', 'dk-primary', ' data-vputback="' + esc(li.getAttribute('data-vtrash')) + '"'));
          li.appendChild(b);
          b.addEventListener('click', function () {
            b.disabled = true;
            postJ('/youtube/api/trash/' + encodeURIComponent(li.getAttribute('data-vtrash')) + '/restore', {}).then(function (r) {
              said(sec, '\u201c' + r.video.title + '\u201d is back on the videos\u2019 shelf.');
              K.say('Put back.');
              drawVideoBin(sec, body);
            }, function (e) { b.disabled = false; said(sec, e.message, true); });
          });
        });
      }).catch(function (e) { list.textContent = e.message; });
    }

    /* ================================================================ BACKUPS */
    var SHARE_MAX = 64e6;     // above this a file goes out through Save only: a share sheet takes it as bytes
    var BACKUPS = [
      {key: 'everything', name: 'Everything', url: '/settings/api/backups/everything', what: 'The four shelves, your Words, your Texts and your settings, and what has no backup of its own: the drafts, the reviews, the transcripts that wait, what you kept of dictionary entries.'},
      {key: 'settings', name: 'Your settings', url: '/settings/api/backups/settings', what: 'Levels’ names, your prompts, where you are in each book.'},
      {key: 'book', name: 'Books', url: '/books/__backup'},
      {key: 'video', name: 'Videos', url: '/youtube/api/backup'},
      {key: 'studio', name: 'Studio documents', url: '/studio/api/export'},
      {key: 'decks', name: 'Exercise decks', url: '/exercises/api/backup'}];
    function drawBackups(sec, body) {
      return Promise.all([getJ('/m/settings/api/sizes'), getJ('/settings/api/backups/state'), getJ('/m/settings/api/summary')])
        .then(function (got) {
          var sizes = got[0].sizes, days = got[1].days || {}, rem = got[2].backup || {};
          var line = function (b) {
            var d = days[b.key] || {}, late = rem.warn && rem.shelves.indexOf(b.key) >= 0 && b.key !== 'everything';
            return 'About <b data-size="' + b.key + '">' + size(sizes[b.key]) + '</b>. ' +
              '<span class="' + (late ? 'as-away' : 'as-dim') + '">Last backup: ' + esc(d.said || 'never') + '.</span>';
          };
          var buttons = function (b) {
            return '<div class="dk-row" data-dkit>' + btn('Save&hellip;', b.key === 'everything' ? 'dk-primary' : '', ' data-save="' + b.key + '"') +
              (sizes[b.key] < SHARE_MAX ? btn('Share&hellip;', '', ' data-share="' + b.key + '"') : '') +
              btn('Load&hellip;', '', ' data-load="' + b.key + '"') + '</div>';
          };
          var top = BACKUPS.slice(0, 2), shelves = BACKUPS.slice(2);
          body.innerHTML = '<p class="as-why">What you made on this device and never synced exists only here. A backup is a ' +
            'zip you keep somewhere else: in your files, on a drive, sent to yourself.</p>' +
            (rem.warn ? '<p class="as-away" data-reminder><b>' + esc(rem.said) + '.</b></p>' : '') +
            top.map(function (b) {
              return '<div class="as-card" data-backup="' + b.key + '"><h3>' + esc(b.name) + '</h3><p class="as-why">' +
                esc(b.what) + ' ' + line(b) +
                '</p>' + buttons(b) + '</div>';
            }).join('') +
            '<div class="wk-card" data-wk data-wk-title="Your Words" aria-label="Your Words: backup and export"></div>' +
            '<div class="as-card"><h3>Each shelf</h3><ul class="as-list">' + shelves.map(function (b) {
              return '<li data-backup="' + b.key + '"><div class="as-line"><span class="as-grow"><b>' + esc(b.name) + '</b><br>' +
                line(b) + '</span></div>' + buttons(b) + '</li>';
            }).join('') + '</ul></div><div data-load-progress class="as-progress"></div>' +
            '<p class="as-dim">A backup is loaded here and nowhere else; it goes on if you leave Parseh.</p>';
          var byKey = {};
          BACKUPS.forEach(function (b) { byKey[b.key] = b; });
          $$('[data-save]', body).forEach(function (x) {
            x.addEventListener('click', function () { saveBackup(sec, byKey[x.getAttribute('data-save')], sizes); });
          });
          $$('[data-share]', body).forEach(function (x) {
            x.addEventListener('click', function () { shareBackup(sec, byKey[x.getAttribute('data-share')]); });
          });
          $$('[data-load]', body).forEach(function (x) {
            x.addEventListener('click', function () { loadBackup(sec); });
          });
          window.ParsehWordsKeep.mount(body);            // the Words' own card (lib/wordskeep.js)
          progressBox(sec, body);
          // a0.7.5 (P4.4): a load Parseh's restart cut goes on by itself while its file is here; when the file is
          // gone, its line says which parts were loaded, and Choose the backup again loads only the others
          leftOpen(body, ['backup-load'], {choose: function (t) { loadBackup(sec, t.id); }});
        }).catch(function (e) { said(sec, e.message, true); });
    }
    function saveBackup(sec, b, sizes) {
      // packed on the device first (into its .tmp/), then written where the person chooses: room for two copies
      var need = 2 * (sizes[b.key] || 0);
      room(need).then(function (r) {
        if (!r.fits) {
          said(sec, 'Not saved: ' + roomLine(r), true);
          return;
        }
        said(sec, 'Packing ' + b.name.toLowerCase() + '…');
        B.saveUrl(b.url, '').then(function (got) {
          if (got && got.saved === false) { said(sec, 'Not saved.'); return; }
          said(sec, b.name + ': saved' + (got && got.name ? ' as ' + got.name : '') + '.');
          summary(); redraw('backups');
        }, function (e) { said(sec, 'Not saved: ' + e.message, true); });
      });
    }
    function shareBackup(sec, b) {
      said(sec, 'Packing ' + b.name.toLowerCase() + '…');
      var name = 'backup.zip';
      fetch(b.url, {credentials: 'same-origin'}).then(function (r) {
        if (!r.ok) throw new Error('the answer was ' + r.status);
        var cd = r.headers.get('Content-Disposition') || '';
        var m = /filename\*=UTF-8''([^;]+)/i.exec(cd) || /filename="?([^";]+)"?/i.exec(cd);
        if (m) try { name = decodeURIComponent(m[1]); } catch (e) { name = m[1]; }
        return r.blob();
      }).then(function (blob) {
        return B.share(name, 'application/zip', blob, '');
      }).then(function () { said(sec, b.name + ': handed to the share sheet.'); summary(); },
              function (e) { said(sec, 'Not shared: ' + e.message, true); });
    }
    var loadTrack = null;
    function progressBox(sec, body) {
      var pb = $('[data-load-progress]', body);
      loadTrack = K.progress(pb, {key: 'settings:backup-load', every: 800,
        note: 'It goes on if you leave Parseh; this line catches up when you come back.',
        poll: function (id) { return getJ('/m/settings/api/task?id=' + encodeURIComponent(id)); },
        onEnd: function (st) {
          said(sec, st.state === 'done' ? 'The backup is loaded.' : st.line, st.state !== 'done');
          summary();
          S.drawn = {backups: true};
          setTimeout(function () { redraw('backups'); }, 50);
        }});
    }
    function upload(file, onProgress) {
      return new Promise(function (resolve, reject) {
        var x = new XMLHttpRequest();
        x.open('POST', '/m/settings/api/backup-look?name=' + encodeURIComponent(file.name || ''));
        x.setRequestHeader('Content-Type', 'application/zip');
        x.upload.onprogress = function (e) { if (e.lengthComputable && onProgress) onProgress(e.loaded, e.total); };
        x.onload = function () {
          var j = null;
          try { j = JSON.parse(x.responseText); } catch (e) {}
          if (x.status >= 200 && x.status < 300 && j && j.ok !== false) resolve(j);
          else reject(new Error((j && j.error) || ('the answer was ' + x.status)));
        };
        x.onerror = function () { reject(new Error('it could not be sent to Parseh')); };
        x.send(file);
      });
    }
    function loadBackup(sec, again) {
      B.pickFile(['.zip', 'application/zip'], false).then(function (files) {
        var f = files && files[0];
        if (!f) return;
        var c = frag('<p><b dir="auto">' + esc(f.name) + '</b><br><span class="as-dim">' + size(f.size) + '</span></p>' +
          '<p class="as-progress" data-looking>Reading it&hellip;</p>');
        var sh = K.sheet({title: 'Load a backup', content: c, actions: [{label: 'Cancel', run: function (s) { s.close('cancel'); }}]});
        upload(f, function (d, t) { var p = $('[data-looking]', sh.body); if (p) p.textContent = 'Reading it… ' + Math.round(100 * d / t) + ' %'; })
          .then(function (j) {
            sh.close('looked');
            var left = (j.left_out || []).length ? '<p class="as-dim">Left out: ' + esc(j.left_out.join(' and ')) +
              ', which this device does not have.</p>' : '';
            var c2 = frag('<p><b dir="auto">' + esc(j.name) + '</b><br><span class="as-dim">' + size(j.size) + ' &middot; ' +
              esc(j.said) + '</span></p><p data-holds>It holds ' + esc(j.holds) + '.</p>' + left +
              '<label class="as-switch"><span class="as-grow"><b>Replace</b> what is already here<br><span class="as-dim">' +
              'Otherwise a thing already here is kept, and named.</span></span><input type="checkbox" role="switch" data-replace></label>' +
              '<p class="as-dim">It goes on if you leave Parseh; its progress is here when you come back.</p>');
            K.sheet({title: 'Load a backup', content: c2, actions: [
              {label: 'Cancel', run: function (s) { s.close('cancel'); }},
              {label: 'Load · ' + size(j.size), primary: true, run: function (s) {
                var replace = !!$('[data-replace]', s.body).checked;
                postJ('/m/settings/api/backup-load', {token: j.token, replace: replace, again: again || ''}).then(function (r) {
                  s.close('load');
                  said(sec, 'Loading ' + j.name + '…');
                  if (loadTrack) loadTrack.track(r.task);
                }, function (e) { said(sec, e.message, true); s.close('failed'); });
              }}]});
          }, function (e) { sh.close('failed'); said(sec, 'Not loaded: ' + e.message, true); });
      });
    }

    /* ================================================================ READING HELP */
    var RH = null, rhTimer = null;
    function drawReading(sec, body) {
      return Promise.all([postJ('/lookup/api/status', {}),
                          postJ('/settings/api/arasaac/state', {}).catch(function () { return null; })]).then(function (got) {
        // GLOSSING BY PARSEH and the online dictionaries' switch (a0.8.7): mounted at the first answer, and the cards
        // drawn only once both are in place, so the cards never move down under a finger when they fill
        if (window.ParsehGlossLadder && !S.glEl) {
          var mine0 = (got[0].languages || []).filter(function (L) { return L.books || L.videos; });
          S.glEl = document.createElement('div');
          S.glEl.className = 'as-card';
          S.glEl.setAttribute('data-gloss-ladder', '');
          S.onEl = document.createElement('div');
          S.onEl.className = 'as-card';
          S.glReady = Promise.all([
            ParsehGlossLadder.mount(S.glEl, {device: true, ask: S.glAsk, pairs: mine0.map(function (L) { return L.code + '-' + L.gloss; }),
              all: (got[0].languages || []).map(function (L) { return {key: L.code + '-' + L.gloss, name: L.name}; })}).ready,
            ParsehOnlineDicts.mount(S.onEl, {lang: (mine0[0] || {}).code || 'fa', app: true}).ready]);
        }
        return (S.glReady || Promise.resolve()).then(function () { return got; });
      }).then(function (got) {
        RH = got[0];
        var ar = got[1];
        var langs = RH.languages || [], mine = langs.filter(function (L) { return L.books || L.videos; });
        var other = langs.filter(function (L) { return !(L.books || L.videos); });
        var busy = false;
        function jobOf(kind, key) {
          var j = ((RH.jobs || {})[kind] || {})[key];
          if (j && (j.state === 'running' || j.state === 'waiting')) busy = true;
          return j;
        }
        function plan(kind, key) { return (RH.sizes || {})[kind + ':' + key] || {}; }
        function packsUsing(id) {
          var used = (RH.pack_uses || {})[id] || [];
          if (!used.length) return '';
          var names = used.length < 3 ? used.join(' and ') : used.slice(0, -1).join(', ') + ' and ' + used[used.length - 1];
          return ' The practice pack' + (used.length > 1 ? 's' : '') + ' of ' + names + (used.length > 1 ? ' are' : ' is') +
            ' built with it; ' + (used.length > 1 ? 'their' : 'its') + ' next build gets it again.';
        }
        function row(label, kind, key, have, haveSize, getBody, dropRoute, getRoute, held) {
          var j = jobOf(kind, key), p = plan(kind, key), cut = kind === 'corpus' ? jobOf('cut', key) : null;
          if (cut && (cut.state === 'running' || cut.state === 'waiting')) j = cut;
          var said_ = have ? '<span class="as-ok">&#10003; ' + size(haveSize) + '</span>'
            : '<span class="as-dim as-nw">&middot;&nbsp;' + ((p.download || p.kept) ? size(p.download || p.kept) : 'size unknown') + '</span>';
          var running = j && (j.state === 'running' || j.state === 'waiting');
          // A PAIR'S SENTENCES (a0.8.5, the new-collections brief): what they hold and whose they are, a collection new
          // since they were built or fetched by an older Parseh said in a line, and Get and Rebuild open the choice
          var sent = kind === 'corpus', more = sent ? sentencesSaid(key, have && held) : null;
          // A DICTIONARY BUILT BY AN OLDER PARSEH (TO-DO §11.6; a0.8.5, the new-collections brief C): said, with Rebuild
          var old = kind === 'dict' && have && held && held.older ? held.older_why || 'index' : '';
          if (old) more = {html: '<br><span class="as-away" data-dict-' + (old === 'rules' ? 'rules' : 'index') + '>' +
            (old === 'rules' ? 'Built by an older Parseh, which read Wiktionary differently: Rebuild to have this version’s dictionary.'
              : 'It reads correctly, only more slowly: a rebuild adds the index a newer Parseh writes.') + '</span>', behind: true};
          var act = running
            ? '<span class="as-progress">' + (j === cut ? '' : 'getting&hellip; ') + esc(j.said || j.line || '') + '</span>'
            : have ? (sent && held && held.cut_older ? btn('Cut them again', 'dk-primary', ' data-cut') : '') + (sent || old ? btn('Rebuild', more.behind ? 'dk-primary' : '', ' data-rebuild') : '') + btn('Remove', '', ' data-drop')
            : btn('Get', 'dk-primary', ' data-get');
          var li = el('<li data-item="' + esc(kind + ':' + key) + '"><div class="as-line"><span class="as-grow">' + esc(label) +
            ' ' + said_ + (more ? more.html : '') + '</span>' + act + '</div></li>');
          var g = $('[data-get]', li), d = $('[data-drop]', li), rb = $('[data-rebuild]', li);
          if (g) g.addEventListener('click', function () {
            if (sent) return corpusSheet(sec, label, key, getBody, false, held);
            getSheet(sec, label, p, function () { return postJ('/lookup/api/' + getRoute, getBody); });
          });
          var ct = $('[data-cut]', li);
          if (ct) ct.addEventListener('click', function () {
            ct.disabled = true;
            postJ('/lookup/api/getcut', getBody).then(function () { redraw('reading'); }, function (e) { ct.disabled = false; said(sec, e.message, true); });
          });
          if (rb) rb.addEventListener('click', function () {
            if (sent) return corpusSheet(sec, label, key, getBody, true, held);
            getSheet(sec, label, p, function () { return postJ('/lookup/api/' + getRoute, getBody); });
          });
          if (d) d.addEventListener('click', function () {
            K.dialog({title: 'Remove ' + lowerFirst(label) + '?', text: 'It is ' + size(p.download || haveSize) + ' to download again.' +
                      (kind === 'words' ? ' Until then the words of a chunk are divided by hand.' : '') +
                      // a0.8.4 (the Words alignment brief's A5): the practice packs built with it, said
                      ((kind === 'corpus' || kind === 'dict') ? packsUsing(kind + ':' + key) : ''),
                      ok: 'Remove', cancel: 'Keep it'}).then(function (ok) {
              if (!ok) return;
              postJ('/lookup/api/' + dropRoute, getBody).then(function () { said(sec, 'Removed.'); redraw('reading'); },
                function (e) { said(sec, e.message, true); });
            });
          });
          return li;
        }
        // ---- WHAT A PAIR'S SENTENCES HOLD AND WHOSE THEY ARE (a0.8.5, the new-collections brief A3, B3, E1): the
        // translated pairs, their parts behind a fold; every source credited with its licence (notices.sentence_credits,
        // which the licences page reads too); one line for a collection new since they were built, and one for one
        // fetched by an older Parseh, which Rebuild gets
        function nameList(xs) {
          var n = xs.map(function (x) { return esc(x.name); });
          return n.length < 3 ? n.join(' and ') : n.slice(0, -1).join(', ') + ' and ' + n[n.length - 1];
        }
        function count(n) { return String(Number(n) || 0).replace(/\B(?=(\d{3})+(?!\d))/g, '\u2009'); }
        function sentencesSaid(key, held) {
          var h = '', cr = (RH.corpus_credits || {})[key] || [], nc = (held && held['new']) || [], oc = (held && held.older) || [];
          if (held) {
            var parts = held.parts || [], pairs = parts.filter(function (x) { return x.kind !== 'solo'; });
            var solo = parts.filter(function (x) { return x.kind === 'solo'; });
            var all = pairs.concat(solo).map(function (x) {
              return esc(x.name) + ' ' + count(x.n) + (x.kind === 'solo' ? ' with no translation' : ''); }).join(', ');
            h += '<br><span class="as-dim" data-held>' + (parts.length > 1
              ? '<details data-held-parts><summary>' + count(held.total) + ' sentence pairs</summary>' + all + '</details>'
              : count(held.pairs) + ' sentence pairs') + '</span>';
          }
          if (nc.length) h += '<br><span class="as-away" data-coll-new>' + nameList(nc) + (nc.length > 1 ? ' are' : ' is') +
            ' new since these were built: Rebuild adds ' + (nc.length > 1 ? 'them' : 'it') + '.</span>';
          if (oc.length) h += '<br><span class="as-away" data-coll-older>' + nameList(oc) + (oc.length > 1 ? ' were' : ' was') +
            ' fetched by an older Parseh, which got ' + (oc.length > 1 ? 'them' : 'it') + ' differently: Rebuild to have ' +
            (oc.length > 1 ? 'them' : 'it') + ' as this one does.</span>';
          if (held && held.cut_older) h += '<br><span class="as-away" data-corpus-cut>' + esc(held.cut_older) + '</span>';
          if (cr.length) h += '<br><span class="as-dim" data-credits data-lic>' + cr.map(function (c) {
            return '<span data-credit="' + esc(c.key) + '">' + esc(c.name) + ' &middot; ' + c.licence_html +
              (c.cite ? ' &middot; <i>cite: ' + esc(c.cite) + '</i>' : '') + '</span>'; }).join('; ') +
            ' &middot; <a href="/licences/#outside">every notice</a></span>';
          return {html: h, behind: !!(nc.length || oc.length)};
        }
        // GET AND REBUILD OPEN THE CHOICE (the new-collections brief E2): the plan asked afresh (the Words pair page
        // may have changed the kept choice), Tatoeba always taken, each collection with its tick, licence, size,
        // sentences and where it comes from, read by the Words door only, one new or older marked; the download said
        // follows the ticks, and the get posts `leave`, which the server keeps (<pair>.leave.json).  A device is
        // offered none: the plan's `collections_note` says why
        function corpusSheet(sec, label, key, body, again, held) {
          postJ('/lookup/api/plan', {kind: 'corpus', key: key}).then(function (p) {
            var colls = p.collections || [], mark = {}, leave = {};
            ((held && held['new']) || []).forEach(function (x) { mark[x.key] = 'new since these sentences were fetched'; });
            ((held && held.older) || []).forEach(function (x) { mark[x.key] = 'fetched by an older Parseh'; });
            colls.forEach(function (x) { if (!x.ticked) leave[x.key] = true; });
            function dl() {
              if (p.download == null) return null;
              var minus = 0;
              colls.forEach(function (x) {
                var on = !leave[x.key] && !x.why;
                if (x.ticked && !on) minus += x.download || 0;
                if (!x.ticked && on) minus -= x.download || 0;
              });
              return Math.max(0, p.download - minus - (p.have || 0));
            }
            var d0 = dl();
            room(p.disk_peak || p.kept || d0).then(function (r) {
              var c = frag('<p><b>' + esc(label) + '</b>: <b data-dl>' + (d0 != null ? size(d0) : 'its size is not known yet') +
                '</b> will be downloaded.' + (again ? ' The sentences here stay until the new ones are whole.' : '') + '</p>' +
                '<p class="as-dim" data-tatoeba>Tatoeba’s own sentences are always taken.</p>' +
                (p.collections_note ? '<p class="as-dim" data-device-note>' + esc(p.collections_note) + '</p>' : '') +
                (colls.length ? '<p class="as-why">Sentences from other collections, fetched with Tatoeba’s. Each can be left out:</p>' +
                  '<ul class="as-arlangs" data-collections>' + colls.map(function (x) {
                    return '<li><label><input type="checkbox" data-coll="' + esc(x.key) + '"' + (!leave[x.key] && !x.why ? ' checked' : '') +
                      (x.why ? ' disabled' : '') + '><span><b>' + esc(x.name) + '</b> (' + esc(x.licence) + ') &middot; ' +
                      (x.download ? size(x.download) : 'size not known') +
                      (x.sentences ? ', about ' + count(x.sentences) + ' ' + (x.kind === 'solo' ? 'sentences with no translation' : 'translated sentences') : '') +
                      (mark[x.key] ? ' <b class="as-away" data-mark="' + esc(x.key) + '">&middot; ' + esc(mark[x.key]) + '</b>' : '') +
                      '<br><span class="as-dim">' + esc(x.where) + ' &middot; read by the Words door only</span>' +
                      (x.why ? '<br><span class="as-away" data-coll-why>' + esc(x.why) + '</span>' : '') +
                      (x.slow && !x.why ? '<br><span class="as-away" data-coll-slow>' + esc(x.slow) + '</span>' : '') +
                      '</span></label></li>';
                  }).join('') + '</ul>' : '') +
                '<p class="' + (r.fits ? 'as-dim' : 'as-away') + '" data-room' + (r.fits ? '' : ' data-refused') + '>' + esc(roomLine(r)) + '</p>' +
                (p.room ? '<p class="as-away" data-refused>' + esc(p.room) + '</p>' : '') +
                (r.fits ? '<p class="as-dim">On mobile data it counts against your plan. It goes on if you leave Parseh.</p>' : ''));
              var ok = r.fits && !p.room, sh;
              var acts = [{label: ok ? 'Cancel' : 'Close', run: function (s) { s.close('cancel'); }}];
              if (ok) acts.push({label: (again ? 'Rebuild' : 'Get') + (d0 ? ' · ' + size(d0) : ''), primary: true, run: function (s) {
                var out = colls.filter(function (x) { return leave[x.key] || x.why; }).map(function (x) { return x.key; });
                var b = {}, k;
                for (k in body) b[k] = body[k];
                b.leave = out;
                postJ('/lookup/api/getcorpus', b).then(function () { s.close('get'); said(sec, 'Getting ' + lowerFirst(label) + '…'); redraw('reading'); },
                  function (e) { s.close('failed'); said(sec, e.message, true); });
              }});
              sh = K.sheet({title: (again ? 'Rebuild ' : 'Get ') + lowerFirst(label), content: c, actions: acts});
              $$('[data-coll]', sh.body || document).forEach(function (cb) {
                cb.addEventListener('change', function () {
                  leave[cb.getAttribute('data-coll')] = !cb.checked;
                  var n = dl(), shown = n != null ? size(n) : 'its size is not known yet';
                  $$('[data-dl]', sh.body || document).forEach(function (x) { x.textContent = shown; });
                  $$('.dk-primary', sh.el || document).forEach(function (x) {
                    if (/^(Get|Rebuild)/.test(x.textContent)) x.textContent = (again ? 'Rebuild' : 'Get') + (n ? ' · ' + size(n) : '');
                  });
                });
              });
            });
          }, function (e) { said(sec, e.message, true); });
        }
        // ---- THE TRANSLATORS' ROWS (a0.8.3, more translators; lib/lookuppage.py translatorRows on the computer)
        function runnableT(t) {
          if (t.needs === 'app') return !!(A && A.translator);
          return !t.needs;
        }
        // a row's job: its own key, or -- for the translator a Words page fetches, which names none -- the pair's; a
        // shared translator's, wherever it was started
        function modelJob(key, pairKey, t, alt) {
          var js = (RH.jobs || {}).model || {}, k = js[key] ? key : (!alt && js[pairKey]) ? pairKey : '';
          if (!k && t.shared) k = Object.keys(js).filter(function (x) {
            return x.slice(-(t.provider.length + 1)) === '~' + t.provider && (js[x].running || js[x].waiting);
          })[0] || '';
          var j = k ? js[k] : null;
          if (j && (j.state === 'running' || j.state === 'waiting' || j.running || j.waiting)) busy = true;
          return j;
        }
        function forgetMT(t, body) {
          if (!window.ParsehMT) return;
          if (t.shared) ParsehMT.forget(); else ParsehMT.forget(body.code, body.gloss);
        }
        function trRow(sec, t, label, arrow, key, j, p, many, body) {
          var where = t.needs === 'app' ? 'Runs in the Parseh app, on this device.'
            : t.runs === 'server' ? 'Runs on the computer Parseh runs on.' : 'Runs inside the reader itself.';
          var lic = (RH.credits || {})['model:' + t.provider];
          var facts = [];
          if (t.shared) facts.push('One download for every pair it translates.');
          // the memory it needs, and beside it what is free now (a0.8.4): the choice made before the press
          if (t.memory) facts.push('Needs about ' + size(t.memory) + ' of memory while it works' +
                                   (t.asks ? ', and asks for ' + size(t.asks) + ' free before it starts' : '') +
                                   (t.free != null ? ' (' + size(t.free) + ' of memory free now).' : '.'));
          var running = j && (j.state === 'running' || j.state === 'waiting' || j.running || j.waiting);
          var said_ = t.installed ? '<span class="as-ok">&#10003; ' + size(t.size) + '</span>'
            : '<span class="as-dim">&middot; ' + ((p.download || p.kept) ? size(p.download || p.kept) : 'size unknown') + '</span>';
          // the buttons of a row in ONE COLUMN at its end (the reviews' fault 15 / settings 6: "Show this one" beside the
          // text and Remove dropped under it on the left, the same kind of row laid out two ways)
          var act = running ? '<span class="as-progress">getting&hellip; ' + esc(j.said || j.say || j.line || '') + '</span>'
            : t.installed ? '<span class="as-acts">' + (many && !t.in_use ? btn('Show this one', 'dk-primary', ' data-prefer') : '') +
                btn('Remove', '', ' data-drop') + '</span>'
            : btn('Get', 'dk-primary', ' data-get');
          // THE ONE IN USE SAYS SO, ALONE OR AMONG OTHERS (fault 2): one installed makes the pair's reading too
          var inUse = !!(t.installed && t.in_use);
          var li = el('<li data-item="model:' + esc(key) + '"' + (inUse ? ' data-in-use' : '') + '><div class="as-line"><span class="as-grow">' +
            esc(label) + ' ' + said_ + (inUse ? ' <span class="as-ok as-nw" data-in-use-said>&#9679; Shown' + (many && t.chosen ? ', as you chose' : '') + '</span>' : '') +
            '<br><span class="as-dim">' + esc(where + (t.glossing ? ' ' + t.glossing : '') + (facts.length ? ' ' + facts.join(' ') : '')) + '</span>' +
            (lic ? '<br><span class="as-dim" data-lic>' + lic.who + ' &middot; ' + lic.licence + '</span>' : '') +
            (t.noncommercial ? '<br><span class="as-dim" data-nc>Its licence allows non-commercial use only.</span>' : '') +
            '</span>' + act + '</div></li>');
          var g = $('[data-get]', li), d = $('[data-drop]', li), u = $('[data-prefer]', li);
          if (g) g.addEventListener('click', function () {
            getSheet(sec, label, p, function () { return postJ('/lookup/api/getmodel', body); });
          });
          if (u) u.addEventListener('click', function () {
            u.disabled = true;
            postJ('/mt/api/prefer', {from: body.code, to: body.gloss, provider: t.provider}).then(function () {
              forgetMT(t, body); said(sec, t.name + ' reads ' + arrow + ' now.'); redraw('reading');
            }, function (e) { u.disabled = false; said(sec, e.message, true); });
          });
          if (d) d.addEventListener('click', function () {
            K.dialog({title: 'Remove ' + (t.shared ? t.name : 'the ' + arrow + ' model of ' + t.name) + '?',
                      text: (t.shared ? 'It is one download for every pair it translates: removing it here removes it for every pair. ' : '') +
                            // one model for several directions: its files stay while another direction got here uses them
                            ((t.keeps_for || []).length ? 'Its files stay on this device for ' + t.keeps_for.map(function (k) {
                              return nameOf(k.split('-')[0]) + ' \u2192 ' + nameOf(k.split('-')[1]); }).join(', ') +
                              ', which the same model translates.'
                            : 'It is ' + size(t.size) + ' to download again.'),
                      ok: 'Remove', cancel: 'Keep it'}).then(function (ok) {
              if (!ok) return;
              postJ('/lookup/api/dropmodel', body).then(function () { forgetMT(t, body); said(sec, 'Removed.'); redraw('reading'); },
                function (e) { said(sec, e.message, true); });
            });
          });
          return li;
        }
        // review lane I, H3: each language FOLDED TO ONE ROW -- "Persian · 3 of 3 · 73 MB" -- its downloads under it.
        // A size is said wherever one is known (what is here, what a download costs); "size unknown" only when none
        // of what is missing has a size anywhere.  A fold opened stays open while the section redraws.
        var opened = S.rhOpen || (S.rhOpen = {});
        // `more`: the bytes of what else is here and not counted in "N of M" -- a translator beside the one a pair is
        // got with (the app's own beside the first), or kept for another pair: "here" is every byte the card holds (the
        // reviews' fault 3 / settings 3: "under 1 KB here" with 21 MB and 560 MB installed beside it)
        function foldSaid(items, more) {
          var here = items.filter(function (x) { return x.have; }), miss = items.filter(function (x) { return !x.have; });
          var hereB = here.reduce(function (a, x) { return a + (Number(x.haveSize) || 0); }, more || 0);
          var known = miss.filter(function (x) { return x.cost; }), getB = known.reduce(function (a, x) { return a + x.cost; }, 0);
          var words = [here.length + ' of ' + items.length];
          if (!miss.length) words.push(size(hereB));
          else {
            if (here.length || hereB) words.push(size(hereB) + ' here');
            words.push(!known.length ? 'size unknown' : (known.length < miss.length ? 'at least ' : '') + size(getB) + ' to get');
          }
          if (items.some(function (x) { return x.busy; })) words.push('getting…');
          return words.join(' · ');
        }
        // A ROW THAT CANNOT BE GOT, AND WHY (a0.8.3, TO-DO §4): what the computer's page says "Not available", "No
        // model", "Too few yet" for, said here in the same words, with no button
        function naRow(label, kind, key, word, why, after) {
          return el('<li data-item="' + esc(kind + ':' + key) + '" ' + (after ? 'data-after' : 'data-na') + '><div class="as-line"><span class="as-grow">' +
            esc(label) + ' <span class="as-dim as-nw">&middot;&nbsp;' + esc(word) + '</span><br><span class="as-dim" data-why>' +
            esc(why) + '</span></span></div></li>');
        }
        // HOW COMMON EACH MEANING IS (a0.8.7, lib/glosscount.py): the computer's page's row, as a line under the pair's
        // sentences -- what it is, Count / Stop / Go on, its progress, "Counted on <date>"; refused with the reason;
        // on another device and in the app mode it only reads (the count runs on the computer)
        // NOT A DOWNLOAD (app_settings H3): no data-item, so the fold's "n of N" and the card's rows count the same
        // things -- what can be got and is here or not; a count is a job on what is here (data-gc)
        function countRow(code, gloss) {
          var li = el('<li data-gc="' + esc(code + '-' + gloss) + '">' +
            '<div class="as-line"><span class="as-grow">How common each meaning is <span class="as-dim">&middot; reading…</span></span></div></li>');
          var timer = 0, going = false;                 // going: a count was under way at the last answer
          function draw(c) {
            var t = c.task, live = t && (t.state === 'running' || t.state === 'waiting'), said = '', act = '', state;
            // the app sends it (a0.8.7, part A): to a paired computer with the pair's sentences, a job of a0.7.0; the
            // counts stay on that computer, where its glossing reads them; the row follows the job in words
            var j = c.sent, jl = j && (j.state === 'waiting' || j.state === 'taken'), who = j && j.taken_by_name ? ' on ' + j.taken_by_name : '';
            going = !!(live || jl);
            if (c.device && c.sends !== undefined) {
              // no computer can take it: why, and the way out where it is on this device (lib/syncjobs.py why_nobody)
              var nb = c.nobody || {};
              if (jl) { state = 'sent'; said = '<br><span class="as-progress">' + esc('Sent: ' + (j.say || j.state) +
                (j.state === 'waiting' && !j.stuck ? ' — it waits until that computer can take it' : '')) + '</span>'; }
              else if (j && j.state === 'done') { state = 'done'; said = ' <span class="as-ok">&#10003; counted' + esc(who) + '</span><br><span class="as-dim">' +
                esc(((j.result || {}).words ? Number(j.result.words).toLocaleString('en') + ' words. ' : '') +
                    'The counts stay on that computer, where the glossing is done.') + '</span>'; }
              else if (j && j.state === 'failed') { state = 'failed'; said = '<br><span class="as-away">' + esc('It could not be counted' + who + ': ' + (j.reason || j.say || '')) + '</span>'; }
              else { state = 'device'; said = ' <span class="as-dim as-nw">&middot;&nbsp;not counted here</span>'; }
              if (!jl && (c.sends || []).length) act = btn(j && j.state === 'done' ? 'Count again' : 'Count on a computer', j && j.state === 'done' ? '' : 'dk-primary', ' data-gc-do="send"');
              else if (!jl && !(j && j.state === 'done')) said += '<br><span class="as-dim" data-gc-nobody="' + esc(nb.why || '') + '">' + esc(nb.say || 'No paired computer can count this pair.') +
                (nb.why === 'pair' ? ' <a href="/m/settings/devices/">Settings → Devices</a> pairs one.' : '') + '</span>';
              li.setAttribute('data-gc-state', state);
              li.innerHTML = '<div class="as-line"><span class="as-grow">How common each meaning is' + said +
                '<br><span class="as-dim">' + esc(c.what) + '</span><br><span class="as-dim" data-gc-device>This device counts nothing itself: a computer of yours does it.</span></span>' + act + '</div>';
              var sb = $('[data-gc-do]', li);
              if (sb) sb.addEventListener('click', function () {
                sb.disabled = true;
                Parseh.lend('/lookup/api/count', {method: 'POST', headers: {'Content-Type': 'application/json'},
                  body: JSON.stringify({code: code, gloss: gloss, 'do': 'start'})}, {defer: true}).then(function (r) { going = r.ok; ask(); }, function () { ask(); });
              });
              clearTimeout(timer);
              if (jl && document.body.contains(li)) timer = setTimeout(function () { ask(); }, 2000);
              return;
            }
            if (live) {
              state = 'running';
              said = '<span class="as-progress">' + esc(t.stopping ? 'Stopping: within a minute' : (t.line || 'Counting') +
                (t.total ? ' · ' + Math.min(100, Math.round(100 * (t.done || 0) / t.total)) + ' %' : '')) + '</span>';
              if (!c.device && !t.stopping) act = btn('Stop', '', ' data-gc-do="stop"');
            } else if (t && (t.state === 'stopped' || t.state === 'failed') && !c.done) {
              state = t.state;
              said = '<br><span class="as-away">' + esc(t.state === 'failed' ? 'It failed: ' + (t.error || t.line || '') : t.line || 'Stopped') + '</span>';
              if (!c.device && c.can) act = btn('Go on', 'dk-primary', ' data-gc-do="go-on"');
            } else if (c.done) {
              state = 'done';
              said = ' <span class="as-ok">&#10003; counted on ' + esc(c.done.when || 'this computer') + '</span>';
              if (!c.device && c.can) act = btn('Count again', '', ' data-gc-do="start"');
            } else if (!c.can && !c.device) {
              state = 'refused';
              said = '<br><span class="as-dim" data-why>' + esc(c.why) + '</span>';
            } else if (c.device) {
              state = 'device';
              said = ' <span class="as-dim as-nw">&middot;&nbsp;not counted</span>';
            } else {
              state = 'ready';
              said = '<br><span class="as-dim">' + esc(c.about) + ' Only when you press Count; until then Parseh glosses without it.</span>';
              act = btn('Count', 'dk-primary', ' data-gc-do="start"');
            }
            li.setAttribute('data-gc-state', state);
            li.innerHTML = '<div class="as-line"><span class="as-grow">How common each meaning is' + said +
              '<br><span class="as-dim">' + esc(c.what) + '</span>' +
              (c.device ? '<br><span class="as-dim" data-gc-device>The count runs on the computer Parseh runs on: this device only shows it.</span>' : '') +
              '</span>' + act + '</div>';
            var b = $('[data-gc-do]', li);
            if (b) b.addEventListener('click', function () { b.disabled = true; ask({'do': b.getAttribute('data-gc-do')}); });
            clearTimeout(timer);
            if (live && document.body.contains(li)) timer = setTimeout(function () { ask(); }, 2000);
          }
          function ask(body) {
            postJ('/lookup/api/' + (body ? 'count' : 'countstate'), Object.assign({code: code, gloss: gloss}, body || {}))
              .then(function (r) { if (r && r.count) draw(r.count); },
                    function (e) {
                      if (going && !body) { if (document.body.contains(li)) timer = setTimeout(ask, RETRY); return; }
                      var g = $('.as-grow', li); if (g) g.insertAdjacentHTML('beforeend', '<br><span class="as-away">' +
                      esc((e && e.message) || 'It did not answer.') + '</span>'); });
          }
          ask();
          return li;
        }
        function nameOf(code) {
          var x = (RH.glosses || []).filter(function (G) { return G.code === code; })[0];
          return x ? x.name : code;
        }
        // EVERY PAIR THE COMPUTER'S PAGE OFFERS (a0.8.3, TO-DO §4): the card has the same "glossed in" picker as
        // /settings/reading-help/ (lib/lookuppage.py rowsOf), so English glossed in Italian can be had here too, and
        // its rows are that page's rows for the pair picked: the dictionaries of its varieties, the sentences and the
        // model of the pair (and of every other pair already here, to remove), the sentences of its varieties, its
        // character parts, word models and frequency list -- each one that cannot be got says why, in the page's words
        var glossOf = S.rhGloss || (S.rhGloss = {});
        function langCard(L) {
          var c = el('<details class="as-card as-fold" data-lang-card="' + esc(L.code) + '"><summary><span class="as-grow">' +
            // review mend (P11): the English name after the language's own only when they differ ("English", not
            // "English · English")
            '<span class="as-langname"><span lang="' + esc(L.code) + '" dir="auto">' + esc(L.native) + '</span>' +
            (String(L.native || '').trim().toLowerCase() === String(L.name || '').trim().toLowerCase() ? '' : ' &middot; ' + esc(L.name)) +
            '</span><br><span class="as-dim" data-fold-said></span></span></summary><ul class="as-list"></ul></details>');
          var ul = $('ul', c), d = L.dict || {}, g = glossOf[L.code] || L.gloss || 'en', items = [];
          var pick = el('<li class="as-gloss"><label class="as-line"><span class="as-grow">Glossed in</span>' +
            '<select data-gloss="' + esc(L.code) + '" aria-label="' + esc(L.name) + ' glossed in">' +
            (RH.glosses || []).map(function (G) {
              return '<option value="' + esc(G.code) + '"' + (G.code === g ? ' selected' : '') + '>' + esc(G.name) + '</option>';
            }).join('') + '</select></label></li>');
          ul.appendChild(pick);
          $('select', pick).addEventListener('change', function (e) {
            glossOf[L.code] = e.target.value;
            var again = langCard(L);
            again.open = true;
            opened[L.code] = true;
            c.replaceWith(again);
          });
          function add(label, kind, key, have, haveSize, getBody, dropRoute, getRoute, held) {
            var j = jobOf(kind, key), p = plan(kind, key);
            items.push({have: !!have, haveSize: haveSize, cost: Number(p.download || p.kept) || 0,
                        busy: !!(j && (j.state === 'running' || j.state === 'waiting'))});
            var li = row(label, kind, key, have, haveSize, getBody, dropRoute, getRoute, held);
            if (!dropRoute) { var dd = $('[data-drop]', li); if (dd) dd.remove(); }
            ul.appendChild(li);
          }
          function na(label, kind, key, word, why, after) { ul.appendChild(naRow(label, kind, key, word, why, after)); }
          add('Dictionary', 'dict', L.code, d.have, d.size, {code: L.code}, 'dropdict', 'getdict', d);
          (d.varieties || []).forEach(function (v) {
            add('Dictionary · ' + v.name, 'dict', v.key, v.have, v.size, {code: v.key}, 'dropdict', 'getdict', v);
          });
          // a0.8.5: its lists of sounds (lib/soundlist.py), for the words its dictionary gives no sound -- no meanings
          (L.sounds || []).forEach(function (x) {
            add(x.what + ' · ' + x.name, 'sounds', x.key, !!x.have, x.size, {code: L.code, key: x.key}, 'dropsounds', 'getsounds', x);
          });
          // a0.8.7: THE DICTIONARIES IN THE LANGUAGE ITSELF (lib/owndict.py), which the Dictionary door reads on this
          // device with nothing else reachable: each its size to download, its size here, Get / Rebuild / Remove, as
          // the computer's Reading help offers them (/lookup/api/getown, dropown); fetched from its source and built
          // here.  One row per source, so a second way to have the file (a copy from a paired computer, if the owner
          // allows it) is one more button in the row's actions, not a row redrawn
          (L.own || []).forEach(function (x) {
            add('In ' + L.name + ' · ' + x.name + (x.licence ? ' (' + x.licence + ')' : ''), 'own', x.key, !!x.have, x.size,
                {key: x.key}, 'dropown', 'getown', x);
          });
          var pairs = [g];
          (L.corpora || []).forEach(function (r) { if (pairs.indexOf(r.gloss) < 0) pairs.push(r.gloss); });
          pairs.forEach(function (gl) {
            var cor = (L.corpora || []).filter(function (r) { return r.gloss === gl; })[0];
            var label = 'Sentences people translated · ' + nameOf(L.code) + '–' + nameOf(gl), key = L.code + '-' + gl;
            if (!cor && gl === L.code) na(label, 'corpus', key, 'Not available',
              'A language glossed in itself has nothing to translate: pick what its glosses are written in above.');
            else if (!cor && L.needs_dict) na(label, 'corpus', key, 'After the dictionary',
              L.name + ' is written without spaces between its words, so its dictionary comes first: the sentences are cut into words with it.', true);
            else add(label, 'corpus', key, !!cor, cor && cor.size, {code: L.code, gloss: gl}, 'dropcorpus', 'getcorpus', cor);
            // THE PAIR'S SENTENCES AS A PLACE A LINK LANDS (a0.8.7): the twin of the computer's
            // /settings/reading-help/#sentences-<language>-<gloss> (Settings -> Models, "not tested")
            if (ul.lastElementChild && !document.getElementById('sentences-' + key)) ul.lastElementChild.id = 'sentences-' + key;
            if (gl === g && gl !== L.code) ul.appendChild(countRow(L.code, gl));
          });
          (L.corpus_varieties || []).forEach(function (cv) {
            var cor = (cv.have || []).filter(function (r) { return r.gloss === g; })[0], n = (cv.counted || {})[g];
            var label = 'Sentences people translated · ' + cv.name + '–' + nameOf(g), key = cv.key + '-' + g;
            if (!cor && !(n && n.offered)) na(label, 'corpus', key, n ? 'Too few yet' : 'None yet', n
              ? 'Tatoeba has only ' + n.pairs + ' sentences in ' + cv.name + ' translated into ' + nameOf(g) +
                ', too few to be worth the download (Parseh offers ' + RH.variety_floor + ' or more).'
              : 'Parseh offers ' + cv.name + '’s sentences translated into English: Tatoeba has few or none into ' + nameOf(g) + '.');
            else add(label, 'corpus', key, !!cor, cor && cor.size, {code: cv.key, gloss: g}, 'dropcorpus', 'getcorpus', cor);
            if (ul.lastElementChild && !document.getElementById('sentences-' + key)) ul.lastElementChild.id = 'sentences-' + key;
          });
          // THE TRANSLATORS (a0.8.3, more translators): as the computer's page draws them (lib/lookuppage.py
          // translatorRows), one row per translator this device has for the pair picked and for every pair that
          // keeps a download of its own; one the page cannot run (the app's own, in an app without it) is not shown
          var mpairs = [g], more = 0, seenShared = {};
          (L.model_more || []).forEach(function (gl) { if (mpairs.indexOf(gl) < 0) mpairs.push(gl); });
          mpairs.forEach(function (gl) {
            var arrow = nameOf(L.code) + ' → ' + nameOf(gl), label = 'Translation model · ' + arrow;
            var ts = (((L.translators || {})[gl]) || []).map(function (x) {
              var t = {}, f = (RH.translators || {})[x.provider] || {}, k;
              for (k in f) t[k] = f[k];
              for (k in x) t[k] = x[k];
              return t;
            }).filter(runnableT);
            if (gl === L.code) { na(label, 'model', L.code + '-' + gl, 'No model', 'A translation is between two languages.'); return; }
            if (!ts.length) {
              na(label, 'model', L.code + '-' + gl, 'No model',
                 (L.model_why || {})[gl] || 'No translator Parseh knows has a model for ' + arrow + '.');
              return;
            }
            var here = ts.filter(function (t) { return t.can && t.installed; }), by = (L.model_by || {})[gl] || '';
            // a pair beside the one picked is there for what it keeps: its installed translators alone, never a shared
            // one (a row of the pair picked already), under a heading naming the pair (the reviews' fault 5 /
            // settings 9: "Persian → English" rows in the Persian–Italian card with nothing to say why)
            if (gl !== g) {
              ts = here.filter(function (t) { return !t.shared; });
              if (!ts.length) return;
              ul.appendChild(el('<li class="as-beside" data-beside="' + esc(L.code + '-' + gl) + '"><b>Kept for ' + esc(arrow) +
                '</b><br><span class="as-dim">Translators this device keeps for ' + esc(arrow) + ', another pair of ' +
                esc(L.name) + ': there to read it, or to remove.</span></li>'));
            }
            // THEY WORK TOGETHER (a0.8.10): said once above them, where this device shows two the glossing asks for
            var tg = gl === g && ts.filter(function (t) { return t.wanted; }).length > 1 ? (L.together || {})[gl] : null;
            if (tg) ul.appendChild(el('<li class="as-beside" data-together="' + esc(L.code + '-' + gl) + '"><b>Translators for ' + esc(arrow) +
              '</b> <span class="' + (tg.missing ? 'as-dim' : 'as-ok') + '">' + (!tg.missing ? '&#10003; All here' : tg.missing > 1 ? 'Both wanted' : 'One is missing') +
              '</span><br><span class="as-dim">' + esc(tg.text) + '</span></li>'));
            var wantsSome = ts.some(function (t) { return t.wanted; });
            ts.forEach(function (t) {
              var key = L.code + '-' + gl + '~' + t.provider, tl = t.name + ' · ' + arrow;
              if (!t.can) { na(tl, 'model', key, 'No model', t.why_none || t.name + ' has no model for ' + arrow + '.'); return; }
              var j = modelJob(key, L.code + '-' + gl, t, t.provider !== by), mine = wantsSome ? t.wanted : t.provider === by, p = plan('model', key);
              if (mine && gl === g) items.push({have: !!t.installed, haveSize: t.size, cost: Number(p.download || p.kept) || 0,
                busy: !!(j && (j.state === 'running' || j.state === 'waiting'))});
              else if (t.installed && !(t.shared && seenShared[t.provider])) more += Number(t.size) || 0;
              if (t.shared && t.installed) seenShared[t.provider] = true;
              var tli = trRow(sec, t, tl, arrow, key, j, p, here.length > 1, {code: L.code, gloss: gl, provider: t.provider});
              // THE PAIR'S TRANSLATORS AS A PLACE A LINK LANDS (a0.8.4): a reader whose translator refused for memory
              // links here, /m/settings/reading/#translators-fa-en (lib/mt.js failure)
              if (gl === g && !$('[data-tr-anchor]', ul)) { tli.id = 'translators-' + L.code + '-' + gl; tli.setAttribute('data-tr-anchor', ''); }
              ul.appendChild(tli);
            });
            // NO TRANSLATOR HERE CAN HAVE THE PAIR (the review's fault 18, a dead end): where to turn, said once
            if (gl === g && !ts.some(function (t) { return t.can; })) na('A machine’s reading · ' + arrow, 'model', L.code + '-' + gl + '~none',
              'Where to turn', 'None of the translators ' + (A ? 'the app runs' : 'this device has') + ' has ' + arrow +
              '. Glossed in a language one of them has, ' + L.name + ' gets a machine’s reading here; and Parseh on a ' +
              'computer can get a translator for any two of its languages, for the books and videos read from it.');
          });
          if (L.pack) {
            var pk = (RH.packs || {})[L.pack] || {};
            add('Character components' + (pk.name ? ' · ' + pk.name : ''), 'components', L.pack, !!pk.have, pk.size, {source: L.pack},
                'dropdecomposition', 'getdecomposition');
          }
          // the word analyzer's own models (Chinese: pkuseg), as the computer's page offers them
          if (L.word_models) {
            var wm = L.word_models;
            if (!wm.have && !wm.analyzer) na('Word models', 'words', L.code, 'Analyzer missing',
              'The analyzer itself (' + wm.packages + ') is not in this version of the app, so its models would serve nothing.');
            else {
              // REMOVE, AS EVERY ROW HERE HAS (a0.8.3 phase 2, review-settings 8): the device's word models can be
              // taken off it (lib/getwords.py remove); its dialog says what goes with them
              add('Word models', 'words', L.code, !!wm.have, wm.size, {code: L.code}, 'dropwords', 'getwords');
            }          }
          // the Words door's ranks (a0.8.0, lib/getfreq.py): a language its source has no list for is said so
          if (L.freq && (L.freq.have || L.freq.available)) {
            add('Frequency list', 'freq', L.code, !!L.freq.have, L.freq.size, {code: L.code}, 'dropfreq', 'getfreq');
          } else if (L.freq) {
            na('Frequency list', 'freq', L.code, 'None to get', 'No frequency list exists for ' + L.name + ': Words ranks its words by its sentences.');
          }
          $('[data-fold-said]', c).textContent = foldSaid(items, more);
          if (opened[L.code]) c.open = true;
          c.addEventListener('toggle', function () { opened[L.code] = c.open; });
          return c;
        }
        body.innerHTML = '<p class="as-why">For a book or a video nobody has glossed: look its words up. Each is downloaded ' +
          'once; its size is said before.</p><div data-mine></div><details class="as-card as-more" data-other><summary>' +
          'Other languages &middot; ' + other.length + '</summary><div data-others></div></details>' +
          '<div class="as-card" data-shared><h3>Shared by every language</h3><ul class="as-list"></ul></div>' +
          '<div class="as-card" data-arasaac><h3>Pictograms (ARASAAC)</h3><p class="as-why">Pictures for pages and exercises. ' +
          'CC BY-NC-SA.</p><div class="dk-row" data-dkit></div></div>';
        // every download started here, with its bar, Stop and Start again (a0.8.3 item 6); the pictograms' in their own
        // card, where Get was tapped (drawArasaac)
        leftOpen(body, ['reading', 'reading-queue']);
        // GLOSSING BY PARSEH (a0.8.7, part C; lib/glossladder.js): what its computer glosses each pair with, and no
        // button (this device installs nothing for glossing); and the online dictionaries' switch, this device's own.
        // Mounted once, at the first answer (above), and kept across redraws
        if (S.glEl) {
          body.insertBefore(S.onEl, body.firstChild.nextSibling);
          body.insertBefore(S.glEl, body.firstChild.nextSibling);
        }
        mine.forEach(function (L) { $('[data-mine]', body).appendChild(langCard(L)); });
        if (!mine.length) $('[data-mine]', body).innerHTML = '<p class="as-dim">No book or video is here yet: every language is below.</p>';
        other.forEach(function (L) { $('[data-others]', body).appendChild(langCard(L)); });
        var oth = $('[data-other]', body);
        if (opened.__other) oth.open = true;
        // LANDED FROM A READER'S LINK (a0.8.4): the pair's translators scrolled to, once
        if (S.rhLand) {
          var land = S.rhLand.kind === 'lang' ? $('[data-lang-card="' + S.rhLand.code + '"]', body)
            : document.getElementById((S.rhLand.kind || 'translators') + '-' + S.rhLand.code + '-' + S.rhLand.gloss);
          S.rhLand = null;
          if (land) setTimeout(function () { land.scrollIntoView({block: 'start'}); }, 0);
        }
        oth.addEventListener('toggle', function () { opened.__other = oth.open; });
        var syn = RH.syn || {};
        $('[data-shared] ul', body).appendChild(row('English synonyms', 'synonyms', '', !!syn.have, syn.size, {}, 'dropsyn', 'getsyn'));
        var cj = (RH.packs || {}).cjkvi || {};
        $('[data-shared] ul', body).appendChild(row('Character components · ' + (cj.name || 'CJKVI-IDS'), 'components', 'cjkvi', !!cj.have,
          cj.size, {source: 'cjkvi'}, 'dropdecomposition', 'getdecomposition'));
        drawArasaac(sec, $('[data-arasaac]', body), ar);
        clearTimeout(rhTimer);
        // a download ended (a translator got, perhaps): every page asks again who translates (lib/mt.js)
        if (S.rhBusy && !busy && window.ParsehMT) ParsehMT.forget();
        S.rhBusy = busy;
        if (busy) rhTimer = setTimeout(function () { if (S.open === 'reading') redraw('reading'); }, 2500);
      }).catch(function (e) {
        clearTimeout(rhTimer);
        if (S.rhBusy) rhTimer = setTimeout(function () { if (S.open === 'reading') redraw('reading'); }, RETRY);
        else said(sec, e.message, true);
      });
    }
    function drawArasaac(sec, card, ar) {
      var row = $('.dk-row', card);
      if (!ar) { row.innerHTML = '<span class="as-dim">Not on this Parseh.</span>'; return; }
      var st = ar.arasaac || {}, wv = ar.words || {};
      function words(update) {
        return postJ('/settings/api/arasaac/words', {update: !!update}).then(function () { redraw('reading'); },
          function (e) { said(sec, e.message, true); });
      }
      if (st.bytes && st.subset) {
        // PICTURES FOR WORDS ONLY (a0.8.0): said as what it is, never as "part of it"
        row.innerHTML = '<span class="as-ok">&#10003; Pictures for Words only: ' + (st.pictograms || 0) + ' &middot; ' + size(st.bytes) + '</span>' +
          btn('Update', '', ' data-words-update') + btn('Remove', '', ' data-drop');
        $('[data-words-update]', row).addEventListener('click', function () { words(true); });
      } else if (st.bytes) {
        row.innerHTML = '<span class="as-ok">&#10003; ' + size(st.bytes) + '</span>' +
          (st.state === 'installed' && st.pictograms && !st.categories ?
            '<span class="as-dim" data-no-categories>Update to get the categories Words offers as topics.</span>' + btn('Update', '', ' data-update') : '') +
          btn('Remove', '', ' data-drop');
        var up = $('[data-update]', row);
        if (up) up.addEventListener('click', function () {
          postJ('/settings/api/arasaac/update', {}).then(function () { redraw('reading'); }, function (e) { said(sec, e.message, true); });
        });
      }
      if (st.bytes) {
        $('[data-drop]', row).addEventListener('click', function () {
          K.dialog({title: 'Remove the pictograms?', text: 'They are ' + size(st.bytes) + ' to download again.',
                    ok: 'Remove', cancel: 'Keep them'}).then(function (ok) {
            if (ok) postJ('/settings/api/arasaac/remove', {all: true}).then(function () { redraw('reading'); },
              function (e) { said(sec, e.message, true); });
          });
        });
      }
      // THE PICTOGRAMS' FETCH WHERE IT WAS STARTED (a0.8.3 phase 2, review-settings 15): the piece every download has
      // (its bar, size, Stop, Start again; lib/tasklist.js) in this card; while it runs, no Get beside it
      // drawn anew only when the fetch starts or ends as the piece hears it -- never from the state's own word, which
      // can lag the piece's, so that a drawing does not call for the next one (the piece's Stop would never hold still)
      if (S.arLive === undefined) S.arLive = !!(st.running || (st.job && st.job.state === 'running'));
      var running = S.arLive;
      var tb = el('<div data-ar-task hidden></div>');
      card.insertBefore(tb, row);
      function mount() {
        window.ParsehTasks.mount(tb, ['arasaac'], {changed: function (list) {
          var live = list.some(function (t) { return t.state === 'running' || t.state === 'waiting'; });
          if (live !== S.arLive && document.contains(tb) && S.open === 'reading') { S.arLive = live; redraw('reading'); }
        }});
      }
      if (window.ParsehTasks) mount();
      else { var sc = document.createElement('script'); sc.src = '/lib/tasklist.js'; sc.onload = mount; document.head.appendChild(sc); }
      if (running) { row.innerHTML = ''; return; }
      arasaacPicker(sec, card, ar);
      if (wv.ids && !st.bytes) {
        // one wording for one button, as the Words door says it (review-settings 18); "…": a sheet asks first
        var w = el(btn('Get the pictures for Words &middot; ' + size((wv.plan && wv.plan.download) || 0) + '&hellip;', '', ' data-get-words'));
        w.addEventListener('click', function () {
          getSheet(sec, 'The pictures for Words: ' + wv.ids + (wv.ids === 1 ? ' pictogram' : ' pictograms'), wv.plan || {}, function () {
            return postJ('/settings/api/arasaac/words', {});
          });
        });
        row.appendChild(w);
      }
    }
    // EVERY LANGUAGE AND SIZE THE COMPUTER'S PAGE OFFERS (a0.8.3, TO-DO §4; lib/arasaacpage.py): the app offered the
    // English words only, at two sizes.  Now each language ARASAAC has words in is a box (English ticked where none is
    // here), one that is here has its Remove, one ARASAAC has (almost) no words in says so, and the size is picked as
    // there; Get asks the server's plan for what is ticked and opens the sheet with its size and the room
    function arasaacPicker(sec, card, ar) {
      var st = ar.arasaac || {}, here = st.locales || {};
      var P = S.arPick || (S.arPick = {locales: null, px: null});
      if (!P.locales) {
        P.locales = {};
        if (!Object.keys(here).length) P.locales.en = true;
      }
      if (!P.px) P.px = st.resolution || ((ar.sizes || []).filter(function (z) { return z.default; })[0] || {}).px || 300;
      var langs = (ar.languages || []).map(function (L) {
        var name = '<span lang="' + esc(L.code) + '" dir="auto">' + esc(L.native) + '</span>' +
          (L.native === L.name ? '' : ' &middot; ' + esc(L.name));
        if (!L.offered) return '<li data-ar-lang="' + esc(L.code) + '" data-na><span class="as-grow">' + name +
          '<br><span class="as-dim" data-why>' + esc(L.why) + '</span></span></li>';
        if (L.here) return '<li data-ar-lang="' + esc(L.code) + '"><span class="as-grow"><span class="as-ok">&#10003;</span> ' + name +
          '</span>' + btn('Remove', '', ' data-ar-remove="' + esc(L.code) + '"') + '</li>';
        return '<li data-ar-lang="' + esc(L.code) + '"><label><input type="checkbox" data-ar-tick="' + esc(L.code) + '"' +
          (P.locales[L.code] ? ' checked' : '') + '><span>' + name + ' <span class="as-dim">&middot; ' +
          size(L.raw) + (L.measured ? '' : ' (about)') + '</span></span></label></li>';
      }).join('');
      var sizes = (ar.sizes || []).map(function (z) {
        return '<label><input type="radio" name="as-arpx" value="' + z.px + '" data-ar-px="' + z.px + '"' +
          (P.px === z.px ? ' checked' : '') + '><span>' + z.px + ' pixels <span class="as-dim">&middot; about ' +
          size(z.mean * (ar.pictograms || 0)) + '</span></span></label>';
      }).join('');
      var box = el('<div data-ar-pick><p class="as-why">The words to find them by, in each language ARASAAC has:</p>' +
        '<ul class="as-arlangs">' + langs + '</ul><p class="as-why">Their size:</p><div class="as-arsize" role="radiogroup" ' +
        'aria-label="size of the pictures">' + sizes + '</div><div class="dk-row" data-dkit data-ar-go></div></div>');
      var was = $('[data-ar-pick]', card);
      if (was) card.replaceChild(box, was); else card.appendChild(box);
      function ticked() { return Object.keys(P.locales).filter(function (c) { return P.locales[c] && !here[c]; }); }
      function go() {
        var row = $('[data-ar-go]', box), want = ticked();
        // what is here, at another size, is fetched again at the new one: the plan says what that costs
        var locs = want.length ? want : (st.bytes && st.resolution && st.resolution !== P.px ? Object.keys(here) : []);
        if (!locs.length) {
          row.innerHTML = '<span class="as-dim">' + (st.bytes ? 'Tick a language to add its words.' : 'Tick a language.') + '</span>';
          return;
        }
        postJ('/settings/api/arasaac/plan', {locales: locs, resolution: P.px}).then(function (p) {
          var label = 'Pictograms, ' + locs.map(function (c) {
            return ((ar.languages || []).filter(function (L) { return L.code === c; })[0] || {}).name || c;
          }).join(', ') + ', ' + P.px + ' pixels';
          row.innerHTML = '';
          var b = el(btn('Get &middot; ' + size(Math.max(0, (p.download || 0) - (p.have || 0))), 'dk-primary',
                         ' data-get-arasaac="' + P.px + '"'));
          b.addEventListener('click', function () {
            getSheet(sec, label, p, function () { return postJ('/settings/api/arasaac/get', {locales: locs, resolution: P.px}); });
          });
          row.appendChild(b);
          if (p.replaces) row.appendChild(el('<span class="as-dim">The pictures here are replaced: they are all of one size.</span>'));
        }, function (e) { row.innerHTML = '<span class="as-bad">' + esc(e.message) + '</span>'; });
      }
      $$('[data-ar-tick]', box).forEach(function (t) {
        t.addEventListener('change', function () { P.locales[t.getAttribute('data-ar-tick')] = t.checked; go(); });
      });
      $$('[data-ar-px]', box).forEach(function (r) {
        r.addEventListener('change', function () { if (r.checked) { P.px = Number(r.value); go(); } });
      });
      $$('[data-ar-remove]', box).forEach(function (b) {
        b.addEventListener('click', function () {
          var c = b.getAttribute('data-ar-remove');
          var L = (ar.languages || []).filter(function (x) { return x.code === c; })[0] || {};
          K.dialog({title: 'Remove the ' + (L.name || c) + ' words?', text: 'It frees ' + size(L.kept_bytes || 0) +
                    '; the pictures stay. Getting them back is a ' + size(L.raw) + ' download.', ok: 'Remove', cancel: 'Keep it'}).then(function (ok) {
            if (ok) postJ('/settings/api/arasaac/remove', {locale: c}).then(function () { redraw('reading'); },
              function (e) { said(sec, e.message, true); });
          });
        });
      });
      go();
    }
    // THE SIZE BEFORE, AND THE ROOM (decision 6): a download that will not fit is refused before it starts
    function getSheet(sec, label, plan, run) {
      // NOTHING TO FETCH: its files are here already for another of its directions (one model, several directions)
      var none = plan.download === 0 && plan.kept > 0;
      var dl = none ? 0 : plan.download || plan.kept, need = none ? 0 : plan.disk_peak || plan.kept || dl;
      room(need).then(function (r) {
        var c = frag((none ? '<p><b>' + esc(label) + '</b>: <b data-dl>nothing to download</b>: its files are on this ' +
            'device already, for another of its directions.</p>' :
          '<p><b>' + esc(label) + '</b>: <b data-dl>' + (dl ? size(dl) : 'its size is not known yet') + '</b> ' +
          'will be downloaded' + (plan.kept && plan.kept !== dl ? ', ' + size(plan.kept) + ' kept' : '') + '.</p>') +
          '<p class="' + (r.fits ? 'as-dim' : 'as-away') + '" data-room' + (r.fits ? '' : ' data-refused') + '>' + esc(roomLine(r)) + '</p>' +
          (r.fits ? '<p class="as-dim">On mobile data it counts against your plan. It goes on if you leave Parseh.</p>' : ''));
        var acts = [{label: r.fits ? 'Cancel' : 'Close', run: function (s) { s.close('cancel'); }}];
        if (r.fits) acts.push({label: 'Get' + (dl ? ' · ' + size(dl) : ''), primary: true, run: function (s) {
          run().then(function () { s.close('get'); said(sec, 'Getting ' + lowerFirst(label) + '…'); redraw('reading'); },
            function (e) { s.close('failed'); said(sec, e.message, true); });
        }});
        K.sheet({title: 'Get ' + lowerFirst(label), content: c, actions: acts});
      });
    }

    /* ================================================================ LANGUAGES AND LOOK */
    function drawLanguages(sec, body) {
      return getJ('/m/settings/api/levels').then(function (lv) {
        var T = window.Parseh && Parseh.theme;
        var now = T ? T.get() : 'auto';
        var themes = [['auto', 'As the device'], ['light', 'Light'], ['dark', 'Dark'], ['sepia', 'Sepia']];
        var here = lv.languages.filter(function (L) { return (L.here.books || 0) + (L.here.videos || 0); });
        var levelsOf = here.length ? here : lv.languages;
        body.innerHTML = '<div class="as-card"><h3>Theme</h3><div class="as-chips" role="radiogroup" aria-label="theme">' +
          themes.map(function (t) {
            return '<button type="button" class="as-chip" role="radio" data-theme-set="' + t[0] + '" aria-checked="' + (now === t[0]) + '">' + t[1] + '</button>';
          }).join('') + '</div></div>' +
          '<div class="as-card" data-levels><h3>The levels&rsquo; names</h3><p class="as-why">What each level is called in the ' +
          'reader and the player, per language. Tap one to rename it.</p></div>' +
          '<div class="as-card" data-lookups><h3>Dictionary lookup</h3><p class="as-why">Per language: the established one, ' +
          'the new one, still being improved: it finds more inflected and variant forms, and sometimes the wrong entry; ' +
          'or both.</p></div>' +
          '<div class="as-card"><h3>Languages</h3><p class="as-why">Eleven, with what each has on this device. A new ' +
          'language cannot be added on this device.</p><ul class="as-list" data-langs></ul></div>';
        $$('[data-theme-set]', body).forEach(function (b) {
          b.addEventListener('click', function () {
            if (T) T.set(b.getAttribute('data-theme-set'));
            $$('[data-theme-set]', body).forEach(function (x) { x.setAttribute('aria-checked', String(x === b)); });
          });
        });
        var lk = $('[data-lookups]', body);
        lv.languages.forEach(function (L) {
          if (!L.own) return;
          var line = el('<div class="as-line"><span class="as-grow as-langname">Dictionary lookup for ' + esc(L.name) + '</span></div>');
          var chips = el('<div class="as-chips" role="radiogroup" aria-label="Dictionary lookup for ' + esc(L.name) + '"></div>');
          // THREE STATES (the owner, 12-26): the one kept, else the default here, is the one checked
          var now = L.lookup_choice || L.lookup;
          [['established', 'The established one'], ['new', 'The new one (still being improved)'], ['both', 'Both']].forEach(function (t) {
            var c = el('<button type="button" class="as-chip" role="radio" data-lookup-set="' + esc(L.code) + ':' + t[0] +
                       '" aria-checked="' + (now === t[0]) + '">' + t[1] + '</button>');
            c.addEventListener('click', function () {
              var ch = {};
              ch['dict_lookup:' + L.code] = {v: t[0], at: Date.now() / 1000};
              postJ('/__prefs', {settings: ch, by: 'settings'}).then(function () {
                try { localStorage.setItem('dict_lookup:' + L.code, t[0]); } catch (e) {}
                said(sec, 'Saved.'); redraw('languages');
              }, function (e) { said(sec, e.message, true); });
            });
            chips.appendChild(c);
          });
          lk.appendChild(line);
          lk.appendChild(chips);
          // ONE PLAIN SENTENCE PER STATE, and whether the language's new lookup is finished (its row on by default)
          var rr = L.lookup_rule || {}, dflt = rr['default'] === 'new' ? 'the new one' : 'the established one';
          var s = now === 'both'
            ? 'Wherever a word is looked up and shown, both answers are given where they differ, the default one first. A gloss ' +
              'Parseh writes, a practice pack and a link take one: the default.'
            : 'Words are looked up by ' + (now === 'new' ? 'the new one' : 'the established one') + '.';
          s += ' The choice acts in the Dictionary, in a word\u2019s meaning in a book\u2019s or a video\u2019s panel, and in ' +
               'Parseh\u2019s own glossing.' + (now === 'both' ? '' : ' Under an answer, \u201cWhat the other lookup finds\u201d shows what the other one would have found.');
          if (rr.rule === 'on' || rr.rule === 'with analyzer')
            s += ' The new lookup for ' + L.name + ' is complete' + (rr.rule === 'on' ? ': it is the default (' + dflt + ' here)' : '') +
                 (L.lookup_panel === 'established' ? '; for a word you tap in a book or a video, the established one answers unless you choose \u201cnew\u201d or \u201cboth\u201d here, whatever its default elsewhere.' : '.');
          else s += ' The new lookup for ' + L.name + ' is not finished yet: the established one is the default.';
          lk.appendChild(el('<p class="as-why" data-lookup-said="' + esc(L.code) + '">' + esc(s) + '</p>'));
          // A ROW "WITH ANALYZER" (a0.8.7): the default is the new lookup only where the word analyzer is here; the
          // app cannot add one, so where it is missing the line says so (the computer's page links to its door)
          var r = L.lookup_rule || {};
          if (r.rule === 'with analyzer')
            lk.appendChild(el('<p class="as-why" data-lookup-rule="' + esc(L.code) + '">By default ' + esc(L.name) +
              ' uses the new lookup where its word analyzer is installed. ' + (r['default'] === 'new'
                ? 'It is installed on this device.' : 'It is not in this version of the app, so the default here is the established one.') +
              ' The choice above, once made, wins either way.</p>'));
        });
        var lb = $('[data-levels]', body);
        levelsOf.forEach(function (L) {
          if (!L.levels.length) return;
          lb.appendChild(el('<div class="as-line"><span class="as-grow as-langname"><span lang="' + esc(L.code) + '" dir="auto">' +
            esc(L.native) + '</span> &middot; ' + esc(L.name) + '</span></div>'));
          var chips = el('<div class="as-chips"></div>');
          L.levels.forEach(function (x, i) {
            var c = el('<button type="button" class="as-chip" data-level="' + esc(x.key) + '">' + (i + 1) + ' &middot; <span dir="auto">' +
              esc(x.name || x.default) + '</span></button>');
            c.addEventListener('click', function () {
              K.dialog({title: 'This level’s name', field: {label: lv.max + ' characters at most; empty gives back “' + x.default + '”',
                        value: x.name || x.default, dir: 'auto'}, ok: 'Rename'}).then(function (v) {
                if (v === null) return;
                v = v.trim();
                if (v.length > lv.max) { said(sec, 'At most ' + lv.max + ' characters.', true); return; }
                var ch = {};
                ch[x.key] = {v: v === x.default ? '' : v, at: Date.now() / 1000};
                postJ('/__prefs', {settings: ch, by: 'settings'}).then(function () {
                  try { localStorage.setItem(x.key, ch[x.key].v); } catch (e) {}
                  said(sec, 'Renamed.'); redraw('languages');
                }, function (e) { said(sec, e.message, true); });
              });
            });
            chips.appendChild(c);
          });
          lb.appendChild(chips);
        });
        var ul = $('[data-langs]', body);
        lv.languages.forEach(function (L) {
          var n = [];
          if (L.here.books) n.push(L.here.books + ' book' + (L.here.books === 1 ? '' : 's'));
          if (L.here.videos) n.push(L.here.videos + ' video' + (L.here.videos === 1 ? '' : 's'));
          ul.appendChild(el('<li class="as-line"><span class="as-grow"><span lang="' + esc(L.code) + '" dir="auto">' + esc(L.native) +
            '</span> &middot; ' + esc(L.name) + '</span><span class="as-dim">' + (n.join(', ') || 'nothing yet') + '</span></li>'));
        });
      }).catch(function (e) { said(sec, e.message, true); });
    }

    /* ================================================================ YOUR PROMPTS (decision 7: no Skills) */
    function drawPrompts(sec, body) {
      return postJ('/settings/api/prompts/state', {}).then(function (st) {
        var ps = st.prompts || [], surf = {};
        (st.surfaces || []).forEach(function (s) { surf[s.id] = s.label; });
        body.innerHTML = '<p class="as-why">The prompts you wrote for a chatbot. Copy one into a chatbot app from the page ' +
          'it is for; here you take them out, bring them in, and delete them.</p><div class="as-card"><ul class="as-list" ' +
          'data-prompts></ul><div class="dk-row" data-dkit>' + btn('Bring one in&hellip;', 'dk-primary', ' data-import') + '</div></div>';
        var ul = $('[data-prompts]', body);
        if (!ps.length) ul.innerHTML = '<li class="as-dim">None yet. Parseh&rsquo;s own prompts are always there.</li>';
        ps.forEach(function (p) {
          var li = el('<li data-prompt="' + esc(p.id) + '"><div class="as-line"><span class="as-grow"><b dir="auto">' + esc(p.name) +
            '</b><br><span class="as-dim">' + esc(surf[p.surface] || p.surface || '') + '</span></span></div><div class="dk-row" data-dkit>' +
            btn('Share&hellip;', '', ' data-share') + btn('Delete&hellip;', '', ' data-delete') + '</div></li>');
          $('[data-share]', li).addEventListener('click', function () {
            var name = 'prompt.json';
            fetch('/settings/api/prompts/export?id=' + encodeURIComponent(p.id), {credentials: 'same-origin'}).then(function (r) {
              if (!r.ok) throw new Error('the answer was ' + r.status);
              var cd = r.headers.get('Content-Disposition') || '';
              var m = /filename\*=UTF-8''([^;]+)/i.exec(cd);
              if (m) try { name = decodeURIComponent(m[1]); } catch (e) {}
              return r.blob();
            }).then(function (b) { return B.share(name, 'application/json', b, p.name); })
              .then(function () { said(sec, p.name + ': handed to the share sheet.'); }, function (e) { said(sec, e.message, true); });
          });
          $('[data-delete]', li).addEventListener('click', function () {
            K.dialog({title: 'Delete “' + p.name + '”?', text: 'It is gone from this device; a computer it synced to keeps it until it syncs again.',
                      ok: 'Delete', cancel: 'Keep it'}).then(function (ok) {
              if (!ok) return;
              postJ('/settings/api/prompts/delete', {id: p.id}).then(function () { said(sec, 'Deleted.'); redraw('prompts'); },
                function (e) { said(sec, e.message, true); });
            });
          });
          ul.appendChild(li);
        });
        $('[data-import]', body).addEventListener('click', function () {
          B.pickFile(['.json', 'application/json'], false).then(function (files) {
            var f = files && files[0];
            if (!f) return;
            return f.text().then(function (t) { return postJ('/settings/api/prompts/import', {data: t}); }).then(function (j) {
              said(sec, '“' + ((j.prompt || {}).name || f.name) + '” is here' + (j.renamed_from ? ' (renamed: one of that name was here)' : '') + '.');
              redraw('prompts');
            });
          }).catch(function (e) { said(sec, 'Not brought in: ' + e.message, true); });
        });
      }).catch(function (e) { said(sec, e.message, true); });
    }

    /* ================================================================ ABOUT */
    function drawAbout(sec, body) {
      return getJ('/m/settings/api/summary').then(function (s) {
        body.innerHTML = '<div class="as-card"><div class="as-line"><span class="as-grow">Parseh</span><b data-version>' +
          esc(s.version) + '</b></div>' + '<div class="as-line"><span class="as-grow">' + esc(appSaid().name) +
          '</span><b data-appver dir="auto">' + esc(appSaid().long) + '</b></div></div>' +
          '<div class="as-card"><h3>When something goes wrong</h3><p class="as-why">The fault report: what Parseh wrote down ' +
          'while it ran, with anything private taken out. Nothing is sent by itself.</p><div class="dk-row" data-dkit>' +
          btn('Share the report&hellip;', '', ' data-fault-share') + btn('See it', '', ' data-fault-see') + '</div></div>' +
          '<div class="as-card"><div class="dk-row" data-dkit><a class="dk-btn" href="/guide/">The guide</a>' +
          '<a class="dk-btn" href="/licences/">Licences</a></div><p class="as-why">Free software, GPL 3 or later.</p></div>';
        function report() { return getJ('/m/settings/api/fault').then(function (j) { return j.text; }); }
        $('[data-fault-share]', body).addEventListener('click', function () {
          report().then(function (t) { return B.share('parseh-fault-report.txt', 'text/plain', t, ''); })
            .then(function () { said(sec, 'The report is handed to the share sheet.'); }, function (e) { said(sec, e.message, true); });
        });
        $('[data-fault-see]', body).addEventListener('click', function () {
          report().then(function (t) {
            var pre = document.createElement('pre');
            pre.className = 'as-pre';
            pre.textContent = t;
            K.sheet({title: 'The fault report', content: pre, actions: [{label: 'Close', run: function (s2) { s2.close('x'); }}]});
          });
        });
      }).catch(function (e) { said(sec, e.message, true); });
    }

    var DRAW = {devices: drawDevices, jobs: drawJobs, holds: drawHolds, backups: drawBackups, reading: drawReading,
                languages: drawLanguages, prompts: drawPrompts, about: drawAbout};
    var NAMES = {};
    $$('.as-row[data-go]').forEach(function (r) { NAMES[r.getAttribute('data-go')] = $('.as-rname', r).textContent; });

    // the app back from the background: what a sync or a job may have changed is read again, where it is drawn
    window.addEventListener('parseh:resume', function () {
      summary();
      if (S.open) redraw(S.open);
    });
    summaryKnown();
    summary();
    var first = document.body.getAttribute('data-open');
    // A READER'S LINK TO A PAIR'S TRANSLATORS (a0.8.4: a translator that refused for memory, lib/mt.js failure):
    // /m/settings/reading/#translators-<language>-<gloss> opens that language's card, glossed in that language
    // and (a0.8.7) /m/settings/reading/#sentences-<language>-<gloss>, the pair's sentences people translated: the
    // twin of the computer's anchor (Settings -> Models, "not tested ... Fetch them"); a variety's key opens its
    // language's card
    var land = /^#(translators|sentences)-([a-z]{2,3}(?:\.[a-z0-9_]{1,16})?)-([a-z]{2,3})$/.exec(location.hash);
    if (land && first === 'reading') {
      S.rhLand = {kind: land[1], code: land[2], gloss: land[3]};
      var lc = land[2].split('.')[0];
      (S.rhGloss || (S.rhGloss = {}))[lc] = land[3];
      var ro = S.rhOpen || (S.rhOpen = {});
      ro[lc] = true;
      ro.__other = true;          // where the language has nothing on the shelf, its card is under "Other languages"
    }
    // the Dictionary door's links (a0.8.7): a language's card (#lang-fa), a pair's glossing card (#glossing-fa-en)
    var door = /^#(?:lang-([a-z]{2,3})|glossing-([a-z]{2,3}(?:\.[a-z0-9_]{1,16})?)-([a-z]{2,3}))$/.exec(location.hash);
    if (door && first === 'reading') {
      S.glAsk = location.hash;
      S.rhLand = door[1] ? {kind: 'lang', code: door[1]} : {kind: 'glossing', code: door[2], gloss: door[3]};
      if (door[1]) { (S.rhOpen || (S.rhOpen = {}))[door[1]] = true; S.rhOpen.__other = true; }
    }
    if (first) open(first);
    else twoChanged();
    S.ready = true;
  }
  if (window.ParsehBridge && window.Devkit) start();
  else {
    document.addEventListener('parseh:bridge', start);
    window.addEventListener('load', start);
  }
})();

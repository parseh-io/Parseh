// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — sync on a thing's own page (a0.7.0, lane E; docs/sync.md).

     ParsehLease.hold(spec, holder) -> Promise<lease>   spec: {unit} or {path}; lease.release(), lease.releaseWhenGone(el)

   THE MARK.  A build whose source changed through sync (a book's reader, a
   studio PDF) gets a mark that says so, with a button to build it again;
   nothing rebuilds on its own.  (Until a0.8.0 a banner here also said that a
   question waited; sync asks none now.)

   ANOTHER VERSION, AS AN EDITOR OPENS (a0.8.0, the owner's decision 4a).
   Before an editor takes its lease, every reachable partner is asked whether
   it has another version of the unit (a newer one, or one changed there too);
   one that does is offered there and then: "Take <partner>'s version" (written
   here at once, this computer's kept for a day, the page reloaded) or "Keep
   editing this one".  A partner that does not answer within a moment is not
   waited for.

   THE DELETE BOX (a0.8.0, the owner's decision 2).
     ParsehSync.askDelete({unit} | {kind, id}, {what, title}) -> Promise of
       'plain'       no partner: the page asks as it always did;
       'everywhere'  "Delete on every device": the page deletes, asking no more;
       'here'        "Remove from this device only": done here already;
       null          cancelled.

   THE LEASE.  An editor open on a unit holds it against sync (lib/synclock.py):
   the studio editor, a video's phrase editor, an exercise's form, a deck's
   options.  It takes a lease when it opens, renews it every minute while it is
   open and gives it back when it closes; a page that dies without a word lets
   it run out after two minutes.  While a sync is writing the unit, the editor
   cannot open: it says so and opens a moment later, by itself.

   Which unit: the page says it (body[data-sync-unit], written by the server),
   or the server knows it by the page's address.  Loaded by lib/parseh.js on
   every page it serves, and by the studio's own templates. */
(function () {
  'use strict';
  if (window.ParsehLease || location.protocol === 'file:') return;
  var API = '/settings/api/devices/';
  var KEEP_EVERY = 60000;
  // the app mode (a0.7.1): <html data-app>, set in the head before this runs
  var APP = !!document.documentElement.getAttribute('data-app');

  function post(route, body, beacon) {
    var data = JSON.stringify(body || {});
    if (beacon) {
      // A PAGE BEING LEFT: a beacon (a plain-text body needs no question first) AND a keepalive fetch, since
      // either may be dropped as the page goes; a second close is answered "not held" and changes nothing
      try { if (navigator.sendBeacon) navigator.sendBeacon(API + route, new Blob([data], {type: 'text/plain'})); }
      catch (e) { /* the fetch below still goes */ }
    }
    return fetch(API + route, {method: 'POST', credentials: 'same-origin', keepalive: !!beacon,
                               headers: {'Content-Type': 'application/json'}, body: data})
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { j.status = r.status; return j; }); });
  }
  function here() {
    var b = document.body;
    var u = b && b.getAttribute('data-sync-unit');
    return u ? {unit: u, path: location.pathname} : {path: location.pathname};
  }

  /* ---------------------------------------------------------------- the waiting note */
  var note = null;
  function waiting(on, text) {
    if (!on) { if (note) { note.remove(); note = null; } return; }
    if (!note) {
      note = document.createElement('div');
      note.setAttribute('data-sync-busy', '');
      note.setAttribute('role', 'status');
      note.style.cssText = 'position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:2147483000;' +
        'max-width:calc(100vw - 32px);box-sizing:border-box;padding:10px 14px;border-radius:8px;font:14px/1.4 system-ui,sans-serif;' +
        'background:var(--ink,#222);color:var(--bg,#fff);box-shadow:0 4px 18px #0004';
      document.body.appendChild(note);
    }
    note.textContent = text;
  }

  function Lease(token, ticket) {
    var self = this, timer = null, gone = false;
    this.token = token;
    function keep() {
      if (gone || !token) return;
      post('lease-keep', {token: token}).then(function (j) {
        if (j && j.kept === false && !gone) {
          // it ran out (a sleeping laptop): take a new one for the same unit
          post('lease-open', self.spec).then(function (k) { if (k && k.token) token = self.token = k.token; });
        }
      }).catch(function () {});
    }
    if (token) timer = setInterval(keep, KEEP_EVERY);
    /* ON A DEVICE (a0.7.1, 3D, kit item 7): a resume renews the lease at once (it lapsed while the app was away),
       and a lease that cannot be taken again is said in the device's words, not the computer's */
    if (APP) {
      var again = function () {
        if (gone || !token || document.visibilityState === 'hidden') return;
        post('lease-keep', {token: token}).then(function (j) {
          if (!j || j.kept !== false || gone) return;
          post('lease-open', self.spec).then(function (k) {
            if (k && k.token) { token = self.token = k.token; waiting(false); return; }
            waiting(true, 'Sync is writing this document just now. What you typed is kept on this device; ' +
                          'the text opens again in a moment.');
            setTimeout(again, 2000);
          }).catch(function () {});
        }).catch(function () {});
      };
      window.addEventListener('parseh:resume', again);
      document.addEventListener('visibilitychange', again);
    }
    this.release = function () {
      if (gone) return; gone = true; clearInterval(timer);
      if (token || ticket) post('lease-close', {token: token, ticket: ticket}, true).catch(function () {});
    };
    this.releaseWhenGone = function (el) {
      if (!el) return self;
      var mo = new MutationObserver(function () { if (!el.isConnected) { mo.disconnect(); self.release(); } });
      mo.observe(document.body, {childList: true, subtree: true});
      return self;
    };
    window.addEventListener('pagehide', function () { self.release(); });
  }
  function ticketOf() { return Math.random().toString(36).slice(2) + Date.now().toString(36); }

  /* ---------------------------------------------------------------- a box of the page's own (a0.8.0)
     the other version as an editor opens, and the delete box: a dialog over the page, plain sentences, Escape and
     the backdrop cancel.  Each choice is a button with what it does said UNDER it (a0.8.0 UX review 16), the
     buttons one under the other, the width of the box on a phone and at least 44 px high; the keyboard's focus
     starts on the choice that changes nothing (`focus`, else Cancel), never on one that deletes or replaces.
     A paragraph is a string, or a list of strings and {b: text} (a name set apart in bold). */
  function boxStyle() {
    if (document.getElementById('parseh-sync-box-css')) return;
    var st = document.createElement('style');
    st.id = 'parseh-sync-box-css';
    st.textContent = '.pss-choices{display:flex;flex-direction:column;align-items:stretch;gap:10px;margin-top:4px}' +
      '.pss-choice{display:flex;flex-direction:column;align-items:flex-start;gap:3px}' +
      '.pss-choice button{min-height:44px;padding:0 14px;border-radius:9px;font:600 14.5px system-ui,sans-serif;cursor:pointer;' +
      'border:1px solid var(--pss-rule);background:var(--pss-bg);color:var(--pss-ink);text-align:center}' +
      '.pss-choice small{font-size:13px;line-height:1.35;color:var(--pss-dim)}' +
      '.pss-look{margin:4px 0 0;max-height:40vh;overflow:auto;padding:8px 10px;border-radius:8px;font:12.5px/1.45 ui-monospace,monospace;' +
      'white-space:pre-wrap;word-break:break-word;background:var(--pss-well);color:var(--pss-ink);border:1px solid var(--pss-rule)}' +
      '.pss-look .add{color:var(--pss-add)}.pss-look .del{color:var(--pss-del)}' +
      '@media (max-width:520px){.pss-choice{align-items:stretch}.pss-choice button{width:100%}}';
    document.head.appendChild(st);
  }
  // THE PAGE'S OWN COLOURS, read as drawn: not every page names --bg (the studio's dark theme names --ink only, and
  // its light text came out on a white box), so the box takes the page's computed ground and ink
  function colours() {
    var none = function (c) { return !c || c === 'transparent' || /rgba\(\s*0,\s*0,\s*0,\s*0\s*\)/.test(c); };
    var cs = getComputedStyle(document.body), bg = cs.backgroundColor;
    if (none(bg)) bg = getComputedStyle(document.documentElement).backgroundColor;
    if (none(bg)) bg = '#ffffff';
    var m = /(\d+)\D+(\d+)\D+(\d+)/.exec(bg) || [0, 255, 255, 255];
    var dark = (0.2126 * m[1] + 0.7152 * m[2] + 0.0722 * m[3]) / 255 < 0.5;
    return {dark: dark, bg: bg, ink: dark ? '#f1ecee' : '#222222', dim: dark ? '#c9bfc3' : '#555555', rule: dark ? '#6b6066' : '#bbbbbb',
            add: dark ? '#86d99f' : '#1b6e33', del: dark ? '#ff9a90' : '#b3261e', well: dark ? 'rgba(255,255,255,.07)' : 'rgba(0,0,0,.05)'};
  }
  function para(t) {
    var p = document.createElement('p');
    [].concat(t).forEach(function (part) {
      if (part && typeof part === 'object') {
        var b = document.createElement('b'); b.setAttribute('dir', 'auto'); b.textContent = part.b; p.appendChild(b);
      } else p.appendChild(document.createTextNode(String(part)));
    });
    return p;
  }
  // dismiss: what Escape or a click beside the box answers (null, cancelled, unless a notice says otherwise)
  function box(text, buttons, attr, dismiss) {
    boxStyle();
    return new Promise(function (resolve) {
      var back = document.createElement('div');
      back.setAttribute(attr, '');
      back.style.cssText = 'position:fixed;inset:0;z-index:2147483100;background:#0006;display:flex;align-items:center;' +
        'justify-content:center;padding:16px;box-sizing:border-box';
      var d = document.createElement('div');
      d.setAttribute('role', 'dialog'); d.setAttribute('aria-modal', 'true');
      d.setAttribute('lang', 'en'); d.setAttribute('dir', 'ltr');
      var C = colours();
      d.style.cssText = 'max-width:30rem;width:100%;max-height:calc(100vh - 32px);overflow:auto;box-sizing:border-box;' +
        'padding:18px 18px 14px;border-radius:12px;font:15px/1.45 system-ui,sans-serif;background:' + C.bg + ';' +
        'color:' + C.ink + ';box-shadow:0 8px 30px #0005;border:1px solid ' + C.rule;
      ['bg', 'ink', 'dim', 'rule', 'add', 'del', 'well'].forEach(function (k) { d.style.setProperty('--pss-' + k, C[k]); });
      text.forEach(function (t, i) {
        var p = para(t);
        p.style.cssText = 'margin:0 0 10px' + (i ? ';color:var(--pss-dim);font-size:14px' : '');
        d.appendChild(p);
      });
      var why = document.createElement('p'); why.setAttribute('data-box-why', ''); why.setAttribute('role', 'alert');
      why.style.cssText = 'margin:0 0 10px;font-size:14px;color:var(--pss-del)'; why.hidden = true;
      d.appendChild(why);
      var row = document.createElement('div');
      row.className = 'pss-choices';
      var done = false, focusOn = null;
      function end(v) { if (done) return; done = true; back.remove(); document.removeEventListener('keydown', key, true); resolve(v); }
      var none = dismiss === undefined ? null : dismiss;
      function key(e) { if (e.key === 'Escape') { e.preventDefault(); end(none); } }
      buttons.forEach(function (o) {
        var wrap = document.createElement('div'); wrap.className = 'pss-choice';
        var b = document.createElement('button');
        b.type = 'button'; b.textContent = o.label; b.setAttribute('data-box', o.value || 'cancel');
        // white on the house's deep red in both themes; the accent (light pink in a dark theme) takes the ground's ink
        if (o.danger) b.style.cssText = 'background:#b3261e;color:#fff;border-color:transparent';
        else if (o.primary) b.style.cssText = 'background:var(--accent,#be3455);color:' + (C.dark ? '#1b1416' : '#fff') + ';border-color:transparent';
        if (o.off) { b.disabled = true; b.style.opacity = '.55'; b.style.cursor = 'default'; }
        wrap.appendChild(b);
        if (o.note) {
          var n = document.createElement('small'); n.textContent = o.note; n.setAttribute('data-box-note', o.value || 'cancel');
          n.id = 'pss-note-' + Math.random().toString(36).slice(2); b.setAttribute('aria-describedby', n.id);
          wrap.appendChild(n);
        }
        row.appendChild(wrap);
        if (!o.off && (o.focus || (!focusOn && !o.value))) focusOn = b;
        b.addEventListener('click', function () {
          if (o.stay) { o.stay(wrap, b); return; }            // a look, in the box: it stays open
          if (!o.run) { end(o.value || null); return; }
          Array.prototype.forEach.call(row.querySelectorAll('button'), function (x) { x.disabled = true; });
          why.hidden = true;
          o.run().then(function (v) { end(v); }, function (e) {
            why.textContent = (e && e.message) || String(e); why.hidden = false;
            Array.prototype.forEach.call(row.querySelectorAll('button'), function (x) {
              x.disabled = x === b || x.style.opacity === '.55';
            });
          });
        });
      });
      d.appendChild(row);
      back.appendChild(d);
      back.addEventListener('click', function (e) { if (e.target === back) end(none); });
      document.addEventListener('keydown', key, true);
      document.body.appendChild(back);
      var first = focusOn || row.querySelector('button:not([disabled])'); if (first) first.focus();
    });
  }
  // a line's time, short (UX review 12 and 16): "today 04:45", "yesterday 21:10", "3 Dec, 09:02"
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
  function nounOf(uid) {
    return {book: 'book', video: 'video', doc: 'document', note: 'note', deck: 'deck', item: 'exercise'}[String(uid || '').split(':')[0]] || 'page';
  }
  // the partners asked as the editor opens: an answer is waited for this long at most (the server's own wait is shorter)
  var OTHER_WAIT = 4000;
  function otherVersion(spec) {
    var asked = post('other-version', spec).catch(function () { return null; });
    var late = new Promise(function (r) { setTimeout(function () { r(null); }, OTHER_WAIT); });
    return Promise.race([asked, late]).then(function (j) {
      var o = j && j.unit && (j.others || [])[0];
      if (!o) return;
      var what = 'this ' + nounOf(j.unit), mine = APP ? 'this device' : 'this computer';
      var at = o.at ? short(o.at) : '';
      // UX review 16: when and where it changed, the name set apart, a look at the difference, and the same
      // "kept for a day" in both cases
      var lead = o.state === 'newer'
        ? ['A newer version of ' + what + ' is on ', {b: o.name}, at ? ': changed there ' + at + '.' : '.']
        : [what.charAt(0).toUpperCase() + what.slice(1) + ' was changed here and on ', {b: o.name},
           ' since they last agreed' + (at ? ' (there ' + at + ').' : '.')];
      return box([lead, 'Take it before you edit, or keep editing the version here.'],
        [{label: 'Take ' + o.name + '’s version', value: 'take', primary: true,
          note: 'The version here is replaced; ' + mine + '’s is kept for a day (Settings → ' +
                (APP ? 'Your computers' : 'Devices') + ' can put it back).',
          run: function () {
           return post('take-version', {unit: j.unit, partner: o.partner}).then(function (t) {
             if (t.ok === false || t.status >= 400) throw new Error(t.error || 'It could not be taken.');
             return 'take';
           });
         }},
         {label: 'Look at the difference', value: 'look',
          note: 'The lines taking it would replace here (-) and bring (+). Nothing is changed.',
          stay: function (wrap, b) {
            var shown = wrap.querySelector('[data-box-diff]');
            if (shown) { shown.remove(); return; }
            b.disabled = true;
            post('other-diff', {unit: j.unit, partner: o.partner}).then(function (t) {
              b.disabled = false;
              var pre = document.createElement('pre'); pre.className = 'pss-look'; pre.setAttribute('data-box-diff', '');
              pre.setAttribute('dir', 'ltr');
              if (t.ok === false || t.status >= 400) pre.textContent = t.error || 'The difference could not be read.';
              else String(t.text || 'Nothing tells the two apart.').split('\n').forEach(function (line) {
                var sp = document.createElement('span'); sp.textContent = line + '\n';
                if (/^\+(?!\+\+)/.test(line)) sp.className = 'add'; else if (/^-(?!--)/.test(line)) sp.className = 'del';
                pre.appendChild(sp);
              });
              wrap.appendChild(pre);
            }, function () { b.disabled = false; });
          }},
         {label: 'Keep editing this one', value: 'keep', focus: true,
          note: 'At the next sync the newer change wins; the other is kept for a day.'}], 'data-sync-other').then(function (v) {
        if (v === 'take') { location.reload(); return new Promise(function () {}); }   // the page comes back with it
      });
    });
  }

  function hold(spec, holder) {
    spec = Object.assign({}, spec || here(), {holder: holder || 'editor'});
    return otherVersion(spec).then(function () { return holdNow(spec); });
  }
  function holdNow(spec) {
    return new Promise(function (resolve) {
      var tries = 0, ticket = null, left = false;
      // a page left while its lease is on its way still lets go: by the ticket it sent
      function leaving() { left = true; if (ticket) post('lease-close', {ticket: ticket}, true).catch(function () {}); }
      window.addEventListener('pagehide', leaving);
      (function ask() {
        ticket = ticketOf();
        spec.ticket = ticket;
        post('lease-open', spec).then(function (j) {
          if (left) return;
          if (j.status === 409 && tries < 150) {
            tries++;
            waiting(true, j.error || 'Sync is writing this just now; it opens in a moment.');
            setTimeout(ask, 2000);
            return;
          }
          waiting(false);
          window.removeEventListener('pagehide', leaving);
          var l = new Lease(j.token || null, ticket); l.spec = spec; l.unit = j.unit || null;
          resolve(l);
        }).catch(function () {
          waiting(false); window.removeEventListener('pagehide', leaving);
          var l = new Lease(null, ticket); l.spec = spec; resolve(l);
        });
      })();
    });
  }
  /* ---------------------------------------------------------------- the delete box (a0.8.0) */
  function askDelete(thing, opts) {
    opts = opts || {};
    return post('delete-choice', thing || {}).then(function (j) {
      if (!j || j.ok === false || !(j.partners || []).length) return 'plain';
      var title = opts.title ? '\u201c' + opts.title + '\u201d' : 'this ' + (opts.what || nounOf(j.owner));
      var others = j.partners.length === 1 ? j.partners[0] : 'the other devices';
      var here = j.here || {};
      // WHAT HAPPENS, in one sentence (a0.8.5): a deletion that arrives by sync is kept there for a day, not put in a
      // trash
      var everywhere = 'It goes to the trash here. On ' + others + ' it is deleted at the next sync, and kept there for a day.';
      var gone = j.gone || null;
      var name = opts.title ? {b: '\u201c' + opts.title + '\u201d'} : title.charAt(0).toUpperCase() + title.slice(1);
      var mine = APP ? 'device' : 'computer';
      if (gone && gone.state !== 'elsewhere') {
        // NOT ON THIS DEVICE, AND DELETED (a0.8.5): nothing to choose.  OK presses the page's own delete, which answers
        // that it was already gone and takes it off the page
        var lead = gone.state === 'deleted'
          ? [name, ' was already deleted'].concat(gone.by ? [' on ', {b: gone.by}] : [' here'],
                                                  [gone.at ? ' (' + short(gone.at) + ').' : '.'])
          : [name, ' is no longer on this ' + mine + '.'];
        return box([lead, 'It is taken off this page.'],
          [{label: 'OK', value: 'everywhere', primary: true, focus: true}], 'data-sync-gone', 'everywhere');
      }
      if (gone) {
        // KEPT ON A PARTNER ONLY (removed from here, or never fetched): deleting it there is still offered, and works
        var on = (gone.partners || []).join(' and ') || others;
        return box([[name, ' is not on this ' + mine + '. It is on ', {b: on}, '.']],
          [{label: 'Delete on every device', value: 'everywhere', danger: true,
            note: 'On ' + on + ' it is deleted at the next sync, and kept there for a day.'},
           {label: 'Cancel', value: null, focus: true}], 'data-sync-delete');
      }
      if (j.device) {
        // a0.8.1 (decision 13): on a device the box deletes only; making room is Where it is -> Leave on <computer>
        return box([(opts.question || 'Delete ' + title + '?'),
                    'To make room without deleting, use Where it is \u2192 Leave on ' + others + '.'],
          [{label: 'Delete on every device', value: 'everywhere', danger: true, note: everywhere},
           {label: 'Cancel', value: null, focus: true}], 'data-sync-delete');
      }
      return box([(opts.question || 'Delete ' + title + '?')],
        [{label: 'Delete on every device', value: 'everywhere', danger: true, note: everywhere},
         {label: 'Remove from this device only', value: 'here', off: !here.ok,
          note: here.ok ? 'It stays on ' + others + ', and you can fetch it back.'
            : 'Not possible here: ' + (here.why || 'it cannot be removed from this device now.').replace(/^./, function (c) { return c.toLowerCase(); }),
          run: function () {
            return post('remove-here', thing).then(function (r) {
              if (r.ok === false || r.status >= 400) throw new Error(r.error || 'It could not be removed.');
              return 'here';
            });
          }},
         {label: 'Cancel', value: null, focus: true}], 'data-sync-delete');
    }, function () { return 'plain'; });
  }
  window.ParsehSync = {askDelete: askDelete, otherVersion: otherVersion};

  window.ParsehLease = {hold: hold, here: here,
    // the app mode's "changed on <partner>" notice (below): what it holds, for a page or a suite to read
    changed: function () { return {unit: CH.uid, seq0: CH.seq0, shown: CH.shown || null, keys: CH.keys || []}; }};

  /* ---------------------------------------------------------------- the mark */
  function mark(info) {
    var m = document.createElement('div');
    m.setAttribute('data-sync-ood', '');
    m.setAttribute('role', 'status');
    m.style.cssText = 'display:flex;flex-wrap:wrap;gap:6px 12px;align-items:center;padding:7px 14px;' +
      'font:13.5px/1.4 system-ui,sans-serif;background:var(--boxbg,#eee);color:var(--ink,#222);border-bottom:1px dashed var(--rule,#999)';
    var s = document.createElement('span');
    s.textContent = 'Out of date: ' + (info.what || 'this was built') + ' from an older source; its source changed through sync.';
    s.style.flex = '1 1 16rem';
    m.appendChild(s);
    // the page's own build button, where it has one: the studio's Build PDF; a book is rebuilt here, by its own
    // __build (Parseh.buildBook, which sends it to a paired computer when this one cannot and "send" is on)
    var own = document.getElementById('btn-build');
    var book = /^book:([^/]+\/[^/]+)$/.exec(info.unit || '');
    var b = document.createElement(own || book ? 'button' : 'a');
    b.textContent = own ? 'Build again' : 'Rebuild';
    b.setAttribute('data-sync-rebuild', '');
    if (own) { b.type = 'button'; b.addEventListener('click', function () { own.click(); m.remove(); }); }
    else if (book && window.Parseh && window.Parseh.buildBook) {
      b.type = 'button';
      var stale = [].concat(info.what || []).join(' ');
      b.addEventListener('click', function () {
        window.Parseh.buildBook('/books/' + book[1].split('/').map(encodeURIComponent).join('/') + '/__build',
          'the book', {what: /PDF/.test(stale) ? 'pdf' : 'html', button: b,
            say: function (text, bad) { s.textContent = text; s.style.color = bad ? 'var(--danger,#b00)' : ''; },
            done: function () { setTimeout(function () { location.reload(); }, 900); }});
      });
    } else b.href = '/books/';
    m.appendChild(b);
    document.body.insertBefore(m, document.body.firstChild);
  }
  function look() {
    var spec = here();
    if (/^\/settings\//.test(location.pathname)) return;
    post('unit', spec).then(function (j) {
      if (!j || j.ok === false || !j.unit) return;
      if (j.out_of_date) mark(j);
      if (APP) changedStart(j);
    }).catch(function () {});
  }

  /* ---------------------------------------------------------------- CHANGED ON <PARTNER> (a0.7.1, fix D)
     IN THE APP MODE ONLY (docs/app-ui.md, 3C, 3D and 3E: "This … was changed on <partner>: your changes are kept",
     with Look at theirs).  Drawn here, by itself, on every page whose unit the server knows -- a deck, a document in
     the editor, a video, a book -- so no page has a line of it.

     HOW IT KNOWS.  The `unit` answer carries the unit's version (lib/unitchanges.py): the newest change of it in the
     change log (`seq`), and the newest one a partner's sync wrote here (`from`, an adopt, with the partner's name).
     The page notes `seq` as the version it drew, and asks again every 20 s and on every resume: a `from` newer than
     that is a change sync brought while the page was open.  (The open-editor rule, docs/sync.md: a unit an editor
     holds a lease on waits, so while the lease is held this never comes.)

     WHILE THE APP WAS AWAY.  A draft is the person's changes to the version the page showed when it was typed; that
     version is kept beside the drafts, under `sync-seen:<unit>` (lib/drafts.py, the device's store, never synced),
     written when the page goes to the background or is left and whenever it has a draft, and dropped when it has none.
     A page opened again with its drafts back and a `from` newer than that mark says so on opening.

     THE PAGE'S DRAFTS are the keys of the device's store that name the page (its address, `chunk:/youtube/v/<id>/`,
     `editor:/studio/doc/<id>`) or its unit (`exercise:<deck>:new`).  Nothing is ever thrown away here:
       Reload            the page again, at once: its drafts come back with it, over the partner's version;
       Look at theirs    the drafts put aside (`sync-aside:<unit>`) and the page reloaded on the partner's version;
                         there, Bring mine back returns them, Throw mine away drops them;
       ×                 not now: the page goes on, the drafts as they are.
     A page that has something to do before it is reloaded (lib/appmedia.js: its draft sent, its lease let go, the
     edit mode to come back to) hears `parseh:unit-reload` first. */
  var CH = {uid: null, seq0: 0, ack: 0, bar: null, timer: null, seenSet: false, v: null};
  var CH_EVERY = 20000;
  var DR = '/__drafts/';
  function dUrl(k) { return DR + encodeURIComponent(k); }
  function dGet(k) {
    return fetch(dUrl(k), {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { return j && j.draft ? j.draft.value : null; }, function () { return null; });
  }
  function dPut(k, v, keepalive) {
    return fetch(dUrl(k), {method: 'PUT', credentials: 'same-origin', keepalive: !!keepalive,
                           headers: {'Content-Type': 'application/json'}, body: JSON.stringify({value: v})})
      .then(function (r) { return r.ok; }, function () { return false; });
  }
  function dDel(k) {
    return fetch(dUrl(k), {method: 'DELETE', credentials: 'same-origin'}).then(function (r) { return r.ok; }, function () { return false; });
  }
  function seenKey() { return 'sync-seen:' + CH.uid; }
  function asideKey() { return 'sync-aside:' + CH.uid; }
  function belongs(key) {
    if (/^sync-(seen|aside):/.test(key)) return false;
    var stem = location.pathname.replace(/\/(index\.html)?$/, '').replace(/\/edit$/, '');
    if (stem.length > 1 && key.indexOf(stem) >= 0) return true;
    var name = CH.uid.slice(CH.uid.indexOf(':') + 1).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    return new RegExp('(^|[:/])' + name + '([:/]|$)').test(key);
  }
  // the page's drafts: [key]
  function mine() {
    return fetch(DR, {credentials: 'same-origin', cache: 'no-store'})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { return ((j && j.drafts) || []).map(function (d) { return d.key; }).filter(belongs); },
            function () { return []; });
  }
  function noun() {
    return {book: 'book', video: 'video', doc: 'document', note: 'note', deck: 'deck', item: 'exercise'}[CH.uid.split(':')[0]] || 'page';
  }
  function who(from) {
    return (from && from.name) || (window.Devkit && Devkit.words && Devkit.words.partnerName()) || 'a paired computer';
  }
  function ask(only) {
    var spec = here(); if (only) spec.only = 'version';
    return post('unit', spec).then(function (j) { return j && j.unit === CH.uid ? j.version : null; }, function () { return null; });
  }
  function changedStart(j) {
    if (CH.uid || !j.version) return;
    CH.uid = j.unit; CH.seq0 = j.version.seq || 0; CH.v = j.version;
    dGet(asideKey()).then(function (aside) {
      if (aside) { asideBar(aside); return; }
      // the page's drafts are read back as it starts: a moment for them, then the first look
      setTimeout(function () { check(true); }, 1500);
    });
    CH.timer = setInterval(function () { if (document.visibilityState !== 'hidden') check(false); }, CH_EVERY);
    var again = function () { if (document.visibilityState !== 'hidden') check(false); };
    window.addEventListener('parseh:resume', again);
    document.addEventListener('visibilitychange', function () {
      // AWAY: the version the page shows is noted beside its drafts at once (the app may be stopped now)
      if (document.visibilityState === 'hidden') away();
      else again();
    });
    // and when the page is left (its drafts stay on the server; the next opening looks at the mark)
    window.addEventListener('pagehide', away);
  }
  function away() { if (!CH.seenSet) { CH.seenSet = true; dPut(seenKey(), {seq: CH.seq0}, true); } }
  var checking = false;
  function check(first) {
    if (checking || CH.bar) return Promise.resolve();
    checking = true;
    return Promise.all([first ? Promise.resolve(CH.v) : ask(true), mine(), dGet(seenKey())]).then(function (got) {
      var v = got[0] || CH.v, keys = got[1], seen = got[2];
      CH.v = v; CH.keys = keys;
      var base = CH.seq0;
      if (keys.length) {
        if (seen && typeof seen.seq === 'number') { base = Math.min(base, seen.seq); CH.seenSet = true; }
        else { CH.seenSet = true; dPut(seenKey(), {seq: CH.seq0}); }
      } else if (seen) { CH.seenSet = false; dDel(seenKey()); }
      var from = v && v.from;
      if (from && from.seq > base && from.seq > CH.ack) show(from, keys);
    }).then(function () { checking = false; }, function () { checking = false; });
  }
  function barOf(kind) {
    var bar = document.createElement('div');
    bar.setAttribute('data-sync-changed', kind);
    bar.setAttribute('role', 'status');
    bar.setAttribute('aria-live', 'polite');
    bar.setAttribute('lang', 'en'); bar.setAttribute('dir', 'ltr');
    bar.style.cssText = 'position:fixed;left:0;right:0;top:0;z-index:2147482000;box-sizing:border-box;display:flex;' +
      'flex-wrap:wrap;gap:6px 8px;align-items:center;padding:calc(6px + env(safe-area-inset-top,0px)) ' +
      'calc(10px + env(safe-area-inset-right,0px)) 6px calc(14px + env(safe-area-inset-left,0px));' +
      'font:15px/1.4 system-ui,sans-serif;background:var(--card,#fff6e0);color:var(--ink,#222);' +
      'border-bottom:2px solid var(--accent,#be3455);box-shadow:0 4px 18px #0003;max-width:100vw';
    var s = document.createElement('span'); s.className = 'sc-text'; s.style.cssText = 'flex:1 1 14rem;min-width:0';
    bar.appendChild(s);
    return bar;
  }
  function barBtn(bar, label, run, cls) {
    var b = document.createElement('button');
    b.type = 'button'; b.textContent = label; b.setAttribute('data-sc', cls || '');
    b.style.cssText = 'min-height:48px;min-width:48px;padding:0 14px;border-radius:10px;font:600 15px system-ui,sans-serif;' +
      'border:1px solid var(--rule,#bbb);background:var(--bg,#fff);color:var(--ink,#222);cursor:pointer';
    if (cls === 'primary') b.style.cssText += ';background:var(--accent,#be3455);color:var(--accent-fg,#fff);border-color:transparent';
    b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); run(b); });
    bar.appendChild(b);
    return b;
  }
  function closeBar() { if (CH.bar) { CH.bar.remove(); CH.bar = null; } }
  function say(t) { try { if (window.Devkit && Devkit.say) Devkit.say(t); } catch (e) {} }
  function reloadSoon() {
    // the page's own last words (appmedia: its draft sent, its lease let go), and the drafts' own sends, first
    try { window.dispatchEvent(new CustomEvent('parseh:unit-reload', {detail: {unit: CH.uid}})); } catch (e) {}
    return new Promise(function (r) { setTimeout(r, 1200); });
  }
  function show(from, keys) {
    var kept = keys && keys.length;
    var bar = barOf('changed');
    bar.querySelector('.sc-text').textContent = 'This ' + noun() + ' was changed on ' + who(from) + '.' +
      (kept ? ' Your changes not yet saved are kept.' : ' Reload to see it.');
    barBtn(bar, 'Reload', function (b) {
      b.disabled = true;
      // seen: the drafts go on over the partner's version, as the person chose
      reloadSoon().then(function () { return kept ? dPut(seenKey(), {seq: (CH.v && CH.v.seq) || from.seq}) : true; })
        .then(function () { location.reload(); });
    }, 'primary');
    if (kept) barBtn(bar, 'Look at theirs', function (b) { b.disabled = true; aside(from); }, 'theirs');
    barBtn(bar, '×', function () {
      CH.ack = from.seq; closeBar();
      if (kept) dPut(seenKey(), {seq: (CH.v && CH.v.seq) || from.seq});
    }, 'later').setAttribute('aria-label', 'Not now');
    document.body.appendChild(bar);
    CH.bar = bar;
    CH.shown = {from: from, kept: !!kept};
    say(bar.querySelector('.sc-text').textContent);
  }
  // LOOK AT THEIRS: the page's drafts put aside, under one key, and taken out of the page's way
  function aside(from) {
    reloadSoon().then(function () {
      // the drafts' last words are in: from here they write nothing (else a send on leaving puts one back)
      try { window.dispatchEvent(new CustomEvent('parseh:drafts-aside', {detail: {unit: CH.uid}})); } catch (e) {}
    }).then(mine).then(function (keys) {
      return Promise.all(keys.map(function (k) { return dGet(k).then(function (v) { return [k, v]; }); }));
    }).then(function (pairs) {
      var drafts = {};
      pairs.forEach(function (p) { if (p[1] != null) drafts[p[0]] = p[1]; });
      return dPut(asideKey(), {drafts: drafts, from: from, at: Date.now()}).then(function (ok) {
        if (!ok) throw new Error('not kept');
        return Promise.all(Object.keys(drafts).map(dDel).concat([dDel(seenKey())]));
      });
    }).then(function () { location.reload(); }, function () {
      try { window.dispatchEvent(new CustomEvent('parseh:drafts-kept')); } catch (e) {}
      var t = CH.bar && CH.bar.querySelector('.sc-text');
      if (t) t.textContent = 'Your changes could not be put aside, so nothing was changed.';
    });
  }
  function asideBar(a) {
    var bar = barOf('aside');
    var n = Object.keys(a.drafts || {}).length;
    bar.querySelector('.sc-text').textContent = 'You are looking at the ' + noun() + ' as ' + who(a.from) +
      ' changed it. Your changes not yet saved are kept aside' + (n ? '' : ' (there were none)') + '.';
    barBtn(bar, 'Bring mine back', function (b) {
      b.disabled = true;
      var d = a.drafts || {};
      Promise.all(Object.keys(d).map(function (k) { return dPut(k, d[k]); }))
        .then(function () { return dPut(seenKey(), {seq: (CH.v && CH.v.seq) || 0}); })
        .then(function () { return dDel(asideKey()); })
        .then(function () { location.reload(); });
    }, 'primary');
    barBtn(bar, 'Throw mine away', function () {
      dDel(asideKey()).then(function () { closeBar(); say('Your changes are thrown away.'); });
    }, 'drop');
    document.body.appendChild(bar);
    CH.bar = bar;
    CH.shown = {aside: true};
    say(bar.querySelector('.sc-text').textContent);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', look); else look();

  /* THE STUDIO EDITOR holds its document for as long as the page is open: while
     a sync writes it, the text cannot be typed in, and the note says why */
  function studioEditor() {
    var src = document.getElementById('src');
    if (!src || document.body.getAttribute('data-page') !== 'edit' || !document.body.getAttribute('data-sync-unit')) return;
    var was = src.readOnly;
    src.readOnly = true;
    hold(here(), 'studio').then(function () { src.readOnly = was; });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', studioEditor); else studioEditor();
})();

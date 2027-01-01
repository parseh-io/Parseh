/* SPDX-License-Identifier: GPL-3.0-or-later
   GLOSSING BY PARSEH (a0.8.7, part C; lib/glossladder.py): at the top of Settings -> Reading help, a summary per pair
   the person reads -- the ladder of the parts Parseh's own glossing uses, each with what it adds, its size, "installed"
   or a button that installs it through its own door, and a link to its row; under it the time a page takes here, what
   was measured for the pair, and one button "Install what this pair needs" whose total is said before it starts.
   On another device: what its computers have for the pair, and no button (a device glosses nothing itself).

   And THE ONLINE DICTIONARIES' SWITCH (the Dictionary door's, lib/onlinedict.py): one row, drawn only where the
   door's route answers.

   Mounted by the computer's Reading help (lib/lookuppage.py) and the device's (lib/appsettings.js):
     ParsehGlossLadder.mount(element, {pairs: ['fa-en', ...], device: bool})
     ParsehOnlineDicts.mount(element, {lang: 'fa'})
   The pairs are the page's own languages on the shelf; the Texts shelf's are added here.

   Each returns {ready}: a promise that settles once its first drawing is in place (or it drew nothing, or failed, or
   READY_MS passed). The pages show what lies UNDER these two only then, so nothing under a finger moves when they fill
   (the ladder is a card of a thousand pixels on a phone, drawn after two requests). */
(function () {
  'use strict';
  if (window.ParsehGlossLadder) return;

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function MB(n) {
    if (!n) return '';
    if (n >= 1e9) return (Math.round(n / 1e8) / 10) + ' GB';
    return Math.max(1, Math.round(n / 1e6)) + ' MB';
  }
  function getJ(url) {
    return fetch(url, {credentials: 'same-origin'}).then(function (r) {
      return r.json().catch(function () { return {ok: false}; }).then(function (j) { j.status = r.status; return j; });
    });
  }
  function postJ(url, body) {
    return fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                       body: JSON.stringify(body || {})}).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) { j.status = r.status; return j; });
    });
  }
  var CSS = '.gl-ladder{margin:0 0 1.4em}.gl-card{border:1px solid var(--rule,#ccc);border-radius:8px;padding:.7em .9em;' +
    'margin:.6em 0;background:var(--card,transparent)}.gl-pair{margin:0 0 .4em;font-size:1.05em}' +
    '.gl-steps{list-style:none;margin:0;padding:0}.gl-step{display:flex;gap:.8em;justify-content:space-between;' +
    'align-items:flex-start;padding:.35em 0;border-top:1px solid var(--rule,#ddd)}.gl-step:first-child{border-top:0}' +
    '.gl-what{flex:1;min-width:0}.gl-adds,.gl-dim{color:var(--dim,#666);font-size:.92em}.gl-dim a{color:var(--link,var(--accent,#be3455))}.gl-act{white-space:nowrap;text-align:end}' +
    '.gl-have{color:var(--ink,#222);font-weight:600}.gl-on .gl-what b::before{content:"\\2713\\00a0"}' +
    '.gl-row{margin-inline-start:.5em;font-size:.9em;color:var(--link,var(--accent,#a0204a))}.gl-miss a{color:var(--link,var(--accent,#a0204a))}' +
    '.gl-ladder button.plain,.gl-ladder button.go{font:inherit;font-size:13.5px;line-height:1.2;min-height:36px;' +
    'padding:7px 15px;border-radius:7px;cursor:pointer;white-space:nowrap}' +
    '.gl-ladder button.go{background:var(--accent);color:var(--accent-fg);border:1px solid var(--accent);font-weight:600}' +
    '.gl-ladder button.plain{background:var(--bg);color:var(--dim);border:1px solid var(--rule)}' +
    '.gl-ladder button.plain:hover{color:var(--link,var(--accent));border-color:var(--accent)}.gl-pace,.gl-measured,.gl-way,.gl-total{margin:.5em 0 0}' +
    '.gl-row2{margin-top:.6em;display:flex;gap:.6em;align-items:center;flex-wrap:wrap}.gl-said{font-size:.9em}' +
    '.gl-parts{margin:.4em 0 0;padding-inline-start:1.2em;font-size:.92em}.gl-parts li{margin:.15em 0}.gl-parts .gl-in{color:var(--ok,var(--ink))}' +
    '.gl-p{margin:.4em 0 0}.gl-warn{color:var(--danger,#a02020);margin:.4em 0 0;font-size:.92em}.gl-busy{margin:.5em 0 .3em;font-size:.92em}' +
    '.gl-other,.gl-log{color:var(--link,var(--accent,#a0204a))}.gl-bar{height:6px;border-radius:3px;background:var(--rule,#ddd);overflow:hidden}' +
    '.gl-bar i{display:block;height:100%;width:30%;background:var(--accent,#a0204a)}' +
    '@media (prefers-reduced-motion:no-preference){.gl-loose i{animation:gl-go 1.6s ease-in-out infinite alternate}}' +
    '@keyframes gl-go{from{margin-inline-start:0}to{margin-inline-start:70%}}' +
    '.gl-online-box{border:1px solid var(--rule,#ccc);border-radius:8px;padding:.6em .9em;margin:0 0 1.4em}' +
    '.gl-online-why{margin:.3em 0 0}' +
    '.gl-ladder select{font:inherit;font-size:14px;padding:3px 6px;border:1px solid var(--rule);border-radius:6px;background:var(--card);color:var(--ink)}' +
    '@media (pointer:coarse){.gl-ladder select,.gl-ladder button.go,.gl-ladder button.plain{min-height:44px}}' +
    '@media (max-width:640px){.gl-step{flex-direction:column;gap:.3em}.gl-act{text-align:start;white-space:normal}}';
  if (!document.getElementById('gl-style')) {
    var st = document.createElement('style');
    st.id = 'gl-style';
    st.textContent = CSS;
    (document.head || document.documentElement).appendChild(st);
  }
  var READY_MS = 8000;
  function settle() {
    var done, p = new Promise(function (r) { done = r; });
    var t = setTimeout(done, READY_MS);
    return {promise: p, done: function () { clearTimeout(t); done(); }};
  }
  var NAMES = {dictionary: 'Dictionaries', analyzer: 'Word analyzer', corpus: 'Translated sentences',
               translator: 'Translator', sentence: 'Sentence model', similar: 'Second sentence model', writing: 'Writing model'};

  function mount(el, o) {
    o = o || {};
    var pairs = (o.pairs || []).slice(), timer = null, until = 0, said = {}, confirming = {}, first = settle();
    el.classList.add('gl-ladder');
    // A PAIR ASKED FOR BY THE ADDRESS (#glossing-fa-en, the Dictionary door's "Install what this pair needs"): its card
    // first, whether or not a book or a video of it is on the shelf
    // (the app's Settings take the address's # away before this is mounted, and pass it: o.ask)
    var asked = /^#glossing-([a-z]{2,3}(?:\.[a-z0-9_]{1,16})?-[a-z]{2,3})$/.exec(o.ask || location.hash);
    if (asked) pairs = [asked[1]].concat(pairs.filter(function (k) { return k !== asked[1]; }));
    // the Texts shelf's pairs too: a text is read as a book is
    var texts = getJ('/texts/api/list').then(function (j) {
      (j.texts || []).forEach(function (t) {
        var k = (t.variety ? t.code + '.' + t.variety : t.code) + '-' + t.gloss;
        if (pairs.indexOf(k) < 0) pairs.push(k);
      });
    }).catch(function () {});
    function load() {
      if (!pairs.length) { draw({pairs: []}); return Promise.resolve(); }
      return getJ('/settings/api/glossing?pairs=' + encodeURIComponent(pairs.join(','))).then(draw, function () {});
    }
    function soon() {
      clearTimeout(timer);
      if (Date.now() < until) timer = setTimeout(function () { load().then(soon); }, 4000);
    }
    function draw(j) {
      if (!j || j.ok === false) return;
      var h = '<h2 class="part gl-h">Glossing by Parseh <span class="aside">— what Parseh glosses your languages ' +
              'with, by itself</span></h2>';
      if (!j.pairs || !j.pairs.length) {
        h += '<p class="gl-none">A pair appears here once a book, a video or a text of it is on your shelf.</p>';
        if ((o.all || []).length) h += '<p class="gl-none"><label>Or see now what one needs: <select data-gl-see>' +
          '<option value="">choose a language</option>' + o.all.map(function (a) {
            return '<option value="' + esc(a.key) + '">' + esc(a.name) + '</option>'; }).join('') + '</select></label></p>';
        el.innerHTML = h;
        var see = el.querySelector('[data-gl-see]');
        if (see) see.addEventListener('change', function () {
          if (see.value) { pairs = [see.value]; see.disabled = true; load().then(function () { see.disabled = false; }); }
        });
        return;
      }
      var at = el.contains(document.activeElement) ? document.activeElement : null, was = at && at.getAttribute('data-gl-level') &&
        '[data-gl-level="' + at.getAttribute('data-gl-level') + '"][data-gl-' + (at.hasAttribute('data-gl-stop') ? 'stop' : 'get') + '="' +
        (at.getAttribute('data-gl-stop') || at.getAttribute('data-gl-get')) + '"]';
      j.pairs.forEach(function (p) { h += (p.device ? devicePair(p) : pair(p)); });
      el.innerHTML = h;
      if (was && el.querySelector(was)) el.querySelector(was).focus({preventScroll: true});     // drawn again under a finger
      Array.prototype.forEach.call(el.querySelectorAll('[data-gl-stop]'), function (b) {
        b.addEventListener('click', function () {
          var s = step(last, b.getAttribute('data-gl-stop'), b.getAttribute('data-gl-level'));
          b.disabled = true;
          if (s && s.stop) postJ(s.stop.post, s.stop.body).then(load, load);
        });
      });
      // an install under way (started here, or on another page): looked at again until it ends
      if (j.pairs.some(function (p) { return (p.steps || []).some(function (s) { return s.busy; }); })) {
        clearTimeout(timer);
        timer = setTimeout(function () { load().then(soon); }, 1500);
      }
      Array.prototype.forEach.call(el.querySelectorAll('[data-gl-get]'), function (b) {
        b.addEventListener('click', function () { getOne(b); });
      });
      Array.prototype.forEach.call(el.querySelectorAll('[data-gl-all]'), function (b) {
        b.addEventListener('click', function () { getAll(b, j); });
      });
      Array.prototype.forEach.call(el.querySelectorAll('[data-gl-notnow]'), function (b) {
        b.addEventListener('click', function () { delete confirming[b.getAttribute('data-gl-notnow')]; draw(j); });
      });
    }
    function title(p) {
      return '<h3 class="gl-pair" id="glossing-' + esc(p.key) + '">' + esc(p.pair || p.key) + '</h3>';
    }
    function pair(p) {
      if (p.error) return '<section class="gl-card">' + title(p) + '<p class="gl-warn">' + esc(p.error) + '</p></section>';
      var h = '<section class="gl-card" data-gl-pair="' + esc(p.key) + '">' + title(p) + '<ol class="gl-steps">';
      p.steps.forEach(function (s) {
        var right;
        if (s.installed && !s.busy) right = '<span class="gl-have">' + (s.two && s.two.length === 2 ? 'both installed' : 'installed') + '</span>';
        else if (o.device) right = '<span class="gl-dim">not on the computer</span>';
        else if (said[p.key + ':' + s.level]) right = '<span class="gl-said">' + esc(said[p.key + ':' + s.level]) + '</span>';
        else if (s.busy) right = s.stop ? '<button type="button" class="plain" data-gl-stop="' + esc(p.key) + '" data-gl-level="' +
                  esc(s.level) + '">Stop</button>' : '';
        else if (s.install && (p.can !== false || s.level === 'dictionary'))
          right = '<button type="button" class="plain" data-gl-get="' + esc(p.key) + '" data-gl-level="' + esc(s.level) +
                  '">' + esc(s.button || 'Install') + (s.size ? ' (' + MB(s.size) + ')' : '') + '</button>';
        else if (s.install) right = '<span class="gl-dim">after the dictionary</span>';     // it needs one first
        else right = s.parts ? '<span class="gl-dim">not installed</span>' : '<span class="gl-dim">' + esc(s.what || '') + '</span>';
        h += '<li class="gl-step' + (s.installed ? ' gl-on' : '') + '"><div class="gl-what"><b>' +
             esc(s.two && s.two.length > 1 ? 'Translators: ' + s.two.map(function (x) { return x.name; }).join(' and ') : NAMES[s.level] || s.level) +
             '</b>' + (s.what && s.install && !s.parts ? ' <span class="gl-dim">(' + esc(s.what) + ')</span>' : '') +
             '<br><span class="gl-adds">' + esc(s.adds) + '</span>' + (s.parts ? twoParts(s) : s.some ? translatorsHere(s) : '') + '</div><div class="gl-act">' + right +
             (s.parts ? '' : ' <a class="gl-row" href="' + esc(s.href) + '">its row</a>') + '</div></li>';
      });
      h += '</ol>';
      if (p.pace) h += '<p class="gl-pace">' + esc(p.pace.say) + '</p>';
      else if (p.can) h += '<p class="gl-pace gl-dim">The time a page takes is measured the first time Parseh glosses ' +
                           'a stretch of this pair here, and kept.</p>';
      if (p.measured) h += '<p class="gl-measured">Measured: ' + esc(p.measured) + '</p>';
      if (p.way === 'own') h += '<p class="gl-way">The glossing sheets start on Parseh itself for this pair.</p>';
      if (o.device) {
        h += '<p class="gl-dim">This device installs nothing for glossing: it is chosen on the computer, in its own ' +
             'Settings.</p>';
      } else {
        h += needsSaid(p);
      }
      if (!o.device && p.get && p.get.length) {
        if (confirming[p.key]) {
          var parts = p.get.map(function (g) { return g.label + (g.size ? ' (' + MB(g.size) + ')' : ''); });
          h += '<p class="gl-total">This gets ' + esc(parts.join(', ')) + ': ' +
               (p.needs_size ? 'about ' + MB(p.needs_size) + ' in all' : 'sizes not known until asked') +
               (p.needs_unknown && p.needs_size ? ', and ' + p.needs_unknown + ' more whose size is asked when it starts' : '') +
               '.</p><div class="gl-row2"><button type="button" class="go" data-gl-all="' + esc(p.key) + '" data-gl-go="1">' +
               'Install them</button> <button type="button" class="plain" data-gl-notnow="' + esc(p.key) + '">Not now</button></div>';
        } else {
          h += '<div class="gl-row2"><button type="button" class="go" data-gl-all="' + esc(p.key) + '">' +
               'Install what this pair needs</button> <span class="gl-dim">' +
               (p.needs_size ? 'about ' + MB(p.needs_size) : '') + '</span></div>';
        }
      }
      return h + '</section>';
    }
    /* ONE OF THE TWO TRANSLATORS IS HERE (a0.8.10): which one, and which is missing */
    function translatorsHere(s) {
      return '<ul class="gl-parts" data-gl-two>' + s.two.map(function (x) {
        return '<li' + (x.here ? ' class="gl-in"' : '') + '><b>' + esc(x.name) + '</b>: ' + esc(x.say) + '</li>'; }).join('') + '</ul>';
    }
    /* THE WRITING MODEL'S STEP (lib/glossladder.py _writing): the two parts it is made of and which are here, what one
       press does, how far an install is, what went wrong, and where the other sizes are */
    function twoParts(s) {
      var h = '';
      if (!s.installed || s.busy) {
        h = '<ul class="gl-parts" data-gl-parts>' + s.parts.map(function (x) {
          return '<li' + (x.here ? ' class="gl-in"' : '') + '><b>' + esc(x.name) + '</b>: ' + esc(x.say) + '</li>'; }).join('') + '</ul>';
      }
      if (s.busy) {
        var pc = s.busy.total ? Math.min(100, Math.round(100 * s.busy.done / s.busy.total)) : 0;
        h += '<div class="gl-busy" data-gl-busy role="status">' + esc(s.busy.now) + '</div><div class="gl-bar' + (pc ? '' : ' gl-loose') +
             '" role="progressbar" aria-label="installing the writing model"' + (pc ? ' aria-valuenow="' + pc + '"' : '') +
             '><i' + (pc ? ' style="width:' + pc + '%"' : '') + '></i></div>';
      } else {
        if (s.failed) h += '<p class="gl-warn" data-gl-failed>' + esc(s.failed) + '</p>';
        else if (s.what) h += '<p class="gl-dim gl-p" data-gl-why>' + esc(s.what) +
          (s.link ? ' <a class="gl-other" href="' + esc(s.link.href) + '" target="_blank" rel="noopener">' + esc(s.link.text) + '</a>.' : '') + '</p>';
        if (s.log) h += '<p class="gl-p"><a class="gl-log" href="/settings/sentence-model/#wm-log">What the install said</a></p>';
        if (s.press) h += '<p class="gl-dim gl-p" data-gl-press>' + esc(s.press) + '</p>';
      }
      return h + '<p class="gl-dim gl-p">' + (s.installed ? 'What it does in each language, other sizes' : 'Other sizes') +
             ', or a model file of your own: <a class="gl-other" href="' + esc(s.href) + '#wm">Settings → Models</a>.</p>';
    }
    /* WHAT THE PAIR NEEDS, as the engine says it (lib/glossladder.py wanted, from glossquality.needs alone): complete
       only where the pair runs the line its measure was made on; elsewhere the line it runs and what is missing,
       each part chosen on its own page named with its link */
    // said as what happens, never by the engine's names for its ways ("line"): the coordinator, 2026-12-26
    var NOW = {none: 'Nothing is installed for this pair yet: without a dictionary Parseh glosses nothing.',
               old: 'With what is installed, Parseh takes each meaning from the dictionaries alone.',
               joint: 'With what is installed, two translators read the whole sentence, and Parseh takes the meaning ' +
                      'that fits what they read.'};
    // one translator of the two (a0.8.10): the same way, with nothing to check its reading against
    var ONE = 'With what is installed, one translator reads the whole sentence, and Parseh takes the meaning that fits ' +
              'what it reads. Parseh glosses best with two: each checks the other.';
    var WAY = {joint: 'with two translators reading the whole sentence', old: 'with each meaning taken from the dictionaries alone'};
    function needsSaid(p) {
      if (p.complete) return '<p class="gl-done" data-gl-complete>Everything this pair needs is installed: Parseh glosses ' +
        'it the way its quality was measured' + (WAY[p.aim_line] ? ', ' + esc(WAY[p.aim_line]) : '') + '.</p>';
      var h = '<p class="gl-runs" data-gl-runs="' + esc(p.runs || '') + '">' + esc(p.runs === 'joint' && p.readers === 1 && p.want > 1 ? ONE : NOW[p.runs] || '');
      if (p.aim) h += ' The quality measured ' + esc(WAY[p.aim_line] || 'for this pair') + ': ' + esc(p.aim);
      h += '</p>';
      var miss = [];
      // translators the measured way wants that no install here gives (needs' reachable false): said, never fetched;
      // the ones that can be fetched are in the button's list, by name
      if (p.short) miss.push('the measure was made with ' + p.want + ' translators that run on this computer, and only ' +
                             (p.want - p.short) + (p.want - p.short === 1 ? ' exists' : ' exist') + ' for this pair');
      (p.choose || []).forEach(function (c) {
        if (c.level === 'writing') miss.push('the writing model (its own button is on its step above)');
        else miss.push('<a href="' + esc(c.href) + '">' + esc(NAMES[c.level] || c.level) + '</a> (chosen on its own page; ' +
                  'the measure was made with it)');
      });
      (p.cannot || []).forEach(function (c) {
        miss.push('<a href="' + esc(c.href) + '">' + esc(NAMES[c.level] || c.level) + '</a> (this computer cannot run it: ' +
                  esc(c.what) + ')');
      });
      if (miss.length) h += '<p class="gl-miss" data-gl-missing>Also needed for that: ' + miss.map(function (x) {
        return /^<a /.test(x) ? x : esc(x); }).join('; ') + '.</p>';
      // A PAIR WITH NO ROW (core's needs: measured false): what runs, and that nothing was measured; never complete
      if (!p.has_row) h += '<p class="gl-dim" data-gl-unmeasured>No quality was measured for this pair, so Parseh ' +
        'does not say it has everything it needs.</p>';
      return h;
    }
    function devicePair(p) {
      var h = '<section class="gl-card" data-gl-pair="' + esc(p.key) + '">' + title(p);
      if (!p.computers.length) {
        h += '<p class="gl-dim">No computer of yours glosses this pair yet. This device glosses nothing itself: a computer ' +
             'paired in <a data-gl-devices href="/m/settings/devices/">Settings → Devices</a> does, once it accepts jobs (its own ' +
             'Settings → Devices, under Jobs) and has the pair’s dictionary.</p>';
        return h + '</section>';
      }
      p.computers.forEach(function (c) {
        var have = c.steps.filter(function (s) { return s.installed; }).map(function (s) { return NAMES[s.level]; });
        var not = c.steps.filter(function (s) { return !s.installed; }).map(function (s) { return NAMES[s.level]; });
        h += '<p class="gl-dev"><b>' + esc(c.name) + '</b> glosses it with ' + esc(have.join(', ') || 'nothing yet') +
             (not.length ? '. Not there: ' + esc(not.join(', ')) : '') + '.</p>';
      });
      return h + '<p class="gl-dim">This device glosses nothing itself: what is installed for glossing is chosen on the ' +
                 'computer.</p></section>';
    }
    function find(j, key) { return (j.pairs || []).filter(function (p) { return p.key === key; })[0]; }
    function step(j, key, level) {
      var p = find(j || {}, key);
      return p && (p.steps || []).filter(function (x) { return x.level === level; })[0];
    }
    function start(p, s) {
      return postJ(s.install.post, s.install.body).then(function (a) {
        // the writing model's step says how far it is by itself (s.busy); a refusal is said on every step
        if (s.parts && a.status < 300 && a.ok !== false) { delete said[p.key + ':' + s.level]; return true; }
        said[p.key + ':' + s.level] = a.status < 300 && a.ok !== false ? 'started: its row says how far it is'
                                     : (a.error || 'it did not start');
        return a.status < 300 && a.ok !== false;
      }, function () { said[p.key + ':' + s.level] = 'it did not start'; return false; });
    }
    var last = null;
    function getOne(b) {
      var j = last, p = find(j, b.getAttribute('data-gl-get'));
      var s = p && p.steps.filter(function (x) { return x.level === b.getAttribute('data-gl-level'); })[0];
      if (!s || !s.install) return;
      b.disabled = true;
      (s.installs || [s.install]).reduce(function (chain, one) {      // both translators: one after the other
        return chain.then(function () { return start(p, Object.assign({}, s, {install: one})); });
      }, Promise.resolve()).then(function () {
        until = Date.now() + 15 * 60 * 1000;
        if (s.parts) load().then(soon); else { draw(j); soon(); }
      });
    }
    function getAll(b, j) {
      var key = b.getAttribute('data-gl-all'), p = find(j, key);
      if (!p) return;
      if (!b.getAttribute('data-gl-go')) { confirming[key] = true; draw(j); return; }     // the total first
      delete confirming[key];
      b.disabled = true;
      // one after another, each through its own door: the dictionary first, which the others need
      (p.get || []).reduce(function (chain, g) { return chain.then(function () { return start(p, g); }); }, Promise.resolve())
        .then(function () { until = Date.now() + 30 * 60 * 1000; draw(j); soon(); });
    }
    var drawn = draw;
    draw = function (j) { if (j && j.pairs) last = j; drawn(j); };
    texts.then(load).then(first.done, first.done);
    window.addEventListener('parseh:resume', function () { load(); });
    return {reload: load, ready: first.promise};
  }

  /* ---- the online dictionaries' switch (lib/onlinedict.py, the Dictionary door's) */
  function mountOnline(el, o) {
    o = o || {};
    el.hidden = true;
    var first = settle();
    getJ('/dictionary/api/online?lang=' + encodeURIComponent(o.lang || 'fa')).then(function (j) {
      if (j.status !== 200 || typeof j.on !== 'boolean') return;      // the door is not on this Parseh
      // in the app the row is the kit's checkbox row (lib/appsettings.css .as-choice: the whole row is the label, 56 px)
      el.innerHTML = '<label class="gl-online' + (o.app ? ' as-choice' : '') + '"><input type="checkbox" data-online-switch' +
        (j.on ? ' checked' : '') + '> <span><b>Look words up in online dictionaries</b></span></label>' +
        '<p class="gl-dim gl-online-why">An online dictionary is ' +
        'asked only when you press its button, one word at a time; off, nothing leaves this install.</p>';
      el.hidden = false;
      var box = el.querySelector('[data-online-switch]');
      box.addEventListener('change', function () {
        box.disabled = true;
        postJ('/dictionary/api/online-switch', {on: box.checked}).then(function (a) {
          box.disabled = false;
          if (typeof a.on === 'boolean') box.checked = a.on;
        }, function () { box.disabled = false; box.checked = !box.checked; });
      });
    }, function () {}).then(first.done);
    return {ready: first.promise};
  }

  window.ParsehGlossLadder = {mount: mount};
  window.ParsehOnlineDicts = {mount: mountOnline};
})();

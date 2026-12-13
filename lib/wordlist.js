// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — YOUR WORDS (a0.8.4; docs/words.md "Your words, forgetting a word, resetting a pair").

   One script for four places:
     /words/<pair>/list         the list: a search bar always in reach, filters, the rows a page at a time from
                                /words/api/list; a TABLE on a computer (sortable columns, a row's buttons at its
                                end), TWO-LINE ROWS on a phone and in the app (the bar fixed at the top, the filters
                                in a sheet, a row's actions on the word's own page);
     /words/<pair>/             [data-wl-mine]: "Your words (N)" and the line that brings a reset back;
     /words/<pair>/word/<file>  [data-wl-forget] "Forget this word" / "Forget this sense", [data-wl-study] "Study it";
     window.ParsehWordList      resetSheet(code, gloss) for the pair's settings ("Reset this pair…", lib/words.js).

   Every deletion's sheet says what goes, that it can be brought back on this device for UNDO_DAYS days, and with a
   partner offers "on every device" and "on this device only" (the server says why the second is not possible
   when it is not).  A reset asks a second press.  The sheets are the door's (lib/words.css .wd-sheet), and the
   Android app's back closes them (ParsehPage.pushBack). */
(function () {
  'use strict';
  if (window.ParsehWordList) return;

  function q(s, r) { return (r || document).querySelector(s); }
  function qa(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function el(html) { var t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstChild; }
  function node(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function answer(r) {
    return r.json().catch(function () { return {}; }).then(function (d) {
      if (!r.ok || d.ok === false) { var e = new Error(d.error || ('the computer answered ' + r.status)); e.data = d; throw e; }
      return d;
    }, function () { throw new Error('the computer cannot be reached'); });
  }
  function getJ(url, signal) {
    return fetch(url, {credentials: 'same-origin', signal: signal}).then(answer, function (e) {
      if (e && e.name === 'AbortError') throw e;
      throw new Error('the computer cannot be reached');
    });
  }
  function postJ(url, body) {
    return fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                       body: JSON.stringify(body || {})}).then(answer, function () { throw new Error('the computer cannot be reached'); });
  }
  function pairQ(code, gloss) { return 'code=' + encodeURIComponent(code) + '&gloss=' + encodeURIComponent(gloss); }
  function n(x) { return Number(x || 0).toLocaleString('en-GB'); }
  function plural(k, one, many) { return n(k) + ' ' + (k === 1 ? one : (many || one + 's')); }
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function dayOf(iso) {
    var d = new Date(iso);
    if (isNaN(d)) return '';
    return d.getDate() + ' ' + MONTHS[d.getMonth()] + (d.getFullYear() !== new Date().getFullYear() ? ' ' + d.getFullYear() : '');
  }
  function daysAgo(iso) {
    var d = new Date(iso);
    if (isNaN(d)) return null;
    var a = new Date(); a.setHours(0, 0, 0, 0);
    var b = new Date(d); b.setHours(0, 0, 0, 0);
    return Math.round((a - b) / 864e5);
  }

  /* ---------------------------------------------------------------- what a row says */
  var STAGE_SAID = {'new': 'new', learning: 'learning', young: 'young', mature: 'mature', known: 'known'};
  function farSaid(r) {
    if (r.kind === 'known') return 'known (placement test)';
    if (r.kind === 'added') return 'added, waiting';
    return STAGE_SAID[r.stage] + (r.step && r.step.said ? ' · last asked: ' + r.step.said.charAt(0).toLowerCase() + r.step.said.slice(1) : '');
  }
  function backSaid(r) {
    if (r.kind === 'known') return 'not asked';
    if (r.kind === 'added') return 'next session';
    if (r.due_in == null) return '—';
    if (r.due_in <= 0) return (r.due && new Date(r.due) <= new Date()) ? (r.due_in < 0 ? 'today (overdue)' : 'now') : 'today';
    if (r.due_in === 1) return 'tomorrow';
    if (r.due_in < 14) return 'in ' + r.due_in + ' days';
    return dayOf(r.due);
  }
  function lastSaid(r) {
    if (!r.last) return r.kind === 'known' ? '' : 'not yet';
    var k = daysAgo(r.last);
    if (k === 0) return 'today';
    if (k === 1) return 'yesterday';
    if (k != null && k < 14) return k + ' days ago';
    return dayOf(r.last);
  }
  function meaningOf(r) { return (r.meanings || []).slice(0, 3).join(', '); }

  /* ---------------------------------------------------------------- the sheet
     The door's sheet (lib/words.css): a box over the page on a computer, from the foot on a phone.  Escape, the
     backdrop, the close button and Android's back close it; the focus goes back where it was. */
  var open = null;
  function sheet(title, content, actions, attr) {
    close();
    var back = el('<div class="wd-sheet-back wl-sheet-back"><div class="wd-sheet" role="dialog" aria-modal="true">' +
      '<div class="wd-sheet-head"><h2></h2><button type="button" class="wd-x" aria-label="Close">&times;</button></div>' +
      '<div class="wd-sheet-body"></div><div class="wd-sheet-acts"></div></div></div>');
    if (attr) back.setAttribute(attr, '');
    var box = q('.wd-sheet', back);
    q('h2', back).textContent = title;
    box.setAttribute('aria-label', title);
    var body = q('.wd-sheet-body', back);
    if (typeof content === 'string') body.innerHTML = content; else if (content) body.appendChild(content);
    var acts = q('.wd-sheet-acts', back);
    var s = {el: back, body: body, acts: acts, close: close, was: document.activeElement, reg: null};
    s.setActions = function (list) {
      acts.innerHTML = '';
      (list || []).forEach(function (a) {
        var b = node('button', 'wd-btn' + (a.primary ? ' wd-primary' : '') + (a.danger ? ' wl-danger' : ''), a.label);
        b.type = 'button';
        if (a.attr) b.setAttribute(a.attr, a.value || '');
        if (a.off) { b.disabled = true; }
        if (a.note) {
          var wrap = node('div', 'wl-act');
          wrap.appendChild(b);
          var p = node('p', 'wl-act-note' + (a.off ? ' wl-off' : ''), a.note);
          var id = 'wl-n' + Math.random().toString(36).slice(2, 8);
          p.id = id; b.setAttribute('aria-describedby', id);
          wrap.appendChild(p);
          acts.appendChild(wrap);
        } else acts.appendChild(b);
        b.addEventListener('click', function () { if (!b.disabled) a.run(b, s); });
      });
    };
    s.setActions(actions);
    s.say = function (text, bad) {
      var line = q('.wl-sheet-said', back);
      if (!line) { line = node('p', 'wl-sheet-said'); line.setAttribute('role', 'status'); box.insertBefore(line, acts); }
      line.textContent = text;
      line.classList.toggle('wd-bad', !!bad);
    };
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    q('.wd-x', back).addEventListener('click', close);
    document.body.appendChild(back);
    open = s;
    if (window.ParsehPage && ParsehPage.pushBack) {
      s.reg = ParsehPage.pushBack(function () { s.reg = null; close(); return true; });
    }
    var f = q('select, input, .wd-primary, .wl-danger:not([disabled])', back) || q('.wd-x', back);
    setTimeout(function () { try { f.focus(); } catch (e) { /* gone already */ } }, 30);
    return s;
  }
  function close() {
    if (!open) return;
    var s = open;
    open = null;
    if (s.reg && window.ParsehPage && ParsehPage.popBack) { try { ParsehPage.popBack(s.reg); } catch (e) { /* */ } }
    s.el.remove();
    if (s.was && s.was.focus && document.contains(s.was)) { try { s.was.focus(); } catch (e) { /* */ } }
  }
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && open) { close(); e.preventDefault(); return; }
    if (e.key === 'Tab' && open) {                         // the focus stays in the sheet
      var f = qa('button:not([disabled]), select, input, a[href]', open.el);
      if (!f.length) return;
      var i = f.indexOf(document.activeElement);
      if (e.shiftKey && i <= 0) { f[f.length - 1].focus(); e.preventDefault(); }
      else if (!e.shiftKey && i === f.length - 1) { f[0].focus(); e.preventDefault(); }
    }
  });

  var toastEl = null, toastT = 0;
  function say(text, bad) {
    if (!toastEl) { toastEl = node('div', 'wd-toast'); toastEl.setAttribute('role', 'status'); toastEl.setAttribute('aria-live', 'polite'); document.body.appendChild(toastEl); }
    toastEl.textContent = text;
    toastEl.classList.toggle('wd-bad', !!bad);
    toastEl.hidden = false;
    clearTimeout(toastT);
    toastT = setTimeout(function () { toastEl.hidden = true; }, bad ? 6000 : 4000);
  }

  /* ---------------------------------------------------------------- where: every device, or this one only */
  function whereActions(choice, labels, run) {
    // labels: {plain, everywhere, here, everyNote(others), hereNote(others)}
    if (!choice || !(choice.partners || []).length) {
      return [{label: labels.plain, danger: true, attr: 'data-wl-where', value: 'plain', run: function (b, s) { run('everywhere', b, s); }},
              {label: 'Cancel', run: close}];
    }
    var others = choice.partners.length === 1 ? choice.partners[0] : 'the other devices';
    var here = choice.here || {};
    return [{label: labels.everywhere, danger: true, attr: 'data-wl-where', value: 'everywhere', note: labels.everyNote(others),
             run: function (b, s) { run('everywhere', b, s); }},
            {label: labels.here, attr: 'data-wl-where', value: 'here', off: !here.ok,
             note: here.ok ? labels.hereNote(others) : 'Not possible now: ' + String(here.why || '').replace(/^./, function (c) { return c.toLowerCase(); }),
             run: function (b, s) { run('here', b, s); }},
            {label: 'Cancel', run: close}];
  }

  /* ---------------------------------------------------------------- forget one word */
  function forgetSheet(code, gloss, key, unit, done) {
    return getJ('/words/api/forget-plan?' + pairQ(code, gloss) + '&key=' + encodeURIComponent(key) +
                (unit ? '&unit=' + encodeURIComponent(unit) : '')).then(function (p) {
      if (!(p.units || []).length) { say('This word has no schedule to forget.', true); return; }
      var sense = unit && unit.indexOf('|') >= 0 ? unit.split('|')[1] : '';
      var body = node('div');
      var w = node('p');
      w.appendChild(document.createTextNode(sense ? 'The sense “' + sense + '” of ' : ''));
      var b = node('b', null, p.head);
      var root = q('#wl-root') || q('#wd-root') || document.body;
      var lang = root.getAttribute('data-lang'), dir = root.getAttribute('data-dir');
      if (lang) b.lang = lang;
      b.dir = dir || 'auto';
      w.appendChild(b);
      w.appendChild(document.createTextNode(' becomes new again: ' + (p.answers ? 'its ' + plural(p.answers, 'answer') + ' and its schedule go.' : 'its schedule goes.')));
      body.appendChild(w);
      body.appendChild(node('p', 'wd-dim', 'You can bring it back on this device for ' + p.undo_days +
        ' days, from Your words → Forgotten recently.'));
      var s = sheet(sense ? 'Forget this sense?' : 'Forget this word?', body, [], 'data-wl-forget-sheet');
      s.setActions(whereActions(p.choice, {
        plain: sense ? 'Forget this sense' : 'Forget this word',
        everywhere: 'Forget on every device', here: 'Forget on this device only',
        everyNote: function (o) { return 'It is forgotten here and on ' + o + ' at the next sync.'; },
        hereNote: function (o) { return o + ' keeps it; it comes back here when you study it there.'; }
      }, function (where, btn) {
        qa('button', s.acts).forEach(function (x) { x.disabled = true; });
        postJ('/words/api/forget', {code: code, gloss: gloss, key: p.key, unit: unit || null, where: where}).then(function (r) {
          close();
          say((sense ? 'Sense forgotten' : 'Forgotten') + (r.here_only ? ' on this device' : '') + ': you can bring it back for ' + p.undo_days + ' days.');
          if (done) done(r);
        }, function (e) {
          s.say(e.message, true);
          qa('button', s.acts).forEach(function (x) { x.disabled = false; });
        });
      }));
    }, function (e) { say(e.message, true); });
  }

  /* ---------------------------------------------------------------- reset the pair */
  function resetSheet(code, gloss, done) {
    return getJ('/words/api/reset-plan?' + pairQ(code, gloss)).then(function (p) {
      var body = node('div');
      var bits = [];
      if (p.words) bits.push('Forget ' + plural(p.words, 'word') + ' you have studied');
      if (p.added) bits.push(plural(p.added, 'word') + ' added by hand go' + (p.added === 1 ? 'es' : '') + ' back to waiting');
      if (p.placement) bits.push('the placement test is offered again' + (p.known ? ', and the ' + plural(p.known, 'word') + ' it counted as known are new again' : ''));
      if (!bits.length) {
        body.appendChild(node('p', null, 'There is nothing to reset: no word of this pair has been studied, and no placement test taken.'));
        sheet('Reset this pair', body, [{label: 'Close', run: close}], 'data-wl-reset-sheet');
        return;
      }
      var line = bits.join('; ');
      body.appendChild(node('p', 'wl-numbers', line.charAt(0).toUpperCase() + line.slice(1) + '.'));
      body.appendChild(node('p', null, 'The pair starts from the beginning. Kept: the practice pack, the pair’s settings, ' +
        'the sentences you flagged as bad' + (p.waiting ? ', and the ' + plural(p.waiting, 'word') + ' added by hand still waiting' : '') + '.'));
      body.appendChild(node('p', 'wd-dim', 'You can bring it all back on this device for ' + p.undo_days + ' days, from the pair’s page.'));
      var s = sheet('Reset this pair?', body, [], 'data-wl-reset-sheet');
      var labels = {
        plain: 'Reset this pair…', everywhere: 'Reset on every device…', here: 'Reset on this device only…',
        everyNote: function (o) { return 'It is reset here and on ' + o + ' at the next sync.'; },
        hereNote: function (o) { return o + ' keeps its progress; a word you study there comes back here.'; }
      };
      function first() {
        s.setActions(whereActions(p.choice, labels, function (where) {
          // THE SECOND PRESS: the chosen way, said again, is the only button left besides going back
          var said = where === 'here' ? 'Yes, reset on this device only' : (p.choice && (p.choice.partners || []).length ? 'Yes, reset on every device' : 'Yes, reset this pair');
          s.say('Press “' + said + '” to reset. Nothing has changed yet.');
          s.setActions([{label: said, danger: true, attr: 'data-wl-reset-confirm', value: where, run: function () {
            qa('button', s.acts).forEach(function (x) { x.disabled = true; });
            postJ('/words/api/reset', {code: code, gloss: gloss, where: where, confirm: true}).then(function (r) {
              close();
              say('The pair is reset' + (r.here_only ? ' on this device' : '') + ': you can bring it back for ' + p.undo_days + ' days.');
              if (done) done(r); else drawMine();
            }, function (e) { s.say(e.message, true); first(); });
          }}, {label: 'Back', run: function () { s.say(''); first(); }}]);
          var c = q('[data-wl-reset-confirm]', s.acts);
          if (c) c.focus();
        }));
      }
      first();
    }, function (e) { say(e.message, true); });
  }

  function bringBack(code, gloss, id, done) {
    return postJ('/words/api/bring-back', {code: code, gloss: gloss, id: id}).then(function (r) {
      var t = r.kind === 'reset' ? 'Brought back: ' + plural(r.back, 'word') + (r.placement ? ', and the placement test' : '') : (r.back ? 'Brought back.' : 'Nothing brought back.');
      if (r.left) t += ' ' + plural(r.left, 'word') + ' studied since ' + (r.left === 1 ? 'was' : 'were') + ' left as ' + (r.left === 1 ? 'it is' : 'they are') + ' now.';
      say(t);
      if (done) done(r);
    }, function (e) { say(e.message, true); });
  }

  /* ---------------------------------------------------------------- the pair's page: Your words, and the reset's line */
  function drawMine() {
    var box = q('[data-wl-mine]');
    if (!box) return;
    var code = box.getAttribute('data-code'), gloss = box.getAttribute('data-gloss');
    getJ('/words/api/mine?' + pairQ(code, gloss)).then(function (m) {
      box.innerHTML = '';
      var row = node('p', 'wl-mine-row');
      var a = node('a', 'wd-btn wl-mine-btn');
      a.href = location.pathname.replace(/\/?$/, '/') + 'list';
      a.setAttribute('data-wl-open', '');
      a.textContent = 'Your words (' + n(m.count) + ')';
      a.setAttribute('aria-label', 'Your words: ' + plural(m.count, 'word') + ', with a search');
      row.appendChild(a);
      box.appendChild(row);
      var r = m.resets || {};
      if (r.here) {
        var line = node('p', 'wl-reset-line');
        line.setAttribute('data-wl-reset-line', '');
        line.appendChild(document.createTextNode('Reset on ' + dayOf(r.here.at) + (r.here.here_only ? ' (on this device only)' : '') + ': '));
        var b = node('button', 'wd-btn', 'Bring back ' + plural(r.here.words + r.here.added, 'word'));
        b.type = 'button';
        b.setAttribute('data-wl-bring-back', r.here.id);
        b.addEventListener('click', function () {
          b.disabled = true;
          bringBack(code, gloss, r.here.id, function () { setTimeout(function () { location.reload(); }, 900); });
        });
        line.appendChild(b);
        line.appendChild(node('span', 'wd-dim', ' until ' + dayOf(r.here.until)));
        box.appendChild(line);
      } else if (r.elsewhere) {
        var o = node('p', 'wl-reset-line wd-dim', 'Reset on ' + r.elsewhere.by + ' on ' + dayOf(r.elsewhere.at) + '; it can be undone there.');
        o.setAttribute('data-wl-reset-elsewhere', '');
        box.appendChild(o);
      }
      box.hidden = false;
    }, function () { /* the pair's page stands without it */ });
  }

  /* ---------------------------------------------------------------- a word's page */
  function bindWordPage() {
    var root = q('#wd-root[data-words-page=word]');
    if (!root) return;
    var code = root.getAttribute('data-code'), gloss = root.getAttribute('data-gloss');
    qa('[data-wl-forget]', root).forEach(function (b) {
      b.addEventListener('click', function () {
        forgetSheet(code, gloss, b.getAttribute('data-wl-forget'), b.getAttribute('data-unit') || null, function () {
          setTimeout(function () { location.reload(); }, 700);
        });
      });
    });
    qa('[data-wl-study]', root).forEach(function (b) {
      b.addEventListener('click', function () {
        b.disabled = true;
        postJ('/words/api/study-it', {code: code, gloss: gloss, key: b.getAttribute('data-wl-study')}).then(function () {
          say('It comes first in your next session.');
          setTimeout(function () { location.reload(); }, 900);
        }, function (e) { b.disabled = false; say(e.message, true); });
      });
    });
  }

  /* ---------------------------------------------------------------- the list */
  function List(root) {
    var code = root.getAttribute('data-code'), gloss = root.getAttribute('data-gloss');
    var lang = root.getAttribute('data-lang'), dir = root.getAttribute('data-dir');
    var glang = root.getAttribute('data-gloss-lang'), gdir = root.getAttribute('data-gloss-dir');
    var pairUrl = root.getAttribute('data-pair-url');
    var days = Number(root.getAttribute('data-undo-days')) || 30;
    var input = q('[data-wl-q]', root), listBox = q('[data-wl-list]', root), saidEl = q('[data-wl-said]', root);
    var more = q('[data-wl-more]', root), filterBox = q('[data-wl-filters]', root);
    var filterBtn = q('[data-wl-filter-open]', root);
    var st = {q: '', stage: '', level: '', topic: '', order: 'due', rows: [], total: 0, offset: 0, facets: null,
              busy: null, seq: 0, counts: null};
    var LIMIT = 50;

    function phone() {
      var h = document.documentElement;
      return h.getAttribute('data-mode') === 'mobile' || h.hasAttribute('data-app') || matchMedia('(max-width: 640px)').matches;
    }
    var layout = phone() ? 'rows' : 'table';
    root.setAttribute('data-wl-layout', layout);

    function url(offset) {
      var u = '/words/api/list?' + pairQ(code, gloss) + '&order=' + st.order + '&offset=' + offset + '&limit=' + LIMIT;
      if (st.q) u += '&q=' + encodeURIComponent(st.q);
      if (st.stage) u += '&stage=' + encodeURIComponent(st.stage);
      if (st.level) u += '&level=' + encodeURIComponent(st.level);
      if (st.topic) u += '&topic=' + encodeURIComponent(st.topic);
      if (offset === 0 && !st.facets) u += '&facets=1';
      return u;
    }
    function load(append) {
      if (st.busy) st.busy.abort();
      var ctl = window.AbortController ? new AbortController() : null;
      st.busy = ctl;
      var seq = ++st.seq;
      var offset = append ? st.rows.length : 0;
      root.setAttribute('aria-busy', 'true');
      return getJ(url(offset), ctl && ctl.signal).then(function (d) {
        if (seq !== st.seq) return;
        st.busy = null;
        root.removeAttribute('aria-busy');
        st.rows = append ? st.rows.concat(d.rows) : d.rows;
        st.total = d.total;
        st.counts = d.counts;
        if (st.sound !== !!d.sound_line) {
          // the Sound column, and the word in the search's placeholder, only for a language whose line has one
          st.sound = !!d.sound_line;
          input.placeholder = st.sound ? 'Search: word, sound or meaning' : 'Search: word or meaning';
          if (append) append = false;
        }
        if (d.facets) { st.facets = d.facets; drawFilters(); }
        draw(append ? d.rows : null);
        drawForgotten(d.forgotten || []);
      }, function (e) {
        if (e && e.name === 'AbortError') return;
        root.removeAttribute('aria-busy');
        st.busy = null;
        saidEl.textContent = e.message;
      });
    }

    function saidLine() {
      var c = st.counts || {};
      if (!c.all) return 'No word of this pair met yet: the words you study, add or the placement test counts as known are listed here.';
      var filtered = st.q || st.stage || st.level || st.topic;
      var head = filtered ? plural(st.total, 'word') + ' found, of ' + n(c.all) : plural(c.all, 'word');
      var parts = [];
      if (c.studied) parts.push(n(c.studied) + ' studied');
      if (c.added) parts.push(n(c.added) + ' added and waiting');
      if (c.known) parts.push(n(c.known) + ' known from the placement test');
      return head + (filtered ? '' : ': ' + parts.join(', ')) + '.';
    }

    function wordNode(tag, r) {
      var w = node(tag, 'wl-w', r.head);
      if (lang) w.lang = lang;
      w.dir = dir || 'auto';
      return w;
    }
    function meaningNode(tag, r) {
      var m = node(tag, 'wl-m', meaningOf(r));
      if (glang) m.lang = glang;
      m.dir = gdir || 'auto';
      return m;
    }
    function href(r) { return pairUrl + 'word/' + r.file; }
    function label(r) {
      return r.head + (meaningOf(r) ? ', ' + meaningOf(r) : '') + ': ' + farSaid(r) + (r.kind === 'known' ? '' : ', comes back ' + backSaid(r)) +
        (r.last ? ', last answered ' + lastSaid(r) : '');
    }
    function actions(r) {
      var cell = node('span', 'wl-acts');
      if (r.kind === 'known') {
        var s = node('button', 'wd-btn wd-small', 'Study it');
        s.type = 'button';
        s.setAttribute('data-wl-row-study', r.key);
        s.setAttribute('aria-label', 'Study ' + r.head);
        s.addEventListener('click', function () {
          s.disabled = true;
          postJ('/words/api/study-it', {code: code, gloss: gloss, key: r.key}).then(function () {
            say(r.head + ' comes first in your next session.');
            load(false);
          }, function (e) { s.disabled = false; say(e.message, true); });
        });
        cell.appendChild(s);
      } else {
        var f = node('button', 'wd-btn wd-small', 'Forget…');
        f.type = 'button';
        f.setAttribute('data-wl-row-forget', r.key);
        f.setAttribute('aria-label', 'Forget ' + r.head);
        f.addEventListener('click', function () { forgetSheet(code, gloss, r.key, null, function () { load(false); }); });
        cell.appendChild(f);
      }
      return cell;
    }

    var SORTS = [['Word', 'alpha'], ['Sound', null], ['Meaning', null], ['How far', null], ['Comes back', 'due'],
                 ['Last answer', 'last'], ['', null]];
    function cols() { return SORTS.filter(function (c) { return st.sound || c[0] !== 'Sound'; }); }
    function table() {
      var t = node('table', 'wl-table');
      t.setAttribute('data-wl-table', '');
      var cap = node('caption', 'wl-sr', 'Your words, ' + (st.order === 'alpha' ? 'in alphabetical order' : st.order === 'last' ? 'by the last answer' : 'by when each comes back'));
      t.appendChild(cap);
      var tr = node('tr');
      cols().forEach(function (c) {
        var th = node('th', 'wl-c-' + (c[0] ? c[0].toLowerCase().replace(/ /g, '-') : 'acts'));
        th.scope = 'col';
        if (c[1]) {
          var b = node('button', 'wl-sort', c[0]);
          b.type = 'button';
          b.setAttribute('data-wl-sort', c[1]);
          th.setAttribute('aria-sort', st.order === c[1] ? (c[1] === 'last' ? 'descending' : 'ascending') : 'none');
          if (st.order === c[1]) b.classList.add('wl-on');
          b.addEventListener('click', function () { setOrder(c[1]); });
          th.appendChild(b);
        } else if (c[0]) th.textContent = c[0];
        else th.appendChild(node('span', 'wl-sr', 'Actions'));
        tr.appendChild(th);
      });
      var thead = node('thead');
      thead.appendChild(tr);
      t.appendChild(thead);
      t.appendChild(node('tbody'));
      return t;
    }
    function tableRow(r) {
      var tr = node('tr', 'wl-' + r.kind);
      tr.setAttribute('data-wl-row', r.key);
      var td = node('td', 'wl-word');
      var a = wordNode('a', r);
      a.href = href(r);
      a.setAttribute('aria-label', label(r));
      td.appendChild(a);
      tr.appendChild(td);
      if (st.sound) tr.appendChild(node('td', 'wl-sound', r.sound || ''));
      var m = node('td');
      m.appendChild(meaningNode('span', r));
      tr.appendChild(m);
      tr.appendChild(node('td', 'wl-far wl-st-' + r.stage, farSaid(r)));
      var due = node('td', 'wl-due', backSaid(r));
      if (r.due) due.title = new Date(r.due).toLocaleString('en-GB');
      tr.appendChild(due);
      var last = node('td', 'wl-last', lastSaid(r));
      if (r.last) last.title = new Date(r.last).toLocaleString('en-GB');
      tr.appendChild(last);
      var act = node('td', 'wl-actcell');
      act.appendChild(actions(r));
      tr.appendChild(act);
      return tr;
    }
    function phoneRow(r) {
      var li = node('li', 'wl-' + r.kind);
      li.setAttribute('data-wl-row', r.key);
      var a = node('a', 'wl-row' + (dir === 'rtl' ? ' wl-rtl' : ''));
      a.href = href(r);
      a.setAttribute('aria-label', label(r));
      var one = node('span', 'wl-one');
      one.appendChild(wordNode('span', r));
      if (r.sound) { var s = node('span', 'wl-snd', r.sound); s.dir = 'ltr'; one.appendChild(s); }
      one.appendChild(meaningNode('span', r));
      var two = node('span', 'wl-two');
      two.appendChild(node('span', 'wl-far wl-st-' + r.stage, farSaid(r)));
      two.appendChild(node('span', 'wl-due', r.kind === 'known' ? '' : backSaid(r)));
      a.appendChild(one);
      a.appendChild(two);
      li.appendChild(a);
      return li;
    }
    function draw(added) {
      saidEl.textContent = saidLine();
      if (layout === 'table') {
        var t = q('[data-wl-table]', listBox);
        if (!t || !added) { listBox.innerHTML = ''; t = table(); listBox.appendChild(t); }
        var tb = q('tbody', t);
        (added || st.rows).forEach(function (r) { tb.appendChild(tableRow(r)); });
        t.hidden = !st.rows.length;
      } else {
        var ul = q('ul.wl-rows', listBox);
        if (!ul || !added) { listBox.innerHTML = ''; ul = node('ul', 'wl-rows'); ul.setAttribute('aria-label', 'Your words'); listBox.appendChild(ul); }
        (added || st.rows).forEach(function (r) { ul.appendChild(phoneRow(r)); });
      }
      more.hidden = st.rows.length >= st.total;
      more.textContent = 'Show more (' + n(st.total - st.rows.length) + ' left)';
    }
    function setOrder(o) { if (o && o !== st.order) { st.order = o; syncSelects(); load(false); } }

    /* the filters: in the bar on a computer, in a sheet on a phone */
    function selects() {
      var f = st.facets || {levels: [], topics: []};
      var wrap = node('span', 'wl-sel-wrap');
      function sel(name, label, opts, value) {
        var l = node('label', 'wl-sel');
        l.appendChild(node('span', 'wl-sel-name', label));
        var s = node('select');
        s.setAttribute('data-wl-' + name, '');
        opts.forEach(function (o) { var op = node('option', null, o[1]); op.value = o[0]; s.appendChild(op); });
        s.value = value;
        s.addEventListener('change', function () {
          if (name === 'order') st.order = s.value; else st[name] = s.value;
          syncSelects();
          load(false);
        });
        l.appendChild(s);
        wrap.appendChild(l);
      }
      sel('stage', 'How far', [['', 'Every stage'], ['new', 'New'], ['learning', 'Learning'], ['young', 'Young'],
                               ['mature', 'Mature'], ['known', 'Known (placement test)']], st.stage);
      sel('level', 'Level', [['', 'Every level']].concat((f.levels || []).map(function (x) { return [String(x), 'Level ' + x]; })), st.level);
      sel('topic', 'Topic', [['', 'Every topic']].concat((f.topics || []).map(function (t) { return [t.topic, t.name]; })), st.topic);
      sel('order', 'Order', [['due', 'When it comes back'], ['alpha', 'Alphabetical'], ['last', 'Last answer']], st.order);
      return wrap;
    }
    function drawFilters() {
      filterBox.innerHTML = '';
      if (layout === 'table') filterBox.appendChild(selects());
      syncSelects();
    }
    function syncSelects() {
      qa('select[data-wl-stage]').forEach(function (s) { s.value = st.stage; });
      qa('select[data-wl-level]').forEach(function (s) { s.value = st.level; });
      qa('select[data-wl-topic]').forEach(function (s) { s.value = st.topic; });
      qa('select[data-wl-order]').forEach(function (s) { s.value = st.order; });
      var k = (st.stage ? 1 : 0) + (st.level ? 1 : 0) + (st.topic ? 1 : 0) + (st.order !== 'due' ? 1 : 0);
      filterBtn.textContent = k ? 'Filters (' + k + ')' : 'Filters';
    }
    filterBtn.addEventListener('click', function () {
      var s = sheet('Filters and order', selects(), [
        {label: 'Clear', run: function () { st.stage = st.level = st.topic = ''; st.order = 'due'; syncSelects(); load(false); }},
        {label: 'Done', primary: true, run: close}], 'data-wl-filter-sheet');
      return s;
    });

    function drawForgotten(list) {
      var sec = q('[data-wl-forgotten]', root), ul = q('[data-wl-forgotten-list]', root);
      ul.innerHTML = '';
      list.forEach(function (f) {
        var li = node('li', 'wl-forgot');
        li.setAttribute('data-wl-forgot', f.key || '');
        var w = node('b', 'wl-w', f.head);
        if (lang) w.lang = lang;
        w.dir = dir || 'auto';
        li.appendChild(w);
        if (f.meaning) { var m = node('span', null, ' — ' + f.meaning); m.lang = glang; li.appendChild(m); }
        li.appendChild(node('span', 'wd-dim', ' · forgotten ' + dayOf(f.at) + (f.here_only ? ' on this device' : '') +
          (f.since ? ' · studied again since: bringing it back leaves it as it is now' : '')));
        var b = node('button', 'wd-btn wd-small', 'Bring it back');
        b.type = 'button';
        b.setAttribute('data-wl-bring-back', f.id);
        b.setAttribute('aria-label', 'Bring back ' + f.head);
        b.addEventListener('click', function () { b.disabled = true; bringBack(code, gloss, f.id, function () { load(false); }); });
        li.appendChild(document.createTextNode(' '));
        li.appendChild(b);
        ul.appendChild(li);
      });
      sec.hidden = !list.length;
      var h = q('#wl-fh', root);
      if (h) h.textContent = 'Forgotten recently (kept ' + days + ' days)';
    }

    var tq = 0;
    input.addEventListener('input', function () {
      clearTimeout(tq);
      tq = setTimeout(function () { st.q = input.value.trim(); load(false); }, 160);
    });
    input.addEventListener('keydown', function (e) {
      if (e.key === 'Enter') { clearTimeout(tq); st.q = input.value.trim(); load(false); e.preventDefault(); }
      if (e.key === 'Escape' && input.value) { input.value = ''; st.q = ''; load(false); e.preventDefault(); e.stopPropagation(); }
    });
    document.addEventListener('keydown', function (e) {
      if (e.key !== '/' || open || e.ctrlKey || e.metaKey || e.altKey) return;
      var a = document.activeElement;
      if (a && (a.tagName === 'INPUT' || a.tagName === 'TEXTAREA' || a.tagName === 'SELECT' || a.isContentEditable)) return;
      e.preventDefault();
      input.focus();
      input.select();
    });
    more.addEventListener('click', function () { load(true); });
    if (window.IntersectionObserver) {
      new IntersectionObserver(function (es) {
        if (es.some(function (x) { return x.isIntersecting; }) && !more.hidden && !st.busy) load(true);
      }, {rootMargin: '400px'}).observe(more);
    }
    function relayout() {
      var want = phone() ? 'rows' : 'table';
      if (want === layout) return;
      layout = want;
      root.setAttribute('data-wl-layout', layout);
      drawFilters();
      draw(null);
    }
    window.addEventListener('resize', function () { clearTimeout(relayout.t); relayout.t = setTimeout(relayout, 150); });
    new MutationObserver(relayout).observe(document.documentElement, {attributes: true, attributeFilter: ['data-mode']});
    // THE SEARCH BAR STAYS IN REACH: sticky at the top, below the phone's own bar while that shows (mobile.css hides it
    // on the way down: body.barhidden)
    var topT = 0;
    function placeBar() {
      var top = 0;
      qa('.parseh-bar').forEach(function (b) {
        var cs = getComputedStyle(b);
        if (cs.display === 'none' || (cs.position !== 'sticky' && cs.position !== 'fixed')) return;
        var r = b.getBoundingClientRect();
        if (r.height && r.bottom > top) top = Math.max(0, r.bottom);
      });
      root.style.setProperty('--wl-top', top + 'px');
    }
    window.addEventListener('scroll', function () { cancelAnimationFrame(topT); topT = requestAnimationFrame(placeBar); }, {passive: true});
    new MutationObserver(function () { setTimeout(placeBar, 200); }).observe(document.body, {attributes: true, attributeFilter: ['class']});
    placeBar();
    drawFilters();
    load(false);
    return {reload: function () { return load(false); }, state: st};
  }

  var list = null;
  function start() {
    var root = q('#wl-root[data-wl-page=list]');
    if (root) list = List(root);
    drawMine();
    bindWordPage();
  }
  window.ParsehWordList = {
    resetSheet: function (code, gloss, done) { return resetSheet(code, gloss, done); },
    forgetSheet: forgetSheet, bringBack: bringBack, drawMine: drawMine,
    list: function () { return list; }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();

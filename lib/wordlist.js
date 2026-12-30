// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — YOUR WORDS (a0.8.4; docs/words.md "Your words, forgetting a word, resetting a pair").

   One script for four places:
     /words/<pair>/list         the list: a search bar always in reach, filters, the rows a page at a time from
                                /words/api/list; a TABLE on a computer (sortable columns, a row's buttons at its
                                end), TWO-LINE ROWS on a phone and in the app (the bar fixed at the top, the filters
                                in a sheet, a row's actions on the word's own page);
     /words/<pair>/             [data-wl-mine]: "Your words (N)" and the line that brings a reset back;
     /words/<pair>/word/<file>  [data-wl-forget] "Forget this word" / "Forget this sense", [data-wl-study] "Study it";
     window.ParsehWordList      resetSheet(code, gloss) for the pair's settings ("Reset this pair…", lib/words.js);
                                setSheet / setChooser for Add a word's "Put it in a set" (lib/words.js).

   SETS OF YOUR OWN (a0.8.4, the second brief; docs/words.md "Sets of your own"): the pair's page lists them
   ([data-wl-sets-card]: counts, Study, See its words, Rename, Delete, New set); a word's page names the sets the word
   is in with "Remove from this set" and has "Add to a set…" ([data-wl-sets]); Your words filters by a set and says
   "in Colours, not studied yet" of a set's word not studied yet.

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
  // the one source mark of a sound a list of sounds gave (a0.8.5; .p-src, as lib/words.css draws it)
  function srcMark(name) {
    var m = node('span', 'p-src', 'sound from ' + (name || 'a list of sounds'));
    m.style.marginInlineStart = '6px';
    return m;
  }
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
    if (r.kind === 'set') return 'not studied yet · sets: ' + (r.sets || ['a set']).join(', ');
    return STAGE_SAID[r.stage] + (r.step && r.step.said ? ' · last asked: ' + r.step.said.charAt(0).toLowerCase() + r.step.said.slice(1) : '');
  }
  function backSaid(r) {
    if (r.kind === 'known') return 'not asked';
    if (r.kind === 'added') return 'next session';
    if (r.kind === 'set') return 'with the set';
    if (r.due_in == null) return '—';
    if (r.again) return 'now · first in your next session';       // studied again (a0.8.5), not answered since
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
  // the sets a studied word is in, said after how far it is (a set's word not studied yet says it already)
  // (a0.8.5, the UI review A4: "· sets: In the kitchen", never "· in In the kitchen")
  function setsSaid(r) { return r.kind !== 'set' && (r.sets || []).length ? ' · sets: ' + r.sets.join(', ') : ''; }
  // a set's name in running text: in curly quotes, "“In the kitchen” and “Colours”"
  function quoted(name) { return '“' + name + '”'; }
  function quotedList(names) {
    var qs = (names || []).map(quoted);
    return qs.length > 1 ? qs.slice(0, -1).join(', ') + ' and ' + qs[qs.length - 1] : (qs[0] || '');
  }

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
    /* THE CHOICES OF A SHEET (a0.8.5, the UI review B1: the owner's "Forget this word?"): where an action has a note
       -- "on every device", "on this device only" -- the actions are ONE COLUMN of buttons of one width, each with
       its label on the first line and its note, smaller, on a second line inside the same button (aria-describedby);
       Cancel stands apart at the foot, at the end, at its own height.  Made here once, for every sheet. */
    s.setActions = function (list) {
      acts.innerHTML = '';
      var choices = (list || []).some(function (a) { return a.note; });
      acts.classList.toggle('wl-choices', choices);
      (list || []).forEach(function (a) {
        var b = node('button', 'wd-btn' + (a.primary ? ' wd-primary' : '') + (a.danger ? ' wl-danger' : ''), choices && a.note ? null : a.label);
        b.type = 'button';
        if (a.attr) b.setAttribute(a.attr, a.value || '');
        if (a.off) { b.disabled = true; }
        if (choices && a.note) {
          b.classList.add('wl-choice');
          b.appendChild(node('span', 'wl-choice-label', a.label));
          var p = node('span', 'wl-choice-note' + (a.off ? ' wl-off' : ''), a.note);
          var id = 'wl-n' + Math.random().toString(36).slice(2, 8);
          p.id = id; b.setAttribute('aria-describedby', id);
          b.appendChild(p);
        } else if (choices) b.classList.add('wl-choice-foot');
        acts.appendChild(b);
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
  /* `act` {label, attr, run}: a button in the notice (Study again's Undo, a0.8.5).  Such a notice stays until another
     replaces it or the page is left: its button is the way back. */
  function say(text, bad, act) {
    if (!toastEl) { toastEl = node('div', 'wd-toast'); toastEl.setAttribute('role', 'status'); toastEl.setAttribute('aria-live', 'polite'); document.body.appendChild(toastEl); }
    toastEl.textContent = text;
    toastEl.classList.toggle('wd-bad', !!bad);
    toastEl.classList.toggle('wl-toast-act', !!act);
    if (act) {
      var b = node('button', 'wd-btn wd-small wl-toast-btn', act.label);
      b.type = 'button';
      if (act.attr) b.setAttribute(act.attr, '');
      b.addEventListener('click', function () { b.disabled = true; act.run(b); });
      toastEl.appendChild(document.createTextNode(' '));
      toastEl.appendChild(b);
    }
    toastEl.hidden = false;
    clearTimeout(toastT);
    if (!act) toastT = setTimeout(function () { toastEl.hidden = true; }, bad ? 6000 : 4000);
  }
  /* STUDY AGAIN (a0.8.5, docs/words.md "Study again"): one press, no sheet -- nothing is lost; the notice offers Undo,
     which puts the word's schedule back byte for byte.  `done()` draws the row or the line again. */
  function studyAgain(code, gloss, key, head, b, done) {
    b.disabled = true;
    return postJ('/words/api/study-again', {code: code, gloss: gloss, unit: key}).then(function (d) {
      b.disabled = false;
      done(true);
      say(head + ' comes first in your next session.', false, {label: 'Undo', attr: 'data-wl-again-undo', run: function (u) {
        postJ('/words/api/study-again-undo', {code: code, gloss: gloss, id: d.undo}).then(function () {
          say(head + ' is as it was.');
          done(false);
        }, function (e) { u.disabled = false; say(e.message, true); });
      }});
    }, function (e) { b.disabled = false; say(e.message, true); });
  }

  /* ---------------------------------------------------------------- where: every device, or this one only */
  function whereActions(choice, labels, run) {
    // labels: {plain, everywhere, here, everyNote(others), hereNote(others)}
    if (!choice || !(choice.partners || []).length) {
      return [{label: labels.plain, danger: true, attr: 'data-wl-where', value: 'plain', run: function (b, s) { run('everywhere', b, s); }},
              {label: 'Cancel', run: close}];
    }
    // ONE DEVICE OR SEVERAL (a0.8.5, the UI review A4): "Pixel 8 keeps it", "The other devices keep it" -- a capital at
    // the start of a note, and the verb agreeing; a device's name is written as its owner wrote it ("bruno-kubuntu")
    var many = choice.partners.length > 1;
    var others = many ? 'the other devices' : choice.partners[0];
    var Others = many ? 'The other devices' : others;
    var here = choice.here || {};
    return [{label: labels.everywhere, danger: true, attr: 'data-wl-where', value: 'everywhere', note: labels.everyNote(others),
             run: function (b, s) { run('everywhere', b, s); }},
            {label: labels.here, attr: 'data-wl-where', value: 'here', off: !here.ok,
             note: here.ok ? labels.hereNote(Others, many) : 'Not possible now: ' + String(here.why || '').replace(/^./, function (c) { return c.toLowerCase(); }),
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
      w.appendChild(document.createTextNode(' becomes new again: ' + (p.answers === 1 ? 'its answer and its schedule go.' : p.answers ? 'its ' + plural(p.answers, 'answer') + ' and its schedule go.' : 'its schedule goes.')));
      body.appendChild(w);
      body.appendChild(node('p', 'wd-dim', 'You can bring it back on this device for ' + p.undo_days +
        ' days, from Your words: How far → Forgotten recently.'));
      var s = sheet(sense ? 'Forget this sense?' : 'Forget this word?', body, [], 'data-wl-forget-sheet');
      s.setActions(whereActions(p.choice, {
        plain: sense ? 'Forget this sense' : 'Forget this word',
        everywhere: 'Forget on every device', here: 'Forget on this device only',
        everyNote: function (o) { return 'It is forgotten here and on ' + o + ' at the next sync.'; },
        hereNote: function (o, many) { return o + (many ? ' keep' : ' keeps') + ' it; it comes back here when you study it there.'; }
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
  // `from` 'list': opened by Your words' "Forget all words…" (a0.8.5), one action with two doors -- the sheet says
  // so, and where it can be brought back from
  function resetSheet(code, gloss, done, from) {
    var list = from === 'list';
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
      if (list) body.appendChild(node('p', null, 'This forgets every word of the pair, whatever the search and the filters show: ' +
        'it is the pair’s reset, the same as “Reset this pair…” in the pair’s settings.'));
      body.appendChild(node('p', 'wl-numbers', line.charAt(0).toUpperCase() + line.slice(1) + '.'));
      body.appendChild(node('p', null, 'The pair starts from the beginning. Kept: the practice pack, the pair’s settings, ' +
        'the sentences you flagged as bad' + (p.waiting ? ', and the ' + plural(p.waiting, 'word') + ' added by hand still waiting' : '') + '.'));
      body.appendChild(node('p', 'wd-dim', 'You can bring it all back on this device for ' + p.undo_days + ' days, from ' +
        (list ? 'Your words or the pair’s page.' : 'the pair’s page or Your words.')));
      var s = sheet('Reset this pair?', body, [], 'data-wl-reset-sheet');
      var labels = {
        plain: 'Reset this pair…', everywhere: 'Reset on every device…', here: 'Reset on this device only…',
        everyNote: function (o) { return 'It is reset here and on ' + o + ' at the next sync.'; },
        hereNote: function (o, many) { return o + (many ? ' keep their' : ' keeps its') + ' progress; a word you study there comes back here.'; }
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

  /* ---------------------------------------------------------------- sets of your own (a0.8.4)
     A set groups words of this pair in the order they were put in.  Deleting one takes away the grouping only:
     every word stays as it is (one put in by hand that waited in it waits for the next session instead). */
  var NEW_SET = '\u0000new';
  function setsOf(code, gloss, key) {
    return getJ('/words/api/sets?' + pairQ(code, gloss) + (key ? '&key=' + encodeURIComponent(key) : ''));
  }
  // the chooser "Put it in a set: [none ▾]" with "New set…" (Add a word's sheet, the word's page, Your words):
  // {el, value(): promise of a set id or '' (a new set is made first), name()}
  function setChooser(code, gloss, sets, opts) {
    opts = opts || {};
    var wrap = node('div', 'wl-set-chooser');
    var l = node('label', 'wl-sel');
    l.appendChild(node('span', 'wl-sel-name', opts.label || 'Put it in a set'));
    var sel = node('select');
    sel.setAttribute('data-wl-set-choose', '');
    if (!opts.noNone) { var o0 = node('option', null, 'none'); o0.value = ''; sel.appendChild(o0); }
    (sets || []).forEach(function (x) {
      if ((opts.skip || []).indexOf(x.id) >= 0) return;
      var o = node('option', null, x.name); o.value = x.id; sel.appendChild(o);
    });
    var on = node('option', null, 'New set…'); on.value = NEW_SET; sel.appendChild(on);
    l.appendChild(sel);
    wrap.appendChild(l);
    var nl = node('label', 'wl-sel wl-set-new');
    nl.appendChild(node('span', 'wl-sel-name', 'Name of the new set'));
    var name = node('input', 'wd-in');
    name.type = 'text'; name.maxLength = 60; name.autocomplete = 'off';
    name.setAttribute('data-wl-set-name', '');
    nl.appendChild(name);
    nl.hidden = true;
    wrap.appendChild(nl);
    function show() { nl.hidden = sel.value !== NEW_SET; if (!nl.hidden) name.focus(); }
    sel.addEventListener('change', show);
    if (opts.value) sel.value = opts.value;
    else if (opts.noNone && sel.options.length === 1) sel.value = NEW_SET;
    show();
    return {
      el: wrap, select: sel,
      name: function () {
        if (sel.value === NEW_SET) return name.value.trim();
        var o = sel.options[sel.selectedIndex];
        return sel.value && o ? o.textContent : '';
      },
      value: function () {
        if (sel.value !== NEW_SET) return Promise.resolve(sel.value);
        if (!name.value.trim()) { name.focus(); return Promise.reject(new Error('Give the new set a name.')); }
        return postJ('/words/api/set-make', {code: code, gloss: gloss, name: name.value.trim()}).then(function (r) {
          var o = node('option', null, r.name); o.value = r.id;
          sel.insertBefore(o, on);
          sel.value = r.id;
          nl.hidden = true;
          name.value = '';
          return r.id;
        });
      }
    };
  }
  // "Add to a set…": one word into one set, from the word's page and Your words
  function setSheet(code, gloss, key, head, done) {
    return setsOf(code, gloss, key).then(function (d) {
      var body = node('div');
      var p = node('p');
      var b = node('b', null, head || key);
      var root = q('#wl-root') || q('#wd-root') || document.body;
      if (root.getAttribute('data-lang')) b.lang = root.getAttribute('data-lang');
      b.dir = root.getAttribute('data-dir') || 'auto';
      p.appendChild(b);
      var inIt = (d['in'] || []).map(function (x) { return x.id; });
      p.appendChild(document.createTextNode(inIt.length ? ' is in ' + quotedList(d['in'].map(function (x) { return x.name; })) + '.' :
        ' is in no set yet.'));
      body.appendChild(p);
      var ch = setChooser(code, gloss, d.sets, {noNone: true, label: 'Set', skip: inIt});
      body.appendChild(ch.el);
      body.appendChild(node('p', 'wd-dim', 'When you study the set, its words come in the order you put them in. In your other sessions it is an ordinary word.'));
      var s = sheet('Add to a set', body, [], 'data-wl-set-sheet');
      s.setActions([{label: 'Add to the set', primary: true, attr: 'data-wl-set-add', run: function (btn) {
        btn.disabled = true;
        ch.value().then(function (sid) {
          return postJ('/words/api/set-put', {code: code, gloss: gloss, id: sid, word: key});
        }).then(function (r) {
          close();
          say(r.state === 'already' ? (r.head + ' is in ' + quoted(r.name) + ' already.') : (r.head + ' is in ' + quoted(r.name) + ': it comes when you study ' + quoted(r.name) + '.'));
          if (done) done(r);
        }, function (e) { btn.disabled = false; s.say(e.message, true); });
      }}, {label: 'Cancel', run: close}]);
    }, function (e) { say(e.message, true); });
  }
  function renameSheet(code, gloss, set, done) {
    var body = node('div');
    var l = node('label', 'wl-sel');
    l.appendChild(node('span', 'wl-sel-name', 'Name'));
    var inp = node('input', 'wd-in');
    inp.type = 'text'; inp.maxLength = 60; inp.value = set.name;
    inp.setAttribute('data-wl-set-rename-name', '');
    l.appendChild(inp);
    body.appendChild(l);
    var s = sheet('Rename the set', body, [], 'data-wl-rename-sheet');
    function go(btn) {
      btn.disabled = true;
      postJ('/words/api/set-rename', {code: code, gloss: gloss, id: set.id, name: inp.value}).then(function (r) {
        close(); say('Renamed: ' + quoted(r.name) + '.'); if (done) done(r);
      }, function (e) { btn.disabled = false; s.say(e.message, true); });
    }
    s.setActions([{label: 'Rename', primary: true, attr: 'data-wl-set-rename-go', run: go}, {label: 'Cancel', run: close}]);
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); go(q('[data-wl-set-rename-go]', s.acts)); } });
    setTimeout(function () { inp.select(); }, 40);
  }
  // A SET ALREADY GONE (a0.8.5: deleted on another device, and the sync took it away while this page was open): the
  // door answers {ok, gone, said, state}, in the words the books', videos' and decks' doors use
  // (lib/devicespage.py delete_gone); the page says so, as news and not as an error, and lets the set go
  function setGone(r, done) {
    close();
    say(r.said || 'It was already deleted.');
    if (done) done(r);
  }
  // kept on another device only ("elsewhere"): the plan says where, and offers to delete it there
  function setElsewhere(code, gloss, set, p, done) {
    var s = sheet('Delete the set ' + quoted(set.name || '') + '?', node('p', null, p.said), [], 'data-wl-set-delete-sheet');
    s.setActions([{label: 'Delete on every device', primary: true, attr: 'data-wl-set-delete-everywhere', run: function (btn) {
      qa('button', s.acts).forEach(function (x) { x.disabled = true; });
      postJ('/words/api/set-delete', {code: code, gloss: gloss, id: set.id, where: 'everywhere'}).then(function (r) {
        setGone(r, done);
      }, function (e) { qa('button', s.acts).forEach(function (x) { x.disabled = false; }); s.say(e.message, true); });
    }}, {label: 'Cancel', run: close}]);
  }
  function deleteSetSheet(code, gloss, set, done) {
    return getJ('/words/api/set-plan?' + pairQ(code, gloss) + '&id=' + encodeURIComponent(set.id)).then(function (p) {
      if (p.gone && p.state === 'elsewhere') return setElsewhere(code, gloss, set, p, done);
      if (p.gone) return setGone(p, done);
      var body = node('div');
      body.appendChild(node('p', null, 'The set ' + quoted(p.name) + ' is deleted. Its ' + plural(p.words, 'word') +
        ' stay as they are, with everything you have learned of them' +
        (p.typed ? ', and the ' + plural(p.typed, 'word') + ' you put in by hand and never studied wait for your next session' : '') + '.'));
      body.appendChild(node('p', 'wd-dim', 'A deleted set cannot be brought back.'));
      var s = sheet('Delete the set ' + quoted(p.name) + '?', body, [], 'data-wl-set-delete-sheet');
      s.setActions(whereActions(p.choice, {
        plain: 'Delete the set', everywhere: 'Delete on every device', here: 'Remove from this device only',
        everyNote: function (o) { return 'It is deleted here and on ' + o + ' at the next sync.'; },
        hereNote: function (o, many) { return o + (many ? ' keep' : ' keeps') + ' the set; it comes back here when you change it there.'; }
      }, function (where) {
        qa('button', s.acts).forEach(function (x) { x.disabled = true; });
        postJ('/words/api/set-delete', {code: code, gloss: gloss, id: p.id, where: where}).then(function (r) {
          if (r.gone) return setGone(r, done);
          close();
          say('The set ' + quoted(p.name) + (r.here_only ? ' is removed from this device' : ' is deleted') + '.');
          if (done) done(r);
        }, function (e) { s.say(e.message, true); qa('button', s.acts).forEach(function (x) { x.disabled = false; }); });
      }));
    }, function (e) { say(e.message, true); });
  }
  function newSetSheet(code, gloss, done) {
    var body = node('div');
    var l = node('label', 'wl-sel');
    l.appendChild(node('span', 'wl-sel-name', 'Name'));
    var inp = node('input', 'wd-in');
    inp.type = 'text'; inp.maxLength = 60; inp.placeholder = 'Colours';
    inp.setAttribute('data-wl-set-new-name', '');
    l.appendChild(inp);
    body.appendChild(l);
    body.appendChild(node('p', 'wd-dim', 'Fill it from + Add a word, from a word’s page, or from Your words.'));
    var s = sheet('New set', body, [], 'data-wl-new-set-sheet');
    function go(btn) {
      btn.disabled = true;
      postJ('/words/api/set-make', {code: code, gloss: gloss, name: inp.value}).then(function (r) {
        close(); say('The set ' + quoted(r.name) + ' is made.'); if (done) done(r);
      }, function (e) { btn.disabled = false; s.say(e.message, true); });
    }
    s.setActions([{label: 'Make the set', primary: true, attr: 'data-wl-set-new-go', run: go}, {label: 'Cancel', run: close}]);
    inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); go(q('[data-wl-set-new-go]', s.acts)); } });
  }
  // a set's More…: Rename… and Delete… (the danger last), Cancel
  /* CRAM… (a0.8.5, docs/words.md "Cram"): asked on every click -- the words met, or every word -- each with how many
     it would draw, a choice with none greyed with its reason; the choice made last is chosen already (the pair's
     setting cram_met, kept when another is made).  Then the study page in its cram mode. */
  function cramSheet(code, gloss, topic, name) {
    return getJ('/words/api/cram-plan?' + pairQ(code, gloss) + '&topic=' + encodeURIComponent(topic)).then(function (p) {
      var set = /^set:/.test(topic), what = set ? 'set' : 'topic';
      var body = node('div');
      body.appendChild(node('p', null, 'Its words in an order of their own, a wrong one coming back until it is right. ' +
        'Nothing you answer in a cram changes when a word comes back.'));
      var s = sheet('Cram ' + quoted(name || p.name), body, [], 'data-wd-cram-sheet');      // the row's own name
      var metFirst = p.met_last !== false && p.met > 0 || !p.all;
      function go(met, b) {
        b.disabled = true;
        var url = (location.pathname.match(/^\/words\/[^/]+\//) || ['/words/'])[0] + 'study?topic=' + encodeURIComponent(topic) +
          '&cram=' + (met ? 'met' : 'all');
        var kept = met === (p.met_last !== false) ? Promise.resolve() :
          postJ('/words/api/settings', {code: code, gloss: gloss, changes: {cram_met: met}}).catch(function () { /* the choice stays this time */ });
        kept.then(function () { location.href = url; });
      }
      s.setActions([
        {label: 'Your words in this ' + what, attr: 'data-wd-cram', value: 'met', primary: metFirst, off: !p.met,
         note: p.met ? plural(p.met, 'word') + ' you have answered at least once' :
           'None yet: you have not answered any of its words.', run: function (b) { go(true, b); }},
        {label: 'Every word of the ' + what, attr: 'data-wd-cram', value: 'all', primary: !metFirst, off: !p.all,
         note: p.all ? plural(p.all, 'word') + ', met or not' : 'None: the practice pack has no exercise for its words.',
         run: function (b) { go(false, b); }},
        {label: 'Cancel', run: close}]);
      var pick = q('[data-wd-cram].wd-primary:not([disabled])', s.el);
      if (pick) pick.focus();
    }, function (e) { say(e.message, true); });
  }
  function setMoreSheet(code, gloss, set, done) {
    var body = node('div');
    body.appendChild(node('p', null, 'The set ' + quoted(set.name) + ': ' + plural(set.words, 'word') + '.'));
    var s = sheet(set.name, body, [], 'data-wl-set-more-sheet');
    s.setActions([
      {label: 'Rename…', attr: 'data-wl-set-rename', value: set.id, run: function () { renameSheet(code, gloss, set, done); }},
      {label: 'Delete…', danger: true, attr: 'data-wl-set-delete', value: set.id, run: function () { deleteSetSheet(code, gloss, set, done); }},
      {label: 'Cancel', run: close}]);
  }
  // the pair's page: Your sets
  function setsCard(box, code, gloss, sets) {
    var old = q('[data-wl-sets-card]', box);
    var c = node('div', 'wl-sets');
    c.setAttribute('data-wl-sets-card', '');
    var h = node('p', 'wl-sets-head');
    h.appendChild(node('span', 'wl-sets-title', 'Your sets'));
    var nb = node('button', 'wd-btn wd-small', 'New set…');
    nb.type = 'button';
    nb.setAttribute('data-wl-set-new', '');
    nb.addEventListener('click', function () { newSetSheet(code, gloss, redraw); });
    h.appendChild(nb);
    c.appendChild(h);
    var base = location.pathname.replace(/\/?$/, '/');
    if (!sets.length) c.appendChild(node('p', 'wd-dim wl-sets-none', 'No set yet: a set of your own is a topic you fill, studied in the order you put its words in.'));
    else {
      /* A SET'S ROW (a0.8.5, the UI review D4): its name is the link to its words; the row holds Study (and Cram…,
         the bump-and-cram brief), and More… opens Rename… and Delete… in a sheet -- the same shape at every width */
      var ul = node('ul', 'wl-sets-list');
      sets.forEach(function (x) {
        var li = node('li', 'wl-setrow');
        li.setAttribute('data-wl-set', x.id);
        var what = node('span', 'wl-set-what');
        var see = node('a', 'wl-set-name', x.name);
        see.href = base + 'list?topic=' + encodeURIComponent(x.topic);
        see.setAttribute('aria-label', 'See the words of the set ' + x.name);
        see.setAttribute('data-wl-set-see', x.id);
        what.appendChild(see);
        what.appendChild(node('span', 'wd-dim', ' · ' + plural(x.words, 'word') + (!x.words ? '' : x.waiting ? ' · ' + n(x.waiting) + ' not studied yet' : ' · all studied')));
        li.appendChild(what);
        var acts = node('span', 'wl-set-acts');
        var st = node(x.words ? 'a' : 'button', 'wd-btn wd-small', 'Study');
        if (x.words) st.href = base + 'study?topic=' + encodeURIComponent(x.topic);
        else { st.type = 'button'; st.disabled = true; st.title = 'Put a word in it first'; }
        st.setAttribute('aria-label', 'Study the set ' + x.name);
        st.setAttribute('data-wl-set-study', x.id);
        // CRAM… (a0.8.5): review that changes nothing; greyed with its reason on a set with no word
        var cr = node('button', 'wd-btn wd-small', 'Cram…');
        cr.type = 'button';
        cr.setAttribute('data-wl-set-cram', x.id);
        cr.setAttribute('aria-haspopup', 'dialog');
        cr.setAttribute('aria-label', 'Cram the set ' + x.name + ': review its words, nothing kept');
        if (!x.words) { cr.disabled = true; cr.title = 'Put a word in it first'; }
        else cr.addEventListener('click', function () { cramSheet(code, gloss, x.topic, x.name); });
        var more = node('button', 'wd-btn wd-small', 'More…');
        more.type = 'button'; more.setAttribute('data-wl-set-more', x.id);
        more.setAttribute('aria-haspopup', 'dialog');
        more.setAttribute('aria-label', 'More for the set ' + x.name + ': rename it, delete it');
        more.addEventListener('click', function () { setMoreSheet(code, gloss, x, redraw); });
        acts.appendChild(st);
        acts.appendChild(cr);
        acts.appendChild(more);
        li.appendChild(acts);
        ul.appendChild(li);
      });
      c.appendChild(ul);
    }
    if (old) old.replaceWith(c); else box.appendChild(c);
    function redraw() { setsOf(code, gloss).then(function (d) { setsCard(box, code, gloss, d.sets || []); }); }
  }
  /* the pair's page: YOUR SENTENCES (a0.8.5, point 6; lib/wordsentences.py) -- the list's door with its count (and
     how many need a look), Add a sentence…, and the tick "Your sentences first" (the pair's own_sentences_first) */
  function sentencesCard(box, code, gloss) {
    getJ('/words/api/own-count?' + pairQ(code, gloss)).then(function (d) {
      var old = q('[data-wl-sents-card]', box);
      var c = node('div', 'wl-sets wl-sents');
      c.setAttribute('data-wl-sents-card', '');
      var base = location.pathname.replace(/\/?$/, '/');
      var h = node('p', 'wl-sets-head');
      var open = node('a', 'wd-btn wl-mine-btn', 'Your sentences (' + n(d.count) + ')');
      open.href = base + 'sentences';
      open.setAttribute('data-wl-sents-open', '');
      open.setAttribute('aria-label', 'Your sentences: ' + plural(d.count, 'sentence') + ' of your own');
      h.appendChild(open);
      var add = node('a', 'wd-btn wd-small', 'Add a sentence…');
      add.href = base + 'sentences/new';
      add.setAttribute('data-wl-sents-add', '');
      h.appendChild(add);
      c.appendChild(h);
      if (d.look) c.appendChild(node('p', 'wd-dim wl-sents-look', plural(d.look, 'sentence') + ' of yours ' +
        (d.look === 1 ? 'needs' : 'need') + ' a look: the practice pack changed since you saved ' + (d.look === 1 ? 'it.' : 'them.')));
      if (d.count) {
        var lab = node('label', 'wd-check wl-sents-first');
        var tk = node('input');
        tk.type = 'checkbox'; tk.checked = d.first !== false;
        tk.setAttribute('data-wl-sents-first', '');
        lab.appendChild(tk);
        lab.appendChild(node('span', null, 'Your sentences first'));
        tk.setAttribute('aria-describedby', 'wl-sents-first-says');
        tk.addEventListener('change', function () {
          tk.disabled = true;
          postJ('/words/api/settings', {code: code, gloss: gloss, changes: {own_sentences_first: tk.checked}}).then(function () {
            tk.disabled = false;
            say(tk.checked ? 'Your sentences come first.' : 'Your sentences come among the others.');
          }, function (e) { tk.disabled = false; tk.checked = !tk.checked; say(e.message, true); });
        });
        c.appendChild(lab);
        var says = node('p', 'wd-dim wl-sents-says', 'A word you wrote a sentence for is asked in it more often than in any other.');
        says.id = 'wl-sents-first-says';
        c.appendChild(says);
      } else c.appendChild(node('p', 'wd-dim wl-sets-none', 'No sentence of your own yet: write one with its translation, ' +
        'and say which words it counts for; it is asked before the pack’s.'));
      if (old) old.replaceWith(c); else box.appendChild(c);
    }, function () { /* the pair's page stands without it */ });
  }
  // a word's page: the sets it is in, each with "Remove from this set", and "Add to a set…"
  function drawWordSets(root, code, gloss) {
    var box = q('[data-wl-sets]', root);
    if (!box) return;
    var key = box.getAttribute('data-key'), head = box.getAttribute('data-head') || key;
    setsOf(code, gloss, key).then(function (d) {
      box.innerHTML = '';
      // ONE SET A LINE (a0.8.5, the UI review E3): each with a small "Remove" after it, then "Add to a set…" on its
      // own line, so it never reads as belonging to the set before it
      var inIt = d['in'] || [];
      if (!inIt.length) box.appendChild(node('p', 'wd-dim wl-in-none', 'In no set of yours.'));
      else {
        var ul = node('ul', 'wl-in-sets');
        inIt.forEach(function (x) {
          var li = node('li', 'wl-in-set');
          li.setAttribute('data-wl-in-set', x.id);
          li.appendChild(node('b', null, x.name));
          li.appendChild(document.createTextNode(' '));
          var rm = node('button', 'wd-btn wd-small', 'Remove');
          rm.type = 'button';
          rm.setAttribute('data-wl-set-remove', x.id);
          rm.setAttribute('aria-label', 'Remove from the set ' + x.name);
          rm.addEventListener('click', function () {
            rm.disabled = true;
            postJ('/words/api/set-remove', {code: code, gloss: gloss, id: x.id, key: key}).then(function () {
              say('Taken out of ' + quoted(x.name) + '.');
              drawWordSets(root, code, gloss);
            }, function (e) { rm.disabled = false; say(e.message, true); });
          });
          li.appendChild(rm);
          ul.appendChild(li);
        });
        box.appendChild(ul);
      }
      var p = node('p', 'wd-line wl-set-add-line');
      var add = node('button', 'wd-btn wd-small', 'Add to a set…');
      add.type = 'button';
      add.setAttribute('data-wl-set-open', '');
      add.addEventListener('click', function () { setSheet(code, gloss, key, head, function () { drawWordSets(root, code, gloss); }); });
      p.appendChild(add);
      box.appendChild(p);
      box.hidden = false;
    }, function () { /* the word's page stands without it */ });
  }

  /* ---------------------------------------------------------------- the reset's line: "Reset on <date>: Bring back N
     words" (the pair's page, and Your words since a0.8.5), or where it was reset and can be undone; `after` runs once
     it is brought back */
  function resetLine(box, code, gloss, resets, after) {
    var r = resets || {};
    if (r.here) {
      var line = node('p', 'wl-reset-line');
      line.setAttribute('data-wl-reset-line', '');
      line.appendChild(document.createTextNode('Reset on ' + dayOf(r.here.at) + (r.here.here_only ? ' (on this device only)' : '') + ': '));
      var b = node('button', 'wd-btn', 'Bring back ' + plural(r.here.words + r.here.added, 'word'));
      b.type = 'button';
      b.setAttribute('data-wl-bring-back', r.here.id);
      b.addEventListener('click', function () {
        b.disabled = true;
        bringBack(code, gloss, r.here.id, after);
      });
      line.appendChild(b);
      line.appendChild(node('span', 'wd-dim', ' until ' + dayOf(r.here.until)));
      box.appendChild(line);
    } else if (r.elsewhere) {
      var o = node('p', 'wl-reset-line wd-dim', 'Reset on ' + r.elsewhere.by + ' on ' + dayOf(r.elsewhere.at) + '; it can be undone there.');
      o.setAttribute('data-wl-reset-elsewhere', '');
      box.appendChild(o);
    }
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
      resetLine(box, code, gloss, m.resets, function () { setTimeout(function () { location.reload(); }, 900); });
      setsCard(box, code, gloss, m.sets || []);
      sentencesCard(box, code, gloss);
      box.hidden = false;
    }, function () { /* the pair's page stands without it */ });
  }

  /* ---------------------------------------------------------------- a word's page */
  function bindWordPage() {
    var root = q('#wd-root[data-words-page=word]');
    if (!root) return;
    var code = root.getAttribute('data-code'), gloss = root.getAttribute('data-gloss');
    // THE WAY BACK (a0.8.5, the UI review F2): "← Your words" when the word was opened from Your words, else the
    // page's own "← Italian"
    var back = q('[data-wd-back-pair]'), list = (root.getAttribute('data-pair-url') || '') + 'list';
    try {
      var from = document.referrer ? new URL(document.referrer) : null;
      if (back && from && from.origin === location.origin && from.pathname === list) {
        back.textContent = '← Your words';
        back.href = list + from.search;
      }
    } catch (e) { /* the page's own way back stays */ }
    drawWordSets(root, code, gloss);
    qa('[data-wl-forget]', root).forEach(function (b) {
      b.addEventListener('click', function () {
        forgetSheet(code, gloss, b.getAttribute('data-wl-forget'), b.getAttribute('data-unit') || null, function () {
          setTimeout(function () { location.reload(); }, 700);
        });
      });
    });
    qa('[data-wd-again]', root).forEach(function (b) {
      var line = b.closest('[data-wd-again-line]'), said = q('[data-wd-again-said]', line), was = said.textContent;
      var head = (q('.wd-head-word', root) || {}).textContent || line.getAttribute('data-key');
      b.addEventListener('click', function () {
        studyAgain(code, gloss, line.getAttribute('data-key'), head, b, function (on) {
          said.textContent = on ? 'learning · comes back: now · first in your next session' : was;
          b.hidden = on;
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
    // "See its words" of a set (the pair's page) opens the list filtered by it: ?topic=set:<id>
    try { st.topic = new URLSearchParams(location.search).get('topic') || ''; } catch (e) { /* old browser */ }
    var LIMIT = 50;
    // "FORGET ALL WORDS…" (a0.8.5): the pair's reset, a second door to it.  At the end of the search-and-filters row
    // on a computer, at the foot of the list (after Show more) on a phone and in the app, where the sticky bar has no
    // room.  The whole pair, whatever the filters; not drawn while the pair has no word at all.
    var forgetAll = node('button', 'wd-btn wl-danger wl-forget-all', 'Forget all words…');
    forgetAll.type = 'button';
    forgetAll.setAttribute('data-wl-forget-all', '');
    forgetAll.setAttribute('aria-haspopup', 'dialog');
    forgetAll.hidden = true;
    var footLine = node('p', 'wl-forget-all-line');
    more.parentNode.parentNode.insertBefore(footLine, more.parentNode.nextSibling);
    var resetsBox = node('div', 'wl-resets');
    resetsBox.setAttribute('data-wl-resets', '');
    listBox.parentNode.insertBefore(resetsBox, listBox);
    function placeForgetAll() {
      var bar = q('.wl-bar', root);
      if (layout === 'table') bar.appendChild(forgetAll); else footLine.appendChild(forgetAll);
      footLine.hidden = layout === 'table' || forgetAll.hidden;
    }
    function drawResets() {
      return getJ('/words/api/mine?' + pairQ(code, gloss)).then(function (m) {
        resetsBox.innerHTML = '';
        resetLine(resetsBox, code, gloss, m.resets, function () { load(false); drawResets(); });
      }, function () { /* the list stands without it */ });
    }
    forgetAll.addEventListener('click', function () {
      resetSheet(code, gloss, function () {
        // what is left: the words added by hand, waiting -- the search and the filters emptied so the list shows them
        st.q = ''; input.value = ''; st.stage = st.level = st.topic = ''; st.order = 'due';
        syncSelects();
        load(false);
        drawResets();
      }, 'list');
    });

    function phone() {
      var h = document.documentElement;
      return h.getAttribute('data-mode') === 'mobile' || h.hasAttribute('data-app') || matchMedia('(max-width: 640px)').matches;
    }
    var layout = phone() ? 'rows' : 'table';
    root.setAttribute('data-wl-layout', layout);

    function url(offset, keep) {
      var u = '/words/api/list?' + pairQ(code, gloss) + '&order=' + st.order + '&offset=' + offset + '&limit=' + (offset ? LIMIT : Math.max(LIMIT, keep || 0));
      if (st.q) u += '&q=' + encodeURIComponent(st.q);
      if (st.stage && st.stage !== 'forgotten') u += '&stage=' + encodeURIComponent(st.stage);
      if (st.level) u += '&level=' + encodeURIComponent(st.level);
      if (st.topic) u += '&topic=' + encodeURIComponent(st.topic);
      if (offset === 0 && !st.facets) u += '&facets=1';
      return u;
    }
    function load(append, keep) {
      if (st.busy) st.busy.abort();
      var ctl = window.AbortController ? new AbortController() : null;
      st.busy = ctl;
      var seq = ++st.seq;
      var offset = append ? st.rows.length : 0;
      root.setAttribute('aria-busy', 'true');
      return getJ(url(offset, keep), ctl && ctl.signal).then(function (d) {
        if (seq !== st.seq) return;
        st.busy = null;
        root.removeAttribute('aria-busy');
        st.rows = append ? st.rows.concat(d.rows) : d.rows;
        st.total = d.total; st.totalMeanings = d.total_meanings;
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
      // THE MEANINGS BESIDE THE WORDS (a0.8.5's look-and-use review): a word reviewed in two meanings is two rows, so
      // the line says both counts when they differ -- "12 words, 14 meanings"
      var mean = function (words, m) { return m && m !== words ? ', ' + plural(m, 'meaning') : ''; };
      var head = filtered ? plural(st.total, 'word') + mean(st.total, st.totalMeanings) + ' found, of ' + n(c.all)
                          : plural(c.all, 'word') + mean(c.all, c.meanings);
      var parts = [];
      if (c.studied) parts.push(n(c.studied) + ' studied');
      if (c.added) parts.push(n(c.added) + ' added and waiting');
      if (c.set) parts.push(n(c.set) + ' in your sets, not studied yet');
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
        // not where it would change nothing: learning on its first step and due now (a0.8.5's look-and-use review)
        if (r.kind === 'studied' && r.stage !== 'new' && !r.again && !r.again_moot) {
          // STUDY AGAIN beside Forget… (a0.8.5): a word studied, not new, not added and waiting, not already first
          var ag = node('button', 'wd-btn wd-small', 'Study again');
          ag.type = 'button';
          ag.setAttribute('data-wl-again', r.unit || r.key);
          ag.setAttribute('aria-label', 'Study ' + r.head + (r.unit ? ', ' + meaningOf(r) + ',' : '') + ' again: back to learning, first in your next session');
          ag.addEventListener('click', function () { studyAgain(code, gloss, r.unit || r.key, r.head, ag, function () { load(false); }); });
          cell.appendChild(ag);
          cell.appendChild(document.createTextNode(' '));
        }
        var f = node('button', 'wd-btn wd-small', 'Forget…');
        f.type = 'button';
        f.setAttribute('data-wl-row-forget', r.key);
        f.setAttribute('aria-label', 'Forget ' + r.head + (r.unit ? ', ' + meaningOf(r) : ''));
        if (r.unit) f.setAttribute('data-wl-row-forget-unit', r.unit);
        if (r.kind !== 'set') {
          f.addEventListener('click', function () { forgetSheet(code, gloss, r.key, r.unit || null, function () { load(false); }); });
          cell.appendChild(f);
        }
      }
      var ad = node('button', 'wd-btn wd-small', 'Add to a set…');
      ad.type = 'button';
      ad.setAttribute('data-wl-row-set', r.key);
      ad.setAttribute('aria-label', 'Add ' + r.head + ' to a set');
      ad.addEventListener('click', function () { setSheet(code, gloss, r.key, r.head, function () { load(false); }); });
      cell.appendChild(document.createTextNode(' '));
      cell.appendChild(ad);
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
    function isDue(r) { return r.kind === 'studied' && r.due_in != null && r.due_in <= 0; }
    /* ONE ROW PER UNIT (a0.8.5, the meanings brief H; wordstore.word_list's `per_unit`): a word reviewed in two units
       of meaning is two rows, each with its own meaning, stage, day and last answer, each opening the word's page;
       Study again and Forget… act on that unit.  A word of one unit is the row it always was. */
    function rowsOf(r) {
      var pu = r.per_unit || [];
      if (pu.length < 2) return [r];
      return pu.map(function (u) {
        return Object.assign({}, r, {unit: u.unit, meanings: u.meaning ? [u.meaning] : r.meanings, stage: u.stage,
                                     step: u.step, due: u.due, due_in: u.due_in, last: u.last, answers: u.answers,
                                     again: u.again, again_moot: u.again_moot, units: [u.unit]});
      });
    }
    function tableRow(r) {
      var tr = node('tr', 'wl-' + r.kind + (isDue(r) ? ' wl-is-due' : '') + (r.unit ? ' wl-unit' : ''));
      tr.setAttribute('data-wl-row', r.unit || r.key);
      var td = node('td', 'wl-word');
      var a = wordNode('a', r);
      a.href = href(r);
      a.setAttribute('aria-label', label(r));
      td.appendChild(a);
      tr.appendChild(td);
      if (st.sound) {
        var sd = node('td', 'wl-sound', r.sound || '');
        if (r.sound && r.sound_from) sd.appendChild(srcMark(r.sound_from));
        tr.appendChild(sd);
      }
      var m = node('td');
      m.appendChild(meaningNode('span', r));
      tr.appendChild(m);
      tr.appendChild(node('td', 'wl-far wl-st-' + r.stage, farSaid(r) + setsSaid(r)));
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
      var li = node('li', 'wl-' + r.kind + (isDue(r) ? ' wl-is-due' : '') + (r.unit ? ' wl-unit' : ''));
      li.setAttribute('data-wl-row', r.unit || r.key);
      var a = node('a', 'wl-row' + (dir === 'rtl' ? ' wl-rtl' : ''));
      a.href = href(r);
      a.setAttribute('aria-label', label(r));
      var one = node('span', 'wl-one');
      one.appendChild(wordNode('span', r));
      if (r.sound) {
        var s = node('span', 'wl-snd', r.sound); s.dir = 'ltr';
        if (r.sound_from) s.appendChild(srcMark(r.sound_from));
        one.appendChild(s);
      }
      one.appendChild(meaningNode('span', r));
      var two = node('span', 'wl-two');
      two.appendChild(node('span', 'wl-far wl-st-' + r.stage, farSaid(r) + setsSaid(r)));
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
        (added || st.rows).forEach(function (w) { rowsOf(w).forEach(function (r) { tb.appendChild(tableRow(r)); }); });
        t.hidden = !st.rows.length;
      } else {
        var ul = q('ul.wl-rows', listBox);
        if (!ul || !added) { listBox.innerHTML = ''; ul = node('ul', 'wl-rows'); ul.setAttribute('aria-label', 'Your words'); listBox.appendChild(ul); }
        (added || st.rows).forEach(function (w) { rowsOf(w).forEach(function (r) { ul.appendChild(phoneRow(r)); }); });
      }
      more.hidden = st.rows.length >= st.total || st.stage === 'forgotten';
      more.textContent = 'Show more (' + n(st.total - st.rows.length) + ' left)';
      forgetAll.hidden = !(st.counts && st.counts.all);
      placeForgetAll();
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
          var was = st.stage;
          if (name === 'order') st.order = s.value; else st[name] = s.value;
          syncSelects();
          // Forgotten recently is this page's own: the rows it hides need no new answer, but leaving it needs them
          if (name === 'stage' && (s.value === 'forgotten' || was === 'forgotten')) {
            showForgotten();
            if (s.value === 'forgotten') return;
          }
          load(false);
        });
        l.appendChild(s);
        wrap.appendChild(l);
      }
      sel('stage', 'How far', [['', 'Every stage'], ['new', 'New'], ['learning', 'Learning'], ['young', 'Young'],
                               ['mature', 'Mature'], ['known', 'Known (placement test)']].concat(
                               st.forgotten || st.stage === 'forgotten' ? [['forgotten', 'Forgotten recently']] : []), st.stage);
      sel('level', 'Level', [['', 'Every level']].concat((f.levels || []).map(function (x) { return [String(x), 'Level ' + x]; })), st.level);
      // a set of your own is a topic here too, named as yours (a0.8.4)
      sel('topic', 'Topic', [['', 'Every topic']].concat((f.topics || []).map(function (t) { return [t.topic, t.own_set ? t.name + ' (your set)' : t.name]; })), st.topic);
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

    /* FORGOTTEN RECENTLY, REACHED FROM THE TOP (a0.8.5, the UI review B2): it was after every row and Show more, so
       never seen with a few hundred words.  Now a How far choice -- it shows that section alone -- and a line under
       the counts, "1 word forgotten recently · Show it", that chooses it */
    var fLine = q('[data-wl-forgotten-line]', root);
    if (!fLine) {
      // a page drawn by an older Parseh (a device's cached copy) with this script: the line is made here
      fLine = node('p', 'wl-forgotten-line');
      fLine.setAttribute('data-wl-forgotten-line', '');
      fLine.hidden = true;
      saidEl.parentNode.insertBefore(fLine, saidEl.nextSibling);
    }
    function showForgotten() {
      var only = st.stage === 'forgotten';
      root.classList.toggle('wl-only-forgotten', only);
      listBox.hidden = only;
      if (only) more.hidden = true;
      var k = st.forgotten || 0;
      fLine.innerHTML = '';
      fLine.hidden = !k || only;
      if (k && !only) {
        fLine.appendChild(document.createTextNode(plural(k, 'word') + ' forgotten recently · '));
        var b = node('button', 'wl-link', k === 1 ? 'Show it' : 'Show them');
        b.type = 'button';
        b.addEventListener('click', function () {
          st.stage = 'forgotten'; drawFilters(); syncSelects(); showForgotten();
          var sec = q('[data-wl-forgotten]', root);
          if (sec && sec.scrollIntoView) sec.scrollIntoView({block: 'start'});
        });
        fLine.appendChild(b);
      }
    }
    function drawForgotten(list) {
      var sec = q('[data-wl-forgotten]', root), ul = q('[data-wl-forgotten-list]', root);
      var had = st.forgotten;
      st.forgotten = list.length;
      if (!list.length && st.stage === 'forgotten') st.stage = '';
      if (!!had !== !!st.forgotten) drawFilters();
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
      showForgotten();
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
    // on the way down: body.barhidden), and below the app's bar in the app mode (lib/appbar.js: it sticks at the top)
    var topT = 0;
    function placeBar() {
      var top = 0;
      qa('.parseh-bar, .dk-bar').forEach(function (b) {
        var cs = getComputedStyle(b);
        if (cs.display === 'none' || (cs.position !== 'sticky' && cs.position !== 'fixed')) return;
        var r = b.getBoundingClientRect();
        if (r.height && r.bottom > top) top = Math.max(0, r.bottom);
      });
      root.style.setProperty('--wl-top', top + 'px');
      // the table's headers stick under the search bar (a0.8.5, the UI review C1)
      var bar = q('.wl-bar', root);
      if (bar) root.style.setProperty('--wl-bar-h', Math.round(bar.getBoundingClientRect().height) + 'px');
    }
    window.addEventListener('scroll', function () { cancelAnimationFrame(topT); topT = requestAnimationFrame(placeBar); }, {passive: true});
    new MutationObserver(function () { setTimeout(placeBar, 200); }).observe(document.body, {attributes: true, attributeFilter: ['class']});
    placeBar();
    drawFilters();
    load(false);
    drawResets();
    return {reload: function () { return load(false); }, state: st,
            // a sync changed the pair's words: the same search, filters and length of list, over what is here now
            follow: function () { st.facets = null; load(false, st.rows.length); drawResets(); }};
  }

  var list = null;
  function start() {
    var root = q('#wl-root[data-wl-page=list]');
    if (root) {
      list = List(root);
      Parseh.follow('words&' + pairQ(root.getAttribute('data-code'), root.getAttribute('data-gloss')), list.follow,
                    function () { return document.querySelector('.wd-sheet-back') || Parseh.typing(root); });
    }
    drawMine();
    bindWordPage();
  }
  window.ParsehWordList = {
    resetSheet: function (code, gloss, done, from) { return resetSheet(code, gloss, done, from); },
    forgetSheet: forgetSheet, bringBack: bringBack, drawMine: drawMine,
    setSheet: setSheet, setChooser: setChooser, setsOf: setsOf, cramSheet: cramSheet,
    list: function () { return list; }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start); else start();
})();

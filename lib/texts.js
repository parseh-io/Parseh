/* SPDX-License-Identifier: GPL-3.0-or-later
   THE TEXTS SHELF's page (a0.8.7, part B; docs/texts.md, lib/textspage.py).  One page for the shelf and for one
   text, in a computer's browser, another device's browser and the app.  Everything is drawn with textContent: a
   text pasted is never markup.  A gloss this install cannot make is sent to a computer of yours (lib/jobs.js), and
   the glosses come back by sync: the page asks again until they are here. */
(function () {
  'use strict';
  var C = window.TEXTS || {};
  var root = document.getElementById('tx');
  var VIEW_KEY = 'parseh_texts_view';

  function el(tag, cls, text, attrs) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    for (var k in (attrs || {})) n.setAttribute(k, attrs[k]);
    return n;
  }
  function btn(text, cls, title, fn) {
    var b = el('button', cls, text, {type: 'button'});
    if (title) b.title = title;
    b.addEventListener('click', fn);
    return b;
  }
  function langOf(code, variety) {
    for (var i = 0; i < C.langs.length; i++)
      if (C.langs[i].code === code && (C.langs[i].variety || null) === (variety || null)) return C.langs[i];
    return {code: code, variety: variety || null, name: code, dir: 'ltr'};
  }
  function glossName(code) {
    for (var i = 0; i < C.glosses.length; i++) if (C.glosses[i].code === code) return C.glosses[i].name;
    return code;
  }
  function getJSON(url) {
    return fetch(url, {cache: 'no-store'}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: 'the server answered ' + r.status}; });
    });
  }
  function post(url, body) {
    return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'the server answered ' + r.status}; }); });
  }
  function langSelect(code, variety) {
    var s = el('select', 'tx-lang', null, {'aria-label': 'the language of the text'});
    C.langs.forEach(function (L) {
      var o = el('option', null, L.name);
      o.value = L.code + (L.variety ? '.' + L.variety : '');
      if (L.code === code && (L.variety || null) === (variety || null)) o.selected = true;
      s.appendChild(o);
    });
    return s;
  }
  function glossSelect(code) {
    var s = el('select', 'tx-gloss', null, {'aria-label': 'the language it is glossed in'});
    C.glosses.forEach(function (G) {
      var o = el('option', null, G.name);
      o.value = G.code;
      if (G.code === code) o.selected = true;
      s.appendChild(o);
    });
    return s;
  }
  function split(v) { var i = v.indexOf('.'); return i < 0 ? [v, null] : [v.slice(0, i), v.slice(i + 1)]; }

  /* ---- sending, and the line that says how far it is */
  function lentLine(v) {
    if (!v) return '';
    var who = v.taken_by_name ? ' on ' + v.taken_by_name : '';
    return v.state === 'done' ? 'Glossed' + who + '. The glosses come here when this device syncs.'
      : v.state === 'failed' ? 'It could not be glossed' + who + ': ' + (v.reason || v.say || '')
      : v.state === 'cancelled' ? 'The job was taken back: choose where it runs, and press again.'
      : window.ParsehJobs && ParsehJobs.said ? ParsehJobs.said(v, 'Glossing') : 'Sent: ' + (v.say || v.state);
  }
  // WHERE A GLOSS RUNS (a0.8.8, lib/jobs.js): chosen beside the button, before the press
  var WHERE = null;
  function whereRow(args) {
    var host = el('div', 'tx-where');
    WHERE = window.Parseh && Parseh.where ? Parseh.where(host, {kind: 'gloss', args: args}) : null;
    return host;
  }
  function placeHash() { var p = WHERE && WHERE.place(); return p ? '=' + encodeURIComponent(p) : ''; }
  function hereSaid() { var a = WHERE && WHERE.answer(); return a && a.here ? a.here.label : 'this computer'; }
  // `at`: the place chosen on the page before, where the text was kept
  var WORKING = false;
  function gloss(folder, id, again, line, then, at) {
    WORKING = true;
    var over = then;
    then = function (j) { WORKING = false; return over && over(j); };
    var to = at || (WHERE && WHERE.place());
    line.textContent = to && to !== 'here' ? 'Sending to ' + (!at && WHERE.name() || 'the computer chosen') + '…' : again ? 'Glossing again…' : 'Asking how to gloss it…';
    var opts = {method: 'POST', headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(Object.assign({folder: folder, id: id, again: !!again}, to ? {send_to: to} : {}))};
    var go = Parseh.lend('/texts/api/gloss', opts, {defer: true});
    return go.then(function (r) { return r.json(); }).then(function (k) {
      if (k.ok && k.task) return followTask(k.task, line, then);
      if (k.ok && k.done) { line.textContent = 'Every sentence is glossed already.'; return then(); }
      if (k.ok && k.job) return followJob(k.job, line, then);
      WORKING = false;
      line.textContent = k.error || 'It was not glossed.';
    }).catch(function (e) { WORKING = false; line.textContent = 'It was not glossed: ' + e; });
  }
  // an answer that does not come (the network gone for a moment) is asked for again, never the end of the following
  var RETRY = 4000;
  function followTask(tid, line, then) {
    getJSON('/texts/api/task?id=' + encodeURIComponent(tid)).then(function (j) {
      var t = j.task || {};
      line.textContent = t.total ? 'Glossing on ' + hereSaid() + ' — ' + (t.done || 0) + ' of ' + t.total + ' sentences' : (t.line || 'Starting on ' + hereSaid() + '…');
      if (t.state === 'running' || t.state === 'waiting' || !t.state) setTimeout(function () { followTask(tid, line, then); }, 800);
      else { line.textContent = t.state === 'done' ? '' : (t.error || t.line || t.state); if (then) then(); }
    }, function () { setTimeout(function () { followTask(tid, line, then); }, RETRY); });
  }
  function followJob(v, line, then) {
    line.textContent = lentLine(v);
    if (v.state === 'waiting' || v.state === 'taken')
      setTimeout(function () {
        getJSON('/__jobs/state?id=' + encodeURIComponent(v.id)).then(function (j) { followJob(j.id ? j : v, line, then); },
                                                                     function () { followJob(v, line, then); });
      }, 2000);
    else if (v.state === 'done' && then) waitSynced(then);
    else WORKING = false;
  }
  function waitSynced(then) {                  // the records come by sync: ask again until they are here
    var n = 0;
    (function again() {
      getJSON('/texts/api/text?folder=' + encodeURIComponent(C.folder) + '&id=' + encodeURIComponent(C.id))
        .then(function (j) {
          if (j.ok && j.glossed >= j.count) return then(j);
          if (++n < 60) setTimeout(again, 5000);
          else then(j);
        }, function () { if (++n < 60) setTimeout(again, RETRY); });
    })();
  }

  /* ---- the shelf */
  function shelf() {
    root.textContent = '';
    root.appendChild(el('h1', 'm-h1', 'Texts'));
    root.appendChild(el('p', 'm-tagline', 'Paste something short — a message, a paragraph, a news item — and Parseh glosses it' +
      (C.app ? ' on a computer of yours.' : '.')));
    var box = el('section', 'tx-new', null, {'aria-label': 'a new text'});
    var ta = el('textarea', 'tx-paste', null, {dir: 'auto', rows: '6', 'aria-label': 'the text', placeholder: 'Paste or type the text here'});
    var first = (C.langs.filter(function (L) { return L.code !== C.gloss && !L.variety; })[0] || {code: 'en'}).code;
    var lang = langSelect(first, null), gl = glossSelect(C.gloss), chosen = false, token = null;
    lang.addEventListener('change', function () { chosen = true; say(); });
    var guessed = el('span', 'tx-guessed');
    var line = el('p', 'tx-line', null, {role: 'status'});
    var keep = btn('Keep it and gloss it', 'tx-go', 'keep the text on the Texts shelf and gloss it', function () {
      var v = split(lang.value);
      if (!ta.value.trim()) { line.textContent = 'There is no text to keep yet.'; return; }
      if (v[0] === gl.value) { line.textContent = 'A text is glossed in another language than its own.'; return; }
      keep.disabled = true;
      post('/texts/api/new', {text: ta.value, code: v[0], variety: v[1], gloss: gl.value}).then(function (k) {
        keep.disabled = false;
        if (!k.ok) { line.textContent = k.error || 'It was not kept.'; return; }
        function go() { location.href = '/texts/' + k.text.folder + '/' + k.text.id + '/#gloss' + placeHash(); }
        // what was shared is used: no page offers it as an answer any more
        if (token) post('/__answers/' + token + '/claim', {}).then(go, go); else go();
      });
    });
    var t = null, asked = lang.value + '>' + gl.value;
    function say() {
      var L = langOf.apply(null, split(lang.value));
      guessed.textContent = chosen ? '' : ta.value.trim() ? 'guessed: ' + L.name + ' — change it if it is wrong' : '';
      ta.setAttribute('data-lang', L.code);
      var pair = lang.value + '>' + gl.value;
      if (WHERE && pair !== asked) WHERE.refresh();            // another pair: what each computer has for it
      asked = pair;
    }
    ta.addEventListener('input', function () {
      clearTimeout(t);
      t = setTimeout(function () {
        if (chosen || !ta.value.trim()) return say();
        post('/texts/api/guess', {text: ta.value}).then(function (k) {
          if (k.ok && k.code && !chosen) { lang.value = k.code; if (gl.value === k.code) gl.value = k.code === 'en' ? 'it' : 'en'; }
          say();
        });
      }, 300);
    });
    var row = el('div', 'tx-row');
    var l1 = el('label', null, 'In '); l1.appendChild(lang);
    var l2 = el('label', null, ' glossed in '); l2.appendChild(gl);
    row.appendChild(l1); row.appendChild(l2); row.appendChild(guessed);
    box.appendChild(ta); box.appendChild(row);
    box.appendChild(whereRow(function () { var v = split(lang.value); return {surface: 'text', code: v[0], variety: v[1], gloss: gl.value}; }));
    gl.addEventListener('change', say);
    box.appendChild(keep); box.appendChild(line);
    root.appendChild(box);
    shared();
    // A TEXT SHARED TO THE APP (a0.8.11; lib/answers.py's "Read it in Texts"): in the box, its language guessed, for the
    // person to see before it is kept; until then it stays with what was shared
    function shared() {
      var m = /[?&]shared=([0-9a-f]{24})(?:&|$)/.exec(location.search);
      if (!m) return;
      getJSON('/__answers/' + m[1]).then(function (k) {
        if (!k.ok) { line.textContent = k.error || 'The text shared to Parseh is not here any more.'; return; }
        token = k.token;
        ta.value = k.text;
        ta.dispatchEvent(new Event('input'));
        line.textContent = 'Shared to Parseh. Keep it here, and it is glossed.';
      }, function () { line.textContent = 'The text shared to Parseh could not be read.'; });
    }
    var list = el('section', 'tx-list', null, {'aria-label': 'the texts kept'});
    root.appendChild(list);
    fill(list);
    Parseh.follow('texts', function () { fill(list); }, function () { return false; });   // the list only: what is typed above stays
  }
  function fill(list) {
    getJSON('/texts/api/list').then(function (j) {
      list.textContent = '';
      if (!j.ok || !j.texts.length) { list.appendChild(el('p', 'm-empty', 'No text is kept yet.')); return; }
      j.texts.forEach(function (x) {
        var a = el('a', 'tx-card', null, {href: '/texts/' + x.folder + '/' + x.id + '/'});
        a.appendChild(el('span', 'tx-card-title', x.title, {'data-lang': x.code, dir: 'auto'}));
        a.appendChild(el('span', 'tx-card-meta', x.lang + ' → ' + glossName(x.gloss) + ' · ' +
          (x.glossed >= x.count ? x.count + ' sentence' + (x.count === 1 ? '' : 's') + ', glossed'
                                : x.glossed + ' of ' + x.count + ' sentences glossed')));
        list.appendChild(a);
      });
    });
  }

  /* ---- one text */
  function view() {
    var mode = (localStorage.getItem(VIEW_KEY) === 'side') ? 'side' : 'rows';
    getJSON('/texts/api/text?folder=' + encodeURIComponent(C.folder) + '&id=' + encodeURIComponent(C.id)).then(function (j) {
      if (!j.ok) { root.textContent = ''; root.appendChild(el('p', 'm-empty', 'This text is not here (it may have been deleted).'));
                   root.appendChild(el('a', null, 'Back to the texts', {href: '/texts/'})); return; }
      draw(j);
    });
    function draw(j) {
      var t = Object.assign({}, j.text, {lang: j.lang}), L = langOf(t.code, t.variety);
      root.textContent = '';
      root.appendChild(el('a', 'tx-back', '← Texts', {href: '/texts/'}));
      root.appendChild(el('h1', 'm-h1 tx-title', t.title, {'data-lang': t.code, dir: 'auto'}));
      root.appendChild(el('p', 'tx-meta', L.name + ' → ' + glossName(t.gloss) + ' · ' + j.glossed + ' of ' + j.count + ' sentences glossed'));
      var bar = el('div', 'tx-tools');
      var line = el('p', 'tx-line', null, {role: 'status'});
      var rows = btn('Rows', 'tx-mode', 'each chunk over its gloss, as the player shows captions', function () { setMode('rows'); });
      var side = btn('Side by side', 'tx-mode', 'the chunks in one column, their glosses in the other', function () { setMode('side'); });
      rows.setAttribute('aria-pressed', mode === 'rows'); side.setAttribute('aria-pressed', mode === 'side');
      bar.appendChild(rows); bar.appendChild(side);
      if (j.glossed < j.count)
        bar.appendChild(btn('Gloss it', 'tx-go', 'gloss the sentences not glossed yet, where it is chosen below',
                            function () { gloss(t.folder, t.id, false, line, view); }));
      if (j.again)
        bar.appendChild(btn('Gloss again (' + j.again + ')', 'tx-again',
          'this computer could now gloss ' + j.again + ' sentence' + (j.again === 1 ? '' : 's') + ' better than when they were glossed',
          function () { gloss(t.folder, t.id, true, line, view); }));
      if (j.glossed && window.ParsehReview)
        bar.appendChild(btn('Have an AI assistant review the glosses…', null, 'prepare a folder of the glosses Parseh wrote, for an AI assistant of yours to correct: only the doubtful ones, or more', function () {
          review(t, null);
        }));
      if (j.glossed && j.count > 1 && window.ParsehReview)
        bar.appendChild(btn('Review a part…', 'tx-part', 'choose some sentences of this text, and have an AI assistant review the glosses of those alone', function () { pickPart(t); }));
      bar.appendChild(btn('Make it a book…', null, 'open Add a book with this text as its first chapter; the text stays here', function () {
        try {
          sessionStorage.setItem('parseh_book_from_text', JSON.stringify({lang: t.code, variety: t.variety || '', gloss: t.gloss,
                                                                           title: t.title, text: t.text}));
        } catch (e) {}
        location.href = '/books/add/?path=new&from=text';
      }));
      bar.appendChild(langChange(t, line));
      bar.appendChild(deleter(t, line));
      root.appendChild(bar);
      if (j.glossed < j.count || j.again)
        root.appendChild(whereRow({surface: 'text', code: t.code, variety: t.variety || null, gloss: t.gloss}));
      else WHERE = null;
      if (j.made_on) root.appendChild(el('p', 'tx-note tx-made', 'Glossed on ' + j.made_on + '.'));
      root.appendChild(line);
      var body = el('div', 'tx-body tx-' + mode);
      j.paras.forEach(function (para) {
        var p = el('div', 'tx-para');
        para.forEach(function (x) { p.appendChild(sentence(x, t, L)); });
        body.appendChild(p);
      });
      root.appendChild(body);
      marks();
      var lid = window.ParsehLater && ParsehLater.fromHash();
      if (lid) {                                     // opened from Review later's ▶: that chunk, open and in view
        var at = body.querySelector('.tx-c[data-later="' + (window.CSS && CSS.escape ? CSS.escape(lid) : lid) + '"]');
        if (at) { at.scrollIntoView({block: 'center'}); at.click(); }
      }
      if (/^#gloss(=|$)/.test(location.hash) && j.glossed < j.count) {
        var at = decodeURIComponent(location.hash.slice(7));
        history.replaceState(null, '', location.pathname);
        gloss(t.folder, t.id, false, line, view, at);
      }
    }
    function setMode(m) { localStorage.setItem(VIEW_KEY, m); mode = m; view(); }
    function review(t, part) {
      ParsehReview.open({url: function (w) { return '/texts/api/review/' + w; }, body: {folder: t.folder, id: t.id}, part: part, after: view});
    }
    /* A PART OF THE TEXT FOR THE REVIEW (a0.8.11), as a stretch of a book: the first sentence is tapped and the last, in
       either order; a further tap begins again.  While it is chosen a tap opens no chunk's sheet. */
    function pickPart(t) {
      closeSheets();
      var ss = Array.prototype.slice.call(root.querySelectorAll('.tx-s')), a = -1, b = -1, back = null;
      var bar = el('div', 'tx-pick', null, {role: 'group', 'aria-label': 'the part to review'});
      var say = el('span', 'tx-pick-say', null, {role: 'status'});
      var go = btn('Review this part…', 'tx-go', null, function () { var p = {first: a, last: b}; end(); review(t, p); });
      bar.appendChild(say); bar.appendChild(go); bar.appendChild(btn('Cancel', null, 'choose no part', end));
      root.appendChild(bar);
      root.classList.add('tx-picking');
      if (window.ParsehPage && ParsehPage.pushBack) back = ParsehPage.pushBack(function () { back = null; end(); return true; });
      ss.forEach(function (s) { s.setAttribute('tabindex', '0'); s.setAttribute('role', 'button'); });
      root.addEventListener('click', tap, true);
      root.addEventListener('keydown', key, true);
      draw();
      function tap(e) {
        var i = ss.indexOf(e.target.closest('.tx-s'));
        if (i < 0) return;
        e.preventDefault(); e.stopPropagation();
        if (a < 0 || a !== b) a = b = i; else { b = Math.max(a, i); a = Math.min(a, i); }
        draw();
      }
      function key(e) {
        if (e.key === 'Escape') end();
        else if ((e.key === 'Enter' || e.key === ' ') && ss.indexOf(e.target) >= 0) tap(e);
      }
      function draw() {
        go.disabled = a < 0;
        say.textContent = a < 0 ? 'Tap the first sentence of the part, then the last.' : a === b ?
          'Sentence ' + (a + 1) + ' of ' + ss.length + '. Tap another to go as far as it.' :
          'Sentences ' + (a + 1) + ' to ' + (b + 1) + ' of ' + ss.length + '.';
        ss.forEach(function (s, i) { s.setAttribute('aria-pressed', String(i >= a && i <= b && a >= 0)); });
      }
      function end() {
        if (back && ParsehPage.popBack) ParsehPage.popBack(back);
        back = null;
        root.removeEventListener('click', tap, true);
        root.removeEventListener('keydown', key, true);
        root.classList.remove('tx-picking');
        bar.remove();
        ss.forEach(function (s) { ['tabindex', 'role', 'aria-pressed'].forEach(function (k) { s.removeAttribute(k); }); });
      }
    }
  }
  function sentence(x, t, L) {
    var s = el('div', 'tx-s');
    var r = x.record || {};
    if (r.translation && r.translation.text)
      s.appendChild(el('p', 'tx-tl', r.translation.text, {title: 'the sentence translated by ' + r.translation.by}));
    if (!r.chunks || !r.chunks.length) {
      s.appendChild(el('p', 'tx-plain', x.s, {'data-lang': t.code, dir: L.dir}));
      s.appendChild(el('p', 'tx-note', 'not glossed yet'));
      return s;
    }
    var cs = el('div', 'tx-chunks', null, {dir: L.dir});
    var sheet = el('div', 'tx-sheet');
    sheet.hidden = true;
    var from = 0;                    // each chunk's place in its sentence (UTF-16), found in order after the one before
    r.chunks.forEach(function (c, j) {
      var at = c.fa ? x.s.indexOf(c.fa, from) : -1;
      if (at >= 0) from = at + c.fa.length;
      var d = el('span', 'tx-c' + ((c.unsure || []).length ? ' tx-doubt' : ''), null, {tabindex: '0', role: 'button'});
      var rec = laterRecord(t, x, r, c, j);
      if (rec) d.setAttribute('data-later', rec.id);
      d.addEventListener('click', function (e) { chunkSheet(sheet, d, c, rec, t, {sentence: x.s, at: at, tapped: tappedAt(d, e)}); });
      d.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); d.click(); } });
      d.appendChild(el('span', 'tx-fa', c.fa, {'data-lang': t.code}));
      if (c.tr) d.appendChild(el('span', 'tx-tr', c.tr, {dir: 'ltr'}));   // Latin letters, whatever the text's own direction
      d.appendChild(el('span', 'tx-en', c.en || '', {dir: 'auto'}));
      if ((c.unsure || []).length) d.title = 'Parseh is not sure of this gloss: ' + c.unsure.join('; ');
      cs.appendChild(d);
    });
    s.appendChild(cs);
    s.appendChild(sheet);
    var made = r.made || {};
    if (r.by === 'parseh' && (made.levels || []).indexOf('translator') < 0)
      s.appendChild(el('p', 'tx-note', 'glossed with ' + ((made.said || []).length ? made.said.join(', ') : 'the dictionaries') +
        ' and no translator' + (x.better ? ' — Gloss again can do better now' : '')));
    else if (x.better) s.appendChild(el('p', 'tx-note', 'glossed by an older Parseh — Gloss again can do better now'));
    return s;
  }
  /* A CHUNK'S SHEET: the chunk and its gloss, and what may be done with it -- each its own button.  Review later keeps
     a flag of kind `text` (lib/later.js).  ADD TO YOUR WORDS IS A WORD'S (a0.8.11): each word's row has its own, the
     word tapped marked among them, and a chunk of several words goes whole by a button that says so; each opens the
     Words door's Add a word on it (/words/<pair>/#add=). */
  // where in the chunk the finger came down, in UTF-16 units of its text; -1 where not on it (its gloss, a key)
  function tappedAt(d, e) {
    var fa = d.querySelector('.tx-fa'), x = e.clientX, y = e.clientY, n = null, k = -1;
    if (!fa || !fa.contains(e.target)) return -1;
    if (document.caretPositionFromPoint) { var p = document.caretPositionFromPoint(x, y); if (p) { n = p.offsetNode; k = p.offset; } }
    else if (document.caretRangeFromPoint) { var r = document.caretRangeFromPoint(x, y); if (r) { n = r.startContainer; k = r.startOffset; } }
    if (!n || n.nodeType !== 3 || !fa.contains(n)) return -1;
    // a caret stands BETWEEN two letters: the letter under the finger is the one whose box holds it
    for (var i = Math.max(0, k - 1); i <= k && i < n.length; i++) {
      var g = document.createRange(); g.setStart(n, i); g.setEnd(n, i + 1);
      var b = g.getBoundingClientRect();
      if (x >= b.left && x <= b.right) return i;
    }
    return -1;
  }
  function addWord(t, text, label, title) {
    return el('a', 'tx-btn tx-words', label, {href: '/words/' + t.code + '-' + t.gloss + '/#add=' + encodeURIComponent(text), title: title});
  }
  function laterRecord(t, x, r, c, j) {
    if (!window.ParsehLater || !x.h) return null;
    try {
      return ParsehLater.record({kind: 'text', ref: '/texts/' + t.folder + '/' + t.id + '/', lang: t.code, glossLang: t.gloss,
        title: t.title, h: x.h, j: j, text: c.fa, kana: c.kana, tr: c.tr, en: c.en, sentence: x.s,
        sentenceEn: r.translation && r.translation.text});
    } catch (e) { return null; }
  }
  function marks() {
    if (!window.ParsehLater) return;
    Array.prototype.forEach.call(document.querySelectorAll('.tx-c[data-later]'), function (d) {
      d.classList.toggle('tx-marked', ParsehLater.has(d.getAttribute('data-later')));
    });
  }
  if (window.ParsehLater) {
    ParsehLater.ready().then(marks);
    ParsehLater.on('change', marks);
  }
  var backFn = null;                   // the app's Back closes an open sheet first (docs/app.md, ParsehPage.pushBack)
  function closeSheets() {
    Array.prototype.forEach.call(document.querySelectorAll('.tx-c.tx-on'), function (o) { o.classList.remove('tx-on'); });
    Array.prototype.forEach.call(document.querySelectorAll('.tx-sheet'), function (o) { o.hidden = true; });
    if (backFn && window.ParsehPage && ParsehPage.popBack) ParsehPage.popBack(backFn);
    backFn = null;
  }
  // a vocabulary line in the books' macros, drawn as the reader draws it (lib/vocline.js); one it cannot read, as plain
  // words
  function vocHtml(line, lang) {
    var V = window.ParsehVocline, d = document.createElement('div');
    try { if (V && lang && V.isMacro(line)) return V.render(line, lang); } catch (_e) {
      try { line = V.flatten(line, lang); } catch (_f) {} }
    d.textContent = line;
    return d.innerHTML;
  }
  function chunkSheet(sheet, d, c, rec, t, where) {
    var open = !sheet.hidden && sheet.getAttribute('data-for') === (rec ? rec.id : c.fa);
    closeSheets();
    if (open) return;
    if (window.ParsehPage && ParsehPage.pushBack)
      backFn = ParsehPage.pushBack(function () { backFn = null; closeSheets(); return true; });
    d.classList.add('tx-on');
    sheet.textContent = '';
    sheet.setAttribute('data-for', rec ? rec.id : c.fa);
    var head = el('p', 'tx-sh-h');
    head.appendChild(el('span', 'tx-fa', c.fa, {'data-lang': t.code, dir: 'auto'}));
    if (c.en) head.appendChild(el('span', 'tx-sh-en', ' — ' + c.en, {dir: 'auto'}));
    sheet.appendChild(head);
    // its vocabulary line, as the reader draws it, and why Parseh was not sure: a hover title says nothing to a finger
    if (c.voc) {
      var voc = el('p', 'tx-sh-voc');
      voc.innerHTML = vocHtml(c.voc, t.lang);
      sheet.appendChild(voc);
    }
    if ((c.unsure || []).length)
      sheet.appendChild(el('p', 'tx-sh-why', 'Parseh is not sure of this gloss: ' + c.unsure.join('; ') + '.'));
    var acts = el('div', 'tx-sh-acts');
    if (rec) {
      var on = ParsehLater.has(rec.id);
      var lb = btn(on ? '✓ Marked to review later' : 'Review later', 'tx-later',
        on ? 'take this chunk off Review later' : 'keep this chunk on Review later, to come back to', function () {
          lb.disabled = true;
          ParsehLater.toggle(rec).then(function (now) {
            lb.textContent = now ? '✓ Marked to review later' : 'Review later';
            lb.title = now ? 'take this chunk off Review later' : 'keep this chunk on Review later, to come back to';
            lb.disabled = false;
            marks();
          }, function () { lb.disabled = false; });
        });
      acts.appendChild(lb);
    }
    sheet.appendChild(acts);
    // A ROW A WORD: Add to your words, and OPEN IN THE DICTIONARY (a0.8.7, lib/dictlink.js) as in the readers, with the
    // sentence and the word's place there; a whole chunk is no word of any dictionary
    if (c.fa) {
      var ws = el('div', 'tx-sh-words');
      sheet.appendChild(ws);
      var ask = '/texts/api/words?code=' + encodeURIComponent(t.code) + '&variety=' + encodeURIComponent(t.variety || '') +
        '&chunk=' + encodeURIComponent(c.fa), read = [];
      getJSON(ask).then(function (j) { return j.words || []; }, function () { return []; })
        .then(function (words) {
          if (!words.length) words = [c.fa];             // not answered: the chunk, as it is
          var s = where.sentence || '', D = window.ParsehDictLink, in_ = 0;
          var places = D ? D.seek(s, words, where.at >= 0 ? where.at : 0) : [];
          words.forEach(function (w, i) {
            var row = el('div', 'tx-sh-word'), at = c.fa.indexOf(w, in_);
            if (at >= 0) in_ = at + w.length;
            if (words.length > 1 && at >= 0 && where.tapped >= at && where.tapped < in_) {
              row.classList.add('tx-tapped');
              row.setAttribute('aria-current', 'true');
            }
            var said = el('span', 'tx-sh-said');
            said.appendChild(el('span', 'tx-fa', w, {'data-lang': t.code, dir: 'auto'}));
            row.appendChild(said);
            read.push({el: said, word: w});
            row.appendChild(addWord(t, w, 'Add to your words', 'open the Words door on this word, to add it to the words you study'));
            if (D) row.appendChild(D.el({code: t.code, word: w, sentence: s, at: places[i], variety: t.variety || ''}));
            ws.appendChild(row);
          });
          if (words.length > 1)
            acts.appendChild(addWord(t, c.fa, 'Add the whole chunk to your words', 'open the Words door on all of these words together, as one expression'));
          // how each is read in this sentence (lib/readhere.py), put beside it when it is known
          if (s && window.ParsehChoice && ParsehChoice.readHere) ParsehChoice.readHere(read, function () { return getJSON(ask + '&sentence=' + encodeURIComponent(s)); });
        });
    }
    sheet.hidden = false;
  }
  function langChange(t, line) {
    var wrap = el('span', 'tx-change');
    var open = btn('Change the language…', null, 'the text is in another language, or should be glossed in another', function () {
      wrap.textContent = '';
      var lang = langSelect(t.code, t.variety), gl = glossSelect(t.gloss);
      wrap.appendChild(lang); wrap.appendChild(document.createTextNode(' → ')); wrap.appendChild(gl);
      wrap.appendChild(btn('Change it', 'tx-go', 'recut the sentences in that language and gloss them', function () {
        var v = split(lang.value);
        if (v[0] === gl.value) { line.textContent = 'A text is glossed in another language than its own.'; return; }
        post('/texts/api/change', {folder: t.folder, id: t.id, code: v[0], variety: v[1], gloss: gl.value}).then(function (k) {
          if (!k.ok) { line.textContent = k.error || 'It was not changed.'; return; }
          location.href = '/texts/' + k.text.folder + '/' + k.text.id + '/#gloss' + placeHash();
        });
      }));
      wrap.appendChild(btn('Keep it', null, 'leave the language as it is', function () { view(); }));
    });
    wrap.appendChild(open);
    return wrap;
  }
  function deleter(t, line) {
    var wrap = el('span', 'tx-delete');
    wrap.appendChild(btn('Delete…', null, 'delete this text from the Texts shelf, on every device', function () {
      wrap.textContent = '';
      wrap.appendChild(el('span', null, 'Delete this text on every device? '));
      wrap.appendChild(btn('Delete it', 'tx-danger', 'the text goes; a sentence a dictionary entry also has stays', function () {
        post('/texts/api/delete', {folder: t.folder, id: t.id}).then(function (k) {
          if (k.ok) location.href = '/texts/';
          else line.textContent = k.error || 'It was not deleted.';
        });
      }));
      wrap.appendChild(btn('Keep it', null, 'do not delete it', function () { view(); }));
    }));
    return wrap;
  }

  // back from the background (the app, docs/app.md onResume): sync or a job may have brought glosses meanwhile
  function busy() {                              // a chunk's sheet, a question or a choice open, or a glossing whose progress is said here
    return WORKING || document.querySelector('.tx-pick, .tx-sheet:not([hidden]), .tx-change select, .tx-delete .tx-danger, [aria-modal=true]');
  }
  window.addEventListener('parseh:resume', function () { if (C.id && !busy()) view(); });
  if (C.id) { view(); Parseh.follow('texts', view, busy); } else shelf();
})();

// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — A DECK'S PAGE ON THE DEVICE (a0.7.1, 3C; docs/app-ui.md, "The exercise form and the deck pages").

   Loaded IN THE APP MODE ONLY, after static/decks.js, by the deck page's own loader (templates/deck.html): with the
   app mode off it is never asked for and the page is a0.7.0's.  It draws the device layout on the kit (lib/devkit.js)
   and does everything through the deck's own API and decks.js's helpers (call, deckApi, formPreview, uploads,
   deckFromPage, applyChainExtras, editDirections, savedToast):

     the bar: ←, the deck's name, ⋯ (Rename…, Options…, Written in, Export…, Copy exercises from a document…, Remove
       from this device… (4A's dialog, AppHolds.removeFlow), Delete the deck…), then the page's own ◐ ⚙
     the head: the language, the counts, Study now and Cram all (today's /study and /cram, unchanged)
     a half-written card: an exercise the form was left with ("An exercise you were writing"), Continue, Discard
     the list's bar, sticky: the search, Filters, Select; a filter that is on is a chip with ×
     rows of 72 px; a tap opens the exercise beside the list on a tablet sideways, in its place elsewhere (decision 5)
     + Add low at the right on a phone, in the bar on a tablet (review lane F2, A6): the grouped picker (exform.js)
     select mode (Devkit.select): Done, the count, Cram, Move…, Delete…, More (review lane F1: Done first, every action
       greyed at 0, what does not fit in More); a range by More or by a hold on a second row (decision 2)

   A deck deleted here goes to the bin it always went to; Settings (What this device holds) puts it back for 30 days
   (decision 8, the door /exercises/api/trash). */
(function () {
  'use strict';
  var K = window.Devkit;
  // static/decks.js's helpers, handed out in the app mode (it keeps its names inside its own function)
  var D = window.ParsehDecks || {};
  var readScript = D.readScript, call = D.call, deckApi = D.deckApi, deckPage = D.deckPage, seg = D.seg, plural = D.plural,
      cap = D.cap, STUDIO = D.STUDIO, rolloverOf = D.rolloverOf, dueDay = D.dueDay, dayNumber = D.dayNumber, whenDue = D.whenDue,
      sideOf = D.sideOf, LINKED_HINT = D.LINKED_HINT, savedToast = D.savedToast, applyChainExtras = D.applyChainExtras,
      editDirections = D.editDirections, formPreview = D.formPreview, uploads = D.uploads, deckFromPage = D.deckFromPage,
      initDeck = D.initDeck;
  var $1 = function (s, r) { return (r || document).querySelector(s); };
  var $all = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  function mk(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  var SIDES = ['forward', 'reverse', 'both-random', 'both-repeat'];

  var deck = null, items = [], byId = {}, filt = {q: '', type: '', state: '', tag: '', source: ''}, sel = null, panes = null, openId = null;
  var api = function () { return deckApi(deck); };

  /* ------------------------------------------------ small kit wrappers */
  function menu(rows) {
    var ul = mk('ul', 'dk-menu');
    rows.forEach(function (r) {
      if (!r) return;
      var li = mk('li'), b = K.button(r.label, r.danger ? 'dk-danger' : '', r.title || r.label);
      if (r.id) b.id = r.id;
      if (r.note) b.appendChild(mk('small', '', r.note));
      b.addEventListener('click', function () { if (r.sheet) r.sheet.close('used'); r.run(); });
      li.appendChild(b); ul.appendChild(li);
    });
    return ul;
  }
  function menuSheet(title, rows, cls) {
    var sh = K.sheet({title: title, content: mk('div')});
    rows.forEach(function (r) { if (r) r.sheet = sh; });
    sh.body.replaceChildren(menu(rows));
    if (cls) sh.el.classList.add(cls);
    return sh;
  }
  // a question with two answers besides Cancel -> 'a' | 'b' | null (the linked cards' questions)
  function ask2(title, text, a, b, danger) {
    return new Promise(function (resolve) {
      var done = false, end = function (v) { if (!done) { done = true; resolve(v); } };
      K.sheet({title: title, dialog: true, content: '<p>' + escapeHtml(text) + '</p>', onClose: function () { end(null); },
        actions: [{label: 'Cancel', run: function (s) { s.close('cancel'); }},
                  {label: a, run: function (s) { end('a'); s.close('a'); }},
                  {label: b, primary: !danger, run: function (s) { end('b'); s.close('b'); }}]});
    });
  }
  function escapeHtml(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; }); }
  function tell(text, bad) { toast(text, bad); K.say(text); }
  function minutesAgo(at, now) {
    var m = Math.max(0, Math.round(((now || Date.now() / 1000) - at) / 60));
    return m < 1 ? 'kept just now' : m === 1 ? 'kept a minute ago' : m < 60 ? 'kept ' + m + ' minutes ago' :
      'kept ' + Math.round(m / 60) + (Math.round(m / 60) === 1 ? ' hour ago' : ' hours ago');
  }

  /* ------------------------------------------------ what an exercise is */
  function bucket(it) {
    var s = (it.schedule || {}).state;
    return s === 'relearning' || s === 'learning' ? 'learning' : s === 'review' ? 'review' : 'new';
  }
  function dueNowIt(it) {
    var s = it.schedule || {};
    if (!s.state || s.state === 'new' || !s.due) return false;
    var r = rolloverOf(deck);
    if (s.state === 'review') { var day = dueDay(s.due, r); return isFinite(day) && day <= dayNumber(new Date(), r); }
    return new Date(s.due).getTime() <= Date.now();
  }
  function sourceOfIt(it) {
    var o = it && it.origin && typeof it.origin === 'object' ? it.origin : {};
    if (o.doc_uid || o.doc_id) return {key: 'document', label: 'A document'};
    if (o.book) return {key: 'book', label: 'A book'};
    if (o.video) return {key: 'video', label: 'A video'};
    return {key: 'here', label: 'Written here'};
  }
  function whenText(it) {
    return bucket(it) === 'new' ? 'not studied yet' : dueNowIt(it) ? 'due now' : ('due ' + whenDue((it.schedule || {}).due, rolloverOf(deck))).trim();
  }
  function originNode(it) {
    var o = it.origin || {}, span = mk('span', 'ad-origin');
    if (o.doc_id) {
      var a = mk('a', '', o.title || o.doc_id); a.href = STUDIO + '/doc/' + seg(o.doc_id); span.append('from ', a);
    } else if (o.book || o.video) {
      var name = o.title || (o.book ? String(o.book).split('/').pop() : o.video);
      var at = isFinite(o.time) && o.time >= 0 ? Math.floor(o.time) : null;
      var b = mk('a', '', o.label ? name + ' · ' + o.label : name);
      b.href = o.book ? String(o.book).replace(/\/?$/, '/') + 'reader/' : '/youtube/v/' + seg(o.video) + '/' + (at !== null ? '#t=' + at : '');
      span.append('from ', b);
    } else span.textContent = o.duplicate_of ? 'a duplicate' : 'written here';
    return span;
  }

  /* ------------------------------------------------ the page */
  function build() {
    document.body.classList.add('ad-on');
    var main = $1('main.dk-container');
    var top = $1('.m-topbar');
    // the bar: ←, the deck's name, ⋯
    var up = $1('.m-up', top);
    if (up) { up.setAttribute('aria-label', 'All the decks'); up.classList.add('ad-up'); }
    var h = mk('h1', 'ad-title'); h.id = 'ad-title'; h.textContent = deck.name; h.dir = 'auto';
    var more = K.button('⋯', 'ad-deckmore', 'The deck: rename, options, export, delete'); more.id = 'ad-deckmore';
    if (up && up.nextSibling) top.insertBefore(h, up.nextSibling); else top.appendChild(h);
    h.after(more);
    more.addEventListener('click', deckSheet);
    top.setAttribute('data-dk-fold', '');

    var ad = mk('div', 'ad'); ad.id = 'ad';
    ad.innerHTML =
      '<div id="ad-panes">' +
      '<div data-pane="a" class="ad-list">' +
        '<section class="ad-head" aria-label="The deck"><div class="ad-langs"><span class="badge ad-lang" id="ad-lang"></span>' +
          '<span class="ad-variety" id="ad-variety"></span></div><p class="ad-counts" id="ad-counts"></p><p class="ad-due" id="ad-due"></p>' +
          '<div class="ad-acts"><a class="dk-btn dk-primary" id="ad-study">Study now</a>' +
          '<button type="button" class="dk-btn" id="ad-cramall">Cram all</button></div></section>' +
        '<div id="ad-halfway"></div>' +
        '<div class="ad-listbar" id="ad-listbar"><input type="search" class="dk-field" id="ad-q" placeholder="Find an exercise" aria-label="Find an exercise by its words" dir="auto">' +
          '<button type="button" class="dk-btn" id="ad-filters">Filters</button>' +
          '<button type="button" class="dk-btn" id="ad-select" aria-pressed="false">Select</button></div>' +
        '<div class="ad-chips" id="ad-chips"></div>' +
        '<p class="ad-shown" id="ad-shown"></p>' +
        '<ul class="ad-rows" id="ad-rows" aria-label="The exercises"></ul>' +
        '<p class="ad-empty" id="ad-empty" hidden>No exercise yet: <b>+ Add</b>, or <b>Add all exercises</b> on a document.</p>' +
        '<button type="button" class="dk-btn dk-primary ad-fab" id="ad-add">+ Add</button>' +
      '</div>' +
      '<div data-pane="b" class="ad-one" id="ad-one"><p class="ad-pick">Tap an exercise to see it here.</p></div>' +
      '</div>';
    main.appendChild(ad);
    panes = K.panes($1('#ad-panes'), {labels: ['Exercises', 'The exercise'], tabs: false});
    $1('#ad-study').href = deckPage(deck) + 'study';
    $1('#ad-cramall').addEventListener('click', function () { cram(items.map(function (it) { return it.id; })); });
    $1('#ad-add').addEventListener('click', addNew);
    // review lane F2 (A6): Add as on every shelf -- floating "+ Add" on a phone, "+ Add an exercise" in the bar beside
    // the deck's name on a tablet, never floating there (the kit's Devkit.addDoor moves this same button)
    if (K.addDoor) K.addDoor($1('#ad-add'), {phone: '+ Add', wide: '+ Add an exercise', name: 'Add an exercise'});
    $1('#ad-filters').addEventListener('click', filterSheet);
    var q = $1('#ad-q'), qt = null;
    q.addEventListener('input', function () { clearTimeout(qt); qt = setTimeout(function () { filt.q = q.value.trim().toLowerCase(); applyFilter(); }, 120); });
    // a hardware keyboard: / is the search
    document.addEventListener('keydown', function (e) {
      if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test((document.activeElement || {}).tagName || '') && !$1('.dk-sheet[data-dkit]')) { e.preventDefault(); q.focus(); }
    });
    sel = K.select($1('#ad-rows'), {item: 'li[data-item]', button: $1('#ad-select'), range: true,
      label: function (li) { return 'Select ' + li.textContent.trim().slice(0, 80); },
      countText: function (n) { return n + ' selected'; },
      onChange: function () { document.body.classList.toggle('ad-selecting', sel && sel.active()); },
      actions: [
        {label: 'Cram', id: 'ad-sel-cram', primary: true, keep: true, run: function (x) { var ids = idsOf(x); if (ids.length) { sel.leave(); cram(ids); } }},
        {label: 'Move…', id: 'ad-sel-move', keep: true, run: function (x) { var ids = idsOf(x); if (ids.length) toDeck('move', ids); }},
        {label: 'Delete…', id: 'ad-sel-delete', run: function (x) { var ids = idsOf(x); if (ids.length) deleteMany(ids); }}],
      more: [
        {label: 'Select all', id: 'ad-sel-all', free: true, run: function () { sel.tick(); }},
        {label: 'Select every one the filter shows', id: 'ad-sel-shown', free: true, run: function () { sel.tick(function (li) { return !li.hidden; }); }},
        {label: 'Deselect every one shown', id: 'ad-desel-shown', free: true, run: function () { sel.tick(function (li) { return !li.hidden; }, true); }},
        {label: 'Select by tag…', id: 'ad-sel-tag', free: true, run: selectByTag},
        {label: 'Copy to another deck…', id: 'ad-sel-copy', run: function (x) { var ids = idsOf(x); if (ids.length) toDeck('copy', ids); }},
        {label: 'Add a tag…', id: 'ad-sel-addtag', run: function (x) { tagMany(idsOf(x), 'add-tag'); }},
        {label: 'Take a tag away…', id: 'ad-sel-rmtag', run: function (x) { tagMany(idsOf(x), 'remove-tag'); }},
        {label: 'Set to new', id: 'ad-sel-new', note: 'Their scheduling starts again', run: function (x) { setNew(idsOf(x)); }},
        {label: 'Make a follow-up chain of these…', id: 'ad-sel-chain', note: 'In the order the list has them', run: function (x) { chainOf(idsOf(x)); }},
        {label: 'A web page that crams them…', id: 'ad-sel-html', note: 'One HTML file, saved or shared', run: function (x) { webPage(idsOf(x)); }}]});
  }
  function idsOf(lis) { return lis.map(function (li) { return li.dataset.id; }); }

  function head() {
    var c = deck.counts || {};
    document.title = deck.name + ' — Parseh exercises';
    $1('#ad-title').textContent = deck.name;
    $1('#ad-lang').textContent = deck.language || deck.lang;
    $1('#ad-variety').textContent = deck.variety ? 'written in ' + deck.variety_name : '';
    /* review mend (P6, LT10): the deck's size and what is learnt; the new, learning and due counts are said once, on
       the next line, in A3's words -- "· 0 review" beside "· 0 due" named one count two ways */
    $1('#ad-counts').textContent = plural(c.total || 0, 'exercise') + ' · ' + (c.review || 0) + ' learnt';
    var s = deck.study || {}, now = (s.new || 0) + (s.learning || 0) + (s.review || 0);
    // review lane F1 (A3): what is to study now, in words, as the shelf and the study bar say it
    $1('#ad-due').textContent = now ? 'To study now: ' + (s.new || 0) + ' new · ' + (s.learning || 0) + ' learning · ' +
      (s.review || 0) + ' due' : 'Nothing to study now';
    $1('#ad-study').classList.toggle('ad-quiet', !now);
  }

  function row(it) {
    var li = mk('li', 'ad-row dk-item'); li.dataset.item = ''; li.dataset.id = it.id;
    var kick = mk('div', 'ad-kick', (it.label || it.subtype || 'Exercise') + (it.steps ? ' · ' + plural(it.steps, 'step') : ''));
    if ((it.mates || []).length) kick.appendChild(mk('span', 'badge ad-linked', '↔ linked · ' + sideOf(it) + ' first'));
    if ((it.errors || []).length) kick.appendChild(mk('span', 'badge err', 'needs attention'));
    var exc = mk('div', 'ad-exc', it.excerpt || '(no text)'); exc.dir = 'auto';
    var meta = mk('div', 'ad-meta', bucket(it) + ' · ' + whenText(it) + ((it.tags || []).length ? ' · ' + it.tags.join(', ') : ''));
    var main = mk('div', 'ad-rowmain'); main.append(kick, exc, meta);
    li.appendChild(main);
    li.addEventListener('click', function (e) { if (sel && sel.active()) return; if (e.target.closest('a')) return; openItem(it.id); });
    return li;
  }
  function render() {
    var ul = $1('#ad-rows');
    var was = sel && sel.active() ? idsOf(sel.selected()) : null;
    if (sel && sel.active()) sel.leave();
    ul.replaceChildren.apply(ul, items.map(row));
    $1('#ad-empty').hidden = items.length > 0;
    applyFilter();
    if (openId && byId[openId]) mark(openId);
    if (was && was.length) { sel.enter(); sel.tick(function (li) { return was.indexOf(li.dataset.id) >= 0; }); }
  }
  function matches(it) {
    if (filt.q && ((it.excerpt || '') + ' ' + (it.label || '') + ' ' + (it.tags || []).join(' ')).toLowerCase().indexOf(filt.q) < 0) return false;
    if (filt.type && (it.subtype || 'unreadable') !== filt.type) return false;
    if (filt.state === 'due' ? !dueNowIt(it) : filt.state && bucket(it) !== filt.state) return false;
    if (filt.tag && (it.tags || []).indexOf(filt.tag) < 0) return false;
    if (filt.source && sourceOfIt(it).key !== filt.source) return false;
    return true;
  }
  function applyFilter() {
    var n = 0;
    $all('#ad-rows > li').forEach(function (li) { var it = byId[li.dataset.id]; var on = !!it && matches(it); li.hidden = !on; if (on) n++; });
    var on = filt.q || filt.type || filt.state || filt.tag || filt.source;
    $1('#ad-shown').textContent = on ? n + ' of ' + items.length + ' shown' : '';
    $1('#ad-filters').textContent = 'Filters' + ([filt.type, filt.state, filt.tag, filt.source].filter(Boolean).length ? ' (' + [filt.type, filt.state, filt.tag, filt.source].filter(Boolean).length + ')' : '');
    chips();
  }
  var NAMES = {state: {'new': 'New', learning: 'Learning', review: 'Review', due: 'Due now'},
               source: {here: 'Written here', document: 'A document', book: 'A book', video: 'A video'}};
  function chips() {
    var box = $1('#ad-chips'); box.innerHTML = '';
    [['type', 'Type'], ['state', 'State'], ['tag', 'Tag'], ['source', 'From']].forEach(function (k) {
      if (!filt[k[0]]) return;
      var v = filt[k[0]], label = k[0] === 'type' ? ((items.find(function (it) { return it.subtype === v; }) || {}).label || v) : (NAMES[k[0]] || {})[v] || v;
      var ch = mk('span', 'ad-chip', k[1] + ': ' + label);
      var x = K.button('×', 'ad-chipx', 'Take the filter “' + label + '” away');
      x.addEventListener('click', function () { filt[k[0]] = ''; applyFilter(); });
      ch.appendChild(x); box.appendChild(ch);
    });
  }
  function filterSheet() {
    var c = mk('div', 'ad-filtersheet');
    var types = {}; items.forEach(function (it) { types[it.subtype || 'unreadable'] = it.label || it.subtype; });
    var tags = {}; items.forEach(function (it) { (it.tags || []).forEach(function (t) { tags[t] = 1; }); });
    function sel1(key, label, opts) {
      var lab = mk('label', 'ad-field'); lab.appendChild(mk('span', '', label));
      var s = mk('select', 'dk-field'); s.id = 'ad-f-' + key;
      opts.forEach(function (o) { var op = mk('option', '', o[1]); op.value = o[0]; s.appendChild(op); });
      s.value = filt[key]; lab.appendChild(s); c.appendChild(lab); return s;
    }
    var s1 = sel1('type', 'Type', [['', 'All types']].concat(Object.keys(types).map(function (k) { return [k, types[k]]; })));
    var s2 = sel1('state', 'State', [['', 'Any state'], ['new', 'New'], ['learning', 'Learning'], ['review', 'Review'], ['due', 'Due now']]);
    var s3 = sel1('tag', 'Tag', [['', 'All tags']].concat(Object.keys(tags).sort().map(function (t) { return [t, t]; })));
    var s4 = sel1('source', 'Where it came from', [['', 'Every source'], ['here', 'Written here'], ['document', 'A document'], ['book', 'A book'], ['video', 'A video']]);
    var count = mk('p', 'ad-fcount'); c.appendChild(count);
    function n() { var f = {q: filt.q, type: s1.value, state: s2.value, tag: s3.value, source: s4.value}, keep = filt; filt = f;
      var k = items.filter(matches).length; filt = keep; return k; }
    var sh = K.sheet({title: 'Filters', content: c, actions: [
      {label: 'Clear', run: function (s) { filt.type = filt.state = filt.tag = filt.source = ''; applyFilter(); s.close('clear'); }},
      {label: 'Show', primary: true, run: function (s) { filt.type = s1.value; filt.state = s2.value; filt.tag = s3.value; filt.source = s4.value; applyFilter(); s.close('ok'); }}]});
    sh.el.classList.add('ad-filters-sheet');
    var showB = sh.foot.lastChild;
    function upd() { var k = n(); count.textContent = k + ' of ' + items.length + ' exercises'; showB.textContent = 'Show ' + plural(k, 'exercise'); }
    [s1, s2, s3, s4].forEach(function (s) { s.addEventListener('change', upd); });
    upd();
  }

  function load() {
    return call(api()).then(function (d) {
      deck = d.deck || deck; items = d.items || []; byId = {};
      items.forEach(function (it) { byId[it.id] = it; });
      head(); render();
      if (openId) { if (byId[openId]) openItem(openId, true); else { openId = null; panes.show('a'); $1('#ad-one').innerHTML = '<p class="ad-pick">Tap an exercise to see it here.</p>'; } }
    }).catch(function (e) { tell(e.message, true); });
  }

  /* ------------------------------------------------ one exercise, the second pane */
  function mark(id) { $all('#ad-rows > li').forEach(function (li) { li.classList.toggle('ad-now', li.dataset.id === id); }); }
  function openItem(id, quiet) {
    var it = byId[id]; if (!it) return;
    openId = id; mark(id);
    var b = $1('#ad-one'); b.innerHTML = '';
    var kick = mk('div', 'ad-kick', (it.label || it.subtype) + (it.steps ? ' · ' + plural(it.steps, 'step') : ''));
    var pv = mk('div', 'sheet ad-pv'); pv.dataset.lang = deck.lang; pv.appendChild(mk('p', 'ad-dim', 'Drawing…'));
    var facts = mk('div', 'ad-facts');
    facts.appendChild(mk('div', '', bucket(it) + ' · ' + whenText(it) + ' · ' + plural(it.reps || 0, 'review') + ' · ' + plural(it.lapses || 0, 'lapse')));
    var from = mk('div'); from.appendChild(originNode(it)); facts.appendChild(from);
    if ((it.tags || []).length) facts.appendChild(mk('div', '', 'Tags: ' + it.tags.join(', ')));
    if ((it.errors || []).length) facts.appendChild(mk('div', 'ad-err', it.errors.join(' · ')));
    var acts = mk('div', 'ad-oneacts');
    var edit = K.button('Edit', 'dk-primary', 'Edit this exercise'); edit.id = 'ad-edit';
    edit.addEventListener('click', function () { editItem(it); });
    var more = K.button('More', '', 'Duplicate, copy, move, delete'); more.id = 'ad-onemore';
    more.addEventListener('click', function () {
      menuSheet((it.excerpt || it.label || 'This exercise').slice(0, 48), [
        {label: 'Duplicate', id: 'ad-dup', note: 'The copy starts as new', run: function () {
          call(api() + '/items/' + it.id + '/duplicate', {method: 'POST'}).then(function () { tell('Duplicated: the copy starts as new'); load(); }, function (e) { tell(e.message, true); }); }},
        {label: 'Copy to another deck…', id: 'ad-onecopy', run: function () { toDeck('copy', [it.id]); }},
        {label: 'Move to another deck…', id: 'ad-onemove', run: function () { toDeck('move', [it.id]); }},
        {label: 'Delete…', id: 'ad-onedelete', danger: true, run: function () { deleteMany([it.id]); }}], 'ad-onemore-sheet');
    });
    acts.append(edit, more);
    b.append(kick, pv, facts, acts);
    if (!quiet) panes.show('b');
    call(api() + '/items/' + it.id).then(function (d) {
      pv.innerHTML = d.html || '';
      $all('.ex-edit,.ex-to-deck', pv).forEach(function (x) { x.remove(); });
      if (typeof exAppWords === 'function') exAppWords(pv);
      if (typeof bindExercises === 'function') try { bindExercises(pv, {preview: true}); } catch (e) {}
    }).catch(function () { pv.innerHTML = '<p class="ad-dim">The exercise could not be drawn.</p>'; });
  }

  /* ------------------------------------------------ the form: new, edit, the draft */
  function draftKey(id) { return 'exercise:' + deck.path + ':' + (id || 'new'); }
  function lease(unit, what) {
    return window.ParsehLease && deck.path ? window.ParsehLease.hold({unit: unit}, what).catch(function () { return null; }) : Promise.resolve(null);
  }
  function formOpts(extra) {
    return Object.assign({preview: formPreview(deck), saveLabel: 'Add to deck', fromPage: deckFromPage(deck)}, uploads(deck), extra || {});
  }
  function closed(why) { if (why !== 'saved') halfway(); }
  function addExercise(markdown, extra) {
    var base = api();
    return call(base + '/items', {method: 'POST', json: {markdown: markdown}}).catch(function (e) {
      if (e.conflict !== 'duplicate') throw e;
      return K.dialog({title: 'Already in this deck', text: cap(e.message) + '. Add it a second time?', ok: 'Add again'}).then(function (again) {
        if (!again) throw new Error('Not added: the same exercise is already in this deck');
        return call(base + '/items', {method: 'POST', json: {markdown: markdown, force: true}});
      });
    }).then(function (data) {
      savedToast((data.items || []).length > 1 ? 'Added two linked cards to “' + deck.name + '”' : 'Added to “' + deck.name + '”', data);
      return applyChainExtras(deck, extra);
    }).then(function () { load(); });
  }
  function addNew() {
    openExercisePicker(formOpts({onSave: addExercise, draftKey: draftKey(), onClosed: closed}));
  }
  function saveEditedK(it, markdown) {
    var put = function (linked) { return call(api() + '/items/' + it.id, {method: 'PUT', json: linked ? {markdown: markdown, linked: linked} : {markdown: markdown}}); };
    return put().catch(function (e) {
      if (e.conflict !== 'linked') throw e;
      return ask2('This card has another side', LINKED_HINT + ' Is this change for both cards?', 'Only this one (unlink them)', 'Both cards').then(function (c) {
        if (!c) throw new Error('Not saved: the card is left as it was');
        return put(c === 'b' ? 'both' : 'alone');
      });
    });
  }
  function fixSideK() {
    $all('.exa-sheet select').forEach(function (s) {
      var vals = $all('option', s).map(function (o) { return o.value; });
      if (!vals.length || !vals.every(function (v) { return SIDES.indexOf(v) >= 0; })) return;
      s.disabled = true;
      var lab = s.closest('label'); if (lab && !lab.querySelector('.dk-fixed-side')) lab.appendChild(mk('small', 'dk-fixed-side', 'This card is one side of a pair: its side is fixed.'));
    });
  }
  function editItem(it, fromDraft) {
    var key = draftKey(it.id);
    lease('item:' + deck.path + '/' + it.id, 'exercise').then(function (ls) {
      var opts = Object.assign(formOpts({preview: formPreview(deck, it.id), saveLabel: 'Save', directions: editDirections(it),
        fromPage: deckFromPage(deck, it.id), draftKey: key, draftExtra: Object.assign({item: it.id}, fromDraft ? {scroll: fromDraft.scroll, resumed: true} : {}),
        onClosed: function (why) { if (ls) ls.release(); closed(why); },
        onSave: function (markdown, extra) {
          return saveEditedK(it, markdown).then(function (data) {
            savedToast('Exercise saved', data);
            return applyChainExtras(deck, extra);
          }).then(function () { load(); });
        }}), {mode: 'edit'});
      var md = fromDraft && fromDraft.source ? fromDraft.source : it.markdown;
      if (openExerciseMarkdown(md, opts)) { if ((it.mates || []).length) fixSideK(); return; }
      if (ls) ls.release();
      rawEdit(it);
    });
  }
  // a shape the form cannot show: its markdown, in a big sheet
  function rawEdit(it) {
    var c = mk('div', 'dk-bigfield');
    c.appendChild(mk('p', 'ad-dim', 'The form cannot show this exercise, so here is its source: one :::exercise block, written as in a studio document.'));
    var ta = mk('textarea', 'dk-field ad-raw'); ta.value = it.markdown; ta.spellcheck = false; ta.dir = 'auto'; ta.rows = 14;
    c.appendChild(ta);
    K.sheet({title: 'Edit the exercise as markdown', size: 'full', content: c, actions: [{label: 'Save', primary: true, run: function (s) {
      saveEditedK(it, ta.value).then(function (d) { savedToast('Exercise saved', d); s.close('saved'); load(); }, function (e) { tell(e.message, true); });
    }}]});
  }
  function fromDraftOpen(v) {
    if (v.mode === 'edit' && v.item) {
      var it = byId[v.item];
      if (!it) { tell('That exercise is no longer in the deck; what you wrote is kept as a new one.', true); v = Object.assign({}, v, {mode: 'add', item: null}); }
      else return editItem(it, v);
    }
    if (!v.source || !openExerciseMarkdown(v.source, formOpts({onSave: addExercise, draftKey: draftKey(), onClosed: closed, mode: 'add', draftExtra: {scroll: v.scroll, resumed: true}})))
      tell('The draft could not be opened in the form.', true);
  }

  /* the half-written card (decision 4); a form still open when the app was killed opens again by itself */
  function halfway(first) {
    var box = $1('#ad-halfway');
    return fetch('/__drafts', {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.ok ? r.json() : {drafts: []}; }).then(function (j) {
      var keys = (j.drafts || []).filter(function (d) { return d.key.indexOf('exercise:' + deck.path + ':') === 0; });
      return Promise.all(keys.map(function (d) {
        return fetch('/__drafts/' + encodeURIComponent(d.key), {credentials: 'same-origin', cache: 'no-store'}).then(function (r) { return r.json(); })
          .then(function (g) { return {key: d.key, at: d.at, v: g && g.draft && g.draft.value, now: g.now || j.now}; });
      }));
    }).then(function (got) {
      box.innerHTML = '';
      var reopen = null;
      got.forEach(function (g) {
        if (!g.v || !g.v.source) return;
        if (first && g.v.open && !reopen && !$1('.exa-sheet')) { reopen = g.v; return; }
        var card = mk('div', 'dk-halfway ad-halfway'); card.setAttribute('data-draft', g.key);
        var what = mk('div', 'dk-halfway-what');
        what.appendChild(mk('b', '', g.v.mode === 'edit' ? 'An exercise you were changing' : 'An exercise you were writing'));
        what.appendChild(mk('small', '', (g.v.label || 'Exercise') + (g.v.steps ? ' · ' + plural(g.v.steps, 'step') : '') + ' · ' + minutesAgo(g.at, g.now)));
        var rowB = mk('div', 'dk-halfway-row');
        var go = K.button('Continue', 'dk-primary ad-hw-go', 'Continue writing it');
        go.addEventListener('click', function () { fromDraftOpen(g.v); });
        var drop = K.button('Discard', 'ad-hw-drop', 'Discard what was written');
        drop.addEventListener('click', function () {
          K.dialog({title: 'Discard this exercise?', text: 'What was typed goes; the deck does not change.', ok: 'Discard', cancel: 'Keep it'}).then(function (yes) {
            if (!yes) return;
            fetch('/__drafts/' + encodeURIComponent(g.key), {method: 'DELETE', credentials: 'same-origin'}).then(function () { card.remove(); K.say('Discarded.'); });
          });
        });
        rowB.append(go, drop); card.append(what, rowB); box.appendChild(card);
      });
      if (reopen) fromDraftOpen(reopen);
    }).catch(function () {});
  }

  /* ------------------------------------------------ studying, cramming */
  function cram(ids) {
    if (!ids.length) return;
    var stored = false;
    try { sessionStorage.setItem('parseh-cram:' + deck.path, JSON.stringify(ids)); stored = true; } catch (e) {}
    location.href = deckPage(deck) + 'cram' + (stored ? '' : '?selected=' + ids.join(','));
  }

  /* ------------------------------------------------ moving, copying, deleting, tags */
  function toDeck(action, ids) {
    call('/api/decks?lang=' + seg(deck.lang)).then(function (data) {
      var choices = (data.decks || []).filter(function (d) { return d.path !== deck.path && d.lang === deck.lang; });
      var verb = action === 'move' ? 'Move' : 'Copy';
      var c = mk('div', 'ad-decks');
      c.appendChild(mk('p', 'ad-dim', action === 'move' ? 'Scheduling and tags travel with moved exercises.' : 'Copies keep their tags and start with fresh scheduling.'));
      var sh = K.sheet({title: verb + ' ' + plural(ids.length, 'exercise') + ' to…', content: c});
      sh.el.classList.add('ad-todeck');
      function go(target) {
        call(api() + '/items/bulk', {method: 'POST', json: {action: action, ids: ids, target: {folder: target.folder, slug: target.slug}}}).then(function (done) {
          sh.close('done');
          if (sel.active()) sel.leave();
          tell(plural(done.count, 'exercise') + ' ' + (action === 'move' ? 'moved' : 'copied') + ' to “' + target.name + '”');
          if ((done.warnings || []).length) tell(done.warnings.join('; '), true);
          load();
        }, function (e) { tell(e.message, true); });
      }
      choices.forEach(function (d) {
        var b = K.button('', 'ad-decktile', d.name); b.dataset.path = d.path;
        b.appendChild(mk('b', '', d.name)); b.appendChild(mk('small', '', (d.language || d.lang) + ' · ' + plural((d.counts || {}).total || 0, 'exercise')));
        b.addEventListener('click', function () { go(d); });
        c.appendChild(b);
      });
      var nb = K.button('', 'ad-decktile ad-newdeck', 'A new deck…'); nb.id = 'ad-newdeck';
      nb.appendChild(mk('b', '', '+ A new deck…')); nb.appendChild(mk('small', '', 'In ' + (deck.language || deck.lang)));
      nb.addEventListener('click', function () {
        K.dialog({title: 'A new deck', field: {label: 'Its name', value: '', dir: 'auto'}, ok: verb + ' there'}).then(function (name) {
          if (name == null) return;
          name = String(name).trim();
          if (!name) { tell('A deck needs a name', true); return; }
          call('/api/decks', {method: 'POST', json: {name: name, lang: deck.lang}}).then(function (r) { go(r.deck); }, function (e) { tell(e.message, true); });
        });
      });
      c.appendChild(nb);
    }, function (e) { tell(e.message, true); });
  }
  function deleteMany(ids) {
    var picked = ids.map(function (id) { return byId[id]; }).filter(Boolean);
    var outside = [];
    picked.forEach(function (it) { (it.mates || []).forEach(function (m) { if (ids.indexOf(m) < 0 && outside.indexOf(m) < 0) outside.push(m); }); });
    var del = function (linked) {
      return call(api() + '/items/bulk', {method: 'POST', json: linked ? {action: 'delete', ids: ids, linked: linked} : {action: 'delete', ids: ids}});
    };
    var asked = outside.length
      ? ask2('Delete ' + plural(ids.length, 'exercise') + '?', LINKED_HINT + ' ' + plural(outside.length, 'other side') + ' of these cards ' +
             (outside.length === 1 ? 'is' : 'are') + ' not selected.', 'Delete only the selected', 'Delete their other sides too', true)
          .then(function (c) { return c ? del(c === 'b' ? 'both' : 'alone') : null; })
      : K.dialog({title: 'Delete ' + plural(ids.length, 'exercise') + '?', text: (ids.length === 1 ? '“' + (picked[0].excerpt || picked[0].label) + '” and its scheduling leave' :
          'They and their scheduling leave') + ' the deck for good.', ok: 'Delete'}).then(function (y) { return y ? del() : null; });
    asked.then(function (done) {
      if (!done) return;
      if (sel.active()) sel.leave();
      if (ids.indexOf(openId) >= 0) { openId = null; panes.show('a'); }
      tell(plural(done.count || ids.length, 'exercise') + ' deleted');
      load();
    }, function (e) { tell(e.message, true); });
  }
  function tagMany(ids, action) {
    if (!ids.length) return;
    K.dialog({title: action === 'add-tag' ? 'Add a tag to ' + plural(ids.length, 'exercise') : 'Take a tag away from ' + plural(ids.length, 'exercise'),
              field: {label: 'The tag', value: ''}, ok: action === 'add-tag' ? 'Add it' : 'Take it away'}).then(function (tag) {
      if (tag == null || !String(tag).trim()) return;
      call(api() + '/items/bulk', {method: 'POST', json: {action: action, ids: ids, tag: String(tag).trim()}}).then(function (d) {
        tell(action === 'add-tag' ? 'Tag added to ' + plural(d.count, 'exercise') : 'Tag taken away from ' + plural(d.count, 'exercise')); load();
      }, function (e) { tell(e.message, true); });
    });
  }
  function setNew(ids) {
    if (!ids.length) return;
    K.dialog({title: 'Set ' + plural(ids.length, 'exercise') + ' to new?', text: 'Their scheduling starts again: what they had is forgotten.', ok: 'Set to new'}).then(function (y) {
      if (!y) return;
      call(api() + '/items/bulk', {method: 'POST', json: {action: 'set-new', ids: ids}}).then(function () { tell('Set to new'); load(); }, function (e) { tell(e.message, true); });
    });
  }
  function selectByTag() {
    var tags = {}; items.forEach(function (it) { (it.tags || []).forEach(function (t) { tags[t] = 1; }); });
    var names = Object.keys(tags).sort();
    if (!names.length) { tell('No exercise of this deck has a tag'); return; }
    menuSheet('Select by tag', names.map(function (t) { return {label: t, run: function () {
      sel.tick(function (li) { var it = byId[li.dataset.id]; return it && (it.tags || []).indexOf(t) >= 0; }); }}; }));
  }
  function chainOf(ids) {
    var picked = items.filter(function (it) { return ids.indexOf(it.id) >= 0; });
    var why = function (it) { return (it.errors || []).length ? 'needs attention' : it.steps ? 'is a follow-up already' : (it.mates || []).length ? 'is one side of a linked card' : ''; };
    if (picked.length < 2) { tell('Select at least two exercises to make a follow-up chain of them', true); return; }
    var bad = picked.filter(why);
    if (bad.length) { tell('Cannot be steps: ' + bad.map(function (it) { return '“' + (it.excerpt || it.label).slice(0, 40) + '” ' + why(it); }).join('; '), true); return; }
    var def = EXERCISE_DEFINITIONS.find(function (d) { return d.editor === 'chain'; });
    var model = newExerciseModel(def);
    model.steps = picked.map(function (it) { return {source: it.markdown, fromKey: it.id, remove: false}; });
    sel.leave();
    openExerciseForm(formOpts({model: model, def: def, mode: 'add', onSave: addExercise, draftKey: draftKey(), onClosed: closed}));
  }
  function saveOrShare(name, mime, bytes, title) {
    var B = window.ParsehBridge;
    var c = mk('div'); c.appendChild(mk('p', 'ad-dim', name));
    K.sheet({title: title, content: c, actions: [
      {label: 'Share…', run: function (s) { s.close('share'); B.share(name, mime, bytes).then(function (r) { if (r && r.shared) tell('Shared'); }, function (e) { tell(e.message, true); }); }},
      {label: 'Save to the device', primary: true, run: function (s) { s.close('save'); B.save(name, mime, bytes).then(function () { tell('Saved: ' + name); }, function (e) { tell(e.message, true); }); }}]});
  }
  function nameOf(r, fallback) {
    var cd = r.headers.get('Content-Disposition') || '';
    var m = /filename\*=UTF-8''([^;]+)/i.exec(cd) || /filename="?([^";]+)"?/i.exec(cd);
    try { return m ? decodeURIComponent(m[1]) : fallback; } catch (e) { return fallback; }
  }
  function webPage(ids) {
    if (!ids.length) return;
    tell('Making the page…');
    fetch(BASE + api() + '/export-html', {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({ids: ids})})
      .then(function (r) { if (!r.ok) return r.json().then(function (j) { throw new Error(j.error || 'The page could not be made'); });
        return r.arrayBuffer().then(function (buf) { saveOrShare(nameOf(r, deck.slug + '.html'), 'text/html', new Uint8Array(buf), 'A web page that crams ' + plural(ids.length, 'exercise')); }); })
      .catch(function (e) { tell(e.message, true); });
  }

  /* ------------------------------------------------ the deck's ⋯ */
  function deckSheet() {
    menuSheet(deck.name, [
      {label: 'Rename…', id: 'ad-rename', run: rename},
      {label: 'Options…', id: 'ad-options', note: 'Daily limits, learning steps, intervals', run: options},
      (deck.varieties || []).length ? {label: 'Written in…', id: 'ad-written', note: deck.variety_name || deck.standard_name, run: writtenIn} : null,
      {label: 'Export…', id: 'ad-export', note: 'A .zip another Parseh can import', run: exportSheet},
      {label: 'Copy exercises from a document…', id: 'ad-fromdoc', note: 'The add flow, with this deck chosen', run: function () {
        location.href = '/m/decks/add/?way=doc&deck=' + encodeURIComponent(deck.path); }},
      window.AppHolds ? {label: 'Where it is…', id: 'ad-rmdeck', note: 'On this device and on your computer: Leave it there, Take brings it back',
        run: function () { var t = {}; t['deck:' + deck.path] = deck.name;
          AppHolds.removeFlow(['deck:' + deck.path], function (gone) { if (gone && gone.length) location.href = '/exercises/'; }, t); }} : null,
      {label: 'Delete the deck…', id: 'ad-deldeck', danger: true, run: deleteDeck}], 'ad-decksheet');
  }
  function rename() {
    K.dialog({title: 'Rename the deck', field: {label: 'Name', value: deck.name, dir: 'auto'}, ok: 'Rename'}).then(function (name) {
      if (name == null) return;
      name = String(name).trim();
      if (!name) { tell('The name cannot be empty', true); return; }
      call(api(), {method: 'PATCH', json: {name: name}}).then(function (r) { deck = r.deck; head(); tell('Deck renamed'); }, function (e) { tell(e.message, true); });
    });
  }
  function options() {
    var S = deck.settings || {};
    var specs = [['new_per_day', 'New exercises a day', 'whole'], ['reviews_per_day', 'Reviews a day', 'whole'],
      ['learning_steps', 'Learning steps (minutes)', 'steps'], ['relearning_steps', 'Relearning steps (minutes)', 'steps'],
      ['graduating_interval', 'Graduating interval (days)', 'whole'], ['easy_interval', 'Easy interval (days)', 'whole'],
      ['maximum_interval', 'Maximum interval (days)', 'whole']];
    var c = mk('div', 'ad-options'); c.appendChild(mk('p', 'ad-dim', 'How this deck schedules its exercises.'));
    var inputs = {};
    specs.forEach(function (sp) {
      var lab = mk('label', 'ad-field'); lab.appendChild(mk('span', '', sp[1]));
      var v = S[sp[0]];
      var inp = mk('input', 'dk-field'); inp.type = 'text'; inp.id = 'ad-opt-' + sp[0];
      inp.setAttribute('inputmode', sp[2] === 'steps' ? 'decimal' : 'numeric');
      inp.value = sp[2] === 'steps' ? (Array.isArray(v) ? v.join(' ') : '') : (v == null ? '' : String(v));
      inputs[sp[0]] = inp; lab.appendChild(inp); c.appendChild(lab);
    });
    var said = mk('p', 'ad-err'); c.appendChild(said);
    lease('deck:' + deck.path, 'deck options').then(function (ls) {
      K.sheet({title: 'Deck options', content: c, onClose: function () { if (ls) ls.release(); },
        actions: [{label: 'Save options', primary: true, run: function (s) {
          var settings = {};
          for (var i = 0; i < specs.length; i++) {
            var sp = specs[i], raw = inputs[sp[0]].value.trim();
            if (sp[2] === 'whole') { if (!/^\d+$/.test(raw)) { said.textContent = sp[1] + ': a whole number, please'; inputs[sp[0]].focus(); return; } settings[sp[0]] = Number(raw); }
            else { var parts = raw ? raw.split(/[\s,;]+/).filter(Boolean) : [];
              if (parts.some(function (p) { return !/^\d+(\.\d+)?$/.test(p) || !(Number(p) > 0); })) { said.textContent = sp[1] + ': minutes above zero, separated by spaces'; inputs[sp[0]].focus(); return; }
              settings[sp[0]] = parts.map(Number); }
          }
          call(api(), {method: 'PATCH', json: {settings: settings}}).then(function (r) { deck = r.deck; head(); s.close('saved'); tell('Options saved'); }, function (e) { said.textContent = e.message; });
        }}]});
    });
  }
  function writtenIn() {
    var vs = [{key: '', name: deck.standard_name}].concat(deck.varieties || []);
    menuSheet('Written in', vs.map(function (v) { return {label: v.name + (v.key === (deck.variety || '') ? ' ✓' : ''), run: function () {
      call(api(), {method: 'PATCH', json: {variety: v.key}}).then(function (r) { deck = r.deck; head(); tell('Written in ' + (deck.variety_name || deck.standard_name)); }, function (e) { tell(e.message, true); });
    }}; }));
  }
  function exportSheet() {
    var c = mk('div', 'ad-export');
    var withS = true;
    var box = mk('div', 'exa-choices'); box.setAttribute('role', 'radiogroup'); box.setAttribute('aria-label', 'Scheduling');
    [['1', 'With scheduling', 'When each exercise is next due goes with it'], ['0', 'Without scheduling', 'Every exercise arrives new']].forEach(function (o) {
      var b = K.button('', 'exa-choice', o[1]); b.setAttribute('role', 'radio'); b.dataset.v = o[0]; b.id = 'ad-exp-' + o[0];
      b.appendChild(mk('b', '', o[1])); b.appendChild(mk('small', '', o[2]));
      b.setAttribute('aria-checked', String(o[0] === '1'));
      b.addEventListener('click', function () { withS = o[0] === '1'; $all('[role=radio]', box).forEach(function (x) { x.setAttribute('aria-checked', String(x === b)); }); });
      box.appendChild(b);
    });
    c.appendChild(box);
    function get(how) {
      return fetch(BASE + api() + '/export?scheduling=' + (withS ? '1' : '0'), {credentials: 'same-origin'}).then(function (r) {
        if (!r.ok) throw new Error('The export could not be made (' + r.status + ')');
        return r.arrayBuffer().then(function (buf) { return {name: nameOf(r, deck.slug + '.zip'), bytes: new Uint8Array(buf)}; });
      }).then(function (f) { return window.ParsehBridge[how](f.name, 'application/zip', f.bytes).then(function () { tell((how === 'save' ? 'Saved: ' : 'Shared: ') + f.name); }); })
        .catch(function (e) { tell(e.message, true); });
    }
    K.sheet({title: 'Export the deck', content: c, actions: [
      {label: 'Share…', run: function (s) { s.close('share'); get('share'); }},
      {label: 'Save to the device', primary: true, run: function (s) { s.close('save'); get('save'); }}]}).el.classList.add('ad-exportsheet');
  }
  function deleteDeck() {
    var total = (deck.counts || {}).total || 0;
    // with a paired computer (a0.8.0): on every device, or on this device only (lib/syncpage.js askDelete)
    var ask = window.ParsehSync && deck.path ? window.ParsehSync.askDelete({kind: 'deck', id: deck.path}, {title: deck.name, question: 'Delete “' + deck.name + '”?'})
                                             : Promise.resolve('plain');
    ask.then(function (how) {
      if (how === 'here') { location.href = BASE + '/'; return null; }
      if (how === 'everywhere') return true;
      if (how !== 'plain') return null;
      return K.dialog({title: 'Delete “' + deck.name + '”?', text: 'Its ' + plural(total, 'exercise') + ' and their scheduling go to the bin on this device; ' +
                       'Settings → What this device holds puts it back for 30 days.', ok: 'Delete deck'});
    }).then(function (y) {
      if (!y) return;
      call(api(), {method: 'DELETE'}).then(function () { location.href = BASE + '/'; }, function (e) { tell(e.message, true); });
    });
  }

  /* ------------------------------------------------ start */
  function init() {
    deck = readScript($1('#deck-json'), null);
    if (!deck || !K) return initDeck();
    build();
    head();
    load().then(function () { return halfway(true); });
    // a notice carried here by a move from another deck's page (as the computer's page does)
    var p = new URLSearchParams(location.search);
    if (p.get('notice')) tell(p.get('notice'));
  }
  window.AppDeck = {init: init, reload: function () { return load(); }, halfway: function () { return halfway(); }};
})();

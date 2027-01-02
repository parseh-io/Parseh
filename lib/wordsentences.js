/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Parseh — YOUR OWN SENTENCES in the Words door (a0.8.5, the seven points: 6; lib/wordsentences.py; docs/words.md
   "Your own sentences").

   #ws-root[data-ws-page=list]  Your sentences: the search, "needs a look" first, Edit…, Delete, Delete all…
   #ws-root[data-ws-page=edit]  adding or editing one, in three parts top to bottom:
     1  the two sides (the sentence and its translation; Translate it where a translator is here; the line under it)
     2  the words: the sentence's words over the translation's, the pack's marked, the ticked ones filled
     3  one word at a time: its panel -- the tick, the meaning (the pack's, grouped by unit, or one of his own), and its
        words in the translation, tapped (tap again to untie)

   TWO LAYOUTS OF ONE PANEL (#ws-root[data-ws-layout]): "wide" on a computer with room (the panel beside the rows,
   the ties drawn as lines between them); "narrow" on the phone, in the app and in a window under 900 px (the panel a
   sheet from the foot that fits 320 px, the translation's words repeated in it, a tie a number on both words).  The
   sheet closes with ×, its backdrop, Escape and Android's back (ParsehPage.pushBack).  Nothing is saved before Save;
   leaving with a change asks once. */
(function () {
  'use strict';
  if (window.ParsehOwnSentences) return;
  function q(s, r) { return (r || document).querySelector(s); }
  function qa(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function node(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function answer(r) {
    return r.json().catch(function () { return {}; }).then(function (d) {
      if (!r.ok || d.ok === false) throw new Error(d.error || ('the computer answered ' + r.status));
      return d;
    }, function () { throw new Error('the computer cannot be reached'); });
  }
  function getJ(url) {
    return fetch(url, {credentials: 'same-origin'}).then(answer, function () { throw new Error('the computer cannot be reached'); });
  }
  function postJ(url, body) {
    return fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                       body: JSON.stringify(body || {})}).then(answer, function () { throw new Error('the computer cannot be reached'); });
  }
  function n(x) { return Number(x || 0).toLocaleString('en-GB'); }
  function plural(k, one, many) { return n(k) + ' ' + (k === 1 ? one : (many || one + 's')); }
  function cap(s) { s = String(s || ''); return s.charAt(0).toUpperCase() + s.slice(1); }

  var R = q('#ws-root');
  if (!R) return;
  var C = {code: R.dataset.code, gloss: R.dataset.gloss, lang: R.dataset.lang, dir: R.dataset.dir,
           glang: R.dataset.glossLang, gdir: R.dataset.glossDir, name: R.dataset.langName, gname: R.dataset.glossName,
           pair: R.dataset.pairUrl, list: R.dataset.listUrl, back: R.dataset.backUrl};
  function pq() { return 'code=' + encodeURIComponent(C.code) + '&gloss=' + encodeURIComponent(C.gloss); }
  var said = q('[data-ws-said]', R);
  function line(text, bad) { said.textContent = text || ''; said.classList.toggle('wd-bad', !!bad); said.hidden = !text; }

  /* ---------------------------------------------------------------- the notice and the sheet */
  var toastEl = null, toastT = 0;
  function say(text, bad) {
    if (!toastEl) { toastEl = node('div', 'wd-toast'); toastEl.setAttribute('role', 'status'); toastEl.setAttribute('aria-live', 'polite'); document.body.appendChild(toastEl); }
    toastEl.textContent = text;
    toastEl.classList.toggle('wd-bad', !!bad);
    toastEl.hidden = false;
    clearTimeout(toastT);
    toastT = setTimeout(function () { toastEl.hidden = true; }, bad ? 6000 : 4000);
  }
  var open = null;
  function sheet(title, attr) {
    close();
    var back = node('div', 'wd-sheet-back ws-sheet-back');
    var box = node('div', 'wd-sheet ws-sheet');
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', title);
    var head = node('div', 'wd-sheet-head');
    var h = node('h2', null, title);
    var x = node('button', 'wd-x', '×'); x.type = 'button'; x.setAttribute('aria-label', 'Close');
    head.appendChild(h); head.appendChild(x);
    var body = node('div', 'wd-sheet-body'), acts = node('div', 'wd-sheet-acts');
    box.appendChild(head); box.appendChild(body); box.appendChild(acts); back.appendChild(box);
    if (attr) back.setAttribute(attr, '');
    var s = {el: back, box: box, head: h, body: body, acts: acts, was: document.activeElement, reg: null, onclose: null};
    s.say = function (text, bad) {
      var l = q('.ws-sheet-said', box);
      if (!l) { l = node('p', 'ws-sheet-said'); l.setAttribute('role', 'status'); box.insertBefore(l, acts); }
      l.textContent = text; l.classList.toggle('wd-bad', !!bad);
    };
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    x.addEventListener('click', close);
    document.body.appendChild(back);
    open = s;
    if (window.ParsehPage && ParsehPage.pushBack) s.reg = ParsehPage.pushBack(function () { s.reg = null; close(); return true; });
    setTimeout(function () { var f = q('.wd-primary, input, button', body) || x; try { f.focus(); } catch (e) { /* gone */ } }, 30);
    return s;
  }
  function close() {
    if (!open) return;
    var s = open;
    open = null;
    if (s.reg && window.ParsehPage && ParsehPage.popBack) { try { ParsehPage.popBack(s.reg); } catch (e) { /* */ } }
    s.el.remove();
    if (s.onclose) s.onclose();
    if (s.was && s.was.focus && document.contains(s.was)) { try { s.was.focus(); } catch (e) { /* */ } }
  }
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && open) { close(); e.preventDefault(); return; }
    if (e.key === 'Tab' && open) {                         // the focus stays in the sheet
      var f = qa('button:not([disabled]), input:not([disabled]), textarea, a[href]', open.el).filter(function (b) { return b.getClientRects().length; });
      if (!f.length) return;
      var i = f.indexOf(document.activeElement);
      if (e.shiftKey && i <= 0) { f[f.length - 1].focus(); e.preventDefault(); }
      else if (!e.shiftKey && i === f.length - 1) { f[0].focus(); e.preventDefault(); }
    }
  });
  function btn(label, cls, attr) {
    var b = node('button', 'wd-btn' + (cls ? ' ' + cls : ''), label);
    b.type = 'button';
    if (attr) b.setAttribute(attr, '');
    return b;
  }
  /* EVERY DEVICE, OR THIS ONE ONLY: the sync's choice where a set's deletion has one (lib/wordlist.py choice) */
  function whereSheet(title, text, choice, labels, run) {
    var s = sheet(title, 'data-ws-delete-sheet');
    s.body.appendChild(node('p', null, text));
    var parts = (choice && choice.partners) || [];
    function go(where, b) {
      qa('button', s.acts).forEach(function (x) { x.disabled = true; });
      run(where).then(function () { close(); }, function (e) {
        s.say(e.message, true);
        qa('button', s.acts).forEach(function (x) { x.disabled = false; });
      });
    }
    if (!parts.length) {
      var d = btn(labels.plain, 'ws-danger', 'data-ws-where'); d.dataset.value = 'everywhere';
      d.addEventListener('click', function () { go('everywhere', d); });
      s.acts.appendChild(d);
    } else {
      s.acts.classList.add('wl-choices');
      var many = parts.length > 1, others = many ? 'the other devices' : parts[0];
      var here = choice.here || {};
      [{label: labels.everywhere, note: labels.everyNote(others), where: 'everywhere', danger: true},
       {label: labels.here, note: here.ok ? labels.hereNote(many ? 'The other devices' : others, many) :
         'Not possible now: ' + String(here.why || '').replace(/^./, function (c) { return c.toLowerCase(); }),
        where: 'here', off: !here.ok}].forEach(function (a) {
        var b = node('button', 'wd-btn wl-choice' + (a.danger ? ' ws-danger' : '')); b.type = 'button';
        b.setAttribute('data-ws-where', ''); b.dataset.value = a.where;
        b.appendChild(node('span', 'wl-choice-label', a.label));
        b.appendChild(node('span', 'wl-choice-note' + (a.off ? ' wl-off' : ''), a.note));
        if (a.off) b.disabled = true;
        b.addEventListener('click', function () { if (!b.disabled) go(a.where, b); });
        s.acts.appendChild(b);
      });
    }
    var c = btn('Cancel', parts.length ? 'wl-choice-foot' : ''); c.addEventListener('click', close);
    s.acts.appendChild(c);
    return s;
  }

  var narrowQ = window.matchMedia ? window.matchMedia('(max-width: 899px)') : null;
  function narrow() {
    var h = document.documentElement;
    return h.getAttribute('data-mode') === 'mobile' || h.hasAttribute('data-app') || !!(narrowQ && narrowQ.matches);
  }
  function layout() { R.setAttribute('data-ws-layout', narrow() ? 'narrow' : 'wide'); }
  layout();
  if (narrowQ && narrowQ.addEventListener) narrowQ.addEventListener('change', function () { layout(); if (E) E.relayout(); });

  /* ---------------------------------------------------------------- the list */
  function List() {
    line('');
    var bar = node('div', 'ws-bar');
    var lab = node('label', 'ws-search');
    lab.appendChild(node('span', 'ws-sr', 'Search your sentences'));
    var input = node('input'); input.type = 'search'; input.placeholder = 'Search your sentences'; input.dir = 'auto';
    input.setAttribute('data-ws-q', ''); input.autocomplete = 'off';
    lab.appendChild(input);
    var add = node('a', 'wd-btn wd-primary ws-add', 'Add a sentence…');
    add.href = C.list + '/new'; add.setAttribute('data-ws-add', '');
    bar.appendChild(lab); bar.appendChild(add);
    var counts = node('p', 'ws-counts'); counts.setAttribute('data-ws-counts', ''); counts.setAttribute('role', 'status');
    var ul = node('ul', 'ws-list'); ul.setAttribute('data-ws-list', '');
    var foot = node('p', 'ws-foot');
    var all = btn('Delete all your sentences…', 'ws-danger', 'data-ws-delete-all');
    foot.appendChild(all);
    R.appendChild(bar); R.appendChild(counts); R.appendChild(ul); R.appendChild(foot);
    var last = null, timer = 0;
    var m = /[?&]saved=([0-9a-f]{8})/.exec(location.search);
    if (m) say('Your sentence is saved.');

    function words(r) {
      var box = node('ul', 'ws-links');
      r.words.forEach(function (w) {
        var li = node('li', 'ws-link' + (w.state === 'look' ? ' ws-look' : ''));
        var f = node('span', 'ws-l-w', w.form); f.lang = C.lang; f.dir = C.dir;
        li.appendChild(f);
        li.appendChild(document.createTextNode(' — '));
        var mm = node('span', 'ws-l-m', w.meaning); mm.lang = C.glang; mm.dir = C.gdir;
        li.appendChild(mm);
        if (w.own) li.appendChild(node('span', 'ws-tag', w.word_own ? ' (a word of your own)' : ' (your meaning)'));
        if (w.state === 'look') li.appendChild(node('span', 'ws-why', ' — ' + w.why));
        box.appendChild(li);
      });
      return box;
    }
    function row(r) {
      var li = node('li', 'ws-row' + (r.look ? ' ws-row-look' : ''));
      li.setAttribute('data-ws-row', r.id);
      if (r.look) {
        var lk = node('p', 'ws-look-line', 'Needs a look');
        lk.setAttribute('data-ws-look', '');
        li.appendChild(lk);
      }
      var s = node('p', 'ws-src', r.src); s.lang = C.lang; s.dir = C.dir;
      var d = node('p', 'ws-dst', r.dst); d.lang = C.glang; d.dir = C.gdir;
      li.appendChild(s); li.appendChild(d);
      if (r.taken || r.credit_said) {
        // (a0.8.11) whose it is, when it is not one's own, and a collection's credit
        var of = node('p', 'ws-of', (r.taken ? 'From another person’s export' : '') + (r.taken && r.credit_said ? '. ' : '') + (r.credit_said || ''));
        of.setAttribute('data-ws-of', '');
        li.appendChild(of);
      }
      li.appendChild(words(r));
      var acts = node('p', 'ws-acts');
      var e = node('a', 'wd-btn', 'Edit…'); e.href = C.list + '/' + r.id; e.setAttribute('data-ws-edit', '');
      e.setAttribute('aria-label', 'Edit “' + r.src + '”');
      var del = btn('Delete', 'ws-danger', 'data-ws-delete');
      del.setAttribute('aria-label', 'Delete “' + r.src + '”');
      del.addEventListener('click', function () { deleteOne(r); });
      acts.appendChild(e); acts.appendChild(del);
      li.appendChild(acts);
      return li;
    }
    function draw(d) {
      last = d;
      ul.innerHTML = '';
      d.sentences.forEach(function (r) { ul.appendChild(row(r)); });
      var t = d.count ? plural(d.count, 'sentence') + ' of yours' + (d.look ? ', ' + n(d.look) + ' ' + (d.look === 1 ? 'needs' : 'need') + ' a look' : '') : '';
      if (!d.count) t = 'No sentence of yours yet. Add one: it is asked before every other sentence of its words.';
      else if (input.value.trim()) t = plural(d.shown, 'sentence') + ' found of ' + n(d.count) + '.';
      counts.textContent = t;
      all.hidden = !d.count;
    }
    function load() {
      return getJ('/words/api/own-list?' + pq() + '&q=' + encodeURIComponent(input.value.trim())).then(draw, function (e) { counts.textContent = e.message; });
    }
    function deleteOne(r) {
      getJ('/words/api/own-delete-plan?' + pq() + '&id=' + r.id).then(function (p) {
        whereSheet('Delete this sentence?', '“' + r.src + '” will be deleted. No progress of its words will be lost.', p.choice, {
          plain: 'Delete', everywhere: 'Delete on every device', here: 'Delete on this device only',
          everyNote: function (o) { return 'It will be deleted here and on ' + o + ' at the next sync.'; },
          hereNote: function (o, many) { return o + (many ? ' keep' : ' keeps') + ' it.'; }
        }, function (where) {
          return postJ('/words/api/own-delete', {code: C.code, gloss: C.gloss, id: r.id, where: where}).then(function (x) {
            say(x.gone ? x.said : 'The sentence is deleted.');
            return load();
          });
        });
      }, function (e) {
        if (/no such sentence/.test(e.message)) { say('It was already deleted.'); load(); } else say(e.message, true);
      });
    }
    all.addEventListener('click', function () {
      getJ('/words/api/own-delete-plan?' + pq() + '&all=1').then(function (p) {
        var k = p.count;
        var s = whereSheet('Delete all your sentences?', (k === 1 ? 'Your one sentence in ' + C.name + ' will be deleted.' : 'All ' + plural(k, 'sentence') + ' of yours in ' + C.name +
          ' will be deleted.') + ' No progress of a word will be lost.', p.choice, {
          plain: 'Delete ' + plural(k, 'sentence'), everywhere: 'Delete ' + plural(k, 'sentence') + ' on every device',
          here: 'Delete them on this device only',
          everyNote: function (o) { return 'They will be deleted here and on ' + o + ' at the next sync.'; },
          hereNote: function (o, many) { return o + (many ? ' keep' : ' keeps') + ' them.'; }
        }, function (where) {
          return postJ('/words/api/own-delete-all', {code: C.code, gloss: C.gloss, where: where, confirm: true}).then(function (x) {
            say(plural(x.deleted, 'sentence') + ' deleted.');
            return load();
          });
        });
        s.box.setAttribute('data-ws-delete-all-sheet', '');
      }, function (e) { say(e.message, true); });
    });
    input.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(load, 180); });
    input.addEventListener('keydown', function (e) { if (e.key === 'Escape' && input.value) { input.value = ''; load(); } });
    load();
    return {reload: load, last: function () { return last; }};
  }

  /* ---------------------------------------------------------------- adding, editing */
  var E = null;
  function Edit() {
    var sid = R.dataset.wsId || '';
    var st = {src: '', dst: '', words: [], trans: [], links: {}, cur: -1, dirty: false, saving: false, readAt: null};
    line(sid ? 'Loading your sentence…' : '');
    // 1: the two sides
    var p1 = node('section', 'ws-part ws-sides');
    p1.appendChild(node('h2', 'wd-h2', '1 · The sentence and its translation'));
    var l1 = node('label', 'ws-field');
    l1.appendChild(node('span', 'ws-label', 'Your sentence in ' + C.name));
    var src = node('textarea', 'ws-text'); src.rows = 2; src.lang = C.lang; src.dir = C.dir; src.setAttribute('data-ws-src', '');
    src.maxLength = 400; src.setAttribute('autocapitalize', 'sentences');
    l1.appendChild(src);
    var lineEl = node('p', 'ws-line'); lineEl.setAttribute('data-ws-line', ''); lineEl.hidden = true;
    var l2 = node('label', 'ws-field');
    l2.appendChild(node('span', 'ws-label', 'Its translation in ' + C.gname));
    var dst = node('textarea', 'ws-text'); dst.rows = 2; dst.lang = C.glang; dst.dir = C.gdir; dst.setAttribute('data-ws-dst', '');
    dst.maxLength = 400;
    l2.appendChild(dst);
    var acts1 = node('p', 'ws-acts1');
    var tr = btn('Translate it', '', 'data-ws-translate'); tr.hidden = true;
    var show = btn('Show the words', 'wd-primary', 'data-ws-read');
    acts1.appendChild(show); acts1.appendChild(tr);
    p1.appendChild(l1); p1.appendChild(lineEl); p1.appendChild(l2); p1.appendChild(acts1);
    // 2 and 3: the words, and one word at a time
    var p2 = node('section', 'ws-part ws-words'); p2.hidden = true;
    p2.appendChild(node('h2', 'wd-h2', '2 · The words it counts for'));
    var hint = node('p', 'ws-hint wd-dim');
    p2.appendChild(hint);
    var stage = node('div', 'ws-stage');
    var rows = node('div', 'ws-rows');
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'); svg.setAttribute('class', 'ws-ties'); svg.setAttribute('aria-hidden', 'true');
    var srow = node('div', 'ws-row-src'); srow.lang = C.lang; srow.dir = C.dir; srow.setAttribute('data-ws-src-row', '');
    srow.setAttribute('role', 'group'); srow.setAttribute('aria-label', 'The words of your sentence');
    var drow = node('div', 'ws-row-dst'); drow.lang = C.glang; drow.dir = C.gdir; drow.setAttribute('data-ws-dst-row', '');
    drow.setAttribute('role', 'group'); drow.setAttribute('aria-label', 'The words of the translation');
    rows.appendChild(svg); rows.appendChild(srow); rows.appendChild(drow);
    var aside = node('div', 'ws-panel'); aside.setAttribute('data-ws-panel-wide', ''); aside.hidden = true;
    stage.appendChild(rows); stage.appendChild(aside);
    p2.appendChild(stage);
    var p3 = node('section', 'ws-part ws-save'); p3.hidden = true;
    var sum = node('p', 'ws-sum'); sum.setAttribute('data-ws-sum', ''); sum.setAttribute('role', 'status');
    var save = btn('Save', 'wd-primary', 'data-ws-save');
    var cancel = node('a', 'wd-btn', 'Cancel'); cancel.href = C.back; cancel.setAttribute('data-ws-cancel', '');
    var sacts = node('p', 'ws-acts1'); sacts.appendChild(save); sacts.appendChild(cancel);
    p3.appendChild(sum); p3.appendChild(sacts);
    R.appendChild(p1); R.appendChild(p2); R.appendChild(p3);

    if (window.ParsehMT && ParsehMT.has) {
      ParsehMT.has(C.code, C.gloss).then(function (own) {
        if (!own) return;
        tr.hidden = false;
        tr.title = 'A first translation made now by ' + (own.name || 'the translator') + ' on this device; change it as you like';
      }, function () {});
    }
    tr.addEventListener('click', function () {
      if (!src.value.trim()) { say('Type the sentence first.', true); src.focus(); return; }
      tr.disabled = true; tr.textContent = 'Translating it…';
      ParsehMT.reading(C.code, C.gloss, src.value.trim()).then(function (res) {
        tr.disabled = false; tr.textContent = 'Translate it';
        dst.value = res.text || ''; dirty(); dst.focus();
      }, function (e) {
        tr.disabled = false; tr.textContent = 'Translate it';
        say('The translation could not be made here: ' + ((e && e.message) || 'the translator failed') + '.', true);
      });
    });

    // ----- leaving with a change asks once
    var backReg = null;
    function dirty() {
      if (st.dirty) return;
      st.dirty = true;
      if (window.ParsehPage && ParsehPage.pushBack) {
        backReg = ParsehPage.pushBack(function () {
          backReg = null;
          if (window.confirm('Leave without saving your sentence?')) { st.dirty = false; history.back(); return true; }
          st.dirty = false; dirty();
          return true;
        });
      }
    }
    window.addEventListener('beforeunload', function (e) { if (st.dirty && !st.saving) { e.preventDefault(); e.returnValue = ''; } });
    qa('[data-ws-back], [data-ws-cancel]').forEach(function (a) {
      a.addEventListener('click', function (e) {
        if (st.dirty && !window.confirm('Leave without saving your sentence?')) { e.preventDefault(); return; }
        st.dirty = false;
      });
    });
    src.addEventListener('input', function () { dirty(); stale(); });
    dst.addEventListener('input', function () { dirty(); stale(); });
    function stale() {
      if (st.readAt && (src.value.trim() !== st.src || dst.value.trim() !== st.dst)) {
        show.textContent = 'Show the words again';
        hint.textContent = 'You changed the text: Show the words again to tie the words anew.';
        save.disabled = true;
      }
    }

    // ----- the words read
    function read(keep) {
      var s = src.value.trim(), d = dst.value.trim();
      if (!s) { say('Type your sentence first.', true); src.focus(); return Promise.resolve(); }
      if (!d) { say('Type its translation too: a word is tied to its words in it.', true); dst.focus(); return Promise.resolve(); }
      show.disabled = true;
      return postJ('/words/api/own-words', {code: C.code, gloss: C.gloss, src: s, dst: d}).then(function (got) {
        show.disabled = false; show.textContent = 'Show the words again';
        var old = st.links, oldWords = st.words;
        st.src = got.src; st.dst = got.dst; st.words = got.words; st.trans = got.translation; st.readAt = Date.now();
        st.links = {}; st.cur = -1;
        st.words.forEach(function (w, i) {
          var k = keep && keep[w.at + ':' + w.len];
          var o = !k && oldWords.length ? oldLink(old, oldWords, w) : null;
          if (k) st.links[i] = k;
          else if (o) st.links[i] = o;
          else if (!keep && w.proposed) st.links[i] = {tick: true, meaning: w.proposed.meaning, own: false, ties: w.proposed.ties.slice(), proposed: true};
        });
        if (keep) {
          // a saved word the reading cuts differently now: kept as it was saved, as one word
          Object.keys(keep).forEach(function (k) {
            var l = keep[k];
            if (st.words.some(function (w) { return w.at + ':' + w.len === k; })) return;
            st.words.push({form: l.form, at: l.at, len: l.len, pack: !l.word_own, key: l.key, head: l.head, units: [], pieces: l.pieces});
            st.links[st.words.length - 1] = l;
          });
          st.words.sort(function (a, b) { return a.at - b.at; });
          var re = {};
          st.words.forEach(function (w, i) { var l = keep[w.at + ':' + w.len]; if (l) re[i] = l; else if (st.links[i]) re[i] = st.links[i]; });
          st.links = re;
        }
        lineEl.textContent = got.line || '';
        lineEl.hidden = !got.line;
        p2.hidden = false; p3.hidden = false; save.disabled = false;
        draw();
        align();
      }, function (e) { show.disabled = false; say(e.message, true); });
    }
    function oldLink(old, oldWords, w) {
      for (var i = 0; i < oldWords.length; i++) if (old[i] && oldWords[i].form === w.form && oldWords[i].at === w.at) {
        var l = old[i];
        var ties = (l.ties || []).filter(function (t) { return st.dst.substr(t[0], t[1]) === (oldTie(t)); });
        // theirs still, unless the new text took a tie of theirs away
        return {tick: l.tick, meaning: l.meaning, own: l.own, ties: ties, theirs: !!l.theirs && ties.length === (l.ties || []).length};
      }
      return null;
    }
    var prevDst = '';
    function oldTie(t) { return prevDst.substr(t[0], t[1]); }
    show.addEventListener('click', function () { prevDst = st.dst; read(); });

    // the sentence model's links, where it is installed: a tie only for a ticked word that has none yet and whose ties
    // nobody has decided (`theirs`: the person tied or untied it, or saved it so).  The answer comes late, after what
    // they did meanwhile: the word whose panel is open is in their hands too (a tap on a word tied under their finger
    // would untie it), and the panel is left as it is, with what is being typed in it.  An answer asked for words read
    // again since is not for these words
    function align() {
      var asked = st.words;
      postJ('/words/api/own-align', {code: C.code, gloss: C.gloss, src: st.src, dst: st.dst}).then(function (a) {
        if (st.words !== asked || !a.available || !(a.links || []).length) return;
        var changed = false;
        a.links.forEach(function (ij) {
          var l = st.links[ij[0]], t = st.trans[ij[1]];
          if (ij[0] === st.cur || !l || !l.tick || l.theirs || !t || (l.ties || []).length) return;
          l.ties = [[t.at, t.len]]; changed = true;
        });
        if (!changed) return;
        var f = document.activeElement, on = f && (f.hasAttribute('data-ws-w') ? 'data-ws-w' : f.hasAttribute('data-ws-t') ? 'data-ws-t' : '');
        chips(); summary(); lines();
        // a word's button that had the keyboard has it again
        if (on) q('[' + on + '="' + f.getAttribute(on) + '"]').focus({preventScroll: true});
      }, function () { /* a help, never a fault */ });
    }

    function tieNum(i) {
      var k = 0;
      for (var j = 0; j <= i; j++) if (st.links[j] && st.links[j].tick) k++;
      return k;
    }
    function tiedBy(t) {
      var out = [];
      st.words.forEach(function (w, i) {
        var l = st.links[i];
        if (l && l.tick && (l.ties || []).some(function (x) { return x[0] === t.at && x[1] === t.len; })) out.push(i);
      });
      return out;
    }
    function chipOf(t, i, side) {
      var b = node('button', 'ws-w');
      b.type = 'button';
      b.textContent = t.form;
      if (side === 'src') {
        var w = t, l = st.links[i];
        b.setAttribute('data-ws-w', String(i));
        if (w.pack) { b.classList.add('ws-pack'); }
        if (l && l.tick) { b.classList.add('ws-on'); b.appendChild(node('span', 'ws-num', String(tieNum(i)))); }
        if (i === st.cur) b.classList.add('ws-cur');
        if (l && l.why) { b.classList.add('ws-look'); b.title = l.why; b.appendChild(node('span', 'ws-look-mark', '!')); }
        b.setAttribute('aria-pressed', l && l.tick ? 'true' : 'false');
        b.setAttribute('aria-label', w.form + (w.pack ? ', in the pack' : '') + (l && l.tick ? ', counts: ' + l.meaning : '') +
          (l && l.why ? ', needs a look: ' + l.why : ''));
        b.addEventListener('click', function () { pick(i); });
      } else {
        var by = tiedBy(t);
        b.setAttribute('data-ws-t', String(i));
        if (by.length) { b.classList.add('ws-tied'); by.forEach(function (j) { b.appendChild(node('span', 'ws-num', String(tieNum(j)))); }); }
        var cur = st.links[st.cur];
        var mine = cur && (cur.ties || []).some(function (x) { return x[0] === t.at && x[1] === t.len; });
        if (mine) b.classList.add('ws-cur');
        b.setAttribute('aria-pressed', mine ? 'true' : 'false');
        b.addEventListener('click', function () { tie(i); });
      }
      return b;
    }
    function chips() {
      srow.innerHTML = ''; drow.innerHTML = '';
      st.words.forEach(function (w, i) { srow.appendChild(chipOf(w, i, 'src')); });
      st.trans.forEach(function (t, i) { drow.appendChild(chipOf(t, i, 'dst')); });
    }
    function draw() {
      chips();
      hint.textContent = narrow() ?
        'Tap a word to say whether the sentence counts for it, its meaning, and its words in the translation. Words with a dot are in the practice pack.' :
        'Click a word to say whether the sentence counts for it, its meaning, and its words in the translation (click them in the lower row). Words with a dot are in the practice pack.';
      summary();
      lines();
      if (st.cur >= 0 && !narrow()) panel(aside, st.cur);
      if (open && open.ws && open.ws.i >= 0) panel(open.body, open.ws.i, open);
    }
    function lines() {
      while (svg.firstChild) svg.removeChild(svg.firstChild);
      if (narrow()) return;
      var box = rows.getBoundingClientRect();
      svg.setAttribute('width', String(box.width)); svg.setAttribute('height', String(box.height));
      st.words.forEach(function (w, i) {
        var l = st.links[i];
        if (!l || !l.tick) return;
        var a = q('[data-ws-w="' + i + '"]', srow);
        (l.ties || []).forEach(function (t) {
          var j = -1;
          st.trans.forEach(function (x, k) { if (x.at === t[0] && x.len === t[1]) j = k; });
          var b = j >= 0 && q('[data-ws-t="' + j + '"]', drow);
          if (!a || !b) return;
          var ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
          var p = document.createElementNS('http://www.w3.org/2000/svg', 'line');
          p.setAttribute('x1', String(ra.left + ra.width / 2 - box.left)); p.setAttribute('y1', String(ra.bottom - box.top));
          p.setAttribute('x2', String(rb.left + rb.width / 2 - box.left)); p.setAttribute('y2', String(rb.top - box.top));
          p.setAttribute('class', i === st.cur ? 'ws-tie ws-tie-cur' : 'ws-tie');
          svg.appendChild(p);
        });
      });
    }
    window.addEventListener('resize', function () { lines(); });

    function ticked() { return st.words.map(function (w, i) { return st.links[i] && st.links[i].tick ? i : -1; }).filter(function (i) { return i >= 0; }); }
    function summary() {
      var t = ticked();
      var bad = t.filter(function (i) { return !st.links[i].meaning; });
      if (!t.length) sum.textContent = 'No word is ticked yet: tick at least one word the sentence counts for.';
      else sum.textContent = 'Counts for ' + plural(t.length, 'word') + ': ' + t.map(function (i) {
        return st.words[i].form + (st.links[i].meaning ? ' (' + st.links[i].meaning + ')' : ' (no meaning yet)');
      }).join(', ') + '.' + (bad.length ? ' Choose a meaning for ' + bad.map(function (i) { return st.words[i].form; }).join(', ') + '.' : '');
      sum.classList.toggle('wd-bad', !t.length || !!bad.length);
    }

    function pick(i) {
      st.cur = i;
      if (narrow()) {
        var w = st.words[i];
        var s = sheet(w.form, 'data-ws-word-sheet');
        s.ws = {i: i};
        s.head.lang = C.lang; s.head.dir = C.dir;
        s.onclose = function () { st.cur = -1; draw(); };
        panel(s.body, i, s);
        var done = btn('Done', 'wd-primary', 'data-ws-done');
        done.addEventListener('click', close);
        s.acts.appendChild(done);
        draw();
      } else {
        aside.hidden = false;
        draw();
        panel(aside, i);
      }
    }
    function tie(j) {
      var l = st.links[st.cur];
      if (st.cur < 0) { say('First choose the word of your sentence these words answer.'); return; }
      if (!l) l = st.links[st.cur] = {tick: true, meaning: '', own: false, ties: []};
      var t = st.trans[j];
      var k = -1;
      (l.ties || []).forEach(function (x, m) { if (x[0] === t.at && x[1] === t.len) k = m; });
      if (k >= 0) l.ties.splice(k, 1); else { l.ties = (l.ties || []).concat([[t.at, t.len]]); l.tick = true; }
      l.proposed = false;
      l.theirs = true;
      dirty();
      draw();
    }
    function panel(into, i, s) {
      var w = st.words[i], l = st.links[i] || (st.links[i] = {tick: false, meaning: '', own: false, ties: []});
      into.innerHTML = '';
      into.setAttribute('data-ws-panel', String(i));
      if (!s) {
        var h = node('h3', 'ws-p-head', w.form); h.lang = C.lang; h.dir = C.dir;
        into.appendChild(h);
      }
      var about = node('p', 'ws-p-about wd-dim');
      about.textContent = w.pack ? (w.head && w.head !== w.form ? 'In the practice pack as ' + w.head + (w.pos ? ' (' + w.pos + ')' : '') + '.' :
        'In the practice pack' + (w.pos ? ' (' + w.pos + ')' : '') + '.') :
        'The practice pack does not teach this word: ticked, it is studied as a word of your own, with the meaning you give it.';
      if (w.pieces && w.pieces.length > 1) about.textContent += ' Its pieces stand apart in the sentence.';
      into.appendChild(about);
      var tl = node('label', 'wd-check ws-tick');
      var tb = node('input'); tb.type = 'checkbox'; tb.checked = !!l.tick; tb.setAttribute('data-ws-tick', '');
      tl.appendChild(tb); tl.appendChild(node('span', null, 'This sentence counts for this word'));
      tb.addEventListener('change', function () {
        l.tick = tb.checked; l.proposed = false;
        if (l.tick && !l.meaning && w.proposed) { l.meaning = w.proposed.meaning; if (!(l.ties || []).length) l.ties = w.proposed.ties.slice(); }
        dirty(); draw();
      });
      into.appendChild(tl);
      if (l.proposed) into.appendChild(node('p', 'ws-proposed wd-dim', 'Proposed by Parseh from the translation: change anything that is not right.'));
      var fs = node('fieldset', 'ws-meanings');
      fs.appendChild(node('legend', null, 'Its meaning here'));
      var name = 'ws-m-' + i + '-' + (s ? 's' : 'w');
      var any = false;
      (w.units || []).forEach(function (u, k) {
        // a unit's heading only where it groups several meanings: one meaning a unit says nothing more as a heading
        if ((w.units || []).length > 1 && u.meanings.length > 1) {
          fs.appendChild(node('p', 'ws-unit', 'Taught together:'));
        }
        u.meanings.forEach(function (m) {
          var r = node('label', 'wd-check ws-m');
          r.setAttribute('data-ws-unit', u.unit);
          var rb = node('input'); rb.type = 'radio'; rb.name = name; rb.value = m.shown; rb.setAttribute('data-ws-meaning', m.shown);
          rb.checked = !l.own && l.meaning === m.shown;
          if (rb.checked) any = true;
          var sp = node('span', null, m.shown); sp.lang = C.glang; sp.dir = C.gdir;
          r.appendChild(rb); r.appendChild(sp);
          rb.addEventListener('change', function () { if (rb.checked) { l.meaning = m.shown; l.own = false; l.tick = true; l.proposed = false; dirty(); draw(); } });
          fs.appendChild(r);
        });
      });
      var orow = node('div', 'ws-other');
      var ol = node('label', 'wd-check ws-m');
      var orb = node('input'); orb.type = 'radio'; orb.name = name; orb.setAttribute('data-ws-other-pick', '');
      var oin = node('input', 'ws-other-text'); oin.type = 'text'; oin.maxLength = 300; oin.lang = C.glang; oin.dir = C.gdir;
      oin.setAttribute('data-ws-other', '');
      oin.placeholder = w.pack ? 'Another meaning…' : 'Its meaning in ' + C.gname;
      oin.setAttribute('aria-label', w.pack ? 'Another meaning, typed by you' : 'Its meaning in ' + C.gname);
      if ((l.own || !w.pack) && l.meaning) { orb.checked = true; oin.value = l.meaning; }
      else if (!w.pack) orb.checked = true;
      if (w.pack) { ol.appendChild(orb); ol.appendChild(node('span', null, 'My own:')); orow.appendChild(ol); }
      orow.appendChild(oin);
      function other() {
        var v = oin.value.trim();
        orb.checked = true;
        l.meaning = v; l.own = true; if (v) l.tick = true; l.proposed = false;
        dirty(); summary(); markSrc();
      }
      oin.addEventListener('input', other);
      oin.addEventListener('focus', function () { if (!orb.checked && w.pack) { orb.checked = true; if (oin.value.trim()) other(); } });
      orb.addEventListener('change', function () { if (orb.checked) { oin.focus(); other(); } });
      fs.appendChild(orow);
      into.appendChild(fs);
      if (w.pack && w.entries) {
        var dl = node('details', 'ws-dict');
        var sm = node('summary', null, 'In the dictionary');
        dl.appendChild(sm);
        var dbox = node('div', 'ws-dict-box');
        dl.appendChild(dbox);
        dl.addEventListener('toggle', function () {
          if (!dl.open || dbox.childNodes.length) return;
          dbox.textContent = 'Loading…';
          getJ('/words/api/entries?' + pq() + '&key=' + encodeURIComponent(w.key)).then(function (d) {
            dbox.innerHTML = d.html || '<p class="wd-dim">The pack keeps no dictionary entry of this word.</p>';
          }, function (e) { dbox.textContent = e.message; });
        });
        into.appendChild(dl);
      }
      var th = node('p', 'ws-ties-head', 'Its words in the translation');
      into.appendChild(th);
      if (s || narrow()) {
        var tr2 = node('div', 'ws-row-dst ws-in-panel'); tr2.lang = C.glang; tr2.dir = C.gdir;
        tr2.setAttribute('data-ws-panel-dst', '');
        st.trans.forEach(function (t, j) {
          var b = node('button', 'ws-w');
          b.type = 'button'; b.textContent = t.form;
          var on = (l.ties || []).some(function (x) { return x[0] === t.at && x[1] === t.len; });
          if (on) b.classList.add('ws-cur');
          b.setAttribute('aria-pressed', on ? 'true' : 'false');
          b.setAttribute('data-ws-pt', String(j));
          b.addEventListener('click', function () { tie(j); });
          tr2.appendChild(b);
        });
        into.appendChild(tr2);
        into.appendChild(node('p', 'wd-dim ws-small', 'Tap a word to tie it; tap it again to untie it.'));
      } else {
        into.appendChild(node('p', 'wd-dim ws-small', (l.ties || []).length ?
          'Tied: ' + l.ties.map(function (t) { return st.dst.substr(t[0], t[1]); }).join(', ') + '. Click a word of the translation to tie or untie it.' :
          'Click its words in the translation, in the lower row, to tie them.'));
      }
      if (!s) {
        var dn = btn('Done', '', 'data-ws-done');
        dn.addEventListener('click', function () { st.cur = -1; aside.hidden = true; draw(); });
        into.appendChild(dn);
      }
    }
    function markSrc() {
      st.words.forEach(function (w, i) {
        var b = q('[data-ws-w="' + i + '"]', srow), l = st.links[i];
        if (b) { b.classList.toggle('ws-on', !!(l && l.tick)); b.setAttribute('aria-pressed', l && l.tick ? 'true' : 'false'); }
      });
    }

    save.addEventListener('click', function () {
      var t = ticked();
      if (!t.length) { say('Tick at least one word the sentence counts for.', true); return; }
      var none = t.filter(function (i) { return !String(st.links[i].meaning || '').trim(); });
      if (none.length) { say('Choose a meaning for ' + st.words[none[0]].form + '.', true); pick(none[0]); return; }
      var body = {code: C.code, gloss: C.gloss, id: sid || null, src: st.src, dst: st.dst, words: t.map(function (i) {
        var w = st.words[i], l = st.links[i];
        var o = {at: w.at, len: w.len, meaning: String(l.meaning).trim(), own: !!l.own, ties: l.ties || []};
        if (w.pack && w.key) o.key = w.key;
        if (w.pieces) o.pieces = w.pieces;
        return o;
      })};
      save.disabled = true; st.saving = true;
      postJ('/words/api/own-save', body).then(function (r) {
        st.dirty = false;
        if (backReg && window.ParsehPage && ParsehPage.popBack) { try { ParsehPage.popBack(backReg); } catch (e) { /* */ } backReg = null; }
        var to = R.dataset.backUrl.indexOf('/study') >= 0 ? R.dataset.backUrl : C.list + '?saved=' + r.id;
        location.href = to;
      }, function (e) { save.disabled = false; st.saving = false; say(e.message, true); });
    });

    if (sid) {
      getJ('/words/api/own-get?' + pq() + '&id=' + sid).then(function (d) {
        line(d.look ? 'Some words of this sentence need a look: the practice pack changed since you saved it.' : '');
        src.value = d.src; dst.value = d.dst;
        var keep = {};
        d.words.forEach(function (l) { keep[l.at + ':' + l.len] = {tick: true, meaning: l.meaning, own: !!l.own, ties: l.ties || [], theirs: true, form: l.form,
          at: l.at, len: l.len, key: l.key, head: l.head, word_own: l.word_own, pieces: l.pieces, why: l.state === 'look' ? l.why : ''}; });
        read(keep);   // a link that needs a look keeps `why`: its chip is drawn dashed with a "!" at every redraw
      }, function (e) { line(cap(e.message) + '.', true); });
    } else {
      // a chunk sent from a book's or a video's words (lib/words.js missingWords): its two sides filled in, its words shown
      var given = new URLSearchParams(location.search);
      if (given.get('src') && given.get('dst')) {
        src.value = given.get('src').slice(0, 400); dst.value = given.get('dst').slice(0, 400);
        dirty(); read();
      } else src.focus();
    }
    return {state: function () { return st; }, relayout: function () { if (open && open.ws) close(); draw(); },
            draw: draw};
  }

  var L = null;
  if (R.dataset.wsPage === 'list') L = List(); else E = Edit();
  window.ParsehOwnSentences = {list: function () { return L; }, edit: function () { return E; }};
})();

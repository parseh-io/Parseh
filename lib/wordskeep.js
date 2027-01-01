/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Parseh — the Words door's files (a0.8.11, lib/wordskeep.py, docs/words-files.md).

   [data-wk]          the card "Backup and export": for oneself (Back up my Words, Put a backup back…) and for other
                      people (Export for others…, Take in someone's export…).  On /words/, a pair's page
                      (data-wk-pair), Settings → Backups, and the app's Settings → Backups.
   [data-wk-export]   /words/<pair>/export: what goes in the file, each thing with its tick.

   A chosen file is read whole by the server before anything is said of it, and it is known for what it is whichever
   button chose it.  Nothing is changed before the second press.  Putting a backup back is two buttons that say what
   each does.  In the app a file is saved and chosen by the app's own way (ParsehBridge.saveUrl, pickFile). */
(function () {
  'use strict';
  if (window.ParsehWordsKeep) return;
  var API = '/words/api/', html = document.documentElement;

  function q(s, r) { return (r || document).querySelector(s); }
  function qa(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function node(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function add(box) { for (var i = 1; i < arguments.length; i++) if (arguments[i]) box.appendChild(arguments[i]); return box; }
  function btn(label, attr, run, cls) {
    var b = node('button', 'wk-btn' + (cls ? ' ' + cls : ''), label);
    b.type = 'button';
    b.setAttribute(attr, '');
    b.addEventListener('click', function () { run(b); });
    return b;
  }
  function n(x) { return Number(x || 0).toLocaleString('en-GB'); }
  function many(k, one, more) { return n(k) + ' ' + (k === 1 ? one : (more || one + 's')); }
  function list(bits) {
    bits = bits.filter(Boolean);
    return bits.length > 1 ? bits.slice(0, -1).join(', ') + ' and ' + bits[bits.length - 1] : (bits[0] || '');
  }
  function files(l) { return list(l.slice(0, 5).map(function (x) { return '“' + x + '”'; }).concat(l.length > 5 ? [many(l.length - 5, 'more file')] : [])); }
  function size(b) { return b >= 1e6 ? (b / 1e6).toFixed(1) + ' MB' : b >= 1e3 ? Math.round(b / 1e3) + ' kB' : n(b) + ' bytes'; }
  var MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  // the day as it was where the file was made ("2027-01-01T14:05:00+01:00": the 1st, 14:05, wherever it is read)
  function day(iso, hour) {
    var m = /^(\d{4})-(\d\d)-(\d\d)(?:T(\d\d:\d\d))?/.exec(iso || '');
    if (!m) return 'a day that is not known';
    return Number(m[3]) + ' ' + MONTHS[Number(m[2]) - 1] + ' ' + m[1] + (hour && m[4] ? ', ' + m[4] : '');
  }
  function pairName(p) { return p.name + ' · ' + p.gloss_name; }

  function answer(r) {
    return r.json().catch(function () { return {}; }).then(function (d) {
      if (!r.ok || d.ok === false) throw Object.assign(new Error(d.error || ('the computer answered ' + r.status)), {stuck: d.stuck});
      return d;
    });
  }
  function away() { throw new Error('The computer cannot be reached.'); }
  function getJ(what) { return fetch(API + what, {credentials: 'same-origin'}).then(answer, away); }
  function postJ(what, body) {
    return fetch(API + what, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                              body: JSON.stringify(body)}).then(answer, away);
  }
  // lib/appbridge.js comes after the page (lib/parseh.js adds it): waited for, briefly
  function bridge() {
    return new Promise(function (done) {
      var k = 0;
      (function wait() {
        if (window.ParsehBridge || ++k > 100) return done(window.ParsehBridge || null);
        setTimeout(wait, 40);
      })();
    });
  }
  function inApp() { return html.hasAttribute('data-app'); }
  function save(url, name) {
    return bridge().then(function (B) {
      if (B) return B.saveUrl(url, name || '');
      location.href = url;
      return {saved: true, how: 'download'};
    });
  }
  function pick() {
    return bridge().then(function (B) { return B ? B.pickFile(['.zip', 'application/zip'], false) : []; })
      .then(function (l) { return (l || [])[0] || null; });
  }

  /* ---------------------------------------------------------------- the sheet: closed by ×, its backdrop, Escape and
     Android's back; while something is being written it does not close */
  var open = null;
  function sheet(title) {
    close(true);
    var back = node('div', 'wk-back'), box = node('div', 'wk-sheet'), head = node('div', 'wk-head');
    var h = node('h2', null, title), x = btn('×', 'data-wk-close', function () { close(); }, 'wk-x');
    x.setAttribute('aria-label', 'Close');
    box.setAttribute('role', 'dialog'); box.setAttribute('aria-modal', 'true'); box.setAttribute('aria-label', title);
    var body = node('div', 'wk-body'), said = node('p', 'wk-said'), acts = node('div', 'wk-acts');
    said.setAttribute('role', 'status');
    add(back, add(box, add(head, h, x), body, said, acts));
    var s = {el: back, body: body, acts: acts, was: document.activeElement, busy: false, after: null};
    s.say = function (text, bad) { said.textContent = text || ''; said.classList.toggle('wk-bad', !!bad); };
    s.work = function (text) { s.busy = true; qa('button', box).forEach(function (b) { b.disabled = true; }); s.say(text); };
    s.fill = function (title2, content, actions) {
      s.busy = false; s.say(''); h.textContent = title2; box.setAttribute('aria-label', title2); x.disabled = false;
      body.textContent = ''; acts.textContent = '';
      content.forEach(function (c) { if (c) body.appendChild(c); });
      actions.forEach(function (a) { acts.appendChild(a); });
      body.scrollTop = 0;
      var f = q('.wk-primary', acts) || q('button:not([disabled])', acts) || x;
      f.focus({preventScroll: true});
    };
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    document.body.appendChild(back);
    if (window.ParsehPage && ParsehPage.pushBack) {
      s.reg = ParsehPage.pushBack(function () {
        if (s.busy) return true;
        s.reg = null; close(); return true;
      });
    }
    open = s;
    x.focus({preventScroll: true});
    return s;
  }
  function close(force) {
    var s = open;
    if (!s || (s.busy && !force)) return;
    open = null;
    if (s.reg && window.ParsehPage && ParsehPage.popBack) { try { ParsehPage.popBack(s.reg); } catch (e) { /* gone */ } }
    s.el.remove();
    if (s.was && document.contains(s.was)) s.was.focus({preventScroll: true});
    if (s.after) s.after();
  }
  document.addEventListener('keydown', function (e) {
    if (!open) return;
    if (e.key === 'Escape') { e.preventDefault(); close(); return; }
    if (e.key !== 'Tab') return;
    var f = qa('button:not([disabled]), input, a[href], summary', open.el), i = f.indexOf(document.activeElement);
    if (!f.length) return;
    if (e.shiftKey && i <= 0) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && i === f.length - 1) { e.preventDefault(); f[0].focus(); }
  });
  function cancel() { return btn('Cancel', 'data-wk-cancel', function () { close(); }, 'wk-foot'); }
  // a button that says on its second line what it does
  function choice(label, note, attr, run, cls) {
    var b = btn('', attr, run, 'wk-choice' + (cls ? ' ' + cls : ''));
    return add(b, node('span', 'wk-choice-label', label), node('span', 'wk-choice-note', note));
  }

  /* ---------------------------------------------------------------- the card */
  function Card(box) {
    var pair = box.getAttribute('data-wk-pair') || '', st = null, said = null;
    function say(text, bad) { said.textContent = text || ''; said.classList.toggle('wk-bad', !!bad); }
    function changed() {
      // the page's own words, sets and sentences are others now: the page is read again
      if (pair || q('[data-words-page]')) location.reload(); else load();
    }
    function load() {
      return getJ('file-state').then(function (d) { st = d; draw(); }, function (e) {
        if (st) return;
        box.textContent = '';
        add(box, node('h2', 'wk-h', 'Backup and export'), node('p', 'wk-said wk-bad', e.message));
      });
    }
    function draw() {
      box.textContent = '';
      said = node('p', 'wk-said'); said.setAttribute('role', 'status');
      var d = st.day || {}, here = pair ? st.pairs.filter(function (p) { return p.pair === pair; }) : st.pairs;
      var b1 = btn('Back up my Words', 'data-wk-backup', backup, 'wk-strong'), b3 = btn('Export for others…', 'data-wk-export-open', choosePair);
      b1.disabled = !st.present;
      b3.disabled = !here.length;
      var mine = add(node('div', 'wk-part'), node('h3', 'wk-h3', 'For yourself'),
        node('p', 'wk-dim', 'One file with your words in every language: how far you have learned each, your sets, your sentences, the meanings you corrected and your settings here.'),
        add(node('div', 'wk-row'), b1, btn('Put a backup back…', 'data-wk-put', function () { choose('backup'); })),
        node('p', 'wk-dim wk-day', st.present ? (d.at ? 'Last backup: ' + d.said + '. ' : 'Never backed up. ') + 'About ' + size(st.size) + ' before packing.'
                                               : 'Nothing to back up yet.'));
      if (st.stuck.length) mine.appendChild(node('p', 'wk-note wk-bad', 'A backup that did not go in left ' + files(st.stuck) + ' not as ' + (st.stuck.length === 1 ? 'it was' : 'they were') +
        '. What was there before is kept: Parseh puts it back when it starts again. Until then no backup can be put in.'));
      if (st.left_out.length) mine.appendChild(add(node('details', 'wk-more'), node('summary', null, 'Not in the last backup: ' + many(st.left_out.length, 'thing')), node('p', 'wk-dim', st.left_out.join('. ') + '.')));
      if (st.saved.length) mine.appendChild(savedList());
      var more = add(node('details', 'wk-more'), node('summary', null, 'What a backup does not hold'),
        node('p', 'wk-dim', 'The practice packs, the dictionaries, the sounds and the models: they are built or fetched again. When you put a backup back, the page says which packs were there.'));
      mine.appendChild(more);
      var others = add(node('div', 'wk-part'), node('h3', 'wk-h3', 'For other people'),
        node('p', 'wk-dim', 'A file of one language with your sentences, your sets, the words you added and the meanings you typed or corrected. You choose what goes in it. Nothing about your learning is in it.'),
        add(node('div', 'wk-row'), b3, btn('Take in someone’s export…', 'data-wk-take', function () { choose('export'); })));
      if (!here.length) others.appendChild(node('p', 'wk-dim', 'Nothing to export yet: no sentence, set or added word of yours' + (pair ? ' in this language.' : '.')));
      add(box, node('h2', 'wk-h', box.getAttribute('data-wk-title') || 'Backup and export'), add(node('div', 'wk-parts'), mine, others), said);
    }
    function savedList() {
      var det = add(node('details', 'wk-more'), node('summary', null, 'What was here before a backup was put back (' + n(st.saved.length) + ')'));
      st.saved.forEach(function (x) {
        var row = add(node('div', 'wk-row wk-saved'), node('span', 'wk-grow', day(x.at, true) + ' · ' + size(x.size)));
        var a = btn('Save it', 'data-wk-saved-get', function () { save(API + 'file-saved?name=' + encodeURIComponent(x.name), x.name); });
        var b = btn('Put it back…', 'data-wk-saved-put', function () {
          var s = sheet('Put a backup back');
          s.work('Reading it…');
          postJ('file-look-saved', {name: x.name}).then(function (d) { show(s, d, 'backup'); }, function (e) { refused(s, e); });
        });
        a.setAttribute('aria-label', 'Save the copy of ' + day(x.at, true));
        b.setAttribute('aria-label', 'Put back the copy of ' + day(x.at, true));
        det.appendChild(add(row, a, b));
      });
      return det;
    }
    function backup(b) {
      b.disabled = true;
      say('Packing your Words…');
      save(API + 'backup', '').then(function (r) {
        b.disabled = false;
        if (r && r.saved === false) { say('Not saved.'); return; }
        say(r && r.how === 'app' ? 'Saved' + (r.name ? ' as ' + r.name : '') + '.' : 'The backup is being downloaded by your browser.');
        setTimeout(function () { var was = said.textContent; load().then(function () { say(was); }); }, 2500);
      }, function (e) { b.disabled = false; say('Not saved: ' + e.message, true); });
    }
    function choosePair() {
      if (pair) { location.href = '/words/' + pair + '/export'; return; }
      var s = sheet('Export for others'), ul = node('ul', 'wk-pairs');
      st.pairs.forEach(function (p) {
        var a = node('a', 'wk-btn wk-wide', pairName(p));
        a.href = '/words/' + p.pair + '/export';
        ul.appendChild(add(node('li'), a));
      });
      s.fill('Export for others', [node('p', null, 'Of which language?'), ul], [cancel()]);
    }
    function choose(want) {
      pick().then(function (f) {
        if (!f) return;
        var s = sheet(want === 'backup' ? 'Put a backup back' : 'Take in someone’s export');
        s.work('Reading ' + f.name + '…');
        var x = new XMLHttpRequest();
        x.open('POST', API + 'file-look?name=' + encodeURIComponent(f.name || ''));
        x.setRequestHeader('Content-Type', 'application/zip');
        x.onload = function () {
          var d = null;
          try { d = JSON.parse(x.responseText); } catch (e) { /* said below */ }
          if (x.status === 200 && d && d.ok) show(s, d, want);
          else refused(s, new Error((d && d.error) || ('the computer answered ' + x.status)));
        };
        x.onerror = function () { refused(s, new Error('The file could not be sent to Parseh.')); };
        x.send(f);
      }, function (e) { say(e.message, true); });
    }
    function refused(s, e) {
      // (some files could not go back: the words say which, and "nothing was changed" would be false)
      if (e.stuck) s.after = changed;
      s.fill(e.stuck ? 'The backup was not put in' : 'That file cannot be used', [node('p', 'wk-bad', e.message), !e.stuck && node('p', 'wk-dim', 'Nothing was changed here.')],
             [btn('Close', 'data-wk-cancel', function () { close(); }, 'wk-primary')]);
    }
    function show(s, d, want) { if (d.kind === 'backup') showBackup(s, d, want); else showExport(s, d, want); }
    function finished(s, title, lines) {
      s.after = changed;
      s.fill(title, lines.map(function (t) { return node('p', null, t); }), [btn('Done', 'data-wk-done', function () { close(); }, 'wk-primary')]);
    }

    /* ---- a backup: two buttons, each saying what it does */
    function showBackup(s, d, want) {
      var p = d.plan, rows = node('ul', 'wk-list'), packs = [], unknown = [], plus = {}, lose = 0, older = 0, mine = 0, theirs = 0;
      p.pairs.forEach(function (r) {
        var here = r.here, li = node('li');
        add(li, node('b', null, pairName(r)), node('span', null, ': ' + list([many(r.words, 'word') + (r.studied ? ' (' + n(r.studied) + ' studied)' : ''),
          r.sets && many(r.sets, 'set'), r.sentences && many(r.sentences, 'sentence'), r.meanings && many(r.meanings, 'corrected meaning'), r.forgotten && many(r.forgotten, 'forgotten word')]) + '.'),
          node('span', 'wk-dim', ' Here now: ' + (here.words || here.sets || here.sentences ? list([here.words && many(here.words, 'word') + (here.studied ? ' (' + n(here.studied) + ' studied)' : ''), here.sets && many(here.sets, 'set'),
            here.sentences && many(here.sentences, 'sentence')]) : 'nothing') + '.'));
        rows.appendChild(li);
        if (r.pack && !r.pack_here && !r.unknown) packs.push(pairName(r));
        if (r.unknown) unknown.push(r.pair);
        Object.keys(r.add).forEach(function (k) { plus[k] = (plus[k] || 0) + r.add[k]; });
        lose += r.lose; older += r.older; mine += here.studied; theirs += r.studied;
      });
      var comes = list([plus.words && many(plus.words, 'word'), plus.sets && many(plus.sets, 'set'), plus.sentences && many(plus.sentences, 'sentence'), plus.meanings && many(plus.meanings, 'corrected meaning'),
                        plus.forgotten && many(plus.forgotten, 'forgotten word'), plus.settings && 'the settings of ' + many(plus.settings, 'language')]);
      p.only_here.forEach(function (r) { mine += r.studied; lose += r.studied; });
      // in numbers, before it is pressed: what is replaced, what goes, what returns to an earlier day
      var gone = 'The ' + many(mine, 'word') + ' studied here ' + (mine === 1 ? 'is' : 'are') + ' replaced by the ' + n(theirs) + ' in the backup. ' +
        (lose ? n(lose) + (lose === 1 ? ' is not in it and goes. ' : ' are not in it and go. ') : '') +
        (older ? n(older) + (older === 1 ? ' goes' : ' go') + ' back to how well you knew ' + (older === 1 ? 'it' : 'them') + ' then. ' : '') +
        (p.only_here.length ? list(p.only_here.map(pairName)) + (p.only_here.length === 1 ? ' is' : ' are') + ' not in it and ' + (p.only_here.length === 1 ? 'goes' : 'go') + ' too. ' : '');
      var unread = p.unread.length && node('p', 'wk-note', 'Parseh cannot read ' + files(p.unread) + ' here. Nothing of ' + (p.unread.length === 1 ? 'it' : 'them') + ' is lost: ' +
        (p.unread.length === 1 ? 'it stays' : 'they stay') + ' on this computer, in no backup.');
      var ask = node('p', 'wk-note', 'Asking ' + list(d.partners) + ' for newer learning…'); ask.setAttribute('data-wk-partners', '');
      var content = [
        want !== 'backup' && node('p', 'wk-note', 'This file is a backup, not an export: it also holds how far its words were learned.'),
        node('p', null, 'Made on ' + day(p.made, true) + (p.version ? ', with Parseh ' + p.version : '') + '. It holds:'), rows,
        packs.length && node('p', 'wk-note', 'Practice packs are not in a backup. Get or build again, on the language’s page: ' + list(packs) + '.'),
        unknown.length && node('p', 'wk-note', 'This Parseh does not have the language of ' + list(unknown) + '. Its words are kept, and come back once the language is added in Settings → Languages.'),
        unread,
        d.partners.length && ask,
        p.notes.length && add(node('details', 'wk-more'), node('summary', null, 'Left out when it was made'), node('p', 'wk-dim', p.notes.join('. ') + '.'))];
      var a = choice('Add what is missing', p.nothing ? 'Everything in it is here already.' : 'Nothing that is here changes. ' + (comes ? 'In ' + (/^1 /.test(comes) && !/ and |,/.test(comes) ? 'comes ' : 'come ') + comes + '.' : ''),
                     'data-wk-add', function () { go('add'); });
      var b = choice('Put back as it was on ' + day(p.made), p.same ? 'Your Words are exactly that already.' :
        gone + 'What is here now is saved first, in this card’s list.' + (d.partners.length ? ' ' + list(d.partners) + (d.partners.length === 1 ? ' follows' : ' follow') + ' at the next sync.' : ''), 'data-wk-put-back', function () { go('put-back'); }, 'wk-danger');
      a.disabled = p.nothing; b.disabled = p.same;
      function go(what) {
        s.work(what === 'add' ? 'Adding what is missing…' : 'Saving what is here, then putting the backup back…');
        postJ('file-do', {token: d.token, 'do': what}).then(function (r) {
          if (what === 'add') finished(s, 'Added', ['What was missing is here now' + (comes ? ': ' + comes : '') + '. Nothing else changed.']);
          else finished(s, 'Put back', ['Your Words are as they were on ' + day(p.made, true) + '.',
            r.saved ? 'What was here before is in this card, under “What was here before a backup was put back”.' : '',
            r.unread.length ? 'Parseh could not read ' + files(r.unread) + ', kept on this computer as ' + (r.unread.length === 1 ? 'it was.' : 'they were.') : '',
            packs.length ? 'Get or build again the practice packs of ' + list(packs) + '.' : ''].filter(Boolean));
        }, function (e) { refused(s, e); });
      }
      s.fill('Put a backup back', content, [a, b, cancel()]);
      if (!d.partners.length || p.same) { if (p.same) ask.remove(); return; }
      // a paired computer may have learned since: said before the second button can be pressed (the server waits for it a few seconds at most)
      b.disabled = true;
      getJ('file-partners').catch(function () { return {partners: d.partners.map(function (x) { return {name: x, asked: false, words: 0}; })}; }).then(function (r) {
        var more = r.partners.filter(function (x) { return x.words; }), silent = r.partners.filter(function (x) { return !x.asked; });
        ask.textContent = more.map(function (x) { return x.name + ' has newer learning of ' + many(x.words, 'word') + ' that has not come here yet: ' + (x.words === 1 ? 'it stays' : 'they stay') + ' as learned there, and come' + (x.words === 1 ? 's' : '') + ' here at the next sync. '; }).join('') +
          (silent.length ? list(silent.map(function (x) { return x.name; })) + ' cannot be asked now: a word answered there and not synced yet keeps that answer.' : '');
        if (!ask.textContent) ask.textContent = list(d.partners) + (d.partners.length === 1 ? ' has' : ' have') + ' no newer learning.';
        if (!s.busy) b.disabled = false;
      });
    }

    /* ---- somebody's export: one button, nothing to decide */
    function saidOf(k, what) { return k ? many(k, what) : ''; }
    function showExport(s, d, want) {
      var p = d.plan, a = p.add, comes = list([saidOf(a.sentences, 'sentence'), saidOf(a.sets, 'set'), saidOf(a.words, 'word'), saidOf(a.meanings, 'corrected meaning')]);
      var kept = list([saidOf(a.sentences_here, 'sentence'), saidOf(a.words_here, 'word'), saidOf(a.meanings_here, 'corrected meaning')]);
      var content = [
        want !== 'export' && node('p', 'wk-note', 'This file is somebody’s export, not a backup: it holds nothing of what was learned.'),
        node('p', null, 'For ' + p.name + ' glossed in ' + p.gloss_name + ', exported on ' + day(p.day) + '. It holds ' +
          (list([saidOf(p.holds.sentences, 'sentence'), saidOf(p.holds.sets, 'set'), saidOf(p.holds.words, 'word'), saidOf(p.holds.meanings, 'corrected meaning')]) || 'nothing') + '.'),
        p.nothing ? node('p', null, 'All of it is here already.') : node('p', null, 'To be added: ' + comes + '.'),
        !p.nothing && kept && node('p', null, 'Here already, and left as ' + (/^1 /.test(kept) && !/ and /.test(kept) ? 'it is: ' : 'they are: ') + kept + '.'),
        a.sets_here && !p.nothing && node('p', 'wk-dim', many(a.sets_here, 'set') + ' of the same name as one of yours: the words you lack are added to yours.'),
        a.from_others && node('p', 'wk-dim', many(a.from_others, 'word') + ' in no set ' + (a.from_others === 1 ? 'goes' : 'go') + ' in the set “Words from others”, and wait' + (a.from_others === 1 ? 's' : '') + ' there until you study that set.'),
        a.look && node('p', 'wk-note', many(a.look, 'sentence') + (a.look === 1 ? ' needs' : ' need') + ' a look: the practice pack here does not have a word or its meaning. ' + (a.look === 1 ? 'It is' : 'They are') + ' marked in Your sentences.'),
        a.bare && node('p', 'wk-note', many(a.bare, 'word') + (a.bare === 1 ? ' is' : ' are') + ' not in the practice pack here and came with no meaning: ' + (a.bare === 1 ? 'it stays' : 'they stay') + ' in the set, and cannot be asked yet.'),
        !p.pack && node('p', 'wk-note', 'There is no practice pack for ' + p.name + ' · ' + p.gloss_name + ' here yet: what comes in waits for it.')];
      var go = btn(p.nothing ? 'Close' : 'Add to my Words', 'data-wk-take-in', function () {
        if (p.nothing) { close(); return; }
        s.work('Adding…');
        postJ('file-do', {token: d.token, 'do': 'take-in'}).then(function () {
          s.after = function () {
            // what came in is of one language: its page shows it
            var to = '/words/' + p.pair + '/';
            if (pair === p.pair || !(pair || q('[data-words-page]'))) changed(); else location.href = to;
          };
          s.fill('Added', [node('p', null, 'Added to ' + p.name + ' · ' + p.gloss_name + ': ' + comes + '.'),
                           kept && node('p', null, 'Left as here already: ' + kept + '.')],
                 [btn('Done', 'data-wk-done', function () { close(); }, 'wk-primary')]);
        }, function (e) { refused(s, e); });
      }, 'wk-primary');
      s.fill('Take in someone’s export', content, p.nothing ? [go] : [cancel(), go]);
    }
    load();
    return {load: load};
  }

  /* ---------------------------------------------------------------- what goes in an export */
  function Export(root) {
    var code = root.getAttribute('data-code'), gloss = root.getAttribute('data-gloss'), said, save_, share_;
    function lang(e, of) {
      e.lang = root.getAttribute(of === 'gloss' ? 'data-gloss-lang' : 'data-lang');
      e.dir = root.getAttribute(of === 'gloss' ? 'data-gloss-dir' : 'data-dir');
      return e;
    }
    function say(t, bad) { said.textContent = t || ''; said.classList.toggle('wk-bad', !!bad); }
    function ticked(g) { return qa('input[data-wk-item="' + g + '"]:checked', root).map(function (i) { return i.value; }); }
    function count() {
      var t = list([['sentences', 'sentence'], ['sets', 'set'], ['words', 'word'], ['meanings', 'corrected meaning']].map(function (x) {
        var k = ticked(x[0]).length;
        return k ? many(k, x[1]) : '';
      }));
      say(t ? 'In the file: ' + t + '.' : 'Nothing is ticked.');
      save_.disabled = !t;
      if (share_) share_.disabled = !t;
      qa('input[data-wk-all]', root).forEach(function (a) {
        var g = a.getAttribute('data-wk-all'), on = ticked(g).length, all = qa('input[data-wk-item="' + g + '"]', root).length;
        a.checked = on > 0; a.indeterminate = on > 0 && on < all;
      });
    }
    function group(g, title, why, items, draw) {
      if (!items.length) return null;
      var box = node('fieldset', 'wk-group'), all = node('input');
      all.type = 'checkbox'; all.checked = true; all.setAttribute('data-wk-all', g);
      all.addEventListener('change', function () {
        qa('input[data-wk-item="' + g + '"]', box).forEach(function (i) { i.checked = all.checked; });
        count();
      });
      var ul = node('ul', 'wk-items');
      items.forEach(function (x) {
        var i = node('input'), what = node('span', 'wk-what');
        i.type = 'checkbox'; i.checked = true; i.value = x.id; i.setAttribute('data-wk-item', g);
        i.addEventListener('change', count);
        draw(what, x);
        ul.appendChild(add(node('li'), add(node('label', 'wk-tick'), i, what)));
      });
      var det = add(node('details', 'wk-more'), node('summary', null, 'Choose one by one'), ul);
      det.open = items.length <= 12;
      return add(box, add(node('legend'), add(node('label', 'wk-tick wk-all'), all, node('span', null, title + ' (' + n(items.length) + ')'))),
                 node('p', 'wk-dim', why), det);
    }
    function make() {
      var tk = q('[data-wk-with]', root);
      return postJ('export-make', {code: code, gloss: gloss, sentences: ticked('sentences'), sets: ticked('sets'), words: ticked('words'), meanings: ticked('meanings'), said: !!(tk && tk.checked)});
    }
    function busy(on) { save_.disabled = on; if (share_) share_.disabled = on; }
    getJ('export-list?code=' + encodeURIComponent(code) + '&gloss=' + encodeURIComponent(gloss)).then(function (d) {
      root.textContent = '';
      said = node('p', 'wk-said'); said.setAttribute('role', 'status');
      save_ = btn('Save the export', 'data-wk-save', function () {
        busy(true); say('Writing the file…');
        make().then(function (r) {
          return save(API + 'export-file?token=' + r.token, r.name).then(function (x) {
            busy(false);
            say(x && x.saved === false ? 'Not saved.' : (x && x.how === 'app' ? 'Saved as ' + (x.name || r.name) : r.name + ' is being downloaded by your browser') + '.');
          });
        }).catch(function (e) { busy(false); say(e.message, true); });
      }, 'wk-primary');
      if (inApp()) share_ = btn('Share…', 'data-wk-share', function () {
        busy(true); say('Writing the file…');
        make().then(function (r) {
          return fetch(API + 'export-file?token=' + r.token, {credentials: 'same-origin'}).then(function (a) {
            if (!a.ok) throw new Error('the answer was ' + a.status);
            return a.blob();
          }).then(function (b) { return bridge().then(function (B) { return B.share(r.name, 'application/zip', b, ''); }); });
        }).then(function () { busy(false); say('Handed to the share sheet.'); }, function (e) { busy(false); say(e.message, true); });
      });
      if (!d.sentences.length && !d.sets.length && !d.words.length && !d.meanings.length) {
        root.appendChild(node('p', null, 'Nothing to export yet: no sentence, set or added word of yours in this language.'));
        return;
      }
      add(root,
        group('sentences', 'Your sentences', 'Each with its translation and the words you tied in it.', d.sentences, function (w, x) {
          add(w, lang(node('span', 'wk-src', x.src)), lang(node('span', 'wk-dst', x.dst), 'gloss'), x.credit && node('span', 'wk-dim', x.credit));
        }),
        group('sets', 'Your sets', 'Each with its words, in your order.', d.sets, function (w, x) {
          add(w, node('b', null, x.name), lang(node('span', 'wk-dim', x.words.join(' · ') || '—')));
        }),
        group('words', 'Words you added', 'Each with the meaning you chose or typed.', d.words, function (w, x) {
          add(w, lang(node('b', null, x.head)), lang(node('span', 'wk-dst', x.meaning + (x.own ? ' (typed by you)' : '')), 'gloss'));
        }),
        group('meanings', 'Meanings corrected', 'Each in place of what the practice pack says.', d.meanings, function (w, x) {
          add(w, lang(node('b', null, x.head)), add(node('span'), lang(node('s', 'wk-dim', x.was), 'gloss'), node('span', null, ' '),
                                                    x.dropped ? node('span', 'wk-dim', 'not taught') : lang(node('span', null, x.now), 'gloss')));
        }));
      if (d.said) {
        var tk = node('input');
        tk.type = 'checkbox'; tk.setAttribute('data-wk-with', '');
        root.appendChild(add(node('fieldset', 'wk-group'), add(node('label', 'wk-tick'), tk,
          node('span', 'wk-what', 'With the sentence each word was added with (' + n(d.said) + ')')),
          node('p', 'wk-dim', 'Such a sentence may come from a book or a video of yours. The file does not say which.')));
      }
      d.notes.forEach(function (t) { root.appendChild(node('p', 'wk-note', t + '.')); });
      root.appendChild(node('p', 'wk-dim', d.pack ? 'A sentence that is Tatoeba’s or another collection’s goes with its credit and its licence.' :
        'There is no practice pack here for this language, so Parseh cannot tell a collection’s sentence and give its credit: untick what you did not write.'));
      root.appendChild(add(node('div', 'wk-bar'), said, add(node('div', 'wk-row'), share_, save_)));
      count();
    }, function (e) { root.textContent = ''; root.appendChild(node('p', 'wk-said wk-bad', e.message)); });
  }

  function mount(root) {
    qa('[data-wk]', root).forEach(function (b) { if (!b._wk) b._wk = Card(b); });
    qa('[data-wk-export]', root).forEach(function (b) { if (!b._wk) { b._wk = true; Export(b); } });
  }
  window.ParsehWordsKeep = {mount: mount};
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', function () { mount(); }); else mount();
})();

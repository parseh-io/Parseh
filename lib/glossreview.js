/* SPDX-License-Identifier: GPL-3.0-or-later
   THE REVIEW BY AN AI ASSISTANT (a0.8.7; lib/glossreview.py, docs/glossing.md "The review by an AI assistant").
   One dialog for a book, a video and a short text:  ParsehReview.open({url: what => door, body: {...}, after: fn,
   part: {first, last, said}?, noun: 'book'?}), and since a0.8.11 for a practice deck (noun: 'deck'), whose passages are
   words' meanings (lib/wordreview.py): the dialog says meanings there (`deck`) -- a part, the stretch "gloss a stretch" picked, offered beside the whole.
   HOW MUCH THE ASSISTANT READS is chosen first (a0.8.8; the levels of lib/glossreview.py, levels() below): only what
   Parseh doubted, also what looks odd, everything; each says how many passages would go and about how many tokens, for
   the limit set.  It prepares the folder (its path, Open the folder, Copy the path); takes the answers in and
   lists each change with Take back.  On a device, in the app, a paired computer does both (sent(), below);
   another device's browser is told which computer the folder is on (st.on), and has no Take back, no Remove.  Parseh never starts the assistant. */
(function () {
  'use strict';
  var CSS = '.pr-back{position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:9000;display:flex;align-items:flex-start;' +
    'justify-content:center;overflow:auto;padding:4vh 12px;box-sizing:border-box;' +
    // the clock's strip and the foot's are its borders: shaded with the rest, and never scrolled into
    'border:0 solid transparent;border-top-width:max(env(safe-area-inset-top,0px),var(--app-inset-top,0px));' +
    'border-bottom-width:max(env(safe-area-inset-bottom,0px),var(--app-inset-bottom,0px))}' +
    '.pr-box{background:var(--bg,#fff);color:var(--ink,#222);border:1px solid var(--rule,#ccc);max-width:640px;width:100%;border-radius:10px;padding:18px 20px;' +
    'box-shadow:0 6px 30px rgba(0,0,0,.25);font-size:15px;line-height:1.45}' +
    '.pr-box h2{font-size:18px;margin:0 0 8px}.pr-box p{margin:6px 0}.pr-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:8px 0}.pr-one{display:inline-flex;gap:8px;align-items:center;min-width:0;max-width:100%}' +
    '.pr-level{display:grid;grid-template-columns:auto 1fr;gap:0 8px;align-items:start;padding:7px 0;border-top:1px solid rgba(127,127,127,.25)}' +
    '.pr-level input{margin-top:4px}.pr-level label{display:block;cursor:pointer}.pr-level b,.pr-level span{display:block}' +
    '.pr-level[data-none] b{font-weight:400;color:var(--dim,#666)}' +
    '.pr-box input[type=number]{width:5em}.pr-path{font-family:monospace;font-size:13px;word-break:break-all;background:rgba(127,127,127,.12);' +
    'padding:4px 6px;border-radius:4px}.pr-dim{color:var(--dim,#666);font-size:13px}.pr-list{margin:8px 0;padding:0;list-style:none}' +
    '.pr-list li{border-top:1px solid rgba(127,127,127,.25);padding:6px 0}.pr-list .pr-was{text-decoration:line-through;color:var(--dim,#666)}' +
    // THE PAGE'S OWN LOOK (a0.8.7): the box on the theme's ground (it named --paper, which no theme defines, and was
    // white with the dark theme's pale ink on it); its buttons as the reader's and the player's panels draw theirs,
    // the one that goes on as Reading help's "Install them"; its fields and choices in the theme's colours
    '.pr-box a{color:var(--link,var(--accent,#a0204a))}' +
    '.pr-box button{font:inherit;font-size:14px;line-height:1.2;min-height:36px;padding:7px 14px;border-radius:7px;cursor:pointer;' +
    'background:var(--bg,#fff);color:var(--ink,#222);border:1px solid var(--rule,#ccc)}' +
    '.pr-box button:hover{border-color:var(--accent,#a0204a)}.pr-box button:disabled{opacity:.5;cursor:default}' +
    '.pr-box button.primary{background:var(--accent,#a0204a);color:var(--accent-fg,#fff);border-color:var(--accent,#a0204a);font-weight:600}' +
    '.pr-box input[type=number]{font:inherit;padding:4px 6px;border-radius:5px;border:1px solid var(--rule,#ccc);' +
    'background:var(--bg,#fff);color:var(--ink,#222)}.pr-box input[type=radio]{accent-color:var(--accent,#a0204a)}' +
    '@media (max-width:520px){.pr-back{padding:8px}.pr-box{padding:14px 14px}.pr-box button{min-height:44px}}';
  function el(tag, cls, text, attrs) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    for (var k in (attrs || {})) e.setAttribute(k, attrs[k]);
    return e;
  }
  // one choice of a row, its button and its words together: at 390 px the second choice's button stood at the end of
  // the first one's line and its words began the next
  function choice(row, kids) {
    var s = el('span', 'pr-one');
    kids.forEach(function (k) { s.appendChild(k); });
    row.appendChild(s);
  }
  function btn(label, cls, fn, title) {
    var b = el('button', cls || null, label, {type: 'button'});
    if (title) b.title = title;
    b.onclick = fn;
    return b;
  }
  var LARGE = 60000;            // tokens past which the dialog proposes less
  function open(cfg) {
    if (!document.getElementById('pr-css')) { var s = el('style', null, CSS, {id: 'pr-css'}); document.head.appendChild(s); }
    var back = el('div', 'pr-back', null, {role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Review by an AI assistant'});
    // ITS OWN DIRECTION (a0.8.7): the dialog is written in English and took a right-to-left reader's (its full stops
    // and colons at the line's start, the folder's path cut from the wrong side); a passage in it is marked by its own
    var box = el('div', 'pr-box', null, {dir: 'ltr', lang: 'en'});
    back.appendChild(box);
    back.addEventListener('click', function (e) { if (e.target === back) close(); });
    document.addEventListener('keydown', esc);
    function esc(e) { if (e.key === 'Escape') close(); }
    var changed = false, page = window.ParsehPage, backFn = null;
    // the app's Back closes this dialog, not the page under it (docs/app.md, ParsehPage.pushBack)
    if (page && page.pushBack) backFn = page.pushBack(function () { backFn = null; close(); return true; });
    function close() {
      if (backFn) { page.popBack(backFn); backFn = null; }
      document.removeEventListener('keydown', esc);
      back.remove();
      if (changed && cfg.after) cfg.after();
    }
    document.body.appendChild(back);
    var deck = cfg.noun === 'deck', GL = deck ? 'meaning' : 'gloss', GLS = deck ? 'meanings' : 'glosses', PA = deck ? 'meaning' : 'passage';
    // A PART (the owner, 2026-12-26): opened from "gloss a stretch", the stretch picked there is asked, and "the whole"
    // is the other choice; everything the dialog counts is then the part's
    var part = cfg.part && typeof cfg.part.first === 'number' ? cfg.part : null, onPart = !!part;
    function ask(what, extra) {
      var body = Object.assign({}, cfg.body || {}, extra || {});
      if (onPart && part) body.part = part;
      if (WHERE && WHERE.place()) body.at = WHERE.place();
      return fetch(cfg.url(what), {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)})
        .then(function (r) { return r.json(); }, function (e) { return {ok: false, error: 'the server did not answer (' + (e.message || e) + ')'}; });
    }
    var budget = {kind: 'all', share: 10, count: 20}, level = null,      // level: the one a person chose; null, none yet
        older = false;                                                     // the person says the older glosses are Parseh's
    function budgetBody() {
      var b = budget.kind === 'share' ? {share: budget.share / 100} : budget.kind === 'count' ? {count: budget.count} : {share: 1};
      if (level) b.level = level;
      if (older) b.older = true;
      return b;
    }
    /* HOW MUCH THE ASSISTANT READS (the owner, 2026-12-28): a level a line, with what it would send.  Until a person
       chooses, the lowest one that finds something is ticked, and one that finds nothing says why. */
    function levels(st) {
      var ls = st.levels || [];
      if (!ls.length) return null;
      var at = ls.filter(function (l) { return l.id === level; })[0];
      // a folder's worth taken in, the same level offers the rest
      if (!at) at = ls.filter(function (l) { return l.id === st.asked_at && l.of; })[0];
      if (!at) at = ls.filter(function (l) { return l.chunks; })[0] || ls[0];
      var g = el('div', null, null, {role: 'radiogroup', 'aria-label': 'how much the assistant reads'});
      ls.forEach(function (l, k) {
        var row = el('div', 'pr-level', null, {'data-pr-level': l.id});
        var i = el('input', null, null, {type: 'radio', name: 'pr-level', id: 'pr-l-' + l.id});
        i.checked = l === at;
        var lab = el('label', null, null, {'for': 'pr-l-' + l.id});
        lab.appendChild(el('b', null, l.name));
        lab.appendChild(el('span', 'pr-dim', l.say));
        lab.appendChild(el('span', 'pr-dim pr-count', count(l, st, k)));
        if (l.id === 'odd' && st.signless) lab.appendChild(el('span', 'pr-dim', (st.signless < st.wrote ? st.signless +
          ' of these glosses were made' : 'Glossed') + ' before a0.8.8: some signs were not kept, so this level may find ' +
          'fewer. Gloss again to have them.', {'data-pr-signless': st.signless}));
        if (!l.chunks) row.setAttribute('data-none', '');
        row.appendChild(i); row.appendChild(lab);
        i.addEventListener('change', function () { level = l.id; draw(st); });
        g.appendChild(row);
      });
      main.appendChild(g);
      if (!at.chunks && st.own) {
        var next = ls.slice(ls.indexOf(at) + 1).filter(function (l) { return l.chunks; })[0];
        if (next) main.appendChild(el('p', null, 'Choose “' + next.name + '” to have more of them read.'));
      }
      return at;
    }
    function count(l, st, k) {
      var kept = l.kept ? '; ' + num(l.kept) + ' more found right already' : '';
      if (l.chunks) return (full(l, st) ? num(l.chunks) + ' of ' + num(l.of) + ' ' + PA + 's now' : l.of > l.chunks ?
        num(l.chunks) + ' of ' + num(l.of) + ' ' + PA + 's' : passages(l.chunks)) + ', about ' + num(l.tokens) + ' tokens' +
        (full(l, st) ? '; the next ' + num(Math.min(st.most, l.of - l.chunks)) + ' once these answers are taken in' : '') + kept;
      if (!st.own && !older) return 'none';
      if (st.read) return k ? 'none left: a review has read them' : (deck ? 'none left: a review has read them' : 'nothing doubted is left here');
      return k ? 'none' : st.recorded === 0 ? 'no doubt is recorded here, so there is none to send' : 'Parseh doubted nothing here';
    }
    function num(n) { return Number(n).toLocaleString('en'); }
    function passages(n) { return num(n) + ' ' + PA + (n === 1 ? '' : 's'); }
    function full(l, st) { return !!st.most && l.chunks === st.most && l.of > l.chunks; }     // a folder's ceiling, not a budget
    /* WHOSE THE GLOSSES ARE, so that the numbers add up: Parseh's as they stand, corrected by a review, somebody's own */
    function whose(st) {
      var rest = st.glossed - st.wrote - st.corrected - (older ? 0 : st.older), say = [];
      if (!(st.wrote < st.glossed) || st.corrected === undefined) return '';
      say.push(num(st.wrote) + (st.wrote === 1 ? ' is' : ' are') + ' Parseh’s own as ' + (st.wrote === 1 ? 'it stands.' : 'they stand.'));
      if (st.corrected) say.push(num(st.corrected) + (st.corrected === 1 ? ' was' : ' were') + ' corrected by an assistant already and ' +
        (st.corrected === 1 ? 'is' : 'are') + ' not sent again; Take back returns one to Parseh’s ' + (deck ? 'meaning.' : 'line.'));
      if (rest > 0) say.push(num(rest) + (rest === 1 ? ' was' : ' were') + ' written or changed by you or by an assistant, and ' +
        (rest === 1 ? 'is' : 'are') + ' never sent.');
      return say.join(' ');
    }
    box.appendChild(el('h2', null, 'Have an AI assistant review the ' + GLS));
    // WHERE THE FOLDER IS PREPARED (a0.8.8, lib/jobs.js): on a computer, this one or a paired one, chosen before anything
    // else; a device in the app has a button for each computer instead
    var WHERE = null, whereEl = el('div'), wasAt = null, prep = null;
    box.appendChild(whereEl);
    function where_(st) {
      if (WHERE || st.device || !window.ParsehJobs || !ParsehJobs.where) return;
      // an entry is said to be one: a computer with an older Parseh prepares none (docs/sync.md, `review`)
      WHERE = ParsehJobs.where(whereEl, {kind: 'review', quiet: true, args: cfg.noun === 'entry' || deck ? {surface: cfg.noun} : {}, onchange: function (w) {
        if (prep) prep.disabled = prep.none || unplaced();
        if (wasAt === w.place()) return;
        var first = wasAt === null && w.place() === 'here';
        wasAt = w.place();
        if (!first) load();
      }});
    }
    // the last place cannot do this one: nothing is prepared, here either, until a person chooses
    function unplaced() { return !!(WHERE && WHERE.answer() && !WHERE.place()); }
    var main = el('div');
    box.appendChild(main);
    var foot = el('div', 'pr-row');
    foot.appendChild(btn('Close', null, close));
    box.appendChild(foot);
    function said(where, text) { var p = el('p', 'pr-said', text, {role: 'status'}); where.appendChild(p); return p; }
    function noRecord(st) {
      var p = el('p', 'pr-norecord', null, {'data-pr-norecord': st.pair_joint ? 'line' : 'pair'});
      if (!st.own && !st.older) {
        p.textContent = 'None of the glosses here is Parseh\'s own as it stands (a person or an assistant wrote them), and only its ' +
          'own are reviewed.';
        return p;
      }
      if (!st.pair_joint && st.pair_doubt) {
        p.textContent = 'No doubt is recorded for this text, so nothing here is marked: Parseh glossed it before it recorded ' +
          'doubt for this pair. What Parseh glosses itself now is marked where it was unsure.';
        return p;
      }
      if (!st.pair_joint) {
        p.textContent = 'Parseh records no doubt for this pair yet: it takes each meaning from the dictionaries alone, which ' +
          'say nothing of how sure they are, so nothing here is marked. A gloss without a mark is ' +
          'not one Parseh is sure of.';
        return p;
      }
      p.appendChild(document.createTextNode('This text was glossed with each meaning taken from the dictionaries alone, which ' +
        'record no doubt. Parseh records one only where two translators read the whole sentence, as when this pair\'s ' +
        'quality was measured. '));
      var a = el('a', null, 'Settings → Reading help', {href: '/settings/reading-help/#glossing-' + encodeURIComponent(st.pair_key || '')});
      p.appendChild(a);
      p.appendChild(document.createTextNode(' says which parts this pair has and what is missing; glossed again once they ' +
        'are there, what Parseh was unsure of is marked.'));
      return p;
    }
    function draw(st) {
      main.textContent = '';
      where_(st);
      if (st.ok === false) { main.appendChild(el('p', null, st.error || 'Parseh could not read this.')); return; }
      if (part) {
        var pr = el('div', 'pr-row', null, {role: 'radiogroup', 'aria-label': 'what to review'});
        var p1 = el('input', null, null, {type: 'radio', name: 'pr-part', id: 'pr-ppart'});
        var p2 = el('input', null, null, {type: 'radio', name: 'pr-part', id: 'pr-pwhole'});
        p1.checked = onPart; p2.checked = !onPart;
        choice(pr, [p1, el('label', null, 'the stretch picked: ' + (part.said || st.part), {'for': 'pr-ppart'})]);
        choice(pr, [p2, el('label', null, 'the whole ' + (cfg.noun || 'text'), {'for': 'pr-pwhole'})]);
        [p1, p2].forEach(function (x) { x.addEventListener('change', function () { onPart = p1.checked; load(); }); });
        main.appendChild(pr);
      }
      else if (cfg.noun === 'book' || cfg.noun === 'video') main.appendChild(el('p', 'pr-dim', 'This is the whole ' + cfg.noun + '. To have only a part of it ' +
        'reviewed, close this and pick the stretch first.'));
      if (st.device) main.appendChild(el('p', 'pr-dim', st.say));
      if (st.asked && st.asked_part) main.appendChild(el('p', 'pr-dim', 'The folder holds a review of ' + st.asked_part +
        (st.asked_level ? ', at “' + st.asked_level + '”' : '') + '.'));
      main.appendChild(el('p', null, 'Parseh was unsure of ' + (deck ? (st.marked ? num(st.marked) : 'none') : st.marked || 'none') + ' of the ' + (deck ? num(st.glossed) + ' meanings ' : st.glossed + ' glosses ') +
        (onPart && part ? 'in ' + (part.said || st.part) : 'here') + (st.marked ? deck ? ': the first its word is taught with' : ': the ones marked' : '') + '. ' +
        'An AI assistant of yours (Claude Code, Cowork or another that works in a folder) can read them, or more, and ' +
        'correct them; Parseh never starts it.'));
      var w = whose(st);
      if (w) main.appendChild(el('p', 'pr-dim', w, {'data-pr-whose': ''}));
      // PARSEH'S LINE NOT KEPT: it cannot tell an edited one, so the person says (never sent, never left out, in silence)
      if (st.older) {
        var or = el('div', 'pr-row'), ob = el('input', null, null, {type: 'checkbox', id: 'pr-older'});
        ob.checked = older;
        main.appendChild(el('p', null, (st.older === 1 ? '1 gloss here was' : num(st.older) + ' glosses here were') + ' written before ' +
          'Parseh kept its own line: it cannot tell whether you changed ' + (st.older === 1 ? 'it' : 'them') + ' by hand, so ' +
          (st.older === 1 ? 'it is' : 'they are') + ' left out.', {'data-pr-older': st.older}));
        choice(or, [ob, el('label', null, 'Include ' + (st.older === 1 ? 'it' : 'them') + ': I changed none of ' +
          (st.older === 1 ? 'its words' : 'them') + ' by hand', {'for': 'pr-older'})]);
        ob.addEventListener('change', function () { older = ob.checked; load(); });
        main.appendChild(or);
      }
      // NOTHING RECORDED, NOT NOTHING DOUBTFUL (a0.8.7): the old line keeps no doubt -- said, with what would change it
      if (st.glossed && !st.marked && st.recorded === 0) main.appendChild(noRecord(st));
      var at = levels(st) || {id: 'doubted', chunks: st.chunks, tokens: st.tokens};
      var row = el('div', 'pr-row');
      var r0 = el('input', null, null, {type: 'radio', name: 'pr-kind', id: 'pr-kall'});
      r0.checked = budget.kind === 'all';
      var r1 = el('input', null, null, {type: 'radio', name: 'pr-kind', id: 'pr-kshare'});
      var r2 = el('input', null, null, {type: 'radio', name: 'pr-kind', id: 'pr-kcount'});
      r1.checked = budget.kind === 'share'; r2.checked = budget.kind === 'count';
      var sh = el('input', null, null, {type: 'number', min: '1', max: '100', value: String(budget.share), 'aria-label': 'share of the ' + (deck ? 'deck' : 'text') + ', in per cent'});
      var ct = el('input', null, null, {type: 'number', min: '1', max: '400', value: String(budget.count), 'aria-label': 'number of ' + PA + 's'});
      choice(row, [r0, el('label', null, 'all of them', {'for': 'pr-kall'})]);
      choice(row, [r1, el('label', null, deck ? 'at most a share of the deck:' : 'at most a share of the text:', {'for': 'pr-kshare'}), sh, el('span', null, '%')]);
      choice(row, [r2, el('label', null, 'at most a number of ' + PA + 's:', {'for': 'pr-kcount'}), ct]);
      if (at.id !== 'all' && (at.chunks || at.of)) main.appendChild(row);       // everything has no limit but a part
      var est = el('p', 'pr-dim', null, {role: 'status', 'aria-live': 'polite'});
      if (!at.chunks) est.hidden = true;
      est.textContent = 'That is ' + passages(at.chunks) + ', about ' +
        Number(at.tokens).toLocaleString('en') + ' tokens for the assistant to read and write.' +
        (full(at, st) ? ' A folder holds ' + num(st.most) + ': take these answers in, and the next ' +
          num(Math.min(st.most, at.of - at.chunks)) + ' are offered here.' : '') +
        (at.tokens > LARGE ? ' That is a lot for one reading: ' + (part ? onPart ? 'a shorter stretch' : 'the stretch picked' :
          cfg.noun === 'book' || cfg.noun === 'video' ? 'a stretch of the ' + cfg.noun + ', picked before this is opened,' : 'a lower level') + ' makes it less.' : '');
      main.appendChild(est);
      function re() {
        budget.kind = r2.checked ? 'count' : r1.checked ? 'share' : 'all';
        budget.share = Math.max(1, Math.min(100, parseInt(sh.value, 10) || 10));
        budget.count = Math.max(1, Math.min(400, parseInt(ct.value, 10) || 20));
        load();
      }
      // a number typed chooses its own way: with the other one chosen it was read by nobody
      sh.addEventListener('input', function () { r1.checked = true; });
      ct.addEventListener('input', function () { r2.checked = true; });
      [r0, r1, r2, sh, ct].forEach(function (x) { x.addEventListener('change', re); });
      var go = el('div', 'pr-row');
      if (st.device) { main.appendChild(go); sent(st, go, at); return; }
      if (st.on) main.appendChild(el('p', 'pr-dim', 'The folder is made on ' + st.on + ', where your assistant works.'));
      prep = btn(st.folder ? 'Prepare the folder again' : 'Prepare the folder', 'primary', function () { level = at.id; prepare(false, st.on); });
      prep.none = !at.chunks;
      prep.disabled = prep.none || unplaced();
      go.appendChild(prep);
      main.appendChild(go);
      if (st.folder) {
        main.appendChild(el('p', null, st.on ? 'The folder, on ' + st.on + ':' : 'The folder:'));
        main.appendChild(el('p', 'pr-path', st.folder));
        var fr = el('div', 'pr-row');
        if (!st.on) fr.appendChild(btn('Open the folder', null, function () {
          ask('open').then(function (j) { if (!j.ok) said(main, j.error); });
        }, 'show the folder in this computer\'s file manager'));
        fr.appendChild(btn('Copy the path', null, function () {
          try { navigator.clipboard.writeText(st.folder); said(main, 'The path is copied.'); } catch (e) { said(main, 'Select the path above and copy it.'); }
        }));
        main.appendChild(fr);
        main.appendChild(el('p', null, 'Open your AI assistant in that folder and send it this request. It writes ' +
          'its answers into answers.jsonl; then come back here and take them in.'));
        if (st.request) {
          main.appendChild(el('p', 'pr-path pr-request', st.request));
          var rr = el('div', 'pr-row');
          rr.appendChild(btn('Copy the request', null, function () {
            try { navigator.clipboard.writeText(st.request); said(main, 'The request is copied.'); } catch (e) { said(main, 'Select the request above and copy it.'); }
          }, 'the one line that asks the assistant for the review, with the folder in it'));
          main.appendChild(rr);
        }
        var tr = el('div', 'pr-row');
        var take = btn('Take the answers in', 'primary', function () {
          take.disabled = true;
          ask('take').then(function (j) { take.disabled = false; report(j); });
        });
        tr.appendChild(take);
        if (st.waiting) tr.appendChild(el('span', 'pr-dim', st.waiting + ' answer' + (st.waiting === 1 ? '' : 's') + ' waiting'));
        if (!st.on) tr.appendChild(btn('Remove this review folder', null, function () {
          if (!confirm('Remove the folder and the answers in it? The changes already taken in stay, each with its Take back.')) return;
          ask('remove').then(function (j) { if (j.ok) load(); else said(main, j.error); });
        }, 'delete the folder from this computer; what was taken in stays'));
        main.appendChild(tr);
      }
      var done = (st.applied || []).filter(function (x) { return !x.undone; });
      if (done.length) list(done, 'Changed by the review', !!st.on);
      reportBox = el('div');
      main.appendChild(reportBox);
    }
    var reportBox = null;
    /* ON A DEVICE (the owner, 2026-12-27): a paired computer prepares the folder and takes the answers in, each a job
       (serve.py _review_sent, lib/syncjobs.py "review") this dialog follows while it is open; opened again, it says
       where the newest of each stands. */
    var follow = 0;
    function open_(j) { return !!j && (j.state === 'waiting' || j.state === 'taken'); }
    function sent(st, row, at) {
      var P = st.prepare_job, T = st.take_job, busy = open_(P) || open_(T), who = st.sends || [];
      if (st.nobody) {
        var no = el('p', null, st.nobody.say + ' ', {'data-pr-nobody': st.nobody.why});
        if (st.nobody.why === 'pair') no.appendChild(el('a', null, 'Settings → Devices', {href: '/m/settings/devices/'}));
        main.appendChild(no);
      }
      function send(what, id, extra) {
        ask(what, Object.assign({send_to: id}, extra || {})).then(function (j) { if (j.ok) load(); else said(main, j.error); });
      }
      who.forEach(function (c) {
        var b = btn('Prepare the review' + (P && P.state === 'done' ? ' again' : '') + ' on ' + c.name, 'primary', function () {
          b.disabled = true;
          level = at.id;
          send('prepare', c.id, budgetBody());
        });
        b.setAttribute('data-pr-send', c.id);
        b.disabled = busy || !at.chunks || (!!c.doubted && at.id !== 'doubted');
        row.appendChild(b);
        if (c.doubted && at.id !== 'doubted') row.appendChild(el('span', 'pr-dim', 'Parseh on ' + c.name +
          ' is an older version: it can prepare only what Parseh doubted.'));
      });
      if (P) {
        var on = P.taken_by_name || P.prefer_name || 'the computer', r = P.result || {};
        var line = el('p', null, open_(P) ? on + ': ' + (P.say || 'waiting') : P.state === 'done' ?
          'Ready on ' + on + ': ' + r.chunks + ' ' + PA + (r.chunks === 1 ? '' : 's') + ' of ' + r.part +
          (r.level_name ? ', at “' + r.level_name + '”' : '') + ', in this folder there:' :
          P.state === 'failed' ? 'Not prepared: ' + (P.reason || 'it failed') + '.' : 'Cancelled.', {'data-pr-job': P.state, role: 'status'});
        main.appendChild(line);
        var held = P.state === 'failed' && /not taken in yet/.test(P.reason || '');
        if (P.state === 'done') {
          main.appendChild(el('p', 'pr-path', r.folder || ''));
          main.appendChild(el('p', null, 'On ' + on + ', open your AI assistant in that folder and send it this request. ' +
            'When it has written its answers, take them in there, or here:'));
          if (r.request) main.appendChild(el('p', 'pr-path pr-request', r.request));
        }
        if (P.state === 'done' || held) {
          var c = P.taken_by, tr = el('div', 'pr-row');
          var take = btn('Take the answers in on ' + on, 'primary', function () { take.disabled = true; send('take', c); });
          take.setAttribute('data-pr-take', c || '');
          take.disabled = busy || !c;
          tr.appendChild(take);
          main.appendChild(tr);
        }
      }
      if (T && (!P || T.at >= P.asked_at)) {
        var ton = T.taken_by_name || T.prefer_name || 'the computer', tr_ = T.result || {};
        main.appendChild(el('p', null, open_(T) ? ton + ': ' + (T.say || 'waiting') : T.state === 'done' ?
          'Taken in on ' + ton + ': ' + tr_.line + '. The corrected ' + GLS + ' are here.' + (tr_.changed && tr_.changed.length ?
            ' To take one back, open the review on ' + ton + '.' : '') :
          'Not taken in: ' + (T.reason || T.state) + '.', {'data-pr-took': T.state, role: 'status'}));
        if (T.state === 'done' && tr_.changed && tr_.changed.length) { changed = true; list(tr_.changed, 'Changed by the review', true); }
        if (T.state === 'done' && tr_.dropped && tr_.dropped.length) dropped(tr_.dropped);
      }
      clearTimeout(follow);
      if (busy) follow = setTimeout(function () { if (document.body.contains(back)) load(); }, 1500);
    }
    function list(items, title, there) {
      main.appendChild(el('p', null, title + ':'));
      var ul = el('ul', 'pr-list');
      items.forEach(function (x) {
        var li = el('li');
        li.appendChild(el('bdi', null, x.fa, {dir: 'auto'})); li.appendChild(document.createTextNode(' '));
        var was = Object.keys(x.before || {}).map(function (k) { return x.before[k]; }).join(' · ');
        var now = Object.keys(x.after || {}).map(function (k) { return x.after[k]; }).join(' · ');
        li.appendChild(el('span', 'pr-was', was));
        li.appendChild(document.createTextNode(' → ' + (now || (deck ? '(not taught any more)' : '')) + ' '));
        if (x.why) li.appendChild(el('div', 'pr-dim', (x['class'] ? x['class'] + ': ' : '') + x.why));
        if (!there) li.appendChild(btn('Take back', null, function () {
          ask('back', {n: x.n}).then(function (j) { if (j.ok) { changed = true; load(); } else said(li, j.error); });
        }, 'write back the ' + GL + ' it had before the review'));
        ul.appendChild(li);
      });
      main.appendChild(ul);
    }
    function report(j) {
      if (!j.ok) { said(main, j.error); return; }
      if (j.changed && j.changed.length) changed = true;
      load(function () {
        said(main, 'Taken in: ' + j.line + '.');
        if (j.dropped && j.dropped.length) dropped(j.dropped);
      });
    }
    function dropped(items) {
      var d = el('details');
      d.appendChild(el('summary', null, 'Not taken in (' + items.length + ')'));
      var ul = el('ul', 'pr-list');
      items.forEach(function (x) { ul.appendChild(el('li', null, (x.where || '') + ': ' + x.why)); });
      d.appendChild(ul);
      main.appendChild(d);
    }
    function prepare(replace, there) {
      ask('prepare', Object.assign(budgetBody(), {replace: replace})).then(function (j) {
        if (j.ok) { load(); return; }
        if (!there && /not taken in yet/.test(j.error || '') && confirm(j.error + '\n\nPrepare it again and delete those answers?')) { prepare(true); return; }
        said(main, j.error);
      });
    }
    function load(then) {
      ask('state', budgetBody()).then(function (st) { draw(st); if (then) then(); });
    }
    main.appendChild(el('p', 'pr-dim', 'Reading the ' + GLS + '…'));
    load();
  }
  window.ParsehReview = {open: open};
})();

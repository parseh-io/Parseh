/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Parseh — ADDING, ON THE DEVICE: what every add flow shares (a0.7.1, lane 3B; docs/app-ui.md, "Every add flow").
   Loaded by the add pages only (lib/appadd.py writes them, in the app mode only), after lib/parseh.js, which has
   put the device kit (lib/devkit.js) in the head.  Each flow is lib/addflow/<kind>.html: its steps and its script,
   on window.AddFlow:

     const F = AddFlow.flow({kind, title, steps: '#flow', state: {...}, fields: '[data-keep]', ready, onStep})
       F.st            the kit's steps (Devkit.steps), state kept in F.state
       F.data          what the flow keeps besides fields (tokens, a prepared prompt's id, a task's id …)
       F.save()        the one draft, add:<kind> -- the way chosen, every field, the step, what is held -- written
       F.done(href)    the draft cleared, then to href (the shelf, or what was added)
       F.title(t)      what the half-way card on the shelf calls this add
     AddFlow.tiles(box, key, F, onPick)   a group of large choices (.af-way[data-v]) setting F.state[key]; in a
                                          step marked data-choice the card is the answer (review lane G, decision 7):
                                          onPick then calls AddFlow.goOn(F), and the next steps' head says the choice
     AddFlow.goOn(F)                      on to the next step (one per screen), or the next step scrolled into view
     AddFlow.pick(accept, multiple)       ParsehBridge.pickFile -> File[] (never a typed path)
     AddFlow.paste(btn, field) / AddFlow.copy(btn, text()) / AddFlow.share(text, name)
     AddFlow.send(file, F, slot, box)     a file copied in through /__add/file with its progress; F.data[slot] =
                                          {token, name, bytes}; after a kill: "… did not finish copying in"
     AddFlow.look(token, want)            what it is (lib/appadd.py look)
     AddFlow.task(box, F, onEnd)          the work, drawn by Devkit.progress from /__add/task/<id>; its id kept
                                          in F.data.task too.  pr.track(id, fromDraft, finished) follows a task,
                                          pr.resume() follows the one the draft names (true) before a page asks
                                          for the work again
     AddFlow.finished(F, {title, href, but})   called by a flow's Ready step: this add is over ("Added: <title> — Open"
                                          on the add page for a day; null when nothing was added).  A page opened
                                          again after an add is over is a FRESH add page at step 1 with that note
     AddFlow.refuse(stepEl, text, problems)  a refusal in the step it concerns, with "Copy what was wrong"
     AddFlow.json(url, body, method)      fetch -> {status, body} */
(function () {
  'use strict';
  var K = window.Devkit;
  var $ = function (s, r) { return (r || document).querySelector(s); };
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };
  var AF = window.AddFlow = {$: $, $$: $$};

  AF.esc = function (s) {
    return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]; });
  };
  AF.json = function (url, body, method) {
    var o = {method: method || (body === undefined ? 'GET' : 'POST'), credentials: 'same-origin', cache: 'no-store'};
    if (body !== undefined) { o.body = JSON.stringify(body); o.headers = {'Content-Type': 'application/json'}; }
    return fetch(url, o).then(function (r) {
      return r.text().then(function (t) { var j; try { j = JSON.parse(t); } catch (e) { j = {error: t}; } return {status: r.status, body: j}; });
    });
  };
  /* THE TOP BAR: the kit's app bar (the review's lane C, B1; the owner's decision 1), drawn at the top of <body> by
     lib/appadd.py's first script, before the page's own: ← (named for where it goes: the step before, or the
     shelf) · the title, the page's h1 · ⋯.  .af-back and .af-more are what the flows' scripts wire. */
  var SHELVES = {'/m/books/': 'Books', '/m/videos/': 'Videos', '/studio/': 'Documents', '/exercises/': 'Exercises'};
  var SHELF_OF = {book: '/m/books/', recording: '/m/books/', video: '/m/videos/', doc: '/studio/', deck: '/exercises/'};
  AF.bar = function (title) {
    if (!K || !K.bar) return null;
    var kind = document.body && document.body.getAttribute('data-add');
    var more = document.createElement('button');
    more.type = 'button'; more.className = 'dk-btn af-more';
    more.textContent = '\u22EF';
    more.setAttribute('aria-label', 'More'); more.title = 'More';
    AF.topbar = K.bar({back: {to: SHELVES[SHELF_OF[kind]] || 'the shelf', cls: 'af-back'}, title: title, heading: true,
                       more: {el: more}, gear: false});
    return AF.topbar;
  };
  AF.backName = function (F, o) {
    var b = $('.af-back');
    if (!b || !F.st) return;
    // a step to go back to only when the registry holds one (a flow opened at a later step has none: ← is the shelf's)
    var step = F.st.index() > 0 && F.st.mode() === 'one' && !(window.ParsehPage && ParsehPage.backs && ParsehPage.backs() === 0);
    var name = step ? 'Back to the step before' : 'Back to ' + (SHELVES[o.shelf] || 'the shelf');
    b.setAttribute('aria-label', name); b.title = name;
  };
  AF.size = function (n) { return n >= 104858 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB'; };

  /* ParsehBridge arrives with lib/appbridge.js, which lib/parseh.js adds after the page: waited for, briefly */
  AF.bridge = function () {
    return new Promise(function (resolve) {
      var t0 = Date.now();
      (function wait() {
        if (window.ParsehBridge) return resolve(window.ParsehBridge);
        if (Date.now() - t0 > 4000) return resolve(null);
        setTimeout(wait, 40);
      })();
    });
  };
  AF.pick = function (accept, multiple) {
    return AF.bridge().then(function (B) {
      if (B) return B.pickFile(accept, multiple);
      return new Promise(function (resolve) {
        var inp = document.createElement('input');
        inp.type = 'file'; inp.accept = accept || ''; inp.multiple = !!multiple;
        inp.addEventListener('change', function () { resolve(Array.prototype.slice.call(inp.files || [])); });
        inp.click();
      });
    }).then(function (l) { return l || []; });
  };
  /* Paste: the clipboard into the field.  `o.add` (a chatbot's answer box, a0.7.3 P3): ADDED to what is there, a
     bare JSON paste in a fence of its own (ParsehRoundTrip.addTo), never replacing it */
  AF.paste = function (btn, field, after, o) {
    o = o || {};
    btn.addEventListener('pointerdown', function (e) { e.preventDefault(); });
    btn.addEventListener('click', function () {
      var put = function (t) {
        var RT = window.ParsehRoundTrip;
        field.value = o.add && RT ? RT.addTo(field.value, t) : t;
        field.dispatchEvent(new Event('input', {bubbles: true}));
        if (after) after(t);
      };
      var refuse = function () {
        var hint = btn.parentNode.querySelector('.af-pastehint') || document.createElement('span');
        hint.className = 'af-pastehint hint';
        hint.textContent = 'Hold the field and choose Paste.';
        if (!hint.parentNode) btn.parentNode.appendChild(hint);
        field.focus();
      };
      var RT = window.ParsehRoundTrip;
      if (RT) RT.paste().then(function (t) { if (t) put(t); else refuse(); }, refuse);
      else if (window.ParsehApp && ParsehApp.pasteText) {
        Promise.resolve(ParsehApp.pasteText()).then(function (t) { if (t) put(t); else refuse(); }, refuse);
      } else if (navigator.clipboard && navigator.clipboard.readText) {
        navigator.clipboard.readText().then(function (t) { if (t) put(t); else refuse(); }, refuse);
      } else refuse();
    });
  };
  /* HONEST COPY (a0.7.3 P3.7; lib/roundtrip.js): -> Promise<{ok, cut, got, of}>, ok only when the copy worked; in the
     app through ParsehApp.copyText, read back and compared where ParsehApp.pasteText is there */
  AF.copyText = function (text) {
    return window.ParsehRoundTrip ? ParsehRoundTrip.copy(text) : Promise.resolve({ok: false});
  };
  /* a copy button: ticked only when the copy worked; a cut or refused copy said, never ticked.  onDone(result) */
  AF.copy = function (btn, text, onDone) {
    btn.addEventListener('click', function () {
      AF.copyText(typeof text === 'function' ? text() : text).then(function (r) {
        if (r.ok) {
          btn.classList.add('af-copied');
          btn.setAttribute('data-copied', '1');
          btn.classList.remove('af-copyfail');
          K.say('Copied.');
        } else {
          btn.classList.remove('af-copied');
          btn.removeAttribute('data-copied');
          btn.classList.add('af-copyfail');
          K.say(r.cut ? ParsehRoundTrip.cutLine(r) : 'It could not be copied: send it as a file instead.');
        }
        if (onDone) onDone(r);
      });
    });
  };
  /* the prompt as a FILE to a chatbot app (a0.7.3 P3.1): the shell's share sheet, the Web Share API, or a download */
  AF.share = function (text, name, message) {
    return window.ParsehRoundTrip ? ParsehRoundTrip.sendFile(text, name, message) : Promise.resolve({shared: false});
  };

  /* a group of large choices: one is chosen, kept in F.state[key] */
  AF.tiles = function (box, key, F, onPick) {
    var ways = $$('.af-way[data-v]', box);
    box.setAttribute('role', 'radiogroup');
    var at = box.closest('[data-step]');
    if (at && at.hasAttribute('data-choice')) F.choices.push({key: key, box: box, step: at});
    function mark() { ways.forEach(function (b) { b.setAttribute('aria-checked', String(F.state[key] === b.dataset.v)); }); }
    ways.forEach(function (b) {
      b.setAttribute('role', 'radio');
      b.addEventListener('click', function () {
        F.state[key] = b.dataset.v;
        mark();
        F.changed();
        if (onPick) onPick(b.dataset.v);
      });
    });
    F.onRestore(mark);
    mark();
  };

  /* review lane G (decision 7): a tap on a choice goes on -- the next step on a phone's screen, or on a tablet's
     one page the next step brought into view */
  AF.goOn = function (F) {
    F.st.refresh();
    if (F.st.mode() === 'one') return F.st.next();
    var steps = $$(':scope > [data-step]', F.st.el);
    var shown = steps.filter(function (s) { return !s.hidden && !s.hasAttribute('data-outcome'); });
    var act = document.activeElement, at = act && act.closest ? act.closest('[data-step]') : null;
    var n = shown[shown.indexOf(at || steps[F.st.index()]) + 1];
    if (n) try { n.scrollIntoView({block: 'start', behavior: 'smooth'}); } catch (e) {}
    return true;
  };
  /* review lane G (decision 7): what the choice steps before this one chose, said under the step's head ("Where
     from: On YouTube"); Back changes it */
  function chosenLine(F) {
    if (!F.st) return;
    var line = F.chosenEl;
    if (!line) {
      var head = $('.dk-steps-head', F.st.el);
      if (!head) return;
      line = F.chosenEl = document.createElement('div');
      line.className = 'af-chosen';
      head.parentNode.insertBefore(line, head.nextSibling);
    }
    var steps = $$(':scope > [data-step]', F.st.el), i = F.st.index(), bits = [];
    F.choices.forEach(function (c) {
      var k = steps.indexOf(c.step), v = F.state[c.key];
      if (k < 0 || k >= i || c.step.hidden || !v) return;
      var b = $('.af-way[data-v="' + v + '"] b', c.box);
      if (b) bits.push((c.step.dataset.title || '') + ': ' + b.textContent);
    });
    line.textContent = bits.join(' · ');
    line.hidden = !bits.length || !steps[i] || steps[i].hasAttribute('data-outcome');
  }

  /* a refusal in the step it concerns, which stays open with what was typed; what a check found wrong can be
     copied back to the chatbot (the owner's decision 8) */
  AF.refuse = function (stepEl, text, problems) {
    var box = $('.af-error', stepEl);
    if (!box) { box = document.createElement('div'); box.className = 'af-error'; stepEl.appendChild(box); }
    box.setAttribute('role', 'alert');
    box.innerHTML = '';
    if (!text) { box.hidden = true; return; }
    box.hidden = false;
    var p = document.createElement('p'); p.textContent = text; box.appendChild(p);
    if (problems && problems.length) {
      var ul = document.createElement('ul');
      problems.slice(0, 30).forEach(function (x) { var li = document.createElement('li'); li.textContent = x; ul.appendChild(li); });
      box.appendChild(ul);
      var b = K.button('Copy what was wrong', 'af-copywrong', 'Copy what was wrong, to paste into the chatbot');
      AF.copy(b, function () {
        return 'Parseh could not use your answer: ' + text + '\n' + problems.map(function (x) { return '- ' + x; }).join('\n') +
               '\nPlease correct these and send the whole answer again.';
      });
      box.appendChild(b);
    }
    try { box.scrollIntoView({block: 'nearest'}); } catch (e) {}
  };

  /* A SELECT FILLED LATE (a0.7.3, P2.1).  Its options come from the server (the languages, a document's levels), and
     a draft restored before they arrived used to be written into an empty select: lost, and then replaced by the
     select's default without a word -- a Persian video filed under English.  Now a value with no option yet is kept
     PENDING on the select (data-pending): the draft saves it as the value (AF.keep), and the code that fills the
     options applies it (AF.settle, which AF.fillLangs calls).  One that still has no option then is said beside the
     select, the select is left with no choice, and nothing goes on until the person chooses. */
  function hasOpt(sel, v) { return Array.prototype.some.call(sel.options, function (op) { return op.value === v; }); }
  function bindPending(sel) {
    if (sel._afPending) return;
    sel._afPending = true;
    // in the capture phase, so the person's choice is the value before the draft's own listener saves it
    var chosen = function () { if (sel.selectedIndex >= 0) { delete sel.dataset.pending; AF.lost(sel, ''); } };
    sel.addEventListener('input', chosen, true);
    sel.addEventListener('change', chosen, true);
  }
  AF.put = function (sel, v) {
    v = v == null ? '' : String(v);
    if (!v || hasOpt(sel, v)) { sel.value = v; delete sel.dataset.pending; AF.lost(sel, ''); return true; }
    bindPending(sel);
    sel.dataset.pending = v;
    if (sel.options.length) AF.settle(sel);        // the options are here already, and it is not one of them
    return false;
  };
  AF.keep = function (x) { return x.dataset && x.dataset.pending != null ? x.dataset.pending : x.value; };
  AF.settle = function (sel, fallback, nameOf) {
    var want = sel.dataset.pending;
    if (want == null) {
      if (fallback && (!sel.value || sel.selectedIndex < 0) && hasOpt(sel, fallback)) sel.value = fallback;
      return true;
    }
    if (hasOpt(sel, want)) { sel.value = want; delete sel.dataset.pending; AF.lost(sel, ''); return true; }
    sel.selectedIndex = -1;
    var lab = sel.closest('label'), what = lab && lab.querySelector('span') ? lab.querySelector('span').textContent : 'this';
    AF.lost(sel, 'Chosen before: ' + (nameOf ? nameOf(want) : want) + ', which is not offered here any more. ' +
            'Choose again (“' + what + '”).');
    return false;
  };
  /* the line beside a select that says its kept choice could not be put back ('' takes it away) */
  AF.lost = function (sel, text) {
    var at = sel.closest('label') || sel, line = at.nextElementSibling;
    if (!(line && line.classList.contains('af-lostsel'))) {
      if (!text) return;
      line = document.createElement('p');
      line.className = 'af-say af-warn af-lostsel';
      line.setAttribute('role', 'alert');
      at.parentNode.insertBefore(line, at.nextSibling);
    }
    line.textContent = text;
    line.hidden = !text;
    // the page may take the person to the step the select is on (the line is said where it can be read)
    if (text) sel.dispatchEvent(new CustomEvent('af-lost', {bubbles: true, detail: {text: text}}));
  };

  /* the one draft of a flow, add:<kind> */
  AF.flow = function (o) {
    var box = $(o.steps || '#flow');
    var F = {kind: o.kind, state: o.state || {}, data: {}, name: o.title || '', restored: [], el: box, choices: []};
    var key = 'add:' + o.kind;
    var fields = $$(o.fields || '[data-keep]');
    F.key = key;
    F.onRestore = function (fn) { F.restored.push(fn); };
    F.title = function (t) { if (t) { F.name = t; F.changed(); } return F.name; };
    F.called = function () { return F.name === o.title ? '' : F.name; };    // never the page's own title, which a draft lost leaves (a0.8.8)
    function counts() {
      var vis = 0, at = 0;
      $$(':scope > [data-step]', box).forEach(function (s, k) {
        if (s.hidden) return;
        vis++;
        if (k <= F.st.index()) at = vis;
      });
      return {step: at, of: vis};
    }
    var d = K.draft(key, {
      get: function () {
        var f = {};
        fields.forEach(function (x) { f[x.id] = x.type === 'checkbox' ? x.checked : AF.keep(x); });
        var c = F.st ? counts() : {step: 0, of: 0};
        var toks = [];
        Object.keys(F.data).forEach(function (k) { var v = F.data[k]; if (v && v.token) toks.push(v.token); });
        var cur = F.st && $$(':scope > [data-step]', box)[F.st.index()];
        var v = {state: F.state, fields: f, data: F.data, i: F.st ? F.st.index() : 0, title: F.name,
                step: c.step, of: c.of, at: cur ? cur.dataset.title || '' : '',
                href: location.pathname + location.search.replace(/([?&])answer=[^&]*&?/, '$1').replace(/[?&]$/, ''), tokens: toks,
                drafts: ['addup:' + o.kind]};
        // A PAGE WAITING FOR A CHATBOT'S ANSWER says so in its draft (a0.7.3 P3.2; lib/drafts.waiting): an answer
        // shared to the app is given to it (lib/answers.py)
        var w = o.waiting && F.st ? o.waiting(cur) : null;
        if (w) v.waiting = Object.assign({href: location.pathname, title: F.name || o.title || ''}, w);
        return v;
      },
      set: function (v) {
        if (!v) return;
        // AN ADD THAT IS OVER IS NOT BROUGHT BACK (a0.7.5, the owner's decision): the page opened again is a fresh
        // add page at step 1, the note "Added: … — Open" at its top (shown below, for a day)
        if (v.data && v.data.finished) {
          F.over = true;
          d.clear();
          dropDraft('addtask:' + o.kind);
          return;
        }
        Object.keys(F.state).forEach(function (k) { delete F.state[k]; });
        Object.assign(F.state, v.state || {});
        F.data = v.data || {};
        F.name = v.title || F.name;
        fields.forEach(function (x) {
          if (!v.fields || !(x.id in v.fields)) return;
          if (x.type === 'checkbox') x.checked = !!v.fields[x.id];
          else if (x.tagName === 'SELECT') { if (v.fields[x.id] !== '' && v.fields[x.id] != null) AF.put(x, v.fields[x.id]); }
          else x.value = v.fields[x.id];
        });
        F.restored.forEach(function (fn) { try { fn(v); } catch (e) { console.error(e); } });
        if (F.st) { F.st.refresh(); F.restoring = true; try { F.st.go(v.i || 0, true); } finally { F.restoring = false; } }
      }
    });
    F.save = function () { if (!F.ended) d.save(); };
    F.flush = function () { return F.ended ? Promise.resolve() : d.flush(); };
    /* A WAY OUT, AT ONCE (a0.7.3): to the shelf this flow adds to -- never history.back(), which led wherever the
       WebView had been (another add, a page long left) -- with the draft's last changes sent, never waited for
       (Devkit.leave: keepalive, or 300 ms at most for a big one) */
    F.leave = function (href) {
      if (F.ended || !K.leave) { location.href = href; return; }
      K.leave(href);
    };
    F.changed = function () { if (F.st) F.st.refresh(); F.save(); };
    F.done = function (href) {
      F.ended = true;
      // the draft's end is asked for, and waited for 1.5 s at most (a0.7.3): a busy server never holds a done add
      return Promise.race([d.clear(), new Promise(function (r) { setTimeout(r, 1500); })])
        .then(function () { if (href) location.href = href; });
    };
    F.discard = function () {
      var toks = [];
      Object.keys(F.data).forEach(function (k) { var v = F.data[k]; if (v && v.token) toks.push(v.token); });
      return Promise.all(toks.map(function (t) { return fetch('/__add/file/' + t, {method: 'DELETE', credentials: 'same-origin'}); }))
        .then(function () { return fetch('/__drafts/' + encodeURIComponent('addup:' + o.kind), {method: 'DELETE', credentials: 'same-origin'}); })
        .then(function () { return F.done(o.shelf); });
    };
    fields.forEach(function (x) { x.addEventListener('input', F.save); x.addEventListener('change', F.save); });
    // ready() is the page's, which names its own F: not asked until the steps are made and handed back
    var ready = o.ready && function (i, el) { return F.made ? o.ready(i, el) : true; };
    F.st = K.steps(box, {state: F.state, next: 'Next', done: o.done || 'Done', ready: ready, fit: o.fit,
      onDone: function () { F.done(o.shelf); },
      onStep: function (i, el) { chosenLine(F); if (!F.restoring) F.save(); AF.backName(F, o); if (o.onStep) o.onStep(i, el, !!F.restoring); }});
    F.ready = d.ready;
    F.clearDraft = function () { return d.clear(); };
    setTimeout(function () { F.made = true; F.st.refresh(); chosenLine(F); }, 0);
    top(F, o);
    liftAbove(box);
    d.ready.then(function () { if (!F.freshing && F.st.index() === 0) addedNote(F, o); });
    return F;
  };

  /* NOTHING LIES ON NEXT.  On a phone the steps' bar (Back, Next) holds to the foot of the screen (lib/devkit.css,
     sticky), or stands in a column at the right held sideways (fixed) -- where the Working pill (lib/activity.js) sits
     too, bottom right.  Its "Done: …" said on two lines (a0.8.3 phase 2) lay on the middle of Next, so a tap there
     opened the pill's list and the step never moved.  The room the bar takes is given to the page as --af-nav-b and
     --af-nav-r, and the pill stands clear of it (lib/addflow.css), as on the Words study page (lib/words.js liftAbove). */
  function liftAbove(box) {
    var de = document.documentElement, nav = null;
    function measure() {
      nav = nav && box.contains(nav) ? nav : $('.dk-steps-nav', box);
      var b = 0, rr = 0;
      if (nav && nav.getClientRects().length) {
        var r = nav.getBoundingClientRect(), pos = getComputedStyle(nav).position;
        if (pos === 'fixed' && r.left > innerWidth / 2) rr = Math.round(innerWidth - r.left);      // the column at the right
        else if ((pos === 'fixed' || pos === 'sticky') && r.top < innerHeight && r.bottom > innerHeight - 72)
          b = Math.max(0, Math.round(innerHeight - r.top));                                       // at the foot
      }
      de.style.setProperty('--af-nav-b', b + 'px');
      de.style.setProperty('--af-nav-r', rr + 'px');
    }
    measure();
    if (window.ResizeObserver) new ResizeObserver(measure).observe(box);
    addEventListener('resize', measure);
    addEventListener('scroll', measure, {passive: true});
  }

  function dropDraft(k) {
    return fetch('/__drafts/' + encodeURIComponent(k), {method: 'DELETE', credentials: 'same-origin', keepalive: true})
      .then(function () {}, function () {});
  }
  var DAY = 24 * 3600 * 1000;
  /* "Added: <title> — Open" at the top of a fresh add page, for a day after the add was over (the draft added:<kind>,
     {title, href, but, at}; `but`: what is still wanting of it); a day later it is gone and its draft with it */
  function addedNote(F, o) {
    AF.json('/__drafts/' + encodeURIComponent('added:' + o.kind)).then(function (r) {
      var v = r.status === 200 && r.body && r.body.draft && r.body.draft.value;
      if (!v || !v.title) return;
      if (!(Date.now() - (v.at || 0) < DAY)) { dropDraft('added:' + o.kind); return; }
      if (F.st.index() !== 0 || $('.af-added')) return;
      var line = document.createElement('div');
      line.className = 'af-say af-added';
      line.setAttribute('role', 'status');
      var say = document.createElement('span');
      say.className = 'af-added-what';
      var t = document.createElement('bdi');                 // a title in any script, its own direction
      t.textContent = v.title;
      say.append('Added: ', t, v.but ? '. ' + v.but : ' \u2014 ');
      line.appendChild(say);
      if (v.href) {
        var a = document.createElement('a');
        a.className = 'dk-btn af-added-open';
        a.href = v.href;
        a.textContent = v.but ? 'The shelf' : 'Open';
        a.setAttribute('aria-label', v.but ? 'The shelf' : 'Open ' + v.title);
        a.addEventListener('click', function (e) { e.preventDefault(); F.leave(v.href); });
        line.appendChild(a);
      }
      F.el.parentNode.insertBefore(line, F.el);
    }, function () {});
  }
  /* the add is over: its note kept for a day; a page that did not see it end (opened again, or restored at Ready)
     becomes a fresh add page */
  AF.finished = function (F, info) {
    F.data.finished = true;
    var w = info && info.title ? AF.json('/__drafts/' + encodeURIComponent('added:' + F.kind),
                                         {value: {title: info.title, href: info.href || '', but: info.but || '', at: Date.now()}}, 'PUT')
                               : Promise.resolve();
    if (F.restoring || F.unwatched) return w.then(function () { return AF.fresh(F); }, function () { return AF.fresh(F); });
    F.save();
    return w;
  };
  AF.fresh = function (F) {
    if (F.freshing) return F.freshing;
    F.ended = true;
    if (F.el) F.el.style.visibility = 'hidden';
    F.freshing = Promise.race([Promise.all([F.clearDraft(), dropDraft('addtask:' + F.kind)]),
                               new Promise(function (r) { setTimeout(r, 1500); })])
      .then(function () { location.replace(location.pathname); });
    return F.freshing;
  };

  /* the top bar: back (the kit's order: a sheet, a step, then the shelf the flow adds to), the title, ⋯ (Discard,
     the shelf); ⌂ beside ← is the kit's (Devkit.bar, the app mode) */
  function top(F, o) {
    var bk = $('.af-back'), more = $('.af-more');
    AF.backName(F, o);
    if (bk) bk.addEventListener('click', function () {
      if (F.st.index() > 0 && !F.st.el.querySelectorAll(':scope > [data-step]')[F.st.index()].hasAttribute('data-outcome') &&
          F.st.mode() === 'one' && K.back()) return;
      // nothing of the page's took it (no step to go back to: a flow opened at a later step, as the studio's prompt
      // page is on a device) -- a ← that does nothing is never drawn: the shelf (a0.7.3)
      F.leave(o.shelf);
    });
    if (more) more.addEventListener('click', function () {
      var s = K.sheet({title: o.title || 'Adding', content: '<p class="hint">What was chosen and typed is kept on this device ' +
        'until the add is finished or thrown away.</p>', actions: [
        {label: 'Back to the shelf', run: function () { F.leave(o.shelf); }},
        {label: 'Discard this add', run: function (sh) {
          sh.close('discard');
          K.dialog({title: 'Discard this add?', text: 'What was chosen and typed goes; nothing on the shelf changes.',
                    ok: 'Discard', cancel: 'Keep it'}).then(function (y) { if (y) F.discard(); });
        }}]});

    });
  }

  /* a file copied in, its progress drawn as it goes; F.data[slot] = {token, name, bytes} once in */
  AF.send = function (file, F, slot, box) {
    var bar = $('progress', box) || box.appendChild(document.createElement('progress'));
    var line = $('.af-sendline', box) || box.appendChild(Object.assign(document.createElement('div'), {className: 'af-sendline'}));
    box.hidden = false;
    bar.max = file.size || 1; bar.value = 0;
    line.textContent = 'Copying in ' + file.name + ': 0 of ' + AF.size(file.size);
    F.data[slot] = {name: file.name, bytes: file.size, sending: true};
    F.save();
    return K.upload(file, '/__add/file', {key: 'addup:' + F.kind, onProgress: function (d, t) {
      bar.value = d; line.textContent = 'Copying in ' + file.name + ': ' + AF.size(d) + ' of ' + AF.size(t);
    }}).then(function (a) {
      F.data[slot] = {token: a.token, name: a.name, bytes: a.bytes};
      bar.value = bar.max;
      line.textContent = file.name + ' is in (' + AF.size(a.bytes) + ').';
      F.changed();
      return a;
    }, function (e) {
      delete F.data[slot];
      line.textContent = e.message;
      F.changed();
      throw e;
    });
  };
  /* after a kill: a file that was being copied in is gone, and said so */
  AF.resumeSend = function (F, slot, box) {
    var v = F.data[slot];
    if (!v || !v.sending) return Promise.resolve(v && v.token ? v : null);
    return K.upload.check('addup:' + F.kind).then(function (c) {
      if (c.state === 'in' && c.answer && c.answer.token) {
        F.data[slot] = {token: c.answer.token, name: c.answer.name, bytes: c.answer.bytes};
        F.changed();
        return F.data[slot];
      }
      delete F.data[slot];
      F.changed();
      box.hidden = false;
      var line = $('.af-sendline', box) || box.appendChild(Object.assign(document.createElement('div'), {className: 'af-sendline'}));
      line.textContent = K.upload.lostLine(v.name);
      line.classList.add('af-lost');
      return null;
    });
  };
  AF.look = function (token, want) {
    return AF.json('/__add/look/' + token + '?for=' + encodeURIComponent(want || '')).then(function (r) { return r.body; });
  };
  /* the work, drawn from the server's state: the id kept in the flow's draft, so a reopened page polls on */
  /* a0.7.5 (point 6): the id is kept in F.data.task as well as in addtask:<kind>, and a page asks /__add/install only
     when neither names a task (pr.resume()); a task that ends without this page having seen it run -- the page
     opened again after it ended -- is not shown as this page's Ready: the add is over, and the page becomes a fresh
     one with the note (AF.finished) */
  AF.task = function (box, F, onEnd) {
    var watched = false;
    var pr = K.progress(box, {key: 'addtask:' + F.kind, every: 700,
      note: 'You can leave this page or the app: the work goes on, and coming back shows where it is.',
      poll: function (id) {
        return AF.json('/__add/task/' + id).then(function (r) {
          var t = r.body || {};
          if (r.status === 404) return {state: 'failed', line: 'It did not finish.', stopped: true, unsure: true};
          if (t.state === 'running') watched = true;
          return {state: t.state, done: t.done, total: t.total, line: t.line, result: t.result, error: t.error,
                  stopped: t.stopped, unsure: t.unsure, replaces: t.replaces, detail: t.detail};
        });
      }, onEnd: function (st) {
        // the page's own draft first (a0.8.8): brought back after the end was shown, it put the page at the work once more
        return Promise.resolve(F.ready).then(function () {
          if (F.over || F.freshing) return null;
          if (st.state !== 'done') F.data.task = null;           // a failed task is never followed again: a new ask
          if (st.state === 'done' && !watched) {
            F.unwatched = true;
            if (F.el) F.el.style.visibility = 'hidden';
          }
          // what onEnd keeps is written before the task's id is let go (Devkit.progress waits for this)
          return Promise.resolve(onEnd(st)).then(function () { return F.freshing || F.flush(); });
        });
      }});
    var track = pr.track;
    pr.track = function (id, fromDraft, finished) {
      watched = !fromDraft && !finished;
      // AN ADD THIS PAGE STARTED IS ITS OWN (a0.8.7): a page opened on the draft of an add that was over (set, above)
      // is marked over, and that mark dropped the end of the next add made on the same page: it stayed on "Done"
      // and never came to Ready (since a0.7.5, 026992ee: add a book, leave the app on Ready, add another)
      if (!fromDraft) F.over = false;
      if (F.data.task !== id) { F.data.task = id; if (!fromDraft) F.save(); }
      return track(id, fromDraft);
    };
    pr.resume = function () {
      if (pr.id()) return true;
      if (F.data.task) { pr.track(F.data.task, true); return true; }
      return false;
    };
    return pr;
  };

  /* A KILL BETWEEN THE TAP AND THE ANSWER (a0.8.8).  A page's draft is written 600 ms after its last change, so a page killed
     just after "Add it" came back a step behind, or empty, and asked for the work without the choice the person had made
     for the one already here.  Each page that adds a file says where its things are,
         o = {slot: F.data's name for the file, file: the step it is chosen in, what: the step that asks for the work,
              look: function () -> what the file is, extra: function () -> more to send}
     and sets F.looked, the promise of that look, when it comes back with a file. */
  AF.goTo = function (F, el) { F.st.go($$(':scope > [data-step]', F.st.el).indexOf(typeof el === 'string' ? $('#' + el) : el)); };
  /* the work asked for: the page's step written first (a kill from then on finds it here), then the file looked at, so that
     the choice goes with it; a choice that is needed and not known is asked for, never taken */
  AF.install = function (F, pr, o) {
    return Promise.all([F.flush(), pr.ready]).then(function () {
      if (pr.resume()) return null;                // a task the drafts name: the kit polls it, never asked again
      return Promise.resolve(F.looked).then(function () {
        var v = F.data[o.slot], d = o.look(), here = !!(d && d.ok && (d.at || d.here)), choice = F.state.dup || '';
        if (!v || !v.token) return AF.cut(F, o, {line: 'Choose the file first.'});
        if (here && !choice) return AF.cut(F, o, {line: 'One is already here: choose what to do with it.'});
        return AF.json('/__add/install', Object.assign({token: v.token, choice: d && d.ok && !here ? '' : choice}, o.extra ? o.extra() : {}))
          .then(function (r) {
            if (r.status !== 200) return AF.cut(F, o, {error: r.body.error});
            if (r.body.skipped) { F.data.result = {skipped: true}; F.save(); AF.goTo(F, 's-ready'); return null; }
            pr.track(r.body.task, false, r.body.finished);
            return null;
          }, function () { return AF.cut(F, o, {line: 'Parseh did not answer. Add it again: what was added already is not added twice.'}); });
      });
    });
  };
  AF.UNKNOWN = 'It is not known whether it was added: look on your shelf before you start it again.';
  /* the add is not over: said on the step that offers it again, the file and the choice as they were; on the first step where
     the file has to be chosen anew.  Said once the file was looked at (F.looked): what the look draws clears the step's words */
  AF.cut = function (F, o, st) {
    return Promise.resolve(F.looked).then(function () {
      var v = F.data[o.slot], d = o.look(), had = !!(v && v.token) && !(d && !d.ok);
      var el = $('#' + (had ? o.what : o.file));
      if (el.hidden) el = $$(':scope > [data-step]', F.st.el).filter(function (s) { return !s.hidden; })[0];
      var many = d && /^(shelf|library|decks-backup)$/.test(d.kind || '');
      AF.goTo(F, el);
      AF.refuse(el, !st.stopped ? st.error || st.line || 'It could not be added.' : st.unsure && !many ? AF.UNKNOWN :
        'It did not finish' + (many ? '; not all of it was put back. ' : st.replaces ? '. ' : '; nothing was added. ') + (had ? 'Add it again.' : 'Choose the file and add it again.'));
    });
  };

  /* the languages, once (the registry and config's additions) */
  var langs = null;
  AF.languages = function () {
    if (!langs) langs = AF.json('/__add/languages').then(function (r) { return r.body; });
    return langs;
  };
  /* review lane G (E3): this device's languages first (those on its shelves), the rest under "More languages" */
  AF.fillLangs = function (sel, which, value) {
    return AF.languages().then(function (L) {
      var list = which === 'gloss' ? L.gloss : L.languages;
      var here = (which === 'gloss' ? L.gloss_here : L.here) || [];
      var said = value || sel.dataset.pending || sel.value || '';
      sel.innerHTML = '';
      var opt = function (l, into) { var op = document.createElement('option'); op.value = l.code; op.textContent = l.name; into.appendChild(op); };
      var mine = list.filter(function (l) { return here.indexOf(l.code) >= 0; });
      if (!mine.length || mine.length === list.length) list.forEach(function (l) { opt(l, sel); });
      else {
        var g1 = document.createElement('optgroup'), g2 = document.createElement('optgroup');
        g1.label = 'On this device'; g2.label = 'More languages';
        mine.forEach(function (l) { opt(l, g1); });
        list.forEach(function (l) { if (here.indexOf(l.code) < 0) opt(l, g2); });
        sel.appendChild(g1); sel.appendChild(g2);
      }
      var name = function (c) { var l = list.filter(function (x) { return x.code === c; })[0]; return l ? l.name : c; };
      if (said) { if (!AF.put(sel, said)) AF.settle(sel, null, name); }
      else sel.value = AF.defaultLang(sel, which, L, list);
      return L;
    });
  };
  /* THE DEFAULT LANGUAGE (a0.7.3, P2.2), never a hard-coded English: for what a thing teaches, the person's
     language preference (the shelves' chips, Parseh.lang) when it names one language; for a video
     (data-default-from="video") then the language of the video added last, as the computer's add page does; then
     the select's data-default; then the first language */
  AF.defaultLang = function (sel, which, L, list) {
    var ok = function (c) { return !!c && list.some(function (l) { return l.code === c; }); };
    if (which !== 'gloss') {
      var pref = '';
      try { pref = window.Parseh && Parseh.lang && Parseh.lang.get ? Parseh.lang.get() : ''; } catch (e) {}
      if (ok(pref)) return pref;
      if (sel.getAttribute('data-default-from') === 'video' && ok(L.last_video)) return L.last_video;
    }
    var d = sel.getAttribute('data-default');
    return ok(d) ? d : (list[0] ? list[0].code : '');
  };
  AF.fmtTime = function (s) {
    s = Math.max(0, Math.round(s || 0));
    var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
    return (h ? h + ':' + String(m).padStart(2, '0') : m) + ':' + String(x).padStart(2, '0');
  };
  /* the long prompts of a device, in parts that the chosen chatbot takes: cut between captions, never inside one
     (lib/roundtrip.js, a0.7.3 P3.3) -> [string] */
  AF.parts = function (text, max) {
    return ParsehRoundTrip.parts(text, max).map(function (p) { return p.text; });
  };
  /* THE PROMPT, SENT (a0.7.3 P3.1, P3.3; docs/chatbot-round-trip.md): "Send to a chatbot…" first -- the prompt as a
     file through the share sheet, or "Download the prompt file" where there is none -- and under "Or copy it in
     parts" the chatbot chosen (remembered on this device) and one copy button per part, ticked once it was copied.
     o.F and o.slot: what was sent and copied is kept in the flow's draft (F.data[slot]), so a page back after a
     stop shows the same ticks.  -> the number of parts */
  AF.copyParts = function (box, text, name, o) {
    o = o || {};
    var RT = window.ParsehRoundTrip;
    var kept = o.F ? (o.F.data[o.slot || 'promptOut'] = o.F.data[o.slot || 'promptOut'] || {}) : {};
    var keep = function () { if (o.F) o.F.save(); };
    box.innerHTML = '';
    var send = K.button(RT.canSend() ? 'Send to a chatbot…' : 'Download the prompt file', 'dk-primary af-send af-share',
                        RT.canSend() ? 'Send the prompt to a chatbot app, as a file' : 'Save the prompt as a file, to attach in a chatbot');
    var sent = document.createElement('p'); sent.className = 'hint af-sentline'; sent.setAttribute('aria-live', 'polite');
    var fname = name && /\.md$/.test(name) ? name : RT.fileName(o.title || name || '');
    function said() {
      sent.textContent = kept.file ? (kept.file === 'download' ? 'Saved as ' + fname + ': attach it in your chatbot, with “' +
        RT.MESSAGE + '”.' : 'Sent as ' + fname + '. In the chatbot, send it with “' + RT.MESSAGE + '”.') :
        'One file holds the whole prompt: nothing goes through the clipboard.';
    }
    send.addEventListener('click', function () {
      AF.share(text, fname, RT.MESSAGE).then(function (r) {
        if (r && (r.shared || r.saved)) { kept.file = r.how === 'download' ? 'download' : 'shared'; kept.fileAt = Date.now(); keep(); }
        said();
      }, function (e) { sent.textContent = (e && e.message) || 'It could not be sent.'; });
    });
    box.appendChild(send); box.appendChild(sent); said();

    var det = document.createElement('details'); det.className = 'af-partsway';
    var sum = document.createElement('summary'); sum.textContent = 'Or copy it in parts'; det.appendChild(sum);
    if (kept.parts) det.open = true;
    det.addEventListener('toggle', function () { if (det.open !== !!kept.parts) { kept.parts = det.open; keep(); } });
    var pick = document.createElement('label'); pick.className = 'af-field af-chatbot';
    pick.innerHTML = '<span>Your chatbot (the parts are cut to fit it)</span>';
    var sel = document.createElement('select'); sel.className = 'af-preset';
    RT.PRESETS.forEach(function (p) { var op = document.createElement('option'); op.value = p.id; op.textContent = p.name + (p.chars ? ' · ' + Math.round(p.chars / 1000) + 'k characters' : ''); sel.appendChild(op); });
    var num = document.createElement('input'); num.type = 'number'; num.min = '1000'; num.step = '1000'; num.className = 'af-chars';
    num.setAttribute('aria-label', 'Characters per part');
    pick.appendChild(sel); pick.appendChild(num);
    det.appendChild(pick);
    var ul = document.createElement('ul'); ul.className = 'af-copyparts'; det.appendChild(ul);
    var count = 0;
    function draw() {
      var pr = RT.preset();
      sel.value = pr.id; num.hidden = pr.id !== 'other'; num.value = pr.chars;
      var parts = RT.parts(text, pr.chars);
      count = parts.length;
      var sig = pr.id + ':' + pr.chars + ':' + parts.length + ':' + text.length;
      if (kept.sig !== sig) { kept.sig = sig; kept.copied = []; keep(); }
      ul.innerHTML = '';
      parts.forEach(function (p, i) {
        var li = document.createElement('li');
        var b = K.button(parts.length > 1 ? 'Copy part ' + (i + 1) + ' of ' + parts.length : 'Copy the prompt', 'af-copy',
                         'Copy' + (parts.length > 1 ? ' part ' + (i + 1) : ' the prompt'));
        var sz = document.createElement('small');
        sz.textContent = Math.round(p.text.length / 1000) + 'k characters' + (p.from != null ? ' · captions [' + p.from + ']–[' + p.to + ']' : '');
        b.appendChild(sz);
        if ((kept.copied || []).indexOf(i + 1) >= 0) { b.classList.add('af-copied'); b.setAttribute('data-copied', '1'); }
        AF.copy(b, p.text, function (r) {
          kept.copied = (kept.copied || []).filter(function (k) { return k !== i + 1; });
          if (r.ok) kept.copied.push(i + 1);
          keep();
        });
        li.appendChild(b); ul.appendChild(li);
      });
    }
    sel.addEventListener('change', function () { RT.setPreset(sel.value, sel.value === 'other' ? +num.value || RT.OTHER_DEFAULT : 0); draw(); });
    num.addEventListener('change', function () { RT.setPreset('other', +num.value); draw(); });
    draw();
    box.appendChild(det);
    return count;
  };
  /* THE ANSWER, BROUGHT BACK (a0.7.3 P3.2): "Choose the answer file" beside a field's Paste; the file's text is
     ADDED to the field, as a paste is.  onAdded(text, name) */
  AF.answerFile = function (btn, field, onAdded) {
    btn.addEventListener('click', function () {
      ParsehRoundTrip.chooseFile().then(function (f) {
        if (!f) return;
        field.value = ParsehRoundTrip.addTo(field.value, f.text);
        field.dispatchEvent(new Event('input', {bubbles: true}));
        if (onAdded) onAdded(f.text, f.name);
      }, function (e) { K.say((e && e.message) || 'The file could not be read.'); });
    });
  };
})();

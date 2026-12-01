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
     AddFlow.task(box, F, onEnd)          the work, drawn by Devkit.progress from /__add/task/<id>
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
    var step = F.st.index() > 0 && F.st.mode() === 'one';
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
  AF.paste = function (btn, field, after) {
    btn.addEventListener('pointerdown', function (e) { e.preventDefault(); });
    btn.addEventListener('click', function () {
      var put = function (t) {
        field.value = t; field.dispatchEvent(new Event('input', {bubbles: true}));
        if (after) after(t);
      };
      var refuse = function () {
        var hint = btn.parentNode.querySelector('.af-pastehint') || document.createElement('span');
        hint.className = 'af-pastehint hint';
        hint.textContent = 'Hold the field and choose Paste.';
        if (!hint.parentNode) btn.parentNode.appendChild(hint);
        field.focus();
      };
      if (window.ParsehApp && ParsehApp.pasteText) {
        Promise.resolve(ParsehApp.pasteText()).then(function (t) { if (t) put(t); else refuse(); }, refuse);
      } else if (navigator.clipboard && navigator.clipboard.readText) {
        navigator.clipboard.readText().then(function (t) { if (t) put(t); else refuse(); }, refuse);
      } else refuse();
    });
  };
  AF.copyText = function (text) {
    var ok = function () { return true; };
    var fallback = function () {
      var ta = document.createElement('textarea');
      ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var r = false; try { r = document.execCommand('copy'); } catch (e) {}
      ta.remove(); return r;
    };
    if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(text).then(ok, fallback);
    return Promise.resolve(fallback());
  };
  AF.copy = function (btn, text) {
    btn.addEventListener('click', function () {
      AF.copyText(typeof text === 'function' ? text() : text).then(function () {
        btn.classList.add('af-copied');
        btn.setAttribute('data-copied', '1');
        K.say('Copied.');
      });
    });
  };
  AF.share = function (text, name) {
    return AF.bridge().then(function (B) {
      if (!B) return AF.copyText(text);
      return B.share(name || 'prompt.txt', 'text/plain', text, text);
    });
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
        return {state: F.state, fields: f, data: F.data, i: F.st ? F.st.index() : 0, title: F.name,
                step: c.step, of: c.of, at: cur ? cur.dataset.title || '' : '', href: location.pathname + location.search, tokens: toks,
                drafts: ['addup:' + o.kind]};
      },
      set: function (v) {
        if (!v) return;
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
    F.changed = function () { if (F.st) F.st.refresh(); F.save(); };
    F.done = function (href) {
      F.ended = true;
      return d.clear().then(function () { if (href) location.href = href; });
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
    setTimeout(function () { F.made = true; F.st.refresh(); chosenLine(F); }, 0);
    top(F, o);
    return F;
  };

  /* the top bar: back (the kit's order: a sheet, a step, the page), the title, ⋯ (Discard, the shelf) */
  function top(F, o) {
    var bk = $('.af-back'), more = $('.af-more');
    AF.backName(F, o);
    if (bk) bk.addEventListener('click', function () {
      if (F.st.index() > 0 && !F.st.el.querySelectorAll(':scope > [data-step]')[F.st.index()].hasAttribute('data-outcome') &&
          F.st.mode() === 'one') { K.back(); return; }
      F.flush().then(function () { if (history.length > 1) history.back(); else location.href = o.shelf; });
    });
    if (more) more.addEventListener('click', function () {
      var s = K.sheet({title: o.title || 'Adding', content: '<p class="hint">What was chosen and typed is kept on this device ' +
        'until the add is finished or thrown away.</p>', actions: [
        {label: 'Back to the shelf', run: function () { F.flush().then(function () { location.href = o.shelf; }); }},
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
  AF.task = function (box, F, onEnd) {
    var pr = K.progress(box, {key: 'addtask:' + F.kind, every: 700,
      note: 'You can leave this page or the app: the work goes on, and coming back shows where it is.',
      poll: function (id) {
        return AF.json('/__add/task/' + id).then(function (r) {
          var t = r.body || {};
          if (r.status === 404) return {state: 'failed', line: 'It did not finish; nothing was added.', stopped: true};
          return {state: t.state, done: t.done, total: t.total, line: t.line, result: t.result, error: t.error,
                  stopped: t.stopped, detail: t.detail};
        });
      }, onEnd: onEnd});
    return pr;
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
  /* the long prompts of a device, in parts that a chatbot app takes */
  AF.parts = function (text, max) {
    max = max || 12000;
    if (text.length <= max) return [text];
    var out = [], cur = '';
    text.split(/(\n\n)/).forEach(function (piece) {
      if ((cur + piece).length > max && cur) { out.push(cur); cur = ''; }
      cur += piece;
    });
    if (cur) out.push(cur);
    return out.map(function (p, i, a) {
      return (a.length > 1 ? '[Part ' + (i + 1) + ' of ' + a.length + (i < a.length - 1 ? ' -- wait for the rest before answering' : '') + ']\n\n' : '') + p;
    });
  };
  /* copy buttons, one per part, each ticked once copied; Share to an app… beside them */
  AF.copyParts = function (box, text, name) {
    box.innerHTML = '';
    var parts = AF.parts(text);
    var ul = document.createElement('ul'); ul.className = 'af-copyparts';
    parts.forEach(function (p, i) {
      var li = document.createElement('li');
      var b = K.button(parts.length > 1 ? 'Copy part ' + (i + 1) + ' of ' + parts.length : 'Copy the prompt', 'dk-primary af-copy',
                       'Copy' + (parts.length > 1 ? ' part ' + (i + 1) : ' the prompt'));
      var sz = document.createElement('small'); sz.textContent = Math.round(p.length / 1000) + 'k characters';
      b.appendChild(sz);
      AF.copy(b, p);
      li.appendChild(b); ul.appendChild(li);
    });
    box.appendChild(ul);
    var sh = K.button('Share to an app…', 'af-share', 'Share the prompt to a chatbot app');
    sh.addEventListener('click', function () { AF.share(text, name || 'prompt.txt'); });
    box.appendChild(sh);
    return parts.length;
  };
})();

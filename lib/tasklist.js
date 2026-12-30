/* SPDX-License-Identifier: GPL-3.0-or-later */
/* WORK LEFT OPEN BY A RESTART, on the page that started it (a0.7.5, P4.6; lib/tasksay.py).

   ParsehTasks.mount(el, kinds[, opts]) draws, into `el`, every task of those resume kinds that went on after a
   restart, waits for Wi-Fi, or stopped -- one sentence each, and its own buttons, one per meaning (Go on, Start
   again, Go on over mobile data, Cancel, Choose the backup again).  It asks GET /settings/api/tasks/state every
   two seconds while anything is live, every fifteen otherwise.  opts.choose(task) answers "Choose the backup again".
   Nothing is drawn when there is nothing to say.

   EVERY DOWNLOAD'S PIECE (a0.8.3 item 6): a download (a task counting bytes or items that goes on from what
   arrived, lib/tasksay.py _download) is drawn with its bar and "done of total" (sizes for bytes), **Stop** while it
   runs (what arrived is kept), **Start again** once stopped or failed (it goes on from there), and a failure in
   words.  opts.only(task) keeps those it answers true for; opts.live === false leaves the running ones to the page's own row (a page that draws its own bar). */
(function () {
  'use strict';
  if (window.ParsehTasks) return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  // the sizes every download's page says (lib/lookuppage.py ParsehSize: decimal units), so the piece and the
  // button beside it never say "12 MB" and "13 MB" of one pack (a0.8.3 phase 2, review-settings 14)
  function size(n) {
    if (window.ParsehSize) return window.ParsehSize(+n || 0);
    n = +n || 0;
    if (n >= 1e9) return (n / 1e9).toFixed(1) + ' GB';
    if (n >= 1e6) return Math.round(n / 1e6) + ' MB';
    return Math.max(1, Math.round(n / 1e3)) + ' KB';
  }
  // WHAT IT IS, ONCE IT NO LONGER RUNS (review-settings 11): a task's label says what it does while it runs
  // ("Getting the ARASAAC pictograms"); stopped, failed or done, its heading names the thing ("The ARASAAC
  // pictograms") and the sentence under it says how it stands
  function named(label, live) {
    label = String(label || '');
    if (live) return label;
    var m = /^(?:Getting|Fetching|Downloading|Installing|Making) (.+)$/.exec(label);
    return m ? m[1].charAt(0).toUpperCase() + m[1].slice(1) : label;
  }

  function act(id, what) {
    return fetch('/settings/api/tasks/act', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({task: id, do: what})
    }).then(function (r) { return r.json(); });
  }

  function mount(box, kinds, opts) {
    opts = opts || {};
    var timer = null, gone = false, started = false;

    function draw(list) {
      if (opts.live === false)
        list = list.filter(function (t) { return t.state !== 'running' && t.state !== 'waiting'; });
      // A ROW'S BUTTONS STAY THE SAME ELEMENTS WHILE THEY OFFER THE SAME THINGS (a0.8.3 phase 3): the box is asked
      // every two seconds while a download runs; drawn anew each time, a Stop pressed across a drawing was lost and a
      // keyboard's focus fell off it.  Rows whose buttons are unchanged keep them; only their words and bar are new.
      var shape = JSON.stringify(list.map(function (t) {
        return [t.id, t.state, !!t.failed, t.offers.map(function (o) { return [o.do, o.label]; })];
      }));
      var kept = box.__ptaskShape === shape && box.children.length === list.length ? [].slice.call(box.children) : null;
      box.__ptaskShape = shape;
      if (!kept) box.textContent = '';
      box.hidden = !list.length;
      list.forEach(function (t, i) {
        var row = kept ? kept[i] : el('div', 'ptask');
        row.setAttribute('data-task', t.id);
        row.setAttribute('data-task-state', t.state);
        var what = el('div', 'ptask-what');
        what.appendChild(el('b', 'ptask-name', named(t.label, t.state === 'running' || t.state === 'waiting')));
        var line = t.say, counted = '';
        if (t.total && t.unit === 'bytes') counted = size(Math.min(t.done, t.total)) + ' of ' + size(t.total);
        else if (t.total && t.unit === 'items') counted = Math.min(t.done, t.total) + ' of ' + t.total;
        if (t.failed) line = 'It did not finish: ' + line;
        if (counted && t.state === 'running' && line.indexOf(counted) < 0) line += ' — ' + counted;
        var said = el('span', 'ptask-say' + (t.failed ? ' ptask-failed' : ''), line);
        said.setAttribute('role', t.failed ? 'alert' : 'status');
        what.appendChild(said);
        if (t.total && (t.unit === 'bytes' || t.unit === 'items') && t.state !== 'done') {
          var bar = el('progress', 'ptask-bar');
          bar.max = t.total; bar.value = Math.min(t.done || 0, t.total);
          bar.setAttribute('aria-label', counted);
          what.appendChild(bar);
        }
        if (kept) { row.replaceChild(what, row.querySelector('.ptask-what')); return; }   // its buttons untouched
        row.appendChild(what);
        var btns = el('div', 'ptask-do');
        t.offers.forEach(function (o) {
          var b = el('button', 'parseh-btn', o.label);
          b.type = 'button';
          b.setAttribute('data-task-do', o.do);
          b.addEventListener('click', function () {
            if (o.do === 'choose' && opts.choose) { opts.choose(t); return; }
            b.disabled = true;
            act(t.id, o.do).then(function (j) {
              if (!j.ok) b.title = j.error || '';
              else if (opts.acted) opts.acted(t, o.do);
              poll();
            }, function () { b.disabled = false; });
          });
          btns.appendChild(b);
        });
        row.appendChild(btns);
        box.appendChild(row);
      });
    }

    function poll() {
      if (gone) return;
      // a box its page drew over (a section drawn again) stops asking: the new drawing has its own
      if (started && !document.contains(box)) { gone = true; return; }
      started = true;
      clearTimeout(timer);
      fetch('/settings/api/tasks/state?kinds=' + encodeURIComponent(kinds.join(',')), {cache: 'no-store'})
        .then(function (r) { return r.json(); })
        .then(function (j) {
          var list = (j && j.tasks) || [];
          if (opts.only) list = list.filter(opts.only);
          draw(list);
          var live = list.some(function (t) { return t.state === 'running' || t.state === 'waiting'; });
          if (opts.changed) opts.changed(list);
          timer = setTimeout(poll, live ? 2000 : 15000);
        }, function () { timer = setTimeout(poll, 5000); });
    }

    if (!document.getElementById('ptask-style')) {
      var st = el('style');
      st.id = 'ptask-style';
      st.textContent = '.ptask{display:flex;flex-wrap:wrap;gap:.4em 1em;align-items:center;justify-content:space-between;' +
        'padding:.5em .7em;margin:.4em 0;border:1px solid var(--rule,#ccc);border-radius:6px}' +
        '.ptask-what{display:flex;flex-direction:column;min-width:0;flex:1 1 14em}.ptask-say{opacity:.8}' +
        '.ptask-failed{opacity:1;color:var(--warn-ink,var(--warn,#a33))}.ptask-bar{width:100%;height:.6em;margin-top:.3em;accent-color:var(--accent,#a0337a)}' +
        '.ptask-do{display:flex;gap:.4em;flex-wrap:wrap}' +
        // a finger's target (review-settings 16, 32): the app's forms and any touch screen, 44 px at least
        '@media (pointer:coarse),(max-width:640px){.ptask-do button{min-height:44px;min-width:44px}}' +
        'html[data-app] .ptask-do button{min-height:44px;min-width:44px}';
      document.head.appendChild(st);
    }
    poll();
    return {refresh: poll, stop: function () { gone = true; clearTimeout(timer); }};
  }

  window.ParsehTasks = {mount: mount, named: named};
})();

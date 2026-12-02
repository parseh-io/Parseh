/* SPDX-License-Identifier: GPL-3.0-or-later */
/* WORK LEFT OPEN BY A RESTART, on the page that started it (a0.7.5, P4.6; lib/tasksay.py).

   ParsehTasks.mount(el, kinds[, opts]) draws, into `el`, every task of those resume kinds that went on after a
   restart, waits for Wi-Fi, or stopped -- one sentence each, and its own buttons, one per meaning (Go on, Start
   again, Go on over mobile data, Cancel, Choose the backup again).  It asks GET /settings/api/tasks/state every
   two seconds while anything is live, every fifteen otherwise.  opts.choose(task) answers "Choose the backup again".
   Nothing is drawn when there is nothing to say. */
(function () {
  'use strict';
  if (window.ParsehTasks) return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  function size(n) {
    n = +n || 0;
    if (n >= 1073741824) return (n / 1073741824).toFixed(1) + ' GB';
    if (n >= 1048576) return Math.round(n / 1048576) + ' MB';
    return Math.max(1, Math.round(n / 1024)) + ' KB';
  }

  function act(id, what) {
    return fetch('/settings/api/tasks/act', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({task: id, do: what})
    }).then(function (r) { return r.json(); });
  }

  function mount(box, kinds, opts) {
    opts = opts || {};
    var timer = null, gone = false;

    function draw(list) {
      box.textContent = '';
      box.hidden = !list.length;
      list.forEach(function (t) {
        var row = el('div', 'ptask');
        row.setAttribute('data-task', t.id);
        row.setAttribute('data-task-state', t.state);
        var what = el('div', 'ptask-what');
        what.appendChild(el('b', '', t.label));
        var line = t.say;
        if (t.unit === 'bytes' && t.total && t.state === 'running')
          line += ' — ' + size(t.done) + ' of ' + size(t.total);
        what.appendChild(el('span', 'ptask-say', line));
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
      clearTimeout(timer);
      fetch('/settings/api/tasks/state?kinds=' + encodeURIComponent(kinds.join(',')), {cache: 'no-store'})
        .then(function (r) { return r.json(); })
        .then(function (j) {
          var list = (j && j.tasks) || [];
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
        '.ptask-what{display:flex;flex-direction:column;min-width:0}.ptask-say{opacity:.8}' +
        '.ptask-do{display:flex;gap:.4em;flex-wrap:wrap}';
      document.head.appendChild(st);
    }
    poll();
    return {refresh: poll, stop: function () { gone = true; clearTimeout(timer); }};
  }

  window.ParsehTasks = {mount: mount};
})();

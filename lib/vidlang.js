// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — A VIDEO'S LANGUAGE (a0.7.3, P2; the owner's point 9: a Persian video filed under English).

   Two things, on every page that adds a video or shows one, on the computer and on a device:

   * ParsehVidLang.ask(check) -> Promise<code | null>
       The server stopped an add because the transcript looks like another language than the one chosen
       (youtube/lib/ytpages.py language_doubt, lib/scriptguess.py): `check` is its answer's language_check,
       {chosen, chosen_name, looks, looks_name, question}.  The person answers with one of the two languages
       (null: closed without an answer, and nothing is added).  The page then sends again, with the language
       it looks like, or with `lang_sure: true` for the one chosen.

   * ParsehVidLang.change({video, title?}) -> Promise<the answer | null>
       The video's language, changed afterwards: choose the language, read what will happen (the server's
       plan, GET /youtube/api/language), confirm (POST): the video moves to the new language's videos, and the
       page that asked opens it again (its address is its id alone, so it is the same page).

   Drawn with the device kit's sheet where the page has the kit (lib/devkit.js: the device's add pages, the
   app), and with a small dialog of its own where it has not (the computer's add page, the player): the same
   words, the same two choices.  Keyboard: the first choice takes the focus, Escape closes. */
(function () {
  'use strict';
  if (window.ParsehVidLang) return;

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  var STYLE = '.vl-scrim{position:fixed;inset:0;background:rgba(0,0,0,.45);z-index:2147483000}' +
    '.vl-box{position:fixed;z-index:2147483001;left:50%;top:50%;transform:translate(-50%,-50%);' +
    'width:min(30rem,calc(100vw - 32px));max-height:calc(100vh - 32px);overflow:auto;box-sizing:border-box;' +
    'background:var(--card,#fff);color:var(--ink,#241e21);border:1px solid var(--rule,#e3d9dd);border-radius:12px;' +
    'padding:16px 18px;box-shadow:0 12px 40px rgba(0,0,0,.3);font:15px/1.45 system-ui,sans-serif;text-align:start}' +
    '.vl-box h2{font-size:17px;margin:0 0 10px}.vl-body p{margin:6px 0}.vl-body ul{margin:6px 0;padding-inline-start:20px}' +
    '.vl-body .vl-warn{color:var(--warn-ink,var(--warn,#a8760a))}.vl-body .vl-bad{color:var(--danger,#9b3327)}' +
    '.vl-body .vl-dim{color:var(--dim,#635358);font-size:13px}' +
    '.vl-body select{font:inherit;padding:6px 8px;border-radius:8px;border:1px solid var(--rule,#e3d9dd);' +
    'background:var(--card,#fff);color:inherit;min-width:12rem;min-height:48px;max-width:100%}' +
    '.vl-body .vl-pick{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin:8px 0}' +
    '.vl-ways{display:flex;flex-direction:column;gap:8px;margin:12px 0 4px}' +
    '.vl-way{display:block;width:100%;min-height:48px;text-align:start;padding:10px 12px;border-radius:10px;cursor:pointer;' +
    'border:1px solid var(--rule,#e3d9dd);background:var(--boxbg,#faf4f6);color:inherit;font:inherit}' +
    '.vl-way b{display:block}.vl-way span{display:block;color:var(--dim,#635358);font-size:13px}' +
    '.vl-way:hover,.vl-way:focus-visible{border-color:var(--accent,#be3455)}' +
    '.vl-foot{display:flex;gap:8px;justify-content:flex-end;flex-wrap:wrap;margin-top:14px}' +
    '.vl-foot button{font:inherit;min-height:44px;padding:7px 14px;border-radius:8px;border:1px solid var(--rule,#e3d9dd);' +
    'background:var(--card,#fff);color:inherit;cursor:pointer}' +
    '.vl-foot .vl-go{background:var(--accent,#be3455);color:var(--accent-fg,#fff);border-color:transparent}' +
    '.vl-foot .vl-go[disabled]{opacity:.45;cursor:default}' +
    '@media (max-width:600px){.vl-box{top:auto;bottom:0;transform:translate(-50%,0);border-radius:12px 12px 0 0;' +
    'width:100vw;max-width:100vw}}';
  function style() {
    if (document.getElementById('vl-style')) return;
    var s = el('style'); s.id = 'vl-style'; s.textContent = STYLE;
    (document.head || document.documentElement).appendChild(s);
  }
  function kit() { return window.Devkit && typeof window.Devkit.sheet === 'function' ? window.Devkit : null; }

  /* a sheet: the kit's, or our own dialog -> {body, foot, close(why), el} */
  function sheet(title, onClose) {
    var K = kit();
    style();
    if (K) {
      var s = K.sheet({title: title, content: el('div', 'vl-body'), onClose: onClose});
      s.el.classList.add('vl-sheet');
      return {el: s.el, body: s.body.firstChild, foot: s.foot, close: function (w) { s.close(w); }};
    }
    var before = document.activeElement;
    var scrim = el('div', 'vl-scrim'), box = el('div', 'vl-box');
    box.setAttribute('role', 'dialog');
    box.setAttribute('aria-modal', 'true');
    var h = el('h2', '', title);
    h.id = 'vl-t-' + Date.now();
    box.setAttribute('aria-labelledby', h.id);
    var body = el('div', 'vl-body'), foot = el('div', 'vl-foot');
    box.appendChild(h); box.appendChild(body); box.appendChild(foot);
    document.body.appendChild(scrim); document.body.appendChild(box);
    var open = true;
    function close(why) {
      if (!open) return;
      open = false;
      scrim.remove(); box.remove();
      document.removeEventListener('keydown', key, true);
      if (before && before.focus) try { before.focus({preventScroll: true}); } catch (e) {}
      if (onClose) onClose(why || 'closed');
    }
    function key(e) {
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); close('escape'); }
      else if (e.key === 'Tab') {                    // the focus stays inside while it is up
        var f = box.querySelectorAll('button:not([disabled]), select, a[href]');
        if (!f.length) return;
        if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
        else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
      }
    }
    document.addEventListener('keydown', key, true);
    scrim.addEventListener('click', function () { close('scrim'); });
    return {el: box, body: body, foot: foot, close: close};
  }
  function footBtn(s, label, cls) {
    var K = kit();
    var b = K && K.button ? K.button(label, cls === 'vl-go' ? 'dk-primary' : '', label) : el('button', cls || '', label);
    if (!K) b.type = 'button';
    s.foot.appendChild(b);
    return b;
  }
  function way(label, sub, v) {
    var b = el('button', 'vl-way');
    b.type = 'button';
    b.setAttribute('data-v', v);
    b.appendChild(el('b', '', label));
    if (sub) b.appendChild(el('span', 'sub', sub));
    return b;
  }

  /* ---- the question before a video is filed ---- */
  function ask(check) {
    return new Promise(function (resolve) {
      var done = false;
      function end(v) { if (!done) { done = true; resolve(v); } }
      var s = sheet('Which language is it?', function () { end(null); });
      s.el.setAttribute('data-vl', 'ask');
      s.body.appendChild(el('p', 'vl-q', check.question ||
        ('This text looks like ' + check.looks_name + ', not ' + check.chosen_name + ' — which is it?')));
      var ways = el('div', 'vl-ways');
      var a = way(check.looks_name, 'It is filed under ' + check.looks_name + ' and glossed as ' + check.looks_name + '.', check.looks);
      var b = way(check.chosen_name, 'As chosen: it is filed under ' + check.chosen_name + ' all the same.', check.chosen);
      [a, b].forEach(function (x) {
        x.addEventListener('click', function () { end(x.getAttribute('data-v')); s.close('chosen'); });
        ways.appendChild(x);
      });
      s.body.appendChild(ways);
      s.body.appendChild(el('p', 'vl-dim', 'Nothing is added until you choose.'));
      if (!kit()) footBtn(s, 'Cancel').addEventListener('click', function () { s.close('cancel'); });
      setTimeout(function () { try { a.focus(); } catch (e) {} }, 30);
    });
  }

  /* ---- the language, changed afterwards ---- */
  function getJ(url) {
    return fetch(url, {credentials: 'same-origin', cache: 'no-store'}).then(function (r) {
      return r.json().catch(function () { return {ok: false, error: 'HTTP ' + r.status}; });
    });
  }
  function change(o) {
    var vid = o.video;
    return new Promise(function (resolve) {
      var done = false;
      function end(v) { if (!done) { done = true; resolve(v); } }
      var s = sheet('The language of this video', function () { end(null); });
      s.el.setAttribute('data-vl', 'change');
      var now = el('p', 'vl-now', 'Reading…');
      var lab = el('label', 'vl-pick');
      lab.appendChild(el('span', '', 'It teaches '));
      var sel = el('select');
      sel.id = 'vl-to';
      lab.appendChild(sel);
      var what = el('div', 'vl-what');
      what.setAttribute('aria-live', 'polite');
      s.body.appendChild(now); s.body.appendChild(lab); s.body.appendChild(what);
      var cancel = footBtn(s, 'Cancel');
      var go = footBtn(s, 'Move it', 'vl-go');
      go.disabled = true;
      cancel.addEventListener('click', function () { s.close('cancel'); });
      var cur = null, asked = 0;
      function base() { return '/youtube/api/language?video=' + encodeURIComponent(vid); }
      getJ(base()).then(function (p) {
        if (!p.ok) { now.textContent = p.error || 'This video’s language could not be read.'; now.className = 'vl-bad'; return; }
        cur = p.from;
        now.textContent = 'It is filed under ' + cur.name + '. Choose the language it teaches:';
        p.languages.forEach(function (l) {
          var op = el('option', '', l.name);
          op.value = l.code;
          sel.appendChild(op);
        });
        sel.value = cur.code;
        try { sel.focus(); } catch (e) {}
      });
      sel.addEventListener('change', function () {
        what.innerHTML = '';
        go.disabled = true;
        if (!cur || sel.value === cur.code) return;
        var n = ++asked, to = sel.value;
        what.appendChild(el('p', 'vl-dim', 'Looking at what would change…'));
        getJ(base() + '&to=' + encodeURIComponent(to)).then(function (p) {
          if (n !== asked) return;
          what.innerHTML = '';
          if (!p.ok || p.refused) { what.appendChild(el('p', 'vl-bad', p.refused || p.error || 'It cannot be moved.')); return; }
          if (p.warn) what.appendChild(el('p', 'vl-warn', p.warn + ' Check that ' + p.to.name + ' is right.'));
          var ul = el('ul');
          (p.lines || []).forEach(function (t) { ul.appendChild(el('li', '', t)); });
          what.appendChild(ul);
          go.textContent = 'Move it to ' + p.to.name;
          go.disabled = false;
        });
      });
      go.addEventListener('click', function () {
        if (go.disabled) return;
        go.disabled = true;
        var to = sel.value;
        what.appendChild(el('p', 'vl-dim', 'Moving it…'));
        fetch('/youtube/api/language', {method: 'POST', credentials: 'same-origin',
                                        headers: {'Content-Type': 'application/json'},
                                        body: JSON.stringify({video: vid, to: to})})
          .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'HTTP ' + r.status}; }); })
          .then(function (j) {
            if (!j.ok) { what.appendChild(el('p', 'vl-bad', j.error || 'It could not be moved.')); return; }
            end(j);
            s.close('done');
            if (o.onDone) o.onDone(j);
            else location.reload();
          }, function (e) {
            what.appendChild(el('p', 'vl-bad', 'The server did not answer (' + ((e && e.message) || e) + '): nothing was moved.'));
            go.disabled = false;
          });
      });
    });
  }

  window.ParsehVidLang = {ask: ask, change: change};
})();

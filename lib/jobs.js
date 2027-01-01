/* SPDX-License-Identifier: GPL-3.0-or-later
   WHERE A HEAVY JOB RUNS, chosen before the press and said (a0.8.8; lib/jobplace.py, docs/sync.md "Where a job
   runs"), and the job followed on the paired computer it was sent to (a0.7.0, lane D; lib/syncjobs.py).

     ParsehJobs.where(host, o)        the choice drawn in `host`: this computer, and each paired one that can, with what
                                      each has and how long it takes there; one line where there is nothing to choose
       o.kind     the kind of job (lib/syncjobs.py KINDS)
       o.args     its args, or a function that says them now (what the kind needs to know what each computer can)
       o.compact  a list in one line, for a narrow place or one repeated down a page
       o.legend   what the frame is called, where a page has more than one heavy action (else "Where it runs")
       o.hereToo  this computer can after all, by something only the page knows (a translator that runs in the browser)
       o.quiet    nothing drawn where there is nothing to choose and this computer does it
       o.saidHere the page itself says why this computer cannot, right above: the choice does not say it again
       o.onchange called when the place, or what is known of it, changes
       -> .body()    {send_to: "here" | a computer's id} to go with the press, {} where nothing is chosen (the door asks)
          .place()   that id or null;  .name() how it is said ("this computer", "Desk");  .refresh() asked again
     Every choice of one kind on a page is one choice: made in one place, it is made in all.

     ParsehJobs.fetch(url, opts, o)   fetch() for a door that may lend its work:
                                      the same Response back, as if the work had
                                      been done here
       o.defer   resolve as soon as the job is sent (the page follows it itself,
                 as a book's build does through __build/status, or the add
                 page's transcription through its own status)
       o.offered called when "Send to <partner>" is offered: from there the job's
                 state is followed, so a page's own deadline must stop (the
                 player's estimate gives up after two minutes otherwise)

   When "send heavy jobs to paired computers" is on and the press names no place
   that can do it, the door answers 409 with `jobs.places` (jobplace.places).  A
   small panel then says why and offers each: "Do it on this computer", "Send to
   <partner>"; pressed, the same request goes again with `send_to`, and the
   panel follows the job: "waiting for <partner>", "on <partner>", "done".  A job
   is never moved to another computer: one that stays silent is said, and since
   when, with Cancel and Choose again (which takes the job back first).

   Loaded by lib/parseh.js from beside itself, like lib/activity.js. */
(function () {
  if (window.ParsehJobs) return;
  var FOLLOW_MS = 2000;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function style() {
    if (document.getElementById('pj-style')) return;
    var s = el('style');
    s.id = 'pj-style';
    s.textContent =
      '.pj-panel{position:fixed;left:calc(1rem + max(env(safe-area-inset-left,0px),var(--app-inset-left,0px)));bottom:calc(1rem + max(env(safe-area-inset-bottom,0px),var(--app-inset-bottom,0px)));z-index:2147483000;box-sizing:border-box;max-width:min(26rem,calc(100vw - 2rem - max(env(safe-area-inset-left,0px),var(--app-inset-left,0px))));' +
      // the page's own names (--card, --ink: lib/parseh.css, light and dark); --fg is set by no page, so a dark page
      // once got this panel's fallback ink, dark on dark.  Its words are the interface's: left to right, at the
      // start, whatever the page around them is written in (a Persian reader is right to left)
      'background:var(--card,var(--bg,#fff));color:var(--ink,var(--fg,#222));border:1px solid var(--rule,#bbb);' +
      'border-radius:.5rem;direction:ltr;text-align:start;' +
      'box-shadow:0 .2rem .8rem rgba(0,0,0,.18);padding:.7rem .9rem;font:inherit;font-size:.92rem;line-height:1.35;' +
      // never the whole height: what does not fit is scrolled to inside it
      'max-height:45vh;max-height:45dvh;overflow-y:auto;overscroll-behavior:contain}' +
      '.pj-panel p{margin:0 0 .5rem}.pj-panel .pj-say{font-weight:600}' +
      // a phone sideways has little height: what it says and its buttons on one line where they fit, or «gloss a stretch»,
      // which ends above it, was left a strip of 120px (a0.8.11)
      '@media (orientation:landscape) and (max-height:500px){.pj-panel:not([hidden]){display:flex;flex-wrap:wrap;align-items:center;gap:.3rem .8rem;padding:.3rem .5rem .3rem .9rem;' +
      // and while it asks which computer, the buttons come before what each computer has, in one row where they fit: the
      // sheet and the question share what the bar leaves (--pj-room; lib/mobile.css gives the sheet its least)
      'max-width:min(36rem,calc(100vw - 2rem - var(--dk-safe-l,0px) - var(--dk-safe-r,0px)));max-height:min(7.5rem,32vh)}' +
      '.pj-panel .pj-each{order:1;flex:1 0 100%}' +
      '.pj-panel p,.pj-panel .pj-each{margin:0}}' +
      '.pj-panel .pj-row{display:flex;flex-wrap:wrap;gap:.4rem}' +
      '.pj-panel button{font:inherit;cursor:pointer;padding:.25rem .7rem;border-radius:.35rem;' +
      'border:1px solid var(--rule,#999);background:transparent;color:inherit}' +
      '@media (pointer:coarse){.pj-panel button{min-height:44px;padding:.25rem .9rem}}' +      // a finger's
      '.pj-panel button.pj-go{border-color:var(--accent,#a0205a);color:var(--link,var(--accent,#a0205a))}' +
      '.pj-panel .pj-each{margin:0 0 .5rem;padding:0;list-style:none}.pj-panel .pj-each li{margin:.15rem 0}' +
      '.pj-where{direction:ltr;text-align:start;font-size:.92em;line-height:1.4;margin:.4em 0;min-width:0;color:var(--ink,var(--fg,inherit))}' +
      '.pj-where:empty{display:none}' +               // nothing to choose takes no room (in a bar, not even its gap)
      '.pj-where fieldset{border:1px solid var(--rule,#bbb);border-radius:.45em;margin:0;padding:.3em .7em .45em;min-width:0}' +
      '.pj-where legend{padding:0 .3em;color:var(--dim,#666)}.pj-where p{margin:.2em 0}' +
      '.pj-where.pj-where label.pj-place{display:flex;margin:0;font-size:inherit;gap:.5em;align-items:baseline;padding:.15em 0;cursor:pointer}' +
      '.pj-where label.pj-no{cursor:default;color:var(--dim,#666)}.pj-where.pj-where label.pj-place input{accent-color:var(--accent,#a0205a);flex:none;margin:0;width:auto}' +
      '.pj-where .pj-has{color:var(--dim,#666)}.pj-where .pj-lost{color:var(--ink,inherit);border-inline-start:3px solid var(--accent,#a0205a);padding-inline-start:.5em}' +
      '.pj-where select{font:inherit;max-width:100%;color:inherit;background:var(--bg,#fff);border:1px solid var(--rule,#bbb);border-radius:.3em;padding:.1em .3em}' +
      '.pj-where a{color:var(--link,var(--accent,#a0205a))}' +
      '@media (pointer:coarse){.pj-where.pj-where label.pj-place{min-height:44px;align-items:center}.pj-where select{min-height:44px}}';
    (document.head || document.documentElement).appendChild(s);
  }
  /* THE ROOM IT TAKES AT THE FOOT, said on <html> (--pj-room) while it is up: a phone's "gloss a stretch" ends above it
     (lib/mobile.css), so no button of that sheet is under it (a0.8.7) */
  var roomTimer = 0;
  function room() {
    clearTimeout(roomTimer);
    var html = document.documentElement, all = document.querySelectorAll('.pj-panel'), h = 0;
    for (var i = 0; i < all.length; i++) h = Math.max(h, Math.ceil(innerHeight - all[i].getBoundingClientRect().top) + 8);
    if (h) { html.style.setProperty('--pj-room', h + 'px'); roomTimer = setTimeout(room, 500); }
    else html.style.removeProperty('--pj-room');
  }
  function panel() {
    style();
    var p = el('div', 'pj-panel');
    p.setAttribute('role', 'status');
    p.setAttribute('dir', 'ltr');
    document.body.appendChild(p);
    room();
    // its words change its size: the pill (lib/activity.js) moves with it at once, not at its next half-second look
    if (window.ResizeObserver) new ResizeObserver(function () { room(); window.dispatchEvent(new Event('parseh-foot')); }).observe(p);
    return p;
  }
  function json(obj, status) {
    return new Response(JSON.stringify(obj), {status: status,
      headers: {'Content-Type': 'application/json'}});
  }

  /* the job followed until it ends -> its last view */
  function follow(id, box) {
    return new Promise(function (resolve) {
      var say = el('p', 'pj-say', 'waiting for the computer chosen');
      var row = el('div', 'pj-row');
      var stop = el('button', null, 'Cancel');
      box.textContent = '';
      box.appendChild(say);
      var anew = el('button', 'pj-go', 'Choose again'), choosing = false;
      row.appendChild(stop);
      box.appendChild(row);
      anew.addEventListener('click', function () { choosing = true; stop.click(); });
      stop.addEventListener('click', function () {
        stop.disabled = anew.disabled = true;
        fetch('/__jobs/cancel', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                 body: JSON.stringify({id: id})}).catch(function () {});
      });
      function look() {
        fetch('/__jobs/state?id=' + encodeURIComponent(id), {cache: 'no-store'})
          .then(function (r) { return r.json(); })
          .then(function (j) {
            say.textContent = j.state === 'done' && j.taken_by_name ? 'done on ' + j.taken_by_name : j.say || j.state;
            // THE COMPUTER CHOSEN DOES NOT TAKE IT NOW: it is waited for, never replaced; the person may choose again
            if (!j.stuck) anew.remove(); else if (!anew.parentNode) row.appendChild(anew);
            if (j.state === 'waiting' || j.state === 'taken') { setTimeout(look, FOLLOW_MS); return; }
            row.remove();
            if (j.state === 'cancelled') {
              say.textContent = choosing ? 'taken back: choose where it runs, and press again' : 'cancelled';
              if (choosing) again(j.kind);
            }
            setTimeout(function () { box.remove(); }, j.state === 'done' ? 2500 : 8000);
            resolve(j);
          }, function () { setTimeout(look, FOLLOW_MS * 2); });
      }
      look();
    });
  }

  /* ------------------------------------------------------------ where it runs */
  var PICK = {};                 // kind -> the place picked on this page: "here" or a computer's id
  var ASKED = {};                // kind + args -> {at, p}: one question for the many choices a page may draw
  var ASK_MS = 15000;

  function askPlaces(kind, args, fresh) {
    var key = JSON.stringify([kind, args || {}]), got = ASKED[key], now = Date.now();
    if (got && !fresh && now - got.at < ASK_MS) return got.p;
    var p = fetch('/__jobs/where', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                    body: JSON.stringify({kind: kind, args: args || {}})})
      .then(function (r) { return r.json(); }).then(function (j) { if (!j.ok) throw new Error(j.error || 'no answer'); return j; });
    ASKED[key] = {at: now, p: p};
    p.catch(function () { delete ASKED[key]; });
    return p;
  }
  function again(kind) {         // nothing chosen any more: every choice of this kind asks anew
    delete PICK[kind];
    ASKED = {};
    window.dispatchEvent(new CustomEvent('parseh-where', {detail: {kind: kind, ask: true}}));
  }
  function facts(p) { return [p.has, p.lacks, p.time].filter(Boolean).join(' \u00b7 '); }
  function known(j, id) {
    if (id === 'here') return j.here;
    return (j.computers || []).filter(function (c) { return c.id === id; })[0] || null;
  }
  function choosable(p) { return !!p && p.can === true; }
  /* THE LAST ANSWER, for a quiet choice in one line (a book's header, a studio document's bar): it comes with the page, in
     a cookie (lib/jobplace.py cookies), and is drawn at once, not to be used until the new answer is here, so the choice
     does not push the page's text down once it is read (a0.8.8; the browser's own copy was not there the first time) */
  function last(kind) {
    var m = new RegExp('(?:^|;\\s*)parseh_where_' + kind + '=([^;]*)').exec(document.cookie || '');
    try { return m && m[1] ? JSON.parse(decodeURIComponent(m[1])) : null; } catch (e) { return null; }
  }

  var SEQ = 0;
  var LEGEND = {gloss: 'Where Parseh glosses', transcribe: 'Where it is transcribed', 'word-align': 'Where the exact word times are made',
                'gloss-count': 'Where the meanings are counted', review: 'Where the review is prepared'};
  function where(host, o) {
    var W = {j: null, seq: 0};
    if (!host || location.protocol === 'file:') return {body: function () { return {}; }, place: function () { return null; },
      name: function () { return ''; }, refresh: function () {}};
    style();
    host.classList.add('pj-where');
    host.setAttribute('dir', 'ltr');
    host.setAttribute('data-pj-where', o.kind);
    var group = 'pj-w' + (++SEQ);
    function args() { return (typeof o.args === 'function' ? o.args() : o.args) || {}; }
    function place() {
      if (!W.j) return PICK[o.kind] || null;
      var mine = PICK[o.kind];
      if (mine) return choosable(known(W.j, mine)) ? mine : null;      // it cannot now: chosen again, never replaced
      return W.j.chosen || null;
    }
    function name() {
      var p = W.j && place() && known(W.j, place());
      return p ? (place() === 'here' ? p.label : p.name) : '';
    }
    function changed() { if (o.onchange) o.onchange(api); }
    function pick(id) {
      PICK[o.kind] = id;
      if (o.hereToo) fetch('/__jobs/where', {method: 'POST', headers: {'Content-Type': 'application/json'},      // no door of the
        body: JSON.stringify({kind: o.kind, args: args(), keep: id})}).catch(function () {});                    // server's sees a press here
      window.dispatchEvent(new CustomEvent('parseh-where', {detail: {kind: o.kind}}));
    }
    function draw() {
      var j = W.j, at = place(), before = false;
      host.textContent = '';
      if (!j && o.quiet && o.compact && (j = last(o.kind))) { before = true; at = j.chosen || null; }
      if (!j) {
        // a quiet place says nothing before the answer either: in a book's header the line came and went as the page
        // loaded, the header grew a row and lost it again, and the text moved under the pointer
        if (!o.quiet) host.appendChild(el('p', 'pj-has', 'Looking at where it can run\u2026'));
        return;
      }
      host.setAttribute('data-pj-place', before ? '' : at || '');
      var here = j.here, comps = j.computers || [], line;
      if (!before && !at && PICK[o.kind] && !j.lost) {
        var gone = known(j, PICK[o.kind]);
        j = Object.assign({}, j, {lost: gone && gone.why && !(gone === j.here && o.saidHere) ? cap(gone.why, gone.name) + '. Choose where it runs.' : 'The computer chosen cannot do this now: choose where it runs.'});
      }
      if (j.lost && !at) { line = el('p', 'pj-lost', j.lost); line.setAttribute('role', 'status'); host.appendChild(line); }
      if (o.quiet && !comps.some(choosable) && !(here && here.can)) return;      // nobody can (a device with no computer too): the button says why when pressed
      // "choose where it runs" is never said over nothing to choose: this computer alone is then the choice
      if (!(j.lost && !at && here && here.can) && (!comps.length || (!comps.some(choosable) && here && here.can))) {
        if (o.quiet && here && here.can) { if (o.compact || !j.off) return; }
        if (o.compact) {
          line = el('p', 'pj-one', here ? (here.can ? 'Runs on ' + here.label : cap(here.why)) : 'A computer of yours does it');
          if (j.off) { var o1 = el('a', null, 'a paired computer could'); o1.href = j.off_link; o1.title = j.off;
                       line.appendChild(document.createTextNode(' \u00b7 ')); line.appendChild(o1); }
          host.appendChild(line);
          return;
        }
        // NOTHING TO CHOOSE: one line says where, and why not elsewhere
        if (!(o.saidHere && here && !here.can)) host.appendChild(el('p', 'pj-one', here ? (here.can ? 'Runs on ' + here.label + '.' : cap(here.why) + '.')
                                                : 'This device does not do it itself: a computer of yours does.'));
        comps.forEach(function (c) { host.appendChild(el('p', 'pj-has', cap(c.why, c.name) + '.')); });
        if (j.off) {
          line = el('p', 'pj-has', j.off + ': ');
          var a = el('a', null, 'Settings \u2192 Devices, under Jobs');
          a.href = j.off_link;
          line.appendChild(a);
          line.appendChild(document.createTextNode('.'));
          host.appendChild(line);
        } else if (!here && !comps.length) host.appendChild(el('p', 'pj-has', 'No computer is paired with this device.'));
        return;
      }
      var all = (here ? [here] : []).concat(comps);
      function label(p) { return p.id === 'here' ? p.label : p.name; }
      if (o.compact) {
        var lab = el('label', null, (o.legend || 'Runs on') + ' '), sel = el('select');
        sel.setAttribute('aria-label', 'where it runs');
        if (!at) { var none = el('option', null, 'choose\u2026'); none.value = ''; sel.appendChild(none); }
        all.forEach(function (p) {
          var op = el('option', null, label(p) + (choosable(p) ? '' : ' (cannot)'));
          op.value = p.id; op.disabled = !choosable(p); if (p.why) op.title = p.why;
          sel.appendChild(op);
        });
        sel.value = at || '';
        sel.disabled = before;
        sel.addEventListener('change', function () { if (sel.value) pick(sel.value); });
        lab.appendChild(sel);
        host.appendChild(lab);
        var p0 = at && known(j, at);
        if (p0 && facts(p0)) host.appendChild(el('span', 'pj-has', ' ' + facts(p0)));
        return;
      }
      var fs = el('fieldset');
      fs.appendChild(el('legend', null, o.legend || LEGEND[o.kind] || 'Where it runs'));
      all.forEach(function (p) {
        var ok = choosable(p), l = el('label', 'pj-place' + (ok ? '' : ' pj-no')), r = el('input');
        r.type = 'radio'; r.name = group; r.value = p.id; r.disabled = !ok; r.checked = ok && p.id === at;
        r.addEventListener('change', function () { if (r.checked) pick(p.id); });
        l.appendChild(r);
        var t = el('span');
        t.appendChild(el('b', null, p.id === 'here' ? cap(p.label) : p.name));
        var more = ok ? facts(p) + (p.why ? (facts(p) ? '. ' : '') + p.why : '') : p.why;
        var also = ok && o.says ? o.says(p) : '';            // the page's own word on what happens there
        if (also) more = more ? more.replace(/\.$/, '') + '. ' + also : also;
        if (!ok && p.id === 'here' && o.saidHere) more = 'cannot, as said above';
        if (more) t.appendChild(el('span', 'pj-has', ': ' + more));
        l.appendChild(t);
        fs.appendChild(l);
      });
      host.appendChild(fs);
    }
    function refresh(fresh) {
      var seq = ++W.seq;
      draw();
      return askPlaces(o.kind, args(), fresh === true).then(function (j) {
        if (seq !== W.seq) return;
        if (o.hereToo && j.here && !j.here.can) {
          j = Object.assign({}, j, {here: Object.assign({}, j.here, {can: true, why: ''}),
                                    chosen: j.kept || j.lost ? j.chosen : 'here'});
        }
        W.j = j; draw(); changed();
      }, function () {
        if (seq !== W.seq || W.j) return;
        host.textContent = '';
        if (!o.quiet) host.appendChild(el('p', 'pj-has', 'Where it can run could not be asked: Parseh does not answer.'));
      });
    }
    window.addEventListener('parseh-where', function on(e) {
      if (!document.contains(host)) { window.removeEventListener('parseh-where', on); return; }   // drawn again elsewhere
      if (e.detail.kind !== o.kind) return;
      if (e.detail.ask) { W.j = null; refresh(true); return; }
      var had = document.activeElement && host.contains(document.activeElement);
      draw();
      if (had) { var f = host.querySelector('input:checked,select'); if (f) f.focus(); }
      changed();
    });
    var api = {place: place, name: name, refresh: refresh, draw: draw, el: host,
               answer: function () { return W.j; },
               body: function () { var p = place(); return p ? {send_to: p} : {}; }};
    // drawn from a node not in the page yet as well: the first answer comes later than the caller's own appendChild
    api.ready = new Promise(function (ok) { setTimeout(function () { refresh().then(ok); }, 0); });      // the first answer is here, or none comes
    draw();
    return api;
  }
  // a sentence's first letter; a computer's name (`not`) stays as the person wrote it
  function cap(s, not) { s = String(s || ''); if (not && s.indexOf(not) === 0) return s; return s.charAt(0).toUpperCase() + s.slice(1); }

  function offer(url, opts, j, o) {
    var P = j.jobs.places || null;
    var can = (P ? P.computers : j.jobs.send || []).filter(function (p) { return p.can !== false; });
    var mine = P && P.here && P.here.can ? P.here : null;
    if (mine) can = [mine].concat(can);
    var box = panel();
    box.appendChild(el('p', null, cap(j.error || 'This computer cannot do this.') +
      (can.length ? '' : ' No paired computer that can do it is known.')));
    if (P) {
      var each = el('ul', 'pj-each');
      can.concat(P.computers.filter(function (p) { return p.can === false; })).forEach(function (p) {
        var f = p.can === true ? facts(p) + (p.why ? (facts(p) ? '. ' : '') + p.why : '') : p.why;
        if (f) each.appendChild(el('li', null, (p.can === true ? (p === mine ? cap(p.label) : p.name) + ': ' : '') + f));
      });
      if (each.children.length) box.appendChild(each);
    }
    var row = el('div', 'pj-row');
    box.appendChild(row);
    return new Promise(function (resolve) {
      can.forEach(function (p) {
        var b = el('button', 'pj-go', p === mine ? 'Do it on ' + mine.label :
          'Send to ' + p.name + (p.can == null ? ' (not reached yet)' : ''));
        b.addEventListener('click', function () {
          Array.prototype.forEach.call(row.querySelectorAll('button'), function (x) { x.disabled = true; });
          var body = {};
          try { body = JSON.parse((opts && opts.body) || '{}') || {}; } catch (e) {}
          body.send_to = p.id;
          body.send_kind = j.jobs.kind;
          if (p === mine) {              // done here: the answer is the door's own, as if it had been asked so at once
            PICK[j.jobs.kind] = 'here';
            box.remove();
            lendable(url, Object.assign({}, opts, {body: JSON.stringify(body)}), o).then(resolve, function (e) {
              resolve(json({ok: false, error: String(e && e.message || e)}, 409)); });
            window.dispatchEvent(new CustomEvent('parseh-where', {detail: {kind: j.jobs.kind}}));
            return;
          }
          fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'},
                      body: JSON.stringify(body)})
            .then(function (r) { return r.json(); })
            .then(function (k) {
              if (!k.ok || !k.job) { box.remove(); resolve(json({ok: false, error: k.error || 'it was refused'}, 409)); return; }
              if (window.Devkit) Devkit.jobSent(k.job, (j.jobs || {}).kind || '');
              // a page that follows its own job (the add page's transcription, by its token)
              if (o.defer && typeof k.job !== 'object') { box.remove(); resolve(json(k, 200)); return; }
              var ended = follow(k.job.id, box);
              if (o.defer) { resolve(json(k, 200)); return; }
              ended.then(function (v) {
                if (v.state === 'done') resolve(json(Object.assign({ok: true}, v.result), 200));
                else resolve(json({ok: false, error: v.reason || v.say || v.state}, 409));
              });
            }, function (e) { box.remove(); resolve(json({ok: false, error: String(e && e.message || e)}, 409)); });
        });
        row.appendChild(b);
      });
      var no = el('button', null, can.length ? 'Not now' : 'Close');
      no.addEventListener('click', function () { box.remove(); resolve(json(j, 409)); });
      row.appendChild(no);
    });
  }

  /* sent to the computer the press named: followed in the panel, as after its button */
  function sent(k, r, o) {
    if (window.Devkit) Devkit.jobSent(k.job, k.job.kind || '');
    if (o.offered) o.offered(k);
    var ended = follow(k.job.id, panel());
    if (o.defer) return r;
    return ended.then(function (v) {
      return v.state === 'done' ? json(Object.assign({ok: true}, v.result), 200)
                                : json({ok: false, error: v.state === 'cancelled' ? 'the job was taken back' : v.reason || v.say || v.state}, 409);
    });
  }

  function lendable(url, opts, o) {
    o = o || {};
    return fetch(url, opts).then(function (r) {
      if (r.status === 202) {
        return r.clone().json().then(function (k) {
          return k && k.ok && k.lent === true && k.job && k.job.id ? sent(k, r, o) : r;
        }, function () { return r; });
      }
      if (r.status !== 409) return r;
      return r.clone().json().then(function (j) {
        if (j && j.jobs && o.offered) o.offered(j);
        return j && j.jobs ? offer(url, opts, j, o) : r;
      }, function () { return r; });
    });
  }

  /* HOW FAR A JOB SENT TO A COMPUTER IS, in one line for the page's own place: "Glossing on Desk \u2014 3 of 12 sentences" */
  function said(v, verb) {
    if (v.state !== 'taken') return 'Sent: ' + (v.say || v.state);
    var on = 'on ' + (v.taken_by_name || 'the computer chosen'), far = String(v.say || '');
    far = far.indexOf(on) === 0 ? far.slice(on.length).replace(/^\s*:\s*/, '') : '';
    if (far.indexOf(verb) === 0) far = far.slice(verb.length).replace(/^[\s\u2014\u2026-]+/, '');
    return verb + ' ' + on + (far ? ' \u2014 ' + far : '\u2026');
  }

  function news() { if (window.Devkit) return Devkit.news(); }

  window.ParsehJobs = {fetch: lendable, follow: follow, news: news, where: where, again: again, said: said};
  // a page that drew its place for the choice before this file came (lib/parseh.js loads it late) draws it now
  window.dispatchEvent(new Event('parseh-jobs'));
})();

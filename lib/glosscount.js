// SPDX-License-Identifier: GPL-3.0-or-later
// HOW COMMON EACH MEANING IS (a0.8.7, lib/glosscount.py): one row at the foot of each language's card on the Reading
// help, for the pair the card is glossed in.  It says what the count is in one sentence, how long it takes, and then
// Count / Stop / Go on, its progress, or "Counted on <date>"; refused with the reason where the pair has no sentences
// (naming the row that fetches them).  On another device, and in the app mode, it only reads: the count runs on the
// computer.  Drawn after the page's own draw (the card is rebuilt each time), from /lookup/api/countstate.
(function () {
  'use strict';
  var root = document.getElementById('rh');
  if (!root) return;
  var seen = {}, polling = {}, going = {};         // going: a count of the pair is under way, or was just asked for
  function esc(s) { return String(s == null ? '' : s).replace(/[<>&"]/g, function (c) {
    return {'<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;'}[c]; }); }
  function post(what, body) {
    return fetch('/lookup/api/' + what, {method: 'POST', headers: {'Content-Type': 'application/json'},
                                         body: JSON.stringify(body)})
      .then(function (r) { return r.json().catch(function () { return {ok: false, error: 'no answer'}; }); });
  }
  function pct(t) { return t.total ? Math.min(100, Math.round(100 * (t.done || 0) / t.total)) : 0; }
  // A DEVICE IN THE APP MODE SENDS THE COUNT (a0.8.7, part A): to a paired computer that has the pair's sentences,
  // as a job of a0.7.0 (lib/jobs.js offers "Send to <computer>"); the counts stay on that computer, where its
  // glossing reads them; the row follows the job in words
  function sentLive(j) { return j && (j.state === 'waiting' || j.state === 'taken'); }
  function sentHtml(c) {
    var j = c.sent, who = j && j.taken_by_name ? ' on ' + j.taken_by_name : '';
    var line = '', act = '', nobody = null;      // nobody: why, and the way out where it is on this device
    if (sentLive(j)) line = 'Sent: ' + (j.say || j.state) + (j.state === 'waiting' && !j.stuck ? ' — it waits until that computer can take it.' : '');
    else if (j && j.state === 'done') line = '✓ Counted' + who + ((j.result || {}).words ? ': ' + Number(j.result.words).toLocaleString('en') + ' words' : '') +
      '. The counts stay on that computer, where the glossing is done.';
    else if (j && j.state === 'failed') line = 'It could not be counted' + who + ': ' + (j.reason || j.say || '');
    if (!sentLive(j) && (c.sends || []).length)
      act = '<button class="go" type="button" data-gc-do="send">' + esc(j && j.state === 'done' ? 'Count again on a computer…' : 'Count on a computer…') + '</button>';
    else if (!sentLive(j) && !(j && j.state === 'done')) nobody = !line && (c.nobody || {say: 'No paired computer can count this pair.'});
    return {line: line, act: act, nobody: nobody};
  }
  function html(c) {
    if (c.device && c.sends !== undefined) {
      var sh = sentHtml(c);
      return '<div class="gc-head"><b>How common each meaning is</b> <span class="gc-pair">' + esc(c.pair) + '</span></div>' +
        '<p class="gc-what">' + esc(c.what) + '</p>' + (sh.line ? '<p class="gc-line gc-sent">' + esc(sh.line) + '</p>' : '') +
        (sh.nobody ? '<p class="gc-line gc-sent">' + esc(sh.nobody.say) +
          (sh.nobody.why === 'pair' ? ' <a href="/m/settings/devices/">Settings → Devices</a> pairs one.' : '') + '</p>' : '') +
        '<p class="gc-line gc-dev">This device counts nothing itself: a computer of yours does it.</p>' +
        (sh.act ? '<div class="gc-act">' + sh.act + '</div>' : '');
    }
    var t = c.task, live = t && (t.state === 'running' || t.state === 'waiting');
    var h = '<div class="gc-head"><b>How common each meaning is</b> <span class="gc-pair">' + esc(c.pair) + '</span></div>' +
      '<p class="gc-what">' + esc(c.what) + '</p>';
    var act = '', line = '';
    if (live) {
      line = '<div class="gc-bar" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="' + pct(t) + '">' +
        '<i style="width:' + pct(t) + '%"></i></div><p class="gc-line">' + esc(t.line || 'Counting') +
        (t.total ? ' · ' + pct(t) + ' %' : '') + '</p>';
      if (t.stopping) line += '<p class="gc-line">Stopping: it stops once the sentences being read are in, within a minute.</p>';
      else if (!c.device) act = '<button class="plain" type="button" data-gc-do="stop">Stop</button>';
    } else if (t && (t.state === 'stopped' || t.state === 'failed') && !c.done) {
      line = '<p class="gc-line">' + esc(t.state === 'failed' ? 'It failed: ' + (t.error || t.line || '') : t.line || 'Stopped') + '</p>';
      if (!c.device && c.can) act = '<button class="go" type="button" data-gc-do="go-on">Go on</button>';
    } else if (c.done) {
      line = '<p class="gc-line gc-done">✓ Counted on ' + esc(c.done.when || 'this computer') +
        (c.done.earned ? ' · ' + Number(c.done.earned).toLocaleString('en') + ' words with a usual meaning' : '') + '</p>';
      if (!c.device && c.can) act = '<button class="plain" type="button" data-gc-do="start">Count again</button>';
    } else if (!c.can && c.why && !c.device) {
      line = '<p class="gc-line gc-no">' + esc(c.why) + '</p>';
    } else if (c.device) {
      line = '<p class="gc-line gc-no">Not counted yet.</p>';
    } else {
      line = '<p class="gc-line">' + esc(c.about) + ' It runs only when you press Count; until then Parseh glosses ' +
        'without the counts.</p>';
      act = '<button class="go" type="button" data-gc-do="start">Count</button>';
    }
    // ON A PAIRED COMPUTER (a0.8.8): the count sent from here, in its own line; and where the next one runs, chosen
    if (c.away && !live) {
      line += '<p class="gc-line gc-sent">' + esc(sentHtml({sent: c.away, sends: []}).line) + '</p>';
      if (sentLive(c.away)) act = '';
    }
    if (c.away !== undefined && !c.device && !live && !sentLive(c.away)) {
      line += '<div class="gc-where"></div><p class="gc-line gc-dev" data-gc-stay hidden>The counts stay on the computer that makes them: its own glossing reads them.</p>';
      if (!act) act = '<button class="go" type="button" data-gc-do="start" data-gc-else hidden>Count</button>';
    }
    if (c.device) line += '<p class="gc-line gc-dev">The count runs on the computer Parseh runs on: this device only shows it.</p>';
    return h + line + (act ? '<div class="gc-act">' + act + '</div>' : '');
  }
  function show(el, c) {
    el.innerHTML = html(c);
    el.setAttribute('data-gc-state', c.task ? c.task.state : (c.done ? 'done' : c.can ? 'ready' : 'refused'));
    var t = c.task, key = c.code + '-' + c.gloss, host = el.querySelector('.gc-where');
    if (host && window.Parseh && Parseh.where) {
      el.gcWhere = Parseh.where(host, {kind: 'gloss-count', args: {code: c.code, gloss: c.gloss},
        saidHere: !!el.querySelector('.gc-no'),            // why this computer cannot stands in the row already: once
        onchange: function (w) {
        var b = el.querySelector('[data-gc-else]');       // this computer cannot, the one chosen can
        if (b) b.hidden = !w.place() || w.place() === 'here';
        var a = w.answer(), stay = el.querySelector('[data-gc-stay]');
        if (stay) stay.hidden = !(a && (a.computers || []).some(function (p) { return p.can; }));
      }});
    } else el.gcWhere = null;
    going[key] = (t && (t.state === 'running' || t.state === 'waiting')) || sentLive(c.sent) || sentLive(c.away);
    if (going[key] && !polling[key]) {
      polling[key] = setTimeout(function () { polling[key] = 0; ask(c.code, c.gloss); }, 2000);
    }
  }
  function rowsFor(code, gloss) {
    return Array.prototype.slice.call(root.querySelectorAll('[data-gc="' + code + '-' + gloss + '"]'));
  }
  function ask(code, gloss, body) {
    return post(body ? 'count' : 'countstate', Object.assign({code: code, gloss: gloss}, body || {})).then(function (r) {
      var els = rowsFor(code, gloss);
      if (!r.ok && !r.count) {
        if (lost()) return;
        els.forEach(function (el) { var p = el.querySelector('.gc-err') || el.appendChild(document.createElement('p'));
          p.className = 'gc-line gc-err'; p.textContent = r.error || 'It did not answer.'; });
        return;
      }
      seen[code + '-' + gloss] = r.count;
      els.forEach(function (el) { show(el, r.count); });
    }, function (e) { if (!lost()) throw e; });
    // one answer that does not come is asked for again (as lib/words.js follows a download), while its row is here
    function lost() {
      if (body || !going[code + '-' + gloss] || !rowsFor(code, gloss).length) return false;
      setTimeout(function () { ask(code, gloss); }, 4000);
      return true;
    }
  }
  function place() {
    Array.prototype.forEach.call(root.querySelectorAll('section.lang[data-lang-card]'), function (sec) {
      var code = sec.getAttribute('data-lang-card'), sel = sec.querySelector('select[data-gloss]');
      var gloss = sel ? sel.value : 'en';
      if (code === gloss) return;
      var el = sec.querySelector(':scope > .gc-row');
      if (el && el.getAttribute('data-gc') === code + '-' + gloss) return;
      if (el) el.remove();
      el = document.createElement('div');
      el.className = 'gc-row';
      el.setAttribute('data-gc', code + '-' + gloss);
      sec.appendChild(el);
      var known = seen[code + '-' + gloss];
      if (known) show(el, known); else el.innerHTML = '<p class="gc-line">Reading the count…</p>';
      ask(code, gloss);
    });
  }
  root.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-gc-do]');
    if (!b) return;
    var row = b.closest('.gc-row'), pair = row.getAttribute('data-gc').split('-');
    var code = pair[0], gloss = pair.slice(1).join('-');
    b.disabled = true;
    var at = row.gcWhere && b.getAttribute('data-gc-do') === 'start' ? row.gcWhere.body() : {};
    if ((b.getAttribute('data-gc-do') === 'send' || row.gcWhere && b.getAttribute('data-gc-do') === 'start')) {
      Parseh.lend('/lookup/api/count', {method: 'POST', headers: {'Content-Type': 'application/json'},
                                             body: JSON.stringify(Object.assign({code: code, gloss: gloss, 'do': 'start'}, at))}, {defer: true})
        .then(function (r) { return r.json(); }).then(function (j) {
          if (j && j.ok) going[code + '-' + gloss] = true;
          if (j && !j.ok && !j.jobs && j.error) Parseh.toast(j.error, true);      // refused: said (a question put aside is not)
          ask(code, gloss);
        }, function () { ask(code, gloss); });
      return;
    }
    ask(code, gloss, {'do': b.getAttribute('data-gc-do')});
  });
  var st = document.createElement('style');
  st.textContent = '.rh .gc-row{border-top:1px solid var(--rule);padding:10px 16px 12px;font-size:13.5px}' +
    '.rh .gc-head .gc-pair{color:var(--dim);margin-inline-start:6px}' +
    '.rh .gc-what{margin:4px 0;color:var(--dim)}.rh .gc-line{margin:4px 0}.rh .gc-line a{color:var(--link)}.rh .gc-no,.rh .gc-dev{color:var(--dim)}' +
    '.rh .gc-done{color:var(--ink)}.rh .gc-err{color:var(--danger,#b33)}' +
    '.rh .gc-bar{height:6px;border-radius:3px;background:var(--rule);overflow:hidden;margin:6px 0 2px;max-width:24rem}' +
    '.rh .gc-bar i{display:block;height:100%;background:var(--accent)}.rh .gc-act{margin-top:6px}';
  document.head.appendChild(st);
  new MutationObserver(function () { place(); }).observe(root, {childList: true});
  root.addEventListener('change', function (e) { if (e.target.matches && e.target.matches('select[data-gloss]')) setTimeout(place, 0); });
  place();
})();

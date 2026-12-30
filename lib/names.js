// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — THE LIST OF NAMES of a book or a video (a0.8.7; lib/namespage.py, lib/booknames.py).

   One page for the computer, another device's browser and the app.  It shows each name as the text writes it, how
   a gloss shows it and where it was first met; a name is added, corrected, taken off ("Not a name") and put back.
   A change never rewrites a gloss already made: after it the page says how many glossed passages hold the word and
   offers "Gloss those passages again" as its own action (a job: its time said first, its progress, Stop, and the
   job's own question before it replaces a gloss).  A device glosses nothing itself: there it says where to do it. */
(function () {
  'use strict';
  var C = window.NAMES || {};
  var root = document.getElementById('nm');
  var BOOK = C.surface === 'book';
  var where = BOOK ? {book: C.book} : {video: C.video};
  var thing = BOOK ? 'book' : 'video';
  var list = null, notice = null, here = '', job = null, poll = null, added = false;

  function el(tag, attrs, kids) {
    var e = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') e.textContent = attrs[k];
      else if (k === 'class') e.className = attrs[k];
      else if (k.slice(0, 2) === 'on') e.addEventListener(k.slice(2), attrs[k]);
      else if (attrs[k] !== null && attrs[k] !== undefined && attrs[k] !== false) e.setAttribute(k, attrs[k]);
    });
    (kids === undefined || kids === null ? [] : Array.isArray(kids) ? kids : [kids]).forEach(function (c) { if (c) e.appendChild(typeof c === 'string' ? document.createTextNode(c) : c); });
    return e;
  }
  function word(w, cls) {
    return el('bdi', {class: cls || 'nm-word', 'data-lang': C.code, dir: C.dir || 'auto', lang: C.code, text: w});
  }
  function plural(n, one, many) { return n + ' ' + (n === 1 ? one : many); }
  function q(o) { return Object.keys(o).map(function (k) { return k + '=' + encodeURIComponent(o[k]); }).join('&'); }
  function post(what, body) {
    return fetch('/names/api/' + what, {method: 'POST', headers: {'Content-Type': 'application/json'},
                                        body: JSON.stringify(Object.assign({}, where, body))})
      .then(function (r) { return r.json().then(function (j) { j.status = r.status; return j; }); });
  }
  function unreachable() {
    return {ok: false, error: 'Not saved: this page cannot reach Parseh now. What you typed is kept here; try again.'};
  }
  function load() {
    return fetch('/names/api/list?' + q(where)).then(function (r) { return r.json(); })
      .then(function (j) { if (j.ok) list = j; draw(); }, function () { draw(unreachable()); });
  }

  function placeLink(first) {
    if (!first) return null;
    if (BOOK) {
      return el('a', {class: 'nm-at', href: C.back + '#parseh-chunk-' + first.n,
                      target: C.app ? null : '_blank'},
                ['passage ' + String(first.label || '')]);
    }
    var s = Math.floor(+first.start || 0);
    return el('a', {class: 'nm-at', href: C.back + '#t=' + s, target: C.app ? null : '_blank'},
              ['at ' + Math.floor(s / 60) + ':' + ('0' + (s % 60)).slice(-2)]);
  }
  function metLine(r) {
    if (!r.met) return 'Not met in this ' + thing + "'s text yet.";
    var noun = BOOK ? ['passage', 'passages'] : ['caption', 'captions'];
    return 'Met in ' + plural(r.met, noun[0], noun[1]) + '; ' +
      (r.glossed ? r.glossed + (r.glossed === 1 ? ' of them is glossed.' : ' of them are glossed.')
                 : 'none of them is glossed yet.');
  }

  /* ---- what a change did, said, and glossing those passages again */
  function noticeBox() {
    if (!notice) return null;
    var n = notice, kids = [el('p', {class: 'nm-said'}, n.said)];
    var noun = BOOK ? ['passage', 'passages'] : ['caption', 'captions'];
    if (n.glossed) {
      kids.push(el('p', {class: 'nm-kept'}, ['The glosses already made are kept as they are: ' +
        plural(n.glossed, 'glossed ' + noun[0] + ' holds', 'glossed ' + noun[1] + ' hold') + ' this word. ' +
        'Nothing is rewritten unless you ask.']));
      if (C.app) {
        kids.push(el('p', {class: 'nm-kept'}, ['This device glosses nothing itself. To gloss them again, open the ' +
          thing + ', choose “gloss a stretch” there and send it to a computer of yours.']));
      } else if (!n.est && !job) {
        kids.push(el('div', {class: 'nm-acts'}, [el('button', {type: 'button', class: 'nm-go', id: 'nm-again',
          onclick: function () { estimate(n); }, text: 'Gloss ' + (n.glossed === 1 ? 'that ' + noun[0] : 'those ' + n.glossed + ' ' + noun[1]) + ' again'})]));
      }
      if (n.est) {
        kids.push(el('p', {class: 'nm-est', id: 'nm-est'}, n.est.say || ''));
        if (!job) kids.push(el('div', {class: 'nm-acts'}, [
          el('button', {type: 'button', class: 'nm-go', id: 'nm-start', onclick: function () { start(n); },
                        text: 'Start glossing them again'}),
          el('button', {type: 'button', onclick: function () { n.est = null; draw(); }, text: 'Not now'})]));
      }
    } else if (n.glossed === 0) {
      kids.push(el('p', {class: 'nm-kept'}, 'No glossed ' + noun[0] + ' holds this word: the next glossing reads the list as it is now.'));
    }
    if (n.error) kids.push(el('p', {class: 'nm-bad', role: 'alert'}, n.error));
    if (job) kids.push(jobBox());
    return el('section', {class: 'nm-notice', id: 'nm-notice', 'aria-live': 'polite'}, kids);
  }
  function said(r, what) {
    var w = word(r.name);
    if (what === 'off') return ['«', w, '» is no longer a name for Parseh: from the next glossing it is glossed as an ordinary word.'];
    if (what === 'back') return ['«', w, '» is a name again: from the next glossing it is glossed as a name.'];
    if (what === 'add') return ['«', w, '» is now a name of this ' + thing + ': from the next glossing it is glossed as a name' +
                               (r.shown ? ', shown as “' + r.shown + '”.' : '.')];
    return ['«', w, '» is shown ' + (r.shown ? 'as “' + r.shown + '”' : 'as Parseh spells it') + ' from the next glossing.'];
  }
  function estimate(n) {
    n.error = null;
    post('again', {name: n.name}).then(function (j) {
      if (!j.ok) n.error = j.error; else n.est = j;
      draw();
    }, function () { n.error = unreachable().error; draw(); });
  }
  function start(n) {
    post('again', {name: n.name, start: true}).then(function (j) {
      if (!j.ok) { n.error = j.error; draw(); return; }
      here = j.on || '';
      job = j.job || {state: 'running', line: 'Starting'}; job.id = j.task || job.id;
      draw(); follow();
    }, function () { n.error = unreachable().error; draw(); });
  }
  function jobDoor(what) {
    return BOOK ? C.book + '/reader/__glossjob/' + what : '/youtube/api/glossjob/' + what;
  }
  function jobPost(what, body) {
    return fetch(jobDoor(what), {method: 'POST', headers: {'Content-Type': 'application/json'},
                                 body: JSON.stringify(Object.assign(BOOK ? {} : {video: C.video}, body || {}))})
      .then(function (r) { return r.json(); });
  }
  function follow() {
    clearTimeout(poll);
    jobPost('state').then(function (j) {
      if (j && j.job) job = j.job;
      draw();
      if (job && (job.state === 'running' || job.state === 'waiting')) poll = setTimeout(follow, 700);
      else if (job && job.state === 'done') load();
    }, function () { poll = setTimeout(follow, 2000); });
  }
  function act(doit) {
    jobPost('act', {task: job.id, do: doit}).then(function () {
      if (doit === 'close') { job = null; if (notice) notice.est = null; load(); return; }
      follow();
    });
  }
  function jobBox() {
    var j = job, kids = [];
    var line = j.line || '';
    if (line && here && (j.state === 'running' || j.state === 'waiting')) line += here;      // " on Desk", where there is another computer
    if (j.total) line += ' — ' + (j.done || 0) + ' of ' + j.total;
    if (j.left_say) line += ' · ' + j.left_say;
    kids.push(el('p', {class: 'nm-job-line', id: 'nm-job-line'}, line));
    if (j.state && j.state !== 'running' && j.state !== 'waiting') {
      // what was written so far: a stop keeps what landed, and before "Replace N glosses" nothing has
      var rep = ((j.landed || {}).replaced) || 0;
      kids.push(el('p', {class: 'nm-kept', id: 'nm-job-landed'},
        rep ? plural(rep, 'gloss was', 'glosses were') + ' replaced.' : 'Nothing was replaced' + (j.state === 'done' ? '.' : ' so far.')));
    }
    var acts = [];
    (j.offers || []).forEach(function (o) {
      if (o === 'stop') acts.push(el('button', {type: 'button', id: 'nm-stop', onclick: function () { act('stop'); }, text: 'Stop'}));
      if (o === 'confirm') acts.push(el('button', {type: 'button', class: 'nm-go', id: 'nm-confirm', onclick: function () { act('confirm'); },
                                                   text: 'Replace ' + plural(j.replace || 0, 'gloss', 'glosses')}));
      if (o === 'go-on') acts.push(el('button', {type: 'button', id: 'nm-goon', onclick: function () { act('go-on'); }, text: 'Go on'}));
      if (o === 'close') acts.push(el('button', {type: 'button', id: 'nm-close', onclick: function () { act('close'); },
                                                 text: j.offer === 'confirm' ? 'Keep the old glosses' : 'Close'}));
    });
    if (acts.length) kids.push(el('div', {class: 'nm-acts'}, acts));
    return el('div', {class: 'nm-job', id: 'nm-job'}, kids);
  }

  function change(what, name, shown, rowsBefore) {
    var body = {do: what, name: name};
    if (shown !== undefined) body.shown = shown;
    return post('change', body).then(function (j) {
      if (!j.ok) return j;
      list = j;
      name = j.name || name;      // as the list keeps it (no punctuation around it)
      var rows = (what === 'off' ? j.off : j.names) || [];
      var r = rows.filter(function (x) { return x.name === name; })[0] || {name: name, glossed: 0, shown: shown || ''};
      notice = {name: name, said: said(r, what), glossed: r.glossed || 0};
      added = what === 'add';     // the form is emptied once its name is on the list
      job = null;
      draw();
      return j;
    }, unreachable);
  }

  /* a row's own button: a change that could not be made is said in that row (it was said nowhere) */
  function press(what, name, b) {
    var acts = b.parentNode, old = acts.nextSibling;
    if (old && old.classList && old.classList.contains('nm-pressbad')) old.remove();
    b.disabled = true;
    change(what, name).then(function (j) {
      b.disabled = false;
      if (j && !j.ok) acts.parentNode.insertBefore(el('p', {class: 'nm-bad nm-pressbad', role: 'alert'}, j.error), acts.nextSibling);
    });
  }

  /* ---- the list */
  function row(r) {
    var shownBox = el('div', {class: 'nm-shown'}, [
      el('span', {class: 'nm-lab', text: 'In a gloss: '}),
      r.shown ? el('span', {class: 'nm-sp', text: r.shown}) : el('span', {class: 'nm-none', text: 'its own sound, as Parseh hears it'}),
      r.by_hand ? el('span', {class: 'nm-hand', text: ' (yours)'}) : null]);
    var met = el('p', {class: 'nm-met'}, [metLine(r)].concat(r.first ? [' First met: ', placeLink(r.first)] : []));
    var edit = el('form', {class: 'nm-edit', hidden: true}, [
      el('label', {}, ['How a gloss shows it ', el('input', {type: 'text', class: 'nm-in', value: r.shown || '', dir: 'auto',
                                                       maxlength: '80', 'aria-label': 'How a gloss shows ' + r.name})]),
      el('div', {class: 'nm-acts'}, [
        el('button', {type: 'submit', class: 'nm-go', text: 'Save how it is shown'}),
        el('button', {type: 'button', text: 'Cancel', onclick: function () { edit.hidden = true; acts.hidden = false; }})]),
      el('p', {class: 'nm-bad', role: 'alert'})]);
    edit.addEventListener('submit', function (e) {
      e.preventDefault();
      change('spell', r.name, edit.querySelector('input').value.trim()).then(function (j) {
        if (j && !j.ok) edit.querySelector('.nm-bad').textContent = j.error;
      });
    });
    var acts = el('div', {class: 'nm-acts'}, [
      el('button', {type: 'button', class: 'nm-correct', text: 'Correct how it is shown',
                    onclick: function () { acts.hidden = true; edit.hidden = false; edit.querySelector('input').focus(); }}),
      el('button', {type: 'button', class: 'nm-off', text: 'Not a name',
                    title: 'From the next glossing this word is glossed as an ordinary word',
                    onclick: function (e) { press('off', r.name, e.target); }})]);
    return el('li', {class: 'nm-row', 'data-name': r.name}, [
      el('h3', {class: 'nm-name'}, [word(r.name)]), shownBox, met, acts, edit]);
  }
  function offRow(r) {
    return el('li', {class: 'nm-row nm-offrow', 'data-name': r.name}, [
      el('h3', {class: 'nm-name'}, [word(r.name)]),
      el('p', {class: 'nm-met'}, [metLine(r)]),
      el('div', {class: 'nm-acts'}, [el('button', {type: 'button', class: 'nm-back', text: 'Put it back as a name',
                                                   onclick: function (e) { press('back', r.name, e.target); }})])]);
  }
  function addForm() {
    var name = el('input', {type: 'text', id: 'nm-add-name', class: 'nm-in nm-in-word', 'data-lang': C.code, dir: C.dir || 'auto',
                            maxlength: '80', required: true, autocomplete: 'off'});
    var shown = el('input', {type: 'text', id: 'nm-add-shown', class: 'nm-in', dir: 'auto', maxlength: '80', autocomplete: 'off'});
    var bad = el('p', {class: 'nm-bad', role: 'alert'});
    var f = el('form', {class: 'nm-add', id: 'nm-add'}, [
      el('h2', {text: 'Add a name'}),
      el('label', {for: 'nm-add-name'}, 'The name as the text writes it'), name,
      el('label', {for: 'nm-add-shown'}, 'How a gloss shows it (leave empty for its own sound)'), shown,
      el('div', {class: 'nm-acts'}, [el('button', {type: 'submit', class: 'nm-go', text: 'Add this name'})]), bad]);
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var n = name.value.trim();
      if (!n) { bad.textContent = 'Type the name as the text writes it.'; return; }
      change('add', n, shown.value.trim()).then(function (j) { if (j && !j.ok) bad.textContent = j.error; });
    });
    return f;
  }

  /* BACK IS BACK (a0.8.7).  On a computer this page opens in a tab of its own beside the book, which stays at its
     place, its sound going on: so Back closes this tab and shows that one, where it is still on the book.  Opened
     any other way, or where the browser keeps the tab, the link is followed as it stands. */
  function goBack(e) {
    var o = null;
    try { if (window.opener && !window.opener.closed && window.opener.location.pathname === new URL(C.back, location.href).pathname) o = window.opener; }
    catch (x) { /* it went to another site */ }
    if (!o || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
    e.preventDefault();
    var href = e.currentTarget.href;
    o.focus();
    window.close();
    setTimeout(function () { if (!window.closed) location.href = href; }, 300);
  }

  function draw(err) {
    var keepAdd = root.querySelector('#nm-add-name'), keepShown = root.querySelector('#nm-add-shown');
    var typed = keepAdd && !added ? [keepAdd.value, keepShown.value] : null;
    added = false;
    root.textContent = '';
    root.appendChild(el('a', {class: 'nm-backlink', href: C.back, onclick: goBack}, '← Back to the ' + thing));
    root.appendChild(el('h1', {}, ['Names in ', word(C.title, 'nm-title')]));
    root.appendChild(el('p', {class: 'nm-intro'}, 'Parseh keeps here the names it meets while glossing this ' + thing +
      ', and glosses each of them as a name across the whole ' + thing + ', shown as this list says. ' +
      'A change here changes the next glossing; a gloss already made is never rewritten unless you ask.'));
    if (err) root.appendChild(el('p', {class: 'nm-bad', role: 'alert'}, err.error));
    var nb = noticeBox();
    if (nb) root.appendChild(nb);
    if (list) {
      if (!list.names.length) {
        root.appendChild(el('p', {class: 'nm-empty', id: 'nm-empty'},
          'No names yet. Parseh keeps here the names it meets while glossing this ' + thing +
          '; you can also add one yourself, before glossing or after.'));
      } else {
        root.appendChild(el('h2', {}, plural(list.names.length, 'name', 'names')));
        root.appendChild(el('ul', {class: 'nm-list', id: 'nm-list'}, list.names.map(row)));
      }
    }
    root.appendChild(addForm());
    if (list && list.off.length) {
      root.appendChild(el('h2', {}, 'Taken off: glossed as ordinary words'));
      root.appendChild(el('ul', {class: 'nm-list', id: 'nm-offlist'}, list.off.map(offRow)));
    }
    if (typed) { root.querySelector('#nm-add-name').value = typed[0]; root.querySelector('#nm-add-shown').value = typed[1]; }
  }

  draw();
  load();
  Parseh.follow('names&' + q(where), load, function () { return Parseh.typing(root) || root.querySelector('.nm-edit:not([hidden])') || job; });
  // a job already running here (glossing again started before a reload) is followed
  if (!C.app) jobPost('state').then(function (j) {
    if (j && j.job && (j.job.state === 'running' || j.job.state === 'waiting' || j.job.offer === 'confirm')
        && j.job.mode === 'regloss') { job = j.job; notice = notice || {said: ['Glossing again.'], glossed: null}; draw(); follow(); }
  }, function () {});
})();

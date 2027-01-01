// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — WHAT PARSEH CHOSE HERE: the vocabulary tools' second answer (a0.8.7, workstream I, B).

   The dictionary panel of books and videos, the sources column of their chunk editors and the Vocabulary list show,
   under the bare look-up and after it, what Parseh itself chose for each word of a chunk IN ITS SENTENCE
   (lib/glosspage.py, glossing.choose_at): the unit first, the sense chosen with a line saying what chose it, the
   definition in the language with its rendering, the other candidates, and the ready vocabulary line to take with one
   click.  It is drawn only where the chooser has something to say; where it has nothing, the tool is as it was.

   ParsehChoice.ask(url, body) -> a promise of the choices ([] on any failure, never a rejection), kept per question
       so a cloud opened again draws at once.  On a device a paired computer reads the sentence; where none
       could, [] with `why` (its reason in words), and the page shows the bare look-up.
   ParsehChoice.can(url, body) -> a promise: may the page offer a button that asks?
   ParsehChoice.wait(box, url, body, o) -> on a device, the kept place that says the computer is being asked.
   ParsehChoice.block(choices, o) -> an element, or null where there is nothing to draw:
       o.head      the heading's text, and o.headClass its class (the page's own: 'dhead' in the reader's cloud)
       o.lang, o.dir   the language of the words, for their face and direction
       o.put       {voc: text => …, en: text => …}: the editor's two boxes ("→ vocabulary", "meaning →"), or null
       o.copy      a button that copies the vocabulary line, where there is no box to put it in
       o.kind      'book' (the line is the macros) | 'video' (the line is plain text)
   ParsehChoice.readHere(rows, ask, after) -> how each word of a panel is read in its sentence, put beside it. */
(function () {
  'use strict';
  if (window.ParsehChoice) return;

  var CSS = '.pchoice .pch{padding:5px 0 4px;border-top:1px solid rgba(128,128,128,.28)}' +
    '.pchoice .pch:first-of-type{border-top:none}' +
    '.pchoice .pch-unit{font-size:1.02em}' +
    '.pchoice .pch-unit b{font-weight:600}' +
    '.pchoice .pch-snd{color:var(--dim);font-style:italic;margin-left:.35em}' +
    '.pchoice .pch-kind{color:var(--dim);font-size:.86em;margin-left:.35em}' +
    '.pchoice .pch-eq{font-weight:600;margin-top:1px}' +
    '.pchoice .pch-end{font-weight:400;color:var(--dim)}' +
    '.pchoice .pch-how,.pchoice .pch-alts,.pchoice .pch-where{font-size:.86em;color:var(--dim);margin-top:1px}' +
    '.pchoice .pch-def{font-size:.9em;margin-top:2px}' +
    '.pchoice .pch-def i{color:var(--dim)}' +
    '.pchoice .pch-voc{display:flex;flex-wrap:wrap;gap:4px 6px;align-items:baseline;margin-top:3px}' +
    '.pchoice .pch-voc code{font-size:.84em;white-space:pre-wrap;word-break:break-word}' +
    '.pchoice .pch-voc button{font:inherit;font-size:.8em;padding:1px 7px;border-radius:9px;cursor:pointer;' +
      'border:1px solid rgba(128,128,128,.45);background:transparent;color:inherit}' +
    '.pchoice .pch-voc button:hover{border-color:currentColor}' +
    '.pchoice .pch-wait{font-size:.9em;color:var(--dim);font-style:italic;margin:4px 0}' +
    '.pchoice{box-sizing:border-box}' +
    '.pchoice .pch-more{font:inherit;font-size:.86em;margin:4px 0 12px;padding:4px 14px;border-radius:9px;cursor:pointer;' +
      'border:1px solid rgba(128,128,128,.45);background:transparent;color:inherit}' +
    // a finger's size on a device (over the sheet's own rule for its buttons)
    'html:is([data-app],[data-mode=mobile]) .pchoice button{min-height:48px!important;min-width:48px;padding:6px 14px}';

  function style() {
    if (document.getElementById('pchoice-css')) return;
    var s = document.createElement('style');
    s.id = 'pchoice-css';
    s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }

  var KEPT = new Map(), KEEP = 300;
  function ask(url, body) {
    var key = url + '\n' + (body.video || '') + '\n' + (body.text || '') + '\n' + (body.sentence || '') + '\n' + (body.at || '');
    if (KEPT.has(key)) return KEPT.get(key);
    var p = fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'same-origin',
                        body: JSON.stringify(body)})
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) {
        var cs = (j && j.ok && Array.isArray(j.choices)) ? j.choices : [];
        // a device whose computer could not be asked: why, in words, on the empty list, and asked again next time
        if (j && j.why) { cs.why = j.why; KEPT.delete(key); }
        return cs;
      })
      .catch(function () { KEPT.delete(key); return []; });
    KEPT.set(key, p);
    while (KEPT.size > KEEP) KEPT.delete(KEPT.keys().next().value);
    return p;
  }

  // may a page offer a button for it?  In the app mode only where a paired computer said it can; elsewhere always
  var MAY = {};                      // what the door last said, so a cloud knows it as it is drawn
  function mayKey(url, body) { return url + '\n' + JSON.stringify(body || {}); }
  function can(url, body) {
    if (!document.documentElement.hasAttribute('data-app')) return Promise.resolve(true);
    return asks(url, body).then(function (y) { MAY[mayKey(url, body)] = y; return y; });
  }
  function asks(url, body) {
    return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, credentials: 'same-origin',
                       body: JSON.stringify(Object.assign({can: true}, body))})
      .then(function (r) { return r.json(); }).then(function (j) { return !!(j && j.can); }, function () { return false; });
  }

  /* A DEVICE WAITS FOR ITS COMPUTER (some seconds for a sentence it has not read yet), so the panel says it is asking, in
     a place kept for the answer at its top, and nothing under it moves when the answer lands: the entries that fit the
     place are drawn, the others behind "show the other …"; what still differs in height is taken up by the place itself
     or, in a sheet that scrolls, by its scroll.  Only where a computer said it can (MAY; `can` asks it as the page
     opens): on a computer, or with nobody to ask, null, and the page draws the block as it lands.
       wait(box, url, body, {head, headTag, headClass, cls, room, lay}) -> {done(block or null, why)} | null
     `room` the place's height; `lay` called when it has changed (a cloud placed again). */
  function wait(box, url, body, o) {
    if (!document.documentElement.hasAttribute('data-app')) return null;
    can(url, body);                               // for the next one: a computer may have come or gone
    if (!MAY[mayKey(url, body)]) return null;
    style();
    o = o || {};
    var room = o.room || 272, s = el('div', 'pchoice pch-slot' + (o.cls ? ' ' + o.cls : ''));
    s.style.minHeight = room + 'px';
    s.appendChild(el(o.headTag || 'div', o.headClass || 'pch-head', o.head));
    var line = el('p', 'pch-wait', 'Asking your computer\u2026');
    line.setAttribute('role', 'status');
    s.appendChild(line);
    box.insertBefore(s, box.firstChild);
    return {done: function (b, why) {
      if (!s.isConnected) return;
      var next = s.nextElementSibling, was = next && next.getBoundingClientRect().top, at = s;
      if (b) { s.parentNode.replaceChild(b, s); at = b; fold(b, room); }
      else line.textContent = why || 'It chose nothing here: the dictionary is the answer.';
      at.style.minHeight = '';
      if (next) {
        var d = next.getBoundingClientRect().top - was, sc = at.parentElement;
        if (d < 0) {
          // a sheet as tall as what is in it was shorter as this was measured, and grows back with the place: once more
          for (var i = 0; i < 3 && Math.abs(d) > 0.5; i++) {
            at.style.minHeight = (at.getBoundingClientRect().height - d) + 'px';
            d = next.getBoundingClientRect().top - was;
          }
        }
        else if (d > 0) {
          while (sc && !(sc.scrollHeight > sc.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(sc).overflowY))) sc = sc.parentElement;
          if (sc && sc !== document.body && sc !== document.documentElement) sc.scrollTop += d;
        }
      }
      if (o.lay) o.lay();
    }};
  }
  function fold(b, room) {
    var all = Array.prototype.slice.call(b.querySelectorAll('.pch')), n = all.length;
    if (n < 2 || b.getBoundingClientRect().height <= room) return;
    var more = el('button', 'pch-more', '');
    more.type = 'button';
    b.appendChild(more);
    do {
      n--;
      all[n].hidden = true;
      more.textContent = all.length - n === 1 ? 'show the other one' : 'show the other ' + (all.length - n);
    } while (n > 1 && b.getBoundingClientRect().height > room);
    more.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      all.forEach(function (x) { x.hidden = false; });
      b.style.minHeight = '';
      more.remove();
    });
  }

  function copyText(text, b) {
    var done = function () {
      var was = b.textContent;
      b.textContent = 'copied';
      setTimeout(function () { b.textContent = was; }, 1200);
    };
    if (navigator.clipboard && navigator.clipboard.writeText)
      return navigator.clipboard.writeText(text).then(done, function () { byHand(text); done(); });
    byHand(text);
    done();
  }
  function byHand(text) {
    var t = document.createElement('textarea');
    t.value = text; t.style.position = 'fixed'; t.style.opacity = '0';
    document.body.appendChild(t); t.select();
    try { document.execCommand('copy'); } catch (e) { /* the line stays on screen to copy by hand */ }
    t.remove();
  }

  function one(c, o) {
    var d = el('div', 'pch');
    var u = el('div', 'pch-unit');
    var w = el('b', null, c.written);
    if (o.lang) w.setAttribute('lang', o.lang);
    if (o.dir) w.setAttribute('dir', o.dir);
    u.appendChild(w);
    if (c.sound) u.appendChild(el('span', 'pch-snd', c.sound));
    var bare = (c.written || '').replace(/[\u064B-\u065F\u0670\u200C\u200D]/g, '');
    if (c.lemma && c.lemma !== c.written && c.lemma !== bare) {
      u.appendChild(document.createTextNode(' \u2192 '));
      var l = el('span', null, c.lemma);
      if (o.lang) l.setAttribute('lang', o.lang);
      u.appendChild(l);
    }
    // a unit of words side by side (خفه شد) is "one unit of 2 words"; one whose pieces lie apart, "in 2 pieces"
    if (c.unit && c.unit.several) {
      var n = c.unit.pieces || c.written.split(' \u2026 ').length;
      u.appendChild(el('span', 'pch-kind', c.written.indexOf('\u2026') >= 0 ? 'one unit in ' + n + ' pieces' : 'one unit of ' + n + ' words'));
    }
    d.appendChild(u);
    // a unit over two chunks: where its other pieces are, and which chunk carries its meaning
    var before = c.before || [], after = c.after || [];
    if (before.length || after.length) {
      var wh = el('div', 'pch-where');
      var said = function (xs) {
        var sp = el('span', null, '\u00ab' + xs.join(' \u2026 ') + '\u00bb');
        if (o.lang) sp.setAttribute('lang', o.lang);
        return sp;
      };
      if (before.length) {
        wh.appendChild(document.createTextNode('begins with '));
        wh.appendChild(said(before));
        wh.appendChild(document.createTextNode(' in a chunk before: its meaning and its vocabulary line go there, and this piece is glossed in its own form'));
      } else {
        wh.appendChild(document.createTextNode('goes on with '));
        wh.appendChild(said(after));
        wh.appendChild(document.createTextNode(' in a chunk after: its meaning and its vocabulary line go here'));
      }
      d.appendChild(wh);
    }
    if (c.equivalent) {
      var q = el('div', 'pch-eq', c.equivalent);
      // its endings after a dot, not in parentheses: an ending's own name may hold some ("of (ezafe)")
      if ((c.endings || []).length) q.appendChild(el('span', 'pch-end', ' \u00b7 ' + c.endings.join(', ')));
      d.appendChild(q);
    }
    // c.on: asked of a paired computer, and which one answered (a0.8.8); in this one line, since the place it lands in is
    // kept at the height the answer had before (wait, below)
    if (c.how || c.on) d.appendChild(el('div', 'pch-how', (c.how ? 'chosen by: ' + c.how : 'read') + (c.on ? ', on ' + c.on : '')));
    var def = c.definition && c.definition !== c.equivalent ? c.definition : '';
    if (def || c.explanation) {
      var f = el('div', 'pch-def');
      if (def) {
        var dd = el('span', null, def);
        if (o.lang && c.source && c.source !== 'bilingual') dd.setAttribute('lang', o.lang);
        f.appendChild(dd);
      }
      if (c.explanation) {
        if (def) f.appendChild(document.createTextNode(' \u2014 '));
        f.appendChild(el('i', null, c.explanation));
      }
      d.appendChild(f);
    }
    if ((c.alts || []).length) d.appendChild(el('div', 'pch-alts', 'also: ' + c.alts.join(', ')));
    // the line to take where there is one; the meaning alone, to put in its box, where only that was settled
    var here = c.equivalent_here !== false;
    if ((c.voc && (o.put || o.copy)) || (o.put && o.put.en && c.equivalent && here)) {
      var v = el('div', 'pch-voc');
      // shown as a reader reads it where it is only shown and copied; as the box takes it in an editor
      // the line reads left to right whatever its word's letters (dir=auto took a Persian word's direction and put the
      // word last): its word first, then its sound, then the meaning in the gloss language
      if (c.voc) v.appendChild(el('code', null, o.put ? c.voc : (c.voc_shown || c.voc))).setAttribute('dir', 'ltr');
      if (o.put && o.put.voc && c.voc) {
        var b = el('button', null, '\u2192 vocabulary');
        b.type = 'button';
        b.title = 'add the line Parseh chose for this word to the vocabulary box:\n' + c.voc;
        b.onclick = function (e) { e.preventDefault(); o.put.voc(c.voc); };
        v.appendChild(b);
      }
      if (o.put && o.put.en && c.equivalent && here) {
        var m = el('button', null, 'meaning \u2192');
        m.type = 'button';
        m.title = 'put the meaning Parseh chose, ' + c.equivalent + ', in the meaning box';
        m.onclick = function (e) { e.preventDefault(); o.put.en(c.equivalent); };
        v.appendChild(m);
      }
      if (!o.put && o.copy && c.voc) {
        var k = el('button', null, 'copy the vocabulary line');
        k.type = 'button';
        k.title = 'copy the line Parseh chose for this word, ready for a vocabulary box:\n' + c.voc;
        k.onclick = function (e) { e.preventDefault(); e.stopPropagation(); copyText(c.voc, k); };
        v.appendChild(k);
      }
      d.appendChild(v);
    }
    return d;
  }

  function block(choices, o) {
    o = o || {};
    if (!choices || !choices.length) return null;
    style();
    var box = el('div', 'pchoice' + (o.cls ? ' ' + o.cls : ''));
    if (o.head) box.appendChild(el(o.headTag || 'div', o.headClass || 'pch-head', o.head));
    for (var i = 0; i < choices.length; i++) box.appendChild(one(choices[i], o));
    return box;
  }

  /* ---- HOW THE WORD IS READ HERE (a0.8.11, lib/readhere.py): beside the word at the head of its row, the sound the
     sentence gives this form (مرد: mard, or mord), asked once the panel is drawn and put in the same line, so nothing waits
     for it.  One that is only the most likely says so, with the other sounds the spelling has.
     `rows`: [{el: the head, word: as the text writes it | pieces: [[at, length]...], sound: one its row says already}];
     `ask`(the words) -> a promise of {read: [...]}. ---- */
  var HERE_CSS = '.dhere{font:400 max(12.5px,.72em)/1.5 system-ui,sans-serif;color:var(--dim,#666);direction:ltr;unicode-bidi:isolate;display:inline-block}' +
    '.dhere i{unicode-bidi:isolate;color:var(--ink,#222)}' +
    '.dhere .dhl{margin-inline-start:6px}' +
    '.dhere .dhl i{color:inherit}', hereStyled = false;
  function readHereEl(x) {
    if (!hereStyled) { hereStyled = true; var st = el('style', '', HERE_CSS); document.head.appendChild(st); }
    var s = el('span', 'dhere');
    s.setAttribute('data-read-here', '');
    s.appendChild(el('i', '', x.sound));
    if (!x.likely) return s;
    s.appendChild(document.createTextNode(' '));
    var also = el('span', 'dhl', x.guess ? 'a guess, by its letters' : 'most likely');
    (x.alts || []).forEach(function (a, k) {
      also.appendChild(document.createTextNode(k ? ', ' : '; or '));
      also.appendChild(el('i', '', a));
    });
    if (x.more) also.appendChild(document.createTextNode(', \u2026'));
    s.appendChild(also);
    return s;
  }
  function readHere(rows, ask, after) {
    rows = rows.filter(function (r) { return r.el && (r.word || (r.pieces && r.pieces.length > 1)); });
    if (!rows.length) return;
    ask(rows.map(function (r) { return r.pieces || r.word; })).then(function (j) {
      var any = false;
      ((j && j.read) || []).forEach(function (x, k) {
        var r = rows[k];
        if (!x || !x.sound || !r || !r.el.isConnected || r.sound === x.sound) return;
        r.el.appendChild(document.createTextNode(' '));
        r.el.appendChild(readHereEl(x));
        any = true;
      });
      if (any && after) after();
    }).catch(function () {});                          // no answer: the panel is whole without it
  }

  window.ParsehChoice = {ask: ask, can: can, wait: wait, block: block, style: style, readHere: readHere, readHereEl: readHereEl};
})();

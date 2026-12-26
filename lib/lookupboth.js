/* SPDX-License-Identifier: GPL-3.0-or-later
   BOTH LOOKUPS AT HAND, WHEREVER A LOOKUP ANSWERS (a0.8.7, the owner's order of 12-26; lib/lookupboth.py).

   One drawing for every place that shows a lookup's answer: a book's word panel and a video's (computer and app),
   the app's sheet, the Dictionary door's search, the Words door after an answer.  Under the answer:
   - where the person chose "both" and the server sent the other lookup's answer (`also`), what differs, under the
     other lookup's name; where the two agree, nothing more;
   - otherwise a small control, "What the other lookup finds", that asks the server for the other answer for this
     same text, there and then (nothing is stored), and says "finds the same" where they agree.
   A language with no new lookup to compare (`lookups.has` false) gets nothing.

     ParsehLookupBoth.add(box, answer, {ask: function (extra) -> Promise<answer>, line: function (row) -> Element|html,
                                        entry: function (entry, group) -> Element|html})

   `ask` asks the same question again with `extra` ({lookup: "other"}) merged in; `line` draws one word's row as the
   page draws its own (the panels), `entry` one of the door's entries; without them a plain drawing of its own.
   Everything is drawn with textContent: an answer is never markup. */
(function () {
  'use strict';
  if (window.ParsehLookupBoth) return;
  // WHAT "THE SAME" MEANS, as lib/lookupboth.py has it: the same entries found, in the same order; how a lookup
  // reached one (a form, a lemma, its tags) is never a different answer
  function wordKey(w) {
    return JSON.stringify([(w.hits || []).map(function (h) { return h.entry != null ? h.entry : h.headword; }),
                           (w.compounds || []).map(function (c) { return (c.hit || {}).entry; })]);
  }
  function groupKey(g) { return JSON.stringify((g.entries || []).map(function (e) { return e.id; })); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function put(box, got) {
    if (got == null) return;
    if (typeof got === 'string') { var t = document.createElement('div'); t.innerHTML = got; while (t.firstChild) box.appendChild(t.firstChild); }
    else box.appendChild(got);
  }
  function cap(s) { return s.charAt(0).toUpperCase() + s.slice(1); }

  var CSS = '.lkb{margin:8px 0 2px;padding-top:6px;border-top:1px dashed currentColor;font-size:.92em}' +
    '.lkb-ask{font:inherit;font-size:.92em;color:inherit;background:transparent;border:1px solid currentColor;' +
    'border-radius:4px;padding:2px 8px;cursor:pointer;min-height:28px}' +
    '.lkb-ask[disabled]{cursor:default}' +
    '.lkb-head{font-weight:600;margin:4px 0}' +
    '.lkb-same{margin:4px 0}' +
    '.lkb-row{margin:4px 0}.lkb-hw{font-weight:600}.lkb-dim{font-style:italic}';
  function style() {
    if (document.getElementById('lkb-css')) return;
    var s = el('style'); s.id = 'lkb-css'; s.textContent = CSS;
    (document.head || document.documentElement).appendChild(s);
  }

  // ---- what differs, in the shape each place has
  function rowsThatDiffer(mine, theirs) {
    var by = {};
    (mine || []).forEach(function (w, k) { by[(w.i != null ? w.i : k) + '\u0000' + w.word] = w; });
    return (theirs || []).filter(function (w, k) { var m = by[(w.i != null ? w.i : k) + '\u0000' + w.word]; return !m || wordKey(m) !== wordKey(w); });
  }
  function groupsThatDiffer(mine, theirs) {
    var by = {};
    (mine || []).forEach(function (g) { by[g.source] = g; });
    return (theirs || []).filter(function (g) { var m = by[g.source]; return !m || groupKey(m) !== groupKey(g); });
  }

  function plainRow(w) {                     // a word's row where the page gives no drawing of its own
    var r = el('div', 'lkb-row');
    var hw = el('div', 'lkb-hw', w.word || ''); hw.setAttribute('dir', 'auto'); r.appendChild(hw);
    if (!(w.hits || []).length) r.appendChild(el('div', 'lkb-dim', 'not found'));
    (w.hits || []).forEach(function (h) {
      var d = el('div', '', (h.spelled || h.headword || w.word || '') + (h.pos ? ' (' + h.pos + ')' : '') +
                 ((h.meanings || h.senses || []).length ? ': ' + (h.meanings || h.senses).slice(0, 2).join('; ') : ''));
      d.setAttribute('dir', 'auto');
      r.appendChild(d);
    });
    return r;
  }
  function plainEntry(e, g) {                // one of the door's entries
    var r = el('div', 'lkb-row');
    var d = el('div', '', ''); d.setAttribute('dir', 'auto');
    d.appendChild(el('span', 'lkb-hw', e.headword || ''));
    d.appendChild(document.createTextNode([e.pos, g.name].filter(Boolean).map(function (x) { return ' · ' + x; }).join('') +
                                          (e.first ? ': ' + e.first : '')));
    r.appendChild(d);
    if (e.via && e.of) r.appendChild(el('div', 'lkb-dim', (e.via === 'redirect' ? 'leads to ' : 'a form of ') + e.of));
    return r;
  }

  // the other lookup's answer, as far as it differs from `j`; false where nothing does
  function drawOther(into, j, also, o) {
    var name = also.name || 'the other lookup';
    if (also.same) { into.appendChild(el('p', 'lkb-same', cap(name) + ' finds the same.')); return; }
    var head = el('p', 'lkb-head', cap(name) + ' finds:');
    into.appendChild(head);
    var n = 0;
    if (also.words) {
      rowsThatDiffer(j.words, also.words).forEach(function (w) {
        n++;
        put(into, o.line ? o.line(w) : plainRow(w));
      });
    }
    if (also.groups) {
      groupsThatDiffer(j.groups, also.groups).forEach(function (g) {
        if (!g.entries.length) { n++; into.appendChild(el('div', 'lkb-dim', 'nothing in ' + g.name)); return; }
        g.entries.forEach(function (e) { n++; put(into, o.entry ? o.entry(e, g) : plainEntry(e, g)); });
      });
      if (!also.groups.some(function (g) { return g.entries.length; })) { n++; into.appendChild(el('div', 'lkb-dim', 'no entry')); }
    }
    if (!n) { head.textContent = cap(name) + ' finds the same.'; head.className = 'lkb-same'; }
  }

  function add(box, j, o) {
    o = o || {};
    if (!box || !j || !j.lookups || !j.lookups.has) return null;
    style();
    var L = j.lookups;
    var wrap = el('div', 'lkb');
    wrap.setAttribute('data-lookup-both', L.used);
    if (j.also) {
      if (j.also.same) return null;                    // "both", and they agree: one answer, nothing more
      wrap.setAttribute('data-lookup-also', j.also.lookup);
      drawOther(wrap, j, j.also, o);
      box.appendChild(wrap);
      return wrap;
    }
    if (!o.ask) return null;
    var b = el('button', 'lkb-ask', 'What the other lookup finds');
    b.type = 'button';
    b.title = 'what ' + L.other_name + ' finds for the same words; this answer is ' + L.used_name + '\u2019s';
    b.setAttribute('data-lookup-ask', L.other);
    b.addEventListener('click', function (ev) {
      ev.stopPropagation();
      b.disabled = true; b.textContent = 'Looking\u2026';
      Promise.resolve(o.ask({lookup: 'other'})).then(function (k) {
        if (!k || k.ok === false || !k.also) throw new Error('none');
        wrap.textContent = '';
        wrap.setAttribute('data-lookup-also', k.also.lookup);
        drawOther(wrap, j, k.also, o);
        if (o.after) o.after(wrap);
      }).catch(function () {
        b.disabled = false; b.textContent = 'What the other lookup finds';
        wrap.appendChild(el('p', 'lkb-dim', 'The other lookup could not be asked.'));
      });
    });
    wrap.appendChild(b);
    box.appendChild(wrap);
    return wrap;
  }

  window.ParsehLookupBoth = {add: add};
})();

// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — THE STUDIO EDITOR ON A DEVICE (a0.7.1, 3D; docs/app-ui.md "The editor (3D)", its eight decisions).

   Loaded by templates/edit.html in the app mode only (the server writes the tag then; with the mode off nothing asks
   for this file, and the computer's editor is a0.7.0's).  It is not a second editor: static/editor.js runs as on a
   computer and hands its own functions out as window.ParsehEditor; this file dresses the page for a finger, on the
   kit (lib/devkit.js) and on 3C's pieces (the big sheet, the recorder, the pictogram picker, the exercise form):

     * the bar: ←, the title (Title and languages), Save; the switch Preview | Text, the layout, ＋ and ⋯;
     * THE LAYOUT IS THE PERSON'S (decision 2): One at a time, Side by side, Stacked, on every form, remembered on the
       device for each form; one at a time by default, side by side on a tablet sideways; side by side keeps the
       scroll together (the computer's own alignment, editor.js alignPanes);
     * the insert row above the keyboard (decision 1): ↺ [tl] ● [^] ZWNJ (« » outside Persian) and ⋯ More, each with
       a small word under its glyph (the review's F3: Undo · Translit · Colour · Note · ZWNJ or Quotes · More);
     * ＋ Add at the cursor: a picture, a recording, an exercise, a link, what the document already has;
     * a tap on a block of the preview marks it and gives a ✎ (decision 5); a tap on a word opens its cloud;
     * the LaTeX drawing and the maths sheets (decisions 3, 4), Title and languages (decision 7);
     * the draft kept on the server as it is typed; back closes at once and keeps it (decision 6);
     * a note in a seam is this same page at its own address; ← goes back to the reader or the player (decision 8). */
(function () {
  'use strict';
  const K = window.Devkit, E = window.ParsehEditor;
  const html = document.documentElement, body = document.body;
  if (!K || !E || !html.getAttribute('data-app') || body.getAttribute('data-page') !== 'edit') return;
  const $ = (s, r) => (r || document).querySelector(s);
  const src = $('#src'), sheetEl = $('#sheet'), scroller = $('.preview-scroll'), split = $('.split');
  const BASE_URL = body.dataset.base || '/studio', DOC = body.dataset.docId;
  const NOTE = /\/notes$/.test(BASE_URL);
  const DOC_URL = BASE_URL + '/doc/' + DOC;
  // the draft's name: the page's own address, so a note beside a book and a studio document never share one
  const KEY = 'editor:' + location.pathname.replace(/\/edit$/, '');
  const q = new URLSearchParams(location.search);
  const click = sel => { const b = $(sel); if (b) b.click(); return !!b; };
  let llmOpen = null;                  // the LLM's sheet while it is open (its part is in the draft)
  body.classList.add('ae');
  src.setAttribute('autocorrect', 'off');
  src.setAttribute('autocapitalize', 'off');
  src.setAttribute('aria-label', 'The text');

  /* ================= the bar: the kit's app bar (the review's lane C, F4; the owner's decision 1) =================
     ← · the title (a tap: Title and languages) · Preview/Text · Save · ⋯.  Layout and ＋ are in ⋯ (the owner moved the
     layout switch there, on every form, 2026-11-27); "Not saved" and the rest of the state under the title. */
  const mk = (tag, id, cls, text, attrs) => {
    const n = document.createElement(tag);
    if (id) n.id = id;
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    Object.keys(attrs || {}).forEach(k => n.setAttribute(k, attrs[k]));
    return n;
  };
  const stateEl = mk('span', 'ae-state', 'ae-state', '', {role: 'status', 'aria-live': 'polite'});
  const bar = K.bar({
    back: {id: 'ae-back', to: NOTE ? (BASE_URL.indexOf('/books/') === 0 ? 'the book' : 'the video') : 'the document',
           run: () => { if (!K.back()) leave(); }},
    title: mk('button', 'ae-title', 'ae-title', '', {type: 'button', title: 'Title and languages'}),
    sub: stateEl,
    actions: [{el: mk('button', 'ae-switch', 'dk-btn', 'Preview', {type: 'button'})},
              {el: mk('button', 'ae-save', 'dk-btn dk-primary', 'Save', {type: 'button'})}],
    more: {el: mk('button', 'ae-more', 'dk-btn', '⋯', {type: 'button', 'aria-label': 'More', title: 'More'})},
    gear: false, place: {before: split}});
  bar.el.classList.add('ae-bar');
  const titleBtn = $('#ae-title'), state = $('#ae-state'), sw = $('#ae-switch');
  titleBtn.textContent = ($('.doc-title') || {}).textContent || DOC;
  $('.preview-head').setAttribute('data-pane-title', '');
  // the review's F5: "Live preview · rendered 00:34:27" were a computer's words: "Preview", and the time only when
  // the preview is stale (static/editor.js, appStatus)
  $('.preview-head > span:first-child').textContent = 'Preview';
  $('.preview-head > span:first-child').classList.add('ae-pv-name');

  /* ================= the panes, and the layout the person chose (decision 2) ================= */
  const LAYOUT_KEY = 'parseh_editor_layout:';
  const chosen = form => { try { return localStorage.getItem(LAYOUT_KEY + form) || ''; } catch (e) { return ''; } };
  const remember = (form, v) => { try { localStorage.setItem(LAYOUT_KEY + form, v); } catch (e) { /* private */ } };
  $('.editor-pane').setAttribute('data-pane', 'a');
  $('.preview-pane').setAttribute('data-pane', 'b');
  const P = K.panes(split, {labels: ['Text', 'Preview'], tabs: false, split: 50, layout: chosen(K.form()) || 'auto',
                            onChange: () => { drawSwitch(); setTimeout(() => { E.align(); }, 30); }});
  const L = K.lines(src, scroller);
  function drawSwitch() {
    const one = P.mode() === 'one';
    sw.hidden = !one;
    sw.textContent = P.shown() === 'b' ? 'Text' : 'Preview';
    sw.setAttribute('aria-label', P.shown() === 'b' ? 'Show the text' : 'Show the preview');
    html.setAttribute('data-ae-layout', P.mode());
  }
  // one at a time: the switch keeps the same words in view on the other side (Devkit.lines, by data-src-line)
  function swap(to) {
    const line = P.shown() === 'a' ? L.fromText() : L.fromPreview();
    P.show(to || (P.shown() === 'b' ? 'a' : 'b'));
    requestAnimationFrame(() => { if (P.shown() === 'a') L.toText(line); else L.toPreview(line); });
  }
  sw.addEventListener('click', () => swap());
  document.addEventListener('devkit:form', e => {
    P.layout(chosen(e.detail.form) || 'auto');
    setTimeout(() => { drawSwitch(); E.align(); }, 60);
  });
  function layoutSheet() {
    const form = K.form();
    const box = document.createElement('div');
    box.className = 'ae-layouts';
    const now = chosen(form) || (form === 'wide' ? 'two' : 'one');
    [['one', 'One at a time', 'The text or its preview, the whole screen; Preview and Text swap them.'],
     ['two', 'Side by side', 'The text beside its preview, the scroll kept together.'],
     ['stacked', 'Stacked', 'The preview above the text, a third of the height; it folds while you type.']].forEach(([v, t, d]) => {
      const b = K.button('', '', t);
      b.setAttribute('data-layout', v);
      b.setAttribute('aria-pressed', String(v === now));
      b.innerHTML = '<span></span><small></small>';
      b.firstChild.textContent = t; b.lastChild.textContent = d;
      b.addEventListener('click', () => { remember(form, v); P.layout(v); drawSwitch(); sh.close('used'); K.say(t + '.'); });
      box.appendChild(b);
    });
    const note = document.createElement('p');
    note.className = 'ae-say';
    note.textContent = 'Kept on this device for this shape of screen; turning it may give another.';
    box.appendChild(note);
    const sh = K.sheet({title: 'Layout', content: box});
    sh.el.classList.add('ae-layoutsheet');
  }
  /* THE DIRECTION OF THE LINES (the review's F1; part one's rule 3.10).  By default each line of the text goes the way
     its first letter goes (static/appedit.css: unicode-bidi: plaintext), so a Persian document's `title:`, its
     `:::exercise` fences and its `- [x]` items read left to right among the Persian lines.  The override stays, for
     the rare text that needs it: every line right to left, or every line left to right (the computer's own switch,
     remembered for this document the same way). */
  function dirSheet() {
    const D = window.ParsehStudioEditorDir;
    const box = document.createElement('div');
    box.className = 'ae-layouts ae-dirs';
    const now = D.chosen() || 'own';
    [['own', 'Each line its own way', 'A line goes the way its first letter goes: Persian lines right to left, the markup and English left to right.'],
     ['rtl', 'Every line right to left', 'The whole text written right to left, whatever a line starts with.'],
     ['ltr', 'Every line left to right', 'The whole text written left to right, whatever a line starts with.']].forEach(([v, t, d]) => {
      const b = K.button('', '', t);
      b.setAttribute('data-dir', v);
      b.setAttribute('aria-pressed', String(v === now));
      b.innerHTML = '<span></span><small></small>';
      b.firstChild.textContent = t; b.lastChild.textContent = d;
      b.addEventListener('click', () => { if (v === 'own') D.own(); else D.set(v === 'rtl'); sh.close('used'); K.say(t + '.'); });
      box.appendChild(b);
    });
    const note = document.createElement('p');
    note.className = 'ae-say';
    note.textContent = 'Only the text you write turns; the preview is drawn as it always is.';
    box.appendChild(note);
    const sh = K.sheet({title: 'Direction of the lines', content: box});
    sh.el.classList.add('ae-dirsheet');
  }
  window.ParsehEditorApp = {
    sideBySide: () => P.mode() === 'two',
    askName: askName,
    panes: P, lines: L,
  };

  /* ================= saved, not saved, the draft (decision 6) ================= */
  let savedText = src.value;
  const say = t => { state.textContent = t; };
  let backSaid = false;               // "your changes are back" stays until the next key
  let tooLong = false;                 // even the changes alone are more than a draft holds (said, fix B)
  function drawState() {
    if (backSaid) return;
    if (src.value === savedText) { say(''); return; }
    say(tooLong ? 'Not saved yet · too long to keep as you type: save to keep it' : 'Not saved yet · kept on this device as you type');
  }

  /* A DRAFT OF MORE THAN 2 MB (a0.7.1 fix B; lib/drafts.py MAX_VALUE) was refused by the store without a word.  What can
     be kept is kept: a long text's draft holds only what changed against the saved text (the part between what is the
     same at its start and at its end); the undo history goes with it while there is room (as changes, one after
     another).  When even the changes are too long, the page says so, in the state line and aloud, once. */
  const LIMIT = 2 * 1024 * 1024 - 32 * 1024, UNDO_ROOM = 256 * 1024;
  const enc = new TextEncoder();
  const bytes = v => enc.encode(JSON.stringify(v)).length;
  const sum = t => { let h = 2166136261; for (let i = 0; i < t.length; i++) h = Math.imul(h ^ t.charCodeAt(i), 16777619); return (h >>> 0).toString(36); };
  function diff(a, b) {
    const n = Math.min(a.length, b.length);
    let p = 0; while (p < n && a.charCodeAt(p) === b.charCodeAt(p)) p++;
    let q = 0; while (q < n - p && a.charCodeAt(a.length - 1 - q) === b.charCodeAt(b.length - 1 - q)) q++;
    return [p, q, b.slice(p, b.length - q)];
  }
  const undiff = (a, d) => a.slice(0, d[0]) + d[2] + a.slice(a.length - d[1]);
  const steps = new WeakMap();         // an entry of the history -> its change against the one before it
  function packUndo() {
    const h = E.history && E.history();
    if (!h || !h.stack || h.stack.length < 2) return null;
    for (let start = Math.max(0, h.stack.length - 100); start <= h.idx; start++) {
      let prev = savedText, size = 0;
      const out = [];
      for (let i = start; i < h.stack.length; i++) {
        const st = h.stack[i];
        const was = steps.get(st);
        const d = was && was.from === prev ? was.d : diff(prev, st.v);
        steps.set(st, {from: prev, d});
        size += d[2].length;
        out.push([d[0], d[1], d[2], st.s, st.e]);
        prev = st.v;
      }
      if (size <= UNDO_ROOM) return {idx: h.idx - start, steps: out, sum: sum(savedText)};
    }
    return null;
  }
  function unpackUndo(u) {
    if (!u || !Array.isArray(u.steps) || u.sum !== sum(savedText) || !E.setHistory) return false;
    let prev = savedText;
    const stack = u.steps.map(x => { const v = undiff(prev, x); prev = v; return {v, s: x[3], e: x[4]}; });
    return E.setHistory(stack, u.idx);
  }
  let lastGood = null;
  function snapshot() {
    const v = {sel: [src.selectionStart, src.selectionEnd], pane: P.shown(), scroll: src.scrollTop, llm: !!llmOpen};
    const text = src.value;
    // a short text needs no measuring: three bytes a letter at most, six for an escaped one
    if (text.length * 6 < LIMIT) v.text = text;
    else if (bytes(text) <= LIMIT) v.text = text;
    else {
      const d = diff(savedText, text);
      if (bytes(d[2]) > LIMIT) {
        if (!tooLong) { tooLong = true; backSaid = false; drawState(); K.say('This text is too long to keep as you type: save it to keep it.'); }
        return lastGood || v;
      }
      v.patch = {p: d[0], q: d[1], mid: d[2], base: savedText.length, sum: sum(savedText)};
    }
    if (tooLong) { tooLong = false; drawState(); }
    const u = packUndo();
    if (u && bytes(u) + (v.text !== undefined ? (v.text.length * 6 < LIMIT ? v.text.length * 3 : bytes(v.text)) : bytes(v.patch)) <= LIMIT) v.undo = u;
    lastGood = v;
    return v;
  }
  function textOf(v) {
    if (!v) return null;
    if (typeof v.text === 'string') return v.text;
    const t = v.patch;
    if (!t || typeof t.mid !== 'string') return null;
    if (t.base !== savedText.length || t.sum !== sum(savedText)) return false;     // the saved text changed since
    return savedText.slice(0, t.p) + t.mid + savedText.slice(savedText.length - t.q);
  }
  const draft = K.draft(KEY, {
    get: snapshot,
    set: v => {
      const text = textOf(v);
      if (text === false) {
        backSaid = true;
        say('Your earlier changes could not be put back: the document was changed and saved since.');
        return;
      }
      if (typeof text !== 'string') return;
      if (text !== src.value) E.setSource(text, v.sel ? v.sel[0] : undefined, v.sel ? v.sel[1] : undefined);
      unpackUndo(v.undo);
      if (v.pane === 'b' && P.mode() === 'one') P.show('b');
      if (typeof v.scroll === 'number') setTimeout(() => { src.scrollTop = v.scroll; }, 60);
      drawState();
    }}, {onRestore: v => {
      if (typeof textOf(v) !== 'string') return;
      backSaid = true; lastSeen = src.value;
      say('Your changes not yet saved are back, as you left them.');
      K.say('Your changes not yet saved are back.');
      if (v && v.llm) setTimeout(llmSheet, 300);
    }});
  src.addEventListener('input', () => {
    backSaid = false;
    drawState();
    if (src.value === savedText) draft.clear(); else draft.save();
  });
  // a text put in by a button (an insert, a picture, undo) fires no input: the draft and the state follow it too
  let lastSeen = src.value;
  setInterval(() => {
    if (src.value === lastSeen) return;
    lastSeen = src.value; drawState();
    if (src.value === savedText) draft.clear(); else draft.save();
  }, 700);
  document.addEventListener('parseh:saved', e => {
    savedText = e.detail.sent;
    lastSeen = src.value;
    if (e.detail.meta && e.detail.meta.title) titleBtn.textContent = e.detail.meta.title;
    if (src.value === savedText) { draft.clear(); say('Saved.'); }
    else { draft.save(); drawState(); }
    K.say('Saved.');
  });
  $('#ae-save').addEventListener('click', () => { E.save(); });

  /* THE NAME IN USE (a 409 from the save): the kit's dialog, one field -- the computer's two-sided form (rename the
     other one too) is not needed, the other document is never being saved at the same moment on a device */
  function askName(first, resend) {
    const c = ((first && first.name_conflicts) || [])[0] || {};
    const inc = c.incoming || {};
    const ref = inc.ref !== undefined ? inc.ref : inc.incoming_ref;
    let value = (inc.name || inc.title || titleBtn.textContent || '') + ' (2)';
    let why = 'A link to a document names it, so two documents cannot share a name. Give this one another name; ' +
              'every link to it follows.';
    return new Promise(resolve => {
      (function ask() {
        K.dialog({title: 'This name is already in use', text: why, field: {label: 'Its new name', value: value},
                  ok: 'Save under this name', cancel: 'Cancel'}).then(v => {
          if (typeof v !== 'string' || !v.trim()) { resolve(null); return; }
          value = v.trim();
          const renames = {existing: {}, incoming: {}};
          renames.incoming[ref === undefined ? '' : ref] = value;
          resend(renames).then(a => {
            if (a && a.status === 409) { why = '“' + value + '” is in use too, or cannot be a name. Try another.'; ask(); return; }
            resolve(a);
          }, () => resolve(null));
        });
      })();
    });
  }

  /* ================= back, and leaving (decision 6, the back order) ================= */
  function leave() {
    const go = () => {
      let ref = null;
      try { ref = document.referrer ? new URL(document.referrer) : null; } catch (e) { ref = null; }
      if (history.length > 1 && ref && ref.origin === location.origin && ref.pathname !== location.pathname) history.back();
      else location.href = NOTE ? BASE_URL.replace(/\/notes$/, BASE_URL.indexOf('/books/') === 0 ? '/reader/' : '/') : DOC_URL;
    };
    if (src.value !== savedText) draft.flush().then(go, go); else go();
  }
  // the app's own back with nothing open: the draft goes up first (the app then goes back itself)
  window.addEventListener('pagehide', () => { if (src.value !== savedText) draft.flush(); });
  document.addEventListener('keydown', e => {
    if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') { e.preventDefault(); E.saveAndView(); }
  });

  /* ================= the insert row (decision 1) ================= */
  const prose = () => { const m = /^lang:\s*(\S+)/m.exec(src.value.slice(0, 600)); return m ? m[1] : 'en'; };
  const persian = () => E.lang().code === 'fa' || prose() === 'fa';
  /* each with a small word under its glyph (the review's F3, the owner's decision 8): Undo · Translit · Colour · Note ·
     ZWNJ (Quotes for « » outside Persian documents) · More; the kit draws it (Devkit.keybar's `word`) */
  const ROW = [
    {id: 'undo', label: '↺', word: 'Undo', title: 'Undo', run: () => E.undo()},
    {id: 'tl', label: '[tl]', word: 'Translit', title: 'The language being learnt: [ … ]{tl}', run: () => click('#ins-tl')},
    {id: 'colour', label: '●', word: 'Colour', title: 'Colour the selected letters', room: true, run: () => colourSheet()},
    {id: 'note', label: '[^]', word: 'Note', title: 'A footnote', room: true, run: () => noteDialog()},
    persian() ? {id: 'zwnj', label: '|', word: 'ZWNJ', title: 'Zero-width non-joiner (نیم‌فاصله)', run: () => click('#ins-zwnj')}
              : {id: 'guill', label: '« »', word: 'Quotes', title: 'Guillemets', wrap: ['«', '»']},
  ];
  const MORE = [
    {id: 'redo', label: '↻', title: 'Redo', run: () => E.redo()},
    persian() ? {id: 'guill', label: '« »', title: 'Guillemets', wrap: ['«', '»']}
              : {id: 'zwnj', label: 'ZWNJ', title: 'Zero-width non-joiner', run: () => click('#ins-zwnj')},
    {id: 'link', label: 'Link', title: 'A link: [text](address)', run: () => click('#ins-link')},
    {id: 'gloss', label: '=', title: 'Gloss equals', run: () => click('#ins-gloss')},
    {id: 'arrow', label: '→', title: 'Arrow', run: () => click('#ins-arrow')},
    {id: 'ungram', label: '✗', title: 'Ungrammatical', run: () => click('#ins-ungram')},
    {id: 'ok', label: '✅', title: 'A correct form', run: () => click('#ins-ok')},
    {id: 'br', label: '⏎', title: 'A line break kept', run: () => click('#ins-br')},
    {id: 'la', label: '[la]', title: 'A Latin block: [ … ]{la}', run: () => click('#ins-la')},
    {id: 'math', label: '[math]', title: 'Mathematics in the line: [ … ]{math}', run: () => click('#ins-math')},
    {id: 'bold', label: 'B', title: 'Bold', wrap: ['**', '**']},
  ].concat(E.lang().reading ? [{id: 'kana', label: 'kana', title: 'A reading: [ … ]{kana:…}', run: () => click('#ins-kana')}] : [])
   .concat([
    {id: 'picture', label: 'Picture…', title: 'A picture at the cursor', room: true, run: () => addSheet('picture')},
    {id: 'record', label: 'Record…', title: 'A recording with the microphone', room: true, run: () => recordIt()},
    {id: 'pictogram', label: 'Pictogram…', title: 'An ARASAAC pictogram', room: true, run: () => pictogram()},
  ]).concat(NOTE ? [] : [{id: 'exercise', label: 'Exercise…', title: 'An exercise at the cursor', room: true, run: () => addSheet('exercise')}])
    .concat([
    {id: 'textbox', label: 'Text box…', title: 'Write the language being learnt in a box of its own', room: true, run: () => click('#btn-tl-editor')},
    {id: 'maths', label: '∑ Maths…', title: 'A formula, with its picture', room: true, run: () => click('#btn-math-editor')},
    {id: 'latex', label: 'LaTeX drawing…', title: 'A drawing made by LaTeX (drawn by a paired computer)', room: true, run: () => click('#btn-latex-editor')},
  ]);
  const KB = K.keybar([src], {label: 'Insert', buttons: ROW, more: MORE, moreLabel: '⋯', moreWord: 'More', moreTitle: 'More inserts',
                              moreSheetTitle: 'Insert'});
  KB.el.classList.add('ae-keybar');
  // THE CARET KEPT ABOVE THE ROW while typing, wrapping, and at the end of the text (the kit's keepInView, item 2)
  const caretUp = () => { if (document.activeElement === src && !KB.el.hidden) K.keepInView(src, KB.el.offsetHeight); };
  src.addEventListener('input', () => setTimeout(caretUp, 0));
  document.addEventListener('selectionchange', () => { if (document.activeElement === src) setTimeout(caretUp, 0); });
  ['devkit:keyboard', 'devkit:form'].forEach(ev => document.addEventListener(ev, () => setTimeout(caretUp, 140)));

  const COLOURS = [['crimson', '#be3455'], ['indigo', '#3f51b5'], ['teal', '#00897b'], ['violet', '#7b1fa2'], ['amber', '#c77700']];
  function colourSheet() {
    const box = document.createElement('div');
    box.className = 'ae-colours';
    const sh = K.sheet({title: 'Colour the selected letters', content: box});
    sh.el.classList.add('ae-coloursheet');
    const use = c => { sh.close('used'); Promise.resolve(E.colour(c)).catch(() => {}); };
    COLOURS.concat([['', '']]).forEach(([n, c]) => {
      const b = K.button('', '', n || 'No colour');
      b.setAttribute('data-colour', n);
      b.innerHTML = (c ? '<span class="ae-chip" style="background:' + c + '"></span>' : '') + (n || 'No colour');
      b.addEventListener('click', () => use(n));
      box.appendChild(b);
    });
    const own = document.createElement('label');
    own.className = 'ae-say';
    own.innerHTML = '<input type="color" value="#8E2B34" aria-label="A colour of your own"> A colour of your own';
    own.querySelector('input').addEventListener('change', e => use(e.target.value));
    box.appendChild(own);
  }
  function noteDialog() {
    K.dialog({title: 'A footnote', text: 'Its mark goes where the cursor is; its text goes with the other notes, in the ' +
              'order a reader meets them.', field: {label: 'The note', value: ''}, ok: 'Add the note', cancel: 'Cancel'})
      .then(v => {
        if (typeof v !== 'string' || !v.trim()) return;
        try { E.footnote(v); K.say('The note is in.'); } catch (e) { K.say(e.message); say(e.message); }
      });
  }

  /* ================= ＋ Add at the cursor ================= */
  function grid(sections) {
    const box = document.createElement('div');
    sections.forEach(([head, items]) => {
      const h = document.createElement('h3'); h.className = 'ae-sec'; h.textContent = head; box.appendChild(h);
      const g = document.createElement('div'); g.className = 'ae-grid';
      items.forEach(([label, run, id]) => {
        const b = K.button(label, '', label);
        if (id) b.id = id;
        b.addEventListener('click', run);
        g.appendChild(b);
      });
      box.appendChild(g);
    });
    return box;
  }
  function recordIt() {
    return K.record({title: 'A recording for this document', key: 'rec:' + KEY}).then(f => { if (f) return E.audio([f]); });
  }
  function pictogram() { click('#btn-pictograms'); }
  function addSheet(only) {
    let sh = null;
    const then = fn => () => { sh.close('used'); fn(); };
    const S = {
      picture: ['A picture', [
        ['Take a photo', then(() => K.pickFile('image/*', {capture: 'environment'}).then(f => f && E.images([f]))), 'ae-a-photo'],
        ['Choose a picture', then(() => K.pickFile('image/*').then(f => f && E.images([f]))), 'ae-a-picture'],
        ['Pictogram…', then(pictogram), 'ae-a-picto']]],
      recording: ['A recording', [
        ['● Record with the microphone', then(recordIt), 'ae-a-record'],
        ['Choose a recording file', then(() => K.pickFile('audio/*').then(f => f && E.audio([f]))), 'ae-a-audio']]],
      exercise: ['An exercise', [
        ['Add an exercise…', then(() => E.chooseExercise()), 'ae-a-exercise'],
        ['Generate with an LLM…', then(llmSheet), 'ae-a-llm']].concat($('#btn-exercise-deck')
          ? [['Load from a deck…', then(() => E.loadFromDeck().catch(e => say(e.message))), 'ae-a-deck']] : [])],
      link: ['A link', [
        ['To another document…', then(() => click('#btn-doclink')), 'ae-a-doclink'],
        ['A YouTube video…', then(() => click('#btn-video')), 'ae-a-video']]],
      here: ['Already in this document', [
        ['Its pictures…', then(() => click('#btn-images')), 'ae-a-images'],
        ['Its recordings…', then(() => click('#btn-audios')), 'ae-a-audios']]],
    };
    const keys = only ? [only] : Object.keys(S).filter(k => !(NOTE && k === 'exercise'));
    sh = K.sheet({title: only === 'exercise' ? 'An exercise' : only === 'picture' ? 'A picture' : 'Add at the cursor',
                  content: grid(keys.map(k => S[k]))});
    sh.el.classList.add('ae-addsheet');
  }

  /* ================= Generate with an LLM: the prompt copied, the answer pasted (3B decisions 5, 8) ============ */
  function copyText(t) {
    if (navigator.clipboard && navigator.clipboard.writeText) return navigator.clipboard.writeText(t).catch(() => fallback());
    return fallback();
    function fallback() {
      const ta = document.createElement('textarea'); ta.value = t; document.body.appendChild(ta); ta.select();
      try { document.execCommand('copy'); } catch (e) { /* said by the caller */ }
      ta.remove(); return Promise.resolve();
    }
  }
  function llmSheet() {
    if (llmOpen) return;
    const box = document.createElement('div');
    box.innerHTML =
      '<section class="ae-part"><h3>1 · What to ask for</h3><p class="ae-say">The page itself is always in the prompt.</p>' +
      '<div class="ae-boxes"></div></section>' +
      '<section class="ae-part"><h3>2 · Ask your chatbot</h3><div class="ae-row">' +
      '<button type="button" class="dk-btn dk-primary" id="ae-llm-copy">Copy the prompt</button>' +
      '<button type="button" class="dk-btn" id="ae-llm-share">Share to an app…</button></div>' +
      '<p class="ae-say" id="ae-llm-said" aria-live="polite"></p></section>' +
      '<section class="ae-part"><h3>3 · Its answer</h3><div class="ae-row">' +
      '<button type="button" class="dk-btn" id="ae-llm-paste">Paste</button></div>' +
      '<label class="ae-field"><span>The chatbot’s answer</span><textarea id="ae-llm-answer" dir="ltr" spellcheck="false" ' +
      'autocorrect="off" autocapitalize="off" placeholder=":::exercise …"></textarea></label>' +
      '<p class="ae-say ae-err" id="ae-llm-wrong" hidden></p></section>';
    const said = $('#ae-llm-said', box), wrong = $('#ae-llm-wrong', box), answer = $('#ae-llm-answer', box);
    const teach = window.ParsehPromptPick ? ParsehPromptPick.boxes($('.ae-boxes', box), {
      level: 4, types: 'the exercises to ask for', why: 'ticked from what this page already uses.'}) : null;
    let prompt = null;
    async function make() {
      const b = {markdown: src.value, decks: []};
      if (teach && teach.boxes()) b.boxes = teach.boxes();
      if (teach && teach.types()) b.types = teach.types();
      const r = await fetch(BASE_URL + '/api/exercise-prompt', {method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'}, body: JSON.stringify(b)});
      const j = await r.json();
      if (!r.ok || !j.prompt) throw new Error(j.error || 'The prompt could not be made.');
      if (teach && teach.draw) teach.draw(j);
      return j.prompt;
    }
    $('#ae-llm-copy', box).addEventListener('click', async () => {
      try { prompt = await make(); await copyText(prompt);
            said.textContent = 'The prompt is copied (' + Math.round(prompt.length / 1000) + ' kB). Paste it into your chatbot.';
            K.say('The prompt is copied.'); }
      catch (e) { said.textContent = e.message; }
    });
    $('#ae-llm-share', box).addEventListener('click', async () => {
      try {
        prompt = await make();
        const B = window.ParsehBridge;
        if (B && B.share) await B.share('prompt.txt', 'text/plain', prompt, prompt);
        else { await copyText(prompt); said.textContent = 'This device cannot share it: the prompt is copied instead.'; }
      } catch (e) { said.textContent = e.message; }
    });
    $('#ae-llm-paste', box).addEventListener('click', async () => {
      let t = '';
      try {
        const A = window.ParsehApp;
        t = A && A.pasteText ? await A.pasteText() : await navigator.clipboard.readText();
      } catch (e) { t = ''; }
      if (!t) { said.textContent = 'Nothing could be read from the clipboard: hold the field below and choose Paste.'; return; }
      answer.value = t; answer.dispatchEvent(new Event('input', {bubbles: true}));
    });
    const own = K.draft('llm:' + KEY, answer);
    llmOpen = K.sheet({title: 'Exercises by an LLM', size: 'full', content: box,
      actions: [{label: 'Put them at the cursor', primary: true, run: async s => {
        const text = answer.value.trim();
        wrong.hidden = true;
        if (!text) { wrong.hidden = false; wrong.textContent = 'Paste the chatbot’s answer first.'; return; }
        // the answer checked by the server's own parser before a line of it goes into the text
        let ok = false, why = '';
        try {
          const r = await fetch(BASE_URL + '/api/preview', {method: 'POST', credentials: 'same-origin',
            headers: {'Content-Type': 'application/json'}, body: JSON.stringify({markdown: text, doc_id: DOC})});
          const j = await r.json();
          const n = j.ok && j.doc && (Array.isArray(j.doc.exercises) ? j.doc.exercises.length : +j.doc.exercises || 0);
          ok = !!n;
          why = j.ok ? (n ? '' : 'No exercise was found in the answer: it should hold :::exercise blocks.') : (j.error || 'It could not be read.');
        } catch (e) { why = e.message; }
        if (!ok) {
          wrong.hidden = false; wrong.textContent = why;
          const cp = K.button('Copy what was wrong', '', 'Copy what was wrong, for the chatbot');
          cp.addEventListener('click', () => copyText('Parseh could not use your answer: ' + why +
            '\nPlease correct it and send the whole answer again.').then(() => K.say('Copied.')));
          wrong.appendChild(document.createElement('br')); wrong.appendChild(cp);
          return;
        }
        s.close('used');
        E.standalone(text);
        own.clear();
        K.say('The exercises are in the text.');
      }}],
      onClose: () => { llmOpen = null; draft.save(); }});
    llmOpen.el.classList.add('ae-llmsheet');
    draft.save();
  }

  /* ================= ⋯ More, Title and languages (decision 7) ================= */
  function header() {
    const m = /^---[ \t]*\n([\s\S]*?)\n---[ \t]*(?:\n|$)/.exec(src.value);
    const get = k => { if (!m) return ''; const r = new RegExp('^' + k + ':[ \\t]*(.*)$', 'm').exec(m[1]); return r ? r[1].trim() : ''; };
    return {m, title: get('title'), lang: get('lang'), target: get('target')};
  }
  function setHeader(values) {
    let text = src.value;
    const h = header();
    let head = h.m ? h.m[1] : '';
    Object.keys(values).forEach(k => {
      const v = values[k];
      const re = new RegExp('^' + k + ':[ \\t]*.*$', 'm');
      if (re.test(head)) head = head.replace(re, k + ': ' + v);
      else head = (head ? head + '\n' : '') + k + ': ' + v;
    });
    text = h.m ? '---\n' + head + '\n---\n' + text.slice(h.m[0].length) : '---\n' + head + '\n---\n\n' + text;
    E.setSource(text);
  }
  async function languages() {
    try { const r = await fetch('/__add/languages', {credentials: 'same-origin'}); if (r.ok) return await r.json(); }
    catch (e) { /* the registry the page came with, below */ }
    let all = [];
    try { all = JSON.parse($('#langs-json').textContent); } catch (e) { all = []; }
    return {languages: all, gloss: all};
  }
  async function titleSheet() {
    const h = header();
    const box = document.createElement('div');
    box.innerHTML =
      '<label class="ae-field"><span>Title</span><input id="ae-t-title" type="text" dir="auto"></label>' +
      '<label class="ae-field"><span>Written in</span><select id="ae-t-lang"></select></label>' +
      '<label class="ae-field"><span>About (the language being learnt)</span><select id="ae-t-target"></select></label>' +
      '<p class="ae-say">Written into the first lines of the text (its header), where you can see them. ' +
      'A new title renames the document when it is saved; every link to it follows.</p>';
    $('#ae-t-title', box).value = h.title || titleBtn.textContent;
    const sh = K.sheet({title: 'Title and languages', content: box, initialFocus: '#ae-t-title', actions: [
      {label: 'Done', primary: true, run: s => {
        const t = $('#ae-t-title', box).value.trim();
        const v = {};
        if (t && t !== h.title) v.title = t;
        const lg = $('#ae-t-lang', box).value, tg = $('#ae-t-target', box).value;
        if (lg && lg !== h.lang) v.lang = lg;
        if (tg && tg !== h.target) v.target = tg;
        if (Object.keys(v).length) setHeader(v);
        if (v.title) titleBtn.textContent = v.title;
        s.close('used');
      }}]});
    sh.el.classList.add('ae-titlesheet');
    const L2 = await languages();
    const fill = (sel, list, value) => {
      (list || []).forEach(l => { const o = document.createElement('option'); o.value = l.code; o.textContent = l.name || l.code; sel.appendChild(o); });
      if (value && ![...sel.options].some(o => o.value === value)) {
        const o = document.createElement('option'); o.value = value; o.textContent = value; sel.appendChild(o);
      }
      sel.value = value || '';
    };
    fill($('#ae-t-lang', box), L2.gloss || L2.languages, h.lang || 'en');
    fill($('#ae-t-target', box), L2.languages, h.target || E.lang().code);
  }
  titleBtn.addEventListener('click', titleSheet);
  $('#ae-more').addEventListener('click', () => {
    let sh = null;
    const then = fn => () => { sh.close('used'); fn(); };
    const c = grid([
      ['Add', [['＋ Add at the cursor…', then(() => addSheet()), 'ae-m-add']]],
      ['This document', [['Title and languages…', then(titleSheet), 'ae-m-title'],
                         ['Save and read it', then(() => E.saveAndView()), 'ae-m-saveview']]
        .concat(NOTE ? [] : [['Make a copy', then(() => K.copyDoc(DOC).then(m => say('A copy: ' + (m.title || '') + '.'),
                                                                             e => say(e.message))), 'ae-m-copy']])
        .concat(NOTE || !partner ? [] : [['PDF…', then(pdfSheet), 'ae-m-pdf']])
        .concat([['Throw away the changes…', then(throwAway), 'ae-m-discard']])],
      ['The text', [['⇄ Direction of the lines…', then(dirSheet), 'ae-m-dir'],
                    ['Layout…', then(layoutSheet), 'ae-m-layout'],
                    [spelling() ? 'Spelling suggestions: on' : 'Spelling suggestions: off', then(() => spelling(!spelling())), 'ae-m-spell'],
                    ['Undo', then(() => E.undo()), 'ae-m-undo'], ['Redo', then(() => E.redo()), 'ae-m-redo']]]]);
    // no computer paired: no PDF button, a sentence (4B's rule; a0.7.1 fix B)
    if (!NOTE && !partner) {
      const n = document.createElement('p'); n.className = 'ae-say ae-nopdf';
      n.textContent = 'Its PDF is not made on this device: a PDF needs LaTeX, and no computer is paired to make it.';
      c.querySelectorAll('.ae-grid')[1].after(n);       // under This document (Add is the first)
    }
    sh = K.sheet({title: 'More', content: c});
    sh.el.classList.add('ae-moresheet');
  });

  /* ================= the document's PDF and its drawings, made on a paired computer (4B, from the editor; fix B) ====
     The PDF: the document page's own sheet (Devkit.pdfSheet), of the SAVED document -- unsaved changes are saved first,
     when the person says so.  The drawings: every frame of the preview that a device cannot draw carries "Have
     <partner> draw it" (static/latexlend.js), sending the text as it is in the editor (nothing needs saving: the
     drawings come back filed by their content, and the preview is drawn again with them). */
  const partner = K.partnerSays ? K.partnerSays() : '';
  const docTitle = () => header().title || titleBtn.textContent || DOC;
  function pdfSheet() {
    const go = () => K.pdfSheet({kind: 'doc', page: DOC_URL, thing: docTitle()});
    if (src.value === savedText) { go(); return; }
    K.dialog({title: 'Save the changes first?', text: 'The PDF is made from the saved document. Save what you typed, ' +
              'then send it?', ok: 'Save, then go on', cancel: 'Not now'}).then(yes => {
      if (!yes) return;
      const on = () => { document.removeEventListener('parseh:saved', on); if (src.value === savedText) go(); };
      document.addEventListener('parseh:saved', on);
      E.save();
    });
  }
  let lend = null;
  if (partner) {
    const me = document.querySelector('script[src*="/static/appedit.js"]');
    const s2 = document.createElement('script');
    s2.src = me ? me.src.replace(/appedit\.js.*$/, 'latexlend.js') : (BASE_URL.replace(/\/notes$/, '') + '/static/latexlend.js');
    s2.onload = () => {
      if (!window.ParsehLatexLend) return;
      lend = ParsehLatexLend.attachText(sheetEl, {markdown: () => src.value, link: location.pathname, thing: docTitle(),
                                                  onDone: () => { E.preview(); K.say('The drawings are here.'); }});
    };
    document.body.appendChild(s2);
  }

  /* ================= the source's face and spelling (3D's open items; fix B) =================
     A right-to-left source is written in the language's own face (the computer's rule, editor.js rtlFace: on a device
     the field's monospace had taken its place); left to right, a letter the monospace has not got falls to that face.
     Spelling suggestions are off for the markup ("]{tl}" corrected to "] {tl}"), and a switch in ⋯ turns them on for
     prose, remembered on this device. */
  (function face() {
    const L = E.lang();
    const code = L && L.dir === 'rtl' ? L.code : (/^lang:\s*(\S+)/m.exec(src.value.slice(0, 600)) || [])[1];
    if (code && getComputedStyle(html).getPropertyValue('--tl-font-' + code).trim())
      src.style.setProperty('--ae-script-face', 'var(--tl-font-' + code + ')');
  })();
  const SPELL_KEY = 'parseh_editor_spelling';
  function spelling(on) {
    if (on === undefined) { try { return localStorage.getItem(SPELL_KEY) === '1'; } catch (e) { return false; } }
    try { localStorage.setItem(SPELL_KEY, on ? '1' : '0'); } catch (e) { /* private */ }
    applySpelling();
    K.say(on ? 'Spelling suggestions on.' : 'Spelling suggestions off.');
    return on;
  }
  function applySpelling() {
    const on = spelling();
    src.spellcheck = on;
    ['autocorrect', 'autocapitalize', 'autocomplete'].forEach(a => src.setAttribute(a, on && a !== 'autocomplete' ? (a === 'autocapitalize' ? 'sentences' : 'on') : 'off'));
  }
  applySpelling();
  function throwAway() {
    K.dialog({title: 'Throw away the changes?', text: 'What was typed since the last save goes; the document stays as it ' +
              'was saved.', ok: 'Throw them away', cancel: 'Keep them'}).then(yes => {
      if (!yes) return;
      E.forget();
      // the saved text back in the field first, so that leaving the page sends no draft again
      src.value = savedText; lastSeen = savedText;
      draft.clear().then(() => { location.replace(location.pathname); });
    });
  }

  /* ================= the ✎ on a preview block, by tap (decision 5), and the word cloud by tap ================= */
  function lineStart(line) {
    const ls = src.value.split('\n');
    let at = 0;
    for (let i = 0; i < line && i < ls.length; i++) at += ls[i].length + 1;
    return at;
  }
  function goToLine(line) {
    if (P.mode() === 'one') P.show('a');
    const at = lineStart(line);
    src.focus({preventScroll: true});
    src.setSelectionRange(at, at);
    requestAnimationFrame(() => { L.toText(line, 0.33); setTimeout(caretUp, 200); });
  }
  function editFormula(m, line) {
    const tex = m.getAttribute('data-tex') || m.textContent || '';
    const display = m.classList.contains('mathblock');
    window.openMathOverlay({backTo: src, tex, display, onSave: (tex2, block) => {
      const text = src.value, from = lineStart(line);
      if (display) {
        const ls = text.split('\n');
        let end = line + 1;
        while (end < ls.length && ls[end].trim() !== ':::') end++;
        ls.splice(line, Math.min(end, ls.length - 1) - line + 1, ...window.mathMarkup(tex2, block).split('\n'));
        E.setSource(ls.join('\n'));
      } else {
        const was = '[' + tex + ']{math}', k = text.indexOf(was, from);
        if (k < 0) { say('The text has changed since this was drawn: wait for the preview, then try again.'); return; }
        E.setSource(text.slice(0, k) + window.mathMarkup(tex2, block) + text.slice(k + was.length));
      }
    }});
  }
  function blockSheet(b) {
    const line = +b.getAttribute('data-src-line');
    const ex = b.matches('.exercise[data-src-end]') ? b : b.querySelector('.exercise[data-src-end]');
    const drawing = b.matches('[data-latex-src]') ? b : b.querySelector('[data-latex-src][data-src-line]');
    const formula = b.matches('.math[data-tex]') ? b : b.querySelector('.math[data-tex]');
    const tl = b.matches('[data-tl-src]') ? b : b.querySelector('[data-tl-src]');
    const name = ex ? 'This exercise' : drawing ? 'This drawing' : formula ? 'This formula'
      : /^H\d$/.test(b.tagName) ? 'This heading' : /^(UL|OL)$/.test(b.tagName) ? 'This list'
      : b.tagName === 'FIGURE' || b.querySelector('img,audio,video') ? 'This figure' : 'This paragraph';
    const acts = [{label: 'Go to its text', primary: true, run: s => { s.close('used'); goToLine(line); }}];
    if (ex) acts.push({label: 'Edit the exercise…', run: s => { s.close('used'); E.editExercise(+ex.dataset.srcLine, +ex.dataset.srcEnd); }});
    if (drawing && E.editDrawing) acts.push({label: 'Edit the drawing…', run: s => { s.close('used'); E.editDrawing(drawing); }});
    if (formula) acts.push({label: 'Edit the formula…', run: s => { s.close('used'); editFormula(formula, line); }});
    if (tl && E.editTl) acts.push({label: 'Edit in the text box…', run: s => { s.close('used'); E.editTl(tl); }});
    const sh = K.sheet({title: name, content: '<p class="ae-say">Line ' + (line + 1) + ' of the text.</p>', actions: acts});
    sh.el.classList.add('ae-blocksheet');
  }
  const T = K.blockTap(sheetEl, {scroller, onPick: blockSheet, label: 'Edit this block'});
  T.el.id = 'ae-pencil';
  // a tap on a word of the language being learnt: its cloud (the computer's hover), and its block marked as well
  sheetEl.addEventListener('click', e => {
    const span = e.target.closest && e.target.closest('.fa[data-fa], .voce-fa[data-fa]');
    if (span && sheetEl.contains(span)) span.dispatchEvent(new MouseEvent('mouseover', {bubbles: true}));
  });

  /* ================= where the page opens ================= */
  drawSwitch();
  setTimeout(() => E.align(), 120);
  // from the document page: the words that were at the top of the reading page (?line=); a new document: the caret on
  // the empty line under its header (?at=end, 3B's Write it yourself)
  const startLine = q.has('line') ? +q.get('line') : null;
  if (startLine !== null && !isNaN(startLine)) {
    let tries = 0;
    (function wait() {
      if (!sheetEl.querySelector('[data-src-line]') && tries++ < 40) { setTimeout(wait, 150); return; }
      L.toText(startLine, 0); L.toPreview(startLine, 0);
    })();
  }
  draft.ready.then(v => {
    if (!v && q.get('at') === 'end') {
      src.focus();
      const n = src.value.length;
      src.setSelectionRange(n, n);
      setTimeout(caretUp, 300);
    }
  });
  // a sheet the LLM's answer was being written in when the app went away: back at its part (its own draft)
  if (!q.has('line')) fetch('/__drafts/' + encodeURIComponent('llm:' + KEY), {credentials: 'same-origin', cache: 'no-store'})
    .then(r => r.ok ? r.json() : null).then(j => { if (j && j.draft && !llmOpen) llmSheet(); }).catch(() => {});
  window.__appEdit = {P, L, KB, draft, T, key: KEY, layoutSheet, addSheet, llmSheet, titleSheet, goToLine, saved: () => savedText,
                      lend: () => lend, pdfSheet, spelling};
})();

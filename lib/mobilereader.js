// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — a book's reader in the mobile interface (docs/mobile.md).

   Loaded into EVERY book's reader by lib/parseh.js, from beside it: a reader
   is a page built for its book (lib/tex2html.py), and one built before the
   mobile interface existed has nothing of it in its own markup -- so the
   layer lives here, in lib/, and reaches every edition, however old,
   without a rebuild.  Its sheet is lib/mobile.css (html.m-reader), which
   parseh.js links too.

   THE READER AS A READER ONLY.  The page is the same in both modes: the
   text, the passes, the glosses and the gloss cloud, the narration in step,
   the contents, the notes, looking a word up.  What the mobile mode takes
   away is everything that writes the book, builds it or administers it:
   the sheet hides every such control and every sheet they open, and lays
   the header out for a thumb.  This script does the things a sheet cannot:
     - it refuses the gestures that write while the mode is mobile: a
       modifier-click on a word (a card) and E (the chunk's editor);
     - it opens the dictionary's SHEET on a phone, and marks the glossed
       chunks of a book with few glosses;
     - and, in BOTH modes, it adds the switch hover ⏸ -- the narration
       waits while a word's gloss is open (a0.4.1, PAUSE ON TOUCH below).
   What the first line used to open under ⋯ -- the passes, the listening,
   looking a word up, the theme, the Browser | Mobile switch, the Keep
   buttons -- is the GEAR's now (a0.5.0, lib/gear-reader.js, which drives the
   reader's own controls from its sheet): the header holds the first line
   alone and nothing here draws a menu of its own.  The hover ⏸ switch is
   still made here and kept in the header, out of sight, because the gear
   presses it.
   The narration's own controls -- ▶, ↺ and ↻, the speed, and how far a skip
   carries -- are lib/narrctl.js's, in both modes: on a phone they float at
   the foot of the screen (the dock), not in this header.
   And it marks the page as a mobile page, so parseh.js sends the reader's
   links (the shelf, the hub) to their mobile versions.

   Nothing here runs until the mode is mobile -- but the one switch of hover
   ⏸, which the browser mode has too -- and going back to the browser mode
   leaves the page as the reader built it: the sheet's rules are all
   mobile-mode rules, the added controls are data-layout="mobile", and no
   control of the reader's own is moved, copied or rewritten. */
(function () {
  'use strict';
  if (window.ParsehMobileReader) return;
  window.ParsehMobileReader = {};

  var P = function () { return window.Parseh; };
  function mobile() { var p = P(); return !!(p && p.mode && p.mode.isMobile()); }
  function header() { return document.querySelector('header'); }

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  /* ---- the writing gestures, refused ----
     Capture, on the window, so they are stopped before the reader's own
     listeners -- which sit on the document -- ever hear them.  A plain
     click and a shift-click (a copy: reading, not writing) pass untouched,
     and so does every key typed into a field. */
  function isField(t) {
    return !!(t && t.closest && t.closest('input, textarea, select, [contenteditable]'));
  }
  window.addEventListener('click', function (e) {
    if (!mobile() || !(e.altKey || e.ctrlKey || e.metaKey)) return;
    var t = e.target;
    if (!t || !t.closest || t.closest('a[href], header, #tocwrap, .parseh-typo')) return;
    // a modifier-click on a word is a card (lib/tex2html.py): there is no
    // card to make on a phone
    if (!t.closest('.wd, .w, .row, .sub, [data-c]')) return;
    e.preventDefault();
    e.stopImmediatePropagation();
  }, true);
  window.addEventListener('keydown', function (e) {
    if (!mobile() || e.altKey || e.ctrlKey || e.metaKey || isField(e.target)) return;
    // E writes the chunk under the cloud or the pencil (lib/tex2html.py)
    if (e.key === 'e' || e.key === 'E') e.stopImmediatePropagation();
  }, true);

  /* ---- the dictionary, on a phone (the owner, 2026-09-24; TO-DO §4.18) ----
     The reader's cloud opens the dictionary's panel by itself only for a
     chunk nobody has glossed, and only with the header's switch on; a
     reader on a phone may want the dictionary's senses of a chunk that HAS
     a gloss too, and the switch is under ⋯.  So beside "copy" the cloud
     gets a button for it.  And an entry read INSIDE the cloud -- a small box
     scrolling inside a scrolling page, over the word it is about -- was, in
     the owner's words, "basically unusable" on a phone: so what the button
     opens is the dictionary's SHEET (Parseh.dictSheet, lib/parseh.js), and
     a tap on a chunk with no gloss at all, with the switch on, opens the
     sheet straight away, with no cloud.  THE CLOUD STAYS FOR THE GLOSSES: a
     glossed chunk nobody asks the dictionary about opens its cloud exactly
     as it always did.

     WHAT A GLOSS IS, HERE (the owner, 2026-09-25): ANY line of one -- a
     meaning, a transliteration (a reading, in a language that has one) or
     a vocabulary line.  The reader's own rule is the vocabulary line alone
     (fillCloud pours the dictionary's panel into the cloud of any chunk
     without one), and on a phone that sent a chunk with a meaning written
     under it straight to the sheet, its meaning lost at the top of a long
     entry.  So a chunk with any line opens its cloud, the dictionary one
     press away, as a chunk with a vocabulary line does -- the panel the
     reader poured in taken out again -- and only a chunk with nothing
     written opens the sheet by itself.  One rule for the press and for the
     count of a book with few glosses (below): hasGloss.

     The cloud is the READER'S, drawn by the script its build wrote
     (lib/tex2html.py, fillCloud), so the button is added here each time
     the cloud is filled, and the entry is drawn by that same script's own
     dictInto -- every reader built since the dictionary existed has it, as
     globals of its classic script; one built before has no dictionary to
     open, and gets no button.

     THE CLOUD IS HIDDEN WHILE THE SHEET IS UP, AND NOT CLOSED.  The reader's
     dictInto puts its answer in the box only while its cloud is still open
     on that chunk (cloudC), and closing the cloud forgets the chunk: closed,
     the sheet would wait for ever on "looking it up…".  Hidden, the chunk is
     remembered, the word keeps its mark, and the page's "a click outside
     closes the cloud" -- which asks whether the cloud is showing -- leaves
     it alone.  When the sheet goes, the cloud goes with it: nothing is left
     open (the owner's 4). */
  function readerHas() {
    try {
      return typeof dictInto === 'function' && typeof chunkData === 'function' &&
             typeof DICT === 'object' && typeof cloudC === 'number';
    } catch (e) { return false; }
  }
  // what the reader's own fillCloud asks before it pours an entry into the
  // cloud of a chunk nobody has glossed
  function autoPanel() {
    try { return !!((DICT.ready || (typeof MT === 'object' && MT.ready)) && DICT.on); }
    catch (e) { return false; }
  }
  /* WHETHER A CHUNK HAS A GLOSS: any line of one, as the .tex holds it --
     the reader's SRC, one entry per chunk of the whole book in data-c order,
     [colour, text, kana, tr, voc, en, words] (lib/tex2html.py; every reader
     since a0.2.0 carries it).  The kana counts where the language has a
     reading, as the transliteration always does.  But a reading a draft
     SEEDED from the chunk's word line -- the kana where there is one, the
     transliteration where not -- with nothing else written, is nobody's
     gloss: lib/draft.py proposes it, the reader marks such a row data-seed,
     and the video's player asks the same seed (hasGloss there);
     ParsehWordline, which the reader loads, works it out as they do. */
  function srcAll() {
    try { return typeof SRC === 'object' && SRC && SRC.length ? SRC : null; } catch (e) { return null; }
  }
  function srcGlossed(s) {
    if (!s) return false;
    var L = null;
    try { L = typeof LANG === 'object' ? LANG : null; } catch (e) {}
    var kana = !!(L && L.reading);
    var line = function (k) { return String(s[k] || '').trim(); };
    if (line(4) || line(5) || (kana && line(3))) return true;
    // what is left is the reading alone: the chunk's own, unless it is still
    // exactly what the draft seeded it with
    var field = kana ? 'kana' : 'tr', v = line(kana ? 2 : 3), sd = null;
    if (!v) return false;
    try {
      var W = window.ParsehWordline;
      if (W && W.seed && L) sd = W.seed({words: String(s[6] || '')}, L);
    } catch (e) {}
    return !(sd && sd[0] === field && sd[1] && v === sd[1]);
  }
  // a reader with no SRC: the row's own gloss lines are all it can say
  function rowGlossed(r) {
    if (!r || r.hasAttribute('data-seed')) return false;
    return Array.prototype.some.call(r.querySelectorAll('.gl .kana, .gl .tr, .gl .voc, .gl .en'), function (g) {
      return !!g.textContent.trim();
    });
  }
  function hasGloss(n) {
    var src = srcAll();
    if (src) return srcGlossed(src[n]);
    return rowGlossed(document.querySelector('.pass.p2 .row[data-c="' + n + '"]'));
  }
  /* A TAP OPENS THE SHEET, A MOUSE AT REST DOES NOT.  A modal sheet must not
     spring up because a mouse wandered over a chunk (a desktop in the mobile
     mode, hover mode on): only a cloud opened by a click or a tap turns into
     the sheet.  Heard first of all, on the window, before the reader's own
     listeners on the document open the cloud. */
  var tapping = false, wasOn = null;
  window.addEventListener('click', function () {
    tapping = true;
    try { wasOn = cloudFor; } catch (e) { wasOn = null; }
    setTimeout(function () { tapping = false; }, 0);
  }, true);
  /* A CHUNK NOBODY GLOSSED, WITH THE DICTIONARY'S SWITCH OFF (a0.8.7).  The reader hears its tap only with the
     switch on; where the paragraph has no recording to play either, the tap did nothing.  It opens the chunk's cloud,
     as a video's phrase does: that nothing is glossed yet, and the dictionary one press away (addDict).  Where the
     tap plays, it plays, as ever.  Heard last, so whoever took the tap (the edit mode, a link) has stopped it: on the
     window, since this script may be read before the reader's own, whose "a click outside closes the cloud" on the
     document would then shut the cloud just opened (a0.8.8). */
  window.addEventListener('click', function (e) {
    if (!mobile() || !readerHas() || autoPanel() || e.defaultPrevented || e.shiftKey || !e.target.closest) return;
    if (document.documentElement.classList.contains('am-on') ||
        e.target.closest('button, input, select, textarea, a, #cloud, #anki, #tocwrap')) return;
    var row = e.target.closest('.row[data-c]'), fa = row && row.querySelector('.fa'), sub = row && row.closest('.sub');
    if (!fa || !sub || !(document.body.classList.contains('noaudio') || sub.classList.contains('noaudio')) ||
        hasGloss(+row.dataset.c)) return;
    if (wasOn !== fa && typeof openCloud === 'function') openCloud(fa);        // the second tap closes it (the reader's own)
  });
  function addDict() {
    var cloud = document.getElementById('cloud');
    var row = cloud && cloud.querySelector('.mkrow');
    if (!mobile() || !row || !readerHas()) return;
    /* THE CLOUD FILLED AGAIN UNDER THE SHEET.  The reader opens its cloud
       again, on the same chunk, when something arrives that the cloud would
       show -- the translation model, found a moment after the page loaded
       (two fetches, slow over a tunnel), is the usual one -- and placing it
       shows it.  Shown, the page's "a click outside closes the cloud" is
       live again, and the next tap in the sheet closed it: the chunk
       forgotten, and the answer the sheet was waiting for thrown away.  So
       while the sheet is up for this chunk, its cloud stays hidden. */
    if (sheet && sheet.open() && cloudC === sheetN) { cloud.hidden = true; return; }
    // the entry the reader has just poured into the cloud of a chunk with no
    // vocabulary line.  A chunk with nothing written at all: into the sheet
    // it goes, the very box -- its answer is on its way into it -- and the
    // cloud is not shown.  A chunk with a meaning or a reading written under
    // it has a gloss (WHAT A GLOSS IS, above): the panel comes out again,
    // and the cloud is the gloss, with the dictionary a press away beside
    // "copy" -- the reader's lookup, already asked, lands in the cache for
    // that press
    var auto = cloud.querySelector('.dict:not(.m-dict)');
    if (auto) {
      if (!hasGloss(cloudC)) {
        if (tapping && autoPanel()) toSheet(auto);
        else {
          // nothing set up at all: the reader's own words; the app takes their link off (the computer's page:
          // lib/appbridge.js), so it is put back to this device's own (openDict)
          var was = document.documentElement.getAttribute('data-app') && auto.querySelector('.dnone :is(a, [data-app-unlinked])');
          if (was) {
            var up = el('a', '', was.textContent);
            up.href = '/m/settings/reading/';
            was.parentNode.replaceChild(up, was);
          }
        }
        return;
      }
      auto.remove();
    }
    if (row.querySelector('.mkdict')) return;
    if (cloudC >= 0 && !hasGloss(cloudC)) cloud.insertBefore(el('div', 'm-unwritten', 'nothing glossed here yet'), row);
    var b = el('button', 'mkdict', 'dictionary');
    b.type = 'button';
    b.setAttribute('data-layout', 'mobile');
    b.setAttribute('aria-expanded', 'false');
    b.title = 'what the dictionary says of these words, in a sheet over the foot of the screen';
    var copy = row.querySelector('.mkcopy');
    row.insertBefore(b, copy ? copy.nextSibling : null);
    // The reader placed its cloud before the button was in it, at the size
    // it had then: near the edge of the screen the button went to a line of
    // its own, and the cloud, grown by it, came down over the very word it
    // glosses.  So the reader places it again, by its own rules, as it does
    // whenever something lands in it.
    if (typeof refitCloud === 'function') refitCloud(b);
  }
  /* THE NARRATION WAITS WHILE THE SHEET IS UP, as a video does: the dock
     that could pause it is under the dimmed page, and a narration going on
     -- the page following it -- scrolls the word the sheet is about away
     from above the sheet.  Paused, and started again when the sheet goes,
     through the reader's own ▶, the very button the dock presses, so the
     loop, a chapter's start and the reading place stay the reader's own
     business; and started again only when it is the sheet that paused it. */
  function narrHold() {
    var a = document.querySelector('audio'), b = document.getElementById('play');
    if (!a || !b || a.paused) return false;
    b.click();
    return a.paused;
  }
  function narrGoOn() {
    var a = document.querySelector('audio'), b = document.getElementById('play');
    if (a && b && a.paused) b.click();
  }
  var sheet = null, sheetN = -1;       // the sheet up, and the chunk it is for
  function toSheet(box) {
    var cloud = document.getElementById('cloud'), p = P();
    if (!cloud || !p || !p.dictSheet) return;
    var n = cloudC, at = null, lang = {code: '', dir: 'ltr'}, d = chunkData(n);
    try { at = cloudFor; } catch (e) {}
    try { lang = {code: LANG.code, dir: LANG.dir}; } catch (e) {}
    // the gloss the cloud was showing, over the entry
    var carry = Array.prototype.filter.call(cloud.children, function (c) {
      return c.matches('.kana, .tr, .voc, .en');
    });
    cloud.hidden = true;
    var held = narrHold();
    sheetN = n;
    sheet = p.dictSheet({box: box, lang: lang, title: d ? d.fa : '', anchor: at, carry: carry,
                         onClose: function (how) {
                           if (cloudC === n && typeof closeCloud === 'function') closeCloud();
                           // (a sheet opened over this one keeps it waiting)
                           if (held && how !== 'again') narrGoOn();
                           // and what hover ⏸ holds goes on after its grace
                           hpRelease();
                         }});
  }
  function openDict(b) {
    var cloud = document.getElementById('cloud');
    if (!cloud || !readerHas()) return;
    var n = cloudC;
    if (!(n >= 0)) return;
    var box = el('div', 'dict m-dict');
    b.setAttribute('aria-expanded', 'true');
    toSheet(box);
    // IS ANYTHING SET UP (a0.8.7): a dictionary, a corpus or a translator; the written entries that ship with Parseh
    // (DICT.ready counts them, the server's `help`) are none, so the line is said at once, as before they came, and
    // the chunk's written block, where it has one, is asked for and put under it (lib/written.js attach, once)
    var ready = false, written = false;
    try { ready = !!(DICT.words || DICT.pairs || (typeof MT === 'object' && MT.ready)); written = !!DICT.ready; } catch (e) {}
    if (ready) {
      var d = chunkData(n);
      dictInto(box, n, d ? d.fa : '');
    } else {
      // nothing to look it up with: said -- in the book's language's name,
      // as a video's cloud says it -- with the way to set one up
      var name = '';
      try { name = (typeof LANG === 'object' && LANG && LANG.name) || ''; } catch (e) {}
      var none = el('div', 'dnone', 'Nothing is set up to look ' + (name ? name : 'these') +
                    ' words up: a dictionary, a corpus of translated sentences or a model. ');
      var to = el('a', '', 'Set any of them up');
      // the app opens this device's own page, never the computer's (lib/appbridge.js strips a link to that)
      to.href = document.documentElement.getAttribute('data-app') ? '/m/settings/reading/' : '/settings/reading-help/';
      none.appendChild(to);
      none.appendChild(document.createTextNode(' — it takes a couple of minutes.'));
      none.setAttribute('data-set-up', '');
      box.appendChild(none);
      var dw = chunkData(n), said = '';
      try { said = (chunkCtx(n) || {}).sentence || ''; } catch (e) {}
      if (written && dw && dw.fa && window.ParsehWritten)
        fetch('__lookup', {method: 'POST', headers: {'Content-Type': 'application/json'},
                           body: JSON.stringify({text: dw.fa, sentence: said})})
          .then(function (r) { return r.json(); }).then(function (j) {
            if (j && j.ok && box.isConnected) ParsehWritten.attach(box, j, typeof LANG === 'object' ? LANG : null, {mt: false});
          }).catch(function () {});
    }
  }
  var dictWatch = null;
  function watchCloud() {
    var cloud = document.getElementById('cloud');
    if (dictWatch || !cloud || !window.MutationObserver) return;
    // filled all at once (textContent emptied, then every line appended):
    // the observer hears it as one batch, after the fill is over
    dictWatch = new MutationObserver(addDict);
    dictWatch.observe(cloud, {childList: true});
    cloud.addEventListener('click', function (e) {
      var b = e.target && e.target.closest ? e.target.closest('.mkdict') : null;
      if (b && cloud.contains(b)) openDict(b);
    });
  }

  /* ---- pause on touch: hover ⏸ (the owner, 2026-09-25 and 2026-09-28;
          TO-DO §4.20 and §7.21) ----
     A video has a switch, hover ⏸ (youtube/lib/player.js): while a gloss
     cloud is open the video waits, and it goes on a third of a second after
     the cloud shuts, so that moving from one phrase to its neighbour does
     not make it stutter.  A book read aloud has the same, in BOTH modes --
     a finger's tap on a word in hover mode or on a chunk nobody glossed
     (the mobile mode), a mouse at rest on a word (the browser mode).  Off
     until it is turned on, remembered on THIS DEVICE only, as the video's
     is (never in lib/prefs.js's KEYS: a touch habit is not a fact about
     the person, and a computer's choice must not flip a phone's).

     WHAT IT HOLDS IS ITS OWN.  hpHeld says "this layer paused the narration
     and owes it back", and it is set only by a pause this layer made of a
     narration it SAW playing.  So a narration the person paused is never
     started by it (nothing is owed), and the audio's own play event -- the
     person pressing play under an open cloud, a headset key -- gives the
     debt up, as the video's onStateChange does.  It sits beside the
     dictionary's sheet without a word between them: narrHold and narrGoOn
     (above) pause only what plays and resume only what THEY paused, hpFire
     resumes only what is paused, and the sheet's close asks hpRelease -- so
     with the cloud's pause standing there is one pause and one resume, the
     resume after the grace.

     THE READER'S OWN OPEN AND CLOSE ARE WRAPPED, not copied: every place
     that opens or shuts the cloud -- the mouse, a tap, a row, the model that
     arrives late -- calls them by their bare names, so the wrapper is
     everything there is to hear.  The narration is paused and started again
     through the reader's own ▶, the button the dock presses, so the loop,
     a chapter's start and the reading place stay the reader's business --
     but with a click that DOES NOT BUBBLE: a pressed ▶ that bubbles reaches
     the page's "a click outside the cloud closes it", and would shut the
     very cloud the tap has just opened (the sheet's narrHold gets away with
     it only because it has hidden the cloud first).

     THE REPEATS OF THE LOOP are the one time a narration is paused and
     still going on: between two, the audio waits in the reader's own timer
     (`waiting`, up to five seconds of silence) -- and that is exactly when a
     word is touched.  Opening a cloud takes the timer, and closing gives it
     back as the reader's own play of that subparagraph.  Continuous mode's
     wait is a tenth of a second and is left alone.

     THE READER'S OWN SHEETS (the browser mode: the cards, the chunk's
     editor, the fold, the LLM gloss, the narration's, the sections', the
     downloads') each record whether the narration was playing and put it
     back themselves.  One standing when the grace ends means the narration
     is theirs now: the debt is dropped and nothing is started -- never a
     narration going on under a sheet, never a fight over who resumes it. */
  var HP_KEY = 'bk_hoverpause';        // the video's is yt_hoverpause
  var HP_GRACE = 350;                  // ms, the video's
  // the video's own string, and its glyph (youtube/lib/player.html); one
  // place to change if a colour font ever draws the glyph on a phone
  var HP_LABEL = 'hover\u00a0⏸';
  var HP_TITLE = 'pause the narration while a gloss is open';
  var hpHeld = false;                  // paused by this layer, and owed back
  var hpGap = false;                   // ...taken out of the loop's wait
  var hpTimer = null, hpBtn = null, hpWrapped = false;

  function hpOn() {
    try { return localStorage.getItem(HP_KEY) === '1'; } catch (e) { return false; }
  }
  function hpSet(on) {
    try { localStorage.setItem(HP_KEY, on ? '1' : '0'); } catch (e) {}
    hpPaint();
  }
  function hpPaint() {
    if (!hpBtn) return;
    var on = hpOn();
    hpBtn.classList.toggle('on', on);
    hpBtn.setAttribute('aria-pressed', String(on));
  }
  function hpAudio() { return document.querySelector('audio'); }
  // the reader's ▶, pressed without the click bubbling (see above)
  function hpPress() {
    var b = document.getElementById('play');
    if (b) b.dispatchEvent(new MouseEvent('click', {bubbles: false, cancelable: true}));
  }
  // a cloud is open (a sheet over it keeps it open, hidden): whoever shuts it
  // asks again
  function hpCloudUp() {
    try { return cloudC >= 0; } catch (e) { return false; }
  }
  // one of the reader's own sheets is over the page.  Each flag on its own,
  // for a reader built before a sheet existed has no such binding.
  function hpOwnSheet() {
    try {
      return !!((typeof ankiOpen !== 'undefined' && ankiOpen) || (typeof chOpen !== 'undefined' && chOpen) ||
                (typeof fdShown !== 'undefined' && fdShown) || (typeof rgShown !== 'undefined' && rgShown) ||
                (typeof narrOpen !== 'undefined' && narrOpen) || (typeof secShown !== 'undefined' && secShown) ||
                (typeof dlOpen !== 'undefined' && dlOpen));
    } catch (e) { return false; }
  }
  // the loop's wait between two repeats: audio paused, playback in a timer
  function hpInGap() {
    try { return loop === true && waiting != null && typeof playSub === 'function'; } catch (e) { return false; }
  }
  // a cloud has just been opened, for a chunk that is new to it
  function hpOpened() {
    clearTimeout(hpTimer); hpTimer = null;
    var a = hpAudio();
    if (!a || !hpOn()) return;
    if (!a.paused) {
      hpPress();
      if (a.paused) { hpHeld = true; hpGap = false; }
      return;
    }
    if (!hpHeld && hpInGap()) {
      clearTimeout(waiting); waiting = null;
      hpHeld = true; hpGap = true;
    }
  }
  // the cloud has been shut (or the sheet over it has gone): the grace runs
  function hpRelease() {
    clearTimeout(hpTimer); hpTimer = null;
    if (hpHeld) hpTimer = setTimeout(hpFire, HP_GRACE);
  }
  // the grace is over
  function hpFire() {
    hpTimer = null;
    if (!hpHeld) return;
    if (hpCloudUp() || (sheet && sheet.open())) return;
    var gap = hpGap, a = hpAudio();
    hpHeld = false; hpGap = false;
    if (hpOwnSheet() || !a || !a.paused) return;
    if (gap) { try { playSub(cur, false); } catch (e) {} }
    else hpPress();
  }
  function hpBuild() {
    if (hpBtn) return;
    var h = header(), row = h && h.querySelector('.hrow');
    if (!row) return;
    hpBtn = el('button', 'm-hoverpause', HP_LABEL);
    hpBtn.id = 'hoverpause';
    hpBtn.type = 'button';
    hpBtn.title = HP_TITLE;
    // a book with no narration has nothing to wait for
    hpBtn.hidden = document.body.classList.contains('noaudio');
    hpBtn.addEventListener('click', function () { hpSet(!hpOn()); });
    // beside the reader's own hover, in both modes, and out of sight there
    // (lib/mobile.css, html.pg-reader): the gear's "Pause while a gloss is
    // open" row is what presses it, and shows whether it is on
    var hm = document.getElementById('hovermode');
    row.insertBefore(hpBtn, hm && hm.parentNode === row ? hm.nextSibling : null);
    hpPaint();
  }
  function hpInstall() {
    if (hpWrapped) return;
    if (typeof window.openCloud !== 'function' || typeof window.closeCloud !== 'function') return;
    hpWrapped = true;
    var open = window.openCloud, shut = window.closeCloud;
    window.openCloud = function () {
      // "new": another chunk than the one showing, and not the reader
      // opening its own cloud again for the same chunk (a late model or
      // dictionary: cloudFor emptied, cloudC still there) -- and a tap on
      // another word straight after one has no close between, so no resume
      var before = null, again = false, after = null;
      try { before = cloudFor; again = cloudC >= 0 && !cloudFor; } catch (e) {}
      var r = open.apply(this, arguments);
      try { after = cloudFor; } catch (e) {}
      if (after && after !== before && !again) hpOpened(); else clearTimeout(hpTimer);
      return r;
    };
    window.closeCloud = function () {
      var r = shut.apply(this, arguments);
      hpRelease();
      return r;
    };
    var a = hpAudio();
    // ANY play this layer did not make gives the debt up: the person's
    if (a) a.addEventListener('play', function () {
      hpHeld = false; hpGap = false;
      clearTimeout(hpTimer); hpTimer = null;
    });
    // the switch turned on or off in another tab of this device
    window.addEventListener('storage', function (e) { if (e.key === HP_KEY || e.key === null) hpPaint(); });
  }

  /* ---- a book with few glosses (the owner, 2026-09-24) ----
     Fewer than half of its chunks with a gloss -- any line of one
     (hasGloss, above: the owner, 2026-09-25) -- and a press on a chunk does
     one of two different things -- the gloss beside it, or the dictionary's
     sheet -- with nothing to say which.  So in such a book, on a phone,
     every chunk that has one is marked (m-gl, in every pass it is drawn in)
     and the page says the book is sparse (m-sparse): lib/mobile.css draws
     the mark.  A book glossed half or more is left exactly as it was, and
     so is the browser mode.

     COUNTED OVER THE WHOLE BOOK, AND MARKED AS EACH CHAPTER ARRIVES.  A book
     of more than one chapter is sent with its first chapter only; the others
     come when they are wanted (lib/tex2html.py, one_chapter_at_a_time).
     Counted on the page, a book glossed from the front -- which is how books
     get glossed -- was judged by its first chapter and never marked, and in
     a book judged sparse a chapter that came later had no mark at all.  So
     the count is the reader's SRC, the whole book's chunks as the .tex holds
     them (every reader since a0.2.0 has it); and whatever chapter comes in
     later is marked as it comes (watchChapters). */
  var glossed = {};                    // the book's glossed chunks, by data-c
  function countGlossed() {
    var g = {}, count = 0, total = 0;
    var src = srcAll();
    if (src) {
      total = src.length;
      for (var i = 0; i < src.length; i++)
        if (srcGlossed(src[i])) { g[i] = 1; count++; }
    } else {
      // a reader with no SRC: the chunks on the page are all it can say
      var rows = document.querySelectorAll('.pass.p2 .row[data-c]');
      total = rows.length;
      Array.prototype.forEach.call(rows, function (r) {
        if (rowGlossed(r)) { g[r.getAttribute('data-c')] = 1; count++; }
      });
    }
    return {glossed: g, sparse: total > 0 && count * 2 < total};
  }
  function markIn(scope) {
    Array.prototype.forEach.call(scope.querySelectorAll('.pass [data-c]'), function (e) {
      if (glossed[e.getAttribute('data-c')]) e.classList.add('m-gl');
    });
  }
  function markGlossed() {
    var root = document.documentElement, on = mobile();
    var got = on ? countGlossed() : {glossed: {}, sparse: false};
    glossed = got.glossed;
    if (root.classList.contains('m-sparse') !== got.sparse) root.classList.toggle('m-sparse', got.sparse);
    Array.prototype.forEach.call(document.querySelectorAll('.m-gl'), function (e) {
      e.classList.remove('m-gl');
    });
    if (got.sparse) markIn(document);
  }
  // a chapter filled in (the reader's fillChapter puts its markup in and
  // takes the section's data-part away): marked before it is drawn
  var chapWatch = null;
  function watchChapters() {
    var main = document.querySelector('main');
    if (chapWatch || !main || !window.MutationObserver ||
        !main.querySelector('section.chapter[data-part]')) return;
    chapWatch = new MutationObserver(function (ms) {
      if (!document.documentElement.classList.contains('m-sparse')) return;
      ms.forEach(function (m) {
        var t = m.target;
        if (t.nodeType === 1 && t.matches('section.chapter') && !t.hasAttribute('data-part')) markIn(t);
      });
    });
    chapWatch.observe(main, {attributes: true, attributeFilter: ['data-part'], subtree: true});
  }

  /* ---- the mode ---- */
  function onMode(m) {
    if (m === 'mobile') { watchCloud(); addDict(); markGlossed(); watchChapters(); return; }
    markGlossed();
  }
  function start() {
    // a mobile page: in the mobile mode parseh.js routes its links (the
    // shelf's ▤ to /m/books/), and in the browser mode it routes nothing
    document.body.setAttribute('data-mobile-page', '');
    // hover ⏸ is in both modes, and its button is in the header before
    // build() watches the groups' controls (a book with no narration hides it)
    hpBuild();
    hpInstall();
    var p = P();
    if (p && p.mode && p.mode.onChange) p.mode.onChange(onMode);
    if (mobile()) onMode('mobile');
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', start);
  else start();

  /* ---- review lane D (C4): THE CONTENTS IN THE APP MODE ----
     The contents (#tocwrap, the reader's own, lib/tex2html.py) is a sheet like the kit's there: Android's back
     closes it (one back, one step), and the focus is inside it while it is open -- on the panel itself, not on the
     filter box, which would raise the keyboard over the list.  Its sizes are lib/mobile.css's (the same lane's
     block); the reader built it, so it is followed here, for every book however old.  The app mode only: on a
     computer nothing of this runs. */
  (function () {
    var html = document.documentElement;
    if (!html.getAttribute('data-app')) return;
    function kit() { return window.Devkit && window.Devkit.pushBack ? window.Devkit : null; }
    function wire() {
      var wrap = document.getElementById('tocwrap'), panel = document.getElementById('tocpanel');
      if (!wrap || !panel || !window.MutationObserver) return;
      var entry = null, opener = null;
      /* review mend (LT1, LT5): the panel is a side sheet beside the text on every form but narrow (the kit narrows
         the column beside what carries data-dk-side-sheet, lib/devkit.js); and its close puts the focus back on what
         opened it -- the bar's ☰ -- as every sheet of the kit does, not on <body>, where TalkBack loses its place */
      panel.setAttribute('data-dk-side-sheet', '');
      function closeIt() { var x = document.getElementById('tocx'); if (x && !wrap.hidden) x.click(); }
      function drawnEl(e) { return e && e.isConnected && e.getClientRects().length ? e : null; }
      function giveBack() {
        var a = document.activeElement;
        if (a && a !== document.body && !wrap.contains(a)) return;
        var to = drawnEl(opener) || drawnEl(document.getElementById('ab-toc')) || drawnEl(document.getElementById('toc'));
        opener = null;
        if (to) try { to.focus({ preventScroll: true }); } catch (e) {}
      }
      function watch() {
        if (wrap.hidden && !entry && opener) giveBack();
        if (!wrap.hidden && !entry) {
          var fn = function () { entry = null; closeIt(); return true; };
          var k = kit();
          entry = k ? { kit: k.pushBack(fn) } : { page: window.ParsehPage && ParsehPage.pushBack ? ParsehPage.pushBack(fn) : null };
          var was = document.activeElement;
          opener = was && was !== document.body && !wrap.contains(was) ? was : null;
          if (!panel.contains(document.activeElement)) {
            panel.setAttribute('tabindex', '-1');
            try { panel.focus({ preventScroll: true }); } catch (e) {}
          }
        } else if (wrap.hidden && entry) {
          var was = entry; entry = null;
          try {
            if (was.kit && kit()) kit().popBack(was.kit);
            else if (was.page && window.ParsehPage && ParsehPage.popBack) ParsehPage.popBack(was.page);
          } catch (e) {}
          giveBack();
        }
      }
      new MutationObserver(watch).observe(wrap, { attributes: true, attributeFilter: ['hidden'] });
      watch();
    }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', wire);
    else wire();
  })();
})();

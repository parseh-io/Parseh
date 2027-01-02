/* SPDX-License-Identifier: GPL-3.0-or-later */
/* THE WORDS DOOR'S PAGES (a0.8.0, lib/wordspage.py, docs/words.md "The door's pages").

   One script for the four pages, each named by its <main>'s or root's data-words-page:
     door    /words/                  which language, glossed in which; a chosen language goes to its pair
     pair    /words/<pair>/           the sentences and the pack (Get them, Build), levels, topics, the placement
                                      test, the settings, + Add a word
     word    /words/<pair>/word/<f>   a word's page (written by the server): Copy into a deck… on each sentence
     study   /words/<pair>/study      the session: the studio's renderer and app.js's bindExercises draw and bind
                                      the exercise; the verdict that counts is the server's (wordgen.judge)

   NOTHING IS DECIDED HERE THAT THE STORE DECIDES.  What is due, which form, how an answer is rated: the server.
   A typed answer is posted as it was typed and judged there (right, typo, near, wrong), so Persian's joiner and
   Arabic's marks are folded once, as the dictionary folds them.  An answer is posted the moment it is known
   (a wrong one when Next or "I was right" says which), and the store writes it at once.

   On the study page app.js has already declared $ and $$ at the top level: everything here lives inside the
   function below, under names of its own. */
(function () {
  'use strict';
  var root = document.querySelector('[data-words-page]');
  if (!root || window.ParsehWords) return;
  var PAGE = root.getAttribute('data-words-page');
  var CODE = root.getAttribute('data-code') || '', GLOSS = root.getAttribute('data-gloss') || '';
  var APP = document.documentElement.hasAttribute('data-app');
  var LANGNAME = root.getAttribute('data-lang-name') || '', GLOSSNAME = root.getAttribute('data-gloss-name') || '';
  var TAP = APP || (window.matchMedia && matchMedia('(pointer: coarse)').matches) ? 'Tap' : 'Click';

  function q(s, r) { return (r || document).querySelector(s); }
  function qa(s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); }
  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return {'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c];
    });
  }
  function el(html) { var t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstChild; }
  function plural(n, w) { return n + ' ' + w + (n === 1 ? '' : 's'); }
  // ONE SIZE FUNCTION with Settings -> Reading help (lib/lookuppage.py SIZE_JS, put in these pages by
  // lib/wordspage.py): the same download is the same number on both pages (the UI review's finding 15)
  function size(n) { return window.ParsehSize(+n || 0); }
  // A DAY AS A PERSON READS IT, "4 Dec 2026", kept on one line (finding 14): never "2026-\n11-02" at 390 px
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  function day(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ''));
    if (!m || !MONTHS[+m[2] - 1]) return '';
    return '<span class="wd-nowrap" data-day="' + m[0] + '">' + (+m[3]) + ' ' + MONTHS[+m[2] - 1] + ' ' + m[1] + '</span>';
  }
  // the phone's layout (the mobile mode, or the app): long cards fold there (finding 17)
  var PHONE = APP || document.documentElement.getAttribute('data-mode') === 'mobile';
  // what is said under a machine's reading of a translator that says nothing of its reliability: the same words as
  // lib/translators.py RELIABILITY_UNKNOWN, for a descriptor of a server that predates the field
  var MACHINE_UNKNOWN = 'A machine made it, and no person checked it.';
  // A WORD THE TRANSLITERATION LINE CANNOT READ (a0.8.3, workstream A): the line keeps one "…" at its place
  // (wordgen.sentence_reading), distinct from the answer's gap (___), and says once what it means, on the sign
  var UNREAD_TITLE = 'A word not read: neither the dictionary nor the analyzer gives its own sound.';
  function markUnread(root) {
    qa('.ex-card-transliteration', root).forEach(function (line) {
      if (q('[data-wd-unread]', line)) return;
      var walk = document.createTreeWalker(line, NodeFilter.SHOW_TEXT), texts = [], n;
      while ((n = walk.nextNode())) if (n.nodeValue.indexOf('…') >= 0) texts.push(n);
      texts.forEach(function (t) {
        var frag = document.createDocumentFragment();
        t.nodeValue.split('…').forEach(function (part, i) {
          if (i) {
            var sign = document.createElement('span');
            sign.className = 'wd-unread';
            sign.setAttribute('data-wd-unread', '');
            sign.title = UNREAD_TITLE;
            sign.textContent = '…';
            frag.appendChild(sign);
          }
          // "…" then a full stop read as four dots under the sign (the phase-2 review's B 21): a thin space apart
          if (part) frag.appendChild(document.createTextNode((i && /^[.,;:!?؟،؛]/.test(part) ? '\u2009' : '') + part));
        });
        t.parentNode.replaceChild(frag, t);
      });
    });
  }
  // THE LINE WORD BY WORD (a0.8.5; docs/words.md "The transliteration
  // line"): the exercise's `line` (wordgen line_view) redraws the card's reading and transliteration lines as words.
  // A word with other readings, or said otherwise, carries a light mark and opens a small sheet over it -- by hover
  // where there is one, by a tap, by Enter or Space; Esc closes it, one is open at a time, it stays inside the screen.
  // A cloze's gap is plain text and opens nothing.  `lineSound`: the line written or spoken, the pair's choice
  // (wordstore `line_sound`), turned by the card's "Written | Spoken" switch where the line has a spoken form.
  var lineSound = 'written', lineNow = null;
  var SOUND_PLACE = {fa: 'everyday speech in Tehran'};
  function lineWordText(w, spoken) {
    if (!spoken || w.s === undefined) return w.t;
    return w.s;
  }
  function wordShare(n, of) {
    var pc = 100 * n / of;
    return (pc > 0 && pc < 0.1 ? 'under 0.1' : pc < 10 ? pc.toFixed(1) : String(Math.round(pc))) + ' %';
  }
  function guessLook(s, text, end) {
    s.setAttribute('data-wd-guess', '');
    var at = end ? text.lastIndexOf(end) : -1;
    if (at > 0) {
      s.textContent = text.slice(0, at);
      var g = document.createElement('span');
      g.className = 'wd-lw-guessed';
      g.textContent = text.slice(at, at + end.length);
      s.appendChild(g);
      if (at + end.length < text.length) s.appendChild(document.createTextNode(text.slice(at + end.length)));
    } else {
      s.classList.add('wd-lw-guessed');
    }
  }
  function drawLines(root, line) {
    if (!root || !line) return;
    lineNow = line;
    var spoken = lineSound === 'spoken';
    [['translit', '.ex-card-transliteration'], ['reading', '.ex-said-reading']].forEach(function (k) {
      var L = line[k[0]];
      if (!L || !L.words) return;
      qa(k[1], root).forEach(function (p) {
        p.textContent = '';
        p.setAttribute('data-wd-line', k[0]);
        p.setAttribute('data-wd-line-sound', spoken && L.spoken ? 'spoken' : 'written');
        var first = true;
        L.words.forEach(function (w) {
          var text = lineWordText(w, spoken && !!L.spoken);
          if (spoken && w.lean) {
            // a word said with the one before (Persian است, -e): its text joins that word's
            return;
          }
          if (!first) p.appendChild(document.createTextNode(' '));
          first = false;
          var s = document.createElement('span');
          s.className = 'wd-lw';
          s.textContent = text;
          if (w.blank) {
            s.setAttribute('data-wd-blank', '');
            p.appendChild(s);
            return;
          }
          // A GUESSED SOUND (a0.8.5, any language: wordgen.mark_guess): drawn lighter, one look for all; where only
          // its end is the guess (Persian's ezafe, kār-e), that end alone, the word as usual
          if (w.guess) guessLook(s, text, w.guess_end);
          // a0.8.5: a sound from a list of sounds (w.from) opens its sheet too, which says whose it is
          var more = (w.alts && w.alts.length) || (w.s !== undefined && w.s !== w.t && !w.lean) || w.full || w.guess || w.from;
          if (more) {
            s.classList.add('wd-lw-more');
            s.setAttribute('role', 'button');
            s.setAttribute('tabindex', '0');
            s.setAttribute('aria-haspopup', 'dialog');
            s.setAttribute('aria-expanded', 'false');
            s.setAttribute('aria-label', text + ': ' + (w.guess ? 'a guess, ' : '') +
              (w.alts && w.alts.length ? 'other readings' : 'how it is said'));
            s.__wd = {w: w, kind: k[0]};
          }
          p.appendChild(s);
        });
      });
    });
    soundSwitch(root, line);
  }
  // THE LINE'S CONTROLS ARE ONE GROUP (a0.8.5, the seven points, point 3: his screenshot, Hide transliterations over the
  // card's label and over the top of Written | Spoken, two heights, two types): the renderer's Hide transliterations
  // (markdown/app/static/app.js, in the card's head) is moved into a group of the head's own, and Written | Spoken is
  // put after it there; words.css gives the group one height and one type, and lets it wrap whole under the label
  function lineGroup(root) {
    qa('.ex-head > .ex-translit-switch', root).forEach(function (hide) {
      var g = el('<span class="wd-line-ctl" role="group" aria-label="The transliteration line"></span>');
      hide.parentNode.insertBefore(g, hide);
      g.appendChild(hide);
    });
  }
  // THE "WRITTEN | SPOKEN" SWITCH, beside Hide transliterations, only where the line has a spoken form
  function soundSwitch(root, line) {
    var has = ['translit', 'reading'].some(function (k) { return line[k] && line[k].spoken; });
    qa('.wd-sound-switch', root).forEach(function (x) { x.remove(); });
    lineGroup(root);
    if (!has) return;
    var lineEl = q('[data-wd-line]', root);
    if (!lineEl) return;
    var sw = el('<span class="wd-sound-switch" role="group" aria-label="The line as written or as spoken">' +
      '<button type="button" data-wd-sound="written">Written</button>' +
      '<button type="button" data-wd-sound="spoken">Spoken</button></span>');
    var place = SOUND_PLACE[CODE.split('.')[0]];
    if (place) sw.title = 'Spoken: ' + place;
    qa('button', sw).forEach(function (b) {
      b.setAttribute('aria-pressed', String(b.getAttribute('data-wd-sound') === lineSound));
      b.addEventListener('click', function () {
        var v = b.getAttribute('data-wd-sound');
        if (v === lineSound) return;
        lineSound = v;
        closeLinePop();
        // every line drawn on the page now (the exercise, the answered line, a solution)
        redrawAllLines();
        postJ('/words/api/settings', pairBody({changes: {line_sound: v}})).then(function () {},
          function (e) { say(e.message, true); });
      });
    });
    var head = q('.wd-line-ctl', root);
    if (!head) {
      // A CARD WITHOUT HIDE TRANSLITERATIONS (Japanese: its line is kana, a reading, and the renderer writes the
      // button only for a transliteration): the same group in the card's head, holding Written | Spoken alone
      var exHead = q('.ex-head', root);
      if (exHead) {
        head = el('<span class="wd-line-ctl" role="group" aria-label="The reading line"></span>');
        var kick = q('.ex-kicker', exHead);
        if (kick) kick.insertAdjacentElement('afterend', head); else exHead.insertBefore(head, exHead.firstChild);
      }
    }
    if (head) head.appendChild(sw);
    else lineEl.insertAdjacentElement('afterend', sw);
  }
  // THE SENTENCE UNDER AN ARABIC LINE DRAWN WITHOUT THE ANALYZER (a0.8.5, the seven points, the Arabic line's page
  // part): said once a visit (the tab's sessionStorage), under the line of the first such card, never beside the
  // line's controls or Another sentence; the server says the line is one (wordgen `bare`)
  var LINE_NOTE_KEY = 'parseh_wd_bare_line_said';
  function lineNote(root, line) {
    qa('[data-wd-line-note]', root).forEach(function (x) { x.remove(); });
    if (!line || !line.bare) return;
    try { if (sessionStorage.getItem(LINE_NOTE_KEY)) return; sessionStorage.setItem(LINE_NOTE_KEY, '1'); } catch (e) {}
    var l = q('[data-wd-line]', root);
    if (!l) return;
    var n = el('<p class="wd-dim wd-line-note" data-wd-line-note></p>');
    n.textContent = 'Arabic is written without its short vowels, so a verb may be another person. Italics are ' +
      'guesses; tap one for its other readings.';
    l.insertAdjacentElement('afterend', n);
  }
  var drawnLines = [];
  function keepLine(root, line) {
    drawnLines = drawnLines.filter(function (x) { return x.root.isConnected && x.root !== root; });
    drawnLines.push({root: root, line: line});
    drawLines(root, line);
  }
  function redrawAllLines() {
    drawnLines = drawnLines.filter(function (x) { return x.root.isConnected; });
    drawnLines.forEach(function (x) { drawLines(x.root, x.line); markUnread(x.root); });
  }
  var linePop = null, linePopFrom = null, linePopTimer = 0, linePopBack = null;
  function closeLinePop(back) {
    clearTimeout(linePopTimer);
    // the back the sheet holds (openLinePop) goes with it, whichever way it closed
    if (linePopBack && window.ParsehPage && ParsehPage.popBack) ParsehPage.popBack(linePopBack);
    linePopBack = null;
    if (linePop) linePop.remove();
    if (linePopFrom) {
      linePopFrom.setAttribute('aria-expanded', 'false');
      if (back) linePopFrom.focus();
    }
    linePop = linePopFrom = null;
  }
  // THE ONE SOURCE MARK (a0.8.5), as lib/parseh.js draws it on the readers' pages: the class .p-src (words.css) and
  // the words "sound from <list>"
  // A CARD'S WORD WHOSE SOUND A LIST OF SOUNDS GAVE (a0.8.5): the one mark after each place the card writes it
  function soundFrom(root, sf) {
    if (!root || !sf || !sf.sound) return;
    qa('.ex-card-transliteration, .ex-card-field.secondary, .ex-said', root).forEach(function (p) {
      if (p.querySelector('.p-src') || p.textContent.indexOf(sf.sound) < 0) return;
      p.appendChild(document.createTextNode(' '));
      p.appendChild(soundMark(sf.name));
    });
  }
  function soundMark(name) {
    var m = document.createElement('span');
    m.className = 'p-src';
    m.textContent = 'sound from ' + (name || 'a list of sounds');
    return m;
  }
  function openLinePop(s) {
    if (linePopFrom === s) return;
    closeLinePop();
    var d = s.__wd, w = d.w;
    var pop = el('<div class="wd-line-pop" role="dialog"></div>');
    pop.id = 'wd-line-pop';
    pop.setAttribute('aria-label', 'The readings of ' + w.t);
    var add = function (cls, text) {
      var p = document.createElement('p');
      p.className = cls;
      p.textContent = text;
      pop.appendChild(p);
      return p;
    };
    add('wd-lp-word', w.t).setAttribute('data-wd-lp-written', '');
    if (w.s !== undefined && w.s !== w.t) {
      var place = SOUND_PLACE[CODE.split('.')[0]];
      add('wd-lp-said', 'Said ' + (w.s || '(with the word before)') + (place ? ', in ' + place : ''))
        .setAttribute('data-wd-lp-spoken', '');
    }
    if (w.full) add('wd-lp-said', 'In full: ' + w.full).setAttribute('data-wd-lp-full', '');
    if (w.guess) add('wd-lp-guess', 'A guess: ' + w.guess).setAttribute('data-wd-lp-guess', '');
    // A SOUND FROM A LIST OF SOUNDS (a0.8.5, lib/soundlist.py): the one mark, and that the list has no meanings
    if (w.from) {
      var fr = add('wd-lp-from', '');
      fr.setAttribute('data-wd-lp-from', '');
      fr.appendChild(soundMark(w.from));
      fr.appendChild(document.createTextNode(' a list of how words are said, with no meanings'));
    }
    if (w.said && w.said !== w.guess) add('wd-lp-how', 'This reading: ' + w.said).setAttribute('data-wd-lp-how', '');
    if (w.alts && w.alts.length) {
      add('wd-lp-h', 'Also read');
      var ul = document.createElement('ul');
      ul.className = 'wd-lp-alts';
      w.alts.forEach(function (a) {
        var li = document.createElement('li');
        li.setAttribute('data-wd-lp-alt', a.sound);
        var b = document.createElement('b');
        b.textContent = a.sound;
        li.appendChild(b);
        var rest = [a.pos, a.meaning].filter(Boolean).join(': ');
        if (rest) li.appendChild(document.createTextNode(' — ' + rest));
        ul.appendChild(li);
      });
      pop.appendChild(ul);
    }
    document.body.appendChild(pop);
    // INSIDE THE SCREEN, at 320 px too: under the word, moved left as far as the screen's right edge asks
    var r = s.getBoundingClientRect(), vw = document.documentElement.clientWidth;
    var width = Math.min(pop.offsetWidth, vw - 16);
    pop.style.maxWidth = (vw - 16) + 'px';
    var left = Math.max(8, Math.min(r.left + window.scrollX, window.scrollX + vw - 8 - width));
    pop.style.left = left + 'px';
    // measured again once placed: a sheet laid out at its first place can come out wider at this one (on the app's
    // phone it ended on the screen's edge, a0.8.5 part C)
    var over = pop.getBoundingClientRect().right - (vw - 8);
    if (over > 0) pop.style.left = Math.max(window.scrollX + 8, left - over) + 'px';
    pop.style.top = (r.bottom + window.scrollY + 6) + 'px';
    s.setAttribute('aria-expanded', 'true');
    s.setAttribute('aria-controls', pop.id);
    pop.addEventListener('mouseenter', function () { clearTimeout(linePopTimer); });
    pop.addEventListener('mouseleave', function () { linePopTimer = setTimeout(closeLinePop, 250); });
    linePop = pop;
    linePopFrom = s;
    // ANDROID'S BACK CLOSES THE READINGS (a0.8.5, the seven points, section 0), as it closes the cloud (cloudBack): on
    // rc1 it left the study page with the sheet open
    if (window.ParsehPage && ParsehPage.pushBack) {
      linePopBack = ParsehPage.pushBack(function () { linePopBack = null; closeLinePop(); return true; });
    }
  }
  var HOVER = window.matchMedia && window.matchMedia('(hover: hover) and (pointer: fine)').matches;
  document.addEventListener('click', function (e) {
    var s = e.target.closest && e.target.closest('.wd-lw-more');
    if (s && s.__wd) {
      e.preventDefault();
      if (linePopFrom === s && !HOVER) closeLinePop(); else openLinePop(s);
      return;
    }
    if (linePop && !(e.target.closest && e.target.closest('.wd-line-pop'))) closeLinePop();
  });
  document.addEventListener('keydown', function (e) {
    var s = e.target.closest && e.target.closest('.wd-lw-more');
    if (s && s.__wd && (e.key === 'Enter' || e.key === ' ')) {
      // the word's own key: never the study page's Enter (Check) as well
      e.preventDefault();
      e.stopPropagation();
      if (linePopFrom === s) closeLinePop(); else openLinePop(s);
      return;
    }
    if (e.key === 'Escape' && linePop) {
      e.stopPropagation();
      closeLinePop(true);
    }
  }, true);
  if (HOVER) {
    document.addEventListener('mouseover', function (e) {
      var s = e.target.closest && e.target.closest('.wd-lw-more');
      if (s && s.__wd) { clearTimeout(linePopTimer); openLinePop(s); }
    });
    document.addEventListener('mouseout', function (e) {
      var s = e.target.closest && e.target.closest('.wd-lw-more');
      if (s && s === linePopFrom && !(e.relatedTarget && e.relatedTarget.closest && e.relatedTarget.closest('.wd-line-pop')))
        linePopTimer = setTimeout(closeLinePop, 250);
    });
  }
  function answer(r) {
    return r.json().catch(function () { return {}; }).then(function (d) {
      if (!r.ok || d.ok === false) {
        var e = new Error(d.error || ('the computer answered ' + r.status));
        e.status = r.status; e.data = d;
        throw e;
      }
      return d;
    }, function () { throw new Error('the computer cannot be reached'); });
  }
  function getJ(url) { return fetch(url, {credentials: 'same-origin'}).then(answer); }
  function postJ(url, body, signal) {
    return fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                       body: JSON.stringify(body || {}), signal: signal}).then(answer);
  }
  function pairQ() { return 'code=' + encodeURIComponent(CODE) + '&gloss=' + encodeURIComponent(GLOSS); }
  function pairBody(o) { o = o || {}; o.code = CODE; o.gloss = GLOSS; return o; }
  function pairHref(code, gloss) { return '/words/' + code + '-' + gloss + '/'; }
  /* A SENTENCE OF HIS (a0.8.5, point 6; lib/wordsentences.py): its ⓘ offers Edit… (his own page, back to the study
     page) in place of Bad sentence -- a sentence he wrote is mended, not flagged */
  function minePair() { var m = /^\/words\/[^/]+/.exec(location.pathname); return m ? m[0] : ''; }
  function mineAct(r) {
    var o = (r && r.origin) || {};
    if (o.source !== 'mine' || !o.mine || !minePair()) return null;
    return {label: 'Edit…', attr: 'data-wd-mine-edit', run: function () {
      location.href = minePair() + '/sentences/' + encodeURIComponent(o.mine) + '?from=study';
    }};
  }

  /* A LINE THAT SAYS WHAT JUST HAPPENED, at the foot of the screen -- and never over a button: with a sheet
     open it is the sheet's own status line, over its buttons (a toast at the foot of a phone lay on the
     sheet's three), and on the study page it stands above the answer bar (--wd-bar-b, liftAbove). */
  var toastEl = null, toastT = 0;
  function say(text, bad) {
    if (!toastEl) {
      toastEl = el('<div class="wd-toast" role="status" aria-live="polite"></div>');
    }
    var home = sheetOpen ? q('.wd-sheet', sheetOpen) : document.body;
    if (toastEl.parentNode !== home) {
      if (sheetOpen) home.insertBefore(toastEl, q('.wd-sheet-acts', sheetOpen)); else home.appendChild(toastEl);
    }
    toastEl.classList.toggle('wd-in-sheet', !!sheetOpen);
    toastEl.textContent = text;
    toastEl.classList.toggle('wd-bad', !!bad);
    toastEl.hidden = false;
    clearTimeout(toastT);
    toastT = setTimeout(function () { toastEl.hidden = true; }, bad ? 6000 : 3500);
  }

  // A TYPED FIELD ON A PHONE: no correction, no capital, no suggestion, no spelling check -- a keyboard that
  // "corrects" a word being learned makes a right answer wrong (the specification, "Typed answers")
  function plainField(i, keep) {
    i.setAttribute('autocorrect', 'off');
    i.setAttribute('autocapitalize', 'off');
    i.setAttribute('autocomplete', 'off');
    i.setAttribute('spellcheck', 'false');
    // the field is brought above the keyboard, which the shell already resizes the page for; with `keep` (the
    // exercise on the study page), the sentence above the field stays in view with it (bringUp)
    function up() {
      setTimeout(function () {
        try { if (keep) bringUp(i, keep); else i.scrollIntoView({block: 'center', behavior: 'smooth'}); } catch (e) {}
      }, 250);
    }
    i.addEventListener('focus', up);
    // and again when the keyboard has come up after the focus, the page now shorter (liftAbove's keyboard())
    i.addEventListener('wd-keyboard', up);
    return i;
  }
  /* THE SENTENCE STAYS IN VIEW ABOVE THE KEYBOARD (the specification, "Typed answers" on a phone): the band a
     person sees is the page the keyboard left, less the sticky bar at the top and the fixed answer bar at the
     foot (mobile.css).  When the exercise's top -- its sentence -- and the field fit in that band together, the
     sentence is put at its top; when they do not, the field sits just above the answer bar and as much of the
     sentence as fits shows above it.  Centring the field alone pushed a full sentence's prompt off the top. */
  function bringUp(i, keep) {
    if (i.disabled || i.readOnly) return;            // answered meanwhile: the verdict has its own place (verdictInView)
    var vv = window.visualViewport, top = vv ? vv.offsetTop : 0, bottom = top + (vv ? vv.height : innerHeight);
    top = Math.max(top, roofOf());
    qa('.dk-answerbar').forEach(function (b) {
      var r = b.getBoundingClientRect();
      // (held sideways it is a column at the side, and no floor)
      if (getComputedStyle(b).position === 'fixed' && r.height && r.left < innerWidth / 2) bottom = Math.min(bottom, r.top);
    });
    var f = i.getBoundingClientRect(), k = keep.getBoundingClientRect();
    if (k.top >= top && f.bottom <= bottom) return;            // both seen already: nothing moves
    var dy = f.bottom - k.top + 12 <= bottom - top ? k.top - top - 6 : f.bottom - bottom + 6;
    window.scrollBy(0, dy);
  }

  /* WHERE WHAT IS READ BEGINS: under the page's own bar, or the app's (lib/appbar.js: .dk-bar, its height in --dk-bar-h),
     whichever stands at the top; and, where the bar is away (held sideways, with the keyboard up), under Android's clock */
  function roofOf() {
    var de = document.documentElement, cs = getComputedStyle(de), app = de.classList.contains('ab');
    var bar = app ? parseFloat(cs.getPropertyValue('--dk-bar-h')) || 0 : 0;
    // (--dk-safe-t, lib/devkit.css, is still written as a max() of two lengths here)
    var clock = (cs.getPropertyValue('--dk-safe-t').match(/[\d.]+(?=px)/g) || []).map(Number);
    var roof = Math.max.apply(null, clock.concat(bar));
    qa('.m-topbar, .topbar, .dk-bar').forEach(function (t) {
      var at = getComputedStyle(t), r = t.getBoundingClientRect();
      if ((at.position === 'sticky' || at.position === 'fixed') && r.height && r.top <= 1) roof = Math.max(roof, r.bottom);
    });
    return roof;
  }

  /* ---------------------------------------------------------------- the sheet
     One sheet for every question the door asks: a box over the page on a computer, from the foot on a phone
     (lib/words.css).  Escape and the backdrop close it, and the focus goes back to what opened it (a sheet that
     replaces a sheet keeps the first one's opener). */
  var sheetOpen = null, sheetFrom = null, sheetBack = null;
  function sheet(title, content, actions) {
    var from = sheetOpen ? sheetFrom : document.activeElement;
    closeSheet();
    sheetFrom = from;
    var back = el('<div class="wd-sheet-back"><div class="wd-sheet" role="dialog" aria-modal="true">' +
      '<div class="wd-sheet-head"><h2></h2><button type="button" class="wd-x" aria-label="Close">&times;</button></div>' +
      '<div class="wd-sheet-body"></div><div class="wd-sheet-acts"></div></div></div>');
    q('h2', back).textContent = title;
    var body = q('.wd-sheet-body', back);
    if (typeof content === 'string') body.innerHTML = content; else if (content) body.appendChild(content);
    var acts = q('.wd-sheet-acts', back);
    (actions || []).forEach(function (a) {
      var b = el('<button type="button" class="wd-btn' + (a.primary ? ' wd-primary' : '') + '"></button>');
      b.textContent = a.label;
      if (a.attr) b.setAttribute(a.attr, '');
      b.addEventListener('click', function () { a.run(b); });
      acts.appendChild(b);
    });
    back.addEventListener('click', function (e) { if (e.target === back) closeSheet(); });
    q('.wd-x', back).addEventListener('click', closeSheet);
    document.body.appendChild(back);
    sheetOpen = back;
    // ANDROID'S BACK CLOSES THE SHEET (a0.8.5, the seven points, section 0): as the cloud and Your words' sheets
    // (lib/wordlist.js) do; without it the back left the page with the sheet open
    if (window.ParsehPage && ParsehPage.pushBack) {
      sheetBack = ParsehPage.pushBack(function () { sheetBack = null; closeSheet(); return true; });
    }
    var f = q('input, select, textarea, .wd-primary', back);
    if (f) setTimeout(function () { f.focus(); }, 30);
    return {el: back, body: body, acts: acts, close: closeSheet};
  }
  function closeSheet() {
    if (sheetBack && window.ParsehPage && ParsehPage.popBack) ParsehPage.popBack(sheetBack);
    sheetBack = null;
    if (sheetOpen) {
      // a line said in the sheet outlives it, at the foot of the page
      if (toastEl && sheetOpen.contains(toastEl)) {
        document.body.appendChild(toastEl);
        toastEl.classList.remove('wd-in-sheet');
      }
      sheetOpen.remove(); sheetOpen = null;
      var back = sheetFrom;
      sheetFrom = null;
      if (back && back !== document.body && back.isConnected && back.offsetParent !== null) {
        try { back.focus({preventScroll: true}); } catch (e) {}
      }
    }
  }
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && sheetOpen) { closeSheet(); e.preventDefault(); } });

  /* YOUR WORDS' SCRIPT (lib/wordlist.js, a0.8.4): the pair's page and a word's page load it; a page that has not (the
     study page) gets it here when Add a word or "Reset this pair…" asks for it */
  var wordListP = null;
  function wordList() {
    if (window.ParsehWordList) return Promise.resolve(window.ParsehWordList);
    if (!wordListP) wordListP = new Promise(function (ok, bad) {
      if (!document.querySelector('link[href="/words/lib/wordlist.css"]')) {
        var l = document.createElement('link'); l.rel = 'stylesheet'; l.href = '/words/lib/wordlist.css'; document.head.appendChild(l);
      }
      var sc = document.createElement('script');
      sc.src = '/words/lib/wordlist.js';
      sc.onload = function () { if (window.ParsehWordList) ok(window.ParsehWordList); else bad(new Error('Your words did not load.')); };
      sc.onerror = function () { wordListP = null; bad(new Error('Your words did not load.')); };
      document.head.appendChild(sc);
    });
    return wordListP;
  }

  /* ---------------------------------------------------------------- + Add a word
     The learner types the word, or its meaning; the door says what it found, its translations as chips; a tap
     on one (or a meaning of their own) adds it, with a sentence of their own if they like.  Several in a row:
     after each the field is empty again.  A word already studied is not added twice: its review comes forward. */
  /* "IN THE DICTIONARY", ONE PRESS AWAY (a0.8.5, the meanings brief H, "everywhere else the door shows a word's
     meaning"): a word's block folded behind its own summary, asked of the pack when first opened -- Add a word's
     found words, the match's other rows after it is answered.  Nothing when the pack keeps no entries for the word
     (a pack built before a0.8.5): the summary goes. */
  function dictsFold(key, label) {
    var d = el('<details class="wd-dicts-fold" data-wd-dicts-fold><summary></summary></details>');
    d.setAttribute('data-key', key);
    q('summary', d).appendChild(label);
    var asked = false;
    d.addEventListener('toggle', function () {
      if (!d.open || asked) return;
      asked = true;
      getJ('/words/api/entries?' + pairQ() + '&key=' + encodeURIComponent(key)).then(function (r) {
        if (r.html) d.appendChild(el(r.html));
        else d.appendChild(el('<p class="wd-dim">The dictionary has no entry for this word in the practice pack.</p>'));
      }, function (e) { d.appendChild(el('<p class="wd-warn"></p>')).textContent = e.message; });
    });
    return d;
  }
  /* `prefill`: a word, looked up at once; or {word, chunk: {src, dst}, title, added} -- a word of a book or a video, its chunk
     offered as the person's own sentence, and `added()` in place of a new search once it is in. */
  function addWord(after, prefill) {
    var given = prefill && typeof prefill === 'object' ? prefill : null, chunk = given && given.chunk;
    if (given) prefill = given.word;
    var box = el('<div class="wd-add"><label class="wd-lab">A word in <span data-l></span>, or its meaning in ' +
      '<span data-g></span><span class="wd-row"><input type="text" class="wd-in" data-add-q maxlength="200" dir="auto">' +
      '<button type="button" class="wd-btn wd-primary" data-add-look>Look it up</button></span></label>' +
      '<div class="wd-add-set" data-add-set hidden></div><div data-add-found></div>' +
      // A SENTENCE OF YOUR OWN (a0.8.5, point 6): its own page, back here after Save or Cancel
      '<p class="wd-dim wd-add-sentence" data-wd-add-sentence-line hidden>Or <a data-wd-add-sentence href="#">add a ' +
      'sentence of your own…</a>, with its translation.</p></div>');
    if (minePair()) {
      var asl = q('[data-wd-add-sentence-line]', box);
      q('a', asl).href = minePair() + '/sentences/new' + (/\/study\b/.test(location.pathname) ? '?from=study' : '') +
        (chunk ? '?src=' + encodeURIComponent(chunk.src) + '&dst=' + encodeURIComponent(chunk.dst) : '');
      if (chunk) q('a', asl).textContent = 'make this chunk a sentence of your own…';
      asl.hidden = false;
    }
    q('[data-l]', box).textContent = LANGNAME || CODE;
    q('[data-g]', box).textContent = GLOSSNAME || GLOSS;
    var input = plainField(q('[data-add-q]', box)), found = q('[data-add-found]', box);
    if (chunk) {
      var cb = el('<p class="wd-note wd-add-chunk" data-wd-add-chunk><span class="wd-dim">In </span><b dir="auto"></b><span class="wd-dim">:</span> ' +
        '<span data-chunk-src dir="auto"></span> <span class="wd-dim" data-chunk-dst dir="auto"></span></p>');
      q('b', cb).textContent = given.title || 'your text';
      q('[data-chunk-src]', cb).textContent = chunk.src;
      q('[data-chunk-src]', cb).setAttribute('lang', CODE.split('.')[0]);
      q('[data-chunk-dst]', cb).textContent = chunk.dst;
      box.insertBefore(cb, box.firstChild);
    }
    var s = sheet('Add a word', box, [{label: given ? 'Back to the list' : 'Done', run: function () { closeSheet(); if (after) after(); }}]);
    /* PUT IT IN A SET (a0.8.4, docs/words.md "Sets of your own"): "none", the sets, "New set…"; with a set chosen the
       word waits in the set, not in the session -- "It comes when you study Colours" */
    var setBox = q('[data-add-set]', box), chooser = null;
    wordList().then(function (WL) {
      return WL.setsOf(CODE, GLOSS).then(function (d) {
        chooser = WL.setChooser(CODE, GLOSS, d.sets || [], {});
        var says = el('<p class="wd-dim wd-add-set-says" data-add-set-says role="status"></p>');
        function said() {
          var name = chooser.name();
          says.textContent = name ? 'It comes when you study ' + name + '.' : 'It comes first in your next session.';
        }
        chooser.select.addEventListener('change', said);
        setBox.appendChild(chooser.el);
        setBox.appendChild(says);
        said();
        setBox.hidden = false;
      });
    }).catch(function () { /* Add a word stands without it */ });
    function look() {
      var text = input.value.trim();
      if (!text) { input.focus(); return; }
      found.innerHTML = '<p class="wd-dim">Looking&hellip;</p>';
      postJ('/words/api/add', pairBody({text: text})).then(function (r) { drawFound(text, r); },
        function (e) { found.innerHTML = '<p class="wd-warn"></p>'; q('p', found).textContent = e.message; });
    }
    q('[data-add-look]', box).addEventListener('click', look);
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); look(); } });
    // opened from a word's cloud on the study page (a0.8.1, workstream 5): that word, looked up at once
    if (prefill) { input.value = prefill; look(); }

    function drawFound(text, r) {
      found.textContent = '';
      var list = r.found || [];
      list.forEach(function (w) { found.appendChild(candidate(w.head, w, list.length > 1)); });
      // the dictionary's senses, for a word the pack does not have
      if (!list.length) {
        var dict = (r.dictionary || [])[0];
        found.appendChild(candidate(dict ? dict.headword || text : text,
          {meanings: (dict ? dict.senses : []).map(function (x) { return {shown: x}; }), unknown: !dict}, false));
      }
    }
    function candidate(head, w, several) {
      var c = el('<div class="wd-cand"><p class="wd-cand-head"><b dir="auto"></b> <span class="wd-dim"></span></p>' +
        '<div class="wd-chips" role="group" aria-label="its meanings"></div>' +
        '<label class="wd-lab">Or the meaning you met it in<input type="text" class="wd-in" data-own maxlength="300" dir="auto"></label>' +
        '<label class="wd-lab">A sentence of your own (if you like)<input type="text" class="wd-in" data-sent maxlength="400" dir="auto"></label>' +
        '<p class="wd-row"><button type="button" class="wd-btn wd-primary" data-add-go>Add</button></p></div>');
      q('b', c).textContent = head;
      q('b', c).setAttribute('lang', CODE.split('.')[0]);
      var bits = [];
      if (w.level) bits.push('level ' + w.level);
      if (w.sentences != null) bits.push(plural(w.sentences, 'sentence'));
      if (w.unknown) bits.push('not in the door’s list: it becomes a card from what you type');
      if (w.by === 'meaning') bits.push('found by its meaning');
      q('.wd-dim', c).textContent = bits.join(' · ');
      var chips = q('.wd-chips', c), chosen = '';
      (w.meanings || []).slice(0, 12).forEach(function (m) {
        var b = el('<button type="button" class="wd-chip" aria-pressed="false" dir="auto"></button>');
        b.textContent = m.shown || m.trans;
        b.addEventListener('click', function () {
          chosen = b.textContent;
          qa('.wd-chip', chips).forEach(function (x) { x.setAttribute('aria-pressed', String(x === b)); });
        });
        chips.appendChild(b);
      });
      if (!chips.children.length) chips.remove();
      if (w.key && w.entries) {
        var lab = el('<span>In the dictionary</span>');
        q('.wd-cand-head', c).insertAdjacentElement('afterend', dictsFold(w.key, lab));
      }
      plainField(q('[data-own]', c));
      plainField(q('[data-sent]', c));
      if (chunk) {
        q('[data-sent]', c).value = chunk.src.slice(0, 400);
        // a chunk that is the word alone: its gloss is the word's meaning there
        if (bare(chunk.src) === bare(head) && !q('[data-own]', c).value) q('[data-own]', c).value = chunk.dst.slice(0, 300);
      }
      if (w.studying && w.unit) {
        q('[data-add-go]', c).replaceWith(already(w.unit, w.waiting));
        return c;
      }
      q('[data-add-go]', c).addEventListener('click', function () {
        var typed = q('[data-own]', c).value.trim(), meaning = typed || chosen;
        if (!meaning) { say(TAP + ' a meaning, or type the one you met it in.', true); return; }
        var sent = q('[data-sent]', c).value.trim();
        if (chooser && chooser.select.value) {
          // in a set: the word waits there (a pack word only grouped, a word of one's own with its meaning)
          chooser.value().then(function (sid) {
            return postJ('/words/api/set-put', pairBody({id: sid, word: head, meaning: meaning, own: !!typed, sentence: sent}));
          }).then(function (r) {
            say(r.state === 'already' ? head + ' is in “' + r.name + '” already.' : 'Put in “' + r.name + '”: ' + head +
              ' comes when you study “' + r.name + '”.');
            reset();
          }, function (e) { say(e.message, true); });
          return;
        }
        // own: the meaning is the learner's, typed, and the ⓘ sheet names it as theirs
        postJ('/words/api/add-confirm', pairBody({word: head, meaning: meaning, own: !!typed,
                                                  sentence: q('[data-sent]', c).value.trim()}))
          .then(function (r) {
            if (r.state === 'already') {
              // found by another road (the dictionary, a meaning): the same answer as a word the list knew
              q('[data-add-go]', c).replaceWith(already(r.key, r.waiting));
              return;
            }
            say('Added: ' + head + ' — it comes first in the next session.');
            reset();
          }, function (e) { say(e.message, true); });
      });
      if (!several) setTimeout(function () { var b = q('.wd-chip', c); if (b) b.focus(); }, 30);
      return c;
    }
    /* A WORD ALREADY BEING STUDIED is not added twice: the door says so and offers to bring its next review
       forward (the specification, "What happens to an added word") -- whichever road found it.  A word added and
       not yet shown has no review to bring: it is first in the next session already, and the note says that. */
    function already(unit, waiting) {
      if (waiting) return el('<p class="wd-note" data-already>You added this word already: it comes first in the next session.</p>');
      var p = el('<p class="wd-note" data-already>You are already studying this word. <button type="button" class="wd-btn" data-bring>Bring its next review forward</button></p>');
      q('[data-bring]', p).addEventListener('click', function () {
        postJ('/words/api/bring-forward', pairBody({unit: unit})).then(function (r) {
          say(r.moved === false ? 'It comes first in the next session already.' : 'Its next review is now.');
          reset();
        }, function (e) { say(e.message, true); });
      });
      return p;
    }
    function bare(x) { return String(x || '').replace(/^[\s\p{P}]+|[\s\p{P}]+$/gu, '').toLowerCase(); }
    function reset() {
      if (given && given.added) { var go = given.added; given = null; go(); return; }
      input.value = ''; found.textContent = ''; input.focus();
    }
    return s;
  }
  qa('[data-wd-add]').forEach(function (b) { b.addEventListener('click', function () { addWord(PAGE === 'pair' ? draw : null); }); });
  // a word sent from another page (a0.8.7: a chunk of a text, lib/texts.js): /words/<pair>/#add=<the word>, looked up at once
  (function () {
    var m = /(?:^|[#&])add=([^&]*)/.exec(location.hash);
    if (!m || PAGE !== 'pair') return;
    var w = ''; try { w = decodeURIComponent(m[1]).trim(); } catch (e) {}
    history.replaceState(null, '', location.pathname + location.search);
    if (w) addWord(draw, w.slice(0, 200));
  })();

  /* ---------------------------------------------------------------- Copy into a deck…
     A generated exercise into an ordinary deck of the Exercises door, its origin in its footnotes: a deck of
     the learner's choice, by default one named for Words in this language (made when it is not there).
     (Named "Keep this one" before a0.8.0's review: two buttons of the ⓘ sheet began with "Keep".) */
  function keepIt(what) {
    getJ('/words/api/decks?' + pairQ()).then(function (d) {
      var box = el('<div><p>A copy goes into a deck of the Exercises door, with where it came from; from there it is ' +
        'studied, edited and exported like any exercise of yours.</p><label class="wd-lab">The deck' +
        '<select class="wd-in" data-deck></select></label></div>');
      var sel = q('[data-deck]', box);
      var mine = d.decks.filter(function (x) { return x.name === d.default; });
      if (!mine.length) sel.appendChild(new Option('A new deck: ' + d.default, ''));
      d.decks.forEach(function (x) { sel.appendChild(new Option(x.name, x.folder + '/' + x.slug)); });
      if (mine.length) sel.value = mine[0].folder + '/' + mine[0].slug;
      sheet('Copy into a deck', box, [{label: 'Copy it', primary: true, attr: 'data-keep-go', run: function (b) {
        b.disabled = true;
        var body = pairBody({});
        Object.keys(what).forEach(function (k) { body[k] = what[k]; });
        if (sel.value) { var p = sel.value.split('/'); body.folder = p[0]; body.slug = p[1]; } else body.name = d.default;
        postJ('/words/api/keep', body).then(function (r) {
          closeSheet();
          say(r.state === 'already' ? 'It is in ' + r.deck.name + ' already.' : 'Copied into ' + r.deck.name + '.');
        }, function (e) { b.disabled = false; say(e.message, true); });
      }}]);
    }, function (e) { say(e.message, true); });
  }

  /* ---------------------------------------------------------------- the origin, in plain words */
  /* A DATE AS THE LEARNER READS IT EVERYWHERE IN WORDS (a0.8.5, the UI review E4; lib/wordlist.js dayOf, daysAgo and
     lib/wordspage.py when_said): "today", "yesterday", "3 days ago", else "17 Nov", the year only when it is not this
     one.  The note's "Added by you on 2026-12-15" (lib/wordgen.py writes it so) is said that way too. */
  function whenSaid(iso) {
    var m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(iso || ''));
    if (!m) return String(iso || '');
    var d = new Date(+m[1], +m[2] - 1, +m[3]), t = new Date(); t.setHours(0, 0, 0, 0);
    var k = Math.round((t - d) / 864e5);
    if (k === 0) return 'today';
    if (k === 1) return 'yesterday';
    if (k > 1 && k < 14) return k + ' days ago';
    return 'on ' + d.getDate() + ' ' + MONTHS[d.getMonth()] + (d.getFullYear() !== t.getFullYear() ? ' ' + d.getFullYear() : '');
  }
  function datesSaid(text) {
    return String(text).replace(/\bAdded by you on (\d{4}-\d{2}-\d{2})(?:[T ][\d:.]+Z?)?/g, function (_, d) { return 'Added by you ' + whenSaid(d); });
  }
  function originHtml(o, extra) {
    o = o || {};
    var h = '<p>' + esc(datesSaid(o.says || 'Where this came from is not known.')) + '</p>';
    var tt = (o.tatoeba || []).filter(function (t) { return t && /^\d+$/.test(String(t.no)); });
    if (tt.length) {
      h += '<p>Tatoeba ' + tt.map(function (t) {
        return '<a href="https://tatoeba.org/sentences/show/' + t.no + '" target="_blank" rel="noopener">#' + t.no + '</a>' +
          // null: the corpus did not keep this author (a middle sentence fetched before it did); '': Tatoeba names nobody
          (t.by ? ' by ' + esc(t.by) : t.by === null ? ' by an author not known to this copy of the sentences' : '') +
          (t.lang ? ' (' + esc(t.name || t.lang) + ')' : '');
      }).join(', ') + '. Licence: ' + esc(o.licence || 'CC BY 2.0 FR') + '.</p>';
    } else if (o.licence && o.source !== 'pictogram') {
      // ANOTHER COLLECTION'S SENTENCE (lib/outside/): with no translation, or a pair a person translated outside
      // Tatoeba -- its credit, its links (a story's both sides) and its paper, as the collection asks
      var credited = o.source === 'solo' || (o.collection && o.collection !== 'tatoeba');
      if (credited) {
        // (each link says what it opens, never the address itself: a commit's address is wider than a phone)
        var link = function (u, say) { return /^https?:\/\//.test(u || '') ? ' <a href="' + esc(u) + '" title="' + esc(u) +
          '" target="_blank" rel="noopener" data-credit-link>' + say + '</a>.' : ''; };
        // A TITLE IN ITS OWN DIRECTION (the phase-2 review's B 30): an Arabic article's title inside the English
        // credit, its words and its "25" were reordered across the line and its quotation marks swapped ends; each
        // quoted title is isolated, the marks outside it
        var cr = esc(o.credit || o.name || '').replace(/“([^”]*)”/g, '“<bdi dir="auto">$1</bdi>”');
        h += '<p data-credit="' + esc(o.collection || '') + '">' + cr + '.' +
          link(o.link, o.link_other ? 'The text' : 'Where it comes from') + link(o.link_other, 'Its translation') +
          (o.cite ? ' ' + esc(o.cite) + '.' : '') + '</p>';
      }
      // the licence once: a collection's credit that already names it (Global Storybooks' "…, CC BY 3.0") is not
      // followed by a line saying it again
      if (!(credited && o.credit && String(o.credit).indexOf(o.licence) >= 0)) h += '<p>Licence: ' + esc(o.licence) + '.</p>';
    }
    if (o.via) h += '<p>Through ' + esc(o.via_name || o.via) + (o.mid ? ': <span dir="auto">“' + esc(o.mid) + '”</span>' : '') +
      '. Two hops can drift: gender, formal and informal address, an ambiguous middle sentence.</p>';
    if (o.book) h += '<p>From ' + (o.kind === 'book' || o.kind === 'video' ? 'the ' + o.kind + ' ' : '') +
      // a book's chunk number is not said (a0.8.5's look-and-use review): a learner does not know it
      esc(o.book) + (o.place && o.kind !== 'book' ? ', ' + esc(o.place) : '') + '.</p>';
    if (o.entry) h += '<p>Wiktionary’s entry ' + '<a href="https://en.wiktionary.org/wiki/' + encodeURIComponent(o.entry) +
      '" target="_blank" rel="noopener">' + esc(o.entry) + '</a>, under CC BY-SA.</p>';
    // THE PICTOGRAM'S CREDIT IN PLAIN WORDS, its licence once: ARASAAC's own credit line ("Pictograms author: …
    // License: CC (BY-NC-SA) …") stays word for word in the exercise's Note and in a deck it is copied into
    if (o.pictogram) h += '<p class="wd-credit" data-wd-pict-credit>The pictogram is by Sergio Palao, from ARASAAC ' +
      '(arasaac.org), owned by the Government of Aragon (Spain). Licence: ' + esc(o.pictogram.licence || 'CC BY-NC-SA 4.0') + '.</p>';
    if (o.added && !/^Added by you/.test(o.says || '')) h += '<p>Added by you ' + esc(whenSaid(o.added)) + '.</p>';
    return h + (extra || '');
  }

  /* WHAT THE LAST LAUNCH KNEW (a0.8.0, lib/lastknown.py): in the app mode the server writes the door's languages and
     a pair's state as it last gave them into the page; they are drawn at once -- faded, and a pair's not tappable,
     since a tap there would act on them -- and this launch's answer is drawn in their place when it comes. */
  var KNOWN = (function () {
    try { return JSON.parse(q('#parseh-last-known').textContent) || {}; } catch (e) { return {}; }
  })();
  function known(key) { var k = KNOWN[key]; KNOWN = {}; return k && k.answer; }      // the first drawing only
  function faded(on) {
    // (data-was-known: on a device the list stays in sight from here until it is in order, lib/appholds.py waiting)
    if (on) { root.setAttribute('data-last-known', ''); root.setAttribute('data-was-known', ''); } else root.removeAttribute('data-last-known');
    if (PAGE === 'pair') root.inert = on;
  }

  /* ================================================================ the door */
  var WHY = root.getAttribute('data-why') || '', WANT = root.getAttribute('data-want') || '';
  function door() {
    var drawn;
    getJ('/words/api/overview').then(drawn = function (d, stale) {
      faded(!!stale);
      var want = null;
      try { want = window.Parseh && Parseh.lang && Parseh.lang.get(); } catch (e) {}
      var rows = d.languages, pick = rows.filter(function (L) { return L.code === want; })[0];
      // THE STORED LANGUAGE GOES TO ITS PAIR AT ONCE -- never to one language twice (an overview the last launch
      // kept, from before a0.8.1, may still say so), and not when the address was refused (WHY): that would send
      // the learner back to where they could not stay
      if (pick && pick.glossed === pick.code) pick = null;
      if (pick && !WHY && !/[?&]all\b/.test(location.search)) { location.replace(pairHref(pick.key, pick.glossed)); return; }
      var h = '<ul class="wd-langs">';
      rows.forEach(function (L) {
        // THE TWO NAMES APART in every layout (finding 2): the phone's row is a flex box, where the space between
        // them is lost; the English name has its own margin.  On a device the row says what is here for the pair
        // (lib/wordspage.py overview "here"): its pack, or the paired computer that offers one
        var hs = L.here || null, said = '';
        // A PACK BUILT BY OLDER RULES, OR BEHIND ITS COMPUTER, is said on the hub too (the phase-2 review's A 4), with
        // what brings it up to date: built again here, the next sync, or its computer building it again
        if (hs && hs.behind) said = '<span class="wd-hubstate wd-hubwarn" data-hub-state="behind">' +
          (hs.behind === 'sync' ? 'pack behind: the next sync brings it up to date' :
           hs.behind === 'maker' ? 'pack behind: its computer builds it again' : 'pack behind: build it again') + '</span>';
        else if (hs && hs.pack) said = '<span class="wd-hubstate" data-hub-state="pack">practice pack here</span>';
        else if (hs && hs.offered) said = '<span class="wd-hubstate" data-hub-state="offered">a pack on ' + esc(hs.offered) +
          (hs.size ? ' · ' + size(hs.size) : '') + '</span>';
        h += '<li><a class="wd-lang" href="' + pairHref(L.key, L.glossed) + '" data-pick="' + esc(L.code) + '">' +
          '<span class="wd-native" lang="' + esc(L.code) + '" dir="' + esc(L.dir) + '">' + esc(L.native) + '</span> ' +
          // English is not "English English" (a0.8.5's look-and-use review): the English name only where it differs
          (L.name && L.name !== L.native ? '<span class="wd-name">' + esc(L.name) + '</span>' : '') +
          (L.due ? ' <span class="tag on">' + L.due + ' due</span>' : '') + (said ? ' ' + said : '') + '</a>';
        L.pairs.filter(function (p) { return p.gloss !== L.glossed && p.gloss !== L.code; }).forEach(function (p) {
          h += ' <a class="wd-also" href="' + pairHref(p.code, p.gloss) + '">glossed in ' + esc(p.gloss_name) +
            (p.due ? ' · ' + p.due + ' due' : '') + '</a>';
        });
        h += '</li>';
      });
      root.innerHTML = '<h2 class="wd-h2 wd-ch-h">Every language</h2>' + h + '</ul>';
      var start = WANT || (want && rows.some(function (L) { return L.code === want; }) ? want : '');
      var first = rows.filter(function (L) { return L.code === start; })[0];
      root.insertBefore(pairChooser(rows, {code: start, gloss: first ? first.glossed : ''}, WHY), root.firstChild);
      qa('[data-pick]', root).forEach(function (a) {
        a.addEventListener('click', function () { try { Parseh.lang.set(a.getAttribute('data-pick')); } catch (e) {} });
      });
    }, function (e) {
      // the chooser from the registry the page was written with, the reason under it
      root.textContent = '';
      root.appendChild(pairChooser(LANGS, {code: WANT, gloss: ''}, WHY || e.message));
    });
    var k = known('words-overview');
    if (k) drawn(k, true);
  }

  /* ================================================================ a pair */
  var ST = null, STALE = false, follow = 0;
  function draw() {
    var drawn;
    var answered = getJ('/words/api/state?' + pairQ()).then(drawn = function (s, stale) {
      faded(!!stale);
      ST = s; STALE = !!stale;
      LANGNAME = s.lang.name; GLOSSNAME = s.gloss_lang.name;
      // Your words and Your sets (lib/wordlist.js draws them into .wl-mine): kept across a drawing again
      var mine = q('.wl-mine[data-wl-mine]');
      if (mine && root.contains(mine)) root.parentNode.insertBefore(mine, root);
      root.textContent = '';
      var ch = chooser(s), st = status(s);
      NAMES = s.level_names || {};
      if (!s.levels) { root.appendChild(ch); root.appendChild(st); if (s.needs) root.appendChild(needsCard(s)); }
      if (s.device && !s.levels) {
        // A DEVICE WITH NO PACK (the owner's decision 3, 2026-12-05): the practice pack's card only -- the offer, Pair
        // a computer, or the computer that does not answer.  Levels, the CEFR list, a machine's reading, topics, the
        // placement test and the pair's settings come with the pack.
      } else if (s.levels) {
        /* THE ORDER OF THE PAIR'S PAGE (a0.8.5, the UI review D1): what is studied first -- Study, then Your words and
           Your sets, then the practice pack's card only when it asks for something, then Levels and topics; the
           pair's chooser, a quiet pack card and the explanations after */
        root.appendChild(studyCard(s));
        if (mine) root.appendChild(mine);
        var asks = packAsks(s, st) || needsAsks(s);
        if (asks) root.appendChild(st);
        if (asks && s.needs) root.appendChild(needsCard(s));
        root.appendChild(levelsCard(s));
        // the folded topics' menu right under the levels' control: the two make the filter (workstream 10)
        if (s.topics) {
          root.appendChild(topicsCard(s));
        }
        root.appendChild(ch);
        if (!asks) root.appendChild(st);
        if (!asks && s.needs) root.appendChild(needsCard(s));
        root.appendChild(shelfCard(s));
        root.appendChild(sourcesCard(s));
        if (s.machine || s.pack_machine) root.appendChild(machineCard(s));
        qa('[data-wd-sources], [data-wd-machine-card]', root).forEach(function (d) {
          offerSaid(d); setTimeout(function () { offerSaid(d); }, 0);
        });
        root.appendChild(placementCard(s));
        root.appendChild(settingsCard(s));
        root.appendChild(practiceCard(s));
        if (s.types) root.appendChild(typesCard(s));
      } else {
        // a computer can choose among its books and videos before there is a pack (a0.8.3, item 8)
        if (!s.device) root.appendChild(shelfCard(s));
        root.appendChild(sourcesCard(s));
        if (s.machine || s.pack_machine) root.appendChild(machineCard(s));
        root.appendChild(settingsCard(s));
      }
      var tb = q('[data-wd-tasks]');
      if (tb && window.ParsehTasks && !tb.dataset.on) { tb.dataset.on = '1';
        // the downloads this page starts (a0.8.3 item 6): the pair's sentences, dictionary, frequency list, and the
        // pictures for Words, each with its bar, Stop and Start again
        ParsehTasks.mount(tb, ['wordpack', 'reading', 'arasaac'], {only: function (t) {
          return t.kind !== 'reading' || t.key === CODE + '-' + GLOSS || t.key === CODE || t.key.indexOf(CODE + '-') === 0;
        }}); }
    }, function (e) {
      // THE CHOOSER EVEN WHEN THE PAIR'S STATE CANNOT BE HAD (workstream 8.3): the pair as the page was asked for it
      faded(false); root.textContent = '';
      root.appendChild(pairChooser(LANGS, {code: CODE, gloss: GLOSS}, e.message, false));
    });
    var k = known('words-state:' + CODE + '-' + GLOSS);
    if (k) drawn(k, true);
    return answered;
  }

  /* ================================================================ choosing the pair (a0.8.1, workstream 8)
     TWO LANGUAGES, NEVER ONE TWICE.  The control says what each side is in words that cannot be mixed up -- the
     language I learn, the language the meanings are shown in -- and the second never offers the first: choosing as
     the language learned the one the meanings are in swaps the two.  Each language of the meanings says what is
     here for the pair (wordspage.gloss_state: a pack, one to build or fetch, one on a paired computer), and one no
     pack can be made for is offered disabled with its reason.  Nothing moves until "Open …" is pressed: a select
     changed with the keyboard's arrows fires a change at each step, and a page left at each step was the old
     control's oddity.  The same card on the door and on every pair's page, on a computer and a phone alike. */
  var CHOOSE_STATE = {};          // code -> its glosses with their states (GET /words/api/pairs), this page's memory
  function pairChooser(langs, cur, why, isOpen) {
    // langs: [{code, key?, name, native, dir}]; cur: {code, gloss} to start from; isOpen: cur is the pair this page
    // shows -- the card is then folded to one line saying the pair, which opens on the two choices
    var c = el((isOpen ? '<details class="wd-card wd-chooser wd-fold" data-wd-chooser><summary class="wd-ch-now" data-ch-now>' +
        '<span data-ch-pair></span> <span class="wd-ch-change">Change the pair</span></summary>' :
        '<div class="wd-card wd-chooser" data-wd-chooser><h2 class="wd-h2">Choose the pair</h2>') +
      (why ? '<p class="wd-warn" data-wd-why role="alert"></p>' : '') +
      '<label class="wd-ch-row"><span>The language I learn</span><select class="wd-in" data-ch-lang></select></label>' +
      '<label class="wd-ch-row"><span>The language the meanings are shown in</span>' +
      '<select class="wd-in" data-ch-gloss></select></label>' +
      '<p class="wd-row" data-ch-go-row><a class="wd-btn wd-primary" data-ch-go href="#"></a></p>' +
      (isOpen ? '</details>' : '</div>'));
    if (why) q('[data-wd-why]', c).textContent = why;
    var ls = q('[data-ch-lang]', c), gs = q('[data-ch-gloss]', c), go = q('[data-ch-go]', c), goRow = q('[data-ch-go-row]', c);
    var byCode = {};
    langs.forEach(function (L) { byCode[L.key || L.code] = L; ls.appendChild(new Option(L.name, L.key || L.code)); });
    function name(code) { var L = byCode[code] || byCode[String(code).split('.')[0]]; return L ? L.name : code; }
    var learn = cur.code && byCode[cur.code] ? cur.code : (langs[0] && (langs[0].key || langs[0].code));
    var gloss = cur.gloss && cur.gloss !== learn.split('.')[0] ? cur.gloss : '';
    ls.value = learn;
    var open = !!isOpen;
    if (open) {
      var pr = q('[data-ch-pair]', c);
      pr.innerHTML = '<b></b>, its meanings shown in <b></b>';
      pr.querySelectorAll('b')[0].textContent = name(cur.code);
      pr.querySelectorAll('b')[1].textContent = name(cur.gloss);
      c.open = 'chooser' in FOLD ? FOLD.chooser : false;
      c.addEventListener('toggle', function () { FOLD.chooser = c.open; });
    }
    function fill() {
      // the second side: every language but the first, each with its state once known
      gs.textContent = '';
      var list = (CHOOSE_STATE[learn] || {}).list;
      var rows = list || langs.filter(function (L) { return (L.code || '') !== learn.split('.')[0]; })
        .map(function (L) { return {code: L.code, name: L.name}; });
      rows.forEach(function (G) {
        var o = new Option(G.name + (G.say ? ' — ' + G.say : ''), G.code);
        if (G.state === 'none') o.disabled = true;
        gs.appendChild(o);
      });
      var ok = rows.filter(function (G) { return G.state !== 'none'; });
      if (!gloss || !rows.some(function (G) { return G.code === gloss && G.state !== 'none'; }))
        gloss = (ok.filter(function (G) { return G.state === 'pack'; })[0] || ok.filter(function (G) { return G.code === 'en'; })[0] ||
          ok[0] || {}).code || '';
      gs.value = gloss;
      show();
    }
    function show() {
      // the button names the pair it opens; on the pair's own page it waits until another pair is chosen
      var same = open && learn === cur.code && gloss === cur.gloss;
      goRow.hidden = same;
      go.textContent = 'Open ' + name(learn) + ', its meanings in ' + name(gloss);
      go.setAttribute('aria-disabled', String(!gloss));
      go.classList.toggle('wd-off', !gloss);
      go.href = gloss ? pairHref(learn, gloss) : '#';
    }
    function load() {
      if (CHOOSE_STATE[learn]) { fill(); return; }
      fill();
      var asked = learn;
      getJ('/words/api/pairs?code=' + encodeURIComponent(asked)).then(function (r) {
        var by = {};
        (r.glosses || []).forEach(function (G) { by[G.code] = G; });
        CHOOSE_STATE[asked] = {list: r.glosses || [], byCode: by};
        if (asked === learn) fill();
      }, function () {});
    }
    ls.addEventListener('change', function () {
      var was = learn;
      learn = ls.value;
      // the language the meanings were in, chosen as the language learned: the two change places
      if (learn.split('.')[0] === gloss) gloss = was.split('.')[0];
      load();
    });
    gs.addEventListener('change', function () { gloss = gs.value; show(); });
    go.addEventListener('click', function (e) {
      if (go.getAttribute('aria-disabled') === 'true') { e.preventDefault(); return; }
      try { if (window.Parseh && Parseh.lang) Parseh.lang.set(learn.split('.')[0]); } catch (x) {}
    });
    load();
    return c;
  }
  function chooser(s) {
    var langs = LANGS.slice();
    // a dialect's pair (ar.egy-en) is reached from its books and videos: it stays in the list while it is open
    if (s.lang.key && s.lang.key !== s.lang.code) langs.push({key: s.lang.key, code: s.lang.code, name: s.lang.name});
    return pairChooser(langs, {code: s.lang.key || s.lang.code, gloss: s.gloss_lang.code}, '', true);
  }

  // A CORRECTED MEANING TAKEN BACK (a0.8.11; wordspage.fixed_html): on the word's page, which is drawn again, and under an
  // answered card, where the line says what is true from the next card on
  document.addEventListener('click', function (e) {
    var b = e.target.closest && e.target.closest('[data-wd-fix-back]');
    if (!b) return;
    b.disabled = true;
    postJ('/words/api/meaning-back', {code: b.getAttribute('data-code'), gloss: b.getAttribute('data-gloss'),
      key: b.getAttribute('data-key'), trans: b.getAttribute('data-trans')}).then(function (j) {
      if (document.querySelector('[data-words-page="word"]')) { location.reload(); return; }
      b.parentNode.textContent = 'Taken back: from the next card on the meaning is “' + j.was + '” again.';
    }, function (x) { b.disabled = false; say(x.message, true); });
  });

  // THE PACK'S CARD ASKS FOR SOMETHING (D1): a build or a fetch running, a warning, a note, something to get or to
  // sync, the pack missing or behind -- then it comes right after Your words; else it waits with the rest
  function packAsks(s, c) {
    var p = s.pack || {}, b = s.build;
    if (!(p.state === 'current')) return true;
    if (b && (b.state === 'running' || b.state === 'waiting')) return true;
    return !!q('.wd-warn, .wd-note, [data-wd-offers], [data-wd-sync], [data-wd-pictures], [data-wd-get-task], ' +
               '[data-wd-build-line]', c);
  }
  var HERE = APP ? 'this device' : 'this computer';
  // the sentences here are to be got again (an older kind, a collection new, changed, older or not had): lib/deckneeds.py
  function sentencesAgain(s) {
    return ((s.needs || {}).rows || []).some(function (r) { return r.id === 'sentences' && r.again; });
  }
  // THE SENTENCES HERE, AND WHY TO GET THEM AGAIN
  function sentencesSaid(s) {
    var h = '';
    if (s.corpus.old) {
      // SENTENCES OF AN OLDER FORMAT (corpus.DB_FORMAT): they keep working; got again, they bring the sentences
      // nobody translated, which a word short of translated ones is taught from.  The size is said in the sheet
      // before anything is fetched, and the pack is built again after, as after any new sentences.
      h += '<p data-corpus-old>The sentences here are of an older kind: they have no sentences ' +
        'without a translation, which help the words that have too few translated ones. ' +
        '<button type="button" class="wd-btn" data-get-again>Get the sentences again…</button> ' +
        '<span data-get-line class="wd-dim"></span></p>';
    }
    var xc = s.corpus.collections || [];
    // `changed`: the sentences here hold a collection Words no longer uses (wordspage.corpus_state): never named,
    // never drawn into the pack, and the sentences can be got again (on a computer: a device builds nothing)
    var changed = !!s.corpus.changed;
    // a0.8.5 (the new-collections brief A, B): a collection offered since the sentences were fetched, or one fetched
    // by an older Parseh (wordspage.corpus_state `new`, `older`): named, and the sentences can be got again with it
    var xnew = s.corpus.new || [], xold = s.corpus.older || [];
    if (xc.length || changed || xnew.length || xold.length) {
      // THE COLLECTIONS FROM OUTSIDE TATOEBA the sentences here hold (6.8): how many each gives; one that could not
      // be had is said with its reason, and the sentences can be got again
      var fmt = function (n) { return String(n || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ' '); };
      var taken = xc.filter(function (x) { return x.state === 'taken'; });
      var failed = xc.filter(function (x) { return x.state === 'could not be had' || x.state === 'cannot be had'; });
      var left = xc.filter(function (x) { return x.state === 'left out by you'; });
      h += '<div data-corpus-collections>';
      if (taken.length) h += '<p>Besides Tatoeba’s, the sentences here come from ' + taken.map(function (x) {
        return '<span data-coll-taken="' + esc(x.key) + '">' + esc(x.name) + ' (' + fmt(x.sentences) + ' ' +
          (x.kind === 'solo' ? 'with no translation' : 'translated') + (x.licence ? ', ' + esc(x.licence) : '') + ')</span>';
      }).join(', ') + '.</p>';
      failed.forEach(function (x) {
        h += '<p class="wd-warn" data-coll-failed="' + esc(x.key) + '">' + esc(x.name) + ' could not be had: ' + esc(x.why || '') + '</p>';
      });
      if (left.length) h += '<p class="wd-dim" data-coll-left>Left out by you: ' + left.map(function (x) { return esc(x.name); }).join(', ') + '.</p>';
      if (changed) h += '<p class="wd-warn" data-coll-changed>The sentences here were fetched with a collection the ' +
        'practice pack no longer uses: its sentences are left out. Get the sentences again to replace them.</p>';
      var names = function (xs) {
        var n = xs.map(function (x) { return esc(x.name); });
        return n.length > 1 ? n.slice(0, -1).join(', ') + ' and ' + n[n.length - 1] : n[0];
      };
      if (xnew.length) h += '<p data-coll-new>New since these sentences were fetched: ' + xnew.map(function (x) {
        return '<span data-coll-new-key="' + esc(x.key) + '">' + esc(x.name) + ' (' + esc(x.licence || '') +
          (x.sentences ? ', about ' + fmt(x.sentences) + ' ' + (x.kind === 'solo' ? 'with no translation' : 'translated sentences') : '') +
          (x.download ? ', ' + size(x.download) : '') + ')</span>';
      }).join(', ') + '. Get the sentences again to add ' + (xnew.length > 1 ? 'them' : 'it') + '.</p>';
      if (xold.length) h += '<p data-coll-older>' + names(xold) + (xold.length > 1 ? ' were' : ' was') +
        ' fetched by an older Parseh, which got ' + (xold.length > 1 ? 'them' : 'it') + ' differently. Get the sentences ' +
        'again to have ' + (xold.length > 1 ? 'them' : 'it') + ' as this one does.</p>';
      if ((failed.length || changed || xnew.length || xold.length) && !s.corpus.old) {
        h += '<p><button type="button" class="wd-btn" data-get-again-failed>Get the sentences again…</button> ' +
          '<span data-get-line class="wd-dim"></span></p>';
      }
      h += '</div>';
    }
    // CUT INTO WORDS BY AN OLDER PARSEH (corpus.cut_older): cut again where they are, nothing downloaded
    if (s.corpus.cut_older && !s.device) h += '<p data-wd-cut>' + esc(s.corpus.cut_older) + ((s.pack || {}).state === 'missing' ? ' ' : ' The practice pack is built again after. ') +
      '<button type="button" class="wd-btn" data-wd-cut-go>Cut them again</button> <button type="button" class="wd-btn" data-wd-cut-stop hidden>Stop</button> ' +
      '<span data-wd-cut-line class="wd-dim" role="status"></span></p>';
    return h;
  }
  // THE PICTURES: none here, or some missing ('' where nothing is missing); on a device on the pack's card
  function picturesSaid(s) {
    var h = '', p = s.pack || {};
    if (!s.pictograms) {
      // NO PICTOGRAMS: ONE SENTENCE, whether or not the pack names any (finding 5), and what gets them, there: the
      // pictures of this pack's words alone (lane F's "Pictures for Words only", the same job as Settings'), or
      // Settings' own page -- Reading help on a device, Pictograms on a computer
      var pv = s.pictures || {}, where = APP ? ['/m/settings/reading/', 'Settings → Reading help'] :
        ['/settings/arasaac/', 'Settings → Pictograms'];
      var link = '<a class="wd-link" href="' + where[0] + '" data-pictures-settings>' + where[1] + '</a>';
      h += '<p class="wd-dim" data-no-pictures>No pictograms are on ' + HERE + ', so the exercises have no pictures. ' +
        (p.pictograms && pv.ids ? link + ' gets every pictogram; this pack’s words need ' + plural(pv.ids, 'picture') + '.</p>' +
          '<p class="wd-row"><button type="button" class="wd-btn" data-wd-pictures>Get the pictures for Words' +
          (pv.plan && pv.plan.download ? ' · ' + size(pv.plan.download) : '') + '…</button> ' +
          '<span class="wd-dim" data-wd-pictures-line></span></p>' :
          link + ' gets them.</p>');
    } else if (s.pictograms && s.pictures && s.pictures.missing) {
      // SOME PICTURES MISSING (a0.8.5, the new-collections brief D1): a pack built again names pictograms this
      // install of the packs' pictures lacks; the same job fetches only those
      var pm = s.pictures;
      h += '<p class="wd-dim" data-some-pictures>' + plural(pm.missing, 'word') + ' of the practice packs here ' +
        (pm.missing > 1 ? 'have' : 'has') + ' no picture on ' + HERE + ' yet: the packs were built again since the ' +
        'pictures were fetched.</p><p class="wd-row"><button type="button" class="wd-btn" data-wd-pictures>Get the missing pictures' +
        (pm.plan && pm.plan.download ? ' · ' + size(pm.plan.download) : '') + '…</button> ' +
        '<span class="wd-dim" data-wd-pictures-line></span></p>';
    }
    return h;
  }
  function status(s) {
    var c = el('<div class="wd-card wd-status" data-status></div>');
    var p = s.pack, b = s.build, live = b && (b.state === 'running' || b.state === 'waiting');
    // A DEVICE NEVER BUILDS (the app mode; lib/syncpacks.py): its pack comes from a paired computer, offered here
    // with its size, and the sync keeps it up to date.  What only serves a build is not shown on it.
    var DEV = !!s.device, offers = s.offers || [];
    var ok = p.state === 'current' || p.state === 'behind';
    // "Get the sentences again…" offered (a0.8.5, the UI review: the collections lane's card could show it and
    // "Build it again" at once): getting the sentences builds the pack again anyway, so it alone is offered, with a
    // line that says so
    var againShown = false;
    var name = s.lang.name + ' glossed in ' + s.gloss_lang.name;
    // A COMPUTER MAY TAKE A PAIRED COMPUTER'S PACK TOO (a0.8.2): with no pack here and one offered, getting it is
    // the primary way (no sentences to fetch, nothing to build); building stays beside it.  A pack fetched here
    // follows its computer: building it again is offered, never pressed for
    var offerFirst = !DEV && !ok && offers.length > 0, fetched = !!(ok && p.fetched_from_id);
    // the offers a computer draws (a0.8.2): first when they are the primary way to a pack, else after the build
    var offersHtml = '';
    var theirs = offers.filter(function (o) { return !ok || o.id !== p.fetched_from_id; });
    if (!DEV && theirs.length && !live) {
      var most = Math.max.apply(null, theirs.map(function (o) { return o.size || 0; }));
      offersHtml = '<div class="wd-rows" data-wd-offers>' + theirs.map(function (o) {
        return '<p class="wd-r"><button type="button" class="wd-btn' + (ok ? '' : ' wd-primary') + '" data-wd-get="' + esc(o.id) +
          '">' + (ok ? 'Take ' + esc(o.name) + '’s pack instead' : 'Get it from ' + esc(o.name)) + ' · ' + size(o.size) + '</button></p>';
      }).join('') + '</div>' + roomLine(s.free) +
        (s.free != null && s.free < 2 * most ? '<p class="wd-warn" data-refused>There may not be enough room on ' + HERE +
          ': the pack needs about ' + size(2 * most) + ' free while it arrives, and ' + size(s.free) + ' are free.</p>' : '');
    }
    var h = '<h2 class="wd-h2">The practice pack</h2>';
    if (live && !DEV && ok) {
      // A BUILD RUNNING SAYS SO (the phase-2 review's A 5): not "Ready" nor "behind: build it again" while it builds
      // again -- the pack here still serves until the new one replaces it; the line under it says how far it is
      h += '<p data-pack-state="building">Building the practice pack again. The pack here still works until the new ' +
        'one is ready.</p>';
    } else if (p.state === 'current') {
      // "Ready, built 4 Dec 2026" (finding 14): the day readable and on one line; a pack that carries no day says
      // where it was built instead
      var fa = day(p.fetched_at), bt = day(p.built);
      h += '<p data-pack-state="current">Ready, ' + (p.fetched_from ? 'built on ' + esc(p.fetched_from) +
        (fa ? ' and fetched ' + fa : ' and fetched here') : 'built ' + (bt || 'on ' + HERE)) + '.' +
        (p.has && p.has.length ? ' It has ' + esc(p.has.join(', ')) + '.' : '') + '</p>';
    } else if (p.state === 'behind') {
      // what brings it up to date: built again here (a computer), or the next sync with the computer it came from
      // (a device: lib/wordjobs.py pack_state, lib/syncpacks.py newer).  THE TEXT AND THE BUTTON AGREE (finding 14):
      // a computer without the sentences builds again only after getting them, and the button below says so
      // A PACK BUILT BY OLDER RULES ON ANOTHER COMPUTER (a0.8.3, action "maker", a device only): the why says that
      // computer must assemble it again and that the sync brings the new one -- a plain sentence, no button, since
      // nothing on this device can do it
      var needs = !DEV && p.action !== 'sync' && p.action !== 'maker' && !s.corpus.installed;
      h += '<p class="wd-warn" data-pack-state="behind" data-pack-action="' + esc(p.action || 'build') + '">The pack is behind: ' +
        esc(p.why) + '. It still works' + (p.action === 'sync' || p.action === 'maker' ? '.' : needs ? '. Building it again needs the sentences, ' +
        'which are not on ' + HERE + ': the button below gets them, and the pack is built again from them.' :
        '; build it again to bring it up to date.') + '</p>';
    }
    // THE LINE UNDER A PERSIAN OR ARABIC SENTENCE (a0.8.3, workstream A): how many of the pack's sentences have a word
    // no source reads -- since a0.8.7 the line reads it by its letters, a guess, and keeps … only where they cannot be
    // read (glosssound RULE_LETTERS_FOR_A_GAP) -- and, where the analyzer would read more of them (Arabic, a pack built
    // without it), the way there
    var un = (p.state === 'current' || p.state === 'behind') && p.unread;
    if (un && un.lines) {
      h += '<p data-pack-unread>' + un.lines.toLocaleString() + ' of the pack’s ' + un.of.toLocaleString() +
        (un.of === 1 ? ' sentence' : ' sentences') + (un.lines === 1 ? ' has' : ' have') +
        ' a word no source reads: the transliteration line reads it by its letters and marks it as a guess, and shows “…” ' +
        'only where the letters cannot be read at all.' +
        // A7 (a0.8.5): the share of WORDS as well, the line's own count (a pack of rules 6; one built before has none)
        (un.words ? ' <span data-pack-unread-words>In words: ' + wordShare(un.word_gaps || 0, un.words) + ' of the pack’s words (' +
          (un.word_gaps || 0).toLocaleString() + ' of ' + un.words.toLocaleString() + ').</span>' : '') +
        (un.analyzer === 'not installed' ? ' Installing the analyzer (<a href="/settings/analysis/">Settings → Linguistic analysis</a>) ' +
          'and building the pack again reads more of them.' :
          un.analyzer === 'installed' ? ' The analyzer is installed: building the pack again reads more of them.' : '') + '</p>';
    }
    if (p.state === 'current' || p.state === 'behind') {
      // drawn above
    } else if (p.state === 'old format') {
      h += '<p class="wd-warn" data-pack-state="old format">The pack here cannot be used: ' + esc(p.why) + '. ' +
        (DEV ? 'A newer one comes from a paired computer.' : 'Build it again.') + '</p>';
    } else if (DEV) {
      // THE DEVICE WITH NO PACK (decision 3): the offer; with no computer paired, the way to pair one (Settings ->
      // Your computers); with one that offered none, what to do there -- and, once asked (reach() below), the
      // computer that does not answer just now
      var parts = s.partners || [];
      if (offers.length) h += '<p data-pack-state="missing">A practice pack is made on a computer. ' +
        (offers.length > 1 ? 'These paired computers have' : esc(offers[0].name) + ' has') + ' the one for ' + esc(name) +
        ': get it here, and the sync keeps it up to date.</p>';
      else if (!parts.length) h += '<p data-pack-state="missing" data-wd-no-offer data-wd-unpaired>A practice pack is made ' +
        'on a computer, and comes to this device from a paired one. No computer is paired with this device yet.</p>' +
        '<p class="wd-row"><a class="wd-btn wd-primary" data-wd-pair href="/m/settings/devices/">Pair a computer</a></p>';
      else h += '<p data-pack-state="missing" data-wd-no-offer>A practice pack is made on a computer, and comes to this ' +
        'device from a paired one. ' + esc(parts.map(function (x) { return x.name; }).join(' and ')) +
        (parts.length > 1 ? ' have' : ' has') + ' offered none for ' + esc(name) + ' so far: build it there (Words, ' +
        esc(s.lang.name) + ' glossed in ' + esc(s.gloss_lang.name) + '), and the next sync offers it here.</p>';
      if (parts.length) h += '<p class="wd-warn" data-wd-away hidden></p>';
    } else if (offerFirst) {
      h += '<p data-pack-state="missing">The door studies from a practice pack: the words, their levels and their ' +
        'sentences. ' + (offers.length > 1 ? 'These paired computers have' : esc(offers[0].name) + ' has') + ' one for ' +
        esc(name) + ' already built: get it here, and the sync keeps it up to date. Or ' +
        (s.corpus.installed ? 'build one here from the sentences on ' + HERE : 'get the sentences and build one here') + '.</p>';
    } else if (s.corpus.installed) {
      h += '<p data-pack-state="missing">The sentences are here (' + esc(s.corpus.pairs || '') + ' pairs). The door studies ' +
        'from a practice pack made from them, once: the words, their levels and their sentences.</p>';
    } else {
      h += '<p data-pack-state="missing">The door makes its exercises from sentences people translated (Tatoeba), ' +
        'gathered into a practice pack: the words, their levels and their sentences. ' + (HERE[0].toUpperCase() + HERE.slice(1)) +
        ' has no sentences for ' + esc(name) + ': get them here, then build the pack from them.</p>';
    }
    if (ok && p.few_sentences) {
      // A PAIR WITH FEW SENTENCES (wordspage.few_sentences): under 95 % of the words of levels 1-3 have three
      // sentences or more.  Said before study starts, here and on a device that got the pack from a computer.
      var fs = p.few_sentences, fnum = function (n) { return String(n || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ','); };
      h += '<p class="wd-note" data-few-sentences>This pair has few sentences: ' + esc(fnum(fs.usable)) + ' of the ' +
        esc(fnum(fs.words)) + ' words of levels ' + esc(String(fs.levels[0])) + ' to ' + esc(String(fs.levels[1])) + ' (' +
        Math.floor(fs.usable * 100 / fs.words) + ' %) have three sentences or more to practise with. Few sentences in ' +
        esc(s.lang.name) + ' with a translation are free to use, so many of its words have fewer than three.</p>';
    }
    if (ok && p.check && p.check.line) {
      // THE PACK'S OWN CHECK (a0.8.4, F2: wordbridge.check_line): over a limit, one line with the numbers in plain
      // words, and "Build it again" where the build went without a piece of English's material (the button below) --
      // unless the card already says so, in the behind line or a missed piece's own line: then the numbers alone
      var lastMiss = (s.build && s.build.state === 'done' && s.build.missing) || {};
      var told = p.state === 'behind' || ((s.bridge_plan || {}).pieces || []).some(function (r) { return lastMiss[r.id]; });
      var withAct = p.check.action && !told;
      h += '<p class="wd-note" data-wd-check' + (withAct ? ' data-wd-check-action="' + esc(p.check.action) + '"' : '') +
        '>' + esc(withAct || !p.check.numbers ? p.check.line : p.check.numbers) + '.</p>';
    }
    // (the sentences' own offers are in "What this deck needs", below: getting them again builds the pack again too)
    againShown = !DEV && !!s.corpus.installed && sentencesAgain(s);
    if (s.not_english) h += '<p class="wd-note">' + esc(s.not_english) + '</p>';
    if (DEV && ok) h += picturesSaid(s);
    if (DEV) {
      // the device: a tap's fetch running, how the last one ended, and the computers that offer the pack
      // a tap's fetch (a0.8.3 item 6): every download's piece -- its bar and size, Stop, Start again from what
      // arrived, a failure in words (lib/tasklist.js); it goes on if this page is left
      if (b && b.get_from && b.state !== 'done') h += '<div class="wd-tasks" data-wd-get-task data-wd-get-end></div>';
      else if (live) h += '<div class="wd-progress" data-wd-build-line><span></span><progress max="1" value="0"></progress></div>';
      if (p.state === 'behind' && p.action === 'sync' && p.fetched_from_id && !live)
        h += '<p><button type="button" class="wd-btn" data-wd-sync="' + esc(p.fetched_from_id) + '">Sync now with ' +
          esc(p.fetched_from) + '</button></p>';
      // another computer's pack replaces the one here only on a tap (the brief, chosen 1)
      // A FETCH STOPPED OR CUT IS GONE ON BY ITS OWN Start again (the phase-2 review's B 2, B 4): the same computer's
      // "Get it from …" beside it would be a second control for one job, and a second fetch on a tap
      var held = b && b.get_from && b.state !== 'done' ? b.get_from : '';
      var others = offers.filter(function (o) { return (!ok || o.id !== p.fetched_from_id) && o.id !== held; });
      if (others.length && !live) {
        var big = Math.max.apply(null, others.map(function (o) { return o.size || 0; }));
        h += '<div class="wd-rows" data-wd-offers>' + others.map(function (o) {
          return '<p class="wd-r"><button type="button" class="wd-btn' + (ok ? '' : ' wd-primary') + '" data-wd-get="' + esc(o.id) +
            '">' + (ok ? 'Take ' + esc(o.name) + '’s pack instead' : 'Get it from ' + esc(o.name)) + ' · ' + size(o.size) + '</button></p>';
        }).join('') + '</div>' + roomLine(s.free) +
          (s.free != null && s.free < 2 * big ? '<p class="wd-warn" data-refused>There may not be enough room on ' + HERE +
            ': the pack needs about ' + size(2 * big) + ' free while it arrives, and ' + size(s.free) + ' are free.</p>' : '');
      }
    } else if (s.corpus.installed) {
      if (offerFirst) h += offersHtml;
      if (live) {
        h += '<div class="wd-progress" data-wd-build-line><span></span><progress max="1" value="0"></progress>' +
          // STOP (a0.8.4: a build that fetches English's material runs for minutes): what came is kept
          ' <button type="button" class="wd-btn" data-wd-build-stop>Stop</button></div>';
      } else if (s.can_build) {
        // a thin pair's build gets the language's frequency list first (lib/getfreq.py pack_plan): said, with
        // its size, before the button is pressed, as every download is
        // EACH MISSING THING ONCE, WITH ITS REASON (finding 14): what the next build gets first, and -- when the last
        // build could not get it -- why, in the same line (wordspage.build_task "missing"); the build's own note
        // then says only what came
        var miss = (b && b.state === 'done' && b.missing) || {};
        var pp = s.pack_plan || {}, fdl = pp.freq && pp.plan ? (pp.plan.download || pp.plan.kept) : 0;
        // and a missing dictionary first of all (wordspage.dict_plan, 7.4): the words are grouped and glossed by it
        var dp = s.dict_plan || {}, ddl = dp.fetch && dp.plan ? (dp.plan.download || 0) : 0;
        // ENGLISH'S MATERIAL, FOR A PAIR WITHOUT ENGLISH (a0.8.4, A4: wordspage.bridge_plan): each piece the build
        // gets first, with its source, licence and sizes, before the press; nothing on a computer that has them all.
        // A piece the last build had to go without says why, once, in its own line (`missing`, keyed by its id)
        var bp = s.bridge_plan || {}, bdl = (bp.get || []).length && bp.download ? bp.download : 0;
        // each of them is a row of "What this deck needs" with its size, its licence and its own button: here only that
        // the build gets it first
        var first = (dp.fetch ? ['the dictionary'] : []).concat(pp.freq ? ['the frequency list'] : [],
          (bp.get || []).length ? ['English’s material'] : []);
        if (first.length) h += '<p class="wd-dim" data-wd-build-first>The build first gets ' + listed(first) + ': see What this deck needs.</p>';
        // THE SENTENCE MODEL (a0.8.5, the brief's E; docs/words.md "The sentence model"): installed and knowing both
        // languages, one tick, on by default (the pair's `sentence_model`); not installed, one line saying it exists
        // and where it is got. What it does is said as the builder does it, measured: a slower build, a few pairs
        // joined through English left out and the words only they gave, no promise of better meanings
        var sm = s.sentmodel;
        if (sm && sm.installed && sm.knows) {
          var smOn = !s.settings || s.settings.sentence_model !== false;
          h += '<div data-wd-sentmodel><label class="wd-set wd-check"><input type="checkbox" data-wd-sentmodel-tick' +
            (smOn ? ' checked' : '') + '><span>Build with the sentence model</span></label>' +
            '<p class="wd-dim" data-wd-sentmodel-note>It reads each sentence beside its translation. Sentences joined ' +
            'through English whose two sides say different things are left out, with the few words only they gave; ' +
            'faithful translations come first, and each word is matched with its translation. The build takes about ' +
            'twice as long and needs about twice the memory.' +
            (p.state !== 'missing' && !fetched ? ' The pack here was built ' + (p.model && p.model.used ? 'with' : 'without') +
              ' it.' : '') + '</p></div>';
        } else if (sm && sm.installed) {
          h += '<p class="wd-dim" data-wd-sentmodel-note data-wd-sentmodel-unknown>The sentence model does not know ' +
            esc((sm.unknown || []).join(' or ')) +
            ', so this pack is built without it.</p>';
        }
        // HOW LONG IT WILL TAKE, before the press (a0.8.11, lib/wordpace.py): as the last build of this pack took here, or
        // that it is not known yet; what is fetched first is not in it
        var bt_ = s.build_time;
        if (bt_ && (!(againShown && p.state !== 'missing') || p.state === 'behind')) h += '<p class="wd-dim" data-wd-build-time>' + (bt_.say ?
          'Building it takes ' + esc(bt_.say) + ' on this computer, as the last time (' + day(bt_.day) + ')' +
          ((pp.freq && fdl) || ddl || bdl ? ', after the downloads.' : '.') :
          'How long building it takes on this computer is not known yet: it is said once it has been built here' +
          (p.state === 'missing' ? '.' : ' with what is installed now.')) + '</p>';
        var both = (pp.freq && fdl ? fdl : 0) + ddl + bdl;
        // a pack fetched from another computer is built again here only when it is behind (built by older rules,
        // a0.8.3): then the button is the way to bring it up to date, and primary
        // ONE FILLED BUTTON ON THE PAGE (D2): with a pack current here, Study is it; building is filled for a first pack, and
        // for a pack that is behind (the card then asks it, above the levels)
        /* X2, MENDED (a0.8.5, the coordinator): with "Get the sentences again…" on the card, Build it again stays away
           only where the pack is behind for its sentences, or not behind; behind for another reason (older rules,
           a dictionary installed) fetching the sentences again just to build is too much to ask -- the button is back
           beside it, under the line that says the first does both */
        var otherBehind = p.state === 'behind' && p.action === 'build' && !/^the sentences\b/i.test(p.why || '');
        if (againShown && p.state !== 'missing') h += '<p class="wd-dim" data-wd-again-builds>Getting the sentences ' +
          'again builds the practice pack again too.</p>';
        if (!(againShown && p.state !== 'missing') || otherBehind) h += '<p class="wd-row" data-wd-build-row><button type="button" class="wd-btn' + (p.state === 'current' || offerFirst || fetched && p.state !== 'behind' ? '' : ' wd-primary') + '" data-wd-build>' +
          (p.state === 'missing' ? 'Build the practice pack' : 'Build it again') +
          (both ? ' · ' + size(both) : '') + '</button></p>';
        // a build the learner stopped is said as stopped, not as a failure (its Stop: what it had got is kept)
        if (b && (b.state === 'stopped' || b.state === 'failed') && !b.get_from && /^stopped\b/i.test(b.error || b.line || ''))
          h += '<p class="wd-dim" data-wd-build-stopped>The last build was stopped.</p>';
        else if (b && b.state === 'failed') h += '<p class="wd-warn"' + (b.get_from ? ' data-wd-get-end>The pack did not come: ' :
          '>The last build failed: ') + esc(b.error || b.line) + '</p>';
        else if (b && b.state === 'done' && b.note) h += '<p class="wd-dim" data-wd-build-note>' + esc(b.note) + '</p>';
      } else if (!ok) {
        h += '<p class="wd-warn">This Parseh cannot build a practice pack yet.</p>';
      }
    } else {
      if (offerFirst) h += offersHtml;
      // (the sentences' button is in "What this deck needs", below)
    }
    if (!DEV) {
      // A COMPUTER'S OFFERS (a0.8.2), drawn as a device's: a pack fetched here and behind its computer comes with
      // the next sync, or now; another computer's pack replaces the one here only on a tap
      if (p.state === 'behind' && p.action === 'sync' && p.fetched_from_id && !live)
        h += '<p><button type="button" class="wd-btn" data-wd-sync="' + esc(p.fetched_from_id) + '">Sync now with ' +
          esc(p.fetched_from) + '</button></p>';
      // a fetch running on a computer with no sentences of this pair: the build's branch above draws no line, so
      // this one does (followBuild below follows it to its end and draws the card again)
      if (live && !s.corpus.installed)
        h += '<div class="wd-progress" data-wd-build-line><span></span><progress max="1" value="0"></progress></div>';
      if (!offerFirst) h += offersHtml;
    }
    var rv = ok && s.review;
    if (rv) {
      // THE LEAST SURE MEANINGS (a0.8.11, lib/wordreview.py): an AI assistant of the learner's reads them, in the dialog a
      // book's review has (lib/glossreview.js); what it corrected is the learner's, and outlives a pack built again
      h += '<div data-wd-review><p class="wd-dim">' + (rv.odd ? 'Parseh is unsure of ' + rv.odd.toLocaleString() + (rv.odd === 1 ? ' meaning' : ' meanings') + ' of this deck' +
        (rv.doubted ? (rv.doubted === rv.odd ? ', each the first its word is taught with' : ', ' + rv.doubted.toLocaleString() +
        ' of them the first ' + (rv.doubted === 1 ? 'its word is' : 'their words are') + ' taught with') : '') + '.' : 'No meaning of this deck is left that Parseh is unsure of.') +
        (rv.corrected ? ' ' + rv.corrected.toLocaleString() + (rv.corrected === 1 ? ' meaning is' : ' meanings are') + ' corrected.' : '') + '</p>' +
        '<p class="wd-row"><button type="button" class="wd-btn" data-wd-review-open>Have an AI assistant review ' +
        'the meanings…</button></p></div>';
    }
    if ((ok || p.state === 'old format') && !live) {
      // DELETING THE PACK (a0.8.2, the owner): its own button, asked in a sheet that says what stays
      h += '<p class="wd-row" data-wd-pack-delete-row><button type="button" class="wd-btn wl-danger" data-wd-pack-delete>' +
        'Delete the practice pack…</button></p>';
    }
    c.innerHTML = h;
    // DESTRUCTIVE LAST IN ITS GROUP, ITS GROUP ON ONE LINE (D5): Delete the practice pack… joins Build it again's row
    var dr = q('[data-wd-pack-delete-row]', c), br = q('[data-wd-build-row]', c);
    if (dr && br) { br.appendChild(document.createTextNode(' ')); br.appendChild(dr.firstChild); dr.remove(); }
    var pd = q('[data-wd-pack-delete]', c);
    if (pd) pd.addEventListener('click', function () { deletePack(s); });
    var ro = q('[data-wd-review-open]', c);
    if (ro) ro.addEventListener('click', function () {
      ParsehReview.open({url: function (what) { return '/words/api/review/' + what; }, body: pairBody({}), noun: 'deck',
        after: function () { draw(); }});
    });
    var smt = q('[data-wd-sentmodel-tick]', c);
    if (smt) smt.addEventListener('change', function () {
      smt.disabled = true;
      postJ('/words/api/settings', pairBody({changes: {sentence_model: smt.checked}})).then(function () {
        smt.disabled = false; if (s.settings) s.settings.sentence_model = smt.checked;
        say(smt.checked ? 'The next build uses the sentence model.' : 'The next build goes without the sentence model.');
        if (q('[data-wd-build-time]', c)) draw();        // (how long it takes is another with the model)
      }, function (e) { smt.disabled = false; smt.checked = !smt.checked; say(e.message, true); });
    });
    var bb = q('[data-wd-build]', c);
    if (bb) bb.addEventListener('click', function () {
      bb.disabled = true;
      postJ('/words/api/build', pairBody({})).then(function () { draw(); }, function (e) { bb.disabled = false; say(e.message, true); });
    });
    Array.prototype.forEach.call(c.querySelectorAll('[data-wd-get]'), function (gb) {
      gb.addEventListener('click', function () {
        gb.disabled = true;
        postJ('/words/api/pack-get', pairBody({from: gb.getAttribute('data-wd-get')})).then(function () { draw(); },
          function (e) { gb.disabled = false; say(e.message, true); });
      });
    });
    var sn = q('[data-wd-sync]', c);
    if (sn) sn.addEventListener('click', function () {
      sn.disabled = true;
      postJ('/settings/api/devices/sync-now', {partner: sn.getAttribute('data-wd-sync')}).then(function () {
        say('Syncing with ' + p.fetched_from + '…'); setTimeout(draw, 3000);
      }, function (e) { sn.disabled = false; say(e.message, true); });
    });
    var gp = q('[data-wd-pictures]', c);
    if (gp) gp.addEventListener('click', function () { getPictures(s, c); });
    // (a drawing from the last launch asks nothing: whether a computer answers is this launch's verdict, asked by the
    // fresh drawing that replaces it)
    if (DEV && !ok && !STALE && (s.partners || []).length) reach(s, c);
    var gt = q('[data-wd-get-task]', c);
    if (gt && window.ParsehTasks) {
      var pairName = CODE + '-' + GLOSS, had = false;
      ParsehTasks.mount(gt, ['words-pack-get'], {
        only: function (t) { return t.pair === pairName; },
        changed: function (list) {
          // ended (the pack is here; a fetch a restart resumed stays listed as done), stopped or cancelled: the
          // card is drawn again, with the pack, Start again or the offers
          var on = list.some(function (t) { return t.state === 'running' || t.state === 'waiting'; });
          // ONE WAY IN (a0.8.3 phase 2, review-settings 14): while a fetch of this pack stands stopped or failed, its
          // piece's Start again is the way on, and "Get it from …" beside it would be a second way into the same fetch
          var held = list.some(function (t) { return t.state === 'stopped' || t.state === 'failed'; });
          var offs = q('[data-wd-offers]', c);
          if (offs) offs.hidden = held;
          if (on) had = true;
          else if (had || live) { had = false; live = false; if (document.contains(gt)) draw(); }
        }});
    } else if (live) followBuild(c);
    return c;
  }
  // A PAIRED COMPUTER THAT DOES NOT ANSWER JUST NOW (decision 3): asked after the page is drawn, never before it
  // (a silent computer answers nothing: lib/wordspage.py reach waits a few seconds at most).  An offer it made stays
  // listed, its button off while it is away.
  function reach(s, c) {
    getJ('/words/api/reach?' + pairQ()).then(function (r) {
      var away = (r.partners || []).filter(function (x) { return !x.answers; });
      var line = q('[data-wd-away]', c);
      if (!line || !document.contains(c)) return;
      if (!away.length) { line.hidden = true; return; }
      line.hidden = false;
      line.textContent = away.map(function (x) { return x.name; }).join(' and ') + (away.length > 1 ? ' do' : ' does') +
        ' not answer just now: the pack can come once ' + (away.length > 1 ? 'they answer' : 'it answers') + ' again.';
      away.forEach(function (x) {
        var gb = q('[data-wd-get="' + x.id + '"]', c);
        if (gb) gb.disabled = true;
      });
    }, function () {});
  }
  // THE PICTURES OF THIS PACK'S WORDS (finding 5): Settings' own job (/settings/api/arasaac/words, lane F), its size
  // and the room said first, as every download is
  var pictFollow = 0;
  function getPictures(s, c) {
    var pv = s.pictures || {}, pl = pv.plan || {}, dl = pl.download || pl.kept;
    var some = s.pictograms && pv.missing;   // a0.8.5 D1: only those the packs built again added
    var box = '<p><b>The pictures for Words</b>: ' + (some ? pv.missing + ' of the ' + plural(pv.ids || 0, 'ARASAAC pictogram') +
      ' the practice packs here name, not here yet, ' :
      plural(pv.ids || 0, 'ARASAAC pictogram') + ' the practice packs here name, ') +
      '<b data-dl>' + (dl ? size(dl) : 'its size is not known yet') + '</b> to download.</p>' + roomLine(s.free) +
      '<p class="wd-dim">ARASAAC’s pictograms (Sergio Palao, the Government of Aragón), CC BY-NC-SA 4.0. It goes on if ' +
      'you leave this page.</p>';
    sheet('Get the pictures for Words', box, [{label: 'Cancel', run: closeSheet},
      {label: 'Get' + (dl ? ' · ' + size(dl) : ''), primary: true, attr: 'data-wd-pictures-go', run: function (b) {
        b.disabled = true;
        postJ('/settings/api/arasaac/words', {}).then(function () {
          closeSheet(); say('Getting the pictures for Words…'); watchPictures(c);
        }, function (e) { b.disabled = false; say(e.message, true); });
      }}]);
  }
  function watchPictures(c) {
    clearTimeout(pictFollow);
    var line = here('[data-wd-pictures-line]', c), gp = here('[data-wd-pictures]', c);
    if (!line) return;
    if (gp) gp.disabled = true;
    line.textContent = 'getting…';
    getJ('/words/api/state?' + pairQ()).then(function (s) {
      if (s.pictograms && !(s.pictures && s.pictures.missing)) draw();
      else pictFollow = setTimeout(function () { watchPictures(c); }, 2500);
    }, function () { pictFollow = setTimeout(function () { watchPictures(c); }, 4000); });
  }
  function followBuild(c) {
    clearTimeout(follow);
    getJ('/words/api/build?' + pairQ()).then(function (r) {
      var b = r.build || {}, line = q('[data-wd-build-line]', c);
      if (!line || !document.contains(line)) return;
      if (b.state === 'running' || b.state === 'waiting') {
        q('span', line).textContent = b.line || 'Building';
        var st = q('[data-wd-build-stop]', line);
        if (st && !st.dataset.on && b.id) {
          st.dataset.on = '1';
          st.addEventListener('click', function () {
            st.disabled = true;
            postJ('/settings/api/tasks/act', {task: b.id, do: 'cancel'}).then(function () { followBuild(c); },
              function (e) { st.disabled = false; q('span', line).textContent = e.message; });
          });
        }
        var pr = q('progress', line);
        if (b.total) { pr.max = b.total; pr.value = b.done || 0; } else pr.removeAttribute('value');
        follow = setTimeout(function () { followBuild(c); }, 1500);
      } else draw();
    }, function () { follow = setTimeout(function () { followBuild(c); }, 4000); });
  }
  // the room left where the reading help's downloads and the pack go: one line for both sheets
  function roomLine(free) {
    return free != null ? '<p class="wd-dim" data-room>' + HERE[0].toUpperCase() + HERE.slice(1) + ' has ' + size(free) + ' free.</p>' : '';
  }
  // GET IT: the reading help's own two doors -- what it costs, then the download -- and its job table for how far
  function getCorpus(s, c, again) {
    var key = s.pair, label = 'Sentences for ' + s.lang.name + ' glossed in ' + s.gloss_lang.name;
    postJ('/lookup/api/plan', {kind: 'corpus', key: key}).then(function (p) {
      var dl = p.download || p.kept;
      var box = '<p><b>' + esc(label) + '</b>: <b data-dl>' + (dl ? size(dl) : 'its size is not known yet') + '</b> will be downloaded' +
        (p.kept && p.kept !== dl ? ', ' + size(p.kept) + ' kept' : '') + '.</p>' +
        // the sentences nobody translated, said apart (getcorpus.plan's `solo`): what they add to what is kept
        (p.solo ? '<p data-solo-size>Of that, ' + (p.solo_measured ? '' : 'about ') + '<b>' + size(p.solo) + '</b> are ' +
          'sentences nobody translated, for the words that have too few translated ones.</p>' : '') +
        (again ? '<p class="wd-dim">The sentences here are replaced when the new ones are ready, and the practice pack ' +
          'is built again from them.</p>' : '') +
        collectionsBox(p.collections || [], s.corpus) +
        roomLine(p.free) +
        (p.room ? '<p class="wd-warn" data-refused>' + esc(p.room) + '</p>' : '') +
        '<p class="wd-dim">Tatoeba’s sentences, CC BY 2.0 FR. It goes on if you leave this page.</p>';
      var colls = p.collections || [];
      // what the ticks leave out of the download: the plan counts the collections ticked when it was made
      function chosen(sh) {
        var leave = [], minus = 0;
        colls.forEach(function (x) {
          var box = q('[data-coll="' + x.key + '"]', sh.el), on = box && box.checked && !box.disabled;
          if (!on) leave.push(x.key);
          if (x.ticked && !on) minus += x.download || 0;
          if (!x.ticked && on) minus -= x.download || 0;
        });
        return {leave: leave, dl: dl ? dl - minus : dl};
      }
      var acts = [{label: p.room ? 'Close' : 'Cancel', run: closeSheet}];
      if (!p.room) acts.push({label: 'Get' + (dl ? ' · ' + size(dl) : ''), primary: true, attr: 'data-get-go', run: function (b) {
        b.disabled = true;
        var ch = chosen(sh);
        postJ('/lookup/api/getcorpus', {code: s.code, gloss: s.gloss, leave: ch.leave}).then(function () {
          closeSheet(); say('Getting the sentences…'); watchCorpus(s, c, true);
        }, function (e) { b.disabled = false; say(e.message, true); });
      }});
      var sh = sheet(again ? 'Get the sentences again' : 'Get the sentences', box, acts);
      qa('[data-coll]', sh.el).forEach(function (cb) {
        cb.addEventListener('change', function () {
          var ch = chosen(sh), go = q('[data-get-go]', sh.el);
          q('[data-dl]', sh.el).textContent = ch.dl ? size(ch.dl) : 'its size is not known yet';
          if (go) go.textContent = 'Get' + (ch.dl ? ' · ' + size(ch.dl) : '');
        });
      });
    }, function (e) { say(e.message, true); });
  }
  // THE COLLECTIONS FROM OUTSIDE TATOEBA (lib/outside/collect.py, the improvements' 6.8): each with its licence,
  // where it comes from and its size, every one ticked at first; one that cannot be had here says why
  // `cs` (a0.8.5): the sentences here (corpus_state), whose `new` and `older` collections are marked beside their tick
  function collectionsBox(colls, cs) {
    if (!colls.length) return '';
    var mark = {};
    ((cs && cs.new) || []).forEach(function (x) { mark[x.key] = 'new'; });
    ((cs && cs.older) || []).forEach(function (x) { mark[x.key] = 'older'; });
    var h = '<fieldset class="wd-colls" data-collections><legend>Sentences from other collections, fetched with ' +
      'Tatoeba’s. Each can be left out.</legend>';
    colls.forEach(function (x) {
      h += '<label class="wd-coll"><input type="checkbox" data-coll="' + esc(x.key) + '"' +
        (x.ticked ? ' checked' : '') + (x.why ? ' disabled' : '') + '> <b>' + esc(x.name) + '</b> (' + esc(x.licence) + ')' +
        (mark[x.key] === 'new' ? ' <span class="wd-tag" data-coll-mark="new">new since these sentences were fetched</span>' : '') +
        (mark[x.key] === 'older' ? ' <span class="wd-tag" data-coll-mark="older">fetched by an older Parseh</span>' : '') +
        ' — ' + (x.download ? size(x.download) : 'size not known') +
        (x.sentences ? ', about ' + String(x.sentences).replace(/\B(?=(\d{3})+(?!\d))/g, ' ') + ' ' +
          (x.kind === 'solo' ? 'sentences with no translation' : 'translated sentences') : '') +
        '<span class="wd-dim"> · ' + esc(x.where) + '</span>' +
        (x.why ? '<span class="wd-warn" data-coll-why> ' + esc(x.why) + '</span>' : '') +
        // a collection slow to fetch says so beside its tick (CoVoST: hundreds of small parts)
        (x.slow && !x.why ? '<span class="wd-warn" data-coll-slow> ' + esc(x.slow) + '</span>' : '') + '</label>';
    });
    return h + '</fieldset>';
  }
  /* FOLLOWING A DOWNLOAD TO ITS END (a0.8.8): what every watcher below keeps, so that a card never goes on offering
     what has been got.  ONE ANSWER THAT DOES NOT COME (the network gone for a moment, a server error) is asked for
     again after RETRY, never the end of the watch.  THE CARD MAY HAVE BEEN DRAWN AGAIN while its sheet was open (a
     build or another download ended): here() finds the line in the card that stands now.  AND A RUN THAT ENDED BETWEEN
     the state this card was drawn from (s.at, the server's clock) and the first look is an end like one seen. */
  var RETRY = 4000;
  function here(sel, c) { return q(sel, document.contains(c) ? c : root); }
  function endedSince(s, j) { return !!(j && !j.running && !j.waiting && j.finished && s.at && j.finished > s.at); }
  // `was`: a run was seen going on, or was just asked for; only its end redraws the page (a pair whose sentences are
  // here with a collection that could not be had keeps its button, and a redraw for a run long done would never stop)
  var corpusFollow = 0;
  function watchCorpus(s, c, was) {
    clearTimeout(corpusFollow);
    postJ('/lookup/api/corpora', {}).then(function (r) {
      var j = (r.jobs || {})[s.pair], line = here('[data-get-line]', c);
      if (!line) return;
      var buttons = function (off) {
        qa('[data-get-corpus], [data-get-again], [data-get-again-failed]', root).forEach(function (b) { b.disabled = off; });
      };
      if (j && (j.running || j.waiting)) {
        line.textContent = (j.say || j.line || 'getting…') + (j.total ? ' — ' + size(j.done) + ' of ' + size(j.total) : '');
        buttons(true);
        corpusFollow = setTimeout(function () { watchCorpus(s, c, true); }, 2000);
      } else if (j && j.error) { buttons(false); line.textContent = j.error; }
      else if (was || endedSince(s, j)) draw();
    }, function () {
      if (here('[data-get-line]', c)) corpusFollow = setTimeout(function () { watchCorpus(s, c, was); }, RETRY);
    });
  }

  function countsLine(n) {
    var bits = [];
    if (n.due) bits.push(n.due + ' due');
    if (n.added) bits.push(n.added + ' added by you');
    bits.push(n.new_room ? n.new_room + ' new words still today' : 'no more new words today');
    return bits.join(' · ');
  }
  function studyHref(f) {
    var p = [];
    Object.keys(f || {}).forEach(function (k) { if (f[k] !== '' && f[k] != null) p.push(k + '=' + encodeURIComponent(f[k])); });
    return 'study' + (p.length ? '?' + p.join('&') : '');
  }
  function studyCard(s) {
    var c = el('<div class="wd-card wd-studycard"><p class="wd-counts" data-counts></p>' +
      '<p class="wd-study-filter wd-choice-line" data-wd-choice-line hidden></p><p class="wd-row">' +
      '<a class="wd-btn wd-primary wd-big" data-study href="study">Study</a> ' +
      '<button type="button" class="wd-btn" data-wd-add-here>+ Add a word</button></p></div>');
    q('[data-counts]', c).textContent = countsLine(s.counts);
    // WHAT STUDY STUDIES (a0.8.5, point 5): the pair's choice with its count, and Change… (the chooser)
    if (s.levels) {
      var line = q('[data-wd-choice-line]', c);
      getJ('/words/api/choices?' + pairQ()).then(function (d) {
        // said as the study page says it (the store's own `said`, with its count)
        choiceLine(line, d.said || {}, function () { studyChooser({chosen: function () { draw(); }}); });
      }, function () {});
    }
    q('[data-wd-add-here]', c).addEventListener('click', function () { addWord(draw); });
    return c;
  }
  // A LEVEL'S NAME: "Level 2", and "Level 2 · A2" where the person's own CEFR list names the band (lib/wordlevels.py)
  var NAMES = {};
  function levelName(n) { return 'Level ' + n + (NAMES[n] ? ' · ' + NAMES[n] : ''); }
  function levelsSaid(s) {
    var named = Object.keys(NAMES).length;
    if (named) return 'Bands of rarity: level 1 holds the commonest words. The CEFR names come from your own list for ' +
      esc(s.lang.name) + ': each named band is called by the level most of its listed words carry.';
    if (s.cefr && s.cefr.have) return 'Bands of rarity: level 1 holds the commonest words. Your CEFR list names none of ' +
      'them: no band has ' + (s.cefr.name_min || 20) + ' of its words.';
    return 'Bands of rarity: level 1 holds the commonest words. They are not CEFR levels.';
  }
  /* THE ORDER, SAID (a0.8.5, the books-first brief D): the next new word is drawn among the lowest level not finished,
     the commoner likelier; the due reviews are drawn in a random order (wordstore, the meanings session's part C) */
  var ORDER_NEW = 'New words come at random, the commoner ones more often; reviews come in a random order.';
  var ORDER_SENT = 'Sentences from your own books and videos come first; the others follow, each a little less often.';
  function levelsList(ns) {
    ns = ns.slice().sort(function (a, b) { return a - b; });
    if (ns.length === 1) return 'level ' + ns[0];
    return 'levels ' + ns.slice(0, -1).join(', ') + ' and ' + ns[ns.length - 1];
  }
  /* THE LEVELS CARD SAYS THE LEVELS; WHAT TO STUDY IS CHOSEN IN ONE PLACE (a0.8.5, the seven points, point 5).  Until
     a0.8.5 this card chose too (a box a level, a Topic select, "Study these"), the Topics card's Study went to its topic
     at every level, and the Study button took neither: "theme and levels are independent things", the owner said.  Now
     each level is a row with its counts, and "Choose what to study…" opens the chooser (studyChooser below). */
  function levelsCard(s) {
    var c = el('<div class="wd-card" data-wd-levels-card><h2 class="wd-h2">Levels</h2><p class="wd-dim" data-levels-said>' +
      levelsSaid(s) + ' <span data-wd-order-new>' + ORDER_NEW + '</span></p>' +
      '<ul class="wd-rows" data-levels></ul>' +
      '<p class="wd-row"><button type="button" class="wd-btn" data-wd-choose aria-haspopup="dialog">Choose what to study…</button></p></div>');
    var ul = q('[data-levels]', c);
    // A BAND IS A LEVEL ONLY WHEN ENOUGH OF ITS WORDS HAVE SENTENCES (docs/words.md "Levels"): Persian's
    // fourth band has a few words with three sentences, and is said in one line instead of offered; a
    // small corpus whose every band is thin still offers them all, or nothing could be studied
    var anyReady = s.levels.some(function (L) { return L.ready !== false; });
    var shown = s.levels.filter(function (L) { return !anyReady || L.ready !== false; });
    var thin = s.levels.filter(function (L) { return anyReady && L.ready === false; });
    var rest = thin.reduce(function (n, L) { return n + L.words; }, 0);
    if (rest) c.insertBefore(el('<p class="wd-dim" data-thin></p>'), q('[data-wd-choose]', c).parentNode).textContent =
      plural(rest, 'rarer word') + (rest === 1 ? ' has' : ' have') + ' too few sentences to make a level of their own; they come after the last level.';
    shown.forEach(function (L) {
      var li = el('<li class="wd-r wd-lv" data-level="' + L.level + '"><span class="wd-rname"></span><span class="wd-rcount"></span></li>');
      q('.wd-rname', li).textContent = levelName(L.level);
      q('.wd-rcount', li).textContent = plural(L.words, 'word') + ' · ' + L['new'] + ' new · ' + L.learning + ' learning · ' +
        L.known + ' known' + (L.placed ? ' · ' + L.placed + ' below your start' : '');
      ul.appendChild(li);
    });
    q('[data-wd-choose]', c).addEventListener('click', function () { studyChooser({go: true}); });
    return c;
  }

  /* ================ WHAT TO STUDY: A TOPIC AND ITS LEVELS, CHOSEN TOGETHER (a0.8.5, the seven points, point 5) ======
     ONE choice per pair (wordstore.study_choice, in pair.json, which sync carries), studied by every session that
     names no filter of its own (a set, Cram… and an old link still do).  The chooser is a sheet (sheet(): Esc, the
     backdrop, Android's back, the focus back): every topic as a row -- Every topic, Added by me, his books and videos,
     the topics -- with its counts, and the chosen row's levels as buttons, several at once (the owner, 7 December),
     none being Every level; each says how many words wait there, new and due (GET /words/api/choices), so nobody
     chooses an empty crossing blind, and a level with no word of the topic cannot be pressed.  On a computer the
     rows are a table, the levels its columns, every cell pressable; on the phone layout and in the app the chosen
     row's levels wrap under it (words.css), and the sheet scrolls inside itself. */
  function countSaid(n, short) {
    if (!n) return '';
    if (short) return n.words ? n.words + (n.due ? ' · ' + n.due + ' due' : '') : '—';
    return plural(n.words, 'word') + (n.new ? ', ' + n.new + ' new' : '') + (n.due ? ', ' + n.due + ' due' : '');
  }
  function choiceName(topicSaid, levels) {
    var lv = levels && levels.length ? levelsList(levels) : 'every level';
    return (topicSaid || 'Every topic') + ', ' + lv;
  }
  function rowName(R) {
    return R.kind === 'every' ? 'Every topic' : R.kind === 'added' ? 'Added by me' : topicName(R.name);
  }
  function chosenCount(R, levels, only) {
    if (!R) return null;
    if (only && R.only) R = R.only;
    if (!levels || !levels.length) return R.all;
    var n = {words: 0, 'new': 0, due: 0};
    levels.forEach(function (lv) { var c = R.cells[String(lv)] || {}; n.words += c.words || 0; n['new'] += c['new'] || 0; n.due += c.due || 0; });
    return n;
  }
  function saveChoice(ch) {
    return postJ('/words/api/settings', pairBody({changes: {study_choice: {topic: ch.topic || '', levels: ch.levels || [],
      only: !!ch.only}}}));
  }
  // opts: {topic: a row to open on, go: true to go to the study page once chosen, chosen: fn(choice) instead}
  function studyChooser(opts) {
    opts = opts || {};
    var box = el('<div class="wd-wt" data-wd-what><p class="wd-dim wd-wt-help">Choose a topic, then its levels: several at ' +
      'once, or none for every level. Each says how many words wait there.</p>' +
      '<input type="search" class="wd-in wd-wt-find" data-wd-ch-find placeholder="Find a topic" aria-label="Find a topic" ' +
      'autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search">' +
      '<div class="wd-wt-rows" data-wd-ch-rows><p class="wd-dim">Counting…</p></div>' +
      '<p class="wd-dim" data-wd-ch-none role="status" hidden></p>' +
      '<label class="wd-wt-only" data-wd-ch-only hidden><input type="checkbox"> <span></span></label>' +
      '<p class="wd-wt-said" data-wd-ch-said role="status" aria-live="polite"></p></div>');
    var st = {topic: '', levels: [], only: false}, data = null, rowsBox = q('[data-wd-ch-rows]', box);
    var said = q('[data-wd-ch-said]', box), onlyL = q('[data-wd-ch-only]', box), onlyB = q('input', onlyL);
    var sh = sheet('What to study', box, [{label: 'Study this', primary: true, attr: 'data-wd-ch-go', run: function (b) {
      b.disabled = true;
      saveChoice(st).then(function () {
        closeSheet();
        if (opts.chosen) opts.chosen(st);
        else if (opts.go) location.href = 'study';
      }, function (e) { b.disabled = false; say(e.message, true); });
    }}]);
    sh.el.querySelector('.wd-sheet').classList.add('wd-sheet-wide');
    var go = q('[data-wd-ch-go]', sh.el);
    function rowOf(t) { return (data.rows || []).filter(function (R) { return R.topic === t; })[0]; }
    function update() {
      var R = rowOf(st.topic);
      qa('.wd-wt-row', rowsBox).forEach(function (row) {
        var on = row.getAttribute('data-topic') === st.topic;
        row.classList.toggle('wd-on', on);
        q('.wd-wt-topic', row).setAttribute('aria-pressed', String(on));
        qa('.wd-wt-cell', row).forEach(function (b) {
          var lv = b.getAttribute('data-level');
          b.setAttribute('aria-pressed', String(on && (lv === '' ? !st.levels.length : st.levels.indexOf(+lv) >= 0)));
        });
      });
      var shelf = R && (R.kind === 'book' || R.kind === 'video');
      onlyL.hidden = !shelf;
      if (shelf) q('span', onlyL).textContent = 'Only sentences from this ' + R.kind;
      if (!shelf) st.only = false;
      onlyB.checked = st.only;
      var n = chosenCount(R, st.levels, st.only);
      said.textContent = R ? choiceName(rowName(R), st.levels) + ': ' + countSaid(n) + '.' : '';
      // an empty crossing is never chosen blind: said, and Study this is not pressable
      var empty = !n || !n.words;
      go.disabled = empty;
      if (empty && R) said.textContent += ' Nothing to study there.';
    }
    function draw() {
      rowsBox.textContent = '';
      var lvs = data.levels || [];
      rowsBox.style.setProperty('--wd-wt-cols', String(lvs.length + 1));
      // the table's head on a computer (words.css shows it only there)
      var head = el('<div class="wd-wt-row wd-wt-headrow" aria-hidden="true"><span class="wd-wt-topic">Topic</span>' +
        '<span class="wd-wt-cells"><span class="wd-wt-cell">Every level</span></span></div>');
      lvs.forEach(function (lv) { q('.wd-wt-cells', head).appendChild(el('<span class="wd-wt-cell"></span>')).textContent = levelName(lv); });
      rowsBox.appendChild(head);
      (data.rows || []).forEach(function (R) {
        var name = rowName(R);
        var row = el('<div class="wd-wt-row" role="group"><button type="button" class="wd-wt-topic"><span class="wd-wt-name"></span>' +
          '<small class="wd-wt-n"></small></button><span class="wd-wt-cells"></span></div>');
        row.setAttribute('data-topic', R.topic);
        row.setAttribute('data-find', topicFold(name));
        row.setAttribute('aria-label', name);
        q('.wd-wt-name', row).textContent = name;
        q('.wd-wt-n', row).textContent = countSaid(R.all);
        var cells = q('.wd-wt-cells', row);
        var every = el('<button type="button" class="wd-wt-cell" data-level=""><span class="wd-wt-lv">Every level</span><small></small></button>');
        q('small', every).textContent = countSaid(R.all, true);
        every.setAttribute('aria-label', name + ', every level: ' + countSaid(R.all));
        cells.appendChild(every);
        lvs.forEach(function (lv) {
          var n = R.cells[String(lv)] || {words: 0, 'new': 0, due: 0};
          var b = el('<button type="button" class="wd-wt-cell"><span class="wd-wt-lv"></span><small></small></button>');
          b.setAttribute('data-level', String(lv));
          q('.wd-wt-lv', b).textContent = levelName(lv);
          q('small', b).textContent = countSaid(n, true);
          b.setAttribute('aria-label', name + ', ' + levelName(lv) + ': ' + (n.words ? countSaid(n) : 'no word'));
          // a crossing with no word cannot be chosen (Added by me: its words keep no level of the pack's)
          b.disabled = !n.words;
          cells.appendChild(b);
        });
        q('.wd-wt-topic', row).addEventListener('click', function () {
          if (st.topic !== R.topic) { st.topic = R.topic; st.levels = []; st.only = false; }
          update();
        });
        cells.addEventListener('click', function (e) {
          var b = e.target.closest && e.target.closest('.wd-wt-cell');
          if (!b || b.disabled) return;
          var lv = b.getAttribute('data-level');
          if (st.topic !== R.topic) { st.topic = R.topic; st.levels = lv === '' ? [] : [+lv]; st.only = false; }
          else if (lv === '') st.levels = [];
          else {
            var i = st.levels.indexOf(+lv);
            if (i >= 0) st.levels.splice(i, 1); else st.levels.push(+lv);
            st.levels.sort(function (a, b) { return a - b; });
          }
          update();
        });
        rowsBox.appendChild(row);
      });
      update();
      var on = q('.wd-wt-row.wd-on', rowsBox);
      if (on && on.scrollIntoView) on.scrollIntoView({block: 'nearest'});
    }
    onlyB.addEventListener('change', function () { st.only = onlyB.checked; update(); });
    var find = q('[data-wd-ch-find]', box), none = q('[data-wd-ch-none]', box);
    find.addEventListener('input', function () {
      var want = topicFold(find.value), n = 0;
      qa('.wd-wt-row[data-find]', rowsBox).forEach(function (row) {
        var show = !want || row.getAttribute('data-find').indexOf(want) >= 0 || row.classList.contains('wd-on');
        row.hidden = !show;
        if (show) n++;
      });
      none.hidden = !want || n > 0;
      none.textContent = want && !n ? 'No topic matches “' + find.value.trim() + '”.' : '';
    });
    find.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && find.value) { find.value = ''; find.dispatchEvent(new Event('input')); e.preventDefault(); e.stopPropagation(); }
    });
    go.disabled = true;
    getJ('/words/api/choices?' + pairQ()).then(function (d) {
      if (!sheetOpen || !box.isConnected) return;
      data = d;
      var ch = d.choice || {};
      st = {topic: ch.topic || '', levels: (ch.levels || []).slice(), only: !!ch.only};
      if (opts.topic != null && opts.topic !== st.topic) st = {topic: opts.topic, levels: [], only: false};
      if (!rowOf(st.topic)) st = {topic: '', levels: [], only: false};
      draw();
    }, function (e) { rowsBox.textContent = ''; rowsBox.appendChild(el('<p class="wd-warn"></p>')).textContent = e.message; });
    // the find field takes the focus only on a computer: on a phone it would bring the keyboard over the rows
    if (PHONE) setTimeout(function () { try { q('.wd-x', sh.el).focus(); } catch (e) {} }, 40);
    return sh;
  }
  /* THE CHOICE, SAID WITH ITS COUNT, AND ITS CHANGE… (the study page's line and the pair page's Study card) */
  function choiceLine(line, f, onChange) {
    line.textContent = '';
    if (!f) { line.hidden = true; return; }
    line.hidden = false;
    var topic = f.own_set ? 'your set ' + f.name : f.topic === 'added' || f.name === 'Added by me' ? 'Added by me' :
      f.name ? topicName(f.name) : '';
    var t = 'Studying: ' + (f.own_set && !(f.levels && f.levels.length) ? topic : choiceName(topic, f.levels)) +
      (f.count ? ': ' + countSaid(f.count) : '') + '.';
    if (f.only) t += ' Only its own sentences' + (f.only.without ? ': ' + f.only.without + ' of its ' + plural(f.only.words, 'word') +
      ' have none there and are not asked here.' : '.');
    line.appendChild(el('<span data-wd-choice-said></span>')).textContent = t;
    if (onChange && !f.own_set) {
      var b = el('<button type="button" class="wd-btn small wd-wt-change" data-wd-choose aria-haspopup="dialog">Change…</button>');
      b.setAttribute('aria-label', 'Change what to study');
      b.addEventListener('click', onChange);
      line.appendChild(document.createTextNode(' '));
      line.appendChild(b);
    }
  }
  /* WHERE THE LEVELS COME FROM (lane I): what ranks the words -- a frequency list, fetched here, or the sentences'
     own count -- and what names the bands -- nothing, or the person's own CEFR list, imported here */
  var freqFollow = 0;
  // A CARD THAT FOLDS ON A PHONE (finding 17: the pair's page was four to seven screens there): open on a computer,
  // closed on a phone, its heading the summary; opened or closed, it stays so when the page is drawn again
  var FOLD = {};
  // `closed`: an explanation, folded everywhere until opened (a0.8.5, the UI review D3), its summary saying the one
  // thing it offers, if any (offerSaid)
  function fold(c, key, closed) {
    c.open = key in FOLD ? FOLD[key] : !(PHONE || closed);
    c.addEventListener('toggle', function () { FOLD[key] = c.open; });
    return c;
  }
  function offerSaid(c) {
    var sum = c.querySelector('summary');
    if (!sum) return;
    var old = q('[data-wd-fold-offer]', sum);
    if (old) old.remove();
    var bs = qa('button, a.wd-btn', c).filter(function (b) {
      return !sum.contains(b) && !b.closest('[hidden]') && !b.disabled && b.textContent.trim();
    });
    if (!bs.length) return;
    var said = function (b) { return b.textContent.trim().split(' · ')[0].replace(/…$/, ''); };
    var span = el('<span class="wd-fold-offer" data-wd-fold-offer></span>');
    span.textContent = ' · ' + said(bs[0]) + (bs.length > 1 ? ' and ' + (bs.length - 1) + ' more' : '');
    sum.appendChild(span);
  }
  function listed(xs) { return xs.length > 1 ? xs.slice(0, -1).join(', ') + ' and ' + xs[xs.length - 1] : xs[0] || ''; }
  /* WHAT THIS DECK NEEDS (a0.8.11; lib/deckneeds.py, docs/words.md), a computer's only, in place of the lines the pack's card
     and the levels' card had each for itself: every part with what it is for, whether it is here, and, where it is not, its
     own button with its size; "Get everything" gets them one after another and builds the pack.  The two parts that are a
     choice (the word analyzer, the sentence model) have a page of their own, and are not in it. */
  function needRow(id, state, name, say, acts) {
    var tags = {here: 'here', missing: 'not here', again: 'here, can be got again', choice: 'optional, not here', skip: 'not to be had', some: 'some are not here'};
    return '<li class="wd-need" data-need="' + esc(id) + '" data-need-state="' + state + '"><p class="wd-need-h"><b>' + esc(name) + '</b> <span class="wd-tag">' +
      tags[state] + '</span></p>' + say + (acts ? '<p class="wd-row">' + acts + '</p>' : '') + '</li>';
  }
  // open by itself, and above the levels, where there is no pack yet or nothing to build one from, where the sentences are to
  // be got again, and where pictures the pack names are not here; else folded, its heading saying what it offers
  function needsAsks(s) {
    return !!s.needs && (!/^(current|behind)$/.test((s.pack || {}).state) || !s.corpus.installed || s.needs.rows.some(function (r) {
      return r.id === 'sentences' && r.again || r.id === 'pictures' && !r.have && r.named; }));
  }
  function needsCard(s) {
    var n = s.needs, p = s.pack || {}, L = esc(s.lang.name), b = s.build, ok = p.state === 'current' || p.state === 'behind';
    var live = b && (b.state === 'running' || b.state === 'waiting'), offerFirst = !ok && (s.offers || []).length > 0;
    var fetched = !!(ok && p.fetched_from_id), miss = (b && b.state === 'done' && b.missing) || {}, by = {};
    n.rows.forEach(function (r) { by[r.id] = r; });
    var dim = function (t, a) { return '<p class="wd-dim"' + (a ? ' ' + a : '') + '>' + t + '</p>'; };
    var btn = function (a, label, dl, line, primary) {
      return '<button type="button" class="wd-btn' + (primary ? ' wd-primary' : '') + '" ' + a + '>' + esc(label) + (dl ? ' · ' + size(dl) : '') + '…</button> <span class="wd-dim" ' + line + '></span>';
    };
    var lost = function (r) { return miss[r.id] ? ' The last build could not get it (' + esc(miss[r.id]) + ').' : ''; };
    var DRAW = {
      dictionary: function (r) {
        var dp = s.dict_plan || {}, dl = r.download, name = 'The dictionary for ' + s.lang.name;
        var dsz = dl ? ' (about ' + size(dl) + ' to download' + (dp.plan && dp.plan.kept ? ', ' + size(dp.plan.kept) + ' kept' : '') + ')' : '';
        if (r.again) return needRow(r.id, 'again', name, dim('It was fetched before Parseh kept Wiktionary’s examples, so the pack has none of the dictionary’s ' +
          'own sentences. Fetching it again gives them' + dsz + '; then build the pack again.', 'data-wd-dict'), btn('data-wd-dict-get', 'Fetch the dictionary again', dl, 'data-wd-dict-line'));
        if (r.have) return needRow(r.id, 'here', name, dim('It puts a word’s forms under one entry, and gives its meanings and examples.'));
        return needRow(r.id, 'missing', name, dp.fetch ? dim((miss.dict ?
          'The last build could not get the dictionary for ' + L + ' (' + esc(miss.dict) + '), so its words ' +
          'are not grouped and glossed by it. The next build tries again' + dsz :
          'There is no dictionary for ' + L + ' on ' + HERE + ', and its sentences cannot tell a word’s forms ' +
          'and meanings alone (most words appear in one or two of them), so the build first gets the dictionary' + dsz) +
          ': Wiktionary, extracted by kaikki.org, CC BY-SA 4.0.' + (miss.dict ? '' : ' Without a network the pack is built without it.'),
          'data-wd-build-dict' + (miss.dict ? ' data-wd-missed' : '')) :
          dim((miss.dict ? 'The last build could not get it (' + esc(miss.dict) + '). ' : '') + 'It puts a word’s forms under one entry, and gives its meanings and examples: ' +
            'Wiktionary, extracted by kaikki.org, CC BY-SA 4.0.' + (ok ? ' Build the pack again once it is here.' : '')), btn('data-wd-dict-get', 'Get the dictionary', dl, 'data-wd-dict-line'));
      },
      sentences: function (r) {
        var name = 'Sentences with a translation', cs = s.corpus;
        if (r.have) return needRow(r.id, r.again ? 'again' : 'here', name, dim((cs.pairs ? esc(cs.pairs) + ' pairs. ' : '') + 'The words, their levels and the exercises are made from them.') + sentencesSaid(s));
        return needRow(r.id, 'missing', name, dim('The words, their levels and the exercises are made from them: Tatoeba’s, and those of the other collections you tick.' +
          (r.after ? ' ' + L + ' is written without spaces, and its dictionary cuts them into words: it comes first.' : '')),
          btn('data-get-corpus' + (ok ? ' data-and-build' : '') + (r.after ? ' disabled' : ''), ok ? 'Get the sentences and build' : 'Get the sentences here', r.download, 'data-get-line',
            p.state === 'behind' && !(fetched && p.action === 'sync')));
      },
      freq: function (r) {
        var pp = s.pack_plan || {}, fdl = r.download, name = 'A frequency list for ' + s.lang.name;
        if (r.have) return needRow(r.id, 'here', name, dim('It ranks the words as people say them: Where the levels come from says how.'));
        return needRow(r.id, 'missing', name, pp.freq ? dim((miss.freq ?
          'The last build could not get the frequency list for ' + L + ' (' + esc(miss.freq) + '), so its words ' +
          'are ranked by the sentences, where most words appear in one or two. The next build tries again' :
          L + '’s sentences cannot tell common words from rare ones: most words appear in one or two of ' +
          'them, so the build first gets the frequency list for ' + L) +
          (fdl ? ' (' + size(fdl) + ')' : '') + ': counted in film and television subtitles ' +
          '(Hermit Dave’s FrequencyWords, CC BY-SA 4.0)' + (miss.freq ? '.' : ', it ranks the words. Without a network ' +
          'the build ranks them by the sentences.'), 'data-wd-build-freq' + (miss.freq ? ' data-wd-missed' : '')) :
          dim((miss.freq ? 'The last build could not get it (' + esc(miss.freq) + '). ' : '') + 'Counted in film and television subtitles (Hermit Dave’s FrequencyWords, CC BY-SA 4.0), it ranks the words as people say them; ' +
            'without it the sentences rank them.' + (pp.why === 'removed' ? ' You removed it.' : '')), btn('data-wd-freq-get', 'Get the frequency list', fdl, 'data-wd-freq-line'));
      },
      pictures: function (r) {
        if (r.have) return needRow(r.id, 'here', 'Pictures', dim('ARASAAC’s pictograms, for the words that have one.'));
        return needRow(r.id, r.again ? 'some' : 'missing', 'Pictures', picturesSaid(s) || dim('ARASAAC’s pictograms (CC BY-NC-SA 4.0), for the words that have one: they can be got once the pack is built.'));
      },
      analyzer: function (r) {
        var used = p.analyzer && p.analyzer.used;
        return needRow(r.id, r.have ? 'here' : 'choice', 'The word analyzer for ' + s.lang.name, ok && !fetched ? dim(used ?
          'The pack here was built with the word analyzer: a tapped word says what it is in its sentence where the ' +
          'analyzer’s reading agreed with the pack.' :
          'The pack here was built without the word analyzer' + (r.have ? '; the next build uses it.' :
            '. It is installed under Settings → Linguistic analysis, and the next ' +
            'build then says what a tapped word is in its sentence.'), 'data-wd-analyzer-note') :
          dim('A pack built with it says what a tapped word is in its sentence.'), r.have ? '' : '<a class="wd-btn" data-need-page href="' + esc(r.page) + '">Settings → Linguistic analysis</a>');
      },
      model: function (r) {
        if (r.have) return needRow(r.id, 'here', 'The sentence model', dim('The practice pack’s card says whether the next build uses it.'));
        return needRow(r.id, 'choice', 'The sentence model', dim('An optional sentence model can read each ' +
          'sentence beside its translation when the pack is built, and leave out the ones joined through English ' +
          'that say different things. The build then takes about twice as long.', 'data-wd-sentmodel-note data-wd-sentmodel-none'),
          '<a class="wd-btn" data-need-page href="' + esc(r.page) + '">Settings → Sentence model</a>');
      }
    };
    var en = n.english || {}, lines = (en.lines || []).slice(1), enSaid = false;
    function english(r) {
      var id = r.id.slice(8), why = '', out = '';
      if (miss[id]) out = dim('The last build went without ' + esc(r.name) +
        ' (' + esc(miss[id]) + ')' + (r.have ? ', which is here now.' : '. The next build tries again.'), 'data-wd-build-bridge-missed="' + esc(id) + '"');
      var name = r.name[0].toUpperCase() + r.name.slice(1);
      if (r.have) return needRow(r.id, 'here', name, out || dim('It helps find each word’s meaning.'));
      if (!enSaid && !r.skip) {
        enSaid = true;
        why = '<li class="wd-need wd-dim" data-wd-build-bridge><p>' + esc(en.lines[0].replace(/:$/, '.')) + '</p><p>Without a network, or without room for a piece, the pack is built without it ' +
          'and says so.</p></li>';
      }
      var line = lines.filter(function (x) { return x.indexOf(r.skip ? 'Without ' + r.name : name) === 0; })[0] || '';
      // ("The English dictionary (Wiktionary via kaikki.org, CC BY-SA 4.0): 3.43 GB to download, 437 MB kept": its name is the row's)
      line = line.slice(line.indexOf(name) === 0 ? name.length + 1 : 0).replace(/^\((.*)\)(, [^:]*)?: (.*)$/, function (_, by, what, sz) { return by + (what || '') + '. ' + sz + '.'; });
      return why + needRow(r.id, r.skip ? 'skip' : 'missing', name, (line ? dim(esc(line), 'data-wd-bridge-piece') : '') + out,
        r.skip ? '' : btn('data-wd-piece-get="' + esc(r.id) + '"', 'Get it', r.download, 'data-wd-piece-line="' + esc(r.id) + '"'));
    }
    function sounds(r) {
      var x = (s.sound_lists || []).filter(function (y) { return 'sounds:' + y.key === r.id; })[0];
      return needRow(r.id, x.have ? 'here' : 'missing', x.name, dim(x.have
        ? plural(x.words || 0, 'word') + ': the line reads with it the words ' + L + '’s dictionary gives no ' +
          'sound, each said to be ' + esc(x.name) + '’s. A build keeps what it read in the pack.'
        : 'The line leaves a word the dictionary gives no sound as a gap (…). ' + esc(x.name) + ', a list of how ' + L +
          ' words are said (sounds only, no meanings), reads most of them' + (x.example && x.example.length > 1 ?
          ' (<span lang="' + esc(s.lang.code) + '">' + esc(x.example[0]) + '</span> ' + esc(x.example[1]) + ')' : '') +
          '.' + lost(r) + (ok ? ' Build the pack again once it is here.' : ''), 'data-wd-sounds data-sounds="' + (x.have ? 'here' : 'none') + '"'),
        x.have ? '' : btn('data-wd-sounds-get="' + esc(x.key) + '"', 'Get ' + x.name, x.download, 'data-wd-sounds-line'));
    }
    var draw1 = function (r) { return r.id.indexOf('english:') === 0 ? english(r) : r.id.indexOf('sounds:') === 0 ? sounds(r) : DRAW[r.id](r); };
    var asks = n.rows.filter(function (r) { return !r.have || r.again; }), rest = n.rows.filter(function (r) { return r.have && !r.again; });
    var get = n.get.map(function (id) { return by[id]; });
    var total = (n.download ? ' · ' + size(n.download) : '') + (n.unknown && n.download ? ' and more' : '');
    var c = fold(el('<details class="wd-card wd-fold" data-wd-needs><summary class="wd-h2">What this deck needs<span class="wd-fold-offer" data-wd-needs-said></span></summary></details>'), 'needs', true);
    var again = n.rows.filter(function (r) { return r.have && r.again; }).length;
    q('[data-wd-needs-said]', c).textContent = ' · ' + listed((n.missing ? [n.missing + ' not here'] : []).concat(again ? [again + ' to get again'] : [])) + (n.missing || again ? '' : 'all of it is here');
    if (!('needs' in FOLD) && needsAsks(s)) c.open = true;
    var h = '';
    if (get.length && !live && !(get.length === 1 && get[0].id === 'pictures')) h += '<p class="wd-row"><button type="button" class="wd-btn' + (!ok && !offerFirst && !s.corpus.installed ? ' wd-primary' : '') +
      '" data-wd-needs-all>Get everything and build' + (ok ? ' again' : '') + total + '…</button></p>';
    c.appendChild(el('<div data-wd-needs-body>' + h + '<ul class="wd-needs">' + asks.map(draw1).join('') + rest.map(draw1).join('') + '</ul></div>'));
    var on = function (sel, f) { var x = q(sel, c); if (x) x.addEventListener('click', f); return x; };
    on('[data-wd-needs-all]', function () { getEverything(s, get, total, n.rows.filter(function (r) { return r.have && r.again; })); });
    if (on('[data-get-corpus]', function () { getCorpus(s, c); })) watchCorpus(s, c);
    if (on('[data-get-again-failed]', function () { getCorpus(s, c, true); })) watchCorpus(s, c);
    if (on('[data-get-again]', function () { getCorpus(s, c, true); })) watchCorpus(s, c);
    if (on('[data-wd-cut-go]', function () { cutAgain(s, c); })) watchCut(s, c, true);
    on('[data-wd-cut-stop]', function () { postJ('/lookup/api/stop', {kind: 'cut', key: s.pair}).then(function () { watchCut(s, c); }); });
    if (on('[data-wd-dict-get]', function () { getDict(s, c, !by.dictionary.have); })) watchDict(s, c, true);
    if (on('[data-wd-freq-get]', function () { getFreq(s, c); })) watchFreq(s, c, true);
    on('[data-wd-pictures]', function () { getPictures(s, c); });
    (s.sound_lists || []).forEach(function (x) {
      if (on('[data-wd-sounds-get="' + x.key + '"]', function () { getSounds(s, c, x); })) watchSounds(s, c, x, true);
    });
    n.rows.forEach(function (r) {
      if (r.id.indexOf('english:') === 0 && on('[data-wd-piece-get="' + r.id + '"]', function () { getPiece(s, c, r); })) watchPiece(s, c, r, true);
    });
    return c;
  }
  // GET EVERYTHING: what it gets and how much, said first; then one task, the pack's build, with its bar and Stop on the
  // pack's card (wordspage._build_work)
  function getEverything(s, get, total, again) {
    var NAMES = {dictionary: 'the dictionary for ' + s.lang.name, sentences: 'the sentences, with the collections you have not left out', freq: 'the frequency list for ' + s.lang.name,
      pictures: 'the pictures of the pack’s words, once it is built'};
    var box = '<p>One after another:</p><ul data-wd-needs-list>' + get.map(function (r) {
      return '<li>' + esc(NAMES[r.id] || r.name) + (r.download ? ' · ' + size(r.download) : '') + '</li>';
    }).join('') + '</ul><p>Then the practice pack is built' + (/current|behind/.test((s.pack || {}).state) ? ' again' : '') + '. What cannot be had is left out, and said.</p>' +
      // (what is here already is not got again by it: a dictionary can be a gigabyte)
      (again.length ? '<p class="wd-dim" data-wd-needs-not>Not ' + listed(again.map(function (r) { return r.id === 'dictionary' ? 'the dictionary' : 'the sentences'; })) +
        ', here already: ' + (again.length > 1 ? 'each is' : again[0].id === 'dictionary' ? 'it is' : 'they are') + ' got again from ' + (again.length > 1 ? 'its' : again[0].id === 'dictionary' ? 'its' : 'their') + ' own button.</p>' : '') + roomLine(s.free) +
      '<p class="wd-dim">It goes on if you leave this page, and Stop keeps what has come.</p>';
    sheet('Get everything', box, [{label: 'Cancel', run: closeSheet}, {label: 'Get everything' + total, primary: true, attr: 'data-wd-needs-go', run: function (b) {
      b.disabled = true;
      postJ('/words/api/build', pairBody({everything: true})).then(function () { closeSheet(); draw(); }, function (e) { b.disabled = false; say(e.message, true); });
    }}]);
  }
  // A PIECE OF ENGLISH'S MATERIAL BY ITSELF: the reading help's own doors
  function getPiece(s, c, r) {
    var kind = r.door[0], key = r.door[1];
    postJ('/lookup/api/plan', {kind: kind, key: key}).then(function (p) {
      var dl = p.download || p.kept;
      sheet('Get ' + r.name, '<p><b>' + esc(r.name[0].toUpperCase() + r.name.slice(1)) + '</b>: <b data-dl>' + (dl ? size(dl) : 'its size is not known yet') + '</b> will be downloaded' +
        (p.kept && p.kept !== dl ? ', ' + size(p.kept) + ' kept' : '') + '.</p>' + roomLine(p.free) + (p.room ? '<p class="wd-warn" data-refused>' + esc(p.room) + '</p>' : '') +
        '<p class="wd-dim">It goes on if you leave this page.</p>',
      [{label: p.room ? 'Close' : 'Cancel', run: closeSheet}].concat(p.room ? [] : [{label: 'Get' + (dl ? ' · ' + size(dl) : ''), primary: true, attr: 'data-wd-piece-go', run: function (b) {
        b.disabled = true;
        postJ('/lookup/api/get' + kind, kind === 'dict' ? {code: key} : {code: key.split('-')[0], gloss: key.split('-')[1]}).then(function () {
          closeSheet(); say('Getting ' + r.name + '…'); watchPiece(s, c, r);
        }, function (e) { b.disabled = false; say(e.message, true); });
      }}]));
    }, function (e) { say(e.message, true); });
  }
  function cutAgain(s, c) {
    var b = here('[data-wd-cut-go]', c);
    if (b) b.disabled = true;
    postJ('/lookup/api/getcut', {code: s.code, gloss: s.gloss}).then(function () { watchCut(s, c); },
      function (e) { if (b) b.disabled = false; say(e.message, true); });
  }
  var cutFollow = 0;
  function watchCut(s, c, quiet) {
    clearTimeout(cutFollow);
    postJ('/lookup/api/corpora', {}).then(function (a) {
      var j = (a.cuts || {})[s.pair], line = here('[data-wd-cut-line]', c), b = here('[data-wd-cut-go]', c), x = here('[data-wd-cut-stop]', c);
      if (!line || !j) return;
      var on = j.running || j.waiting;
      if (b) b.disabled = !!on;
      if (x) x.hidden = !on;
      if (on) {
        line.textContent = (j.say || 'cutting…') + (j.phase === 'build' && j.total ? ' — ' + Math.floor(100 * j.done / j.total) + '%' : '');
        cutFollow = setTimeout(function () { watchCut(s, c); }, 1500);
      } else if (j.error || j.stopped) line.textContent = j.error || 'Stopped: it goes on from there when you press it again.';
      else if (j.finished && (!quiet || endedSince(s, j))) draw();
    }, function () { if (here('[data-wd-cut-line]', c)) cutFollow = setTimeout(function () { watchCut(s, c, quiet); }, RETRY); });
  }
  var pieceFollow = {};
  function watchPiece(s, c, r, quiet) {
    clearTimeout(pieceFollow[r.id]);
    var LINE = '[data-wd-piece-line="' + r.id + '"]';
    postJ('/lookup/api/' + (r.door[0] === 'dict' ? 'dicts' : 'corpora'), {}).then(function (a) {
      var j = (a.jobs || {})[r.door[1]], line = here(LINE, c), b = here('[data-wd-piece-get="' + r.id + '"]', c);
      if (!line) return;
      if (j && (j.running || j.waiting)) {
        if (b) b.disabled = true;
        line.textContent = (j.say || j.line || 'getting…') + (j.total ? ' — ' + size(j.done) + ' of ' + size(j.total) : '');
        pieceFollow[r.id] = setTimeout(function () { watchPiece(s, c, r); }, 1500);
      } else if (j && (j.error || j.stopped)) { if (b) b.disabled = false; line.textContent = j.error || 'Stopped.'; }
      else if (j && j.finished && (!quiet || endedSince(s, j))) draw();
    }, function () { if (here(LINE, c)) pieceFollow[r.id] = setTimeout(function () { watchPiece(s, c, r, quiet); }, RETRY); });
  }
  function sourcesCard(s) {
    var c = fold(el('<details class="wd-card wd-fold" data-wd-sources><summary class="wd-h2">Where the levels come from</summary>' +
      '<p data-wd-freq></p><p data-wd-cefr></p><p class="wd-row" data-wd-cefr-acts></p></details>'), 'sources', true);
    var f = s.freq || {}, cf = s.cefr || {}, L = esc(s.lang.name), p = s.pack || {};
    var fp = q('[data-wd-freq]', c);
    var ranked = (p.state === 'current' || p.state === 'behind') ?
      (p.ranked_by_list ? 'The words are ranked by a frequency list. ' : 'The words are ranked by how many sentences hold each. ') : '';
    if (s.device) {
      // a device never builds: the frequency list's row serves a build only, and is not shown there
      fp.innerHTML = ranked;
      fp.setAttribute('data-freq', 'device');
    } else if (f.have) {
      fp.innerHTML = ranked + 'A frequency list for ' + L + ' is here: ' + Number(f.words || 0).toLocaleString('en') +
        ' words, in the order film and television subtitles say them (' + esc(f.licence || 'CC BY-SA 4.0') + ')' +
        (f.by === 'pack' ? ', fetched by the build because the sentences cannot rank the words (most appear in one or two). ' : '. ') +
        (p.ranked_by_list || p.state === 'missing' ? '' : !p.ranked_by_list && p.list_cover != null ?
          'The pack does not rank by it: its words are cut differently from the sentences’ (it holds ' +
          Math.round(p.list_cover * 100) + '% of their 500 commonest), so the sentences rank them. ' :
          'Build the pack again to rank by it. ') +
        'Settings → Reading help removes it' + (f.by === 'pack' ? ', and a build then ranks by the sentences.' : '.');
      fp.setAttribute('data-freq-by', f.by || 'person');
      fp.setAttribute('data-freq', 'here');
    } else if (f.available) {
      var pp2 = s.pack_plan || {};
      // what the next build gets first is said once, on the pack's card (finding 14): here only that it does
      fp.innerHTML = ranked + 'Tatoeba’s sentences over-count their own favourites (the name Tom). A frequency list for ' + L +
        ', counted in film and television subtitles, ranks the words as people say them instead.' +
        (pp2.why === 'removed' ? ' You removed it, so the build ranks by the sentences.' :
         pp2.freq ? ' The next build gets it by itself.' : '') + ' It is in What this deck needs.';
      fp.setAttribute('data-freq', 'none');
    } else {
      fp.innerHTML = ranked + 'There is no frequency list for ' + L + ': its words are ranked by the sentences that hold them.';
      fp.setAttribute('data-freq', 'unavailable');
    }
    var cp = q('[data-wd-cefr]', c), ca = q('[data-wd-cefr-acts]', c);
    if (cf.have) {
      cp.innerHTML = 'Your CEFR list for ' + L + (cf.name ? ' (from ' + esc(cf.name) + (cf.imported ? ', ' + esc(cf.imported) : '') + ')' : '') +
        ': ' + plural(cf.words || 0, 'word') + (cf.matched != null ? ', ' + cf.matched + ' of them in this pack' : '') +
        '. It names a band by the CEFR level most of its listed words carry; a band with fewer than ' +
        (cf.name_min || 20) + ' of them keeps its plain name. Nothing moves: the words keep their ranks and levels.';
      cp.setAttribute('data-cefr', 'here');
    } else {
      cp.innerHTML = 'The levels are called Level 1 to Level 6. If you have a CEFR word list for ' + L + ' (a word and a ' +
        'level A1 to C2 a line, as text, CSV or TSV), importing it names the bands by it.';
      cp.setAttribute('data-cefr', 'none');
    }
    ca.innerHTML = '<label class="wd-btn" data-wd-cefr-import>' + (cf.have ? 'Import another CEFR list…' : 'Import a CEFR list…') +
      '<input type="file" accept=".txt,.csv,.tsv,.tab,text/plain,text/csv,text/tab-separated-values" hidden data-wd-cefr-file></label>' +
      (cf.have ? ' <button type="button" class="wd-btn" data-wd-cefr-remove>Remove the list</button>' : '');
    var file = q('[data-wd-cefr-file]', c);
    file.addEventListener('change', function () { if (file.files[0]) importCefr(s, file.files[0]); file.value = ''; });
    var core = coreBox(s);
    if (core) c.appendChild(core);
    var rm = q('[data-wd-cefr-remove]', c);
    if (rm) rm.addEventListener('click', function () {
      sheet('Remove the CEFR list?', '<p>The levels of ' + L + ' are then called Level 1 to Level 6 again. Your file is not ' +
        'touched: it can be imported again.</p>', [{label: 'Keep it', run: closeSheet},
        {label: 'Remove the list', primary: true, attr: 'data-wd-cefr-remove-go', run: function (b) {
          b.disabled = true;
          postJ('/words/api/cefr-remove', pairBody({})).then(function () { closeSheet(); say('The CEFR list is removed.'); draw(); },
            function (e) { b.disabled = false; say(e.message, true); });
        }}]);
    });
    return c;
  }
  /* THE BASIC-CONCEPT CHECK (wordpack.core_check, C8), in plain words and closed (the owner's decision 4): a
     builder's check, so it sits in "Where the levels come from", not on the pack's card */
  function coreBox(s) {
    var p = s.pack || {}, k = p.core;
    if (!(p.state === 'current' || p.state === 'behind') || !k || !k.concepts) return null;
    var cm = k.missing || [], n = function (x) { return esc(String(x)); };
    var lv = k.levels > 1 ? 'levels 1 to ' + n(k.levels) : 'level 1';
    var h = '<details class="wd-core" data-core><summary>How many everyday meanings the first levels cover</summary>' +
      '<p data-core-said>' + n(k.covered) + ' of the ' + n(k.concepts) + ' everyday meanings of a basic list (water, dog, ' +
      'to eat…) have a word in ' + lv + '.' +
      (k.moved ? ' ' + plural(k.moved, 'word') + (k.moved === 1 ? ' was' : ' were') + ' moved up to level 2 from deeper ' +
        'levels so that ' + (k.moved === 1 ? 'its meaning comes' : 'their meanings come') + ' early.' : '') +
      (k.seeded ? ' ' + n(k.seeded) + ' more ' + (k.seeded === 1 ? 'is' : 'are') + ' taught as ' +
        (k.seeded === 1 ? 'a word card' : 'word cards') + ', without a sentence.' : '') + '</p>';
    if (cm.length) h += '<p>The meanings ' + lv + ' do not cover:</p><ul>' + cm.map(function (m) {
      return '<li data-core-status="' + esc(m.status || '') + '">' + esc(m.concept || '') +
        (m.word ? ': <span lang="' + esc(s.lang.code) + '">' + esc(m.word) + '</span>' : '') + ' — ' + esc(m.said || '') +
        (m.level && m.status !== 'seeded' ? ' (level ' + esc(String(m.level)) + ')' : '') + '</li>';
    }).join('') + '</ul>';
    return el(h + '<p class="wd-dim">From ' + esc(k.list || '') + ', ' + esc(k.source || '') + ' (' + esc(k.licence || '') +
      ').</p></details>');
  }
  function importCefr(s, f) {
    if (f.size > 4 * 1024 * 1024) { say('This file is ' + size(f.size) + ': a word list is far smaller, so it is not read.', true); return; }
    f.text().then(function (text) {
      return postJ('/words/api/cefr-import', pairBody({name: f.name, text: text}));
    }).then(function (r) {
      var box = el('<div data-wd-cefr-result><p data-said></p><ul class="wd-refused" data-refused></ul></div>');
      q('[data-said]', box).textContent = 'Read ' + plural(r.read, 'line') + ' of ' + f.name + ': ' + plural(r.kept, 'word') +
        ' kept' + (r.matched != null ? ', ' + r.matched + ' of them words of this pair’s pack' : '') + '. ' +
        (r.refused_count ? plural(r.refused_count, 'line') + ' refused' + (r.refused_count > r.refused.length ?
          ' (the first ' + r.refused.length + ' below)' : '') + ':' : 'No line was refused.');
      var ul = q('[data-refused]', box);
      (r.refused || []).forEach(function (x) {
        var li = el('<li></li>');
        li.textContent = 'line ' + x.line + ': “' + x.text + '” — ' + x.why;
        ul.appendChild(li);
      });
      sheet('The CEFR list is imported', box, [{label: 'Done', primary: true, attr: 'data-wd-cefr-done', run: function () { closeSheet(); draw(); }}]);
    }).catch(function (e) { say(e.message, true); });
  }
  // GET IT: the reading help's own doors -- what it costs and the room there is, then the download, then its job
  function getFreq(s, c) {
    postJ('/lookup/api/plan', {kind: 'freq', key: s.code}).then(function (p) {
      var dl = p.download || p.kept;
      var box = '<p><b>A frequency list for ' + esc(s.lang.name) + '</b>: <b data-dl>' + (dl ? size(dl) : 'its size is not known yet') +
        '</b> will be downloaded' + (p.kept && p.kept !== dl ? ', ' + size(p.kept) + ' kept' : '') + '.</p>' +
        (p.free != null ? '<p class="wd-dim" data-room>' + (HERE[0].toUpperCase() + HERE.slice(1)) + ' has ' + size(p.free) + ' free.</p>' : '') +
        (p.room ? '<p class="wd-warn" data-refused>' + esc(p.room) + '</p>' : '') +
        '<p class="wd-dim">Hermit Dave’s FrequencyWords, counted from OpenSubtitles 2018, CC BY-SA 4.0. The practice pack ' +
        'is then built again to rank by it.</p>';
      var acts = [{label: p.room ? 'Close' : 'Cancel', run: closeSheet}];
      if (!p.room) acts.push({label: 'Get' + (dl ? ' · ' + size(dl) : ''), primary: true, attr: 'data-wd-freq-go', run: function (b) {
        b.disabled = true;
        postJ('/lookup/api/getfreq', {code: s.code}).then(function () {
          closeSheet(); say('Getting the frequency list…'); watchFreq(s, c);
        }, function (e) { b.disabled = false; say(e.message, true); });
      }});
      sheet('Get the frequency list', box, acts);
    }, function (e) { say(e.message, true); });
  }
  var soundsFollow = 0;
  function getSounds(s, c, x) {
    postJ('/lookup/api/plan', {kind: 'sounds', key: x.key}).then(function (p) {
      var dl = p.download || p.kept;
      var box = '<p><b>' + esc(x.what) + ' · ' + esc(x.name) + '</b>: <b data-dl>' + (dl ? size(dl) : 'its size is not known yet') +
        '</b> will be downloaded' + (p.kept && p.kept !== dl ? ', ' + size(p.kept) + ' kept' : '') + '.</p>' + roomLine(p.free) +
        (p.room ? '<p class="wd-warn" data-refused>' + esc(p.room) + '</p>' : '') +
        '<p class="wd-dim">' + esc(x.by) + ', ' + esc(x.licence) + '. Sounds only, no meanings. It goes on if you leave this page; ' +
        'build the practice pack again once it is here.</p>';
      var acts = [{label: p.room ? 'Close' : 'Cancel', run: closeSheet}];
      if (!p.room) acts.push({label: 'Get' + (dl ? ' · ' + size(dl) : ''), primary: true, attr: 'data-wd-sounds-go', run: function (b) {
        b.disabled = true;
        postJ('/lookup/api/getsounds', {code: s.code, key: x.key}).then(function () {
          closeSheet(); say('Getting ' + x.name + '…'); watchSounds(s, c, x);
        }, function (e) { b.disabled = false; say(e.message, true); });
      }});
      sheet('Get ' + x.name, box, acts);
    }, function (e) { say(e.message, true); });
  }
  function watchSounds(s, c, x, quiet) {
    clearTimeout(soundsFollow);
    postJ('/lookup/api/sounds', {code: s.code}).then(function (r) {
      var me = (r.lists || []).filter(function (y) { return y.key === x.key; })[0] || {}, j = me.job;
      var line = here('[data-wd-sounds-line]', c), b = here('[data-wd-sounds-get]', c);
      if (!line) return;
      if (j && (j.running || j.waiting)) {
        if (b) b.disabled = true;
        line.textContent = (j.say || 'getting…') + (j.total ? ' — ' + size(j.done) + ' of ' + size(j.total) : '');
        soundsFollow = setTimeout(function () { watchSounds(s, c, x); }, 1000);
      } else if (j && j.error) { if (b) b.disabled = false; line.textContent = j.error; }
      else if (j && j.stopped) { if (b) b.disabled = false; line.textContent = 'Stopped.'; }
      else if (me.have && (!quiet || endedSince(s, j))) draw();
    }, function () {
      if (here('[data-wd-sounds-line]', c)) soundsFollow = setTimeout(function () { watchSounds(s, c, x, quiet); }, RETRY);
    });
  }
  var dictFollow = 0;
  function getDict(s, c, first) {
    postJ('/lookup/api/plan', {kind: 'dict', key: s.code}).then(function (p) {
      var dl = p.download || p.kept;
      var box = '<p><b>The dictionary for ' + esc(s.lang.name) + '</b>: about <b data-dl>' + (dl ? size(dl) : 'its size is not known yet') +
        '</b> will be downloaded' + (p.kept && p.kept !== dl ? ', ' + size(p.kept) + ' kept' : '') + (first ? '.' : '. The one here is used until ' +
        'the new one is whole.') + '</p>' + roomLine(p.free) +
        (p.room ? '<p class="wd-warn" data-refused>' + esc(p.room) + '</p>' : '') +
        '<p class="wd-dim">Wiktionary, extracted by kaikki.org (wiktextract), CC BY-SA 4.0. It goes on if you leave this page; ' +
        'build the practice pack again once it is here.</p>';
      var acts = [{label: p.room ? 'Close' : 'Cancel', run: closeSheet}];
      if (!p.room) acts.push({label: (first ? 'Get' : 'Fetch') + (dl ? ' · ' + size(dl) : ''), primary: true, attr: 'data-wd-dict-go', run: function (b) {
        b.disabled = true;
        postJ('/lookup/api/getdict', {code: s.code}).then(function () {
          closeSheet(); say(first ? 'Getting the dictionary…' : 'Fetching the dictionary again…'); watchDict(s, c);
        }, function (e) { b.disabled = false; say(e.message, true); });
      }});
      sheet(first ? 'Get the dictionary' : 'Fetch the dictionary again', box, acts);
    }, function (e) { say(e.message, true); });
  }
  /* A MACHINE'S READING (5.2): the translation model a sentence nobody translated is read with, on a tap of the
     study page.  Got and removed by the reading help's own doors, its size said first; only where a translator has
     this direction (s.machine, wordspage.machine_state): elsewhere this card is not drawn at all. */
  /* WHEN A MACHINE'S READING IS MADE, SAID PER STATE (a0.8.4, the owner's question of 2026-12-12): the card's second
     paragraph said the exception (made here on a press, kept nowhere) as if it were the rule.  The rule first: the
     readings are made when the pack is assembled, by the computer's translator, and kept in the pack (packMachine
     says by whom); then where this computer's or device's translator reads a sentence itself -- only where the pack
     has none, the case that applies now named -- and that it keeps it nowhere; then the help after the answer, for
     any sentence; the translator's own caution follows.  The stages, from lib/wordmachine.py state (s.pack_machine):
       nopack       no practice pack yet
       none-needed  every sentence of the pack has a person's translation
       running      the readings step runs now
       here         the pack carries readings (all, or `count` of `of`)
       fetched      a pack made on another computer (or any pack, on a device) that carries none
       none-here    no translator on this computer can make them (pm.why)
       stopped      the step was stopped before it ended (its task, or what was read kept beside the pack)
       old          the pack was assembled before a0.8.3 (pm.before): its readings come from the button (the owner,
                    2026-12-12: "Keep the button")
       not-made     none, no task, nothing kept: an old pack or a step stopped and closed -- the page cannot tell them
                    apart without pm.before, so the words hold for both */
  function machineStage(s) {
    var pm = s.pack_machine, t = pm && pm.task;
    if (!pm) return 'nopack';
    if (!pm.of) return 'none-needed';
    if (t && (t.state === 'running' || t.state === 'waiting')) return 'running';
    if (pm.count && pm.by) return 'here';
    if (s.device || pm.fetched_from) return 'fetched';
    if (pm.why) return 'none-here';
    if ((t && (t.state === 'stopped' || t.state === 'failed')) || pm.kept) return 'stopped';
    return pm.before === true ? 'old' : 'not-made';
  }
  function machineHow(s) {
    var m = s.machine, pm = s.pack_machine || {}, st = machineStage(s);
    var fmt = function (n) { return String(n || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ','); };
    var who = '<b data-wd-mach-name>' + esc(m.name) + '</b>' + (m.licence ? ' (' + esc(m.licence) + ')' : '') +
      (m.have ? '' : ', once it is on ' + HERE + ',');
    var kept = ' when you ask for it, and keeps that reading nowhere.';
    var mk = pm.can && pm.translator ? '“' + (pm.count ? 'Make the readings it lacks with ' : 'Make the machine’s readings with ') +
      esc(pm.translator.name) + '” above makes them' : '';
    var rule = 'A practice pack’s machine readings are made when the pack is assembled, by the translator of the computer ' +
      'that assembles it, and kept in the pack. ';
    var h;
    if (st === 'nopack') {
      h = rule + who + ' reads a sentence on ' + HERE + ' only where a pack carries no reading of it,' + kept;
    } else if (st === 'none-needed') {
      h = 'This pack needs none: every sentence of it has a person’s translation.';
    } else if (st === 'running') {
      h = rule + 'This pack’s are being made now, and go into it when the step ends. Until then, ' + who +
        ' reads a sentence on ' + HERE + kept;
    } else if (st === 'here') {
      h = rule + (pm.count < pm.of ?
        'This one lacks ' + (pm.of - pm.count === 1 ? 'one' : fmt(pm.of - pm.count)) + ': ' + who + ' reads ' +
          (pm.of - pm.count === 1 ? 'it' : 'each of them') + ' on ' + HERE + kept :
        who + ' reads a sentence on ' + HERE + ' only where a pack has none (while its readings are still being made, in a ' +
          'pack assembled before a0.8.3, or where the step was stopped),' + kept);
    } else if (st === 'fetched') {
      h = 'This pack carries none yet: they come with it once the computer that assembled it has made them' +
        (pm.before === true ? ' (a pack assembled before a0.8.3 gets them from the button on that computer’s page ' +
          'for this pair)' : '') + '. Until then, ' + who + ' reads a sentence on ' + HERE + kept;
    } else if (st === 'none-here') {
      h = rule + 'No translator that runs on this computer can make this pack’s (above). So ' + who + ' reads a sentence ' +
        'on ' + HERE + kept;
    } else if (st === 'stopped') {
      h = rule + 'This pack’s step was stopped before it ended: “Start again” above goes on from what was read. ' +
        'Until it ends, ' + who + ' reads a sentence on ' + HERE + kept;
    } else if (st === 'old') {
      h = rule + 'This pack was assembled before a0.8.3, when Parseh did not make them yet' + (mk ? ': ' + mk : '') +
        '. Until then, ' + who + ' reads a sentence on ' + HERE + kept;
    } else {
      h = rule + 'This pack carries none yet' + (mk ? ': ' + mk : '') + ' (a pack assembled before a0.8.3, or one whose ' +
        'step was stopped and closed). Until then, ' + who + ' reads a sentence on ' + HERE + kept;
    }
    // AFTER THE ANSWER (lib/wordsafter.js, a0.8.3): a separate help, for any sentence, kept nowhere too
    return h + ' After you answer, it can also translate any sentence of the exercise, a person’s translation included: ' +
      '“Translate it on ' + HERE + '”, kept nowhere as well.';
  }
  var machFollow = 0;
  function machineCard(s) {
    var m = s.machine;
    var c = fold(el('<details class="wd-card wd-fold" data-wd-machine-card><summary class="wd-h2">A machine’s reading</summary>' +
               '<div data-wd-pack-machine-box></div>' +
               (m ? '<p data-wd-mach-said></p>' +
               '<p class="wd-row" data-wd-mach-acts></p><p class="wd-dim" data-wd-mach-how data-wd-mach-stage="' +
               machineStage(s) + '">' + machineHow(s) + ' <span data-wd-machine-warn>' +
               esc(m.reliability_card || m.reliability || MACHINE_UNKNOWN) + '</span></p>' : '') + '</details>'), 'machine', true);
    if (s.pack_machine) packMachine(s, q('[data-wd-pack-machine-box]', c));
    if (!m) return c;
    var said = q('[data-wd-mach-said]', c), acts = q('[data-wd-mach-acts]', c);
    var dl = m.plan && (m.plan.download || m.plan.kept);
    if (m.have) {
      // WHICH TRANSLATOR (the phase-2 review's fault 14): the one in use is named, and so is what Remove takes away
      said.textContent = m.name + ' reads ' + s.lang.name + ' into ' + s.gloss_lang.name + ' here' +
        (m.size ? ' (' + size(m.size) + ')' : '') + ': a sentence nobody translated has “Show a machine’s reading”.';
      said.setAttribute('data-mach', 'here');
      acts.innerHTML = '<button type="button" class="wd-btn" data-wd-mach-drop>Remove ' + esc(m.name) +
        (m.shared ? '' : ' for ' + esc(s.lang.name) + ' → ' + esc(s.gloss_lang.name)) + '…</button>' +
        ' <span class="wd-dim" data-wd-mach-line></span>';
      q('[data-wd-mach-drop]', c).addEventListener('click', function () { dropModel(s); });
    } else {
      said.textContent = 'A sentence nobody translated can be read by a machine, on a tap, once the translation model from ' +
        s.lang.name + ' into ' + s.gloss_lang.name + ' is here.';
      said.setAttribute('data-mach', 'none');
      // ITS SIZE, ALWAYS (finding 6): measured, or -- for a pair not measured yet, whose size the sheet asks for --
      // the range the measured models span (wordspage.machine_state "range")
      var rg = m.range, said = dl ? size(dl) : rg ? 'about ' + Math.round(rg[0] / 1e6) + '–' + size(rg[1]) : '';
      acts.innerHTML = '<button type="button" class="wd-btn" data-wd-mach-get>Get the translation model' + (said ? ' · ' + said : '') +
        '…</button> <span class="wd-dim" data-wd-mach-line></span>';
      q('[data-wd-mach-get]', c).addEventListener('click', function () { getModel(s, c); });
      watchModel(s, c, true);
    }
    return c;
  }
  /* THE PACK'S MACHINE READINGS (a0.8.3, the owner's decision of 2026-12-12; lib/wordmachine.py state): whether the pack
     carries them, made by whom, for how many sentences and how much room they take -- and, on the computer that
     assembled it, the action that makes them (or makes them again with the translator now in use), on its own
     button, its progress drawn with every download's piece (lib/tasklist.js: the bar, Stop, Start again).  Where no
     translator on this computer can make them, the reason, pointing to Settings -> Reading help; on a device, and for
     a pack made elsewhere, the facts alone. */
  var pmFollow = 0;
  function packMachine(s, box) {
    var pm = s.pack_machine, by = pm.by, fmt = function (n) { return String(n || 0).replace(/\B(?=(\d{3})+(?!\d))/g, ','); };
    var t = pm.task, live = t && (t.state === 'running' || t.state === 'waiting');
    var h = '';
    if (!pm.of) {
      h += '<p data-wd-pack-machine="none-needed">Every sentence of the practice pack has a person’s translation.</p>';
    } else if (pm.count && by) {
      h += '<p data-wd-pack-machine="here">The practice pack carries a machine’s reading of ' +
        (pm.count < pm.of ? fmt(pm.count) + ' of its ' + fmt(pm.of) + ' sentences' :
          'its ' + (pm.of === 1 ? 'sentence' : fmt(pm.of) + ' sentences')) +
        ' nobody translated, made by <b data-wd-pack-machine-by>' + esc(by.name) + '</b>' +
        (by.licence ? ' (' + esc(by.licence) + ')' : '') + (by.made ? ' on ' + day(by.made) : '') +
        (by.made_on ? ', on ' + esc(by.made_on) : '') + (pm.bytes ? '; they take ' + size(pm.bytes) + ' of it' : '') +
        '. “Show a machine’s reading” draws one at once, with no translator needed on ' + HERE + '.</p>';
    } else {
      h += '<p data-wd-pack-machine="none">The practice pack carries no machine’s reading of its ' +
        (pm.of === 1 ? 'sentence' : fmt(pm.of) + ' sentences') + ' nobody translated.</p>';
    }
    if (pm.of && (s.device || pm.fetched_from) && !(pm.count && by)) {
      h += '<p class="wd-dim" data-wd-pack-machine-where>They are made on the computer that assembles the pack' +
        (pm.fetched_from ? ' (' + esc(pm.fetched_from) + ')' : '') + ', and come with it.</p>';
    }
    if (pm.why) {
      h += '<p class="wd-dim" data-wd-pack-machine-why>' + esc(pm.why) + ' <a class="wd-link" href="/lookup/">Settings → Reading help</a></p>';
    }
    if (pm.again && pm.translator) {
      h += '<p class="wd-dim" data-wd-pack-machine-other>' + esc(pm.translator.name) + ' reads ' + esc(s.lang.name) + ' into ' +
        esc(s.gloss_lang.name) + ' here now; the pack’s readings are ' + esc(by.name) + '’s until they are made again.</p>';
    }
    if (pm.can && pm.translator && !live) {
      var left = pm.again ? pm.of : Math.max(0, pm.of - pm.count);
      h += '<p class="wd-row"><button type="button" class="wd-btn" data-wd-machine-make>' +
        (pm.again ? 'Make them again with ' + esc(pm.translator.name) : pm.count ? 'Make the readings it lacks with ' +
          esc(pm.translator.name) : 'Make the machine’s readings with ' + esc(pm.translator.name)) +
        ' · ' + (left === 1 ? '1 sentence' : fmt(left) + ' sentences') + '</button></p>' +
        '<p class="wd-dim" data-wd-machine-make-said>It runs on this computer and goes on if you leave this page' +
        (pm.kept ? '; ' + fmt(pm.kept) + ' read before are kept' : '') + '. The pack is studied as it is meanwhile, ' +
        'and goes to your devices with the readings at the next sync.</p>';
    }
    h += '<div class="wd-tasks" data-wd-machine-tasks></div>';
    box.innerHTML = h;
    var mk = q('[data-wd-machine-make]', box);
    if (mk) mk.addEventListener('click', function () {
      mk.disabled = true;
      postJ('/words/api/machine-make', pairBody({})).then(function () { say('Making the machine’s readings…'); draw(); },
        function (e) { mk.disabled = false; say(e.message, true); });
    });
    var tb = q('[data-wd-machine-tasks]', box);
    if (window.ParsehTasks) ParsehTasks.mount(tb, ['wordmachine'], {only: function (x) { return x.pair === CODE + '-' + GLOSS; }});
    // the card says the new count once the work ends
    clearTimeout(pmFollow);
    if (live) (function follow() {
      pmFollow = setTimeout(function () {
        if (!document.contains(box)) return;
        getJ('/words/api/state?' + pairQ()).then(function (n) {
          var nt = n.pack_machine && n.pack_machine.task;
          if (nt && (nt.state === 'running' || nt.state === 'waiting')) follow(); else draw();
        }, follow);
      }, 3000);
    })();
  }
  function getModel(s, c) {
    var key = s.code + '-' + s.gloss;
    postJ('/lookup/api/plan', {kind: 'model', key: key}).then(function (p) {
      var dl = p.download || p.kept;
      var box = '<p><b>The translation model from ' + esc(s.lang.name) + ' into ' + esc(s.gloss_lang.name) + '</b>: <b data-dl>' +
        (dl ? size(dl) : 'its size is not known yet') + '</b> will be downloaded and kept' +
        (p.program ? ', of it ' + size(p.program) + ' the program that runs it, got with the first model that needs it' : '') +
        '.</p>' + roomLine(p.free) +
        (p.room ? '<p class="wd-warn" data-refused>' + esc(p.room) + '</p>' : '') +
        '<p class="wd-dim">' + esc(s.machine.name) + (s.machine.licence ? ', ' + esc(s.machine.licence) : '') +
        '. The reading help translates a chunk with it too. It goes on if you leave this page.</p>';
      var acts = [{label: p.room ? 'Close' : 'Cancel', run: closeSheet}];
      if (!p.room) acts.push({label: 'Get' + (dl ? ' · ' + size(dl) : ''), primary: true, attr: 'data-wd-mach-go', run: function (b) {
        b.disabled = true;
        postJ('/lookup/api/getmodel', {code: s.code, gloss: s.gloss}).then(function () {
          closeSheet(); say('Getting the translation model…'); watchModel(s, c);
        }, function (e) { b.disabled = false; say(e.message, true); });
      }});
      sheet('Get the translation model', box, acts);
    }, function (e) { say(e.message, true); });
  }
  function deletePack(s) {
    var p = s.pack, again = s.device ? 'get it again from a paired computer' :
      (p.fetched_from ? 'get it again from ' + esc(p.fetched_from) + ' or build one here' : 'build it again');
    sheet('Delete the practice pack?', '<p>The practice pack of ' + esc(s.lang.name) + ' glossed in ' +
      esc(s.gloss_lang.name) + (p.size ? ' (' + size(p.size) + ')' : '') + ' leaves ' + HERE + '. What you learned stays, ' +
      'word by word, and so do this pair’s settings' + (s.corpus.installed && !s.device ? ' and its sentences' : '') + ': ' +
      again + ', and you go on where you were.</p>' + (s.corpus.installed && !s.device ?
        '<p class="wd-dim">The reading help keeps using the sentences.</p>' : ''),
      [{label: 'Keep it', run: closeSheet},
       {label: 'Delete it', primary: true, attr: 'data-wd-pack-delete-go', run: function (b) {
         b.disabled = true;
         postJ('/words/api/pack-delete', pairBody({})).then(function (r) {
           closeSheet(); say('The practice pack is deleted' + (r && r.freed ? ': ' + size(r.freed) + ' freed.' : '.')); draw();
         }, function (e) { b.disabled = false; say(e.message, true); });
       }}]);
  }
  function dropModel(s) {
    // THE TRANSLATOR IN USE GOES, AND IT ALONE (a0.8.3): another installed for the pair then reads its sentences;
    // a translator whose one download serves every pair is said to go for every pair, before it goes
    var m = s.machine, others = m.others || [];
    var after = others.length ? esc(others[0]) + ' reads its sentences from then on'
      : 'no sentence offers a machine’s reading, and the reading help no longer translates a chunk of ' + esc(s.lang.name);
    sheet('Remove ' + m.name + '?', '<p>The model from ' + esc(s.lang.name) + ' into ' + esc(s.gloss_lang.name) +
      ' of ' + esc(m.name) + (m.size ? ' (' + size(m.size) + ')' : '') + ' leaves ' + HERE + ': ' + after + '. It can be got again.</p>' +
      (m.shared ? '<p data-wd-mach-shared>It is one download for every pair it translates: removing it here removes it for every pair.</p>' : ''),
      [{label: 'Keep it', run: closeSheet},
       {label: 'Remove it', primary: true, attr: 'data-wd-mach-drop-go', run: function (b) {
         b.disabled = true;
         postJ('/lookup/api/dropmodel', {code: s.code, gloss: s.gloss, provider: m.provider || ''}).then(function () {
           if (window.ParsehMT) { if (m.shared) ParsehMT.forget(); else ParsehMT.forget(s.code, s.gloss); }
           closeSheet(); say(m.name + ' is removed' + (m.shared ? '.' : ' for ' + s.lang.name + ' → ' + s.gloss_lang.name + '.')); draw();
         }, function (e) { b.disabled = false; say(e.message, true); });
       }}]);
  }
  function watchModel(s, c, quiet) {
    clearTimeout(machFollow);
    postJ('/lookup/api/models', {}).then(function (r) {
      var j = (r.jobs || {})[s.code + '-' + s.gloss], line = here('[data-wd-mach-line]', c), b = here('[data-wd-mach-get]', c);
      if (!line) return;
      if (j && (j.running || j.waiting)) {
        if (b) b.disabled = true;
        line.textContent = (j.say || 'getting…') + (j.total ? ' — ' + size(j.done) + ' of ' + size(j.total) : '');
        machFollow = setTimeout(function () { watchModel(s, c); }, 1500);
      } else if (j && j.error) { if (b) b.disabled = false; line.textContent = j.error; }
      else if (j && j.stopped) { if (b) b.disabled = false; line.textContent = 'Stopped.'; }
      else if (j && j.finished && (!quiet || endedSince(s, j))) {
        // a translator got: every page asks again who translates (lib/mt.js)
        if (window.ParsehMT) ParsehMT.forget(s.code, s.gloss);
        draw();
      }
    }, function () {
      if (here('[data-wd-mach-line]', c)) machFollow = setTimeout(function () { watchModel(s, c, quiet); }, RETRY);
    });
  }
  function watchDict(s, c, quiet) {
    clearTimeout(dictFollow);
    postJ('/lookup/api/dicts', {}).then(function (r) {
      var j = (r.jobs || {})[s.code], line = here('[data-wd-dict-line]', c), b = here('[data-wd-dict-get]', c);
      if (!line) return;
      if (j && (j.running || j.waiting)) {
        if (b) b.disabled = true;
        line.textContent = (j.say || j.line || 'fetching…') + (j.total ? ' — ' + size(j.done) + ' of ' + size(j.total) : '');
        dictFollow = setTimeout(function () { watchDict(s, c); }, 1500);
      } else if (j && j.error) { if (b) b.disabled = false; line.textContent = j.error; }
      else if (j && j.stopped) { if (b) b.disabled = false; line.textContent = 'Stopped.'; }
      else if (j && j.finished && (!quiet || endedSince(s, j))) draw();
    }, function () {
      if (here('[data-wd-dict-line]', c)) dictFollow = setTimeout(function () { watchDict(s, c, quiet); }, RETRY);
    });
  }
  function watchFreq(s, c, quiet) {
    clearTimeout(freqFollow);
    postJ('/lookup/api/freq', {code: s.code}).then(function (r) {
      var j = r.job, line = here('[data-wd-freq-line]', c), b = here('[data-wd-freq-get]', c);
      if (!line) return;
      if (j && (j.running || j.waiting)) {
        if (b) b.disabled = true;
        line.textContent = (j.say || 'getting…') + (j.total ? ' — ' + size(j.done) + ' of ' + size(j.total) : '');
        freqFollow = setTimeout(function () { watchFreq(s, c); }, 1000);
      } else if (j && j.error) { if (b) b.disabled = false; line.textContent = j.error; }
      else if (j && j.stopped) { if (b) b.disabled = false; line.textContent = 'Stopped.'; }
      else if (r.freq && r.freq.have && (!quiet || endedSince(s, j))) draw();
    }, function () {
      if (here('[data-wd-freq-line]', c)) freqFollow = setTimeout(function () { watchFreq(s, c, quiet); }, RETRY);
    });
  }
  function topicName(t) {
    var m = /^(noun|verb|adj|adv)\.([a-z_]+)$/.exec(t || '');
    // a book or a video whose title the deck does not know (being read again, or off the shelf): its key is never shown for it
    var own = /^(book|video):/.exec(t || '');
    return own ? 'one of your ' + own[1] + 's' : m ? m[2].replace(/_/g, ' ') + (m[1] === 'noun' ? '' : ' (' + m[1] + 's)') : t;
  }
  /* THE TOPICS' MENU (a0.8.1, workstream 9.3): they have become many (Persian offers 260), so the menu is folded on
     arrival behind one heading that says how many; whether it was left open is this device's alone (localStorage).
     The order is the server's (lib/topicorder.py: everyday topics first, a sensitive kind never among the first).
     Folded, the heading names the topic chosen now for "Study these" (the Levels card's topic), with a button that
     drops it.  Opened: a box that narrows the list as one types -- by the name as shown, a book's or a video's title
     included, whatever the case or the accents -- "no topic matches" when none does, and the list scrolls inside
     itself, as the door's sheets do, so a long one never pushes the page away. */
  var TOPICS_OPEN = 'parseh_words_topics_open';
  function topicFold(t) {
    // case and accents away, as one types them: é = e, İ = i, a Persian word's vowel marks and its half-space away,
    // Arabic's and Persian's two kaf and yeh as one
    return String(t || '').normalize('NFD').replace(/[̀-ًͯ-ٰٟ‌‍]/g, '')
      .toLowerCase().replace(/ı/g, 'i').replace(/ي/g, 'ی').replace(/ك/g, 'ک').replace(/\s+/g, ' ').trim();
  }
  function topicLabel(T) {
    if (T.own_set) return T.name + ' (your set)';            // a set of the learner's own (a0.8.4)
    return T.topic === 'added' ? 'Added by me' : topicName(T.name);
  }
  function topicsCard(s) {
    var n = s.topics.length;
    var c = el('<div class="wd-card wd-topics" data-wd-topics-card><div class="wd-tp-head">' +
      '<button type="button" class="wd-tp-toggle" aria-expanded="false" aria-controls="wd-tp-panel" data-wd-tp-toggle>' +
      '<span class="wd-tp-arrow" aria-hidden="true"></span><span class="wd-h2">Topics</span>' +
      '<span class="wd-tp-n"> · ' + n + '</span></button></div>' +
      '<div class="wd-tp-panel" id="wd-tp-panel" data-wd-tp-panel hidden>' +
      '<input type="search" class="wd-in wd-tp-find" data-wd-tp-find placeholder="Find a topic" aria-label="Find a topic" ' +
      'autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search">' +
      '<p class="wd-dim" data-wd-tp-none role="status" hidden></p>' +
      '<ul class="wd-rows wd-tp-list" data-topics></ul><p class="wd-dim" data-hidden></p></div></div>');
    var ul = q('[data-topics]', c), tog = q('[data-wd-tp-toggle]', c), panel = q('[data-wd-tp-panel]', c);
    var find = q('[data-wd-tp-find]', c), none = q('[data-wd-tp-none]', c);
    s.topics.forEach(function (T) {
      var li = el('<li class="wd-r"><span class="wd-rname"></span><span class="wd-rcount"></span>' +
        '<span class="wd-racts"><button type="button" class="wd-btn" data-wd-study-topic aria-haspopup="dialog">Study…</button>' +
        '<button type="button" class="wd-btn" data-wd-cram-topic aria-haspopup="dialog">Cram…</button></span></li>');
      // CRAM… (a0.8.5): asks what to draw, then reviews the topic with nothing kept (lib/wordlist.js cramSheet)
      // STUDY… (a0.8.5, point 5): the chooser, opened on this topic, its levels to choose with it
      var sb = q('[data-wd-study-topic]', li);
      sb.setAttribute('aria-label', 'Study ' + topicLabel(T) + ': choose its levels');
      sb.addEventListener('click', function () { studyChooser({topic: T.topic, go: true}); });
      var cb = q('[data-wd-cram-topic]', li);
      cb.setAttribute('data-wd-cram-topic', T.topic);
      cb.setAttribute('aria-label', 'Cram ' + topicLabel(T) + ': review its words, nothing kept');
      cb.addEventListener('click', function () {
        wordList().then(function (W) { W.cramSheet(CODE, GLOSS, T.topic, topicLabel(T)); }, function (e) { say(e.message, true); });
      });
      q('.wd-rname', li).textContent = topicLabel(T);
      q('.wd-rcount', li).textContent = plural(T.words, 'word') + ' · ' + T['new'] + ' new · ' + T.learning + ' learning · ' + T.known + ' known';
      li.setAttribute('data-topic', T.topic);
      li.setAttribute('data-find', topicFold(topicLabel(T)));
      ul.appendChild(li);
    });
    if (!n) ul.replaceWith(el('<p class="wd-dim">No topic has enough words with sentences in this pair yet.</p>'));
    q('[data-hidden]', c).textContent = s.topics_hidden ? plural(s.topics_hidden, 'smaller topic') + ' not shown: a topic is ' +
      'offered from ' + s.topic_min + ' words with sentences.' : '';
    if (!n) find.hidden = true;
    function setOpen(on, keep) {
      panel.hidden = !on;
      tog.setAttribute('aria-expanded', String(on));
      c.classList.toggle('wd-open', on);
      if (keep) { try { localStorage.setItem(TOPICS_OPEN, on ? '1' : '0'); } catch (e) {} }
    }
    var was = null;
    try { was = localStorage.getItem(TOPICS_OPEN); } catch (e) {}
    setOpen(was === '1', false);
    tog.addEventListener('click', function () { setOpen(panel.hidden, true); });
    function narrow() {
      var want = topicFold(find.value), shown = 0;
      qa('li[data-find]', c).forEach(function (li) {
        var on = !want || li.getAttribute('data-find').indexOf(want) >= 0;
        li.hidden = !on;
        if (on) shown++;
      });
      none.hidden = !want || shown > 0;
      none.textContent = want && !shown ? 'No topic matches “' + find.value.trim() + '”.' : '';
    }
    find.addEventListener('input', narrow);
    find.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && find.value) { find.value = ''; narrow(); e.preventDefault(); e.stopPropagation(); }
    });
    return c;
  }
  /* STARTING ABOVE LEVEL 1: twelve meanings to choose, from the commonest words to the rarest; the door starts
     where two of three in a row are missed, and never schedules the words below unless asked */
  function placementCard(s) {
    // ONE NAME (finding 17): the card, its button, the sheet and the guide all say "the placement test"
    var c = el('<div class="wd-card" data-wd-placement><h2 class="wd-h2">The placement test</h2><p data-pl></p><p class="wd-row">' +
      '<button type="button" class="wd-btn" data-place>Take the placement test</button></p></div>');
    q('[data-pl]', c).textContent = s.placement ? 'You start at rank ' + s.placement + ': the commoner words are not scheduled ' +
      'unless you ask for them here, or take the test again.' :
      'Twelve quick questions find where you start to miss, so that you can start above level 1; the commoner words ' +
      'then wait unless you ask.';
    q('[data-place]', c).addEventListener('click', placement);
    if (s.placement) {
      // asking for the commoner words is a button, never an address to type (everything from the pages)
      q('.wd-row', c).appendChild(el('<a class="wd-btn" data-place-below href="' + studyHref({below: 1}) +
        '">Study the words below my start</a>'));
      var clear = el('<button type="button" class="wd-btn" data-place-clear>Start from level 1</button>');
      clear.addEventListener('click', function () {
        postJ('/words/api/placement-done', pairBody({answers: []})).then(function () { say('You start from level 1.'); draw(); });
      });
      q('.wd-row', c).appendChild(clear);
    }
    return c;
  }
  function placement() {
    postJ('/words/api/placement', pairBody({seed: String(Date.now())})).then(function (r) {
      var items = r.items || [], i = 0, answers = [];
      if (!items.length) { say('The pack has too few words for a placement test.', true); return; }
      var box = el('<div class="wd-place"><p class="wd-dim" data-n></p><p class="wd-q" data-qq></p><div class="wd-opts" data-opts></div></div>');
      var s = sheet('The placement test', box, [{label: 'I don’t know', attr: 'data-place-skip', run: function () { pick(-1); }}]);
      function show() {
        var it = items[i];
        q('[data-n]', box).textContent = (i + 1) + ' of ' + items.length;
        q('[data-qq]', box).innerHTML = 'What does <b lang="' + esc(CODE.split('.')[0]) + '" dir="auto">' + esc(it.head) + '</b> mean?';
        var o = q('[data-opts]', box);
        o.textContent = '';
        it.options.forEach(function (x, k) {
          var b = el('<button type="button" class="wd-btn wd-opt" dir="auto"></button>');
          b.textContent = x;
          b.addEventListener('click', function () { pick(k); });
          o.appendChild(b);
        });
      }
      function pick(k) {
        answers.push({rank: items[i].rank, right: k === items[i].answer});
        i += 1;
        if (i < items.length) return show();
        postJ('/words/api/placement-done', pairBody({answers: answers})).then(function (d) {
          s.close();
          say(d.rank ? 'You start at rank ' + d.rank + '.' : 'You start from level 1.');
          draw();
        }, function (e) { say(e.message, true); });
      }
      show();
    }, function (e) { say(e.message, true); });
  }

  var SETTINGS = [
    ['direction', 'Direction', [['production', 'From the meaning to the word'], ['comprehension', 'From the word to the meaning']]],
    ['new_per_day', 'New words a day', 'number', ORDER_NEW],
    ['reviews_per_day', 'Reviews a day', 'number'],
    ['typed', 'Typed answers (off: the word is chosen, never typed)', 'bool'],
    ['pictures', 'Pictograms as hints, where they are installed', 'bool'],
    ['cards', 'A word with no sentence', [['typed', 'Typed, and checked'], ['flip', 'A flip card you rate yourself']]],
    // each choice says itself when the list is closed (the phase-2 review's B 33: "… and the word alone" said nothing
    // without the list above it); "Down to" counts down the list from the first
    // YOUR OWN BOOKS AT EVERY SETTING (a0.8.5, the books-first brief B6): 3, "Down to your own glossed chunks", now
    // allows what 2 allows, so it is no longer offered; a stored 3 shows as 2.  The stored values stay 1-6
    ['lowest_source', 'The sentences the door may use', [['1', 'Only sentences a person translated directly'],
      ['2', 'Down to Wiktionary’s examples'],
      ['4', 'Down to translations through a third language'],
      ['5', 'Down to sentences with no translation, with the dictionary’s meaning'], ['6', 'Everything, the word alone too']],
      'Your own books and videos are used at every setting: this limits the other sources. ' + ORDER_SENT],
    ['reading', 'The reading or transliteration', [['cards', 'As the cards show it'], ['always', 'Also after a meaning is chosen'], ['off', 'Never']]]
  ];
  function settingsCard(s) {
    var c = el('<details class="wd-card wd-settings"><summary class="wd-h2">Settings of this pair</summary><div data-set></div>' +
      '<p class="wd-dim">The door’s own: its limits and counts are not the decks’.</p></details>');
    var box = q('[data-set]', c);
    SETTINGS.forEach(function (row) {
      var k = row[0], v = s.settings[k], f;
      if (row[2] === 'bool') {
        // ONE ROW, the box beside its words and the whole row the tap target (finding 4)
        f = el('<label class="wd-set wd-check"><input type="checkbox"><span></span></label>');
        q('input', f).checked = !!v;
      } else if (row[2] === 'number') {
        f = el('<label class="wd-set"><span></span> <input type="number" class="wd-in" min="0" max="9999" inputmode="numeric"></label>');
        q('input', f).value = v;
      } else {
        f = el('<label class="wd-set"><span></span> <select class="wd-in"></select></label>');
        row[2].forEach(function (o) { q('select', f).appendChild(new Option(o[1], o[0])); });
        q('select', f).value = String(k === 'lowest_source' && String(v) === '3' ? 2 : v);
      }
      q('span', f).textContent = row[1];
      f.setAttribute('data-setting', k);
      if (row[3]) {
        // a line under the choice, tied to it for a screen reader
        var hint = el('<small class="wd-dim wd-set-hint"></small>');
        hint.id = 'wd-set-hint-' + k;
        hint.textContent = row[3];
        hint.setAttribute('data-setting-hint', k);
        f.appendChild(hint);
        q('input, select', f).setAttribute('aria-describedby', hint.id);
      }
      var input = q('input, select', f);
      input.addEventListener('change', function () {
        var val = row[2] === 'bool' ? input.checked : row[2] === 'number' ? parseInt(input.value, 10) :
          k === 'lowest_source' ? parseInt(input.value, 10) : input.value;
        var ch = {}; ch[k] = val;
        postJ('/words/api/settings', pairBody({changes: ch})).then(function () { say('Saved.'); },
          function (e) { say(e.message, true); });
      });
      box.appendChild(f);
    });
    // RESET THIS PAIR… (a0.8.4, docs/words.md "Resetting the pair"): lib/wordlist.js's sheet says it in numbers,
    // offers every device or this one only, and asks a second press
    var rs = el('<p class="wd-row wd-reset-row"><button type="button" class="wd-btn wl-danger" data-wd-reset>Reset this pair…</button></p>');
    q('[data-wd-reset]', rs).addEventListener('click', function () {
      wordList().then(function (WL) { WL.resetSheet(CODE, GLOSS, function () { location.reload(); }); },
        function (e) { say(e.message, true); });
    });
    box.appendChild(rs);
    return c;
  }

  /* ---------------------------------------------------------------- how the pair is practised (a0.8.1, lane D, workstream 7)
     Two ways, a sentence on what each is for: the door's own (the default) and recall.  A change is saved at once and
     touches no schedule.  Under it, how much of each level recall can reach. */
  var PRACTICE = [['door', 'The door’s own way', 'To learn a language: the word met in its sentence, chosen, typed, ' +
                   'then the sentence built or translated, both ways round.'],
                  ['recall', 'Recall', 'For a language you already read and hear well: the translation shown, you say ' +
                   'or write the sentence in the language you practise, and grade yourself. Only sentences a person translated.']];
  function practiceCard(s) {
    var c = el('<section class="wd-card wd-practice" data-wd-practice><h2 class="wd-h2">How this pair is practised</h2>' +
      '<div data-wd-practice-ways></div><div data-wd-reach></div></section>');
    var ways = q('[data-wd-practice-ways]', c), name = 'wd-practice-' + CODE + '-' + GLOSS;
    PRACTICE.forEach(function (p) {
      var f = el('<label class="wd-set wd-check wd-way"><input type="radio"><span><b></b> <small class="wd-dim"></small></span></label>');
      f.setAttribute('data-practice', p[0]);
      var r = q('input', f);
      r.name = name;
      r.value = p[0];
      r.checked = (s.settings.practice || 'door') === p[0];
      q('b', f).textContent = p[1];
      q('small', f).textContent = p[2];
      r.addEventListener('change', function () {
        if (!r.checked) return;
        postJ('/words/api/settings', pairBody({changes: {practice: p[0]}})).then(function () {
          say(p[0] === 'recall' ? 'Saved: this pair is practised for recall. Every word keeps its schedule.' :
            'Saved: this pair is practised the door’s own way. Every word keeps its schedule.');
          draw();
        }, function (e) { say(e.message, true); });
      });
      ways.appendChild(f);
    });
    // WHAT RECALL CAN REACH, level by level: a word with no sentence a person translated is left for later
    var reach = q('[data-wd-reach]', c), rows = (s.recall_reach || []).filter(function (r) { return r.words; });
    if (rows.length) {
      var p = el('<p class="wd-dim">What recall can reach:</p>'), ul = el('<ul class="wd-reach"></ul>');
      rows.forEach(function (r) {
        var li = el('<li></li>');
        li.setAttribute('data-level', r.level);
        li.setAttribute('data-without', r.without);
        li.textContent = 'Level ' + r.level + ': ' + (r.without ?
          r.without + ' of ' + plural(r.words, 'word') + ' cannot be practised for recall: no translated sentence.' :
          'all ' + plural(r.words, 'word') + ' can be practised for recall.');
        ul.appendChild(li);
      });
      reach.appendChild(p);
      reach.appendChild(ul);
    }
    return c;
  }

  /* ---------------------------------------------------------------- the types of exercise (a0.8.1, lane D, workstream 6)
     One menu, a box per type, all ticked but "Build the sentence" (off, as the door has always had it).  A change is
     not saved at once: the menu first says how many words it leaves out (the words none of the types left ticked can
     ask), and the person keeps it or puts it back.  The last ticked box cannot be unticked, and the menu says why.
     Build and the whole sentence are the settings build_sentence and full_sentence; the rest is types_off. */
  function typesCard(s) {
    var c = el('<details class="wd-card wd-types" data-wd-types><summary class="wd-h2">Types of exercise</summary>' +
      '<p class="wd-dim">The exercises this pair asks. A word whose exercise would be of a type you untick gets the nearest ' +
      'type you left ticked.</p><div data-wd-types-list></div>' +
      '<p class="wd-dim" data-wd-types-last hidden>One type stays ticked: with none, no word could be asked.</p>' +
      (s.settings.practice === 'recall' ? '<p class="wd-dim" data-wd-types-recall>This pair is practised for recall: it asks ' +
       'the missing word typed the first time, then the whole sentence recalled. Your choice here is for the door’s own way, ' +
       'and is kept for when you go back to it.</p>' : '') +
      '<div class="wd-types-ask" data-wd-types-ask hidden><p data-wd-types-says></p>' +
      '<button type="button" class="wd-btn" data-wd-types-save>Keep this choice</button> ' +
      '<button type="button" class="wd-btn" data-wd-types-undo>Put it back</button></div></details>');
    var list = q('[data-wd-types-list]', c), ask = q('[data-wd-types-ask]', c), says = q('[data-wd-types-says]', c);
    var saved = {}, asked = 0;
    s.types.list.forEach(function (t) {
      saved[t.id] = t.on;
      var f = el('<label class="wd-set wd-check wd-type"><input type="checkbox"><span><b></b> <small class="wd-dim"></small></span></label>');
      f.setAttribute('data-type', t.id);
      if (t.extra) f.setAttribute('data-extra', '');
      q('b', f).textContent = t.name;
      q('small', f).textContent = t.says;
      q('input', f).checked = t.on;
      q('input', f).addEventListener('change', changed);
      list.appendChild(f);
    });
    function boxes() { return qa('[data-type] input', list); }
    function chosen() {
      var on = {};
      qa('[data-type]', list).forEach(function (f) { on[f.getAttribute('data-type')] = q('input', f).checked; });
      return on;
    }
    function offOf(on) { return Object.keys(on).filter(function (k) { return !on[k]; }); }
    function guard() {
      // THE LAST BOX: it cannot be unticked, and the line under the list says why
      // (a match is never the only way a word is asked: its boxes do not count as the one that stays)
      var ladder = qa('[data-type]:not([data-extra]) input', list), ticked = ladder.filter(function (b) { return b.checked; });
      ladder.forEach(function (b) { b.disabled = ticked.length === 1 && b.checked; });
      q('[data-wd-types-last]', c).hidden = ticked.length !== 1;
    }
    function changed() {
      guard();
      var on = chosen(), same = Object.keys(on).every(function (k) { return on[k] === saved[k]; });
      if (same) { ask.hidden = true; return; }
      var mine = ++asked;
      says.textContent = 'Counting the words this leaves out…';
      ask.hidden = false;
      q('[data-wd-types-save]', c).disabled = true;
      postJ('/words/api/types-check', pairBody({off: offOf(on)})).then(function (d) {
        if (mine !== asked) return;
        says.textContent = d.left_out ? 'This leaves out ' + plural(d.left_out, 'word') + ' of ' + d.of +
          ': none of the types left ticked can ask ' + (d.left_out === 1 ? 'it' : 'them') + '.' :
          'This leaves out no word: every word can still be asked.';
        says.setAttribute('data-left-out', d.left_out);
        q('[data-wd-types-save]', c).disabled = false;
      }, function (e) { if (mine === asked) says.textContent = e.message; });
    }
    q('[data-wd-types-undo]', c).addEventListener('click', function () {
      qa('[data-type]', list).forEach(function (f) { q('input', f).checked = saved[f.getAttribute('data-type')]; });
      asked++;
      ask.hidden = true;
      guard();
    });
    q('[data-wd-types-save]', c).addEventListener('click', function () {
      var on = chosen(), off = offOf(on);
      var ch = {types_off: off.filter(function (k) { return k !== 'build' && k !== 'whole'; }),
                build_sentence: on.build, full_sentence: on.whole};
      postJ('/words/api/settings', pairBody({changes: ch})).then(function () {
        saved = on;
        ask.hidden = true;
        say('Saved.');
      }, function (e) { says.textContent = e.message; });
    });
    guard();
    return c;
  }

  /* ---------------------------------------------------------------- your books and videos (a0.8.11, modular decks)
     THE PERSON'S OWN GLOSSED BOOKS AND VIDEOS BESIDE THE DECK (docs/words.md "Your books and videos beside the deck"): each
     title is read into the deck by itself, in the background, when it is glossed, changed or removed; nothing is built.
     One choice a title; how many of its sentences the deck can ask; the words the deck does not have, each to be added.
     While something is being read the card asks again every 3 s, else every 20 s while it is open, and whenever the page
     is come back to; the page is drawn again when what the deck can ask has changed (levels and topics count it). */
  var SHELF_OPEN = false, SHELF_SEEN = null, SHELF_LOOK = null, SHELF_WAITS = 0, shelfTimer = 0;
  function shelfSig(d) {
    return JSON.stringify([d.pack, d.titles.map(function (r) { return [r.topic, r.title, r.asked, r.on]; })]);
  }
  function shelfCard(s) {
    var c = el('<details class="wd-card wd-shelf" data-wd-shelf><summary class="wd-h2">Your books and videos</summary>' +
      '<p class="wd-dim">The deck asks sentences from the books and videos you glossed, and those with enough of its words are topics. ' +
      '<span data-wd-shelf-itself>Gloss one, change it or remove it, and the deck follows by itself shortly after: there is ' +
      'nothing to build.</span> <span data-wd-order-sent>' + ORDER_SENT + '</span> One glossed badly teaches wrong meanings: ' +
      'untick it.</p><div data-wd-shelf-body><p class="wd-dim">Loading…</p></div></details>');
    var body = q('[data-wd-shelf-body]', c), mine = 0, last = '';
    function kindOf(r) { return r.kind === 'video' ? 'video' : 'book'; }
    function rowHtml(r, pack, stopped) {
      // (a title not read yet has no number to say)
      var say = [kindOf(r)].concat(r.chunks || r.state === 'ready' ? plural(r.chunks, 'glossed chunk') : []), more = '';
      if (pack && r.on && r.state === 'ready') say.push(plural(r.asked, 'sentence') + ' the deck can ask');
      if (r.on && r.state === 'failed') {
        more = '<span class="wd-warn" data-shelf-failed>It could not be read into the deck' + (r.why ? ': ' + esc(r.why.replace(/[.\s]+$/, '')) : '') +
          '.</span> <button type="button" class="wd-btn" data-shelf-read>Read it again</button>';
      } else if (pack && r.on && r.state !== 'ready') {
        more = '<span class="wd-dim" data-shelf-reading="' + esc(r.state) + '">' + (r.state === 'reading' ?
          'Being read into the deck…' : stopped ? (r.chunks ? 'Its last change is not in the deck yet.' : 'Not read into the deck yet.') : 'Waiting to be read into the deck…') + '</span>';
      }
      if (pack && r.on && r.missing) more += (more ? ' ' : '') + '<button type="button" class="wd-btn" data-shelf-missing>' +
        plural(r.missing, 'word') + ' the deck does not have</button>';
      return '<div class="wd-shelf-item" data-shelf-topic="' + esc(r.topic) + '" data-kind="' + kindOf(r) + '">' +
        '<label class="wd-set wd-check wd-shelf-row"><input type="checkbox"' + (r.on ? ' checked' : '') +
        '><span><b dir="auto">' + esc(r.title) + '</b> <small class="wd-dim">' + esc(say.join(' · ')) + '</small></span></label>' +
        (more ? '<p class="wd-row wd-shelf-more">' + more + '</p>' : '') + '</div>';
    }
    function bodyHtml(d) {
      var ch = d.choice || {}, off = ch.videos === false, rows = d.titles;
      var h = rows.map(function (r) { return rowHtml(r, d.pack, !!d.why); }).join('') ||
        '<p class="wd-dim" data-wd-shelf-none>No book or video here is glossed in this pair yet.</p>';
      if (rows.length && !d.pack) h = '<p class="wd-dim" data-wd-shelf-nopack>There is no deck for this pair yet. The titles ticked here ' +
        'are in it as soon as there is one.</p>' + h;
      // THE READING OF THE WHOLE PAIR STOPPED (no room on the disk): said once, over the titles, with one way to try again
      if (rows.length && d.pack && d.why) h = '<p class="wd-warn" data-wd-shelf-why>Your books and videos could not be read into the deck: ' +
        esc(d.why.replace(/[.\s]+$/, '')) + '.</p><p class="wd-row"><button type="button" class="wd-btn" data-wd-shelf-again>Read them again</button></p>' + h;
      if (d.pack && d.cannot_tell && rows.some(function (r) { return r.on; })) {
        h += '<p class="wd-dim" data-wd-shelf-cannot-tell>Parseh cannot tell which words of these titles the deck does not have: ' +
          'this language is written without spaces, and its dictionary, which shows where a word ends, is not on ' + HERE + '.</p>';
      }
      if (off || rows.some(function (r) { return r.kind === 'video'; })) {
        h += '<p class="wd-row"><button type="button" class="wd-btn" data-wd-shelf-videos="' + (off ? 'on">Use every video' :
          'off">Books only: leave out every video') + '</button></p>';
      }
      if (off) h += '<p class="wd-dim" data-wd-shelf-later>Books only: a video you gloss later is left out too.</p>';
      if (d.pack && d.gone) {
        h += '<p data-wd-shelf-gone data-gone="' + d.gone + '">' + plural(d.gone, 'word') + ' ' + (d.gone === 1 ? 'has' : 'have') +
          ' no sentence left: ' + (d.gone === 1 ? 'it is' : 'they are') + ' asked without one where this pair allows the word ' +
          'alone, else not at all.</p>';
      }
      if (rows.length) h += '<p class="wd-dim">The choice is this pair’s, on every device you sync.</p>';
      return h;
    }
    function wire(d) {
      var choice = {off: (d.choice || {}).off || [], videos: (d.choice || {}).videos !== false};
      qa('.wd-shelf-item', body).forEach(function (item) {
        var t = item.getAttribute('data-shelf-topic'), box = q('input', item);
        // with Books only on, a video's box says it is out and does not move: "Use every video" brings them back
        if (!choice.videos && item.getAttribute('data-kind') === 'video') { box.checked = false; box.disabled = true; }
        box.addEventListener('change', function () {
          var off = choice.off.filter(function (x) { return x !== t; });
          if (!box.checked) off.push(t);
          save({off: off, videos: choice.videos}, t);
        });
        var again = q('[data-shelf-read]', item), miss = q('[data-shelf-missing]', item);
        if (again) again.addEventListener('click', function () {
          again.disabled = true;
          postJ('/words/api/shelf-read', pairBody({topic: t})).then(load, function (e) { again.disabled = false; say(e.message, true); });
        });
        if (miss) miss.addEventListener('click', function () {
          missingWords(d.titles.filter(function (r) { return r.topic === t; })[0], load);
        });
      });
      var all = q('[data-wd-shelf-again]', body);
      if (all) all.addEventListener('click', function () {
        all.disabled = true;
        postJ('/words/api/shelf-read', pairBody({})).then(load, function (e) { all.disabled = false; say(e.message, true); });
      });
      var vb = q('[data-wd-shelf-videos]', body);
      if (vb) vb.addEventListener('click', function () {
        // Use every video: every video back, those unticked one by one too
        save(vb.getAttribute('data-wd-shelf-videos') === 'on' ?
          {off: choice.off.filter(function (x) { return x.indexOf('video:') !== 0; }), videos: true} : {off: choice.off, videos: false});
      });
    }
    function load(quiet) {
      var me = ++mine;
      clearTimeout(shelfTimer);
      return getJ('/words/api/shelf?' + pairQ()).then(function (d) {
        if (me !== mine || !c.isConnected) return;
        var sig = shelfSig(d), was = SHELF_SEEN, now = JSON.stringify(d);
        // asked often while something is read, and for a minute while something is about to be; a reading that stopped is not
        var wait = !d.busy && !d.why && d.pack && d.titles.some(function (r) { return r.on && /^(waiting|reading)$/.test(r.state); });
        if (!wait) SHELF_WAITS = 0; else if (!SHELF_WAITS) SHELF_WAITS = Date.now();
        var busy = d.busy || wait && Date.now() - SHELF_WAITS < 60000;
        next(busy ? 3000 : 20000);
        if (was !== null && was !== sig && !busy && !sheetOpen && !writing()) {
          SHELF_SEEN = sig; draw(); return;       // what the deck can ask changed: levels and topics say it too
        }
        if (was === null) SHELF_SEEN = sig;
        if (now === last) return;
        last = now;
        // drawn again under a hand: the box or button that had the focus has it still
        var a = document.activeElement, at = a && body.contains(a) ? a.closest('[data-shelf-topic]') : null;
        var held = at && [at.getAttribute('data-shelf-topic'), a.tagName];
        body.innerHTML = bodyHtml(d);
        wire(d);
        if (held) qa('.wd-shelf-item', body).forEach(function (x) {
          var f = x.getAttribute('data-shelf-topic') === held[0] && q(held[1].toLowerCase(), x);
          if (f) f.focus({preventScroll: true});
        });
      }, function (e) {
        if (me !== mine) return;
        next(20000);
        if (quiet !== true || !last) { last = ''; body.innerHTML = '<p class="wd-warn">' + esc(e.message) + '</p>'; }
      });
    }
    // a field of the page being written in is not drawn away from under the hand
    function writing() {
      var a = document.activeElement;
      return !!a && root.contains(a) && a.matches('textarea, select, input:not([type=checkbox]):not([type=radio])');
    }
    function next(ms) {
      clearTimeout(shelfTimer);
      if (!document.hidden && (c.open || ms < 20000)) shelfTimer = setTimeout(function () { if (c.isConnected) load(true); }, ms);
    }
    function save(choice) {
      qa('input, button', body).forEach(function (x) { x.disabled = true; });
      postJ('/words/api/shelf-choice', pairBody({choice: choice})).then(function () {
        say('Saved.'); last = '';
        load();
      }, function (e) { say(e.message, true); last = ''; load(); });
    }
    c.addEventListener('toggle', function () { SHELF_OPEN = c.open; if (c.open) load(); });
    if (SHELF_OPEN) c.open = true;
    SHELF_LOOK = function () { if (c.isConnected) load(true); };
    // the first look is taken also while the card is folded: what it saw is what a change is told by
    if (!c.open && SHELF_SEEN === null) setTimeout(function () { if (c.isConnected && !c.open) load(true); }, 0);
    return c;
  }
  document.addEventListener('visibilitychange', function () { if (!document.hidden && SHELF_LOOK) SHELF_LOOK(); });
  window.addEventListener('pageshow', function (e) { if (e.persisted && SHELF_LOOK) SHELF_LOOK(); });

  /* THE WORDS OF A TITLE THE DECK DOES NOT HAVE (wordown.missing), the commonest first: each opens Add a word filled in,
     the chunk offered as the person's own sentence, and the list is there again after it, without the word.  A long
     list is drawn a hundred at a time. */
  var MISSING_STEP = 100;
  function missingWords(r, after) {
    var box = el('<div class="wd-missing" data-wd-missing><p class="wd-dim">Words of <b dir="auto"></b> the deck does not have, the ' +
      'most frequent first. Some may be names.</p><ol class="wd-missing-list" data-missing-list></ol>' +
      '<p class="wd-row" data-missing-more-row hidden><button type="button" class="wd-btn" data-missing-more></button></p></div>');
    q('b', box).textContent = r.title;
    var list = q('[data-missing-list]', box), moreRow = q('[data-missing-more-row]', box), rows = [], shown = 0, from = 0;
    list.innerHTML = '<li class="wd-dim">Loading…</li>';
    function open() { var at = sheet('Words the deck does not have', box, [{label: 'Done', primary: true, run: function () { closeSheet(); if (after) after(); }}]); at.body.scrollTop = from; return at; }
    function row(w) {
      var li = el('<li class="wd-missing-row"><span class="wd-missing-word"><b dir="auto"></b> <small class="wd-dim"></small>' +
        '<span class="wd-missing-chunk" dir="auto"></span></span><button type="button" class="wd-btn" data-missing-add>Add this word</button></li>');
      q('b', li).textContent = w.word;
      q('b', li).setAttribute('lang', CODE.split('.')[0]);
      q('small', li).textContent = w.times === 1 ? 'once' : w.times === 2 ? 'twice' : w.times + ' times';
      var ch = q('.wd-missing-chunk', li);
      ch.textContent = w.chunk ? w.chunk.src : '';
      ch.setAttribute('lang', CODE.split('.')[0]);
      q('button', li).setAttribute('aria-label', 'Add this word: ' + w.word);
      q('button', li).addEventListener('click', function () {
        from = li.closest('.wd-sheet-body').scrollTop;
        addWord(open, {word: w.word, chunk: w.chunk, title: r.title, added: function () {
          rows.splice(rows.indexOf(w), 1); shown--;
          li.remove(); more(0);
          open();
        }});
      });
      return li;
    }
    function more(n) {
      var part = document.createDocumentFragment();
      rows.slice(shown, shown + n).forEach(function (w) { part.appendChild(row(w)); });
      shown = Math.min(rows.length, shown + n);
      list.appendChild(part);
      if (!rows.length) list.innerHTML = '<li class="wd-dim" data-missing-none>None: the deck has every word of it.</li>';
      moreRow.hidden = shown >= rows.length;
      q('button', moreRow).textContent = 'Show ' + Math.min(MISSING_STEP, rows.length - shown) + ' more of ' + (rows.length - shown);
    }
    q('button', moreRow).addEventListener('click', function () { more(MISSING_STEP); });
    open();
    getJ('/words/api/shelf-words?' + pairQ() + '&topic=' + encodeURIComponent(r.topic)).then(function (d) {
      list.textContent = ''; rows = d.words || []; more(MISSING_STEP);
    }, function (e) { list.innerHTML = '<li class="wd-warn">' + esc(e.message) + '</li>'; });
  }

  /* ================================================================ a word's page */
  function wordPage() {
    qa('[data-keep-ref]').forEach(function (b) {
      b.addEventListener('click', function () { keepIt({unit: b.getAttribute('data-unit'), ref: b.getAttribute('data-keep-ref')}); });
    });
    qa('[data-wd-form1]').forEach(function (b) {
      b.addEventListener('click', function () {
        var on = b.getAttribute('data-wd-form1') === '1';
        b.disabled = true;
        setForm1(b.getAttribute('data-word'), on).then(function () {
          b.disabled = false;
          b.setAttribute('data-wd-form1', on ? '0' : '1');
          b.textContent = FORM1_LABEL[on ? 1 : 0];
          var line = b.closest('[data-wd-form1-line]'), sayEl = line && q('[data-wd-form1-say]', line);
          if (sayEl) sayEl.textContent = FORM1_SAY[on ? 1 : 0];
        }, function (e) { b.disabled = false; say(e.message, true); });
      });
    });
  }

  /* ---------------------------------------------------------------- choose a word, not type it (form 1)
     Where typing the target script is a barrier: the word is asked from the bank in production, whatever its
     stage.  The word's own choice, kept in its schedule files (it travels with sync); one button that says what
     it DOES (the change), on the word's page and in the ⓘ sheet, and the word's page says in a line what is on
     now.  ("The bank" is the exercise author's word, not the learner's.) */
  var FORM1_LABEL = ['Let me choose this word, not type it', 'Ask me to type this word again'];
  var FORM1_SAY = ['You type this word once you know it a little.',
                   'You choose this word from four, and never type it.'];
  function setForm1(word, on) { return postJ('/words/api/form1', pairBody({word: word, on: on})); }

  /* ================================================================ studying */
  function study() {
    var stage = q('#study-stage'), result = q('#study-result'), bar = q('#rating-bar'), done = q('#study-done');
    var nopack = q('#study-nopack'), hintBox = q('#wd-hint'), solution = q('#study-solution');
    var bCheck = q('#btn-check'), bShow = q('#btn-show'), bNext = q('#btn-next'), bHint = q('#btn-hint');
    var bOver = q('#btn-override'), bOrigin = q('#btn-origin'), bSkip = q('#btn-skip');
    var params = new URLSearchParams(location.search), filter = {};
    ['level', 'levels', 'topic', 'added', 'below', 'only'].forEach(function (k) { if (params.get(k)) filter[k] = params.get(k); });
    var skip = [], cur = null, busy = false, seq = 0;
    var MACH = {};          // a sentence -> its machine's reading: this page's memory, until it is closed
    /* CRAM (a0.8.5, docs/words.md "Cram"): ?topic=…&cram=met|all.  Review that writes nothing: the words of the choice
       in an order of their own (the store's), each in the exercise its stage gives, through the cram's own doors
       (cram-next, cram-answer: no write path); a wrong answer goes to the end of the queue until it is right.  The
       queue is this page's: a reload starts the cram again.  Bad sentence is the one thing that still writes. */
    var CRAM = /^(met|all)$/.test(params.get('cram') || '') ? params.get('cram') : null;
    var cram = CRAM ? {topic: params.get('topic') || '', queue: null, total: 0, done: 0, first: 0, seen: {}, turn: 0,
                       name: '', back: sameSite(document.referrer)} : null;
    var cramBox = q('#study-cram-done');
    function sameSite(u) {
      try { var x = new URL(u); return x.origin === location.origin && x.pathname !== location.pathname ? u : ''; }
      catch (e) { return ''; }
    }
    if (cram) {
      document.documentElement.classList.add('wd-cramming');
      qa('[data-wd-add]').forEach(function (b) { b.hidden = true; });          // no word is added to Your words
    }

    function counts(n) {
      if (!n) return '';
      var b = [];
      if (n.review) b.push(plural(n.review, 'review'));
      if (n.learning) b.push(n.learning + ' learning');
      if (n.added) b.push(n.added + ' added by you');
      if (n['new']) b.push(n['new'] + ' new');
      return b.join(' · ') || 'nothing waiting';
    }
    function hideAll() {
      [result, bar, bCheck, bShow, bNext, bHint, bOver, hintBox, solution, done, nopack, cramBox].forEach(function (x) { if (x) x.hidden = true; });
      qa('[data-wd-found], [data-wd-match-others], [data-wd-after-picture], [data-wd-self-rate], [data-wd-others], [data-wd-dicts-after], [data-wd-unsaved]').forEach(function (x) { x.remove(); });
      nextOff(false);
    }
    /* "IN THE DICTIONARY", AFTER THE ANSWER (a0.8.5, the meanings brief H; docs/words.md "The dictionary's entries on
       the pages"): the asked word's every dictionary entry, the card's line marked, drawn by itself on every type of
       exercise once it is answered -- never before (the gate of the readers' help: asked here, from afterAnswer and
       the self-rated card's Show, never from load).  It stands after the answer bar: under the verdict on a phone and
       in the app (the bar is fixed at the foot), under Next on a computer, so Next is never pushed out of reach. */
    function cardTrans(r) {
      return (r.post && r.post.trans) || String(r.unit || '').split('|')[1] || '';
    }
    function dictAfter() {
      var mine = cur, r = mine && mine.r;
      if (!r || mine.dicts) return;
      mine.dicts = true;
      var key = (r.word || {}).key || String(r.unit || '').split('|')[0];
      if (!key) return;
      getJ('/words/api/entries?' + pairQ() + '&key=' + encodeURIComponent(key) + '&asked=1&card=' + encodeURIComponent(cardTrans(r)))
        .then(function (d) {
          if (cur !== mine || !d.html) return;
          var b = el('<div class="wd-dicts-after" data-wd-dicts-after></div>');
          b.appendChild(el(d.html));
          // A MATCH: the card's word open, each other row's word one press away
          ((r.match || {}).rows || []).forEach(function (row) {
            if (row.card || !row.key) return;
            var lab = el('<span>In the dictionary: <bdi></bdi> <span class="wd-dim"></span></span>');
            var bd = q('bdi', lab);
            bd.textContent = row.head; bd.lang = CODE; bd.dir = langOf(CODE).dir || 'ltr';
            q('.wd-dim', lab).textContent = '— ' + row.meaning;
            b.appendChild(dictsFold(row.key, lab));
          });
          var at = q('.dk-answerbar') || result;
          at.insertAdjacentElement('afterend', b);
        }, function () { /* the block is an addition: the exercise goes on without it */ });
    }
    function load() {
      if (cram) return cramLoad();
      hideAll();
      bOrigin.disabled = bSkip.disabled = true;
      return postJ('/words/api/next', pairBody({filter: filter, skip: skip})).then(show, function (e) {
        stage.innerHTML = '<p class="pv-status"></p>';
        q('p', stage).textContent = 'The next word could not be fetched: ' + e.message;
      });
    }
    function cramLoad() {
      hideAll();
      bOrigin.disabled = bSkip.disabled = true;
      var started = cram.queue ? Promise.resolve() :
        getJ('/words/api/cram?' + pairQ() + '&topic=' + encodeURIComponent(cram.topic) + '&cram=' + CRAM).then(function (d) {
          cram.queue = (d.units || []).slice();
          cram.total = cram.queue.length;
          cram.name = d.name || cram.topic;
        });
      return started.then(function () {
        if (!cram.queue.length) return cramDone();
        cram.turn += 1;
        return postJ('/words/api/cram-next', pairBody({unit: cram.queue[0], topic: cram.topic, turn: cram.turn})).then(function (r) {
          if (r.state === 'skip') {
            // nothing can be made of this word now (no sentence left): it leaves the cram, and the count
            cram.queue.shift();
            cram.total -= 1;
            return cramLoad();
          }
          show(r);
        });
      }).catch(function (e) {
        stage.hidden = false;
        stage.innerHTML = '<p class="pv-status"></p>';
        q('p', stage).textContent = 'The cram could not go on: ' + e.message;
      });
    }
    function cramBar() {
      return 'Cram · ' + topicName(cram.name) + ' · ' + Math.min(cram.done + 1, cram.total) + ' of ' + cram.total;
    }
    /* THE END: how many words, how many right at the first try; Cram again (the same choice, a new order, this page)
       and Back to where it started */
    function cramDone() {
      closeCloud();
      cur = null;
      seq += 1;
      hideAll();
      stage.hidden = true;
      cramBox.hidden = false;
      bOrigin.hidden = bSkip.hidden = true;                // nothing left to ask about or skip
      q('#study-counts').textContent = 'Cram · ' + topicName(cram.name);
      q('[data-wd-cram-said]', cramBox).textContent = plural(cram.total, 'word') + ' · ' + cram.first + ' right at the first try';
      var back = q('[data-wd-cram-back]', cramBox);
      if (cram.back) back.href = cram.back;
      q('[data-wd-cram-again]', cramBox).focus({preventScroll: true});
    }
    /* THE FIELD IS IN THE LANGUAGE IT EXPECTS (the language its answers are judged in, judge_lang): the meaning of a
       Persian word is typed in English, left to right, though the renderer gave the field the target's direction;
       a blank of the sentence and the whole sentence are typed in the target language. */
    function answerLang(i, code) {
      var c = String(code || '').split('.')[0], L = LANGS.filter(function (x) { return x.code === c; })[0];
      if (!c) return;
      i.lang = c;
      i.dir = L ? L.dir : 'auto';
    }
    function typedInputs(ex) {
      return qa('input[type=text], input:not([type]), textarea', ex).filter(function (i) { return !i.closest('.wd-hint'); });
    }
    /* WHAT IS STUDIED, NAMED OVER THE EXERCISE (workstream 10; a0.8.5, point 5): the choice as one, with its count
       ("Studying: Basic concepts, level 2: 37 words, 5 due."), Every topic and every level said too, and Change… (the
       chooser); a set's session names the set, with no Change… (a set keeps its own order) */
    function filterLine(f) {
      var line = q('#study-filter');
      if (!line) return;
      choiceLine(line, f, function () {
        studyChooser({chosen: function () { chosenNow(); }});
      });
    }
    /* A CROSSING THAT RAN OUT (point 5): said, with the nearest widenings that hold something (the store's `widen`),
       each a button; nothing changes until one is pressed */
    function widenOffer(r) {
      var box = q('[data-wd-widen]', done);
      if (box) box.remove();
      var f = r.filter || {}, wid = r.widen || [];
      if (!wid.length || cram) return;
      box = el('<div class="wd-widen" data-wd-widen><p></p><p class="wd-row"></p></div>');
      var topic = f.name ? topicName(f.name) : '';
      q('p', box).textContent = choiceName(topic, f.levels) + ' has nothing more to study now. Study wider?';
      wid.forEach(function (w) {
        var b = el('<button type="button" class="wd-btn"></button>');
        b.textContent = choiceName(w.name ? topicName(w.name) : '', w.levels) + ' · ' + countSaid(w.count);
        b.setAttribute('data-wd-widen-to', (w.topic || '') + '|' + (w.levels || []).join(','));
        b.addEventListener('click', function () {
          b.disabled = true;
          saveChoice(w).then(chosenNow, function (e) { b.disabled = false; say(e.message, true); });
        });
        q('.wd-row', box).appendChild(b);
      });
      q('#study-next-due').insertAdjacentElement('afterend', box);
    }
    /* AN ADDRESS THAT NAMES A TOPIC OR LEVELS (an old link, a book's "study these words") is the choice from now on: kept
       in the pair, and the page studies it with no filter of its own.  A set, Added by me with the words below the
       start, and a cram keep their own filter for their session. */
    function arrive() {
      if (cram || filter.below || /^set:/.test(filter.topic || '') || !(filter.topic || filter.level || filter.levels || filter.added))
        return Promise.resolve();
      var lv = filter.level ? [+filter.level] : String(filter.levels || '').split(/[,]/).map(Number).filter(function (n) { return n > 0; });
      var m = /^(\d)-(\d)$/.exec(String(filter.levels || ''));
      if (m) { lv = []; for (var i = +m[1]; i <= +m[2]; i++) lv.push(i); }
      var ch = {topic: filter.added ? 'added' : filter.topic || '', levels: lv, only: !!filter.only};
      return saveChoice(ch).then(function () {
        filter = {};
        try { history.replaceState(history.state, '', location.pathname); } catch (e) {}
      }, function () {});
    }
    // a choice made here: the page studies it from now on (the address keeps no filter of its own) and starts again
    function chosenNow() {
      filter = {};
      skip = [];
      try { history.replaceState(history.state, '', location.pathname); } catch (e) {}
      load();
    }
    /* asked again, with nothing drawn until there is something else to say; whatever is shown meanwhile ends it */
    function readingAgain(at) {
      setTimeout(function () {
        if (at !== seq || done.hidden || !done.isConnected) return;
        if (document.hidden) return readingAgain(at);
        postJ('/words/api/next', pairBody({filter: filter, skip: skip})).then(function (r) {
          if (at !== seq || done.hidden) return;
          if (waits(r) && waits(r) === waited) readingAgain(at); else show(r);
        }, function () { readingAgain(at); });
      }, 3000);
    }
    /* not the end: the person's books and videos are being read into the deck (a new pack), or could not be, and why */
    var waited = '';
    function waits(r) { return r.state !== 'done' ? '' : r.reading ? 'reading' : r.why ? 'stopped ' + r.why : ''; }
    function show(r, keep) {
      closeCloud();
      cur = null;
      seq += 1;
      hideAll();
      // (how many words a title has is not known while it is being read)
      waited = waits(r);
      filterLine(cram ? null : waited && r.filter ? Object.assign({}, r.filter, {count: null}) : r.filter);
      q('#study-counts').textContent = cram ? cramBar() : waited ? '' : counts(r.counts);
      var cl = q('#study-cram-line');
      if (cl) cl.hidden = !cram;
      if (r.state === 'no pack') { stage.hidden = true; nopack.hidden = false; return; }
      if (r.state === 'done') {
        stage.hidden = true; done.hidden = false;
        // Study goes on by itself with them in either case: a reading that stopped is tried again while this page is open
        q('h2', done).textContent = r.reading ? 'Your books and videos are being read into the deck' :
          waited ? 'Your books and videos could not be read into the deck' : 'Nothing more to study now';
        done.toggleAttribute('data-wd-reading', !!r.reading);
        done.toggleAttribute('data-wd-stopped', !!waited && !r.reading);
        q('#study-next-due').textContent = r.reading ? 'Study goes on by itself as soon as they are.' :
          waited ? r.why.charAt(0).toUpperCase() + r.why.slice(1).replace(/[.\s]+$/, '') + '. Once that is mended, Study goes on by itself.' :
          r.next_due ? 'The next one is due ' + new Date(r.next_due).toLocaleString() + '.' : '';
        widenOffer(waited ? {} : r);
        if (waited) readingAgain(seq);
        return;
      }
      stage.hidden = false;
      stage.innerHTML = r.html || '';
      qa('.exercise-correction, .ex-edit, .ex-to-deck', stage).forEach(function (x) { x.remove(); });
      closeLinePop();
      if (r.line) {
        lineSound = r.line.sound === 'spoken' ? 'spoken' : 'written';
        keepLine(stage, r.line);
        lineNote(stage, r.line);
      }
      markUnread(stage);
      soundFrom(stage, r.sound_from);
      if (typeof applyTypo === 'function' && typeof loadTypo === 'function') applyTypo(loadTypo(null)); // eslint-disable-line no-undef
      var run = typeof bindExercises === 'function' ? bindExercises(stage, {chainBar: false}) : {exercises: [], judge: function () { return false; }}; // eslint-disable-line no-undef
      lineGroup(stage);     // a card with Hide transliterations and no line word by word too
      var ex = run.exercises[0] || q('.exercise', stage);
      cur = {r: r, run: run, ex: ex, hinted: false, pending: null, answered: false,
             flash: ex && ex.dataset.primitive === 'flashcard'};
      // WHAT IS ASKED, over the exercise (wordgen.label_of): "Type the meaning", not the renderer's "Fill the blanks"
      // over a question with no blank
      var kick = ex && q('.ex-kicker', ex);
      if (kick && r.label) kick.textContent = r.label;
      // THE PART OF SPEECH (a0.8.5, the seven points B: wordspage.pos_label) where the word is studied as two, a noun and
      // a verb (fish: pesca, pescare): beside what is asked, in the dictionary's word
      if (kick && r.pos_label) {
        var pl = document.createElement('span');
        pl.className = 'wd-pos';
        pl.setAttribute('data-wd-pos', r.pos_label);
        pl.textContent = r.pos_label;
        kick.insertAdjacentElement('afterend', pl);
      }
      // the sentence each field answers: a typed blank's own line, or the full sentence's gloss line (the renderer's
      // own choice, app.js "ON A PHONE THE KEYBOARD")
      typedInputs(stage).forEach(function (i) {
        var x = i.closest('.exercise') || stage;
        plainField(i, i.closest('.ex-fill-typed') || q('.ex-translate-text', x) || x);
        answerLang(i, r.judge_lang);
        // a field that is the whole answer (a meaning, a word for a picture): a finger's height and half the line
        var line = i.closest('.ex-fill-typed');
        if (line && !(line.textContent || '').trim()) i.classList.add('wd-lone');
      });
      var self = r.graded === 'self';
      bShow.hidden = !(self && cur.flash);
      bCheck.hidden = !bShow.hidden;
      // the recall card: nothing to check, the answer shown (typing is optional)
      bCheck.textContent = r.form === 9 ? 'Show the answer' : 'Check';
      // and not the renderer's own Compare, which would judge the sentence: the machine says only whether the word is in it
      if (r.form === 9) qa('.ex-translate-bar', stage).forEach(function (x) { x.remove(); });
      var h = r.hint || {};
      // ONE HINT BUTTON FOR ONE HINT: a typed blank drawn with its own Hint (the renderer's .ex-hint, which shows
      // the first letter in the blank) keeps it, and this page's button offers only what that one does not
      if (ex) layoutBlocks(ex, r);
      if (ex && r.help && r.help.length) markHelp(ex, r.help);
      openWords();
      if (ex && r.compounds && r.compounds.length) markCompounds(ex, r.compounds);
      pictureClosed();
      copyBefore();
      anotherOffer(keep);
      cur.innerHint = !!(ex && q('.ex-hint', ex));
      bHint.hidden = !(r.graded === 'auto' && (h.first && !cur.innerHint || h.gloss_hit && !/<strong>|class="seg-colour/.test(r.html || '') ||
        h.picture && !q('img[src*="/arasaac/"]', stage)));
      bOrigin.disabled = bSkip.disabled = false;
      machineOffer();
      var first = typedInputs(stage)[0];
      (first || (bShow.hidden ? bCheck : bShow)).focus({preventScroll: true});
      if (stage.getBoundingClientRect().top < 0) stage.scrollIntoView({block: 'start'});
    }
    /* A HARDER WORD, TAPPED FOR ITS MEANING (docs/words.md, "help"): a sentence kept for a commoner word holds one
       word of a harder band, and the pack knows its meaning.  The word itself is the one control: marked in the
       sentence, it shows its meaning on a line under the sentence, and hides it on a second tap.  It is about
       another word than the one asked, so it is no hint (cur.hinted and the exercise's data-hint-used are left
       alone).  Found as drawn: the sentence's text on each side of the blank (or of the word in colour), the
       nth time the word is written there -- a run of characters in Japanese or Chinese as well. */
    function markHelp(ex, helps) {
      // the gap (a bank's blank, a typed blank with its hint and expected answer) or the word in colour
      var mark = q('.ex-typed', ex) || q('.ex-blank', ex) || q('.seg-colour', ex);
      if (!mark) return;
      var box = mark.parentElement;
      while (box && box !== ex && !box.hasAttribute('lang')) box = box.parentElement;
      if (!box || box === ex) return;
      var line = document.createElement('p');
      line.className = 'wd-help-says';
      line.setAttribute('role', 'status');
      line.hidden = true;
      (box.closest('.ex-prompt, .ex-fill, .ex-fill-typed, .wd-sentence') || box).insertAdjacentElement('afterend', line);
      helps.forEach(function (h) {
        // A HELP THAT IS A COMPOUND (a0.8.4, D4: lib/wordpieces.py) marks every piece: all are found before any is
        // wrapped (the walker leaves out what a help already wraps), and one is missing leaves the whole plain
        var parts = h.pieces && h.pieces.length ? h.pieces : [h], spots = [];
        for (var i = 0; i < parts.length; i++) {
          var sp = locate(box, mark, parts[i]);
          if (!sp) return;
          spots.push(sp);
        }
        // wrapped from the last to the first: a split keeps the earlier offsets of the same text good
        var order = spots.map(function (x, i) { return i; }).sort(function (i, j) {
          var a = spots[i], c = spots[j];
          if (a.node === c.node) return c.at - a.at;
          return (a.node.compareDocumentPosition(c.node) & Node.DOCUMENT_POSITION_FOLLOWING) ? 1 : -1;
        });
        var btns = [];
        order.forEach(function (i) {
          var sp = spots[i], word = sp.node.splitText(sp.at);
          word.splitText(parts[i].word.length);
          var b = document.createElement('button');
          b.type = 'button';
          b.className = 'wd-help';
          b.setAttribute('aria-expanded', 'false');
          b.title = parts.length > 1 ? 'What these words mean, together' : 'What this word means';
          if (h.compound) { b.setAttribute('data-wd-compound', h.compound); b.setAttribute('data-wd-piece', String(i)); }
          word.parentNode.replaceChild(b, word);
          b.appendChild(word);
          btns[i] = b;
        });
        // the compound as the sentence writes it: its pieces, "…" where other words stand between them
        var said = btns[0].textContent;
        for (var k = 1; k < btns.length; k++) {
          var r = document.createRange();
          r.setStartAfter(btns[k - 1]);
          r.setEndBefore(btns[k]);
          said += (r.toString().trim() ? ' … ' : ' ') + btns[k].textContent;
        }
        btns.forEach(function (b) {
          b._wdGroup = btns;
          b._wdSaid = said;
          b._wdPiece = parts[btns.indexOf(b)].word;
          padHelp(b);
          b.addEventListener('click', function (e) {
            // inside the blank's line: the renderer's own clicks (a bank item dropped on a tap) are not for it
            e.stopPropagation();
            e.preventDefault();
            var open = b.getAttribute('aria-expanded') !== 'true';
            qa('.wd-help', ex).forEach(function (x) { x.setAttribute('aria-expanded', 'false'); });
            btns.forEach(function (x) { x.setAttribute('aria-expanded', String(open)); });
            line.hidden = !open;
            line.innerHTML = open ? '<bdi></bdi> — <bdi></bdi>' : '';
            if (open) { line.children[0].textContent = said; line.children[0].lang = box.getAttribute('lang'); line.children[1].textContent = h.gloss; }
            // the line opens or closes above a verdict already drawn: the verdict kept above the answer bar
            if (cur && cur.answered) verdictInView(b);
          });
        });
      });
    }
    // THE COMPOUNDS STANDING IN THE SENTENCE (a0.8.4, D5: lib/wordpieces.py compounds, r.compounds): each piece's
    // word is tagged with the compound's key, and a tap on any piece opens the compound's entry first, every piece
    // lit, and the word alone under it.  a0.8.5 (the compound-gloss brief, B and C): a piece the page draws as
    // several word controls (می کنم: «می» and «کنم») is marked on each, found by what is written as help_of finds a
    // word; and a tap opens the compound BEFORE the answer as after it -- unless the card's options could name it
    // (`before` false, wordspage.compounds_view: it opens after the answer).  The card's own compound is never
    // here: its pieces are the word asked.  A pack built before a0.8.4 sends none: the pieces open as words.
    function markCompounds(ex, cs) {
      qa('[data-wd-sentence]', ex).forEach(function (blk) {
        var mark = q('.ex-typed', blk) || q('.ex-blank', blk) || q('.seg-colour', blk);
        if (!mark) return;
        var box = mark.parentElement;
        while (box && box !== ex && !box.hasAttribute('lang')) box = box.parentElement;
        if (!box || box === ex) return;
        cs.forEach(function (c) {
          var group = [], per = [];
          for (var i = 0; i < c.pieces.length; i++) {
            var ws = controlsAt(box, mark, c.pieces[i]);
            if (!ws || ws.some(function (w) { return w.hasAttribute('data-wd-compound'); })) return;
            per.push(ws);
            group = group.concat(ws);
          }
          var said = per.map(function (ws) { return ws.map(function (w) { return w.textContent; }).join(' '); }).join(' ');
          per.forEach(function (ws, i) {
            ws.forEach(function (w) {
              w.setAttribute('data-wd-compound', c.key);
              w.setAttribute('data-wd-piece', String(i));
              w._wdGroup = group;
              w._wdSaid = said;
              w._wdPiece = c.pieces[i].word;
              w._wdBefore = c.before !== false;
            });
          });
        });
      });
    }
    // THE WORD CONTROLS A PIECE IS WRITTEN IN (a0.8.5): the piece found as locate finds a word (its side of the word
    // asked, the nth time it is written there), across as many text runs as it takes -- می کنم is two controls and
    // the space between -- and every control it covers, each covered whole (گرفت is no piece of «گرفتم»).  null
    // where it is not found, or a control is cut by it
    function controlsAt(box, mark, part) {
      var nodes = [], w = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), n;
      while ((n = w.nextNode())) {
        // every piece of the word asked is left out, as the server leaves out its whole place (a compound asked is
        // two coloured runs: ایستگاه اتوبوس, whose «و» is no «و» of the sentence)
        if (mark.contains(n) || n.parentElement.closest('.wd-help, .fn, .seg-colour, .ex-blank, .ex-typed, .wd-asked')) continue;
        var after = !!(mark.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING);
        if ((part.side === 'after') === after) nodes.push(n);
      }
      var text = nodes.map(function (x) { return x.nodeValue; }).join(''), at = -1, from = 0;
      for (var i = 0; i <= part.nth; i++) {
        at = text.indexOf(part.word, from);
        if (at < 0) return null;
        from = at + part.word.length;
      }
      var end = at + part.word.length, pos = 0, out = [];
      // what a piece may leave out, or take in, unseen: the spaces, and the marks a written word carries that nobody
      // sees (a non-joiner after تصمیمی‌, a left-to-right mark, a zero-width space inside می‎​کنند)
      var unseen = function (t) { return /^[\s\u200b-\u200f\u2060\ufeff]*$/.test(t); };
      for (var k = 0; k < nodes.length; k++) {
        var a = pos, v = nodes[k].nodeValue, b = pos + v.length;
        pos = b;
        if (b <= at || a >= end) continue;
        var ctl = nodes[k].parentElement.closest('.wd-w');
        if (!ctl) {
          if (!unseen(v.slice(Math.max(0, at - a), Math.min(b, end) - a))) return null;
          continue;
        }
        if (!unseen(v.slice(0, Math.max(0, at - a))) || !unseen(v.slice(Math.min(v.length, end - a)))) return null;
        if (out.indexOf(ctl) < 0) out.push(ctl);
      }
      return out.length ? out : null;
    }
    // where the page finds a word of the sentence (lib/wordgen.py help_of, lib/wordpieces.py): its side of the word
    // asked (`mark`), the nth time it is written on that side -> {node, at} in one text run, or null (not found, or
    // split across two runs: left plain)
    function locate(box, mark, part) {
      var nodes = [], w = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), n;
      while ((n = w.nextNode())) {
        // (every piece of the word asked left out, as the server counts: lib/wordpieces.py _side)
        if (mark.contains(n) || n.parentElement.closest('.wd-help, .seg-colour, .ex-blank, .ex-typed, .wd-asked')) continue;
        var after = !!(mark.compareDocumentPosition(n) & Node.DOCUMENT_POSITION_FOLLOWING);
        if ((part.side === 'after') === after) nodes.push(n);
      }
      var text = nodes.map(function (x) { return x.nodeValue; }).join(''), at = -1, from = 0;
      for (var i = 0; i <= part.nth; i++) {
        at = text.indexOf(part.word, from);
        if (at < 0) return null;
        from = at + part.word.length;
      }
      for (var k = 0; k < nodes.length; k++) {
        var len = nodes[k].nodeValue.length;
        if (at < len) return at + part.word.length > len ? null : {node: nodes[k], at: at};
        at -= len;
      }
      return null;
    }
    // A WORD NARROWER THAN A FINGER (one kanji, a two-letter word) is widened to 48 px by padding that a negative
    // margin takes back: the tap area grows, the sentence's spacing does not (an unspaced sentence keeps no gaps)
    // -- but not since every word of the sentence is a control of its own (a0.8.1, workstream 5): widened, a harder
    // word took the taps of its neighbours (a Japanese particle beside it, a short Italian word), which are targets now
    function padHelp(b) {
      if (b.closest('[data-wd-sentence]')) return;
      if (!(document.documentElement.dataset.mode === 'mobile' || matchMedia('(pointer:coarse)').matches)) return;
      var w = b.getBoundingClientRect().width;
      if (w >= 48) return;
      var side = Math.ceil((48 - w) / 2);
      b.style.paddingInline = side + 'px';
      b.style.marginInline = (-side) + 'px';
    }
    /* A MACHINE'S READING, ON A TAP (the after-the-second-evaluation brief, 5.2).  A sentence nobody translated
       (source 5: r.machine, lib/wordgen.py) gets a button, "Show a machine's reading", where this direction has a
       translator installed (lib/mt.js ParsehMT.has: the computer's answer; none, and there is no button and nothing
       is said).  The line is made then, through the one seam every page translates through (ParsehMT.reading),
       and shown under the sentence marked as a machine's; the ⓘ sheet names the translator and its licence.
       Since a0.8.3 the pack may carry the computer's reading, made when it was assembled (r.machine.stored, with
       its credit in r.machine.by): the press then draws it with no translator asked.  A reading made on a tap:
       NOTHING IS STORED: not the pack, not the word's schedule (finish() posts no word of it), not the sync (nor
       the list of bad sentences, whose text is the exercise's without it: stageText), not a deck made with "Keep
       this one" (it keeps r.markdown, which it never enters).  The page remembers it
       until it is closed (MACH), and changes nothing else: no answer is checked against it.
       When: with the sentence where a person's translation would be in view (the clozes: r.machine.when
       "now"), after the answer where it would give the answer away (the meaning choice: "after"). */
    // WHAT IS SAID OF ITS RELIABILITY IS THE TRANSLATOR'S OWN (lib/translators.py `reliability`): the door names no
    // model, so a better translator added later says what it should of itself, and nobody has to remember this page
    function machineOffer() {
      var m = cur && cur.r.machine;
      if (!m || !m.text) return;
      var mine = cur;
      // THE PACK CARRIES IT (a0.8.3, the owner's decision of 2026-12-12; lib/wordmachine.py): made on the computer
      // when the pack was assembled, drawn on the same press with no translator asked -- the device's own, if it has
      // one, is not asked either (section 7, choice 2); where the pack has none, the tap below as before
      if (m.stored) {
        mine.machine = {stored: true, ready: true};
        if (m.when === 'now' || mine.answered) machineDraw();
        return;
      }
      if (!window.ParsehMT) return;
      ParsehMT.has(CODE, GLOSS).then(function (d) {
        if (!d || cur !== mine) return;
        mine.machine = {desc: d, ready: true};
        if (m.when === 'now' || mine.answered) machineDraw();
      });
    }
    function machineAfter() {
      if (cur && cur.machine && cur.machine.ready && !cur.machine.drawn) machineDraw();
    }
    function machineDraw() {
      var mine = cur, m = mine.r.machine;
      mine.machine.drawn = true;
      var box = el('<div class="wd-machine" data-wd-machine><button type="button" class="btn" data-wd-machine-go>' +
                   'Show a machine’s reading</button></div>');
      // under the sentence: after the line that holds it (a cloze's sentence, the meaning choice's prompt), outside
      // the exercise's body, which is inert once answered
      var at = q('.ex-fill-typed, .ex-fill', mine.ex) || q('.ex-prompt', mine.ex);
      while (at && at.parentElement && at.parentElement.closest('.ex-body') && at.parentElement !== mine.ex) at = at.parentElement;
      if (at && !at.closest('.ex-body')) at.insertAdjacentElement('afterend', box);
      else (mine.ex || stage).insertAdjacentElement('afterend', box);
      var b = q('button', box);
      b.addEventListener('click', function () {
        var known = MACH[mine.r.sentence];
        b.disabled = true;
        b.setAttribute('aria-busy', 'true');
        b.textContent = 'Reading it…';
        if (!m.stored) b.title = 'The first reading of this page loads the model; it takes a moment';
        (m.stored ? Promise.resolve({text: m.stored, by: m.by || {}}) : known ? Promise.resolve(known) :
          ParsehMT.reading(CODE, GLOSS, m.text)).then(function (res) {
          MACH[mine.r.sentence] = res;
          if (cur !== mine) return;
          mine.machine.shown = res;
          // OFTEN WRONG, SAID WHERE IT IS SHOWN (fixes.md 24 machine-label): the evaluation faulted 57 % of these
          // readings, a third of them gravely -- the line is never read as a translation a person wrote
          var line = el('<p class="wd-machine-line" data-wd-machine-line role="status"><span class="wd-machine-tag">' +
                        'A machine’s reading</span> <bdi dir="auto"></bdi>' +
                        '<span class="wd-machine-by" data-wd-machine-by></span>' +
                        '<span class="wd-machine-warn" data-wd-machine-warn></span></p>');
          // CREDITED WHERE IT IS SHOWN (the phase-2 review's fault 12), as the readers and the players credit theirs
          q('[data-wd-machine-by]', line).textContent = 'Made by ' + ((res.by && res.by.name) || 'a translator') + '.';
          q('[data-wd-machine-warn]', line).textContent = (res.by && res.by.reliability) || MACHINE_UNKNOWN;
          q('bdi', line).textContent = res.text;
          q('bdi', line).lang = GLOSS;
          line.title = 'Made by ' + (res.by.name || 'a translator') + (res.by.runs === 'pack' ?
            ' on ' + (res.by.made_on || 'the computer that assembled the practice pack') + ' when the pack was assembled; kept in the pack' :
            ' on this ' + (APP ? 'device' : 'computer') + ' when you asked, the practice pack having no reading of this sentence; kept nowhere');
          box.replaceChild(line, b);
          qa('[data-wd-machine-failed]', box).forEach(function (x) { x.remove(); });
        }, function (e) {
          b.disabled = false;
          b.removeAttribute('aria-busy');
          b.textContent = 'Show a machine’s reading';
          // SAID WHERE IT WAS ASKED, AND IT STAYS (the phase-2 review's B 14): a toast alone was gone before it was
          // read, offline above all, and the button looked as if it had never been pressed
          var why = q('[data-wd-machine-failed]', box) || el('<div class="wd-warn" data-wd-machine-failed role="status"></div>');
          var away = navigator.onLine === false || /failed to fetch|networkerror|load failed|could not be loaded/i.test(e.message || '');
          why.textContent = 'The machine’s reading could not be made: ';
          if (away) why.appendChild(document.createTextNode((APP ? 'this device' : 'this browser') +
            ' cannot reach Parseh just now. Press the button again once it can.'));
          // THE TRANSLATOR'S OWN REASON, AND WHERE TO ACT ON IT (a0.8.4): a refusal for memory names the smaller
          // translators of the pair and links to the pair's translators in Settings -> Reading help (lib/mt.js failure)
          else if (ParsehMT.failNode) why.appendChild(ParsehMT.failNode(e, CODE, GLOSS, 'wd-mt-failed'));
          else why.appendChild(document.createTextNode(e.message));
          box.appendChild(why);
        });
      });
    }
    /* The exercise's text as the page shows it, for the list of bad sentences (which every device gets): never with
       a machine's reading in it (5.2, "nothing is stored ... not in the sync"). */
    function stageText() {
      var copy = stage.cloneNode(true);
      qa('[data-wd-machine], [data-wd-live], [data-wd-earlier]', copy).forEach(function (x) { x.remove(); });
      return (copy.textContent || '').replace(/\s+/g, ' ').slice(0, 400);
    }
    /* ============ a0.8.1 lane D: THE SENTENCE IN A BLOCK OF ITS OWN (workstream 4), A TAP ON ITS WORDS AND A COPY
       BUTTON (workstream 5).

       The renderer draws the exercise as a deck's; here its pieces are set apart, so that no line holds the two
       languages: the instruction stays in the prompt, the translation (or a cloze's cue: the prompt's {no-bold}
       run) becomes a block of its own in the gloss language's direction, and the sentence in the language learned
       a block of its own in its direction (the meaning choice's run moved out of its question; a cloze's line is
       already one).  Each block says its `lang` and `dir`.  The sentence's translation, as a person wrote it, is
       put in the exercise only once the answer is checked, in the decks' explanation block (wordspage
       translation_html: drawn by the renderer that draws a deck's); never before, where it would give the
       meaning choice away. */
    function langOf(code) {
      var c = String(code || '').split('.')[0];
      return LANGS.filter(function (x) { return x.code === c; })[0] || {code: c, dir: 'ltr'};
    }
    function blockOf(cls, code, attr) {
      var L = langOf(code), d = document.createElement('div');
      d.className = cls;
      d.lang = L.code;
      d.dir = L.dir || 'ltr';
      if (attr) d.setAttribute(attr, '');
      return d;
    }
    function layoutBlocks(ex, r) {
      var prompt = ex && q('.ex-prompt', ex), sv = r.sentence_view;
      if (!prompt) return;
      var gl = q(':scope > .ex-no-bold', prompt);
      var lead = prompt;
      if (sv) {
        // the meaning choice's sentence: the run of the learned language inside the question
        var run = Array.prototype.filter.call(prompt.children, function (x) {
          return x.getAttribute('lang') && x.getAttribute('lang').split('-')[0] === sv.lang;
        })[0];
        if (run) {
          var sb = blockOf('wd-sentence', sv.lang, 'data-wd-sentence');
          sb.appendChild(run);
          prompt.insertAdjacentElement('afterend', sb);
          lead = sb;
          trimEnd(prompt);
        }
      }
      if (gl) {
        var gb = blockOf('wd-gloss' + (r.cue ? ' wd-cue' : ''), GLOSS, r.cue ? 'data-wd-cue' : 'data-wd-gloss');
        gb.appendChild(gl);
        lead.insertAdjacentElement('afterend', gb);
        trimEnd(prompt);
      }
      // the whole sentence's question: the translation the renderer draws as a paragraph of the exercise, with no
      // language of its own
      var tt = q('.ex-translate-text', ex);
      if (tt) {
        var TL = langOf(GLOSS);
        tt.lang = TL.code; tt.dir = TL.dir || 'ltr';
        tt.classList.add('wd-gloss');
        tt.setAttribute('data-wd-gloss', '');
      }
      // a cloze's sentence: the renderer's own line, which already says its language and direction
      var fill = q('.ex-fill', ex);
      if (fill && sv) { fill.classList.add('wd-sentence'); fill.setAttribute('data-wd-sentence', ''); }
    }
    // the question left with a space at its end where its sentence or translation was taken out
    function trimEnd(prompt) {
      for (var n = prompt.lastChild; n; n = n.previousSibling) {
        if (n.nodeType === 3) { n.nodeValue = n.nodeValue.replace(/\s+$/, ''); if (n.nodeValue) return; }
        else if (!(n.classList && n.classList.contains('fn'))) return;
      }
    }
    /* THE CARD'S WORD MARKED IN ITS SENTENCE, drawn here where the renderer did not draw the sentence (build the
       sentence and the whole sentence, after the answer; the recall card).  ONE FUNCTION FOR THE MARKING: `marks` is
       a list of spans, so a word written in several pieces is marked in each. */
    function markedSentence(sv) {
      var b = blockOf('wd-sentence wd-sentence-after', sv.lang, 'data-wd-sentence'), end = 0;
      (sv.marks || []).slice().sort(function (a, c) { return a[0] - c[0]; }).forEach(function (m) {
        b.appendChild(document.createTextNode(sv.text.slice(end, m[0])));
        var w = document.createElement('span');
        w.className = 'wd-asked seg-colour fac fac-crimson';
        w.textContent = sv.text.slice(m[0], m[0] + m[1]);
        b.appendChild(w);
        end = m[0] + m[1];
      });
      b.appendChild(document.createTextNode(sv.text.slice(end)));
      return b;
    }
    // the sentence as plain text, the card's word a gap ("___") where the exercise asks for it: the pieces of a
    // compound that stand together (دوستت دارم) one gap, as the cloze draws them; a piece apart a gap of its own
    function gapped(sv) {
      var out = '', end = 0;
      (sv.marks || []).slice().sort(function (a, c) { return a[0] - c[0]; }).forEach(function (m) {
        var between = sv.text.slice(end, m[0]);
        out += (end && !between.trim() && /___$/.test(out)) ? '' : between + '___';
        end = m[0] + m[1];
      });
      return out + sv.text.slice(end);
    }
    /* EVERY WORD OF THE SENTENCE A CONTROL (workstream 5): the text of a sentence block cut into its words as the
       language cuts them (Intl.Segmenter: a Japanese sentence into its words, a Persian word kept whole across its
       zero-width non-joiner), each a span a tap opens.  What the exercise asks is left out: the gap, the word in
       colour, a harder word's own button. */
    var SEG = {};
    function segments(text, lang) {
      if (window.Intl && Intl.Segmenter) {
        var s = SEG[lang] || (SEG[lang] = new Intl.Segmenter(lang, {granularity: 'word'}));
        return Array.prototype.map.call(Array.from(s.segment(text)), function (x) { return {t: x.segment, w: !!x.isWordLike}; });
      }
      return text.split(/([\p{L}\p{M}\p{N}‌‍'’-]+)/u).filter(Boolean).map(function (t) {
        return {t: t, w: /[\p{L}\p{N}]/u.test(t)};
      });
    }
    function wordsInto(box, lang) {
      var w = document.createTreeWalker(box, NodeFilter.SHOW_TEXT), list = [], n;
      while ((n = w.nextNode())) {
        if (!n.nodeValue.trim() || n.parentElement.closest('.wd-help, .ex-blank, .ex-typed, .seg-colour, .wd-asked, .wd-w, .fn, button, input, .ex-said, .wd-help-says')) continue;
        list.push(n);
      }
      list.forEach(function (t) {
        var frag = document.createDocumentFragment();
        segments(t.nodeValue, lang).forEach(function (p) {
          if (!p.w) { frag.appendChild(document.createTextNode(p.t)); return; }
          var s = document.createElement('span');
          s.className = 'wd-w';
          s.textContent = p.t;
          s.setAttribute('role', 'button');
          s.setAttribute('tabindex', '0');
          s.setAttribute('aria-expanded', 'false');
          frag.appendChild(s);
        });
        t.parentNode.replaceChild(frag, t);
      });
    }
    function openWords() {
      var sv = cur && cur.r.sentence_view;
      if (!sv) return;
      qa('[data-wd-sentence]', stage).forEach(function (b) { wordsInto(b, sv.lang); });
      // THE WORD ASKED, CLOSED UNTIL THE ANSWER, is a control all the same: a tap on it says why it does not open.
      // Left plain, a finger's tap on it was moved by the browser to the nearest word that is a control (Chrome's
      // touch adjustment) and opened a neighbour
      if (!cur.answered) qa('[data-wd-sentence] .seg-colour', stage).forEach(function (x) {
        x.setAttribute('data-wd-asked', '');
        x.setAttribute('role', 'button');
        x.setAttribute('tabindex', '0');
        x.setAttribute('aria-expanded', 'false');
      });
    }
    /* After the answer everything opens: the word in colour, and a cloze's filled gap (the card's word). */
    function openAsked() {
      qa('[data-wd-sentence] .seg-colour, [data-wd-sentence] .wd-asked, [data-wd-sentence] .ex-blank, [data-wd-sentence] .ex-typed', stage)
        .forEach(function (x) {
          x.classList.add('wd-w-open');
          x.setAttribute('data-wd-asked-open', '');
          x.setAttribute('data-wd-asked', '');
          x.setAttribute('role', 'button');
          x.setAttribute('tabindex', '0');
        });
    }
    /* THE WORDS OF A PICTURE CARD OPEN AFTER THE ANSWER (a0.8.4, the owner's words of 2026-12-12: "a pictogram-only
       word should allow the user once it has answered to see the word from the dictionary").  The four types that
       show the word with pictograms and no sentence (wordgen TYPES picture_word, picture_choice, picture_name,
       match_pictures) have no sentence_view, so openWords() left them plain: after the answer nothing on the card
       said what the word means.  Now every word on such a card is, once answered, a control as the asked word of a
       sentence is (wd-w-open, a button role, a focus ring, Enter and Space, Android's back closes its cloud), opened
       BY ITS KEY (a compound is its own entry, never its first piece): the pack's entry first, then what the help
       after the answer adds (lib/wordsafter.js more: the readers' dictionary entries, the sentences somebody
       translated that hold it, Load more).
         picture_choice   the word of the question ("Which picture is داخل?"); before the answer a tap on it says
                          that it opens after the answer
         picture_name     the four words of the options (r.after.words: their text and key), the right one and the
                          others; plain until the answer, they are its options
         picture_word     the word as the answer shows it: the typed field, the verdict's answer, the flip card's back
         match_pictures   each word of the match (r.match.rows, in the order of its items), once the whole match is
                          answered
       Nothing is drawn by itself: the card keeps its look, and a tap opens the cloud. */
    function isPicture(r) { return !!r && (r.form === 7 || r.form === 8 || (r.form === 10 && !!(r.match && r.match.pictures))); }
    function picControl(x, key, text, open) {
      x.setAttribute('data-wd-asked', '');
      x.setAttribute('data-wd-pic', '');
      x.setAttribute('data-wd-pic-key', key || '');
      x.setAttribute('data-wd-pic-text', text || x.textContent || '');
      x.setAttribute('role', 'button');
      x.setAttribute('tabindex', '0');
      x.setAttribute('aria-expanded', 'false');
      if (open) {
        x.classList.add('wd-w-open');
        x.setAttribute('data-wd-asked-open', '');
      }
    }
    function picNorm(t) { return String(t || '').normalize('NFC').replace(/\s+/g, ' ').trim(); }
    function pictureClosed() {
      var r = cur && cur.r, w = r && r.word || {};
      if (!isPicture(r) || cur.answered || r.form !== 8) return;
      var x = q('.ex-prompt .seg-colour', cur.ex);
      if (x) picControl(x, w.key, w.head || x.textContent, false);
    }
    function pictureOpen() {
      var r = cur && cur.r, w = r && r.word || {};
      if (!isPicture(r) || !cur.ex || cur.picOpen) return;
      cur.picOpen = true;
      var ex = cur.ex, list = [];
      if (r.form === 8) {
        var pw = q('.ex-prompt .seg-colour', ex);
        if (pw) list.push([pw, w.key, w.head]);
        var words = (r.after || {}).words || [];
        qa('.ex-option', ex).forEach(function (o) {
          // a word the renderer set in a run of its own (a script of its own, right to left), or the option's plain
          // text (Spanish, Italian...), put in a span of its own here: the word is the control, not the box
          var t = q('.ex-target-block', o) || q('.wd-pic-word', o);
          if (!t && !q('img', o) && picNorm(o.textContent)) {
            t = document.createElement('span');
            t.className = 'wd-pic-word';
            t.lang = CODE;
            while (o.firstChild) t.appendChild(o.firstChild);
            o.appendChild(t);
          }
          if (!t) return;
          var said = picNorm(t.textContent), hit = words.filter(function (x) { return picNorm(x.text) === said; })[0];
          if (hit) list.push([t, hit.key, hit.text]);
        });
      } else if (r.form === 7) {
        qa('.ex-typed', ex).forEach(function (x) { list.push([x, w.key, w.head]); });
        qa('.ex-card-back .ex-card-field', ex).forEach(function (x) { list.push([x, w.key, w.head]); });
        var a = q('[data-wd-answer]', result);
        if (a) list.push([a, w.key, w.head]);
      } else {
        var rows = r.match.rows || [];
        qa('.ex-item[data-item]', ex).forEach(function (it) {
          var row = rows[parseInt(String(it.getAttribute('data-item')).replace(/\D/g, ''), 10)];
          if (row) list.push([it.firstElementChild || it, row.key, row.head]);
        });
      }
      list.forEach(function (x) { picControl(x[0], x[1], x[2], true); });
      // THE OPTIONS AND THE MATCH'S ITEMS HOLD THE WORDS: the body was made inert with the answer (lockBody), which a
      // tap on them would not pass.  It is opened again, every press in it but on a word stopped before the renderer
      // hears it (the answer stays as it was), and its buttons are no buttons any more: the word in each is the control
      var body = q('.ex-body', ex);
      if (body && list.some(function (x) { return body.contains(x[0]); })) {
        body.inert = false;
        qa('.ex-option, .ex-item', body).forEach(function (b) {
          b.setAttribute('role', 'group');
          b.setAttribute('tabindex', '-1');
          b.removeAttribute('aria-pressed');
          b.draggable = false;
        });
        qa('input, textarea', body).forEach(function (i) { i.readOnly = true; i.tabIndex = -1; });
        ['click', 'keydown', 'dragstart'].forEach(function (t) {
          body.addEventListener(t, function (e) {
            if (e.target.closest && e.target.closest('[data-wd-pic]')) return;
            e.preventDefault();
            e.stopPropagation();
          }, true);
        });
        ['pointerdown', 'mousedown'].forEach(function (t) {
          body.addEventListener(t, function (e) {
            if (!(e.target.closest && e.target.closest('[data-wd-pic]'))) e.stopPropagation();
          }, true);
        });
      }
    }
    var cloud = null, cloudBack = null;
    function closeCloud() {
      // the back the cloud holds (below) goes with it, whichever way it closed
      if (cloudBack && window.ParsehPage && ParsehPage.popBack) ParsehPage.popBack(cloudBack);
      cloudBack = null;
      if (!cloud) return;
      qa('[data-wd-asked][aria-expanded="true"], .wd-w[aria-expanded="true"], [data-wd-compound][aria-expanded="true"]').forEach(function (x) { x.setAttribute('aria-expanded', 'false'); });
      qa('.wd-cpd-on').forEach(function (x) { x.classList.remove('wd-cpd-on'); });
      cloud.remove();
      cloud = null;
    }
    // a piece of a compound stands for the compound: its pieces, as the sentence writes them -- after the answer
    // always, and before it unless the card's options could name it (markCompounds).  A harder word's own button
    // (.wd-help) that is a compound opens its line before the answer, and the compound after it
    function compoundOf(x) {
      if (!x.hasAttribute('data-wd-compound') || !cur || !x._wdGroup) return null;
      if (cur.answered) return x._wdGroup;
      return x.classList.contains('wd-w') && x._wdBefore ? x._wdGroup : null;
    }
    function wordText(x) {
      if (x.hasAttribute('data-wd-pic-text')) return x.getAttribute('data-wd-pic-text');
      // the piece tapped, as the pack writes it (می کنم, either control): its own entry is the word alone
      if (compoundOf(x) && x._wdPiece) return x._wdPiece;
      if (compoundOf(x)) return compoundOf(x).map(function (p) { return p.textContent; }).join(' ');
      if (x.classList.contains('wd-w')) return x.textContent;
      // the gap after the answer, or the word in colour: the card's word as the sentence writes it -- every piece of
      // a compound, whichever was tapped (دوستت دارم, "rufe an")
      var sv = cur.r.sentence_view, ms = (sv && sv.marks || []).slice().sort(function (a, c) { return a[0] - c[0]; });
      return ms.length ? ms.map(function (m) { return sv.text.slice(m[0], m[0] + m[1]); }).join(' ') : x.textContent;
    }
    function openCloud(x) {
      var mine = cur, text = wordText(x).trim();
      if (!text) return;
      // open only while a cloud is: a compound help's pieces stay "expanded" from the help's own line (a0.8.4)
      var was = !!cloud && x.getAttribute('aria-expanded') === 'true';
      closeCloud();
      if (was) return;
      x.setAttribute('aria-expanded', 'true');
      var group = compoundOf(x);
      if (group) group.forEach(function (p) { p.setAttribute('aria-expanded', 'true'); p.classList.add('wd-cpd-on'); });
      // ANDROID'S BACK CLOSES THE CLOUD, as it closes a sheet (lib/appbridge.js's registry): without it the back left
      // the study page with the cloud open, and the exercise with it (seen in the Android app, a0.8.1 lane G)
      if (window.ParsehPage && ParsehPage.pushBack) {
        cloudBack = ParsehPage.pushBack(function () { cloudBack = null; closeCloud(); return true; });
      }
      if (x.hasAttribute('data-wd-asked') && !x.hasAttribute('data-wd-asked-open')) {
        cloud = el('<div class="wd-cloud" role="dialog" aria-label="The dictionary" data-wd-cloud></div>');
        document.body.appendChild(cloud);
        drawCloud(cloud, {state: 'closed'}, null, x);
        return;
      }
      var sv = mine.r.sentence_view;
      cloud = el('<div class="wd-cloud" role="dialog" aria-label="The dictionary" data-wd-cloud><p class="wd-dim">Looking it up…</p></div>');
      document.body.appendChild(cloud);
      placeCloud(x);
      var me = cloud;
      // a piece of the card's word, opened after the answer, is the card's word: its own entry (the compound's, دوست
      // داشتن "to love", never دوست "friend" alone), asked by its key
      var asked = x.hasAttribute('data-wd-pic-key') ? x.getAttribute('data-wd-pic-key') :
        group ? '' : x.hasAttribute('data-wd-asked') ? ((mine.r.word || {}).key || '') : '';
      var ask = {text: text, key: asked, closed: mine.answered ? '' : ((mine.r.word || {}).key || '')};
      // A SENTENCE OF HIS (a0.8.5, point 6): its ref, so the cloud says the meaning he gave the word there
      var inItem = x.closest && x.closest('[data-wd-earlier-item]');
      var tref = inItem ? inItem.getAttribute('data-ref') || '' : mine.r.sentence || '';
      if (/^mine:/.test(tref)) ask.mine = tref;
      // once answered, the card's word and meaning: the tapped word's dictionary block marks the card's line
      if (mine.answered) ask.card = {key: (mine.r.word || {}).key || String(mine.r.unit || '').split('|')[0], trans: cardTrans(mine.r)};
      // A WORD OF THE SENTENCE OPENS THE COMPOUND IT STANDS IN (a0.8.5): the one the pack marked, by its key; any
      // other word with its sentence and its place there, for the dictionary's entries of several words around it
      // (and `read`: the pack looked at this sentence, so a compound of the pack it has no row for was refused)
      if (group) ask.compound = x.getAttribute('data-wd-compound');
      if ((group || x.classList.contains('wd-w')) && sv && sv.text) {
        // the sentence goes with the compound too: the word alone under it lists nothing that is not there
        ask.sentence = sv.text;
        var at = x.classList.contains('wd-w') ? offsetOf(x, sv) : -1;
        if (at >= 0 && !group) { ask.at = at; ask.read = !!mine.r.compounds_read; }
      }
      postJ('/words/api/look', pairBody(ask))
        .then(function (d) {
                if (cloud === me && !afterCloud(me, d, sv, x)) { drawCloud(me, d, sv, x); bothInto(me, d, ask, x); }
                if (cloud === me && d.state !== 'closed') readInto(me, x, sv);
                if (cloud === me) askChose(me, x, sv, mine, ask);
              },
              function (e) { if (cloud === me) { me.innerHTML = '<p class="wd-warn"></p>'; q('p', me).textContent = e.message; } });
    }
    /* BOTH LOOKUPS AT HAND (a0.8.7, lib/lookupboth.js), before the answer as after it, for a word the pack has as for
       one it has not: under what the tap shows, the other lookup's answer or "What the other lookup finds", which asks
       this same tap again.  The word the exercise asks stays closed in both. */
    function bothInto(me, d, ask, x) {
      if (!d.both || !window.ParsehLookupBoth) return;
      var box = el('<div data-wd-cloud-both></div>');
      me.insertBefore(box, q('[data-wd-cloud-add]', me) || q(':scope > [data-wd-cloud-dict]', me));
      ParsehLookupBoth.add(box, d.both, {
        after: function () { if (cloud === me) placeCloud(x); },
        ask: function (o) { return postJ('/words/api/look', pairBody(Object.assign({}, ask, o))).then(function (k) { return k.both; }); }});
      if (!box.firstChild) box.remove(); else placeCloud(x);
    }
    /* WHAT PARSEH CHOSE IN THIS SENTENCE (a0.8.7, J1): asked once the cloud is drawn, put first in it, as the readers'
       cloud puts it -- the unit (a compound verb whole), its meaning with its endings named, what chose it, the
       definition and explanation.  A device's is read by a computer paired with it (lib/glosspage.py ask).  Before the
       answer the exercise's hidden word is sent along, and the server says nothing of a unit that touches it; after,
       the card's word and meaning, and it says nothing where the card already teaches that meaning. */
    window.addEventListener('load', function () {         // on a device: known before the first tap (ParsehChoice.wait)
      if (window.ParsehChoice && ParsehChoice.can) ParsehChoice.can('/words/api/chose', pairBody({}));
    });
    // HOW THE TAPPED WORD IS READ IN THIS SENTENCE (a0.8.11, lib/readhere.py): the form as written with its sound, above
    // what the dictionary says of its headword; one that is only the most likely says so (lib/glosspage.js)
    function readInto(me, x, sv) {
      if (!x.classList.contains('wd-w') || !sv || !sv.text || !window.ParsehChoice || !ParsehChoice.readHereEl) return;
      var at = offsetOf(x, sv);
      if (at < 0) return;
      var n = Array.from(sv.text.slice(0, at)).length;              // (the server counts characters)
      postJ('/words/api/read-here', pairBody({text: x.textContent, sentence: sv.text, at: n})).then(function (d) {
        if (cloud !== me || !d || !d.read) return;
        // said once: the one entry of the cloud is the word as tapped, and says that sound
        var es = qa('.wd-cloud-entry', me), ew = es.length === 1 && q('.wd-cloud-word', es[0]), eh = es.length === 1 && q('.wd-cloud-sound', es[0]);
        if (!d.read.likely && ew && eh && ew.textContent === x.textContent && eh.textContent.trim() === d.read.sound) return;
        var p = el('<p class="wd-cloud-read" data-wd-cloud-read><bdi></bdi> </p>'), b = q('bdi', p);
        b.textContent = x.textContent; b.lang = sv.lang || CODE; b.dir = sv.dir || 'ltr';
        p.appendChild(ParsehChoice.readHereEl(d.read));
        me.insertBefore(p, me.firstChild);
        placeCloud(x);
      }, function () {});
    }
    function askChose(me, x, sv, mine, ask) {
      if (!window.ParsehChoice || !x.classList.contains('wd-w') || !sv || !sv.text) return;
      var at = offsetOf(x, sv);
      if (at < 0) return;
      var hidden = mine.answered ? [] : (sv.marks || []).map(function (m) { return [m[0], m[0] + m[1]]; });
      // the sentence's translation, where a person wrote one, goes along for its names only (هرمیون a name)
      var tr = mine.r.translation && mine.r.translation.text;
      // on a device the computer is asked: said at once, in the place its answer takes (lib/glosspage.js)
      var head = 'What Parseh chose in this sentence';
      var slot = ParsehChoice.wait && ParsehChoice.wait(me, '/words/api/chose', pairBody({}), {head: head,
        headClass: 'wd-dim wd-chose-head', cls: 'wd-chose', room: 150, lay: function () { if (cloud === me) placeCloud(x); }});
      postJ('/words/api/chose', pairBody({text: x.textContent, sentence: sv.text, at: at, hidden: hidden,
                                          closed: ask.closed || '', card: ask.card || null, translation: tr || ''}))
        .then(function (d) {
          if (cloud !== me) return;
          if (!d || !d.chose) { if (slot) slot.done(null, d && d.why); return; }
          var b = ParsehChoice.block([d.chose], {head: head, headClass: 'wd-dim wd-chose-head',
                                                 lang: sv.lang || CODE, dir: sv.dir || langOf(CODE).dir, cls: 'wd-chose'});
          if (!b) return;
          b.setAttribute('data-wd-chose', '');
          if (slot) { slot.done(b); return; }
          var said = q('[data-wd-cloud-read]', me);                  // (how the word is read here stays first)
          me.insertBefore(b, said ? said.nextSibling : me.firstChild);
          placeCloud(x);
        }, function () { if (slot) slot.done(null, 'Your computer could not be asked.'); });
    }
    // WHERE A WORD CONTROL STANDS IN THE SENTENCE (sv.text, in characters): the nth time its text is written there,
    // n counted in its own line before it -- the line is drawn from the same sentence, its gap aside.  -1 unknown
    function offsetOf(x, sv) {
      var blk = x.closest('[data-wd-sentence]'), word = x.textContent;
      if (!blk || !word) return -1;
      var r = document.createRange();
      r.setStart(blk, 0);
      r.setEndBefore(x);
      var before = r.toString(), nth = 0, from = 0, k;
      while ((k = before.indexOf(word, from)) >= 0) { nth++; from = k + word.length; }
      var at = -1;
      from = 0;
      for (var i = 0; i <= nth; i++) {
        at = sv.text.indexOf(word, from);
        if (at < 0) return -1;
        from = at + word.length;
      }
      return at;
    }
    // the controls of a sentence's line that a dictionary's compound covers (its `pieces`, [[at, len]] in sv.text)
    function controlsOver(x, sv, pieces) {
      var blk = x.closest('[data-wd-sentence]');
      if (!blk || !pieces || !pieces.length) return [];
      return qa('.wd-w', blk).filter(function (w) {
        var at = offsetOf(w, sv);
        return at >= 0 && pieces.some(function (p) { return at >= p[0] && at + w.textContent.length <= p[0] + p[1]; });
      });
    }
    function placeCloud(x) {
      var r = x.getBoundingClientRect(), vw = document.documentElement.clientWidth;
      var w = Math.min(340, vw - 24);
      cloud.style.width = w + 'px';
      cloud.style.left = Math.max(12, Math.min(vw - w - 12, r.left + r.width / 2 - w / 2)) + window.scrollX + 'px';
      cloud.style.top = r.bottom + 8 + window.scrollY + 'px';
    }
    function drawCloud(c, d, sv, x) {
      var G = langOf(GLOSS);
      // a picture card has no sentence: the headword in the language learned, all the same
      sv = sv || {lang: CODE, dir: langOf(CODE).dir || 'ltr'};
      c.textContent = '';
      if (d.state === 'closed') {
        c.appendChild(el('<p data-wd-cloud-closed>This is the word the exercise asks: it opens after the answer.</p>'));
        placeCloud(x);
        return;
      }
      // A WORD NO DICTIONARY HOLDS THAT A LIST OF SOUNDS SAYS (a0.8.5): the word, its sound, the one source mark,
      // the others it may be, and "no meaning" -- as the readers' cloud draws it
      if (!d.entries.length && !d.no_own && d.listed) {
        var lb = el('<div class="wd-cloud-entry" data-wd-cloud-listed><p class="wd-cloud-head"><bdi class="wd-cloud-word"></bdi>' +
          '<span class="wd-cloud-sound"></span></p><p class="wd-dim wd-cloud-nomean"></p></div>');
        var lw = q('.wd-cloud-word', lb);
        lw.textContent = d.word; lw.lang = sv.lang; lw.dir = sv.dir;
        var ls = q('.wd-cloud-sound', lb);
        ls.textContent = ' ' + d.listed.sound;
        ls.appendChild(soundMark(d.listed.from));
        if (d.listed.alts && d.listed.alts.length) ls.appendChild(document.createTextNode(' or ' + d.listed.alts.join(', ')));
        q('.wd-cloud-nomean', lb).textContent = 'no meaning: not in Parseh\u2019s dictionary';
        c.appendChild(lb);
        placeCloud(x);
        return;
      }
      if (!d.entries.length && !d.no_own) {
        var p = el('<p data-wd-cloud-none></p>');
        p.textContent = d.dictionary ? 'Neither the practice pack nor the dictionary knows this word.'
          : 'The practice pack does not know this word, and this ' + (APP ? 'device' : 'computer') + ' has no dictionary of ' +
            LANGNAME + ': get one in Settings → Reading help.';
        c.appendChild(p);
        if (d.dictionary) dictLinkInto(c, x, sv);
        return;
      }
      // A COMPOUND FOUND BY THE DICTIONARY AROUND THE WORD (a0.8.5): its pieces lit in the sentence, as a marked one's
      var lit = d.entries[0] && d.entries[0].pieces;
      if (lit && sv && sv.text) controlsOver(x, sv, lit).forEach(function (w) { w.classList.add('wd-cpd-on'); });
      function entry(e, into) {
        var box = el('<div class="wd-cloud-entry" data-wd-entry><p class="wd-cloud-head"><bdi class="wd-cloud-word"></bdi>' +
          '<span class="wd-cloud-sound"></span><span class="wd-cloud-pos"></span></p><ol class="wd-cloud-means"></ol></div>');
        var hw = q('.wd-cloud-word', box);
        hw.textContent = e.head;
        hw.lang = sv.lang; hw.dir = sv.dir;
        if (e.translit) q('.wd-cloud-sound', box).textContent = ' ' + e.translit;
        if (e.translit && e.translit_from) q('.wd-cloud-sound', box).appendChild(soundMark(e.translit_from));
        if (e.pos) q('.wd-cloud-pos', box).textContent = ' · ' + e.pos;
        var ol = q('ol', box), L = langOf(e['in'] || GLOSS);
        ol.lang = L.code; ol.dir = L.dir || 'ltr';
        // THE MEANING THE WORD HAS HERE (a0.8.5, the function-words brief D): the one the pack filed this sentence
        // under, first and marked, the others under a quiet heading; with no such filing, the commonest first and
        // no claim.  What the analyzer read the word as here, where the pack kept it, in the dictionary's own words
        var rest = e.meanings;
        if (e.here) {
          var hli = el('<li class="wd-cloud-here" data-wd-cloud-here><span class="wd-cloud-tag">Here</span> <span></span></li>');
          q('span:last-child', hli).textContent = e.here;
          ol.appendChild(hli);
          rest = e.meanings.filter(function (m) { return m !== e.here; });
        } else rest.forEach(function (m) { var li = document.createElement('li'); li.textContent = m; ol.appendChild(li); });
        if (!e.meanings.length) { var li = document.createElement('li'); li.textContent = '(no meaning given)'; ol.appendChild(li); }
        if (e.role) {
          var rp = el('<p class="wd-cloud-role wd-dim" data-wd-cloud-role></p>');
          rp.textContent = 'Here: ' + e.role + '.';
          q('.wd-cloud-head', box).insertAdjacentElement('afterend', rp);
        }
        if (e.one_form) {
          var op = el('<p class="wd-cloud-one wd-dim" data-wd-cloud-one>Here <bdi></bdi> is one word, written in two pieces: a form of <bdi></bdi>.</p>');
          var bs = qa('bdi', op);
          bs[0].textContent = e.one_form; bs[1].textContent = e.head;
          bs.forEach(function (b) { b.lang = sv.lang; b.dir = sv.dir; });
          q('.wd-cloud-head', box).insertAdjacentElement('afterend', op);
        }
        if (e.here && rest.length) {
          var els = el('<div class="wd-cloud-elsewhere" data-wd-cloud-elsewhere><p class="wd-cloud-label">Elsewhere it also means</p><ol class="wd-cloud-means"></ol></div>');
          var ol2 = q('ol', els);
          ol2.lang = L.code; ol2.dir = L.dir || 'ltr';
          rest.forEach(function (m) { var li = document.createElement('li'); li.textContent = m; ol2.appendChild(li); });
          box.appendChild(els);
        }
        into.appendChild(box);
        return box;
      }
      // SAID ONCE (a0.8.5's look-and-use review): where the dictionary's entry under it says every meaning of the
      // pack's short entry (`entries_said`), the dictionary's block is drawn alone, the taught lines marked there
      var said1 = d.entries_said && d.entries_html ?
        d.entries.filter(function (e) { return e.from === 'pack' && e.key; })[0] : null;
      // (an entry that says what the word is HERE says what the dictionary's block does not: drawn all the same)
      if (said1 && (said1.here || said1.role || said1.one_form)) said1 = null;
      // A WORD WITH NO TRANSLATION OF ITS OWN (را, a0.8.5 D): said first, with what the pack keeps it is
      if (d.no_own) {
        var np = el('<p class="wd-cloud-noown" data-wd-cloud-noown><bdi></bdi> has no translation of its own: it is <span></span>, which the translation says by the order of its words, or not at all.</p>');
        q('bdi', np).textContent = d.no_own.word;
        q('bdi', np).lang = sv.lang; q('bdi', np).dir = sv.dir;
        q('span', np).textContent = d.no_own.pos;
        c.appendChild(np);
      }
      d.entries.forEach(function (e) {
        if (e === said1) return;
        var eb = entry(e, c);
        // the compound the dictionary found around the word: its own "Open in the Dictionary", its headword and where its
        // words stand in the sentence
        if (e === d.entries[0] && lit && lit.length && window.ParsehDictLink && sv && sv.text && e.head) {
          var cp = el('<p class="wd-cloud-dict" data-wd-cloud-dict="compound"></p>');
          cp.appendChild(ParsehDictLink.el({code: CODE, word: e.head, sentence: sv.text,
                                            pieces: lit.slice().sort(function (a, b) { return a[0] - b[0]; })
                                              .map(function (m) { return cpSpan(sv.text, m); })}));
          eb.appendChild(cp);
        }
      });
      if (!d.entries.length) { placeCloud(x); return; }
      // THEN THE WORD ALONE (a0.8.5, the compound-gloss brief D2), smaller, under its own label: how the compound is
      // built, beside what it means
      var alone = d.alone || [], also = d.also || [];
      if (alone.length) {
        var part = el('<div class="wd-cloud-alone" data-wd-cloud-alone><p class="wd-cloud-label">The word alone</p></div>');
        alone.forEach(function (e) { entry(e, part); });
        c.appendChild(part);
      }
      // A COMPOUND THE PACK REFUSED HERE (its translation did not carry it): under the word alone, with its other piece
      also.forEach(function (a) {
        var part = el('<div class="wd-cloud-alone" data-wd-cloud-also><p class="wd-cloud-label">Also, with <bdi></bdi>:</p></div>');
        var bd = q('bdi', part);
        bd.textContent = a['with'];
        bd.lang = sv.lang; bd.dir = sv.dir;
        entry(a.entry, part);
        c.appendChild(part);
      });
      // THEN THE DICTIONARY'S ENTRIES WHOLE (a0.8.5, the meanings brief H): after the answer only (the door sends them
      // only then), the pack's word's every entry, the card's line marked where it is the card's word
      if (d.entries_html) c.appendChild(el(d.entries_html));
      var from = d.entries.concat(alone, also.map(function (a) { return a.entry; })).map(function (e) { return e.from; });
      var said = el('<p class="wd-dim wd-cloud-from"></p>');
      said.textContent = (from.indexOf('pack') >= 0 && from.indexOf('dictionary') >= 0 ? 'From the practice pack and the dictionary' :
        from.indexOf('pack') >= 0 ? 'From the practice pack' : 'From the dictionary') + ' on this ' + (APP ? 'device' : 'computer') + '.';
      c.appendChild(said);
      // the door's own "+ Add a word", opened on this word: one control, not a new one -- the compound, where the
      // cloud opens with one (its headword: تماس گرفتن, never the conjugated تماس گرفتم)
      var add = el('<button type="button" class="btn small" data-wd-cloud-add>Add to my words…</button>');
      add.addEventListener('click', function () { var t = d.entries[0].head; closeCloud(); addWord(null, t); });
      c.appendChild(add);
      if (!dictLinkInto(c, x, sv)) cardWordLink(c, x, sv, d);
      placeCloud(x);
    }
    // OPEN IN THE DICTIONARY (a0.8.7, lib/parseh.js dictLink): a word of the exercise's sentence, as the sentence writes
    // it, with the sentence and its place there; never the word the exercise asks before the answer (its cloud is
    // closed and draws none of this)
    function dictLinkInto(c, x, sv) {
      var DL = window.ParsehDictLink;
      if (!DL || !x || !x.classList || !x.classList.contains('wd-w') || !sv || !sv.text) return;
      var w = x.textContent.trim();
      if (!w) return;
      var p = el('<p class="wd-cloud-dict" data-wd-cloud-dict></p>');
      p.appendChild(DL.el({code: CODE, word: w, sentence: sv.text, at: offsetOf(x, sv)}));
      c.appendChild(p);
      return true;
    }
    // a span of the page's (UTF-16 code units: wordgen.sentence_view) as the door counts it (code points)
    function cpSpan(t, m) { return [Array.from(t.slice(0, m[0])).length, Array.from(t.slice(m[0], m[0] + m[1])).length]; }
    // THE CARD'S OWN WORD, opened after the answer on its gap or a piece in colour (دوستت … دارم): its entry's headword
    // (دوست داشتن, anrufen) with where every piece of it stands in the sentence -- the marks, as the server spans them
    function cardWordLink(c, x, sv, d) {
      var DL = window.ParsehDictLink, e = d.entries && d.entries[0];
      if (!DL || !e || !e.head || !sv || !sv.text || !cur || !cur.answered) return;
      if (!x.hasAttribute('data-wd-asked') && !x.hasAttribute('data-wd-compound')) return;
      var ms = (sv.marks || []).slice().sort(function (a, b) { return a[0] - b[0]; });
      if (!ms.length) return;
      var p = el('<p class="wd-cloud-dict" data-wd-cloud-dict="card"></p>');
      p.appendChild(DL.el({code: CODE, word: e.head, sentence: sv.text, pieces: ms.map(function (m) { return cpSpan(sv.text, m); })}));
      c.appendChild(p);
    }
    // the stage's words, and the verdict's answer of a picture card (outside the stage: #study-result)
    [stage, result].forEach(function (box) {
      box.addEventListener('click', function (e) {
        var x = e.target.closest && e.target.closest('.wd-w, [data-wd-asked], .wd-help[data-wd-compound]');
        if (!x || !box.contains(x)) return;
        if (x.classList.contains('wd-help') && !compoundOf(x)) return;     // before the answer: the help's own line
        e.preventDefault();
        e.stopPropagation();
        openCloud(x);
      }, true);
      box.addEventListener('keydown', function (e) {
        if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && (e.target.matches('.wd-w, [data-wd-asked]') ||
            e.target.matches('.wd-help[data-wd-compound]') && compoundOf(e.target))) {
          e.preventDefault(); e.stopPropagation(); openCloud(e.target);
        }
      }, true);
    });
    document.addEventListener('click', function (e) {
      if (cloud && !cloud.contains(e.target) && !(e.target.closest && e.target.closest('.wd-w, [data-wd-asked], [data-wd-compound]'))) closeCloud();
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && cloud) { closeCloud(); e.stopPropagation(); } }, true);

    /* THE COPY BUTTONS (workstream 5.3): each its own, saying what it copies.  "Copy the sentence" copies what is
       shown -- in a cloze, the sentence with its gap -- and the whole sentence once answered; where the sentence is
       not shown whole before the answer (build the sentence, the whole sentence) it comes with the answer.  "Copy
       the translation" comes with the translation.  Through the round trip's own copy (lib/roundtrip.js: the app's
       clipboard in the app, read back there; the browser's elsewhere).  Neither counts as an answer or a hint. */
    function copyRow() {
      var row = q('[data-wd-copyrow]', stage);
      if (row) return row;
      row = el('<div class="wd-copyrow" data-wd-copyrow></div>');
      var at = q('[data-wd-sentence]', stage);
      // under the sentence's line: after the block that holds it, outside the exercise's body (inert once answered)
      while (at && at.parentElement && at.parentElement !== cur.ex) at = at.parentElement;
      // and after what is said under it: its transliteration, a harder word's meaning, a machine's reading
      while (at && at.nextElementSibling && at.nextElementSibling.matches('.ex-said, .wd-help-says, [data-wd-machine]')) at = at.nextElementSibling;
      if (at) at.insertAdjacentElement('afterend', row);
      else if (cur.ex) cur.ex.appendChild(row);
      return row;
    }
    function copyButton(attr, label, text, what) {
      var row = copyRow();
      if (q('[' + attr + ']', row)) return;
      var b = el('<button type="button" class="btn small" ' + attr + '></button>');
      b.textContent = label;
      b.addEventListener('click', function () {
        var t = typeof text === 'function' ? text() : text;
        window.ParsehRoundTrip.copy(t).then(function (res) {
          say(res.ok ? 'Copied ' + what + '.' : 'The clipboard did not take it.', !res.ok);
        });
      });
      row.appendChild(b);
    }
    function sentenceShownWhole(r) { return r.form === 1 || r.form === 2 || r.form === 5; }
    function copyBefore() {
      var r = cur.r, sv = r.sentence_view;
      if (!sv || !window.ParsehRoundTrip || !sentenceShownWhole(r)) return;
      copyButton('data-wd-copy', 'Copy the sentence', function () {
        return cur.answered ? sv.text : (r.form === 5 ? sv.text : gapped(sv));
      }, 'the sentence');
    }
    /* ANOTHER SENTENCE (a0.8.5, the seven points, point 7; docs/words.md "Another sentence").  On a card whose
       sentence's translation is held back until the answer (the meaning chosen in a sentence, with or without its
       picture), "Another sentence" asks the store for the card made again on another sentence of the same unit
       (POST /words/api/another: the generator's own draw, never a sentence shown on this card), of the same kind
       where that sentence allows it, else the kind the generator gives, said over the sentences.  The sentences
       drawn before stay readable above the card, in the language learned only (their words tappable, the
       transliteration line as the switch says), none with its translation; the answer is given once, on the sentence
       in front.  After it, every sentence drawn shows its translation, its source (ⓘ, with its own Bad sentence),
       its copy buttons and a machine's reading where the card offers one, the word asked marked.  The schedule gets
       one answer, the earlier sentences as `also`.  On a computer they are stacked; on a phone and in the app one
       at a time with a count and a stepper, and after the answer a list that scrolls inside its box. */
    function heldBack(r) {
      return !!(r && r.sentence && r.sentence_view && r.graded === 'auto' && r.form !== 9 && cur.ex &&
                !q('[data-wd-gloss], [data-wd-cue]', cur.ex));
    }
    function anotherOffer(earlier) {
      cur.earlier = earlier || [];
      if (cur.earlier.length) drawEarlier();
      if (!heldBack(cur.r)) return;
      var left = +cur.r.sentences_left || 0;
      var b = el('<button type="button" class="btn small wd-another" data-wd-another aria-keyshortcuts="A"></button>');
      b.textContent = left ? 'Another sentence · ' + left + ' more' : 'No other sentence';
      b.disabled = !left;
      b.title = left ? 'The same word in another sentence (key A); the translations come with the answer'
                     : 'This word has no other sentence to show';
      b.addEventListener('click', anotherSentence);
      copyRow().appendChild(b);
    }
    function anotherSentence() {
      if (!cur || cur.answered || busy || cur.drawing) return;
      var mine = cur, r = mine.r, b = q('[data-wd-another]', stage);
      if (!b || b.disabled) return;
      var lines = qa('.ex-card-transliteration', mine.ex).map(function (x) { return x.cloneNode(true); });
      var earlier = mine.earlier.concat([{r: r, lines: lines}]);
      var body = {unit: r.unit, shown: earlier.map(function (x) { return x.r.sentence; }), form: r.form, direction: r.direction};
      if (cram) body.cram = cram.topic; else body.filter = filter;
      mine.drawing = true;
      b.disabled = true;
      b.setAttribute('aria-busy', 'true');
      var keyed = document.activeElement === b || mine.keyed;
      postJ('/words/api/another', pairBody(body)).then(function (d) {
        if (cur !== mine) return;
        mine.drawing = false;
        b.removeAttribute('aria-busy');
        if (d.state !== 'ok') {
          r.sentences_left = 0;
          b.textContent = 'No other sentence';
          b.title = 'This word has no other sentence to show';
          say('This word has no other sentence.');
          return;
        }
        // the card's session goes on: its counts, its choice, its kind
        d.counts = r.counts; d.filter = r.filter; d.kind = r.kind; d.next_due = r.next_due;
        show(d, earlier);
        var nb = q('[data-wd-another]', stage);
        if (keyed && nb && !nb.disabled) nb.focus({preventScroll: true});
      }, function (e) {
        if (cur !== mine) return;
        mine.drawing = false;
        b.disabled = false;
        b.removeAttribute('aria-busy');
        say('Another sentence could not be drawn: ' + e.message, true);
      });
    }
    function earlierItem(it) {
      var r = it.r, sv = r.sentence_view;
      var d = el('<article class="wd-earlier-item" data-wd-earlier-item></article>');
      d.setAttribute('data-ref', r.sentence || '');
      var sb = markedSentence(sv);
      sb.removeAttribute('data-wd-sentence');
      sb.setAttribute('data-wd-earlier-sentence', '');
      wordsInto(sb, sv.lang);
      qa('.wd-asked', sb).forEach(function (x) {
        // the word asked, closed until the answer here as in the card
        x.setAttribute('data-wd-asked', '');
        x.setAttribute('role', 'button');
        x.setAttribute('tabindex', '0');
        x.setAttribute('aria-expanded', 'false');
      });
      d.appendChild(sb);
      (it.lines || []).forEach(function (x) { d.appendChild(x.cloneNode(true)); });
      return d;
    }
    function drawEarlier() {
      var list = cur.earlier, r = cur.r, last = list[list.length - 1].r;
      var box = el('<section class="wd-earlier" data-wd-earlier><h3 class="wd-earlier-h"></h3>' +
        '<p class="wd-dim wd-earlier-kind" data-wd-earlier-kind hidden></p>' +
        '<div class="wd-earlier-list" data-wd-earlier-list></div>' +
        '<div class="wd-earlier-step" data-wd-earlier-step hidden><button type="button" class="btn small" data-wd-earlier-prev ' +
        'aria-label="The sentence before">‹</button><span data-wd-earlier-at role="status"></span>' +
        '<button type="button" class="btn small" data-wd-earlier-next aria-label="The sentence after">›</button></div></section>');
      box.setAttribute('aria-label', 'The sentences drawn before this one');
      q('.wd-earlier-h', box).textContent = list.length === 1 ? 'The sentence drawn before this one' :
        'The ' + list.length + ' sentences drawn before this one';
      if (r.form !== last.form && r.label) {
        var k = q('[data-wd-earlier-kind]', box);
        k.hidden = false;
        k.textContent = 'This sentence is asked as “' + r.label + '”: it does not allow “' + (last.label || 'the kind before') + '”.';
      }
      var lb = q('[data-wd-earlier-list]', box);
      list.forEach(function (it) { lb.appendChild(earlierItem(it)); });
      stage.insertBefore(box, stage.firstChild);
      qa('[data-wd-earlier-item]', box).forEach(function (d, i) { if (list[i].r.line) keepLine(d, list[i].r.line); markUnread(d); });
      // ON A PHONE AND IN THE APP, ONE AT A TIME: the count and a stepper, the latest first
      cur.earlierAt = list.length - 1;
      var prev = q('[data-wd-earlier-prev]', box), nxt = q('[data-wd-earlier-next]', box);
      prev.addEventListener('click', function () { earlierStep(-1); });
      nxt.addEventListener('click', function () { earlierStep(1); });
      earlierStep(0);
    }
    function earlierStep(by) {
      var box = q('[data-wd-earlier]', stage);
      if (!box) return;
      var items = qa('[data-wd-earlier-item]', box), n = items.length, step = q('[data-wd-earlier-step]', box);
      var one = PHONE && !box.classList.contains('wd-earlier-after') && n > 1;
      cur.earlierAt = Math.max(0, Math.min(n - 1, cur.earlierAt + by));
      step.hidden = !one;
      items.forEach(function (d, i) { d.hidden = one && i !== cur.earlierAt; });
      q('[data-wd-earlier-at]', box).textContent = (cur.earlierAt + 1) + ' of ' + n;
      q('[data-wd-earlier-prev]', box).disabled = cur.earlierAt === 0;
      q('[data-wd-earlier-next]', box).disabled = cur.earlierAt === n - 1;
    }
    /* after the answer: every earlier sentence with what the card's own shows */
    function earlierAfter() {
      var box = q('[data-wd-earlier]', stage);
      if (!box || box.classList.contains('wd-earlier-after')) return;
      box.classList.add('wd-earlier-after');
      q('.wd-earlier-h', box).textContent = cur.earlier.length === 1 ? 'The other sentence drawn for this word' :
        'The ' + cur.earlier.length + ' other sentences drawn for this word';
      qa('[data-wd-earlier-item]', box).forEach(function (d, i) {
        var it = cur.earlier[i], r = it.r, sv = r.sentence_view;
        qa('.wd-asked', d).forEach(function (x) {
          x.classList.add('wd-w-open');
          x.setAttribute('data-wd-asked-open', '');
        });
        if (r.after && r.after.line) keepLine(d, r.after.line);
        if (r.translation && r.translation.html) {
          var t = el(r.translation.html);
          t.hidden = false;
          t.setAttribute('data-wd-earlier-translation', '');
          d.appendChild(t);
        }
        var row = el('<div class="wd-copyrow wd-earlier-acts"></div>');
        var info = el('<button type="button" class="btn small" data-wd-earlier-origin aria-haspopup="dialog">ⓘ Where it came from</button>');
        info.addEventListener('click', function () { earlierOrigin(r, d, info); });
        row.appendChild(info);
        if (window.ParsehRoundTrip) {
          [['data-wd-earlier-copy', 'Copy the sentence', sv.text, 'the sentence'],
           ['data-wd-earlier-copy-tr', 'Copy the translation', r.translation && r.translation.text, 'the translation']]
            .forEach(function (c) {
              if (!c[2]) return;
              var b = el('<button type="button" class="btn small" ' + c[0] + '></button>');
              b.textContent = c[1];
              b.addEventListener('click', function () {
                window.ParsehRoundTrip.copy(c[2]).then(function (res) {
                  say(res.ok ? 'Copied ' + c[3] + '.' : 'The clipboard did not take it.', !res.ok);
                });
              });
              row.appendChild(b);
            });
        }
        var m = r.machine;
        if (m && m.text && (m.stored || window.ParsehMT)) {
          var mb = el('<button type="button" class="btn small" data-wd-earlier-machine>Show a machine’s reading</button>');
          mb.addEventListener('click', function () {
            mb.disabled = true;
            (m.stored ? Promise.resolve({text: m.stored, by: m.by || {}}) : MACH[r.sentence] ? Promise.resolve(MACH[r.sentence]) :
              ParsehMT.reading(CODE, GLOSS, m.text)).then(function (res) {
              MACH[r.sentence] = res;
              var line = el('<p class="wd-machine-line" data-wd-machine-line><span class="wd-machine-tag">A machine’s reading</span> ' +
                '<bdi dir="auto"></bdi><span class="wd-machine-by"></span><span class="wd-machine-warn"></span></p>');
              q('bdi', line).textContent = res.text;
              q('bdi', line).lang = GLOSS;
              q('.wd-machine-by', line).textContent = 'Made by ' + ((res.by && res.by.name) || 'a translator') + '.';
              q('.wd-machine-warn', line).textContent = (res.by && res.by.reliability) || MACHINE_UNKNOWN;
              mb.replaceWith(line);
            }, function (e) { mb.disabled = false; say('The machine’s reading could not be made: ' + e.message, true); });
          });
          row.appendChild(mb);
        }
        d.appendChild(row);
      });
      earlierStep(0);
    }
    function earlierOrigin(r, d, from) {
      if (mineAct(r)) { sheet('Where this sentence came from', originHtml(r.origin || {}, ''), [mineAct(r)]); return; }
      sheet('Where this sentence came from', originHtml(r.origin || {}, ''), [{label: 'Bad sentence', attr: 'data-bad', run: function (b) {
        b.disabled = true;
        postJ('/words/api/block', pairBody({ref: r.sentence, src: (q('[data-wd-earlier-sentence]', d) || d).textContent.slice(0, 400)}))
          .then(function () {
            closeSheet();
            d.classList.add('wd-earlier-bad');
            d.setAttribute('data-wd-earlier-bad', '');
            from.disabled = true;
            say('That sentence will not be used again, on any device.');
          }, function (e) { b.disabled = false; say(e.message, true); });
      }}]);
    }
    /* THE ANSWER LOCKED, THE SENTENCE STILL READ (workstream 5): the exercise's body is inert once answered -- but
       a cloze's sentence is in it, and after the answer its words open on a tap.  So every part of the body but the
       sentence's line is inert, and in that line the fields are read-only; a tap on the gap is taken by the page
       (the capture listener above) before the renderer's own, which would offer the bank again. */
    function lockBody(body) {
      var line = q('[data-wd-sentence]', body);
      if (!line) { body.inert = true; return; }
      Array.prototype.forEach.call(body.children, function (x) { if (!x.contains(line)) x.inert = true; });
      qa('input, textarea', line).forEach(function (i) { i.readOnly = true; i.tabIndex = -1; });
    }
    function afterAnswer() {
      var r = cur.r, sv = r.sentence_view;
      if (!cur.ex || cur.after) return;
      cur.after = true;
      dictAfter();
      qa('[data-wd-another]', stage).forEach(function (x) { x.remove(); });
      earlierAfter();
      if (sv && !sentenceShownWhole(r)) {
        var body = q('.ex-body', cur.ex);
        (body || cur.ex.lastChild).insertAdjacentElement('afterend', markedSentence(sv));
      }
      var aft = r.after || {};
      if (aft.translit) {
        // THE TRANSLITERATION LINE WHOLE, ONCE ANSWERED (the phase-2 review's B 20): the answered word's sound in
        // place of its gap (r.after: nothing of it is in the page before the answer); word by word where it has
        // the words (a0.8.5)
        qa('.ex-card-transliteration', cur.ex).forEach(function (line) {
          line.textContent = aft.translit;
          line.setAttribute('data-wd-translit-after', '');
        });
        if (aft.line) keepLine(cur.ex, aft.line);
        markUnread(cur.ex);
      } else if (aft.line) {
        keepLine(cur.ex, aft.line);
        markUnread(cur.ex);
      }
      if (aft.notes_html) {
        // THE FULL LINE UNDER THE EXERCISE, ONCE IT IS ANSWERED (a0.8.3, fixes.md 18 source-note): before it the line
        // held no Wiktionary entry's name (the missing word, often), no story's title and no links
        var notes = el(aft.notes_html);
        notes.setAttribute('data-wd-notes', 'after');
        var was = q('.footnotes', stage);
        if (was) was.replaceWith(notes); else stage.appendChild(notes);
      }
      if (aft.picture) {
        // THE PICTOGRAM OF "CHOOSE THE MEANING", WITH THE FEEDBACK (a0.8.3, fixes.md 4 picture-meaning): beside four
        // meanings it was either the answer or a wrong one, so it comes only now
        var pic = el('<p class="wd-after-pic" data-wd-after-picture><img class="wd-hint-pic" alt="a pictogram of the word" src="' +
          esc((document.body.dataset.studio || '/studio') + '/arasaac/' + aft.picture + '.png') + '"></p>');
        result.insertAdjacentElement('afterend', pic);
      }
      // ONCE ONLY (the owner, a0.8.4): where the cue already showed the translation (a cloze, build the sentence,
      // the whole sentence, recall: layoutBlocks' data-wd-gloss), the answer does not repeat it
      if (r.translation && r.translation.html && !q('[data-wd-gloss]', cur.ex)) {
        var t = el(r.translation.html);
        t.hidden = false;
        // where the renderer puts an exercise's explanations: last in the exercise, after any it has already
        cur.ex.appendChild(t);
      }
      othersOffer();
      pictureOpen();
      if (sv) {
        openWords();
        if (r.compounds && r.compounds.length) markCompounds(cur.ex, r.compounds);
        openAsked();
        if (window.ParsehRoundTrip) {
          copyButton('data-wd-copy', 'Copy the sentence', function () { return sv.text; }, 'the sentence');
          if (r.translation) copyButton('data-wd-copy-tr', 'Copy the translation', r.translation.text, 'the translation');
        }
        // AFTER THE ANSWER, WHAT THE READERS OFFER (a0.8.3, lib/wordsafter.js): the sentence read by a machine now
        if (window.ParsehWordsAfter) ParsehWordsAfter.answered(afterCtx());
      }
    }
    /* THE SEAM TO lib/wordsafter.js (a0.8.3, docs/words.md "After the answer"): what that module may know of this
       exercise, and the cloud's tap on a word the pack has no entry for, once the exercise is answered -- the
       readers' dictionary door in place of the tap's short entry.  Before the answer nothing goes there. */
    function afterCtx(extra) {
      var mine = cur, o = {code: CODE, gloss: GLOSS, app: APP, langName: LANGNAME, glossName: GLOSSNAME, stage: stage,
        ex: mine.ex, r: mine.r, current: function () { return cur === mine && mine.answered; }, say: say, el: el,
        langOf: langOf, addWord: addWord, closeCloud: closeCloud, copyRow: copyRow};
      Object.keys(extra || {}).forEach(function (k) { o[k] = extra[k]; });
      return o;
    }
    function afterCloud(c, d, sv, x) {
      if (window.ParsehWordsAfter && ParsehWordsAfter.more && cur && cur.answered && x.hasAttribute('data-wd-pic') &&
          d.state === 'ok' && (d.entries || []).some(function (e) { return e.from === 'pack'; })) {
        // the picture card's help is built under the pack's entry (a0.8.4): that entry is always drawn (a0.8.5's
        // third pass: "said once" never takes it away here)
        drawCloud(c, Object.assign({}, d, {entries_said: false}), sv, x);
        ParsehWordsAfter.more(c, afterCtx({word: wordText(x).trim(), sv: null,
          open: function () { return cloud === c; },
          place: function () { if (cloud === c) placeCloud(x); }}));
        return true;
      }
      if (!window.ParsehWordsAfter || !cur || !cur.answered || (d.state !== 'ok' && d.state !== 'none') ||
          (d.entries || []).some(function (e) { return e.from === 'pack'; })) return false;
      // a compound the dictionary found around the word (a0.8.5): drawn here, the compound first and the word alone
      // under it; the readers' door would show the word alone
      if ((d.alone || []).length || (d.also || []).length || (d.entries || []).some(function (e) { return e.pieces; })) return false;
      if (d.no_own || (d.entries || []).some(function (e) { return e.here || e.role || e.one_form; })) return false;
      return ParsehWordsAfter.cloud(c, d, afterCtx({word: wordText(x).trim(), sv: sv,
        open: function () { return cloud === c; },
        link: function (box) { dictLinkInto(box, x, sv); },
        place: function () { if (cloud === c) placeCloud(x); },
        plain: function () { if (cloud === c) drawCloud(c, d, sv, x); }}));
    }
    /* AFTER A TYPED GAP, THE OTHER WORDS THAT FIT (the owner's answers of 2026-12-11, workstream B): once "Type the
       missing word" is answered -- right, after the hint, wrong, one letter off, "I was right", another word meant --
       a control of its own opens the pack's other words of the same meaning (r.after.others, lib/wordgen.py
       gap_others), each with its meaning and, where the pack can tell, the form that agrees with the one asked.  Not a
       hint: nothing of it is in the page before the answer (it lives in r.after, as the meaning choice's picture),
       and it is closed until asked.  Opening it changes neither the mark nor the rating and posts no answer; the word
       the learner typed, if it is one of them, is marked as theirs (asked of the judge door: its folds are the
       marking's own). */
    function othersOffer() {
      var r = cur && cur.r, list = r && r.after && r.after.others;
      if (!list || !list.length || r.form !== 2 || cur.othersDrawn) return;
      cur.othersDrawn = true;
      var mine = cur;
      var box = el('<div class="wd-others" data-wd-others><button type="button" class="btn" data-wd-others-go ' +
                   'aria-expanded="false">Other words that fit</button></div>');
      var go = q('button', box), shown = null;
      go.addEventListener('click', function () {
        if (shown) {
          shown.hidden = !shown.hidden;
          go.setAttribute('aria-expanded', shown.hidden ? 'false' : 'true');
          return;
        }
        shown = el('<div class="wd-others-list" data-wd-others-list><p class="wd-dim" data-wd-others-said>The pack’s ' +
                   'other words of the same meaning. Not every one suits every sentence.</p><ul></ul></div>');
        var ul = q('ul', shown);
        list.forEach(function (o) {
          var li = el('<li data-wd-other="' + esc(o.key) + '"><bdi class="wd-other-word" dir="auto"></bdi>' +
                      (o.form ? ' <span class="wd-other-form">(<bdi dir="auto"></bdi>)</span>' : '') +
                      ' — <bdi class="wd-other-meaning" dir="auto"></bdi></li>');
          var bs = qa('bdi', li);
          bs[0].textContent = o.word; bs[0].lang = CODE;
          if (o.form) { bs[1].textContent = o.form; bs[1].lang = CODE; }
          bs[bs.length - 1].textContent = o.meaning; bs[bs.length - 1].lang = GLOSS;
          ul.appendChild(li);
          if (mine.typed && (o.keys || []).length) {
            postJ('/words/api/judge', {lang: r.judge_lang, accept: o.keys, near: [], typed: mine.typed}).then(function (d) {
              if (d.verdict !== 'right' || q('[data-wd-other-mine]', li)) return;
              var y = el('<span class="wd-other-mine" data-wd-other-mine> · yours</span>');
              li.appendChild(y);
            }, function () {});
          }
        });
        box.appendChild(shown);
        go.setAttribute('aria-expanded', 'true');
      });
      var after = q('[data-wd-self-rate]', stage.parentElement) || result;
      after.insertAdjacentElement('afterend', box);
    }
    var SELF_RATE = {
      gap: 'More than one word can often fill a gap, and the door knows one. If yours fits this sentence too, press “I was right”.',
      order: 'A sentence can often be built in more than one order, and the door knows one. If yours says the same, press “I was right”.',
      typo: 'One letter off is counted as wrong. If yours is another right spelling of the word, press “I was right”.'
    };
    function verdictLine(text, ok, answer, lang) {
      result.textContent = text;
      if (answer) {
        // the answer in its own language and direction, on a line of its own (workstream 4: no line holds both)
        var a = blockOf('wd-answer', lang || CODE, 'data-wd-answer');
        a.textContent = answer;
        result.appendChild(a);
        // a picture card's word, answered: it opens too (picture_word: the word the picture names)
        if (cur && cur.picOpen && cur.r.form === 7 && (lang || CODE) === CODE) {
          var w = cur.r.word || {};
          picControl(a, w.key, w.head || answer, true);
        }
      }
      result.className = 'dk-result ' + (ok === 'near' ? 'near' : ok ? 'ok' : 'err');
      result.removeAttribute('data-wd-spelling');
      result.removeAttribute('data-wd-unmarked');
      result.hidden = false;
      holdVerdict = true;
      verdictInView();
    }
    /* a verdict that would take most of the screen does not stand at its foot (lib/words.css .wd-tall) */
    function verdictFits() {
      var h = result.getBoundingClientRect().height;
      result.classList.toggle('wd-tall', h > (innerHeight - roofOf()) * 0.6);
    }
    addEventListener('resize', verdictFits);
    /* THE VERDICT IN VIEW, ABOVE THE ANSWER BAR (the phase-2 review's A 6, B 25): on a phone the bar is fixed at the
       foot of the screen and taller than the room scrollIntoView left (170 px against 205-260), so the verdict, its
       correction and the line on "I was right" stayed under it.  Once drawn (two frames: the lines after it come in
       the same turn), the page is scrolled so that the verdict and what follows it end above the bar, never so far
       that the verdict's first line leaves the top.  Called again when a help's line opens or closes above a verdict
       already drawn (a0.8.4: it pushed the verdict under the bar), with the word tapped as `keep`: never scrolled so
       far that it goes under the top bar. */
    function verdictInView(keep) {
      var raf = window.requestAnimationFrame || function (f) { return setTimeout(f, 16); };
      raf(function () { raf(function () {
        if (result.hidden) return;
        var b = q('.dk-answerbar'), fixed = b && getComputedStyle(b).position === 'fixed' && b.getBoundingClientRect().height > 0;
        // A PHONE OR A TABLET HELD SIDEWAYS (a0.8.5, the UI review H4): the bar is a column at the side, not a band at
        // the foot -- its top is no floor (taken as one, the page scrolled the sentence out of sight above a verdict
        // that was in view already), and the sentence is kept in view with the verdict
        // the column is known by its shape: narrow, and as tall as most of the screen
        var bb = b ? b.getBoundingClientRect() : null;
        var rail = !!bb && bb.height > innerHeight * 0.5 && bb.width < innerWidth * 0.6;
        var floor = (fixed && !rail ? b.getBoundingClientRect().top : innerHeight) - 12;
        verdictFits();
        if (rail && getComputedStyle(result).position === 'sticky') {
          // the verdict stands at the foot of the exercise's column (lib/words.css): only the sentence is to keep in
          // view, under the bar and above the verdict
          var sent = keep || q('#study-stage .wd-sentence') || q('#study-stage .ex-prompt');
          if (!sent) return;
          var roof = roofOf();
          var sr = sent.getBoundingClientRect();
          if (sr.top < roof + 7 || sr.bottom > result.getBoundingClientRect().top - 8) window.scrollBy(0, sr.top - roof - 8);
          return;
        }
        if (rail && !keep && !result.classList.contains('wd-tall')) keep = q('#study-stage .wd-sentence') || q('#study-stage .ex-prompt');
        var last = result;
        for (var n = result.nextElementSibling; n && n.matches('[data-wd-unsaved],[data-wd-self-rate],[data-wd-after-picture],[data-wd-found],' +
             '[data-wd-match-others],[data-wd-others]'); n = n.nextElementSibling) last = n;
        var top = result.getBoundingClientRect().top, need = last.getBoundingClientRect().bottom - floor;
        var room = Math.max(0, top - 72);
        if (keep) {
          var ceil = 0;
          qa('.m-topbar, .topbar').forEach(function (t) {
            var cs = getComputedStyle(t), r = t.getBoundingClientRect();
            if ((cs.position === 'sticky' || cs.position === 'fixed') && r.height && r.top <= 1) ceil = Math.max(ceil, r.bottom);
          });
          room = Math.min(room, Math.max(0, keep.getBoundingClientRect().top - ceil - 8));
        }
        if (need > 0) {
          try { window.scrollBy({top: Math.min(need, room), behavior: 'smooth'}); }
          catch (e) { window.scrollBy(0, Math.min(need, room)); }
        } else if (top < 60) {
          try { result.scrollIntoView({block: 'nearest', behavior: 'smooth'}); } catch (e) {}
        }
      }); });
    }
    /* AND IT STAYS THERE (a0.8.8): a line may still come above the verdict, or the bar grow, once an answer of the server
       is in -- the machine's reading of the sentence, or that no translator reads it (/mt/api/which): on a slow phone
       or a slow server it came after the scroll and left the verdict under the bar.  Whatever grows while the verdict
       is up, it is brought back into view, until the person touches the page: from then on the page is theirs. */
    var holdVerdict = false;
    ['touchstart', 'mousedown', 'wheel', 'keydown'].forEach(function (t) {
      window.addEventListener(t, function () { holdVerdict = false; }, {capture: true, passive: true});
    });
    if (window.ResizeObserver) {
      var grown = new ResizeObserver(function () { if (holdVerdict && !result.hidden) verdictInView(); });
      grown.observe(stage.parentElement);
      if (q('.dk-answerbar')) grown.observe(q('.dk-answerbar'));
    }
    function check() {
      if (!cur || busy || cur.answered) return;
      var r = cur.r, ins = typedInputs(cur.ex);
      var p;
      if (r.form === 10) return checkMatch();
      if (ins.length) {
        var typed = ins.map(function (i) { return i.value; }).join(' ').trim();
        if (r.form === 9) {
          // RECALL: what was typed is never judged as a sentence; only whether the word is in it (recallFound)
          cur.typed = typed;
          return verdict('recall');
        }
        if (!typed) { say('Type your answer first.', true); ins[0].focus(); return; }
        cur.typed = typed;
        busy = true;
        p = postJ('/words/api/judge', {lang: r.judge_lang, accept: r.accept || [], near: r.near || [], typed: typed})
          .then(function (d) {
            // RIGHT, MIND THE SPELLING (a0.8.3, fixes.md 13 fold): right but for an accent, a hamza's seat, ة, the
            // nukta or the dotless ı -- counted as right, and the answer shown as it is written
            cur.spelling = d.verdict === 'right' && !!d.spelling;
            // the same word as it is said (a spoken twin), never "another word" (the phase-2 review's A 2)
            cur.spoken = d.verdict === 'near' && !!d.spoken;
            return d.verdict;
          });
      } else {
        p = Promise.resolve(cur.run.judge && cur.ex ? (cur.run.judge(cur.ex) ? 'right' : 'wrong') : 'wrong');
      }
      p.then(function (v) { busy = false; verdict(v); }, function (e) {
        busy = false;
        // the door answered and would not mark it: the learner does (a computer that cannot be reached is said, and
        // Check tried again)
        if (e.status && ins.length) return unmarked();
        say(e.message, true);
      });
    }
    /* AN ANSWER THE DOOR WOULD NOT MARK (a0.8.3): never a dead card, nor the door's own words in a toast -- the card
       is answered, the answer shown, and the learner grades it on the bar, as a card they mark themselves */
    function unmarked() {
      var r = cur.r;
      cur.answered = true;
      bCheck.hidden = bHint.hidden = true;
      var body = q('.ex-body', cur.ex);
      if (body) lockBody(body);
      machineAfter();
      afterAnswer();
      verdictLine('This answer could not be marked here: compare it with the answer, and say how well you knew it.' +
                  (r.answer ? ' The answer: ' : ''), false, r.answer, r.judge_lang);
      result.setAttribute('data-wd-unmarked', '');
      showSolution();
      showBar();
    }
    /* A MATCH (workstream 11): every place filled first; then the studio's own engine marks each row, and the card's
       word is graded by its own row -- right or wrong, as any exercise of it.  The other words were not due: a wrong
       row of theirs is said, and changes nothing of their schedule (a light review, never a grade by elimination). */
    function checkMatch() {
      var ex = cur.ex, drops = qa('.ex-match-drop', ex);
      if (drops.some(function (d) { return !q('.ex-item', d); })) { say('Put a word in every place first.', true); return; }
      if (cur.run.judge) cur.run.judge(ex);
      var rows = (cur.r.match || {}).rows || [], wrong = [], mine = 'wrong';
      rows.forEach(function (row, i) {
        var d = q('.ex-match-drop[data-answer="p' + i + '"]', ex), ok = !!(d && d.classList.contains('answer-correct'));
        if (row.card) mine = ok ? 'right' : 'wrong';
        else if (!ok) wrong.push(row.head + ' — ' + row.meaning);
      });
      cur.matchOthers = wrong;
      verdict(mine);
    }
    /* THE RIGHT WORD IN THE BLANK (a0.8.5, the UI review G1): after a wrong choice the blank kept the word chosen, or
       stayed empty, and the right word was only printed under the card.  Now the chosen word goes back to the bank,
       marked wrong; the blank holds the right word, marked right; and the right word is marked in the bank too */
    function blanksRight() {
      var ex = cur && cur.ex, bank = ex && q('.ex-bank', ex);
      if (!bank) return;
      qa('.ex-blank[data-answer]', ex).forEach(function (b) {
        var want = b.getAttribute('data-answer'), got = q('.ex-item', b);
        if (got && got.getAttribute('data-item') === want) return;
        if (got) { got.classList.add('wd-item-wrong'); bank.appendChild(got); }
        var right = q('.ex-item[data-item="' + want + '"]', bank);
        if (!right) return;
        right.classList.add('wd-item-right');
        b.textContent = '';
        var w = document.createElement('span');
        w.className = 'wd-blank-word';
        w.textContent = right.textContent.trim();
        b.appendChild(w);
        b.classList.remove('answer-wrong');
        b.classList.add('wd-blank-right');
        b.setAttribute('aria-label', 'The answer: ' + w.textContent);
      });
    }
    function verdict(v) {
      var r = cur.r;
      if (v === 'near') {
        // right, but another word is wanted: nothing is written, the learner tries again.  A spoken twin is the same
        // word as it is said (or written, of a spoken answer): said so, never "another word" (the phase-2 review's
        // A 2).  Neither is a miss: drawn in the text's own colour, not the error's red
        verdictLine(cur.spoken ? 'The same word, spelt as it is said or as it is written: type it as it is ' +
          'spelt here.' : 'Right, but another word is wanted here: try again.', 'near');
        bOver.hidden = false;
        bOver.textContent = 'I meant this one';
        cur.pending = 'near';
        return;
      }
      cur.answered = true;
      bCheck.hidden = bHint.hidden = true;
      var body = q('.ex-body', cur.ex);
      if (body) lockBody(body);
      machineAfter();
      afterAnswer();
      if (r.form === 9) {
        verdictLine('Compare yours with the sentence, and grade how well the word came.', false);
        recallFound();
        showSolution();
        return showBar();
      }
      if (r.graded === 'self') {
        if (v === 'right') return finish('right');
        verdictLine('Compare yours with the translations people wrote, and say how well you knew it.', false);
        showSolution();
        return showBar();
      }
      // a hint is a hint whichever button gave it: this page's, or the exercise's own (data-hint-used, set by
      // the renderer); a right answer after either is Hard, never Good or Easy
      if (r.form === 10 && cur.matchOthers && cur.matchOthers.length) {
        var others = el('<p class="wd-found" data-wd-match-others></p>');
        others.textContent = 'Of the others, not right: ' + cur.matchOthers.join('; ') + '. They were not due, and wait as they were.';
        result.insertAdjacentElement('afterend', others);
      }
      if (v === 'right') return finish(cur.hinted || (cur.ex && cur.ex.dataset.hintUsed === '1') ? 'hint' : 'right');
      cur.pending = v;
      cur.said = (v === 'typo' ? 'One letter off — counted as wrong.' : 'Not quite.');
      blanksRight();
      verdictLine(cur.said + (r.answer ? ' The answer: ' : ''), false, r.answer, r.judge_lang);
      bOver.hidden = false;
      bOver.textContent = 'I was right';
      // one letter off says when "I was right" applies too (the phase-2 review's A 14)
      var srKey = v === 'typo' ? 'typo' : v === 'wrong' ? r.self_rate : '';
      if (SELF_RATE[srKey]) {
        // WHEN "I WAS RIGHT" APPLIES, SAID (a0.8.3, fixes.md 14 self-rate): a gap has several fillers and a sentence
        // several orders, and the door holds one of each -- the learner is the judge of another that fits
        var sr = el('<p class="wd-found" data-wd-self-rate="' + esc(srKey) + '"></p>');
        sr.textContent = SELF_RATE[srKey];
        result.insertAdjacentElement('afterend', sr);
      }
      cur.hintUsed = cur.hinted || (cur.ex && cur.ex.dataset.hintUsed === '1');
      bNext.hidden = false;
      bNext.focus({preventScroll: true});
    }
    /* THE WORD IN WHAT WAS TYPED (workstream 7): the one thing the machine says of a recalled sentence, in any of the
       word's forms; nothing typed, nothing said but that.  Asked of this install's own server: it works with no
       network and on a device whose computer is away. */
    function recallFound() {
      var r = cur.r, mine = cur, line = el('<p class="wd-found" data-wd-found></p>');
      result.insertAdjacentElement('afterend', line);
      var word = (r.word || {}).head || '';
      if (!cur.typed) {
        line.setAttribute('data-wd-found', 'none');
        line.textContent = 'Nothing typed: compare the sentence you thought of.';
        return;
      }
      line.textContent = 'Looking for “' + word + '” in what you wrote…';
      postJ('/words/api/found', pairBody({forms: (r.recall || {}).forms || [word], typed: cur.typed})).then(function (d) {
        if (cur !== mine) return;
        line.setAttribute('data-wd-found', d.found ? 'yes' : 'no');
        line.textContent = d.found ? 'The word is in what you wrote: “' + d.found + '”.' :
          '“' + word + '” is not in what you wrote, in any of its forms.';
      }, function (e) { line.textContent = e.message; });
    }
    function showSolution() {
      if (!cur.r.solution) return;
      q('.dk-sheet', solution).innerHTML = cur.r.solution;
      qa('.exercise-correction, .ex-edit, .ex-to-deck, .footnotes', solution).forEach(function (x) { x.remove(); });
      if (cur.r.after && cur.r.after.line) keepLine(solution, cur.r.after.line);
      lineGroup(solution);
      markUnread(solution);
      var kick = q('.ex-kicker', solution);
      if (kick && cur.r.form === 9) kick.textContent = 'The sentence, as people wrote it';
      solution.hidden = false;
    }
    function showBar() {
      var pv = cur.r.preview || {};
      ['again', 'hard', 'good', 'easy'].forEach(function (k) {
        var b = q('[data-rating="' + k + '"]', bar);
        q('.dk-ivl', b).textContent = pv[k] || '';
        b.disabled = false;
      });
      bar.hidden = false;
      q('[data-rating="good"]', bar).focus({preventScroll: true});
    }
    /* THE VERDICT FIRST, THE WRITING AFTER IT (a0.8.8).  The answer is said to be saved only once its file is on the
       disk, and on a busy disk that took up to 4 s: Check was gone, nothing was said, and the page looked stuck.  The
       page knows a right answer before it sends it, so "Right." is there at once; "Good — back in 3 days" is added
       to it when the server has answered, and Next is there, off, until then.  An answer that is not saved is said on
       the card, with Save again; Skip leaves the word as it was. */
    var SAVE_MS = 20000;
    function nextOff(off) {
      bNext.disabled = off;
      if (off) bNext.setAttribute('aria-busy', 'true'); else bNext.removeAttribute('aria-busy');
    }
    function rightWords(res, spell) {
      return res === 'hint' ? (spell ? 'Right, after the hint — mind the spelling. ' : 'Right, after the hint. ') :
        (spell ? 'Right — mind the spelling. ' : 'Right. ');
    }
    function unsaved(e, again) {
      var line = el('<p class="wd-found wd-unsaved" data-wd-unsaved role="alert"><span></span> ' +
                    '<button type="button" class="btn" data-wd-save-again>Save again</button></p>');
      q('span', line).textContent = 'This answer is not saved: ' + (e.status ? e.message : 'Parseh did not answer') +
        '. Skip leaves the word as it was.';
      q('button', line).addEventListener('click', function () { line.remove(); again(); });
      result.insertAdjacentElement('afterend', line);
      holdVerdict = true;
      verdictInView();
    }
    function finish(res, extra) {
      if (!cur || busy) return;
      var r = cur.r, post = r.post, out = {form: post.form, result: res, ref: post.ref, trans: post.trans,
                                         first_sight: post.first_sight};
      if (cur.typed) out.typed = cur.typed;
      if (cur.hintUsed) out.hinted = true;
      // ANOTHER SENTENCE: one answer for the unit, every sentence drawn on the card counted as shown
      if (cur.earlier && cur.earlier.length) out.also = cur.earlier.map(function (x) { return x.r.sentence; });      // "I was right" after a hint: right after the hint, Hard
      Object.keys(extra || {}).forEach(function (k) { out[k] = extra[k]; });
      busy = true;
      qa('button', bar).forEach(function (b) { b.disabled = true; });
      // A PRESS IS NEVER LOST (the phase-2 review's A 1): the answer is written by the server, which takes a moment
      // on a big pack; meanwhile "I was right" shows it was taken (pressed, and not pressed twice), and a Next pressed
      // before the answer is written goes on once it is (next() below)
      var mine = cur;
      if (out.override) { bOver.disabled = true; bOver.setAttribute('aria-busy', 'true'); }
      var spell = cur.spelling && (res === 'right' || res === 'hint') && !out.override;
      var soon = (res === 'right' || res === 'hint') && !out.override, stop = null, late = 0;
      if (soon) {
        if (!mine.soon) {
          mine.soon = true;
          verdictLine((rightWords(res, spell) + (spell && r.answer ? 'As it is written: ' : '')).replace(/\s+$/, spell ? ' ' : ''),
            true, spell ? r.answer : null, r.judge_lang);
          if (spell) result.setAttribute('data-wd-spelling', '');
        }
        bNext.hidden = false;
        nextOff(true);
        bSkip.disabled = true;                  // a Skip now would draw the next card under this one's answer
        // a computer that says nothing at all: given up, and said
        stop = window.AbortController ? new AbortController() : null;
        if (stop) late = setTimeout(function () { stop.abort(); }, SAVE_MS);
      }
      return postJ(cram ? '/words/api/cram-answer' : '/words/api/answer',
                   pairBody(cram ? {unit: post.unit, outcome: out} : {unit: post.unit, reps: post.reps, outcome: out}),
                   stop ? stop.signal : undefined).then(function (d) {
        clearTimeout(late);
        busy = false;
        if (soon) { nextOff(false); bSkip.disabled = false; }
        bOver.disabled = false;
        bOver.removeAttribute('aria-busy');
        cur.answered = true;
        cur.pending = null;
        bOver.hidden = bar.hidden = bCheck.hidden = bShow.hidden = bHint.hidden = true;
        var said = {again: 'Again', hard: 'Hard', good: 'Good', easy: 'Easy'}[d.rating] || '';
        var when = cram ? '' : (r.preview || {})[d.rating];
        var ok = res !== 'wrong' && res !== 'typo' || out.override;
        if (cram) {
          // in the cram's queue only: right, the word leaves it; wrong, it goes to the end and comes back
          var first = !cram.seen[post.unit];
          cram.seen[post.unit] = true;
          if (d.again) cram.queue.push(cram.queue.shift());
          else { cram.queue.shift(); cram.done += 1; if (first) cram.first += 1; }
        }
        // in a cram nothing is scheduled: no "back in", and a wrong word is said to come back before the end
        var tail = !cram ? said + (when ? ' — back in ' + when : '') + '.' :
          res === 'self' ? said + '.' : d.again ? 'It comes back before the end.' : '';
        var words = ((res === 'self' ? '' : out.override ? 'Counted as right. ' :
          soon ? rightWords(res, spell) : (cur.said || result.textContent) + ' ') +
          tail + (spell && r.answer ? ' As it is written: ' : cur.said && r.answer && !out.override ? ' The answer: ' : ''))
          .replace(/\s{2,}/g, ' ');
        // the verdict is there already: its words are completed, and the page is not scrolled for it a second time
        if (soon) result.firstChild.nodeValue = words;
        else verdictLine(words, ok, cur.said && !out.override ? r.answer : null, r.judge_lang);
        // "I meant this one" answers a card that "another word is wanted" left open: what follows an answer comes now
        // (the line whole, the sentence marked, the full note), as after any other answer
        if (out.override && !cur.after) {
          var bd = cur.ex && q('.ex-body', cur.ex);
          if (bd) lockBody(bd);
          machineAfter();
          afterAnswer();
        }
        othersOffer();
        skip = skip.filter(function (u) { return u !== post.unit; });
        bNext.hidden = false;
        cur.posted = true;
        // (the cursor stays where the person has put it while the answer was being written: a sheet, a word)
        var on = document.activeElement;
        if (!soon || !sheetOpen && (!on || on === document.body || on.closest('.ex-body') || !on.getClientRects().length))
          bNext.focus({preventScroll: true});
        if (mine.nextAfter && cur === mine) load();
      }, function (e) {
        clearTimeout(late);
        busy = false;
        mine.nextAfter = false;
        bOver.disabled = false;
        bOver.removeAttribute('aria-busy');
        if (soon) {
          bNext.removeAttribute('aria-busy');   // off still, but nothing is on its way
          bSkip.disabled = false;
          if (e.status !== 409) return unsaved(e, function () { finish(res, extra); });
        }
        say(e.message, true);
        if (e.status === 409) load();
      });
    }
    function next() {
      if (!cur) return load();
      // Next pressed while the answer is being written ("I was right" a moment before): it goes on once it is
      if (busy && cur.answered) { cur.nextAfter = true; return; }
      if (cur.pending === 'wrong' || cur.pending === 'typo') {
        // the wrong answer is written when the learner moves on (until then "I was right" may
        // still count it), and moving on goes on: one press of Next, not two
        cur.nextAfter = true;                     // finish() goes on to the next exercise once it is written
        finish(cur.pending);
        return;
      }
      if (!cur.posted && cur.answered) return;
      load();
    }
    function hint() {
      if (!cur) return;
      var h = cur.r.hint || {}, bits = [];
      if (h.first && !cur.innerHint) bits.push('<p>It begins with <b dir="auto">' + esc(h.first) + '</b>…</p>');
      if (h.gloss_hit) bits.push('<p>In the translation it is <b dir="auto">' + esc(h.gloss_hit) + '</b>.</p>');
      if (h.picture && !q('img[src*="/arasaac/"]', stage))
        bits.push('<img class="wd-hint-pic" alt="a pictogram of the word" src="' + esc((document.body.dataset.studio || '/studio') + '/arasaac/' + h.picture + '.png') + '">');
      hintBox.innerHTML = bits.join('');
      hintBox.hidden = false;
      cur.hinted = true;
      bHint.hidden = true;
    }
    function origin() {
      if (!cur) return;
      var r = cur.r, o = r.origin || {};
      var extra = '<p><a href="' + esc(r.word_url || '#') + '">The word’s page</a>: its senses, its schedule, all its sentences.</p>';
      var by = cur.machine && cur.machine.shown && cur.machine.shown.by;
      // the machine's reading beside the sentence's own credit: whose it is, and that it is kept nowhere
      // its name and licence, never the model's internal id ("it-en 1", the phase-2 review's fault 13)
      if (by) extra = '<p class="wd-credit" data-wd-machine-credit>The machine’s reading: ' + esc(by.name || '') +
        (by.licence ? ', ' + esc(by.licence) : '') +
        // where it was made (the phase-2 review's B 17): a translator that runs in the page made it in this browser,
        // on whatever device shows the page -- a phone's, on the mobile pages
        (by.runs === 'pack' ? '. Made on ' + esc(by.made_on || 'the computer that assembled the practice pack') +
          ' when the pack was assembled, and kept in the pack. ' :
        '. Made ' + (by.runs === 'page' && !APP ? 'in this browser' : 'on this ' + (APP ? 'device' : 'computer')) +
        ' when you asked, the practice pack having no reading of this sentence, and kept nowhere. ') +
        esc(by.reliability_credit || by.reliability || MACHINE_UNKNOWN) + '</p>' + extra;
      var acts = [];
      if (mineAct(r)) acts.push(mineAct(r));
      else if (r.sentence) acts.push({label: 'Bad sentence', attr: 'data-bad', run: function (b) {
        b.disabled = true;
        postJ('/words/api/block', pairBody({ref: r.sentence, src: stageText()}))
          .then(function () { closeSheet(); say('That sentence will not be used again, on any device.'); load(); },
            function (e) { b.disabled = false; say(e.message, true); });
      }});
      var word = (r.word && r.word.key) || String(r.unit || '').split('|')[0];
      // a cram writes nothing of the word: its choices are made in a session (Bad sentence is about the sentence)
      if (!cram) acts.push({label: FORM1_LABEL[r.form1 ? 1 : 0], attr: 'data-wd-form1', run: function (b) {
        var on = !r.form1;
        b.disabled = true;
        setForm1(word, on).then(function () {
          r.form1 = on;
          b.disabled = false;
          b.textContent = FORM1_LABEL[on ? 1 : 0];
          say(on ? 'From its next exercise on, you choose this word from four.'
                 : 'You will type this word again from its next exercise on.');
        }, function (e) { b.disabled = false; say(e.message, true); });
      }});
      acts.push({label: 'Copy into a deck…', primary: true, attr: 'data-keep', run: function () {
        keepIt({markdown: r.markdown, footnotes: r.footnotes || ''});
      }});
      sheet('Where this exercise came from', originHtml(o, extra), acts);
    }

    // A GAP'S FIELD GROWS WITH WHAT IS TYPED (the phase-2 review's A 17: "un sacco" showed as "un sacc"), never past
    // its line
    stage.addEventListener('input', function (e) {
      var i = e.target;
      if (!i || i.tagName !== 'INPUT' || !i.closest('.ex-body')) return;
      if (i.scrollWidth > i.clientWidth + 1) {
        i.style.maxWidth = '100%';
        i.style.width = (i.offsetWidth + (i.scrollWidth - i.clientWidth) + 8) + 'px';
      }
    });
    bCheck.addEventListener('click', check);
    bShow.addEventListener('click', function () {
      if (!cur) return;
      var f = q('.ex-flashcard', cur.ex);
      if (f) f.click();
      cur.answered = true;
      bShow.hidden = true;
      pictureOpen();
      showBar();
      dictAfter();
    });
    bNext.addEventListener('click', next);
    bHint.addEventListener('click', hint);
    bOver.addEventListener('click', function () {
      if (!cur || !cur.pending) return;
      finish(cur.pending, {override: true});
    });
    bOrigin.addEventListener('click', origin);
    bSkip.addEventListener('click', function () {
      if (!cur) return;
      if (cur.pending === 'wrong' || cur.pending === 'typo') return finish(cur.pending);
      if (cram) cram.queue.push(cram.queue.shift());          // in a cram: to the end of its queue, nothing written
      else skip.push(cur.r.unit);
      load();
    });
    qa('[data-rating]', bar).forEach(function (b) {
      b.addEventListener('click', function () { finish('self', {rating: b.getAttribute('data-rating')}); });
    });
    document.addEventListener('keydown', function (e) {
      if (sheetOpen || e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return;
      // Enter on a harder word shows its meaning (the button's own click), it does not check the answer
      if (e.target && e.target.closest && e.target.closest('.wd-help')) return;
      // a focused button or link outside the answer (ⓘ, Skip, Copy the sentence, the header's) keeps its own Enter:
      // Enter checks the answer only from the answer itself, or from nowhere in particular
      if (e.key === 'Enter' && e.target && e.target.closest &&
          e.target.closest('a[href], summary, select, textarea, button, [role=button]') && !e.target.closest('.ex-body')) return;
      if (e.key === 'Enter') {
        if (!bNext.hidden) { e.preventDefault(); if (!bNext.disabled) next(); } else if (!bCheck.hidden) { e.preventDefault(); check(); }
        else if (!bShow.hidden) { e.preventDefault(); bShow.click(); }
      } else if ((e.key === 'a' || e.key === 'A') && !e.shiftKey && cur && !cur.answered &&
                 !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target || {}).tagName || '') && !(e.target || {}).isContentEditable) {
        // ANOTHER SENTENCE's key: a letter, never Enter (Check) nor 1-4 (the ratings)
        var ab = q('[data-wd-another]', stage);
        if (ab && !ab.disabled) { e.preventDefault(); cur.keyed = true; anotherSentence(); }
      } else if (!bar.hidden && /^[1-4]$/.test(e.key) && !/^(INPUT|TEXTAREA)$/.test((e.target || {}).tagName || '')) {
        finish('self', {rating: ['again', 'hard', 'good', 'easy'][+e.key - 1]});
      }
    });
    window.ParsehWords.study = {load: load, current: function () { return cur && cur.r; }, seq: function () { return seq; }};
    if (cram) q('[data-wd-cram-again]', cramBox).addEventListener('click', function (e) {
      // the same choice, a new order: the store draws it again
      e.preventDefault();
      cram.queue = null;
      cram.done = cram.first = cram.turn = 0;
      cram.seen = {};
      bOrigin.hidden = bSkip.hidden = false;
      load();
    });
    liftAbove();
    arrive().then(load, load);
  }

  /* NOTHING LIES ON THE ANSWER BAR.  On a phone the bar is fixed at the foot of the screen (mobile.css), or down its
     right edge held sideways; the room it takes there is given to the page as --wd-bar-b and --wd-bar-r, and the
     toast and the Working pill (lib/activity.js) stand clear of it (lib/words.css). */
  function liftAbove() {
    var bar = q('.dk-answerbar'), de = document.documentElement;
    if (!bar) return;
    function measure() {
      var r = bar.getBoundingClientRect(), fixed = getComputedStyle(bar).position === 'fixed' && r.height > 0;
      var side = fixed && r.left > innerWidth / 2;         // the column down the right edge
      de.style.setProperty('--wd-bar-b', (fixed && !side ? Math.max(0, Math.round(innerHeight - r.top)) : 0) + 'px');
      de.style.setProperty('--wd-bar-r', (side ? Math.round(innerWidth - r.left) : 0) + 'px');
    }
    measure();
    if (window.ResizeObserver) new ResizeObserver(measure).observe(bar);
    addEventListener('resize', measure);
    /* THE ON-SCREEN KEYBOARD IS UP: a typed field of the exercise has the focus AND the screen lost a good part of
       its height to it (the app's shell resizes the page; a phone's browser shrinks the visual viewport).  The
       focus alone is not it: the page focuses the field as each exercise comes, and no keyboard opens for that.
       ⓘ and + Add a word fold away then (lib/words.css), above Check, which stays where the thumb is.
       THEY COME BACK WHEN THE KEYBOARD HAS GONE, not when the field loses the focus: a press on Check takes the focus
       first, and held sideways the row's return moved Check from under the finger before the press had ended, so that
       the first press only closed the keyboard (a0.8.8).  Where no keyboard goes (a screen made small another way),
       they come back once the press is over. */
    var tall = {w: innerWidth, h: innerHeight}, later = 0;
    function keyboard(e) {
      clearTimeout(later);
      if (innerWidth !== tall.w) tall = {w: innerWidth, h: innerHeight};
      tall.h = Math.max(tall.h, innerHeight);
      var a = document.activeElement, vv = window.visualViewport;
      var typing = !!(a && a.matches && a.matches('#study-stage input[type=text], #study-stage input:not([type]), #study-stage textarea'));
      var short = innerHeight < tall.h * 0.75 || !!(vv && vv.height < innerHeight * 0.75);
      var was = de.hasAttribute('data-wd-keyboard');
      if (typing && short) de.setAttribute('data-wd-keyboard', '');
      else if (was && short && e) later = setTimeout(keyboard, 700);
      else de.removeAttribute('data-wd-keyboard');
      if (typing && short && !was) a.dispatchEvent(new Event('wd-keyboard'));
    }
    addEventListener('resize', keyboard);
    if (window.visualViewport) visualViewport.addEventListener('resize', keyboard);
    document.addEventListener('focusin', keyboard);
    document.addEventListener('focusout', function (e) { setTimeout(keyboard, 0, e); });
  }

  // the study page has no parseh.js: the Browser | Mobile switch of its bar is wired here, as decks.js does it
  function bindMode() {
    document.addEventListener('click', function (e) {
      var b = e.target.closest && e.target.closest('[data-parseh-mode]');
      if (!b || APP) return;
      var m = b.getAttribute('data-parseh-mode');
      try { localStorage.setItem('parseh_mode', m); } catch (x) {}
      document.cookie = 'parseh_mode=' + m + '; Path=/; SameSite=Lax; Max-Age=31536000';
      document.documentElement.setAttribute('data-mode', m);
      qa('[data-parseh-mode]').forEach(function (x) { x.setAttribute('aria-pressed', String(x.getAttribute('data-parseh-mode') === m)); });
    });
  }

  var LANGS = [];
  try { LANGS = JSON.parse((q('#langs-json') || {}).textContent || '[]'); } catch (e) {}
  window.ParsehWords = {say: say, sheet: sheet, addWord: addWord, keep: keepIt, originHtml: originHtml};
  if (PAGE === 'door') door();
  else if (PAGE === 'pair') {
    draw();
    Parseh.follow('words&' + pairQ(), function () {
      draw();
      if (window.ParsehWordList) ParsehWordList.drawMine();
    }, function () { return document.querySelector('.wd-sheet-back') || Parseh.typing(document.body) || root.inert; });
  }
  else if (PAGE === 'word') wordPage();
  else if (PAGE === 'study') {
    bindMode();
    study();
  }
})();

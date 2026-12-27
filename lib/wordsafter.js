// SPDX-License-Identifier: GPL-3.0-or-later
/* AFTER THE ANSWER, THE STUDY PAGE HELPS AS THE READERS DO (a0.8.3; docs/words.md "After the answer").

   lib/words.js hands this module an answered exercise (ParsehWordsAfter.answered) and a tap on a word of its
   sentence that the practice pack has no entry for (ParsehWordsAfter.cloud).  Before the answer it is handed
   nothing, so nothing of this is in the page before it, in any form.

   1. THE WORD, THROUGH THE READERS' DOOR.  POST /words/api/dict asks the code behind a book's `__lookup` and a
      video's /youtube/api/lookup (serve.py _lookup_answer): the dictionary's entries drawn as a reader draws them
      ("The dictionary — not a gloss": the headword, its sound, its part of speech, the source's note, a verb's
      parts, how the word was reached, an analyzer's reading where one is chosen, the source and its licence),
      each entry's meanings in the gloss language where the dictionary's translation tables have them; then the
      sentences somebody translated that hold it ("not this one": the exercise's own is left out), with Load more.
   2. THE SENTENCE, READ BY A MACHINE NOW.  One action of its own beside the stored reading's "Show a machine's
      reading" (own button per meaning): "Translate it on this computer" (or "on this device"), through the page's
      seam (lib/mt.js, the translator in use for the direction); and, where a linked computer accepts jobs and has a
      translator for the direction that runs on it, "Translate it on <computer>": a job of kind `translate`
      (lib/syncjobs.py) that this page follows every FOLLOW ms and gives up on, in words, after the server's
      DEADLINE -- the page's own clock: offline is silence, and silence has no answer to wait for.  The line is
      tagged as a machine's reading, names the translator and where it was made, and carries that translator's
      own caution sentence.  It is kept nowhere: no store, no sync, not in the list of bad sentences (words.js
      stageText leaves out [data-wd-live]); the job's record loses the sentence once the page has read it. */
(function () {
  var noneSaid = false;     // "No translator reads …" said once on this page (G3)
  'use strict';
  var FOLLOW = 250;                 // ms between two looks at a linked computer's job
  var UNKNOWN = 'A machine made it, and no person checked it.';
  var WHERE = {};                   // "code-gloss" -> Promise of /words/api/live-where, once a page

  function q(s, r) { return (r || document).querySelector(s); }
  function el(html) { var t = document.createElement('template'); t.innerHTML = html.trim(); return t.content.firstChild; }
  function answer(r) {
    return r.json().catch(function () { return {}; }).then(function (d) {
      if (!r.ok || d.ok === false) throw new Error(d.error || ('the computer answered ' + r.status));
      return d;
    });
  }
  function getJ(url) {
    return fetch(url, {credentials: 'same-origin'}).then(answer, function () { throw new Error('this page cannot reach Parseh just now'); });
  }
  function postJ(url, body) {
    return fetch(url, {method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
                       body: JSON.stringify(body)}).then(answer, function () { throw new Error('this page cannot reach Parseh just now'); });
  }
  function pairQ(c) { return 'code=' + encodeURIComponent(c.code) + '&gloss=' + encodeURIComponent(c.gloss); }
  function here(c) { return c.app ? 'this device' : 'this computer'; }

  /* ================================================================ 1. the word, through the readers' door */
  function norm(s) { return String(s || '').normalize('NFC').replace(/\s+/g, ' ').trim().toLowerCase(); }
  // the one source mark of a sound a list of sounds gave (a0.8.5, lib/soundlist.py; .p-src in lib/words.css)
  function soundMark(name) {
    var m = document.createElement('span');
    m.className = 'p-src';
    m.textContent = 'sound from ' + (name || 'a list of sounds');
    return m;
  }
  function listedSound(into, w) {
    into.textContent = ' ' + w.listed.sound;
    into.appendChild(soundMark(w.listed.source && w.listed.source.name));
    var alts = (w.listed.alts || []).map(function (a) { return a.sound; });
    if (alts.length) into.appendChild(document.createTextNode(' or ' + alts.join(', ')));
  }
  function drawEntries(box, j, c) {
    var L = c.langOf(c.code), shown = 0, words = j.words || [];
    if (!words.some(function (w) { return (w.hits || []).length || w.listed; })) return false;
    var dd = el('<div class="wd-dict" data-wd-dict><p class="wd-dict-head">The dictionary — not a gloss</p></div>');
    words.forEach(function (w) {
      (w.hits || []).forEach(function (h) {
        if (shown >= 4) return;
        shown += 1;
        var e = el('<div class="wd-cloud-entry" data-wd-entry data-wd-dict-entry><p class="wd-cloud-head"><bdi class="wd-cloud-word"></bdi>' +
                   '<span class="wd-cloud-sound"></span><span class="wd-cloud-pos"></span></p></div>');
        var hw = q('.wd-cloud-word', e);
        hw.textContent = h.headword || w.word || '';
        hw.lang = L.code; hw.dir = L.dir || 'ltr';
        if (h.translit) q('.wd-cloud-sound', e).textContent = ' ' + h.translit;
        else if (w.listed && norm(h.headword) === norm(w.word)) listedSound(q('.wd-cloud-sound', e), w);
        if (h.pos) q('.wd-cloud-pos', e).textContent = ' · ' + h.pos;
        var m = w.machine;
        if (m && m.pos && m.here) {
          var chip = el('<span class="wd-dict-here" data-wd-dict-here></span>');
          chip.textContent = m.pos;
          chip.title = m.who + ' read this word as ' + (/^[aeiou]/.test(m.pos) ? 'an ' : 'a ') + m.pos + ' in this sentence. It can be wrong.';
          q('.wd-cloud-head', e).appendChild(chip);
        }
        if (h.note) { var n = el('<p class="wd-dict-note" data-wd-dict-note></p>'); n.textContent = h.note; e.appendChild(n); }
        if (h.vb && (h.vb.line || h.vb.lemma)) {
          // A VERB'S PARTS, as both readers draw them: led by the verb it was reached as, when it is not this headword
          var parts = [];
          if (h.vb.lemma && norm(h.vb.lemma) !== norm(h.spelled || h.headword)) parts.push('→ ' + h.vb.lemma);
          if (h.vb.line) parts.push(h.vb.line);
          if (parts.length) { var v = el('<p class="wd-dict-vb" data-wd-dict-vb></p>'); v.textContent = parts.join(' · '); e.appendChild(v); }
        }
        var ol = el('<ol class="wd-cloud-means"></ol>'), IN = c.langOf(h['in'] || c.gloss);
        ol.lang = IN.code; ol.dir = IN.dir || 'ltr';
        (h.meanings || h.senses || []).forEach(function (s) { var li = document.createElement('li'); li.textContent = s; ol.appendChild(li); });
        if (!ol.children.length) { var li = document.createElement('li'); li.textContent = '(no meaning given)'; ol.appendChild(li); }
        e.appendChild(ol);
        dd.appendChild(e);
      });
      // A WORD NO DICTIONARY HOLDS THAT A LIST OF SOUNDS SAYS: its sound, the mark, "no meaning"
      if (!(w.hits || []).length && w.listed && shown < 4) {
        shown += 1;
        var le = el('<div class="wd-cloud-entry" data-wd-entry data-wd-dict-listed><p class="wd-cloud-head"><bdi class="wd-cloud-word"></bdi>' +
                    '<span class="wd-cloud-sound"></span></p><p class="wd-dim"></p></div>');
        var lw = q('.wd-cloud-word', le);
        lw.textContent = w.word || ''; lw.lang = L.code; lw.dir = L.dir || 'ltr';
        listedSound(q('.wd-cloud-sound', le), w);
        q('p.wd-dim', le).textContent = 'no meaning: not in Parseh\u2019s dictionary';
        dd.appendChild(le);
      }
      if (w.via && w.via !== 'as written') {
        var f = el('<p class="wd-dim wd-dict-via" data-wd-dict-via></p>');
        f.textContent = 'found ' + w.via;
        dd.appendChild(f);
      }
      var m2 = w.machine, line = [];
      if (m2) {
        if (m2.lemma) line.push('from ' + m2.lemma);
        if (m2.grammar) line.push(m2.grammar);
        if ((m2.others || []).length) line.push((m2.lemma ? 'can also be ' : 'can be ') + m2.others.join(', '));
        if (line.length) {
          var ml = el('<p class="wd-dim wd-dict-machine" data-wd-dict-machine></p>');
          ml.textContent = line.join(' · ') + ' (' + m2.who + ')';
          dd.appendChild(ml);
        }
      }
    });
    var src = el('<p class="wd-dim wd-dict-src" data-wd-dict-src></p>');
    var hits = words.some(function (w) { return (w.hits || []).length; });
    // a block of sounds only (a0.8.5): whose they are, not "a dictionary"
    var lists = words.map(function (w) { return w.listed && w.listed.source && w.listed.source.name; })
      .filter(function (n, i, a) { return n && a.indexOf(n) === i; });
    src.textContent = !hits && lists.length ? 'Sounds from ' + lists.join(', ') + ', a list of how words are said'
      : (j.source && j.source.source ? j.source.source : 'a dictionary') + (j.source && j.source.licence ? ' · ' + j.source.licence : '');
    dd.appendChild(src);
    box.appendChild(dd);
    return true;
  }
  function drawPairs(box, j, c, sentence) {
    var mine = norm(sentence), tr = norm(c.r.translation && c.r.translation.text);
    var pairs = (j.pairs || []).filter(function (p) { return norm(p.src) !== mine && !(tr && norm(p.dst) === tr); });
    if (!pairs.length) return false;
    var L = c.langOf(c.code), G = c.langOf(c.gloss), had = (j.pairs || []).length;
    var wrap = el('<div class="wd-pairs" data-wd-pairs><p class="wd-dict-head">A sentence somebody translated — not this one</p>' +
                  '<div class="wd-pair-list"></div></div>');
    var list = q('.wd-pair-list', wrap);
    function add(p) {
      if (norm(p.src) === mine) return;
      var one = el('<div class="wd-pair" data-wd-pair><p class="wd-pair-src"></p><p class="wd-pair-dst"></p></div>');
      var a = q('.wd-pair-src', one), b = q('.wd-pair-dst', one);
      a.textContent = p.src; a.lang = L.code; a.dir = L.dir || 'ltr';
      b.textContent = p.dst; b.lang = G.code; b.dir = G.dir || 'ltr';
      if ((p.matched || []).length) {
        var why = el('<p class="wd-dim wd-pair-why"></p>');
        why.textContent = 'shares ' + p.matched.join(', ');
        one.appendChild(why);
      }
      list.appendChild(one);
    }
    pairs.forEach(add);
    var cs = el('<p class="wd-dim wd-dict-src" data-wd-pairs-src></p>');
    cs.textContent = (j.corpus && j.corpus.source ? j.corpus.source : 'a corpus') + (j.corpus && j.corpus.licence ? ' · ' + j.corpus.licence : '');
    wrap.appendChild(cs);
    if (j.pairs_more) {
      var more = el('<button type="button" class="btn small" data-wd-pairs-more>Load more</button>');
      more.addEventListener('click', function () {
        more.disabled = true; more.textContent = 'Loading…';
        postJ('/words/api/dict', {code: c.code, gloss: c.gloss, text: c.word, sentence: sentence, corpus_only: true,
                                  corpus_offset: had, corpus_limit: 5}).then(function (n) {
          (n.pairs || []).forEach(add);
          had += (n.pairs || []).length;
          if (n.pairs_more && (n.pairs || []).length) { more.disabled = false; more.textContent = 'Load more'; } else more.remove();
        }, function () { more.disabled = false; more.textContent = 'Load more'; });
      });
      wrap.appendChild(more);
    }
    box.appendChild(wrap);
    return true;
  }
  // BOTH LOOKUPS AT HAND (a0.8.7, lib/lookupboth.js): the other lookup's answer for the same word, beside or on demand
  function both(box, j, c, sentence) {
    if (!j.available) return;                  // no dictionary here: neither lookup has anything to look in
    if (window.ParsehLookupBoth) ParsehLookupBoth.add(box, j, {after: function () { c.place(); }, ask: function (x) {
      return postJ('/words/api/dict', Object.assign({code: c.code, gloss: c.gloss, text: c.word, sentence: sentence}, x)); }});
  }
  /* A tap, after the answer, on a word the pack has no entry for -> true: this module draws the cloud. */
  function cloud(box, d, c) {
    if (!c.word) return false;
    var sentence = (c.sv && c.sv.text) || '';
    box.setAttribute('data-wd-dict-cloud', '');
    box.innerHTML = '<p class="wd-dim">Looking it up…</p>';
    postJ('/words/api/dict', {code: c.code, gloss: c.gloss, text: c.word, sentence: sentence}).then(function (j) {
      if (!c.open() || !c.current()) return;
      if (j.state === 'closed') { c.plain(); return; }
      box.textContent = '';
      var any = drawEntries(box, j, c);
      any = drawPairs(box, j, c, sentence) || any;
      if (!any) {
        var none = el('<p data-wd-cloud-none></p>');
        none.textContent = j.available || j.corpus_available
          ? 'Neither the practice pack nor the dictionary knows this word.'
          : 'The practice pack does not know this word, and ' + here(c) + ' has no dictionary of ' + c.langName +
            ': get one in Settings → Reading help.';
        box.appendChild(none);
        both(box, j, c, sentence);
        // the Dictionary door has more than the pack and the reading help's one: offered here as before the answer
        if (j.available && c.link && window.ParsehDictLink) c.link(box);
        c.place();
        return;
      }
      both(box, j, c, sentence);
      var from = el('<p class="wd-dim wd-cloud-from"></p>');
      from.textContent = 'From the dictionary on ' + here(c) + ', as a book’s reader shows it.';
      box.appendChild(from);
      var addB = el('<button type="button" class="btn small" data-wd-cloud-add>Add to my words…</button>');
      var head = (((j.words || [])[0] || {}).hits || [])[0];
      addB.addEventListener('click', function () { c.closeCloud(); c.addWord(null, (head && head.headword) || c.word); });
      box.appendChild(addB);
      // Open in the Dictionary (lib/words.js dictLinkInto, through lib/dictlink.js)
      if (c.link && window.ParsehDictLink) c.link(box);
      c.place();
    }, function () { c.plain(); });          // the door could not be asked: the tap's own short entry, as before
    return true;
  }

  /* A WORD OF A PICTURE CARD, after the answer (a0.8.4; lib/words.js pictureOpen): the pack's entry is in the cloud
     already; under it, what this door adds for any word -- the readers' dictionary entries and the sentences
     somebody translated that hold it, with Load more.  The card has no sentence of its own, so none is left out.
     Nothing is added where the door has nothing, or cannot be asked: the pack's entry stands alone, as before. */
  function more(box, c) {
    if (!c.word) return false;
    var wait = el('<p class="wd-dim" data-wd-more-wait>Looking in the dictionary…</p>');
    box.appendChild(wait);
    c.place();
    postJ('/words/api/dict', {code: c.code, gloss: c.gloss, text: c.word, sentence: ''}).then(function (j) {
      wait.remove();
      if (!c.open() || !c.current() || j.state === 'closed') return;
      var add = el('<div class="wd-more" data-wd-more></div>');
      var any = drawEntries(add, j, c);
      any = drawPairs(add, j, c, '') || any;
      if (!any) { c.place(); return; }
      both(add, j, c, '');
      var from = el('<p class="wd-dim wd-cloud-from"></p>');
      from.textContent = 'From the dictionary on ' + here(c) + ', as a book’s reader shows it.';
      add.appendChild(from);
      // after the pack's entry and its line, before its "Add to my words…" (the pack's word is already the door's)
      var at = box.querySelector('[data-wd-cloud-add]');
      box.insertBefore(add, at || null);
      box.setAttribute('data-wd-dict-cloud', '');
      c.place();
    }, function () { wait.remove(); c.place(); });
    return true;
  }

  /* ================================================================ 2. the sentence, read by a machine now */
  function where(c) {
    var k = c.code + '-' + c.gloss;
    if (!WHERE[k]) {
      WHERE[k] = getJ('/words/api/live-where?' + pairQ(c)).catch(function () { delete WHERE[k]; return {computers: [], send: false}; });
      // asked again for the next exercise: a computer that has just got its translator is offered without a reload
      WHERE[k].then(function () { setTimeout(function () { delete WHERE[k]; }, 20000); });
    }
    return WHERE[k];
  }
  function lineOf(box, text, by, at, c) {
    var line = q('[data-wd-live-line]', box);
    if (!line) {
      line = el('<p class="wd-machine-line wd-live-line" data-wd-live-line role="status"><span class="wd-machine-tag">' +
                'A machine’s reading</span> <bdi dir="auto"></bdi>' +
                '<span class="wd-machine-by" data-wd-live-by></span>' +
                '<span class="wd-machine-warn" data-wd-live-warn></span></p>');
      box.appendChild(line);
    }
    var b = q('bdi', line);
    b.textContent = text || '(it gave nothing back)';
    b.lang = c.langOf(c.gloss).code;
    q('[data-wd-live-by]', line).textContent = 'Made by ' + ((by && by.name) || 'a translator') + ' on ' + at + ', when you asked.';
    q('[data-wd-live-warn]', line).textContent = (by && by.reliability) || UNKNOWN;
    line.setAttribute('data-wd-live-at', at);
    line.title = 'Kept nowhere: not stored, not synced';
    return line;
  }
  function status(box, text, bad) {
    var s = q('[data-wd-live-status]', box);
    if (!s) { s = el('<p class="wd-live-status" data-wd-live-status role="status"></p>'); box.appendChild(s); }
    var gone = q('[data-wd-live-failed]', box);   // an earlier refusal goes with the next word said here
    if (gone) gone.remove();
    s.textContent = text;
    s.classList.toggle('wd-warn', !!bad);
    s.hidden = !text;
    return s;
  }
  function busy(b, on, label) {
    b.disabled = on;
    if (on) b.setAttribute('aria-busy', 'true'); else b.removeAttribute('aria-busy');
    if (label) b.textContent = label;
  }
  function readHere(box, b, c) {
    var label = b.textContent;
    busy(b, true, 'Translating it…');
    status(box, '');
    ParsehMT.reading(c.code, c.gloss, c.sv.text).then(function (res) {
      busy(b, false, label);
      if (!c.current()) return;
      lineOf(box, res.text, res.by, here(c), c);
    }, function (e) {
      busy(b, false, label);
      if (!c.current()) return;
      if (!ParsehMT.failNode) {
        status(box, 'The machine’s reading could not be made on ' + here(c) + ': ' + ((e && e.message) || 'the translator failed') + '.', true);
        return;
      }
      // the translator's own reason, and where it names memory the smaller translators and the link to
      // Settings → Reading help at this pair (a0.8.4, lib/mt.js failNode)
      status(box, '');
      var why = el('<div class="wd-warn wd-live-status" data-wd-live-failed role="status"></div>');
      why.textContent = 'The machine’s reading could not be made on ' + here(c) + ': ';
      why.appendChild(ParsehMT.failNode(e, c.code, c.gloss, 'wd-mt-failed'));
      box.appendChild(why);
    });
  }
  var JOB = null;                       // the job this page follows: one at a time
  function stopJob(why) {
    if (!JOB) return;
    var j = JOB;
    JOB = null;
    clearTimeout(j.timer);
    if (why !== 'ended') postJ('/words/api/live-cancel', {id: j.id}).catch(function () {});
  }
  window.addEventListener('pagehide', function () {
    // left while a computer was asked: the job goes, and the sentence with it (never stored)
    if (JOB && navigator.sendBeacon) {
      try { navigator.sendBeacon('/words/api/live-cancel', new Blob([JSON.stringify({id: JOB.id})], {type: 'application/json'})); } catch (e) {}
    }
  });
  function readOn(box, b, comp, c, own) {
    var label = b.textContent, t0 = Date.now();
    stopJob('again');
    busy(b, true, 'Asking ' + comp.name + '…');
    status(box, '');
    postJ('/words/api/live-ask', {code: c.code, gloss: c.gloss, text: c.sv.text, to: comp.id}).then(function (a) {
      if (!c.current()) { postJ('/words/api/live-cancel', {id: a.job}).catch(function () {}); busy(b, false, label); return; }
      var deadline = (a.deadline || 30) * 1000, me = {id: a.job};
      JOB = me;
      function said() { return Math.max(1, Math.round((Date.now() - t0) / 1000)); }
      function end(text, bad) {
        if (JOB === me) stopJob(bad === 'cancel' ? 'cancel' : 'ended');
        busy(b, false, label);
        if (text) status(box, text + (own ? ' ' + own.textContent + ' instead, if you like.' : ''), !!bad);
      }
      function look() {
        if (JOB !== me) return;
        if (!c.current()) { stopJob('left'); busy(b, false, label); return; }
        if (Date.now() - t0 >= deadline) {
          // THE PAGE'S OWN DEADLINE: silence is no refusal, and is not waited on
          end(comp.name + ' did not answer in ' + Math.round(deadline / 1000) + ' seconds: it may be off, asleep or out of ' +
              'reach of this ' + (c.app ? 'device' : 'computer') + ', so the job was taken back.', 'cancel');
          return;
        }
        status(box, 'Asking ' + comp.name + ' to translate it… ' + said() + ' s. You can leave this page: nothing waits for it.');
        getJ('/words/api/live-job?id=' + encodeURIComponent(me.id)).then(function (j) {
          if (JOB !== me) return;
          if (j.state === 'done') {
            end('');
            status(box, '');
            if (c.current()) lineOf(box, (j.result || {}).text, (j.result || {}).by, j.name || comp.name, c);
            return;
          }
          if (j.state === 'failed' || j.state === 'cancelled') {
            var why = j.reason || j.say || 'it could not';
            // a refusal for memory there already begins "On <that computer>, …" (lib/syncjobs.py): said alone
            end(why.indexOf('On ' + comp.name + ',') === 0 ? why.replace(/\.$/, '') + '.'
                : comp.name + ' could not translate it: ' + why.replace(/\.$/, '') + '.', true);
            return;
          }
          me.timer = setTimeout(look, FOLLOW);
        }, function () { if (JOB === me) me.timer = setTimeout(look, FOLLOW * 4); });
      }
      look();
    }, function (e) {
      busy(b, false, label);
      if (c.current()) status(box, e.message + (own ? ' ' + own.textContent + ' instead, if you like.' : ''), true);
    });
  }
  /* An exercise answered: the sentence gets its live reading's buttons, each saying where it is made. */
  function answered(c) {
    stopJob('next');
    if (!c.sv) c.sv = c.r && c.r.sentence_view;
    if (!c.sv || !c.sv.text) return;
    var mine = window.ParsehMT ? ParsehMT.has(c.code, c.gloss).catch(function () { return null; }) : Promise.resolve(null);
    Promise.all([mine, where(c)]).then(function (got) {
      if (!c.current()) return;
      var own = got[0], w = got[1] || {}, comps = (w.computers || []).filter(function (x) { return w.send && x.can !== false && x.can !== null; });
      var box = el('<div class="wd-live" data-wd-live><div class="wd-live-acts"></div></div>');
      var acts = q('.wd-live-acts', box), ownB = null;
      if (own) {
        ownB = el('<button type="button" class="btn" data-wd-live-go="here"></button>');
        ownB.textContent = 'Translate it on ' + here(c);
        ownB.title = 'A machine’s reading of the sentence, made now by ' + (own.name || 'the translator') + ' on ' + here(c) + '; kept nowhere';
        ownB.addEventListener('click', function () { readHere(box, ownB, c); });
        acts.appendChild(ownB);
      }
      comps.forEach(function (x) {
        var b = el('<button type="button" class="btn" data-wd-live-go></button>');
        b.setAttribute('data-wd-live-go', x.id);
        b.textContent = 'Translate it on ' + x.name;
        b.title = 'A machine’s reading of the sentence, made now by the translator on ' + x.name + '; kept nowhere';
        b.addEventListener('click', function () { readOn(box, b, x, c, ownB); });
        acts.appendChild(b);
      });
      // a linked computer that cannot read this pair just now says why, in words, where its button would be
      var nots = (w.send ? (w.computers || []) : []).filter(function (x) { return x.why; });
      nots.forEach(function (x) {
        var p = el('<p class="wd-dim" data-wd-live-why></p>');
        p.setAttribute('data-wd-live-why', x.id);
        p.textContent = x.why.replace(/\.$/, '') + '.';
        box.appendChild(p);
      });
      if (!own && !comps.length && !nots.length && c.app) return;      // a device with neither: nothing is drawn
      if (!own && !c.app && noneSaid && !comps.length && !nots.length) return;   // said already: nothing to draw
      if (!own && !c.app && !noneSaid) {
        // a computer with no translator of its own for the direction says where to get one -- ONCE A SESSION (a0.8.5,
        // the UI review G3): after every answer it was a line read once and then skipped; this page is the session
        noneSaid = true;
        var none = el('<p class="wd-dim" data-wd-live-none></p>');
        none.innerHTML = 'No translator reads ' + c.langName + ' into ' + c.glossName + ' on this computer: ' +
                         '<a href="/settings/reading-help/">Settings → Reading help</a> gets one.';
        box.appendChild(none);
      }
      // under the sentence's buttons (the copy row), else at the exercise's end: outside its body, inert once answered
      var row = c.stage.querySelector('[data-wd-copyrow]'), at = row || c.ex;
      if (!at) return;
      var old = c.stage.querySelector('[data-wd-live]');
      if (old) old.remove();
      if (row) row.insertAdjacentElement('afterend', box); else at.appendChild(box);
    });
  }

  window.ParsehWordsAfter = {answered: answered, cloud: cloud, more: more, FOLLOW: FOLLOW};
})();

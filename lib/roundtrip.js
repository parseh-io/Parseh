/* SPDX-License-Identifier: GPL-3.0-or-later */
/* Parseh — THE ROUND TRIP WITH A CHATBOT (a0.7.3, P3; docs/chatbot-round-trip.md).

   What every page that hands a prompt to a chatbot and takes its answer back shares, on a computer and on a device,
   in the app and in a browser: the toolbox's pages load it from /lib/, the studio run alone serves the same file.
   No drawing of its own beyond what a caller asks for; no dependency (the device kit, the bridge and the app shell
   are used when they are there, and each has its fallback).

     RT.sendFile(text, name, message)  -> Promise<{how: 'app'|'web'|'download', shared}>
                                        the prompt as a FILE: ParsehApp.shareFile (the shell, lane A), else the
                                        bridge's share (ParsehApp.share or the Web Share API), else a download
     RT.canSend()                      -> true where a share sheet takes a file (the button says "Send to a
                                        chatbot…"), false where only a download is possible ("Download the prompt file")
     RT.download(text, name)
     RT.fileName(title)                -> "parseh-prompt-<title>.md"
     RT.MESSAGE                        the one line sent with the file
     RT.copy(text)                     -> Promise<{ok, cut, got, of}>: HONEST -- ok only when the copy worked; in the
                                        app ParsehApp.copyText, read back with ParsehApp.pasteText and compared
     RT.paste()                        -> Promise<string|null>   ParsehApp.pasteText, else the clipboard
     RT.chooseFile(accept)             -> Promise<{name, text}|null>   the bridge's picker, else <input type=file>
     RT.drop(el, onText)               a file (or a text) dropped on el: onText(text, name)
     RT.addTo(box, piece)              -> the box's text with the piece ADDED (a bare JSON piece in a fence of its
                                        own, so two pieces are two blocks and the later wins per caption)
     RT.looksCut(text)                 -> a sentence when the text ends in the middle of a block, or a block does
                                        not parse; null otherwise
     RT.PRESETS / RT.preset() / RT.setPreset(id, chars)   the chatbot chosen for parts, remembered on this device
     RT.parts(text, max)               -> [{text, k, n, from, to}]: cut between captions, never inside one, the
                                        fence closed and opened again, each part saying which captions it holds
     RT.wayText({back, want, size})    -> the closing section of the prompt: how the answer comes back
     RT.withWay(prompt, o)             -> prompt + that section
     RT.batches(want, size)            -> [{k, n, from, to}]
     RT.batchState(batches, missing)   -> {done: [k…], next: batch|null, line}
     RT.nextMessage(batch) / RT.missingMessage(missingText)   the exact words for the chatbot
     RT.waiting(key, put, offer)       a page waiting for an answer shared to the app takes what was given to it
                                        (/__answers/?for=key): put(text, record) for each, then claims it; the
                                        answers given to nobody go to offer(list) (lib/answers.py) */
(function () {
  'use strict';
  if (window.ParsehRoundTrip) return;
  var RT = window.ParsehRoundTrip = {};

  RT.MESSAGE = 'Follow the instructions in the attached file.';
  RT.BATCH = 40;
  /* characters per part.  NOT MEASURED (docs/chatbot-round-trip.md section 6): conservative, to be replaced by what
     the apps take on an emulator (lane A) */
  RT.PRESETS = [
    {id: 'chatgpt', name: 'ChatGPT', chars: 15000},
    {id: 'claude', name: 'Claude', chars: 15000},
    {id: 'gemini', name: 'Gemini', chars: 10000},
    {id: 'browser', name: 'A chatbot in a browser', chars: 30000},
    {id: 'other', name: 'Other', chars: null}
  ];
  RT.OTHER_DEFAULT = 8000;
  var PKEY = 'parseh_chatbot', CKEY = 'parseh_chatbot_chars';
  function store(k, v) {
    try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) {}
    return null;
  }
  RT.preset = function () {
    var id = store(PKEY) || 'chatgpt';
    var p = RT.PRESETS.filter(function (x) { return x.id === id; })[0] || RT.PRESETS[0];
    var chars = p.chars || Math.max(1000, parseInt(store(CKEY), 10) || RT.OTHER_DEFAULT);
    return {id: p.id, name: p.name, chars: chars};
  };
  RT.setPreset = function (id, chars) {
    store(PKEY, id);
    if (chars) store(CKEY, String(Math.max(1000, Math.round(chars))));
    return RT.preset();
  };

  /* ---------------- the prompt as a file */
  RT.fileName = function (title) {
    var s = String(title || 'prompt').normalize ? String(title || 'prompt').normalize('NFKD') : String(title || 'prompt');
    s = s.replace(/[̀-ͯ]/g, '').replace(/[^A-Za-z0-9؀-ۿ֐-׿ऀ-ॿ぀-ヿ一-鿿가-힯-]+/g, '-')
      .replace(/^-+|-+$/g, '').slice(0, 50).toLowerCase();
    return 'parseh-prompt-' + (s || 'prompt') + '.md';
  };
  function app() { return window.ParsehApp || null; }
  RT.canSend = function () {
    var A = app();
    if (A && (A.shareFile || A.share)) return true;
    try {
      return !!(navigator.canShare && window.File && navigator.canShare({files: [new File(['x'], 'x.md', {type: 'text/plain'})]}));
    } catch (e) { return false; }
  };
  RT.download = function (text, name) {
    var blob = new Blob([text], {type: 'text/plain;charset=utf-8'});
    var B = window.ParsehBridge;
    if (B && B.save && app()) return B.save(name, 'text/plain', blob).then(function (r) { return {how: r.how || 'app', shared: false, saved: true}; });
    var url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url; a.download = name; a.hidden = true; a.setAttribute('data-app-bridged', '');
    (document.body || document.documentElement).appendChild(a);
    a.click();
    setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 30000);
    return Promise.resolve({how: 'download', shared: false, saved: true});
  };
  RT.sendFile = function (text, name, message) {
    var A = app();
    name = name || RT.fileName('');
    message = message == null ? RT.MESSAGE : message;
    if (A && A.shareFile) return Promise.resolve().then(function () { return A.shareFile(name, 'text/plain', text, message); })
      .then(function (r) { return {how: 'app', shared: r !== false && !(r && r.shared === false)}; });
    var B = window.ParsehBridge;
    if (A && A.share && B && B.share) return B.share(name, 'text/plain', text, message).then(function (r) { return {how: r.how, shared: !!r.shared}; });
    try {
      var f = new File([text], name, {type: 'text/plain'});
      if (navigator.canShare && navigator.canShare({files: [f]}))
        return navigator.share({files: [f], text: message}).then(function () { return {how: 'web', shared: true}; },
          function (e) {
            // a share the browser refused (the press was too long ago, the prompt was still being made): saved instead
            if (e && e.name === 'NotAllowedError') return RT.download(text, name);
            return {how: 'web', shared: false, cancelled: e && e.name === 'AbortError'};
          });
    } catch (e) {}
    return RT.download(text, name);
  };

  /* ---------------- honest copy and paste */
  function norm(t) { return String(t == null ? '' : t).replace(/\r\n?/g, '\n'); }
  function execCopy(text) {
    var ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0'; ta.style.top = '0';
    (document.body || document.documentElement).appendChild(ta); ta.select();
    var r = false; try { r = document.execCommand('copy'); } catch (e) {}
    ta.remove();
    return r;
  }
  function readBack(text) {
    var A = app();
    if (!(A && A.pasteText)) return Promise.resolve({ok: true});
    return Promise.resolve().then(function () { return A.pasteText(); }).then(function (t) {
      var got = norm(t), want = norm(text);
      if (got === want) return {ok: true, checked: true};
      if (got.length < want.length && want.indexOf(got.slice(0, 200)) === 0)
        return {ok: false, cut: true, got: got.length, of: want.length};
      return {ok: true};
    }, function () { return {ok: true}; });
  }
  RT.copy = function (text) {
    text = String(text == null ? '' : text);
    var A = app();
    if (A && A.copyText) return Promise.resolve().then(function () { return A.copyText(text); })
      .then(function (r) { return r === false ? {ok: false} : readBack(text); }, function () { return {ok: false}; });
    if (navigator.clipboard && navigator.clipboard.writeText)
      return navigator.clipboard.writeText(text).then(function () { return {ok: true}; },
        function () { return {ok: execCopy(text)}; });
    return Promise.resolve({ok: execCopy(text)});
  };
  RT.cutLine = function (r) {
    return 'Only ' + (r.got || 0).toLocaleString() + ' of ' + (r.of || 0).toLocaleString() +
      ' characters reached the clipboard: send the prompt as a file, or choose smaller parts.';
  };
  RT.paste = function () {
    var A = app();
    if (A && A.pasteText) return Promise.resolve().then(function () { return A.pasteText(); })
      .then(function (t) { return t ? norm(t) : null; }, function () { return null; });
    if (navigator.clipboard && navigator.clipboard.readText)
      return navigator.clipboard.readText().then(function (t) { return t ? norm(t) : null; }, function () { return null; });
    return Promise.resolve(null);
  };

  /* ---------------- the answer from a file */
  RT.ACCEPT = '.json,.txt,.md,application/json,text/plain,text/markdown';
  RT.chooseFile = function (accept) {
    accept = accept || RT.ACCEPT;
    var B = window.ParsehBridge;
    var pick = B && B.pickFile ? B.pickFile(accept, false) : new Promise(function (resolve) {
      var inp = document.createElement('input'), done = false;
      inp.type = 'file'; inp.accept = accept; inp.style.cssText = 'position:fixed;left:-9999px;top:0';
      function fin(l) { if (done) return; done = true; inp.remove(); resolve(l); }
      inp.addEventListener('change', function () { fin(Array.prototype.slice.call(inp.files || [])); });
      inp.addEventListener('cancel', function () { fin([]); });
      (document.body || document.documentElement).appendChild(inp);
      inp.click();
    });
    return Promise.resolve(pick).then(function (l) {
      var f = l && l[0];
      if (!f) return null;
      return f.text().then(function (t) { return {name: f.name || 'answer', text: norm(t).replace(/^﻿/, ''), bytes: f.size}; });
    });
  };
  RT.drop = function (el, onText) {
    if (!el || el.dataset.rtDrop) return;
    el.dataset.rtDrop = '1';
    var on = function (e) { e.preventDefault(); el.classList.add('rt-over'); };
    el.addEventListener('dragover', on);
    el.addEventListener('dragenter', on);
    el.addEventListener('dragleave', function () { el.classList.remove('rt-over'); });
    el.addEventListener('drop', function (e) {
      el.classList.remove('rt-over');
      var dt = e.dataTransfer;
      if (!dt) return;
      var f = dt.files && dt.files[0];
      if (f) {
        e.preventDefault();
        f.text().then(function (t) { onText(norm(t).replace(/^﻿/, ''), f.name); });
        return;
      }
      var t = dt.getData && dt.getData('text/plain');
      if (t) { e.preventDefault(); onText(norm(t), ''); }
    });
  };
  function fenced(piece) {
    var t = norm(piece).replace(/^﻿/, '').trim();
    if (!t) return '';
    if (t.indexOf('```') < 0) {
      try { JSON.parse(t); return '```json\n' + t + '\n```'; } catch (e) {}
    }
    return t;
  }
  RT.addTo = function (box, piece) {
    var b = norm(box).replace(/\s+$/, ''), p = fenced(piece);
    if (!p) return norm(box);
    if (b && b.indexOf('```') < 0) b = fenced(b);    // what was there before, as a block too
    return (b ? b + '\n\n' : '') + p + '\n';
  };
  RT.looksCut = function (text) {
    var t = norm(text);
    var fences = t.match(/^[ \t]{0,3}```/mg) || [];
    var lastI = function (s) { var m = s.match(/"i"\s*:\s*(\d+)/g); return m ? m[m.length - 1].replace(/\D+/g, '') : ''; };
    if (fences.length % 2) {
      var tail = t.slice(t.lastIndexOf('```')), i = lastI(tail);
      return 'The text ends in the middle of a ```json block' + (i ? ', after caption [' + i + ']' : '') +
        ': it arrived cut. Ask the chatbot for the rest' + (i ? ' from caption [' + (+i + 1) + ']' : '') + ', or send the answer as a file.';
    }
    var re = /^[ \t]{0,3}```[ \t]*json[^\n]*\n([\s\S]*?)```/mg, m, k = 0;
    while ((m = re.exec(t))) {
      k++;
      try { JSON.parse(m[1]); } catch (e) {
        var j = lastI(m[1]);
        return 'Block ' + k + ' is not valid JSON' + (j ? ' after caption [' + j + ']' : '') + ': it may have arrived cut.';
      }
    }
    if (!fences.length) {
      var s = t.trim();
      if (/^[\[{]/.test(s)) { try { JSON.parse(s); } catch (e) {
        var j2 = lastI(s);
        return 'The JSON does not end where it should' + (j2 ? ' (its last caption is [' + j2 + '])' : '') + ': it arrived cut.';
      } }
    }
    return null;
  };

  /* ---------------- parts: cut between captions, never inside one */
  var CAP = /^\[(\d+)\]\s/, BREAK = /^(\[\d+\]\s|\(plain|— chapter)/, FENCE = /^[ \t]{0,3}```/;
  RT.parts = function (text, max) {
    text = norm(text);
    max = Math.max(1500, max || RT.preset().chars);
    var room = max - 420;                          // the part's head and its last line
    if (text.length <= max) return [{text: text, k: 1, n: 1, from: null, to: null}];
    // the units: lists of lines, cut only where a part may end
    var lines = text.split('\n'), units = [], cur = null, inF = false, opener = '';
    function start(fenceOpen) { cur = {lines: [], open: fenceOpen}; units.push(cur); }
    start('');
    lines.forEach(function (ln, idx) {
      var isF = FENCE.test(ln);
      if (isF && !inF) {                           // a fence opens: a unit begins with it and its first caption
        if (cur.lines.length) start('');
        cur.lines.push(ln); cur.opened = true; inF = true; opener = ln.trim();
        return;
      }
      if (isF && inF) {                            // it closes, with the last caption
        inF = false;
        cur.lines.push(ln);
        start('');
        return;
      }
      if (inF) {
        if (BREAK.test(ln) && cur.lines.length && !cur.opened) start(opener);
        cur.opened = false;
        cur.lines.push(ln);
        return;
      }
      cur.lines.push(ln);
      if (!ln.trim() && idx < lines.length - 1) start('');
    });
    units = units.filter(function (u) { return u.lines.length; });
    // a unit longer than a part: cut at its lines, then inside a line
    var flat = [];
    units.forEach(function (u) {
      var t = u.lines.join('\n');
      if (t.length <= room - 200) { flat.push({text: t, open: u.open}); return; }
      var piece = '';
      u.lines.forEach(function (ln) {
        while (ln.length > room - 200) { if (piece) { flat.push({text: piece, open: u.open}); piece = ''; } flat.push({text: ln.slice(0, room - 200), open: u.open}); ln = ln.slice(room - 200); }
        if (piece && (piece + '\n' + ln).length > room - 200) { flat.push({text: piece, open: u.open}); piece = ''; }
        piece = piece ? piece + '\n' + ln : ln;
      });
      if (piece) flat.push({text: piece, open: u.open});
    });
    // packed greedily; a cut inside a fence closes it, and the next part opens it again
    var packs = [], p = null;
    flat.forEach(function (u) {
      var add = (p && p.text ? '\n' : '') + u.text;
      if (p && p.text && (p.text + add).length + (u.open ? 4 : 0) > room) {
        if (u.open) p.text += '\n```';
        p = null;
      }
      if (!p) {
        p = {text: u.open ? '(Continued from the part before.)\n' + u.open + '\n' : ''};
        packs.push(p);
        add = u.text;
      }
      p.text += add;
    });
    var n = packs.length;
    return packs.map(function (q, i) {
      var caps = (q.text.match(/^\[(\d+)\]\s/mg) || []).map(function (s) { return +s.replace(/\D+/g, ''); });
      var from = caps.length ? caps[0] : null, to = caps.length ? caps[caps.length - 1] : null;
      var holds = from == null ? '' : ' — captions [' + from + ']–[' + to + ']';
      var head = '[Part ' + (i + 1) + ' of ' + n + holds + '. ' + (i < n - 1 ?
        'Wait for the rest: answer only “OK, part ' + (i + 1) + '” until part ' + n + ' of ' + n + ' arrives.' :
        'The last part: now follow the instructions.') + ']';
      if (i === 0) head += '\n[This prompt comes in ' + n + ' parts. Each ends with the line “[End of part k of ' + n +
        ']”; if a part does not end with it, it was cut on the way: say so, and ask for that part again.]';
      return {text: head + '\n\n' + q.text.replace(/\s+$/, '') + '\n\n[End of part ' + (i + 1) + ' of ' + n + ']',
              k: i + 1, n: n, from: from, to: to};
    });
  };

  /* ---------------- how the answer comes back: the prompt's closing section */
  RT.batches = function (want, size) {
    size = size || RT.BATCH;
    var out = [], n = Math.max(1, Math.ceil((want || 0) / size));
    for (var k = 0; k < n; k++) out.push({k: k + 1, n: n, from: k * size, to: Math.min(want, (k + 1) * size) - 1});
    return out;
  };
  function rng(b) { return '[' + b.from + ']–[' + b.to + ']'; }
  RT.wayText = function (o) {
    o = o || {};
    if (o.back === 'batches') {
      var bs = RT.batches(o.want, o.size), list = bs.map(function (b) { return 'batch ' + b.k + ' = captions ' + rng(b); });
      return '## How to send your answer: in ' + bs.length + ' batches\n\n' +
        'This overrides what is said above about one answer in one message. Answer in ' + bs.length + ' batches of up to ' +
        (o.size || RT.BATCH) + ' captions, ONE BATCH PER MESSAGE: ' + list.join('; ') + '.\n\n' +
        '- Begin each message with the line `Batch k of ' + bs.length + ' — captions [a]–[b]`, then ONE ```json block: ' +
        'the first batch holds "video" and "captions", every other batch "captions" only.\n' +
        '- Every caption of the batch, complete, in order; never stop in the middle of a caption.\n' +
        '- After each batch STOP and wait. I will write "next" for the next batch, or name the captions to send again.\n';
    }
    if (o.back === 'file') {
      return '## How to send your answer: one file\n\n' +
        'This overrides what is said above about the fence. Put your WHOLE answer -- the JSON document described above, ' +
        'every ' + (o.unit || 'caption') + ', however long it is -- into ONE downloadable file named `parseh-answer.json` (UTF-8, the JSON ' +
        'alone, with no fence and no prose inside the file), and give me that file to download. Do not shorten it ' +
        'and do not stop half-way: the file is read by a program, and every caption must be in it.\n\n' +
        'If you cannot make a file to download, answer in ```json blocks in your messages instead, exactly as ' +
        'described above, continuing over as many messages as you need.\n';
    }
    return '';
  };
  RT.withWay = function (prompt, o) {
    var w = RT.wayText(o);
    return w ? String(prompt).replace(/\s+$/, '') + '\n\n' + w : String(prompt);
  };
  RT.batchState = function (bs, missing) {
    var miss = {};
    (missing || []).forEach(function (i) { miss[i] = 1; });
    var done = [], some = [], next = null;
    bs.forEach(function (b) {
      var got = 0;
      for (var i = b.from; i <= b.to; i++) if (!miss[i]) got++;
      if (got === b.to - b.from + 1) done.push(b);
      else if (got) some.push(b);
      else if (!next) next = b;
    });
    var last = done.length ? done[done.length - 1] : null;
    var line = !done.length && !some.length ? 'No batch received yet.' :
      (last ? 'Batch ' + last.k + ' of ' + bs.length + ' received — captions ' + rng(last) + '. ' : '') +
      done.length + ' of ' + bs.length + ' batches complete' + (some.length ? ', ' + some.length + ' in part' : '') + '.';
    return {done: done, some: some, next: next, line: line};
  };
  RT.nextMessage = function (b) {
    return 'next — batch ' + b.k + ' of ' + b.n + ': captions ' + rng(b) + ', in one ```json block holding only "captions".';
  };
  RT.missingMessage = function (missingText) {
    return 'Some captions are missing from your answer. Send these again, complete, in one ```json block holding ' +
      'only "captions" (every one with its "i" and "start" as given): ' + missingText + '.';
  };

  RT.ranges = function (l) {
    var out = [], k = 0;
    l = (l || []).slice().sort(function (a, b) { return a - b; });
    while (k < l.length) { var j = k; while (j + 1 < l.length && l[j + 1] === l[j] + 1) j++; out.push(j === k ? '[' + l[k] + ']' : '[' + l[k] + ']–[' + l[j] + ']'); k = j + 1; }
    return out.join(', ');
  };
  /* WHAT THE ANSWER COVERS, said (youtube/lib/ytpages.answer_coverage's result `c`): the captions answered, a block
     that arrived cut, each batch's state, and the buttons that copy the exact message for the chatbot.
     o.back ('file' | 'batches'); o.button(label, text, id) -> an element that copies `text` (the page's own kind) */
  RT.drawCover = function (box, c, o) {
    box.hidden = false; box.innerHTML = '';
    var mk = function (tag, text, id, cls) { var e = document.createElement(tag); e.textContent = text; if (id) e.id = id; if (cls) e.className = cls; box.appendChild(e); return e; };
    box.classList.toggle('af-full', c.covered === c.want && !c.broken.length && !c.problems.length);
    var p = mk('p', '', 'ans-covered');
    var b = document.createElement('b'); b.textContent = c.covered + ' of ' + c.want + ' captions'; p.appendChild(b);
    p.appendChild(document.createTextNode(' answered' + (c.covered === c.want ? ' — complete.' : '.')));
    c.broken.forEach(function (x) { mk('p', x.error, '', 'af-cut rt-cut'); });
    c.problems.slice(0, 6).forEach(function (x) { mk('p', x, '', 'af-cut rt-cut'); });
    var row = document.createElement('div'); row.className = 'af-row rt-row';
    if (o.back === 'batches') {
      var bs = RT.batches(c.want), st = RT.batchState(bs, c.missing);
      mk('p', st.line, 'ans-batch');
      if (st.next) row.appendChild(o.button('Copy “next”', RT.nextMessage(st.next), 'copy-next'));
      var gaps = c.missing.filter(function (i) { return !st.next || i < st.next.from; });
      if (gaps.length) {
        mk('p', 'Missing in the batches received: ' + RT.ranges(gaps) + '.', 'ans-missing');
        row.appendChild(o.button('Copy “send the missing ones”', RT.missingMessage(RT.ranges(gaps)), 'copy-missing'));
      }
    } else if (c.missing.length && c.covered) {
      mk('p', 'Missing: ' + c.missing_text + '.', 'ans-missing');
      row.appendChild(o.button('Copy “send the missing ones”', RT.missingMessage(c.missing_text), 'copy-missing'));
    }
    if (row.childNodes.length) box.appendChild(row);
  };
  /* THE PARTS, on a page without the device kit (the computer's /youtube/add/): a <details> "copy it in parts" with
     the chatbot chosen and one button per part, each ticked only when its copy worked.  getText() -> the prompt */
  RT.partsBox = function (el, getText, o) {
    o = o || {};
    el.innerHTML = '';
    var det = document.createElement('details'); det.className = 'rt-parts';
    var sum = document.createElement('summary'); sum.textContent = 'or copy it in parts'; det.appendChild(sum);
    var lab = document.createElement('label'); lab.className = 'inline rt-chatbot'; lab.textContent = 'your chatbot ';
    var sel = document.createElement('select'); sel.className = 'rt-preset';
    RT.PRESETS.forEach(function (p) { var op = document.createElement('option'); op.value = p.id; op.textContent = p.name + (p.chars ? ' · ' + Math.round(p.chars / 1000) + 'k characters a part' : ''); sel.appendChild(op); });
    var num = document.createElement('input'); num.type = 'number'; num.min = '1000'; num.step = '1000'; num.className = 'tiny rt-chars';
    num.setAttribute('aria-label', 'characters per part');
    lab.appendChild(sel); lab.appendChild(num); det.appendChild(lab);
    var list = document.createElement('div'); list.className = 'rt-partlist'; det.appendChild(list);
    var say = document.createElement('div'); say.className = 'rt-say'; say.setAttribute('aria-live', 'polite'); det.appendChild(say);
    el.appendChild(det);
    function draw() {
      var pr = RT.preset(), text = getText() || '';
      sel.value = pr.id; num.hidden = pr.id !== 'other'; num.value = pr.chars;
      list.innerHTML = '';
      if (!text) { say.textContent = 'prepare the prompt first'; return; }
      say.textContent = '';
      RT.parts(text, pr.chars).forEach(function (p, i, all) {
        var b = document.createElement('button'); b.type = 'button'; b.className = (o.cls || '') + ' rt-part';
        b.textContent = (all.length > 1 ? 'copy part ' + (i + 1) + ' of ' + all.length : 'copy the prompt') + ' · ' +
          Math.round(p.text.length / 1000) + 'k' + (p.from != null ? ' · [' + p.from + ']–[' + p.to + ']' : '');
        b.addEventListener('click', function () {
          RT.copy(p.text).then(function (r) {
            b.classList.toggle('rt-copied', !!r.ok);
            b.setAttribute('aria-pressed', String(!!r.ok));
            say.textContent = r.ok ? 'part ' + (i + 1) + ' copied: paste it into the chatbot, then the next' :
              (r.cut ? RT.cutLine(r) : 'it could not be copied: send the prompt as a file instead');
          });
        });
        list.appendChild(b);
      });
    }
    sel.addEventListener('change', function () { RT.setPreset(sel.value, sel.value === 'other' ? +num.value || RT.OTHER_DEFAULT : 0); draw(); });
    num.addEventListener('change', function () { RT.setPreset('other', +num.value); draw(); });
    det.addEventListener('toggle', function () { if (det.open) draw(); });
    return {redraw: function () { if (det.open) draw(); }};
  };

  /* ---------------- an answer shared to the app, given to the page waiting for it (lib/answers.py) */
  function getJ(url, o) {
    return fetch(url, Object.assign({credentials: 'same-origin', cache: 'no-store'}, o || {}))
      .then(function (r) { return r.json().then(function (j) { return {status: r.status, body: j}; }); });
  }
  RT.isApp = function () { return document.documentElement.hasAttribute('data-app'); };
  var takers = {};
  RT.waiting = function (key, put, offer) {
    if (!RT.isApp() || !key) return Promise.resolve(0);
    if (takers[key]) { takers[key].put = put; takers[key].offer = offer; return takers[key].take(); }
    var me = takers[key] = {put: put, offer: offer, take: take};
    var busy = false;
    function take() {
      if (busy) return Promise.resolve(0);
      busy = true;
      return getJ('/__answers/?for=' + encodeURIComponent(key)).then(function (r) {
        var list = (r.body && r.body.answers) || [];
        var mine = list.filter(function (a) { return a.for === key; }), free = list.filter(function (a) { return !a.for; });
        var chain = Promise.resolve(0);
        mine.forEach(function (a) {
          chain = chain.then(function (n) {
            return getJ('/__answers/' + a.token).then(function (g) {
              if (g.status !== 200 || !g.body.ok) return n;
              return Promise.resolve(me.put(g.body.text, g.body)).then(function () {
                return getJ('/__answers/' + a.token + '/claim', {method: 'POST'}).then(function () { return n + 1; });
              });
            });
          });
        });
        return chain.then(function (n) {
          if (me.offer) me.offer(free);
          return n;
        });
      }, function () { return 0; }).then(function (n) {
        busy = false;
        try {
          var u = new URL(location.href);
          if (u.searchParams.has('answer')) { u.searchParams.delete('answer'); history.replaceState(history.state, '', u.pathname + u.search + u.hash); }
        } catch (e) {}
        return n;
      }, function () { busy = false; return 0; });
    }
    document.addEventListener('visibilitychange', function () { if (document.visibilityState === 'visible') take(); });
    return take();
  };
  /* one answer given to nobody, taken by this page ("Use it") */
  RT.useFree = function (token, key) {
    return getJ('/__answers/' + token).then(function (g) {
      if (g.status !== 200 || !g.body.ok) throw new Error((g.body && g.body.error) || 'That answer is not here any more.');
      return getJ('/__answers/' + token + '/claim', {method: 'POST'}).then(function () { return g.body; });
    });
  };
  RT.ago = function (at) {
    var s = Math.max(0, Math.round(Date.now() / 1000 - (at || 0)));
    return s < 60 ? 'just now' : s < 3600 ? Math.round(s / 60) + ' min ago' : Math.round(s / 3600) + ' h ago';
  };
})();

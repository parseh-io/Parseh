// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh — a YouTube video played in a YouTube tab beside Parseh, in Firefox on this computer (a0.8.3).

   With the Parseh link extension (extensions/parseh-link) the video plays on YouTube's own page, in a tab of
   its own, and this page stays the interface: the transcript, the glosses, the line that follows the video,
   a tap on a line, the pause on hover, the speed chip.  The extension is only a wire: it reads the YouTube
   tab's video and carries out play, pause, a jump and a speed.

   WHEN: a YouTube video (CFG.id, not CFG.local, no film of this machine), Firefox, a loopback address
   (localhost, 127.0.0.1, [::1]), not the app mode, and the extension has said it is here (its hello) with its
   access to YouTube's pages.  Then this is the default, and the gear's "YouTube videos play: in a YouTube tab
   / here" (kept as yt_play_in, as the page keeps its other choices) can say otherwise.

   THEN NO PLAYER OF YOUTUBE'S IS LOADED HERE: no IFrame API, no frame.  youtube/lib/player.js makes its player
   with this file's Player in place of YT.Player -- a lib/ytbridge.js handle whose commands go to the
   extension and whose state comes from its reports -- and draws in the player's box a small panel:
   "Play on YouTube ↗" (a plain link, the person's own click, at the place the page is at) and the line to put
   the tabs side by side; once linked, where the video is and "Play here instead"; when the link is lost, why,
   "Open it again" and "Play here instead".  Nothing here ever starts the embedded player by itself.

   A JOB THAT NEEDS THE VIDEO'S SOUND OR PICTURE IN THIS TAB (a card's sound, a card's frame, the waveform)
   borrows an embedded player for the job alone: lend() pauses the YouTube tab, puts YouTube's player in the
   box (youtube/lib/tabcapture.js's embed, as the recordings do), and done() takes it away again; the YouTube
   tab is left where it was and is never recorded.

     ParsehYtLink.possible()           this page could play its video in a YouTube tab (all but the hello)
     ParsehYtLink.likely()             ...and the last video did, so the panel is drawn before the hello
     ParsehYtLink.start({embed, tab})  decides, once: calls tab() (and draws the panel) or embed()
     ParsehYtLink.on()                 the video plays in a YouTube tab
     ParsehYtLink.Player               YT.Player's constructor, backed by the extension
     ParsehYtLink.lend()               -> Promise<{player, done()}>: an embedded player for one job
     ParsehYtLink.gearRows()           the rows the gear's Playback group gets
     ParsehYtLink.offer()              {href, label} of the install (or update) link, or null
     ParsehYtLink.onHello(fn)          fn() each time the extension says hello
     ParsehYtLink.announced()          {version, access} the extension said, or null */
(function () {
  'use strict';
  if (window.ParsehYtLink) return;
  var html = document.documentElement;
  var KEY = 'yt_play_in';          // 'tab' | 'here'
  var SEEN = 'yt_link_seen';       // the extension has said hello on this browser before: wait longer for it
  var LAST = 'yt_link_tab';        // '1': the last video here went to a YouTube tab, so the next is drawn so at once
  var LOOPBACK = ['localhost', '127.0.0.1', '[::1]'];
  var PROTOCOL = 1;

  function cfg() { return window.YTFRANK || {}; }
  function store(k, v) {
    try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) {}
    return null;
  }
  function firefox() {
    var ua = navigator.userAgent || '';
    return /\bFirefox\//.test(ua) && !/Android|Mobile/.test(ua);
  }
  function loopback() { return LOOPBACK.indexOf(location.hostname) >= 0; }
  function appMode() {
    return html.hasAttribute('data-app') || !!window.ParsehApp ||
           /(?:^|;\s*)parseh_app=[a-z0-9]/.test(document.cookie || '');
  }
  // everything but the hello: the browser, the address and the mode (the video is asked by possible())
  function placeOk() { return firefox() && loopback() && !appMode(); }

  /* ---- the extension's hello, asked as early as this script runs ---- */
  var hello = null, helloFns = [], fns = [], heard = [];
  function toExt(m) { m.to = 'parseh-link'; window.postMessage(m, location.origin); }
  window.addEventListener('message', function (e) {
    if (e.source !== window || e.origin !== location.origin) return;
    var d = e.data;
    if (!d || typeof d !== 'object' || d.from !== 'parseh-link') return;
    if (d.kind === 'hello') {
      if (d.v !== PROTOCOL) return;
      hello = {version: String(d.version || ''), access: d.access !== false};
      store(SEEN, hello.version);
      helloFns.splice(0).forEach(function (f) { f(); });
      heard.forEach(function (f) { try { f(); } catch (x) {} });
      return;
    }
    fns.forEach(function (f) { try { f(d); } catch (x) {} });
  });
  if (placeOk()) toExt({kind: 'ask'});

  function choice() { return store(KEY) === 'here' ? 'here' : 'tab'; }
  function possible() {
    var c = cfg();
    return placeOk() && !!c.id && !c.local && !c.media;
  }

  /* ---- the panel and the wire ---- */
  var mode = 'undecided', ctl = null, box = null, ui = {}, link = 'none', why = '', adOn = false, refused = false;
  var opening = false;           // "Play on YouTube" pressed, and the tab has not answered yet
  var lastRate = null, lent = null;

  function fmt(t) {
    t = Math.max(0, Math.floor(t || 0));
    var h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60;
    return (h ? h + ':' + (m < 10 ? '0' : '') : '') + m + ':' + (s < 10 ? '0' : '') + s;
  }
  function watchUrl() {
    var t = ctl ? Math.floor(ctl.handle.getCurrentTime() || 0) : 0;
    return 'https://www.youtube.com/watch?v=' + encodeURIComponent(cfg().id) + (t > 0 ? '&t=' + t + 's' : '');
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  function build(node) {
    if (box) return paint();       // drawn before the extension answered (start)
    box = node || document.getElementById('yt');
    if (!box) return;
    box.classList.add('ytl');
    box.setAttribute('role', 'group');
    box.setAttribute('aria-label', 'the video plays in a YouTube tab');
    ui.say = el('p', 'ytl-say');
    ui.say.setAttribute('aria-live', 'polite');
    ui.acts = el('p', 'ytl-acts');
    ui.open = el('a', 'ytl-open', 'Play on YouTube ↗');
    ui.open.target = '_blank';
    ui.open.rel = 'noreferrer';
    ui.open.href = watchUrl();
    // the place the page is at, read as the link is followed (a browser opens a tab on a click only)
    ['mousedown', 'focus', 'click'].forEach(function (n) {
      ui.open.addEventListener(n, function () { ui.open.href = watchUrl(); });
    });
    // AND THE PRESS IS SEEN (a0.8.3 review): the panel stood as it was until the tab answered, as if nothing had
    // happened.  From the press until the link (or a loss), it says what it is waiting for
    ui.open.addEventListener('click', function () { if (link !== 'linked') { opening = true; paint(); } });
    ui.here = el('button', 'ytl-here', 'Play here instead');
    ui.here.type = 'button';
    ui.here.addEventListener('click', function () { playHere(); });
    ui.acts.appendChild(ui.open);
    ui.acts.appendChild(document.createTextNode(' '));
    ui.acts.appendChild(ui.here);
    ui.hint = el('p', 'ytl-hint', 'Put the two tabs side by side — Firefox’s split view, or two windows — and ' +
                 'Parseh follows the video: the transcript, the glosses and the line being said stay here.');
    box.appendChild(ui.say);
    box.appendChild(ui.acts);
    box.appendChild(ui.hint);
    paint();
  }
  var STATE_WORDS = {'-1': 'not started', 0: 'ended', 1: 'playing', 2: 'paused', 3: 'loading', 5: 'ready'};
  function paint() {
    if (!box) return;
    var linked = link === 'linked';
    box.setAttribute('data-link', link);
    var say = '';
    if (linked) {
      var h = ctl.handle;
      say = adOn ? 'An ad is playing on YouTube'
        : refused ? 'Press play on YouTube once'
        : 'Linked to YouTube · ' + fmt(h.getCurrentTime()) + (h.getDuration() ? ' / ' + fmt(h.getDuration()) : '') +
          ' · ' + (STATE_WORDS[h.getPlayerState()] || '');
    } else if (opening) {
      say = 'Opened on YouTube — waiting for that tab to answer…';
    } else if (link === 'lost') {
      say = why === 'moved' ? 'The YouTube tab went to another video, so Parseh no longer follows it.'
                            : 'The YouTube tab was closed, so Parseh no longer follows it.';
    }
    if (ui.say.textContent !== say) ui.say.textContent = say;
    ui.say.hidden = !say;
    ui.open.hidden = linked;
    // the tab that went to another video is still open: what is offered is this video on YouTube, not "again"
    ui.open.textContent = link === 'lost' ? (why === 'moved' ? 'Open this video on YouTube ↗' : 'Open it again ↗')
                                          : 'Play on YouTube ↗';
    ui.hint.hidden = linked;
  }
  function onMessage(d) {
    if (mode !== 'tab' || !ctl) return;
    if (d.kind === 'linked' || d.kind === 'lost') opening = false;
    if (d.kind === 'linked') {
      link = 'linked'; why = ''; refused = false;
      // the tab never saw what was asked of it before: the speed this page wants goes to it now
      ctl.forget();
      if (lastRate !== null) send({cmd: 'rate', r: lastRate}, true);
    } else if (d.kind === 'lost') {
      link = 'lost'; why = d.why === 'moved' ? 'moved' : 'closed'; adOn = false; refused = false;
      // the video is nowhere now: the page holds it paused where it was
      ctl.push({state: 2});
    } else if (d.kind === 'refused') {
      refused = true;
    } else if (d.kind === 'state' && d.s) {
      var s = d.s;
      adOn = s.ad === true;
      var st = {unstarted: -1, playing: 1, paused: 2, buffering: 3, ended: 0}[s.st];
      if (st === 1) refused = false;
      ctl.push({t: adOn ? undefined : s.t, d: adOn ? undefined : s.d, rate: adOn ? undefined : s.rate,
                // an ad is YouTube's: the page waits for it, as for a video loading
                state: adOn ? 3 : st, ack: s.ack});
    }
    paint();
  }
  // a command for the YouTube tab; `again`: one the page sends of its own accord (not counted by the handle)
  function send(c, again) {
    if (c.cmd === 'rate') lastRate = c.r;
    if (c.cmd !== 'play' && c.cmd !== 'pause' && c.cmd !== 'seek' && c.cmd !== 'rate') return;  // volume, mute: the tab's own
    if (again) c.seq = ctl ? ctl.seq() : 0;
    toExt({kind: 'cmd', c: c});
  }

  var Player = window.ParsehYTBridge ? window.ParsehYTBridge.Player(function (c, node) {
    ctl = c;
    c.wire.send = function (cmd) { send(cmd); };
    fns.push(onMessage);
    build(node);
    toExt({kind: 'want', video: cfg().id});
    setInterval(paint, 500);
    // ready at once: the page can be moved about before the tab is there, and "Play on YouTube" opens it there
    var m = /^#t=(\d+(?:\.\d+)?)$/.exec(location.hash || '');
    if (m) c.push({t: parseFloat(m[1])});
    // its length as video.json has it, until the tab reports YouTube's own
    if (cfg().duration_s > 0) c.push({d: cfg().duration_s});
    c.ready();
  }) : null;

  // THE PANEL FROM THE FIRST FRAME (a0.8.8), where the last video went to a YouTube tab: drawn at the extension's
  // answer it took the picture's place, and the text jumped up.  No answer, and the picture is back and this forgotten
  function likely() { return store(LAST) === '1' && !!Player && choice() === 'tab' && possible(); }
  function start(go) {
    var decided = false;
    function decide() {
      if (decided) return;
      decided = true;
      if (hello && hello.access && Player && choice() === 'tab' && possible()) {
        mode = 'tab';
        store(LAST, '1');
        html.classList.add('ytl-tab');
        go.tab();
      } else {
        mode = 'here';
        store(LAST, '');
        html.classList.remove('ytl-tab');
        if (box) { box.replaceWith(Object.assign(el('div'), {id: 'yt'})); box = null; }
        go.embed();
      }
    }
    if (!possible()) return decide();
    if (hello) return decide();
    if (likely()) { html.classList.add('ytl-tab'); build(); }
    helloFns.push(decide);
    // not here, or not yet: a browser it has spoken in before is given longer than one it never has
    setTimeout(decide, store(SEEN) ? 1500 : 400);
  }

  // the person's "here": the YouTube tab paused first, so that two never play at once, and the page drawn
  // again at the same place with YouTube's player in it
  function playHere() {
    var t = ctl ? ctl.handle.getCurrentTime() : 0;
    if (ctl && link === 'linked') send({cmd: 'pause', seq: ctl.seq()});
    store(KEY, 'here');
    toExt({kind: 'bye'});
    reloadAt(t);
  }
  function reloadAt(t) {
    setTimeout(function () {
      if (t > 0) history.replaceState(history.state, '', location.pathname + location.search + '#t=' + Math.floor(t));
      location.reload();
    }, 80);
  }
  function setChoice(v) {
    v = v === 'here' ? 'here' : 'tab';
    if (v === choice()) return;
    if (v === 'here' && mode === 'tab') return playHere();
    store(KEY, v);
    var t = 0;
    try { t = window.ParsehPlayer ? ParsehPlayer.time() : 0; } catch (e) {}
    // a video playing here is paused before the page goes to the YouTube tab
    try { if (window.ParsehPlayer) ParsehPlayer.pause(); } catch (e) {}
    reloadAt(t);
  }

  function lend() {
    if (mode !== 'tab' || !ctl) return Promise.resolve({player: null, done: function () {}});
    if (lent) return Promise.reject(new Error('a job is already using the video here'));
    var TC = window.ParsehTabCapture;
    if (!TC || !TC.embed) return Promise.reject(new Error('the tab capture (youtube/lib/tabcapture.js) did not load: reload the page'));
    if (link === 'linked') ctl.handle.pauseVideo();
    var vid = document.getElementById('vid');
    var holder = el('div', 'ytl-job');
    vid.appendChild(holder);
    html.classList.add('ytl-lent');
    lent = holder;
    function done() {
      if (lent !== holder) return;
      lent = null;
      try { if (holder.__player) holder.__player.destroy(); } catch (e) {}
      if (holder.parentNode) holder.parentNode.removeChild(holder);
      html.classList.remove('ytl-lent');
    }
    return TC.embed(holder, cfg().id, {}).then(function (p) {
      holder.__player = p;
      return {player: p, done: done};
    }, function (err) { done(); throw err; });
  }

  // the install (or update) link: Firefox, this computer, not the app, a signed file in this Parseh
  function newer(a, b) {
    var x = String(a).split('.'), y = String(b).split('.');
    for (var i = 0; i < Math.max(x.length, y.length); i++) {
      var p = parseInt(x[i] || '0', 10) || 0, q = parseInt(y[i] || '0', 10) || 0;
      if (p !== q) return p > q;
    }
    return false;
  }
  function offer() {
    var x = cfg().link_xpi;
    if (!placeOk() || !x || !x.url || !x.version) return null;
    if (!hello) return {href: x.url, label: 'Install the Parseh link extension', kind: 'install'};
    if (newer(x.version, hello.version)) return {href: x.url, label: 'Update the extension', kind: 'update'};
    return null;
  }

  function gearRows() {
    return [
      {id: 'ytwhere', kind: 'choice', kept: 'device', label: 'YouTube videos play',
       help: 'In a YouTube tab: the video plays on YouTube’s own page beside Parseh, linked by the Parseh link ' +
             'extension, and the transcript follows it. Here: in YouTube’s player inside this page.',
       // offered only where a YouTube tab can be had: without its access to YouTube's pages the video plays here
       // whatever was chosen, and the row said "in a YouTube tab" over a video playing here (a0.8.3 review) --
       // the note below says why instead
       when: function () { return !!hello && hello.access && possible(); },
       options: [{value: 'tab', label: 'in a YouTube tab'}, {value: 'here', label: 'here'}],
       get: function () { return mode === 'tab' ? 'tab' : mode === 'here' ? 'here' : choice(); },
       set: setChoice},
      {id: 'ytaccess', kind: 'note', label: 'Parseh link',
       text: 'The Parseh link extension may not read YouTube’s pages, so the video plays here. Open the ' +
             'extension’s page in Firefox’s Add-ons and allow it, then reload this page.',
       when: function () { return !!hello && !hello.access && possible(); }},
      {id: 'ytinstall', kind: 'link', label: function () { var o = offer(); return o ? o.label : ''; },
       help: 'Firefox on this computer can play a YouTube video on YouTube’s own page, in a tab beside Parseh, ' +
             'with the transcript following it. The Parseh link extension links the two tabs.',
       href: (cfg().link_xpi || {}).url || '/extensions/parseh-link.xpi',
       when: function () { return !!offer(); }}
    ];
  }

  window.ParsehYtLink = {
    possible: possible, likely: likely, start: start, Player: Player,
    on: function () { return mode === 'tab'; },
    lend: lend, offer: offer, gearRows: gearRows,
    // fn() at every hello, however late: what was offered while the extension had not spoken can be taken back
    onHello: function (fn) { heard.push(fn); },
    announced: function () { return hello ? {version: hello.version, access: hello.access} : null; },
    choice: choice, setChoice: setChoice,
    // the link's own state, for the tests and for whoever draws it elsewhere
    state: function () { return {mode: mode, link: link, why: why, ad: adOn, refused: refused}; }
  };
})();

// SPDX-License-Identifier: GPL-3.0-or-later
/* One in-memory snapshot drives each visible meter and the optional app notification. */
(function () {
  'use strict';
  // A dedicated worker can sleep on a change without holding up navigation. Only its initial
  // request reads immediately. When the page goes away the browser also closes the worker.
  if (typeof document === 'undefined') {
    self.onmessage = async function (event) {
      var appMode = event.data.app, after = null;
      for (;;) {
        try {
          var url = appMode ? '/__work' + (after ? '?after=' + encodeURIComponent(after) : '') : '/settings/api/devices/state';
          var options = appMode ? {} : {method: 'POST', headers: {'Content-Type':'application/json'},
            body: JSON.stringify({progress:true, after:after})};
          var r = await fetch(url, options);
          if (!r.ok) throw Error(r.status);
          var s = await r.json();
          if (!Array.isArray(s.work)) return;
          if (after !== s.cursor) self.postMessage(s);
          after = s.cursor;
          if (s.busy) await new Promise(function (done) { setTimeout(done, 150); });
        } catch (e) {
          await new Promise(function (done) { setTimeout(done, 2500); });
        }
      }
    };
    return;
  }
  var app = document.documentElement.hasAttribute('data-app');
  var hub = app && /^\/(index\.html)?$/.test(location.pathname);
  var devices = /^\/(m\/)?settings\/devices\/?$/.test(location.pathname);
  var native = app && window.ParsehApp && (ParsehApp.busy || ParsehApp.idle);
  if (!hub && !devices && !native) return;
  if (!app && !document.querySelector('.dv-page[data-may="1"]')) return;
  var lastAnnouncement = null, latest, worker, hubPartner, seen = new Set(), announced = new Set(), firstSaid = false;
  var hubLater = 0, hubShown = false, HUB_GRACE = 3000;
  // A page may go away while the shell is showing its work. Let the next page finish that announcement.
  var busyFlag = 'parseh.work.busy';
  try { if (native) lastAnnouncement = sessionStorage.getItem(busyFlag); } catch (_) {}

  function bytes(n) {
    if (n < 1024) return n + ' B';
    if (n < 1048576) return Math.round(n / 1024) + ' KiB';
    return (n / 1048576).toFixed(1) + ' MiB';
  }
  function words(w) {
    var phase = {scanning: 'Looking through this device’s shelf…', asking: 'Asking what changed…',
      receiving: 'Receiving', saving: 'Saving', sending: 'Sending', building: 'Building what arrived', job: 'Working on',
      // a0.7.5: one record from a sync's start to its end, so it says what it does between its steps too
      starting: 'Getting ready to sync…', applying: 'Saving', recovering: 'Finishing a sync cut off earlier…',
      'waiting for the other computer': 'Waiting for the other computer…',
      'waiting for the other device': 'Waiting for the other device…'};
    var line = phase[w.phase] || 'Syncing';
    if (w.title) line += ' ' + w.title;
    // a0.7.3 P4: work on this device says itself (its title is a sentence); a job names its stage
    if (w.phase === 'here') line = w.title || 'Working';
    if (w.stage && (w.phase === 'here' || w.phase === 'job')) line += ' · ' + w.stage;
    if (w.total) line += ' · ' + w.done + ' of ' + w.total;
    if (w.bytes_total) line += ' · ' + bytes(w.bytes_done) + ' of ' + bytes(w.bytes_total);
    if (w.resumed) line = 'Resuming where it stopped. ' + line;
    if (w.first) {
      var names = {book: 'book', video: 'video', doc: 'document', deck: 'exercise deck'};
      var counts = Object.keys(names).filter(function (k) { return w.counts && w.counts[k]; })
        .map(function (k) { var n = w.counts[k]; return n + ' ' + names[k] + (n === 1 ? '' : 's'); });
      // a0.8.1: a device that chooses brings only what is chosen (w.chosen, said by the exchange's first pull)
      line = (w.chosen ? 'The first sync brings what this device holds and what you chose' : 'The first sync brings everything this device keeps') +
             (counts.length ? ' (' + counts.join(', ') + ')' : '') + '. ' + line;
    }
    return line;
  }
  // A partner may move things both ways at once (a computer pulling from another while that one pulls
  // from it): each direction has its own meter; the last line goes in the receiving one.
  function direction(w) {
    return w.direction === 'sending' || w.direction === 'receiving' ? w.direction
      : (w.phase === 'sending' ? 'sending' : 'receiving');
  }
  function meter(host, w, last, way) {
    way = way || 'receiving';
    var box = host.querySelector('[data-sync-progress="' + way + '"]');
    if (!box && !w && !last) return;
    if (!box) {
      if (app && !window.Devkit) return;
      box = document.createElement('div');
      box.setAttribute('data-sync-progress', way);
      var other = host.querySelector('[data-sync-progress]');
      if (other && way === 'sending') other.after(box);
      else if (other) other.before(box);
      else if (hub) host.prepend(box); else host.appendChild(box);
      if (app) box.paint = Devkit.meter(box);
      else {
        var bar = document.createElement('progress'), line = document.createElement('div');
        line.setAttribute('role', 'status');
        box.append(bar, line);
        box.paint = function (done, total, text) {
          bar.max = total || 1;
          if (total) bar.value = done; else bar.removeAttribute('value');
          bar.setAttribute('aria-label', text);
          if (line.textContent !== text) line.textContent = text;
        };
      }
    }
    box.hidden = !w && !last;
    if (box.hidden) return;
    box.querySelector('progress').hidden = !w;
    box.paint(w ? w.bytes_done || (w.bytes_total ? 0 : under(w)) : 0,
              w ? w.bytes_total || w.total : 0, w ? words(w) : last);
  }
  // An item's record counts its place ("2 of 2"), not how many are finished: while it is under way with
  // no bytes measured yet, the bar shows the items before it -- never full for a book that has just begun.
  function under(w) {
    return /^(receiving|saving|applying|sending)$/.test(w.phase) && w.done > 0 ? w.done - 1 : w.done;
  }
  function draw(s) {
    // a0.7.5: a record that only waits (a session queued or waiting for the other side) gives way to one that
    // moves things, when both are there for one partner and direction
    var still = /^(starting|waiting for )/;
    var sync = s.work.filter(function (w) { return w.what === 'sync'; }).map(function (w, i) { return [w, i]; })
      .sort(function (a, b) { return (still.test(a[0].phase) - still.test(b[0].phase)) || a[1] - b[1]; })
      .map(function (p) { return p[0]; });
    // the device's first sync with a computer: notifications start to matter (a0.7.3 P4, docs/app.md)
    if (app && !firstSaid && sync.some(function (w) { return w.first; }) && window.ParsehBridge &&
        ParsehBridge.wantsNotifications) { firstSaid = true; ParsehBridge.wantsNotifications('sync'); }
    if (hub) {
      var door = document.querySelector('.hub-mobile');
      if (sync.length) hubPartner = sync[0].partner;
      // THE LAUNCH'S SYNC ON THE HUB (a0.8.0): every launch syncs, often in several short sessions, and the meter at
      // the top came and went between them, each time moving every door under a thumb, and stayed on as "0 received
      // · 0 sent · 0 waiting · 0 failed".  A sync that moved nothing leaves no line here, and between two sessions the
      // meter is left as it is for HUB_GRACE ms before it goes
      var last = (s.last || {})[hubPartner];
      if (/^0 received · (0 sent · )?0 waiting · 0 failed$/.test(last || '')) last = null;
      clearTimeout(hubLater);
      if (door && (sync[0] || !hubShown)) { meter(door, sync[0], last); hubShown = !!(sync[0] || last); }
      else if (door) hubLater = setTimeout(function () { meter(door, null, last); hubShown = !!last; }, HUB_GRACE);
    }
    if (devices) document.querySelectorAll('[data-partner]').forEach(function (row) {
      var id = row.getAttribute('data-partner'), mine = sync.filter(function (x) { return x.partner === id; });
      var got = mine.find(function (x) { return direction(x) === 'receiving'; }),
          sent = mine.find(function (x) { return direction(x) === 'sending'; });
      // the last line under a row is what moved ("3 received · 0 waiting"); a failure is the row's own status line
      // already, in words, never a second time here as the raw error (a0.8.3 phase 2, review-settings 20)
      var lastLine = (s.last || {})[id];
      if (lastLine && !/^\d+ (received|sent)\b/.test(lastLine)) lastLine = null;
      meter(row, got, got || sent ? null : lastLine, 'receiving');
      meter(row, sent, null, 'sending');
    });
    if (!app && !sync.length && seen.size && window.PARSEH_DEVICES_RELOAD) window.PARSEH_DEVICES_RELOAD();
    seen = new Set(sync.map(function (w) { return w.partner; }));
    if (native && window.ParsehBridge) announceWork(s.work);
  }
  function announceWork(work) {
    var current = new Set();
    function busy(w, key) {
      if (lastAnnouncement === null) {
        try { sessionStorage.setItem(busyFlag, '1'); } catch (_) {}
      }
      lastAnnouncement = key;
      Promise.resolve(ParsehBridge.busy(Object.assign({line: words(w)}, w))).catch(function () {});
    }
    work.forEach(function (w) {
      var key = JSON.stringify(w);
      current.add(key);
      if (!announced.has(key)) busy(w, key);
    });
    if (work.length && !current.has(lastAnnouncement)) {
      // The operation shown in the notification ended while another is still running.
      busy(work[0], JSON.stringify(work[0]));
    } else if (!work.length && lastAnnouncement !== null) {
      lastAnnouncement = null;
      try { sessionStorage.removeItem(busyFlag); } catch (_) {}
      Promise.resolve(ParsehBridge.idle()).catch(function () {});
    }
    announced = current;
  }
  function watch() {
    if (document.visibilityState === 'hidden') {
      if (worker) worker.terminate();
      worker = null;
      return;
    }
    if (worker) return;
    worker = new Worker('/lib/syncprogress.js');
    worker.onmessage = function (e) { latest = e.data; draw(latest); };
    worker.postMessage({app: app});
  }
  // Settings draws its partner cards asynchronously and redraws them after pairing.
  if (devices || hub) {
    var cards = new MutationObserver(function (changes) {
      if (latest && changes.some(function (c) { return Array.from(c.addedNodes).some(function (n) {
        return n.nodeType === 1 && (n.matches('[data-partner], .hub-mobile') || n.querySelector('[data-partner], .hub-mobile'));
      }); })) draw(latest);
    });
    cards.observe(document.documentElement, {childList:true, subtree:true});
  }
  document.addEventListener('visibilitychange', watch);
  window.addEventListener('pageshow', watch);
  window.addEventListener('pagehide', function () { if (worker) worker.terminate(); worker = null; });
  watch();
})();

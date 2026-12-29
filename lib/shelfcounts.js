// SPDX-License-Identifier: GPL-3.0-or-later
// Both hub layouts share one answer. The service worker keeps this door with
// the shelf pages, so it also answers when the computer is away.
(function () {
  var latest;
  var hub = !!document.querySelector('.hub');
  var url = hub ? '/__hub/counts' : '/books/__glossing';
  function tag(text, on) {
    var el = document.createElement('span');
    el.className = on ? 'tag on' : 'tag';
    el.textContent = text;
    return el;
  }
  // Each built card, and what stands for it on the page: an answer that says
  // its reader is gone (a cached one, perhaps) shows the "not built" card in
  // its place, and a fresher answer that says it is built puts it back, with
  // no reload. A shelf drawn anew (parseh:shell-filled) brings its own cards.
  var cards = {};
  function books() {
    document.querySelectorAll('[data-reader-tags]').forEach(function (slot) {
      var card = slot.closest('a');
      if (card) cards[slot.dataset.readerTags] = {card: card, shown: card};
    });
    Object.keys(cards).forEach(function (key) {
      var held = cards[key];
      if (!held.shown.isConnected) { delete cards[key]; return; }
      var reader = latest.readers && latest.readers[key], gloss = (latest.books || {})[key];
      if (!reader) return;
      if (reader.unbuilt) {
        var replacement = document.createElement('template');
        replacement.innerHTML = reader.unbuilt;
        var off = replacement.content.firstElementChild;
        if (!off) return;
        held.shown.replaceWith(off);
        held.shown = off;
        return;
      }
      var card = held.card, slot = card.querySelector('[data-reader-tags]');
      if (held.shown !== card) { held.shown.replaceWith(card); held.shown = card; }
      if (!slot) return;
      card.dataset.subs = reader.subs;
      var chapter = tag(reader.chapters + (reader.chapters === 1 ? ' chapter' : ' chapters'));
      slot.replaceChildren(chapter);
      if (gloss && gloss[1]) {
        var t = tag((gloss[0] < gloss[1] ? gloss[0] + ' of ' : '') + gloss[1] + ' chunks glossed', true);
        t.dataset.glossed = gloss.join('/');
        slot.append(t);
      }
      if (slot.dataset.narrated === '1') slot.append(tag('narrated · ' + reader.timed + '/' + reader.subs + ' timed', true));
    });
    document.dispatchEvent(new Event('parseh:book-counts'));
  }
  // WHAT THE LAST LAUNCH KNEW (a0.8.0, lib/lastknown.py): in the app mode the server writes the counts it last gave
  // into the page, and they are drawn at once, faded (data-last-known), until this launch's answer replaces them in
  // the same places
  var stale = false;
  function mark(slot) {
    if (stale) slot.dataset.lastKnown = ''; else delete slot.dataset.lastKnown;
    (slot.parts || []).forEach(function (node) {
      if (node.nodeType !== 1) return;
      if (stale) node.setAttribute('data-last-known', ''); else node.removeAttribute('data-last-known');
    });
  }
  function draw() {
    if (!latest) return;
    if (!hub) return books();
    document.querySelectorAll('template[data-hub-count]').forEach(function (slot) {
      var value = latest[slot.dataset.hubCount];
      if (typeof value !== 'string') return;
      if (slot.rendered === value) { mark(slot); return; }
      (slot.parts || []).forEach(function (node) { node.remove(); });
      var fragment = document.createElement('template');
      fragment.innerHTML = value;
      slot.parts = Array.from(fragment.content.childNodes);
      slot.rendered = value;
      mark(slot);
      slot.dataset.filled = '';
      var placeholder = slot.nextElementSibling;
      if (placeholder && placeholder.hasAttribute('data-count-placeholder')) placeholder.remove();
      slot.before(fragment.content);
    });
    if (window.Parseh) Parseh.lang.apply();
    document.dispatchEvent(new Event('parseh:counts'));
  }
  function refreshBackup() {
    var slot = document.querySelector('[data-settings-backup-pending]');
    if (!slot || slot.refreshing) return;
    slot.refreshing = true;
    // an answer that does not come is asked for again, for as long as the slot waits on the page
    var lost = function () { setTimeout(refreshBackup, 4000); };
    fetch('/m/settings/api/summary').then(function (r) { return r.ok ? r.json() : null; })
      .then(function (s) {
        if (!s || !s.ok || !s.backup) { lost(); return; }
        // the start's walk of the shelves still running (a0.7.3: the summary no longer waits for it): the slot stays
        // a placeholder, and is asked again once the walk has had time to end
        if (s.pending) { setTimeout(refreshBackup, 2000); return; }
        slot.classList.toggle('app-warn', s.backup.warn);
        if (s.backup.warn) {
          slot.removeAttribute('aria-hidden');
          slot.removeAttribute('data-count-placeholder');
          slot.textContent = s.backup.said;
        } else {
          slot.dataset.countPlaceholder = slot.dataset.countPlaceholder || slot.textContent;
          slot.setAttribute('aria-hidden', 'true');
          slot.textContent = '';
        }
        slot.removeAttribute('data-settings-backup-pending');
      }).catch(lost).then(function () { slot.refreshing = false; });
  }
  var pending;
  function ask() {
    if (hub) refreshBackup();
    if (pending) return;
    pending = fetch(url).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j) { latest = j; stale = false; draw(); } }).catch(function () {})
      .then(function () { pending = null; });
  }
  document.addEventListener('parseh:shell-filled', function () { draw(); ask(); });
  window.addEventListener('pageshow', function (e) { if (e.persisted) ask(); });
  // A warmed browser can draw its last shelf immediately, even if today's
  // network takes time to answer. A newer response always wins this race.
  try {
    var known = hub && JSON.parse(document.getElementById('parseh-last-known').textContent)['hub-counts'];
    if (known && known.answer) { latest = known.answer; stale = true; draw(); }
  } catch (e) {}
  if (navigator.serviceWorker && navigator.serviceWorker.controller && window.caches) {
    caches.match(url).then(function (r) { return r && r.ok ? r.json() : null; })
      .then(function (j) { if (!latest && j) { latest = j; draw(); } }).catch(function () {});
  }
  ask();
})();

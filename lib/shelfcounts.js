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
  function books() {
    document.querySelectorAll('[data-reader-tags]').forEach(function (slot) {
      var key = slot.dataset.readerTags;
      var reader = latest.readers && latest.readers[key], gloss = latest.books[key];
      if (!reader) return;
      var card = slot.closest('a');
      if (!card) return;
      if (reader.unbuilt) {
        var replacement = document.createElement('template');
        replacement.innerHTML = reader.unbuilt;
        card.replaceWith(replacement.content);
        return;
      }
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
  function draw() {
    if (!latest) return;
    if (!hub) return books();
    document.querySelectorAll('template[data-hub-count]').forEach(function (slot) {
      var value = latest[slot.dataset.hubCount];
      if (typeof value !== 'string') return;
      if (slot.rendered === value) return;
      (slot.parts || []).forEach(function (node) { node.remove(); });
      var fragment = document.createElement('template');
      fragment.innerHTML = value;
      slot.parts = Array.from(fragment.content.childNodes);
      slot.rendered = value;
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
    fetch('/m/settings/api/summary').then(function (r) { return r.ok ? r.json() : null; })
      .then(function (s) {
        if (!s || !s.ok || !s.backup) return;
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
      }).catch(function () {}).then(function () { slot.refreshing = false; });
  }
  var pending;
  function ask() {
    if (hub) refreshBackup();
    if (pending) return;
    pending = fetch(url).then(function (r) { return r.ok ? r.json() : null; })
      .then(function (j) { if (j) { latest = j; draw(); } }).catch(function () {})
      .then(function () { pending = null; });
  }
  document.addEventListener('parseh:shell-filled', function () { draw(); ask(); });
  window.addEventListener('pageshow', function (e) { if (e.persisted) ask(); });
  // A warmed browser can draw its last shelf immediately, even if today's
  // network takes time to answer. A newer response always wins this race.
  if (navigator.serviceWorker && navigator.serviceWorker.controller && window.caches) {
    caches.match(url).then(function (r) { return r && r.ok ? r.json() : null; })
      .then(function (j) { if (!latest && j) { latest = j; draw(); } }).catch(function () {});
  }
  ask();
})();

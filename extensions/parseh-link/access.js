// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- its own page (the add-on's Preferences, and the page the background opens when YouTube's
   access is missing): says whether the extension may read YouTube's pages, and asks for it again with a
   press -- Firefox grants a site's access only on the person's own action. */
(function () {
  'use strict';
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var WANT = {origins: ['https://www.youtube.com/*', '*://localhost/*', '*://127.0.0.1/*', '*://[::1]/*']};
  var state = document.getElementById('state'), grant = document.getElementById('grant');
  function paint() {
    api.permissions.contains(WANT).then(function (ok) {
      state.className = ok ? 'ok' : 'no';
      state.textContent = ok
        ? 'It may read YouTube’s pages and Parseh’s pages on this computer: nothing to do.'
        : 'It may not read YouTube’s pages or Parseh’s pages on this computer, so it cannot link them. ' +
          'Allow it below, then reload Parseh’s video page.';
      grant.hidden = ok;
    });
  }
  grant.addEventListener('click', function () {
    api.permissions.request(WANT).then(paint, paint);
  });
  if (api.permissions.onAdded) api.permissions.onAdded.addListener(paint);
  if (api.permissions.onRemoved) api.permissions.onRemoved.addListener(paint);
  paint();
})();

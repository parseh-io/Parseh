// SPDX-License-Identifier: GPL-3.0-or-later
/* Parseh link -- its own page (the add-on's Preferences, and the page the background opens when YouTube's
   access is missing): says whether the extension may read the pages it works with -- YouTube's and
   Parseh's for the video door, and (a0.8.7) the Dehkhoda dictionary's for the Dictionary door -- and asks
   for what is missing again with a press: Firefox grants a site's access only on the person's own action. */
(function () {
  'use strict';
  var api = typeof browser !== 'undefined' ? browser : chrome;
  var LINK = ['https://www.youtube.com/*', '*://localhost/*', '*://127.0.0.1/*', '*://[::1]/*'];
  var DICT = ['https://dehkhoda.ut.ac.ir/*'];
  var state = document.getElementById('state'), dict = document.getElementById('dict');
  var grant = document.getElementById('grant');
  function has(origins) {
    return api.permissions.contains({origins: origins}).catch(function () { return false; });
  }
  function paint() {
    Promise.all([has(LINK), has(DICT)]).then(function (ok) {
      state.className = ok[0] ? 'ok' : 'no';
      state.textContent = ok[0]
        ? 'It may read YouTube’s pages and Parseh’s pages on this computer: nothing to do.'
        : 'It may not read YouTube’s pages or Parseh’s pages on this computer, so it cannot link them. ' +
          'Allow it below, then reload Parseh’s video page.';
      dict.className = ok[1] ? 'ok' : 'no';
      dict.textContent = ok[1]
        ? 'It may read a Dehkhoda dictionary page that Parseh’s Dictionary door opens: nothing to do.'
        : 'It may not read Dehkhoda’s dictionary pages, so the Dictionary door cannot read a word from them. ' +
          'Allow it below, then reload the Dictionary door.';
      grant.hidden = ok[0] && ok[1];
    });
  }
  grant.addEventListener('click', function () {
    api.permissions.request({origins: LINK.concat(DICT)}).then(paint, paint);
  });
  if (api.permissions.onAdded) api.permissions.onAdded.addListener(paint);
  if (api.permissions.onRemoved) api.permissions.onRemoved.addListener(paint);
  paint();
})();

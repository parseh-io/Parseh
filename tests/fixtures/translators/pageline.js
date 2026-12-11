// SPDX-License-Identifier: GPL-3.0-or-later
/* The page-side adapter of the tests' made-up translator that runs in the page (pageline.py beside it): every
   line is answered, in the page, with the same fixed line.  Every call is written in window.__pagelineCalls. */
(function (root) {
  'use strict';
  var LINE = 'THE PAGE LINE OF THE MADE-UP TRANSLATOR';
  root.__pagelineCalls = root.__pagelineCalls || [];
  root.ParsehMT.engine('pageline', {
    translate: function (desc, texts) {
      root.__pagelineCalls.push((texts || []).slice());
      return Promise.resolve((texts || []).map(function (t) { return t ? LINE : ''; }));
    }
  });
})(this);

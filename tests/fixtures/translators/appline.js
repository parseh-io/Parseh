// SPDX-License-Identifier: GPL-3.0-or-later
/* The page-side adapter of the tests' made-up translator the app runs (appline.py beside it): the text goes to the
   app's translator (window.ParsehApp.translator, docs/app.md), which the launcher's stand-in answers. */
(function (root) {
  'use strict';
  var SPEC = {kind: 'marian'};
  root.ParsehMT.engine('appline', {
    translate: function (desc, texts) {
      var app = root.ParsehBridge && root.ParsehBridge.app ? root.ParsehBridge.app() : root.ParsehApp;
      if (!app || !app.translator) return Promise.reject(new Error('the app has no translator'));
      return app.translator.translate((desc.files || {}).model || '', SPEC, texts);
    }
  });
})(this);

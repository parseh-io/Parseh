// SPDX-License-Identifier: GPL-3.0-or-later
/* The page-side adapter of OPUS-MT's large models (lib/getopusmt.py): the Parseh app runs them, with ONNX Runtime's
 * Android library, and this file only hands it the sentences.
 *
 * lib/mt.js loads it (from /mt/api/adapter/opusmt.js) the first time a line is to be made by this translator, and
 * only where the page has the app's translator (`needs: "app"`: window.ParsehApp.translator, docs/app.md "The app's
 * translator"); the texts it gets are already sentences (`sentences`: lib/mt.js cut them through POST /mt/api/cut).
 * It asks the app exactly what docs/app.md says: load(model, spec) and translate(model, spec, texts), where `model`
 * is the model's folder relative to Parseh's home on the device (mt/opusmt/<folder>) and `spec` the facts of the
 * model's own meta.json (the descriptor's files, lib/getopusmt.py files()).  The files never cross the bridge.
 *
 * A failure of the app (its `code`: "memory", "files", "runtime") rejects with that code kept, so that the seam
 * writes it in the log and asks the next installed translator.
 */
(function (root) {
  'use strict';

  function app() {
    var a = root.ParsehBridge && root.ParsehBridge.app ? root.ParsehBridge.app() : root.ParsehApp;
    return a && a.translator ? a.translator : null;
  }

  function refused(err) {
    var e = new Error((err && err.message) || String(err || 'the app\'s translator failed'));
    e.code = (err && err.code) || 'runtime';
    return e;
  }

  function args(desc) {
    var f = desc.files || {};
    if (!f.model || !f.spec) throw refused({message: 'the model\'s folder or its facts are missing', code: 'files'});
    return f;
  }

  root.ParsehMT.engine('opusmt', {
    load: function (desc) {
      var t = app();
      if (!t) return Promise.reject(refused({message: 'the app has no translator', code: 'runtime'}));
      var f;
      try { f = args(desc); } catch (e) { return Promise.reject(e); }
      return Promise.resolve(t.load(f.model, f.spec)).catch(function (e) { throw refused(e); });
    },
    translate: function (desc, texts) {
      var t = app();
      if (!t) return Promise.reject(refused({message: 'the app has no translator', code: 'runtime'}));
      var f;
      try { f = args(desc); } catch (e) { return Promise.reject(e); }
      var list = (texts || []).map(function (x) { return String(x == null ? '' : x); });
      return Promise.resolve(t.translate(f.model, f.spec, list)).then(function (out) {
        if (!Array.isArray(out) || out.length !== list.length)
          throw refused({message: 'the app answered ' + (Array.isArray(out) ? out.length : 'no') +
                                  ' sentences for ' + list.length, code: 'runtime'});
        return out.map(function (x) { return String(x == null ? '' : x); });
      }, function (e) { throw refused(e); });
    }
  });
})(this);

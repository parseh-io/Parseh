// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LAUNCHER'S STAND-IN FOR THE APP'S BRIDGE, window.ParsehApp (docs/app.md, "The bridge").  Internal: under
   tests/, which no release carries.  tests/lib/applaunch.mjs injects it into every page before the page's own scripts
   (context.addInitScript), after a line that sets window.__parsehLauncherConfig = {deviceId, version, headless}.
   The bridge is defined in docs/app.md ("The bridge", lane 2B); this file follows it and is the only file that has
   to.  Pages never call ParsehApp directly: lib/appbridge.js (window.ParsehBridge) does, with a fallback for each
   call when it is absent, and defines window.ParsehPage (onBack, onResume, pushBack/popBack, setInsets,
   setKeyboard) -- which the launcher's Back and Resume below call as the app will.

   Every call goes to the launcher through one binding, window.__parsehLauncher(method, args) (context.exposeBinding),
   which answers a Promise and writes the call down (the panel's log).  What answers synchronously on Android
   (deviceId, version) answers synchronously here too; everything else answers a Promise.

     ParsehApp.scanCode()                       -> Promise<string|null>   a pasted payload, or the partner's own
                                                                          pairing payload (read off its page), or
                                                                          null when cancelled
     ParsehApp.pickFile(accept, multiple)       -> Promise<File[]>        the computer's file chooser (a window),
                                                                          or the files a suite queued (headless)
     ParsehApp.save(name, mime, bytes)          -> Promise<{saved, path}> written into downloads/ beside the tree
     ParsehApp.share(name, mime, bytes, text)   -> Promise<{shared, path}> the same, marked as shared
     ParsehApp.saveUrl(path, name)              -> Promise<{saved, path, name}> the server's own file at `path`,
                                                                          read by the launcher with the key and
                                                                          streamed into downloads/ (never as text);
                                                                          `name` '' = the server's own name
     ParsehApp.freeSpace()                      -> Promise<number>        bytes free on the device: what a suite
                                                                          set (dev.setFree), else 16 GB
     ParsehApp.notify(title, text, link)        -> Promise<{shown}>       shown in the launcher's panel
     ParsehApp.backgroundSync()                 -> Promise<"hourly-wifi"|"hourly-any"|"open-only">
     ParsehApp.setBackgroundSync(choice)        -> Promise<choice>        refused (rejects) for anything else
     ParsehApp.deviceId()                       -> string                 PARSEH_APP_DEVICE
     ParsehApp.version()                        -> "launcher"
     ParsehApp.translator                       the app's translator (docs/app.md, "The app's translator"), there
                                                ONLY when the test's config gives one: {table: {sentence: its
                                                translation}, fail: "" | "memory" | "files" | "runtime"}.  about,
                                                load, translate, unload answer from that table, in the page; a
                                                sentence not in it answers "[<model>] <sentence>"; `fail` makes
                                                load and translate reject with that code.  A `spec` without every
                                                key docs/app.md lists is refused.  Every call is written in
                                                window.__parsehTranslatorCalls: ['load', model, spec],
                                                ['translate', model, texts, spec], ['unload', model]

   `bytes` may be a Blob, an ArrayBuffer, a typed array, or a string (UTF-8 text). */
(function () {
  'use strict';
  if (window.ParsehApp) return;
  var cfg = window.__parsehLauncherConfig || {};
  function call(method, args) {
    if (typeof window.__parsehLauncher !== 'function')
      return Promise.reject(new Error('the launcher is not listening (no binding)'));
    return window.__parsehLauncher(method, args || []);
  }
  function b64(buf) {
    var u = new Uint8Array(buf), s = '', step = 0x8000;
    for (var i = 0; i < u.length; i += step) s += String.fromCharCode.apply(null, u.subarray(i, i + step));
    return btoa(s);
  }
  function toB64(bytes) {
    if (bytes == null) return Promise.resolve('');
    if (typeof bytes === 'string') return Promise.resolve(b64(new TextEncoder().encode(bytes)));
    if (bytes instanceof Blob) return bytes.arrayBuffer().then(b64);
    if (bytes instanceof ArrayBuffer) return Promise.resolve(b64(bytes));
    if (ArrayBuffer.isView(bytes)) return Promise.resolve(b64(bytes.buffer.slice(bytes.byteOffset,
                                                                                bytes.byteOffset + bytes.byteLength)));
    return Promise.reject(new Error('save/share take a Blob, an ArrayBuffer, a typed array or a string'));
  }
  function fromB64(name, type, data) {
    var s = atob(data), u = new Uint8Array(s.length);
    for (var i = 0; i < s.length; i++) u[i] = s.charCodeAt(i);
    return new File([u], name, {type: type || ''});
  }
  // the computer's own chooser, in a window: an <input type=file> clicked (the call comes from a tap, so the page
  // has the activation it needs); cancelled -> []
  function chooser(accept, multiple) {
    return new Promise(function (resolve) {
      var inp = document.createElement('input');
      inp.type = 'file';
      if (accept) inp.accept = Array.isArray(accept) ? accept.join(',') : String(accept);
      inp.multiple = !!multiple;
      inp.style.cssText = 'position:fixed;left:-9999px;top:0';
      var done = false;
      function finish(list) {
        if (done) return;
        done = true;
        inp.remove();
        resolve(list);
      }
      inp.addEventListener('change', function () { finish(Array.prototype.slice.call(inp.files || [])); });
      inp.addEventListener('cancel', function () { finish([]); });
      (document.body || document.documentElement).appendChild(inp);
      inp.click();
    });
  }
  var CHOICES = ['hourly-wifi', 'hourly-any', 'open-only'];
  function translatorOf(t) {
    var calls = window.__parsehTranslatorCalls = [], loaded = '';
    function refuse(code) {
      var e = new Error(code === 'memory' ? 'There is not enough free memory on this device to load the translator.'
                        : code === 'files' ? 'A file of the translator is missing or cannot be read.'
                        : 'The translator stopped.');
      e.code = code;
      return Promise.reject(e);
    }
    // THE SPEC AS docs/app.md DESCRIBES IT, every key there: a page that sends less is refused, as the app would
    var KEYS = ['kind', 'format', 'direction', 'encoder', 'decoder', 'decoder_form', 'source_spm', 'target_spm', 'vocab',
                'vocab_size', 'pad_id', 'eos_id', 'unk_id', 'decoder_start_id', 'bar_ids', 'target_token',
                'target_token_id', 'layers', 'heads', 'head_dim', 'd_model', 'max_len', 'max_ratio', 'max_extra',
                'beams', 'no_repeat_ngram'];
    function spec(s) {
      if (!s || typeof s !== 'object' || s.kind !== 'marian') return 'a model\'s spec has the kind "marian"';
      var missing = KEYS.filter(function (k) { return !(k in s); });
      if (missing.length) return 'a model\'s spec lacks ' + missing.join(', ');
      if (s.decoder_form !== 'merged') return 'the decoder is the merged one';
      if (!Array.isArray(s.bar_ids) || s.bar_ids.indexOf(s.pad_id) < 0) return 'the pad id is barred from the output';
      if (s.bar_ids.indexOf(s.unk_id) < 0) return 'the unknown id is barred from the output';
      if ((s.target_token === '') !== (s.target_token_id === null)) return 'a target token comes with its id';
      return null;
    }
    return Object.freeze({
      about: function () { calls.push(['about']); return Promise.resolve({engine: 'onnxruntime', version: 'launcher', kinds: ['marian']}); },
      load: function (model, s) {
        calls.push(['load', model, s]);
        if (spec(s)) return Promise.reject(new Error(spec(s)));
        if (t.fail) return refuse(t.fail);
        loaded = String(model);
        return Promise.resolve(true);
      },
      translate: function (model, s, texts) {
        calls.push(['translate', model, (texts || []).slice(), s]);
        if (spec(s)) return Promise.reject(new Error(spec(s)));
        if (!Array.isArray(texts)) return Promise.reject(new Error('texts is a list of strings'));
        if (t.fail) return refuse(t.fail);
        loaded = String(model);
        var table = t.table || {};
        return Promise.resolve(texts.map(function (x) {
          x = String(x || '');
          return !x ? '' : Object.prototype.hasOwnProperty.call(table, x) ? table[x] : '[' + model + '] ' + x;
        }));
      },
      unload: function () { calls.push(['unload', loaded]); loaded = ''; return Promise.resolve(); }
    });
  }
  var APP = {
    scanCode: function () { return call('scanCode', []); },
    pickFile: function (accept, multiple) {
      return call('pickFile', [accept || '', !!multiple]).then(function (got) {
        if (got && got.queued) return got.files.map(function (f) { return fromB64(f.name, f.type, f.data); });
        return chooser(accept, multiple).then(function (list) {
          call('pickFile:chosen', [list.map(function (f) { return {name: f.name, size: f.size, type: f.type}; })]);
          return list;
        });
      });
    },
    save: function (name, mime, bytes) {
      return toB64(bytes).then(function (d) { return call('save', [String(name || 'file'), String(mime || ''), d]); });
    },
    share: function (name, mime, bytes, text) {
      return toB64(bytes).then(function (d) {
        return call('share', [String(name || 'file'), String(mime || ''), d, text == null ? '' : String(text)]);
      });
    },
    saveUrl: function (path, name) {
      return call('saveUrl', [String(path || ''), name == null ? '' : String(name)]);
    },
    freeSpace: function () { return call('freeSpace', []); },
    network: function () { return call('network', []); },
    notify: function (title, text, link) {
      return call('notify', [String(title || ''), String(text || ''), link == null ? '' : String(link)]);
    },
    busy: function (work) { return call('busy', [work]); },
    idle: function () { return call('idle', []); },
    backgroundSync: function () { return call('backgroundSync', []); },
    setBackgroundSync: function (choice) {
      if (CHOICES.indexOf(choice) < 0)
        return Promise.reject(new Error('background sync is one of ' + CHOICES.join(', ')));
      return call('setBackgroundSync', [choice]);
    },
    deviceId: function () { call('deviceId', []); return String(cfg.deviceId || ''); },
    version: function () { call('version', []); return String(cfg.version || 'launcher'); }
  };
  if (cfg.translator) APP.translator = translatorOf(cfg.translator);
  window.ParsehApp = Object.freeze(APP);

  /* WHAT ANDROID DOES TO A PAGE THAT THE PANEL STANDS IN FOR (tests/lib/applaunch.mjs drives these): the app sent to the
     background and back -- document.visibilityState and visibilitychange as a WebView paused and resumed shows them,
     then ParsehPage.onResume() -- and the safe-area insets, where the browser cannot be told them. */
  var hidden = false;
  try {
    Object.defineProperty(document, 'visibilityState', {configurable: true,
      get: function () { return hidden ? 'hidden' : 'visible'; }});
    Object.defineProperty(document, 'hidden', {configurable: true, get: function () { return hidden; }});
  } catch (e) {}
  window.__parsehLauncherPage = {
    setHidden: function (h) {
      if (hidden === !!h) return 'unchanged';
      hidden = !!h;
      document.dispatchEvent(new Event('visibilitychange'));
      if (!hidden && window.ParsehPage && typeof window.ParsehPage.onResume === 'function') {
        try { window.ParsehPage.onResume(); return 'resumed: ParsehPage.onResume() called'; }
        catch (e) { return 'resumed: ParsehPage.onResume() threw ' + e.message; }
      }
      return hidden ? 'hidden' : 'resumed: no ParsehPage.onResume on this page';
    },
    back: function () {
      if (window.ParsehPage && typeof window.ParsehPage.onBack === 'function') {
        var took;
        try { took = window.ParsehPage.onBack(); } catch (e) { return 'ParsehPage.onBack() threw ' + e.message; }
        if (took) return 'ParsehPage.onBack() took it';
      }
      var can = window.navigation ? window.navigation.canGoBack : history.length > 1;
      if (can) { history.back(); return 'history.back()'; }
      return 'nothing to go back to: Android would close the app here';
    }
  };
})();

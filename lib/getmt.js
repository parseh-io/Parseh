// SPDX-License-Identifier: GPL-3.0-or-later
/* The page-side adapter of the first translator (lib/getmt.py): Mozilla's
 * models, run by bergamot-translator in a worker in this page.
 *
 * lib/mt.js is the seam every page translates through; it loads this file
 * (from /mt/api/adapter/mozilla.js, lib/translators.py's descriptor names it)
 * the first time a line is to be translated by this provider, and this file
 * registers the engine with it: ParsehMT.engine('bergamot', {translate}).
 *
 * WHAT IT IS.  A translation model -- one job, no prompt, no endpoint, no
 * key, no conversation, and the same answer every time for the same
 * sentence.  It runs as WebAssembly in a worker in this page, so the line
 * being translated never leaves the machine.  The engine is
 * bergamot-translator, the one Firefox's own translations feature uses; the
 * models are Mozilla's.  Both are downloaded by lib/getmt.py into mt/.
 *
 * THE MODEL IS LOADED ONCE AND KEPT.  It is about 20 MB, so it is fetched on
 * the first translation a reader asks for and not on the chance of one, and
 * the worker holds it for the life of the page.
 */
(function (root) {
  'use strict';

  var MT = {
    worker: null,
    seq: 0,
    waiting: {},
    loaded: {},          // "fa-en" -> Promise, so a pair is loaded once
    started: null        // the engine's own initialise, awaited once
  };

  function key(from, to) { return from + '-' + to; }

  /* The worker's protocol is {id, name, args} in and {id, result|error} out;
     everything below is one call of that. */
  function call(name, args, transfer) {
    if (!MT.worker) return Promise.reject(new Error('no engine'));
    var id = ++MT.seq;
    return new Promise(function (resolve, reject) {
      MT.waiting[id] = { resolve: resolve, reject: reject };
      MT.worker.postMessage({ id: id, name: name, args: args },
                            transfer || []);
    });
  }

  function reject(w, err) {
    var e = new Error((err && err.message) || 'the engine refused');
    e.name = (err && err.name) || 'Error';
    w.reject(e);
  }

  function start(engineBase) {
    if (MT.started) return MT.started;
    // The engine's own glue does importScripts('bergamot-translator-worker.js')
    // and fetches the .wasm beside itself, so the worker must be created from
    // the directory both live in.
    MT.worker = new Worker(engineBase + 'translator-worker.js');
    MT.worker.addEventListener('message', function (e) {
      var d = e.data || {};
      var w = MT.waiting[d.id];
      if (!w) return;
      delete MT.waiting[d.id];
      if (d.error) reject(w, d.error);
      else w.resolve(d.result);
    });
    MT.worker.addEventListener('error', function (e) {
      var failed = (e && e.message) || 'the engine did not start';
      root.ParsehMT._failed(failed);
      for (var id in MT.waiting) {
        MT.waiting[id].reject(new Error(failed));
        delete MT.waiting[id];
      }
    });
    // THE ENGINE HAS TO BE ASKED TO START.  `initialize` is what reads the
    // WebAssembly and builds the translation service; without it every later
    // call reaches a worker whose `module` is still undefined, and the first
    // thing it touches is AlignedMemory.
    MT.started = call('initialize', [{ cacheSize: 1 << 14,
                                       useNativeIntGemm: false }]);
    return MT.started;
  }

  function buffer(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) throw new Error(url + ' -> ' + r.status);
      return r.arrayBuffer();
    });
  }

  /* Load one pair: its three files, into the worker, once. */
  function load(desc) {
    var from = desc.from, to = desc.to, k = key(from, to);
    if (MT.loaded[k]) return MT.loaded[k];
    var files = desc.files || {};
    var ready = start(files.engine);
    var dir = files.model;
    MT.loaded[k] = ready.then(function () { return fetch(dir + 'meta.json'); })
      .then(function (r) {
        if (!r.ok) throw new Error('no model for ' + k);
        return r.json();
      })
      .then(function (meta) {
        var f = meta.files || {};
        // A few pairs split the vocabulary in two and name the halves
        // separately; the rest carry one, which the engine wants twice.
        var vocabs = f.srcvocab && f.trgvocab ? [f.srcvocab, f.trgvocab]
                                              : [f.vocab, f.vocab];
        return Promise.all([
          buffer(dir + f.model),
          buffer(dir + f.lex),
          buffer(dir + vocabs[0]),
          vocabs[0] === vocabs[1] ? null : buffer(dir + vocabs[1])
        ]);
      })
      .then(function (bufs) {
        var model = bufs[0], lex = bufs[1], v1 = bufs[2], v2 = bufs[3];
        var vocabList = v2 ? [v1, v2] : [v1, v1];
        var send = [model, lex, v1];
        if (v2) send.push(v2);
        return call('loadTranslationModel',
                    [{ from: from, to: to },
                     { model: model, shortlist: lex, vocabs: vocabList }],
                    send);
      });
    // a load that failed is not remembered: the next ask tries again
    MT.loaded[k].catch(function () { delete MT.loaded[k]; });
    return MT.loaded[k];
  }

  /* MANY IS WHAT MATTERS: the engine translates a batch in one call and the
     cost is almost all fixed -- ten Persian sentences came back in 74 ms
     against 30 ms for one -- so preparing the next ten sentences costs about
     what preparing one does, which is the whole reason the panel can open
     already filled. */
  function translate(desc, texts) {
    return load(desc).then(function () {
      return call('translate', [{
        models: [{ from: desc.from, to: desc.to }],
        texts: texts.map(function (t) {
          return { text: t, html: false, qualityScores: false };
        })
      }]);
    }).then(function (res) {
      return (res || []).map(function (r) {
        return (r && r.target && r.target.text) || '';
      });
    });
  }

  root.ParsehMT.engine('bergamot', { translate: translate, load: load });
})(this);

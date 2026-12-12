// SPDX-License-Identifier: GPL-3.0-or-later
/* The page-side adapter of the tests' made-up translator the app runs (appline.py beside it): the text goes to the
   app's translator (window.ParsehApp.translator, docs/app.md), which the launcher's stand-in answers. */
(function (root) {
  'use strict';
  // a made-up model's facts, every key docs/app.md lists (the stand-in refuses less)
  var SPEC = {kind: 'marian', format: 1, direction: 'it-en', encoder: 'encoder_model.int8.onnx',
              decoder: 'decoder_model_merged.int8.onnx', decoder_form: 'merged', source_spm: 'source.spm',
              target_spm: 'target.spm', vocab: 'vocab.json', vocab_size: 10, pad_id: 9, eos_id: 0, unk_id: 1,
              decoder_start_id: 9, bar_ids: [9, 1], target_token: '', target_token_id: null, layers: 1, heads: 1,
              head_dim: 4, d_model: 4, max_len: 16, max_ratio: 2, max_extra: 10, beams: 1, no_repeat_ngram: 0};
  root.ParsehMT.engine('appline', {
    translate: function (desc, texts) {
      var app = root.ParsehBridge && root.ParsehBridge.app ? root.ParsehBridge.app() : root.ParsehApp;
      if (!app || !app.translator) return Promise.reject(new Error('the app has no translator'));
      return app.translator.translate((desc.files || {}).model || '', SPEC, texts);
    }
  });
})(this);

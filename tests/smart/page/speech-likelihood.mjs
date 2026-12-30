// SPDX-License-Identifier: GPL-3.0-or-later
/* A DOUBTED WORD COMPARED WITH OTHERS BY A MODEL ON THE COMPUTER: the review of a transcript that has such answers (youtube/lib/asrreview.js), and the page where the model and its limits are
   chosen (lib/lmlikelihoodsettings.js).  The answers are Parseh's own: scenes/speech-likelihood.py. */
/* global ParsehAsrReview */
import { page } from '../stage.mjs';
import { flagged, press, ready } from '../scenes/review-hands.mjs';

const DETAILS = '#stt_review_details', W = flagged('s0w1'), NO = {available: true, configured: true, revision: 'saved', model: 'tiny-installed'};
/* the review mounted on the page, `change` made to what it is given; what it asks for is kept */
const shows = async (t, {phase = 'review', change = '', language = 'it', keep = false} = {}) => {
  await t.page.mouse.move(1, 1);
  await t.see(([data, phase, change, likelihood, keep]) => {
    const s = data.review.result.suggestions[0]; new Function('review', 's', 'like', 'c', change)(data.review, s, s.likelihood, s.candidates);
    if (!keep) {
      if (window.review1) window.review1.clear();
      window.asked = []; window.used = null;
      window.review1 = ParsehAsrReview.mount(document.querySelector('#review'), {choose: (...a) => window.asked.push(a), retry: () => {}, cancel: () => {}, pause: () => Promise.reject(new Error('The review could not be stopped.')),
        use: (decisions, manual) => { window.used = {decisions, manual}; }});
    }
    window.review1.show(data, phase, {likelihood});
  }, [t.notes[language], phase, change, NO, keep]);
  await t.settle();
};
const draft = t => t.see(() => JSON.parse(JSON.stringify(window.review1.snapshot()))), asked = t => t.see(() => { const [mode, , , ids] = window.asked.at(-1); return [mode, ids]; }), shut = (t, s) => t.see(s => document.querySelector(s).disabled, s);
const accept = (t, n) => t.see(([d, n]) => { const b = [...document.querySelectorAll(d + ' button')].filter(b => b.textContent === 'Accept this alternative')[n]; if (!b.disabled) b.click(); return b.disabled; }, [DETAILS, n]);
const review = (name, fn, o = {}) => page('likelihood: ' + name, {scene: 'speech-likelihood/review', open: true, refusals: [/prompts\/list/], ...o}, async t => { await ready(t); await fn(t); });

review('offered, and what it says of a word', async t => {
  await shows(t, {phase: 'choice'});
  t.has(await t.text('#stt_review_likelihood'), 'experimental', 'it is offered, as an experiment, with no chatbot connected');
  t.eq([await shut(t, '#stt_review_likelihood'), await t.count('#stt_review_llm, #stt_review_full, #stt_review_workspace, #stt_use_skill, #stt_review_whisper')], [false, 0], 'and nothing that is gone is offered');
  t.all(await t.see(() => [...document.querySelectorAll('#stt_external_task option')].map(o => o.textContent)), w => w.includes('experimental'), 'the chatbot\'s ways are experiments too');
  await t.press('#stt_review_likelihood');
  t.eq(await t.see(() => window.asked.map(a => a[0])), ['likelihood'], 'pressed, it is what is asked for');
  await shows(t, {change: `like.hardware = {backend: 'cuda', gpu_device: 0, offloaded_layers: 2, context_tokens: 256, device: {description: 'A card of the test'}}`});
  await t.see(s => document.querySelector(s).focus(), W); await t.settle();
  t.eq(await t.see(d => [...document.querySelectorAll(d + ' details')].map(e => e.open), DETAILS).then(l => [l.length > 0, l.some(Boolean)]), [true, false], 'its figures are folded away');
  const said = await t.see(d => document.querySelector(d).textContent, DETAILS);
  for (const [w, what] of [['original Whisper', 'Whisper\'s own word is among them'], ['LM beam search', 'and where the others come from'], ['A card of the test', 'the card it ran on'], ['2 layers offloaded', 'and how much of it']]) t.has(said, w, what);
  await shows(t, {change: `c[0].text = '<img src=x onerror="window.injected=true">'`}); await t.press(W);
  t.eq([await t.count(DETAILS + ' img'), await t.see(() => !!window.injected)], [0, false], 'a word is written, never read as a page');
});
review('taken, and used only when it is said', async t => {
  await shows(t); await t.press(W);
  t.eq([await accept(t, 1), await t.see(() => document.querySelector('#transcript').value), await t.see(() => window.used)], [false, 'untouched', null], 'taken, it is in the draft alone');
  await t.press('#stt_use');
  t.eq(await t.see(() => window.used), {decisions: {s0w1: 1}, manual: {}}, 'used, it is handed over');
  await shows(t, {change: `c[0].applicable = false; c[0].error = 'timeout'; like.coverage.state = 'partial'`}); await t.press(W);
  t.eq(await accept(t, 0), true, 'one that could not be scored cannot be taken');
  await shows(t, {phase: 'correcting'});
  t.eq([await shut(t, '#stt_use'), await shut(t, '#stt_review_likelihood')], [true, true], 'while it is at work nothing is used, nor begun again');
  await t.press('#stt_pause');
  t.has(await t.text('#review'), 'The review could not be stopped.', 'a stop that fails is said');
  t.eq([await t.count(W), await t.see(() => document.querySelector('#transcript').value)], [1, 'untouched'], 'and the review is still there');
});
review('the best of each word at once', async t => {
  const best = async (change, keep) => { await shows(t, {change, keep}); await t.press('#stt_select_best'); return (await draft(t)).decisions; }, one = `like.tied_best = ['y!'];`;
  const winner = await t.see(d => { const c = d.review.result.suggestions[0].candidates; return c.findIndex(x => x.rank === 1); }, t.notes.it);
  t.eq(await best(one), {s0w1: winner}, 'the likeliest is taken');
  t.eq(await best(`like.tied_best = ['x!', 'y!']`), {}, 'of two alike neither is: a person looks');
  t.eq(await best(one + 'review.result.latest_word_ids = []'), {}, 'nor a word of an earlier run');
  t.eq(await best(one + `like.coverage.state = 'partial'`), {}, 'nor one whose comparison did not end');
  await shows(t, {change: one}); await t.press(W); await t.press('#stt_lock_word');
  t.eq([(await draft(t)).locked_word_ids, await shut(t, '#stt_likelihood_word')], [['s0w1'], true], 'a word locked is not asked about');
  await t.press('#stt_select_best');
  t.eq((await draft(t)).decisions, {}, 'nor changed with the others');
  await t.press('#stt_lock_word'); await t.press('#stt_likelihood_word');
  t.eq(await asked(t), ['likelihood', ['s0w1']], 'unlocked, it is asked about alone');
});
review('a part of the transcript', async t => {
  await shows(t, {change: `like.tied_best = ['y!']`});
  t.eq(await t.see(() => document.querySelector('#stt_phonetic_filter').checked), true, 'words that sound alike come first, unless one says no');
  await t.press('#stt_select_section'); await t.press(flagged('s0w0'));
  t.eq((await draft(t)).selection, [], 'a part with one end is no part yet');
  await t.press(W);
  t.eq([(await draft(t)).selection, await t.see(() => document.querySelector('#stt_review_scope').value)], [['s0w0', 's0w1'], 'selection'], 'with both it is, and it is what is reviewed');
  await t.press('#stt_review_likelihood');
  t.eq(await asked(t), ['likelihood', ['s0w1']], 'of it only the doubted word is asked about');
  t.has(await t.see(() => document.querySelector('[data-review-disclosure="options"]').textContent), 'LM likelihood: tiny-installed', 'the model it is asked of is named');
});
review('a language written from the right', async t => {
  await shows(t, {language: 'fa'}); await t.press(W);
  t.eq([await t.count(W), await accept(t, 1)], [1, false], 'its words are pressed and taken the same');
});

/* ---------------------------------------------------------------- the page where the model is chosen */
const value = (t, s) => t.see(s => document.querySelector(s).value, s), CUT = '#lm_minimum_candidate_probability', saves = t => t.wrote(/lm-likelihood\/save/).at(-1).body.minimum_candidate_probability;
const save = t => press(t, 'Save review options', '#likelihood_form button');
page('likelihood: its settings', {scene: 'speech-likelihood/settings', open: true}, async t => {
  t.has(await t.text('#lm_devices'), /CUDA device 0: A card of the test · 2\.00 GiB free/, 'the card that was found, and its room');
  t.eq([await value(t, '#lm_gpu_device'), await value(t, '#lm_probability_preset')], ['0', '0.1'], 'what is saved is what is shown');
  t.has(await t.text('#lm_probability_note'), 'preliminary experiments', 'on what the suggested limit rests');
  await t.choose('#lm_probability_preset', '0'); await save(t); t.eq(saves(t), 0, 'no limit is none');
  await t.reload(); t.eq([await value(t, '#lm_probability_preset'), await value(t, CUT)], ['0', '0'], 'and stays so when the page is opened again');
  await t.choose('#lm_probability_preset', 'custom'); await t.fill(CUT, '0.025'); await save(t); t.eq(saves(t), .025, 'one\'s own');
  await t.reload(); t.eq([await value(t, '#lm_probability_preset'), await value(t, CUT), await t.shown(CUT)], ['custom', '0.025', true], 'which is there to be changed again');
  await t.choose('#lm_probability_preset', '0.1'); await save(t); t.eq(saves(t), .1, 'and the suggested one, chosen again');
  await t.press('#lm_refresh'); t.eq(await t.see(() => [...document.querySelector('#lm_models').options].map(o => o.textContent)), ['installed Qwen / Q4_1'], 'the models that are there');
  await t.press('#lm_select'); t.eq(Object.keys(t.wrote(/lm-likelihood\/select/).at(-1).body), ['id'], 'one is chosen by its name in that list, no path is sent');
  t.has(await t.text('#lm_selected'), 'installed Qwen / Q4_1', 'and it is the one');
  await t.reload(); t.has(await t.text('#lm_selected'), 'installed Qwen / Q4_1', 'still, when the page is opened again');
});
page('likelihood: its settings, from another device', {scene: 'speech-likelihood/settings, another device', open: true}, async t => {
  t.eq(await t.see(() => ['lm_path', 'lm_gpu_device', 'lm_probability_preset', 'lm_models'].map(id => document.getElementById(id).matches(':disabled'))), [true, true, true, false], 'the computer\'s own settings are shut there; a model can be chosen');
  await t.press('#lm_refresh'); await t.press('#lm_select'); t.has(await t.text('#lm_selected'), 'installed Qwen / Q4_1', 'and is');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* The review of a transcript (youtube/lib/asrreview.js, asrwalk.js) mounted by itself on the page that has it, over transcripts with every kind of answer in them. */
import { say } from './reader-hands.mjs';
/* a button by its words, the mouse out of the way first: a word that comes under it as the page scrolls shows its own evidence, and the panel is another word's */
export const press = async (t, words, inside = '#review button') => { await t.page.mouse.move(1, 1); await t.settle(); await say(t, inside, words); };
export const flagged = id => `#review [data-review-word="${id}"]`;
export const words = (t, s) => t.see(s => [...document.querySelectorAll(s)].map(e => e.textContent.replace(/\s+/g, ' ').trim()), s);
export const drafted = t => t.see(() => JSON.parse(JSON.stringify(window.walkReview.snapshot())));
/* the page of the review, and a place for one */
export const ready = t => t.see(() => { document.querySelector('.stt').insertAdjacentHTML('afterbegin', '<section id="review" class="stt-review"></section>'); document.querySelector('#transcript').value = 'untouched'; });

// three captions, five flagged words (s0w1 and s0w5 are "anno", s1w1 "mare", s1w3 "blu", s2w0 "Ciao")
export const SETUP = ({scenario, draft, phase, choice}) => {
  const captions = ['Loro anno detto ciao e anno poi.', 'Il mare e blu oggi.', 'Ciao a tutti.'];
  const flagged = {s0w1: .2, s0w5: .3, s1w1: .25, s1w3: .4, s2w0: .3};
  let text = '';
  const segments = captions.map((caption, s) => {
    text += s * 5 + ':00\n';
    const base = text.length, words = []; let at = 0;
    caption.split(' ').forEach((surface, i) => {
      const a = caption.indexOf(surface, at); at = a + surface.length;
      words.push({segment_id: 's' + s, word_id: 's' + s + 'w' + i, text: surface, start: s * 5 + i * .3, end: s * 5 + i * .3 + .2,
        asr_confidence: flagged['s' + s + 'w' + i] ?? .95, low_asr_score: 's' + s + 'w' + i in flagged, dictionary_miss: false,
        alternatives_available: false, asr_alternatives: [], reviewable: true, span_start: base + a, span_end: base + at});
    });
    text += caption + '\n';
    return {segment_id: 's' + s, start: s * 5, end: s * 5 + 4, text: caption, words};
  });
  const byId = {}; segments.forEach(seg => seg.words.forEach(w => { byId[w.word_id] = w; }));
  const suggestion = (id, to, rating, reason) => ({...byId[id], original: byId[id].text, word_ids: [id], candidates: [{text: to, confidence: null, reason}], reason, rating, method: 'workspace-code'});
  const everything = Object.keys(flagged);
  const results = {
    // what a chatbot's workspace answer comes to: two edits (one sure, one not), one word it agrees with, one it could not tell, one it left out
    workspace: {task: 'workspace', method: 'external-workspace', suggestions: [suggestion('s0w1', 'hanno', 'sure', 'the sentence needs the verb'), suggestion('s1w1', 'mari', 'unsure', 'maybe a plural')],
      kept: [{word_ids: ['s0w5'], original: 'anno', rating: 'sure', reason: 'a year, as it should be'}, {word_ids: ['s1w3'], original: 'blu', rating: 'unsure', reason: 'cannot tell'}],
      failed_word_ids: ['s2w0'], failed_reasons: {s2w0: 'the answer has no row for this word'}, uncertain_word_ids: ['s0w5', 's1w3', 's2w0'], reviewed_word_ids: everything, latest_word_ids: everything},
    // a workspace answer that was read loosely: s0w1's reply was one of several lines, and s1w3 (no row of its own) had a line left out
    loose: {task: 'workspace', method: 'external-workspace', suggestions: [suggestion('s0w1', 'hanno', 'sure', 'the sentence needs the verb'), suggestion('s1w1', 'mari', 'sure', 'a plural')],
      kept: [{word_ids: ['s0w5'], original: 'anno', rating: 'sure', reason: 'a year, as it should be'}],
      failed_word_ids: [], failed_reasons: {}, uncertain_word_ids: ['s0w5', 's1w3', 's2w0'], reviewed_word_ids: everything, latest_word_ids: everything,
      allowances: {s0w1: ['the reply had 3 lines and the one closest to the sentence was taken as the answer; the other lines were left out'],
                   s1w3: ['a line under its sentence, without a label, looked like more of it and was left out: “e blu oggi”']}},
    // a sentence method: it returns sentences, so the flagged words it gave back unchanged carry no row and no rating
    sentence: {task: 'suspect', method: 'external-suspect', suggestions: [{...suggestion('s0w1', 'hanno', null, ''), reason: ''}], failed_word_ids: ['s2w0'],
      uncertain_word_ids: ['s0w5', 's1w1', 's1w3', 's2w0'], reviewed_word_ids: everything, latest_word_ids: everything}
  };
  window.applied = null; window.saved = null; window.listened = []; window.asked = null; window.externalCalls = [];
  const root = document.querySelector('#review');
  if (window.walkReview) window.walkReview.clear();
  window.walkReview = ParsehAsrReview.mount(root, {cancel: () => {}, choose: () => {}, select: (w, seg, play) => { if (play) window.listened.push(w.word_id); },
    use: (decisions, manual) => { window.applied = {decisions, manual}; }, save: d => { window.saved = JSON.parse(JSON.stringify(d)); return Promise.resolve(); },
    retry: (ids, skill, task) => { window.asked = {ids, task}; }, external: (action, values) => { window.externalCalls.push([action, values]); return new Promise(() => {}); }});
  const external = choice === 'external' ? {id: 'x1', task: 'workspace', finished: true, batches: 1, submitted: [0], index: 0, words_done: 5, words_total: 5, prompt: '', divided: false} : undefined;
  window.walkReview.show({text, model: 'large-v3-turbo', review: {draft, choice, external, evidence: {source_sha256: 'src', language: 'it', low_score_threshold: .5, segments}, result: results[scenario]}},
    phase || 'review', {likelihood: null});
};
export const answers = async (t, scenario = 'workspace', draft, phase, choice) => { await t.page.mouse.move(1, 1); await t.see(SETUP, {scenario, draft, phase, choice}); await t.settle(); };

/* two captions, one doubted word (s0w2, "note"), with an answer for it or without */
export const spans = (t, answer = false) => t.see(suggestion => {
      window.applied = null;
      const text = '0:00\n🙂 A note book arrived.\n0:05\nNext caption.\n';
      const segments = ['🙂 A note book arrived.', 'Next caption.'].map((caption, s) => {
        let at = text.indexOf(caption);
        return {segment_id:'s'+s,start:s*5,end:s*5+4,text:caption,words:caption.split(' ').map((surface,i) => {
          const start = text.indexOf(surface, at); at = start+surface.length;
          return {segment_id:'s'+s,word_id:'s'+s+'w'+i,text:surface,start:s*5+i*.3,end:s*5+i*.3+.2,
            asr_confidence:surface==='note' ? .2 : .95,low_asr_score:surface==='note',dictionary_miss:false,
            alternatives_available:false,asr_alternatives:[],reviewable:true,
            span_start:Array.from(text.slice(0,start)).length,span_end:Array.from(text.slice(0,at)).length};
        })};
      });
      const word = segments[0].words[2];
      const proposals = suggestion ? [{...word,original:'note',word_ids:[word.word_id],
        candidates:[{text:'noted',confidence:null,reason:''}]}] : [];
      const root = document.querySelector('#review');
      if (window.spanReview) window.spanReview.clear();
      window.spanReview = ParsehAsrReview.mount(root, {cancel:()=>{},choose:(mode,skill,task,ids)=>{window.reviewChosen=ids;},
        external:(action,values)=>{window.reviewChosen=values.word_ids;return Promise.reject(new Error('not prepared in this test'));},
        use:(decisions,manual)=>{window.applied={decisions,manual};},save:draft=>{window.saved=draft;return Promise.resolve();}});
      window.spanReview.show({text,model:'large-v3-turbo',review:{evidence:{source_sha256:suggestion?'source-2':'source',
        language:'en',low_score_threshold:.5,segments},result:{task:'workspace',suggestions:proposals}}},'review',{likelihood:null});
    }, answer).then(() => t.settle());

/* a chatbot asked by copy and paste, the door's answers here */
export const pasted = t => t.see(() => {
    const root = document.querySelector('#review');
    const original = '0:00\n🙂 loro anno detto ciao\n';
    const word = {segment_id:'s0', word_id:'s0w2', text:'anno', start:.5, end:.75,
      asr_confidence:.3, low_asr_score:true, alternatives_available:false, asr_alternatives:[], reviewable:true,
      span_start:Array.from(original.slice(0, original.indexOf('anno'))).length,
      span_end:Array.from(original.slice(0, original.indexOf('anno') + 4)).length};
    let res = {text:original, review:{choice:null, evidence:{language:'it', source_sha256:'source',
      low_score_threshold:.5, segments:[{segment_id:'s0', start:0, end:2, text:'🙂 loro anno detto ciao', words:[word]}]}}};
    window.externalApplied = null;
    window.externalContract = ParsehAsrReview.mount(root, {job:() => 'fake-job', current:() => true,
      choose:() => {}, cancel:() => {}, use:decisions => { window.externalApplied = decisions; },
      external:(action, values) => {
        if (action === 'start') {
          window.externalStartValues = values;
          // what the server says: a reasoning workspace is one undivided prompt unless it was asked to divide
          res.review = {...res.review, choice:'external', result:{task:values.task, suggestions:[]},
            external:{id:'session-' + values.task, task:values.task, index:0, batches:1, finished:false,
              divided:values.task !== 'workspace' || values.divide === true,
              submitted:[], words_done:0, words_total:1, prompt:'A bounded prompt for ' + values.task}};
        }
        if (action === 'cancel') res.review = {...res.review, choice:null, external:null, result:null};
        if (action === 'answer') {
          if (values.answer !== 'sentence0: 🙂 loro hanno detto ciao') return Promise.reject(new Error('Invalid pasted answer.'));
          res.review = {...res.review, external:{...res.review.external, finished:true, submitted:[0], words_done:1},
            result:{task:res.review.external.task, suggestions:[{...word, original:'anno', error_likelihood:null,
              candidates:[{text:'hanno', confidence:null, reason:''}]}]}};
        }
        return Promise.resolve({res:JSON.parse(JSON.stringify(res)), state:res.review.choice ? 'review' : 'choice', connection:{configured:false}});
      }});
    externalContract.show(res, 'choice', {configured:false});
  }).then(() => t.settle());

/* one doubted word after an emoji, with what Whisper heard besides and what a model says of it */
export const doubted = t => t.see(() => {
    const root = document.querySelector('#review');
    const original = '0:00\n🙂 loro anno detto ciao\n';
    window.reviewApplied = null;
    const word = {segment_id: 's0', word_id: 's0w2', text: 'anno', start: .5, end: .75,
      asr_confidence: .3, asr_alternatives: [{text: 'hanno', score: .37}], alternatives_available: true,
      low_asr_score: true, reviewable: true, span_start: Array.from(original.slice(0, original.indexOf('anno'))).length,
      span_end: Array.from(original.slice(0, original.indexOf('anno') + 4)).length};
    const res = {text: original, review: {evidence: {source_sha256:'source', low_score_threshold:.5,
      segments: [{segment_id:'s0', start:0, text:'🙂 loro anno detto ciao', words:[word]}]},
      choice:'likelihood', correction:{state:'complete',complete:true}, result:{schema_version:1, assessment:'suggestions', suggestions:[{
        segment_id:'s0',word_id:'s0w2',original:'anno',error_likelihood:.8,reason:'ASR alternative and context.',
        candidates:[{text:'hanno',confidence:.7,reason:'Matches the sentence.'}]}]}}};
    window.contractReview = ParsehAsrReview.mount(root, {choose: function(mode, skill, task, ids, options){ window.reviewChosen = {mode, task, ids, options}; }, cancel: function(){},
      use: function(decisions,manual){ window.reviewApplied = decisions; window.reviewManual = manual; },
      retry: function(ids){ window.reviewRetried = ids; }});
    window.contractRes = res;
    contractReview.show(res, 'review', {likelihood:{configured:true,available:true,revision:'r',model:'tiny'}});
  }).then(() => t.settle());

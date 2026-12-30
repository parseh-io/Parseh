// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK AND A VIDEO MADE FROM PLAIN TEXT, and glossed afterwards: "Make the draft" and "Add to a book already here" on
   /books/add/, "Start it empty" on /youtube/add/.  Nothing is marked a draft; what has no gloss is blank and legal; a chatbot's
   answer fills all of it; and Parseh's own checkers have nothing against what is written.  Scenes: scenes/glosses-draft.py. */
import { film, PLAYER } from './dictionary-kit.mjs';
import { caption, copied, OPTS, rowTest } from './glosses-kit.mjs';
import { TEXTS, VIDEO } from './glosses-draft-texts.mjs';
/* global SRC SUBS META rgPick rgState */

const DRAFT = {scene: 'glosses-draft', refusals: OPTS.refusals, storage: PLAYER.storage}, GLOSS = ['kana', 'tr', 'voc', 'en'];
const dataOf = p => { const b = p.slice(p.lastIndexOf('```json\n') + 8); return JSON.parse(b.slice(0, b.indexOf('\n```'))); };
const fence = d => '```json\n' + JSON.stringify(d, null, 2) + '\n```\n';
/* nothing on the page is named for a draft, says one, or was told of one */
const marks = t => t.see(() => [[...document.querySelectorAll('[id*="draft" i], [class*="draft" i], [data-draft]')].map(e => e.outerHTML.slice(0, 80)), document.body.innerText.match(/[^\n]*\bdrafts?\b[^\n]*/gi) || [], typeof META !== 'undefined' && !!META && 'draft' in META]);
const NONE = [[], [], false];
const rows = t => t.see(() => [...document.querySelectorAll('.pass.p2 .row[data-c]')].map(r => { const f = r.querySelector('.fa').cloneNode(true); f.querySelectorAll('rt, rp').forEach(x => x.remove()); const s = q => { const e = r.querySelector('.gl ' + q); return e ? e.textContent.replace(/\s+/g, ' ').trim() : ''; };
  return {fa: f.textContent.replace(/\s+/g, ' ').trim(), kana: s('.kana'), tr: s('.tr'), voc: s('.voc'), en: s('.en'), seed: r.dataset.seed || ''}; }));
const make = async (t, B) => {
  await t.open('/books/add/'); await t.press('#paths .path[data-path="new"]');
  await t.choose('#lang', B.code); await t.choose('#gloss', 'en');
  await t.fill('#title', B.title); await t.fill('#title_latin', B.title_latin); await t.fill('#title_en', B.title_en); await t.fill('#chtext', B.text);
};

for (const B of TEXTS) {
  const is = B.name + ': ', all = Object.keys(B.gloss), words = B.code !== 'fa', seed = {ja: 'kana', zh: 'tr'}[B.code], macro = {fa: 'ch', ja: 'chrw', zh: 'chw'}[B.code], where = `books/${B.folder}/${B.slug}`;
  rowTest(`draft: a ${B.name} book from its text`, DRAFT, async t => {
    await make(t, B);
    t.eq([await t.see(() => [document.querySelector('#how').value, document.querySelector('#mkempty').textContent, document.querySelector('#mkempty').disabled]), await t.text('#slugprev')], [['sentence', 'Make the draft', false], `will be created as ${where}/`], is + 'a phrase a sentence; the page says where the book will be, as its title is typed');
    await t.press('#mkempty');
    t.eq(await t.see(() => location.pathname), `/${where}/reader/`, is + 'made, it is open');
    await t.see(() => { window.__stay = 1; });
    let b = await t.later('the book'); const first = b.chapters[0];
    t.eq([b.where, 'draft' in b.meta, b.meta.language, b.meta.gloss, b.meta.title], [where, false, B.code, 'en', B.title], is + 'its record says the languages and the title, and no "draft"');
    t.eq(first.map(c => [c.macro, c.fa]), all.map(x => [macro, x]), is + `each sentence is a \\${macro}`);
    if (words) t.eq(first.map(c => c.words.replace(/\([^)]*\)| /g, '')), all, is + 'with the words it was cut into');
    t.eq(first.map(c => GLOSS.filter(f => c[f])), all.map(() => seed ? [seed] : []), is + 'no gloss' + (seed ? ', only the reading its words propose' : ''));
    t.eq(await marks(t), NONE, is + 'nothing on the page says draft');
    let r = await rows(t);
    t.eq(r.map(x => [x.fa, x.voc, x.en, x.seed, seed ? '' : x.tr]), first.map(c => [c.fa, '', '', seed ? c[seed] : '', '']), is + 'a row for each, blank' + (seed ? ', its reading marked as a proposal' : ''));
    t.eq(await t.see(() => SRC.map(s => s.slice(1, 6).map(x => x || ''))), first.map(c => [c.fa, c.kana, c.tr, '', '']), is + 'and the page has no more than that for its sheets');

    /* one by hand, and taken off */
    const c0 = first[0], en = B.gloss[c0.fa].en, has = () => t.see(() => [document.querySelector('#chdel').hidden, document.querySelector('#chdel').disabled, document.querySelector('#chundo').hidden]);
    await t.page.mouse.move(1, 1); await t.over('.pass.p2 .row[data-c="0"]'); await t.press('#chpen');
    t.eq([await t.see(() => ['fa', 'kana', 'tr', 'voc', 'en'].map(f => document.getElementById('ch' + f).value)), await has()], [[c0.fa, c0.kana, c0.tr, '', ''], [false, true, true]], is + 'its sheet has the text and empty boxes, and nothing to delete');
    await t.fill('#chen', en); await t.press('#chsave'); t.has(await t.text('#chstat'), /^saved en/, is + 'the meaning alone is saved');
    b = await t.later('the book');
    t.eq(b.chapters[0][0], {...c0, en}, is + 'and nothing else is written');
    t.eq(b.batch[0], {at: [1, 0], chunks: 2, code: seed === 'tr' ? 0 : 1, errors: seed === 'tr' ? 0 : 1, blank: 1, says: seed === 'tr' ? [] : b.batch[0].says}, is + (seed === 'tr' ? 'the reading counts as its own now, so it is complete' : 'the checker says what half a gloss lacks') + ', and that one has none yet');
    if (seed !== 'tr') t.has(b.batch[0].says[0], `ERROR empty tr for '${c0.fa}'`, is + 'by name');
    t.eq([(await rows(t))[0].en, await has()], [en, [false, false, true]], is + 'the row has it, and it can be deleted');
    await t.press('#chdel'); t.eq(await has(), [false, true, false], is + 'deleted, it can be undone');
    b = await t.later('the book');
    t.eq(b.chapters[0][0], {...c0, kana: '', tr: '', voc: '', en: ''}, is + 'the same phrase with every slot empty' + (words ? ', its words kept' : ''));
    t.eq(b.batch.map(x => [x.code, x.errors, x.blank - x.chunks]), [[0, 0, 0], [0, 0, 0]], is + 'a book with no gloss at all has nothing wrong, and every phrase is counted');
    await t.press('#chcancel');

    /* the whole of it, by a chatbot */
    await t.press('#rgn'); await t.see(() => { rgPick().set(0, SUBS.length - 1); rgState(); }); await t.settle();
    const prompt = await copied(t, '#rgbox'), data = dataOf(prompt), sent = data.sentences.flatMap(s => s.chunks);
    t.has(prompt, new RegExp(`^Parseh prompt · [^\\n]+\\n\\n# Gloss part of an? ${B.name} book, in English, for Parseh`), is + 'the prompt is for this book');
    t.eq(sent.map(c => [c.fa, c.todo, c.voc || '', c.en || '', c.words || '']), first.map(c => [c.fa, true, '', '', c.words]), is + 'every phrase is to do' + (words ? ', with its words' : ''));
    t.has(await t.text('#rgsum'), new RegExp(`${all.length} chunks, ${all.length} to gloss(?!, [1-9])`), is + 'the sheet counts them');
    for (const c of sent) { delete c.todo; Object.assign(c, B.gloss[c.fa]); }
    await t.fill('#rgans', 'Here is the JSON with every todo chunk glossed:\n\n' + fence(data)); await t.press('#rgfill');
    t.has(await t.text('#rgreport'), `filled ${all.length} · completed 0 · replaced 0`, is + 'the answer fills all of it'); t.eq(await t.count('#rgreport details'), 0, is + 'nothing is kept, dropped or unanswered');
    r = await rows(t);
    t.eq(r.map(x => [x.fa, x.kana, x.tr, x.en, !!x.voc, x.seed]), all.map(x => [x, B.gloss[x].kana || '', B.gloss[x].tr, B.gloss[x].en, true, '']), is + 'every row shows its gloss, and no reading is a proposal any more');
    b = await t.later('the book');
    const filled = first.map(c => ({...c, kana: '', ...B.gloss[c.fa]}));
    t.eq(b.chapters, [filled], is + 'the .tex has exactly the answer');
    t.eq([b.verify.code, / 0 mismatched/.test(b.verify.out), b.batch.map(x => [x.code, x.errors, x.blank])], [0, true, [[0, 0, 0], [0, 0, 0]]], is + 'its text is the source\'s, and the checker has nothing against its glosses');
    t.eq(await t.see(() => window.__stay), 1, is + 'all without the page loaded again');

    /* more text: to the last chapter, then a new one */
    for (const [at, more, tells] of [['last', B.more, 'onto the end of chapter 1.'], ['new', B.chapter2, 'as chapter 2.']]) {
      await t.open('/books/add/'); await t.press('#paths .path[data-path="extend"]');
      await t.choose('#addinto', '/' + where); await t.press('#addwhere_' + at); await t.fill('#aptext', more);
      t.eq(await t.see(() => [document.querySelector('#aptext').lang, document.querySelector('#ahow').value, document.querySelector('#addto').disabled]), [B.code, 'sentence', false], is + `more text, ${at}: in the book's language`);
      await t.press('#addto');
      const n = at === 'last' ? 1 : 2;
      t.has((await t.text('#addresult')).replace(/\s+/g, ' ').trim(), `Added. 1 paragraphs, ${n} sentences, ${n} blank chunks, ${tells}`, is + 'the page says what was added'); t.eq(await t.count('#addresult .note.bad, #addresult .note.warn'), 0, is + 'and nothing went wrong');
    }
    b = await t.later('the book');
    const [c1, c2] = b.chapters, fresh = [...c1.slice(all.length), ...c2];
    t.eq([c1.slice(0, all.length), 'draft' in b.meta], [filled, false], is + 'what was glossed is as it was, and still nothing says draft');
    t.eq(fresh.map(c => GLOSS.filter(f => c[f])), [1, 2, 3].map(() => seed ? [seed] : []), is + 'what was added has no gloss');
    t.eq([b.verify.code, / 0 mismatched/.test(b.verify.out), b.batch.map(x => [...x.at, x.code, x.errors, x.blank])], [0, true, [[1, 0, 0, 0, 0], [1, 1, 0, 0, 0], [1, 2, 0, 0, 1], [2, 0, 0, 0, 2]]], is + 'nothing is wrong, and only what was added is counted as blank');
    await t.open(`/${where}/reader/`); await t.key('End'); await t.settle();
    r = await rows(t);
    t.eq([r.map(x => [x.fa, !!x.en]), await marks(t)], [[...c1, ...c2].map((c, i) => [c.fa, i < all.length]), NONE], is + 'opened again: both chapters, the new phrases blank beside the glossed');
    await t.open('/books/');
    t.has(await t.see(s => { const a = [...document.querySelectorAll('a.book')].find(x => (x.getAttribute('href') || '').includes('/' + s + '/')); return a ? a.innerText : ''; }, B.slug), B.title, is + 'the shelf has it'); t.eq(await marks(t), NONE, is + 'and does not call it a draft');
  });
}
rowTest('draft: where nothing cuts a text into words', {...DRAFT, scene: 'glosses-draft/no words'}, async t => {
  const B = TEXTS.find(x => x.code === 'ja'); await make(t, B); await t.press('#mkempty');
  const c = (await t.later('the book')).chapters[0];
  t.eq(c.map(x => [x.macro, x.fa, x.words, GLOSS.filter(f => x[f])]), Object.keys(B.gloss).map(x => ['chr', x, '', []]), 'the book is made all the same, with no words and no reading proposed');
});

rowTest('draft: a video from its transcript', DRAFT, async t => {
  await film(t);
  await t.open('/youtube/add/'); await t.press('#q1 .path[data-src="yt"]'); await t.press('#q2 .path[data-by="empty"]');
  await t.fill('#url', VIDEO.id); await t.choose('#lang', 'fa'); await t.choose('#gloss', 'en'); await t.fill('#transcript', VIDEO.transcript);
  t.eq(await t.see(() => [document.querySelector('#empty').textContent, document.querySelector('#how').value]), ['Start it empty', 'sentence'], 'a bare name of a video, nobody glosses it: "Start it empty", a phrase a sentence');
  t.eq(await t.see(() => [document.getElementById('stt').dataset.state, [...document.querySelectorAll('#stt button, #stt select, #stt a[href]')].filter(e => e.getClientRects().length && !e.disabled).map(e => e.id)]), ['absent', ['stt_setup']], 'no speech to text here: the way to set it up, and no button that would do nothing');
  t.eq([t.asked.filter(a => /transcribe(?!\/pending)/.test(a.path)).map(a => a.path), t.asked.filter(a => /^\/lookup\/api\//.test(a.path)).map(a => a.path.split('?')[0])], [[], ['/lookup/api/speech']], 'the page asked this computer what it has, and nothing else of the kind');
  await t.press('#empty');
  const no = await t.text('#fetchnote'); t.has(no, 'YouTube could not be reached', 'no network: it says that the title was not fetched'); t.has(no, 'video info', 'and where to write it');
  await t.press('#eresult a[href*="/youtube/v/"]');
  t.eq(await t.see(() => location.pathname), `/youtube/v/${VIDEO.id}/`, 'made, it opens'); await t.see(() => { window.__stay = 1; });
  let v = await t.later('the video'); const {meta} = v, G = VIDEO.gloss, H = VIDEO.hand;
  t.eq(['draft' in meta, meta.id, meta.language, meta.gloss, meta.url, meta.title, meta.channel], [false, VIDEO.id, 'fa', 'en', 'https://www.youtube.com/watch?v=' + VIDEO.id, VIDEO.id, 'Unknown channel'], 'its record: no "draft", the whole address, and what is not known');
  t.eq(v.segments.map(g => g.plain ? 'plain' : g.chunks.map(c => [c.fa, GLOSS.filter(f => (c[f] || '').trim())])), ['plain', [['سلام، حال شما چطور است؟', []]], [['من خوبم، ممنون.', []], ['شما چطورید؟', []]], [[H.fa, []]]], 'the English line as it is, the Persian a phrase a sentence, none glossed');
  t.eq([await t.see(() => [!!window.YTFRANK.help, !!document.querySelector('#draft')]), await marks(t)], [[false, false], NONE], 'nothing on the page says draft');
  const at = v.segments.flatMap((g, i) => (g.chunks || []).map((c, j) => [i, j, c.fa]));
  const cloud = async (i, j) => { await t.page.mouse.move(1, 1); await t.settle(); const s = `#segs .seg[data-i="${i}"] .fa .w[data-j="${j}"]`; await t.see(s => { const r = document.querySelector(s).getBoundingClientRect(), top = document.querySelector('#playerwrap').getBoundingClientRect().bottom; scrollBy({top: r.top + r.height / 2 - (top + innerHeight) / 2, behavior: 'instant'}); }, s); await t.settle(); const {x, y} = await t.at(s); await t.page.mouse.move(x, y); await t.settle();
    return t.see(() => { const q = s => { const e = document.querySelector('#cloud ' + s); return e ? e.textContent.trim() : null; }; return [q('.unwritten'), q('.tr'), q('.en'), !!document.querySelector('#cloud .mkedit')]; }); };
  const form = async (i, j) => { await cloud(i, j); await t.press('#cloud .mkedit'); };
  for (const [i, j, fa] of at) {
    t.eq(await cloud(i, j), ['nothing glossed yet', null, null, true], `phrase ${i} ${j}: pointed at, it says that nothing is glossed yet, and offers ✎`);
    await t.press('#cloud .mkedit');
    t.eq(await t.see(() => [document.querySelector('#cloud .ewhere').textContent, ...['fa', 'tr', 'voc', 'en'].map(f => document.querySelector(`#cloud .ef[data-f="${f}"]`).value)]), [`segment ${i} chunk ${j}`, fa, '', '', ''], `phrase ${i} ${j}: its form has its text and empty boxes`);
    await t.key('Escape');
  }
  const [hi, hj] = at.find(x => x[2] === H.fa), errors = o => o.match(/^ERROR[^\n]*/gm) || [];
  await form(hi, hj); await t.fill('#cloud .ef[data-f="en"]', H.en); await t.press('#cloud .esave'); t.has(await t.text('#cloud .cstat'), /^saved ✓/, 'the meaning of one, by hand'); await t.key('Escape');
  v = await t.later('the video');
  t.eq([v.check.code, errors(v.check.out).length], [1, 1], 'the checker says one thing'); t.has(v.check.out, /ERROR: [^\n]*missing 'tr'/, 'what half a gloss lacks'); t.has(v.check.out, 'note: 3 of 4 chunks have no gloss yet', 'and counts the rest');
  await t.page.mouse.move(1, 1); await t.press('#rgn'); await caption(t, 0); await caption(t, 3);
  t.eq((await t.texts('#rgfrom, #rgto')).map(s => s.split(',')[0]), ['caption 0', 'caption 3'], 'the whole of it picked');
  const prompt = await copied(t, '#rgpanel'), data = dataOf(prompt);
  t.has(prompt, /^Parseh prompt · [^\n]+\n\n# Gloss part of a Persian video, in English, for Parseh/, 'the prompt is for this video');
  t.eq(data.captions.map(c => c.plain ? 'plain' : c.chunks.map(x => [x.fa, !!x.todo, x.en || ''])), v.segments.map(g => g.plain ? 'plain' : g.chunks.map(c => [c.fa, c.fa !== H.fa, c.en || ''])), 'every caption; what has no gloss is to do, what was written by hand goes with it');
  t.has(await t.text('#rgsum'), '4 chunks, 3 to gloss, 1 glossed sent as context', 'the panel counts them');
  for (const c of data.captions.flatMap(x => x.chunks || [])) if (c.todo) { delete c.todo; Object.assign(c, G[c.fa]); }
  await t.see(() => document.querySelectorAll('#segs .seg').forEach(e => { e.__mine = 1; }));
  await t.fill('#rgans', fence(data)); await t.press('#rgfill');
  t.has(await t.text('#rgreport .rgtally'), 'filled 3 · completed 0 · replaced 0', 'the answer fills them'); t.eq(await t.count('#rgreport ul'), 0, 'nothing is kept, dropped or unanswered');
  t.eq(await t.see(() => [[...document.querySelectorAll('#segs .seg')].filter(e => !e.__mine).map(e => +e.dataset.i), window.__stay]), [[1, 2], 1], 'only their captions are drawn again');
  for (const [i, j, fa] of at) if (G[fa]) t.eq((await cloud(i, j)).slice(0, 3), [null, G[fa].tr, G[fa].en], `phrase ${i} ${j}: its cloud has the answer's gloss`);
  v = await t.later('the video');
  t.eq(v.segments.flatMap(g => (g.chunks || []).map(c => [c.fa, c.tr || '', c.voc || '', c.en])), at.map(([, , fa]) => G[fa] ? [fa, G[fa].tr, G[fa].voc, G[fa].en] : [fa, '', '', H.en]), 'the file has the answer, and what was written by hand');
  t.eq([v.check.code, errors(v.check.out).length, /have no gloss yet/.test(v.check.out)], [1, 1, false], 'the checker still says the one thing, and counts none blank');
  await t.press('#rgclose'); await form(hi, hj); await t.fill('#cloud .ef[data-f="tr"]', H.tr); await t.press('#cloud .esave'); await t.key('Escape');
  v = await t.later('the video');
  t.eq([v.check.code, errors(v.check.out), /0 error\(s\)/.test(v.check.out), 'draft' in v.meta], [0, [], true, false], 'completed by hand, nothing is wrong, and nothing ever said draft');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* KANJI AND HANZI AS A PERSON READS THEM: the readings over them, hidden for the ones that are known (lib/parseh.js); a
   character pressed and taken apart (lib/decomposition.js); and, in the two readers' panels, the sentences somebody
   translated, a few at a time, and the request to an AI assistant (lib/llm.js).  Scenes: scenes/languages-scripts.py. */
import { page } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
import { clip, rowTest } from './glosses-kit.mjs';
/* global Parseh, ParsehLLM, setHover, openChunk, sideShow, closeChunk, chunkCtx, SRC, DICT, dictSwitch, dictBtn */

const O = {scene: 'languages-scripts', refusals: [...PLAYER.refusals, /\/mt\/[^/]+\/meta\.json$/, /film\/wave$/], storage: PLAYER.storage};

/* ---------------- the readings, by themselves */
page('scripts: the readings over kanji, and the ones that are known', O, async t => {
  await t.open(t.notes.ja);
  await t.see(() => { document.body.insertAdjacentHTML('beforeend', '<div class="p1 tt" id="tt"></div><div id="tc"></div><div class="to" id="to"></div>'); window.R = Parseh.readings({scope: 'book:ja:test', kind: 'book', selector: '.tt'}); });
  const draw = (text, kana) => t.see(([a, b]) => { const e = document.querySelector('#tt'); R.render(e, a, b); return {ruby: [...e.querySelectorAll('ruby')].map(r => [Parseh.baseText(r), r.querySelector('rt').textContent]), base: Parseh.baseText(e), hidden: [...e.querySelectorAll('.reading-known')].map(r => [r.textContent, getComputedStyle(r.querySelector('rt')).visibility])}; }, [text, kana]);   /* global R */
  t.eq(await draw('私は本を読む', 'わたしはほんをよむ'), {ruby: [['私', 'わたし'], ['本', 'ほん'], ['読', 'よ']], base: '私は本を読む', hidden: []}, 'each kanji has its own reading over it, and the text is as it was written');
  await t.see(() => R.controls(document.querySelector('#tc'), '私は本を読む'));
  const known = () => t.see(() => document.querySelector('#tc [data-known-kanji="本"]').click());
  await known();
  t.eq((await draw('私は本を読む', 'わたしはほんをよむ')).hidden, [['本ほん', 'hidden']], 'one that is known loses its reading, alone');
  t.eq((await draw('本を読む本', 'ほんをよむほん')).hidden.length, 2, 'wherever it stands');
  t.eq(await t.see(() => { const e = document.querySelector('#to'); Parseh.readings({scope: 'book:ja:other', kind: 'book', selector: '.to'}).render(e, '本', 'ほん'); return e.querySelectorAll('.reading-known').length; }), 0, 'and not in another book');
  t.eq(await t.see(() => { const e = document.querySelector('#tt'); Parseh.readings({scope: 'book:ja:test', kind: 'book', selector: '.tt'}).render(e, '本', 'ほん'); return e.querySelectorAll('.reading-known').length; }), 1, 'opened again, this one still knows it');
  await known();
  t.eq((await draw('本', 'ほん')).hidden, [], 'pressed again, the reading is back');
  const r = await draw('山へ柴刈りに、', 'やまへしばかりに');
  t.eq([r.ruby.length, r.base], [2, '山へ柴刈りに、'], 'a mark that the reading leaves out is no trouble');
  t.eq((await draw('今日', 'きょう')).ruby, [['今日', 'きょう']], 'a reading that is not a kanji\'s but a word\'s stays over the word');
});
page('scripts: how large the readings are, and how far apart the characters', O, async t => {
  await t.open(t.notes.ja);
  await t.see(() => { document.body.insertAdjacentHTML('beforeend', '<button id="tb">Aa</button><div class="p1" id="tt" style="font-size:16px"><ruby>本<rt>ほん</rt></ruby></div>'); });
  t.eq(await t.see(() => ['ja', 'zh', 'en'].map(c => Parseh.readingFields(c).length)), [3, 1, 0], 'Japanese has three settings of its own, Chinese one, English none');
  const got = await t.see(() => { const T = Parseh.typo({key: 'test_typo', button: document.querySelector('#tb'), fields: Parseh.readingFields('ja')}); window.TY = T;                                              /* global TY */
    const base = parseFloat(getComputedStyle(document.querySelector('#tt')).fontSize); T.set('kanaSize', 200); T.set('cjkSpace', 0.25); return [parseFloat(getComputedStyle(document.querySelector('#tt rt')).fontSize) / base, parseFloat(getComputedStyle(document.querySelector('#tt')).letterSpacing) / base]; });
  t.eq(got, [2, .25], 'a reading twice as large as its kanji, a quarter of a character between two');
  t.eq(await t.see(() => { TY.set('kanaSize', 400); return TY.get().kanaSize; }), 310, 'a size has an end');
  t.eq(await t.see(() => { Parseh.typo({key: 'test_typo', fields: Parseh.readingFields('zh')}).set('cjkSpace', .5); return JSON.parse(localStorage.getItem('test_typo')).kanaSize; }), 310, 'what is set in a Chinese book leaves the readings\' size alone');
  t.eq(await t.see(() => { TY.reset(); return document.documentElement.style.getPropertyValue('--kana-size'); }), '50%', 'put back as it was');
});
page('scripts: the word found in a translated sentence, and the request to an assistant', O, async t => {
  await t.open(t.notes.ja);
  const two = await t.see(() => { const r = {words: [{word: '本', hits: [{headword: '本', senses: ['book']}]}]}; return [Parseh.pairMarkup({src: '本です。', dst: 'It is a book.', matched: ['本']}, r, {code: 'ja', word_sep: ''}, {code: 'en'}), Parseh.pairMarkup({src: 'Art is not a cart. ART!', dst: '<b>art</b>', matched: ['art']}, {words: []}, {code: 'en', word_sep: ' '}, {code: 'en'})]; });
  t.eq([two[0].src.match(/<mark[^>]*>(.*?)<\/mark>/)[1], two[0].dst.match(/<mark[^>]*>(.*?)<\/mark>/)[1]], ['本', 'book'], 'the word is marked in the sentence, and its meaning in the translation');
  t.eq((two[1].src.match(/<mark/g) || []).length, 2, 'whole words, in either case: Art and ART, not cart');
  t.eq(two[1].dst, '&lt;b&gt;art&lt;/b&gt;', 'a translation\'s own signs are letters');
  const said = await t.see(async () => { const e = {pairs: [{src: '本です。', dst: 'It is a book.'}], pairs_more: true, pairs_offset: 0}, all = await ParsehLLM.collectPairs(e, () => Promise.resolve({pairs: [{src: '本を読む。', dst: 'I read a book.'}], pairs_more: false}));
    return ParsehLLM.prompt({sourceName: 'Japanese', targetName: 'English', sentence: '今日は本を読む。', before: ['昨日、本を買った。'], after: ['明日、返す。'], words: [{word: '本', hits: [{headword: '本', translit: 'hon', pos: 'noun', senses: ['book']}]}], pairs: all}); });
  for (const [x, is] of [['Return ONLY the translation', 'only a translation is asked for'], ['昨日、本を買った。', 'the sentence before'], ['明日、返す。', 'the one after'], ['本: hon | noun | book', 'what the dictionary says'], ['本です。', 'the sentences in sight'], ['本を読む。', 'and those not fetched yet']]) t.has(said, x, 'the request: ' + is);
  t.lacks(said.toLowerCase(), 'bergamot', 'and no program of Parseh\'s is named in it');
});

/* ---------------- the two readers' panels */
const more = async t => { const n = () => t.count('#cloud .dict .dpair'), b = '#cloud .dict .dmore', got = [];
  got.push([await n(), await t.count(b)]); await t.press(b); got.push([await n(), await t.count(b)]); await t.press(b); got.push([await n(), await t.count(b)]); return got; };
async function known(t, store, lines) {
  const kana = await t.text('#cloud .kana'), k = await t.attr('#cloud [data-known-kanji]', 'data-known-kanji'), hidden = () => t.see(([l, k]) => [...document.querySelectorAll(l + ' ruby')].filter(r => Parseh.baseText(r) === k).map(r => r.classList.contains('reading-known')), [lines, k]);
  await t.press('#cloud [data-known-kanji]');
  t.eq([await t.text('#cloud .kana'), await t.see(s => JSON.parse(localStorage.getItem(s)), store)], [kana, [k]], 'a kanji known: kept for this one, the whole reading still in the panel');
  t.all(await hidden(), x => x, 'and its reading is gone from the text');
  await t.press('#cloud [data-known-kanji]');
  t.all(await hidden(), x => !x, 'pressed again, it is back');
}
rowTest('scripts: a book\'s panel', O, async t => {
  await t.open(t.notes.ja);
  const n = await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); return SRC.findIndex(s => s && s[1] === '桃を拾って、'); });
  await t.over(`.p1 [data-c="${n}"]`);
  await known(t, 'parseh_known_kanji:book:ja:mini-ja', '.p1');
  t.eq(await more(t), [[3, 1], [8, 1], [10, 0]], 'the translated sentences come three, then five more, then the last two and no button');
  t.eq(await t.count('#cloud .dict .pair-match'), 20, 'the word marked in each, and its meaning');
  await t.see(n => { openChunk(n, document.querySelector(`.row[data-c="${n}"]`)); sideShow(true); }, n); await t.settle();
  t.eq(await t.texts('#chsrcbody h4'), ['what Parseh chose in this sentence', 'dictionary', 'a machine’s reading', 'sentences somebody translated', 'external chatbot'], 'the editor\'s sources, in their order');
  t.has(await t.text('#chside .llmrow-size'), /^about /, 'how long the request is, before it is copied');
  await t.press('#chside .llmrow-copy');
  const got = await clip(t), sentence = await t.see(n => chunkCtx(n).sentence, n);
  t.has(got, /^Parseh prompt · ask · ja → en/, 'copied: its first line says which it is');
  t.eq(await t.attr('#chside .llmrow-size', 'data-chars'), String([...got].length), 'as long as it was said to be');
  for (const x of ['TARGET SENTENCE:', sentence, 'SENTENCES BEFORE:', 'SENTENCES AFTER:', '桃: momo | noun | peach', '桃の例 10']) t.has(got, x, 'it holds ' + x);
  await t.fill('#chside .sllmctl textarea', 'She picked up this peach.'); await t.press('#chside .sllmactions button');
  t.ok(await t.count('#chside .sllmout .shere') > 0, 'the answer put in: the words the dictionary knows are marked');
  await t.see(() => { [...document.querySelectorAll('#chside .sllmout .sput button')].find(b => /whole sentence/.test(b.textContent)).setAttribute('data-whole', ''); }); await t.press('[data-whole]');
  t.has(await t.see(() => document.querySelector('#chen').value), 'She picked up this peach.', 'and it can be put in the meaning');
  await t.see(n => { closeChunk(); openChunk(n + 1, document.querySelector(`.row[data-c="${n + 1}"]`)); }, n); await t.settle();
  t.eq(await t.see(() => document.querySelector('#chside .sllmctl textarea').value), 'She picked up this peach.', 'another phrase of the same sentence has the answer too');
});
rowTest('scripts: a video\'s panel', O, async t => {
  await film(t); await t.open(t.notes.film);
  const w = '#segs .seg[data-i="5"] .w[data-j="0"]', point = async s => { await t.page.mouse.move(1, 1); await t.settle(); await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), s); await t.settle(); const {x, y} = await t.at(s); await t.page.mouse.move(x, y); await t.settle(); };
  await point(w);
  await known(t, 'parseh_known_kanji:video:ja:aB3dE5fG7hI', '#segs');
  const took = await t.see(w => { const rt = document.querySelector(w + ' rt'), text = Parseh.baseText(document.querySelector(w)); let kept; const was = Parseh.copy; Parseh.copy = s => { kept = s; };
    rt.dispatchEvent(new MouseEvent('click', {bubbles: true, shiftKey: true})); Parseh.copy = was; rt.dispatchEvent(new MouseEvent('click', {bubbles: true, ctrlKey: true})); const card = document.querySelector('#afa').value; document.querySelector('#acancel').click(); return [text, kept, card]; }, w);
  t.eq(took.slice(1), [took[0], took[0]], 'copied, or put on a card, a phrase is without its readings');
  await t.settle(); await point(w);
  t.eq(await more(t), [[3, 1], [8, 1], [10, 0]], 'the translated sentences come three, then five more, then the last two and no button');
  await t.press('#cloud .mkedit'); if (!await t.shown('#cloud .eside')) await t.press('#cloud .esrc');
  await t.press('#cloud .llmrow-copy');
  const got = await clip(t);
  for (const x of ['TARGET SENTENCE:', 'SENTENCES BEFORE:', 'SENTENCES AFTER:', '本: hon | noun | book', '本の例 10']) t.has(got, x, 'the request holds ' + x);
  await t.fill('#cloud .sllmctl textarea', 'How much is this book?'); await t.press('#cloud .sllmactions button');
  t.ok(await t.count('#cloud .sllmout .shere') > 0, 'the answer put in: the words the dictionary knows are marked');
  t.ok(await t.count('#cloud .sllmout .sput button') > 0, 'and it can be put in the phrase');
  await t.press('#cloud .ecancel'); await point('#segs .seg[data-i="5"] .w[data-j="1"]'); await t.press('#cloud .mkedit'); if (!await t.shown('#cloud .eside')) await t.press('#cloud .esrc');
  t.eq(await t.see(() => document.querySelector('#cloud .sllmctl textarea').value), 'How much is this book?', 'the other phrase of the caption has the answer too');
});

/* ---------------- a character taken apart */
const MODE = 'body.cd-mode', ROOT = '.cd-root > .cd-node > .cd-glyph', SHOWN = '.cd-dialog[open]';
const name = async (t, words) => { const n = await t.see(w => { document.querySelectorAll('[data-asked]').forEach(e => e.removeAttribute('data-asked')); const b = [...document.querySelectorAll('button')].find(b => b.getClientRects().length && [b.textContent.trim(), b.getAttribute('aria-label')].includes(w)); if (b) b.setAttribute('data-asked', ''); return !!b; }, words); if (!n) throw Error('no button ' + words); await t.press('[data-asked]'); };
/* a word of the test's own in the text, and the page's own clicks and keys counted */
const extra = (t, sel) => t.see(s => { const e = document.createElement('span'); e.className = 'test-extra'; e.textContent = '想かな A𠮷想\u{E0100}'; document.querySelector(s).append(e); window.heard = [0, 0]; document.addEventListener('click', () => heard[0]++); document.addEventListener('keydown', () => heard[1]++); }, sel);                                  /* global heard */
const heardNow = t => t.see(() => { const h = heard; window.heard = [0, 0]; return h; });
const X = c => `.test-extra [data-character="${c}"]`;

page('scripts: a kanji of a book taken apart', O, async t => {
  await t.open(t.notes.ja); await extra(t, '.p1');
  const text = () => t.see(() => document.querySelector('.p1').innerText), was = await text();
  t.eq(await t.count('.cd-char'), 0, 'at first the text is text');
  await name(t, 'Decompose Kanji');
  t.eq([await t.count(MODE), await t.count('rt .cd-char')], [1, 0], 'the mode is on: kanji can be pressed, their readings not');
  t.eq(await t.texts('.test-extra .cd-char'), ['想', '𠮷', '想\u{E0100}'], 'kanji alone, the rare ones and one with a variant sign whole');
  await heardNow(t);
  const {x, y} = await t.at(X('想')); await t.page.keyboard.down('Control'); await t.page.mouse.click(x, y); await t.page.keyboard.up('Control'); await t.settle();
  t.eq([await t.text(ROOT), await t.count('.cd-tree .cd-node')], ['想', 5], 'pressed: it and its four parts, each in its place');
  const said = await t.text('.cd-tree');
  for (const m of ['thought', 'appearance', 'tree; wood', 'eye', 'heart']) t.has(said, m, 'with what each means: ' + m);
  t.has(await t.text('.cd-foot'), 'KanjiVG · CC BY-SA 3.0', 'and whose work it is');
  t.eq((await heardNow(t))[0], 0, 'the page under it heard no click: no card, no copy');
  await name(t, 'Explore components of 相');
  t.eq(await t.text(ROOT), '相', 'a part is opened in its turn');
  await name(t, 'Return to 想');
  t.eq(await t.text(ROOT), '想', 'and left');
  await t.see(() => { document.querySelector('.cd-tree-viewport').focus(); window.heard = [0, 0]; }); await t.key('Space');
  t.eq((await heardNow(t))[1], 0, 'a key pressed there is not the page\'s');
  await t.key('Escape');
  t.eq([await t.count(SHOWN), await t.count(MODE)], [0, 1], 'Escape closes it, and another can be pressed');
  await t.key('Escape');
  t.eq([await t.count(MODE), await t.count('.cd-char'), await text() === was], [0, 0, true], 'Escape again: the text is as it was');
  await name(t, 'Decompose Kanji');
  await t.see(s => document.querySelector(s).focus(), X('𠮷')); await t.key('Enter');
  t.has(await t.text('.cd-content'), 'No component decomposition is available for this character.', 'by the keyboard, one that the pack lacks: it says so');
  t.eq(await t.count('.cd-nav button'), 0, 'with nowhere to go back to');
  await t.key('Escape'); await t.key('Escape');
});
page('scripts: a pack that cannot be read', {...O, refusals: [...O.refusals, /api\/decompose$/]}, async t => {
  await t.open(t.notes.ja); await extra(t, '.p1'); await name(t, 'Decompose Kanji');
  await t.later('the pack cannot be read');
  await t.press(X('想'));
  t.has(await t.text('.cd-content'), 'could not be read. Reinstall it from setup.', 'it says why');
  await t.later('the pack can be read again');
  await name(t, 'Try again');
  t.eq(await t.text(ROOT), '想', 'and asked again it answers');
});
page('scripts: a kanji of a video taken apart', O, async t => {
  await film(t); await t.open(t.notes.film); await extra(t, '#segs .seg[data-i="2"] .fa');
  await name(t, 'Decompose Kanji');
  await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), X('想')); await t.see(() => scrollBy(0, 120)); await t.settle(); await heardNow(t);
  const {x, y} = await t.at(X('想')); await t.page.keyboard.down('Shift'); await t.page.mouse.click(x, y); await t.page.keyboard.up('Shift'); await t.settle();
  t.eq([await t.text(ROOT), (await heardNow(t))[0]], ['想', 0], 'pressed: its parts, and the film is not moved');
  await t.key('Escape');
  await t.see(() => { const e = document.createElement('span'); e.className = 'late'; e.textContent = '想'; document.querySelector('#segs .fa').append(e); }); await t.settle();
  t.eq(await t.count('.late .cd-char'), 1, 'a caption drawn again while the mode is on can be pressed too');
  await name(t, 'Done');
  t.eq(await t.count('.cd-char'), 0, 'done, and nothing of it is left');
});
page('scripts: a hanzi taken apart, in a window as narrow as a phone', O, async t => {
  await t.resize(390, 844); await t.open(t.notes.zh); await extra(t, '.p1');
  await name(t, 'Decompose Hanzi');
  await t.press(X('想'));
  t.eq(await t.text(ROOT), '想', 'pressed: its parts');
  const b = await t.box('.cd-dialog');
  t.ok(b.w <= b.W && b.left >= 0, 'inside the screen', b);
  await name(t, 'Close decomposition'); await name(t, 'Done');
  t.eq(await t.count(MODE), 0, 'and left');
});
for (const [code, noun] of [['ja', 'Kanji'], ['zh', 'Hanzi']])
  page(`scripts: no pack of components, ${code}`, {...O, scene: 'languages-scripts/no pack'}, async t => {
    await t.open(t.notes[code]); await name(t, 'Decompose ' + noun);
    t.has(await t.text('.cd-content'), 'Install character components', 'it says that a pack is wanted');
    t.eq([await t.attr('.cd-content a', 'href'), await t.count(MODE)], ['/settings/reading-help/#character-components-' + code, 0], 'and where, and the text is left as it was');
  });
page('scripts: only where there are characters', O, async t => {
  await t.open(t.notes.en);
  t.eq(await t.count('.cd-toggle'), 0, 'an English book has no such button');
});
page('scripts: a pack got from the Reading help, and taken away', {...O, scene: 'languages-scripts/a pack to install'}, async t => {
  const ROW = '[data-row="components:makemeahanzi"]', open = async () => { await t.open('/settings/reading-help/'); if (!await t.shown(ROW)) await t.press('[data-open="zh"]'); };
  await open();
  await t.press(ROW + ' [data-get]'); if (await t.shown(ROW + ' [data-yes]')) await t.press(ROW + ' [data-yes]');
  await t.move(5000);
  t.eq(await t.count(ROW + ' [data-remove]'), 1, 'got: its row offers to take it away');
  await t.open(t.notes.zh); await extra(t, '.p1'); await name(t, 'Decompose Hanzi'); await t.press(X('想'));
  t.eq([await t.text(ROOT), await t.count('.cd-tree .cd-node')], ['想', 5], 'and a book of the language takes its characters apart');
  await open(); await t.press(ROW + ' [data-remove]');
  t.eq(await t.count(ROW + ' [data-remove]:not([disabled])') + await t.count(ROW + ' [data-yes]') > 0, true, 'taken away: asked first');
  await t.press(ROW + ' [data-yes]');
  t.eq([await t.count(ROW + ' [data-remove]'), await t.count(ROW + ' [data-get]')], [0, 1], 'and it can be got again');
});

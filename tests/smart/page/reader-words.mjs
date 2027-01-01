// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK WHOSE CHUNKS SAY WHERE THEIR WORDS ARE (lib/tex2html.py worded, lib/parseh.js renderWords): each word under its own reading, known or not by itself, looked up as the line
   writes it, made a card of its own; and the chunk's sheet with its strip of words, a proposal, a chunk divided and joined.  Scenes: scenes/reader-words.py. */
/* global Parseh, SRC, setHover, dictSwitch, DICT, dictBtn, dictLine, textOf, chunkData, dvData */
import { page } from '../stage.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';

const book = (name, code, fn, o = {}) => page('words of a chunk: ' + name, {scene: 'word lines/' + code, open: true, refusals: NO_SOUND, expect: [/Blocked script execution in 'about:srcdoc'/], ...o}, fn);
const P1 = n => `.p1 [data-c="${n}"]`, COL = n => `.row[data-c="${n}"] .fa`, wd = w => ` .wd[data-w="${w}"]`;
const value = (t, s) => t.see(s => document.querySelector(s).value, s);
const hidden = (t, s) => t.see(s => { const r = document.querySelector(s + ' ruby.reading-known rt'); return !!r && getComputedStyle(r).visibility === 'hidden'; }, s);
const aside = async t => { await t.page.mouse.move(1, 1); await t.settle(); };
const cloud = async (t, n) => { await aside(t); await t.see(() => setHover(true)); await t.over(P1(n)); await t.move(1000); };
const known = t => t.see(() => [...document.querySelectorAll('#cloud [data-known-word]')].map(b => b.dataset.knownWord));
/* the chunk's sheet, as the pencil opens it */
const sheet = async (t, n) => { await aside(t); await t.see(() => setHover(false)); await t.over('main .pass.p2 ' + COL(n)); await t.press('#chpen', {scroll: false}); };
const save = async t => { await t.press('#chsave'); await t.move(2000); return t.text('#chstat'); }, shut = async t => { await t.key('Escape'); };
const strip = t => value(t, '#chwords .ws-text'), sent = t => t.wrote(/__edit\/chunk/).at(-1).body.fields;
/* a card made of a word (Alt and a click), read and put away */
const card = async (t, sel) => { await aside(t); await t.see(() => setHover(false)); await t.bring(sel); const {x, y} = await t.at(sel); await t.page.keyboard.down('Alt'); await t.page.mouse.click(x, y); await t.page.keyboard.up('Alt'); await t.settle();
  const got = await t.see(() => ['#afa', '#akana', '#atr', '#actx'].map(s => document.querySelector(s).value)); await t.press('#acancel'); return got; };
const around = (t, n) => t.see(s => textOf(document.querySelector(s).closest('.sub').querySelector('.p1')).replace(/\s+/g, ' ').trim(), P1(n));
const row = (t, n) => t.see(n => SRC[n], n);

/* ---------------------------------------------------------------- as it is drawn */
for (const code of ['ja', 'zh']) book('drawn as the page draws them: ' + code, code, async t => {
  const got = await t.see(async ([lines, cases]) => {
    const doc = new DOMParser().parseFromString(await (await fetch('index.html', {cache: 'no-store'})).text(), 'text/html'), blank = Parseh.readings({scope: 'test:nothing', kind: 'book', selector: '.none'});
    const drawn = (text, line) => { const e = document.createElement('span'); return blank.renderWords(e, text, line) ? e.innerHTML : null; }, html = h => { const e = document.createElement('span'); e.innerHTML = h; return e.innerHTML; };
    const inner = s => doc.querySelector(s).innerHTML;
    return {cases: (cases || []).filter(([text, line, made]) => (made === null ? null : html(made)) !== drawn(text, line)), lines: SRC.map(r => r[6]),
      rows: Object.keys(lines).map(n => { const at = `[data-c="${n}"]`, want = drawn(SRC[n][1], SRC[n][6]), d = chunkData(+n); return [n, !!want && inner('.p1 ' + at) === want && inner(`.row${at} .fa`) === want, !doc.querySelector(`.p3 ${at} [data-w]`),
        [...doc.querySelectorAll(at + ' ruby')].every(r => r.parentElement.matches('.wd[data-w]')), Parseh.baseText(document.querySelector('.p1 ' + at)) === SRC[n][1] && d.drawn && d.words === SRC[n][6]]; })};
  }, [t.notes.lines, t.notes.cases]);
  t.eq(got.cases, [], 'the build and the page draw a line the same, or both leave it');
  t.eq(got.rows.filter(r => r.includes(false)), [], 'on the text and in the chunk\'s column a word at a time, with no reading over the whole; the passes to read alone are plain; and the text is what it was');
  t.eq(got.lines.map((l, n) => [n, l]).filter(([n, l]) => l !== (t.notes.lines[n] || (code === 'ja' && n === 17 ? '家(いえ) を' : ''))), [], 'the page has each line, and no more');
  if (code === 'ja') {
    t.eq(await t.see(() => [4, 17].map(n => { const e = document.querySelector(`.p1 [data-c="${n}"]`); return [!!e.querySelector('[data-w]'), e.querySelector('.wd > ruby rt').textContent]; })), [[false, 'す'], [false, 'いえ']], 'a chunk with no line is as ever, and so is one whose line is not its text');
    return;
  }
  t.eq(await t.see(() => [0, 3].map(n => document.querySelector(`.p5 [data-c="${n}"]`).getAttribute('lang'))), ['zh-Latn', null], 'pinyin is said to be Latin letters, where there are words');
  t.has(await t.see(() => getComputedStyle(document.querySelector('.row[data-c="1"] .wd rt')).fontFamily), 'system-ui', 'and set as such');
});

/* ---------------------------------------------------------------- known, a word at a time */
book('known one by one', 'ja', async t => {
  await cloud(t, 6);
  t.eq([await known(t), await t.count('#cloud [data-known-kanji]')], [['山(やま)', '柴刈り(しばかり)'], 0], '«I know this» is a word\'s, not a kanji\'s');
  t.eq(await t.text('#cloud .kana'), 'やまへしばかりに', 'the whole reading is in the cloud');
  await t.press('#cloud [data-known-word="山(やま)"]', {scroll: false});
  for (const s of [P1(6), COL(6)]) t.eq([await hidden(t, s + wd('山(やま)')), await t.count(s + wd('柴刈り(しばかり)') + ' ruby.reading-known')], [true, 0], s + ': its reading goes, and no other');
  await cloud(t, 8);
  await t.press('#cloud [data-known-word="川(かわ)"]', {scroll: false});
  t.eq(await hidden(t, P1(11) + wd('川(かわ)')), true, 'wherever the word is');
  for (const n of [4, 17]) { await cloud(t, n); t.eq([await t.count('#cloud [data-known-kanji]') > 0, await known(t)], [true, []], `chunk ${n}, with no line that draws: a kanji at a time, as ever`); }
  await t.reload();
  t.eq([await hidden(t, P1(6) + wd('山(やま)')), await hidden(t, COL(11) + wd('川(かわ)')), await t.count(P1(6) + wd('柴刈り(しばかり)') + ' ruby.reading-known')], [true, true, 0], 'opened again it is so still');
});
book('known one by one, in Chinese', 'zh', async t => {
  await cloud(t, 1);
  t.eq(await known(t), ['山(shān)', '下(xià)'], 'a word at a time');
  await t.press('#cloud [data-known-word="山(shān)"]', {scroll: false});
  t.eq(await hidden(t, P1(1) + wd('山(shān)')), true, 'its pinyin goes');
  await cloud(t, 3);
  t.eq(await t.count('#cloud .reading-controls'), 0, 'a chunk with no line offers nothing of it');
});

/* ---------------------------------------------------------------- looked up */
book('looked up', 'ja', async t => {
  await t.see(() => { if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); });
  await cloud(t, 24);
  t.eq(await t.see(() => [...document.querySelectorAll('#cloud .dict .dwd')].map(e => e.textContent)).then(h => h.includes('二人 ふたり')), true, 'the word is headed as the line writes it, its reading beside it');
  t.has(await t.text('#cloud .dict'), 'two people', 'with what it means');
  const pairs = () => t.see(() => (document.querySelector('#cloud .dict').textContent.match(/The two are friends/g) || []).length), few = await pairs();
  await t.see(() => document.querySelector('#cloud .dict .dmore').scrollIntoView({block: 'nearest'}));
  await t.press('#cloud .dict .dmore', {scroll: false});
  t.ok(few > 0 && await pairs() > few, 'and more sentences when they are asked for', [few, await pairs()]);
  await sheet(t, 24);
  await t.press('#chsrc');
  t.eq(await t.see(() => { const w = [...document.querySelectorAll('#chsrcbody .sword')].find(e => e.textContent === '二人 ふたり'); return !!w && w.nextElementSibling.classList.contains('srow'); }), true, 'beside the chunk\'s sheet too');
  await shut(t);
  await sheet(t, 4);
  if (!await t.shown('#chside')) await t.press('#chsrc');
  const line = Object.fromEntries(await t.see(() => SRC.map(r => [r[1], r[6] || null]))), asked = t.asked.filter(a => /__lookup$/.test(a.path) && !a.body.about && !a.body.read_here).map(a => a.body);
  t.eq([asked.some(b => b.words), asked.some(b => !b.words), asked.filter(b => (b.words || null) !== line[b.text])], [true, true, []], 'each is asked with its chunk\'s line, and one without a line without');
});
book('looked up, in Chinese', 'zh', async t => {
  await sheet(t, 1);
  await t.press('#chsrc');
  t.eq([...new Set(t.asked.filter(a => /__lookup$/.test(a.path) && a.body.text === '山下').map(a => a.body.words))], ['山(shān) 下(xià)'], 'with the line, its pinyin in it');
});
book('what an analyzer made of a word', 'ja', async t => {
  const got = await t.see(() => {
    const own = {word: '二人', hits: [], tried: ['二人']}, x = (e, s) => (e.querySelector(s) || {}).textContent;
    const none = dictLine({...own, machine: {lemma: '', others: ['二人', '人'], pos: '', grammar: '', who: 'UDPipe', here: false}});
    const found = dictLine({...own, hits: [{headword: '二人', pos: 'noun', senses: ['two people'], fits: true}, {headword: '人', pos: 'verb', senses: ['x']}], via: 'as written', machine: {lemma: '二人', others: ['人'], pos: 'noun', here: true, grammar: 'singular', who: 'UDPipe'}});
    return [x(none, '.dmachine'), x(none, '.dposhere'), x(found, '.dposhere'), found.querySelector('.dposhere').title, x(found, '.dmachine'), [...found.querySelectorAll('.dhit')].map(e => [e.classList.contains('fits'), x(e, '.dfits')]), x(dictLine(own), '.dmachine')];
  });
  t.has(got[0], 'can be 二人, 人 (UDPipe)', 'a word not found: what it can be, and who says so');
  t.eq([got[1] ?? null, got[2]], [null, 'noun'], 'what part of speech it is, only where it was read in the sentence');
  t.has(got[3], 'UDPipe read this word as a noun in this sentence', 'and by whom');
  t.has(got[4], 'from 二人 · singular · can also be 人 (UDPipe)', 'the rest under it');
  t.eq([got[5].map(r => [r[0], r[1] ?? null]), got[6] ?? null], [[[true, 'fits this sentence'], [false, null]], null], 'the entry that fits says so; with no analyzer nothing is said');
});

/* ---------------------------------------------------------------- cards */
book('a card of one word', 'ja', async t => {
  const six = await row(t, 6), four = await row(t, 4), bad = await row(t, 17), about = await around(t, 6);
  t.lacks(about, 'やま', '(the sentence, without its readings)');
  t.eq(await card(t, P1(6) + wd('柴刈り(しばかり)')), ['柴刈り', 'しばかり', six[3], about], 'its own writing and reading, in its sentence');
  t.eq(await card(t, COL(6) + wd('山(やま)')), ['山', 'やま', six[3], about], 'from the column too');
  await t.see(() => { SRC[6][6] = '山へ(やまへ) 柴刈りに(しばかりに) 、'; });
  t.eq((await card(t, P1(6) + wd('柴刈り(しばかり)'))).slice(0, 2), ['柴刈り', 'しばかり'], 'it is the word that is seen, whatever the line has become');
  t.eq([await card(t, P1(4) + ' .wd'), await card(t, P1(17) + ' .wd')], [['住んでいました', four[2], four[3], await around(t, 4)], ['家に', bad[2], bad[3], await around(t, 17)]], 'a chunk with no line that draws is a card whole');
});
book('a card of one word, in Chinese', 'zh', async t => t.eq(await card(t, P1(2) + wd('一个(yí ge)')), ['一个', '', 'yí ge', await around(t, 2)], 'its pinyin is its transliteration'));

/* ---------------------------------------------------------------- the chunk's sheet */
book('written in the chunk\'s sheet', 'ja', async t => {
  const NEW = '山(さん) へ 柴刈り(しばかり) に 、', six = await row(t, 6);
  await sheet(t, 6);
  t.eq([await t.shown('#chwordsrow'), await strip(t), await t.shown('#chwords .ws-propose')], [true, six[6], true], 'its words, and a proposal to be asked for');
  t.page.on('dialog', d => d.accept());
  await t.press('#chwords .ws-propose');
  t.eq([await strip(t), t.wrote(/words\/propose/).at(-1).body], [NEW, {text: '山へ柴刈りに、', reading: 'やまへしばかりに'}], 'proposed from the text and its reading');
  t.has(await save(t), /chunk's reading/, 'saved; the reading now differs from the chunk\'s, which is said');
  t.eq([sent(t), (await row(t, 6))[6], await strip(t)], [{words: NEW}, NEW, NEW], 'the line alone was sent, and is the page\'s');
  t.has(await t.later('the book\'s own text'), '{' + NEW + '}', 'and the book\'s');
  for (const s of [P1(6), COL(6)]) t.eq(await t.text(s + wd('山(さん)') + ' rt'), 'さん', s + ': drawn again');
  await t.fill('#chfa', '山へ柴刈りに。');
  t.eq(await t.count('#chwords .ws-note .ws-err'), 1, 'the text changed: the strip says that they differ');
  await t.press('#chrevert');
  t.eq([await value(t, '#chfa'), await strip(t), await t.count('#chwords .ws-note .ws-err')], [six[1], NEW, 0], 'taken back, both');
  await shut(t);
  await sheet(t, 24);
  await t.fill('#chfa', '二人は、');
  t.has(await save(t), 'words: the words do not reproduce the text', 'a text that is not its words\' is not saved');
  t.eq(sent(t), {fa: '二人は、', words: '二人(ふたり) は'}, '(the two were sent together)');
  await shut(t);
}, {refusals: [...NO_SOUND, /__edit\/chunk/]});
book('what a save sends', 'ja', async t => {
  await cloud(t, 8);
  await t.press('#cloud [data-known-word="川(かわ)"]', {scroll: false});
  await sheet(t, 8);
  await t.fill('#chen', 'to the river, to do the washing');
  await save(t);
  t.eq([sent(t), await hidden(t, P1(8) + wd('川(かわ)'))], [{en: 'to the river, to do the washing'}, true], 'the meaning alone; a word known stays known when the chunk is drawn again');
  await shut(t);
  await sheet(t, 4);
  await t.fill('#chen', 'were living there.');
  await save(t);
  t.eq([sent(t), await t.see(() => { const e = document.querySelector('.p1 [data-c="4"]'); return [!!e.querySelector('[data-w]'), e.querySelector('.wd > ruby rt').textContent]; })], [{en: 'were living there.'}, [false, 'す']], 'a chunk with no line sends none, and is drawn as ever');
  await shut(t);
  await sheet(t, 13);
  await t.fill('#chwords .ws-text', '大きな(おおきな) 桃(もも) が');
  await save(t);
  t.eq([sent(t), await t.text(P1(13) + wd('桃(もも)') + ' rt'), await t.count('[data-c="13"] ruby .wd')], [{words: '大きな(おおきな) 桃(もも) が'}, 'もも', 0], 'given one, it is drawn from it at once');
});
book('written in the chunk\'s sheet, in Chinese', 'zh', async t => {
  await sheet(t, 1);
  await t.fill('#chwords .ws-text', '山(shān) 下(shàng)');
  t.eq(await t.count('#chwords .ws-note .ws-warn'), 1, 'words that differ from the chunk\'s pinyin: said');
  await t.fill('#chtr', 'shān shàng');
  t.eq([await t.count('#chwords .ws-note .ws-warn'), await strip(t)], [0, '山(shān) 下(shàng)'], 'the same again: not');
  await shut(t);
  for (const [line, want] of [['村子(cūnzi) 里(lǐ)', ['zh-Latn', true]], ['', [null, false]]]) {
    await sheet(t, 3);
    await t.fill('#chwords .ws-text', line);
    t.has(await save(t), 'saved words', line ? 'words given' : 'and taken away');
    await shut(t);
    t.eq(await t.see(() => [document.querySelector('.p5 [data-c="3"]').getAttribute('lang'), !!document.querySelector('.p1 [data-c="3"] [data-w]')]), want, 'and it is drawn so');
  }
});

/* ---------------------------------------------------------------- divided and joined */
const boxes = t => t.see(() => [...document.querySelectorAll('#dvpair textarea[data-k="words"]')].map(e => e.value));
const second = t => t.see(() => { const v = {kana: 'しばかりに', tr: 'shibakari ni,', en: 'to cut firewood,'}; for (const e of document.querySelectorAll('#dvpair .dvcol:nth-child(2) textarea')) if (!e.value.trim() && v[e.dataset.k]) { e.value = v[e.dataset.k]; e.dispatchEvent(new Event('input', {bubbles: true})); } });
const divide = async t => { await t.press('#dvdo'); await t.move(2000); t.eq(await t.text('#dvdo'), 'reload the reader', 'written'); await t.press('#dvdo'); await t.move(1000); };
book('a chunk cut in two', 'ja', async t => {
  await sheet(t, 6);
  await t.press('#chsplit');
  await t.press(`#dvwhere .dvcut:nth-of-type(${await t.see(() => dvData.cuts.findIndex(c => c.a === '山へ') + 1)})`);
  t.eq(await boxes(t), ['山(やま) へ', '柴刈り(しばかり) に 、'], 'its line is cut where its text is');
  await second(t);
  await divide(t);
  t.eq([(await row(t, 6))[6], (await row(t, 7))[6]], ['山(やま) へ', '柴刈り(しばかり) に 、'], 'and each has its own');
  await sheet(t, 4);
  await t.press('#chsplit');
  await t.press('#dvwhere .dvcut');
  t.eq(await boxes(t), [], 'one with no line has no box for it');
});
book('two chunks joined', 'ja', async t => {
  await sheet(t, 11);
  await t.press('#chjoin');
  t.eq(await boxes(t), ['川(かわ) で 洗濯(せんたく) を して いる と 、'], 'two lines, end to end');
  await divide(t);
  t.eq((await row(t, 11))[6], '川(かわ) で 洗濯(せんたく) を して いる と 、', 'and the chunk has it');
  await sheet(t, 8);
  await t.press('#chjoin');
  t.eq(await boxes(t), [''], 'where one of the two has none, neither has the one they become');
  await divide(t);
  t.eq((await row(t, 8))[6], '', 'joined all the same');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS OF A PHRASE (lib/parseh.js over lib/wordline.js), by themselves on a Japanese book's page: drawn each with its reading,
   the readings of the known ones hidden (renderWords, wordControls); and the strip where a person cuts, joins and reads
   them (Parseh.wordstrip).  Scene: scenes/languages-scripts.py. */
import { page } from '../stage.mjs';
/* global Parseh, ParsehWordline, R */

const O = {scene: 'languages-scripts', refusals: [/timings\.json/, /\/mt\/[^/]+\/meta\.json$/]};
/* a page of its own under the book's: two texts, two panels, a place for strips */
const start = async t => {
  await t.open(t.notes.ja);
  await t.see(() => {
    document.body.insertAdjacentHTML('beforeend', '<section id="own" style="position:fixed;inset:0;z-index:99999;overflow:auto;background:Canvas;padding:24px"><div class="p1 ow" id="text"></div><div class="p1 ow" id="more"></div><div id="c1"><div class="mkrow"></div></div><div id="c2"></div><div id="strips"></div></section>');
    window.own = (scope, selector = '.ow', kind = 'book') => Parseh.readings({scope, kind, selector});
    window.known = id => [...document.querySelectorAll(id + ' .wd[data-w]')].filter(w => w.querySelector('ruby.reading-known')).map(w => w.dataset.w);
    window.R = window.own('book:ja:words');
  });
};
/* global own, known */

page('words: drawn with their readings', O, async t => {
  await start(t);
  const draw = (fa, line) => t.see(([fa, line]) => { const e = document.querySelector('#text'), ok = R.renderWords(e, fa, line); return {ok, w: [...e.querySelectorAll('.wd')].map(w => w.dataset.w), k: [...e.querySelectorAll('.wd')].map(w => w.dataset.k).join(''), ruby: [...e.querySelectorAll('ruby')].map(r => [Parseh.baseText(r), r.querySelector('rt').textContent]), base: Parseh.baseText(e), bad: e.classList.contains('words-bad')}; }, [fa, line]);
  t.eq(await draw('山へ柴刈りに、', '山(やま) へ 柴刈り(しばかり) に 、'), {ok: true, w: ['山(やま)', 'へ', '柴刈り(しばかり)', 'に', '、'], k: '01234', ruby: [['山', 'やま'], ['柴刈り', 'しばかり']], base: '山へ柴刈りに、', bad: false}, 'one piece a word, in order, a reading over each that has one, the text as it was');
  t.eq((await draw('私は 本を', '私(わたし) は 本(ほん) を')).base, '私は 本を', 'a space of the text stays');
  t.eq(await t.see(() => [...document.querySelector('#text').childNodes].map(n => n.nodeType === 3 ? n.data : 1)), [1, 1, ' ', 1, 1], 'between the words, of neither');
  const paren = await draw('(注)', '((注))'); t.eq([paren.ok, paren.w, paren.base], [true, ['((注))'], '(注)'], 'a bracket that is the text\'s own');
  const wide = await draw('𠮷野家', '𠮷(よし) 野家(のや)'); t.eq([wide.ok, wide.k, wide.base], [true, '01', '𠮷野家'], 'a rare kanji is one character');
  const plain = {ok: false, w: [], k: '', ruby: []};
  t.eq(await draw('山へ', '山(やま)'), {...plain, base: '山へ', bad: true}, 'a line that is not this text\'s: the plain text, marked');
  t.eq(await draw('山へ', '山(やま'), {...plain, base: '山へ', bad: true}, 'so with one that cannot be read');
  const good = await draw('山へ', '山(やま) へ'); t.eq([good.ok, good.bad], [true, false], 'a good one takes the mark away');
  t.eq(await draw('山(', '山(('), {...plain, base: '山(', bad: true}, 'a word that nothing could name: plain');
  t.eq(await t.see(() => { const W = window.ParsehWordline, e = document.querySelector('#text'); delete window.ParsehWordline; try { return [R.renderWords(e, '山へ', '山(やま) へ'), e.textContent]; } finally { window.ParsehWordline = W; } }), [false, '山へ'], 'without the script that reads such lines: plain');
  t.eq(await t.see(() => { localStorage.setItem('parseh_known_word:book:ja:early', '["本(ほん)"]'); const W = window.ParsehWordline; delete window.ParsehWordline; let r; try { r = own('book:ja:early'); } finally { window.ParsehWordline = W; } const e = document.createElement('div'); return [r.renderWords(e, '本', '本(ほん)'), !!e.querySelector('ruby.reading-known')]; }), [true, true], 'where that script comes after, the words that are known are known all the same');
});

page('words: the ones that are known', O, async t => {
  await start(t);
  const KW = 'parseh_known_word:book:ja:words', KK = 'parseh_known_kanji:book:ja:words';
  const kept = () => t.see(k => JSON.parse(localStorage.getItem(k)), KW), hidden = id => t.see(id => known(id), id);
  const elsewhere = (key, v) => t.see(([key, v]) => { localStorage.setItem(key, JSON.stringify(v)); dispatchEvent(new StorageEvent('storage', {key})); }, [key, v]);
  const btn = (id, w) => t.see(([id, w]) => { const b = document.querySelector(`${id} [data-known-word="${w}"]`); return [b.textContent, b.getAttribute('aria-pressed')]; }, [id, w]), press = (id, w) => t.press(`${id} [data-known-word="${w}"]`);
  await t.see(() => { const l = '本(ほん) を 読む(よむ) 本(ほん)'; R.renderWords(document.querySelector('#text'), '本を読む本', l); R.wordControls(document.querySelector('#c1'), l); });
  t.eq(await t.see(() => [...document.querySelectorAll('#c1 [data-known-word]')].map(b => b.dataset.knownWord)), ['本(ほん)', '読む(よむ)'], 'one button for each word with a reading');
  t.eq(await btn('#c1', '本(ほん)'), ['本: I know this', 'false'], 'which says what it does');
  t.eq(await t.see(() => { const m = document.querySelector('#c1 .mkrow'); return [m.previousElementSibling.querySelector('small').textContent, !!m.previousElementSibling.querySelector('button')]; }), ['For this book. A word marked here hides its reading wherever it appears.', true], 'over the panel\'s own buttons, saying how far it goes');
  await press('#c1', '読む(よむ)');
  t.eq([await kept(), await hidden('#text')], [['読む(よむ)'], ['読む(よむ)']], 'pressed: that word alone loses its reading, and it is kept');
  t.eq(await t.see(() => getComputedStyle(document.querySelector('#text .reading-known rt')).visibility), 'hidden', 'the reading cannot be seen');
  t.eq(await btn('#c1', '読む(よむ)'), ['読む: show reading', 'true'], 'its button now shows it');
  await press('#c1', '本(ほん)'); t.eq((await hidden('#text')).filter(w => w === '本(ほん)').length, 2, 'a word that stands twice: both');
  await press('#c1', '本(ほん)'); await press('#c1', '読む(よむ)'); t.eq([await kept(), await hidden('#text')], [[], []], 'pressed again, all is back');
  await t.see(() => { R.renderWords(document.querySelector('#more'), '山山', '山(やま) 山(さん)'); R.wordControls(document.querySelector('#c2'), '山(やま) 山(さん)'); const b = document.createElement('button'); b.id = 'stray'; b.dataset.knownWord = '山(やま)'; b.textContent = 'untouched'; document.querySelector('#own').append(b); });
  await press('#c2', '山(やま)');
  t.eq([await t.count('#c2 [data-known-word]'), await hidden('#more'), await t.text('#stray')], [2, ['山(やま)'], 'untouched'], 'the same kanji read otherwise is another word; a button that is not of these panels is left alone');
  await elsewhere(KK, ['川', '見']);
  await t.see(() => R.renderWords(document.querySelector('#more'), '山川を見るテレビ山川', '山(やま) 川(かわ) を 見る(みる) テレビ(てれび) 山川(やまかわ)'));
  t.eq(await hidden('#more'), ['山(やま)', '川(かわ)', '見る(みる)'], 'a word is known also where every kanji of it is');
  await t.see(() => { document.querySelector('#c2').textContent = ''; own('book:ja:words').wordControls(document.querySelector('#c2'), '川(かわ)'); });
  t.eq(await btn('#c2', '川(かわ)'), ['川: show reading', 'true'], 'and its button says so'); await press('#c2', '川(かわ)');
  t.eq([(await kept()).includes('川(かわ)'), (await hidden('#more')).includes('川(かわ)')], [false, true], 'which does not make the kanji unknown, nor keeps the word twice');
  await elsewhere(KW, ['テレビ(てれび)']);
  t.eq([(await hidden('#more')).includes('テレビ(てれび)'), (await hidden('#more')).includes('山(やま)')], [true, false], 'marked in another tab: here too');
  t.eq(await btn('#c1', '本(ほん)'), ['本: I know this', 'false'], 'and the buttons with it');
  t.eq(await t.see(([KW, KK]) => { localStorage.setItem(KK, '[]'); localStorage.setItem(KW, JSON.stringify(['本(ほん)', ' 読む(よむ) ', 'x y', '山(やま) 川(かわ)', '山(やま', 42, null, {}])); own('book:ja:words').renderWords(document.querySelector('#text'), '本読む山川', '本(ほん) 読む(よむ) 山(やま) 川(かわ)'); return known('#text'); }, [KW, KK]), ['本(ほん)', '読む(よむ)'], 'of what is kept, only what is one word counts');
  t.eq(await t.see(() => { const e = document.createElement('div'); own('book:ja:other', '.other').renderWords(e, '本', '本(ほん)'); return e.querySelectorAll('.reading-known').length; }), 0, 'in another book nothing is known');
  t.eq(await t.see(() => { const r = own('book:ja:other', '.other'), e = document.createElement('div'), row = r.wordControls(e, '本(ほん) を'), b = row.querySelector('button'), was = b.textContent; document.querySelector('#own').append(e); r.apply(); b.click(); const now = b.textContent; b.click(); e.remove(); return [was, now]; }), ['本: I know this', '本: show reading'], 'a panel made before it is on the page follows once it is');
  t.eq(await t.see(() => ['へ に', '本(ほん', '山(( 本(ほん)'].map(l => R.wordControls(document.createElement('div'), l))), [null, null, null], 'no buttons where no word has a reading, nor for a line that cannot be read');
  t.eq(await t.see(() => { const e = document.createElement('div'); document.querySelector('#own').append(e); localStorage.setItem('parseh_known_word:video:zh:t', '["茶(chá)"]'); own('video:zh:t', '.none', 'video').renderWords(e, '一杯茶', '一(yì) 杯(bēi) 茶(chá)'); const a = [...e.querySelectorAll('ruby.reading-known rt')].map(x => getComputedStyle(x).visibility); e.innerHTML = '<span class="wd"><ruby class="reading-known">本<rt>ほん</rt></ruby></span>'; const c = getComputedStyle(e.querySelector('rt')); return [a, c.visibility, c.userSelect !== 'none']; }), [['hidden'], 'visible', true], 'in Chinese too, outside a book\'s text; a piece that is no such word is as ever');
  t.eq(await t.see(KK => { localStorage.setItem(KK, '["本"]'); const e = document.querySelector('#more'); own('book:ja:words').render(e, '本を読む', 'ほんをよむ'); return e.querySelectorAll('ruby.reading-known').length; }, KK), 1, 'a phrase with no words goes by its kanji');
});

/* ---------------- the strip */
const make = (t, o) => t.see(o => { const {chooses, says, ...rest} = o; window.said = []; window.offer = says;
  const s = Parseh.wordstrip({...rest, ...(chooses ? {propose: async () => { if (window.offer === null) throw Error('no analyzer here'); return window.offer; }} : {}), onchange: (line, res) => window.said.push([line, res.warnings.map(w => w.code), res.errors.length])}); window.S = s; const p = document.querySelector('#strips'); p.textContent = ''; p.append(s.el); }, o);
/* global S */
const state = t => t.see(() => { const q = s => [...S.el.querySelectorAll(s)], f = document.activeElement, note = S.el.querySelector('.ws-note');
  return {line: S.value(), words: q('.ws-surf').map(e => e.textContent), reads: q('.ws-read').map(e => e.value), box: S.el.querySelector('.ws-text').value, errors: q('.ws-note .ws-err').map(e => e.textContent), warnings: q('.ws-note .ws-warn').length, note: note.hidden ? '' : note.textContent,
    at: [f.className, q('.ws-chip').indexOf(f.closest('.ws-chip'))], dim: S.el.querySelector('.ws-chips').classList.contains('ws-stale'), told: window.said.length}; });
const line = async t => (await state(t)).line, W = '#strips ', nth = (sel, n) => t => t.see(([sel, n]) => { document.querySelectorAll('[data-nth]').forEach(e => e.removeAttribute('data-nth')); document.querySelectorAll('#strips ' + sel)[n].setAttribute('data-nth', ''); }, [sel, n]);
const chip = async (t, sel, n) => { await nth(sel, n)(t); return '[data-nth]'; };
const hands = async (t, n, key) => { await t.see(s => document.querySelector(s).focus(), await chip(t, '.ws-surf', n)); await t.key(key); return line(t); };
const cut = async (t, n, k) => { await t.over(await chip(t, '.ws-chip', n)); await t.see(([n, k]) => { const c = document.querySelectorAll('#strips .ws-chip')[n].querySelectorAll('.ws-cut'); document.querySelectorAll('[data-cut]').forEach(e => e.removeAttribute('data-cut')); c[k].setAttribute('data-cut', ''); }, [n, k]); await t.press('[data-cut]'); };
const JA = {fa: '山へ柴刈りに、', value: '山(やま) へ 柴刈り(しばかり) に 、', reading: 'やまへしばかりに', reorders: false, door: 'book'};

page('strip: cut, joined, moved, read', O, async t => {
  await start(t); await make(t, {...JA, lang: t.notes.langs.ja});
  await t.see(() => { window.arrows = 0; document.addEventListener('keydown', e => { if (/^Arrow/.test(e.key)) window.arrows++; }); });
  let s = await state(t);
  t.eq([s.words, s.reads, s.note, s.box], [['山', 'へ', '柴刈り', 'に', '、'], ['やま', '', 'しばかり', '', ''], '', JA.value], 'a piece for each word, with its reading; nothing to say of it');
  t.eq(await t.see(() => [S.el.dataset.lang, S.el.querySelector('.ws-chips').dir, S.el.querySelector('.ws-read').placeholder, S.el.querySelector('.ws-text').hidden, S.el.querySelector('.ws-propose').hidden]), ['ja', 'ltr', 'kana', true, true], 'in Japanese; the line as text is shut, and nothing is proposed where nobody can');
  await t.page.mouse.move(1, 1); await t.settle();
  t.eq(await t.see(() => getComputedStyle(document.querySelectorAll('#strips .ws-chip')[2].querySelector('.ws-cut')).visibility), 'hidden', 'where a word can be cut is not seen');
  await t.over(await chip(t, '.ws-chip', 2));
  t.eq(await t.see(() => [...document.querySelectorAll('#strips .ws-chip')[2].querySelectorAll('.ws-cut')].map(c => getComputedStyle(c).visibility)), ['visible', 'visible'], 'until the pointer is on it: between each two characters');
  await cut(t, 2, 0); s = await state(t);
  t.eq([s.line, s.words, s.at, s.told], ['山(やま) へ 柴(しばかり) 刈り に 、', ['山', 'へ', '柴', '刈り', 'に', '、'], ['ws-read', 3], 1], 'cut: the reading stays with the first, the second waits for its own');
  t.eq([s.errors, s.warnings, s.box === s.line], [[], 1, true], 'and that it has none is said'); t.eq(await t.see(() => window.said[0]), ['山(やま) へ 柴(しばかり) 刈り に 、', ['no_reading'], 0], 'the editor is told of the line and of that');
  await t.page.keyboard.type('かり'); await t.settle(); t.eq(await line(t), '山(やま) へ 柴(しばかり) 刈り(かり) に 、', 'the reading typed is in the line');
  await t.press(await chip(t, '.ws-join', 2)); s = await state(t); t.eq([s.line, s.at], ['山(やま) へ 柴刈り(しばかりかり) に 、', ['ws-read', 2]], 'joined: words and readings run together');
  t.eq(await hands(t, 3, 'ArrowLeft'), '山(やま) へ 柴刈(しばかりかり) りに 、', 'the left arrow takes a character from the word before'); t.eq((await state(t)).at, ['ws-surf', 3], 'and stays on its word');
  t.eq(await hands(t, 3, 'ArrowRight'), '山(やま) へ 柴刈り(しばかりかり) に 、', 'the right one gives it back');
  t.eq([await hands(t, 3, 'ArrowRight'), await hands(t, 1, 'ArrowLeft'), await hands(t, 0, 'ArrowLeft')], Array(3).fill('山(やま) へ 柴刈り(しばかりかり) に 、'), 'no word is left empty, and the first has none before it');
  t.eq(await t.see(() => window.arrows), 0, 'the page itself never hears those arrows');
});

page('strip: as text, and what is said of it', O, async t => {
  await start(t); await make(t, {...JA, lang: t.notes.langs.ja});
  await t.press(W + '.ws-astext'); t.eq(await t.shown(W + '.ws-text'), true, 'the line can be written as text');
  await t.fill(W + '.ws-text', '山(やま) へ 柴刈り(しばかり) に、'); let s = await state(t);
  t.eq([s.words, s.line, s.dim, s.told > 0], [['山', 'へ', '柴刈り', 'に、'], '山(やま) へ 柴刈り(しばかり) に、', false, true], 'the pieces follow'); t.eq([s.errors, s.warnings], [[], 1], 'a comma run into a word is said');
  await t.fill(W + '.ws-text', '山(やま'); s = await state(t); t.eq([s.words.length, s.line, s.dim, s.errors.length], [4, '山(やま', true, 1], 'one that cannot be read: the pieces stay, dimmed, and it says why');
  await t.fill(await chip(t, '.ws-read', 0), 'さん'); s = await state(t); t.eq([s.box, s.dim], ['山(さん) へ 柴刈り(しばかり) に、', false], 'a piece changed writes the text again');
  await t.see(() => S.set('山(やま) へ')); const n = await state(t); t.eq([n.words, n.told, n.errors.length], [['山', 'へ'], s.told, 1], 'put there by the editor, it is not told back'); t.has(n.errors[0], 'do not reproduce', 'words that are not the phrase\'s: it says so');
  await t.see(v => S.set(v), JA.value); s = await state(t); t.eq([s.note, s.errors, s.warnings], ['', [], 0], 'a good line: nothing');
  await t.see(() => S.set('')); s = await state(t); t.eq([s.words, s.note, await t.shown(W + '.ws-hand')], [[], 'This chunk has no words yet.', true], 'none yet: it says so, and they can be made by hand');
  await t.press(W + '.ws-hand'); s = await state(t); t.eq([s.line, s.words, s.errors, s.at[0], await t.shown(W + '.ws-hand')], [JA.fa, [JA.fa], [], 'ws-surf', false], 'by hand: one piece, the whole phrase, to be cut');
  await make(t, {lang: t.notes.langs.ja, fa: '私は 本を　読む', value: '', door: 'video'}); await t.press(W + '.ws-hand');
  t.eq(await t.see(() => { const v = S.value(); S.destroy(); return [v, S.el.isConnected]; }), ['私は本を読む', false], 'its spaces are left out; closed, the strip is gone');
  await make(t, {lang: t.notes.langs.ja, fa: '山', value: '山(やま', door: 'book'}); s = await state(t); t.eq([s.dim, s.errors.length], [true, 1], 'opened on a line that cannot be read, it says so');
  await make(t, {lang: t.notes.langs.ja, fa: '山', value: '', door: 'book'}); await t.press(W + '.ws-hand'); await t.fill(W + '.ws-read', '(や'); t.has((await state(t)).errors[0], 'cannot be written', 'so for a reading that a line cannot hold');
  t.has(await t.see(L => { const W = window.ParsehWordline; delete window.ParsehWordline; try { return Parseh.wordstrip({lang: L, fa: '山', value: '山(やま)', door: 'book'}).el.querySelector('.ws-note .ws-err').textContent; } finally { window.ParsehWordline = W; } }, t.notes.langs.ja), 'wordline.js', 'with nothing to check it, it does not look well');
});

page('strip: a rare kanji, and right to left', O, async t => {
  await start(t); await make(t, {lang: t.notes.langs.ja, fa: '𠮷野家', value: '𠮷野家(よしのや)', door: 'book'});
  t.eq(await t.count(W + '.ws-cut'), 2, 'three characters: two places to cut'); await cut(t, 0, 0); t.eq(await line(t), '𠮷(よしのや) 野家', 'after it, not in it');
  t.eq([await hands(t, 1, 'ArrowLeft'), await hands(t, 1, 'ArrowRight')], ['𠮷(よしのや) 野家', '𠮷野(よしのや) 家'], 'it is a whole word; the next character can join it');
  await make(t, {lang: {...t.notes.langs.ja, dir: 'rtl'}, fa: '山川へ', value: '山川 へ', door: 'book'});
  t.eq(await t.see(() => S.el.querySelector('.ws-chips').dir), 'rtl', 'right to left the pieces run so');
  t.eq([await hands(t, 1, 'ArrowRight'), await hands(t, 1, 'ArrowLeft')], ['山 川へ', '山川 へ'], 'and the arrows change places');
});

page('strip: proposed by the analyzer', O, async t => {
  const TEA = '我(wǒ) 想(xiǎng) 要(yào) 一(yì) 杯(bēi) 茶(chá)', ask = async () => { await t.press(W + '.ws-propose'); await t.settle(); }, asked = [];
  let yes = true; t.page.on('dialog', d => { asked.push(d.message()); return yes ? d.accept() : d.dismiss(); });
  await start(t); await make(t, {lang: t.notes.langs.zh, fa: '我想要一杯茶', value: '', reading: 'wǒ xiǎng yào yì bēi chá', door: 'video', chooses: true, says: TEA});
  t.eq([await t.shown(W + '.ws-propose'), await t.see(() => S.el.dataset.lang)], [true, 'zh'], 'in Chinese, with somebody to ask');
  await ask(); let s = await state(t); t.eq([s.line, s.words.length, s.note, asked.length], [TEA, 6, '', 0], 'an empty strip is filled at once'); t.eq([await t.see(() => S.el.querySelector('.ws-read').placeholder), await t.see(() => window.said[window.said.length - 1])], ['pinyin', [TEA, [], 0]], 'its readings are pinyin, and the editor is told');
  await ask(); t.eq(asked.length, 0, 'nobody touched it: asked again, it is replaced');
  const MINE = TEA.replace('wǒ', 'wo'); await t.fill(await chip(t, '.ws-read', 0), 'wo'); yes = false; await ask(); t.eq([asked.length, await line(t)], [1, MINE], 'touched: it asks first, and a no keeps it');
  yes = true; await t.see(() => { window.offer = ''; }); await ask(); t.eq([asked.length, await line(t)], [2, MINE], 'nothing proposed: nothing changes'); t.has(await t.text(W + '.ws-say'), 'nothing was proposed', 'and it says so');
  await t.press(await chip(t, '.ws-join', 1)); t.eq(await line(t), MINE.replace('想(xiǎng) 要(yào)', '想要(xiǎngyào)'), 'two joined: their pinyin too');
  await t.see(v => S.set(v), TEA.replace('yì', 'yī')); t.eq((await state(t)).note, '', 'another tone is no other reading'); await t.see(v => S.set(v), TEA.replace('yào', 'yuè')); t.eq((await state(t)).warnings, 1, 'another sound is, and it is said');
  await make(t, {lang: t.notes.langs.zh, fa: '茶', value: '', door: 'video', chooses: true, says: null}); await ask();
  t.eq([await t.text(W + '.ws-say.err'), await line(t), await t.see(() => S.el.querySelector('.ws-propose').disabled)], ['no analyzer here', '', false], 'where it cannot be asked it says why, changes nothing, and can be asked again');
});

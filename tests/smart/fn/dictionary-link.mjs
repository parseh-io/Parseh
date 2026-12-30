// SPDX-License-Identifier: GPL-3.0-or-later
/* A WORD OF A TEXT, OPENED IN THE DICTIONARY DOOR (lib/dictlink.js).  The address its control opens, exact:
   /dictionary/<code>/?q=<the word as the text writes it>&s=<its sentence>&at=<the word's first character in s, in
   Unicode code points>; an entry of several words says pieces=<at>:<length>,... instead of `at`. */
import { fn, script } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

const text = f => Deno.readTextFileSync(`${ROOT}/${f}`);
const CODES = Object.keys(JSON.parse(text('lib/languages.json'))).filter(k => !k.startsWith('_'));
const {ParsehDictLink: D} = script('lib/dictlink.js');
const href = o => { const u = new URL(D.href(o), 'http://127.0.0.1/'); return [decodeURIComponent(u.pathname), Object.fromEntries(u.searchParams)]; };
const q = o => href(o)[1], chars = s => [...s], points = (s, i) => chars(s.slice(0, i)).length, from = (s, a, n) => chars(s).slice(a, a + n).join('');

/* a sentence of every language with its word twice */
const TWICE = {fa: ['من کتاب را دیدم و کتاب را خواندم', 'کتاب'], ar: ['قرأت الكتاب ثم أعدت الكتاب', 'الكتاب'], it: ['La casa è la mia casa', 'casa'], ja: ['犬 は 犬 です', '犬'], fr: ['Le chat voit le chat', 'chat'],
  de: ['Das Haus ist mein Haus', 'Haus'], tr: ['Ev güzel bir ev , bu ev', 'ev'], en: ['A book is a book', 'book'], hi: ['यह किताब मेरी किताब है', 'किताब'], es: ['La casa es mi casa', 'casa'], zh: ['书 是 我的 书', '书'], ca: ['El gat veu el gat', 'gat']};
fn('dictionary link: the word twice, the second asked, in every language', t => {
  t.eq(Object.keys(TWICE).sort(), [...CODES].sort(), 'a sentence of every language');
  for (const [code, [s, w]] of Object.entries(TWICE)) {
    const words = s.split(' '), at = s.lastIndexOf(w), i = words.lastIndexOf(w);
    t.eq([D.seek(s, words, 0)[i], href({code, word: w, sentence: s, at})], [at, [`/dictionary/${code}/`, {q: w, s, at: String(points(s, at))}]], `${code}: the last one, where it stands`);
  }
});
fn('dictionary link: a word as the text writes it', t => {
  const s = 'این کتاب\u200cها را می\u200cخوانم', w = 'می\u200cخوانم', at = s.indexOf(w), got = q({code: 'fa', word: w, sentence: s, at});
  t.eq([got, from(got.s, +got.at, chars(w).length)], [{q: w, s, at: String(points(s, at))}, w], 'its half-space kept');
  const e = '\u{1F600} I read books here';
  t.eq(q({code: 'en', word: 'books', sentence: e, at: e.indexOf('books')}), {q: 'books', s: e, at: '9'}, 'an emoji before it is one character');
  t.eq(q({code: 'fa', word: 'سلام،', sentence: '«سلام، دوست من»', at: 1}), {q: 'سلام', s: '«سلام، دوست من»', at: '1'}, 'the comma left out, the word where it stands');
  t.eq(q({code: 'it', word: 'casa', sentence: 'Una frase senza la parola.', at: -1}), {q: 'casa', s: 'Una frase senza la parola.'}, 'one the sentence does not hold: no place said');
});
fn('dictionary link: a long sentence is cut around the word', t => {
  const many = w => Array.from({length: 120}, (_, i) => w + i).join(' '), s = many('alpha') + ' target ' + many('omega'), got = q({code: 'en', word: 'target', sentence: s, at: s.indexOf('target')});
  t.eq([chars(got.s).length <= 600, from(got.s, +got.at, 6)], [true, 'target'], 'six hundred characters at the most, the word where it is said to be');
  t.ok((' ' + s + ' ').includes(' ' + got.s + ' '), 'a piece of the sentence, cut at its spaces');
});
fn('dictionary link: a variety is said, and none is not', t => {
  const s = 'انا عايز اروح البيت', at = s.indexOf('البيت'), o = {code: 'ar', word: 'البيت', sentence: s, at}, w = {q: 'البيت', s, at: String(at)};
  t.eq(['egy', '', undefined].map(variety => href({...o, variety})), [['/dictionary/ar/', {...w, variety: 'egy'}], ['/dictionary/ar/', w], ['/dictionary/ar/', w]], "the language's page, the variety its own parameter");
});
fn('dictionary link: an entry of several words', t => {
  const de = 'Ich rufe dich morgen an.', ask = (sentence, word, pieces, code = 'de') => href({code, word, sentence, pieces});
  t.eq(ask('هیچ جای دنیا', 'هیچ‌جا', [[0, 7]], 'fa'), ['/dictionary/fa/', {q: 'هیچ‌جا', s: 'هیچ جای دنیا', pieces: '0:7'}], 'one piece, its headword as the dictionary heads it');
  t.eq(ask(de, 'anrufen', [[4, 4], [21, 2]]), ['/dictionary/de/', {q: 'anrufen', s: de, pieces: '4:4,21:2'}], 'two pieces apart');
  t.eq([from(de, 4, 4), from(de, 21, 2)], ['rufe', 'an'], '(the two words themselves)');
  const e = '\u{1F600} تماس گرفتم';
  t.eq([ask(e, 'تماس گرفتن', [[2, 4], [7, 5]], 'fa')[1].pieces, from(e, 2, 4), from(e, 7, 5)], ['2:4,7:5', 'تماس', 'گرفتم'], 'counted in characters after an emoji');
  const long = 'word '.repeat(150) + 'Ich rufe dich an. ' + 'more '.repeat(150), got = ask(long, 'anrufen', [[long.indexOf('rufe'), 4], [long.indexOf('an.'), 2]])[1];
  t.eq([chars(got.s).length <= 600, got.pieces.split(',').map(p => from(got.s, ...p.split(':').map(Number))), 'at' in got], [true, ['rufe', 'an'], false], 'a long sentence is cut around every piece, and they move with it');
});
fn('dictionary link: pieces the door would refuse are not sent', t => {
  const s = 'Ich rufe dich morgen an.', far = 'Ich rufe ' + 'dich '.repeat(130) + 'an.', alone = {q: 'anrufen'};
  const bad = {'one past the other': [[4, 4], [6, 2]], 'out of order': [[21, 2], [4, 4]], 'past the end': [[4, 4], [23, 5]], 'no number': [['a', 4]], 'of no length': [[4, 0]], 'nine of them': Array.from({length: 9}, (_, i) => [2 * i, 1]), 'half a character': [[4.5, 2]], 'before the start': [[-1, 2]]};
  t.eq(Object.entries(bad).filter(([, pieces]) => JSON.stringify(q({code: 'de', word: 'anrufen', sentence: s, pieces})) !== JSON.stringify(alone)).map(x => x[0]), [], 'the headword alone goes');
  t.eq(q({code: 'de', word: 'anrufen', sentence: far, pieces: [[4, 4], [far.indexOf('an.'), 2]]}), alone, 'and so it does where the pieces are further apart than what is sent');
});
fn('dictionary link: every page that shows words makes the control with this one piece', t => {
  const makers = ['lib/tex2html.py', 'youtube/lib/player.js', 'lib/words.js', 'lib/wordsafter.js', 'lib/texts.js'];
  t.eq(makers.filter(f => !text(f).includes('window.ParsehDictLink') || text(f).includes("/dictionary/' + ")), [], 'none builds an address of its own');
  t.eq(["lib/parseh.js|'dictlink.js'", 'lib/wordspage.py|<script src="/lib/dictlink.js"></script>', 'lib/offline.py|"/lib/dictlink.js"', 'serve.py|"/lib/dictlink.js"', 'lib/textspage.py|<script src="/lib/parseh.js"></script>'].filter(x => !text(x.split('|')[0]).includes(x.split('|')[1])), [], 'each page has it, read offline too');
  t.eq(['lib/tex2html.py', 'youtube/lib/player.js'].filter(f => !text(f).includes('variety: (j.corpus_variety || {}).key')), [], 'the readers hand the variety of the text');
  const near = (f, at, say) => { const x = text(f), i = x.indexOf(at); return i >= 0 && x.slice(i, i + 900).includes(say); };
  t.eq([near('lib/tex2html.py', "classList.add('dcpd')", 'pieces: c.pieces'), near('youtube/lib/player.js', `'<div class="dw dcpd">'`, 'pieces: c.pieces'), text('lib/words.js').includes('pieces: lit.slice()'), text('lib/words.js').includes('pieces: ms.map(function (m) { return cpSpan(sv.text, m); })')],
    [true, true, true, true], 'an entry of several words has its own, with its pieces, in the readers and on a card');
  t.eq(D.TEXT, 'Open in the Dictionary', 'and it says what it does');
});

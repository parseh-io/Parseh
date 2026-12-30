// SPDX-License-Identifier: GPL-3.0-or-later
/* A VOCABULARY LINE IN THE PAGES (lib/vocline.js), AND THE LIST OF WORDS MADE OF THEM (lib/vocab.js gather and sorter); the
   examples of the four buttons (lib/vocbuttons.js).  The cases are tests/fixtures/vocline.json, which fn/reader-vocab.py
   holds Python to; the two readers over real and random lines: page/reader-vocab.mjs. */
import { fn, script } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

const read = f => JSON.parse(Deno.readTextFileSync(`${ROOT}/${f}`));
const ROWS = read('lib/languages.json'), CODES = Object.keys(ROWS).filter(k => !k.startsWith('_'));
const L = code => ({code, vb_labels: ['pres.', 'past'], ...ROWS[code]});
const {cases, entries, plain} = read('tests/fixtures/vocline.json');
const w = script('lib/vocline.js'), V = w.ParsehVocline;
const {ParsehVocab} = script('lib/vocab.js', {ParsehVocline: V});
const J = JSON.stringify, trying = f => { try { return f(); } catch (e) { return {error: e.code}; } };
const differ = (list, got, want) => list.filter(c => J(got(c)) !== J(want(c))).map(c => [c.lang, c.voc, got(c)]).slice(0, 3);

fn('vocabulary: a line in macros, drawn by the page', t => {
  const fits = c => !c.error;
  t.eq([...new Set(cases.filter(c => fits(c) && c.voc.includes('\\vb{')).map(c => c.lang))].sort(), [...CODES].sort(), 'a verb of every language is among the lines');
  t.eq(differ(cases.filter(fits), c => V.parse(c.voc, L(c.lang)), c => c.runs), [], 'each is cut into its words, sounds and text');
  t.eq(differ(cases.filter(fits), c => V.render(c.voc, L(c.lang)), c => c.html), [], 'and drawn with each part in its language and direction');
  t.eq(differ(cases.filter(fits), c => V.flatten(c.voc, L(c.lang)), c => c.text), [], 'and said as plain text');
  t.eq(differ(cases, c => V.isMacro(c.voc), c => c.macro), [], 'a line in macros is known from a plain one');
  t.eq(differ(cases.filter(c => c.error), c => trying(() => V.parse(c.voc, L(c.lang))), c => ({error: c.error})), [], 'one with a group missing, or never closed, is refused and says which');
});
fn('vocabulary: a line cut into the words it lists', t => {
  t.eq(differ(entries.filter(c => c.entries), c => V.entries(c.voc, L(c.lang)), c => c.entries), [], 'a line in macros gives its words, each with its key, sound and meaning');
  t.eq(differ(entries.filter(c => c.error), c => trying(() => V.entries(c.voc, L(c.lang))), c => ({error: c.error})), [], 'one that cannot be read says why');
  t.eq([...new Set(plain.filter(c => c.entries.length).map(c => c.lang))].sort(), [...CODES].sort(), 'a plain line of every language is read');
  t.eq(differ(plain, c => V.plainEntries(c.voc, L(c.lang), c.text, c.tr), c => c.entries), [], 'a plain line gives its words by its shape, and none where it would be a guess');
});

const gather = (code, chunks) => ParsehVocab.gather(chunks, L(code));
const order = (code, chunks, how) => gather(code, chunks).slice().sort(ParsehVocab.sorter(L(code), how)).map(x => x.word);
fn('vocabulary: one word written two ways is one row', t => {
  const got = gather('fa', [
    {at: 0, voc: '\\dw{كتاب}{ketāb} book; \\vb{دیدن}{didan}{بین}{bin}{دید}{did}{to see}'},
    {at: 1, voc: '\\dw{کِتاب}{ketāb} book; \\vb{دیدن}{didan}{بین}{bin}{دید}{did}{to meet}'},
    {at: 2, voc: '\\pw{دیدن} To see; \\dw{کتاب}{} a book'}, {at: 2, voc: '\\dw{کتاب}{ketāb} book'},
    {at: 3, voc: 'a plain line: nothing in it is a word'}, {at: 4, voc: '\\dw{broken'}]);
  t.eq(got.map(x => [x.key, x.count]), [['کتاب', 4], ['دیدن', 3]], 'two words, however spelt, each with its count');
  t.eq(got.map(x => x.meanings), [['book', 'a book'], ['to see', 'to meet']], 'each meaning once, in whatever capitals');
  t.eq(got[0].at, [0, 1, 2], 'each place once, in order');
  t.eq(got[0].word, 'كتاب', 'listed as it was first written');
  t.eq(got[1].kind, 'vb', 'a verb keeps its stems where a later line has none');
  t.eq(gather('it', [{at: 0, voc: '\\pw{essere} to be'}, {at: 1, voc: '\\vb{essere}{èssere}{sono}{sóno}{stato}{stàto}{to be}'}]).map(x => [x.kind, x.rom, x.meanings]),
    [['vb', 'èssere', ['to be']]], 'a word first met bare takes its fuller form');
});
fn('vocabulary: plain lines and lines in macros, one list', t => {
  const fa = gather('fa', [{at: 0, voc: '\\dw{کتاب}{ketāb} book', text: 'کتاب'},
    {at: 1, voc: 'كتاب ketāb volume; رفتن raftan · pres. رو rav · past رفت raft · to go', text: 'کتاب رفت', tr: 'ketāb raft'},
    {at: 2, voc: 'colloquial اون = آن that', text: 'اون'}, {at: 3, voc: '// the recording breaks off'}]);
  t.eq(fa.map(x => [x.key, x.count, x.meanings, x.at]), [['کتاب', 2, ['book', 'volume'], [0, 1]], ['رفتن', 1, ['to go'], [1]]], 'a word written as a macro and as plain text is one');
  t.eq([fa[1].kind, fa[1].rom], ['vb', 'raftan'], 'a plain verb keeps its stems and its sound');
  t.eq(fa.unread, 1, 'the line it cannot read is counted; the note is not');
  t.eq(gather('it', [{at: 0, voc: 'pane bread; vino rosso red wine', text: 'pane e vino rosso'}, {at: 1, voc: 'buongiorno good morning', text: 'Ciao'}]).map(x => [x.word, x.meanings]),
    [['pane', ['bread']], ['vino rosso', ['red wine']]], 'in Latin letters the chunk\'s own text says where a word ends');
});
fn('vocabulary: the orders of the list', t => {
  const lines = [{at: 0, voc: '\\dw{سال}{sāl} year; \\dw{جا}{jā} place'}, {at: 1, voc: '\\dw{تر}{tar} wet; \\dw{جا}{jā} place'}];
  t.eq(order('fa', lines, 'seen'), ['سال', 'جا', 'تر'], 'as they come');
  t.eq(order('fa', lines, 'freq'), ['جا', 'سال', 'تر'], 'the most frequent first, then as they come');
  t.eq(order('fa', lines, 'az'), ['تر', 'جا', 'سال'], 'A–Z in the language\'s own alphabet');
  t.eq(order('ja', [{at: 0, voc: '\\dw{山}{yama} mountain; \\dw{川}{kawa} river; \\dw{秋}{aki} autumn'}], 'az'), ['秋', '川', '山'], 'Japanese A–Z by the reading');
  t.eq(order('tr', [{at: 0, voc: '\\dw{ılık}{} warm; \\dw{iyi}{} good; \\dw{çok}{} very; \\dw{cam}{} glass'}], 'az'), ['cam', 'çok', 'ılık', 'iyi'], 'Turkish in its own order: c ç ı i');
});

fn('vocabulary: what the four buttons say', t => {
  const B = script('lib/vocbuttons.js', {ParsehVocline: V}).ParsehVocButtons, EN = {name: 'English', code: 'en'}, KINDS = ['dw', 'vb', 'bw', 'pw'];
  const mine = (code, k) => ((L(code).examples || {}).macros || B.EXAMPLES[code])[k];
  const said = CODES.flatMap(code => KINDS.map(k => ({code, k, lines: B.explain(k, L(code), EN).title.split('\n')})));
  t.all(said, x => /^(word|verb|compound|word in a meaning) — /.test(x.lines[0]), 'each says its kind first');
  t.all(said, x => x.lines.length === 3 && x.lines[1].startsWith('in the braces'), 'then what goes in the braces');
  t.all(said, x => x.lines[2] === 'looks like: ' + V.flatten(mine(x.code, x.k), L(x.code)), 'then the language\'s own example, as it will look');
  t.all(said.filter(x => x.k === 'vb'), x => x.lines.join('\n').includes((L(x.code).vb_forms || []).slice(0, 3).join(' · ')) && x.lines.join('\n').includes(`‘${L(x.code).vb_labels[0]}’ and ‘${L(x.code).vb_labels[1]}’`),
    'a verb\'s names the language\'s own three forms and two labels');
  const added = KINDS.map(k => B.explain(k, {code: 'zz', name: 'Zzish'}, EN).title);
  t.all(added, x => x.split('\n').length === 2 && !/undefined|looks like/.test(x), 'a language somebody added is explained without an example');
  t.has(added[1], 'the form it is listed under · its pres. form · its past form', 'and its verb by what any verb has');
});

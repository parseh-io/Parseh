// SPDX-License-Identifier: GPL-3.0-or-later
/* A LANGUAGE EXPLAINED IN ITSELF, in a book and in a video: the "definitions" switch, the one that translates them, what of
   them is shown, asked for and remembered, and the same in the sources of the two editors.  Scene: scenes/dictionary-defined.py. */
import { page } from '../stage.mjs';
import { film, PLAYER } from './dictionary-kit.mjs';
/* global Parseh, setHover, DICT, dictSwitch, dictBtn, SRC, DEFT, DEFT_FAILED:writable, preDefinitions, openChunk, sideShow */

const FIRST = ['(intransitive) To move swiftly.', '(intransitive) To go at a fast pace.', '(transitive) To cover a distance by running.'], REST = ['(intransitive, transitive) To compete in a race.', 'To manage a business.', '(obsolete) To flee.'];
const plain = x => x.replace(/^\([^)]*\) /, ''), T = x => 'T:' + plain(x), CLOUD = '#cloud:not([hidden])';
const open = scene => ({scene: 'dictionary-defined/' + scene, refusals: [...PLAYER.refusals, /synonyms\.en\.json/]});
/* the two readers: their switches, the phrase nobody glossed, where a translation is put */
const KINDS = {
  book: {word: 'old', text: 'The old man', dict: '#dict', dw: '\\dw → vocabulary', async open(t) { await t.open(t.notes.reader); await t.see(() => { setHover(true); const b = (id, e) => { e.id = e.id || id; }; b('dict', dictBtn); }); },
    at: t => t.see(() => `.p1 [data-c="${SRC.findIndex(s => s && s[1] === 'The old man')}"]`)},
  video: {word: 'three', text: 'or three for five', dict: '#dictmode', dw: '→ vocabulary', async open(t) { await film(t); await t.open(t.notes.film); }, at: async () => '#segs .seg[data-i="2"] .w[data-j="1"]'}};
/* global defBtn, defMtBtn */
const SW = {book: () => [dictBtn, defBtn, defMtBtn], video: () => ['#dictmode', '#defmode', '#defmt'].map(s => document.querySelector(s))};
const switches = (t, kind) => t.see(f => new Function('return (' + f + ')()')().slice(1).map(b => [b.hidden, b.disabled, b.classList.contains('on'), b.textContent]), String(SW[kind]));
const flip = async (t, kind, k) => { await t.see(([f, k]) => { new Function('return (' + f + ')()')()[k].click(); }, [String(SW[kind]), k]); await t.settle(); };
async function hover(t, kind) {
  const at = await KINDS[kind].at(t);
  await t.page.mouse.move(1, 1); await t.move(1000);
  await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), at); await t.settle();
  const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle();
}
const shown = t => t.see(() => [...document.querySelectorAll('#cloud .ddef')].filter(d => !d.hidden).map(d => [...d.childNodes].filter(n => !(n.classList && n.classList.contains('dtr'))).map(n => n.textContent).join('')));
const italian = t => t.see(() => [...document.querySelectorAll('#cloud .ddef .dtr')].map(x => [x.textContent, x.getAttribute('lang')]));
const askedOf = t => t.wrote(/lookup$/).filter(a => !a.body.about && a.body.text), given = t => t.wrote(/mt\/api\/translate$/).map(a => a.body.texts);
const counts = t => t.see(() => [document.querySelectorAll('#cloud .dsense').length, document.querySelectorAll('#cloud .ddef, #cloud .dtr').length]);

for (const kind of ['book', 'video']) {
  const K = KINDS[kind];
  page(`definitions: ${kind}`, open('defines'), async t => {
    const is = kind + ': ';
    await K.open(t);
    t.eq(await switches(t, kind), [[false, true, false, 'definitions'], [false, true, false, 'in italian']], is + 'both switches are there, off, and greyed while the dictionary is off');
    if (!await t.see(f => new Function('return (' + f + ')()')()[0].classList.contains('on'), String(SW[kind]))) await flip(t, kind, 0);
    t.eq((await switches(t, kind)).map(b => b[1]), [false, true], is + 'the dictionary on: the definitions can be turned on, their translation not yet');
    await hover(t, kind);
    t.eq(await counts(t), [0, 0], is + 'off: the entry without its senses');
    t.has(await t.text(CLOUD + ' .dict .dhead2'), K.word, is + 'but with its head');
    t.has((await t.texts(CLOUD + ' .ddict .dnone')).join(' '), 'explains these words in English', is + 'and a word on where they are');
    t.eq([askedOf(t).length > 0, askedOf(t).filter(a => 'senses' in a.body).length], [true, 0], is + 'no more than the first three are asked for');

    await flip(t, kind, 1); await hover(t, kind);
    t.eq(await shown(t), FIRST, is + 'on: the first three, each with its labels');
    t.eq([await t.count('#cloud .ddef[hidden]'), await t.attr('#cloud .ddef', 'lang'), await t.text('#cloud .ddefmore'), /explains these words/.test(await t.text(CLOUD)), (await switches(t, kind))[1][1]], [3, 'en', '3 more definitions', false, false], is + 'the others a press away, and now they can be translated');
    t.eq(askedOf(t).filter(a => a.body.senses === 'all' && a.body.text === K.text).length, 1, is + 'the whole entry is asked for');
    await t.press('#cloud .ddefmore');
    t.eq([(await shown(t)).slice(3), await t.shown('#cloud .ddefmore'), await t.shown(CLOUD)], [REST, false, true], is + 'pressed: the others, in order, what is no label left out, the panel still open');

    await flip(t, kind, 2); await hover(t, kind);
    t.eq((await italian(t)).slice(0, 3), FIRST.map(x => [T(x), 'it']), is + 'in Italian: each that shows has its own under it');
    t.has(await t.text('#cloud .ddict .dsrc'), /the definitions put into Italian by \S/, is + 'and who translated is said');
    t.has(given(t), FIRST.map(plain), is + 'the three in one request');
    await t.press('#cloud .ddefmore');
    t.eq(await italian(t), [...FIRST, ...REST].map(x => [T(x), 'it']), is + 'the others when they show');
    t.eq(given(t).at(-1), REST.map(plain), is + 'and those alone are sent');

    await flip(t, kind, 1); await hover(t, kind);
    t.eq([await counts(t), (await switches(t, kind)).map(b => [b[1], b[2]])], [[0, 0], [[false, false], [true, true]]], is + 'off again: none, their translation greyed, and still chosen');
    await t.reload();
    t.eq((await switches(t, kind)).map(b => b[2]), [false, true], is + 'which is remembered');
    await flip(t, kind, 1); await t.reload(); await t.move(3000);
    t.eq((await switches(t, kind)).map(b => b[2]), [true, true], is + 'as both are');
    if (kind === 'video') t.eq(FIRST.filter(s => !given(t).slice(2).flat().includes(plain(s))), [], 'video: the ones ahead are translated before anything is pointed at');
    else t.eq(await t.see(async () => { DEFT.clear(); DEFT_FAILED = false; const p = preDefinitions(); if (!p) return null; await p; return [...DEFT.entries()]; }), FIRST.map(x => [plain(x), T(x)]), 'book: the ones ahead are translated before they are pointed at');
  });

  page(`definitions: the editor of a ${kind}`, open('defines'), async t => {
    const is = kind + ': ', at = K === KINDS.book ? '#chsrcbody' : '#cloud .esrcbody';
    await K.open(t);
    if (!await t.see(f => new Function('return (' + f + ')()')()[0].classList.contains('on'), String(SW[kind]))) await flip(t, kind, 0);
    await flip(t, kind, 1); await flip(t, kind, 2);
    if (kind === 'book') { await t.see(at => { const e = document.querySelector(at); const n = +e.dataset.c; openChunk(n, document.querySelector(`.row[data-c="${n}"]`)); sideShow(true); }, await K.at(t)); await t.settle(); }
    else { await hover(t, kind); await t.press('#cloud .mkedit'); if (!await t.shown('#cloud .eside')) await t.press('#cloud .esrc'); }
    const bar = () => t.see(at => { const b = document.querySelector(at + ' .sdefbar .sdefmt'); return [b.textContent, b.classList.contains('on')]; }, at);
    t.eq(await bar(), ['in italian', true], is + 'its sources have the switch, as it was left');
    const tr = await t.see(at => [...document.querySelectorAll(at + ' .sdef .dtr')].map(x => [x.textContent, x.getAttribute('lang')]), at);
    t.eq([tr[0], tr.length], [[T(FIRST[0]), 'it'], 1], is + 'the sense in Italian under its row');
    t.eq(await t.texts(at + ' .sdef .sput button'), [K.dw, 'meaning →'], is + 'with the two boxes it can go to');
    const [voc, en] = kind === 'book' ? ['#chvoc', '#chen'] : ['#cloud .ef[data-f="voc"]', '#cloud .ef[data-f="en"]'];
    await t.fill(voc, ''); await t.fill(en, '');
    for (const i of [0, 1]) { await t.see(([at, i]) => { document.querySelectorAll(at + ' .sdef .sput button')[i].click(); }, [at, i]); await t.settle(); }
    const put = await t.see(([a, b]) => [a, b].map(s => document.querySelector(s).value), [voc, en]);
    t.has(put[0], new RegExp(`^\\\\dw\\{${K.word}\\}\\{\\S+\\} T:To move swiftly\\.$`), is + 'one press writes the word\'s line'); t.eq(put[1], T(FIRST[0]), is + 'the other its meaning');
    const press = async () => { await t.see(at => { document.querySelector(at + ' .sdefbar .sdefmt').click(); }, at); await t.settle(); };
    await press();
    t.eq([(await bar())[1], await t.shown(at + ' .sdef'), (await switches(t, kind))[1][2], await t.shown(at)], [false, false, false, true], is + 'its switch turns it off everywhere, the editor still open');
    await press();
    t.eq([(await bar())[1], await t.shown(at + ' .sdef')], [true, true], is + 'and on again');
  });

  page(`definitions: ${kind}, a dictionary that translates`, open('translates'), async t => {
    await K.open(t);
    if (!await t.see(f => new Function('return (' + f + ')()')()[0].classList.contains('on'), String(SW[kind]))) await flip(t, kind, 0);
    await hover(t, kind);
    t.eq([(await switches(t, kind)).map(b => b[0]), await counts(t)], [[true, true], [3, 0]], kind + ': no such switches, and its senses as they are');
  });
}
page('definitions: the labels of a sense', open('defines'), async t => {
  await t.open(t.notes.reader);
  t.eq(await t.see(() => [Parseh.senseLabels('archaic,literary,objective,second-person,singular', 'pron'), Parseh.senseLabels('Multicultural-London-English,personal,pronoun,slang', 'pron'), Parseh.senseLabels('countable,invariable,plural,plural-only,uncountable,obj:dat', 'noun'), Parseh.senseLabels('', 'verb')]),
    [['archaic', 'literary'], ['Multicultural London English', 'slang'], ['countable', 'plural only', 'uncountable'], []], 'without what a form\'s table lends it, its part of speech, and what is no label');
});
page('dictionary: a verb of two words, in the editor\'s sources', open('a compound verb'), async t => {
  await KINDS.book.open(t); await flip(t, 'book', 0);
  await t.see(at => { const n = +document.querySelector(at).dataset.c; openChunk(n, document.querySelector(`.row[data-c="${n}"]`)); sideShow(true); }, await KINDS.book.at(t)); await t.settle();
  const names = await t.texts('#chsrcbody .sput button'), two = names.indexOf('compound verb → vocabulary'), one = names.indexOf('\\vb → vocabulary');
  t.ok(two >= 0 && two < one, 'it has a button of its own, before the light verb\'s', names);
  const press = async i => { await t.fill('#chvoc', ''); return t.see(i => { const b = document.querySelectorAll('#chsrcbody .sput button')[i]; b.click(); return {title: b.title, dashed: b.classList.contains('sgap'), value: document.querySelector('#chvoc').value}; }, i); };
  const a = await press(two), b = await press(one);
  t.eq([a.value, a.dashed], ['\\vb{zadan}{}{zan}{}{zad}{}{}\\bw{labxand}{}{to smile}', false], 'which writes the whole verb as one entry, nothing left to fill in');
  t.has(a.title, 'is one verb written in two words, not two vocabulary entries', 'and says so'); t.has(a.title, 'labxand zadan', 'naming it');
  t.eq([b.value, b.dashed], ['\\vb{zadan}{}{zan}{}{zad}{}{}', true], 'the other writes the light verb alone, drawn unfinished');
  t.has(await t.text('#chsrcbody'), 'to fill in', 'and what it still wants is said');
});

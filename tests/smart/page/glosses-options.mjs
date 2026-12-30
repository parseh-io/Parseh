// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A PROMPT CAN BE ASKED FOR (lib/promptkit.py OPTIONS, drawn by lib/llmrow.js): the scheme of the transliteration, the usual
   one or IPA, and the short vowels; beside a stretch of a video, of a book, and where a video is added.  What is offered, what is
   remembered, what the video or the book says of itself; and IPA as the pages draw it.  Scenes: scenes/glosses-options.py. */
import { film, PLAYER, theme } from './dictionary-kit.mjs';
import { caption, copied, OPTS, rowTest, setClip } from './glosses-kit.mjs';
/* global rgPick, rgState */

const HERE = {scene: 'glosses-options', refusals: [...OPTS.refusals, /synonyms\.en\.json/], storage: {}};
const offered = (t, R) => t.see(R => [...document.querySelectorAll(R + ' .llmrow-opt')].filter(l => l.getClientRects().length).map(l => [l.dataset.option, l.firstChild.textContent.trim(), l.querySelector('select').value, [...l.querySelectorAll('option')].map(o => o.textContent)]), R);
const values = async (t, R) => (await offered(t, R)).map(o => o[2]);
const ask = (t, R, name, v) => t.choose(`${R} .llmrow-opt[data-option="${name}"] select`, v);
const note = (t, R) => t.see(R => { const n = document.querySelector(R + ' .llmrow-optnote'); return n && n.getClientRects().length ? [n.firstChild.textContent, (n.querySelector('button') || {textContent: ''}).textContent] : null; }, R);
const first = async (t, R) => (await copied(t, R)).split('\n')[0];
const kept = t => t.see(() => Object.fromEntries(Object.keys(localStorage).sort().filter(k => /^parseh_llmrow_(translit|marks)/.test(k)).map(k => [k, localStorage.getItem(k)])));
/* the choices in the window, their boxes on top, the page no wider */
async function stands(t, R, what) {
  for (const [w, h] of [[1280, 900], [390, 844]]) {
    await t.resize(w, h);
    const r = await t.see(R => { const o = document.querySelector(R + ' .llmrow-opts'); o.scrollIntoView({block: 'center'}); const b = o.getBoundingClientRect(), all = [...o.querySelectorAll('select')].map(s => { const r = s.getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.left >= -.5 && r.right <= innerWidth + .5 && (e === s || s.contains(e)); }); return [b.left >= 0 && b.right <= innerWidth + .5, all.length > 0, all.filter(x => !x).length, document.documentElement.scrollWidth <= innerWidth + 1]; }, R);
    t.eq(r, [true, true, 0, true], `${what}, ${w} px: the choices are in the window, on top, and the page is no wider`);
  }
  await t.resize(1280, 900);
}
/* a stretch with every gloss to be made again, so that there is a prompt */
const R = '#rgrow', OPEN = {
  video: async (t, k) => { await t.open(t.notes['video ' + k]); await t.press('#rgn'); await t.press('#rgregloss'); await caption(t, 1); },
  book: async (t, k) => { await t.open(t.notes['book ' + k]); await t.press('#rgn'); await t.see(() => { const p = rgPick(); if (!p.get()) { p.set(0, 0); rgState(); } }); await t.settle(); await t.press('#rgregloss'); }};
const SCHEME = ['usual scheme', 'IPA'];

for (const [kind, surface, route] of [['video', 'video-region', /region\/prompt$/], ['book', 'book-region', /__region\/prompt$/]]) {
  const open = OPEN[kind], of = f => (t => f(t, kind + ': '));
  rowTest(`options: a stretch of a ${kind}`, HERE, of(async (t, is) => {
    if (kind === 'video') await film(t);
    const sent = () => { const b = t.wrote(route).at(-1).body; return [b.translit, b.marks]; };
    await open(t, 'fa');
    t.eq(await offered(t, R), [['translit', 'transliteration:', 'classic', SCHEME], ['marks', 'short vowels:', 'nomarks', ['as they are', 'write them']]], is + 'Persian: the scheme, in its own word for it, and the short vowels; the usual one, and as they are');
    t.eq([await first(t, R), sent()], [`Parseh prompt · ${surface} · fa → en · ${t.notes.version} · re-gloss · no marks`, ['classic', 'nomarks']], is + 'its first line says only what is not the usual, and the request both');
    await ask(t, R, 'translit', 'ipa');
    const c = await copied(t, R);
    t.has(c.split('\n')[0], / · IPA · no marks$/, is + 'IPA: the first line says so'); t.has(c, 'the IPA of the chunk', is + 'and the prompt asks for it where it asked for the transliteration');
    t.eq(sent(), ['ipa', 'nomarks'], is + 'as the request does');
    t.eq(await note(t, R), [`this ${kind}'s transliteration is the usual scheme and this prompt asks for IPA: a ${kind} that mixes the two is harder to read.`, `make IPA the ${kind}'s setting`], is + 'that is not the ' + kind + '\'s own: it says so, and offers to make it so');
    await ask(t, R, 'marks', 'marks');
    t.has(await first(t, R), / · IPA · marks$/, is + '"write them": the first line says so'); t.eq(sent(), ['ipa', 'marks'], is + 'and the request');
    t.eq(await kept(t), {['parseh_llmrow_marks_' + surface]: 'marks', parseh_llmrow_translit_fa: 'ipa'}, is + 'both are remembered here: the scheme for the language, the short vowels for this place');
    await stands(t, R, is + 'a stretch');
    await open(t, 'fa');
    t.eq(await values(t, R), ['ipa', 'marks'], is + 'loaded again, they are as they were left'); t.has(await first(t, R), / · IPA · marks$/, is + 'and so is the first prompt');
    t.eq((await t.later('the scheme on disk'))[kind], null, is + 'nothing was written of the ' + kind);
    await t.press(R + ' .llmrow-optnote button');
    t.eq([await note(t, R), (await t.later('the scheme on disk'))[kind]], [null, 'ipa'], is + 'made the ' + kind + '\'s: it is written, and there is nothing more to say');
    t.has(await first(t, R), / · IPA · marks$/, is + 'and the prompt is in IPA');
    await t.see(() => localStorage.clear()); await open(t, 'fa');
    t.eq(await values(t, R), ['ipa', 'nomarks'], is + 'opened where nothing is remembered, it asks for IPA');
  }));
  rowTest(`options: a ${kind} that says IPA`, {...HERE, scene: 'glosses-options/they say IPA'}, of(async (t, is) => {
    if (kind === 'video') await film(t);
    await open(t, 'fa');
    t.eq([await values(t, R), await note(t, R)], [['ipa', 'nomarks'], null], is + 'it opens on IPA, with nothing to say'); t.has(await first(t, R), / · IPA · no marks$/, is + 'and asks for it');
    await ask(t, R, 'translit', 'classic');
    t.eq(await note(t, R), [`this ${kind}'s transliteration is IPA and this prompt asks for the usual scheme: a ${kind} that mixes the two is harder to read.`, `make the usual scheme the ${kind}'s setting`], is + 'the usual scheme asked for: it says so, and offers to make it so');
    t.lacks(await first(t, R), 'IPA', is + 'the prompt is in the usual scheme'); t.eq((await kept(t)).parseh_llmrow_translit_fa, undefined, is + 'a choice against what it says is for this prompt, and is not remembered');
    await stands(t, R, is + 'with that note');
    await t.press(R + ' .llmrow-optnote button');
    t.eq([await note(t, R), (await t.later('the scheme on disk'))[kind]], [null, null], is + 'made its setting: the usual way is nothing written');
    t.lacks(await first(t, R), 'IPA', is + 'and the prompt stays in the usual scheme');
  }));
  rowTest(`options: a ${kind} of a language with fewer`, HERE, of(async (t, is) => {
    if (kind === 'video') await film(t);
    await open(t, 'it');
    t.eq(await offered(t, R), [['translit', 'pronunciation:', 'classic', SCHEME]], is + 'Italian: the scheme, called pronunciation, and no short vowels');
    await ask(t, R, 'translit', 'ipa');
    const line = await first(t, R);
    t.has(line, / · IPA$/, is + 'its first line ends with IPA'); t.lacks(line, 'marks', is + 'and says nothing of short vowels'); t.eq('marks' in t.wrote(route).at(-1).body, false, is + 'nor does the request');
    await stands(t, R, is + 'Italian');
    await open(t, 'zh');
    t.eq([await offered(t, R), await t.see(R => document.querySelector(R + ' .llmrow-opts').hidden, R)], [[], true], is + 'Chinese: nothing to choose'); t.lacks(await first(t, R), /IPA|marks/, is + 'and its first line says neither');
  }));
}
rowTest('options: a browser that keeps nothing', HERE, async t => {
  await film(t);
  await t.page.addInitScript(() => { for (const m of ['getItem', 'setItem', 'removeItem']) { const real = Storage.prototype[m]; Storage.prototype[m] = function (k, ...x) { if (/^parseh_llmrow_/.test(String(k))) throw new Error('refused'); return real.call(this, k, ...x); }; } });
  await OPEN.video(t, 'fa');
  t.eq(await values(t, R), ['classic', 'nomarks'], 'the usual ones');
  await ask(t, R, 'translit', 'ipa');
  t.has(await first(t, R), / · IPA · no marks$/, 'and a choice still holds for the page');
});
rowTest('options: a video added', HERE, async t => {
  const P = '#popts', names = async () => (await offered(t, P)).map(o => o.slice(0, 3)), prompt = () => t.see(() => document.querySelector('#prompt').value.split('\n')[0]);
  await t.open('/youtube/add/?src=yt&by=llm'); await t.choose('#lang', 'fa');
  t.eq(await names(), [['translit', 'transliteration:', 'classic'], ['marks', 'short vowels:', 'nomarks']], 'Persian: both, before any prompt is made');
  await t.choose('#lang', 'it'); t.eq((await names()).map(o => o[0]), ['translit'], 'Italian: the scheme alone');
  await t.choose('#lang', 'zh'); t.eq(await names(), [], 'Chinese: nothing');
  await t.choose('#lang', 'fa'); await ask(t, P, 'translit', 'ipa');
  await t.fill('#url', 'https://www.youtube.com/watch?v=fA6bK2mQ8sT'); await t.fill('#transcript', t.notes.transcript); await t.press('#prepare');
  t.eq(await prompt(), `Parseh prompt · video-new · fa → en · ${t.notes.version} · IPA · no marks`, 'the prompt is made with what was chosen');
  const b = t.wrote(/api\/prepare(\?.*)?$/).at(-1).body; t.eq([b.translit, b.marks], ['ipa', 'nomarks'], 'and so was the request');
  await stands(t, P, 'a video added');
  await ask(t, P, 'marks', 'marks');
  t.eq(await t.see(() => document.querySelector('#prow').hidden), true, 'another choice puts away the prompt made for the first');
  await t.press('#prepare');
  t.eq([await t.see(() => document.querySelector('#prow').hidden), (await prompt()).split(' · ').slice(-2)], [false, ['IPA', 'marks']], 'and the next is made with it');
});

/* ---------------- IPA, as the pages draw it */
const inside = (t, sel) => t.see(s => { const e = [...document.querySelectorAll(s)].find(x => x.getClientRects().length), r = e.getBoundingClientRect(); return [r.left >= -.5 && r.right <= innerWidth + .5, document.documentElement.scrollWidth <= innerWidth + 1]; }, sel);
for (const k of ['fa', 'it']) rowTest(`options: IPA in a book and a video, ${k}`, HERE, async t => {
  await film(t);
  await t.open(t.notes['book ' + k]);
  const all = await t.texts('.pass.p2 .row .gl .tr');
  t.eq(t.notes.ipa[k].filter(w => !all.includes(w)), [], 'the book draws it, letter for letter');
  for (const [w, h] of [[1280, 900], [390, 844]]) { await t.resize(w, h); await t.bring('.pass.p2 .row .gl .tr'); t.eq(await inside(t, '.pass.p2 .row .gl .tr'), [true, true], `${w} px: inside the window, the page no wider`); }
  for (const [w, h] of [[1280, 900], [390, 844]]) {
    await t.resize(w, h); await t.open(t.notes['video ' + k]);
    const at = '#segs .seg .fa .w'; await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), at); await t.settle();
    const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle();
    t.eq([(await t.text('#cloud .tr')).trim(), await inside(t, '#cloud')], [t.notes.ipa[k][0], [true, true]], `${w} px: the video's cloud draws it, inside the window`);
  }
});
rowTest('options: IPA in the studio', HERE, async t => {
  const md = '---\ntitle: Sounds\nlang: fa\ntarget: fa\n---\n\n## تند | tɒnd | an adjective | = *sharp, fast*\n\nThe word [تند]{translit:tɒnd} is said ˈtɒnd, and [آرام]{translit:ʔɒːˈɾɒːm} has a long vowel and a stress mark: ʃ ʒ ɒ ɔ ɪ ʊ ɑ ʌ ɡ ɾ ʔ.\n';
  await t.open('/studio/doc/' + (await t.post('/studio/api/docs', {markdown: md})).meta.id);
  t.eq([await t.see(() => document.body.innerText.includes('tɒnd')), await t.see(() => document.body.innerText.includes('ʃ ʒ ɒ ɔ ɪ ʊ ɑ ʌ ɡ ɾ ʔ')), await t.count('[data-translit="tɒnd"]') > 0, await t.count('[data-translit="ʔɒːˈɾɒːm"]') > 0], [true, true, true, true], 'the heading\'s and the text\'s are on the sheet, and a word\'s goes with it, to be pointed at');
  for (const [w, h] of [[1280, 900], [390, 844]]) { await t.resize(w, h); t.eq(await t.sideways(), 0, `${w} px: the page is no wider`); }
});

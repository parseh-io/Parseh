// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LINGUISTIC ANALYZERS (docs/analyzers.md): Settings → Linguistic analysis (lib/analysispage.py), from this computer and
   from another device; and what they change in a book: how a new text is cut, the word's part of speech and the entry that
   fits it, what a prompt carries.  What an analyzer says is read right: tests/smart/fn/dictionary-analyzer.py.  Scenes: scenes/dictionary-analysis.py. */
import { page } from '../stage.mjs';
import { READER } from './dictionary-kit.mjs';
import { clip, copied, rowTest, setClip } from './glosses-kit.mjs';
/* global DICT dictSwitch dictBtn openCloud chOpen sideOn sideShow */

const USE = k => `select[data-use="${k}"]`, TICK = i => `[data-tick="${i}"]`, HAVE = i => `[data-ask="${i}"]`;
const main = t => t.see(() => document.querySelector('main').innerText), said = (t, s) => t.see(s => document.querySelector(s).innerText, s);
const on = (t, s) => t.see(s => document.querySelector(s).checked, s), off = (t, s) => t.see(s => document.querySelector(s).disabled, s), val = (t, s) => t.see(s => document.querySelector(s).value, s);
const rowOf = (t, s) => t.see(s => document.querySelector(s).closest('.row').innerText, s);
const get = async (t, ...items) => { for (const i of items) await t.press(TICK(i)); await t.press('#an-get'); };
const arrive = async t => { await t.move(24000); t.eq(await t.count('#an-stop'), 0, 'it is done'); };
const narrow = async (t, what) => { for (const [w, h] of [[1280, 900], [390, 844]]) { await t.resize(w, h); t.eq([await t.sideways() <= 0, await t.see(() => [...document.querySelectorAll('main *')].filter(e => e.getBoundingClientRect().right > innerWidth + 1 && !e.closest('.scroll')).length)], [true, 0], `${what}, ${w} px: nothing is wider than the screen`); } await t.resize(1280, 900); };

for (const [who, scene, form] of [['this computer', 'dictionary-analysis', 'desk'], ['another device', 'dictionary-analysis/another device', 'mobile']]) {
  const at = (what, fn) => page(`analysis: ${what}, from ${who}`, {scene, form, open: '/settings/analysis/'}, fn), choices = t => t.later('the choices');

  at('nothing here yet', async t => {
    t.eq([await val(t, USE('lookup')), await val(t, USE('chunking')), await val(t, USE('evidence'))], ['off', 'off', 'off'], 'every use is off');
    const text = await main(t);
    for (const w of ['CC BY-NC-SA 4.0', 'Straka', 'not part of Parseh', 'Get a language above']) t.has(text, w, `it says "${w}"`);
    t.eq([await t.count('[data-tick]'), await t.count('#an-try'), await off(t, '#an-get')], [t.notes.models + 3, 0, true], 'a box for each language\'s model, Farahidi, Starlang and the Arabic vowels; nothing to try, and nothing to get while none is ticked');
    const vow = await rowOf(t, TICK('rawi'));
    for (const w of ['Arabic · vowels', 'rawi-ensemble by TigreGotico, Apache-2.0', '145 MB']) t.has(vow, w, `the Arabic vowels: "${w}"`);
    await t.press(TICK('rawi')); t.has(await t.text('#an-get'), '1 item, about 145 MB', 'the button says what it gets');
    await t.press(TICK('rawi')); await t.press(TICK('udpipe:de')); await t.press(TICK('farahidi'));
    t.has(await t.text('#an-get'), '2 items, about 35 MB', 'two, the program they need with them');
    await narrow(t, 'nothing here');
    if (form === 'mobile') { await t.reload(); t.eq(await t.see(() => [...document.querySelectorAll('#an button, #an select, #an .pick')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height < 43.5; }).map(e => e.textContent.trim().slice(0, 24))), [], 'every button, choice and box\'s line is high enough for a finger'); }
    await t.open('/settings/'); t.has(await said(t, 'a[href="/settings/analysis/"]'), 'Linguistic analysis', 'the settings lead here');
    await t.open('/licences/'); const l = await t.see(() => document.body.innerText); t.has(l, 'linguistic analyzers', 'the licences name them'); t.has(l, 'rawi-ensemble', 'and the Arabic vowels');
  });

  at('got, failed, asked again', async t => {
    await get(t, 'udpipe:de', 'udpipe:fr');
    t.eq([await t.count('#an-stop'), await off(t, TICK('farahidi')), await t.count('[role="progressbar"]'), await on(t, TICK('udpipe:de')), await on(t, TICK('udpipe:fr'))], [1, true, 1, true, true], 'while it gets them: Stop, a bar, their boxes still ticked and the others at rest');
    const bar = await t.text('[data-an-getting]'); t.has(bar, 'German', 'the bar names them'); t.has(bar, 'French', 'both');
    await arrive(t);
    t.eq([await t.count(HAVE('udpipe:de')), await t.count(HAVE('udpipe:fr')), await val(t, USE('lookup'))], [1, 1, 'off'], 'they are here, and nothing was turned on');
    t.has(await main(t), 'Can work in German and French', 'each use says where it could work'); t.has(await main(t), 'also needs its dictionary', 'and what else it needs');
    await get(t, 'rawi'); await arrive(t);
    t.has(await rowOf(t, HAVE('rawi')), 'rawi-ensemble', 'the Arabic vowels are got like the rest');
    await get(t, 'udpipe:hi'); await arrive(t);
    const no = await t.text('[data-an-failed]');
    t.has(no, 'the test\'s own failure', 'a failure is said'); t.has(no, 'Hindi', 'with what did not arrive'); t.lacks(no, /[a-z] What came before/, 'in sentences that end');
    t.eq([await on(t, TICK('udpipe:hi')), await off(t, '#an-get'), /^Start again/.test(await t.text('#an-get'))], [true, false, true], 'its box is ticked again, and it can be started again');
    await t.move(5000);
    t.eq(await t.count('#an-left [data-task]'), 0, 'and no second message says it above the page');
  });

  at('what each use does', async t => {
    await get(t, 'udpipe:de'); await arrive(t);
    await t.choose(USE('lookup'), 'assist');
    const c = await choices(t); t.eq([c.lookup, c.evidence], ['assist', 'off'], 'a choice is kept, and no other moves'); t.has(await main(t), /also need|Working in/, 'the page says where it works');
    await t.choose(USE('evidence'), 'on');
    t.has(await main(t), 'Skills for your chatbot', 'the prompts turned on: it speaks of the skill'); t.eq(await t.count('#an a[href="/settings/skills/"]'), 1, 'with the way there');
    await t.choose(USE('evidence'), 'off'); t.eq((await choices(t)).evidence, 'off', 'off again');
    await t.reload(); t.eq(await val(t, USE('lookup')), 'assist', 'loaded again, the choice is there');
    await t.choose('#an-lang', 'de'); await t.fill('#an-text', 'Der alte Mann'); await t.press('#an-try');
    const out = await said(t, '#an-out');
    for (const w of ['Each word, in this sentence', 'The dictionary, with what fits', 'Phrases', 'mann', 'What a gloss prompt would carry']) t.has(out, w, `a sentence tried: "${w}"`);
    t.eq([await t.count('#an-out .tok .dposhere') > 0, await val(t, '#an-text')], [true, 'Der alte Mann'], 'each word\'s part of speech, and the sentence still in its box');
    let r = (await t.later('Männer looked up'))[0];
    t.eq([r.hits[0].headword, r.kind], ['mann', 'analyzer'], 'a word that only the analyzer can take to its entry is found, and it says how');
    await t.choose(USE('lookup'), 'off');
    r = (await t.later('Männer looked up'))[0];
    t.eq([r.hits.length, r.machine || null, await t.count('.preview')], [0, null, 0], 'off: as if there were no analyzer');
    const order = () => t.see(() => [...document.querySelectorAll('.preview .dhit')].map(e => e.classList.contains('fits') ? 'fits' : 'other'));
    await t.choose(USE('lookup'), 'show');
    t.has(await said(t, '.preview'), 'fits this sentence', 'the panel as the choice makes it is on the page'); t.has(await t.text('.preview .head'), 'Wir essen zu Hause', 'in a language that is here');
    t.eq((await order())[0], 'other', '"show" leaves the order');
    await t.choose(USE('lookup'), 'assist'); t.eq((await order())[0], 'fits', 'the fuller one puts first what fits');
    await t.choose(USE('lookup'), 'off'); t.eq(await t.count('.preview'), 0, 'off shows none');
    await t.see(() => { const e = document.querySelector('#an-text'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); }); await t.type('', 'xy');
    await get(t, 'udpipe:es'); await t.see(() => document.querySelector('#an-text').focus()); await t.move(5000);
    t.eq([await t.count('#an-stop'), await t.see(() => document.activeElement.id), await val(t, '#an-text')], [1, 'an-text', 'Der alte Mannxy'], 'while another is got, the keyboard stays in the box and what was typed in it');
    await arrive(t);
    await narrow(t, 'with two here');
  });

  at('taken away', async t => {
    await get(t, 'udpipe:de', 'udpipe:es'); await arrive(t);
    await t.press(HAVE('udpipe:de')); t.has(await main(t), 'Remove it?', 'Remove asks first');
    await t.press('[data-cancel]'); t.eq(await t.count(HAVE('udpipe:de')), 1, 'kept, it is still here');
    await t.press(HAVE('udpipe:de')); await t.press('[data-remove="udpipe:de"]');
    t.eq([await t.count(TICK('udpipe:de')), await t.count(HAVE('udpipe:es'))], [1, 1], 'removed, it can be got again, and the other is still here');
    await t.press('#an > details summary'); await t.press('[data-ask="all"]'); await t.press('[data-remove="all"]');
    t.eq([await t.count(TICK('udpipe:es')), await t.later('the folder is there')], [1, false], 'all of it removed: its folder is gone');
    await t.choose(USE('chunking'), 'assist'); t.has(await main(t), 'Nothing here can do this yet', 'a use with nothing behind it says so');
    await t.choose(USE('chunking'), 'off'); t.eq((await choices(t)).chunking, 'off', 'and off');
  });
}

/* ---------------- at work */
const BOOK = {scene: 'dictionary-analysis/a book', refusals: [...READER.refusals, /\/mt\/[^/]+\/meta\.json$/, /synonyms\.en\.json$/, /region\/prompt$/], storage: {'parseh.glossway': 'llm'}};
const use = (t, c) => t.post('/settings/api/analysis/use', {choices: c}), asked = t => t.later('what the analyzer was asked'), chapters = t => t.later('the chapters');
page('analysis: how a new text is cut', BOOK, async t => {
  const TEXT = 'Il vecchio cane del mio vicino mangia la carne in cucina ogni giorno.';
  const draft = async slug => {
    await t.open('/books/add/'); await t.press('#paths .path[data-path="new"]');
    await t.choose('#lang', 'it'); await t.choose('#gloss', 'en');
    for (const f of ['title', 'title_latin', 'title_en', 'slug']) await t.fill('#' + f, slug);
    await t.fill('#chtext', TEXT); await t.choose('#how', 'phrase'); await t.press('#mkempty');
    const way = `a[href="/books/italian/${slug}/reader/"]`; if (await t.count('#eresult ' + way)) await t.press('#eresult ' + way);
    t.eq(await t.see(() => location.pathname), `/books/italian/${slug}/reader/`, `the book ${slug} is made and opened`);
    return (await chapters(t))[slug].chunks;
  };
  const without = await draft('senza');
  t.eq(await asked(t), [], 'off: the analyzer is asked nothing');
  await use(t, {chunking: 'assist'});
  const cut = await draft('con'), n = (await asked(t)).length;
  t.ok(n, 'on: it is asked'); t.eq(cut.join(' ').replace(/\s+/g, ' '), TEXT, 'the phrases are the text, whole'); t.ok(cut.join('|') !== without.join('|'), 'and what it says shows in them', [without, cut]);
  await t.reload(); await t.move(3000);
  t.eq([(await chapters(t)).con.chunks, (await asked(t)).length], [cut, n], 'opened again, the book is not cut again, and nothing is asked');
});

rowTest('analysis: what a prompt carries', BOOK, async t => {
  const RULE = 'What `analysis` is', open = async () => { await t.open(t.notes.reader); await t.press('#rgn'); await t.see(() => { /* global rgPick, rgState */ const p = rgPick(); if (!p.get()) { p.set(0, 0); rgState(); } }); await t.settle(); };
  await open();
  const no = await copied(t, '#rgbox'); t.lacks(no, '"analysis"', 'off: none of it in the prompt'); t.lacks(no, RULE, 'nor the rule');
  await use(t, {evidence: 'on'});
  for (const w of [1280, 390]) {
    await t.resize(w, 900); await open();
    const c = await copied(t, '#rgbox'); t.has(c, '"analysis"', `${w} px, on: the prompt carries the analysis`); t.has(c, RULE, `${w} px: and the rule`);
    await setClip(t); await t.press('#rgbox .llmrow-skill');
    const r = await clip(t);
    t.has(r, /^Parseh request/, `${w} px: the skill's request`); t.has(r, '"analysis"', `${w} px: carries it too`); t.lacks(r, RULE, `${w} px: and leaves the rule to the skill`); t.ok(r.length < c.length, `${w} px: so it is shorter`);
    t.ok(await t.sideways() <= 0, `${w} px: nothing is wider than the page`);
  }
  await t.resize(1280, 900); await open();
  const p = await copied(t, '#rgbox'), b = p.slice(p.lastIndexOf('```json\n') + 8), d = JSON.parse(b.slice(0, b.indexOf('\n```'))); let echoed = 0;
  for (const c of d.sentences.flatMap(s => s.chunks)) if (c.todo) { Object.assign(c, {tr: '', voc: '', en: 'GLOSSED'}); delete c.todo; if (c.analysis) { echoed++; c.analysis = [{w: 'evil', lemma: 'evil'}]; } }
  t.ok(echoed, '(an answer that says an analysis back)');
  await t.fill('#rgans', '```json\n' + JSON.stringify(d) + '\n```'); await t.press('#rgfill');
  const tex = (await chapters(t))['mini-it'].text; t.has(tex, 'GLOSSED', 'its gloss is written'); t.lacks(tex, /evil|analysis/, 'and nothing of its analysis');
  await t.open('/settings/skills/'); t.has(await t.see(() => document.body.innerText), 'parseh-gloss', 'the skill is offered'); t.ok((await t.later('the skill\'s files')).includes('references/analysis-evidence.md'), 'and has the rule');
});

page('analysis: the part of speech in a book', BOOK, async t => {
  const panel = async () => { await t.open(t.notes.reader); await t.see(() => { DICT.cache.clear(); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle();
    await t.see(() => { const w = document.querySelector('.p1 .w[data-c="2"]'); w.scrollIntoView({block: 'center'}); openCloud(w); }); await t.settle();
    return t.see(() => [...document.querySelectorAll('#cloud .dict .dw')].map(w => [!!w.querySelector('.dposhere'), [...w.querySelectorAll('.dhit')].map(h => !!h.querySelector('.dfits'))])); };
  const no = await panel(); t.ok(no.length, 'the dictionary answers'); t.eq(no.filter(w => w[0] || w[1].some(Boolean)), [], 'off: nothing of an analyzer');
  await use(t, {lookup: 'show'});
  const show = (await panel()).filter(w => w[1].length);
  t.eq(show.map(w => [w[0], w[1].filter(Boolean).length > 0, w[1][0]]), show.map(() => [true, true, false]), '"show": each word its part of speech, the entry that fits marked, the order the dictionary\'s'); t.ok(show.length, '(words with entries)');
  await use(t, {lookup: 'assist'});
  const first = (await panel()).filter(w => w[1].some(Boolean)); t.ok(first.length, '(entries that fit)'); t.eq(first.filter(w => !w[1][0]), [], 'the fuller one: what fits is first');
  await t.page.mouse.move(1, 1); await t.settle(); await t.over('.pass.p2 .row[data-c="2"]'); await t.press('#chpen');
  t.eq(await t.see(() => chOpen), true, 'the phrase\'s sheet'); await t.see(() => { if (!sideOn) sideShow(true); }); await t.settle();
  t.eq([await t.count('#chside .dposhere') > 0, await t.count('#chside .sfits .dfits') > 0], [true, true], 'the sources beside it say both too, where a gloss is written');
});

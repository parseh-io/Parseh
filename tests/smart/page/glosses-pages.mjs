// SPDX-License-Identifier: GPL-3.0-or-later
/* PARSEH GLOSSES BY ITSELF, ON THE PAGES (docs/glossing.md "I. The pages"): a stretch of a book and of a video, its job
   followed, stopped, found again and gone on with; a book and a video added that way; a device that sends it, or cannot;
   a device's browser, which has that way alone; and what Parseh chose for a word, in the panels, the editors and the
   Vocabulary list.  Scenes: scenes/glosses-pages.py. */
import { page } from '../stage.mjs';
import { PLAYER, film } from './dictionary-kit.mjs';
/* global RGOWN OWN SRC DICT dictSwitch dictBtn setHover chunkCtx rgOpen ParsehPlayer ParsehVocabReader */

const REFUSALS = {refusals: [/timings\.json/, /waveform\.json/, /film\/wave$/, /region\/prompt$/, /glossjob\/estimate$/]};      // no recording, no film; the LLM's prompt with nothing picked yet; how long it takes, asked while it is at it
const KINDS = [['book', 'reader', '#rgbox'], ['video', 'film', '#rgpanel']];
const LLM = /\bsent\b|\bprompt\b|\bthe answer\b/i;                 // nothing is sent when Parseh does it: no line of its may say so
const words = (t, sel) => t.see(s => [...document.querySelectorAll(['.anote', '.nstate', '.olfold'].map(x => s + ' ' + x).join())].filter(e => e.offsetParent).map(e => e.textContent + ' ' + e.title).join(' | '), sel);
const line = async t => ((await t.text('#rgownline')) || '').split('\n')[0];
const opened = async (t, kind) => { if (kind === 'video') await film(t); await t.open(t.notes[kind === 'book' ? 'reader' : 'film']); };
/* sentences a to b of the first chapter, or captions a to b */
async function pick(t, kind, a, b) {
  if (kind === 'video') { for (const i of [a, b]) await caption(t, i); return; }
  await t.see(([a, b]) => { const ch = document.querySelector('#rgbox .oltree > li.ol-ch');
    for (let k = 0; k < 60; k++) { const shut = [ch, ...ch.querySelectorAll('li')].find(e => e.getAttribute('aria-expanded') === 'false'); if (!shut) break; shut.querySelector(':scope > .olr > .oltw').click(); }
    const all = [...ch.querySelectorAll('li.ol-s')], put = (n, shiftKey) => all.at(n).querySelector(':scope > .olr').dispatchEvent(new MouseEvent('click', {bubbles: true, cancelable: true, shiftKey}));
    put(a, false); put(b, true); }, [a, b]);
  await t.settle();
}
/* a caption, brought to where neither the film nor the panel covers it, and pressed */
async function caption(t, i) {
  const sel = `#segs .seg[data-i="${i}"]`;
  const look = () => t.see(s => { const e = document.querySelector(s), r = e.getBoundingClientRect(), x = r.left + 8, y = r.top + 8, h = document.elementFromPoint(x, y); return {x, y, free: !!h && e.contains(h), h: r.height}; }, sel);
  let at;
  for (const how of ['nearest', 'center', 'end', 'over the panel']) {
    await t.see(([s, how]) => { const e = document.querySelector(s), panel = document.querySelector('#rgpanel:not([hidden])');
      if (how !== 'over the panel') e.scrollIntoView({block: how}); else scrollBy(0, e.getBoundingClientRect().top - panel.getBoundingClientRect().top + Math.min(80, e.offsetHeight + 16)); }, [sel, how]);
    await t.settle();
    if ((at = await look()).free) break;
  }
  if (!at.free) throw Error(`caption ${i} is covered wherever it is brought`);
  if (t.size.mouse) await t.page.mouse.click(at.x, at.y); else await t.page.touchscreen.tap(at.x, at.y);
  await t.settle();
}
/* the page's clock goes on, a second at a time, until its job's line says so */
async function follow(t, re, most = 300) { let l; for (let k = 0; k < most; k++) { l = await line(t); if (re.test(l)) return l; await t.move(1000); } throw Error(`${most} s of the page's time, and its job's line never said ${re}: ${l}`); }
/* the first question of the kind, and none after it (for t.holdAnswer) */
const once = re => { let n = 0; return {test: x => re.test(x) && !n++}; };
const own = async t => { await t.press('#rgn'); await t.press('#rgwayown'); };
const jobs = (t, kind) => kind === 'book' ? t.post(t.notes.reader + '__glossjob/state', {}) : t.post('/youtube/api/glossjob/state', {video: t.notes.film.split('/')[3]});

for (const [kind, , sheet] of KINDS) {
  page(`glosses: a ${kind} glossed by Parseh, stopped, found again and gone on with`, {scene: 'glosses-pages', ...REFUSALS}, async t => {
    await opened(t, kind);
    t.has(await t.text('#rgn'), 'gloss a stretch', `${kind}: the header's button is "gloss a stretch"`);
    await t.press('#rgn');
    t.ok(await t.shown('#rgwayrow'), `${kind}: who glosses is asked: an LLM or Parseh itself`);
    await t.press('#rgwayown');
    t.eq(await Promise.all((kind === 'book' ? ['#rgownrow', '#rgpromptrow', '#rgansrow'] : ['#rgownpart', '#rgllmpart']).map(t.shown)), kind === 'book' ? [true, false, false] : [true, false], `${kind}: Parseh itself: its own part, and none of the other way's`);
    const say = await t.text('#rgownsay');
    t.has(say, 'Parseh has dictionaries', `${kind}: what is installed is said`);
    t.lacks(say, /quality|better|best|accura/i, `${kind}: and no quality is promised`);
    t.eq(await t.see(() => ['reading-help', 'sentence-model'].map(x => document.querySelectorAll(`#rgownsay a[href="/settings/${x}/"]`).length)), [1, 1], `${kind}: with the ways to Settings → Reading help and → Models`);
    const said = await words(t, sheet);
    t.lacks(said, LLM, `${kind}: its notes never speak of a prompt, an answer or a sending`);
    t.has(said, 'after you confirm', `${kind}: they say that a gloss is replaced only after you confirm`);
    await t.press('#rgwayllm');
    t.has(await words(t, sheet), LLM, `${kind}: the LLM chosen again, its own words are back`);
    await t.press('#rgwayown');
    t.ok(await t.see(() => document.querySelector('#rgowngo').disabled), `${kind}: nothing picked, nothing to press`);
    await pick(t, kind, 0, kind === 'book' ? -1 : 3);
    await t.move(3000);
    const est = await t.text('#rgownest');
    t.has(est, kind === 'book' ? /^(About|Less than) .* for \d+ sentences? on this computer, with what is installed/ : / for \d+ captions? on this computer/, `${kind}: a stretch picked: how long it would take here`);
    t.lacks(est, /quality|better|best|accura/i, `${kind}: and nothing of how good it would be`);
    await t.press('#rgowngo', {settle: false});
    const run = await follow(t, / left$/);
    t.has(run, /^Glossing on this computer — \d+ of \d+ (sentence|caption)s? · .* left$/, `${kind}: under way: how far, and the time left`);
    t.eq([await t.text('#rgownest'), await t.shown('#rgownbar'), await t.shown('#rgownstop')], ['', true, true], `${kind}: a bar and "stop", and no estimate beside them`);
    if (kind === 'book') t.has(await t.text('#rgnjob'), /·\s*\d+\/\d+/, 'book: the header\'s button counts');
    await t.press('#rgownstop', {settle: false});
    await follow(t, /^Stopped/);
    const j = (await jobs(t, kind)).job;
    t.ok(j.state === 'stopped' && j.done >= 1 && j.done < j.total, `${kind}: stopped after the one it was on, the rest left`, [j.state, j.done, j.total]);
    t.eq(await Promise.all(['#rgowngoon', '#rgownclose', '#rgownstop'].map(t.shown)), [true, true, false], `${kind}: "go on" and "close the job" in the place of "stop"`);
    await t.reload();
    await t.press('#rgn');
    t.ok(await t.shown('#rgowngoon'), `${kind}: the page opened again finds the stopped job`);
    await t.press('#rgowngoon', {settle: false});
    await follow(t, /^Done/);
    const d = (await jobs(t, kind)).job;
    t.eq([d.state, d.done], ['done', d.total], `${kind}: gone on with, it comes to its end`);
    t.eq(await Promise.all(['#rgownclose', '#rgowngoon'].map(t.shown)), [true, false], `${kind}: done: there is only "close the job"`);
    /* what it wrote, on the page as it stands */
    if (kind === 'book') {
      await t.press('#rgcancel');
      const glossed = () => t.see(() => SRC.filter(s => s && s[1]).map(s => s.slice(2).filter(x => typeof x === 'string').join('|')));
      const now = await glossed();
      t.ok(now.filter(x => /\p{L}/u.test(x)).length > now.length / 2, 'book: the page has the glosses with no reload', now.slice(0, 5));
      await t.reload();
      t.eq(await glossed(), now, 'book: and the book kept the same ones');
    } else {
      const k = Object.keys(d.segments).map(Number).sort((a, b) => a - b).find(k => (d.segments[k].chunks || []).some(c => c.en)), jj = d.segments[k].chunks.findIndex(c => c.en);
      await t.press('#rgclose');
      const at = `#segs .seg[data-i="${k}"] .w[data-j="${jj}"]`;
      await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), at); await t.settle();
      const {x, y} = await t.at(at); await t.page.mouse.move(x, y); await t.settle();
      t.has(await t.text('#cloud:not([hidden])'), d.segments[k].chunks[jj].en, 'video: a phrase pointed at says the gloss just written');
    }
  });
}

page('glosses: the sheet of a stretch in a narrow window', {scene: 'glosses-pages', ...REFUSALS}, async t => {
  await t.resize(390, 820);
  await opened(t, 'book');
  await t.see(() => document.querySelector('#rgn').click());                    // behind the header's own toggle at this width
  await t.settle();
  await t.press('#rgwayown');
  const b = await t.box('#rgbox');
  t.ok(b.left >= 0 && b.right <= 390.5, 'it fits the window', b);
});

page('glosses: a stretch glossed again asks first', {scene: 'glosses-pages', ...REFUSALS}, async t => {
  await opened(t, 'book');
  const start = async (a, b) => { await pick(t, 'book', a, b); await t.press('#rgowngo', {settle: false}); };
  await own(t);
  await start(0, 1);
  await follow(t, /^Done/);
  await t.press('#rgownclose');
  t.eq((await jobs(t, 'book')).job, null, 'the job closed is put away');
  await t.press('#rgregloss');
  await start(0, 1);
  for (let k = 0; k < 60 && !await t.shown('#rgownconfirm'); k++) await t.move(1000);
  const j = (await jobs(t, 'book')).job;
  t.ok(j.replace > 0 && j.state !== 'done', 'the new glosses are there and not written', [j.replace, j.state]);
  t.has(await t.text('#rgownconfirm'), new RegExp(`replace ${j.replace} gloss`, 'i'), 'the button says how many it would replace');
  await t.press('#rgownconfirm', {settle: false});
  await follow(t, /^Done/);
  t.eq((await jobs(t, 'book')).job.state, 'done', 'pressed, they are written');
});

/* ---------------- added with "Parseh itself" */
page('glosses: a video added, Parseh writing its glosses', {scene: 'glosses-pages', ...REFUSALS}, async t => {
  await film(t);
  await t.open('/youtube/add/?src=yt');
  t.has(await t.text('#q2 .path[data-by="own"]'), 'Parseh itself', 'who writes the glosses: Parseh itself is one of the answers');
  await t.press('#q2 .path[data-by="own"]');
  await t.choose('#lang', 'fa');
  await t.settle();
  const say = await t.text('#ownsay');
  t.has(say, /^For .* Parseh has/, 'the step says what is installed for the language');
  t.has(say, 'Settings', 'and where there is more');
  t.has(await t.text('#empty'), 'Parseh gloss', 'its button says who glosses');
  await t.press('#step-empty-3 .hbtn');
  const how = await t.see(() => [...document.querySelectorAll('#how-empty p, footer.idx')].filter(e => e.offsetParent && getComputedStyle(e).display !== 'none').map(e => [...e.childNodes].filter(n => n.nodeType === 3 || !n.hidden).map(n => n.textContent).join('')).join(' | '));
  t.has(how, 'Parseh writes every', '"how this works" says that Parseh writes them');
  t.lacks(how, /left blank for you|youtube\/PROMPT\.md|that prompt asks/, 'and nothing on the page speaks of the prompt');
  await t.fill('#url', 'https://www.youtube.com/watch?v=Ab123456789');
  await t.fill('#ov_title', 'A test of Parseh itself');
  await t.fill('#ov_channel', 'Nobody');                                      // both typed: YouTube is not asked for them
  await t.fill('#transcript', '0:01\nسلام دنیا\n0:05\nخداحافظ دوست من\n0:09\nمن کتاب را خواندم\n');
  await t.press('#empty');
  t.has(await t.see(() => location.pathname), /^\/youtube\/v\/[^/]+\/$/, 'added: the player opens');
  t.ok(await t.shown('#rgownline'), 'with its panel on Parseh\'s job');
  await follow(t, /^Done/);
  const j = (await t.post('/youtube/api/glossjob/state', {video: 'Ab123456789'})).job;
  t.eq([j.state, j.done, j.total], ['done', 3, 3], 'and the whole of it is glossed');
});

page('glosses: a book added, and more text to it, Parseh writing the glosses', {scene: 'glosses-pages', ...REFUSALS}, async t => {
  await t.open('/books/add/?path=new');
  await t.choose('#lang', 'fa');
  t.has(await t.text('#mkownsay'), 'Parseh has', 'a new book: what is installed is said');
  await t.fill('#title', 'کتاب آزمون');
  await t.fill('#title_latin', 'Ketab-e azmun');
  await t.fill('#chtext', 'من کتاب را خواندم. او به خانه رفت.\n\nهوا سرد بود. ما چای نوشیدیم.');
  await t.press('#mkown');
  const at = await t.see(() => location.pathname);
  t.has(at, /^\/books\/.*\/reader\/$/, 'drafted: its reader opens');
  t.ok(await t.shown('#rgbox') && await t.shown('#rgownrow'), 'with its sheet on Parseh\'s job');
  await follow(t, /^Done/);
  const state = () => t.post(at + '__glossjob/state', {}), first = await state();
  t.eq([first.job.first, first.job.last], [0, first.whole[1]], 'the whole book is glossed');
  await t.open('/books/add/?path=extend');
  await t.choose('#addinto', at.replace(/\/reader\/$/, ''));
  t.has(await t.text('#addownsay'), 'Parseh has', 'text added: what is installed is said');
  await t.fill('#aptext', 'باران آمد. ما در خانه ماندیم.');
  await t.press('#addown');
  t.has(await t.text('#ownstarted'), 'Parseh', 'added, and it says that Parseh is glossing it');
  for (let k = 0; k < 60 && (await state()).job.state !== 'done'; k++) await t.move(1000);
  const now = await state();
  t.eq([now.job.state, now.job.first, now.job.last], ['done', first.whole[1] + 1, now.whole[1]], 'and just what was added is glossed');
});

/* ---------------- what Parseh chose for a word, in this sentence */
const CLOUD = '#cloud:not([hidden])', CHOSE = 'what Parseh chose';
/* a phrase with no vocabulary line, so that its panel is the dictionary's -> what is pointed at */
const bare = {book: t => t.see(() => `.p1 [data-c="${[...document.querySelectorAll('.p1 [data-c]')].map(e => +e.dataset.c).find(n => SRC[n] && SRC[n][1] && !SRC[n][4])}"]`),
  video: t => t.see(async () => { const with_ = new Set((await ParsehPlayer.vocab.chunks('all')).map(c => c.at.i + ':' + c.at.j)); const w = [...document.querySelectorAll('#segs .seg .w[data-j]')].find(w => /\p{L}/u.test(w.textContent) && !with_.has(w.closest('.seg').dataset.i + ':' + w.dataset.j)); return `#segs .seg[data-i="${w.closest('.seg').dataset.i}"] .w[data-j="${w.dataset.j}"]`; })};
async function hover(t, sel) {
  await t.see(s => document.querySelector(s).scrollIntoView({block: 'end'}), sel); await t.settle();
  const {x, y} = await t.at(sel);
  if (t.size.mouse) await t.page.mouse.move(x, y); else await t.page.touchscreen.tap(x, y);
  await t.settle();
}
async function asked(t, kind) {
  await opened(t, kind);
  if (kind === 'book') { await t.see(() => { setHover(true); if (!DICT.on) dictSwitch(DICT, dictBtn, 'dict', true); }); await t.settle(); }
  const sel = await bare[kind](t); await hover(t, sel); return sel;
}
const choice = (t, sel) => t.see(s => { const b = document.querySelector(s); return b && {head: (b.querySelector('.dhead, h4') || {}).textContent, n: b.querySelectorAll('.pch').length, one: (b.querySelector('.pch') || {}).innerText,
  buttons: [...b.querySelectorAll('.pch-voc button')].slice(0, 2).map(x => x.textContent), top: b.parentNode.firstElementChild === b, line: (b.querySelector('.pch-voc code') || {}).textContent}; }, sel);
for (const [kind] of KINDS) {
  const opts = {scene: 'glosses-pages', ...REFUSALS, storage: PLAYER.storage};
  page(`glosses: what Parseh chose for a word of a ${kind}`, opts, async t => {
    await asked(t, kind);
    const c = await choice(t, CLOUD + ' .dict > .pchoice');
    t.ok(c && c.n > 0 && c.top && new RegExp(CHOSE, 'i').test(c.head), `${kind}: over the dictionary's entries, what Parseh chose in this sentence`, c);
    t.has(c.one, 'chosen by:', `${kind}: with what chose it`);
    if (kind === 'book') t.eq(c.buttons[0], 'copy the vocabulary line', 'book: and its vocabulary line to copy');
    const E = kind === 'book' ? ['#chside', '#chsrc', '#chsrcbody', '#chvoc'] : ['#cloud .eside', '#cloud .esrc', '#cloud .esrcbody', null];
    await t.press(CLOUD + ' .mkedit');
    if (!await t.shown(E[0])) await t.press(E[1]);
    const e = await choice(t, E[2] + ' .pchoice');
    t.ok(e && e.top, `${kind}: in the editor's sources it stands first`, e);
    t.eq(e.buttons, ['→ vocabulary', 'meaning →'], `${kind}: with the two boxes it fills`);
    if (kind === 'book') {
      const was = await t.see(s => document.querySelector(s).value, E[3]);
      await t.press(E[2] + ' .pchoice .pch-voc button');
      const now = await t.see(s => document.querySelector(s).value, E[3]);
      t.ok(now.endsWith(e.line) && now !== was, 'book: one press puts its line in the vocabulary box', [was, now, e.line]);
    } else t.lacks(e.line, '\\', 'video: its line is plain text');
  });
  page(`glosses: what Parseh chose for a word of a ${kind}, in a narrow window`, opts, async t => {
    await t.resize(390, 820);
    await asked(t, kind);
    t.ok(await t.shown(':is(#cloud, .m-dsheet) .pchoice'), `${kind}, narrow: it is drawn`);
  });
  page(`glosses: the chooser has nothing for a word of a ${kind}`, {...opts, scene: 'glosses-pages/the chooser has nothing'}, async t => {
    await asked(t, kind);
    t.ok(await t.shown(CLOUD + ' .ddict'), `${kind}: the dictionary answers as it did`);
    t.eq([t.wrote(/choose$/).length > 0, await t.count('.pchoice')], [true, 0], `${kind}: and nothing is said of a choice`);
  });
  /* what is asked as the page loads, answered late */
  page(`glosses: a word of a ${kind} pointed at before the dictionary has answered`, opts, async t => {
    const about = t.holdAnswer(/POST .*lookup$/), where = t.holdAnswer(/__jobs\/where$/);
    await opened(t, kind);
    if (kind === 'book') { await t.see(() => { setHover(true); DICT.on = true; }); t.eq(await t.see(() => { const w = document.querySelector('#buildwhere'); return [w.classList.contains('pj-where'), w.innerText]; }), [true, ''], 'book: the header says nothing of where a build runs, and keeps its place, while that is asked'); }
    await hover(t, await t.see(kind => kind === 'book' ? `.p1 [data-c="${[...document.querySelectorAll('.p1 [data-c]')].map(e => +e.dataset.c).find(n => SRC[n] && SRC[n][1] && !SRC[n][4])}"]` : '#segs .seg .w[data-j]', kind));
    t.lacks(await t.text(CLOUD), 'Set any of them up', `${kind}: an answer still to come is not said to be "none"`);
    await about.go(); await where.go(); await t.move(1000);
    t.ok(await t.shown(CLOUD + ' .pchoice'), `${kind}: and the panel, open since before, has its dictionary when the answer is here`);
  });
  page(`glosses: the Vocabulary list of a ${kind} says what Parseh chose`, opts, async t => {
    await opened(t, kind);
    if (kind === 'book') { await own(t); await pick(t, 'book', 0, 1); await t.press('#rgowngo', {settle: false}); await follow(t, /^Done/); await t.press('#rgcancel'); }      // the blank book: a few lines to list
    await t.see(kind => { (kind === 'book' ? ParsehVocabReader.panel : ParsehPlayer.vocab.panel()).open(); }, kind);
    await t.settle();
    t.has(await t.text('.vocab-wrap .vr .vr-pch'), 'what Parseh chose here', `${kind}: each word of it can be asked about`);
    await t.press('.vocab-wrap .vr .vr-pch');
    t.has(await t.text('.vocab-wrap .vr .vr-pchoice'), /\[.+\]/, `${kind}: pressed, it says what was chosen, under the word`);
  });
}

/* ---------------- a device in the app: it glosses nothing itself, and never offers what it cannot get done */
for (const [kind] of KINDS) for (const who of ['can', 'cannot', 'none'])
  page(`glosses: a ${kind} in the app, ${who === 'none' ? 'no computer paired' : `the paired computer ${who} gloss it`}`, {scene: 'glosses-pages/the app, ' + who, form: 'phone', ...REFUSALS, storage: PLAYER.storage}, async t => {
    const is = `${kind}, ${who}: `;
    await opened(t, kind);
    await t.settle();
    const way = await t.see(() => ({row: !!document.querySelector('#rgwayrow') && !document.querySelector('#rgwayrow').hidden, own: document.documentElement.classList.contains('m-gloss-own'), go: (document.querySelector('#rgowngo') || {}).textContent}));
    if (who !== 'can') {
      t.eq([way.row, way.own], [false, false], `${is}Parseh's way is not offered`);
      if (who === 'none') {
        await t.see(kind => { (kind === 'book' ? ParsehVocabReader.panel : ParsehPlayer.vocab.panel()).open(); }, kind);
        await t.settle();
        t.eq([await t.count('.vocab-wrap .vr') > 0, await t.count('.vocab-wrap .vr-pch')], [true, 0], `${is}nor "what Parseh chose here" in the Vocabulary list`);
      }
      return;
    }
    t.eq([way.row, way.own], [true, true], `${is}Parseh's way is offered, and no other`);
    t.has(way.go, 'gloss on Study computer', `${is}and says on which computer`);
    const held = t.holdAnswer(once(/glossjob\/state/), {early: true});
    await t.see(() => document.querySelector('#rgn').click());        // in the app its door is a row of the gear
    await t.drawn();
    t.ok(held.seen > 0, `${is}(how things stand is asked as the sheet opens)`);
    await pick(t, kind, 0, kind === 'book' ? 0 : 1);
    await t.press('#rgowngo', {settle: false});
    const sent = await follow(t, /^(?!Sending)./);
    t.has(sent, /waiting for|Study computer/i, `${is}pressed, it says that it is sent`);
    t.eq(t.wrote(/glossjob\/start/).length, 1, `${is}once`);
    await held.go();
    await t.move(2000);
    t.eq(await line(t), sent, `${is}an answer of before the press, come after it, does not take that away`);
  });

/* ---------------- a device's browser: Parseh's way alone, behind one switch of the computer's */
for (const [kind, , sheet] of KINDS) {
  page(`glosses: a ${kind} in a device's browser`, {scene: 'glosses-pages', form: 'mobile', ...REFUSALS}, async t => {
    await opened(t, kind);
    await t.press('#rgn');
    t.eq(await Promise.all(['#rgwayrow', kind === 'book' ? '#rgownrow' : '#rgownpart', kind === 'book' ? '#rgpromptrow' : '#rgllmpart', '#rgansrow'].map(t.shown)), [false, true, false, false], `${kind}, a device: Parseh's way alone: no choice, no prompt, no answer`);
    t.lacks(await words(t, sheet) + ' ', LLM, `${kind}, a device: no line speaks of a prompt or an answer`);
    t.ok(await t.sideways() <= 0, `${kind}, a device: nothing goes past the side`, await t.sideways());
    await pick(t, kind, 0, 1);
    await t.press('#rgowngo', {settle: false});
    await follow(t, /^Glossing/);
    t.eq(t.wrote(/glossjob\/start/).map(a => a.body.layer), ['mobile'], `${kind}, a device: the computer is told where it was pressed`);
    t.has(await line(t), 'on ', `${kind}, a device: the computer does it, and the page follows`);
    await t.press('#rgownstop', {settle: false});
    await follow(t, /^(Stopped|Done)/);
    if (kind === 'book') t.eq(await Promise.all(['#chpen', '#narr', '#fold'].map(t.shown)), [false, false, false], 'book, a device: every other door that writes stays shut');
  });
  page(`glosses: a ${kind} in a device's browser, the switch off`, {scene: "glosses-pages/a device's stretch shut", form: 'mobile', ...REFUSALS}, async t => {
    await opened(t, kind);
    t.eq([t.wrote(/glossjob\/state/).length > 0, await t.shown('#rgn')], [true, false], `${kind}, a device, off: no "gloss a stretch"`);
    if (kind === 'book') { await t.see(() => { rgOpen(true); }); await t.settle(); t.eq(await t.shown('#rgbox'), false, 'book, a device, off: nor its sheet, however it is opened'); }
  });
  for (const form of ['desk', 'mobile'])
    page(`glosses: a ${kind}, ${form}: how things stood before the press, answered after it`, {scene: 'glosses-pages', form, ...REFUSALS}, async t => {
      const is = `${kind}, ${form}: `;
      await opened(t, kind);
      const held = t.holdAnswer(once(/glossjob\/state/), {early: true});
      await t.press('#rgn');
      t.ok(held.seen > 0, `${is}(how things stand is asked as the sheet opens)`);
      if (form === 'desk') await t.press('#rgwayown');
      await pick(t, kind, 0, 3);
      await t.press('#rgowngo', {settle: false});
      await follow(t, /^(Starting|Glossing)/);
      await held.go();
      const seen = [];
      for (let k = 0; k < 60 && !/^Done/.test(seen.at(-1) || ''); k++) { seen.push(await line(t)); await t.move(1000); }
      t.eq([seen.every(x => /^(Starting|Glossing|Done)/.test(x)), /^Done/.test(seen.at(-1))], [true, true], `${is}the job just started stays on the page, and is followed to its end`);
      const j = (await jobs(t, kind)).job;
      t.eq([j.state, j.done], ['done', j.total], `${is}which is the job's own`);
    });
}

// SPDX-License-Identifier: GPL-3.0-or-later
/* A GLOSS DELETED, AND A STRETCH OF A VIDEO GLOSSED WITH A CHATBOT, by the player's own hands (youtube/lib/player.js): a phrase's
   ✎ form, the panel, captions picked while the film stands still, the prompt off the clipboard, the answer, what is then on the
   page and in annotations.json.  What an answer may write is tests/test_glossregion.py's; the videos: scenes/glosses-stretch.py. */
import { film, PLAYER } from './dictionary-kit.mjs';
import { OPTS, SENTINEL, clip, copied, rowTest, setClip } from './glosses-kit.mjs';

const GLOSS = ['kana', 'tr', 'voc', 'en'], W = ([i, j]) => `#segs .seg[data-i="${i}"] .fa .w[data-j="${j}"]`;
const GLOSSES = {scene: 'glosses-stretch', refusals: [...OPTS.refusals, /youtube\/api\/edit$/], storage: PLAYER.storage};
const dataOf = p => { const b = p.slice(p.lastIndexOf('```json\n') + 8); return JSON.parse(b.slice(0, b.indexOf('\n```'))); };
const fence = d => '```json\n' + JSON.stringify(d, null, 2) + '\n```\n';
const disk = async (t, k) => { const d = (await t.later('the videos on disk'))[k]; return {...d, segs: JSON.parse(d.annotations).segments}; };
const glossOf = c => Object.fromEntries(GLOSS.filter(f => c[f]).map(f => [f, c[f]]));
const slots = L => ['tr', 'voc', 'en', ...(L.reading ? ['kana'] : [])], bare = (c, L) => !slots(L).some(f => (c[f] || '').trim());
const clock = s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0');
const open = async (t, k) => { await film(t); await t.open(t.notes.films[k]); await t.see(() => { window.__stay = 1; const F = window.__film; F.seeks = []; let at = F.at; Object.defineProperty(F, 'at', {get: () => at, set: v => { at = v; F.seeks.push(v); }}); }); };
const stayed = async (t, is) => t.eq(await t.see(() => window.__stay), 1, is + 'the page was not loaded again');
const plays = t => t.see(() => [__film.seeks, __film.going]);

/* a place of a caption that a hand can reach, brought under the film: a phrase, its line beside the phrases, or its time */
async function spot(t, i, what, j) {
  await t.page.mouse.move(1, 1); await t.settle();
  await t.see(i => { const r = document.querySelector(`#segs .seg[data-i="${i}"]`).getBoundingClientRect(), top = document.querySelector('#playerwrap').getBoundingClientRect().bottom; scrollBy({top: r.top + r.height / 2 - (top + innerHeight) / 2, behavior: 'instant'}); }, i);
  await t.settle();
  const at = await t.see(([i, what, j]) => {
    const seg = document.querySelector(`#segs .seg[data-i="${i}"]`), el = seg.querySelector(what === 'phrase' ? `.fa .w[data-j="${j}"]` : what === 'time' ? '.lab' : '.fa, .en-line');
    for (const r of el.getClientRects()) for (const y of [r.top + r.height / 2, r.top + 4, r.bottom - 4]) for (let d = 0; d < r.width / 2; d += 3) for (const x of [r.left + r.width / 2 + d, r.left + r.width / 2 - d]) {
      const h = document.elementFromPoint(x, y); if (!h || !seg.contains(h)) continue;
      if (what === 'phrase' ? h.closest('.w') === el : what === 'time' ? h.closest('.lab') === el : !h.closest('.w') && h.closest('.fa, .en-line')) return {x, y};
    }
    return null;
  }, [i, what, j]);
  if (!at) throw Error(`no hand can reach the ${what} of caption ${i}`);
  return at;
}
const press = async (t, i, what = 'line', j) => { const {x, y} = await spot(t, i, what, j); await t.page.mouse.click(x, y); await t.settle(); };
const cloud = async (t, [i, j]) => { const {x, y} = await spot(t, i, 'phrase', j); await t.page.mouse.move(x, y); await t.settle();
  return t.see(() => { const c = document.querySelector('#cloud'), s = q => { const e = c.querySelector(q); return e ? e.textContent.trim() : null; }; return c.hidden ? null : {none: s('.unwritten'), tr: s('.tr'), voc: s('.voc'), en: s('.en'), note: s('.note'), edit: !!c.querySelector('.mkedit')}; }); };
async function form(t, at) { await cloud(t, at); await t.press('#cloud .mkedit'); t.eq(await t.text('#cloud .ewhere'), `segment ${at[0]} chunk ${at[1]}`, `the form of phrase ${at} is open`); }
const boxes = t => t.see(() => Object.fromEntries([...document.querySelectorAll('#cloud .ef')].map(e => [e.dataset.f, e.value])));
const box = (t, f, v) => t.fill(`#cloud .ef[data-f="${f}"]`, v);
const said = t => t.text('#cloud .cstat');
const can = t => t.see(() => { const d = document.querySelector('#cloud .edel'), u = document.querySelector('#cloud .eundo'), on = e => !!e && e.getClientRects().length > 0; return [on(d) && !d.disabled, on(u)]; });       // a gloss to delete; a delete to undo
const shut = async t => { await t.key('Escape'); t.eq(await t.see(() => document.querySelector('#cloud').classList.contains('editing')), false, 'Escape shuts the form'); };
const remove = async t => { await t.press('#cloud .edel'); t.has(await said(t), /^gloss deleted/, 'the gloss is deleted'); };
const without = async (t, at) => { await form(t, at); await remove(t); await shut(t); };
const over = (t, at) => t.see(s => [...document.querySelectorAll(s + ' rt')].map(e => e.textContent), W(at));

const panel = async t => { await t.page.mouse.move(1, 1); await t.press('#rgn'); };
const names = t => t.texts('#rgfrom, #rgto');
const lit = t => t.see(() => [...document.querySelectorAll('#segs .seg')].filter(e => e.classList.contains('rgpick') && /inset/.test(getComputedStyle(e).boxShadow)).map(e => +e.dataset.i));
/* a..b picked afresh: a "from" that waits for its "to" is given one first */
async function pick(t, a, b, what = 'line') { const [x, y] = await names(t); if (x !== 'click a caption' && y === 'click a caption') await press(t, a, what); await press(t, a, what); if (b !== undefined) await press(t, b, what); }
async function nothing(t, is) { await setClip(t); await t.press('#rgcopy'); t.eq(await clip(t), SENTINEL, is + 'nothing is copied'); return t.text('#rgsum'); }
const report = t => t.see(() => { const b = document.querySelector('#rgreport'), out = {tally: (b.querySelector('.rgtally') || b).textContent}; let h; for (const e of b.children) { if (e.tagName === 'H5') h = e.textContent.replace(/ \(\d+\)$/, '').split(' — ')[0]; else if (e.tagName === 'UL' && h) out[h] = [...e.children].map(l => l.textContent); } return out; });
async function fill(t, answer) { if (answer) await t.fill('#rgans', typeof answer === 'string' ? answer : fence(answer)); await t.press('#rgfill'); return report(t); }
const mark = t => t.see(() => { document.querySelectorAll('#segs .seg').forEach(e => { e.__mine = 1; }); return scrollY; });
const redrawn = t => t.see(() => { const all = [...document.querySelectorAll('#segs .seg')]; return [all.filter(e => !e.__mine).map(e => +e.dataset.i), all.filter((e, i) => +e.dataset.i !== i).length, scrollY]; });
/* the captions whose line the panel covers; and how many stand beside it at all */
const covered = t => t.see(() => { const p = document.querySelector('#rgpanel').getBoundingClientRect(), out = {under: [], beside: 0};
  for (const e of document.querySelectorAll('#segs .seg')) { const r = e.querySelector('.fa, .en-line').getBoundingClientRect(); if (r.bottom <= p.top || r.top >= p.bottom || r.bottom < 0 || r.top > innerHeight) continue; out.beside++; if (r.right > p.left && r.left < p.right) out.under.push(+e.dataset.i); } return out; });

/* none: a phrase nobody glossed; del: one with everything, its gloss deleted; one: a complete one, one box of it emptied; run: captions;
   free: a phrase whose text is changed; again: captions glossed again; half: a phrase half glossed; note: a phrase with a note */
const FILMS = [
  {k: 'fa', name: 'Persian', none: [4, 1], del: [2, 1], one: [3, 1, 'tr'], run: [1, 3], free: [5, 0, 'نه مرسی،'], again: [4, 5], half: [3, 0], note: [1, 2]},
  {k: 'ja', name: 'Japanese', none: [6, 0], del: [2, 1], one: [3, 1, 'kana'], run: [2, 4], free: [5, 0, 'その本は'], again: [5, 6], half: [7, 0], note: [4, 2]},
  {k: 'it', name: 'Italian', none: [6, 1], del: [2, 0], one: [3, 1, 'en'], run: [0, 2], free: [5, 1, 'ciao'], again: [3, 4], half: [5, 0], note: [2, 0]}];
for (const V of FILMS) {
  const {k} = V, is = V.name + ': ', test = (what, fn) => rowTest(`stretch, a ${V.name} video: ${what}`, GLOSSES, async t => { await open(t, k); await fn(t, t.notes.langs[k], await disk(t, k)); await stayed(t, is); });

  test('a phrase nobody glossed, and a gloss deleted by hand', async (t, L, was) => {
    if (k === 'it') t.eq(JSON.parse(was.video).draft, true, '(a "draft" is left in its video.json)');
    t.eq(await t.see(() => [!!window.YTFRANK.help, !!document.querySelector('#draft'), [...document.querySelectorAll('header *')].filter(e => /^draft$/i.test(e.textContent.trim())).length]), [false, false, 0], is + 'no dictionary, no pairs, no translator, and nothing says "draft"');
    const want = was.segs.map(g => g.plain ? null : g.chunks.map(c => !(c.plain || (L.chars && !new RegExp('[' + L.chars + ']').test(c.fa)))));
    t.eq(await t.see(() => [...document.querySelectorAll('#segs .seg')].map(e => { const f = e.querySelector('.fa'); return f ? [...f.children].map(c => c.classList.contains('w')) : null; })), want, is + 'every phrase is one, glossed or not, but what is marked plain');
    const at = V.none, fa = was.segs[at[0]].chunks[at[1]].fa, chunk = async p => (await disk(t, k)).segs[p[0]].chunks[p[1]];
    const c = await cloud(t, at);
    t.eq([c.none, c.en, c.edit], ['nothing glossed yet', null, true], is + 'pointed at, it says that nothing is glossed yet, and offers ✎');
    await form(t, at);
    const b = await boxes(t);
    t.eq([b.fa, GLOSS.filter(f => b[f]), await can(t)], [fa, [], [false, false]], is + 'its text, empty boxes, and nothing to delete');
    await box(t, 'en', 'a meaning typed alone'); await t.press('#cloud .esave');
    t.has(await said(t), /^saved ✓/, is + 'one box alone is saved');
    t.eq([glossOf(await chunk(at)), await can(t)], [{en: 'a meaning typed alone'}, [true, false]], is + 'half a gloss by hand is a gloss, and can be deleted');
    await remove(t);
    t.eq((await disk(t, k)).annotations, was.annotations, is + 'deleted, the file is what it was, to the byte');
    await shut(t);
    /* one box emptied alone */
    await form(t, V.one); await box(t, V.one[2], ''); await t.press('#cloud .esave');
    t.eq([await t.attr('#cloud .cstat', 'class'), (await disk(t, k)).annotations === was.annotations], ['cstat bad', true], is + 'one box of a whole gloss emptied is refused, and nothing is written');
    t.has(await said(t), 'delete gloss', is + 'it says what to do'); t.has(await said(t), new RegExp(`\\b${V.one[2]}\\b`), is + 'and which box');
    await shut(t);
    /* a phrase with everything */
    const o = was.segs[V.del[0]].chunks[V.del[1]], drawn = await over(t, V.del);
    t.eq([!!o.note, !!o.col, o.free, !!o.en, !!o.words], [true, true, true, true, !!L.words], '(a phrase with a note, a colour, the transcript\'s mark' + (L.words ? ' and a word line)' : ')'));
    t.eq((await cloud(t, V.del)).en, o.en, is + 'its meaning is in its cloud');
    await form(t, V.del);
    const now = await boxes(t), mine = GLOSS.filter(f => f in now);
    t.eq([mine.map(f => now[f]), await can(t), await t.see(() => [...document.querySelectorAll('#cloud .mkrow button')].slice(0, 3).map(b => b.className))], [mine.map(f => o[f] || ''), [true, false], ['esave', 'edel', 'eundo']], is + 'the form has its gloss, and "delete gloss" beside save');
    t.eq(await t.attr('#cloud .edel', 'title'), "empty this chunk's transliteration, vocabulary and meaning (and its reading) — the text, the colour and the word line stay; undo delete puts the gloss back", is + 'which says what it does');
    await remove(t);
    const after = await boxes(t), left = Object.fromEntries(Object.entries(o).filter(([f]) => !GLOSS.includes(f)));
    t.eq([after.fa, mine.filter(f => after[f]), await can(t), await t.attr('#cloud .eundo', 'title')], [o.fa, [], [false, true], 'write the deleted gloss back'], is + 'the boxes are empty but the text\'s, and it can be undone');
    const whole = JSON.parse(was.annotations); whole.segments[V.del[0]].chunks[V.del[1]] = left;
    t.eq(JSON.parse((await disk(t, k)).annotations), whole, is + 'the file lost that gloss and nothing else');
    await shut(t);
    const g = await cloud(t, V.del);
    t.eq([g.none, g.en, g.tr, g.voc, g.note], ['nothing glossed yet', null, null, null, o.note], is + 'its cloud has only its note');
    t.eq(await over(t, V.del), o.words ? drawn : [], is + (o.words ? 'the readings of its words are still over it' : 'no reading is over it'));
    await form(t, V.del);
    t.eq(await can(t), [false, true], is + 'the form opened again can still undo it');
    await t.press('#cloud .eundo');
    t.has(await said(t), /^gloss written back ✓/, is + 'undone');
    const back = await boxes(t);
    t.eq([(await disk(t, k)).annotations === was.annotations, mine.map(f => back[f]), await can(t)], [true, mine.map(f => o[f] || ''), [true, false]], is + 'the file is what it was, to the byte, and the boxes have the gloss');
    await shut(t);
    t.eq([(await cloud(t, V.del)).en, await over(t, V.del)], [o.en, drawn], is + 'and so has the page');
  });

  test('a stretch picked, the prompt, the answer', async (t, L, was) => {
    const [a, b] = V.run, [i, j] = V.del, o = was.segs[i].chunks[j], name = n => `caption ${n}, ${clock(was.segs[n].start)}`, run = Array.from({length: b - a + 1}, (_, n) => a + n), drawn = await over(t, V.del);
    await without(t, V.del);
    const now = await disk(t, k);
    await press(t, a);
    t.eq(await plays(t), [[was.segs[a].start], true], is + '(the panel shut, a press on a caption plays it from its start)');
    await panel(t);
    t.eq([(await plays(t))[1], await t.attr('#rgn', 'aria-expanded'), await t.text('#rghead'), await names(t)], [false, 'true', 'gloss a stretch', ['click a caption', 'click a caption']], is + 'the panel opens, the film pauses, and it waits for two captions');
    const phrase = (was.segs[b].chunks || []).findIndex(c => !c.plain);
    await press(t, b, 'phrase', phrase);
    t.eq([await names(t), await lit(t)], [[name(b), 'click a caption'], [b]], is + 'a press on a phrase picks its caption');
    await press(t, a);
    t.eq([await names(t), await lit(t)], [[name(a), name(b)], run], is + 'an earlier one: the two change places, and all between them is lit');
    t.eq(await plays(t), [[was.segs[a].start], false], is + 'the film was not moved by the picking');
    t.eq(await t.see(() => { const x = s => document.querySelector(s).textContent.trim(); return [x('label.rgchk:has(#rgregloss)'), x('label.rgchk:has(#rgregloss) + .anote'), x('label.rgchk:has(#rgperfield)'), x('label.rgchk:has(#rgperfield) + .anote'), x('#rgcopy'), x('label[for="rgans"]'), x('#rgfill'), document.querySelector('#rgregloss').checked, document.querySelector('#rgperfield').checked]; }),
      ['re-gloss what is already glossed', 'its glosses are not sent, and the answer replaces them', 'also fill the empty boxes of partly glossed chunks', 'otherwise a chunk with any gloss is left exactly as it is', 'copy the prompt', "the LLM's answer", 'fill from the answer', false, false], is + 'its two boxes, unticked, and its buttons, in the guide\'s words');
    const u = await covered(t);
    t.ok(u.beside >= 2, '(captions stand beside the panel)', u); t.eq(u.under, [], is + 'none is under it');
    const prompt = await copied(t, '#rgpanel'), data = dataOf(prompt), sent = data.captions.flatMap(c => (c.chunks || []).map((h, n) => [c.i, n, h]));
    t.has(prompt, new RegExp(`^Parseh prompt · [^\\n]+\\n\\n# Gloss part of an? ${V.name} video, in English, for Parseh`), is + 'the prompt is for this language');
    t.eq(data.captions.map(c => [c.i, c.start, c.plain ? c.text : c.chunks.map(h => h.fa)]), run.map(n => [n, was.segs[n].start, was.segs[n].plain ? was.segs[n].text : was.segs[n].chunks.map(h => h.fa)]), is + 'it has the captions picked, their times, their phrases');
    const mine = sent.find(x => x[0] === i && x[1] === j)[2];
    t.eq([sent.filter(x => x[2].todo).map(x => [x[0], x[1], x[2].todo]), GLOSS.filter(f => f in mine), mine.words], [[[i, j, true]], [], o.words], is + 'only the phrase whose gloss was deleted is to do, with no gloss' + (o.words ? ', with its word line' : ''));
    const rest = sent.filter(x => x[2] !== mine), file = ([x, y]) => now.segs[x].chunks[y];
    t.eq(rest.map(x => [!!x[2].plain, ...GLOSS.map(f => x[2][f] || '')]), rest.map(x => [!!file(x).plain, ...GLOSS.map(f => file(x).plain || (f === 'kana' && !L.reading) ? '' : file(x)[f] || '')]), is + 'the others go with their gloss as it is written, what is plain with none');
    t.has(await t.text('#rgsum'), `${sent.length} chunks, 1 to gloss, ${rest.filter(x => !file(x).plain).length} glossed sent as context`, is + 'the panel counts them');

    /* the answer */
    const answer = structuredClone(data), c = answer.captions.find(x => x.i === i).chunks[j]; delete c.todo; Object.assign(c, glossOf(o));
    await t.fill('#rgans', 'Here it is:\n\n' + fence(answer));
    const y = await mark(t), rep = await fill(t);
    t.has(rep.tally, 'filled 1 · completed 0 · replaced 0', is + 'the answer fills it'); t.eq(Object.keys(rep), ['tally'], is + 'nothing is kept, dropped or unanswered');
    t.eq((await disk(t, k)).annotations, was.annotations, is + 'the file is what it was before the delete, to the byte');
    t.eq([await redrawn(t), await lit(t)], [[[i], 0, y], run], is + 'that caption alone is drawn again, where it stood, the page not moved, the run still lit');
    t.eq([(await cloud(t, V.del)).en, await over(t, V.del)], [o.en, drawn], is + 'its cloud has the meaning again, and the readings are over it');

    /* an answer that writes over everything, and over a caption that was not asked for */
    const none = await nothing(t, is + 'with nothing left to gloss: ');
    t.has(none, '0 to gloss', is + 'the panel counts none'); t.has(none, 'nothing was copied', is + 'and says so');
    const wild = structuredClone(data), out = b + 1 < was.segs.length ? b + 1 : a - 1; let n = 0;
    for (const h of wild.captions.flatMap(x => x.chunks || [])) { n++; delete h.todo; h.en = 'REWRITTEN ' + (h.en || h.fa); if (!h.plain) Object.assign(h, {tr: 'rewritten', voc: 'rewritten vocabulary', note: 'a note a chatbot wrote', col: 'red'}, L.reading ? {kana: 'かきかえ'} : {}); }
    wild.captions.push({i: out, start: was.segs[out].start, chunks: was.segs[out].chunks.map(h => ({fa: h.fa, en: 'STRAY'}))});
    await mark(t);
    const no = await fill(t, wild);
    t.has(no.tally, 'filled 0 · completed 0 · replaced 0', is + 'an answer that rewrites everything writes nothing'); t.has(no.tally, 'nothing was written', is + 'and the report says so');
    t.eq([no.kept.length, no.kept.filter(x => !/already glossed -- left as it is|plain text, never glossed/.test(x))], [n, []], is + 'every phrase is said to be kept, and why');
    t.eq(no.dropped.map(x => x.startsWith(`caption ${out} `)), [true], is + 'and the caption nobody asked for to be dropped');
    t.eq([(await disk(t, k)).annotations === was.annotations, (await redrawn(t))[0]], [true, []], is + 'nothing moved, in the file or on the page');
    for (const s of run) for (const [h, x] of (was.segs[s].chunks || []).entries()) if (!x.plain) t.eq((await cloud(t, [s, h])).en, x.en, is + `phrase ${s} ${h} has the meaning it had`);
    /* shut */
    await t.page.mouse.move(1, 1); await t.settle();
    if (k === 'it') await t.press('#rgclose'); else { await t.press('#rghead'); await t.key('Escape'); }
    t.eq([await t.shown('#rgpanel'), await t.count('.rgpick'), await t.see(() => document.body.classList.contains('rgpicking'))], [false, 0, false], is + `${k === 'it' ? 'its ✕' : 'Escape'} shuts the panel, and nothing is lit`);
    await press(t, b);
    t.eq([(await plays(t))[0].at(-1), (await plays(t))[1]], [was.segs[b].start, true], is + 'a press on a caption plays it again');
  });

  test('a text changed, the caption let free', async (t, L, was) => {
    const [i, j, fa] = V.free, old = was.segs[i], text = old.chunks.map((c, n) => n === j ? fa : c.fa).join(L.word_sep);
    t.has(was.transcript, old.text, '(the caption is as the transcript has it)');
    await form(t, [i, j]); await box(t, 'fa', fa); await t.press('#cloud .efree'); await t.press('#cloud .esave');
    t.has(await said(t), /^saved ✓/, is + 'the new text is saved');
    const g = (await disk(t, k)).segs[i];
    t.eq([g.chunks[j].fa, g.chunks[j].free, g.text], [fa, true, text], is + 'the phrase is free, and the caption\'s text follows it');
    await shut(t); await setClip(t);
    const p = await spot(t, i, 'line');
    await t.page.keyboard.down('Shift'); await t.page.mouse.click(p.x, p.y); await t.page.keyboard.up('Shift'); await t.settle();
    t.eq(await clip(t), text.replace(/\s+/g, ' ').trim(), is + 'a press with Shift beside the phrases copies the caption as it is now');
    await without(t, [i, j]); await panel(t); await press(t, i);
    t.eq([(await names(t))[1], await lit(t)], ['click a caption', [i]], is + 'one caption picked');
    const prompt = await copied(t, '#rgpanel'), data = dataOf(prompt), c = data.captions[0].chunks[j];
    t.eq([data.captions.map(x => x.i), c.fa, c.todo], [[i], fa, true], is + 'the prompt has that caption alone, with the new text');
    t.lacks(prompt, old.text, is + 'and nowhere the transcript\'s'); t.lacks(JSON.stringify(data), old.chunks[j].fa, is + 'nor the phrase\'s old one');
    delete c.todo; Object.assign(c, {en: 'the meaning of the new text', tr: 'new text'}, L.reading ? {kana: 'そのほんは'} : {});
    t.has((await fill(t, data)).tally, 'filled 1 · completed 0 · replaced 0', is + 'an answer to it lands');
    const now = (await disk(t, k)).segs[i].chunks[j];
    t.eq([now.fa, now.free, now.en], [fa, true, 'the meaning of the new text'], is + 'beside the new text');
  });

  test('a stretch glossed again', async (t, L, was) => {
    const [a, b] = V.again, all = was.segs.flatMap((g, i) => i < a || i > b ? [] : (g.chunks || []).map((c, j) => [i, j, c])).filter(x => !x[2].plain), some = all.filter(x => !bare(x[2], L)).length, none = all.length - some;
    await panel(t); await pick(t, a, b); await t.press('#rgregloss');
    const data = dataOf(await copied(t, '#rgpanel'));
    t.eq(data.captions.flatMap(c => c.chunks || []).filter(c => !c.plain).map(c => [c.todo, GLOSS.filter(f => f in c)]), all.map(() => [true, []]), is + 'every phrase is to be done, and no gloss is sent');
    t.has(await t.text('#rgsum'), `${all.length} to gloss, 0 glossed sent as context`, is + 'the panel counts them');
    for (const c of data.captions.flatMap(x => x.chunks || [])) if (!c.plain) { delete c.todo; Object.assign(c, {en: 'afresh: ' + c.fa, voc: 'afresh vocabulary'}, L.require_tr ? {tr: 'afresh'} : {}, L.reading ? {kana: 'あらた'} : {}); }
    await t.press('#rgregloss');                                     // the box as it is when the answer is filled decides
    const kept = await fill(t, data);
    t.has(kept.tally, `filled ${none} · completed 0 · replaced 0`, is + 'unticked before the answer is filled: nothing is replaced'); t.eq(kept.kept.length, some, is + 'every gloss is said to be kept');
    const before = await disk(t, k), said = (i, j) => data.captions.find(c => c.i === i).chunks[j];
    t.eq(before.annotations === was.annotations, !none, is + (none ? 'only what had no gloss is filled' : 'nothing is written'));
    const N = all.filter(([i, j]) => { const c = before.segs[i].chunks[j]; return !bare(c, L) && slots(L).some(f => (c[f] || '').trim() !== (said(i, j)[f] || '').trim()); }).length;
    await t.press('#rgregloss');
    const button = () => t.see(() => { const x = document.querySelector('#rgfill'); return [x.textContent, x.classList.contains('armed')]; }), ARMED = [`replace ${N} ${N === 1 ? 'gloss' : 'glosses'} — press again`, true], PLAIN = ['fill from the answer', false];
    const ask = await fill(t);
    t.eq(await button(), ARMED, is + 'ticked: the first press asks for another'); t.has(ask.tally, new RegExp(`^${N} existing gloss(es)? will be replaced`), is + 'and says how many it would replace');
    await t.move(2000); t.eq(await button(), ARMED, is + 'two seconds later it still waits');
    await t.move(2500); t.eq(await button(), PLAIN, is + 'left alone more than four seconds, it is as it was');
    await fill(t); t.eq(await button(), ARMED, is + 'it asks again');
    await t.see(() => { const x = document.querySelector('#rgans'); x.focus(); x.setSelectionRange(x.value.length, x.value.length); }); await t.type('', ' ');
    t.eq([await button(), (await disk(t, k)).annotations === before.annotations], [PLAIN, true], is + 'the answer changed: as it was, and nothing is written yet');
    await fill(t); await mark(t);
    t.has((await fill(t)).tally, `filled 0 · completed 0 · replaced ${N}`, is + 'the second press replaces them');
    const now = await disk(t, k);
    t.eq(all.map(([i, j]) => glossOf(now.segs[i].chunks[j])), all.map(x => ({...(L.reading ? {kana: 'あらた'} : {}), ...(L.require_tr ? {tr: 'afresh'} : {}), voc: 'afresh vocabulary', en: 'afresh: ' + x[2].fa})), is + 'every phrase has the answer\'s gloss');
    t.eq([(await redrawn(t))[0], (await cloud(t, all[0])).en], [[...new Set(all.map(x => x[0]))], 'afresh: ' + all[0][2].fa], is + 'those captions are drawn again, with it');
  });

  test('a phrase half glossed by hand', async (t, L) => {
    const [i, j] = V.half;
    await form(t, V.half); await remove(t); await box(t, 'en', 'a meaning somebody wrote'); await t.press('#cloud .esave');
    t.has(await said(t), /^saved ✓/, is + 'its meaning alone is saved'); await shut(t);
    const g = (await disk(t, k)).segs[i];
    await panel(t); await pick(t, i, i, 'time');
    t.eq([await names(t), await plays(t)], [Array(2).fill(`caption ${i}, ${clock(g.start)}`), [[], false]], is + 'a caption picked by its time; the film does not move');
    await nothing(t, is + 'a phrase with any gloss is left as it is: ');
    await t.press('#rgperfield');
    const data = dataOf(await copied(t, '#rgpanel')), empty = c => ['kana', 'tr', 'voc', 'en'].filter(f => (f !== 'kana' || L.reading) && !(c[f] || '').trim());
    t.eq([data.captions[0].chunks.map(c => c.todo || null), data.captions[0].chunks[j].en], [g.chunks.map(c => bare(c, L) ? true : empty(c).length ? empty(c) : null), 'a meaning somebody wrote'], is + '"also fill the empty boxes": each is asked for its empty boxes, with the meaning it has');
    const asked = data.captions[0].chunks[j].todo; let n = 0;
    for (const c of data.captions[0].chunks) if (Array.isArray(c.todo)) { n++; for (const f of c.todo) c[f] = f === 'kana' ? 'ありがとう' : 'filled ' + f; delete c.todo; }
    data.captions[0].chunks[j].en = 'CHANGED by the answer';
    const rep = await fill(t, data);
    t.has(rep.tally, `filled 0 · completed ${n} · replaced 0`, is + 'the answer completes it');
    t.eq(rep.kept.length, 1, is + 'one thing is kept'); t.has(rep.kept[0], /already glossed -- left as it is \(the answer changed `en`\)/, is + 'the meaning somebody wrote');
    const c = (await disk(t, k)).segs[i].chunks[j];
    t.eq([c.en, asked.map(f => c[f])], ['a meaning somebody wrote', asked.map(f => f === 'kana' ? 'ありがとう' : 'filled ' + f)], is + 'and so it is in the file, its empty boxes filled');
  });

  test('a phrase with a note cut in two and joined', async (t, L, was) => {
    const [i, j] = V.note, c = was.segs[i].chunks[j], N = was.segs[i].chunks.length;
    await form(t, V.note); await t.press('#cloud .edv[data-dv="split"]');
    if (await t.count('#dvpair .dvcol') !== 2) await t.press('#dvwhere .dvcut');
    const two = await t.see(() => [...document.querySelectorAll('#dvpair .dvcol')].map(x => x.dataset.fa));
    await t.press('#dvdo');
    t.eq(await t.text('#dvstat'), 'done ✓', is + 'it is cut, not refused');
    const cut = (await disk(t, k)).segs[i].chunks;
    t.eq([cut.length, cut[j].fa, cut[j + 1].fa, cut[j].note, cut[j + 1].note], [N + 1, two[0], two[1], c.note, undefined], is + 'two phrases, the note with the first');
    t.has(await t.text('#dvnotes'), 'annotations.json is what was written', is + 'the sheet says what was written'); t.lacks(await t.text('#dvnotes'), 'parts/', is + 'and nothing of files that are no more');
    await t.press('#dvdo');
    t.eq(await t.shown('#dvbox'), false, is + 'and shuts');
    await form(t, V.note); await t.press('#cloud .edv[data-dv="next"]');
    t.eq(await t.text('#dvdo'), 'join', is + 'the next can be joined to it');
    await t.press('#dvdo');
    t.eq(await t.text('#dvstat'), 'done ✓', is + 'they are joined, not refused');
    const one = (await disk(t, k)).segs[i].chunks;
    t.eq([one.length, one[j].fa, one[j].note, one[j].col], [N, c.fa, c.note, c.col], is + 'one phrase again, with its note and its colour');
    await t.press('#dvdo');
    t.eq((await cloud(t, V.note)).note, c.note, is + 'and its cloud has the note');
  });
}

rowTest('stretch: the panel covers no caption, whatever the window', GLOSSES, async t => {
  await open(t, 'fa'); await panel(t); await pick(t, 1, 3);
  const was = await names(t), clear = async what => { const u = await covered(t); t.ok(u.beside, `(${what}: captions stand beside the panel)`, u); t.eq(u.under, [], what + ': no caption is under the panel'); };
  for (const [w, h] of [[1280, 900], [900, 800], [1920, 1000]]) { await t.resize(w, h); await clear(`${w} × ${h}`); }
  const m = await t.see(() => { const r = document.querySelector('main').getBoundingClientRect(); return [r.left, document.documentElement.clientWidth - r.right].map(Math.round); });
  t.near(m[0], m[1], 2, 'where there is room the column stays in the middle');
  await t.resize(1280, 900); await t.press('#sbs');
  t.eq(await t.see(() => document.body.classList.contains('sbs')), true, 'the film beside the captions'); await clear('the film beside the captions');
  await t.press('#sbs'); t.eq(await names(t), was, 'what was picked still is');
});

const MARKS = '#rgrow .llmrow-opt[data-option="marks"]';
rowTest('stretch: the short vowels an answer may add', GLOSSES, async t => {
  for (const k of ['ja', 'it']) { await open(t, k); await panel(t); t.eq([await t.count('#rgrow .llmrow-opt[data-option="translit"]'), await t.count(MARKS)], [1, 0], `${k}: no choice about short vowels, for a language that has none`); }
  await open(t, 'fa'); await panel(t);
  t.eq(await t.see(s => { const l = document.querySelector(s), c = l.querySelector('select'); return [l.textContent.split(':')[0], c.value, [...c.options].map(o => o.textContent)]; }, MARKS), ['short vowels', 'nomarks', ['as they are', 'write them']], 'Persian: "short vowels: as they are", or "write them"');
  await t.page.mouse.move(1, 1); await t.press('#rghead'); await t.key('Escape');
  const vow = (s, m) => s.replace(/\p{L}/gu, '$&' + m), FATHA = '\u064e', DAMMA = '\u064f', seg = async i => (await disk(t, 'fa')).segs[i];
  /* a phrase's gloss deleted, asked for, and answered with the gloss it had and this text; the others vowelled too */
  const round = async (i, j, choice, fa) => {
    const was = (await seg(i)).chunks[j];
    await without(t, [i, j]); await panel(t); await pick(t, i, i, 'time'); await t.choose(MARKS + ' select', choice);
    const prompt = await copied(t, '#rgpanel'), d = dataOf(prompt), mine = d.captions[0].chunks[j];
    t.eq([mine.todo, mine.fa], [true, was.fa], `the phrase asked for is phrase ${i} ${j}`);
    d.captions[0].chunks.forEach((c, n) => { if (n !== j && !c.plain) c.fa = vow(c.fa, FATHA); });
    delete mine.todo; Object.assign(mine, glossOf(was), {fa});
    const rep = await fill(t, d), now = await seg(i);
    t.eq(t.wrote(/region\/apply$/).at(-1).body.marks, choice, `the answer goes with "${choice}", as the panel says`);
    await t.press('#rgclose');
    return {prompt: prompt.split('\n')[0], says: prompt.replace(/\s+/g, ' ').includes('with its short vowels added and nothing else changed'), rep, was, now};
  };
  const [i, j] = [1, 1], g = await seg(i), fa = g.chunks[j].fa, one = await round(i, j, 'marks', vow(fa, FATHA));
  t.has(one.prompt, / · marks$/, '"write them": the first line says so'); t.eq(one.says, true, 'and the prompt what may be added');
  t.eq(one.rep, {tally: 'filled 1 · completed 0 · replaced 0 · vowelled 1'}, 'the report counts it, and nothing is kept or dropped');
  t.eq([one.now.chunks[j].fa, glossOf(one.now.chunks[j])], [vow(fa, FATHA), glossOf(one.was)], 'the phrase has its marks and its gloss');
  t.eq([one.now.text, one.now.chunks.filter((_c, n) => n !== j).map(c => c.fa)], [g.text, g.chunks.filter((_c, n) => n !== j).map(c => c.fa)], 'the caption\'s own text and the other phrases have none');
  t.eq((await t.text(W([i, j]))).replace(/\s+/g, ' ').trim(), vow(fa, FATHA), 'and the page shows them');
  const two = await round(i, j, 'marks', vow(fa, DAMMA));
  t.eq([two.rep.tally, two.rep.kept.length, two.now.chunks[j].fa], ['filled 1 · completed 0 · replaced 0 · vowelled 0', 1, vow(fa, FATHA)], 'a phrase that has marks keeps its own'); t.has(two.rep.kept[0], 'already has its marks -- left as it is', 'and the report says so');
  const three = await round(i, 0, 'nomarks', vow((await seg(i)).chunks[0].fa, FATHA));
  t.has(three.prompt, / · no marks$/, '"as they are": the first line says so'); t.eq(three.says, false, 'and the prompt speaks of no marks');
  t.eq([three.rep.tally, three.now.chunks[0].fa], ['filled 1 · completed 0 · replaced 0', three.was.fa], 'the gloss is written, and not one mark');
});
rowTest('stretch: a "draft" left in a video.json', GLOSSES, async t => {
  const was = (await disk(t, 'it')).video;
  await open(t, 'it'); await without(t, [2, 0]);
  t.eq([(await disk(t, 'it')).video, 'draft' in JSON.parse((await disk(t, 'fa')).video)], [was, false], 'is neither read nor taken away, and is given to no other');
});
rowTest('stretch: a browser that will not take a video\'s prompt', GLOSSES, async t => {
  await open(t, 'fa'); await without(t, [2, 1]); await panel(t); await press(t, 2); await setClip(t);
  await t.see(() => { const real = navigator.clipboard.writeText; window.refuse = true; navigator.clipboard.writeText = x => window.refuse ? Promise.reject(new DOMException('denied', 'NotAllowedError')) : real(x); document.execCommand = () => false; });
  await t.press('#rgcopy');
  t.eq([await clip(t), await t.shown('#rgpromptrow')], [SENTINEL, true], 'nothing is copied, and the prompt is there to copy by hand'); t.has(await t.text('#rgcopysay'), 'would not put it on the clipboard', 'the panel says so');
  const held = await t.see(() => { window.refuse = false; return document.querySelector('#rgprompt').value; });
  t.eq([await copied(t, '#rgpanel'), await t.see(() => document.querySelector('#rgpromptrow').hidden)], [held, true], 'pressed again, that same prompt is copied, and the box goes');
});

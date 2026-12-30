// SPDX-License-Identifier: GPL-3.0-or-later
/* A DOCUMENT AND A DECK AS ONE PAGE FOR A WEBSITE: the press that makes it (static/app.js madeDownload, decks.js), and the
   file opened as a student without Parseh opens it (static/export.js).  What the file holds: fn/studio-export.py; opened from
   the disk, and heard: journey/studio-export.mjs.  Scenes: scenes/studio-export.py. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/export: ' + scene, ...more});
// the file made, and opened with nothing of Parseh's around it: a page made of its text alone, at an address that is no server's
const opened = async t => {
  await t.open('/lib/devkit.css');
  await t.see(async ([method, path, body]) => {
    const r = await fetch(path, {method, ...(body ? {headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body)} : {})});
    if (!r.ok) throw Error(await r.text());
    const a = document.body.appendChild(document.createElement('a'));
    a.id = 'the-file'; a.textContent = 'the file'; a.href = URL.createObjectURL(new Blob([await r.arrayBuffer()], {type: 'text/html'}));
  }, t.notes.file);
  await t.press('#the-file');                                // (a page that left from inside t.see would take its answer with it)
  t.asked.length = 0;
};
const askedNobody = t => t.eq(t.asked.map(a => a.path), [], 'the page asked for nothing: all of it is in the file');
const look = t => t.see(() => [document.body.dataset.theme || 'paper', document.querySelector('#xp-theme').value, getComputedStyle(document.body).backgroundColor]);
// what the page keeps in the browser (the stage's own two marks aside)
const kept = t => t.see(async () => [Object.keys(localStorage).filter(k => k !== 'parseh_mode'), Object.keys(sessionStorage).filter(k => !['__stage', '__touched'].includes(k)), document.cookie,
  await indexedDB.databases().then(d => d.length, () => 0)]);
const toast = t => t.text('#toast');
// what the page hands the browser to save, as it was given
const saving = t => t.see(() => { const was = URL.createObjectURL; window.__saved = []; URL.createObjectURL = b => { const u = was.call(URL, b); window.__saved.push(b); return u; };
  const ask = window.fetch; window.fetch = async (...a) => { const r = await ask(...a); if (/\/html(\?|$)/.test(r.url)) window.__sent = r.clone().text(); return r; }; });

/* ---------------- the press */
page('a document made a page', at('a document\'s page', {open: true}), async t => {
  await saving(t);
  const here = await t.see(() => location.href), url = `/studio/download/${t.notes.doc}/html`;
  await t.press('details.dropdown:has(#dl-html) > summary');
  t.eq(await t.see(() => { const a = [...document.querySelectorAll('details.dropdown[open] .menu a')], i = a.findIndex(x => x.id === 'dl-html'); return [a[i - 1].id, a[i].textContent.trim(), new URL(a[i].href).pathname]; }),
    ['dl-pdf', 'HTML page, for a website (.html)', url], 'the menu offers the page under the PDF, and is a plain link for a browser with no scripts');
  const slow = t.holdAnswer(/GET \/studio\/download\/.*html/);
  await t.press('#dl-html', {settle: false});
  await t.drawn();
  const bar = () => t.see(() => { const b = document.querySelector('header.topbar .made-work'); return b && [b.querySelector('.made-say').textContent, b.querySelector('.bar').getClientRects().length > 0]; });
  t.has((await bar())[0], /^Making the HTML page of “.+”…$/, 'the press says at once, where the menu was, what is being made');
  t.eq([await t.count('header.topbar details.dropdown[open]'), await t.see(() => document.querySelector('#dl-html').classList.contains('disabled'))], [0, true], 'the menu is closed, and its entry rests');
  await t.move(18000);
  t.eq([(await bar())[1], await t.text('.made-when')], [true, '18 s'], 'a computer that takes its time is waited for, and the time counted');
  await slow.go();
  t.has(await toast(t), /^HTML page exported: .+\.html$/, 'the file\'s name is said when it has come');
  t.eq([await bar(), await t.see(() => document.querySelector('#dl-html').classList.contains('disabled'))], [null, false], 'the bar is gone, and the entry is back');
  t.eq(await t.see(async () => { const mine = await window.__saved[0].text(); return [window.__saved.length, mine === await window.__sent, mine.length > 100000]; }), [1, true, true], 'what is saved is what the computer sent');
  const lost = t.holdAnswer(/GET \/studio\/download\/.*html/, {lose: 'before'});
  await t.press('details.dropdown:has(#dl-html) > summary');
  await t.press('#dl-html');
  t.eq((await bar()), ['The HTML page was not saved: the connection to Parseh failed before it arrived.', false], 'a connection that fails is said where the bar was');
  t.eq(await t.see(() => [...document.querySelectorAll('.made-work button')].filter(b => !b.hidden).map(b => b.textContent)), ['Try again', 'Close'], 'with Try again and Close');
  await lost.go();
  await t.press('.made-work [data-x=again]');
  t.eq([await t.see(() => window.__saved.length), await bar()], [2, null], 'Try again gives the page');
  t.eq(await t.see(() => location.href), here, 'and through all of it the document stays on the screen');
});
page('a document that is gone, made a page', at('a document\'s page', {open: true, refusals: [/download\/.*html/]}), async t => {
  await t.see(id => fetch('/studio/api/docs/' + id, {method: 'DELETE'}).then(r => r.status), t.notes.doc);
  await t.press('details.dropdown:has(#dl-html) > summary');
  await t.press('#dl-html');
  t.eq(await t.text('.made-say'), 'The HTML page was not saved: document not found.', 'a refusal is said in the computer\'s own words');
  await t.press('.made-work [data-x=stop]');
  t.eq(await t.count('.made-work'), 0, 'and Close puts it away');
});
page('exercises picked, made a page', at('a deck\'s page', {open: true}), async t => {
  await saving(t);
  t.eq(await t.see(() => { const b = document.querySelector('#btn-export-html'); return [b.disabled, b.previousElementSibling.id]; }), [true, 'btn-cram'], 'the button stands beside Cram, and rests while nothing is picked');
  await t.press('.dk-row:nth-of-type(1) .dk-select');
  await t.see(() => { const all = [...document.querySelectorAll('.dk-row .dk-select')]; all[2].dispatchEvent(new MouseEvent('click', {bubbles: true, shiftKey: true})); });
  t.eq(await t.text('#browse-selected'), '3 selected', 'three are picked');
  const slow = t.holdAnswer(/POST .*export-html/);
  await t.press('#btn-export-html', {settle: false});
  await t.drawn();
  t.eq([await t.text('.dk-bulkbar + .made-work .made-say'), await t.text('#btn-export-html')], ['Exporting 3 exercises of “Esercizi di prova” to HTML…', 'Exporting…'], 'the press says under its row what is being made');
  await slow.go();
  t.eq([await toast(t), await t.text('#btn-export-html'), await t.see(() => document.querySelector('#btn-export-html').disabled)], ['3 exercises exported: esercizi-di-prova.html', 'Export selected to HTML', false], 'then how many went and into which file');
  t.eq(t.wrote(/export-html/).map(w => w.body.ids), [t.notes['deck-ids'].slice(0, 3)], 'the picked ones are asked for, and no other');
  t.eq(await t.see(() => window.__saved.length), 1, 'and one file is saved');
});
page('exercises on a phone\'s browser', at('a deck\'s page', {open: true, form: 'mobile'}), async t => t.eq([await t.count('#btn-export-html'), await t.shown('#btn-export-html')], [1, false], 'the export is not offered there'));

/* ---------------- the document's file */
page('the page of a document, read', at('a document, the file'), async t => {
  await opened(t);
  const first = await look(t);
  t.eq(first.slice(0, 2), ['sepia', 'sepia'], 'the page opens on sepia, and its Aa says so');
  const inside = await t.see(async () => ({pictures: (await Promise.all([...document.images].map(i => i.decode().then(() => i.src.startsWith('data:') && i.naturalWidth > 0, () => false)))).map(Boolean),
    maths: [...document.querySelectorAll('#sheet .math')].map(m => !!m.querySelector('svg')), sounds: [...document.querySelectorAll('#sheet figure.audio audio')].filter(a => !a.closest('.exercise')).map(a => [a.src.startsWith('blob:'), Math.round(a.duration * 10) / 10, a.dataset.frag || ''])}));
  t.all(inside.pictures, Boolean, 'every picture is drawn from the file itself');
  t.all(inside.maths, Boolean, 'every formula is drawn');
  t.eq(inside.sounds, [[true, 1.5, ''], [true, 1.5, '#t=0,0.4']], 'the recording and its clip can be played, from the file itself');
  await t.press('.xp-contents > summary');
  const to = await t.see(() => [...document.querySelectorAll('.xp-contents a')].pop().getAttribute('href'));
  await t.press(`.xp-contents a[href="${to}"]`);
  t.near(await t.see(h => document.getElementById(decodeURIComponent(h.slice(1))).getBoundingClientRect().top, to), 40, 140, 'the contents lead to their place in the page');
  await t.see(() => scrollTo(0, 0));
  await t.press('.xp-glosses > summary');
  const rows = () => t.see(() => [...document.querySelectorAll('.xp-glosses tbody tr')].filter(r => !r.hidden).map(r => r.textContent)), all = (await rows()).length;
  await t.type('.xp-gl-filter', 'MELA');
  const left = await rows();
  t.ok(left.length > 0 && left.length < all && left.filter(r => !/mela/i.test(r)).length === 0, 'the glosses are found by their words', [left.length, all]);
  await t.over('#sheet p .fn');
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet .fncloud')].filter(c => getComputedStyle(c).visibility !== 'hidden' && c.getClientRects().length).length), 1, 'a note shows its words when it is pointed at');
  t.eq(await kept(t), [[], [], '', 0], 'nothing is kept in the browser');
  askedNobody(t);
});
page('the size and the theme of an exported page', at('a document, the file', {dark: true}), async t => {
  await opened(t);
  const first = await look(t), size = () => t.see(() => parseFloat(getComputedStyle(document.querySelector('#sheet p')).fontSize)), was = await size();
  t.eq(first[0], 'sepia', 'on a dark computer too it opens on sepia');
  await t.press('.xp-aa > summary');
  await t.see(() => { const r = document.querySelector('#xp-size'); r.value = '22'; r.dispatchEvent(new Event('input', {bubbles: true})); });
  t.eq(await t.text('#xp-size-out'), '129%', 'Aa says the size');
  t.near(await size() / was, 22 / 17, 0.02, 'and the text is that much larger');
  const seen = {};
  for (const theme of ['paper', 'dark', 'sepia']) { await t.choose('#xp-theme', theme); seen[theme] = await look(t); }
  t.eq([Object.entries(seen).map(([k, v]) => v[0] === k), new Set(Object.values(seen).map(v => v[2])).size, seen.sepia[2]], [[true, true, true], 3, first[2]], 'each theme is another paper, and sepia the one it opened on');
  await t.key('Escape');
  t.eq(await t.count('.xp-aa[open]'), 0, 'Escape shuts it');
  await t.choose('#xp-theme', 'dark');
  t.eq(await kept(t), [[], [], '', 0], 'neither is kept in the browser');
  await opened(t);
  t.eq([await look(t), await t.text('#xp-size-out')], [first, '100%'], 'opened again, the page is as it was at first');
  await t.page.emulateMedia({media: 'print'});
  t.eq(await t.see(() => ['.xp-bar', '.xp-contents', '.xp-glosses'].map(s => getComputedStyle(document.querySelector(s)).display)), ['none', 'none', 'none'], 'printed, its bar and its panels are left off');
  t.eq(await t.see(() => [...document.querySelectorAll('.xp-foot a')].map(a => getComputedStyle(a, '::after').content)), ['" (https://github.com/parseh-io/Parseh)"', '" (https://parseh.io/guide)"'], 'and the foot\'s links are written out');
});
page('the exercises of an exported page', at('a document with no video, the file'), async t => {
  await opened(t);
  const TOP = '#sheet .exercise:not(.ex-step .exercise)';
  // every choice answered right but the first single choice
  const wrong = await t.see(top => { const all = [...document.querySelectorAll(top + '[data-primitive=choice]')], at = all.findIndex(e => e.dataset.subtype === 'single-choice');
    all.forEach((e, i) => (i === at ? [e.querySelector('.ex-option[data-correct="0"]')] : [...e.querySelectorAll('.ex-option[data-correct="1"]')]).forEach(o => o.click())); return at; }, TOP);
  await t.press('.ex-correct-all');
  const marks = await t.see(top => [...document.querySelectorAll(top)].map(e => [e.dataset.primitive, e.classList.contains('correct') ? 'right' : e.classList.contains('incorrect') ? 'wrong' : '', e.dataset.subtype]), TOP);
  const choice = marks.filter(m => m[0] === 'choice').map(m => m[1]);
  t.eq([choice.length > 3, choice], [true, choice.map((_, i) => i === wrong ? 'wrong' : 'right')], 'Check exercises marks the right answers right and the wrong one wrong');
  t.eq(marks.filter(m => m[2] === 'fill-blanks' || m[2] === 'match-translations').map(m => m[1]), ['wrong', 'wrong'], 'and one that nobody answered wrong');
  t.has(await t.text('.ex-score'), new RegExp(`^${marks.filter(m => m[1] === 'right').length} / \\d+ correct$`), 'and says how many were right');
  await t.press('.ex-translit-switch');
  t.eq(await t.see(() => document.body.classList.contains('ex-hide-transliteration')), true, 'the transliterations are hidden at a press');
  await t.press('#sheet .ex-flashcard:has(.ex-card-play) .ex-card-hint');
  t.eq(await t.count('#sheet .ex-flashcard.flipped'), 1, 'a card turns');
  await t.press('#sheet .ex-card-zoom');
  t.eq(await t.shown('.ex-zoom-overlay'), true, 'Enlarge shows a card large');
  await t.key('Escape');
  t.eq(await t.count('.ex-zoom-overlay'), 0, 'and Escape puts it away');
  t.eq(await kept(t), [[], [], '', 0], 'nothing of the answers is kept in the browser');
  await opened(t);
  t.eq([await t.count('#sheet .exercise.correct, #sheet .exercise.incorrect'), await t.see(() => document.body.classList.contains('ex-hide-transliteration'))], [0, false], 'opened again, nothing is answered');
});
page('a word clicked on an exported page', at('a document, the file'), async t => {
  await opened(t);
  await t.see(() => [...document.querySelectorAll('#sheet .fa[data-fa]')].filter(w => !w.closest('.exercise'))[1].id = 'a-word');
  await t.press('#a-word', {settle: false});
  await t.move(100);
  t.eq(await t.texts('.xp-unsaved'), ['Changes made here are not saved'], 'the first word clicked says that nothing is kept');
  t.eq(await t.see(() => { const r = document.querySelector('.xp-unsaved').getBoundingClientRect(), e = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return [r.width > 0, !!e && !!e.closest('.xp-unsaved')]; }), [true, false], 'the line takes no click of what is under it');
  await t.page.emulateMedia({media: 'print'});
  t.eq(await t.shown('.xp-unsaved'), false, 'and is not printed');
  await t.page.emulateMedia({media: 'screen'});
  await t.move(5000);
  t.eq(await t.count('.xp-unsaved'), 0, 'for a few seconds');
  await t.press('#a-word', {settle: false});
  await t.move(100);
  t.eq(await t.count('.xp-unsaved'), 0, 'and only once');
});

/* ---------------- the deck's file */
const turn = t => t.see(() => { const v = s => { const e = document.querySelector(s); return !!e && !e.hidden && e.getClientRects().length > 0; };
  return {done: v('#cram-done'), kind: (document.querySelector('#cram-stage .exercise') || {dataset: {}}).dataset.subtype, progress: document.querySelector('#cram-progress').textContent}; });
page('the page of a deck, crammed to its end', at('a deck, the file'), async t => {
  await opened(t);
  t.eq((await look(t)).slice(0, 2), ['sepia', 'sepia'], 'the deck\'s page opens on sepia');
  t.eq([(await turn(t)).progress, await t.text('.dk-cram-note')], ['1 of 3', 'The exercises come in random order. A wrong answer comes back at the end. Nothing you do here is saved or sent anywhere.'], 'it says how many there are, and how it goes');
  const came = [];
  for (let k = 0; k < 8; k++) {
    const now = await turn(t);
    if (now.done) break;
    came.push(now.kind);
    if (now.kind === 'flashcard') {
      await t.press('#cram-show');
      t.eq([await t.shown('#cram-wrong'), await t.shown('#cram-correct')], [true, true], 'a card turned is for its reader to mark');
      await t.press('#cram-correct');
    } else if (now.kind === 'single-choice') {
      await t.press('#cram-stage .ex-option[data-correct="1"]');
      await t.press('#cram-check');
      t.eq(await t.text('#cram-result'), 'Correct', 'a choice answered right is right');
      await t.press('#cram-next');
    } else if (came.filter(c => c === now.kind).length > 1) await t.press('#cram-skip');
    else {
      await t.press('#cram-check');
      t.eq(await t.count('#cram-solution:not([hidden]) .exercise'), 1, 'a match answered wrong shows how it goes');
      await t.press('#cram-next');
    }
  }
  t.eq([came.length, came.at(-1), new Set(came).size], [4, 'match-translations', 3], 'the wrong one comes back at the end, once');
  t.eq([await t.text('#cram-tally'), await t.count('#cram-wrong-list li'), await t.count('#cram-skipped-list li')], ['3 exercises: 2 right the first time, 1 wrong at least once, 1 skipped.', 1, 1], 'and the end says how it went, and names them');
  await t.press('#cram-wrong-list .dk-cram-item');
  t.eq(await t.count('#cram-wrong-list .dk-cram-solved:not([hidden]) .exercise'), 1, 'one of them opens solved');
  await t.press('#cram-wrong-list [data-x=again]');
  t.eq((await turn(t)).progress, '1 of 1', 'Cram these again asks the wrong ones alone');
  await t.press('#cram-skip');
  await t.press('#cram-again');
  t.eq((await turn(t)).progress, '1 of 1', 'and Shuffle and repeat asks them once more');
  t.eq(await kept(t), [[], [], '', 0], 'nothing is kept in the browser');
});
page('the page of a deck with an exercise of every kind', at('a deck of every kind, the file'), async t => {
  await opened(t);
  const all = await t.see(() => JSON.parse(document.querySelector('#parseh-cards').textContent).length), seen = {}, wrong = new Set(), skipped = new Set(), first = {}, notDrawn = [], bad = [];
  let flashes = 0, solutions = 0, pictures = 0;
  const right = scope => t.see(s => document.querySelectorAll(s + ' .ex-option[data-correct="1"]').forEach(o => o.click()), scope);
  for (let k = 0; k < 3 * all; k++) {
    const st = await t.see(async () => { const q = s => document.querySelector(s), vis = s => !!q(s) && !q(s).hidden, ex = q('#cram-stage .exercise'), txt = s => (((ex && ex.querySelector(s)) || {}).textContent || '').trim();
      return {done: vis('#cram-done'), key: ex ? [ex.dataset.subtype, txt('.ex-prompt'), txt('.ex-card-front')].join('|') : '', kind: ex && ex.dataset.primitive, check: vis('#cram-check'), show: vis('#cram-show'),
        drawn: await Promise.all([...document.querySelectorAll('#cram-stage img')].map(i => i.decode().then(() => i.src.startsWith('data:') && i.naturalWidth > 0, () => false)))}; });
    if (st.done) break;
    pictures += st.drawn.length;
    if (st.drawn.includes(false)) notDrawn.push(st.key);
    const n = seen[st.key] = (seen[st.key] || 0) + 1;
    if (n > 1 && st.kind !== 'flashcard' && st.kind !== 'translate') { skipped.add(st.key); await t.press('#cram-skip'); continue; }
    if (st.kind === 'chain') {
      const steps = await t.count('#cram-stage .ex-step');
      for (let i = 1; i <= steps; i++) {
        await right(`#cram-stage .ex-step[data-step="${i}"] > .exercise[data-primitive=choice]`);
        const b = await t.see(() => { const b = document.querySelector('#cram-check:not([hidden])') || document.querySelector('#cram-show:not([hidden])'); return b && [b.id, b.textContent]; });
        if (!b || !['Check step', 'Show answer'].includes(b[1])) bad.push([st.key, i, b]);
        await t.press('#' + b[0]);
        if (i < steps) await t.press('#cram-step');
      }
      const m = /^(\d+) of (\d+) steps right$/.exec(await t.text('#cram-result'));
      if (!m || +m[2] !== steps) bad.push([st.key, await t.text('#cram-result')]);
      first[st.key] = !!m && m[1] === m[2];
      if (!first[st.key]) wrong.add(st.key);
      await t.press('#cram-next');
    } else if (st.check) {
      if (st.kind === 'choice') await right('#cram-stage');
      await t.press('#cram-check');
      const said = await t.text('#cram-result');
      if (st.kind === 'choice' && said !== 'Correct') bad.push([st.key, said]);
      first[st.key] = said === 'Correct';
      if (said !== 'Correct') { wrong.add(st.key); solutions += await t.count('#cram-solution:not([hidden]) .exercise') > 0 ? 1 : 0; }
      await t.press('#cram-next');
    } else if (st.show) {
      await t.press('#cram-show');
      const no = n === 1 && flashes++ === 0;
      await t.press(no ? '#cram-wrong' : '#cram-correct');
      if (n === 1) first[st.key] = !no;
      if (no) wrong.add(st.key);
    } else { bad.push([st.key, 'no way on']); break; }
  }
  t.eq([Object.keys(seen).length, bad], [all, []], 'every exercise comes, is answered in its own way, and an answer that is right is said to be');
  t.eq([pictures > 0, notDrawn], [true, []], 'their pictures are drawn, from the file itself');
  t.eq([...wrong].filter(k => seen[k] !== 2), [], 'every wrong one comes back, once');
  t.eq([solutions > 0, [...wrong].some(k => k.startsWith('follow-up|'))], [true, true], 'a wrong one shows how it goes, and a follow-up is done step by step and comes back whole');
  const parts = [[Object.values(first).filter(Boolean).length, 'right the first time'], [wrong.size, 'wrong at least once'], [skipped.size, 'skipped']].filter(([n]) => n).map(([n, w]) => n + ' ' + w);
  t.eq([await t.text('#cram-tally'), await t.count('#cram-wrong-list li'), await t.count('#cram-skipped-list li')], [`${all} exercises: ${parts.join(', ')}.`, wrong.size, skipped.size], 'the end counts them all, and names the wrong and the skipped');
  const chain = await t.see(() => { const b = [...document.querySelectorAll('#cram-wrong-list li')].find(l => { l.querySelector('.dk-cram-item').click(); return l.querySelector('.ex-step'); });
    const all = [...b.querySelectorAll('.dk-cram-solved .exercise')]; return [all.filter(e => !e.parentElement.closest('.exercise')).length, all.length - 1 === b.querySelectorAll('.ex-step').length]; });
  t.eq(chain, [1, true], 'a follow-up opens solved with every step in it');
  t.eq(await kept(t), [[], [], '', 0], 'nothing is kept in the browser');
  askedNobody(t);
});

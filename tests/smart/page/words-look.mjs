// SPDX-License-Identifier: GPL-3.0-or-later
/* HOW THE WORDS PAGES LOOK, in the browser and in the app: nothing wider than the screen, one filled button, sheets of one shape,
   a way back, the words of what a deletion does.  What the buttons do: words.mjs, words-list.mjs, words-study.mjs. */
import { page } from '../stage.mjs';
import { theme } from '../../lib/words_read.mjs';
import { reach } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-look/' + scene, form, open: true});
const PAIR = '/words/it-en/', LIST = PAIR + 'list', WORD = t => PAIR + 'word/' + t.notes.word;
const flat = async (t, s) => (await t.text(s)).replace(/\s+/g, ' ').trim();
const SHEET = '.wd-sheet';
const fold = (t, s) => t.see(s => { const d = document.querySelector(s); d.open = true; }, s).then(() => t.settle());

/* ---------------- every page and every sheet inside the screen (a page with nothing on it is inside any screen: HOLDS is what
   each has to show) */
const HOLDS = {'the door': '[data-words-page=door] .wd-card, [data-words-page=door] main a', 'the pair': '[data-wd-levels-card]', 'Your words': '[data-wl-row]',
  'a word': '[data-wl-sets] .wd-btn', 'the study page': '#study-stage .exercise'};
const PAGES = [
  ['the door', () => '/words/?all', []],
  ['the pair', () => PAIR, [['the reset', '[data-wd-reset]', 'details.wd-settings'], ['a new set', '[data-wl-set-new]'], ['More… of a set', '[data-wl-set-more]'], ['Add a word', '[data-wd-add-here]']]],
  ['Your words', () => LIST, [['the filters', '[data-wl-filter-open]'], ['Forget all words…', '[data-wl-forget-all]']]],
  ['a word', WORD, [['Forget this word', '[data-wl-forget]:not([data-unit])'], ['Add to a set…', '[data-wl-set-open]']]],
  ['the study page', () => PAIR + 'study', [['Add a word', '[data-wd-add]']]]];
// (a phone's sheet has the whole width; a computer's floats in the middle, however narrow its window)
const inside = async (t, at_, floats = false) => {
  for (const [name, path, sheets] of PAGES) {
    await t.open(path(t));
    t.eq([await t.shown(HOLDS[name]), await t.sideways()], [true, 0], `${at_}: ${name} is there, and no wider than the screen`);
    for (const [what, button, under] of sheets) {
      if (under) await fold(t, under);
      if (!await t.shown(button)) { t.eq(what, 'the filters', `${at_}: only the filters can stand in the page itself`); continue; }
      await t.press(await reach(t, button));
      const b = await t.box(SHEET), one = b.W <= 600 && !floats;
      t.eq([b.left >= -.5, b.right <= b.W + .5, await t.sideways(), one ? b.w >= b.W - 2 : b.w <= 580 && Math.abs(b.left - (b.W - b.right)) <= 2], [true, true, 0, true], `${at_}: ${name}, ${what}: the sheet ${one ? 'has the whole width' : 'is a column in the middle'}`);
      await t.key('Escape');
    }
  }
};
// a phone's browser, and a computer's window made as narrow: the buttons of a finger and those of a mouse are not of one size
for (const [form, whose] of [['mobile', ''], ['desk', ', a computer\'s window']]) for (const w of [320, 360, 390, 412])
  page(`look: every page and sheet at ${w} px${whose}`, at('door', form), async t => {
    await t.resize(w, 844);
    await inside(t, w + ' px' + whose, form === 'desk');
    const bar = () => t.see(() => { const b = [...document.querySelectorAll('header.topbar,header.m-topbar,.parseh-bar')].find(e => e.getClientRects().length), k = [...b.querySelectorAll('a,button,.brand,.m-where,.where')].filter(e => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden').map(e => e.getBoundingClientRect()), m = k.map(r => r.top + r.height / 2);
      return {h: b.getBoundingClientRect().height, spread: Math.max(...m) - Math.min(...m), right: Math.max(...k.map(r => r.right))}; });
    const study = await bar();
    await t.open(PAIR);
    const pair = await bar();
    t.ok(study.spread <= 6 && study.h <= pair.h + 4 && study.right <= w, w + ' px: the bar of the study page is one line, as high as the others\'', [study, pair]);
  });
const APP = ['phone', 'phone-sideways', 'tablet', 'tablet-sideways', 'split'];
for (const form of APP)
  page('look: every page and sheet in the app, ' + form, at('app/door', form), t => inside(t, form));

/* ---------------- a sheet that asks where: on every device, or on this one */
for (const [form, w] of [['desk', 0], ['mobile', 0], ['desk', 390]])
  page('look: a sheet with two choices, ' + form + (w ? `, ${w} px` : ''), at('pair', form), async t => {
    if (w) await t.resize(w, 844);
    await t.later('1 other devices');
    await t.open(WORD(t));
    await t.press('[data-wl-forget]');
    const c = await t.see(() => { const R = e => e.getBoundingClientRect(), s = document.querySelector('.wd-sheet'), ch = [...s.querySelectorAll('[data-wl-where]')], acts = s.querySelector('.wd-sheet-acts'), no = [...acts.querySelectorAll('button')].find(b => b.textContent.trim() === 'Cancel'), one = document.createElement('button');
      one.className = 'wd-btn'; one.textContent = 'Cancel'; acts.appendChild(one); const normal = R(one).height; one.remove();
      const same = f => Math.max(...ch.map(f)) - Math.min(...ch.map(f)) <= 1;
      return {n: ch.length, column: same(b => R(b).width) && same(b => R(b).left) && R(ch[1]).top >= R(ch[0]).bottom,
        notes: ch.map(b => { const n = document.getElementById(b.getAttribute('aria-describedby')), a = R(b), x = R(n); return x.left >= a.left - .5 && x.right <= a.right + .5 && x.top >= a.top - .5 && x.bottom <= a.bottom + .5; }),
        cancel: R(no).height <= normal + 1 && R(no).top >= R(ch[1]).bottom - .5 && Math.abs(R(no).right - (R(acts).right - parseFloat(getComputedStyle(acts).paddingRight))) < 2}; });
    t.eq(c, {n: 2, column: true, notes: [true, true], cancel: true}, form + ': two choices of one width one under the other, each with its note inside; Cancel apart, at the end');
  });
page('look: what the sheets say with other devices', at('pair'), async t => {
  for (const n of [1, 2, 3]) {
    await t.later(n + ' other devices');
    const who = n === 1 ? 'Pixel 8 keeps' : 'The other devices keep', of = `with ${n} other device${n > 1 ? 's' : ''}: `;
    await t.open(WORD(t));
    await t.press('[data-wl-forget]');
    t.has(await flat(t, SHEET), who + ' it; it comes back here when you study it there.', of + 'a word forgotten on this one only');
    await t.open(PAIR);
    await fold(t, 'details.wd-settings');
    await t.press('[data-wd-reset]');
    t.has(await flat(t, SHEET), `${who} ${n === 1 ? 'its' : 'their'} progress`, of + 'the pair reset on this one only');
    await t.key('Escape');
    await t.press(`[data-wl-set="${t.notes.sets[0]}"] [data-wl-set-more]`);
    await t.press('.wd-sheet [data-wl-set-delete]');
    t.has(await flat(t, SHEET), who + ' the set', of + 'a set deleted on this one only');
  }
  await t.later('0 other devices');
  for (const [k, words] of [[t.notes.one, 'its answer and its schedule go.'], [t.notes.five, 'its 5 answers and its schedule go.']]) {
    await t.open(PAIR + 'word/' + k);
    await t.press('[data-wl-forget]');
    t.has(await flat(t, SHEET), words, `one answer is said as one, five as five: “${words}”`);
  }
  await t.open(WORD(t));
  await t.press('[data-wl-set-open]');
  t.has(await flat(t, SHEET), /is in “[^”]+” and “[^”]+”\./, 'the sets of a word are named in quotes');
  await t.open(LIST);
  await t.fill('[data-wl-q]', t.notes.word);
  t.has(await t.text('[data-wl-row] .wl-far'), / · sets: (In the kitchen, Colours and .+ sea|Colours and .+ sea, In the kitchen)$/, 'and after "sets:" in the list');
});
page('look: a set another device has deleted', at('deleted elsewhere'), async t => {
  const S = `[data-wl-set="${t.notes.gone}"]`;
  t.eq((await t.later('another device deletes it')).ok, true, 'the set goes behind the page\'s back');
  await t.press(S + ' [data-wl-set-more]');
  await t.press('.wd-sheet [data-wl-set-delete]', {settle: false});
  await t.move(800);
  const again = await t.post('/words/api/set-delete', {code: 'it', gloss: 'en', id: t.notes.gone, where: 'everywhere'});
  t.eq([again.ok, again.gone, /already deleted/.test(again.said)], [true, true, true], 'the server answers the same to whoever asks again');
  t.eq([(await t.text('.wd-toast')).includes('already deleted'), await t.see(() => document.querySelector('.wd-toast').classList.contains('wd-bad')), await t.count(S)], [true, false, 0], 'deleted here too, the page says that it was already, as no error, and lets it go');
});

/* ---------------- Your words */
page('look: Your words on a wide screen', at('list'), async t => {
  t.has(await flat(t, '[data-wl-forgotten-line]'), /^1 word forgotten recently · Show it$/, 'a line under the counts says that a word was forgotten');
  await t.press('[data-wl-forgotten-line] button');
  const b = await t.box('[data-wl-forgotten]');
  t.eq([await t.see(() => document.querySelector('select[data-wl-stage]').value), (await t.text('[data-wl-forgotten]')).includes('parola030'), b.top >= 0 && b.top < b.H - 40], ['forgotten', true, true], 'Show it brings it into view, with How far on Forgotten recently');
  await t.choose('select[data-wl-stage]', '');
  t.eq(await t.count('[data-wl-row]'), 50, 'every stage again: the rows are back');
  await t.see(() => scrollTo(0, 0));
  const apart = await t.see(() => [...document.querySelectorAll('[data-wl-table] tbody tr')].slice(0, 12).map(tr => { const foot = e => { const r = document.createRange(); r.selectNodeContents(e); return r.getClientRects()[0].bottom; }; return Math.abs(foot(tr.querySelector('.wl-word a, .wl-word')) - foot(tr.querySelector('td:last-child .wd-btn'))); }));
  t.all(apart, x => x <= 3, 'a row\'s word and its buttons stand on one line');
  await t.see(() => scrollTo(0, 1600));
  await t.settle();
  const [bar, th] = [await t.box('.wl-bar'), await t.box('[data-wl-table] thead th')];
  t.ok(th.top >= 0 && th.top >= bar.bottom - 1 && th.top <= bar.bottom + 12, 'scrolled, the headings stay under the bar', [bar, th]);
});
for (const [form, scene] of [['desk', 'list'], ['mobile', 'list'], ['phone', 'app/list'], ['tablet', 'app/list']])
  page('look: a word that is due, ' + form, at(scene, form), async t => {
    const r = await t.see(() => { const p = document.createElement('span'); p.style.color = 'var(--link)'; document.body.appendChild(p); const c = getComputedStyle(p).color; p.remove();
      return [...document.querySelectorAll('[data-wl-row]')].filter(r => /today|overdue/.test(r.textContent)).slice(0, 5).map(r => [...r.querySelectorAll('*')].filter(e => !e.children.length && e.textContent.trim() && !e.closest('button,.wl-word,.wl-w') && getComputedStyle(e).color === c).map(e => e.classList.contains('wl-due')).join()); });
    t.eq([r.length > 0, [...new Set(r)]], [true, ['true']], form + ': in the row of a word that is due only its time is in colour');
    if (!scene.startsWith('app/')) return;
    t.has(await flat(t, '[data-wl-forgotten-line]'), /^1 word forgotten recently · Show it$/, form + ': a line says that a word was forgotten');
    await t.press('[data-wl-forgotten-line] button');
    const b = await t.box('[data-wl-forgotten]');
    t.ok(b.top >= 0 && b.top < b.H - 40, form + ': Show it brings it into view', b);
  });

/* ---------------- the pair's page */
for (const [form, scene] of [['desk', 'pair'], ['mobile', 'pair'], ...APP.map(f => [f, 'app/pair'])])
  page('look: the pair\'s page, ' + form, at(scene, form), async t => {
    const p = (await t.get('/words/api/state?code=it&gloss=en')).pack, behind = p.state === 'behind' && p.action === 'build' && !/^the sentences\b/i.test(p.why || ''), app = scene.startsWith('app/');
    const d = await t.see(() => { const top = s => document.querySelector(s).getBoundingClientRect().top, fill = getComputedStyle(document.querySelector('[data-study]')).backgroundColor, shown = e => e.getClientRects().length > 0;
      return {order: top('.wd-studycard') < top('[data-wl-mine]') && top('[data-wl-mine]') < top('[data-wd-levels-card]'),
        filled: [...document.querySelectorAll('main a, main button')].filter(e => shown(e) && getComputedStyle(e).backgroundColor === fill).map(e => e.textContent.trim()),
        rows: [...document.querySelectorAll('.wl-setrow')].map(li => { const b = [...li.querySelectorAll('.wd-btn')].filter(shown), r = b.map(e => e.getBoundingClientRect()), one = f => new Set(r.map(x => Math.round(f(x)))).size;
          return [!!li.querySelector('a.wl-set-name[href*="list?topic="]'), b.map(e => e.textContent.trim()).join('+'), one(x => x.top), one(x => x.height), Math.round(r[0].height), Math.round(li.getBoundingClientRect().right - r.at(-1).right)].join(); })}; });
    t.eq([d.order, d.filled], [true, behind && !app ? ['Study', 'Build it again'] : ['Study']], form + ': Study first, then your words and sets, then the levels; one filled button');
    t.eq([d.rows.length, new Set(d.rows).size, /^true,Study\+Cram…\+More…,1,1,/.test(d.rows[0])], [2, 1, true], form + ': both sets have one shape, the long name too: a link, then Study, Cram… and More… in a line');
    t.all(await t.see(() => [...document.querySelectorAll('details.wd-fold')].map(d => { const was = d.open; d.open = true; const s = d.querySelector(':scope > summary'), n = s.nextElementSibling, o = n && n.getClientRects().length ? s.getBoundingClientRect().bottom - n.getBoundingClientRect().top : 0; d.open = was; return o; })), x => x <= .5, form + ': a fold opened covers nothing of its first line');
    if (app) { await theme(t, 'dark'); t.eq(await t.see(() => { const fill = getComputedStyle(document.querySelector('[data-study]')).backgroundColor; return [...document.querySelectorAll('main a, main button')].filter(e => e.getClientRects().length && getComputedStyle(e).backgroundColor === fill).map(e => e.textContent.trim()); }), ['Study'], form + ': in the dark too, one filled button'); return; }
    t.eq(await t.see(() => ['[data-wd-sources]', '[data-wd-machine-card]'].map(s => document.querySelector(s).open)), [false, false], form + ': the cards that explain are folded');
    t.has(await flat(t, '[data-wd-needs] summary'), /^What this deck needs · \d not here and \d to get again$/, form + ': and what the deck needs says how much is not here');
    t.eq(await t.see(() => { const b = document.querySelector('[data-wd-pack-delete]'), g = [...b.parentElement.children].filter(e => e.getClientRects().length), y = b.getBoundingClientRect().top; return [b.classList.contains('wl-danger'), b.parentElement.lastElementChild === b, g.every(e => Math.abs(e.getBoundingClientRect().top - y) < 3)]; }), [true, true, true], form + ': Delete the practice pack… is the last of its line, in the colour of what deletes');
    t.eq(await t.see(() => { const h = document.querySelector('main h1'); return [h.textContent.replace(/\s+/g, ' ').trim().toLowerCase(), getComputedStyle(h).textTransform]; }), ['words · italiano (italian)', 'uppercase'], form + ': the title has the language in its own name and in English');
    t.eq(await t.see(() => { return [!!document.querySelector('[data-wd-needs]').querySelector('[data-get-again],[data-get-again-failed]'), !!document.querySelector('[data-status] [data-wd-build]')]; }), [true, behind], form + ': the pack\'s card offers one thing, or says why two');
  });

/* ---------------- a word's page */
for (const form of ['desk', 'mobile'])
  page('look: a word\'s page, ' + form, at('pair', form), async t => {
    await t.open(WORD(t));
    const e = await t.see(() => { const R = x => x.getBoundingClientRect(), main = document.querySelector('main'), f = document.querySelector('[data-wl-forget]:not([data-unit])'), topics = [...main.querySelectorAll('h2')].find(h => /Topics/.test(h.textContent)), line = document.querySelector('[data-wd-form1-line]'), say = document.createRange(), rows = [...document.querySelectorAll('[data-wl-in-set]')], h = document.querySelector('main h1');
      say.selectNodeContents(line.querySelector('[data-wd-form1-say]'));
      return {forget: R(f).top > R(topics).top && f.classList.contains('wl-danger'), typing: R(document.querySelector('[data-wd-form1]')).top >= [...say.getClientRects()].at(-1).bottom - 1,
        sets: [rows.length, R(rows[1]).top > R(rows[0]).top, R(document.querySelector('[data-wl-set-open]')).top >= R(rows[1]).bottom - 1, ...rows.map(r => r.querySelector('[data-wl-set-remove]').textContent)],
        iso: main.textContent.match(/\b\d{4}-\d{2}-\d{2}\b/), word: getComputedStyle(h.querySelector('[lang]:not(a)') || h.lastElementChild).textTransform, lines: R(h).height / (parseFloat(getComputedStyle(h).lineHeight) || parseFloat(getComputedStyle(h).fontSize) * 1.25)}; });
    t.eq([e.forget, e.typing, e.iso, e.word], [true, true, null, 'none'], form + ': Forget this word is at the foot; the choice of typing has its own line; no date is written 2026-01-15; the word keeps its capitals');
    t.eq(e.sets, [2, true, true, 'Remove', 'Remove'], form + ': one set a line, each with Remove, then Add to a set…');
    if (form === 'mobile') t.ok(e.lines <= 2.1, 'mobile: the heading takes two lines at most', e.lines);
    const back = () => t.see(() => { const b = [...document.querySelectorAll('.wd-back')].find(x => x.getClientRects().length); return b && [b.textContent.trim(), b.getAttribute('href')]; });
    t.eq(await back(), ['← Italian', PAIR], form + ': opened by itself, its way back is the pair\'s page');
    await t.open(LIST);
    t.eq(await back(), ['← Italian', PAIR], form + ': Your words goes back there too');
    await t.press('[data-wl-row] a[href*="/word/"], a[data-wl-row], [data-wl-row] .wl-row');
    t.eq(await back(), ['← Your words', LIST], form + ': and a word opened from Your words goes back to Your words');
  });

/* ---------------- the app's own bar */
for (const form of APP)
  page('look: the app\'s bar, ' + form, at('app/door', form), async t => {
    const bar = () => t.see(() => { const b = document.querySelector('.dk-bar'), on = e => !!e && e.getClientRects().length > 0 && !e.hidden, h = document.querySelector('main h1.idx'), k = b.querySelector('[data-dk-bar-item=back]');
      return {title: b.querySelector('.dk-bar-title').textContent, back: on(k) && k.getAttribute('href'), home: on(b.querySelector('[data-dk-bar-item=home]')), acts: [...b.querySelectorAll('.dk-bar-acts > *')].filter(on).length <= 2, heading: on(h) ? parseFloat(getComputedStyle(h).fontSize) <= 15 ? 'small' : 'large' : 'none', line: on(document.querySelector('.wd-back-line'))}; });
    const wide = form.startsWith('tablet') || form === 'phone-sideways', reads = async s => t.ok(!wide || (await t.box(s)).w <= 760, `${form}: ${s} is no wider than one reads`, await t.box(s));
    let b = await bar();
    t.eq([b.title, b.back, b.home, b.acts], ['Words', '/', false, true], form + ': the door: its name, and one way back');
    await t.open(PAIR); b = await bar();
    t.eq([b.title, b.back, b.home, b.acts, b.heading], ['Words · Italian', '/words/?all', true, true, 'small'], form + ': the pair\'s page: its name on the bar, ← and ⌂, its heading one small line');
    await reads('#wd-root');
    await t.open(LIST); b = await bar();
    t.eq([b.title, !!b.back, b.home, b.acts, b.heading, b.line], ['Your words', true, true, true, 'none', false], form + ': Your words: the page does not say its name again');
    await reads('#wl-root');
    await t.open(WORD(t)); b = await bar();
    t.eq([b.title, !!b.back, b.home, b.acts, b.heading, b.line], [t.notes.word, true, true, true, 'none', false], form + ': a word\'s page: the word on the bar');
    await t.open(PAIR + 'study'); b = await bar();
    t.eq([b.title, !!b.back, b.home, b.acts], ['Study', true, true, true], form + ': the study page');
  });

/* ---------------- the study page after a wrong choice */
for (const [form, scene] of [['desk', 'study'], ['mobile', 'study'], ...APP.map(f => [f, 'app/study'])])
  page('look: a wrong choice, ' + form, at(scene, form), async t => {
    const B = '#study-stage .ex-blank[data-answer]', ans = await t.attr(B, 'data-answer'), right = (await t.text(`#study-stage .ex-item[data-item="${ans}"]`)).trim(), app = scene.startsWith('app/');
    t.eq((await t.texts('#study-stage .footnotes, #study-stage .fncloud')).join(' ').match(/\b\d{4}-\d{2}-\d{2}\b/), null, form + ': the note writes no date as 2026-01-15');
    await t.press(B);
    await t.press(`.ex-cloud [data-pick]:not([data-pick="${ans}"])`);
    await t.press('#btn-check');
    const g = await t.see(ans => { const b = document.querySelector('#study-stage .ex-blank[data-answer]'), items = [...document.querySelectorAll('#study-stage .ex-bank .ex-item')], lines = e => { const r = document.createRange(); r.selectNodeContents(e); const m = [...r.getClientRects()].filter(x => x.width > 1).map(x => (x.top + x.bottom) / 2).sort((a, b) => a - b); return m.filter((x, i) => !i || x - m[i - 1] > 8).length; };
      const roof = Math.max(0, ...[...document.querySelectorAll('.dk-bar,.m-topbar,.topbar')].filter(e => /sticky|fixed/.test(getComputedStyle(e).position)).map(e => e.getBoundingClientRect()).filter(r => r.height && r.top <= 1).map(r => r.bottom)), seen = e => { const r = e.getBoundingClientRect(); return r.top >= roof - 1 && r.bottom <= innerHeight; }, res = document.querySelector('#study-result'), type = e => e && getComputedStyle(e).fontFamily, none = document.querySelector('[data-wd-live-none]');
      return {blank: b.textContent.trim(), good: b.classList.contains('wd-blank-right') && !b.classList.contains('answer-wrong'), bank: [items.filter(i => i.classList.contains('wd-item-wrong')).length, items.filter(i => i.classList.contains('wd-item-right') && i.dataset.item === ans).length], one: lines(res) === 1,
        view: [seen(document.querySelector('#study-stage .wd-sentence')), seen(res)], labels: [...document.querySelectorAll('.dk-study-actions .btn, .dk-study-actions button')].filter(e => e.getClientRects().length && lines(e) > 1).map(e => e.textContent.trim()),
        type: new Set([type(document.querySelector('[data-wd-copy]')), type(document.querySelector('#btn-next')), type(document.querySelector('#btn-override'))]).size, none: none ? getComputedStyle(none).textAlign : ''}; }, ans);
    t.eq([g.blank, g.good, g.bank], [right, true, [1, 1]], form + ': the hole holds the right word, marked right; below, the chosen one is marked wrong and the right one right');
    if (!app) t.eq([g.one, g.type, g.none === 'justify'], [true, 1, false], form + ': the verdict is one line; the controls have one type; "No translator" is not spread out');
    // upright, a long exercise leaves no room for both: then the verdict is what has to be seen
    if (app) t.eq([g.view[0] || form === 'phone', g.view[1], g.labels], [true, true, []], form + ': the sentence and the verdict are both in view (upright on a phone, the verdict), and every control\'s words are on one line');
  });

/* ---------------- held sideways, the answer's buttons stand in a column at the right */
for (const [form, inset] of [['phone-sideways', {top: 0, right: 0, bottom: 21, left: 47}], ['tablet-1133', {top: 24, right: 0, bottom: 20, left: 0}]])
  page('look: the answer\'s buttons beside the exercise, ' + form, at('app/study', form), async t => {
    await t.see(i => ParsehPage.setInsets(i), inset);
    await t.settle();
    const m = await t.see(() => {
      const box = s => { const e = document.querySelector(s), r = e && e.getBoundingClientRect(); return r && r.width ? [r.left, r.top, r.right, r.bottom] : null; }, bar = box('.dk-answerbar');
      const clear = a => !a || a[2] <= bar[0] + 0.5 || a[0] >= bar[2] - 0.5 || a[3] <= bar[1] + 0.5 || a[1] >= bar[3] - 0.5;
      const out = [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.height && getComputedStyle(e).visibility !== 'hidden' && (r.right > innerWidth + 0.5 || r.left < -0.5); }).map(e => e.tagName + '#' + e.id);
      return {fixed: getComputedStyle(document.querySelector('.dk-answerbar')).position, right: bar[0] > innerWidth / 2, over: ['#study-stage', '.dk-title', '#study-counts'].filter(s => !clear(box(s))), out};
    });
    t.eq([m.fixed, m.right], ['fixed', true], form + ': they are a column at the right');
    t.eq([m.over, m.out], [[], []], form + ': which covers neither the exercise, the title nor the counts, and nothing goes past the side');
  });

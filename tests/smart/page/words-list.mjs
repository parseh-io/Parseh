// SPDX-License-Identifier: GPL-3.0-or-later
/* YOUR WORDS (lib/wordlist.js): the list on a wide and on a narrow screen, its search, order and filters; a word forgotten and
   brought back, the whole pair reset; your sets.  What each list holds and what a deletion does: tests/test_words_list.py,
   test_words_sets.py. */
import { page } from '../stage.mjs';
import { answer, current, learnt, reach } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-list/' + scene, form, open: true});
const SAID = '[data-wl-said]', SEARCH = '[data-wl-q]', ROW = '[data-wl-row]', FILTERS = '[data-wl-filter-open]', FSHEET = '[data-wl-filter-sheet]';
const said = t => t.text(SAID);
const rows = t => t.see(s => [...document.querySelectorAll(s)].map(r => r.getAttribute('data-wl-row')), ROW);
const far = t => t.see(() => [...document.querySelectorAll('[data-wl-table] tbody tr')].map(r => r.children[2].textContent));
const list = (t, q = '', p = 'it') => t.get(`/words/api/list?code=${p}&gloss=en&limit=200${q}`);
const word = async (t, k) => (await t.get('/words/api/word?code=it&gloss=en&key=' + encodeURIComponent(k))).units[0];
const total = m => m.learning + m.young + m.mature + m.added + m.known;
const path = t => t.see(() => location.pathname);
const isTable = async t => (await t.attr('#wl-root', 'data-wl-layout')) === 'table';

page('list: the table of a computer', at('list'), async t => {
  const m = t.notes.made, all = total(m);
  t.eq(await isTable(t), true, 'a wide screen has a table');
  t.has(await said(t), new RegExp(`^${all} words(, [\\d,]+ meanings)?: ${m.learning + m.young + m.mature} studied, ${m.added} added and waiting, ${m.known} known from the placement test`), 'the line counts them, each kind apart');
  t.eq((await rows(t)).length, 50, 'fifty rows at first');
  t.has(await t.text('[data-wl-more]'), `Show more (${all - 50} left)`, 'and how many are left');
  t.eq(await t.texts('[data-wl-table] th'), ['Word', 'Meaning', 'How far', 'Comes back', 'Last answer', 'Actions'], 'the columns');
  t.eq((await far(t)).slice(0, 3), ['added, waiting', 'added, waiting', 'added, waiting'], 'what comes back first stands first: the words added and waiting');
  for (const w of [1280, 700]) {
    await t.resize(w, 800);
    const g = await t.see(() => { const end = document.querySelector('[data-wl-table]').getBoundingClientRect().right, trs = [...document.querySelectorAll('[data-wl-table] tbody tr')].slice(0, 10);
      return {table: document.querySelector('#wl-root').dataset.wlLayout, n: trs.length, past: trs.filter(r => r.lastElementChild.lastElementChild.getBoundingClientRect().right > end + .5).length,
        over: [...document.querySelectorAll('[data-wl-table] th'), ...trs.flatMap(r => [...r.children])].filter(c => c.scrollWidth > c.clientWidth + 1).map(c => c.textContent.trim().slice(0, 20))}; });
    t.eq([g, await t.sideways()], [{table: 'table', n: 10, past: 0, over: []}, 0], w + ' px: a row\'s buttons end inside the table, and no cell runs into the next');
  }
  await t.resize(1280, 800);
  await t.press('h1');
  await t.key('/');
  t.eq(await t.see(() => document.activeElement.hasAttribute('data-wl-q')), true, '/ puts the keyboard in the search');
  await t.type(null, 'PARÒLA01');
  const found = await rows(t);
  t.eq([found.length, found.filter(k => !k.startsWith('parola01'))], [10, []], 'an accent or a capital makes no difference: PARÒLA01 finds parola010 to parola019');
  t.has(await said(t), /^10 words?(, \d+ meanings?)? found, of \d+/, 'the line says how many were found, and of how many');
  await t.fill(SEARCH, 'meaning 123');
  t.eq(await rows(t), ['parola123'], 'a meaning finds its word');
  await t.key('Escape');
  t.eq((await rows(t)).length, 50, 'Escape empties the search');
});

page('list: its order and its filters', at('list'), async t => {
  const m = t.notes.made;
  await t.press('[data-wl-sort=alpha]');
  const w = await t.texts('[data-wl-table] tbody .wl-word a');
  t.eq([w.length, w], [50, [...w].sort((a, b) => a.localeCompare(b))], 'Word puts them in the order of the alphabet');
  t.eq([await t.see(() => document.querySelector('[data-wl-sort=alpha]').closest('th').getAttribute('aria-sort')), await t.see(() => document.querySelector('select[data-wl-order]').value)], ['ascending', 'alpha'], 'the heading says so, and the select too');
  await t.press('[data-wl-sort=last]');
  const last = (await list(t, '&order=last')).rows.slice(0, 50).map(r => r.key);
  t.eq(await rows(t), last, 'Last answer puts the newest first');
  await t.choose('select[data-wl-stage]', 'mature');
  const f = await far(t);
  t.all(f, x => x.startsWith('mature'), 'How far, mature: only the mature words');
  t.has(await said(t), new RegExp(`^${m.mature} words found`), 'and how many they are');
  await t.choose('select[data-wl-stage]', '');
  await t.choose('select[data-wl-topic]', 'noun.food');
  const food = new Set((await list(t, '&topic=noun.food')).rows.map(r => r.key));
  const drawn = await rows(t);
  t.all(drawn, k => food.has(k), 'Topic, food: only the words of food');
  t.eq(drawn.length, Math.min(50, (await list(t, '&topic=noun.food&limit=1000')).rows.length), 'and all of them, or the first fifty');
  await t.choose('select[data-wl-topic]', '');
  await t.press('[data-wl-sort=due]');
  await t.see(s => document.querySelector(s).focus(), SEARCH);
  const stops = [];
  for (let i = 0; i < 12 && stops.at(-1) !== 'row'; i++) { await t.key('Tab', {settle: false}); stops.push(await t.see(() => { const a = document.activeElement; return a.tagName === 'SELECT' ? 'filter' : a.hasAttribute('data-wl-forget-all') ? 'forget all' : a.hasAttribute('data-wl-sort') ? 'order' : a.closest('[data-wl-row]') ? 'row' : a.tagName; })); }
  t.eq([stops.slice(0, 5), [...new Set(stops.slice(5))]], [['filter', 'filter', 'filter', 'filter', 'forget all'], ['order', 'row']], 'Tab goes from the search to the filters, Forget all words…, the headings, the first row');
  t.has(await t.attr('[data-wl-table] tbody a', 'aria-label'), ', comes back next session', 'a row says to who cannot see it when the word comes back');
});

page('list: a word forgotten and brought back', at('list'), async t => {
  const all = total(t.notes.made), was = JSON.stringify(await learnt(t, 'it-en', 'parola100'));
  await t.fill(SEARCH, 'parola100');
  await t.press('[data-wl-row-forget=parola100]');
  const s = await t.text('[data-wl-forget-sheet] .wd-sheet-body');
  t.has(s, /becomes new again: its (answer|\d+ answers) and its schedule go\./, 'Forget… says what goes');
  t.has(s, /bring it back on this device for 30 days/, 'and that it can be brought back, and for how long');
  t.eq(await t.texts('[data-wl-forget-sheet] .wd-sheet-acts button'), ['Forget this word', 'Cancel'], 'with no other device there is one way to do it');
  await t.press('[data-wl-where=plain]');
  t.eq([await rows(t), await learnt(t, 'it-en', 'parola100')], [[], undefined], 'forgotten: the row goes, and the answers with it');
  await t.fill(SEARCH, '');
  t.eq(await t.count('[data-wl-forgotten]:not([hidden]) [data-wl-forgot=parola100]'), 1, 'it is under Forgotten recently');
  t.has(await said(t), new RegExp(`^${all - 1} words`), 'and there is one word less');
  // the list grows as one goes down it, till its end
  const BACK = '[data-wl-forgot=parola100] [data-wl-bring-back]';
  await reach(t, BACK);
  await t.press(BACK);
  t.has(await said(t), new RegExp(`^${all} words`), 'brought back: every word again');
  t.eq([JSON.stringify(await learnt(t, 'it-en', 'parola100')), await t.shown('[data-wl-forgotten]')], [was, false], 'with its answers as they were, and Forgotten recently is empty');
  await t.choose('select[data-wl-stage]', 'known');
  const known = await rows(t);
  t.eq(known.length, t.notes.made.known, 'How far, known: the words the placement test counted as known');
  await t.press(`[data-wl-row-study="${known[0]}"]`);
  t.eq((await rows(t)).includes(known[0]), false, 'Study it: the word leaves them');
  await t.choose('select[data-wl-stage]', '');
  await t.fill(SEARCH, known[0]);
  t.eq((await far(t))[0], 'added, waiting', 'and waits for the next session');
});

page('list: a window made wider', at('list'), async t => {
  await t.resize(600, 900);
  t.eq([await isTable(t), await t.shown(FILTERS)], [false, true], '600 px: rows, the filters behind a button');
  await t.resize(1100, 800);
  t.eq(await isTable(t), true, 'made 1100 px wide it turns into the table');
});

page('list: the rows of a phone', at('list', 'mobile'), async t => {
  t.eq([await isTable(t), await t.sideways()], [false, 0], 'a phone has rows, and nothing is wider than the screen');
  const top = (await list(t)).rows[0], [one, two] = await t.see(() => ['.wl-one', '.wl-two'].map(s => document.querySelector('.wl-row ' + s).textContent));
  t.eq([one.includes(top.head), one.includes(top.meanings[0]), two.startsWith('added, waiting')], [true, true, true], 'a row has the word and its meaning, and under them how far it is');
  t.eq(await t.see(ss => ss.map(s => { const h = [...document.querySelectorAll(s)].slice(0, 10).map(e => e.getBoundingClientRect().height); return h.length > 0 && Math.min(...h) >= 48; }), ['ul.wl-rows .wl-row', SEARCH, FILTERS]), [true, true, true], 'the rows, the search and Filters are as high as a finger');
  await t.see(() => scrollTo(0, 2500));
  await t.settle();
  const b = await t.box('.wl-bar');
  t.ok(b.top >= 0 && b.bottom < 200, 'scrolled down, the search stays at the top', b);
  await t.see(() => scrollTo(0, document.scrollingElement.scrollHeight));
  await t.settle();
  t.ok((await rows(t)).length > 50, 'at the foot more rows come by themselves', (await rows(t)).length);
  await t.see(() => scrollTo(0, 0));
  await t.press(FILTERS);
  await t.choose(FSHEET + ' select[data-wl-stage]', 'young');
  t.eq(await t.see(s => { const b = document.querySelector(s), r = document.createRange(); r.selectNodeContents(b); return [b.textContent, new Set([...r.getClientRects()].map(q => Math.round(q.top))).size]; }, FILTERS), ['Filters (1)', 1], 'one filter on: Filters (1), on one line');
  await t.key('Escape');
  t.eq(await t.count(FSHEET), 0, 'Escape closes the sheet');
  t.all(await t.texts('ul.wl-rows .wl-far'), x => x.startsWith('young'), 'and the rows are the young words');
  await t.press(FILTERS);
  await t.choose(FSHEET + ' select[data-wl-stage]', 'learning');
  t.eq(await t.see(s => { const W = document.documentElement.clientWidth, two = [...document.querySelectorAll('ul.wl-rows .wl-two')], sel = [...document.querySelectorAll(s + ' select')];
    return [two.length > 0, two.filter(x => x.lastChild.getBoundingClientRect().right > W).map(x => x.textContent), sel.length > 0, sel.filter(x => x.getBoundingClientRect().right > W).length, document.scrollingElement.scrollWidth <= W]; }, FSHEET), [true, [], true, 0, true], 'the longest second lines and the sheet\'s fields stay inside the screen');
});

page('list: Persian words', at('Persian', 'mobile'), async t => {
  const p = await t.see(() => { const r = document.querySelector('.wl-row'), w = r.querySelector('.wl-w'), W = w.getBoundingClientRect(), m = r.querySelector('.wl-m').getBoundingClientRect(); return [w.lang, w.dir, W.right > r.getBoundingClientRect().right - 8, m.left < W.right]; });
  t.eq(p, ['fa', 'rtl', true, true], 'the word stands at the right of its row and runs right to left, its meaning at its left');
  await t.fill(SEARCH, 'ميكنم');
  t.eq(await rows(t), ['میکنم'], 'typed with Arabic letters (ي, ك) it is found');
});

page('list: a word\'s page', at('word'), async t => {
  await t.press('[data-wl-forget]');
  await t.press('[data-wl-where=plain]');
  await t.move(2000);
  t.has(await t.text('#wd-root, main, body'), 'Not studied yet.', 'Forget this word: the page then says that it is not studied yet');
  await t.open('/words/it-en/word/' + encodeURIComponent((await list(t, '&stage=known')).rows[1].key));
  t.has(await t.text('[data-wl-known]'), 'Counted as known by the placement test', 'a word the placement test counted as known says so');
});

/* ---------------- the whole pair forgotten: one action, from the pair's settings and from the list */
const PLAN = p => `Forget ${p.words} words you have studied; the placement test is offered again, and the ${p.known} words it counted as known are new again.`;
const reset = async (t, n, where) => {
  const p = await t.get('/words/api/reset-plan?code=it&gloss=en'), before = (await list(t)).counts.all;
  t.eq(await t.text('[data-wl-reset-sheet] .wl-numbers'), PLAN(p), n + 'it is said in numbers first');
  await t.press('[data-wl-where=plain]');
  t.eq([await t.text('[data-wl-reset-confirm]'), (await list(t)).counts.all], ['Yes, reset this pair', before], n + 'a second press is asked for, and nothing has changed yet');
  await t.press('[data-wl-reset-confirm]');
  t.has(await t.text(where + '[data-wl-reset-line]'), `Bring back ${p.words + p.added} words`, n + 'done: the words can be brought back');
  const c = (await list(t)).counts;
  t.eq([c.studied, c.known], [0, 0], n + 'no word is studied, and none counts as known');
  return before;
};
page('list: the pair reset from its settings', at('pair'), async t => {
  const all = (await list(t)).counts.all;
  t.eq(await t.text('[data-wl-open]'), `Your words (${all})`, 'the pair\'s page has Your words, with their number');
  await t.press('details.wd-settings > summary');
  await t.press('[data-wd-reset]');
  await reset(t, 'the pair\'s settings: ', '');
  await t.press('[data-wl-reset-line] [data-wl-bring-back]');
  await t.move(2000);
  t.eq([(await list(t)).counts.all, await t.count('[data-wl-reset-line]')], [all, 0], 'brought back: every word again');
  await t.press('[data-wl-open]');
  t.eq(await path(t), '/words/it-en/list', 'Your words opens the list');
});
page('list: every word forgotten from the list', at('list'), async t => {
  const B = '[data-wl-forget-all]';
  t.eq(await t.see(s => { const b = document.querySelector(s), bar = b.closest('.wl-bar'), r = bar.getBoundingClientRect(), in_ = [...bar.querySelectorAll('*')].filter(c => c.getClientRects().length); return [b.textContent, bar.lastElementChild === b, b.classList.contains('wl-danger'), in_.length > 3 && in_.every(c => c.getBoundingClientRect().right <= r.right + .5)]; }, B), ['Forget all words…', true, true, true], 'Forget all words… ends the bar, in the colour of what deletes, and the bar holds it');
  await t.choose('select[data-wl-stage]', 'learning');
  await t.press(B);
  t.has(await t.text('[data-wl-reset-sheet]'), /the pair’s reset, the same as “Reset this pair…” in the pair’s settings/, 'its sheet says that it is the pair\'s reset');
  const all = await reset(t, 'with a filter on: ', '#wl-root ');
  t.eq([await t.see(() => [...new Set([...document.querySelectorAll('[data-wl-row]')].map(r => r.className))]), (await rows(t)).length, await t.see(() => document.querySelector('select[data-wl-stage]').value)], [['wl-added'], (await list(t)).counts.all, ''], 'the filter is taken off, and only the words added by hand are left');
  await t.press('#wl-root [data-wl-reset-line] [data-wl-bring-back]');
  t.eq([(await list(t)).counts.all, await t.count('#wl-root [data-wl-reset-line]')], [all, 0], 'brought back from the list');
  t.has(await said(t), new RegExp(`^${all} words`), 'and the line counts them all');
});
page('list: Forget all words… on a phone', at('list', 'mobile'), async t => {
  t.eq(await t.see(() => { const b = document.querySelector('[data-wl-forget-all]'), r = b.getBoundingClientRect(), all = [...document.querySelectorAll('[data-wl-row]')]; return [b.textContent, r.top >= all.at(-1).getBoundingClientRect().bottom - .5, r.top >= document.querySelector('[data-wl-more]').closest('p').getBoundingClientRect().bottom - .5, !b.closest('.wl-bar'), r.height >= 48]; }), ['Forget all words…', true, true, true, true], 'it stands at the foot, after the rows and Show more, as high as a finger');
});
page('list: a pair with no word', at('no word'), async t => {
  t.has(await said(t), 'No word of this pair met yet', 'the list says that no word has been met');
  t.eq(await t.shown('[data-wl-forget-all]'), false, 'and there is nothing to forget');
});

for (const form of ['desk', 'mobile'])
  page('list: a word studied in two meanings, ' + form, at('two units', form), async t => {
    await t.fill(SEARCH, 'banca');
    t.eq(await rows(t), ['banca|bank', 'banca|bench'], form + ': banca has two rows');
    t.eq([await t.texts(ROW + ' .wl-m'), (await t.texts(ROW + ' .wl-far')).map(x => x.split(/[ ·]/)[0])], [['bank', 'bench'], ['young', 'learning']], form + ': each with its own meaning, and how far it is');
    t.all(await t.see(s => [...document.querySelectorAll(s + ' a')].map(a => a.getAttribute('href')), ROW), h => h.endsWith('/word/banca'), form + ': both open the word\'s page');
    if (form !== 'desk') return;
    t.eq(await t.attr('[data-wl-row="banca|bench"] [data-wl-row-forget-unit]', 'data-wl-row-forget-unit'), 'banca|bench', 'Forget… on a row forgets that meaning');
    await t.press('[data-wl-row="banca|bank"] [data-wl-again]');
    const u = (await t.get('/words/api/word?code=it&gloss=en&key=banca')).units;
    t.eq(u.map(x => [x.unit || x.key, !!x.again]).sort(), [['banca|bank', true], ['banca|bench', false]], 'Study again on a row is for that meaning alone');
  });

for (const w of [1001, 1280, 1440, 1920])
  page(`list: the longest texts, ${w} px`, at('longest'), async t => {
    for (const p of ['it', 'fa']) {
      await t.resize(w, 900);
      await t.open(`/words/${p}-en/list`);
      const m = await t.see(() => { const trs = [...document.querySelectorAll('[data-wl-table] tbody tr')], out = [];
        for (const td of trs.flatMap(r => [...r.cells])) { const b = td.getBoundingClientRect(), r = document.createRange(); r.selectNodeContents(td);
          if ([...r.getClientRects()].some(q => q.width >= .5 && q.height >= .5 && Math.max(b.left - q.left, q.right - b.right, b.top - q.top, q.bottom - b.bottom) > .5)) out.push(td.textContent.slice(0, 60)); }
        const x = trs.map(r => r.textContent).join('\n');
        return [x.split('\n').some(l => /last asked: a card: the word or its meaning · sets: /.test(l) && l.includes('Things to say at the market on a Saturday') && l.includes('Words from the first chapter of the book')), out.slice(0, 4), !!document.querySelector('th.wl-c-sound'), [/today \(overdue\)/, /next session/, /not yet/].map(r => r.test(x))]; });
      t.eq(m.slice(0, 3), [true, [], p === 'fa'], `${p}, ${w} px: the longest texts are there, and each is inside its own cell${p === 'fa' ? ', the Sound column too' : ''}`);
      if (p === 'it') t.eq(m[3], [true, true, true], `${w} px: and so are the longest of the short columns, "today (overdue)", "next session" and "not yet"`);
    }
  });

/* ---------------- above the app's gesture bar: every sheet of the door */
const INSET = 24, SHEET = '.wd-sheet-back:last-of-type .wd-sheet';
for (const form of ['phone', 'phone-sideways', 'tablet', 'tablet-sideways']) {
  const clear = async (t, what) => {
    const m = await t.see(([s, inset]) => { const sh = document.querySelector(s), body = sh.querySelector('.wd-sheet-body'), acts = sh.querySelector('.wd-sheet-acts'), foot = innerHeight - inset + .5; body.scrollTop = body.scrollHeight;
      const b = body.getBoundingClientRect(), all = [...sh.querySelectorAll('button,input,select,textarea')].filter(x => x.getClientRects().length).filter(x => { const q = x.getBoundingClientRect(); return !body.contains(x) || q.bottom > b.top && q.top < b.bottom; });
      return {top: sh.getBoundingClientRect().top >= 0, some: all.length > 0, under: all.filter(x => x.getBoundingClientRect().bottom > foot).map(x => x.textContent.trim().slice(0, 24) || x.tagName).concat(b.bottom > foot ? ['the sheet\'s body'] : [], acts && getComputedStyle(acts).display !== 'none' && acts.getBoundingClientRect().bottom > foot ? ['the row of buttons'] : [])}; }, [SHEET, INSET]);
    t.eq(m, {top: true, some: true, under: []}, `${form}: ${what}: every button and field is above the gesture bar`);
    await t.key('Escape');
  };
  const inset = t => t.see(px => document.documentElement.style.setProperty('--app-inset-bottom', px + 'px'), INSET);
  page('list: the sheets above the gesture bar, ' + form, at('app/list', form), async t => {
    await inset(t);
    if (await t.shown(FILTERS)) {
      await t.press(FILTERS);
      await clear(t, 'the filters');
      await t.press(FILTERS);
      const g = await t.see(s => { const sh = document.querySelector(s), b = sh.querySelector('.wd-sheet-body'), p = document.createElement('p'); p.style.height = '2000px'; b.appendChild(p); b.scrollTop = 400; const r = sh.getBoundingClientRect(); return [r.top >= 0, r.height <= innerHeight, b.scrollTop > 0, b.clientHeight >= 100]; }, SHEET);
      t.eq(g, [true, true, true, true], form + ': a sheet longer than the screen fits in it, and scrolls');
      await clear(t, 'the filters, longer than the screen');
    } else t.eq(await isTable(t), true, form + ': the filters stand in the table\'s bar, with no sheet');
    await t.open('/words/it-en/word/parola300'); await inset(t);
    await t.press('[data-wl-forget]');
    await clear(t, 'Forget this word');
    await t.press('[data-wl-set-open]');
    await clear(t, 'Add to a set…');
    await t.open('/words/it-en/'); await inset(t);
    await t.press('details.wd-settings > summary');
    await t.press('[data-wd-reset]');
    await clear(t, 'Reset this pair…');
    await t.press('[data-wl-set-new]');
    await clear(t, 'New set…');
    await t.press('[data-wd-add-here]');
    await clear(t, 'Add a word');
    await t.open('/words/it-en/study'); await inset(t);
    await t.press('#btn-origin');
    await clear(t, 'the ⓘ of an exercise');
    await t.see(() => document.querySelector('[data-wd-add][data-layout=mobile]').click());
    await t.settle();
    await clear(t, 'Add a word, over an exercise');
    if (form !== 'phone') return;                                 // a browser gives the bar's height its own way
    await t.cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: {bottom: INSET}});
    await t.see(() => document.documentElement.style.setProperty('--app-inset-bottom', '0px'));
    await t.see(() => document.querySelector('[data-wd-add][data-layout=mobile]').click());
    await t.settle();
    await clear(t, 'Add a word, the height said by the browser');
  });
}

/* ---------------- your sets */
const toast = async (t, re, name) => t.has((await t.texts('.wd-toast')).join(' | '), re, name);
const CARD = '[data-wl-sets-card]', SET = '[data-wl-set]';
page('list: a set made, filled and studied', at('pair, for sets'), async t => {
  const [W1, W2, W3, W4] = t.notes.known.map(r => r.key), file = k => t.notes.known.find(r => r.key === k).file, sets = async () => (await t.get('/words/api/sets?code=it&gloss=en')).sets;
  t.has(await t.text(CARD), 'No set yet', 'the pair\'s page: no set yet');
  await t.press('[data-wl-set-new]');
  await t.fill('[data-wl-set-new-name]', 'Colours');
  await t.press('[data-wl-set-new-go]', {settle: false});
  await t.move(300);
  await toast(t, 'The set “Colours” is made', 'New set…: it is made, and said');
  t.eq([await t.text(SET + ' .wl-set-name'), await t.see(() => document.querySelector('[data-wl-set-study]').disabled), await t.texts(SET + ' .wl-set-acts > *')], ['Colours', true, ['Study', 'Cram…', 'More…']], 'its row: its name, Study (off while it is empty), Cram… and More…');
  const id = (await sets())[0].id;

  for (const k of [W1, W2]) {
    await t.open('/words/it-en/word/' + file(k));
    t.has(await t.text('[data-wl-sets]'), 'In no set of yours', k + ': its page says that it is in no set');
    await t.press('[data-wl-set-open]');
    t.eq(await t.texts('[data-wl-set-sheet] [data-wl-set-choose] option'), ['Colours', 'New set…'], k + ': Add to a set… offers the sets, and a new one');
    await t.press('[data-wl-set-add]', {settle: false});
    await t.move(300);
    await toast(t, 'is in “Colours”: it comes when you study “Colours”', k + ': put in, and when it comes is said');
    t.has(await t.text('[data-wl-in-set]'), 'Colours', k + ': the page names the set');
  }
  t.ok(await t.see(() => { const b = document.querySelector('[data-wl-sets]').getBoundingClientRect(), h = [...document.querySelectorAll('h2')].find(x => x.getBoundingClientRect().top > b.top + 10); return !h || h.getBoundingClientRect().top - b.bottom >= 12; }), 'the sets stand apart from the next heading');
  await t.press('[data-wl-set-remove]');
  t.eq(await t.count('[data-wl-in-set]'), 0, 'Remove takes it out');
  await toast(t, 'aken out of “Colours”', 'and it is said');
  await t.press('[data-wl-set-open]');
  await t.press('[data-wl-set-add]');

  await t.open('/words/it-en/list');
  await t.fill(SEARCH, t.notes.known[2].head);
  await t.press(`[data-wl-row="${W3}"] [data-wl-row-set]`);
  await t.press('[data-wl-set-add]');

  await t.open('/words/it-en/');
  await t.press('[data-wd-add-here]');
  const CH = '[data-add-set] select[data-wl-set-choose]';
  t.eq([await t.texts(CH + ' option'), await t.text('[data-add-set-says]')], [['none', 'Colours', 'New set…'], 'It comes first in your next session.'], '+ Add a word offers the sets; with none, it comes in the next session');
  await t.choose(CH, id);
  t.eq(await t.text('[data-add-set-says]'), 'It comes when you study Colours.', 'with Colours, it comes when Colours is studied');
  await t.fill('[data-add-q]', 'arancione');
  await t.press('[data-add-look]');
  await t.fill('.wd-cand [data-own]', 'orange');
  await t.press('.wd-cand [data-add-go]');
  await toast(t, 'arancione', 'put in, and it is said');
  const row = (await list(t, '&q=arancione')).rows.find(r => r.key === 'arancione');
  t.eq([row.kind, row.sets], ['set', ['Colours']], 'a word of your own, typed with its meaning, waits in the set');
  await t.open('/words/it-en/');
  await t.press('[data-wd-tp-toggle]');
  t.eq((await t.see(() => [...document.querySelectorAll('[data-topics] li[data-topic]')].slice(0, 2).map(l => [l.dataset.topic, l.querySelector('.wd-rname').textContent]))), [['added', 'Added by me'], ['set:' + id, 'Colours (your set)']], 'among the topics the set stands after Added by me, named as yours');
  await t.press('[data-wd-choice-line] [data-wd-choose]');
  t.eq([await t.count('[data-wd-what] .wd-wt-row[data-topic]') > 0, await t.count(`[data-wd-what] .wd-wt-row[data-topic="set:${id}"]`)], [true, 0], 'What to study does not list it: a set has its own Study');
  await t.key('Escape');
  t.has(await t.text(SET), '4 words · 4 not studied yet', 'the card counts its words');
  await t.press('[data-wl-set-see]');
  t.eq((await rows(t)).sort(), [W1, W2, W3, 'arancione'].sort(), 'its name opens the list with its words only');
  t.eq(await t.see(() => { const s = document.querySelector('select[data-wl-topic]'); return s.options[s.selectedIndex].textContent; }), 'Colours (your set)', 'the filter names it');
  t.eq([...new Set(await t.texts(ROW + ' .wl-far'))], ['not studied yet · sets: Colours'], 'each row says that it is not studied yet, and in what set it is');
  t.eq(await t.see(() => { const trs = [...document.querySelectorAll('[data-wl-table] tbody tr')]; return [trs.length, trs.filter(r => getComputedStyle(r).display !== 'table-row' || [...r.children].some((c, i) => c.scrollWidth > c.clientWidth + 1 || i && c.getBoundingClientRect().left <= r.children[i - 1].getBoundingClientRect().left)).length]; }), [4, 0], 'and its cells stand side by side under their headings');
  await t.choose('select[data-wl-topic]', '');
  await t.fill(SEARCH, t.notes.known[3].head);
  await t.press(`[data-wl-row="${W4}"] [data-wl-row-set]`);
  await t.press('[data-wl-set-add]');
  t.eq((await t.get('/words/api/sets?code=it&gloss=en&id=' + id)).set.words.map(w => w.key), [W1, W2, W3, 'arancione', W4], 'the set keeps its words in the order they were put in');

  await t.open('/words/it-en/study');
  const cur = () => current(t);
  t.eq([W1, W2, W3, W4, 'arancione'].includes((await cur()).unit), false, 'an ordinary session does not begin with them');
  await t.open('/words/it-en/');
  await t.press('[data-wl-set-study]');
  t.has(await t.text('[data-wd-choice-said]'), 'Colours: 5 words', 'Study on the set: the study page says what it studies');
  const met = [];
  for (let i = 0, x; i < 40 && (x = await cur()) && x.kind !== 'ahead'; i++) { const u = (await answer(t)).split('|')[0]; if (!met.includes(u)) met.push(u); }
  t.eq(met, [W1, W2, W3, 'arancione', W4], 'its words come in that order, every one');
  const s = (await sets())[0];
  t.eq([s.words, s.studied, s.waiting], [5, 5, 0], 'and then all five are studied');
});

page('list: a set of a name there is already', {...at('a set'), expect: [/400/]}, async t => {
  await t.press('[data-wl-set-new]');
  await t.fill('[data-wl-set-new-name]', 'colours');
  await t.press('[data-wl-set-new-go]');
  t.has(await t.text('.wl-sheet-said'), /already/i, 'a second "colours" is refused, and the sheet says why');
  await t.key('Escape');
  t.eq(await t.count(SET), 1, 'there is still one set');
});
page('list: a set renamed and deleted', at('a set'), async t => {
  await t.press('[data-wl-set-more]');
  t.eq(await t.texts('[data-wl-set-more-sheet] .wd-sheet-acts button'), ['Rename…', 'Delete…', 'Cancel'], 'More… has these three');
  await t.press('[data-wl-set-more-sheet] [data-wl-set-rename]');
  await t.fill('[data-wl-set-rename-name]', 'Colori');
  await t.press('[data-wl-set-rename-go]');
  t.eq(await t.text(SET + ' .wl-set-name'), 'Colori', 'More…, Rename…: it has its new name');
  await toast(t, 'Colori', 'and it is said');
  const before = JSON.stringify((await list(t, '&limit=200')).rows.map(r => [r.key, r.stage, r.due]));
  await t.press('[data-wl-set-more]');
  await t.press('[data-wl-set-more-sheet] [data-wl-set-delete]');
  t.has(await t.text('[data-wl-set-delete-sheet] .wd-sheet-body'), 'The set “Colori” is deleted. Its 3 words stay as they are', 'Delete… says that its words stay');
  t.eq(await t.texts('[data-wl-set-delete-sheet] .wd-sheet-acts button'), ['Delete the set', 'Cancel'], 'with no other device there is one way to do it');
  await t.press('[data-wl-where]');
  t.eq(await t.count(SET), 0, 'deleted, the card has no set');
  await toast(t, /The set “?Colori”? is deleted/, 'and it is said');
  t.eq(JSON.stringify((await list(t, '&limit=200')).rows.map(r => [r.key, r.stage, r.due])), before, 'and every word is as it was');
});
for (const form of ['mobile', 'phone'])
  page('list: a set on a phone, ' + form, at(form === 'phone' ? 'app/a set' : 'a set', form), async t => {
    t.ok((await t.box('[data-wl-open]')).h >= 47.5, form + ': Your words is as high as a finger', await t.box('[data-wl-open]'));
    t.eq(await t.sideways(), 0, form + ': the set\'s row fits the screen');
    t.eq(await t.see(() => { const h = [...document.querySelectorAll('[data-wl-set] .wd-btn')].map(b => b.getBoundingClientRect().height); return h.length > 0 && Math.min(...h) >= 40; }), true, form + ': its buttons can be pressed by a finger');
    const [a] = t.notes.words, w = (await list(t, '&stage=mature')).rows[0];
    await t.open('/words/it-en/word/' + w.file);
    await t.press('[data-wl-set-open]');
    const b = await t.box('[data-wl-set-sheet] .wd-sheet, .wd-sheet');
    t.near(b.bottom, b.H, 2, form + ': Add to a set… comes from the foot of the screen');
    await t.press('[data-wl-set-add]');
    await t.open('/words/it-en/list');
    await t.press(FILTERS);
    await t.choose(FSHEET + ' select[data-wl-topic]', 'set:' + t.notes.set);
    await t.key('Escape');
    t.eq((await rows(t)).sort(), [...t.notes.words, w.key].sort(), form + ': the list by the set has its words, the new one too');
    t.has(await t.text(`[data-wl-row="${a}"]`), 'sets: Colours', form + ': and each says that it is in Colours');
  });

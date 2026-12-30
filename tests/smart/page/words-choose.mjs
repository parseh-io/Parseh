// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT TO STUDY (lib/words.js whatSheet, choiceLine): the choice said with its count, chosen in one sheet, kept in the pair,
   the study page under it; A MATCH of words met; A COMPOUND ASKED as one word.  What a choice draws, and when a match is
   drawn: fn/words-choose.py, tests/test_words_choice.py. */
import { page } from '../stage.mjs';
import { learnt } from '../../lib/words_answer.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-choose/' + scene, form, open: true});
const LINE = '[data-wd-choice-line] [data-wd-choice-said]', WHAT = '[data-wd-what]', ROW = t => `${WHAT} .wd-wt-row[data-topic="${t}"]`, CELL = (t, n) => `${ROW(t)} .wd-wt-cell[data-level="${n}"]`, SAID = '[data-wd-ch-said]';
const cur = t => t.see(() => ParsehWords.study.current());
const kept = async (t, p = 'es') => (await t.get(`/words/api/state?code=${p}&gloss=en`)).settings.study_choice;
const flat = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ').trim();
const inside = async (t, name) => { const b = await t.box('.wd-sheet'); t.eq([b.left >= -.5 && b.right <= b.W + .5, await t.sideways()], [true, 0], name); };

for (const [scene, form] of [['pair', 'desk'], ['pair', 'mobile'], ['app/pair', 'phone'], ['app/pair', 'tablet']]) {
  const n = form + ': ', desk = form === 'desk', app = scene.startsWith('app/');
  page('choose: what to study, ' + form, at(scene, form), async t => {
    t.eq(await t.text(LINE), 'Studying: Every topic, every level: 36 words, 36 new.', n + 'the pair\'s page says what Study studies, and how much it is');
    t.eq([await t.count('[data-levels] input[type=checkbox]'), await t.count('select[data-topic], [data-range]')], [0, 0], n + 'and there is no second place to choose it');
    t.eq([await t.texts('[data-levels] .wd-rname'), await t.shown('[data-wd-levels-card] [data-wd-choose]')], [['Level 1', 'Level 2', 'Level 3'], true], n + 'the levels are listed, with Choose what to study… under them');
    await t.press('[data-wd-choice-line] [data-wd-choose]');
    t.eq(await flat(t, '.wd-sheet h2'), 'What to study', n + 'Change… opens What to study');
    const names = await t.texts(WHAT + ' .wd-wt-row[data-topic] .wd-wt-name');
    t.eq([names[0], ['food', 'Mi vídeo'].filter(x => !names.includes(x))], ['Every topic', []], n + 'every topic has a row, and the video too');
    await t.press(ROW('food') + ' .wd-wt-topic');
    t.eq(await t.texts(ROW('food') + ' .wd-wt-cell[data-level]:not([data-level=""]) small'), ['8', '8', '6'], n + 'the levels of food say how many words each has');
    for (const l of [1, 3]) await t.press(CELL('food', l));
    t.eq([await t.text(SAID), await t.count(ROW('food') + ' .wd-wt-cell[aria-pressed=true]')], ['food, levels 1 and 3: 14 words, 14 new.', 2], n + 'two levels pressed: the choice is said with its count');
    const g = await t.see(() => { const vis = s => [...document.querySelectorAll(s)].filter(e => e.getClientRects().length); return {other: vis('.wd-wt-row:not(.wd-on)[data-topic] .wd-wt-cell').length, mine: vis('.wd-wt-row.wd-on .wd-wt-cell').length, low: vis('.wd-sheet button').filter(b => b.getBoundingClientRect().height < 44).map(b => b.textContent.trim())}; });
    if (desk) t.ok(g.other > 0, n + 'a wide screen draws a table, every row with its levels', g);
    else t.eq([g.other, g.mine, g.low], [0, 4, []], n + 'a narrow one draws the levels of the row chosen, each as high as a finger');
    await inside(t, n + 'the sheet is inside the screen');
    if (form === 'mobile') { await t.resize(320, 640); await inside(t, '320 px: the sheet is inside the screen'); await t.resize(390, 844); }
    if (app) {
      const b = await t.box('.wd-sheet');
      t.near(b.bottom, b.H, 1, n + 'it is a sheet from the foot');
      await t.see(() => { window.__same = 1; });
      await t.back();
      t.eq([await t.count(WHAT), await t.see(() => [location.pathname, window.__same])], [0, ['/words/es-en/', 1]], n + 'Android\'s back closes it, and the page stays, not loaded again');
      await t.press('[data-wd-choice-line] [data-wd-choose]');
    }

    await t.press(ROW('video:v1') + ' .wd-wt-topic');
    t.eq([await t.text('[data-wd-ch-only] span'), await t.see(() => document.querySelector('[data-wd-ch-only] input').checked)], ['Only sentences from this video', false], n + 'a video offers its own sentences only, off at first');
    for (const l of [2, 3]) await t.press(CELL('video:v1', l));
    await t.press('[data-wd-ch-only] input');
    t.eq(await t.text(SAID), 'Mi vídeo, levels 2 and 3: 10 words, 10 new.', n + 'ticked, only the words with a sentence there are counted');
    await t.press('[data-wd-ch-go]');
    t.eq(await t.count(WHAT), 0, n + 'Study this closes the sheet');
    t.eq(await kept(t), {topic: 'video:v1', levels: [2, 3], only: true}, n + 'the choice is kept in the pair');
    await t.press('[data-study]');
    const line = await flat(t, '#study-filter [data-wd-choice-said]');
    t.eq(line, 'Studying: Mi vídeo, levels 2 and 3: 10 words, 10 new. Only its own sentences: 10 of its 20 words have none there and are not asked here.', n + 'the study page says it over the exercise');
    t.eq(await t.shown('#study-filter [data-wd-choose]'), true, n + 'with its own Change…');
    t.has((await cur(t)).sentence, /^chunk:v1:/, n + 'and asks from the video\'s own sentence');

    await t.open('/words/es-en/');
    t.eq(await flat(t, LINE), line, n + 'the pair\'s page says the same');
    await t.press('[data-wd-tp-toggle]');
    await t.press('[data-wd-topics-card] li[data-topic="food"] [data-wd-study-topic]');
    t.eq([await t.count(ROW('food') + '.wd-on'), await t.text(SAID)], [1, 'food, every level: 22 words, 22 new.'], n + 'Study… beside a topic opens the sheet on that topic');
    await t.key('Escape');
    t.eq(await t.count(WHAT), 0, n + 'Escape closes it');
  });
}

page('choose: a choice that runs out', at('run out'), async t => {
  t.eq(await t.text('[data-wd-widen] p'), 'food, level 3 has nothing more to study now. Study wider?', 'it is said, and the choice is not left by itself');
  t.has(await t.text('[data-wd-widen] button'), /^food, every level · /, 'the nearest wider choice is offered first');
  await t.press('[data-wd-widen] button');
  t.ok(await cur(t), 'pressed: an exercise comes');
  t.eq(await kept(t), {topic: 'food', levels: [], only: false}, 'and the wider choice is the pair\'s');
});
page('choose: a link of before', at('old link'), async t => {
  t.eq(await kept(t), {topic: 'food', levels: [1], only: false}, 'the topic and the level in the address become the pair\'s choice');
  t.eq(await t.see(() => location.pathname + location.search), '/words/es-en/study', 'and the address keeps nothing of them');
  t.has(await flat(t, '#study-filter [data-wd-choice-said]'), 'food, level 1', 'the study page says it');
});

/* ---------------- a match */
const place = async (t, i, j) => { const d = `#study-stage .ex-match-drop[data-answer="p${i}"]`; if (await t.count(`${d} .ex-item`)) return; await t.press(d); await t.press(`#study-stage .ex-cloud .ex-cloud-pick[data-pick="p${j}"]`); };
const fill = async (t, order) => { for (let i = 0; i < order.length; i++) await place(t, i, order[i]); await t.press('#btn-check'); };

for (const form of ['desk', 'mobile'])
  page('choose: a match with pictures, ' + form, at('a match', form), async t => {
    const rows = t.notes.rows, card = rows.findIndex(x => x.card), n = form + ': ';
    t.eq([await flat(t, '#study-stage .ex-kicker'), await t.attr('#study-stage .exercise', 'data-primitive')], ['Match the pictures', 'matching'], n + 'it says what it asks');
    t.eq(await t.see(() => { const p = [...document.querySelectorAll('#study-stage .ex-pair-left img')]; return [p.length, p.filter(x => !(x.complete && x.naturalWidth > 1)).length]; }), [4, 0], n + 'four pictures are shown');
    t.lacks(await t.text('#study-stage .ex-prompt'), 'food', n + 'the topic is not given away');
    t.has(await t.text('#study-stage'), 'Sergio Palao', n + 'the pictograms are credited');
    if (form === 'desk') {
      const mid = async s => { const b = await t.box(s); return [(b.left + b.right) / 2, (b.top + b.bottom) / 2]; };
      await t.drag(await mid(`#study-stage .ex-bank .ex-item[data-item="p${card}"]`), await mid(`#study-stage .ex-match-drop[data-answer="p${card}"]`));
      t.eq(await t.count(`#study-stage .ex-match-drop[data-answer="p${card}"] .ex-item`), 1, 'a word can be dragged into its place');
    }
    const before = {};
    for (const r of rows) before[r.key] = JSON.stringify(await learnt(t, 'es-en', r.key) || '');
    await fill(t, rows.map((_, i) => i));
    t.has(await t.text('#study-result'), /^Right/, n + 'every row right: Right');
    const changed = [];
    for (const r of rows) if (JSON.stringify(await learnt(t, 'es-en', r.key) || '') !== before[r.key]) changed.push(r.key);
    t.eq(changed, [rows[card].key], n + 'only the word that was due is counted as answered');
    t.eq((await learnt(t, 'es-en', rows[card].key)).history.at(-1).form, 10, n + 'and as answered in a match');
  });
for (const form of ['desk', 'mobile'])
  page('choose: a match with another row wrong, ' + form, at('a match', form), async t => {
    const rows = t.notes.rows, card = rows.find(x => x.card), others = rows.filter(x => !x.card), n = form + ': ', order = rows.map((_, i) => i), [a, b] = order.filter(i => !rows[i].card);
    [order[a], order[b]] = [b, a];
    await fill(t, order);
    t.has(await t.text('#study-result'), /^Right/, n + 'the word that was due is right: Right');
    t.has(await t.text('[data-wd-match-others]'), /^Of the others, not right: .+\. They were not due, and wait as they were\.$/, n + 'the others that were wrong are said');
    t.eq(await t.texts('[data-wd-dicts-after] > [data-wd-dicts] [data-wd-dl="this"] .wd-dl-t'), [card.meaning], n + 'under it stands the word\'s entry in the dictionary, with this meaning marked');
    const F = '[data-wd-dicts-after] [data-wd-dicts-fold]';
    t.eq(await t.see(s => [...document.querySelectorAll(s)].map(d => [d.getAttribute('data-key'), d.open]), F), others.map(x => [x.key, false]), n + 'each other word\'s entry is folded under its name');
    await t.press(F + ' summary');
    t.eq(await t.texts(F + '[open] [data-wd-dl="taught"] .wd-dl-t'), [others[0].meaning], n + 'and opens at a press');
  });
for (const form of ['desk', 'mobile'])
  page('choose: a match right to left, ' + form, at('an Arabic match', form), async t => {
    t.eq(await t.see(() => { const x = document.querySelector('#study-stage .ex-pair-left [lang]'); return [x.lang, x.dir]; }), ['ar', 'rtl'], form + ': the Arabic words run right to left');
    await fill(t, t.notes.rows.map((_, i) => i));
    t.has(await t.text('#study-result'), /^Right/, form + ': and it is answered like any other');
  });
page('choose: the types of exercise', at('pair'), async t => {
  await t.press('details[data-wd-types] summary');
  const T = k => `[data-wd-types] [data-type="${k}"] input`;
  t.eq(await t.see(ss => ss.map(s => document.querySelector(s).checked), [T('match'), T('match_pictures')]), [true, true], 'Match and Match with pictures are two of the types, on at first');
  await t.press(T('match_pictures'));
  await t.press('[data-wd-types-save]');
  t.eq((await t.get('/words/api/state?code=es&gloss=en')).settings.types_off, ['match_pictures'], 'one taken off is kept in the pair');
});

/* ---------------- a compound asked: one word, wherever its parts stand */
const HEAD = '[data-wd-cloud] .wd-cloud-word';
const nth = async (t, sel, i) => { await t.see(([s, i]) => { document.querySelectorAll('[data-here]').forEach(x => x.removeAttribute('data-here')); document.querySelectorAll(s)[i].setAttribute('data-here', ''); }, [sel, i]); return '[data-here]'; };
for (const form of ['desk', 'mobile']) {
  const n = form + ': ';
  page('choose: the meaning of a compound, ' + form, at('a compound\'s meaning', form), async t => {
    const M = '#study-stage [data-wd-sentence] .seg-colour';
    t.eq(await t.see(s => [...document.querySelectorAll(s)].map(x => [x.textContent, x.hasAttribute('data-wd-asked')]), M), [['دوستت', true], ['دارم', true]], n + 'both words of دوستت دارم are in colour: the word asked');
    t.eq((await t.texts('#study-stage [data-wd-sentence] .wd-w')).filter(x => /^(دوستت|دارم|دوست)$/.test(x)), [], n + 'neither is a word of its own to open');
    await t.press(await nth(t, M, 1));
    t.eq(await t.shown('[data-wd-cloud-closed]'), true, n + 'before the answer it says that it opens after it');
    await t.key('Escape');
    await t.press('#study-stage .ex-option[data-correct="1"]');
    await t.press('#btn-check');
    for (const i of [1, 0]) {
      await t.press(await nth(t, M, i));
      t.eq(await t.text(HEAD), 'دوست داشتن', `${n}after it, ${i ? 'دارم' : 'دوستت'} opens دوست داشتن`);
      const m = (await t.texts('[data-wd-cloud] .wd-cloud-means li')).join('; ');
      t.has(m, /love|like/, `${n}${i ? 'دارم' : 'دوستت'}: with what it means`);
      t.lacks(m, 'friend', `${n}${i ? 'دارم' : 'دوستت'}: and not what دوست means alone`);
      await t.key('Escape');
    }
  });
  page('choose: a compound typed in two gaps, ' + form, at('a compound typed', form), async t => {
    const I = '#study-stage .ex-typed-input', line = await flat(t, '#study-stage [data-wd-sentence]');
    t.eq(await t.count(I), 2, n + 'rufe … an: a gap for each part');
    t.lacks(line, /\brufe\b|\ban\b/, n + 'and no part of the verb in view');
    await t.see(() => { window.__copied = []; Object.defineProperty(navigator, 'clipboard', {configurable: true, value: {writeText: x => { window.__copied.push(x); return Promise.resolve(); }}}); });
    await t.press('#study-stage [data-wd-copy]');
    t.eq(await t.see(() => window.__copied), ['Ich ___ dich morgen früh wieder ___.'], n + 'Copy the sentence leaves a hole for each part');
    await t.fill(await nth(t, I, 0), 'rufe');
    await t.fill(await nth(t, I, 1), 'an');
    await t.press('#btn-check');
    t.has(await t.text('#study-result'), /^\s*Right/, n + '"rufe" and "an": Right');
    await t.press(await nth(t, '#study-stage [data-wd-sentence] .ex-typed', 1));
    t.eq(await t.text(HEAD), 'anrufen', n + 'the gap of "an" pressed after the answer opens anrufen');
  });
  page('choose: a compound typed half right, ' + form, at('a compound typed', form), async t => {
    await t.fill(await nth(t, '#study-stage .ex-typed-input', 0), 'rufe');
    await t.fill(await nth(t, '#study-stage .ex-typed-input', 1), 'auf');
    await t.press('#btn-check');
    t.has(await t.text('#study-result'), /^(Not quite|One letter off)/, n + '"auf" for "an" is not right');
    t.eq(await flat(t, '#study-result [data-wd-answer]'), 'rufe … an', n + 'and the whole verb is said');
  });
}
page('choose: a compound on the bank', at('a compound on the bank', 'mobile'), async t => {
  t.eq(await t.count('#study-stage [data-wd-sentence] .ex-blank'), 1, 'one gap for دوستت دارم');
  t.lacks(await t.text('#study-stage [data-wd-sentence]'), /دوست|دارم/, 'and none of its words in view');
});

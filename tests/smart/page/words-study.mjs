// SPDX-License-Identifier: GPL-3.0-or-later
/* STUDYING IN THE WORDS DOOR (lib/words.js study()): what each exercise asks, how it is answered, the verdict, the ⓘ
   sheet, the bar of a phone.  Which exercise is drawn and what an answer does to a word: fn/words.py.  Each scene draws
   its exercise by the door itself (scenes/words.py). */
import { page } from '../stage.mjs';

const at = (scene, form = 'desk') => ({scene: 'words/' + scene, form, open: true});
const S = '#study-stage ', RESULT = '#study-result', FIELD = S + '.ex-typed-input';
const cur = t => t.see(() => ParsehWords.study.current());
const seq = t => t.see(() => ParsehWords.study.seq());
const said = t => t.text(RESULT);
const verdict = async (t, re, name) => t.has(await said(t), re, name);
const state = t => t.get('/words/api/state?code=it&gloss=en');
const word = (t, pair, key) => t.get(`/words/api/word?code=${pair.slice(0, 2)}&gloss=en&key=${encodeURIComponent(key)}`);
const rect = (t, sel) => t.see(s => { const b = document.querySelector(s).getBoundingClientRect(); return {x: b.x, y: b.y, w: b.width, h: b.height}; }, sel);
const style = (t, sel, prop, pseudo) => t.see(([s, p, q]) => getComputedStyle(document.querySelector(s), q)[p], [sel, prop, pseudo]);
/* the line under a cloze's bank, where one is drawn */
const bankHint = t => t.see(() => {
  const F = '#study-stage .exercise[data-subtype="fill-blanks"]', bank = document.querySelector(F + ' .ex-bank'), h = document.querySelector(F + ' .ex-bank-hint');
  if (!bank) return 'no bank on the stage';
  if (!h || !h.getClientRects().length || getComputedStyle(h).visibility !== 'visible') return null;
  const b = bank.getBoundingClientRect(), r = h.getBoundingClientRect();
  return {text: h.textContent.trim(), under: r.top >= b.bottom - 1, inside: r.left >= 0 && r.right <= innerWidth};
});
/* the visible buttons of the answer bar, or of the open sheet, that a box lies on */
const under = (t, sel) => t.see(s => {
  const b = document.querySelector(s).getBoundingClientRect();
  return [...document.querySelectorAll(document.querySelector('.wd-sheet') ? '.wd-sheet-acts .wd-btn, .wd-sheet .wd-x' : '.dk-answerbar .btn')]
    .filter(x => x.getClientRects().length && getComputedStyle(x).visibility !== 'hidden')
    .filter(x => { const r = x.getBoundingClientRect(); return !(r.right <= b.left || r.left >= b.right || r.bottom <= b.top || r.top >= b.bottom); }).map(x => x.textContent.trim());
}, sel);
/* the bank answered through the blank's cloud, as a finger answers it */
const pick = async (t, right) => {
  await t.press(S + '.ex-blank');
  const words = await t.texts(S + '.ex-cloud .ex-cloud-pick'), a = (await cur(t)).answer, i = words.findIndex(x => (x === a) === right);
  await t.press(`${S}.ex-cloud .ex-cloud-pick:nth-of-type(${i + 1})`);
  await t.press('#btn-check');
};

/* ---------------- a card, a bank, a choice */
page('study: a word added by hand, as a flip card', at('study'), async t => {
  const r = await cur(t);
  t.eq([r.kind, r.unit, r.graded], ['added', 'mela', 'self'], 'the word added by hand comes first, as a flip card (the setting)');
  await t.press('#btn-show');
  const ivl = await t.see(() => [...document.querySelectorAll('#rating-bar [data-rating]')].map(b => [b.getAttribute('data-rating'), (b.querySelector('.dk-ivl') || {}).textContent]));
  t.eq(ivl.map(x => x[0]), ['again', 'hard', 'good', 'easy'], 'Show answer: the four ratings');
  t.all(ivl, x => /\S/.test(x[1] || ''), 'Show answer: each rating with its interval');
  await t.press('#rating-bar [data-rating="good"]');
  await verdict(t, /^Good/, 'rated Good, and said so');
  t.eq((await state(t)).settings.direction, 'comprehension', 'after the first answer the pair stays from the word to the meaning, its Settings say so');
  const n = await seq(t);
  await t.press('#btn-next');
  t.ok(await seq(t) > n && await cur(t), 'Next: another exercise');
});
page('study: a bank on a computer', {...at('bank cloze, another waiting'), storage: {parseh_exercise_drag: '0'}}, async t => {
  t.eq(await bankHint(t), null, 'a computer: no line under a cloze\'s bank (a word is picked, then its blank)');
  const r = await cur(t), before = (await word(t, 'it-en', r.unit)).units[0].answers;
  await pick(t, false);
  await verdict(t, /^Not quite\. The answer: /, 'a bank cloze answered wrong: "Not quite", with the answer');
  await t.press('#btn-override');
  await verdict(t, /^Counted as right\. (Good|Easy)/, '"I was right" counts it as right, in one tap');
  t.eq((await word(t, 'it-en', r.unit)).units[0].answers, before + 1, 'and the answer is in the word\'s schedule at once');
});
page('study: a bank answered right', {...at('bank cloze'), storage: {parseh_exercise_drag: '0'}}, async t => {
  await pick(t, true);
  await verdict(t, /^Right\. (Easy|Good)/, 'a bank cloze answered through the blank\'s cloud: Right');
});
page('study: a bank on a phone', at('bank cloze', 'mobile'), async t => {
  t.eq(await t.sideways(), 0, 'the study page at 390px: nothing sideways');
  t.eq(await bankHint(t), {text: 'Tap a blank to choose its word.', under: true, inside: true}, 'a phone: one line under a cloze\'s bank, the blanks are what is tapped');
  t.ok(await t.shown('#btn-origin'), 'the ⓘ is on the answer bar');
  // a card's head buttons are the renderer's; a sentence's words, the asked word and a footnote's mark are text
  t.eq(await t.small('body', '.ex-translit-switch,.ex-card-zoom,.ex-edit,.ex-to-deck,.ex-drag-switch,#study-stage .wd-w,#study-stage .seg-colour,#study-stage .fnref'), [], 'the study page at 390px: every control 48 px tall');
});
page('study: a meaning chosen', at('choice'), async t => {
  await t.press(S + '.ex-option[data-correct="1"]');
  await t.press('#btn-check');
  await verdict(t, /^Right\./, 'a meaning choice: Right');
});
page('study: a meaning missed, on a phone', at('choice', 'mobile'), async t => {
  t.eq((await cur(t)).form, 5, 'the meaning of cane in its sentence, chosen from four');
  await t.press('#btn-check');
  await verdict(t, /^Not quite\./, 'nothing chosen: "Not quite"');
  t.eq(await style(t, S + '.ex-option.answer-missed', 'content', '::after'), '"correct answer"', 'the right choice is tagged "correct answer", with no bullet');
});

/* ---------------- the ⓘ sheet */
page('study: the origin sheet', at('typed blank, another waiting'), async t => {
  const r = await cur(t);
  await t.press('#btn-origin');
  const links = await t.see(() => [...document.querySelectorAll('.wd-sheet a[href^="https://tatoeba.org/sentences/show/"]')].map(a => a.getAttribute('href')));
  t.eq(links.length, 2, 'Tatoeba\'s two sentence numbers');
  t.all(links, h => /\/show\/\d+$/.test(h), 'each a link to tatoeba.org');
  t.has(await t.text('.wd-sheet'), 'CC BY 2.0 FR', 'and the licence');
  t.eq((await t.texts('.wd-sheet a')).filter(x => x.includes('The word’s page')).length, 1, 'and a link to the word\'s page');
  t.ok(await t.see(() => !!document.activeElement.closest('.wd-sheet')), 'the focus is in the sheet');
  await t.key('Escape');
  t.eq([await t.count('.wd-sheet'), await t.see(() => document.activeElement.id)], [0, 'btn-origin'], 'Escape gives the focus back to the ⓘ');
  const judged = await said(t);
  await t.key('Enter');
  t.eq(await t.count('.wd-sheet'), 1, 'Enter on the focused ⓘ opens its sheet');
  t.eq(await said(t), judged, 'and checks nothing');
  await t.press('.wd-sheet [data-keep]');
  t.eq(await t.text('.wd-sheet [data-deck] option'), 'A new deck: Words · Italian', 'Copy into a deck…: a deck named for Words in Italian by default');
  await t.press('.wd-sheet [data-keep-go]');
  t.has(await t.text('.wd-toast'), /^Copied into Words · Italian\.$/, 'Copy into a deck…: said when it is done');
  await t.press('#btn-origin');
  await t.press('.wd-sheet [data-bad]');
  t.has(await t.text('.wd-toast'), 'will not be used again', 'Bad sentence: said');
  t.ok((await word(t, 'it-en', r.unit)).sentences.some(s => s.ref === r.sentence && s.blocked), 'Bad sentence: that pair is on the blocked list', r.sentence);
  const now = await cur(t);
  t.ok(now && now.sentence !== r.sentence, 'and a new exercise comes, not from that sentence', now && now.sentence);
});
page('study: a word added with my own meaning', at('added, typed by me'), async t => {
  const r = await cur(t);
  t.eq([r.kind, r.unit], ['added', 'uva'], 'the added word is first, before the review due');
  await t.press('#btn-origin');
  t.has(await t.text('.wd-sheet-body'), 'both typed by you', 'the ⓘ sheet names the pair the learner typed as theirs');
});
for (const [where, scene, form] of [['mobile', 'pictogram', 'mobile'], ['app', 'app/pictogram', 'phone']])
  page(`study: the ⓘ sheet on a phone, ${where}`, at(scene, form), async t => {
    await t.press('#btn-origin');
    t.eq(await t.texts('.wd-sheet-acts .wd-btn'), ['Bad sentence', 'Let me choose this word, not type it', 'Copy into a deck…'], where + ': the sheet\'s three buttons say what they do');
    const acts = await t.see(() => [...document.querySelectorAll('.wd-sheet-acts .wd-btn')].map(b => { const r = b.getBoundingClientRect(); return [r.x, r.y, r.width]; })), sw = (await rect(t, '.wd-sheet')).w;
    t.ok(acts.length === 3 && acts.filter(a => a[2] >= sw - 40).length === 3 && acts[1][1] > acts[0][1] && acts[2][1] > acts[1][1], where + ': one under the other, the whole width', acts);
    const text = await t.see(() => document.querySelector('.wd-sheet-body').innerText);
    t.has(text, 'The pictogram is by Sergio Palao, from ARASAAC', where + ': the pictogram\'s credit in plain words');
    t.lacks(text, /Pictograms author|License/, where + ': the pictogram\'s credit in plain words, not the site\'s');
    t.eq((text.match(/CC BY-NC-SA/g) || []).length, 1, where + ': its licence said once');
    const FORM1 = '.wd-sheet [data-wd-form1]';
    await t.press(FORM1);
    t.eq(await t.text(FORM1), 'Ask me to type this word again', where + ': the toggle turned');
    t.has(await t.text('.wd-sheet .wd-toast'), /^From its next exercise on, you choose this word from four\.$/, where + ': what it did is said in the sheet');
    t.eq(await under(t, '.wd-toast'), [], where + ': over none of its buttons');
    await t.see(() => document.body.setAttribute('data-theme', 'dark'));
    t.eq([await style(t, '.wd-sheet', 'backgroundColor'), await style(t, '.wd-sheet-acts .wd-btn', 'backgroundColor'), await style(t, '.wd-sheet-acts .wd-btn', 'color')],
      ['rgb(33, 26, 29)', 'rgb(33, 26, 29)', 'rgb(230, 218, 222)'], where + ': in the dark theme the sheet and its buttons are dark, their words light');
    t.eq(await t.see(() => { document.documentElement.setAttribute('data-theme', 'dark'); const x = document.createElement('div'); x.className = 'wd-toast wd-bad'; document.body.appendChild(x); const s = getComputedStyle(x), r = [s.color, s.backgroundColor]; x.remove(); document.documentElement.removeAttribute('data-theme'); return r; }),
      ['rgb(23, 18, 20)', 'rgb(231, 155, 132)'], where + ': a fault\'s line in the dark theme is dark on light red');
    await t.see(() => document.body.removeAttribute('data-theme'));
    await t.press(FORM1);
    t.eq(await t.text(FORM1), 'Let me choose this word, not type it', where + ': and back');
  });
page('study: a word chosen, not typed, on a phone', at('chosen, not typed', 'mobile'), async t => {
  t.eq([(await cur(t)).unit, (await cur(t)).form], ['cane', 1], 'the kept word is the one due, a bank');
  await t.press('#btn-origin');
  t.eq(await t.text('.wd-sheet [data-wd-form1]'), 'Ask me to type this word again', 'the ⓘ sheet offers to type the word again');
  await t.press('.wd-sheet [data-wd-form1]');
  t.has(await t.text('.wd-toast'), /type this word again/i, 'the ⓘ sheet offers to type the word again: said when done');
  t.all((await word(t, 'it-en', 'cane')).units, u => !u.form1, 'and lets it be typed again');
});

/* ---------------- what is typed */
page('study: the full sentence, another person\'s translation', at('full sentence'), async t => {
  t.eq([(await cur(t)).unit, (await cur(t)).form], ['cane', 4], 'the study page draws the same full sentence');
  await t.fill(S + '.ex-translate-input', 'Sul divano rosso dorme il cane.');
  await t.press('#btn-check');
  await verdict(t, /^Right\./, 'a second human translation typed whole is right');
});
page('study: the sentence stays in view above the keyboard', at('app/full sentence', 'phone'), async t => {
  await t.blur();
  await t.resize(390, 360);                                 // what the shell leaves the page with the keyboard up
  await t.see(() => scrollTo(0, 0));
  await t.press(S + '.ex-translate-input');
  const g = await t.see(() => { const r = s => document.querySelector(s).getBoundingClientRect(); return {top: r('.m-topbar').bottom, bar: r('.dk-answerbar').top, sen: r('#study-stage .ex-translate-text').top, fb: r('#study-stage .ex-translate-input').bottom}; });
  t.ok(g.sen >= g.top - 1 && g.fb <= g.bar + 1, 'the sentence under the top bar and the field above the answer bar', g);
});
for (const [where, scene, form] of [['computer', 'typed blank', 'desk'], ['app', 'app/typed blank', 'phone']]) {
  page(`study: the exercise's own Hint, ${where}`, at(scene, form), async t => {
    t.eq(await t.count(S + '.ex-hint'), 1, where + ': the typed blank has its own Hint');
    if (where === 'app') { const hb = await rect(t, S + '.ex-hint'); t.ok(hb.h >= 44 && hb.w >= 44, where + ': the exercise\'s own Hint is a finger\'s size', hb); }
    await t.press(S + '.ex-hint');
    await t.fill(FIELD, where === 'app' ? 'qqq' : (await cur(t)).answer);
    await t.press('#btn-check');
    if (where === 'app') {
      await verdict(t, /^Not quite\./, where + ': wrong after the hint');
      await t.press('#btn-override');
      await verdict(t, /^Counted as right\. Hard/, where + ': "I was right" after the exercise\'s own Hint is "Counted as right. Hard"');
    } else await verdict(t, /^Right, after the hint\. Hard/, where + ': a right answer after the exercise\'s own Hint is "Right, after the hint. Hard"');
    t.eq((await word(t, 'it-en', 'cane')).units[0].state, 'review', where + ': and the store has it');
  });
  // ONE HINT BUTTON FOR ONE HINT: the page's own is there exactly when it has something else to give
  page(`study: the page's Hint gives what the exercise's does not, ${where}`, at(scene, form), async t => {
    const r = await cur(t), h = r.hint || {}, more = !!(h.gloss_hit && !/<strong>|class="seg-colour/.test(r.html || '')) || !!(h.picture && !(await t.count(S + 'img[src*="/arasaac/"]')));
    t.eq(await t.shown('#btn-hint'), more, where + ': the page\'s Hint is shown exactly when it has more than the first letter to give');
    if (more) {
      await t.press('#btn-hint');
      t.lacks(await t.see(() => document.querySelector('#wd-hint').innerHTML.trim()), 'It begins with', where + ': the page\'s Hint gives its own and does not say the first letter twice');
    }
  });
}
page('study: a press while the answer is written', at('typed blank, another waiting'), async t => {
  const before = (await word(t, 'it-en', 'cane')).units[0].answers;
  await t.fill(FIELD, 'qqq');
  await t.press('#btn-check');
  await verdict(t, /^Not quite\./, 'the answer is wrong');
  const slow = t.holdAnswer(/POST \/words\/api\/answer/, {early: true}), s0 = await seq(t);
  await t.press('#btn-override', {settle: false});
  t.eq(await t.see(() => document.querySelector('#btn-override').disabled), true, '"I was right" shows at once that it was taken (pressed, not pressed twice)');
  await t.press('#btn-next', {settle: false});
  t.eq(await seq(t), s0, 'Next waits for the answer to be written');
  await slow.go();
  t.ok(await seq(t) > s0 && await cur(t), 'Next pressed while the answer is being written goes on once it is');
  const after = (await word(t, 'it-en', 'cane')).units[0];
  t.eq([after.answers - before, after.state], [1, 'review'], 'and the answer was written once, counted as right');
});
page('study: the other words\' grey', at('typed blank'), async t => {
  await t.fill(FIELD, 'qqq');
  await t.press('#btn-check');
  await t.press('[data-wd-others-go]');
  for (const theme of ['light', 'dark']) {
    await t.see(x => { document.documentElement.setAttribute('data-theme', x); document.body.setAttribute('data-theme', x); }, theme);
    const c = await t.see(() => { const p = document.createElement('span'); p.style.color = 'var(--graytx)'; document.querySelector('.dk-study-page, body').appendChild(p); const want = getComputedStyle(p).color; p.remove(); return [getComputedStyle(document.querySelector('[data-wd-others-said]')).color, want]; });
    t.eq(c[0], c[1], theme + ': the other words\' line is in the study page\'s own grey');
  }
});
page('study: the spoken twin is the same word', at('fa typed'), async t => {
  await t.fill(S + 'input', 'نون');
  await t.press('#btn-check');
  await verdict(t, /^The same word, spelt as it is said or as it is written: type it as it is spelt here\.$/, 'the spoken twin is said to be the same word, never "another word is wanted"');
  t.eq(await t.attr(RESULT, 'class'), 'dk-result near', 'and it is drawn as a second try, not as a miss');
});

/* ---------------- the verdict in view on a phone */
const verdictPlace = t => t.see(() => { const r = s => document.querySelector(s).getBoundingClientRect(), live = document.querySelector('#study-stage [data-wd-live]');
  return {bar: Math.round(r('.dk-answerbar').top), res: Math.round(r('#study-result').top), end: Math.round((document.querySelector('[data-wd-self-rate]') || document.querySelector('#study-result')).getBoundingClientRect().bottom), y: Math.round(scrollY), late: live ? Math.round(live.getBoundingClientRect().height) : 0}; });
page('study: the verdict in view on a phone', at('typed blank', 'mobile'), async t => {
  await t.fill(FIELD, 'qqq');
  await t.press('#btn-check');
  const m = await verdictPlace(t);
  t.ok(m.end <= m.bar && m.res >= 0, 'phone: the verdict and the line under it end above the answer bar', m);
});
for (const touched of [false, true])
  page(`study: a line that comes late above the verdict${touched ? ', the page touched' : ''}`, at('typed blank', 'mobile'), async t => {
    const which = t.holdAnswer(/ \/mt\/api\/which/);
    await t.fill(FIELD, 'qqq');
    await t.press('#btn-check');
    const first = await verdictPlace(t);
    t.ok(which.seen && first.late === 0 && first.y > 0 && first.end <= first.bar, 'phone: the verdict is above the bar, and the late line is not there yet', first);
    if (touched) await t.press(RESULT, {scroll: false});
    await which.go();
    const then = await verdictPlace(t);
    t.ok(then.late > 0, 'phone: the late line has come', then);
    if (touched) t.eq(then.y, first.y, 'phone: a page the person has touched is not scrolled for a late line');
    else t.ok(then.end <= then.bar, 'phone: a line that comes late above the verdict leaves it above the bar', then);
  });

/* ---------------- what is studied */
for (const scene of ['level 2', 'app/level 2'])
  page('study: ' + scene, at(scene, scene === 'level 2' ? 'desk' : 'phone'), async t => {
    const r = await cur(t);
    t.ok(r.unit !== 'gatto' && r.kind !== 'review', scene + ': the reviews due at level 1 are not shown', [r.kind, r.unit]);
    t.lacks(await t.text('#study-counts'), 'review', scene + ': nor counted at the top');
    await t.post('/words/api/settings', {code: 'it', gloss: 'en', changes: {study_choice: null}});
    await t.open('/words/it-en/study');
    t.has(await t.text('#study-counts'), 'review', scene + ': the whole pair counts them');
  });

/* ---------------- Persian, Japanese */
const TL = S + '.ex-said.ex-card-transliteration';
page('study: a Persian sentence read', at('fa new'), async t => {
  const r = await cur(t);
  t.eq([r.form, r.direction], [1, 'production'], 'Persian: a new word is a bank cloze');
  t.eq(await t.text(TL), '___ man dar xāne xāb ast.', 'the Persian sentence\'s transliteration under it, the blank a gap');
  t.lacks(await t.text(TL), /sag|kon/, 'the line never says the answer');
  t.eq(await style(t, TL, 'direction'), 'ltr', 'the transliteration reads left to right');
  await t.press(S + '.ex-translit-switch');
  t.eq(await t.shown(TL), false, 'Hide transliterations hides it');
  await t.press(S + '.ex-translit-switch');
  t.eq(await t.shown(TL), true, 'and Show transliterations brings it back');
  // a harder word: marked in its right-to-left run, its meaning on a click
  t.eq([await t.text(S + '.wd-help'), await style(t, S + '.wd-help', 'direction')], ['خواب', 'rtl'], 'Persian: the harder word is marked inside its right-to-left run');
  await t.press(S + '.wd-help');
  t.eq(await t.text(S + '.wd-help-says'), 'خواب — sleep', 'a click shows its meaning');
  await t.see(() => document.querySelector('#study-stage .wd-help').focus());
  await t.key('Enter');
  t.eq([await t.shown(S + '.wd-help-says'), await t.shown(RESULT)], [false, false], 'Enter on it hides the meaning again and checks nothing');
});
for (const [where, form] of [['computer', 'desk'], ['mobile', 'mobile']])
  page(`study: the Persian blank in its sentence, ${where}`, at('fa blank', form), async t => {
    t.eq([(await cur(t)).unit, (await cur(t)).form], ['سگ', 1], where + ': the Persian bank cloze');
    t.eq(await t.text(S + '.ex-kicker'), 'Choose the missing word', where + ': it says what it asks');
    const blank = await rect(t, S + '.ex-blank'), run = await t.see(() => { const b = document.querySelector('#study-stage .ex-fill [data-tl-kind]').getClientRects()[0]; return {x: b.x, y: b.y, w: b.width, h: b.height}; });
    t.ok(blank.y < run.y + run.h && run.y < blank.y + blank.h, where + ': the blank is on the sentence\'s first line', [blank, run]);
    t.ok(blank.x >= run.x + run.w - 2, where + ': at its right end, where a Persian sentence starts', [blank, run]);
    t.has(await t.text(TL), /^___ /, where + ': as the transliteration puts the gap first');
    t.eq(await style(t, S + '.ex-blank', 'content', '::after'), 'none', where + ': the one blank shows no slot letter');
  });
for (const [where, scene, form] of [['computer', 'fa meaning', 'desk'], ['mobile', 'fa meaning', 'mobile'], ['app', 'app/fa meaning', 'phone']])
  page(`study: a Persian word's meaning typed, ${where}`, at(scene, form), async t => {
    t.eq([(await cur(t)).unit, (await cur(t)).form], ['گربه', 6], where + ': the Persian word\'s meaning, typed');
    t.eq(await t.text(S + '.ex-kicker'), 'Type the meaning', where + ': the exercise says what it asks');
    t.eq(await t.text(S + '.ex-prompt .seg-colour'), 'گربه', where + ': the asked word in colour');
    t.eq(await t.see(s => { const i = document.querySelector(s); return [i.lang, i.dir, getComputedStyle(i).direction]; }, FIELD), ['en', 'ltr', 'ltr'], where + ': the field is English, left to right, though the sentence\'s language is Persian');
    t.eq(await t.see(() => [...document.querySelectorAll('#study-stage .footnotes li')].map(e => [getComputedStyle(e).listStyleType, getComputedStyle(e).textAlign])), [['none', 'start']], where + ': the one Note, unnumbered and flush to the start');
    if (where === 'computer') return;
    const fb = await rect(t, FIELD), lb = await rect(t, S + '.ex-fill-typed'), mk = await rect(t, S + '.fnref');
    t.ok(fb.h >= 47.5 && fb.w >= lb.w / 2 - 1, where + ': the field is 48 px high and half the line wide', [fb, lb.w]);
    t.ok(mk.h >= 43.5 && mk.w >= 43.5, where + ': the footnote\'s mark is a finger\'s target', mk);
    const info = await rect(t, '#btn-origin'), add = await rect(t, '.dk-answerbar [data-wd-add]'), check = await rect(t, '#btn-check');
    t.eq(await t.text('.dk-answerbar [data-wd-add]'), '+ Add a word', where + ': + Add a word says what it adds');
    t.ok(Math.abs(info.y - add.y) < 1 && Math.abs(info.w - add.w) < 1.5 && add.w >= 150, where + ': ⓘ and + Add a word share a row in two equal cells', [info, add]);
    t.ok(check.y > info.y + info.h - 1, where + ': Check is under them, at the foot', [check, info]);
    await t.press('#btn-check');
    t.eq(await t.text('.wd-toast'), 'Type your answer first.', where + ': "Type your answer first."');
    t.eq(await under(t, '.wd-toast'), [], where + ': "Type your answer first." covers no button of the bar');
    await t.see(() => { window.__u1 = ParsehActivity.local('Building the practice pack'); });
    await t.settle();
    t.ok(await t.shown('#parseh-activity .pa-pill'), where + ': the Working pill is there');
    t.eq(await under(t, '#parseh-activity .pa-pill'), [], where + ': the Working pill covers no button of the bar');
    await t.see(() => window.__u1.end(true));
    await t.see(s => document.querySelector(s).focus(), FIELD);
    const {w, h} = t.size;
    await t.resize(w, 360);
    t.eq([await t.shown('#btn-origin'), await t.shown('.dk-answerbar [data-wd-add]'), await t.shown('#btn-check')], [false, false, true], where + ': with the keyboard up, ⓘ and + Add a word fold away and Check stays');
    await t.resize(w, h);
    await t.blur();
    t.ok(await t.shown('#btn-origin'), where + ': the keyboard down, the top row is back');
    await t.fill(FIELD, 'xyz.');
    const before = await rect(t, '#btn-check');
    await t.press('#btn-check');
    await verdict(t, /^Not quite\./, where + ': a wrong meaning: Not quite');
    const bar = await rect(t, '.dk-answerbar'), nx = await rect(t, '#btn-next');
    const ov = await t.see(() => { const b = document.querySelector('#btn-override'), g = document.createRange(); g.selectNodeContents(b); const x = g.getBoundingClientRect(), o = b.getBoundingClientRect(); return {w: o.width, left: x.left - o.left, right: o.right - x.right}; });
    t.ok(ov.w >= bar.w - 40 && ov.left >= 12 && ov.right >= 12, where + ': "I was right" is a whole row, its text clear of its edges', [ov, bar.w]);
    t.ok(Math.abs(nx.x - before.x) < 1 && Math.abs(nx.y - before.y) < 1 && Math.abs(nx.w - before.w) < 1, where + ': Next is where Check was', [before, nx]);
    t.eq(await t.sideways(), 0, where + ': nothing sideways');
    await t.see(() => { document.querySelector('#study-counts').textContent = '12 reviews · 3 learning · 4 added by you · 10 new'; });
    t.eq(await t.see(() => { const x = document.querySelector('#study-name'); return x.scrollWidth <= x.clientWidth; }), true, where + ': the title is not cut');
    t.eq(await t.sideways(), 0, where + ': and nothing goes sideways');
  });
page('study: a Japanese sentence read, on a phone', at('ja bank cloze', 'mobile'), async t => {
  const HELP = S + '.wd-help';
  t.eq((await cur(t)).form, 1, 'Japanese, a bank cloze');
  t.has(await t.text(S + '.ex-said-reading'), /^＿＿ ?は にわ で/, 'the Japanese sentence\'s kana under it, a gap at the blank');
  t.lacks(await t.text(S + '.ex-said-reading'), 'いぬ', 'the kana never say the answer');
  t.eq(await t.sideways(), 0, 'Japanese at 390px: nothing sideways');
  t.eq(await t.texts(HELP), ['庭'], 'Japanese: the harder word 庭 is marked in the sentence');
  const over = await t.see(() => { const h = document.querySelector('#study-stage .wd-help').getBoundingClientRect(); return [...document.querySelectorAll('#study-stage .wd-w')].map(w => w.getBoundingClientRect()).filter(r => r.top < h.bottom && h.top < r.bottom && r.left < h.right - 0.5 && h.left < r.right - 0.5).length; });
  t.ok((await rect(t, HELP)).h >= 47.5 && over === 0, 'its tap area is 48 px tall and takes no neighbour\'s', [await rect(t, HELP), over]);
  t.eq(await t.shown(S + '.wd-help-says'), false, 'its meaning waits for a tap');
  await t.press(HELP);
  t.eq([await t.text(S + '.wd-help-says'), await t.attr(HELP, 'aria-expanded')], ['庭 — garden', 'true'], 'a tap shows its meaning under the sentence');
  t.eq(await t.see(() => document.querySelector('#study-stage .exercise').dataset.hintUsed || ''), '', 'and it is no hint for the word asked');
  t.eq([await t.shown('#btn-check'), await t.shown(RESULT)], [true, false], 'nor an answer');
  await t.press(HELP);
  t.eq(await t.shown(S + '.wd-help-says'), false, 'a second tap hides it');
});
page('study: a Japanese sentence built, on a phone', at('ja build', 'mobile'), async t => {
  t.eq([(await cur(t)).form, (await cur(t)).answer], [3, '犬は庭で寝ています。'], 'Japanese: build the sentence');
  t.eq((await t.texts(S + '.ex-sequence .ex-item > span')).sort(), ['ています。', 'で', 'は', '寝', '庭', '犬'].sort(), 'its pieces are the sentence cut as its corpus was, rejoined with nothing between them');
  t.eq(await t.sideways(), 0, 'the sentence to build at 390px: nothing sideways');
});

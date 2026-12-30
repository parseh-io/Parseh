// SPDX-License-Identifier: GPL-3.0-or-later
/* EXERCISES WITH PICTURES (lib/words.js): each picture is of the meaning taught, never of the word's spelling; once answered every word on them opens. */
import { page } from '../stage.mjs';
import { current } from '../../lib/words_answer.mjs';
import { theme } from '../../lib/words_read.mjs';

const at = (scene, form = 'desk') => ({scene, form, open: true});
const S = '#study-stage ', CHECK = '#btn-check', RESULT = '#study-result', FORMS = [['desk', ''], ['phone', 'app/']];
const FAR = [30385, 36759], FULL = [4688, 5455, 26176, 31190], FEATHER = [5545, 7208], WRONG = [20099, 5376, 5367, 9839, 16129, 27093];
const WANT = {'دور': FAR, 'پر|full': FULL, 'پر|feather': FEATHER, 'پر': FULL, 'خانه': [100], 'کتاب': [101]}, ALL = [...FAR, ...FULL, 100, 101];
const drawn = t => t.see(() => [...document.querySelectorAll('#study-stage img')].map(i => [+(i.getAttribute('src').match(/(\d+)\.png/) || [])[1], i.complete && i.naturalWidth > 0]));

for (const [form, a] of FORMS) {
  for (const [ty, units] of [['picture_word', ['دور', 'پر|full', 'پر|feather']], ['picture_choice', ['خانه', 'کتاب']], ['picture_name', ['خانه', 'کتاب']]])
    for (const u of units) page(`pictures: ${ty} of ${u}, ${form}`, at(`words-pictures/${a}${ty} ${u}`, form), async t => {
      const n = `${ty}, ${u}, ${form}: `, p = await drawn(t), ids = p.map(x => x[0]), answer = /^\d+$/.test(String(t.notes.answer)) ? +t.notes.answer : null, want = WANT[u];
      t.eq(p.filter(x => !x[1]), [], n + 'every picture is there');
      if (answer === null) t.eq([ids.length > 0, ids.filter(i => !want.includes(i))], [true, []], n + 'the picture is of the meaning');
      else t.eq([want.includes(answer) && ids.includes(answer), ids.length > 1, ids.filter(i => i !== answer && (want.includes(i) || !ALL.includes(i)))], [true, true, []], n + 'one is of the meaning, the others of other words\' meanings');
      t.eq([...ids].sort(), [...(await current(t)).markdown.matchAll(/arasaac-(\d+)\.png/g)].map(m => +m[1]).sort(), n + 'the page draws the exercise\'s pictures, all of them and each once');
      if (u === units[0]) t.eq(await t.later('never'), [], n + 'a word with no picture of its meaning is never asked with one');
    });
  page('pictures: words matched with pictures, ' + form, at(`words-pictures/${a}match`, form), async t => {
    const r = await current(t), ids = (await drawn(t)).map(x => x[0]);
    t.eq([r.form, ids.length >= 3, new Set(ids).size === ids.length, ids.filter(i => WRONG.includes(i) || FEATHER.includes(i))], [10, true, true, []], form + ': three pictures or more, none twice, none of another meaning');
    const rows = [...r.markdown.matchAll(/^- (.*?) => !\[picture \d+\]\(images\/arasaac-(\d+)\.png\)/gm)].map(m => [m[1].replace(/\[|\]|\{[^}]*\}/g, '').trim(), +m[2]]);
    t.eq([rows.filter(([w, p]) => !(WANT[w] || []).includes(p)), rows.some(([w]) => w === 'دور' || w === 'پر')], [[], true], form + ': each word with a picture of its own meaning');
  });
  page('pictures: a word of two meanings, on its page, ' + form, at(`words-pictures/${a}a word's page`, form), async t => {
    const by = await t.see(() => [...document.querySelectorAll('[data-wd-dl-pics]')].map(x => [x.dataset.wdDlPics, [...x.querySelectorAll('img')].map(i => +i.dataset.pid)])), of = m => (by.find(b => b[0] === m) || [0, []])[1];
    t.eq([of('full').length > 0, of('full').filter(i => !FULL.includes(i)), of('feather').length > 0, of('feather').filter(i => !FEATHER.includes(i))], [true, [], true, []], form + ': each meaning has its own pictures beside it');
    t.eq(await t.see(() => { const i = document.querySelector('.wd-dl-pic'); return [i.getBoundingClientRect().width <= 50, i.complete && i.naturalWidth > 0]; }), [true, true], form + ': small, and there');
    t.eq([await t.count('[data-wd-dicts-pics-credit]'), /Sergio Palao.*ARASAAC/.test(await t.text('[data-wd-dicts-pics-credit]')), await t.sideways()], [1, true, 0], form + ': credited once');
    await theme(t, 'dark');
    t.ok((await t.see(() => getComputedStyle(document.body).backgroundColor.match(/\d+/g).slice(0, 3).map(Number))).every(x => x < 100), form + ': the page has a dark look too', 0);
    await t.open('/words/fa-en/word/%D8%A8%D8%AE%D8%B4');
    t.eq([await t.count('[data-wd-dicts]'), await t.count('[data-wd-dl-pics], [data-wd-dicts-pics-credit]')], [1, 0], form + ': a word with no picture of its meaning has none, and no credit');
  });
}

/* a computer's page is dark when the computer is, the app's when its own setting says so */
const paper = t => t.see(() => getComputedStyle(document.body).backgroundColor.match(/\d+/g).slice(0, 3).map(Number)), PAGE = 'words-pictures/a word\'s page';
page('pictures: a word\'s page on a dark computer', {...at(PAGE), dark: true}, async t => t.all(await paper(t), x => x < 100, 'the page is dark'));
page('pictures: a word\'s page on a light computer', at(PAGE), async t => t.all(await paper(t), x => x > 150, 'the page is light'));
page('pictures: a word\'s page in the app, by its setting', at(PAGE.replace('/', '/app/'), 'phone'), async t => {
  for (const [v, is] of [['dark', x => x < 100], ['light', x => x > 150]]) {
    await t.post('/__prefs', {settings: {parseh_theme: {v, at: Date.parse('2026-01-15T12:00:00Z') / 1000 + (v === 'light' ? 60 : 0)}}});
    await t.reload();
    t.all(await paper(t), is, 'set to ' + v + ', the page is ' + v);
  }
});

/* ---------------- once answered, the words open */
const CLOUD = '[data-wd-cloud]', PIC = S + '[data-wd-pic]', OPEN = '[data-wd-pic][data-wd-asked-open]', MEAN = {'fa-en': ['داخل', 'inside', 'غلط'], 'es-en': ['mama', 'meaning 1', 'zzz']};
const looks = async (t, n) => t.eq([...new Set((await t.see(s => [...document.querySelectorAll(s)].map(x => [x.classList.contains('wd-w-open'), x.getAttribute('role'), x.getAttribute('tabindex')].join()), OPEN)))], ['true,button,0'], n + 'the words look like ones that open, and the keyboard reaches them');
for (const [form, a] of FORMS) for (const p of ['fa-en', 'es-en']) {
  const [w, mean, miss] = MEAN[p], n = `${p}, ${form}: `, scene = x => at(`words-picture/${a}${p} ${x}`, form);
  // pressed, a word opens: its word, its meanings, all it says -- on the screen; then closed again
  const opens = async (t, s, name) => {
    await t.press(s);
    const e = CLOUD + ' [data-wd-entry]', b = await t.box(CLOUD), wide = await t.see(() => innerWidth);
    t.ok(b.left >= 0 && b.right <= wide + 0.5, name + ' opens on the screen', b);
    return [await t.count(e) ? (await t.text(e + ' .wd-cloud-word')).trim() : '', await t.texts(CLOUD + ' [data-wd-entry]:not([data-wd-dict-entry]) .wd-cloud-means li'), (await t.text(CLOUD)).replace(/\s+/g, ' ').trim()];
  };
  const close = async (t, name) => { if (a) await t.back(); else await t.key('Escape'); t.eq(await t.count(CLOUD), 0, `${name}: ${a ? 'Android\'s back' : 'Escape'} closes it`); };
  page('pictures: which picture, ' + n, scene('choice'), async t => {
    const ASKED = S + '.ex-prompt [data-wd-asked]';
    t.eq([(await current(t)).word.head, await t.count(ASKED), await t.count(PIC + '[data-wd-asked-open]')], [w, 1, 0], n + 'before the answer nothing opens');
    t.eq((await opens(t, ASKED, n + 'the word asked'))[2], 'This is the word the exercise asks: it opens after the answer.', n + 'pressed, the word says when it will');
    await close(t, n + 'before the answer');
    await t.press(S + '.ex-option[data-correct="0"]');
    await t.press(CHECK);
    await looks(t, n + 'which picture: ');
    const got = await opens(t, S + '.ex-prompt [data-wd-asked-open]', n + 'the word answered');
    t.eq([got[0], got[1].includes(mean), /From the practice pack/.test(got[2])], [w, true, true], n + 'answered, it opens the pack\'s entry');
    if (p === 'fa-en') {
      const MORE = CLOUD + ' [data-wd-more]';
      t.eq([await t.count(MORE + ' [data-wd-dict-entry]') > 0, /inside, within/.test(await t.text(MORE)), (await t.texts(MORE + ' [data-wd-pair]')).map(x => x.includes(w))], [true, true, [true, true]], n + 'under it the dictionary\'s, and two sentences somebody translated');
      t.eq(await t.see(() => { const c = document.querySelector('[data-wd-cloud]'), e = c.querySelector('[data-wd-entry]:not([data-wd-dict-entry])'), m = c.querySelector('[data-wd-more]'); return !!(e.compareDocumentPosition(m) & 4) && !m.contains(e); }), true, n + 'in that order');
    }
    await close(t, n + 'after the answer');
  });
  page('pictures: which word, ' + n, scene('name'), async t => {
    const r = await current(t), WRONG1 = S + '.ex-option[data-correct="0"]', RIGHT = S + '.ex-option[data-correct="1"]', chosen = () => t.texts(S + '.ex-option.selected');
    t.eq([r.after.words.length, await t.count(PIC)], [4, 0], n + 'four words to choose from, which do not open yet');
    const other = (await t.text(WRONG1)).trim();
    await t.press(WRONG1);
    await t.press(CHECK);
    t.has(await t.text(RESULT), 'Not quite', n + 'a wrong one chosen');
    t.eq(await t.count(OPEN), 4, n + 'answered, all four open');
    const was = await chosen(), one = await opens(t, RIGHT + ' [data-wd-pic]', n + 'the right word');
    t.eq([one[0], one[1].includes(mean)], [w, true], n + 'the right one opens its entry');
    await close(t, n + 'the right word');
    const two = await opens(t, WRONG1 + ' [data-wd-pic]', n + 'another word');
    t.eq([two[0], two[1].length > 0, two[1].includes(mean)], [other, true, false], n + 'another opens its own');
    await close(t, n + 'another word');
    const b = await t.box(RIGHT);
    await t.page.mouse.click(b.left + 3, b.top + 3);
    await t.settle();
    t.eq(await chosen(), was, n + 'and pressing an answer no longer changes it');
    if (a) return;
    for (const k of ['Enter', ' ']) {
      await t.see(s => document.querySelectorAll(s)[1].focus(), PIC);
      await t.key(k);
      t.eq(await t.count(CLOUD + ' [data-wd-entry]') > 0, true, `${n}${k === ' ' ? 'Space' : k} opens the word the keyboard is on`);
      if (k === ' ') t.eq(await t.see(s => getComputedStyle(document.querySelectorAll(s)[1]).outlineStyle, PIC), 'solid', n + 'which has a ring around it');
      await t.key('Escape');
    }
  });
  page('pictures: the word typed for a picture, ' + n, scene('typed'), async t => {
    t.eq(await t.count(PIC), 0, n + 'typed: nothing opens before the answer');
    await t.fill(S + 'input.ex-typed-input', miss);
    await t.press(CHECK);
    t.has(await t.text(RESULT), 'Not quite', n + 'typed: a miss');
    const got = await opens(t, RESULT + ' [data-wd-answer][data-wd-pic]', n + 'the answer');
    t.eq([got[0], got[1].includes(mean)], [w, true], n + 'the answer said under it opens');
    await close(t, n + 'the answer');
    t.eq((await opens(t, S + '.ex-typed[data-wd-pic]', n + 'the field'))[0], w, n + 'and so does the field');
  });
  page('pictures: a card with a picture, ' + n, scene('card'), async t => {
    t.eq(await t.count(PIC), 0, n + 'a card: nothing opens before it is turned');
    await t.press('#btn-show');
    const got = await opens(t, S + '.ex-card-back [data-wd-pic]', n + 'the back');
    t.eq([got[0], got[1].includes(mean), await t.shown(S + '.ex-card-back')], [w, true, true], n + 'its back opens the word, and stays turned');
  });
  page('pictures: a match with pictures, ' + n, scene('match'), async t => {
    const rows = (await current(t)).match.rows, wrong = [];
    t.eq(await t.count(PIC), 0, n + 'a match: nothing opens before the answer');
    for (const i of rows.keys()) { await t.press(`${S}.ex-match-drop[data-answer="p${i}"]`); await t.press(`${S}.ex-cloud .ex-cloud-pick[data-pick="p${i}"]`); }
    await t.press(CHECK);
    t.eq(await t.count(OPEN), rows.length, n + 'a match: once answered every word opens');
    for (const [i, row] of rows.entries()) { const got = await opens(t, `${S}.ex-item[data-item="p${i}"] [data-wd-pic]`, `${n}word ${i + 1} of the match`); if (got[0] !== row.head || !got[1].includes(row.meaning)) wrong.push([row.head, got]); await t.key('Escape'); }
    t.eq(wrong, [], n + 'a match: each its own entry');
  });
}

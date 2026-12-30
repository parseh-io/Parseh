// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LINE IN OUR LETTERS UNDER AN ARABIC SENTENCE (lib/words.js, lib/wordline.py), on a computer, in a narrow window and on a
   narrow phone: a verb whose person nothing says and a name nobody knows are guesses, each with its sheet; once a visit
   the page says why.  On a phone and a tablet: page/words-line.mjs. */
import { page } from '../stage.mjs';
import { lineControls } from '../../lib/words_line_geom.mjs';

const LINE = '#study-stage .ex-card-transliteration', NOTE = '#study-stage [data-wd-line-note]', POP = '.wd-line-pop';
const sheet = async (t, word) => { await t.see(([l, w]) => { document.querySelectorAll('[data-asked]').forEach(e => e.removeAttribute('data-asked')); [...document.querySelectorAll(l + ' .wd-lw-more')].find(e => e.textContent.includes(w)).setAttribute('data-asked', ''); }, [LINE, word]);
  if (t.size.mouse) await t.over('[data-asked]'); else await t.press('[data-asked]'); const said = (await t.text(POP) || '').replace(/\s+/g, ' '); await t.key('Escape'); if (t.size.mouse) { await t.page.mouse.move(1, 1); await t.settle(); } return said; };

for (const [form, scene, width] of [['desk', '', 1280], ['desk', '', 700], ['phone', '/the app', 320]]) for (const dark of [false, true])
  page(`Arabic line: ${width} px${dark ? ', dark' : ''}`, {scene: 'languages-arabic-line' + scene, form, open: true, dark}, async t => {
    if (width !== 1280) await t.resize(width, 800);
    t.eq(await t.see(l => { const src = [...document.querySelectorAll('#study-stage .exercise [lang="ar"]')].find(x => /[\u0600-\u06ff]/.test(x.textContent)); return [getComputedStyle(src).direction, getComputedStyle(document.querySelector(l)).direction]; }, LINE), ['rtl', 'ltr'], 'the sentence runs right to left, its line left to right');
    const g = (await t.texts(LINE + ' .wd-lw-guessed')).join(' ');
    t.has(g, 'katab', 'the verb is drawn as a guess'); t.has(g, 'karīmū', 'and so is the name');
    t.has(await t.text(NOTE), 'without its short vowels', 'under the line it says why');
    const n = await t.box(NOTE), c = await t.box('#study-stage .exercise'), l = await t.box(LINE);
    t.ok(n.w > 0 && n.left >= c.left - .5 && n.right <= c.right + .5 && n.top >= l.bottom - 1, 'inside the card, after the line', [n, c, l]);
    t.ok(await t.sideways() <= 0, 'nothing is wider than the screen', await t.sideways());
    t.eq(await t.see(l => [...document.querySelectorAll(l + ' .wd-lw')].filter(w => w.getClientRects().length > 1).map(w => w.textContent), LINE), [], 'no word of the line is broken in two');
    await t.bring(NOTE); await t.at(NOTE); t.ok(true, 'brought into sight, nothing lies over it');
    await t.see(() => scrollTo(0, 0)); await t.settle();
    t.eq((await lineControls(t.page)).why, [], 'the line\'s controls are one group, the label whole');
    const verb = await sheet(t, 'katab');
    t.has(verb, 'A guess: nothing in the sentence says which person', 'the verb\'s sheet says what is guessed'); t.has(verb, 'Also read', 'that there are others'); t.has(verb, 'katabat', 'and which');
    t.has(await sheet(t, 'karīmū'), 'A guess: a name, read from its letters', 'the name\'s says how it was read');
    await t.reload();
    t.eq([await t.count(LINE), await t.shown(NOTE)], [1, false], 'the next exercise of the visit does not say it again');
  });
page('Arabic line: made with the analyzer', {scene: 'languages-arabic-line/chosen', open: true}, async t => {
  t.eq([await t.count(LINE), await t.count(NOTE)], [1, 0], 'nothing is said of a line that is no guess');
  t.has(await sheet(t, 'ṭawīla'), 'ṭawīlatun', 'and a word\'s sheet has its full form');
});

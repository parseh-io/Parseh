// SPDX-License-Identifier: GPL-3.0-or-later
/* THE ⚙ SHEET ON EVERY PAGE OF THE APP MODE, THE CONTENTS, EXPLAIN THE BUTTONS (docs/app-ui.md part one, the owner's decisions 1 and 5).
   The sheet is opened by a finger in each of the device's seven forms; a check is a rule over the pages of its group and the
   forms, as in app-pages.mjs. */
import { page, APP_FORMS } from '../stage.mjs';
import { look, nameless, insets, notch, GROUPS, ABSENT, OPENED, book, goTo } from './app-looks.mjs';

const REFUSED = [/\/timings\.json$/, /__add\/book\?book=$/, ABSENT];
const GEAR = '.dk-bar-gear';
const open = t => t.see(() => [...document.querySelectorAll('.pg-panel')].some(e => !e.hidden && e.getClientRects().length));
/* a kit sheet covers the bar: the ⚙ is asked for on the pages as they are, and while one edits */
const SHEETS = ['the exercise form', 'the deck\'s options', 'the reader, its contents'];

// (a list to choose from, a form to fill in: nothing to set there)
const NONE = /^(add |Settings|the prompt page$|the (hub|editor|Persian editor)$|a note's edit$)/;
for (const [group, all] of Object.entries(GROUPS)) page(`the ⚙ sheet: ${group}`, {scene: 'app', form: 'phone', refusals: REFUSED}, async t => {
  const b = book(), names = all.filter(n => !SHEETS.includes(n) && !(OPENED[n] || [])[1]);
  const without = new Set();
  for (const name of names) {
    await t.turn('phone');
    await notch(t);
    await goTo(t, name);
    for (const form of APP_FORMS) {
      const at = `${form}, ${name}`;
      await t.turn(form);
      await notch(t);
      await t.settle();
      if (!await t.see(s => { const g = document.querySelector(s); return !!g && g.getClientRects().length > 0; }, GEAR)) { without.add(name); continue; }
      await t.press(GEAR);
      const d = await look(t, 'dialog'), g = await look(t, 'gear'), ax = await nameless(t), edges = await look(t, 'edges', insets(t));
      b.is('it is a named dialog with the focus in it', at, d && d.name && d.focusIn, d);
      b.is('it stands at the right, and at the foot of a narrow page', at, g && g.place, g);
      b.is('its last row is Explain the buttons, beside the guide', at, g && g.explain, g);
      b.add('with it open every control has a name', at, ax.out, ax.of);
      b.add('its controls are clear of the notch and of the gesture bar', at, edges.out, edges.of);
      await t.back();
      b.is('back closes it, and the page stays', at, !await open(t), 'still open');
    }
  }
  t.eq([...without], names.filter(n => NONE.test(n)), 'the pages with no ⚙');
  b.say(t);
});

for (const form of APP_FORMS) {
  page(`the contents of a book, ${form}`, {scene: 'app', form, refusals: REFUSED}, async t => {
    await t.open(t.notes.at['a reader (en)']);
    await t.press('#ab-toc');
    t.eq(await t.see(() => { const d = document.querySelector('.nc-dock'); return [document.querySelector('#tocwrap').hidden, d ? getComputedStyle(d).display : 'absent']; }), [false, 'none'], 'the play controls are gone while the contents is open');
    const s = await look(t, 'beside', '#tocpanel');
    t.eq(s.under, [], 'no line of the book is under it (a narrow page has it over the whole width)');
    t.ok(s.of > 0, 'lines were looked at', s);
    t.eq([await t.see(() => ParsehPage.onBack()), await t.settle(), await t.see(() => [document.querySelector('#tocwrap').hidden, document.activeElement.id])].filter(x => x !== undefined), [true, [true, 'ab-toc']], 'back closes it, and the focus goes back to ☰');
  });

  page(`explain the buttons, ${form}`, {scene: 'app', form, refusals: REFUSED}, async t => {
    await t.open(t.notes.at['a reader (fa)']);
    await t.press(GEAR);
    t.eq((await look(t, 'beside', '.pg-panel')).under, [], 'no line of the book is under the ⚙ sheet');
    await t.press('.pg-panel .pg-explain');
    await t.move(1000);
    t.eq(await t.see(() => { const b = document.querySelector('.dk-band.pg-explain-band'), h = document.querySelector('header'); if (!b) return 'no band';
      return [ParsehExplain.on(), document.querySelector('.pg-panel').hidden, Math.abs(b.getBoundingClientRect().top - h.getBoundingClientRect().bottom) <= 1, getComputedStyle(b).direction, b.lastElementChild.textContent.trim()]; }),
    [true, true, true, 'ltr', 'Done ✓'], 'the sheet closes and the mode is on, under a band below the bar that ends with Done ✓');
    t.ok(await t.see(() => { scrollTo(0, 0); const b = document.querySelector('.dk-band.pg-explain-band').getBoundingClientRect(), first = [...document.querySelectorAll('main h1, main h2, main p, main .pass')].find(e => e.getBoundingClientRect().height);
      return first && first.getBoundingClientRect().top >= b.bottom - 1; }), 'the page\'s first lines are below the band');
    await t.press('#ab-toc');
    t.eq(await t.see(() => [!!(document.querySelector('.px-tip') || {}).textContent, document.querySelector('#tocwrap').hidden]), [true, true], 'a tap on ☰ says what it does, and the contents stays shut');
    t.eq([await t.see(() => ParsehPage.onBack()), await t.settle(), await t.see(() => [ParsehExplain.on(), !!document.querySelector('.dk-band.pg-explain-band')])].filter(x => x !== undefined), [true, [false, false]], 'back ends the mode and takes the band away');
  });
}

page('studying: every button of the answer can be tapped', {scene: 'app', form: 'phone', refusals: REFUSED}, async t => {
  for (const form of APP_FORMS) {
    await t.turn(form);
    await t.open(t.notes.at.studying);
    const m = await t.see(() => { const l = [...document.querySelectorAll('.dk-answerbar button')].filter(e => e.getClientRects().length);
      return [l.length > 0, l.filter(e => { const r = e.getBoundingClientRect(), at = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2); return !(at && (at === e || e.contains(at))); }).map(e => e.textContent.trim())]; });
    t.eq(m, [true, []], `${form}: nothing lies over one`);
  }
});

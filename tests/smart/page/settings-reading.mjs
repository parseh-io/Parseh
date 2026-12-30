// SPDX-License-Identifier: GPL-3.0-or-later
/* READING HELP DOES NOT MOVE UNDER A FINGER: "Glossing by Parseh" and the online dictionaries' switch stand at the top and fill
   after requests of their own; a language's card is shown only when both are in place, whichever answers last. */
import { page } from '../stage.mjs';

const top = t => t.see(() => { const c = document.querySelector('[data-lang-card="fa"]'), r = c && c.getBoundingClientRect(); return r && r.height > 0 && c.checkVisibility({visibilityProperty: true}) ? Math.round(r.top + scrollY) : null; });
for (const [scene, form, at] of [['device/every door', 'desk', '/settings/reading-help/'], ['device/every door', 'mobile', '/settings/reading-help/']]) for (const last of ['the glossing', 'the switch'])
  page(`${form}: a card stands still once it is seen, ${last} answering last`, {scene, form}, async t => {
    const gloss = t.holdAnswer(/GET \/settings\/api\/glossing/), online = t.holdAnswer(/GET \/dictionary\/api\/online/), [first, then] = last === 'the glossing' ? [online, gloss] : [gloss, online], tops = [];
    await t.open(at); const look = async () => { const y = await top(t); if (y !== null) tops.push(y); }; await look(); t.eq([gloss.seen > 0, online.seen > 0], [true, true], `${form}: both are asked for`);
    await first.go(); await look(); await t.move(300); await look(); await then.go(); await look(); await t.move(1000); await look();
    t.eq([tops.length > 0, new Set(tops).size, await t.count('[data-gloss-ladder] .gl-card, [data-gloss-ladder] .gl-none') > 0], [true, 1, true], `${form}: the Persian card, wherever it was first seen, is there at the end, and the glossing is filled in`);
  });

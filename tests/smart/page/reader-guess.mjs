// SPDX-License-Identifier: GPL-3.0-or-later
// «ESTIMATE TIMES» OVER TIMES THAT ARE REAL: refused in words for a person, with the box that answers it.  That a guess is laid
// where nothing is timed: fn/reader-reading.py.
import { page } from '../stage.mjs';
import { NO_SOUND } from '../scenes/reader-hands.mjs';

const READER = '/books/english/guess-en/reader/';

page('times estimated over one set by hand since the page was opened', {scene: 'reader/guess-en', open: true, refusals: [...[NO_SOUND].flat(), /400|409|500/]}, async t => {
  const times = () => t.see(async () => (await (await fetch('../timings.json', {cache: 'no-store'})).json()).subs);
  const key = await t.see(() => document.querySelector('.sub[data-key]').dataset.key);
  await t.press('#narr');
  await t.post(READER + '__save/subtimes.json', {[key]: {t0: 1, t1: 2.5}});
  await t.press('#nlist .nitem [data-x="spread"]');
  t.ok(await t.shown('#naskbox'), 'the page asks, though it did not know of the time');
  await t.press('#naskok');
  const said = await t.text('#naskerr');
  t.has(said, 'already has real times, set by hand or found by an alignment (1 of them: 1.1)', 'it says what is there, and where');
  t.lacks(said, '--', 'and no option of a terminal');
  t.ok(await t.shown('#naskforce'), 'the box that answers it is there');
  t.eq((await times())[key].src, 'manual', 'and the time set by hand is kept');
  await t.press('#naskforcebox');
  await t.press('#naskok');
  t.ok(!await t.shown('#naskbox'), 'with the box ticked it is done');
  t.eq(Object.values(await times()).map(x => x.src), ['spread', 'spread'], 'and the guess is over both');
});

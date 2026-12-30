// SPDX-License-Identifier: GPL-3.0-or-later
/* THE DAY AN EXERCISE IS DUE, WHEN THE CLOCKS CHANGE.  A page test cannot see it: every page there is in Greenwich, where a
   browser of its own is in Rome here, looked at at each hour in turn.  Three exercises answered before the clocks changed, two
   due at the hour a day begins on (04:00) and one at an instant. */
import { journey } from '../journey.mjs';

const DUE = {summer: '2026-11-02T04:00:00+02:00', winter: '2027-03-28T04:00:00+01:00', instant: '2026-11-02T03:00:00Z'};
journey('due days when the clocks change', {install: {harness: 'tests/decks_harness.py', args: ['parseh'], ready: 'READY'}}, async t => {
  const deck = (await t.post('/exercises/api/decks', {name: 'Due days', lang: 'fa'})).deck.path, id = {};
  await Deno.mkdir(`${t.srv.info.tmp}/exercises/${deck}/schedule`, {recursive: true});
  for (const [what, due] of Object.entries(DUE)) {
    id[what] = (await t.post(`/exercises/api/decks/${deck}/items`, {markdown: `:::exercise true-false\n- it is ${what} => true\n:::`})).item.id;
    await Deno.writeTextFile(`${t.srv.info.tmp}/exercises/${deck}/schedule/${id[what]}.json`, JSON.stringify({state: {state: 'review', due, interval: 13, ease: 2.5, reps: 3, lapses: 0, step: 0}, history: []}));
  }
  const rome = await t.page.context().browser().newContext({timezoneId: 'Europe/Rome'});
  for (const [what, now, says, listed, words] of [
    ['summer', '2026-11-01T15:00:00+01:00', 'due tomorrow', 0, 'answered in summer time for 2 November: tomorrow, the afternoon before'],
    ['summer', '2026-11-02T03:30:00+01:00', 'due in 30m', 0, 'half an hour before its day begins'],
    ['instant', '2026-11-02T03:30:00+01:00', 'due in 30m', 0, 'a due that is an instant is read as one'],
    ['summer', '2026-11-02T04:30:00+01:00', 'due now', 1, 'and due once its day has begun'],
    ['winter', '2027-03-27T10:00:00+01:00', 'due tomorrow', 0, 'the day before the clocks go forward, that day is still tomorrow'],
    ['winter', '2027-03-28T04:30:00+02:00', 'due now', 1, 'and on it, due once it has begun']]) {
    const p = await rome.newPage(), row = `.dk-row[data-id="${id[what]}"]`;
    await p.clock.setFixedTime(new Date(now));
    await p.goto(`${t.base}/exercises/deck/${deck}/`);
    const said = await p.locator(row + ' .dk-when').textContent();
    await p.locator('#browse-state').selectOption('due');
    t.eq([said, await p.locator(row).count()], [says, listed], words);
    await p.close();
  }
});

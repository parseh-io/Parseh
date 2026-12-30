// SPDX-License-Identifier: GPL-3.0-or-later
/* THE NAMES OF A BOOK'S LEVELS (lib/gear-reader.js) for a reader built before its record carried them.  The rule against
   Python's own, for languages somebody added too: page/reader-gear.mjs. */
import { fn, script } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

const ROWS = JSON.parse(Deno.readTextFileSync(`${ROOT}/lib/languages.json`));
const G = script('lib/gear-reader.js').ParsehGearReader;
fn('the names of a book\'s levels', t => {
  const OF_ITS_DAY = 'fa ar it ja fr de tr en hi es zh'.split(' ');
  const table = c => ROWS[c].passes.map(p => { const {name: _n, title: _t, ...bare} = p, d = G.levelDefault({code: c, passes: []}, bare); return [p.key, d.name, d.title]; });
  t.eq(OF_ITS_DAY.map(table), OF_ITS_DAY.map(c => ROWS[c].passes.map(p => [p.key, p.name, p.title])), 'a reader that carries no names is given the registry\'s, name and sentence, in the eleven languages of its day');
  t.all(Object.keys(ROWS).filter(k => !k.startsWith('_')).flatMap(c => ROWS[c].passes), p => [...p.name].length <= G.NAME_MAX && !/\d/.test(p.name + p.title), 'each fits its button and says no number');
  t.eq(G.levelDefault({code: 'fa'}, {key: 'vocal', name: 'Mine', title: 'my sentence'}), {name: 'Mine', title: 'my sentence'}, 'one that names its levels is believed');
});

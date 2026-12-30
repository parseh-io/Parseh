// SPDX-License-Identifier: GPL-3.0-or-later
/* WHICH WORDS OF THE MACHINE'S SENTENCE ARE THE CHUNK'S, BY MEANING (lib/mt.js align): real cases, frozen in tests/fixtures/align/cases.json (the
   model's own sentence, the chunk's own translation, the dictionary's answer), each with what the mark must or must not be; and the synonyms, which
   are weaker evidence than the word itself. */
import { fn, script } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

const CASES = JSON.parse(Deno.readTextFileSync(`${ROOT}/tests/fixtures/align/cases.json`)).cases;

fn('the chunk\'s words marked in the sentence, by meaning', t => {
  const M = script('lib/mt.js').ParsehMT;
  for (const c of CASES) {
    const s = M.align(c.target, c.probe, c.words, 'en'), text = s ? s.text : undefined, exp = c.expect, name = `[${c.lang}] ${c.why}`;
    if ('text' in exp) t.eq(text ?? null, exp.text, name);
    if ('contains' in exp) t.has(text ?? '', exp.contains, name);
    for (const no of exp.not || []) t.ok(!(text && text.includes(no)), `${name}: not ${no}`, text);
    if (s) t.eq(M.marked(c.target, s).filter(x => x.here).map(x => x.text).join(' … '), text, `${name}: the marked pieces are the text the line names`);
  }
  t.eq(M.align('Did you feed the dog this morning?', 'this morning', 0.1)?.text, 'morning?', "a number where the words go, an old caller's place, is not read as a place");
});

/* The table as lib/getsyn.py writes it, with the words asked here: `lord` for master, `living` for populate, `aid` for help. */
const TABLE = {stem: 2, synonyms: {begin: ['start'], start: ['begin'], master: ['lord'], lord: ['master'], populat: ['live'], live: ['populat'], help: ['aid'], aid: ['help']}};
const withTable = async () => {
  const asked = [];
  const W = script('lib/mt.js', {fetch: async url => { asked.push(url);
    return {ok: true, json: async () => /synonyms/.test(url) ? TABLE : {translator: {provider: 'x', runs: 'server', from: 'fa', to: 'en'}}}; }});
  await W.ParsehMT.has('fa', 'en');
  for (let i = 0; i < 9; i++) await null;
  return {M: W.ParsehMT, asked};
};
const word = (...hits) => [{word: 'x', hits: hits.map(([headword, sense]) => ({headword, senses: [sense]}))}];

fn('synonyms: weaker than the word itself', async t => {
  const {M, asked} = await withTable();
  t.eq([asked.filter(u => /synonyms\.en\.json$/.test(u)).length, M._syn.begin], [1, ['start']], 'the table comes by itself as soon as a translator is there, before any translation is asked');
  t.eq(['populate', 'living', 'helped', 'masters'].map(w => M._stem(w, true)), ['populat', 'live', 'help', 'master'], 'the words of this test are keyed as the page keys them');
  t.eq(M.align('The lord is here.', 'the master', word(['x', 'master']), 'en')?.text, 'lord', 'a synonym alone marks its word');
  const s = M.align('And the lord of the lord, the lord of the lord, the lord of the lord, the lord of the lord.', 'the master', word(['x', 'master']), 'en');
  t.ok(!s || s.ranges.length <= 3, 'a repeated synonym does not chain every repeat into one mark', s && s.ranges);
  const r = M.align('there was a baker living in a small town.', 'a small village', word(['pueblo', 'town, village'], ['poblar', 'to populate']), 'en');
  t.ok(r && !r.text.includes('living'), "a second, unrelated hit's synonym does not mark a word the chunk never meant", r && r.text);
  t.eq(M.align('We asked for aid, and they helped us at once.', 'help', word(['x', 'help']), 'en')?.text, 'helped', 'the word itself wins over a synonym of it earlier in the line');
});

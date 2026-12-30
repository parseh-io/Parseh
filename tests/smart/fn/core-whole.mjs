// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PAGES' OWN COPIES OF TWO RULES: the line of words (lib/wordline.js) and the English stem (lib/mt.js), each asked what the Python one
   is asked, on the same fixture (core-whole-words.py, core-whole-fetched.py); and the scripts no page test draws, read. */
import { fn, script } from '../fn.mjs';
import { ROOT } from '../stage.mjs';

const read = f => Deno.readTextFileSync(`${ROOT}/${f}`);
const F = JSON.parse(read('tests/fixtures/wordline.json')), LANGS = JSON.parse(read('lib/languages.json'));
const W = script('lib/wordline.js').ParsehWordline;
const tried = f => { try { return f(); } catch (e) { return e.code; } };
const plain = v => JSON.parse(JSON.stringify(v ?? null));

fn('the line of words, as the page reads it', t => {
  for (const c of F.parse) t.eq(plain(tried(() => W.parse(c.line))), c.error ?? c.words, 'wordline.js parses ' + JSON.stringify(c.line));
  for (const c of F.render) t.eq(tried(() => W.render(c.words)), c.error ?? c.line, 'wordline.js renders ' + JSON.stringify(c.words));
  for (const c of F.align) t.eq(plain(tried(() => W.align(c.fa, c.words))), c.error ?? c.spans, 'wordline.js aligns ' + JSON.stringify(c.fa));
});

fn('the line of words, checked in the page', t => {
  for (const c of F.check) {
    const r = W.check(c.fa, c.line, LANGS[c.lang], c.reading || '', !!c.reorders, c.door || 'book');
    t.eq([r.errors.map(x => x.code), r.warnings.map(x => x.code)], [c.errors, c.warnings], `wordline.js checks ${c.lang} ${JSON.stringify(c.line)}`);
  }
});

fn('the stem of an English word, as the page takes it', t => {
  const M = script('lib/mt.js').ParsehMT, S = JSON.parse(read('tests/fixtures/stems.json'));
  t.eq(Object.fromEntries(Object.keys(S.stems).map(w => [w, M._stem(w, true)])), S.stems, "lib/mt.js's stem on the words lib/getsyn.py's is asked");
  t.eq(plain(M._keyedNow(S.old)), S.now, 'and an old synonym table read the same way');
});

fn('the scripts are scripts', t => {
  for (const f of ['lib/parseh.js', 'lib/llm.js', 'lib/llmrow.js', 'lib/decomposition.js', 'lib/cardkit.js', 'youtube/lib/player.js', 'youtube/lib/tabcapture.js', 'markdown/app/static/app.js', 'markdown/app/static/decks.js'])
    t.eq(tried(() => { try { new Function(read(f)); return 'read'; } catch (e) { return String(e); } }), 'read', f + ' parses');
});

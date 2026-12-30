// SPDX-License-Identifier: GPL-3.0-or-later
/* THE PASS OF A PERSIAN PACK'S BUILD THAT KEEPS THE ANALYZER'S CHOICES, WITH THE REAL ANALYZER, where PARSEH_KEPT_MODELS names a
   folder that has it and the Persian dictionary (analysis/, dict/, as an install lays them): words-analyzer_real.py says what went
   wrong once, and why nothing by hand could see it.  What is not there is said and not tried.  (Parseh is not started.) */
import { journey } from '../journey.mjs';

const kept = Deno.env.get('PARSEH_KEPT_MODELS') || new URL('../../../', import.meta.url).pathname;
journey('words: the analyzer reads the spoken endings of a Persian pack', {run: ['tests/smart/journey/words-analyzer_real.py', kept, '{tree}']}, async t => {
  for (const c of t.said) t.ok(c.ok, c.name, c.seen);
  console.log(t.printed.trim());
});

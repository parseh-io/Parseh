// SPDX-License-Identifier: GPL-3.0-or-later
/* The models' stand-ins (models.py) held to the real programs, where PARSEH_KEPT_MODELS names a folder that has them
   (stt/, analysis/, glossmodel/, llm-scoring/, as an install lays them): models_real.py says how. */
import { journey } from '../journey.mjs';

const kept = Deno.env.get('PARSEH_KEPT_MODELS') || new URL('../../../', import.meta.url).pathname;
journey('models: each stand-in says what its real program says', {run: ['tests/smart/journey/models_real.py', kept, '{tree}']}, async t => {
  for (const c of t.said) t.ok(c.ok, c.name, c.seen);
  console.log(t.printed.trim());
});

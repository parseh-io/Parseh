// SPDX-License-Identifier: GPL-3.0-or-later
/* AN OLDER PARSEH'S DECK, REALLY BUILT AND STUDIED BY ITS CODE, UNDER THIS ONE (lib/wordown.py keep_words).  The steps:
   words-older_pack.py; the rules: fn/words-own-review.py.  (Parseh is not started.) */
import { journey } from '../journey.mjs';

journey('words: what was learned on a0.8.10 outlives its pack, built again or fetched', {run: ['tests/smart/journey/words-older_pack.py', '{tree}']}, async t => {
  if (!t.said.length) return t.notRun(t.printed.trim());      // a checkout without the tag: said, never green for it
  for (const c of t.said) t.ok(c.ok, c.name, c.seen);
});

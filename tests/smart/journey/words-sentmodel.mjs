// SPDX-License-Identifier: GPL-3.0-or-later
/* THE SENTENCE MODEL'S INSTALL WITH A REAL pip, IN A REAL ENVIRONMENT, AND ITS WORKER A REAL PROGRAM.  Nothing of PyTorch: two tiny
   packages of the same names and three made-up files (tests/sentmodelfake.py).  The steps: words-sentmodel_real.py; the rules of the
   install: fn/words-sentmodel.py.  (Parseh is not started.) */
import { journey } from '../journey.mjs';

journey('words: the sentence model installed by pip, and its program asked', {run: ['tests/smart/journey/words-sentmodel_real.py', '{tree}']}, async t => {
  for (const c of t.said) t.ok(c.ok, c.name, c.seen);
});

journey('words: without the sentence model a pack is what a0.8.4 built', {run: ['tests/smart/journey/words-sentmodel_before.py', '{tree}']}, async t => {
  if (!t.said.length) return t.notRun(t.printed.trim());      // a checkout without the tag: said, never green for it
  for (const c of t.said) t.ok(c.ok, c.name, c.seen);
});

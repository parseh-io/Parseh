// SPDX-License-Identifier: GPL-3.0-or-later
/* A BOOK BUILT FROM ITS CARD, AND HOW THE BUILD ENDS (lib/parseh.js buildBook, lib/bookbuild.py): build.sh speaks to a terminal as
   well, and a page says the same in words for somebody who has none.  The job: tests/test_book_build.py.  Scenes:
   scenes/studio-build-endings.py. */
import { page } from '../stage.mjs';

/* the card's button pressed, and every message said until the build has ended */
const build = async (t, over) => {
  await t.press('.card-build[data-build]', {settle: false});
  const said = [];
  for (let k = 0; k < 60 && !over.test(said.at(-1) || ''); k++) { const now = await t.see(() => { const e = document.querySelector('#parseh-toast'); return e && [e.textContent, e.classList.contains('err')]; }); if (now && said.at(-1) !== now[0]) { said.push(now[0]); t.fault = now[1]; } await t.move(400); }
  return said;
};
const TERMINAL = /\.\/\w|--force|NO LOG|NO HYPHENATION|Serve everything/;
const each = (t, said) => { t.ok(TERMINAL.test(t.notes.spoken.join('\n')) && said.length >= 4, 'the build speaks as to a terminal, and the page follows it line by line', said); t.eq(said.filter(x => TERMINAL.test(x)), [], 'nothing the page says is a command, or a terminal\'s word'); };

page('a build with no LaTeX on the computer', {scene: 'studio/build endings: no LaTeX', open: true}, async t => {
  const said = await build(t, /the build failed/);
  each(t, said);
  t.has(said.at(-1), /: the build failed — the PDF was not made -- LaTeX could not run: LuaLaTeX is not on this computer.*The reader is built all the same\. Parseh cannot install LaTeX from its pages yet\.$/, 'it ends saying that LaTeX is not there, what was made all the same, and that no page can install it');
  t.eq(t.fault, true, 'as a fault');
});
page('a build with no hyphenation of its language', {scene: 'studio/build endings: no hyphenation patterns', open: true}, async t => {
  const said = await build(t, /: built/);
  each(t, said);
  t.has(said.at(-1), /: built — no hyphenation patterns for German on this computer: the PDF is sound, but its lines are broken where an English word would break\. Parseh cannot install the patterns from its pages yet\.$/, 'it ends “built”, with what is wrong in its lines beside it');
  t.eq(t.fault, false, 'and as no fault');
});

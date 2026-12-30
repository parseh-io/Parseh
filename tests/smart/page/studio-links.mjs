// SPDX-License-Identifier: GPL-3.0-or-later
/* THE WORDS OF A DOCUMENT ARE READ ON EVERY PAPER, its links first (static/sheet.css, --link): 4.5 : 1 or more in the three themes, wherever
   a document is shown, a heading 3 : 1.  Scene: scenes/studio-links.py. */
import { page } from '../stage.mjs';
import { faint } from './app-looks.mjs';

// the file, opened as somebody without Parseh opens it: a page of its text alone
const asFile = async (t, path) => {
  await t.open('/lib/devkit.css');
  await t.see(async p => { const r = await fetch(p); if (!r.ok) throw Error(await r.text()); location.assign(URL.createObjectURL(new Blob([await r.arrayBuffer()], {type: 'text/html'}))); }, path);
};
for (const [name, least] of [['its page', 5], ['its editor', 5], ['the file exported for a website', 5], ['a deck', 5], ['the library', 2], ['the prompt page', 2]])
  page(`every word on every paper: ${name}`, {scene: 'studio/links'}, async t => {
    if (name === 'a deck') t.eq(t.notes.copied, 201, '(an exercise of it is in the deck)');
    await (name.startsWith('the file') ? asFile(t, t.notes.at[name]) : t.open(t.notes.at[name])); await t.settle();
    for (const theme of ['light', 'dark', 'sepia']) {
      const f = await faint(t, theme, 'body');
      t.eq([f.of >= least, f.out], [true, []], `${name}, ${theme}`);
    }
  });

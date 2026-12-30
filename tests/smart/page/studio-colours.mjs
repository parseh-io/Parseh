// SPDX-License-Identifier: GPL-3.0-or-later
/* LETTERS COLOURED, SELECTED FIRST (static/editor.js applyEditorColour): the button, the palette, and the exported page they are
   read in.  What the source becomes, rule by rule: fn/studio-segments.py; the browser's part is here, which letters a
   selection takes.  Scenes: scenes/studio-colours.py. */
import { page } from '../stage.mjs';

const at = scene => ({scene: 'studio/colours: ' + scene, open: scene === 'the editor'});
const source = t => t.see(() => document.querySelector('#src').value);
/* `inner` selected, in the first place `around` is written; no `inner`: the caret alone, `after` letters in */
const select = (t, around, inner, after = 0) => t.see(([around, inner, after]) => {
  const e = document.querySelector('#src'), i = e.value.indexOf(around);
  if (i < 0 || !around.includes(inner)) throw Error('not in the text: ' + around);
  const p = i + (inner ? around.indexOf(inner) : after);
  e.focus(); e.setSelectionRange(p, p + inner.length);
}, [around, inner, after]);
const undo = t => t.press('#btn-undo');
const palette = async (t, colour) => { await t.press('.colour-pick > summary'); await t.press(`#colour-menu [data-editor-colour="${colour}"]`); };
const KETAB = '[[ک[ت]{crimson}[ا]{indigo}ب]]{translit:ketāb}';

page('letters coloured from the bar', at('the editor'), async t => {
  const was = await source(t), becomes = (a, b) => was.replace(a, () => b);
  await select(t, 'Plain کتاب', 'تا');
  await t.press('#ins-color');
  t.eq(await source(t), becomes('Plain کتاب', 'Plain [[ک[تا]{teal}ب]]'), 'the button colours the letters selected, and no other');
  await undo(t);
  t.eq(await source(t), was, 'one undo takes all of it back');
  await select(t, 'Plain کتاب', '', 'Plain ک'.length);
  await t.press('#ins-color');
  t.eq(await source(t), becomes('Plain کتاب', 'Plain [کتاب]{teal}'), 'with nothing selected the word the caret is in is coloured');
  await undo(t);
  for (const [cluster, inside, name] of [['e\u0301', '\u0301', 'an accent written apart'], ['نَ', 'َ', 'a Persian vowel sign'], ['कि', 'ि', 'a Hindi vowel sign'],
                                         ['か\u3099', '\u3099', 'a Japanese voicing mark'], ['👩‍💻', '💻', 'half of an emoji made of two']]) {
    await select(t, cluster, inside);
    await t.press('#ins-color');
    t.eq(await source(t), becomes(cluster, `[${cluster}]{teal}`), `${name}: selected alone, it is coloured with the letter it stands on`);
    await undo(t);
  }
});
page('a colour chosen, and taken away', at('the editor'), async t => {
  const was = await source(t), becomes = b => was.replace(KETAB, () => b);
  await select(t, KETAB, 'ت');
  await palette(t, 'violet');
  t.eq(await source(t), becomes('[[ک[ت]{violet}[ا]{indigo}ب]]{translit:ketāb}'), 'a colour of the palette takes the old one\'s place, and the word keeps its transliteration');
  t.eq([await t.count('.colour-pick[open]'), await t.count('#ins-color .fac-violet')], [0, 1], 'the palette closes, and the button now has that colour');
  await undo(t);
  await select(t, KETAB, 'ت');
  await palette(t, '');
  t.eq(await source(t), becomes('[[کت[ا]{indigo}ب]]{translit:ketāb}'), '“No colour” takes it from the letters selected alone');
  await t.move(1000);
  await t.see(() => { document.querySelector('#sheet .segmented-colour-run .seg-colour').id = 'a-letter'; });
  await t.over('#a-letter');
  t.eq([await t.shown('.fapal'), await t.count('.fapal button[data-color], .fapal input[type="color"], .fapal .none')], [true, 0], 'the cloud over a word of the preview has no colours: they are the bar\'s');
});

/* ---------------- read where it was exported to */
page('a word coloured in parts, in an exported page', at('the exported page'), async t => {
  await t.open('/lib/devkit.css');
  await t.see(async path => { const a = document.body.appendChild(document.createElement('a')); a.id = 'the-file'; a.textContent = 'the file'; a.href = URL.createObjectURL(new Blob([await (await fetch(path)).arrayBuffer()], {type: 'text/html'})); }, t.notes.file);
  await t.press('#the-file');                                // (a page that left from inside t.see would take its answer with it)
  t.asked.length = 0;
  const word = w => t.see(w => {
    const all = [...document.querySelectorAll(`.fa[data-fa="${w}"]`)], run = all.find(e => e.classList.contains('segmented-colour-run')), plain = all.find(e => e !== run), o = getComputedStyle(run), wide = e => e.getBoundingClientRect().width;
    return {text: run.textContent, says: run.dataset.translit, pieces: [...run.querySelectorAll('.seg-colour')].map(k => [k.textContent, k.dataset.color]),
      colours: new Set([o.color, ...[...run.querySelectorAll('.seg-colour')].map(k => getComputedStyle(k).color)]).size,
      inline: [...run.querySelectorAll('.seg-colour')].map(k => { const s = getComputedStyle(k); return [s.display, s.direction, s.unicodeBidi, s.margin, s.padding, s.fontFamily === o.fontFamily && s.fontSize === o.fontSize].join(); }),
      wider: Math.abs(wide(run) - wide(plain)) >= 1};
  }, w);
  const LETTERS = 'inline,rtl,normal,0px,0px,true';
  t.eq(await word('کتاب'), {text: 'کتاب', says: 'ketāb', pieces: [['ت', 'crimson'], ['ا', 'indigo']], colours: 3, inline: [LETTERS, LETTERS], wider: false}, 'a Persian word is one word in its colours, its letters joined: as wide as it is with none');
  t.eq(await word('العربية'), {text: 'العربية', says: 'al-ʿarabiyya', pieces: [['لعر', 'violet']], colours: 2, inline: [LETTERS], wider: false}, 'and an Arabic one');
  await t.see(() => { document.querySelector('.segmented-colour-run[data-fa="کتاب"] .seg-colour').id = 'a-letter'; });
  await t.over('#a-letter');
  t.eq([await t.count('.fapal'), await t.text('.fapal .tr-val'), await t.count('.fapal button[data-color], .fapal input[type="color"], .fapal .none')], [1, 'ketāb', 0], 'pointing at one letter opens the cloud of the whole word, with no colours in it');
  await t.press('.fapal .tr-val');
  await t.fill('.fapal .tr-in', 'ketâb');
  await t.key('Enter');
  t.eq(await t.see(() => { const r = document.querySelector('.segmented-colour-run[data-fa="کتاب"]'); return [r.dataset.translit, r.querySelectorAll('.seg-colour').length]; }), ['ketâb', 2], 'the transliteration changed there, the colours stay');
  t.eq(t.asked.map(a => a.path), [], 'and nobody was asked for anything');
});

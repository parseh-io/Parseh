// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LINE IN OUR LETTERS UNDER A SENTENCE (lib/words.js, a0.8.5): word by word, what is sure and what is a guess, another
   reading in a sheet, Written | Spoken, and the head's controls whole at every width.  Which sound a word gets, in each
   language: tests/test_wordline*.py, tests/test_wordgen_translit.py; Arabic on a computer: lane 5's. */
import { page } from '../stage.mjs';
import { lineControls } from '../../lib/words_line_geom.mjs';

const at = (scene, form = 'desk') => ({scene: 'words-line/' + scene, form, open: true});
const LINE = '#study-stage .ex-card-transliteration', MARKED = LINE + ' .wd-lw-more', POP = '.wd-line-pop', SPOKEN = '#study-stage .wd-sound-switch [data-wd-sound="spoken"]', WRITTEN = '#study-stage .wd-sound-switch [data-wd-sound="written"]', HIDE = '#study-stage .ex-translit-switch';
const words = t => t.texts(LINE + ' .wd-lw');
const kept = async t => (await t.get('/words/api/state?code=fa&gloss=en')).settings.line_sound;
const flat = async (t, sel) => ((await t.text(sel)) || '').replace(/\s+/g, ' ').trim();
const head = async (t, name) => t.eq((await lineControls(t.page)).why, [], name);
const pick = async (t, word) => { await t.press('#study-stage .ex-blank'); const i = (await t.texts('#study-stage .ex-cloud .ex-cloud-pick')).indexOf(word); await t.press(`#study-stage .ex-cloud .ex-cloud-pick:nth-of-type(${i + 1})`); await t.press('#btn-check'); };
/* the contrast of a text on what is painted behind it (WCAG) */
const contrast = (t, sel) => t.see(s => {
  const e = document.querySelector(s), nums = c => { const v = c.match(/[\d.]+/g).map(Number); return /^color\(srgb/.test(c) ? [v[0] * 255, v[1] * 255, v[2] * 255, v[3] ?? 1] : [v[0], v[1], v[2], v[3] ?? 1]; };
  const lum = c => { const v = c.slice(0, 3).map(x => x / 255).map(x => x <= 0.03928 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4); return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]; };
  let b = [255, 255, 255]; for (let x = e; x; x = x.parentElement) { const c = nums(getComputedStyle(x).backgroundColor); if (c[3] === 1) { b = c; break; } }
  const f = lum(nums(getComputedStyle(e).color)), g = lum(b); return (Math.max(f, g) + 0.05) / (Math.min(f, g) + 0.05);
}, sel);
const theme = async (t, name) => { await t.see(n => { localStorage.setItem('parseh_theme', n); document.documentElement.dataset.theme = n; document.body.dataset.theme = n; }, name); await t.settle(); };

page('line: another reading, by the mouse and by the keyboard', at('production'), async t => {
  t.eq(await words(t), ['bā', 'in', 'kār', '___', 'mi-konam', 'kenārat', 'hastam.'], 'the line stands word by word, the word asked for a gap');
  t.eq(await t.texts(MARKED), ['kenārat'], 'one word is marked: it has another reading');
  t.eq(await t.see(s => { const g = document.querySelector(s + ' [data-wd-blank]'); return [g.getAttribute('role'), g.getAttribute('tabindex')]; }, LINE), [null, null], 'the gap is no button');
  await t.press(LINE + ' [data-wd-blank]');
  t.eq(await t.count(POP), 0, 'and opens nothing');
  await t.over(MARKED);
  const said = await flat(t, POP);
  t.has(said, 'what most of the dictionary says', 'the mouse on it: its sheet says why this reading');
  t.eq(await t.count(POP + ' [data-wd-lp-alt="konārat"]'), 1, 'the other reading is there, konārat');
  t.has(said, 'Ziziphus', 'with what it means');
  t.has(said, 'Said kenāret, in everyday speech in Tehran', 'and how the word is said in Tehran');
  t.eq([await t.attr(MARKED, 'aria-expanded'), await t.attr(POP, 'role')], ['true', 'dialog'], 'the word says that its sheet is open');
  await theme(t, 'dark');
  t.ok(await contrast(t, POP) >= 4.5, 'in the dark the sheet reads as text', await contrast(t, POP));
  await t.key('Escape');
  t.eq(await t.count(POP), 0, 'Escape closes it');
  await t.see(s => document.querySelector(s).focus(), MARKED);
  await t.key('Enter');
  t.eq(await t.count(POP), 1, 'Enter opens it');
  await t.key('Escape');
  t.eq([await t.count(POP), await t.see(() => document.activeElement.textContent)], [0, 'kenārat'], 'Escape closes it, and the keyboard is back on the word');
  await pick(t, 'احساس');
  t.eq(await words(t), ['bā', 'in', 'kār', 'ehsās', 'mi-konam', 'kenārat', 'hastam.'], 'answered: the word asked for stands in the line too');
  t.eq(await t.texts(MARKED), ['kenārat'], 'and kenārat still has its sheet');
  await head(t, 'answered: the label is whole, the line\'s controls are one group');
});

page('line: Written | Spoken is kept for the pair', at('production'), async t => {
  t.eq(await t.attr(SPOKEN, 'aria-pressed'), 'false', 'the line is written at first');
  await t.press(SPOKEN);
  t.eq((await words(t)).slice(5, 6), ['kenāret'], 'Spoken: kenāret');
  t.eq([await t.attr(LINE, 'data-wd-line-sound'), await kept(t)], ['spoken', 'spoken'], 'it is kept in the pair, which goes to the other devices');
  await t.reload();
  t.eq((await words(t)).slice(5, 6), ['kenāret'], 'opened again: still spoken');
  await t.press(WRITTEN);
  t.eq([(await words(t))[5], await kept(t)], ['kenārat', 'written'], 'Written: kenārat again, and kept');
});

page('line: a phone 320 px wide', at('production', 'mobile'), async t => {
  await t.resize(320, 640);
  await t.press(MARKED);
  const b = await t.box(POP);
  t.ok(b.left >= 0 && b.right <= 320, 'the sheet of the other reading is inside the screen', b);
  await t.press('#study-stage .ex-kicker');
  t.eq(await t.count(POP), 0, 'a tap elsewhere closes it');
  t.ok((await t.box(SPOKEN)).h >= 44, 'Written | Spoken is as high as a finger', await t.box(SPOKEN));
  t.ok((await t.box(HIDE)).h <= 72, 'Hide transliterations takes two lines at most', await t.box(HIDE));
  await pick(t, 'احساس');
  await head(t, 'answered at 320 px: the label is whole, the line\'s controls are one group');
});

for (const d of ['production', 'comprehension'])
  for (const [form, widths] of [['desk', [1280, 700]], ['mobile', [390, 320]]])
    page(`line: the head whole at every width, ${d}, ${form}`, at(d, form), async t => {
      for (const w of widths) { await t.resize(w, form === 'desk' ? 900 : 700); await head(t, `${d}, ${w} px: the label is whole, the line's controls are one group of one height`); }
    });

for (const form of ['phone', 'tablet'])
  page('line: on a device, ' + form, at('app/comprehension', form), async t => {
    await head(t, form + ': the label is whole, the line\'s controls are one group of one height');
    await t.press(HIDE);
    t.eq([await t.shown(LINE), await t.shown('#study-stage .wd-sound-switch')], [false, false], form + ': hidden, there is no line and no Written | Spoken');
    t.has(await t.text(HIDE), 'Show', form + ': and the button says Show');
    await head(t, form + ': hidden, the label is still whole');
    await t.press(HIDE);
    t.eq([await t.shown(LINE), await t.shown('#study-stage .wd-sound-switch')], [true, true], form + ': shown again, both are back');
    await t.press(MARKED);
    t.eq(await t.count(POP), 1, form + ': a tap on kenārat opens its other reading');
    await t.back();
    t.eq([await t.count(POP), await t.see(() => location.pathname)], [0, '/words/fa-en/study'], form + ': Android\'s back closes it, and the exercise stays');
    await t.press('#btn-origin');
    t.eq(await t.count('.wd-sheet-back'), 1, form + ': ⓘ opens its sheet');
    await t.back();
    t.eq([await t.count('.wd-sheet-back'), await t.see(() => location.pathname)], [0, '/words/fa-en/study'], form + ': the back closes the sheet of ⓘ too');
    await t.back();
    t.eq(await t.see(() => location.pathname), '/words/fa-en/', form + ': with nothing open, the back goes to the pair');
  });

page('line: a language in our letters has none', at('Italian'), async t => {
  t.ok(await t.see(() => !!ParsehWords.study.current()), 'an Italian exercise is drawn');
  t.eq([await t.count('#study-stage [data-wd-line]'), await t.count('#study-stage .wd-sound-switch')], [0, 0], 'with no line, and no Written | Spoken');
});

page('line: an ezafe that is a guess', at('app/ezafe', 'phone'), async t => {
  const line = () => flat(t, LINE);
  t.eq(await line(), "ketāb-e man bā ___ bozorg šoru' mi-šavad.", 'the gap of the word asked for carries no ezafe');
  const G = LINE + ' .wd-lw-guessed';
  t.eq(await t.see(s => { const g = document.querySelector(s); return [g.textContent, g.parentElement.textContent, getComputedStyle(g).fontStyle, getComputedStyle(g.parentElement).fontStyle]; }, G), ['-e', 'ketāb-e', 'italic', 'normal'], 'only the ezafe of ketāb-e is drawn as a guess');
  for (const name of ['sepia', 'light', 'dark']) { await theme(t, name); const c = await contrast(t, G); t.ok(c >= 4.5, name + ': the guess still reads as text', c); }
  await t.press(LINE + ' [data-wd-guess]');
  t.has(await flat(t, '[data-wd-lp-guess]'), 'A guess: the ezafe is the parse', 'its sheet says why it is a guess');
  const b = await t.box(POP);
  t.ok(b.left >= 7.5 && b.right <= b.W - 7.5, 'the sheet keeps its margin on both sides', b);
  await t.back();
  await pick(t, 'حرف');
  t.eq(await line(), "ketāb-e man bā harf-e bozorg šoru' mi-šavad.", 'answered: the ezafe that the sentence writes is said with its word');
});

for (const form of ['phone', 'tablet'])
  page('line: Arabic on a device, ' + form, at('app/Arabic', form), async t => {
    t.eq(await t.see(l => { const src = [...document.querySelectorAll('#study-stage .exercise [lang="ar"]')].find(x => /[\u0600-\u06ff]/.test(x.textContent)); return [getComputedStyle(src).direction, getComputedStyle(document.querySelector(l)).direction]; }, LINE), ['rtl', 'ltr'], form + ': the sentence runs right to left, its line left to right');
    const g = await t.texts(LINE + ' .wd-lw-guessed');
    t.has(g.join(' '), 'katab', form + ': the verb is drawn as a guess');
    t.has(g.join(' '), 'karīmū', form + ': so is the name');
    const NOTE = '#study-stage [data-wd-line-note]';
    t.has(await flat(t, NOTE), 'without its short vowels', form + ': the page says why a line can be a guess');
    const n = await t.box(NOTE), c = await t.box('#study-stage .exercise');
    t.ok(n.w > 0 && n.left >= c.left - .5 && n.right <= c.right + .5, form + ': that is said inside the card', [n, c]);
    t.eq(await t.sideways(), 0, form + ': nothing is wider than the screen');
    await head(t, form + ': Arabic: the label is whole, the line\'s controls are one group');
    await t.press(LINE + ' .wd-lw-more');
    const said = await flat(t, POP);
    t.has(said, 'A guess:', form + ': the verb\'s sheet says that it is a guess');
    t.has(said, 'katabat', form + ': and gives its other persons');
    await t.back();
    t.eq([await t.count(POP), await t.see(() => location.pathname)], [0, '/words/ar-en/study'], form + ': Android\'s back closes it, and the exercise stays');
  });

/* ---------------- a sound that only a list knows */
const MARK = 'sound from KaamelDict';
const mark = (t, sel) => t.see(s => { const m = document.querySelector(s), c = m && getComputedStyle(m); return m && {text: m.textContent, italic: c.fontStyle, border: c.borderTopStyle, gap: parseFloat(c.marginInlineStart), px: parseFloat(c.fontSize), sound: m.parentElement.textContent.replace(m.textContent, '').trim()}; }, sel);
const tapped = async t => { await t.see(() => { const w = [...document.querySelectorAll('#study-stage [data-wd-sentence] .wd-w')].find(x => x.textContent.includes('ادوارد')); w.setAttribute('data-here', ''); }); await t.press('[data-here]'); };

for (const form of ['desk', 'mobile'])
  page('line: a sound from a list, ' + form, at('a list\'s sound', form), async t => {
    t.has((await words(t)).join(' '), 'edvārd', form + ': a name the dictionary does not know is read in the line');
    await tapped(t);
    const L = '[data-wd-cloud-listed]', m = await mark(t, L + ' .p-src');
    t.eq([await t.text(L + ' .wd-cloud-word'), m.text], ['ادوارد', MARK], form + ': tapped, it says where its sound is from');
    t.has(await flat(t, L + ' .wd-cloud-sound'), 'edvārd', form + ': with the sound');
    t.eq([m.italic, m.border, m.px >= 11.4], ['normal', 'solid', true], form + ': the mark is upright, outlined, and large enough to read');
    t.has(await t.text(L + ' .wd-cloud-nomean'), /^no meaning: not in Parseh.s dictionary$/, form + ': and that it has no meaning here');
    const b = await t.box('[data-wd-cloud]');
    t.ok(b.left >= 0 && b.right <= b.W + .5, form + ': the cloud is inside the screen', b);
    await t.key('Escape');
    await pick(t, 'احساس');
    await tapped(t);
    const D = await t.count('[data-wd-dict-listed]') ? '[data-wd-dict-listed]' : L, d = await mark(t, D + ' .p-src');
    t.eq([(await flat(t, D + ' .wd-cloud-sound')).startsWith('edvārd'), d.text, d.italic, d.gap >= 4], [true, MARK, 'normal', true], form + ': answered, the same word says the same, the mark upright and apart from the sound');
    if (await t.count('[data-wd-dict-listed]')) t.has(await flat(t, '[data-wd-dict-src]'), /^Sounds from KaamelDict/, form + ': and the block credits the list, not a dictionary');
    t.has(await flat(t, '[data-wd-cloud]'), 'no meaning', form + ': answered, still with no meaning');
  });

page('line: a sound from a list, in the Words list and the word\'s page', at('a list\'s sound', 'mobile'), async t => {
  await t.open('/words/fa-en/list');
  const m = await mark(t, '.p-src');
  t.eq([m.sound, m.text, m.italic, m.border], ['mehr', MARK, 'normal', 'solid'], 'in the list مهر is mehr, with the same mark');
  await t.open('/words/fa-en/word/' + encodeURIComponent('مهر'));
  t.eq(await t.see(() => { const s = document.querySelector('.wd-dent-sound'); const m = s.parentElement.querySelector('.p-src'); return [s.textContent, m.textContent, getComputedStyle(m).fontStyle]; }), ['mehr', MARK, 'normal'], 'in its page, "In the dictionary" says the same');
});

/* ---------------- Hindi, Chinese, Japanese: [the line, words of it, the word drawn as a guess, a word with a sheet, what the sheet says] */
const LANGS = {
  hi: [LINE, ['merā', 'kampyūṭar', 'kartā'], ['kampyūṭar'], 'kampyūṭar', /A guess: read by its letters/],
  zh: [LINE, ['péngyou', 'zhèr', 'yīhuìr'], [], 'de', /dì|dí/],
  ja: ['#study-stage .ex-said-reading', ['スペインご', 'さんにん', '一'], []],
};
for (const [code, [line, has, guessed, word, says]] of Object.entries(LANGS))
  for (const [scene, form, widths] of [[code, 'desk', [1280, 700]], [code, 'mobile', [390, 320]], ['app/' + code, 'phone', [390]], ['app/' + code, 'tablet', [800]]])
    page(`line: ${code}, ${form}`, at(scene, form), async t => {
      const n = `${code}, ${form}: `, all = (await t.texts(line + ' .wd-lw')).map(x => x.replace(/[.,。、]$/, ''));
      t.eq(has.filter(w => !all.includes(w)), [], n + 'the line stands word by word: ' + has.join(', '));
      t.eq(await t.texts(line + ' .wd-lw-guessed'), guessed, n + (guessed.length ? 'the word of no dictionary, and it alone, is drawn as a guess' : 'nothing is drawn as a guess'));
      t.eq(await t.count('#study-stage [data-wd-line-note]'), 0, n + 'no note on short vowels: that is Arabic\'s');
      if (code === 'ja') t.eq(await t.see(s => { const w = [...document.querySelectorAll(s + ' .wd-lw')].find(x => /[ぁ-ヿ]/.test(x.textContent)); w.classList.add('wd-lw-guessed'); const st = getComputedStyle(w).fontStyle; w.classList.remove('wd-lw-guessed'); return st; }, line), 'italic', n + 'a guess in kana would be told apart, in italics');
      if (code === 'ja') t.eq(await t.count('#study-stage .ex-head .wd-line-ctl .wd-sound-switch'), 1, n + 'Written | Spoken is in the card\'s head');
      for (const w of widths) {
        if (w !== t.size.w) await t.resize(w, 700);
        t.eq(await t.see(s => { const all = [...document.querySelectorAll(s + ' .wd-lw')]; return [all.length > 3, all.filter(x => x.getClientRects().length > 1).map(x => x.textContent)]; }, line), [true, []], `${n}${w} px: no word is broken over two rows`);
        t.eq(await t.sideways(), 0, `${n}${w} px: nothing is wider than the screen`);
        if (await t.count('#study-stage :is(.ex-translit-switch, .wd-sound-switch)')) await head(t, `${n}${w} px: the head is whole`);
      }
      if (!word) return;
      await t.see(([s, w]) => [...document.querySelectorAll(s + ' .wd-lw-more')].find(x => x.textContent.includes(w)).setAttribute('data-here', ''), [line, word]);
      await t.press('[data-here]');
      t.has(await flat(t, POP), says, n + `the sheet of ${word} says ${code === 'hi' ? 'that it is a guess' : 'its other readings'}`);
      t.eq(await t.see(() => [String(getSelection()), getComputedStyle(document.querySelector('[data-here]')).webkitTapHighlightColor]), ['', 'rgba(0, 0, 0, 0)'], n + 'the tap selects no text, and paints nothing on the word');
      if (!scene.startsWith('app/')) return;
      await t.back();
      t.eq([await t.count(POP), await t.see(() => location.pathname)], [0, `/words/${code}-en/study`], n + 'Android\'s back closes it, and the exercise stays');
    });

for (const form of ['desk', 'mobile'])
  page('line: a noun and a verb written the same, ' + form, at('a noun and a verb', form), async t => {
    if (form === 'mobile') await t.resize(320, 700);
    t.eq(await flat(t, '#study-stage [data-wd-pos]'), 'noun', form + ': the card says which of the two it asks');
    const p = await t.box('#study-stage [data-wd-pos]'), c = await t.box('#study-stage .exercise');
    t.ok(p.w > 0 && p.left >= c.left - .5 && p.right <= c.right + .5, form + ': inside the card', [p, c]);
    for (const w of form === 'mobile' ? [320, 390] : [700, 1280]) for (const th of ['light', 'dark']) { await t.resize(w, 700); await theme(t, th); t.eq(await t.sideways(), 0, `${w} px, ${th}: nothing is wider than the screen`); await head(t, `${w} px, ${th}: with it, the head is whole`); }
    t.eq(await t.see(s => { const g = document.querySelector(s); return [g.textContent, g.parentElement.textContent]; }, LINE + ' .wd-lw-guessed'), ['-e', 'kār-e'], form + ': of kār-e only the ezafe is a guess');
    await t.fill('#study-stage .ex-typed-input', 'احساس');
    await t.press('#btn-check');
    await t.open('/words/fa-en/word/' + encodeURIComponent('احساس'));
    const rows = (await t.texts('.wd-list li')).map(x => x.replace(/\s+/g, ' '));
    t.eq(rows.filter(x => /^feeling noun: (?!new)/.test(x) && !/0 answers/.test(x)).length, 1, form + ': the noun keeps what was studied before the two were parted');
    t.eq(rows.filter(x => /^sens verb: new .* 0 answers/.test(x)).length, 1, form + ': the verb starts as new');
    await t.open('/words/fa-en/');
    t.eq(await flat(t, '[data-pack-unread-words]'), 'In words: 4.6 % of the pack’s words (46 of 1,000).', form + ': the pair\'s page says how many of the pack\'s words have no sure sound');
  });

for (const form of ['desk', 'mobile'])
  page('line: a word that no source reads, ' + form, at('unread', form), async t => {
    t.eq(await flat(t, LINE), '___ man besyār dar xāne zibā xāb ast.', form + ': the line has a word for each of the sentence\'s');
    t.eq([await t.texts(LINE + ' [data-wd-guess]'), await t.count(LINE + ' [data-wd-unread]')], [['zibā'], 0], form + ': the word that no source has is read by its letters, a guess, and none is left out');
    t.has(await t.attr(LINE + ' [data-wd-guess]', 'aria-label'), /^zibā: a guess/, form + ': it says so to who cannot see it');
    if (form === 'desk') await t.over(LINE + ' [data-wd-guess]'); else await t.press(LINE + ' [data-wd-guess]');
    t.eq(await flat(t, '[data-wd-lp-guess]'), 'A guess: read by its letters alone: no source has this word', form + ': and its sheet says why');
    await t.key('Escape');
    await t.press(HIDE);
    t.eq(await t.shown(LINE), false, form + ': Hide transliterations hides the line');
  });

page('line: the pair\'s page says how many sentences are read by the letters', at('unread', 'desk'), async t => {
  const U = '[data-pack-unread]', SAYS = /^1 of the pack’s 1 sentence has a word no source reads: the transliteration line reads it by its letters and marks it as a guess, and shows “…” only where the letters cannot be read at all\./;
  await t.open('/words/fa-en/');
  t.has(await flat(t, U), SAYS, 'Persian: how many');
  t.lacks(await flat(t, U), /analy/i, 'Persian: and nothing of an analyzer');
  t.eq(await t.count(U + ' a'), 0, 'Persian: with no word of an analyzer, which would not help');
  await t.open('/words/ar-en/');
  t.has(await flat(t, U), SAYS, 'Arabic: how many');
  t.has(await flat(t, U), 'Installing the analyzer (Settings → Linguistic analysis) and building the pack again reads more of them.', 'Arabic: and what would read more');
  await t.press(U + ' a');
  t.eq(await t.see(() => location.pathname), '/settings/analysis/', 'Arabic: and the link to the analyzer, which would');
});

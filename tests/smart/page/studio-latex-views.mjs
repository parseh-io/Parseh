// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT A DRAWING WAS MADE FROM: the .tex that was compiled and the whole log, in Settings under the sample of a theme and in the studio
   on a drawing that could not be made (app.js, openLatexView).  Here each is shown whole, copied whole, and opened at what went wrong. */
import { page } from '../stage.mjs';

const clip = t => t.see(() => navigator.clipboard.readText());
const inside = (t, pre) => t.see(pre => { const p = document.querySelector(pre), b = p.getBoundingClientRect(), f = p.querySelector('.mark').getBoundingClientRect(); return [p.scrollTop > 0, f.top >= b.top - 1 && f.bottom <= b.bottom + 1]; }, pre);

page('the sample of a theme, and what it was made from', {scene: 'studio/latex, Settings: a full TeX, nothing got', open: true, allow: ['clipboard-read', 'clipboard-write']}, async t => {
  await t.see(() => { const f = window.fetch; window.samples = []; window.fetch = async (...a) => { const r = await f(...a); if (/latex\/sample/.test(String(a[0].url || a[0]))) window.samples.push(await r.clone().json()); return r; }; });
  const draw = async tex => { await t.fill('.lx [data-sample]', tex); await t.press('.lx [data-draw-sample]'); return t.see(() => window.samples.at(-1)); };
  const both = async (got, what) => { const out = []; for (const x of ['tex', 'log']) { await t.press(`details[data-${x}-view] > summary`); await t.press(`[data-copy="${x}"]`); out.push([await t.text(`[data-copy="${x}"]`), await clip(t) === got[x]]); }
    t.eq(out, [['Copied', true], ['Copied', true]], what); };
  await t.press('.lx [data-edit="default"]');
  let got = await draw('\\textbf{ciao} $E = mc^2$');
  t.eq([await t.text('.lx [data-edit-said]'), await t.see(() => { const i = document.querySelector('.lx [data-sample-out] img.sample'); return !!i && i.complete && i.naturalWidth > 20; })], ['Drawn.', true], 'the sample is drawn');
  const under = () => t.see(() => [...document.querySelectorAll('[data-sample-out] details > summary')].map(e => e.textContent));
  t.eq(await under(), ['The .tex that was compiled', 'The whole log', 'The whole preamble'], 'under it are the document that was compiled, the log and the preamble');
  t.eq(got.tex, got.preamble + '\\begin{document}\n\\textbf{ciao} $E = mc^2$\n\\end{document}\n', 'the document is the preamble and the sample, as TeX was given them');
  await both(got, 'Copy puts each on the clipboard as it is, and says so');
  t.eq(await t.see(() => document.querySelector('pre[data-tex-pre]').textContent), got.tex, 'opened, the document is shown whole');
  t.eq([await t.count('pre[data-log-pre] .ln') > 20, await t.count('pre[data-log-pre] .ln.mark')], [true, 0], 'and the log too, with nothing marked: nothing was wrong');
  got = await draw('\\undefinedcommandxyz');
  t.has(await t.text('.lx [data-edit-said]'), 'not a command LaTeX knows', 'a mistake is said in words');
  t.eq(await under(), ['The .tex that was compiled', 'The whole log', 'The whole preamble'], 'and what it was read from is still there');
  await both(got, 'to be copied as it is');
  t.has(await t.see(() => document.querySelector('pre[data-tex-pre]').textContent), '\\undefinedcommandxyz\n\\end{document}', 'the document holds the mistake');
  const marked = await t.see(() => [...document.querySelectorAll('pre[data-log-pre] .ln.mark')].map(e => e.textContent));
  t.eq([marked.length, /Undefined control sequence/.test(marked[0]), /^\s*\d*\s*l\.\d+ \\undefinedcommandxyz/.test(marked[1])], [2, true, true], 'the lines of the log that say so are marked');
  t.eq(await inside(t, 'pre[data-log-pre]'), [true, true], 'and the log opens at the first of them');
});
page('what a drawing that failed was made from, in the studio', {scene: 'studio/latex: two drawings that cannot be drawn', open: true, allow: ['clipboard-read', 'clipboard-write']}, async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet .latex-fail')].map(f => [...f.querySelectorAll('.latex-views button')].map(b => b.textContent))), [['The .tex that was compiled', 'The whole log'], []], 'the drawing TeX refused offers both; the one whose theme is not here never went to TeX, and offers nothing');
  await t.press('#sheet .latex-fail [data-latex-view="tex"]');
  const lines = await t.see(() => [...document.querySelectorAll('.latex-view-modal .latex-view-ln')].map(l => l.textContent).join('\n'));
  t.has(lines, /^\\documentclass\[border=2pt\]\{standalone\}[^]*\\begin\{document\}\n\\undefinedcommandxyz\n\\end\{document\}/, 'a sheet shows the document TeX was given');
  await t.press('.latex-view-modal [data-x="copy"]');
  t.eq((await clip(t)).trimEnd(), lines.trimEnd(), 'its Copy puts it on the clipboard');
  await t.key('Escape');
  t.eq(await t.count('.latex-view-modal'), 0, 'Escape closes it');
  await t.press('#sheet .latex-fail [data-latex-view="log"]');
  const marks = await t.see(() => [...document.querySelectorAll('.latex-view-pre .mark')].map(m => m.textContent));
  t.eq([await t.count('.latex-view-ln') > 20, marks.length, /Undefined control sequence/.test(marks[0])], [true, 2, true], 'the log is shown whole, with the lines that say what went wrong marked');
  t.eq(await inside(t, '.latex-view-pre'), [true, true], 'and before the eyes');
  await t.press('.latex-view-modal [data-x="close"]');
  t.eq(await t.count('.latex-view-modal'), 0, 'Close closes it');
});

// SPDX-License-Identifier: GPL-3.0-or-later
/* THE LATEX DRAWINGS: in the editor (the preview, the sheet that writes one, the pencil on one drawn), and Settings -> LaTeX
   drawings (lib/latexpage.py: the themes, the compilers, the packages and what they cost, the drawings kept).  The TeX is a
   stand-in, all else Parseh's: scenes/studio-latex.py.  The sheet's own look: page/studio-latex-sheet.mjs. */
import { page } from '../stage.mjs';

const at = (scene, more) => ({scene: 'studio/latex' + scene, open: true, ...more});
const later = async (t, ms) => { await t.move(ms); await t.settle(); };      // so much later, and what that set going drawn
const source = t => t.see(() => document.querySelector('#src').value);
const drawnFigures = t => t.see(() => [...document.querySelectorAll('#sheet figure.latex img')].map(i => i.complete && i.naturalWidth > 20 && /\.svg$/.test(i.currentSrc)));
const pencil = t => t.see(() => { const b = [...document.querySelectorAll('button.rtl-edit-btn')].filter(b => b.textContent.trim() === '✎' && b.getClientRects().length); if (b[0]) b[0].id = 'the-pencil'; return b.length; });
/* the pointer on the n-th drawing, at its left end: the pencil sits at its right.  Brought into sight first: a scroll takes the pencil away */
const point = async (t, n) => { await t.see(n => { const f = document.querySelectorAll('#sheet figure.latex[data-latex-src]')[n]; f.id = 'the-drawing-' + n; }, n); await t.bring('#the-drawing-' + n); const b = await t.box('#the-drawing-' + n);
  await t.page.mouse.move(b.left + 2, b.top + 2); await t.settle(); };

/* ---------------- the editor */
page('a document\'s drawings in the editor', at(': a document with drawings'), async t => {
  t.eq(await drawnFigures(t), [true], 'the block that can be drawn is a drawing, and its picture is there');
  const said = await t.texts('#sheet .latex-fail .latex-said');
  t.eq(said.length, 2, 'the two that cannot be drawn are frames');
  t.has(said[0], '\\undefinedcommandxyz is not a command LaTeX knows here on line 1 of the block', 'one says which command, and on which line');
  t.has(said[1], 'asks for the theme "nosuchtheme", which this Parseh does not have', 'the other that its theme is not here');
});
page('a drawing written in its sheet', at(': a document with drawings'), async t => {
  await t.press('#src');
  await t.key('Control+End');
  await t.press('#btn-latex-editor');
  await t.choose('.latex-overlay .lx-theme', 'chemistry');
  await t.fill('.latex-overlay .lx-src', '\\ce{CH4 + 2O2 -> CO2 + 2H2O}');
  await later(t, 1000);
  const stage = () => t.see(() => { const i = document.querySelector('.latex-overlay .lx-stage img'); return !!i && i.complete && i.naturalWidth > 20; });
  t.eq(await stage(), true, 'it is drawn as it is typed');
  await t.fill('.latex-overlay .lx-src', '\\undefinedcommandxyz');
  await later(t, 1000);
  t.has(await t.text('.latex-overlay .lx-status'), 'not a command LaTeX knows', 'a mistake is said in words beside it');
  await t.fill('.latex-overlay .lx-src', '\\ce{CH4 + 2O2 -> CO2 + 2H2O}');
  await later(t, 1000);
  t.eq([await stage(), await t.text('.latex-overlay .lx-status')], [true, ''], 'put right, it is drawn again');
  await t.press('.latex-overlay [data-x="ok"]');
  t.eq(await t.count('.latex-overlay'), 0, 'Insert closes the sheet');
  t.has(await source(t), /::::latex chemistry[^\n]*\n\\ce\{CH4 \+ 2O2 -> CO2 \+ 2H2O\}\n::::\n*$/, 'and the block is in the text, where the caret was');
  await later(t, 1000);
  t.eq(await drawnFigures(t), [true, true], 'the preview draws one more');
});
page('the pencil on a drawing', at(': a document with drawings'), async t => {
  t.eq(await pencil(t), 0, 'no pencil while the pointer is elsewhere');
  await point(t, 0);
  t.eq(await pencil(t), 1, 'a drawing pointed at offers ✎');
  const b = await t.box('#the-pencil'), f = await t.box('#sheet figure.latex');
  t.ok(b.w > 5 && b.h > 5 && b.right <= f.right + 2 && b.right >= f.right - 14 && Math.abs(b.top - f.top) <= 8 && b.left >= f.left - 2, 'at the drawing\'s top corner', {b, f});
  await t.page.mouse.move(5, 5);
  await later(t, 1000);
  t.eq(await pencil(t), 0, 'and takes it away when the pointer leaves');
  await point(t, 0);
  await pencil(t);
  await t.press('#the-pencil', {scroll: false});
  t.eq(await t.see(() => ['.lx-src', '.lx-theme', '.lx-width'].map(s => document.querySelector('.latex-overlay ' + s).value)), ['\\ce{2H2 + O2 -> 2H2O}', 'chemistry', '45'], 'the pencil opens the block that was drawn, with its theme and its width');
  const before = await source(t);
  await t.fill('.latex-overlay .lx-src', '\\ce{2H2 + O2 -> 2H2O}\n% edited');
  await t.press('.latex-overlay [data-x="ok"]');
  // centred is the default: the sheet may leave it unsaid
  t.eq((await source(t)).replace(' align=center', ''), before.replace(' align=center', '').replace('-> 2H2O}\n', '-> 2H2O}\n% edited\n'), 'saved, the edit is where the block was, and nothing else has changed');
});
page('the pencil on a drawing inside an exercise', at(': drawings inside exercises'), async t => {
  const was = await source(t);
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet figure.latex[data-src-line]')].map(f => +f.dataset.srcLine)), [10, 22], 'each drawing knows the line of the document it is on');
  const rewrite = async (n, to) => { await point(t, n); await pencil(t); await t.press('#the-pencil', {scroll: false}); await t.fill('.latex-overlay .lx-src', to); await t.press('.latex-overlay [data-x="ok"]'); await t.page.mouse.move(5, 5); await later(t, 1000); };
  await rewrite(0, '\\textbf{EDITED-PLAIN}');
  const one = was.replace('\\textbf{PLAIN}', '\\textbf{EDITED-PLAIN}');
  t.eq(await source(t), one, 'the pencil on a drawing in a prompt rewrites that drawing alone, still under its field');
  await rewrite(1, '\\textbf{EDITED-STEP}');
  t.eq(await source(t), one.replace('\\textbf{STEP}', '\\textbf{EDITED-STEP}'), 'and on one in a step, with its five colons kept');
  t.eq([await t.count('#sheet .ex-chain'), await t.count('#sheet .ex-invalid'), await drawnFigures(t)], [1, 0, [true, true]], 'the follow-up is still a follow-up, and both are drawn');
});
page('a drawing that needs a package Parseh has not got', at(': a document, the packages not got'), async t => {
  t.has(await t.text('#sheet .latex-fail .latex-said'), 'mhchem and chemfig are not among Parseh\'s own TeX packages yet: the theme "chemistry" uses them', 'it is refused in words');
  t.eq(await t.see(() => [...document.querySelectorAll('#sheet .latex-fail .latex-fix a')].map(a => [a.textContent, a.getAttribute('href')])), [['Get mhchem, chemgreek, chemfig…', '/settings/latex/?install=mhchem,chemgreek,chemfig']], 'with the way to get them');
  t.eq(await drawnFigures(t), [true], 'and a drawing of the default theme is drawn');
});

/* ---------------- Settings: the page */
const rows = (t, body = '') => t.see(body => [...document.querySelectorAll(`${body || '[data-package-panel]'} [data-package-row]`)].map(r => [r.dataset.packageRow, ...[...r.children].slice(1).map(c => c.textContent.trim().replace(/\s+/g, ' '))]), body);
const row = async (t, name) => ((await rows(t)).find(r => r[0] === name) || []).slice(1);
const state = async (t, name) => (await row(t, name))[1] || '';
const said = async t => (await t.text('[data-pkg-said]')).trim();
const focus = t => t.see(() => { const e = document.activeElement, a = [...e.attributes].find(a => a.name.startsWith('data-')); return a ? a.name + (a.value ? '=' + a.value : '') : e.tagName; });
const asks = t => t.wrote(/package-plan/).map(a => a.body.packages);
/* the first question that matches is kept back, the later ones go through */
const first = (t, re) => { let n = 0; return t.holdAnswer({test: s => re.test(s) && n++ === 0}); };
const ask = async (t, name, more) => { await t.fill('[data-pkgname]', name); await t.press('[data-package-plan]', more); };
const middle = (t, sel) => t.see(s => { const r = document.querySelector(s).getBoundingClientRect(); return r.top <= innerHeight / 2 && r.bottom >= innerHeight / 2; }, sel);
/* asked in each theme: the accent, and the colours of what is named */
const inThemes = (t, sel, what) => t.see(([sel, what]) => { const out = [], i = document.createElement('i'); i.style.color = 'var(--accent)'; document.body.append(i);
  for (const theme of ['light', 'sepia', 'dark']) { document.documentElement.dataset.theme = theme; const accent = getComputedStyle(i).color, all = [...document.querySelectorAll(sel)];
    out.push([theme, all.length > 0, all.filter(e => getComputedStyle(e)[what] !== accent).length, all.filter(e => getComputedStyle(e)[what] === accent).length]); } document.documentElement.removeAttribute('data-theme'); i.remove(); return out; }, [sel, what]);
const magenta = async (t, sel, name, what = 'backgroundColor') => t.eq((await inThemes(t, sel, what)).map(([theme, any, not]) => [theme, any, not]), [['light', true, 0], ['sepia', true, 0], ['dark', true, 0]], name);
const S = ', Settings: ';

page('the themes and the compilers in Settings', at(S + 'nothing is here'), async t => {
  t.eq(await t.see(() => [...document.querySelectorAll('.lx .theme h3')].map(h => h.firstChild.textContent.trim())), ['default', 'chemistry', 'drawing'], 'a new Parseh has three themes');
  const acts = await t.see(() => [...document.querySelectorAll('.lx .theme')].flatMap(c => [...c.querySelectorAll('.row button, .row a')].map(b => [b.textContent, b.getAttribute('aria-label') || '', c.dataset.theme])));
  t.all(acts, ([, label, theme]) => label.includes('theme') && label.includes(theme), 'each button of a theme says to a screen reader which theme it is for');
  t.eq(await t.see(() => [...document.querySelectorAll('dl.tex-status > div')].map(d => [d.querySelector('dt').textContent, d.querySelector('.st').textContent, (d.querySelector('.compiler-version') || {textContent: ''}).textContent])),
    [['xelatex', '✓ Available', 'XeTeX 3.141592653-2.6-0.999997 (TeX Live 2026)'], ['pdflatex', '— Not on this computer', ''], ['lualatex', '✓ Available', 'LuaHBTeX, Version 1.24.0 (TeX Live 2026)']], 'the compilers are a list that says in words which are here, and their versions');
  t.all(await t.see(() => [...document.querySelectorAll('dl.tex-status > div')].map(d => [d.querySelector('dt').getBoundingClientRect().left, d.querySelector('dd').getBoundingClientRect().left])), ([a, b]) => b > a, 'on a computer each is one row');
  t.has(await t.text('.settings-doors, .doors, nav'), 'LaTeX drawings', 'the bar of the doors names this page');
  const looks = await t.see(() => ['light', 'sepia', 'dark'].map(theme => { document.documentElement.dataset.theme = theme;
    const look = e => { const c = getComputedStyle(e); return [c.fontSize, c.fontWeight, c.color, c.backgroundColor, c.borderTopColor, c.borderTopWidth, c.borderTopLeftRadius, c.paddingTop, c.paddingRight, Math.round(e.getBoundingClientRect().height), c.textDecorationLine].join(); };
    return [look(document.querySelector('.lx .theme a.plain')) === look(document.querySelector('.lx [data-rename]')), getComputedStyle(document.querySelector('.lx .theme a.plain')).textDecorationLine]; }));
  t.eq(looks, [[true, 'none'], [true, 'none'], [true, 'none']], 'Export, a link, looks as Rename does, in every theme');
  await t.see(() => { document.documentElement.removeAttribute('data-theme'); document.querySelector('[data-rename="default"]').focus(); });
  await t.key('Tab');
  t.eq(await t.see(() => [document.activeElement.textContent, document.activeElement.matches(':focus-visible'), getComputedStyle(document.activeElement).outlineWidth]), ['Export', true, '2px'], 'the keyboard goes from one to the other, and is seen there');
  await t.see(() => { window.__asked = 0; document.querySelector('.lx [data-import]').addEventListener('click', e => { window.__asked++; e.preventDefault(); }); document.querySelector('[data-import-open]').focus(); });
  await t.key('Enter');
  t.eq(await t.see(() => window.__asked), 1, 'Import a theme is a button: the keyboard opens the files with it');
  await magenta(t, '[data-save-limit]', 'Save, of the time a drawing may take, is magenta in every theme');
});
page('what the missing packages cost', at(S + 'nothing is here'), async t => {
  const need = [...new Set((await t.see(() => [...document.querySelectorAll('[data-install]')].flatMap(b => b.dataset.install.split(' ')))))].sort();
  t.eq([asks(t).length, [...(asks(t)[0] || [])].sort()], [1, need], 'opening the page asks once what every package a theme lacks costs, and nothing else');
  const all = await rows(t, '[data-pkg-rows]');
  t.eq(all.map(r => r[0]), need, 'each has its row');
  t.all(all, r => /^○ Not installed$/.test(r[2]) && /^\d+ kB$/.test(r[3]) && r[4] !== '' && r[5] === 'Get it', 'which says: not installed, its size, its licence, Get it');
  t.all(all, r => /^for (the themes? .+|every theme)$/.test(r[1]), 'and which theme needs it');
  t.has(await t.text('[data-package-get-all]'), /^Get all — [\d.]+ [kM]B$/, 'Get all says what they come to');
  t.eq(await said(t), `${need.length} packages ready to get. Nothing has been downloaded.`, 'and the page that nothing has been downloaded');
  t.eq(await t.see(() => { const b = document.querySelector('[data-install]'); return [b.textContent, b.getAttribute('aria-label')]; }), ['Review packages…', 'Review packages needed by default'], 'a theme that lacks some offers to review them, and says whose they are');
  await t.see(() => { scrollTo(0, 0); document.querySelector('[data-install]').focus(); });
  await t.key('Enter');
  t.eq([asks(t).length, await focus(t)], [1, 'data-package-get=' + all[0][0]], 'reviewing asks nothing again, and puts the keyboard on the first Get it');
  t.eq([await middle(t, '[data-package-panel]'), /Nothing has been downloaded\.$/.test(await said(t))], [true, true], 'with the packages in the middle of the screen');
  t.eq(await t.attr('[data-package-get]', 'aria-label'), `Get ${all[0][0]}, ${all[0][3]}`, 'Get it says to a screen reader what it gets and what that costs');
  t.eq(await t.see(() => [...document.querySelectorAll('[data-pkg-rows] [data-package-row]')].filter(r => !(r.firstElementChild.tagName === 'TH' && r.firstElementChild.getAttribute('scope') === 'row')).length), 0, 'and each row is named by its package');
  await magenta(t, '[data-package-get]', 'Get it is magenta in every theme');
});
page('the cost of a package asked for by its name', at(S + 'nothing is here'), async t => {
  const slow = first(t, /package-plan/);
  await ask(t, 'older-quote');
  await ask(t, 'newer-quote');
  t.eq([await state(t, 'older-quote'), (await row(t, 'newer-quote'))[4]], ['○ Asking…', 'Get it'], 'the one asked for later is answered first, and the other says that it is still asking');
  t.eq(await t.see(() => document.querySelector('[data-pkgname]').value), 'newer-quote', 'what was typed in the box is still there');
  await slow.go();
  t.eq([(await row(t, 'older-quote'))[4], (await row(t, 'newer-quote'))[4], (await row(t, 'newer-quote'))[0]], ['Get it', 'Get it', 'you asked for it'], 'the late answer comes in its own row, and changes no other');
  const lost = t.holdAnswer(/package-plan/, {lose: 'before'});
  await ask(t, 'failed-quote');
  t.has(await said(t), /^Could not ask what failed-quote costs\./, 'a question that is lost is said beside the packages');
  t.eq(await focus(t), 'data-pkg-said', 'and the keyboard is on what is said');
  t.has((await row(t, 'failed-quote')).join('|'), /Could not ask.*\|Ask again$/, 'its row says so too, and offers to ask again');
  await lost.go();
  await t.later('the repository is away');
  await t.press('[data-package-review="failed-quote"]');
  t.has((await row(t, 'failed-quote')).join('|'), /The TeX Live repository could not be reached\..*\|Ask again$/, 'a repository that cannot be reached is said in words, with nothing to get');
  await t.later('the repository is back');
  await t.press('[data-package-review="failed-quote"]');
  t.eq([await state(t, 'failed-quote'), (await row(t, 'failed-quote'))[4]], ['○ Not installed', 'Get it'], 'asked again when it can, it is quoted');
  const n = asks(t).length;
  await t.reload();
  t.eq([asks(t).length, (await rows(t, '[data-pkg-rows]')).filter(r => r[5] !== 'Get it').length], [n, 0], 'the page read again knows what each costs, and asks nothing');
});
page('a package got, and taken out again', at(S + 'nothing is here', {refusals: [/package-status/]}), async t => {
  const get = '[data-package-get="mhchem"]', out = async () => { await t.press('[data-remove="mhchem"]'); await t.press('[data-remove-yes="mhchem"]'); };
  await t.press(get);
  t.eq((await row(t, 'mhchem')).slice(1, 2).concat((await row(t, 'mhchem'))[4]), ['↻ Getting1 of 3 — [1/3, 00:00] install: mhchem [185k]', 'Stop'], 'a package being got says how far it is, and offers Stop');
  await t.see(() => document.querySelector('[data-package-stop="mhchem"]').focus());
  await later(t, 6000);
  t.eq([await state(t, 'mhchem'), await focus(t)], ['✓ Got', 'data-remove=mhchem'], 'it is Got when it is done, and the keyboard went with its row from Stop to Remove…');
  await t.key('Enter');
  t.eq(await focus(t), 'data-remove-no', 'Remove… asks, with the keyboard on Cancel');
  await t.key('Enter');
  t.eq([await state(t, 'mhchem'), await t.count('[data-remove-yes]')], ['✓ Got', 0], 'and Cancel leaves it as it was');
  await out();
  t.eq([await state(t, 'mhchem'), (await row(t, 'mhchem'))[4]], ['○ Not installed', 'Get it'], 'Remove takes it out, and it is offered again');
  const lost = t.holdAnswer(/package-status/, {lose: 'before'});
  await t.press(get);
  await later(t, 1500);
  await lost.go();
  await later(t, 9000);
  t.eq([lost.seen > 0, await state(t, 'mhchem')], [true, '✓ Got'], 'an answer lost on the way, and it is followed to its end all the same');
  await out();
  await t.later('one question is refused');
  await t.press(get);
  await later(t, 9000);
  t.eq([await t.later('one question is refused: was it?'), await state(t, 'mhchem')], [true, '✓ Got'], 'and so with one that the server answered with an error');
  await out();
  await t.press(get);
  await t.press('[data-package-stop="mhchem"]');
  await later(t, 3000);
  t.eq([await state(t, 'mhchem'), (await row(t, 'mhchem'))[4]], ['— Stopped', 'Try again'], 'one that was stopped says so, and offers to try again');
});
page('a package on its way when the page is opened', at(S + 'a package on its way'), async t => {
  t.has(await state(t, 'mhchem'), 'Getting', 'the page says that it is being got');
  await later(t, 9000);
  t.eq(await state(t, 'mhchem'), '✓ Got', 'and follows it to its end with no press');
});
page('a theme edited: what it lacks', at(S + 'nothing is here'), async t => {
  await t.press('[data-edit="default"]');
  t.eq(await t.see(() => ['.lx .grp h4', '.lx .grp-why'].map(s => document.querySelector(s).textContent)).then(([a, b]) => [a, /The basics every drawing uses/.test(b)]), ['Base packages', true], 'the first packages are the base, and it is said what they are for');
  await magenta(t, '[data-save]', 'Save the theme is magenta in every theme');
  await magenta(t, '.lx [data-pkg], .lx input[name="lx-comp"]', 'the ticks of the packages and the compilers have the accent of the theme', 'accentColor');
  t.eq((await inThemes(t, '[data-draw-sample], .lx [data-cancel]', 'backgroundColor')).map(x => x[3]), [0, 0, 0], 'drawing a sample and Cancel are quiet');
  const line = () => t.see(() => { const e = document.querySelector('[data-edit-missing]'); return e.getClientRects().length ? e.textContent.trim() : ''; });
  t.has(await line(), /^Not installed here: .+ — see the table$/, 'a line says what this computer lacks of the theme');
  t.lacks(await line(), 'circuitikz', 'and nothing that is not ticked');
  const tick = async name => { await t.press(`[data-pkg="${name}"]`); await later(t, 200); };
  await t.fill('[data-preamble]', '% my unsaved words');
  let slow = first(t, /package-plan/);
  await tick('circuitikz');
  t.has(await line(), 'circuitikz', 'a package ticked is in the line at once, with no save');
  t.eq((await row(t, 'circuitikz')).slice(0, 2), ['for the theme being edited (unsaved)', '○ Asking…'], 'and in the table, asking, for the theme being edited');
  await t.see(() => { const e = document.querySelector('[data-preamble]'); e.focus(); e.setSelectionRange(e.value.length, e.value.length); });
  await t.type(null, ' and more');
  await slow.go();
  t.eq([(await row(t, 'circuitikz'))[4], await t.see(() => document.querySelector('[data-preamble]').value), await focus(t)], ['Get it', '% my unsaved words and more', 'data-preamble'], 'its cost comes, and leaves what was being typed, and the keyboard, where they were');
  await tick('circuitikz');
  t.eq([/circuitikz/.test(await line()), await row(t, 'circuitikz')], [false, []], 'unticked, it is off the line and the table');
  const n = asks(t).length;
  await tick('circuitikz');
  t.eq([(await row(t, 'circuitikz'))[4], asks(t).length], ['Get it', n], 'ticked again, its cost is known, and not asked twice');
  for (const [name, on, what] of [['forest', '[data-package-get]', 'the keyboard on a Get it stays there while another row changes'], ['tipa', '[data-package-get-all]', 'and on Get all while its total changes']]) {
    slow = first(t, /package-plan/);
    await tick(name);
    t.eq(await state(t, name), '○ Asking…', name + ' ticked: its row asks');
    await t.see(s => document.querySelector(s).focus(), on);
    const [was, all] = [await focus(t), await t.text('[data-package-get-all]')];
    await slow.go();
    const now = await focus(t);
    t.eq([(await row(t, name))[4], on === '[data-package-get]' ? now === was : now.startsWith('data-package-get-all='), await t.text('[data-package-get-all]') === all], ['Get it', true, false], what);
  }
  await t.see(() => { scrollTo(0, 0); window.__flash = []; document.addEventListener('animationstart', e => window.__flash.push([e.animationName, e.target.hasAttribute('data-package-panel')]), true); });
  await t.press('[data-save]');
  t.eq([await t.count('section.edit'), (await said(t)).split('Not installed here: ')[0], await middle(t, '[data-package-panel]')], [0, 'Saved the theme default. ', true], 'saved, the editor closes, and the page goes to the packages the theme still lacks and says so');
  t.has(await t.see(() => window.__flash), 'lx-plan-flash', 'they are lit for a moment');
  await t.page.emulateMedia({reducedMotion: 'reduce'});
  await t.press('[data-install]');
  t.eq(await t.see(() => getComputedStyle(document.querySelector('[data-package-panel]')).animationName), 'none', 'but not for somebody who asked for less motion');
});
page('Edit goes to the theme', at(S + 'a full TeX, nothing got'), async t => {
  for (const form of ['desk', 'mobile']) {
    if (form === 'mobile') await t.resize(390, 844);
    await t.see(() => scrollTo(0, 0));
    await t.press('[data-edit="chemistry"]');
    const top = (await t.box('section.edit')).top;
    t.ok(top >= -2 && top < 40, form + ': the editor of the theme is brought to the top of the screen', top);
    t.eq(await t.see(() => document.activeElement.textContent), 'The theme chemistry', form + ': with the keyboard on its name');
    await t.press('.lx [data-cancel]');
  }
});
page('a computer with every package, and a Parseh that has got none', at(S + 'a full TeX, nothing got'), async t => {
  const own = await rows(t, '[data-pkg-rows]'), sys = await rows(t, '[data-pkg-sys]'), names = sys.map(r => r[0]);
  t.eq(own.map(r => [r[0], r[5]]), ['chemfig', 'chemgreek', 'mhchem', 'pgf', 'pgfplots'].map(n => [n, 'Get it']), 'what the themes add is still to be got: only Parseh\'s own copy counts');
  t.eq([await t.shown('[data-pkg-sys-head]'), ['amsmath', 'standalone', 'xcolor'].filter(n => !names.includes(n)), names.filter(n => own.some(r => r[0] === n))], [true, [], []], 'the base is listed apart, as the computer\'s');
  t.all(sys, r => r[2] === '✓ With this computer\'s TeX', 'each of it says so');
  t.eq(await t.count('[data-pkg-sys] button'), 0, 'with nothing to get or to remove');
  const lacks = await t.see(() => Object.fromEntries([...document.querySelectorAll('[data-theme-missing]')].map(d => [d.dataset.themeMissing, d.textContent.trim()])));
  t.eq(lacks, {default: '', chemistry: 'Not installed here: mhchem, chemfig Review packages…', drawing: 'Not installed here: tikz, pgfplots Review packages…'}, 'and each theme says what it lacks, the default nothing');
});
page('the packages a drawing sent for', at(S + 'asked for from a drawing'), async t => {
  t.eq((await Promise.all(['mhchem', 'chemgreek', 'chemfig'].map(n => row(t, n)))).map(r => r[4]), ['Get it', 'Get it', 'Get it'], 'the link of a drawing that was refused opens the page with what it asked for ready to get');
  t.eq([await middle(t, '[data-package-panel]'), await focus(t)], [true, 'data-pkg-said'], 'the packages before the eyes, and the keyboard on what is said of them');
});

/* ---------------- Settings: the drawings kept */
const forgetting = t => t.see(() => { const q = s => document.querySelector('.lx ' + s), b = q('[data-forget-bar]'); return {off: q('[data-forget]').disabled, bar: b.getClientRects().length > 0, said: q('[data-forget-said]').textContent.trim(), bad: q('[data-forget-said]').classList.contains('bad')}; });
const kept = t => t.text('.lx [data-kept]');
page('the drawings nothing uses, forgotten', at(S + 'drawings kept'), async t => {
  t.has(await kept(t), /^5 saved drawings, \d+ kB$/, 'the page counts what a document and an exercise made');
  await t.press('[data-forget]');
  t.eq([await forgetting(t), (await kept(t)).slice(0, 7)], [{off: false, bar: false, said: 'Nothing to forget: every saved drawing is still named by a document, deck or note.', bad: false}, '5 saved'], 'while they are named, none is forgotten, and that is said');
  t.eq(await t.later('the document is deleted, and the deck'), [[true, true], ['italian']], 'both are deleted, the deck only moved to its bin');
  await t.reload();
  t.eq((await kept(t)).slice(0, 7), '5 saved', 'the page still counts what is kept');
  const slow = t.holdAnswer(/latex\/forget/);
  await t.press('[data-forget]', {settle: false});
  await t.drawn();
  t.eq(await forgetting(t), {off: true, bar: true, said: 'Looking through every document, deck and note…', bad: false}, 'while it works a bar says so, and the button is off');
  t.eq(await t.see(() => { const b = document.querySelector('[data-forget-bar]'); return [b.getAttribute('role'), getComputedStyle(b.firstElementChild).animationName]; }), ['progressbar', 'lx-slide'], 'and the bar moves');
  await t.see(() => document.querySelector('[data-forget]').click());
  t.eq(t.wrote(/latex\/forget/).length, 2, 'pressed again, it does not start another search');
  await slow.go();
  t.has((await forgetting(t)).said, /^5 drawings forgotten, \d+ kB freed\.$/, 'then how many went, and what that freed');
  t.eq([await kept(t), (await forgetting(t)).off, (await forgetting(t)).bar], ['0 saved drawings, 0 kB', false, false], 'the page counts none, and the button is ready');
  t.eq(await t.later('what is on the disk'), [], 'and no file of a drawing is left');
});
page('forgetting that goes wrong', at(S + 'drawings kept', {refusals: [/latex\/forget/]}), async t => {
  const silent = t.holdAnswer(/latex\/forget/);
  await t.press('[data-forget]', {settle: false});
  await t.move(59000);
  t.eq((await forgetting(t)).off, true, 'a computer that says nothing is waited for a minute');
  await t.move(2000);
  const now = await forgetting(t);
  t.eq([now.off, now.bar, now.bad, now.said.slice(0, 36)], [false, false, true, 'Parseh did not answer in a minute. I'], 'then given up on, in words, and the button is ready again');
  await silent.go();
  await t.later('the library cannot be read');
  await t.press('[data-forget]');
  t.eq(await forgetting(t), {off: false, bar: false, said: 'The library could not be read.', bad: true}, 'a refusal is said in the server\'s words, as a failure');
});

/* ---------------- Settings on a phone */
page('the LaTeX drawings\' Settings on a phone', at(S + 'nothing is here', {form: 'mobile'}), async t => {
  await t.press('[data-install]');
  t.eq([(await focus(t)).split('=')[0], await middle(t, '[data-package-panel]')], ['data-package-get', true], 'Review packages… goes to them');
  const card = await t.see(() => { const r = document.querySelector('[data-package-row]'), c = [...r.children]; return [getComputedStyle(r).display, c.map(x => getComputedStyle(x).display), c.map(x => getComputedStyle(x, '::before').content.slice(1, -1))]; });
  t.eq(card, ['block', ['grid', 'grid', 'grid', 'grid', 'grid', 'block'], ['Package', 'Needed for', 'State', 'Size', 'Licence', 'Action']], 'each package is a card, with a name to each of its facts');
  t.eq(await t.see(() => { const l = document.querySelector('.tex-status'); return [l.scrollWidth - l.clientWidth, [...l.children].map(r => r.querySelector('dd').getBoundingClientRect().top > r.querySelector('dt').getBoundingClientRect().bottom)]; }), [0, [true, true, true]], 'the facts of a compiler are under its name');
  t.ok(await t.sideways() <= 1, 'the page does not go sideways');
  await t.press('[data-edit="default"]');
  const small = await t.see(() => [...document.querySelectorAll('.lx button, .lx a.plain')].filter(b => b.getClientRects().length).map(b => [b.textContent, Math.round(b.getBoundingClientRect().height)]));
  t.all(small, ([, h]) => h >= 44, 'every button is a finger high');
  t.ok(await t.sideways() <= 1, 'and the page does not go sideways while a theme is edited');
});

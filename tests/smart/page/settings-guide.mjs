// SPDX-License-Identifier: GPL-3.0-or-later
/* THE GUIDE (html-guide/, lib/guidebuild.py): its front page and its contents, its search, its examples, the cloud over a word, its
   drawings; the button that compiles it; and the same as the website has it, with the website's bar.  Opened from the disk with no
   Parseh at all: journey/settings-guide.mjs.  What its door gives and refuses: fn/settings-guide.py. */
import { page } from '../stage.mjs';
import { faint } from './app-looks.mjs';

const G = '/guide/', S = G + 'site/', SHOW = S + 'showcase.html', COLOURS = S + 'dialect/colours-and-pronunciation.html', CODE = S + 'writing-this-guide/code-blocks.html';
const at = {scene: 'guide/served', form: 'desk'}, clip = {allow: ['clipboard-read', 'clipboard-write']}, copied = t => t.see(() => navigator.clipboard.readText());
const theme = async (t, v) => { await t.see(v => { localStorage.setItem('parseh_theme', v); Guide.theme.apply(); }, v); await t.settle(); };
const side = t => t.see(() => { const s = document.querySelector('.g-side'), r = s.getBoundingClientRect(); return {left: Math.round(r.left), right: Math.round(r.right), w: r.width, on: getComputedStyle(s).display !== 'none' && r.right > 0}; });
/* the thing drawn at the middle of `sel` is it, or in it */
const free = (t, sel) => t.see(s => { const e = document.querySelector(s), r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!h && (e.contains(h) || h.contains(e) && h.closest(s) === e); }, sel);
/* name an element by its words, to press it */
const mark = (t, sel, words, as) => t.see(([s, w, as]) => { for (const e of document.querySelectorAll(`[data-${as}]`)) e.removeAttribute('data-' + as); const e = [...document.querySelectorAll(s)].find(e => e.textContent.includes(w)); e.setAttribute('data-' + as, ''); }, [sel, words, as]);
/* where ink begins and ends in the front page's title */
const title = t => t.see(async () => { await document.fonts.ready; const ink = (e, below) => { const i = document.createElement('i'); i.style.cssText = 'display:inline-block;width:0;height:0;vertical-align:baseline'; e.append(i); const base = i.getBoundingClientRect().bottom; i.remove(); const c = getComputedStyle(e), g = document.createElement('canvas').getContext('2d'); g.font = `${c.fontWeight} ${c.fontSize} ${c.fontFamily}`; const m = g.measureText(e.textContent.trim()); return below ? base + m.actualBoundingBoxDescent : base - m.actualBoundingBoxAscent; };
  return ink(document.querySelector('.g-hero h1'), false) - ink(document.querySelector('.g-hero-fa'), true); });

/* ================================================================ the page and its contents */
for (const form of ['desk', 'mobile']) page(`the front page: ${form}`, {...at, form, open: true}, async t => {
  const gap = await title(t); t.ok(gap > 4, `${form}: the Persian word’s dots stay above the heading`, gap);
  const nav = await t.texts('#g-nav a'); t.eq(['Writing this guide', 'The showcase', 'Code blocks'].filter(n => !nav.some(x => x.trim() === n)), [], `${form}: the list of its pages`); t.eq([await t.shown('[data-guide-compile]'), await t.shown('.g-hub'), await t.attr('.g-hub', 'href')], [false, true, '/'], `${form}: compiled, it says nothing of it; and there is a way back to Parseh`);
  t.eq(await t.see(() => [...document.querySelectorAll('.g-top > a, .g-top > button')].filter(e => e.getClientRects().length).filter(e => { const r = e.getBoundingClientRect(), h = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return r.left < 0 || r.right > innerWidth || !e.contains(h); }).map(e => e.className)), [], `${form}: each control of its bar is in the window, and free`);
});
page('the contents beside the text', {...at, open: true}, async t => {
  let s = await side(t); t.eq([s.on, s.w > 200, s.left >= 0], [true, true, true], 'they stand on the left'); await t.press('[data-guide-side]'); t.eq((await side(t)).on, false, '☰ puts them away'); await t.open(SHOW); t.eq((await side(t)).on, false, 'and on the next page they stay away'); await t.press('[data-guide-side]'); s = await side(t); t.eq([s.on, s.w > 200], [true, true], 'till they are called back');
  t.eq([await t.text('.g-side .g-here'), await t.attr('.g-side .g-here', 'aria-current')], ['The showcase', 'page'], 'the page being read is marked'); t.eq(await t.see(() => { const h = document.querySelector('h2.section'); return '#' + h.id === h.querySelector('.g-anchor').getAttribute('href'); }), true, 'a heading’s # is its address');
});
page('the colours', {...at, open: SHOW, storage: {parseh_theme: 'light'}}, async t => {
  const look = () => t.see(() => [document.documentElement.dataset.theme, getComputedStyle(document.body).backgroundColor, getComputedStyle(document.querySelector('.g-article .sheet')).backgroundColor, localStorage.getItem('parseh_theme'), document.documentElement.dataset.sheet]), seen = [];
  for (let i = 0; i < 3; i++) { await t.press('[data-parseh-theme]'); seen.push(await look()); } t.eq(seen.map(x => [x[0], x[2], x[3], x[4]]), [['dark', 'rgb(33, 26, 29)', 'dark', 'dark'], ['sepia', 'rgb(248, 242, 226)', 'sepia', 'sepia'], ['light', 'rgb(255, 255, 255)', 'light', 'paper']], '◐ goes through the three, the sheet the studio’s own in each, and the choice is kept'); t.eq(new Set(seen.map(x => x[1])).size, 3, 'each with its ground');
  t.eq(await t.see(() => [document.querySelector('.g-article .sheet > p'), document.querySelector('.g-top')].map(e => /Pagella/.test(getComputedStyle(e).fontFamily))), [true, false], 'the text in the studio’s letters, the bar in the toolbox’s'); await t.press('[data-parseh-theme]'); await t.open('/'); t.eq(await t.attr('html', 'data-theme'), 'dark', 'chosen here, it is the hub’s too');
});
/* every word of a page on its ground, in each theme; not a colour that the page's author wrote as a number (its examples
   show some), nor a sign that has colours of its own (❌) */
for (const [name, p] of [['the front page', G], ['the showcase, a search open', SHOW], ['colours', COLOURS], ['code', CODE]]) page(`every word is dark enough in every theme: ${name}`, {...at, open: p}, async t => {
  if (p === SHOW) { await t.type('[data-guide-search]', 'nested fences'); await t.settle(); }
  const own = await t.see(() => [...document.querySelectorAll('.g-article [style*="color"]')].map(e => e.textContent.trim()).filter(Boolean));
  for (const v of ['light', 'dark', 'sepia']) {
    await theme(t, v); const f = await faint(t, v, 'body');
    t.eq([f.of > 300, f.out.filter(x => !x.includes('"❌"') && !own.some(o => x.includes(`"${o.slice(0, 30)}"`)))], [true, []], `${name}, ${v}`);
  }
});
page('the search', {...at, open: SHOW}, async t => {
  await t.type('[data-guide-search]', 'nested fences'); t.eq((await t.texts('.g-results a .g-r-t'))[0], 'Code blocks', 'the page that says it comes first'); await t.key('Enter'); await t.settle(); t.eq(await t.see(() => location.pathname), CODE, 'Enter opens it');
  await t.key('/'); await t.type('', 'zzqqxx'); t.has(await t.text('.g-results'), 'No page has all of these words', '/ goes to it from the page; and what is nowhere is said so'); await t.key('Escape'); t.eq([await t.shown('.g-results'), await t.see(() => document.querySelector('[data-guide-search]').value)], [false, ''], 'Esc empties it');
});
page('the contents over the text, on a telephone', {...at, form: 'mobile', open: SHOW}, async t => {
  t.eq((await side(t)).right <= 0, true, 'they wait outside'); await t.press('[data-guide-side]'); await t.move(600); const s = await side(t); t.eq([s.left >= 0, s.right <= 390, await free(t, '.g-side')], [true, true, true], '☰ slides them over the page'); await t.tapAt(Math.round((s.right + 390) / 2), 400); await t.move(600); t.eq((await side(t)).right <= 0, true, 'a tap beside them puts them away'); t.eq(await t.see(() => !!document.elementFromPoint(20, 20).closest('.g-top')), true, 'and the bar is on top');
});
const WALKS = 8;                                               // (one page test alone held the whole run up: 188 pages, one after another)
for (let part = 0; part < WALKS; part++) page(`no page is wider than a telephone, part ${part + 1} of ${WALKS}`, {...at, form: 'mobile', open: true}, async t => {
  const all = await t.see(() => [...document.querySelectorAll('#g-nav a')].map(a => a.pathname)), wide = []; for (const p of all.filter((_, i) => i % WALKS === part)) { await t.open(p); if (await t.sideways() > 0) wide.push(p + ' ' + await t.sideways()); } t.eq([all.length > 60, wide], [true, []], 'every page of this part');
});

/* ================================================================ what a page shows */
page('a page’s examples can be tried', {...at, ...clip, open: SHOW}, async t => {
  t.eq([await t.see(() => { const p = document.querySelector('.g-article .fa-par'); return [p.dir, getComputedStyle(p).direction]; }), await t.count('.g-article .math svg') > 0], [['rtl', 'rtl'], true], 'Persian is laid out right to left, and the formulas are drawn'); t.eq([await t.count('figure.video iframe'), await t.count('a.g-yt, .g-yt-note')], [1, 0], 'a film is in the page');
  await mark(t, '.exercise', 'Which one means', 'one'); await t.press('[data-one] .ex-option[data-correct="1"]'); await t.press('.ex-correct-all'); t.eq([await t.see(() => document.querySelector('[data-one]').classList.contains('correct')), /\d+ \/ \d+ correct/.test(await t.text('.ex-score'))], [true, true], 'a choice is answered and marked, with a score'); await t.reload(); await mark(t, '.exercise', 'Which one means', 'one'); await t.press('[data-one] .ex-option[data-correct="0"]'); await t.press('.ex-correct-all'); t.eq(await t.see(() => document.querySelector('[data-one]').classList.contains('incorrect')), true, 'and a wrong one is marked wrong');
  await mark(t, '.exercise[data-subtype="fill-blanks"] .ex-bank .ex-item', 'کتاب', 'item'); await t.see(() => document.querySelector('[data-item]').closest('.exercise').setAttribute('data-fill', '')); await t.press('[data-item]'); await t.press('[data-fill] .ex-blank'); t.eq(await t.count('[data-fill] .ex-blank .ex-item'), 1, 'a word goes into a blank with two presses');
  t.eq(await t.shown('.ex-flashcard .ex-card-back'), false, 'a card shows its front'); await t.press('.ex-flashcard'); t.eq(await t.shown('.ex-flashcard .ex-card-back'), true, 'pressed, its back'); t.eq(await t.count('.g-example-out[data-lang="ja"] .ex-flashcard'), 1, 'and one is Japanese');
  await t.press('.g-code[data-code="python"] .g-copy'); t.eq([await copied(t), await t.text('.g-code[data-code="python"] .g-copy'), await t.see(() => getComputedStyle(document.querySelector('.g-code[data-code="python"] .g-ln')).userSelect)], [t.notes.python, 'Copied', 'none'], 'Copy takes the lines exactly, without their numbers, and says so');
  await t.press('.g-article img[src$="flashcard.gif"]'); const b = await t.box('.g-lightbox img'); t.ok(b && b.w > 300, 'a picture pressed is large', b); await t.key('Escape'); t.eq(await t.count('.g-lightbox'), 0, 'and Esc puts it away');
  const qr = await t.see(() => { const s = document.querySelector('.g-qr svg'), n = s.viewBox.baseVal.width, on = new Set([...s.querySelector('path').getAttribute('d').matchAll(/M(\d+) (\d+)/g)].map(m => m[1] + ',' + m[2])), xs = [...on].map(c => +c.split(',')[0]), ys = [...on].map(c => +c.split(',')[1]), x0 = Math.min(...xs), y0 = Math.min(...ys), size = Math.max(...xs) - x0 + 1; return {n, x0, y0, size, rows: Array.from({length: size}, (_, y) => Array.from({length: size}, (_, x) => +on.has((x + x0) + ',' + (y + y0))).join(''))}; });
  t.eq([read(qr), qr.x0 >= 4 && qr.y0 >= 4 && qr.n - qr.size - qr.x0 >= 4], ['https://github.com', true], 'the square code says the address it was given, with white all round it');
});
/* a QR code of the smaller versions read as a telephone does: its mask, its zigzag, its bytes (no error in it, so none corrected) */
function read({size, rows}) {
  const v = (size - 17) / 4, m = rows.map(r => [...r].map(Number)), MASKS = [(x, y) => (x + y) % 2, (x, y) => y % 2, (x, y) => x % 3, (x, y) => (x + y) % 3, (x, y) => (Math.floor(y / 2) + Math.floor(x / 3)) % 2, (x, y) => x * y % 2 + x * y % 3, (x, y) => (x * y % 2 + x * y % 3) % 2, (x, y) => ((x + y) % 2 + x * y % 3) % 2];
  let f = 0; for (const [x, y] of [[0, 8], [1, 8], [2, 8], [3, 8], [4, 8]]) f = f << 1 | m[y][x]; f ^= 0b10101; const mask = MASKS[f & 7], al = v > 1 ? 4 * v + 10 : -99, fixed = (x, y) => x < 9 && y < 9 || x > size - 9 && y < 9 || x < 9 && y > size - 9 || x === 6 || y === 6 || Math.abs(x - al) < 3 && Math.abs(y - al) < 3;
  const bits = []; for (let c = size - 1, up = true; c > 0; c -= 2, up = !up) { if (c === 6) c--; for (let i = 0; i < size; i++) for (const x of [c, c - 1]) { const y = up ? size - 1 - i : i; if (!fixed(x, y)) bits.push(m[y][x] ^ +(mask(x, y) === 0)); } }
  const num = (a, n) => parseInt(bits.slice(a, a + n).join(''), 2), n = num(4, 8); return num(0, 4) === 4 ? String.fromCharCode(...Array.from({length: n}, (_, i) => num(12 + 8 * i, 8))) : 'not bytes: ' + num(0, 4);
}
page('a program’s lines, and a list of terms', {...at, ...clip, open: CODE}, async t => {
  await t.see(() => { [...document.querySelectorAll('.g-code')].find(c => c.querySelector('.g-code-lang')?.textContent === 'make').setAttribute('data-make', ''); }); await t.press('[data-make] .g-copy'); t.eq([await copied(t), t.notes.make.includes('\t')], [t.notes.make, true], 'a tab is copied as a tab');
  const [tab, one] = await t.see(() => { const l = [...document.querySelectorAll('[data-make] .g-line')].find(l => l.textContent.startsWith('\t')), x = l.firstChild.nodeType === 3 ? l.firstChild : l.querySelector('*').firstChild, r = document.createRange(), w = (a, b) => { r.setStart(x, a); r.setEnd(x, b); return r.getBoundingClientRect().width; }; return [w(0, 1), w(1, 2)]; }); t.near(tab, 4 * one, 1, 'and is four letters wide');
  await t.open(S + 'writing-this-guide/markdown.html'); t.eq(await t.see(() => { const d = document.querySelector('.g-article dl.g-dl .di:has(dd + dd)'), [a, b, c] = [d.querySelector('dt'), ...d.querySelectorAll('dd')].map(e => e.getBoundingClientRect()); return [b.top >= a.bottom - 1, c.top >= b.bottom - 1, b.left > a.left, c.left === b.left]; }), [true, true, true, true], 'two meanings of a term stand under it, each on its line');
});

/* ================================================================ the cloud over a word */
const PAPER = {light: 'rgb(255, 255, 255)', sepia: 'rgb(248, 243, 230)', dark: 'rgb(33, 26, 29)'};
const cloud = t => t.see(() => { const p = document.querySelector('.fapal'); if (!p || getComputedStyle(p).display === 'none') return null; const w = document.querySelector('[data-word]').getBoundingClientRect(), r = p.getBoundingClientRect();
  return {lang: p.dataset.lang, bg: getComputedStyle(p).backgroundColor, dressed: !!p.closest('.pz') && getComputedStyle(p).borderTopLeftRadius === '99px', fields: [...p.querySelectorAll('.tr-edit')].map(b => { const v = b.querySelector('.tr-val'); return [b.dataset.kind, b.querySelector('.tr-in').placeholder, v.hidden ? null : v.textContent]; }), colours: p.querySelectorAll('button[data-color], input[type="color"], .none').length, saving: /saved|this page only/i.test(p.innerText) || !!document.querySelector('.xp-unsaved, .fapal-here'),
    by: (r.bottom <= w.top + 1 && w.top - r.bottom <= 12 || r.top >= w.bottom - 1 && r.top - w.bottom <= 12) && (Math.abs((r.left + r.right - w.left - w.right) / 2) <= 3 || r.left <= 9 || r.right >= innerWidth - 9), in: r.left >= 0 && r.right <= innerWidth}; });
const word = (t, w) => t.see(w => { for (const e of document.querySelectorAll('[data-word]')) e.removeAttribute('data-word'); const e = typeof w === 'number' ? document.querySelectorAll('.fa[data-fa]')[w] : document.querySelector(`.fa[data-fa="${w}"]`); e.setAttribute('data-word', ''); }, w);
const point = async (t, w) => { await word(t, w); if (t.form === 'desk') await t.over('[data-word]'); else await t.press('[data-word]'); await t.move(600); return cloud(t); };
const leave = async t => { if (t.form === 'desk') await t.page.mouse.move(2, 2); else await t.tapAt(2, 300); await t.move(600); return cloud(t); };
const WORDS = [['تند', 'fa', [['translit', 'transliteration', 'tond']]], ['漢字', 'ja', [['kana', 'kana', 'かんじ'], ['translit', 'rōmaji', null]]], ['日本語', 'ja', [['kana', 'kana', 'にほんご'], ['translit', 'rōmaji', 'nihongo']]], ['la casa', 'it', [['translit', 'pronunciation', 'la càṡa']]]];
for (const [scene, form] of [['guide/served', 'desk'], ['guide/served', 'mobile'], ['guide/on the web', 'desk']]) page(`the cloud over a word: ${scene.slice(6)}, ${form}`, {scene, form, open: COLOURS, storage: {parseh_theme: 'light'}, refusals: [/__status/]}, async t => {
  for (const [w, lang, fields] of WORDS) { const c = await point(t, w); t.eq([c && c.lang, c && c.fields], [lang, fields], `${form}: ${w}: its language’s cloud, with what is known of it`); t.eq([c && c.dressed, c && c.bg, c && c.by, c && c.in, c && c.colours, c && c.saving, await t.sideways() <= 0], [true, PAPER.light, true, true, 0, false, true], `${form}: ${w}: painted as the studio’s, by its word, in the window, offering nothing to change or save`); t.eq(await leave(t), null, `${form}: ${w}: left, it goes`); }
  for (const v of ['sepia', 'dark']) { await theme(t, v); t.eq((await point(t, 'تند'))?.bg, PAPER[v], `${form}: ${v}: on that sheet’s ground`); await leave(t); }
  if (form !== 'desk') return; await t.press('[data-guide-side]'); await t.move(400); t.eq((await point(t, 'تند'))?.by, true, 'with the contents put away it goes with its word'); await leave(t);
  await point(t, await t.see(() => [...document.querySelectorAll('.fa[data-fa]')].findIndex(s => !s.dataset.translit && !s.dataset.kana && !s.parentElement.dataset.translit && !s.parentElement.dataset.kana && s.getClientRects().length && !s.closest('.g-code')))); t.eq(await cloud(t), null, 'a word of which nothing is known opens none');
});
page('what a page carries for the cloud', {...at, open: COLOURS}, async t => {
  const has = () => t.see(() => ({layers: document.querySelectorAll('.g-cloud-layer').length, script: !!document.querySelector('script[src$="_parseh/app.js"]'), langs: JSON.parse(document.getElementById('langs-json')?.textContent || '[]').map(l => l.code), furniture: document.querySelectorAll('.xp-bar, .xp-unsaved, .xp-foot, #toast').length}));
  const h = await has(); t.eq([h.layers, h.script, ['fa', 'ja', 'it'].filter(c => !h.langs.includes(c)), h.furniture], [1, true, [], 0], 'one place for it, the languages it is set in, and nothing of an exported page’s');
  await t.open(S + 'getting-started/installing.html'); t.eq(await has(), {layers: 0, script: false, langs: [], furniture: 0}, 'a page with no such word loads nothing for it');
});
for (let part = 0; part < 3; part++) page(`the cloud on every page that has such a word, part ${part + 1}`, {...at, storage: {parseh_theme: 'light'}}, async t => {
  const all = t.notes.marked, wrong = [], seen = new Set(); for (const p of all.filter((_, i) => i % 3 === part)) { await t.open(S + p);
    const first = await t.see(() => { const out = {}; [...document.querySelectorAll('.fa[data-fa]')].forEach((s, i) => { const w = s.parentElement; if ((s.dataset.translit || s.dataset.kana || w.dataset.translit || w.dataset.kana) && s.getClientRects().length && !s.closest('.exercise, details:not([open])') && !(s.lang in out)) out[s.lang] = i; }); return out; });
    for (const [lang, i] of Object.entries(first)) { const c = await point(t, i), L = t.notes.langs[lang], want = [...(L.kana ? [['kana', L.kana]] : []), ['translit', L.tr]]; seen.add(lang); if (!c || c.lang !== lang || !c.dressed || !c.by || JSON.stringify(c.fields.map(f => f.slice(0, 2))) !== JSON.stringify(want) || !c.fields.some(f => f[2])) wrong.push([p, lang, c]); await leave(t); } }
  t.eq([all.length >= 20, wrong.slice(0, 4)], [true, []], 'on each, in each of its languages, with that language’s names'); t.ok(seen.size > 2, 'more than two languages', [...seen]);
});

/* ================================================================ drawings */
const DRAWN = ['dialect/latex-drawings.html', 'dialect-exercises/latex.html'], PICS = '.g-article figure.latex img, .g-article img.latex-inline';
const ink = async (t, sel) => { await t.see(s => { for (const e of document.querySelectorAll('[data-ink]')) e.removeAttribute('data-ink'); document.querySelector(s).setAttribute('data-ink', ''); }, sel); await t.bring('[data-ink]'); const png = (await t.page.locator('[data-ink]').screenshot()).toString('base64');
  return t.see(async b => { const i = new Image(); i.src = 'data:image/png;base64,' + b; await i.decode(); const c = document.createElement('canvas'); c.width = i.width; c.height = i.height; const g = c.getContext('2d'); g.drawImage(i, 0, 0); const d = g.getImageData(0, 0, c.width, c.height).data; let n = 0, light = 0, dark = 255; for (let k = 0; k < d.length; k += 4) if (Math.max(...[0, 1, 2].map(j => Math.abs(d[k + j] - d[j]))) >= 90) { const l = (d[k] + d[k + 1] + d[k + 2]) / 3; n++; light = Math.max(light, l); dark = Math.min(dark, l); } return {n, light, dark}; }, png); };
for (const form of ['desk', 'mobile']) for (const v of ['light', 'sepia', 'dark', 'the device’s own dark']) page(`the drawings, ${form}: ${v}`, {...at, form, dark: v.includes('own'), storage: {...(v.includes('own') ? {} : {parseh_theme: v}), parseh_guide_side: 'closed'}}, async t => {
  const box = () => t.see(() => { const e = document.querySelector('.g-article .g-example'), s = getComputedStyle(e); return [s.borderTopWidth, s.borderTopStyle, s.borderTopLeftRadius, s.backgroundColor, s.overflow, getComputedStyle(e.querySelector('.g-example-out')).padding].join(); }); await t.open(S + 'dialect/mathematics.html'); const plain = await box();
  for (const p of DRAWN) { await t.open(S + p); await t.see(async s => { const all = [...document.querySelectorAll(s)]; all.forEach(i => { i.loading = 'eager'; }); await Promise.all(all.map(i => i.decode().catch(() => {}))); }, PICS); await t.settle();
    const f = await t.see(s => { const r = e => e.getBoundingClientRect(), pics = [...document.querySelectorAll(s)], ex = [...document.querySelectorAll('.g-article .g-example')].filter(e => e.querySelector('.g-example-out figure.latex, .g-example-out img.latex-inline'));
      return {n: pics.length, blank: pics.filter(i => !i.naturalWidth).length, raw: document.querySelectorAll('.latex-fail, .latex-inline-src').length + +/shown here as it is written/.test(document.body.innerText) + [...document.querySelectorAll('.g-article .exercise .ex-item, .g-article .exercise .ex-option, .g-article .exercise .ex-match-drop')].filter(c => /[$\\]/.test(c.innerText)).length, blocks: ex.filter(e => e.querySelector('.g-example-out figure.latex')).length, marks: ex.filter(e => e.querySelector('.g-example-out img.latex-inline')).length, loose: [...document.querySelectorAll('figure.latex')].filter(e => !e.closest('.g-example-out')).length,
        odd: ex.filter(e => { const b = r(e), c = r(e.querySelector('.g-code')), o = r(e.querySelector('.g-example-out')), i = r(e.querySelector('.g-example-out img')); return c.bottom > o.top + 1.5 || i.left < o.left - 1.5 || i.right > o.right + 1.5 || i.top < o.top - 1.5 || i.bottom > o.bottom + 1.5 || o.right > b.right + 1.5 || o.bottom > b.bottom + 1.5 || b.bottom - i.bottom <= 3 || e.querySelector('.g-example-label').textContent !== 'Result'; }).length}; }, PICS);
    t.eq([f.n >= 5, f.blank, f.raw, f.odd, await t.sideways() <= 0], [true, 0, 0, 0, true], `${form}: ${p}: every drawing is a picture, none its LaTeX, each in its box under its source`); t.eq(await box(), plain, `${form}: ${p}: the box every example has`); if (p === DRAWN[0]) t.eq([f.blocks, f.marks, f.loose], [3, 2, 0], `${form}: three blocks and two in a line`); }
  await t.open(S + DRAWN[0]); for (const s of ['.g-example-out figure.latex', '.g-example-out img.latex-inline']) { const i = await ink(t, s), dark = v.includes('dark'); t.ok(i.n > 20 && (dark ? i.light > 150 : i.dark < 90), `${form}: ${s.includes('figure') ? 'a block' : 'one in a line'} is seen: ${dark ? 'light' : 'dark'} ink on the sheet`, i); }
});
page('an exercise of drawings', {...at, open: S + DRAWN[1]}, async t => {
  const FILL = '.exercise[data-subtype="fill-blanks"]', item = s => `${FILL} .ex-bank .ex-item:has(img[data-latex-src="${s}"])`, blank = n => `${FILL} .ex-blank[data-slot="${n}"]`; t.eq([await t.count(`${FILL} .ex-blank`), await t.count(`${FILL} .ex-bank .ex-item img`)], [2, 4], 'two blanks and four drawings');
  await t.press(item('$1$')); await t.press(blank('first')); await t.press(blank('second')); await t.press(`${FILL} .ex-cloud-pick:has(img[data-latex-src="$0$"])`); await t.press('.ex-correct-all'); t.eq(await t.see(s => [document.querySelector(s).classList.contains('correct'), document.querySelectorAll(s + ' .ex-blank.answer-correct img').length], FILL), [true, 2], 'put in, and chosen from the cloud, they are right by what was written');
  await t.reload(); await t.see(s => document.querySelector(s).focus(), item('$2$')); await t.key('Enter'); await t.see(s => document.querySelector(s).focus(), blank('first')); await t.key('Enter'); t.eq(await t.count(blank('first') + ' .ex-item'), 1, 'from the keyboard: Enter takes one, and puts it'); await t.press('.ex-correct-all'); t.eq(await t.see(([f, b]) => [document.querySelector(f).classList.contains('incorrect'), document.querySelector(b).classList.contains('answer-wrong')], [FILL, blank('first')]), [true, true], 'and a wrong one is marked');
  await t.see(() => document.querySelectorAll('.ex-flashcard')[1].setAttribute('data-card', '')); await t.press('[data-card]'); t.eq([/aspirin/.test(await t.text('[data-card] .ex-card-back')), await t.count('[data-card] .ex-card-back img.latex-inline')], [true, 1], 'a card with a drawing turns to its words and a formula');
});

/* ================================================================ compiled from the page */
page('the guide is compiled from its front page', {scene: 'guide/not compiled yet', form: 'desk', open: '/', refusals: [/\/guide\/site\//]}, async t => {
  const says = () => t.text('[data-guide-compile]'), go = async () => { await t.press('[data-guide-compile] [data-compile]'); }; t.eq([(await t.text('.parseh-bar .parseh-btn')).trim(), await t.attr('.parseh-bar .parseh-btn', 'href')], ['guide', '/guide/'], 'the hub’s guide button leads there'); await t.press('.parseh-bar .parseh-btn'); await t.settle(); t.eq(await t.see(() => location.pathname), G, 'to its front page');
  t.has(await says(), 'has not been compiled yet', 'it says it has never been compiled'); await go(); t.has(await t.text('#parseh-activity .pa-pill'), 'Compiling the guide', 'pressed, what goes on says so'); const j = await t.get('/__activity'); t.eq(j.running.filter(e => e.kind === 'compile').map(e => [e.label, e.page]), [['Compiling the guide', G]], 'and every other page can say it');
  for (let i = 0; i < 20 && !await t.count('#g-nav a'); i++) await t.move(1000); await t.settle(); t.eq([await t.count('#g-nav a') > 60, await t.shown('[data-guide-compile]')], [true, false], 'done, the page opens on its contents'); const st = await t.get(G + '__status'); t.eq([st.built, st.stale, st.ok], [true, false, true], 'compiled, and up to date');
  await t.later('a page is changed'); await t.reload(); t.has(await says(), 'from older pages', 'a page changed since: it offers to do it again'); await go(); for (let i = 0; i < 20 && await t.shown('[data-guide-compile]'); i++) await t.move(1000); await t.open(CODE); t.has(await t.text('.g-article'), 'A line added after the compile.', 'and the new line is there');
  await t.later('a page is broken'); await t.open(G); await go(); for (let i = 0; i < 20 && !/failed/.test(await says()); i++) await t.move(1000); await t.settle(); t.eq([/The last compile failed/.test(await says()), /ref: no page 'nowhere\.md'/.test(await says()), (await t.texts('#g-nav a')).some(x => x.trim() === 'A broken page')], [true, true, true], 'one that fails says so, and why; the pages it wrote are there');
});

/* ================================================================ on the web */
for (const form of ['desk', 'mobile']) for (const dark of [false, true]) page(`on the web, the website’s bar: ${form}${dark ? ', dark' : ''}`, {scene: 'guide/on the web', form, dark, refusals: [/__status/]}, async t => {
  const phone = form === 'mobile', bar = () => t.see(() => { const q = s => document.querySelector(s), r = e => { const x = e.getBoundingClientRect(); return {top: Math.round(x.top), bottom: Math.round(x.bottom), left: x.left, right: x.right}; }, b = q('.ps-bar'), kids = [...b.querySelectorAll('a, button')].filter(e => e.getClientRects().length), i = document.createElement('i'); i.style.cssText = 'background-color:var(--accent);color:var(--accent-fg)'; document.body.append(i); const w = getComputedStyle(i), c = getComputedStyle(b), worn = [c.backgroundColor === w.backgroundColor, c.color === w.color, c.backgroundColor]; i.remove();
    return {bar: r(b), top: r(q('.g-top')), side: r(q('.g-side')), worn, pinned: /fixed|sticky/.test(c.position), n: document.querySelectorAll('.ps-bar').length, kids: kids.length, out: kids.filter(e => { const x = r(e); return x.left < -.5 || x.right > innerWidth + .5 || x.bottom > r(b).bottom + .5; }).length, name: getComputedStyle(q('.ps-name')).display !== 'none', links: [q('.ps-home').href, ...[...b.querySelectorAll('.ps-nav a')].map(a => a.textContent + ' ' + a.href)], here: q('.ps-nav a[aria-current]').textContent}; });
  for (const p of [G, S + 'books/index.html']) { await t.open(p); await t.see(() => document.fonts.ready.then(() => true)); await t.settle(); const what = p === G ? 'the front page' : 'a page', H = phone ? 44 : 56, W = t.notes.website, b = await bar(); t.eq([b.n, b.bar.top, b.bar.bottom, b.top.top, b.top.bottom, b.pinned], [1, 0, H, H, H + 48, false], `${form}: ${what}: one bar at the top, the guide’s own under it`); t.eq([b.kids, b.out, await t.sideways() <= 0, b.name], [5, 0, true, !phone], `${form}: ${what}: all of it in the window${phone ? ', the name put away' : ''}`);
    t.eq([b.worn[0], b.worn[1], b.worn[2] === 'rgb(190, 52, 85)'], [true, true, !dark], `${form}: ${what}: in the guide’s own colours`); t.eq([b.here, b.links[0], b.links.slice(1).map(l => l.replace(/http:\/\/[^/]+/, ''))], ['Guide', W, ['Guide /guide/index.html', `Examples ${W}examples/`, `Downloads ${W}downloads/`]], `${form}: ${what}: it leads to the website, and Guide is where one is`); t.eq(await t.see(phone => [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family).filter(f => /Nastaliq/.test(f) || !phone && /Chorus/.test(f)).length >= (phone ? 1 : 2), phone), true, `${form}: ${what}: its letters came with it`);
    t.eq([await t.shown('.g-hub'), await t.shown('[data-guide-compile]')], [false, false], `${form}: ${what}: no way to a Parseh that is not there, and nothing to compile`); const h = await t.see(() => { const r = document.querySelector('h1').getBoundingClientRect(), e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return [r.top > 90, !!e && !!e.closest('main')]; }); t.eq(h, [true, true], `${form}: ${what}: the heading is under them both`);
    if (phone) { await t.press('[data-guide-side]'); await t.move(600); const o = await bar(); t.eq([o.side.left >= 0, o.side.top >= o.top.bottom - 1, o.side.right > 200, await free(t, '[data-guide-side]')], [true, true, true, true], `${form}: ${what}: the contents open under the bars, and ☰ can be pressed again`); } else t.eq([b.side.top >= b.top.bottom - 1, b.side.bottom <= 801], [true, true], `${form}: ${what}: the contents under them, in the window`);
    await t.type('[data-guide-search]', 'exercise'); t.eq([await t.count('.g-results a') > 0, await free(t, '.g-results a')], [true, true], `${form}: ${what}: the search finds, where a press reaches it`); await t.key('Escape'); if (phone) { await t.key('Escape'); await t.move(600); t.eq((await side(t)).right <= 0, true, `${form}: ${what}: Esc puts the contents away`); }
    await t.see(() => { scrollTo(0, 700); }); await t.settle(); await t.move(300); let s = await bar(); t.eq([s.bar.bottom <= 0, s.top.top], [true, 0], `${form}: ${what}: down the page the website’s bar goes and the guide’s stays`); if (phone) { await t.press('[data-guide-side]'); await t.move(600); s = await bar(); t.eq([s.side.left >= 0, s.side.top], [true, 48], `${form}: ${what}: and the contents open right under it`); await t.tapAt(370, 700); await t.move(600); } else t.eq([s.side.top, Math.abs(s.side.bottom - 800) < 2], [48, true], `${form}: ${what}: and the contents fill the window`); }
});
page('on the web, from page to page', {scene: 'guide/on the web', form: 'desk', open: true, refusals: [/__status/]}, async t => {
  await mark(t, '#g-nav a', 'The showcase', 'go'); await t.see(() => { for (let d = document.querySelector('[data-go]').closest('details'); d; d = d.parentElement.closest('details')) d.open = true; }); await t.press('[data-go]'); await t.settle(); t.eq([await t.see(() => location.pathname), await t.count('.exercise') > 5, await t.see(() => getComputedStyle(document.querySelector('.g-article .sheet')).boxShadow !== 'none')], [SHOW, true, true], 'a page opens, dressed, its exercises drawn'); await t.press('a.g-prev'); await t.settle(); t.eq(await t.see(() => location.pathname.startsWith('/guide/') && !location.pathname.endsWith('showcase.html')), true, 'and the one before it');
});

/* a site of GitHub's own lies under its repository's name: the published pages are opened there and followed, none written for it */
for (const form of ['desk', 'mobile']) page(`on the web, under a folder named Parseh: ${form}`, {scene: 'guide/on the web, another folder', form, open: true}, async t => {
  const at = () => t.see(() => location.pathname), dressed = () => t.see(() => getComputedStyle(document.querySelector('.g-article .sheet')).boxShadow !== 'none');
  await mark(t, '#g-nav a', 'The showcase', 'go');
  await t.see(() => { for (let d = document.querySelector('[data-go]').closest('details'); d; d = d.parentElement.closest('details')) d.open = true; });
  if (form === 'mobile') { await t.press('[data-guide-side]'); await t.move(600); }
  await t.press('[data-go]'); await t.settle();
  t.eq([await at(), await dressed(), await t.count('.exercise') > 5], ['/Parseh/site/showcase.html', true, true], `${form}: a page chosen from the contents opens, dressed, its exercises drawn`);
  t.ok(await t.count('figure.video iframe') > 0 && !await t.count('a.g-yt'), `${form}: and its film has the player`);
  await t.press('a.g-prev'); await t.settle();
  t.eq([/^\/Parseh\/site\//.test(await at()), await at() !== '/Parseh/site/showcase.html', await dressed()], [true, true, true], `${form}: the way back leads to the page before it, in the same folder`);
  await t.open('/Parseh/site/books/levels.html');
  t.eq(await t.see(async () => { const own = [...document.querySelectorAll('.g-article img')].filter(i => i.src.startsWith(location.origin)); for (const i of own) i.loading = 'eager'; await Promise.all(own.map(i => i.decode().catch(() => 0))); return [own.length > 1, own.filter(i => !i.naturalWidth).map(i => i.src)]; }), [true, []], `${form}: the pictures of a page are there`);
  const to = await t.see(() => { const a = [...document.querySelectorAll('.g-article a[href]')].find(a => a.origin === location.origin && a.pathname !== location.pathname && a.getClientRects().length && a.textContent.trim()); a.setAttribute('data-link', ''); return a.pathname; });
  await t.press('[data-link]'); await t.settle();
  t.eq([/^\/Parseh\/site\//.test(to), await at(), await t.count('h1')], [true, to, 1], `${form}: a link in the text leads to its page`);
  if (form === 'mobile') { await t.press('[data-guide-side]'); await t.move(600); }          // (it waits with the contents)
  await t.type('[data-guide-search]', 'nested fences'); await t.key('Enter'); await t.settle();
  t.eq(await at(), '/Parseh/site/writing-this-guide/code-blocks.html', `${form}: and what the search finds to its own`);
});

/* ================================================================ in Android's app */
/* its clock and its notch: the app says what they take (MainActivity, deliverInsets), and a touch there is Android's, never the page's */
const EDGES = {phone: [{top: 52, right: 0, bottom: 24, left: 0}], 'phone-sideways': [{top: 24, right: 0, bottom: 21, left: 52}, {top: 24, right: 52, bottom: 21, left: 0}], 'tablet-sideways': [{top: 24, right: 0, bottom: 21, left: 52}, {top: 24, right: 52, bottom: 21, left: 0}]};
/* what is drawn in the edges: the bar's buttons, a list's rows, the words */
const under = (t, e, sel) => t.see(([e, sel]) => { const out = []; let of = 0; for (const x of document.querySelectorAll(sel)) { if (!x.checkVisibility({visibilityProperty: true}) || x.closest('.g-skip')) continue;
  const r = x.getBoundingClientRect(), stuck = x.closest('.g-top,.g-lightbox'); if (r.width < 2 || r.right <= 0) continue; of++;
  if (r.left < e.left - .5 || r.right > innerWidth - e.right + .5 || (stuck && r.top < e.top - .5)) out.push(`${x.tagName.toLowerCase()}.${x.className} «${x.textContent.trim().slice(0, 20)}» ${Math.round(r.left)}–${Math.round(r.right)}, ${Math.round(r.top)}`); }
  return {out: out.slice(0, 5), of: of > 0}; }, [e, sel]);
const CLEAR = [{out: [], of: true}], BAR = '.g-top > *:not(.g-sp)', READ = '.g-article :is(p,h1,h2,h3,li), .g-sheet :is(p,h1,h2,li), .g-side a, .g-side input';
for (const [form, edges] of Object.entries(EDGES)) for (const [name, path] of [['the front page', G], ['a page', SHOW]]) page(`in the app, clear of the clock and the notch: ${name}, ${form}`, {...at, form, open: path}, async t => {
  const box = () => t.see(() => [...document.querySelectorAll('.g-top, .g-top > *, .g-layout, .g-side, .g-main')].map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, e.matches('.g-layout,.g-main') ? '' : r.height].map(x => x && Math.round(x)).join(' '); }));     // (a page grows as its pictures come)
  const before = await box();
  for (const e of edges) {
    const at = e.right ? 'the notch at the right' : e.left ? 'the notch at the left' : 'upright';
    await t.see(e => { if (window.ParsehPage) ParsehPage.setInsets(e); }, e); await t.settle();
    t.eq([await under(t, e, BAR)], CLEAR, `${at}: the bar's buttons are under the clock, never in it`);
    t.eq([await under(t, e, READ)], CLEAR, `${at}: no word is under the notch`);
    await t.see(() => scrollTo({top: 900, behavior: 'instant'})); await t.settle();
    t.eq([await under(t, e, BAR)], CLEAR, `${at}: nor once the page has gone down`);
    await t.see(() => scrollTo({top: 0, behavior: 'instant'})); await t.settle();
    if (form !== 'phone' && await t.see(() => innerWidth > 900)) continue;       // (the contents stand beside the text)
    await t.press('[data-guide-side]'); await t.move(600);
    t.eq([(await under(t, e, '.g-side a, .g-side input')), await free(t, '.g-side input')], [CLEAR[0], true], `${at}: ☰ brings the contents, clear of the notch`);
    t.eq(await t.see(top => document.querySelector('.g-side').getBoundingClientRect().top >= top + 40, e.top), true, `${at}: under the bar`);
    t.eq([await t.see(() => ParsehPage.onBack()), await t.see(() => document.documentElement.classList.contains('g-drawer'))], [true, false], `${at}: back puts them away`);
    await t.move(600);
  }
  t.eq(await t.see(() => { ParsehPage.onResume(); return ParsehPage.onBack(); }), false, 'with nothing open, back is the app\'s own');
  await t.see(() => ParsehPage.setInsets({top: 0, right: 0, bottom: 0, left: 0})); await t.settle();
  t.eq(await box(), before, 'the edges gone, all is where it was');
});
page('in the app, a picture large', {...at, form: 'phone-sideways', open: SHOW}, async t => {
  const e = EDGES['phone-sideways'][1]; await t.see(e => { if (window.ParsehPage) ParsehPage.setInsets(e); }, e);
  await t.press('.g-article img[src$="flashcard.gif"]');
  t.eq([await under(t, e, '.g-lightbox > *')], CLEAR, 'the picture and its Close are clear of the edges');
  t.eq([await t.see(() => ParsehPage.onBack()), await t.count('.g-lightbox')], [true, 0], 'back closes it');
});

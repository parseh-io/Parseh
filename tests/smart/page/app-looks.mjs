// SPDX-License-Identifier: GPL-3.0-or-later
/* WHAT EVERY PAGE OF THE APP MODE IS LOOKED AT FOR (docs/app-ui.md part one), read in the page as it stands: no test is
   here, the page tests beside it ask these.  Each look answers with the list of what is wrong and how many
   things it looked at, so that a look at nothing is not a green one. */
import { ROOT } from '../stage.mjs';

const CONTROLS = 'a[href],button,input:not([type=hidden]),select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=switch],[role=tab],[role=menuitem],[role=radio],[tabindex]:not([tabindex="-1"])';

/* the page's own tools for the looks below, put on it once a page */
export function eyes(controls) {
  const E = window.__eyes = {controls};
  E.say = el => { const t = (el.getAttribute('aria-label') || el.textContent || el.getAttribute('title') || '').trim().replace(/\s+/g, ' ').slice(0, 30);
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '') + (t ? ' «' + t + '»' : ''); };
  // to be seen, a word kept for a screen reader only (1 px, clipped) aside
  E.vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && !(r.width <= 1 && r.height <= 1); };
  E.on = r => r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
  /* the controls on the screen, each by a number of its own */
  let n = 0; const ids = new WeakMap();
  E.byId = new Map();
  E.seen = () => [...document.querySelectorAll(controls)].filter(e => E.vis(e) && +getComputedStyle(e).opacity !== 0 && E.on(e.getBoundingClientRect()))
    .map(e => { if (!ids.has(e)) { ids.set(e, ++n); E.byId.set(n, e); } return ids.get(e); });
  /* a tap area under 48 px (3.1): links inside running text are exempt; a tick's is its label */
  E.small = () => { let of = 0; const out = [];
    for (const el of document.querySelectorAll(controls)) {
      if (!el.getClientRects().length || getComputedStyle(el).visibility === 'hidden') continue;
      let box = el.getBoundingClientRect();
      if (!E.on(box)) continue;
      if (el.tagName === 'A' && el.parentElement.closest('p,li,dd,td,.sheet') && el.parentElement.textContent.trim().length > el.textContent.trim().length + 20) continue;
      const lab = el.closest('label');
      if (lab && (el.type === 'checkbox' || el.type === 'radio')) box = lab.getBoundingClientRect();
      of++;
      if (box.width < 47.5 || box.height < 47.5) out.push(E.say(el) + ' ' + Math.round(box.width) + 'x' + Math.round(box.height));
    }
    return {out, of}; };
  /* what a fixed or a sticky bar draws that can be tapped, outside the insets (3.7).  A bar's own ground may run under one */
  E.edges = ins => { const W = innerWidth, H = innerHeight, out = [], done = new Set(); let of = 0;
    for (const f of [...document.querySelectorAll('body *')].filter(e => /^(fixed|sticky)$/.test(getComputedStyle(e).position)))
      for (const c of [f, ...f.querySelectorAll(controls)]) {
        if (done.has(c) || !c.matches(controls)) continue;
        done.add(c);
        const r = c.getBoundingClientRect(), cs = getComputedStyle(c);
        if (!r.width || !r.height || cs.visibility === 'hidden' || +cs.opacity === 0 || !E.on(r)) continue;
        // out of sight in a box that scrolls; a row of a list that scrolls is brought clear of an edge by scrolling it: its sides count
        let hid = false, scrolls = false;
        for (let s = c.parentElement; s && s !== document.body && !hid; s = s.parentElement) {
          const o = getComputedStyle(s), b = s.getBoundingClientRect();
          if (/(auto|scroll|hidden|clip)/.test(o.overflowX + o.overflowY) && (r.bottom <= b.top + 1 || r.top >= b.bottom - 1 || r.right <= b.left + 1 || r.left >= b.right - 1)) hid = true;
          if (f.contains(s) && /(auto|scroll)/.test(o.overflowY) && s.scrollHeight > s.clientHeight + 1) scrolls = true;
        }
        if (hid) continue;
        of++;
        const bad = [!scrolls && r.top < ins.top - 0.5 && 'top ' + Math.round(r.top), !scrolls && r.bottom > H - ins.bottom + 0.5 && 'bottom ' + Math.round(H - r.bottom),
          r.left < ins.left - 0.5 && 'left ' + Math.round(r.left), r.right > W - ins.right + 0.5 && 'right ' + Math.round(W - r.right)].filter(Boolean);
        if (bad.length) out.push(E.say(c) + ' [' + bad.join(', ') + ']');
      }
    return {out, of}; };
  /* what sticks out past the page's width, the innermost of it */
  E.past = () => { const W = document.documentElement.clientWidth, held = e => { for (let p = e.parentElement; p && p !== document.body; p = p.parentElement) if (getComputedStyle(p).overflowX !== 'visible') return true; return false; };
    const wide = [...document.body.querySelectorAll('*')].filter(e => e.checkVisibility() && e.getClientRects().length && e.getBoundingClientRect().right + scrollX > W + 1 && !held(e));
    return wide.filter(e => !wide.some(x => x !== e && e.contains(x))).slice(0, 4).map(e => `${E.say(e)} to ${Math.round(e.getBoundingClientRect().right)} of ${W}`).join('; '); };
  /* text cut by a hidden overflow (3.12); a preview of two lines or more is one on purpose */
  E.cut = () => { const out = []; let of = 0;
    for (const el of document.querySelectorAll('body *')) {
      if (!el.getClientRects().length) continue;
      const cs = getComputedStyle(el);
      if (!/(hidden|clip)/.test(cs.overflowX) && cs.textOverflow !== 'ellipsis' && !(+cs.webkitLineClamp > 0)) continue;
      if (![...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()) && !(el.children.length === 1 && !el.children[0].children.length && el.textContent.trim())) continue;
      const r = el.getBoundingClientRect();
      if (r.bottom <= 0 || r.top >= innerHeight || !r.width || el.clientWidth <= 2 || el.clientHeight <= 2 || +cs.webkitLineClamp >= 2) continue;
      of++;
      if (el.scrollWidth > el.clientWidth + 1) out.push(E.say(el) + ' ' + el.scrollWidth + '>' + el.clientWidth);
    }
    return {out, of}; };
  /* THE ONE APP BAR (the owner's decision 1) and the page's headings */
  E.bar = () => { const {vis} = E, bars = [...document.querySelectorAll('.dk-bar')].filter(vis), b = bars[0], text = e => e ? e.textContent.trim() : '';
    const out = {n: bars.length, iw: innerWidth, sw: document.scrollingElement.scrollWidth};
    if (!b) return out;
    const r = b.getBoundingClientRect(), q = s => b.querySelector(s), ctl = [...b.querySelectorAll('a[href],button')].filter(vis), back = q('.dk-bar-back'), title = q('.dk-bar-title'), home = q('[data-dk-bar-item=home]');
    const h = home && vis(home) && home.getBoundingClientRect(), hit = h && document.elementFromPoint(h.x + h.width / 2, h.y + h.height / 2), said = title && vis(title) ? text(title) : '';
    return Object.assign(out, {rows: new Set(ctl.map(c => Math.round(c.getBoundingClientRect().top))).size, names: ctl.map(c => (c.getAttribute('aria-label') || text(c)).slice(0, 24)),
      over: ctl.filter(c => { const q = c.getBoundingClientRect(); return q.right > innerWidth + 0.5 || q.left < -0.5; }).length,
      back: back && vis(back) ? back.getAttribute('aria-label') || '' : null, brand: !!q('.dk-bar-brand'), gear: !!q('.dk-bar-gear') && vis(q('.dk-bar-gear')), title: text(title), titleShown: !!said,
      home: h ? {small: Math.min(h.width, h.height) < 48, label: home.getAttribute('aria-label') || '', title: home.title, href: home.getAttribute('href'), under: !(hit === home || home.contains(hit))} : null,
      // the bar's title beside the page's own heading of the same words (a preview of the document written is not the page's)
      twice: said ? [...document.querySelectorAll('h1,h2')].filter(h => !b.contains(h) && !h.closest('.preview-pane') && vis(h) && text(h) === said)
        .filter(h => { const q = h.getBoundingClientRect(); return q.top >= r.bottom - 1 && q.top < innerHeight; }).map(h => h.tagName + ' ' + said) : [],
      own: [...document.querySelectorAll('body > .parseh-bar, body > header.m-topbar, body > header.topbar, [data-parseh-theme], .m-home, a.hublink')].filter(e => vis(e) && !b.contains(e)).map(E.say),
      backs: [...document.querySelectorAll('.dk-back, .m-back')].filter(e => vis(e) && !b.contains(e)).map(E.say),
      strip: [...document.querySelectorAll('.m-vfull')].filter(e => vis(e) && !e.closest('.dk-bar')).length,
      h1: [...document.querySelectorAll('h1')].filter(vis).filter(h => h.scrollWidth > h.clientWidth + 1).map(h => text(h).slice(0, 30) + ' ' + h.scrollWidth + '>' + h.clientWidth)}); };
  /* the topmost dialog on the screen: its name, and whether the focus is in it */
  E.dialog = () => { const d = [...document.querySelectorAll('[role=dialog],[role=alertdialog],dialog[open]')].filter(e => E.vis(e) && E.on(e.getBoundingClientRect())).pop();
    return d ? {name: (d.getAttribute('aria-label') || (document.getElementById(d.getAttribute('aria-labelledby') || '') || {}).textContent || '').trim(), focusIn: d.contains(document.activeElement), cls: String(d.className)} : null; };
  /* where the ⚙ sheet stands, and its last row */
  E.gear = () => { const pn = [...document.querySelectorAll('.pg-panel')].find(e => !e.hidden && e.getClientRects().length); if (!pn) return null;
    const r = pn.getBoundingClientRect(), W = innerWidth, form = document.documentElement.dataset.form, kids = [...(pn.querySelector('.pg-foot') || pn).children].filter(e => !e.hidden), last = kids[kids.length - 1];
    const edge = {l: Math.round(r.left), r: Math.round(W - r.right), t: Math.round(r.top), b: Math.round(innerHeight - r.bottom), w: Math.round(r.width)};
    const right = edge.r <= 1 && edge.t <= 1 && edge.b <= 1 && edge.l > 0;
    return {form, edge, place: pn.classList.contains('pg-sheet') && (form === 'narrow' ? edge.b <= 1 && edge.l <= 1 && edge.r <= 1 : form === 'short' ? right && edge.w <= Math.max(340, W / 2) + 1 : right && edge.w >= 399 && edge.w <= 481),
      explain: !window.ParsehExplain || !!(last && last.classList.contains('pg-explain') && last.textContent.trim() === 'Explain the buttons' && last.previousElementSibling && last.previousElementSibling.classList.contains('px-guide-foot'))}; };
  /* a side sheet and what is read (decision 5): on every form but narrow no line of the page reaches under it */
  E.beside = sel => { const s = [...document.querySelectorAll(sel)].find(e => e.getClientRects().length && getComputedStyle(e).position === 'fixed'), form = document.documentElement.dataset.form;
    if (!s) return {form, under: ['no sheet']};
    const left = Math.round(s.getBoundingClientRect().left), lines = [...document.querySelectorAll('main p, main .pass, main h2')].filter(e => { const r = e.getBoundingClientRect(); return r.height && E.on(r); });
    return {form, of: lines.length, under: form === 'narrow' ? [] : lines.filter(e => e.getBoundingClientRect().right > left + 1).map(E.say)}; };
  /* every place on the page: what a theme may not move */
  E.places = () => [...document.querySelectorAll('body *')].filter(e => e.getClientRects().length).map(e => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map(Math.round).join(' '); });
  /* what the page shows: its words, the titles and labels of what is drawn, its links as the page would follow them, the marks of the app's frame */
  E.shows = () => { const vis = e => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden', all = s => [...document.querySelectorAll(s)].filter(vis), h = document.documentElement;
    const words = document.body.innerText.split('\n').map(x => x.trim()).filter(Boolean), labels = all('[title],[aria-label],[placeholder]').flatMap(e => ['title', 'aria-label', 'placeholder'].map(k => e.getAttribute(k)).filter(Boolean)).map(x => '[title/label] ' + x);
    return {marks: [h.dataset.app, h.dataset.mode, !!window.ParsehBridge && !!window.ParsehPage], words: [...words, ...labels],
      web: all('[data-parseh-mode],.m-appdoor,[data-parseh-install],a[href^="/m/install"],.kp-btn,.kp-pair,.kp-sheet,[class*="kp-chip"],.m-takeout,.m-giveback').map(E.say)
        .concat(window.ParsehKeep && !window.ParsehKeep.app ? ['the keep layer'] : [], all('.pg-panel *').filter(e => /^\s*Interface\s*$|Browser or mobile/i.test(e.textContent)).map(E.say)),
      links: all('a[href]').map(a => { let to = a.getAttribute('href'); try { const {route} = Parseh.mode; to = route(to); } catch (_) { /* a page without it */ } const u = new URL(to, location.href); return u.origin === location.origin ? u.pathname + u.search : ''; }).filter(Boolean)}; };
  /* a pointer said to come over every element (what a script answers), and to go */
  E.hover = on => { const o = {cancelable: true, composed: true, pointerType: 'mouse', isPrimary: true}, [a, b, c, d] = on ? ['pointerover', 'pointerenter', 'mouseover', 'mouseenter'] : ['pointerout', 'pointerleave', 'mouseout', 'mouseleave'];
    for (const e of document.querySelectorAll('body *')) { e.dispatchEvent(new PointerEvent(a, {...o, bubbles: true})); e.dispatchEvent(new PointerEvent(b, o)); e.dispatchEvent(new MouseEvent(c, {bubbles: true, cancelable: true})); e.dispatchEvent(new MouseEvent(d)); } };
}
export const look = (t, what, arg) => t.see(([what, arg, src, controls]) => { if (!window.__eyes) (0, eval)('(' + src + ')')(controls); return window.__eyes[what](arg); }, [what, arg, eyes.toString(), CONTROLS]);
export const controls = CONTROLS;

/* THE WORDS READ ON THEIR GROUND, in the theme asked for: every run of text of what `sel` names, on the first opaque
   background above it, as WCAG's ratio.  A heading and large letters 3 : 1, the rest 4.5 : 1; a control that is off is exempt. */
export const faint = (t, theme, sel, least = 4.5) => t.see(([theme, sel, least]) => {
  const el = document.documentElement, was = [el.getAttribute('data-theme'), document.body.getAttribute('data-theme')];
  el.setAttribute('data-theme', theme); if (was[1] !== null || document.body.dataset.page) document.body.setAttribute('data-theme', theme);   // (the studio's pages wear it on <body>, and have none till one is chosen)
  // (a color-mix() is told as color(srgb r g b), each of 0 to 1; a tint lies over what is under it)
  const rgb = s => { const m = /(rgba?|color)\((?:srgb )?([^)]+)\)/.exec(s); if (!m) return null; const v = m[2].split(/[ ,/]+/).filter(Boolean).map(Number); return [...v.slice(0, 3).map(x => m[1] === 'color' ? x * 255 : x), v.length > 3 ? v[3] : 1]; };
  const lum = c => c.slice(0, 3).map(x => { x /= 255; return x <= .04045 ? x / 12.92 : ((x + .055) / 1.055) ** 2.4; }).reduce((s, v, i) => s + v * [.2126, .7152, .0722][i], 0);
  const over = (c, g) => c.slice(0, 3).map((x, i) => x * c[3] + g[i] * (1 - c[3]));
  const ground = e => { const on = []; for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c && c[3]) { on.push(c); if (c[3] >= .99) break; } } return on.reduceRight((g, c) => over(c, g), [255, 255, 255]); };
  const known = new Map(), through = e => { if (!e) return 1; let o = known.get(e); if (o === undefined) known.set(e, o = +getComputedStyle(e).opacity * through(e.parentElement)); return o; };
  const out = []; let of = 0;
  for (const x of new Set([...document.querySelectorAll(sel)].flatMap(e => [e, ...e.querySelectorAll('*')]))) {
    if (!x.getClientRects().length || x.closest(':disabled,[aria-disabled=true],.disabled,.locked,.pp-off,.pg-off,.ex-from-item.off')) continue;
    // its own words, what a rule writes before or after them, and what an empty field says
    const says = [[null, [...x.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim() && x.textContent.trim()], ...['::before', '::after'].map(p => [p, (/^"(.*\p{L}.*)"$/su.exec(getComputedStyle(x, p).content) || [])[1]]), ['::placeholder', !x.value && x.placeholder]];
    for (const [pseudo, words] of says) { if (!words) continue;
    const cs = getComputedStyle(x, pseudo), f = rgb(cs.color); if (!f || cs.visibility === 'hidden') continue;
    const seen = (pseudo ? +cs.opacity : 1) * through(x);            // what is half transparent lets the ground through
    if (!seen) continue; f[3] *= seen;
    const g = ground(x), a = lum(over(f, g)), b = lum(g), r = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), px = parseFloat(cs.fontSize);
    of++;
    if (r < ((x.closest('h1,h2,h3,h4,h5,h6') && px >= 16) || px >= 24 || (px >= 18.6 && +cs.fontWeight >= 700) ? 3 : least)) out.push(`${x.tagName.toLowerCase()} "${words.slice(0, 30)}" ${r.toFixed(2)}`); }
  }
  if (was[0] === null) el.removeAttribute('data-theme'); else el.setAttribute('data-theme', was[0]);
  if (was[1] !== null) document.body.setAttribute('data-theme', was[1]); else document.body.removeAttribute('data-theme');
  return {out: [...new Set(out)], of};
}, [theme, sel, least]);

/* the names a screen reader is given (3.13): a control, or a dialog, with none */
const NAMED = new Set(['button', 'link', 'checkbox', 'radio', 'switch', 'tab', 'menuitem', 'menuitemcheckbox', 'menuitemradio', 'textbox', 'searchbox', 'combobox', 'slider', 'spinbutton', 'listbox', 'option', 'dialog', 'alertdialog']);
export async function nameless(t) {
  const {nodes} = await t.cdp.send('Accessibility.getFullAXTree'), mine = nodes.filter(n => !n.ignored && n.role && NAMED.has(n.role.value)), out = [];
  for (const n of mine) if (!(n.name && n.name.value || '').trim() && !(n.properties || []).some(x => x.name === 'hidden' && x.value && x.value.value)) {
    const {node} = await t.cdp.send('DOM.describeNode', {backendNodeId: n.backendDOMNodeId}).catch(() => ({node: {localName: '?', attributes: []}}));
    out.push(n.role.value + ' ' + node.localName + ' ' + (node.attributes || []).join(' ').slice(0, 80));
  }
  return {out: [...new Set(out)], of: mine.length};
}

/* a notch and a gesture bar, as the device is held; Android's font scale, as a WebView's text zoom */
export const insets = t => t.size.w > t.size.h ? {top: 0, bottom: 24, left: 32, right: 0} : {top: 32, bottom: 24, left: 0, right: 0};
export const notch = t => t.cdp.send('Emulation.setSafeAreaInsetsOverride', {insets: insets(t)});
export const letters = (t, scale) => t.cdp.send('Page.setFontSizes', {fontSizes: {standard: Math.round(16 * scale), fixed: Math.round(13 * scale)}});

/* THE KIT'S NAMESPACE: the kit and the studio both name their classes dk-.  The kit marks what it makes (data-dkit) and
   every rule of lib/devkit.css that names a class of the studio's asks for the mark. */
const read = p => Deno.readTextFileSync(ROOT + '/' + p);
const LOOKUP = /\.(?:querySelectorAll|querySelector|closest|matches)\(\s*(?:"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`)/g;
export function kitNames() {
  const studio = new Set(), css = read('lib/devkit.css').replace(/\/\*[\s\S]*?\*\//g, ''), kit = new Set();
  const of = (d, re, but) => [...Deno.readDirSync(ROOT + '/' + d)].filter(e => e.isFile && re.test(e.name) && !(but && but.test(e.name))).map(e => d + e.name);
  for (const f of [...of('markdown/app/templates/', /\.html$/), ...of('markdown/app/static/', /\.(css|js)$/, /^(appdeck|appedit|exform|latexlend)\./)]) {
    // a class only looked for is the kit's state read, not one of the studio's own
    const text = /\.js$/.test(f) ? read(f).replace(LOOKUP, '') : read(f);
    for (const m of text.matchAll(/(?<![\w-])dk-[a-z0-9]+(?:-[a-z0-9]+)*(?![\w-])/g)) studio.add(m[0]);
  }
  for (const m of css.matchAll(/([^{}]+)\{/g)) for (const c of m[1].matchAll(/\.(dk-[a-z0-9-]+)/g)) kit.add(c[1]);
  const shared = [...kit].filter(n => studio.has(n)).sort();
  const unmarked = shared.flatMap(n => [...css.matchAll(new RegExp('\\.' + n + '(?![\\w-])(?!:where\\(\\[data-dkit\\]\\)|\\[data-dkit\\])[^{]*', 'g'))].map(m => m[0]));
  return {shared, studio: [...studio].sort(), unmarked};
}
/* on the page: an element of the studio's a kit rule styles; a kit piece written by hand with no mark; an element the kit
   made that the studio's rule of the same name styles */
export function namespace({shared, studio}) {
  const SH = new Set(shared), ST = new Set(studio), out = [];
  const rules = re => { const found = [], walk = l => { for (const r of l) if (r.selectorText) found.push(r.selectorText); else if (r.cssRules) walk(r.cssRules); };
    for (const s of document.styleSheets) if (s.href && re.test(new URL(s.href, location.href).pathname)) walk(s.cssRules); return found; };
  const parts = sel => { const l = ['']; let d = 0; for (const ch of sel) { d += '(['.includes(ch) ? 1 : ')]'.includes(ch) ? -1 : 0; if (ch === ',' && !d) l.push(''); else l[l.length - 1] += ch; }
    return l.map(s => s.trim().replace(/::?(before|after|placeholder|marker|selection|backdrop|first-line|first-letter|-webkit-[a-z-]+)(\([^)]*\))?$/i, '')).filter(Boolean); };
  const kit = rules(/\/lib\/devkit\.css$/), own = rules(/\/static\/(app|mobile)\.css$/), say = e => e.tagName.toLowerCase() + '.' + [...e.classList].join('.');
  const hit = (e, list, names) => list.flatMap(parts).find(s => names.some(n => new RegExp('\\.' + n + '(?![\\w-])').test(s)) && e.matches(s));
  for (const e of document.querySelectorAll('[class*="dk-"]')) {
    const mine = [...e.classList].filter(c => ST.has(c)), sh = mine.filter(c => SH.has(c)), marked = e.hasAttribute('data-dkit');
    if (!mine.length) continue;
    const s = hit(e, marked ? own : kit, marked ? sh : mine);
    if (s) out.push(say(e) + ' by ' + s + (marked ? ' of the studio' : ' of the kit'));
    if (!marked && !own.length && sh.length) out.push(say(e) + ' has no mark');
  }
  return {out, of: kit.length};
}

/* THE PAGES OF THE APP MODE, by what they are: a test takes one group */
export const shownIn = (t, sel, i = 0) => t.see(([s, i]) => document.querySelectorAll(s)[i].click(), [sel, i]).then(() => t.settle());
/* a page with something open on it: its address, and what is pressed there */
export const OPENED = {
  'the exercise form': ['a deck', async t => { await shownIn(t, '#ad-add'); await shownIn(t, '.exa-tile[data-type="flashcard:vocab"]'); }],
  'the deck\'s options': ['a deck', async t => { await shownIn(t, '#ad-deckmore'); await shownIn(t, '#ad-options'); }],
  'the reader, editing': ['a reader (en)', t => shownIn(t, '#am-edit')],
  'the reader, its contents': ['a reader (en)', t => shownIn(t, '#ab-toc')],
  'the player, editing': ['the player', t => shownIn(t, '#am-edit')],
};
export const ABSENT = /\/books\/italian\/mini-it\/$/;     // «Not on this device»: the page is a 404, as it should be
export const GROUPS = {
  'the shelves': ['the hub', 'the books', 'the videos', 'a channel', 'the decks', 'the documents'],
  'the words': ['the words', 'the words, every language', 'a pair of words', 'a word', 'studying words', 'Your words'],
  'the settings': ['Settings', 'Settings · devices', 'Settings · jobs', 'Settings · holds', 'Settings · backups'],
  'the settings, the rest': ['Settings · reading', 'Settings · languages', 'Settings · prompts', 'Settings · about'],
  'the readers': ['a reader (fa)', 'a reader (en)', 'a reader (ja)', 'a reader (ar)', 'the reader, editing', 'the reader, its contents'],
  'the documents': ['a Persian document', 'a document', 'the Persian editor', 'the editor', 'a note\'s edit'],
  'a deck': ['a deck', 'studying', 'studying Persian', 'cramming', 'the exercise form', 'the deck\'s options'],
  'the adds': ['add a book', 'add a recording', 'add a video', 'add a document', 'add exercises', 'the prompt page'],
  'the looking up': ['the dictionary', 'a language\'s dictionary', 'the texts', 'a text', 'the names of a video', 'the names of a book'],
  'the rest': ['the player', 'the player, editing', 'Review later', 'the licences', 'Not on this device'],
};
/* the bad things found, by rule, each with where; a look at nothing is a finding too */
export function book() {
  const by = {};
  return {add(rule, where, list, of = 1) { by[rule] = by[rule] || []; by[rule].push(...(of ? list : ['nothing to look at']).map(x => `${where}: ${x}`)); },
    is(rule, where, ok, seen) { this.add(rule, where, ok ? [] : [typeof seen === 'string' ? seen : JSON.stringify(seen)]); },
    say(t) { for (const [rule, bad] of Object.entries(by)) t.eq(bad, [], rule); }};
}
export async function goTo(t, name) { const [at, then] = OPENED[name] || [name]; await t.open(t.notes.at[at]); if (then) await then(t); }

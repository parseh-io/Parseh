// SPDX-License-Identifier: GPL-3.0-or-later
/* ⤢ ENLARGE (app.js openCardZoom): the enlarged flashcard is the card on the page, only bigger.  Every field, paragraph,
   picture and line of text is measured where it is drawn, as a share of the card's own width, on the page and enlarged.
   A window wide enough magnifies the card whole.  On a phone a card that fits is laid out narrower and magnified to the
   window's width -- never so narrow that a line whole on the page would break, a picture shrink or a table stick out: there
   it is compared with the page's card laid out at that same width.  Scenes: scenes/exercises-zoom.py. */
import { page } from '../stage.mjs';

const at = (docs, more) => ({scene: 'exercises/zoom: cards in ' + docs, open: true, ...more});
const COPY = '.ex-zoom-stage .ex-flashcard';

/* The measures, put on the page as window.Z. */
function measures() {
  const NEAR = 0.005;                                    // half a hundredth of the card's width
  const TEXT = '.fa-par, .la-par, .fa-display, .ex-target-block, .ex-field-line, .ex-card-blocks > p';
  const card = i => document.querySelector('#card-' + i), copy = () => document.querySelector('.ex-zoom-stage .ex-flashcard');
  const px = v => parseFloat(v), round = Math.round, f3 = v => v.toFixed(3);
  /* the card as it is drawn */
  const drawn = c => {
    const R = c.getBoundingClientRect(), x = v => (v - R.left) / R.width, y = v => (v - R.top) / R.width, items = [];
    for (const el of c.querySelectorAll('.ex-card-field, ' + TEXT + ', figure, img, audio, .ex-card-play, .ex-card-hint')) {
      const r = el.getBoundingClientRect(), cs = getComputedStyle(el), lines = [];
      if (el.closest('[hidden]') || !r.width) continue;
      if (el.matches(TEXT) || (el.matches('.ex-card-field') && !el.querySelector(TEXT + ', figure, img'))) {
        const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT), range = document.createRange();
        for (let n; (n = walk.nextNode());) {
          if (n.parentElement.closest('.fncloud')) continue;
          range.selectNodeContents(n);
          for (const q of range.getClientRects()) {
            if (!q.width) continue;
            const line = lines.find(l => Math.abs(l.t - q.top) < q.height / 2);
            if (line) { line.l = Math.min(line.l, q.left); line.r = Math.max(line.r, q.right); } else lines.push({t: q.top, l: q.left, r: q.right});
          }
        }
      }
      items.push({what: String(el.className).split(' ')[0] || el.localName, align: cs.textAlign, dir: cs.direction,
                  box: [x(r.left), x(r.right), y(r.top), y(r.bottom)], lines: lines.map(l => [x(l.l), x(l.r), y(l.t)])});
    }
    return {w: R.width, items};
  };
  const far = (a, b) => a.some((v, k) => Math.abs(v - b[k]) > NEAR);
  /* what differs between two drawings of a card */
  const differ = (a, b) => {
    if (a.items.length !== b.items.length) return [`${a.items.length} things on the page, ${b.items.length} enlarged`];
    return a.items.flatMap((p, i) => {
      const z = b.items[i], bad = [];
      for (const k of ['what', 'align', 'dir']) if (p[k] !== z[k]) bad.push(`${p.what}: ${k} ${p[k]} on the page, ${z[k]} enlarged`);
      if (far(p.box, z.box)) bad.push(`${p.what}: box ${p.box.map(f3)} on the page, ${z.box.map(f3)} enlarged`);
      if (p.lines.length !== z.lines.length) bad.push(`${p.what}: ${p.lines.length} lines on the page, ${z.lines.length} enlarged`);
      else p.lines.forEach((l, j) => { if (far(l, z.lines[j])) bad.push(`${p.what} line ${j + 1}: ${l.map(f3)} on the page, ${z.lines[j].map(f3)} enlarged`); });
      return bad;
    });
  };
  /* how many lines each stretch of text only wrapping breaks is drawn in: a field, a paragraph, a cell, a line up to its ⏎ */
  const stretches = el => {
    const blocks = new Map(), inline = b => /^(inline|contents|ruby)$|^ruby-/.test(getComputedStyle(b).display);
    const of = n => { let b = n.parentElement; while (b !== el && inline(b)) b = b.parentElement; if (!blocks.has(b)) blocks.set(b, [{lines: [], text: ''}]); return blocks.get(b); };
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT, {acceptNode: n => n.nodeType === 1 && n.matches('rt, rp, .fncloud, [hidden]') ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT});
    const range = document.createRange();
    for (let n; (n = walk.nextNode());) {
      if (n.nodeType === 1) { if (n.localName === 'br') of(n).push({lines: [], text: ''}); continue; }
      if (!/\S/.test(n.data)) continue;
      const s = of(n).at(-1);
      s.text += n.data;
      range.selectNodeContents(n);
      for (const q of range.getClientRects()) {
        if (!q.width || !q.height) continue;
        const line = s.lines.find(([c, d]) => Math.min(q.bottom, d) - Math.max(q.top, c) > Math.min(q.height, d - c) / 2);
        if (line) { line[0] = Math.min(line[0], q.top); line[1] = Math.max(line[1], q.bottom); } else s.lines.push([q.top, q.bottom]);
      }
    }
    return [...blocks.values()].flat().map(s => [s.lines.length, s.text.trim().replace(/\s+/g, ' ').slice(0, 40)]);
  };
  const broken = (was, now) => was.flatMap(([n, text], i) => n === 1 && now[i] && now[i][0] > 1 ? [`"${text}" in ${now[i][0]} lines`] : []);
  const media = c => [...c.querySelectorAll('img, audio, video, iframe')].filter(e => e.getClientRects().length);
  const wide = c => media(c).map(e => e.getBoundingClientRect().width);
  const wider = c => [c, ...c.querySelectorAll('*')].filter(e => !e.closest('[hidden]') && e.scrollWidth > e.clientWidth + 1).length;
  const sides = (c, ask) => {                            // asked of both sides, each shown in its turn
    const [f, b] = ['front', 'back'].map(s => c.querySelector(`:scope > .ex-card-${s}`)), got = [ask()];
    const turn = () => { f.hidden = !f.hidden; b.hidden = !b.hidden; };
    if (f.hidden !== b.hidden) { turn(); got.push(ask()); turn(); }
    return got;
  };
  /* the page's card laid out at a width (null: its own), on both its sides */
  const laid = (c, w) => {
    if (w) c.style.width = w + 'px';
    const got = sides(c, () => ({high: c.offsetHeight, wider: wider(c), stretches: stretches(c), widths: media(c).map(e => px(getComputedStyle(e).width))}));
    c.style.width = '';
    return {high: Math.max(...got.map(g => g.high)), wider: got.reduce((n, g) => n + g.wider, 0), stretches: got.flatMap(g => g.stretches), widths: got.flatMap(g => g.widths)};
  };
  // what would be spoilt, were the card laid out at that width
  const spoilt = (own, then) => then.wider > own.wider || broken(own.stretches, then.stretches).length > 0 || own.widths.some((w, i) => then.widths[i] < w - 0.5);
  const place = () => {
    const s = document.querySelector('.ex-zoom-stage'), ss = getComputedStyle(s), sr = s.getBoundingClientRect(), c = copy().getBoundingClientRect();
    return {s, c, top: sr.top, bottom: sr.bottom, zoom: new DOMMatrix(getComputedStyle(document.querySelector('.ex-zoom-scale')).transform).a,
            roomX: s.clientWidth - px(ss.paddingLeft) - px(ss.paddingRight), roomY: s.clientHeight - px(ss.paddingTop) - px(ss.paddingBottom),
            scrolls: s.scrollHeight > s.clientHeight + 1, sideways: s.scrollWidth > s.clientWidth + 1 || c.left < -0.5 || c.right > innerWidth + 0.5};
  };
  /* the enlarged card against the page's: at its own width, or at the width it was laid out narrower at */
  const same = i => {
    const c = card(i), w = copy().style.width, relaid = w !== getComputedStyle(c).width;
    if (relaid) c.style.width = w;
    const bad = differ(drawn(c), drawn(copy()));
    c.style.width = '';
    return {relaid, bad};
  };
  let was;
  return {
    start: () => { document.querySelectorAll('#sheet .exercise:has(.ex-flashcard)').forEach((e, i) => { e.querySelector('.ex-flashcard').id = 'card-' + i; e.querySelector('.ex-card-zoom').id = 'big-' + i; }); return document.querySelectorAll('[id^=card-]').length; },
    ready: () => Promise.all([document.fonts.ready, ...[...document.querySelectorAll('#sheet img')].map(i => { i.loading = 'eager'; return i.decode().catch(() => {}); })]).then(() => {}),
    drawn: i => drawn(card(i)), same,
    turned: i => card(i).classList.contains('flipped'),
    before: i => { const c = card(i); was = {w: c.getBoundingClientRect().width, wide: wide(c), wider: wider(c), stretches: stretches(c)}; },
    size: () => { const r = copy().getBoundingClientRect(); return [r.width, r.height]; },
    place: () => { const {c, s, scrolls, sideways} = place(); return {scrolls, sideways, atTop: s.scrollTop === 0, width: c.width}; },
    /* everything asked of one enlarged face: each answer the lines that say what is wrong */
    after: (i, phone) => {
      const {relaid, bad} = same(i), p = place(), z = copy(), times = p.c.width / was.w, now = wide(z), own = laid(card(i), null), m = p.zoom;
      const say = {same: bad, larger: [], whole: phone ? broken(was.stretches, stretches(z)) : [], pictures: [], inside: [], fills: [], tall: []};
      const ask = (k, ok, words) => { if (!ok) say[k].push(words); };
      ask('larger', !phone ? m >= 1.49 && !relaid : relaid ? m >= times * 1.1 - 0.005 : times >= 1.25 && p.c.width >= p.roomX - 1, `magnified ${m.toFixed(2)} times, ${times.toFixed(2)} times as wide${relaid ? ', laid out narrower' : ''}`);
      ask('pictures', now.length === was.wide.length && now.every((w, k) => w >= was.wide[k] * m - 1), `${was.wide.map(round)} px on the page, ${now.map(round)} enlarged ${m.toFixed(2)} times`);
      ask('inside', !p.sideways, `${round(p.c.left)}-${round(p.c.right)} of ${innerWidth}`);
      ask('inside', wider(z) <= was.wider, `${wider(z)} things wider than their box, ${was.wider} on the page`);
      const tallest = Math.max(...sides(z, () => z.getBoundingClientRect().height));
      if (relaid) ask('fills', !p.scrolls && (m >= 1.99 || tallest >= p.roomY * 0.95 || spoilt(own, laid(card(i), p.roomX / (m * 1.05)))), `${round(tallest)} px high of ${round(p.roomY)}, ${m.toFixed(2)} times, and it could be larger`);
      else if (phone) { const more = m * 1.1 + 0.01, then = laid(card(i), p.roomX / more); ask('fills', then.high * more > p.roomY || spoilt(own, then), `magnified whole ${m.toFixed(2)} times, and laid out narrower it could be ${more.toFixed(2)}`); }
      if (p.scrolls) {
        ask('tall', p.s.scrollTop === 0 && p.c.top >= p.top - 0.5, `opens at ${round(p.c.top)}, the window's top is ${round(p.top)}`);
        p.s.scrollTop = p.s.scrollHeight;
        const e = place();
        ask('tall', e.c.bottom <= e.bottom + 0.5 && e.c.bottom >= e.bottom - 12, `scrolled down it ends at ${round(e.c.bottom)}, the window at ${round(e.bottom)}`);
      } else ask('tall', p.c.top >= -0.5 && p.c.bottom <= innerHeight + 0.5, `${round(p.c.top)}-${round(p.c.bottom)} of ${innerHeight}`);
      return {say, relaid, scrolls: p.scrolls, lines: was.stretches.length};
    },
    /* the cloud of a footnote being pointed at, and its tail against its mark */
    cloud: (face, j) => {
      const r = document.querySelectorAll(`.ex-zoom-stage .ex-card-${face} .fnref`)[j], c = r.parentElement.querySelector('.fncloud'), q = c.getBoundingClientRect(), m = r.getBoundingClientRect();
      const {s, top, bottom, zoom, sideways} = place(), sr = s.getBoundingClientRect(), edge = (sr.width - s.clientWidth) / 2, tail = getComputedStyle(c, '::after');
      return {shown: getComputedStyle(c).visibility === 'visible' && q.width > 0, inside: q.left >= sr.left + edge - 0.5 && q.right <= sr.right - edge + 0.5 && q.top >= top - 0.5 && q.bottom <= bottom + 0.5 && !sideways,
              tail: Math.abs(q.left + (q.width / zoom / 2 + px(tail.marginLeft) + px(tail.borderLeftWidth)) * zoom - (m.left + m.right) / 2) < 3};
    },
  };
}
const Z = (t, ask, ...with_) => t.see(([ask, w]) => window.Z[ask](...w), [ask, with_]);
const start = async t => { await t.page.evaluate(`window.Z = (${measures})()`); await Z(t, 'ready'); const n = await Z(t, 'start'); await t.settle(); return n; };
const turn = async (t, i) => { await t.see(i => document.querySelector('#card-' + i).focus(), i); await t.key('Enter'); };
const enlarge = (t, i) => t.press('#big-' + i);
const same = async (t, i) => (await Z(t, 'same', i)).bad;

/* ---------------- every card, both its faces */
const SAYS = {
  same: 'every field, picture and line of words is where it is on the page',
  larger: 'each is a good deal larger than on the page',
  whole: 'no line that is whole on the page is broken',
  pictures: 'the pictures and players grow as much as the words',
  inside: 'nothing goes past the sides of the window, or of its own box',
  fills: 'each is as large as the screen lets it be',
  tall: 'each is seen whole, or opens at its top and scrolls to its end',
};
const WIDE = {w: 1400, h: 900};
for (const [docs, n, long] of [['Persian', 6, 1], ['English', 5, 0], ['Japanese', 2, 0]])
  for (const phone of [false, true])
    page(`cards in ${docs} enlarged ${phone ? 'on a phone' : 'on a computer'}`, at(docs, phone ? {form: 'mobile'} : {}), async t => {
      if (!phone) await t.resize(WIDE.w, WIDE.h);
      t.eq(await start(t), n, 'the page has its cards');
      const wrong = {}, seen = {relaid: 0, scrolls: 0};
      for (let i = 0; i < n; i++) for (const face of ['front', 'back']) {
        if (face === 'back') await turn(t, i);
        await Z(t, 'before', i);
        await enlarge(t, i);
        const got = await Z(t, 'after', i, phone);
        for (const [k, bad] of Object.entries(got.say)) (wrong[k] ??= []).push(...bad.map(b => `card ${i + 1}, ${face}: ${b}`));
        seen.relaid += got.relaid; seen.scrolls += got.scrolls;
        await t.key('Escape');
      }
      for (const [k, says] of Object.entries(SAYS)) if (phone || !/whole|fills/.test(k)) t.eq(wrong[k].slice(0, 8), [], says);
      // that both ways of enlarging, and a card longer than the window, were really among them
      t.eq([seen.scrolls, seen.relaid > 0], [long, phone], phone ? 'some are laid out anew for the narrow screen' : 'each is the page\'s card magnified as it is' + (long ? ', the longest one longer than the window' : ''));
    });

/* ---------------- while it is open */
page('an enlarged card turned', at('Persian'), async t => {
  await start(t);
  await enlarge(t, 1);
  const [w] = await Z(t, 'size');
  await t.page.locator(COPY).click({position: {x: 10, y: 10}});
  await t.settle();
  t.eq([await t.see(s => document.querySelector(s).classList.contains('flipped'), COPY), await Z(t, 'turned', 1)], [true, true], 'a press turns it, and the card on the page with it');
  t.near((await Z(t, 'size'))[0], w, 0.5, 'its size does not change');
  t.eq(await same(t, 1), [], 'its back is drawn as on the page');
  await t.key('Space');
  t.eq([await Z(t, 'turned', 1), await same(t, 1)], [false, []], 'Space turns it back, drawn as on the page');
});
page('an enlarged card when the window is made narrow', at('Persian'), async t => {
  await t.resize(WIDE.w, WIDE.h);
  await start(t);
  const wide = (await Z(t, 'drawn', 1)).w;
  await enlarge(t, 1);
  await t.resize(480, 800);
  const narrow = (await Z(t, 'drawn', 1)).w;
  t.eq([narrow < wide - 50, (await Z(t, 'place')).sideways, await same(t, 1)], [true, false, []], 'it is measured again: inside the window, and still the card on the page');
  await t.key('Escape');
  await enlarge(t, 4);
  const at = await Z(t, 'place');
  t.eq([at.scrolls, at.sideways, at.width > (await Z(t, 'drawn', 4)).w, await same(t, 4)], [true, false, true, []], 'one taller than a narrow window scrolls down, never sideways, and is still larger than on the page');
});

/* ---------------- the page it is on */
page('an enlarged card with the reader\'s own typography', at('English', {storage: {'exlex-typo:global': '{"justify": false, "base": 20}'}}), async t => {
  await start(t);
  await turn(t, 1);
  const blocks = (await Z(t, 'drawn', 1)).items.filter(x => x.what === 'la-par').map(x => x.align);
  t.eq([blocks.length, blocks.includes('justify')], [2, false], 'with Justify off the page justifies neither block');
  await enlarge(t, 1);
  t.eq(await same(t, 1), [], 'nor does the enlarged card, its words the larger size the reader chose');
});
page('a card enlarged in the editor\'s preview', {scene: 'exercises/zoom: cards in Persian'}, async t => {
  await t.open(`/studio/doc/${t.notes.doc}/edit`);
  await start(t);
  for (const i of [0, 1, 2]) {
    t.eq(await t.see(i => ['front', 'back'].map(s => document.querySelector(`#card-${i} .ex-card-${s}`).hidden), i), [false, false], `card ${i + 1}: the preview shows both its sides`);
    await enlarge(t, i);
    t.eq(await same(t, i), [], `card ${i + 1}: enlarged it is the same, both sides`);
    await t.key('Escape');
  }
});

/* ---------------- footnotes */
for (const [where, more, size] of [['on a computer', {}, null], ['on a phone', {form: 'mobile'}, null], ['in a large window', {}, WIDE]])
  page('footnotes on an enlarged card ' + where, at('footnotes', more), async t => {
    if (size) await t.resize(size.w, size.h);
    await start(t);
    const quiet = [], clouds = [], drawn = [];
    for (const i of [0, 1]) for (const face of ['front', 'back']) {
      if (face === 'back') await turn(t, i);
      await enlarge(t, i);
      quiet.push((await Z(t, 'place')).sideways);
      if (!size) drawn.push(...await same(t, i));
      const marks = `.ex-zoom-stage .ex-card-${face} .fnref`;
      for (let j = 0; j < await t.count(marks); j++) {
        await t.page.locator(marks).nth(j).hover();
        await t.settle();
        clouds.push(await Z(t, 'cloud', face, j));
      }
      await t.page.mouse.move(1, 1);
      await t.key('Escape');
    }
    t.eq(quiet, [false, false, false, false], 'with no note shown nothing scrolls sideways');
    t.eq(clouds, Array(3).fill({shown: true, inside: true, tail: true}), 'each note pointed at is shown inside the window, its tail on its mark');
    if (!size) t.eq(drawn, [], 'and the card is drawn as on the page');
  });
